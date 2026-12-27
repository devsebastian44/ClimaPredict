"""Entrenamiento, selección por validación y predicción de modelos (docs/08)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Final

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from .caracteristicas import CONJUNTOS_VARIABLES
from .evaluacion import (
    calcular_mae,
    calcular_rmse,
    dividir_cronologicamente_con_purga,
    purgar_hasta,
)

# Mínimos operativos definidos en docs/08.
MIN_FILAS_ENTRENAMIENTO: Final[int] = 1000
MIN_FILAS_PRUEBA: Final[int] = 200

# Semilla fija para reproducibilidad.
RANDOM_STATE_DEFAULT: Final[int] = 42

# Rejilla pequeña de Random Forest según docs/08.
REJILLA_RF: Final[tuple[dict[str, Any], ...]] = (
    {"max_depth": 6, "min_samples_leaf": 5},
    {"max_depth": 12, "min_samples_leaf": 5},
    {"max_depth": 12, "min_samples_leaf": 10},
    {"max_depth": None, "min_samples_leaf": 10},
)


@dataclass
class ResultadoCandidato:
    """Resultado de evaluación de un candidato en un horizonte."""

    horizonte_min: int
    algoritmo: str
    conjunto_variables: str
    columnas: tuple[str, ...]
    hiperparametros: dict[str, Any]
    mae_validacion: float
    rmse_validacion: float
    mae_prueba: float | None = None
    rmse_prueba: float | None = None
    seleccionado: bool = False
    modelo_final: Any = None


@dataclass
class ResultadoHorizonte:
    """Resumen completo del entrenamiento y selección para un horizonte."""

    horizonte_min: int
    candidatos: list[ResultadoCandidato] = field(default_factory=list)
    seleccionado: ResultadoCandidato | None = None
    persistencia: ResultadoCandidato | None = None
    filas_entrenamiento: int = 0
    filas_validacion: int = 0
    filas_prueba: int = 0
    conjunto_adoptado: str = "A"


def _construir_estimador(
    algoritmo: str,
    hiperparametros: dict[str, Any],
    random_state: int,
) -> Any:
    if algoritmo == "regresion_lineal":
        return LinearRegression()
    if algoritmo == "random_forest":
        return RandomForestRegressor(
            n_estimators=100,
            random_state=random_state,
            n_jobs=-1,
            **hiperparametros,
        )
    raise ValueError(f"Algoritmo desconocido: {algoritmo}")


def _predecir_temperatura(
    modelo: Any,
    algoritmo: str,
    df: pd.DataFrame,
    columnas: tuple[str, ...],
) -> np.ndarray:
    temp_actual = df["temp_actual"].to_numpy(dtype="float64")
    if algoritmo == "persistencia":
        return temp_actual
    delta_pred = modelo.predict(df[list(columnas)])
    return temp_actual + np.asarray(delta_pred, dtype="float64")


def predecir_desde_fila(
    artefacto: dict[str, Any],
    fila_caracteristicas: pd.DataFrame,
) -> float:
    """Calcula la temperatura predicha ``T(t) + delta_pred`` a partir de una fila."""
    algoritmo = str(artefacto["algoritmo"])
    temp_actual = float(fila_caracteristicas["temp_actual"].iloc[0])
    if algoritmo == "persistencia":
        return temp_actual
    columnas = list(artefacto["columnas"])
    modelo = artefacto["modelo"]
    delta_pred = float(modelo.predict(fila_caracteristicas[columnas])[0])
    return temp_actual + delta_pred


def _evaluar_mejor_algoritmo_por_conjunto(
    entrenamiento: pd.DataFrame,
    validacion: pd.DataFrame,
    horizonte_min: int,
    conjunto: str,
    random_state: int,
) -> tuple[ResultadoCandidato, list[ResultadoCandidato]]:
    columnas = CONJUNTOS_VARIABLES[conjunto]
    y_val_real = validacion["objetivo_temp"].to_numpy(dtype="float64")
    y_train_delta = entrenamiento["objetivo_delta"].to_numpy(dtype="float64")
    x_train = entrenamiento[list(columnas)]

    candidatos_conjunto: list[ResultadoCandidato] = []

    # Regresión lineal
    rl = _construir_estimador("regresion_lineal", {}, random_state)
    rl.fit(x_train, y_train_delta)
    y_val_pred_rl = _predecir_temperatura(rl, "regresion_lineal", validacion, columnas)
    cand_rl = ResultadoCandidato(
        horizonte_min=horizonte_min,
        algoritmo="regresion_lineal",
        conjunto_variables=conjunto,
        columnas=columnas,
        hiperparametros={},
        mae_validacion=calcular_mae(y_val_real, y_val_pred_rl),
        rmse_validacion=calcular_rmse(y_val_real, y_val_pred_rl),
    )
    candidatos_conjunto.append(cand_rl)

    # Random Forest con rejilla pequeña (elige el mejor por MAE de validación)
    mejor_rf: ResultadoCandidato | None = None
    for params in REJILLA_RF:
        rf = _construir_estimador("random_forest", params, random_state)
        rf.fit(x_train, y_train_delta)
        y_val_pred_rf = _predecir_temperatura(rf, "random_forest", validacion, columnas)
        cand_rf = ResultadoCandidato(
            horizonte_min=horizonte_min,
            algoritmo="random_forest",
            conjunto_variables=conjunto,
            columnas=columnas,
            hiperparametros=dict(params),
            mae_validacion=calcular_mae(y_val_real, y_val_pred_rf),
            rmse_validacion=calcular_rmse(y_val_real, y_val_pred_rf),
        )
        if mejor_rf is None or cand_rf.mae_validacion < mejor_rf.mae_validacion:
            mejor_rf = cand_rf

    assert mejor_rf is not None
    candidatos_conjunto.append(mejor_rf)

    mejor_del_conjunto = min(candidatos_conjunto, key=lambda c: c.mae_validacion)
    return mejor_del_conjunto, candidatos_conjunto


def entrenar_y_seleccionar_horizonte(
    dataset: pd.DataFrame,
    horizonte_min: int,
    *,
    umbral_mejora_relativa: float = 0.02,
    random_state: int = RANDOM_STATE_DEFAULT,
    min_filas_entrenamiento: int = MIN_FILAS_ENTRENAMIENTO,
    min_filas_prueba: int = MIN_FILAS_PRUEBA,
) -> ResultadoHorizonte:
    """Ejecuta selección de variables, selección de modelo, reentrenamiento y prueba.

    Cumple todas las reglas de ``docs/08_ARQUITECTURA_MACHINE_LEARNING.md``:
    - División cronológica 70/15/15 con purga.
    - Comparación de conjuntos A–E sobre exactamente las mismas filas.
    - Adopción de un conjunto mayor que A solo si reduce el MAE >= 2 % (configurable).
    - Elección exclusivamente con validación; evaluación final única en prueba.
    - Si ningún modelo mejora a la persistencia en validación, se selecciona persistencia.
    """
    division = dividir_cronologicamente_con_purga(dataset, horizonte_min=horizonte_min)
    entrenamiento = division.entrenamiento
    validacion = division.validacion
    prueba = division.prueba

    if len(entrenamiento) < min_filas_entrenamiento:
        raise ValueError(
            f"Datos insuficientes para h={horizonte_min} min: {len(entrenamiento)} filas de "
            f"entrenamiento (mínimo requerido: {min_filas_entrenamiento})."
        )
    if len(validacion) == 0:
        raise ValueError(f"Bloque de validación vacío para h={horizonte_min} min tras la purga.")
    if len(prueba) < min_filas_prueba:
        raise ValueError(
            f"Datos insuficientes para h={horizonte_min} min: {len(prueba)} filas de prueba "
            f"(mínimo requerido: {min_filas_prueba})."
        )

    y_val_real = validacion["objetivo_temp"].to_numpy(dtype="float64")
    y_test_real = prueba["objetivo_temp"].to_numpy(dtype="float64")

    # 1. Baseline obligatorio: persistencia.
    y_val_pers = _predecir_temperatura(None, "persistencia", validacion, CONJUNTOS_VARIABLES["A"])
    y_test_pers = _predecir_temperatura(None, "persistencia", prueba, CONJUNTOS_VARIABLES["A"])
    persistencia = ResultadoCandidato(
        horizonte_min=horizonte_min,
        algoritmo="persistencia",
        conjunto_variables="A",
        columnas=CONJUNTOS_VARIABLES["A"],
        hiperparametros={},
        mae_validacion=calcular_mae(y_val_real, y_val_pers),
        rmse_validacion=calcular_rmse(y_val_real, y_val_pers),
        mae_prueba=calcular_mae(y_test_real, y_test_pers),
        rmse_prueba=calcular_rmse(y_test_real, y_test_pers),
    )

    # 2. Comparar conjuntos A–E sobre las mismas filas.
    todos_candidatos: list[ResultadoCandidato] = [persistencia]
    mejores_por_conjunto: dict[str, ResultadoCandidato] = {}
    for nombre_conjunto in ("A", "B", "C", "D", "E"):
        mejor_c, cands_c = _evaluar_mejor_algoritmo_por_conjunto(
            entrenamiento=entrenamiento,
            validacion=validacion,
            horizonte_min=horizonte_min,
            conjunto=nombre_conjunto,
            random_state=random_state,
        )
        mejores_por_conjunto[nombre_conjunto] = mejor_c
        todos_candidatos.extend(cands_c)

    mejor_a = mejores_por_conjunto["A"]
    conjunto_adoptado = "A"
    mejor_candidato = mejor_a

    # Adoptar un conjunto mayor que A solo si mejora el MAE al menos `umbral_mejora_relativa`.
    mejores_ampliados = [mejores_por_conjunto[c] for c in ("B", "C", "D", "E")]
    mejor_ampliado = min(mejores_ampliados, key=lambda c: c.mae_validacion)
    if mejor_a.mae_validacion > 0:
        mejora = (mejor_a.mae_validacion - mejor_ampliado.mae_validacion) / mejor_a.mae_validacion
        if mejora >= umbral_mejora_relativa:
            conjunto_adoptado = mejor_ampliado.conjunto_variables
            mejor_candidato = mejor_ampliado

    # 3. Verificar que supere a la persistencia en validación.
    if mejor_candidato.mae_validacion < persistencia.mae_validacion:
        seleccionado = mejor_candidato
    else:
        seleccionado = persistencia

    # 4. Reentrenar el seleccionado sobre entrenamiento + validación (purgado antes de prueba)
    #    y evaluar una única vez sobre el conjunto de prueba.
    if seleccionado.algoritmo != "persistencia":
        train_val_bruto = dataset.loc[dataset.index < division.limite_prueba]
        train_val = purgar_hasta(train_val_bruto, horizonte_min, division.limite_prueba)
        modelo_final = _construir_estimador(
            seleccionado.algoritmo,
            seleccionado.hiperparametros,
            random_state,
        )
        modelo_final.fit(
            train_val[list(seleccionado.columnas)],
            train_val["objetivo_delta"].to_numpy(dtype="float64"),
        )
        y_test_pred = _predecir_temperatura(
            modelo_final,
            seleccionado.algoritmo,
            prueba,
            seleccionado.columnas,
        )
        seleccionado.mae_prueba = calcular_mae(y_test_real, y_test_pred)
        seleccionado.rmse_prueba = calcular_rmse(y_test_real, y_test_pred)
        seleccionado.modelo_final = modelo_final
        filas_entreno_final = len(train_val)
    else:
        seleccionado.modelo_final = None
        filas_entreno_final = len(entrenamiento) + len(validacion)

    seleccionado.seleccionado = True

    return ResultadoHorizonte(
        horizonte_min=horizonte_min,
        candidatos=todos_candidatos,
        seleccionado=seleccionado,
        persistencia=persistencia,
        filas_entrenamiento=filas_entreno_final,
        filas_validacion=len(validacion),
        filas_prueba=len(prueba),
        conjunto_adoptado=conjunto_adoptado,
    )
