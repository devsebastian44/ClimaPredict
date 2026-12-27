"""Pruebas unitarias del validador serial JSON (docs/05 y docs/13: U-12)."""

from __future__ import annotations

import json

from backend.serial_io.validador import validar_linea_serial


def _base(**cambios):
    dato = {
        "temperatura": 24.0,
        "humedad": 40.0,
        "presion_hpa": 1013.3,
        "iluminacion": 350,
        "estado_alerta": "normal",
        "buzzer_activo": False,
        "buzzer_silenciado": False,
    }
    dato.update(cambios)
    return json.dumps(dato).encode("ascii")


def test_mensaje_valido_completo():
    res = validar_linea_serial(_base() + b"\r\n")
    assert res.valida is True
    assert res.motivo is None
    assert res.datos is not None
    assert res.datos["temperatura"] == 24.0
    assert res.datos["iluminacion"] == 350


def test_mensaje_valido_con_null():
    res = validar_linea_serial(_base(humedad=None, presion_hpa=None))
    assert res.valida is True
    assert res.datos is not None
    assert res.datos["humedad"] is None
    assert res.datos["presion_hpa"] is None


def test_json_truncado_o_texto_ajeno():
    assert validar_linea_serial(b'{"temperatura":24.0,"hume').valida is False
    assert validar_linea_serial(b"Iniciando...").valida is False
    assert validar_linea_serial(b"").valida is False


def test_rechaza_nan_e_infinity():
    linea_nan = (
        b'{"temperatura":NaN,"humedad":40.0,"presion_hpa":1013.3,'
        b'"iluminacion":350,"estado_alerta":"normal","buzzer_activo":false,"buzzer_silenciado":false}'
    )
    linea_inf = linea_nan.replace(b"NaN", b"Infinity")
    assert validar_linea_serial(linea_nan).valida is False
    assert validar_linea_serial(linea_inf).valida is False


def test_rechaza_rango_invalido():
    assert validar_linea_serial(_base(humedad=140.0)).valida is False
    assert validar_linea_serial(_base(temperatura=-50.0)).valida is False
    assert validar_linea_serial(_base(presion_hpa=200.0)).valida is False
    assert validar_linea_serial(_base(iluminacion=1024)).valida is False


def test_rechaza_booleano_como_numero_y_float_como_iluminacion():
    assert validar_linea_serial(_base(temperatura=True)).valida is False
    assert validar_linea_serial(_base(iluminacion=False)).valida is False
    assert validar_linea_serial(_base(iluminacion=350.5)).valida is False


def test_rechaza_clave_faltante_o_extra():
    sin_ilum = json.loads(_base())
    del sin_ilum["iluminacion"]
    assert validar_linea_serial(json.dumps(sin_ilum)).valida is False

    con_extra = _base(extra=1)
    assert validar_linea_serial(con_extra).valida is False


def test_rechaza_incoherencia_buzzer():
    assert (
        validar_linea_serial(
            _base(estado_alerta="critico", buzzer_activo=True, buzzer_silenciado=True)
        ).valida
        is False
    )
    assert validar_linea_serial(_base(estado_alerta="normal", buzzer_activo=True)).valida is False
    assert (
        validar_linea_serial(_base(estado_alerta="advertencia", buzzer_silenciado=True)).valida
        is False
    )
    assert validar_linea_serial(_base(estado_alerta="critico", buzzer_silenciado=True)).valida is True


def test_rechaza_no_ascii_y_mas_de_256_bytes():
    assert validar_linea_serial('{"estado":"crítico"}'.encode("utf-8")).valida is False
    larga = b'{"temperatura":24.0,"relleno":"' + b"x" * 260 + b'"}'
    res = validar_linea_serial(larga)
    assert res.valida is False
    assert res.motivo == "linea_excede_256_bytes"
