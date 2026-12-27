"""Pruebas de integración de lector serial simulado e ingesta resiliente (docs/13: I-01, I-02)."""

from __future__ import annotations

import io
import time
from datetime import datetime, timezone

from backend.db.conexion import ErrorBaseDatos
from backend.serial_io.lector import LectorSerial
from backend.servicios.estado import EstadoSistema
from backend.servicios.ingesta import ServicioIngesta


class RepoMedicionesFalso:
    def __init__(self) -> None:
        self.filas: list[dict] = []
        self.caido = False

    def insertar(self, medicion: dict) -> bool:
        if self.caido:
            raise ErrorBaseDatos("MySQL simulado caído")
        if any(f["recibida_en"] == medicion["recibida_en"] for f in self.filas):
            return True
        self.filas.append(dict(medicion))
        return True


class FlujoSerialSimulado(io.BytesIO):
    def close(self) -> None:
        super().close()


def test_i01_puerto_simulado_ingesta_en_utc():
    repo = RepoMedicionesFalso()
    estado = EstadoSistema()
    ingesta = ServicioIngesta(
        repo,
        estado,
        reloj_utc=lambda: datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
    )

    linea_ok = (
        b'{"temperatura":24.0,"humedad":40.0,"presion_hpa":1013.3,'
        b'"iluminacion":350,"estado_alerta":"normal","buzzer_activo":false,"buzzer_silenciado":false}\n'
    )
    linea_mala = b"Iniciando...\n"
    flujo = FlujoSerialSimulado(linea_mala + linea_ok)

    lector = LectorSerial(
        serial_port="SIMULADO",
        baudrate=115200,
        al_recibir_linea=ingesta.procesar_linea,
        al_cambiar_conexion=estado.actualizar_serial,
        flujo_factory=lambda _p, _b: flujo,
        espera_reinicio_s=0.0,
    )
    lector.iniciar()
    time.sleep(0.1)
    lector.detener()

    assert len(repo.filas) == 1
    fila = repo.filas[0]
    assert fila["recibida_en"].tzinfo == timezone.utc
    assert fila["temperatura"] == 24.0
    assert fila["iluminacion"] == 350
    assert estado.snapshot_conexion()["mensajes_descartados"] == 1


def test_i02_cola_resiliente_sin_duplicados_ni_perdida_de_orden():
    repo = RepoMedicionesFalso()
    estado = EstadoSistema()
    tiempos = iter(
        [
            datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 12, 0, 5, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 12, 0, 10, tzinfo=timezone.utc),
        ]
    )
    ingesta = ServicioIngesta(repo, estado, reloj_utc=lambda: next(tiempos))

    def payload(temp: float) -> bytes:
        return (
            f'{{"temperatura":{temp},"humedad":45.0,"presion_hpa":1012.0,'
            f'"iluminacion":300,"estado_alerta":"normal","buzzer_activo":false,"buzzer_silenciado":false}}'
        ).encode("ascii")

    repo.caido = True
    assert ingesta.procesar_linea(payload(23.0)) is True
    assert ingesta.procesar_linea(payload(23.5)) is True
    assert ingesta.pendientes_en_cola == 2
    assert len(repo.filas) == 0

    # MySQL regresa: la siguiente inserción vacía la cola en orden FIFO antes de insertar la nueva.
    repo.caido = False
    assert ingesta.procesar_linea(payload(24.0)) is True
    assert ingesta.pendientes_en_cola == 0
    assert [f["temperatura"] for f in repo.filas] == [23.0, 23.5, 24.0]
    assert estado.snapshot_conexion()["pendientes_guardar"] == 0


def test_resumen_rechazos_maximo_una_vez_por_minuto(caplog):
    repo = RepoMedicionesFalso()
    estado = EstadoSistema()
    reloj = [100.0]
    ingesta = ServicioIngesta(
        repo,
        estado,
        reloj_monotonico=lambda: reloj[0],
    )

    with caplog.at_level("WARNING", logger="climapredict.ingesta"):
        assert ingesta.procesar_linea(b"basura 1") is False
        reloj[0] = 105.0
        assert ingesta.procesar_linea(b"basura 2") is False
        reloj[0] = 120.0
        assert ingesta.procesar_linea(b"basura 3") is False
        # Solo debe haber registrado el primer rechazo dentro de la ventana de 60 s.
        assert len(caplog.records) == 1

        reloj[0] = 161.0
        assert ingesta.procesar_linea(b"basura 4") is False
        assert len(caplog.records) == 2
        assert estado.snapshot_conexion()["mensajes_descartados"] == 4


def test_lector_serial_respeta_espera_reinicio_explicita():
    lector = LectorSerial(
        serial_port="COM99",
        baudrate=115200,
        al_recibir_linea=lambda _l: None,
        al_cambiar_conexion=lambda _c, _p: None,
        flujo_factory=None,
        espera_reinicio_s=0.25,
    )
    assert lector._espera_reinicio_s == 0.25

