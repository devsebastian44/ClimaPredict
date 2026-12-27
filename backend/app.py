"""Fábrica Flask de ClimaPredict: CORS restringido, errores JSON y registro de servicios."""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask, Response, request
from werkzeug.exceptions import HTTPException

from backend.api.rutas import api_v1, respuesta_error
from backend.config import Configuracion
from backend.db.conexion import ErrorBaseDatos
from backend.servicios.estadisticas import ErrorParametro, ServicioConsultas
from backend.servicios.predicciones import ServicioPredicciones

logger = logging.getLogger("climapredict.app")


def create_app(
    config: Configuracion,
    servicio_consultas: ServicioConsultas,
    servicio_predicciones: ServicioPredicciones,
) -> Flask:
    """Crea y configura la aplicación Flask de solo lectura."""
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    app.json.ensure_ascii = False
    app.extensions["servicio_consultas"] = servicio_consultas
    app.extensions["servicio_predicciones"] = servicio_predicciones

    app.register_blueprint(api_v1)

    origen_permitido = config.frontend_origin.rstrip("/")

    @app.after_request
    def agregar_cabeceras_cors(response: Response) -> Response:
        origen = request.headers.get("Origin", "").rstrip("/")
        if origen == origen_permitido:
            response.headers["Access-Control-Allow-Origin"] = origen_permitido
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    @app.errorhandler(ErrorParametro)
    def manejar_parametro_invalido(exc: ErrorParametro) -> Any:
        return respuesta_error(exc.codigo, exc.mensaje, 400)

    @app.errorhandler(ErrorBaseDatos)
    def manejar_base_datos(exc: ErrorBaseDatos) -> Any:
        logger.warning("Respuesta 503 por error de base de datos: %s", exc)
        return respuesta_error(
            "base_datos_no_disponible",
            "La base de datos MySQL no está disponible en este momento.",
            503,
        )

    @app.errorhandler(404)
    def manejar_no_encontrado(_exc: HTTPException) -> Any:
        return respuesta_error("no_encontrado", "La ruta solicitada no existe.", 404)

    @app.errorhandler(405)
    def manejar_metodo_no_permitido(_exc: HTTPException) -> Any:
        return respuesta_error(
            "metodo_no_permitido",
            "La API de ClimaPredict es de solo lectura (solo admite GET).",
            405,
        )

    @app.errorhandler(Exception)
    def manejar_error_interno(exc: Exception) -> Any:
        if isinstance(exc, HTTPException):
            return respuesta_error("error_http", exc.description or "Error HTTP.", exc.code or 500)
        logger.exception("Error interno no controlado en la API REST.")
        return respuesta_error(
            "error_interno",
            "Ocurrió un error interno al procesar la solicitud.",
            500,
        )

    return app
