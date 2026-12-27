"""Paquete compartido de preparación de datos, características, modelos y evaluación.

Regla de dependencia (docs/10): este paquete NO debe importar `backend`.
"""

from .artefactos import (
    DIRECTORIO_ARTEFACTOS,
    ErrorArtefacto,
    calcular_sha256,
    cargar_artefacto,
    guardar_artefacto,
)
from .caracteristicas import (
    CONJUNTOS_VARIABLES,
    HORIZONTES_SOPORTADOS,
    VENTANA_HISTORIAL_MIN,
    construir_caracteristicas,
    construir_dataset_horizonte,
)
from .datos import (
    MIN_MUESTRAS_POR_MINUTO,
    RANGOS_VALIDOS,
    filtrar_exclusiones,
    preparar_mediciones,
    remuestrear_a_minutos,
)
from .evaluacion import (
    DivisionCronologica,
    calcular_mae,
    calcular_rmse,
    dividir_cronologicamente_con_purga,
    purgar_hasta,
)
from .modelos import (
    MIN_FILAS_ENTRENAMIENTO,
    MIN_FILAS_PRUEBA,
    ResultadoCandidato,
    ResultadoHorizonte,
    entrenar_y_seleccionar_horizonte,
    predecir_desde_fila,
)

__all__ = [
    "CONJUNTOS_VARIABLES",
    "DIRECTORIO_ARTEFACTOS",
    "DivisionCronologica",
    "ErrorArtefacto",
    "HORIZONTES_SOPORTADOS",
    "MIN_FILAS_ENTRENAMIENTO",
    "MIN_FILAS_PRUEBA",
    "MIN_MUESTRAS_POR_MINUTO",
    "RANGOS_VALIDOS",
    "ResultadoCandidato",
    "ResultadoHorizonte",
    "VENTANA_HISTORIAL_MIN",
    "calcular_mae",
    "calcular_rmse",
    "calcular_sha256",
    "cargar_artefacto",
    "construir_caracteristicas",
    "construir_dataset_horizonte",
    "dividir_cronologicamente_con_purga",
    "entrenar_y_seleccionar_horizonte",
    "filtrar_exclusiones",
    "guardar_artefacto",
    "predecir_desde_fila",
    "preparar_mediciones",
    "purgar_hasta",
    "remuestrear_a_minutos",
]
