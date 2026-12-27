"""Script de entrenamiento manual bajo demanda: `python -m machine_learning.entrenar`.

Carga datos reales desde MySQL, prepara características temporales, compara modelos
contra persistencia por horizonte (15, 30 y 60 min), guarda artefactos `.joblib`
con SHA-256, registra métricas en MySQL y activa los mejores modelos.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone

import sklearn

from backend.config import cargar_configuracion
from backend.db.conexion import PoolMySQL
from backend.db.repositorios import RepositorioMediciones, RepositorioModelos
from machine_learning.climapredict_ml import (
    HORIZONTES_SOPORTADOS,
    construir_dataset_horizonte,
    entrenar_y_seleccionar_horizonte,
    filtrar_exclusiones,
    guardar_artefacto,
    preparar_mediciones,
    remuestrear_a_minutos,
)

logger = logging.getLogger("climapredict.ml.entrenar")


def _parsear_iso_utc(valor: str) -> datetime:
    texto = valor.strip()
    if texto.endswith("Z"):
        texto = f"{texto[:-1]}+00:00"
    dt = datetime.fromisoformat(texto)
    if dt.tzinfo is None:
        raise argparse.ArgumentTypeError(f"La fecha '{valor}' debe incluir zona horaria.")
    return dt.astimezone(timezone.utc)


def _imprimir_tabla(resultados: list) -> None:
    encabezado = (
        f"{'Horizonte':>9} | {'Algoritmo':<17} | {'Conj':>4} | "
        f"{'MAE val':>8} | {'RMSE val':>8} | {'MAE test':>8} | {'RMSE test':>9} | {'Activo':<6}"
    )
    print("\n" + encabezado)
    print("-" * len(encabezado))
    for res in resultados:
        for cand in res.candidatos:
            mae_p = f"{cand.mae_prueba:.4f}" if cand.mae_prueba is not None else "   -    "
            rmse_p = f"{cand.rmse_prueba:.4f}" if cand.rmse_prueba is not None else "    -    "
            marca = "SÍ" if cand.seleccionado else ""
            print(
                f"{cand.horizonte_min:>6} m | {cand.algoritmo:<17} | {cand.conjunto_variables:>4} | "
                f"{cand.mae_validacion:>8.4f} | {cand.rmse_validacion:>8.4f} | {mae_p:>8} | {rmse_p:>9} | {marca:<6}"
            )
        print("-" * len(encabezado))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Entrena, evalúa y registra modelos predictivos de temperatura para ClimaPredict."
    )
    parser.add_argument(
        "--sin-activar",
        action="store_true",
        help="Solo evalúa y registra resultados sin activar modelos en la base de datos.",
    )
    parser.add_argument("--desde", type=_parsear_iso_utc, default=None, help="Inicio ISO 8601 con zona.")
    parser.add_argument("--hasta", type=_parsear_iso_utc, default=None, help="Fin ISO 8601 con zona.")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = cargar_configuracion()
    pool = PoolMySQL(config)
    repo_mediciones = RepositorioMediciones(pool)
    repo_modelos = RepositorioModelos(pool)

    logger.info("Cargando mediciones históricas desde MySQL...")
    registros = repo_mediciones.listar_para_entrenamiento(desde=args.desde, hasta=args.hasta)
    if not registros:
        logger.error("No existen mediciones en la base de datos para entrenar.")
        return 1

    df_crudo = preparar_mediciones(registros)
    df_crudo = filtrar_exclusiones(df_crudo, config.ml_exclusiones)
    if df_crudo.empty:
        logger.error("No quedan mediciones válidas tras aplicar filtros y exclusiones.")
        return 1

    datos_desde = df_crudo.index.min().to_pydatetime()
    datos_hasta = df_crudo.index.max().to_pydatetime()
    logger.info("Registros crudos válidos: %d (%s a %s)", len(df_crudo), datos_desde, datos_hasta)

    df_minutos = remuestrear_a_minutos(df_crudo)
    resultados = []
    for horizonte in HORIZONTES_SOPORTADOS:
        dataset = construir_dataset_horizonte(
            df_minutos,
            horizonte_min=horizonte,
            zona_horaria=config.zona_horaria,
            exigir_todas_variables=True,
        )
        logger.info("Horizonte %d min: %d filas útiles tras limpieza y ventanas.", horizonte, len(dataset))
        try:
            res = entrenar_y_seleccionar_horizonte(
                dataset,
                horizonte_min=horizonte,
                umbral_mejora_relativa=config.ml_umbral_mejora_relativa,
            )
            resultados.append(res)
        except ValueError as exc:
            logger.warning("Se omite el horizonte %d min: %s", horizonte, exc)

    if not resultados:
        logger.error(
            "Ningún horizonte cumplió el mínimo operativo de datos (1000 entrenamiento y 200 prueba). "
            "Continúe recolectando mediciones reales."
        )
        return 1

    _imprimir_tabla(resultados)

    ejecutado_en = datetime.now(timezone.utc)
    entrenamiento_id = repo_modelos.crear_entrenamiento(
        ejecutado_en=ejecutado_en,
        datos_desde=datos_desde,
        datos_hasta=datos_hasta,
        version_sklearn=sklearn.__version__,
    )

    etiqueta = ejecutado_en.strftime("%Y%m%dT%H%M%SZ")
    for res in resultados:
        id_seleccionado: int | None = None
        for cand in res.candidatos:
            ruta_str: str | None = None
            sha256: str | None = None
            if cand.seleccionado and cand.algoritmo != "persistencia" and cand.modelo_final is not None:
                ruta_artefacto, sha256 = guardar_artefacto(
                    modelo=cand.modelo_final,
                    algoritmo=cand.algoritmo,
                    horizonte_min=cand.horizonte_min,
                    conjunto_variables=cand.conjunto_variables,
                    columnas=cand.columnas,
                    zona_horaria=config.zona_horaria,
                    hiperparametros=cand.hiperparametros,
                    etiqueta=etiqueta,
                )
                ruta_str = str(ruta_artefacto)
            modelo_id = repo_modelos.registrar_modelo(
                entrenamiento_id=entrenamiento_id,
                horizonte_min=cand.horizonte_min,
                algoritmo=cand.algoritmo,
                conjunto_variables=cand.conjunto_variables,
                mae_validacion=cand.mae_validacion,
                rmse_validacion=cand.rmse_validacion,
                mae_prueba=cand.mae_prueba,
                rmse_prueba=cand.rmse_prueba,
                filas_entrenamiento=res.filas_entrenamiento,
                filas_prueba=res.filas_prueba,
                ruta_artefacto=ruta_str,
                sha256=sha256,
                activo=False,
            )
            if cand.seleccionado:
                id_seleccionado = modelo_id

        if not args.sin_activar and id_seleccionado is not None:
            repo_modelos.activar_modelo(horizonte_min=res.horizonte_min, modelo_id=id_seleccionado)
            logger.info("Activado modelo id=%d para horizonte %d min.", id_seleccionado, res.horizonte_min)

    logger.info("Entrenamiento id=%d finalizado correctamente.", entrenamiento_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
