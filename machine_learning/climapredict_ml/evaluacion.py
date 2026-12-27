"""División cronológica con purga y métricas MAE/RMSE (docs/08)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DivisionCronologica:
    """Bloques cronológicos purgados para evitar fuga temporal entre conjuntos."""

    entrenamiento: pd.DataFrame
    validacion: pd.DataFrame
    prueba: pd.DataFrame
    limite_validacion: pd.Timestamp
    limite_prueba: pd.Timestamp


def calcular_mae(y_real: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    """Error absoluto medio: media(|real - predicho|)."""
    real = np.asarray(y_real, dtype="float64")
    pred = np.asarray(y_pred, dtype="float64")
    if real.size == 0 or real.shape != pred.shape:
        raise ValueError("y_real e y_pred deben no estar vacíos y tener la misma forma.")
    return float(np.mean(np.abs(real - pred)))


def calcular_rmse(y_real: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    """Raíz del error cuadrático medio: sqrt(media((real - predicho)^2))."""
    real = np.asarray(y_real, dtype="float64")
    pred = np.asarray(y_pred, dtype="float64")
    if real.size == 0 or real.shape != pred.shape:
        raise ValueError("y_real e y_pred deben no estar vacíos y tener la misma forma.")
    return float(np.sqrt(np.mean(np.square(real - pred))))


def purgar_hasta(
    df: pd.DataFrame,
    horizonte_min: int,
    limite_exclusivo: pd.Timestamp,
) -> pd.DataFrame:
    """Elimina filas cuyo instante objetivo ``t + h`` alcance o supere ``limite_exclusivo``."""
    if df.empty:
        return df.copy()
    objetivo_en = df.index + pd.Timedelta(minutes=horizonte_min)
    return df.loc[objetivo_en < limite_exclusivo].copy()


def dividir_cronologicamente_con_purga(
    df: pd.DataFrame,
    horizonte_min: int,
    prop_entrenamiento: float = 0.70,
    prop_validacion: float = 0.15,
) -> DivisionCronologica:
    """Divide cronológicamente en 70/15/15 (configurable) aplicando purga por horizonte.

    Ninguna fila de entrenamiento tiene un objetivo ``t + h`` en validación,
    y ninguna fila de validación tiene un objetivo ``t + h`` en prueba.
    """
    if not (0.0 < prop_entrenamiento < 1.0 and 0.0 < prop_validacion < 1.0):
        raise ValueError("Las proporciones deben estar entre 0 y 1.")
    if prop_entrenamiento + prop_validacion >= 1.0:
        raise ValueError("La suma de proporciones de entrenamiento y validación debe ser < 1.")

    ordenado = df.sort_index()
    n = len(ordenado)
    if n < 3:
        raise ValueError("Se requieren al menos 3 filas para dividir en entrenamiento, validación y prueba.")

    idx_val = int(np.floor(n * prop_entrenamiento))
    idx_test = int(np.floor(n * (prop_entrenamiento + prop_validacion)))
    idx_val = max(1, min(idx_val, n - 2))
    idx_test = max(idx_val + 1, min(idx_test, n - 1))

    limite_validacion = ordenado.index[idx_val]
    limite_prueba = ordenado.index[idx_test]

    entrenamiento_bruto = ordenado.iloc[:idx_val]
    validacion_bruta = ordenado.iloc[idx_val:idx_test]
    prueba = ordenado.iloc[idx_test:].copy()

    entrenamiento = purgar_hasta(entrenamiento_bruto, horizonte_min, limite_validacion)
    validacion = purgar_hasta(validacion_bruta, horizonte_min, limite_prueba)

    return DivisionCronologica(
        entrenamiento=entrenamiento,
        validacion=validacion,
        prueba=prueba,
        limite_validacion=limite_validacion,
        limite_prueba=limite_prueba,
    )
