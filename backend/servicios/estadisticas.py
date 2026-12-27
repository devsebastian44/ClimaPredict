"""Servicios de consulta, estadísticas y estado del sistema (docs/06 y docs/11)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Final

from backend.db.conexion import PoolMySQL
from backend.db.repositorios import RepositorioMediciones
from backend.servicios.estado import UMBRAL_VIGENCIA_S, EstadoSistema

# Rangos máximos permitidos por resolución según docs/11_API_REST.md.
RANGO_MAX_DIAS: Final[dict[str, int]] = {
    "cruda": 7,
    "1m": 7,
    "5m": 31,
    "1h": 366,
}

MAPA_LED: Final[dict[str, str]] = {
    "normal": "verde",
    "advertencia": "amarillo",
    "critico": "rojo",
}


class ErrorParametro(ValueError):
    """Error de validación de parámetros de consulta en la capa de servicio."""

    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def formatear_iso_utc(dt: datetime | None, *, milisegundos: bool = True) -> str | None:
    """Convierte un ``datetime`` a cadena ISO 8601 en UTC terminada en ``Z``."""
    if dt is None:
        return None
    utc = dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    if milisegundos:
        return utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc.microsecond // 1000:03d}Z"
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def validar_rango(
    desde: datetime,
    hasta: datetime,
    *,
    max_dias: int,
) -> tuple[datetime, datetime]:
    """Comprueba que ``desde < hasta`` y que el intervalo no exceda ``max_dias``."""
    d = desde.astimezone(timezone.utc) if desde.tzinfo else desde.replace(tzinfo=timezone.utc)
    h = hasta.astimezone(timezone.utc) if hasta.tzinfo else hasta.replace(tzinfo=timezone.utc)
    if d >= h:
        raise ErrorParametro("parametro_invalido", "'desde' debe ser anterior a 'hasta'.")
    if (h - d) > timedelta(days=max_dias):
        raise ErrorParametro(
            "rango_demasiado_amplio",
            f"El rango máximo permitido es de {max_dias} días.",
        )
    return d, h


class ServicioConsultas:
    """Orquesta consultas de mediciones, estadísticas, alertas y salud del sistema."""

    def __init__(
        self,
        pool: PoolMySQL,
        repositorio: RepositorioMediciones,
        estado: EstadoSistema,
    ) -> None:
        self._pool = pool
        self._repositorio = repositorio
        self._estado = estado

    def obtener_actual(self) -> dict[str, Any] | None:
        """Devuelve la última medición (memoria primero, luego MySQL)."""
        ahora = datetime.now(timezone.utc)
        medicion = self._estado.obtener_ultima_medicion()
        if medicion is None:
            medicion = self._repositorio.obtener_ultima()
        if medicion is None:
            return None

        antiguedad = max(0, int((ahora - medicion["recibida_en"]).total_seconds()))
        return {
            "recibida_en": formatear_iso_utc(medicion["recibida_en"]),
            "antiguedad_s": antiguedad,
            "vigente": antiguedad <= UMBRAL_VIGENCIA_S,
            "temperatura": medicion["temperatura"],
            "humedad": medicion["humedad"],
            "presion_hpa": medicion["presion_hpa"],
            "iluminacion": medicion["iluminacion"],
            "estado_alerta": medicion["estado_alerta"],
            "buzzer_activo": bool(medicion["buzzer_activo"]),
            "buzzer_silenciado": bool(medicion["buzzer_silenciado"]),
        }

    def listar_mediciones(
        self,
        *,
        desde: datetime | None,
        hasta: datetime | None,
        resolucion: str,
        pagina: int,
        por_pagina: int,
        orden: str,
    ) -> dict[str, Any]:
        """Consulta el historial crudo o agregado validando los límites de docs/11."""
        if resolucion not in RANGO_MAX_DIAS:
            raise ErrorParametro(
                "parametro_invalido",
                "Parámetro 'resolucion' inválido. Use: cruda, 1m, 5m o 1h.",
            )
        if orden not in {"asc", "desc"}:
            raise ErrorParametro("parametro_invalido", "Parámetro 'orden' inválido. Use: asc o desc.")
        if pagina < 1:
            raise ErrorParametro("parametro_invalido", "Parámetro 'pagina' debe ser >= 1.")
        if not (1 <= por_pagina <= 1000):
            raise ErrorParametro(
                "parametro_invalido", "Parámetro 'por_pagina' debe estar entre 1 y 1000."
            )

        fin = hasta or datetime.now(timezone.utc)
        inicio = desde or (fin - timedelta(hours=1))
        inicio, fin = validar_rango(inicio, fin, max_dias=RANGO_MAX_DIAS[resolucion])

        if resolucion == "cruda":
            filas, total = self._repositorio.listar_crudas(inicio, fin, pagina, por_pagina, orden)
        else:
            filas, total = self._repositorio.listar_agregadas(
                inicio, fin, resolucion, pagina, por_pagina, orden
            )

        datos_serializados = []
        for f in filas:
            item: dict[str, Any] = {
                "recibida_en": formatear_iso_utc(f["recibida_en"]),
                "temperatura": f["temperatura"],
                "humedad": f["humedad"],
                "presion_hpa": f["presion_hpa"],
                "iluminacion": f["iluminacion"],
                "estado_alerta": f["estado_alerta"],
                "buzzer_activo": bool(f["buzzer_activo"]),
                "buzzer_silenciado": bool(f["buzzer_silenciado"]),
            }
            if "muestras" in f:
                item["muestras"] = int(f["muestras"])
            datos_serializados.append(item)

        return {
            "resolucion": resolucion,
            "pagina": pagina,
            "por_pagina": por_pagina,
            "total": total,
            "datos": datos_serializados,
        }

    def obtener_estadisticas(
        self,
        *,
        desde: datetime | None,
        hasta: datetime | None,
    ) -> dict[str, Any]:
        """Estadísticas descriptivas por variable y conteo de estados de alerta."""
        fin = hasta or datetime.now(timezone.utc)
        inicio = desde or (fin - timedelta(hours=24))
        inicio, fin = validar_rango(inicio, fin, max_dias=366)

        resumen = self._repositorio.obtener_estadisticas(inicio, fin)
        return {
            "desde": formatear_iso_utc(inicio, milisegundos=False),
            "hasta": formatear_iso_utc(fin, milisegundos=False),
            **resumen,
        }

    def obtener_estado_sistema(self) -> dict[str, Any]:
        """Estado operativo de backend, MySQL, serial y Arduino (siempre 200)."""
        db_ok = self._pool.verificar_conexion()
        snap = self._estado.snapshot_conexion()
        return {
            "backend": "en_linea",
            "base_datos": "conectada" if db_ok else "desconectada",
            "serial": snap["serial"],
            "arduino": {
                "estado": snap["arduino"]["estado"],
                "ultimo_mensaje_en": formatear_iso_utc(snap["arduino"]["ultimo_mensaje_en"]),
            },
            "mensajes_descartados": snap["mensajes_descartados"],
            "pendientes_guardar": snap["pendientes_guardar"],
        }

    def obtener_estado_alerta(self) -> dict[str, Any] | None:
        """Devuelve el estado de alerta actual derivado desde la estación."""
        actual = self.obtener_actual()
        if actual is None:
            return None

        instante = datetime.fromisoformat(actual["recibida_en"].replace("Z", "+00:00"))
        inicio_tramo = self._repositorio.obtener_inicio_tramo_alerta(
            actual["estado_alerta"], instante
        )
        return {
            "estado_alerta": actual["estado_alerta"],
            "led": MAPA_LED.get(actual["estado_alerta"], "verde"),
            "buzzer_activo": actual["buzzer_activo"],
            "buzzer_silenciado": actual["buzzer_silenciado"],
            "desde": formatear_iso_utc(inicio_tramo or instante),
            "recibida_en": actual["recibida_en"],
            "vigente": actual["vigente"],
        }
