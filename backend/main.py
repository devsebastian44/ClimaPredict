"""Punto de entrada único del backend: `python -m backend.main` (docs/06)."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from backend.app import create_app
from backend.config import RAIZ_PROYECTO, ErrorConfiguracion, cargar_configuracion
from backend.db.conexion import PoolMySQL
from backend.db.repositorios import (
    RepositorioMediciones,
    RepositorioModelos,
    RepositorioPredicciones,
)
from backend.serial_io.lector import LectorSerial
from backend.servicios.estado import EstadoSistema
from backend.servicios.estadisticas import ServicioConsultas
from backend.servicios.ingesta import ServicioIngesta
from backend.servicios.predicciones import ServicioPredicciones


def configurar_logging(nivel: str) -> None:
    """Configura salida por consola y archivo rotativo `logs/backend.log` (1 MB × 3)."""
    directorio_logs: Path = RAIZ_PROYECTO / "logs"
    directorio_logs.mkdir(parents=True, exist_ok=True)
    ruta_log = directorio_logs / "backend.log"

    formato = logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s")

    raiz = logging.getLogger()
    raiz.setLevel(getattr(logging, nivel, logging.INFO))
    raiz.handlers.clear()

    consola = logging.StreamHandler()
    consola.setFormatter(formato)
    raiz.addHandler(consola)

    archivo = RotatingFileHandler(ruta_log, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    archivo.setFormatter(formato)
    raiz.addHandler(archivo)


def main() -> int:
    try:
        config = cargar_configuracion(exigir_password=False)
    except ErrorConfiguracion as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    configurar_logging(config.log_level)
    logger = logging.getLogger("climapredict.main")

    if not config.db_password:
        logger.warning(
            "DB_PASSWORD está vacía. Si MySQL requiere contraseña, configúrela en el archivo `.env`."
        )

    pool = PoolMySQL(config)
    repo_mediciones = RepositorioMediciones(pool)
    repo_modelos = RepositorioModelos(pool)
    repo_predicciones = RepositorioPredicciones(pool)

    estado = EstadoSistema()
    ingesta = ServicioIngesta(repo_mediciones, estado)
    consultas = ServicioConsultas(pool, repo_mediciones, estado)
    predicciones = ServicioPredicciones(
        repo_mediciones,
        repo_modelos,
        repo_predicciones,
        zona_horaria=config.zona_horaria,
        intervalo_s=config.prediccion_intervalo_s,
    )

    lector = LectorSerial(
        serial_port=config.serial_port,
        baudrate=config.serial_baudrate,
        al_recibir_linea=ingesta.procesar_linea,
        al_cambiar_conexion=estado.actualizar_serial,
    )

    app = create_app(config, consultas, predicciones)

    lector.iniciar()
    predicciones.iniciar()
    logger.info(
        "ClimaPredict backend escuchando en http://%s:%d/api/v1 (CORS=%s).",
        config.api_host,
        config.api_port,
        config.frontend_origin,
    )

    try:
        # use_reloader=False es obligatorio para no duplicar el proceso dueño del puerto serial.
        app.run(
            host=config.api_host,
            port=config.api_port,
            debug=False,
            threaded=True,
            use_reloader=False,
        )
    except KeyboardInterrupt:
        logger.info("Interrupción recibida; deteniendo hilos...")
    finally:
        lector.detener()
        predicciones.detener()
        logger.info("Backend detenido correctamente.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
