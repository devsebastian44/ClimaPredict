"""Pruebas de integración de contrato HTTP de la API REST (docs/11 y docs/13: I-03, I-04)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app import create_app
from backend.config import Configuracion
from backend.db.conexion import ErrorBaseDatos
from backend.servicios.estado import EstadoSistema
from backend.servicios.estadisticas import ServicioConsultas
from backend.servicios.predicciones import ServicioPredicciones


class PoolFalso:
    def __init__(self, disponible: bool = True) -> None:
        self.disponible = disponible

    def verificar_conexion(self) -> bool:
        return self.disponible


class RepoMedicionesMemoria:
    def __init__(self) -> None:
        self.filas: list[dict] = []
        self.caido = False

    def obtener_ultima(self):
        if self.caido:
            raise ErrorBaseDatos("caída simulada")
        return self.filas[-1] if self.filas else None

    def listar_crudas(self, desde, hasta, pagina, por_pagina, orden):
        if self.caido:
            raise ErrorBaseDatos("caída simulada")
        return list(self.filas), len(self.filas)

    def listar_agregadas(self, desde, hasta, resolucion, pagina, por_pagina, orden):
        if self.caido:
            raise ErrorBaseDatos("caída simulada")
        return [
            {**f, "muestras": 12} for f in self.filas
        ], len(self.filas)

    def obtener_estadisticas(self, desde, hasta):
        if self.caido:
            raise ErrorBaseDatos("caída simulada")
        if not self.filas:
            return {
                "muestras": 0,
                "variables": {
                    k: {"min": None, "max": None, "media": None, "validas": 0}
                    for k in ("temperatura", "humedad", "presion_hpa", "iluminacion")
                },
                "alertas": {"normal": 0, "advertencia": 0, "critico": 0},
            }
        return {
            "muestras": len(self.filas),
            "variables": {
                "temperatura": {"min": 24.0, "max": 24.0, "media": 24.0, "validas": len(self.filas)},
                "humedad": {"min": 40.0, "max": 40.0, "media": 40.0, "validas": len(self.filas)},
                "presion_hpa": {"min": 1013.3, "max": 1013.3, "media": 1013.3, "validas": len(self.filas)},
                "iluminacion": {"min": 350, "max": 350, "media": 350.0, "validas": len(self.filas)},
            },
            "alertas": {"normal": len(self.filas), "advertencia": 0, "critico": 0},
        }

    def obtener_inicio_tramo_alerta(self, estado_actual, hasta):
        return self.filas[0]["recibida_en"] if self.filas else None

    def listar_para_entrenamiento(self, desde=None, hasta=None):
        return list(self.filas)


class RepoModelosMemoria:
    def listar_activos(self):
        return []

    def listar_ultimo_entrenamiento(self):
        return []


class RepoPrediccionesMemoria:
    def obtener_ultima_por_horizonte(self, horizonte_min):
        return None

    def listar_por_rango_objetivo(self, horizonte_min, desde, hasta):
        return []


def _crear_cliente(con_datos: bool = True, db_disponible: bool = True):
    cfg = Configuracion(frontend_origin="http://localhost:4321")
    pool = PoolFalso(disponible=db_disponible)
    repo_med = RepoMedicionesMemoria()
    repo_mod = RepoModelosMemoria()
    repo_pred = RepoPrediccionesMemoria()
    estado = EstadoSistema()

    if con_datos:
        ahora = datetime.now(timezone.utc)
        med = {
            "id": 1,
            "recibida_en": ahora - timedelta(seconds=2),
            "temperatura": 24.0,
            "humedad": 40.0,
            "presion_hpa": 1013.3,
            "iluminacion": 350,
            "estado_alerta": "normal",
            "buzzer_activo": False,
            "buzzer_silenciado": False,
        }
        repo_med.filas.append(med)
        estado.actualizar_medicion(med)
        estado.actualizar_serial(True, "COM3")

    if not db_disponible:
        repo_med.caido = True

    app = create_app(
        cfg,
        ServicioConsultas(pool, repo_med, estado),  # type: ignore[arg-type]
        ServicioPredicciones(repo_med, repo_mod, repo_pred),  # type: ignore[arg-type]
    )
    return app.test_client()


def test_i03_endpoints_con_datos_y_cors():
    cliente = _crear_cliente(con_datos=True)

    r_sis = cliente.get("/api/v1/sistema/estado", headers={"Origin": "http://localhost:4321"})
    assert r_sis.status_code == 200
    assert r_sis.headers.get("Access-Control-Allow-Origin") == "http://localhost:4321"
    cuerpo_sis = r_sis.get_json()
    assert cuerpo_sis["backend"] == "en_linea"
    assert cuerpo_sis["base_datos"] == "conectada"
    assert cuerpo_sis["arduino"]["estado"] == "en_linea"

    r_act = cliente.get("/api/v1/mediciones/actual")
    assert r_act.status_code == 200
    assert r_act.get_json()["vigente"] is True

    r_alerta = cliente.get("/api/v1/alertas/estado")
    assert r_alerta.status_code == 200
    assert r_alerta.get_json()["led"] == "verde"

    assert cliente.get("/api/v1/mediciones").status_code == 200
    assert cliente.get("/api/v1/estadisticas").status_code == 200

    r_pred = cliente.get("/api/v1/predicciones")
    assert r_pred.status_code == 200
    assert len(r_pred.get_json()["datos"]) == 3
    assert all(p["motivo"] == "sin_modelo" for p in r_pred.get_json()["datos"])

    r_met = cliente.get("/api/v1/modelos/metricas")
    assert r_met.status_code == 200
    assert r_met.get_json()["datos"] == []


def test_i03_endpoints_vacios_y_mysql_caido():
    vacio = _crear_cliente(con_datos=False)
    assert vacio.get("/api/v1/mediciones/actual").status_code == 404
    assert vacio.get("/api/v1/alertas/estado").status_code == 404
    assert vacio.get("/api/v1/estadisticas").get_json()["muestras"] == 0

    caido = _crear_cliente(con_datos=False, db_disponible=False)
    assert caido.get("/api/v1/sistema/estado").status_code == 200
    assert caido.get("/api/v1/sistema/estado").get_json()["base_datos"] == "desconectada"
    assert caido.get("/api/v1/mediciones/actual").status_code == 503


def test_i04_parametros_invalidos_metodo_y_ruta():
    cliente = _crear_cliente(con_datos=True)

    # Desde >= hasta
    r = cliente.get("/api/v1/mediciones?desde=2026-01-02T00:00:00Z&hasta=2026-01-01T00:00:00Z")
    assert r.status_code == 400
    assert r.get_json()["error"]["codigo"] == "parametro_invalido"

    # Rango demasiado amplio para resolución cruda (> 7 días)
    r_amp = cliente.get(
        "/api/v1/mediciones?resolucion=cruda&desde=2026-01-01T00:00:00Z&hasta=2026-01-20T00:00:00Z"
    )
    assert r_amp.status_code == 400
    assert r_amp.get_json()["error"]["codigo"] == "rango_demasiado_amplio"

    # Falta horizonte obligatorio
    assert cliente.get("/api/v1/predicciones/historial").status_code == 400
    assert cliente.get("/api/v1/predicciones/historial?horizonte=45").status_code == 400

    # Solo lectura
    assert cliente.post("/api/v1/mediciones").status_code == 405
    assert cliente.get("/api/v1/inexistente").status_code == 404
