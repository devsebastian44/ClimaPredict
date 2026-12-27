"""Pruebas unitarias de carga y validación de configuración."""

from __future__ import annotations

import pytest

from backend.config import ErrorConfiguracion, cargar_configuracion


def test_configuracion_por_defecto_valida():
    cfg = cargar_configuracion(env={}, cargar_dotenv=False)
    assert cfg.api_host == "127.0.0.1"
    assert cfg.api_port == 8000
    assert cfg.serial_port == "auto"
    assert cfg.serial_baudrate == 115200
    assert cfg.zona_horaria == "America/Guayaquil"


def test_rechaza_puerto_invalido_y_zona_horaria_invalida():
    with pytest.raises(ErrorConfiguracion):
        cargar_configuracion(env={"API_PORT": "no_es_numero"}, cargar_dotenv=False)

    with pytest.raises(ErrorConfiguracion):
        cargar_configuracion(env={"ZONA_HORARIA": "Planeta/Marte"}, cargar_dotenv=False)


def test_parseo_ml_exclusiones():
    cfg = cargar_configuracion(
        env={"ML_EXCLUSIONES": "2026-01-10T10:00:00Z/2026-01-10T11:00:00Z"},
        cargar_dotenv=False,
    )
    assert len(cfg.ml_exclusiones) == 1
    ini, fin = cfg.ml_exclusiones[0]
    assert ini < fin

    with pytest.raises(ErrorConfiguracion):
        cargar_configuracion(
            env={"ML_EXCLUSIONES": "2026-01-10T12:00:00Z/2026-01-10T11:00:00Z"},
            cargar_dotenv=False,
        )


def test_exigir_password_falla_si_vacia():
    with pytest.raises(ErrorConfiguracion):
        cargar_configuracion(env={"DB_PASSWORD": ""}, cargar_dotenv=False, exigir_password=True)
