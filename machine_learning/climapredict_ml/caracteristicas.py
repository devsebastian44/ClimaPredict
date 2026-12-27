"""Ingeniería de características temporales usando exclusivamente el pasado (docs/08)."""

from __future__ import annotations

from typing import Final

import numpy as np
import pandas as pd

# Horizontes de predicción soportados en minutos (estrategia directa).
HORIZONTES_SOPORTADOS: Final[tuple[int, ...]] = (15, 30, 60)

# Mínimo de minutos continuos de historial necesarios para generar características.
VENTANA_HISTORIAL_MIN: Final[int] = 30

# Conjuntos de variables evaluados en las mismas filas (docs/08).
COLUMNAS_BASE_A: Final[tuple[str, ...]] = (
    "temp_actual",
    "temp_lag_1",
    "temp_lag_5",
    "temp_lag_15",
    "temp_lag_30",
    "temp_cambio_5",
    "temp_cambio_15",
    "temp_media_15",
    "temp_std_15",
    "temp_media_30",
    "temp_std_30",
    "hora_sin",
    "hora_cos",
)

COLUMNAS_HUMEDAD: Final[tuple[str, ...]] = (
    "hum_actual",
    "hum_cambio_15",
    "hum_media_15",
)

COLUMNAS_PRESION: Final[tuple[str, ...]] = (
    "pres_actual",
    "pres_cambio_15",
    "pres_media_15",
)

COLUMNAS_ILUMINACION: Final[tuple[str, ...]] = (
    "ilum_actual",
    "ilum_cambio_15",
    "ilum_media_15",
)

CONJUNTOS_VARIABLES: Final[dict[str, tuple[str, ...]]] = {
    "A": COLUMNAS_BASE_A,
    "B": COLUMNAS_BASE_A + COLUMNAS_HUMEDAD,
    "C": COLUMNAS_BASE_A + COLUMNAS_PRESION,
    "D": COLUMNAS_BASE_A + COLUMNAS_ILUMINACION,
    "E": COLUMNAS_BASE_A + COLUMNAS_HUMEDAD + COLUMNAS_PRESION + COLUMNAS_ILUMINACION,
}


def construir_caracteristicas(
    df_minutos: pd.DataFrame,
    zona_horaria: str = "America/Guayaquil",
) -> pd.DataFrame:
    """Genera las características en cada minuto ``t`` usando solo información ``<= t``.

    Si cualquier dato posterior a ``t`` cambia, la fila correspondiente a ``t``
    permanece exactamente igual (garantía anti data leakage).
    """
    if df_minutos.empty:
        return pd.DataFrame(
            columns=list(CONJUNTOS_VARIABLES["E"]),
            index=pd.DatetimeIndex([], tz="UTC", name="instante"),
        )

    df = df_minutos.sort_index()
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    # Garantizar malla regular de 1 minuto para que shift/rolling representen minutos exactos.
    df = df.asfreq("1min")
    indice_utc = df.index

    temp = df["temperatura"].astype("float64")
    hum = df["humedad"].astype("float64")
    pres = df["presion_hpa"].astype("float64")
    ilum = df["iluminacion"].astype("float64")

    indice_local = indice_utc.tz_convert(zona_horaria)
    hora_decimal = (
        indice_local.hour.to_numpy(dtype="float64")
        + indice_local.minute.to_numpy(dtype="float64") / 60.0
    )
    angulo = 2.0 * np.pi * hora_decimal / 24.0

    caracteristicas = pd.DataFrame(index=indice_utc)
    caracteristicas.index.name = "instante"

    # Grupo temperatura
    caracteristicas["temp_actual"] = temp
    caracteristicas["temp_lag_1"] = temp.shift(1)
    caracteristicas["temp_lag_5"] = temp.shift(5)
    caracteristicas["temp_lag_15"] = temp.shift(15)
    caracteristicas["temp_lag_30"] = temp.shift(30)
    caracteristicas["temp_cambio_5"] = temp - temp.shift(5)
    caracteristicas["temp_cambio_15"] = temp - temp.shift(15)
    caracteristicas["temp_media_15"] = temp.rolling(window=15, min_periods=15).mean()
    caracteristicas["temp_std_15"] = temp.rolling(window=15, min_periods=15).std(ddof=0)
    caracteristicas["temp_media_30"] = temp.rolling(window=30, min_periods=30).mean()
    caracteristicas["temp_std_30"] = temp.rolling(window=30, min_periods=30).std(ddof=0)

    # Grupo tiempo cíclico (hora local)
    caracteristicas["hora_sin"] = np.sin(angulo)
    caracteristicas["hora_cos"] = np.cos(angulo)

    # Grupo humedad
    caracteristicas["hum_actual"] = hum
    caracteristicas["hum_cambio_15"] = hum - hum.shift(15)
    caracteristicas["hum_media_15"] = hum.rolling(window=15, min_periods=15).mean()

    # Grupo presión atmosférica
    caracteristicas["pres_actual"] = pres
    caracteristicas["pres_cambio_15"] = pres - pres.shift(15)
    caracteristicas["pres_media_15"] = pres.rolling(window=15, min_periods=15).mean()

    # Grupo iluminación relativa
    caracteristicas["ilum_actual"] = ilum
    caracteristicas["ilum_cambio_15"] = ilum - ilum.shift(15)
    caracteristicas["ilum_media_15"] = ilum.rolling(window=15, min_periods=15).mean()

    return caracteristicas


def construir_dataset_horizonte(
    df_minutos: pd.DataFrame,
    horizonte_min: int,
    zona_horaria: str = "America/Guayaquil",
    exigir_todas_variables: bool = True,
) -> pd.DataFrame:
    """Construye el dataset supervisado ``(características, objetivo)`` para un horizonte.

    El objetivo real ``objetivo_temp`` es ``T_real(t + h)`` SIN relleno.
    Los modelos entrenables predicen ``objetivo_delta = T_real(t + h) - T(t)``.
    Se descartan filas cuyo objetivo falte o cuya ventana histórica esté incompleta.
    """
    if horizonte_min not in HORIZONTES_SOPORTADOS:
        raise ValueError(
            f"Horizonte no soportado: {horizonte_min}. Use uno de {HORIZONTES_SOPORTADOS}."
        )

    caracteristicas = construir_caracteristicas(df_minutos, zona_horaria=zona_horaria)
    if caracteristicas.empty:
        return caracteristicas.assign(objetivo_temp=pd.Series(dtype="float64"), objetivo_delta=pd.Series(dtype="float64"))

    df = df_minutos.sort_index()
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    # Garantizar malla regular de 1 minuto para que shift(-horizonte_min) coincida con t + h.
    df = df.asfreq("1min")

    columna_objetivo = "temperatura_objetivo" if "temperatura_objetivo" in df.columns else "temperatura"
    # Desplazamiento exacto sobre malla regular de 1 minuto.
    objetivo_temp = df[columna_objetivo].shift(-horizonte_min)

    dataset = caracteristicas.copy()
    dataset["objetivo_temp"] = objetivo_temp
    dataset["objetivo_delta"] = objetivo_temp - dataset["temp_actual"]

    columnas_obligatorias = (
        list(CONJUNTOS_VARIABLES["E"])
        if exigir_todas_variables
        else list(CONJUNTOS_VARIABLES["A"])
    )
    columnas_obligatorias.extend(["objetivo_temp", "objetivo_delta"])

    dataset = dataset.dropna(subset=columnas_obligatorias)
    return dataset
