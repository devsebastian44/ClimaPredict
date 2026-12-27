"""Lector serial con detección automática, delimitación por línea y reconexión (docs/05 y docs/06)."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any, Final

import serial
from serial.tools import list_ports

from .validador import MAX_BYTES_LINEA

logger = logging.getLogger("climapredict.serial")

# VIDs USB reconocidos en modo auto: Arduino oficial y clones CH340 (docs/05).
VIDS_COMPATIBLES: Final[frozenset[int]] = frozenset({0x2341, 0x2A03, 0x1A86})

# Tiempos de espera para reconexión (segundos): 1, 2, 5 y luego 10 indefinidamente.
BACKOFF_RECONEXION_S: Final[tuple[float, ...]] = (1.0, 2.0, 5.0, 10.0)

# Espera tras abrir el puerto físico (el Arduino UNO se reinicia al abrir USB Serial).
ESPERA_REINICIO_ARDUINO_S: Final[float] = 2.0


def resolver_puerto_serial(serial_port: str) -> str | None:
    """Devuelve el puerto explícito o detecta un único Arduino compatible en modo ``auto``.

    Si en modo ``auto`` hay cero o múltiples candidatos, registra la lista y devuelve ``None``.
    """
    if serial_port.lower() != "auto":
        return serial_port

    puertos = list(list_ports.comports())
    candidatos = [p for p in puertos if p.vid in VIDS_COMPATIBLES]

    if len(candidatos) == 1:
        return str(candidatos[0].device)

    resumen = [
        f"{p.device} (VID={hex(p.vid) if p.vid is not None else 'N/A'}, desc={p.description})"
        for p in puertos
    ]
    if not candidatos:
        logger.warning(
            "Modo auto: no se detectó ningún Arduino compatible (VIDs %s). Puertos visibles: %s",
            [hex(v) for v in sorted(VIDS_COMPATIBLES)],
            resumen or "ninguno",
        )
    else:
        logger.warning(
            "Modo auto: se detectaron %d candidatos ambiguos; configure SERIAL_PORT explícitamente. "
            "Puertos visibles: %s",
            len(candidatos),
            resumen,
        )
    return None


class LectorSerial:
    """Hilo de lectura continua por USB Serial con flujo inyectable para pruebas."""

    def __init__(
        self,
        serial_port: str,
        baudrate: int,
        al_recibir_linea: Callable[[bytes], None],
        al_cambiar_conexion: Callable[[bool, str | None], None],
        *,
        flujo_factory: Callable[[str, int], Any] | None = None,
        espera_reinicio_s: float | None = None,
    ) -> None:
        self._serial_port = serial_port
        self._baudrate = baudrate
        self._al_recibir_linea = al_recibir_linea
        self._al_cambiar_conexion = al_cambiar_conexion
        self._flujo_factory = flujo_factory
        self._espera_reinicio_s = (
            espera_reinicio_s
            if espera_reinicio_s is not None
            else (ESPERA_REINICIO_ARDUINO_S if flujo_factory is None else 0.0)
        )
        self._detener = threading.Event()
        self._hilo: threading.Thread | None = None

    def iniciar(self) -> None:
        """Arranca el hilo lector en segundo plano como daemon."""
        if self._hilo is not None and self._hilo.is_alive():
            return
        self._detener.clear()
        self._hilo = threading.Thread(target=self._bucle_principal, name="lector-serial", daemon=True)
        self._hilo.start()

    def detener(self, timeout_s: float = 3.0) -> None:
        """Señaliza el cierre ordenado del lector serial."""
        self._detener.set()
        if self._hilo is not None and self._hilo.is_alive():
            self._hilo.join(timeout=timeout_s)

    def _abrir_conexion(self, puerto: str) -> Any:
        if self._flujo_factory is not None:
            return self._flujo_factory(puerto, self._baudrate)
        return serial.Serial(
            port=puerto,
            baudrate=self._baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=1.0,
        )

    def _leer_flujo(self, conexion: Any) -> None:
        """Acumula bytes hasta '\\n' descartando líneas mayores a 256 bytes."""
        buffer = bytearray()
        descartando_larga = False

        while not self._detener.is_set():
            bloque = conexion.read(1)
            if not bloque:
                continue

            byte = bloque[0]
            if byte == ord("\n"):
                if descartando_larga:
                    descartando_larga = False
                    buffer.clear()
                    logger.warning("Línea serial descartada: superó %d bytes sin delimitador.", MAX_BYTES_LINEA)
                else:
                    linea = bytes(buffer)
                    buffer.clear()
                    if linea.strip():
                        self._al_recibir_linea(linea)
                continue

            if descartando_larga:
                continue

            if len(buffer) >= MAX_BYTES_LINEA:
                descartando_larga = True
                buffer.clear()
                continue

            buffer.append(byte)

    def _bucle_principal(self) -> None:
        intento = 0
        while not self._detener.is_set():
            puerto = resolver_puerto_serial(self._serial_port)
            if puerto is None:
                self._al_cambiar_conexion(False, None)
                espera = BACKOFF_RECONEXION_S[min(intento, len(BACKOFF_RECONEXION_S) - 1)]
                intento += 1
                self._detener.wait(espera)
                continue

            conexion = None
            try:
                conexion = self._abrir_conexion(puerto)
                logger.info("Puerto serial abierto: %s (%d baudios).", puerto, self._baudrate)

                if self._espera_reinicio_s > 0:
                    # El Arduino UNO se reinicia al abrir el puerto; esperar y limpiar el búfer.
                    if self._detener.wait(self._espera_reinicio_s):
                        break
                    if hasattr(conexion, "reset_input_buffer"):
                        conexion.reset_input_buffer()

                self._al_cambiar_conexion(True, puerto)
                intento = 0
                self._leer_flujo(conexion)
            except (serial.SerialException, OSError) as exc:
                self._al_cambiar_conexion(False, puerto)
                espera = BACKOFF_RECONEXION_S[min(intento, len(BACKOFF_RECONEXION_S) - 1)]
                logger.warning(
                    "Error serial en %s (%s). Reintentando en %.0f s.",
                    puerto,
                    exc,
                    espera,
                )
                intento += 1
                self._detener.wait(espera)
            except Exception:
                # Ningún hilo debe morir por una excepción no prevista (docs/06).
                self._al_cambiar_conexion(False, puerto)
                espera = BACKOFF_RECONEXION_S[min(intento, len(BACKOFF_RECONEXION_S) - 1)]
                logger.exception("Fallo inesperado en lector serial. Reintentando en %.0f s.", espera)
                intento += 1
                self._detener.wait(espera)
            finally:
                if conexion is not None:
                    try:
                        conexion.close()
                    except Exception:
                        pass

        self._al_cambiar_conexion(False, None)
        logger.info("Hilo lector serial detenido.")
