"""Prueba unitaria del pipeline de entrenamiento ML con datos sintéticos en memoria.

Nota: estos datos son exclusivamente sintéticos para verificar el funcionamiento del
código y la reproducibilidad (docs/12 y docs/13). No representan mediciones reales.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from machine_learning.climapredict_ml import (
    construir_dataset_horizonte,
    entrenar_y_seleccionar_horizonte,
    preparar_mediciones,
    remuestrear_a_minutos,
)


def _crear_df_minutos_sintetico(minutos: int = 360) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    indice = pd.date_range("2026-01-01T00:00:00Z", periods=minutos, freq="1min")
    t = np.arange(minutos, dtype="float64")
    temp = 22.0 + 3.0 * np.sin(2.0 * np.pi * t / 180.0) + rng.normal(0.0, 0.05, size=minutos)
    hum = 55.0 - 5.0 * np.sin(2.0 * np.pi * t / 180.0) + rng.normal(0.0, 0.2, size=minutos)
    pres = 1013.0 + rng.normal(0.0, 0.1, size=minutos)
    ilum = 400.0 + 250.0 * np.cos(2.0 * np.pi * t / 180.0)
    return pd.DataFrame(
        {
            "temperatura": temp,
            "temperatura_objetivo": temp,
            "humedad": hum,
            "presion_hpa": pres,
            "iluminacion": ilum,
            "muestras_temperatura": 12,
            "ultima_medicion_id": np.arange(1, minutos + 1),
        },
        index=indice,
    )


def test_entrenamiento_seleccion_y_reproducibilidad():
    df_min = _crear_df_minutos_sintetico(320)
    ds = construir_dataset_horizonte(df_min, horizonte_min=15)

    r1 = entrenar_y_seleccionar_horizonte(
        ds,
        horizonte_min=15,
        random_state=42,
        min_filas_entrenamiento=100,
        min_filas_prueba=25,
    )
    r2 = entrenar_y_seleccionar_horizonte(
        ds,
        horizonte_min=15,
        random_state=42,
        min_filas_entrenamiento=100,
        min_filas_prueba=25,
    )

    assert r1.seleccionado is not None
    assert r2.seleccionado is not None
    assert r1.seleccionado.algoritmo == r2.seleccionado.algoritmo
    assert r1.seleccionado.conjunto_variables == r2.seleccionado.conjunto_variables
    assert r1.seleccionado.mae_prueba == r2.seleccionado.mae_prueba
    assert r1.persistencia is not None
    assert r1.persistencia.mae_prueba is not None


def test_preparar_mediciones_descarta_fuera_de_rango():
    df = preparar_mediciones(
        [
            {
                "recibida_en": "2026-01-01T00:00:00Z",
                "temperatura": 120.0,  # fuera de rango
                "humedad": 50.0,
                "presion_hpa": 1013.0,
                "iluminacion": 200,
            },
            {
                "recibida_en": "2026-01-01T00:00:05Z",
                "temperatura": 24.0,
                "humedad": 140.0,  # fuera de rango
                "presion_hpa": 1013.0,
                "iluminacion": 200,
            },
        ]
    )
    assert np.isnan(df["temperatura"].iloc[0])
    assert np.isnan(df["humedad"].iloc[1])
    assert df["temperatura"].iloc[1] == 24.0
    assert remuestrear_a_minutos(df).shape[0] == 1
