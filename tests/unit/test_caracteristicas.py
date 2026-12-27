"""Pruebas unitarias de remuestreo y características sin data leakage (docs/13: U-13, U-14)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from machine_learning.climapredict_ml import (
    construir_caracteristicas,
    construir_dataset_horizonte,
    preparar_mediciones,
    remuestrear_a_minutos,
)


def _generar_serie_controlada(minutos: int = 120) -> list[dict]:
    inicio = pd.Timestamp("2026-01-01T00:00:00Z")
    registros = []
    # 12 muestras por minuto (cada 5 s) -> cumple regla >= 6 de 12.
    for m in range(minutos):
        for s in range(0, 60, 5):
            ts = inicio + pd.Timedelta(minutes=m, seconds=s)
            registros.append(
                {
                    "id": m * 12 + (s // 5) + 1,
                    "recibida_en": ts,
                    "temperatura": 20.0 + 0.05 * m,
                    "humedad": 50.0,
                    "presion_hpa": 1013.0,
                    "iluminacion": 300,
                }
            )
    return registros


def test_u13_alterar_datos_futuros_no_cambia_caracteristicas_pasadas():
    base = _generar_serie_controlada(90)
    alterada = [dict(r) for r in base]
    corte = pd.Timestamp("2026-01-01T00:50:00Z")
    for r in alterada:
        if r["recibida_en"] >= corte:
            r["temperatura"] = 45.0
            r["humedad"] = 90.0
            r["iluminacion"] = 950

    feat_base = construir_caracteristicas(remuestrear_a_minutos(preparar_mediciones(base)))
    feat_alt = construir_caracteristicas(remuestrear_a_minutos(preparar_mediciones(alterada)))

    # Todas las filas con etiqueta derecha <= corte solo contienen datos estrictamente anteriores a corte.
    pasadas_base = feat_base.loc[feat_base.index <= corte]
    pasadas_alt = feat_alt.loc[feat_alt.index <= corte]
    pd.testing.assert_frame_equal(pasadas_base, pasadas_alt)


def test_u14_huecos_en_objetivo_descartan_fila_sin_relleno():
    registros = _generar_serie_controlada(90)
    # Quitar el minuto 60 (afecta el objetivo del minuto 45 para h=15).
    objetivo_hueco_ini = pd.Timestamp("2026-01-01T01:00:00Z")
    objetivo_hueco_fin = pd.Timestamp("2026-01-01T01:01:00Z")
    filtrados = [
        r for r in registros if not (objetivo_hueco_ini <= r["recibida_en"] < objetivo_hueco_fin)
    ]

    df_min = remuestrear_a_minutos(preparar_mediciones(filtrados))
    assert np.isnan(df_min.loc[pd.Timestamp("2026-01-01T01:01:00Z"), "temperatura_objetivo"])
    # Predictor sí puede rellenarse hasta 2 min hacia adelante, pero el objetivo NO.
    assert not np.isnan(df_min.loc[pd.Timestamp("2026-01-01T01:01:00Z"), "temperatura"])

    ds = construir_dataset_horizonte(df_min, horizonte_min=15)
    assert pd.Timestamp("2026-01-01T00:46:00Z") not in ds.index


def test_malla_regular_al_construir_dataset_con_minutos_ausentes():
    # Regresión de auditoría: si se omiten minutos en el DataFrame de entrada,
    # shift(-15) debe desplazar 15 minutos reales, nunca 15 filas.
    indice = pd.date_range("2026-01-01T00:00:00Z", periods=60, freq="1min")
    df = pd.DataFrame(
        {
            "temperatura": np.arange(60, dtype="float64"),
            "temperatura_objetivo": np.arange(60, dtype="float64"),
            "humedad": 50.0,
            "presion_hpa": 1013.0,
            "iluminacion": 300.0,
        },
        index=indice,
    )
    # Eliminar explícitamente el minuto 45 -> objetivo del minuto 30 para h=15 debe descartarse.
    irregular = df.drop(index=pd.Timestamp("2026-01-01T00:45:00Z"))
    ds = construir_dataset_horizonte(irregular, horizonte_min=15)
    assert pd.Timestamp("2026-01-01T00:30:00Z") not in ds.index
    # El minuto 31 tiene objetivo exacto en el minuto 46 (valor 46.0).
    assert ds.loc[pd.Timestamp("2026-01-01T00:31:00Z"), "objetivo_temp"] == 46.0


def test_regla_minimo_seis_muestras_por_minuto():
    inicio = pd.Timestamp("2026-01-01T00:00:00Z")
    # Solo 5 muestras en el primer minuto -> inválido (NaN).
    pocas = [
        {
            "recibida_en": inicio + pd.Timedelta(seconds=s * 5),
            "temperatura": 22.0,
            "humedad": 50.0,
            "presion_hpa": 1013.0,
            "iluminacion": 200,
        }
        for s in range(5)
    ]
    df_min = remuestrear_a_minutos(preparar_mediciones(pocas))
    assert np.isnan(df_min["temperatura_objetivo"].iloc[0])
