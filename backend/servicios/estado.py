"""Estado compartido en memoria protegido con threading.Lock (docs/06)."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any, Final

UMBRAL_VIGENCIA_S: Final[int] = 15


class EstadoSistema:
    """Almacena de forma segura entre hilos la última medición y métricas de conexión."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ultima_medicion: dict[str, Any] | None = None
        self._serial_conectado: bool = False
        self._serial_puerto: str | None = None
        self._ultimo_mensaje_en: datetime | None = None
        self._mensajes_descartados: int = 0
        self._pendientes_guardar: int = 0

    def actualizar_medicion(self, medicion: dict[str, Any]) -> None:
        """Actualiza la última medición válida recibida desde la estación."""
        with self._lock:
            self._ultima_medicion = dict(medicion)
            self._ultimo_mensaje_en = medicion["recibida_en"]

    def obtener_ultima_medicion(self) -> dict[str, Any] | None:
        """Devuelve una copia de la última medición en memoria o ``None``."""
        with self._lock:
            return dict(self._ultima_medicion) if self._ultima_medicion is not None else None

    def actualizar_serial(self, conectado: bool, puerto: str | None) -> None:
        """Registra el estado actual del enlace USB Serial."""
        with self._lock:
            self._serial_conectado = conectado
            if puerto is not None:
                self._serial_puerto = puerto

    def incrementar_descartados(self) -> int:
        """Incrementa y devuelve el total de líneas seriales inválidas descartadas."""
        with self._lock:
            self._mensajes_descartados += 1
            return self._mensajes_descartados

    def actualizar_pendientes_guardar(self, cantidad: int) -> None:
        """Actualiza el tamaño actual de la cola en memoria pendiente de persistir."""
        with self._lock:
            self._pendientes_guardar = max(0, int(cantidad))

    def snapshot_conexion(self, ahora: datetime | None = None) -> dict[str, Any]:
        """Instantánea consistente del estado de serial, Arduino y contadores."""
        referencia = ahora or datetime.now(timezone.utc)
        with self._lock:
            ultimo = self._ultimo_mensaje_en
            if ultimo is not None and (referencia - ultimo).total_seconds() <= UMBRAL_VIGENCIA_S:
                estado_arduino = "en_linea"
            else:
                estado_arduino = "sin_datos"

            return {
                "serial": {
                    "estado": "conectado" if self._serial_conectado else "desconectado",
                    "puerto": self._serial_puerto,
                },
                "arduino": {
                    "estado": estado_arduino,
                    "ultimo_mensaje_en": ultimo,
                },
                "mensajes_descartados": self._mensajes_descartados,
                "pendientes_guardar": self._pendientes_guardar,
            }
