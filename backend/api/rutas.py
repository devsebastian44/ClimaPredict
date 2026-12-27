"""Rutas REST /api/v1 de ClimaPredict (docs/11_API_REST.md).

Regla de arquitectura (docs/10): este módulo NO importa `backend.db` directamente;
solo consume servicios.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import Blueprint, current_app, jsonify, request

from backend.servicios.estadisticas import ErrorParametro, ServicioConsultas
from backend.servicios.predicciones import ServicioPredicciones

api_v1 = Blueprint("api_v1", __name__, url_prefix="/api/v1")


def respuesta_error(codigo: str, mensaje: str, status: int) -> tuple[Any, int]:
    """Devuelve el formato estándar de error JSON de docs/11."""
    return jsonify({"error": {"codigo": codigo, "mensaje": mensaje}}), status


def _parsear_fecha_iso(nombre: str, valor: str | None) -> datetime | None:
    if valor is None or not valor.strip():
        return None
    texto = valor.strip()
    if texto.endswith("Z"):
        texto = f"{texto[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError as exc:
        raise ErrorParametro(
            "parametro_invalido",
            f"Parámetro '{nombre}' debe ser una fecha ISO 8601 válida con zona horaria.",
        ) from exc
    if dt.tzinfo is None:
        raise ErrorParametro(
            "parametro_invalido",
            f"Parámetro '{nombre}' debe incluir zona horaria (ej. 'Z' o '-05:00').",
        )
    return dt.astimezone(timezone.utc)


def _parsear_entero(nombre: str, valor: str | None, defecto: int) -> int:
    if valor is None or not valor.strip():
        return defecto
    try:
        return int(valor)
    except ValueError as exc:
        raise ErrorParametro(
            "parametro_invalido", f"Parámetro '{nombre}' debe ser un número entero."
        ) from exc


def _parsear_bool(nombre: str, valor: str | None, defecto: bool) -> bool:
    if valor is None or not valor.strip():
        return defecto
    normalizado = valor.strip().lower()
    if normalizado == "true":
        return True
    if normalizado == "false":
        return False
    raise ErrorParametro(
        "parametro_invalido", f"Parámetro '{nombre}' debe ser 'true' o 'false'."
    )


def _servicio_consultas() -> ServicioConsultas:
    return current_app.extensions["servicio_consultas"]


def _servicio_predicciones() -> ServicioPredicciones:
    return current_app.extensions["servicio_predicciones"]


@api_v1.get("/mediciones/actual")
def obtener_medicion_actual() -> Any:
    actual = _servicio_consultas().obtener_actual()
    if actual is None:
        return respuesta_error("sin_datos", "Aún no existen mediciones registradas.", 404)
    return jsonify(actual), 200


@api_v1.get("/mediciones")
def listar_mediciones() -> Any:
    desde = _parsear_fecha_iso("desde", request.args.get("desde"))
    hasta = _parsear_fecha_iso("hasta", request.args.get("hasta"))
    resolucion = request.args.get("resolucion", "cruda").strip()
    pagina = _parsear_entero("pagina", request.args.get("pagina"), 1)
    por_pagina = _parsear_entero("por_pagina", request.args.get("por_pagina"), 200)
    orden = request.args.get("orden", "asc").strip().lower()

    resultado = _servicio_consultas().listar_mediciones(
        desde=desde,
        hasta=hasta,
        resolucion=resolucion,
        pagina=pagina,
        por_pagina=por_pagina,
        orden=orden,
    )
    return jsonify(resultado), 200


@api_v1.get("/estadisticas")
def obtener_estadisticas() -> Any:
    desde = _parsear_fecha_iso("desde", request.args.get("desde"))
    hasta = _parsear_fecha_iso("hasta", request.args.get("hasta"))
    return jsonify(_servicio_consultas().obtener_estadisticas(desde=desde, hasta=hasta)), 200


@api_v1.get("/sistema/estado")
def obtener_estado_sistema() -> Any:
    return jsonify(_servicio_consultas().obtener_estado_sistema()), 200


@api_v1.get("/alertas/estado")
def obtener_estado_alerta() -> Any:
    estado = _servicio_consultas().obtener_estado_alerta()
    if estado is None:
        return respuesta_error("sin_datos", "Aún no existen alertas o mediciones registradas.", 404)
    return jsonify(estado), 200


@api_v1.get("/predicciones")
def obtener_predicciones() -> Any:
    return jsonify(_servicio_predicciones().obtener_predicciones_actuales()), 200


@api_v1.get("/predicciones/historial")
def obtener_historial_predicciones() -> Any:
    horizonte_raw = request.args.get("horizonte")
    if horizonte_raw is None or not horizonte_raw.strip():
        raise ErrorParametro(
            "parametro_invalido", "El parámetro obligatorio 'horizonte' debe ser 15, 30 o 60."
        )
    horizonte = _parsear_entero("horizonte", horizonte_raw, 0)
    desde = _parsear_fecha_iso("desde", request.args.get("desde"))
    hasta = _parsear_fecha_iso("hasta", request.args.get("hasta"))

    resultado = _servicio_predicciones().obtener_historial_comparado(
        horizonte_min=horizonte,
        desde=desde,
        hasta=hasta,
    )
    return jsonify(resultado), 200


@api_v1.get("/modelos/metricas")
def obtener_metricas_modelos() -> Any:
    solo_activos = _parsear_bool("solo_activos", request.args.get("solo_activos"), True)
    return jsonify(_servicio_predicciones().obtener_metricas_modelos(solo_activos=solo_activos)), 200
