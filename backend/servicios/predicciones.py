"""Servicio de inferencia periódica y consulta de predicciones y métricas (docs/08 y docs/11)."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Final

import pandas as pd

from backend.db.conexion import ErrorBaseDatos
from backend.db.repositorios import (
    RepositorioMediciones,
    RepositorioModelos,
    RepositorioPredicciones,
)
from backend.servicios.estadisticas import ErrorParametro, formatear_iso_utc, validar_rango
from machine_learning.climapredict_ml import (
    HORIZONTES_SOPORTADOS,
    ErrorArtefacto,
    cargar_artefacto,
    construir_caracteristicas,
    predecir_desde_fila,
    preparar_mediciones,
    remuestrear_a_minutos,
)

logger = logging.getLogger("climapredict.predicciones")

# Ventana de historial solicitada para asegurar >= 30 minutos continuos tras remuestreo.
VENTANA_INFERENCIA_MIN: Final[int] = 90
# Antigüedad máxima aceptada para considerar una predicción vigente (docs/11).
MAX_ANTIGUEDAD_PREDICCION_S: Final[int] = 180
# Antigüedad máxima del último minuto válido al ejecutar inferencia (docs/08).
MAX_ANTIGUEDAD_ORIGEN_MIN: Final[int] = 2


def fin_de_minuto(dt: datetime) -> datetime:
    """Devuelve el extremo derecho del intervalo de 1 minuto ``[m, m+1)`` que contiene a ``dt``."""
    utc = dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    return utc.replace(second=0, microsecond=0) + timedelta(minutes=1)


class ServicioPredicciones:
    """Gestiona carga verificada de artefactos, inferencia periódica y API de predicciones."""

    def __init__(
        self,
        repo_mediciones: RepositorioMediciones,
        repo_modelos: RepositorioModelos,
        repo_predicciones: RepositorioPredicciones,
        *,
        zona_horaria: str = "America/Guayaquil",
        intervalo_s: int = 60,
    ) -> None:
        self._repo_mediciones = repo_mediciones
        self._repo_modelos = repo_modelos
        self._repo_predicciones = repo_predicciones
        self._zona_horaria = zona_horaria
        self._intervalo_s = intervalo_s

        # Caché en memoria: modelo_id -> artefacto cargado y verificado.
        self._cache_artefactos: dict[int, dict[str, Any]] = {}
        self._ultimo_motivo_horizonte: dict[int, str] = {}
        self._lock = threading.Lock()
        self._detener = threading.Event()
        self._hilo: threading.Thread | None = None

    def iniciar(self) -> None:
        """Arranca el hilo daemon de inferencia periódica."""
        if self._hilo is not None and self._hilo.is_alive():
            return
        self._detener.clear()
        self._hilo = threading.Thread(
            target=self._bucle_periodico, name="servicio-predicciones", daemon=True
        )
        self._hilo.start()

    def detener(self, timeout_s: float = 3.0) -> None:
        """Detiene el hilo de inferencia periódica."""
        self._detener.set()
        if self._hilo is not None and self._hilo.is_alive():
            self._hilo.join(timeout=timeout_s)

    def _bucle_periodico(self) -> None:
        while not self._detener.is_set():
            try:
                self.ejecutar_ciclo_inferencia()
            except Exception:
                # Ningún hilo debe morir por una excepción no prevista (docs/06).
                logger.exception("Error inesperado en ciclo de inferencia de predicciones.")
            self._detener.wait(self._intervalo_s)

    def _obtener_artefacto(self, modelo_meta: dict[str, Any]) -> dict[str, Any] | None:
        modelo_id = int(modelo_meta["id"])
        algoritmo = str(modelo_meta["algoritmo"])

        if algoritmo == "persistencia":
            return {
                "modelo": None,
                "algoritmo": "persistencia",
                "horizonte_min": int(modelo_meta["horizonte_min"]),
                "columnas": (),
            }

        with self._lock:
            if modelo_id in self._cache_artefactos:
                return self._cache_artefactos[modelo_id]

        ruta = modelo_meta.get("ruta_artefacto")
        sha256 = modelo_meta.get("sha256")
        if not ruta or not sha256:
            logger.error("El modelo id=%d no tiene ruta_artefacto o sha256 registrados.", modelo_id)
            return None

        try:
            artefacto = cargar_artefacto(ruta, sha256)
        except ErrorArtefacto as exc:
            logger.error("No se pudo cargar el modelo id=%d: %s", modelo_id, exc)
            return None

        with self._lock:
            self._cache_artefactos[modelo_id] = artefacto
        return artefacto

    @staticmethod
    def _asegurar_utc(ahora: datetime | None) -> datetime:
        if ahora is None:
            return datetime.now(timezone.utc)
        if ahora.tzinfo is None:
            return ahora.replace(tzinfo=timezone.utc)
        return ahora.astimezone(timezone.utc)

    def ejecutar_ciclo_inferencia(self, ahora: datetime | None = None) -> int:
        """Ejecuta una pasada de inferencia para todos los modelos activos.

        Devuelve la cantidad de predicciones guardadas.
        """
        referencia = self._asegurar_utc(ahora)
        try:
            activos = self._repo_modelos.listar_activos()
        except ErrorBaseDatos as exc:
            logger.debug("MySQL no disponible al consultar modelos activos: %s", exc)
            return 0

        mapa_activos = {int(m["horizonte_min"]): m for m in activos}
        for h in HORIZONTES_SOPORTADOS:
            if h not in mapa_activos:
                with self._lock:
                    self._ultimo_motivo_horizonte[h] = "sin_modelo"

        if not mapa_activos:
            return 0

        desde = referencia - timedelta(minutes=VENTANA_INFERENCIA_MIN)
        try:
            registros = self._repo_mediciones.listar_para_entrenamiento(desde=desde, hasta=referencia)
        except ErrorBaseDatos as exc:
            logger.debug("MySQL no disponible al leer historial para inferencia: %s", exc)
            return 0

        if not registros:
            with self._lock:
                for h in mapa_activos:
                    self._ultimo_motivo_horizonte[h] = "historial_insuficiente"
            return 0

        df_crudo = preparar_mediciones(registros)
        df_minutos = remuestrear_a_minutos(df_crudo)

        # Solo usar minutos cerrados (etiqueta derecha <= minuto actual cerrado).
        minuto_actual = pd.Timestamp(referencia).floor("min")
        df_minutos = df_minutos.loc[df_minutos.index <= minuto_actual]
        if df_minutos.empty:
            with self._lock:
                for h in mapa_activos:
                    self._ultimo_motivo_horizonte[h] = "historial_insuficiente"
            return 0

        caracteristicas = construir_caracteristicas(df_minutos, zona_horaria=self._zona_horaria)
        guardadas = 0

        for horizonte, modelo_meta in mapa_activos.items():
            artefacto = self._obtener_artefacto(modelo_meta)
            if artefacto is None:
                with self._lock:
                    self._ultimo_motivo_horizonte[horizonte] = "sin_modelo"
                continue

            columnas_req = (
                list(artefacto["columnas"])
                if artefacto["algoritmo"] != "persistencia"
                else ["temp_actual"]
            )
            validas = caracteristicas.dropna(subset=columnas_req)
            if validas.empty:
                with self._lock:
                    self._ultimo_motivo_horizonte[horizonte] = "historial_insuficiente"
                continue

            origen = validas.index[-1]
            antiguedad_min = (pd.Timestamp(referencia) - origen).total_seconds() / 60.0
            if antiguedad_min > MAX_ANTIGUEDAD_ORIGEN_MIN:
                with self._lock:
                    self._ultimo_motivo_horizonte[horizonte] = "desactualizada"
                continue

            medicion_id_raw = df_minutos.loc[origen, "ultima_medicion_id"]
            if pd.isna(medicion_id_raw):
                with self._lock:
                    self._ultimo_motivo_horizonte[horizonte] = "historial_insuficiente"
                continue

            fila = validas.iloc[[-1]]
            valor_predicho = predecir_desde_fila(artefacto, fila)
            self._repo_predicciones.guardar(
                medicion_id=int(medicion_id_raw),
                modelo_id=int(modelo_meta["id"]),
                valor_predicho=valor_predicho,
            )
            guardadas += 1
            with self._lock:
                self._ultimo_motivo_horizonte.pop(horizonte, None)

        return guardadas

    def obtener_predicciones_actuales(self, ahora: datetime | None = None) -> dict[str, Any]:
        """Construye la respuesta de ``GET /api/v1/predicciones`` (docs/11)."""
        referencia = self._asegurar_utc(ahora)
        activos = {int(m["horizonte_min"]): m for m in self._repo_modelos.listar_activos()}
        salida: list[dict[str, Any]] = []

        for horizonte in HORIZONTES_SOPORTADOS:
            if horizonte not in activos:
                salida.append(
                    {"horizonte_min": horizonte, "disponible": False, "motivo": "sin_modelo"}
                )
                continue

            ultima = self._repo_predicciones.obtener_ultima_por_horizonte(horizonte)
            if ultima is None:
                with self._lock:
                    motivo = self._ultimo_motivo_horizonte.get(horizonte, "historial_insuficiente")
                salida.append({"horizonte_min": horizonte, "disponible": False, "motivo": motivo})
                continue

            origen = fin_de_minuto(ultima["medicion_en"])
            if (referencia - origen).total_seconds() > MAX_ANTIGUEDAD_PREDICCION_S:
                salida.append(
                    {"horizonte_min": horizonte, "disponible": False, "motivo": "desactualizada"}
                )
                continue

            objetivo = origen + timedelta(minutes=horizonte)
            salida.append(
                {
                    "horizonte_min": horizonte,
                    "disponible": True,
                    "origen": formatear_iso_utc(origen, milisegundos=False),
                    "objetivo": formatear_iso_utc(objetivo, milisegundos=False),
                    "temperatura_predicha": round(float(ultima["valor_predicho"]), 2),
                    "modelo": {
                        "id": int(ultima["modelo_id"]),
                        "algoritmo": str(ultima["algoritmo"]),
                    },
                }
            )

        return {"datos": salida}

    def obtener_historial_comparado(
        self,
        *,
        horizonte_min: int,
        desde: datetime | None,
        hasta: datetime | None,
    ) -> dict[str, Any]:
        """Construye la respuesta de ``GET /api/v1/predicciones/historial`` (real vs predicho)."""
        if horizonte_min not in HORIZONTES_SOPORTADOS:
            raise ErrorParametro(
                "parametro_invalido", "El parámetro 'horizonte' debe ser 15, 30 o 60."
            )

        fin = hasta or datetime.now(timezone.utc)
        inicio = desde or (fin - timedelta(hours=24))
        inicio, fin = validar_rango(inicio, fin, max_dias=7)

        predicciones = self._repo_predicciones.listar_por_rango_objetivo(horizonte_min, inicio, fin)
        if not predicciones:
            return {"horizonte_min": horizonte_min, "datos": []}

        # Cargar mediciones reales en [inicio - 1m, fin] para calcular media de cada minuto objetivo.
        mediciones_reales = self._repo_mediciones.listar_para_entrenamiento(
            desde=inicio - timedelta(minutes=1),
            hasta=fin,
        )
        mapa_real: dict[pd.Timestamp, float] = {}
        if mediciones_reales:
            df_crudo = preparar_mediciones(mediciones_reales)
            df_min = remuestrear_a_minutos(df_crudo, max_ffill_minutos=0)
            for ts, val in df_min["temperatura_objetivo"].dropna().items():
                mapa_real[ts] = round(float(val), 2)

        datos: list[dict[str, Any]] = []
        for pred in predicciones:
            origen = fin_de_minuto(pred["medicion_en"])
            objetivo = origen + timedelta(minutes=horizonte_min)
            if objetivo < inicio or objetivo > fin:
                continue
            ts_obj = pd.Timestamp(objetivo).tz_convert("UTC")
            real = mapa_real.get(ts_obj)
            datos.append(
                {
                    "objetivo": formatear_iso_utc(objetivo, milisegundos=False),
                    "predicha": round(float(pred["valor_predicho"]), 2),
                    "real": real,
                    "modelo_id": int(pred["modelo_id"]),
                }
            )

        return {"horizonte_min": horizonte_min, "datos": datos}

    def obtener_metricas_modelos(self, *, solo_activos: bool = True) -> dict[str, Any]:
        """Construye la respuesta de ``GET /api/v1/modelos/metricas``."""
        modelos = (
            self._repo_modelos.listar_activos()
            if solo_activos
            else self._repo_modelos.listar_ultimo_entrenamiento()
        )
        datos = [
            {
                "id": int(m["id"]),
                "horizonte_min": int(m["horizonte_min"]),
                "algoritmo": str(m["algoritmo"]),
                "conjunto_variables": str(m["conjunto_variables"]),
                "activo": bool(m["activo"]),
                "mae_validacion": round(float(m["mae_validacion"]), 4),
                "rmse_validacion": round(float(m["rmse_validacion"]), 4),
                "mae_prueba": round(float(m["mae_prueba"]), 4) if m["mae_prueba"] is not None else None,
                "rmse_prueba": round(float(m["rmse_prueba"]), 4) if m["rmse_prueba"] is not None else None,
                "filas_prueba": int(m["filas_prueba"]),
                "entrenado_en": formatear_iso_utc(m["entrenado_en"], milisegundos=False),
            }
            for m in modelos
        ]
        return {"datos": datos}
