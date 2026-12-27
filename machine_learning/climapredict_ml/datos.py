"""Limpieza, filtrado de exclusiones y remuestreo a 1 minuto (docs/08)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Final

import numpy as np
import pandas as pd

# Rangos físicos válidos según docs/05 y docs/07.
RANGOS_VALIDOS: Final[dict[str, tuple[float, float]]] = {
    "temperatura": (-40.0, 80.0),
    "humedad": (0.0, 100.0),
    "presion_hpa": (300.0, 1100.0),
    "iluminacion": (0.0, 1023.0),
}

VARIABLES_AMBIENTALES: Final[tuple[str, ...]] = (
    "temperatura",
    "humedad",
    "presion_hpa",
    "iluminacion",
)

# Un minuto se considera válido para una variable con al menos 6 de 12 muestras esperadas.
MIN_MUESTRAS_POR_MINUTO: Final[int] = 6

# Límite máximo de relleno hacia adelante para predictores (nunca para el objetivo).
MAX_FFILL_MINUTOS: Final[int] = 2


def preparar_mediciones(
    registros: pd.DataFrame | Sequence[dict[str, object]],
) -> pd.DataFrame:
    """Normaliza registros crudos, ordena cronológicamente y descarta valores fuera de rango.

    Acepta un DataFrame o una lista de diccionarios provenientes de MySQL.
    Mantiene las marcas de tiempo en UTC y convierte valores decimales a float.
    """
    columnas_base = ["recibida_en", *VARIABLES_AMBIENTALES]
    if isinstance(registros, pd.DataFrame):
        df = registros.copy()
    else:
        df = pd.DataFrame(list(registros))

    if df.empty:
        return pd.DataFrame(columns=["id", "recibida_en", *VARIABLES_AMBIENTALES]).set_index(
            pd.DatetimeIndex([], tz="UTC", name="recibida_en")
        )

    for col in columnas_base:
        if col not in df.columns:
            df[col] = np.nan

    df["recibida_en"] = pd.to_datetime(df["recibida_en"], utc=True, errors="coerce")
    df = df.dropna(subset=["recibida_en"])

    for col in VARIABLES_AMBIENTALES:
        valores = pd.to_numeric(df[col], errors="coerce").astype("float64")
        minimo, maximo = RANGOS_VALIDOS[col]
        fuera_de_rango = (valores < minimo) | (valores > maximo) | ~np.isfinite(valores)
        valores = valores.mask(fuera_de_rango, np.nan)
        df[col] = valores

    df = df.sort_values("recibida_en").drop_duplicates(subset=["recibida_en"], keep="last")
    df = df.set_index("recibida_en")
    return df


def filtrar_exclusiones(
    df: pd.DataFrame,
    exclusiones: Sequence[tuple[datetime, datetime]] | None,
) -> pd.DataFrame:
    """Excluye intervalos de manipulación, pruebas con calor o traslados de la estación."""
    if df.empty or not exclusiones:
        return df

    mascara_mantener = pd.Series(True, index=df.index)
    for inicio, fin in exclusiones:
        ini_utc = pd.Timestamp(inicio)
        fin_utc = pd.Timestamp(fin)
        if ini_utc.tzinfo is None:
            ini_utc = ini_utc.tz_localize("UTC")
        else:
            ini_utc = ini_utc.tz_convert("UTC")
        if fin_utc.tzinfo is None:
            fin_utc = fin_utc.tz_localize("UTC")
        else:
            fin_utc = fin_utc.tz_convert("UTC")
        mascara_mantener &= ~((df.index >= ini_utc) & (df.index <= fin_utc))

    return df.loc[mascara_mantener].copy()


def remuestrear_a_minutos(
    df: pd.DataFrame,
    min_muestras: int = MIN_MUESTRAS_POR_MINUTO,
    max_ffill_minutos: int = MAX_FFILL_MINUTOS,
) -> pd.DataFrame:
    """Remuestrea mediciones crudas a intervalos de 1 minuto sin fuga de futuro.

    Usa ``closed='left', label='right'``: la fila ``t`` resume únicamente datos
    recibidos en ``[t - 1 min, t)``.

    Columnas devueltas:
    - ``temperatura``, ``humedad``, ``presion_hpa``, ``iluminacion``: predictores
      (con forward-fill máximo de 2 minutos).
    - ``temperatura_objetivo``: media real del minuto SIN relleno (para objetivos y
      comparación real contra predicho).
    - ``muestras_temperatura``: cantidad de lecturas válidas de temperatura en el minuto.
    - ``ultima_medicion_id``: ID de la última medición del minuto (si existe columna ``id``).
    """
    columnas_salida = [
        *VARIABLES_AMBIENTALES,
        "temperatura_objetivo",
        "muestras_temperatura",
        "ultima_medicion_id",
    ]
    if df.empty:
        return pd.DataFrame(
            columns=columnas_salida,
            index=pd.DatetimeIndex([], tz="UTC", name="instante"),
        )

    datos = df.sort_index()
    if datos.index.tz is None:
        datos.index = datos.index.tz_localize("UTC")

    resampler = datos.resample("1min", closed="left", label="right")
    medias = resampler[list(VARIABLES_AMBIENTALES)].mean()
    conteos = resampler[list(VARIABLES_AMBIENTALES)].count()

    # Solo se conserva la media si hay al menos `min_muestras` lecturas válidas en el minuto.
    resultado = pd.DataFrame(index=medias.index)
    resultado.index.name = "instante"

    for col in VARIABLES_AMBIENTALES:
        serie_valida = medias[col].where(conteos[col] >= min_muestras, np.nan)
        if col == "temperatura":
            # Objetivo real SIN forward-fill ni interpolación futura.
            resultado["temperatura_objetivo"] = serie_valida
            resultado["muestras_temperatura"] = conteos["temperatura"].astype("int64")
        # Predictores con relleno hacia adelante limitado a 2 minutos.
        resultado[col] = serie_valida.ffill(limit=max_ffill_minutos)

    if "id" in datos.columns:
        resultado["ultima_medicion_id"] = resampler["id"].last()
    else:
        resultado["ultima_medicion_id"] = np.nan

    return resultado
