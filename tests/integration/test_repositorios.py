"""Utilidades para probar conversión de tipos en repositorios y contrato MySQL opcional."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from backend.db.repositorios import (
    INDICE_A_ESTADO_ALERTA,
    _a_float_opcional,
    _a_int_opcional,
    _desde_mysql_utc,
    _normalizar_fila_medicion,
)


def test_conversion_decimal_y_utc():
    fila = {
        "id": 7,
        "recibida_en": datetime(2026, 1, 1, 12, 0, 0),
        "temperatura": Decimal("24.3"),
        "humedad": Decimal("48.5"),
        "presion_hpa": Decimal("1013.2"),
        "iluminacion": Decimal("412"),
        "estado_alerta": "normal",
        "buzzer_activo": 0,
        "buzzer_silenciado": 0,
    }
    norm = _normalizar_fila_medicion(fila)
    assert isinstance(norm["temperatura"], float)
    assert isinstance(norm["iluminacion"], int)
    assert norm["recibida_en"].tzinfo == timezone.utc
    assert _a_float_opcional(None) is None
    assert _a_int_opcional(None) is None
    assert _desde_mysql_utc(None) is None
    assert INDICE_A_ESTADO_ALERTA[3] == "critico"


@pytest.mark.skip(
    reason="Requiere instancia MySQL 8 de pruebas dedicada (no se ejecuta sin hardware/DB)."
)
def test_mysql_real_integracion():
    pass
