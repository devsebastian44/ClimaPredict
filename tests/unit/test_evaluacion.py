"""Pruebas unitarias de purga temporal, MAE/RMSE y verificación SHA-256 (docs/13: U-15, U-16, I-06)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from machine_learning.climapredict_ml import (
    ErrorArtefacto,
    calcular_mae,
    calcular_rmse,
    cargar_artefacto,
    dividir_cronologicamente_con_purga,
    guardar_artefacto,
)


def test_u15_purga_entre_bloques_no_cruza_limites():
    indice = pd.date_range("2026-01-01T00:00:00Z", periods=300, freq="1min")
    df = pd.DataFrame({"valor": np.arange(300, dtype="float64")}, index=indice)
    horizonte = 15

    division = dividir_cronologicamente_con_purga(df, horizonte_min=horizonte)
    assert not division.entrenamiento.empty
    assert not division.validacion.empty
    assert not division.prueba.empty

    assert (division.entrenamiento.index + pd.Timedelta(minutes=horizonte) < division.limite_validacion).all()
    assert (division.validacion.index + pd.Timedelta(minutes=horizonte) < division.limite_prueba).all()
    assert (division.prueba.index >= division.limite_prueba).all()


def test_u16_mae_y_rmse_calculados_a_mano():
    real = [10.0, 12.0, 15.0, 20.0]
    pred = [11.0, 10.0, 15.0, 17.0]
    # Errores: 1, -2, 0, -3 -> abs: [1, 2, 0, 3] => MAE = 6/4 = 1.5
    # Cuadrados: [1, 4, 0, 9] => MSE = 14/4 = 3.5 => RMSE = sqrt(3.5)
    assert calcular_mae(real, pred) == pytest.approx(1.5)
    assert calcular_rmse(real, pred) == pytest.approx(np.sqrt(3.5))


def test_i06_artefacto_sha256_alterado_se_rechaza(tmp_path):
    ruta, sha = guardar_artefacto(
        modelo=None,
        algoritmo="persistencia",
        horizonte_min=15,
        conjunto_variables="A",
        columnas=("temp_actual",),
        zona_horaria="America/Guayaquil",
        directorio=tmp_path,
        etiqueta="prueba",
    )

    cargado = cargar_artefacto(ruta, sha)
    assert cargado["algoritmo"] == "persistencia"

    # Alterar un byte del archivo -> debe fallar antes de deserializar.
    datos = bytearray(ruta.read_bytes())
    datos[-1] ^= 0xFF
    ruta.write_bytes(bytes(datos))

    with pytest.raises(ErrorArtefacto, match="SHA-256"):
        cargar_artefacto(ruta, sha)
