"""Servicio de ingesta: sellado UTC, validación, persistencia y cola resiliente (docs/06)."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Final

from backend.db.conexion import ErrorBaseDatos
from backend.db.repositorios import RepositorioMediciones
from backend.serial_io.validador import validar_linea_serial
from backend.servicios.estado import EstadoSistema

logger = logging.getLogger("climapredict.ingesta")

MAX_COLA_REINTENTO: Final[int] = 720  # ≈ 1 hora a 1 medición cada 5 s.
INTERVALO_RESUMEN_RECHAZOS_S: Final[float] = 60.0


class ServicioIngesta:
    """Procesa líneas seriales crudas, las valida y persiste con tolerancia a caídas de MySQL."""

    def __init__(
        self,
        repositorio: RepositorioMediciones,
        estado: EstadoSistema,
        *,
        reloj_utc: Callable[[], datetime] | None = None,
        reloj_monotonico: Callable[[], float] | None = None,
        max_cola: int = MAX_COLA_REINTENTO,
    ) -> None:
        self._repositorio = repositorio
        self._estado = estado
        self._reloj_utc = reloj_utc or (lambda: datetime.now(timezone.utc))
        self._reloj_monotonico = reloj_monotonico or time.monotonic
        self._cola: deque[dict[str, Any]] = deque(maxlen=max_cola)
        self._lock_cola = threading.Lock()
        self._max_cola = max_cola

        # Resumen de rechazos como máximo una vez por minuto (docs/06).
        self._ultimo_resumen_rechazos: float | None = None
        self._rechazos_en_ventana = 0
        self._ultimos_motivos: dict[str, int] = {}

    @property
    def pendientes_en_cola(self) -> int:
        with self._lock_cola:
            return len(self._cola)

    def procesar_linea(self, linea: bytes | str) -> bool:
        """Valida, sella en UTC y persiste una línea JSON. Devuelve ``True`` si fue válida."""
        recibida_en = self._reloj_utc()
        if recibida_en.tzinfo is None:
            recibida_en = recibida_en.replace(tzinfo=timezone.utc)
        else:
            recibida_en = recibida_en.astimezone(timezone.utc)

        resultado = validar_linea_serial(linea)
        if not resultado.valida or resultado.datos is None:
            self._registrar_rechazo(resultado.motivo or "desconocido")
            return False

        medicion = dict(resultado.datos)
        medicion["recibida_en"] = recibida_en

        # Actualizar memoria de inmediato para reflejar el último estado en la API.
        self._estado.actualizar_medicion(medicion)
        self._persistir_con_reintento(medicion)
        return True

    def _registrar_rechazo(self, motivo: str) -> None:
        self._estado.incrementar_descartados()
        ahora_mono = self._reloj_monotonico()
        motivo_base = motivo.split(":", 1)[0]
        self._rechazos_en_ventana += 1
        self._ultimos_motivos[motivo_base] = self._ultimos_motivos.get(motivo_base, 0) + 1

        if (
            self._ultimo_resumen_rechazos is None
            or (ahora_mono - self._ultimo_resumen_rechazos) >= INTERVALO_RESUMEN_RECHAZOS_S
        ):
            logger.warning(
                "Tramas seriales descartadas (última ventana: %d; motivos=%s; ejemplo=%s).",
                self._rechazos_en_ventana,
                self._ultimos_motivos,
                motivo,
            )
            self._ultimo_resumen_rechazos = ahora_mono
            self._rechazos_en_ventana = 0
            self._ultimos_motivos.clear()

    def _persistir_con_reintento(self, medicion: dict[str, Any]) -> None:
        with self._lock_cola:
            # 1. Intentar vaciar la cola pendiente en orden FIFO antes de la nueva inserción.
            if self._cola:
                if not self._vaciar_cola_bloqueado():
                    self._encolar_bloqueado(medicion)
                    self._estado.actualizar_pendientes_guardar(len(self._cola))
                    return

            # 2. Insertar la medición actual.
            try:
                self._repositorio.insertar(medicion)
            except ErrorBaseDatos as exc:
                logger.warning("MySQL no disponible al insertar; se retiene en cola (%s).", exc)
                self._encolar_bloqueado(medicion)

            self._estado.actualizar_pendientes_guardar(len(self._cola))

    def vaciar_pendientes(self) -> int:
        """Intenta vaciar manualmente la cola en memoria. Devuelve cuántos registros se guardaron."""
        with self._lock_cola:
            antes = len(self._cola)
            self._vaciar_cola_bloqueado()
            despues = len(self._cola)
            self._estado.actualizar_pendientes_guardar(despues)
            return antes - despues

    def _vaciar_cola_bloqueado(self) -> bool:
        while self._cola:
            siguiente = self._cola[0]
            try:
                self._repositorio.insertar(siguiente)
                self._cola.popleft()
            except ErrorBaseDatos as exc:
                logger.warning(
                    "Persiste fallo de MySQL al vaciar cola (%d pendientes): %s",
                    len(self._cola),
                    exc,
                )
                return False
        logger.info("Cola de mediciones pendientes vaciada en MySQL sin pérdida de orden.")
        return True

    def _encolar_bloqueado(self, medicion: dict[str, Any]) -> None:
        if len(self._cola) >= self._max_cola:
            descartada = self._cola[0]
            logger.error(
                "Cola de reintento llena (%d); se descarta la medición más antigua (%s).",
                self._max_cola,
                descartada["recibida_en"].isoformat(),
            )
        self._cola.append(medicion)
