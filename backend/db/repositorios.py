"""Repositorios SQL parametrizados para ClimaPredict (docs/06 y docs/07).

Solo este módulo contiene sentencias SQL. Todas las fechas se almacenan y leen en UTC.
Los valores ``Decimal`` devueltos por el conector se convierten explícitamente a ``float``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Final

from mysql.connector import Error as MySQLError

from .conexion import ErrorBaseDatos, PoolMySQL

# Mapeo índice 1..3 del ENUM('normal', 'advertencia', 'critico') para MAX(estado_alerta + 0).
INDICE_A_ESTADO_ALERTA: Final[dict[int, str]] = {
    1: "normal",
    2: "advertencia",
    3: "critico",
}

SEGUNDOS_POR_RESOLUCION: Final[dict[str, int]] = {
    "1m": 60,
    "5m": 300,
    "1h": 3600,
}


def _a_float_opcional(valor: Any) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return float(valor)
    return float(valor)


def _a_int_opcional(valor: Any) -> int | None:
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return int(round(float(valor)))
    return int(round(valor))


def _a_mysql_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _desde_mysql_utc(valor: datetime | None) -> datetime | None:
    if valor is None:
        return None
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _normalizar_fila_medicion(fila: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(fila["id"]) if "id" in fila and fila["id"] is not None else None,
        "recibida_en": _desde_mysql_utc(fila["recibida_en"]),
        "temperatura": _a_float_opcional(fila["temperatura"]),
        "humedad": _a_float_opcional(fila["humedad"]),
        "presion_hpa": _a_float_opcional(fila["presion_hpa"]),
        "iluminacion": _a_int_opcional(fila["iluminacion"]),
        "estado_alerta": str(fila["estado_alerta"]),
        "buzzer_activo": bool(fila["buzzer_activo"]),
        "buzzer_silenciado": bool(fila["buzzer_silenciado"]),
    }


class RepositorioMediciones:
    """Acceso a la tabla ``mediciones``."""

    def __init__(self, pool: PoolMySQL) -> None:
        self._pool = pool

    def insertar(self, medicion: dict[str, Any]) -> bool:
        """Inserta una medición en UTC.

        Devuelve ``True`` si se insertó o si ya existía (clave única ``recibida_en``).
        """
        sql = """
            INSERT INTO mediciones (
                recibida_en, temperatura, humedad, presion_hpa,
                iluminacion, estado_alerta, buzzer_activo, buzzer_silenciado
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            _a_mysql_utc(medicion["recibida_en"]),
            medicion["temperatura"],
            medicion["humedad"],
            medicion["presion_hpa"],
            medicion["iluminacion"],
            medicion["estado_alerta"],
            bool(medicion["buzzer_activo"]),
            bool(medicion["buzzer_silenciado"]),
        )
        try:
            with self._pool.obtener_conexion() as conexion:
                cursor = conexion.cursor()
                try:
                    cursor.execute(sql, params)
                    conexion.commit()
                    return True
                except MySQLError as exc:
                    conexion.rollback()
                    # 1062: Duplicate entry -> reintento idempotente, tratar como ya guardada.
                    if exc.errno == 1062:
                        return True
                    raise ErrorBaseDatos(f"Error al insertar medición: {exc}") from exc
                finally:
                    cursor.close()
        except ErrorBaseDatos:
            raise

    def obtener_ultima(self) -> dict[str, Any] | None:
        """Devuelve la medición más reciente almacenada o ``None``."""
        sql = """
            SELECT id, recibida_en, temperatura, humedad, presion_hpa,
                   iluminacion, estado_alerta, buzzer_activo, buzzer_silenciado
            FROM mediciones
            ORDER BY recibida_en DESC
            LIMIT 1
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql)
                fila = cursor.fetchone()
                return _normalizar_fila_medicion(fila) if fila else None
            finally:
                cursor.close()

    def listar_crudas(
        self,
        desde: datetime,
        hasta: datetime,
        pagina: int,
        por_pagina: int,
        orden: str,
    ) -> tuple[list[dict[str, Any]], int]:
        """Consulta mediciones crudas paginadas en el rango ``[desde, hasta]``."""
        direccion = "ASC" if orden == "asc" else "DESC"
        offset = (pagina - 1) * por_pagina
        params_rango = (_a_mysql_utc(desde), _a_mysql_utc(hasta))

        sql_total = """
            SELECT COUNT(*) AS total
            FROM mediciones
            WHERE recibida_en >= %s AND recibida_en <= %s
        """
        sql_filas = f"""
            SELECT id, recibida_en, temperatura, humedad, presion_hpa,
                   iluminacion, estado_alerta, buzzer_activo, buzzer_silenciado
            FROM mediciones
            WHERE recibida_en >= %s AND recibida_en <= %s
            ORDER BY recibida_en {direccion}
            LIMIT %s OFFSET %s
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql_total, params_rango)
                total = int(cursor.fetchone()["total"])

                cursor.execute(sql_filas, (*params_rango, por_pagina, offset))
                filas = [_normalizar_fila_medicion(f) for f in cursor.fetchall()]
                return filas, total
            finally:
                cursor.close()

    def listar_agregadas(
        self,
        desde: datetime,
        hasta: datetime,
        resolucion: str,
        pagina: int,
        por_pagina: int,
        orden: str,
    ) -> tuple[list[dict[str, Any]], int]:
        """Consulta series agregadas en intervalos ``1m``, ``5m`` o ``1h`` (docs/07 y docs/11)."""
        if resolucion not in SEGUNDOS_POR_RESOLUCION:
            raise ValueError(f"Resolución no soportada: {resolucion}")

        paso = SEGUNDOS_POR_RESOLUCION[resolucion]
        direccion = "ASC" if orden == "asc" else "DESC"
        offset = (pagina - 1) * por_pagina
        params_rango = (_a_mysql_utc(desde), _a_mysql_utc(hasta))

        # MAX(estado_alerta + 0) devuelve el índice numérico más severo del ENUM (docs/07).
        # TIMESTAMPDIFF contra época UTC evita desfases por time_zone de sesión en MySQL.
        sql_total = """
            SELECT COUNT(DISTINCT FLOOR(TIMESTAMPDIFF(SECOND, '1970-01-01 00:00:00', recibida_en) / %s)) AS total
            FROM mediciones
            WHERE recibida_en >= %s AND recibida_en <= %s
        """
        sql_filas = f"""
            SELECT
                FLOOR(TIMESTAMPDIFF(SECOND, '1970-01-01 00:00:00', recibida_en) / %s) * %s AS cubo_epoch,
                AVG(temperatura) AS temperatura,
                AVG(humedad) AS humedad,
                AVG(presion_hpa) AS presion_hpa,
                AVG(iluminacion) AS iluminacion,
                MAX(estado_alerta + 0) AS estado_idx,
                MAX(buzzer_activo) AS buzzer_activo,
                MAX(buzzer_silenciado) AS buzzer_silenciado,
                COUNT(*) AS muestras
            FROM mediciones
            WHERE recibida_en >= %s AND recibida_en <= %s
            GROUP BY cubo_epoch
            ORDER BY cubo_epoch {direccion}
            LIMIT %s OFFSET %s
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql_total, (paso, *params_rango))
                total = int(cursor.fetchone()["total"])

                cursor.execute(sql_filas, (paso, paso, *params_rango, por_pagina, offset))
                filas: list[dict[str, Any]] = []
                for f in cursor.fetchall():
                    epoch = float(f["cubo_epoch"])
                    filas.append(
                        {
                            "recibida_en": datetime.fromtimestamp(epoch, tz=timezone.utc),
                            "temperatura": (
                                round(_a_float_opcional(f["temperatura"]), 2)
                                if f["temperatura"] is not None
                                else None
                            ),
                            "humedad": (
                                round(_a_float_opcional(f["humedad"]), 2)
                                if f["humedad"] is not None
                                else None
                            ),
                            "presion_hpa": (
                                round(_a_float_opcional(f["presion_hpa"]), 2)
                                if f["presion_hpa"] is not None
                                else None
                            ),
                            "iluminacion": (
                                round(_a_float_opcional(f["iluminacion"]), 1)
                                if f["iluminacion"] is not None
                                else None
                            ),
                            "estado_alerta": INDICE_A_ESTADO_ALERTA.get(int(f["estado_idx"]), "normal"),
                            "buzzer_activo": bool(f["buzzer_activo"]),
                            "buzzer_silenciado": bool(f["buzzer_silenciado"]),
                            "muestras": int(f["muestras"]),
                        }
                    )
                return filas, total
            finally:
                cursor.close()

    def obtener_estadisticas(self, desde: datetime, hasta: datetime) -> dict[str, Any]:
        """Calcula min, max, media y válidas por variable más conteo de estados."""
        sql = """
            SELECT
                COUNT(*) AS muestras,
                MIN(temperatura) AS temp_min, MAX(temperatura) AS temp_max,
                AVG(temperatura) AS temp_media, COUNT(temperatura) AS temp_validas,
                MIN(humedad) AS hum_min, MAX(humedad) AS hum_max,
                AVG(humedad) AS hum_media, COUNT(humedad) AS hum_validas,
                MIN(presion_hpa) AS pres_min, MAX(presion_hpa) AS pres_max,
                AVG(presion_hpa) AS pres_media, COUNT(presion_hpa) AS pres_validas,
                MIN(iluminacion) AS ilum_min, MAX(iluminacion) AS ilum_max,
                AVG(iluminacion) AS ilum_media, COUNT(iluminacion) AS ilum_validas,
                SUM(estado_alerta = 'normal') AS cnt_normal,
                SUM(estado_alerta = 'advertencia') AS cnt_advertencia,
                SUM(estado_alerta = 'critico') AS cnt_critico
            FROM mediciones
            WHERE recibida_en >= %s AND recibida_en <= %s
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql, (_a_mysql_utc(desde), _a_mysql_utc(hasta)))
                f = cursor.fetchone()
                muestras = int(f["muestras"] or 0)

                def _bloque(prefijo: str, es_entero: bool = False) -> dict[str, Any]:
                    if int(f[f"{prefijo}_validas"] or 0) == 0:
                        return {"min": None, "max": None, "media": None, "validas": 0}
                    if es_entero:
                        return {
                            "min": _a_int_opcional(f[f"{prefijo}_min"]),
                            "max": _a_int_opcional(f[f"{prefijo}_max"]),
                            "media": round(float(_a_float_opcional(f[f"{prefijo}_media"])), 1),
                            "validas": int(f[f"{prefijo}_validas"]),
                        }
                    return {
                        "min": round(float(_a_float_opcional(f[f"{prefijo}_min"])), 2),
                        "max": round(float(_a_float_opcional(f[f"{prefijo}_max"])), 2),
                        "media": round(float(_a_float_opcional(f[f"{prefijo}_media"])), 2),
                        "validas": int(f[f"{prefijo}_validas"]),
                    }

                return {
                    "muestras": muestras,
                    "variables": {
                        "temperatura": _bloque("temp"),
                        "humedad": _bloque("hum"),
                        "presion_hpa": _bloque("pres"),
                        "iluminacion": _bloque("ilum", es_entero=True),
                    },
                    "alertas": {
                        "normal": int(f["cnt_normal"] or 0),
                        "advertencia": int(f["cnt_advertencia"] or 0),
                        "critico": int(f["cnt_critico"] or 0),
                    },
                }
            finally:
                cursor.close()

    def obtener_inicio_tramo_alerta(self, estado_actual: str, hasta: datetime) -> datetime | None:
        """Busca hacia atrás hasta 24 h el inicio continuo del nivel ``estado_actual``."""
        limite = hasta - timedelta(hours=24)
        # Busca la última fila con estado DISTINTO al actual en las últimas 24 h.
        sql_cambio = """
            SELECT recibida_en
            FROM mediciones
            WHERE recibida_en >= %s AND recibida_en <= %s AND estado_alerta <> %s
            ORDER BY recibida_en DESC
            LIMIT 1
        """
        sql_inicio = """
            SELECT recibida_en
            FROM mediciones
            WHERE recibida_en > %s AND recibida_en <= %s AND estado_alerta = %s
            ORDER BY recibida_en ASC
            LIMIT 1
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql_cambio, (_a_mysql_utc(limite), _a_mysql_utc(hasta), estado_actual))
                cambio = cursor.fetchone()
                corte = cambio["recibida_en"] if cambio else _a_mysql_utc(limite)
                if cambio:
                    cursor.execute(sql_inicio, (corte, _a_mysql_utc(hasta), estado_actual))
                else:
                    cursor.execute(
                        """
                        SELECT recibida_en
                        FROM mediciones
                        WHERE recibida_en >= %s AND recibida_en <= %s AND estado_alerta = %s
                        ORDER BY recibida_en ASC
                        LIMIT 1
                        """,
                        (corte, _a_mysql_utc(hasta), estado_actual),
                    )
                fila = cursor.fetchone()
                return _desde_mysql_utc(fila["recibida_en"]) if fila else None
            finally:
                cursor.close()

    def listar_para_entrenamiento(
        self,
        desde: datetime | None = None,
        hasta: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Obtiene mediciones en orden cronológico ascendente para entrenamiento o inferencia."""
        condiciones: list[str] = []
        params: list[Any] = []
        if desde is not None:
            condiciones.append("recibida_en >= %s")
            params.append(_a_mysql_utc(desde))
        if hasta is not None:
            condiciones.append("recibida_en <= %s")
            params.append(_a_mysql_utc(hasta))

        where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        sql = f"""
            SELECT id, recibida_en, temperatura, humedad, presion_hpa,
                   iluminacion, estado_alerta, buzzer_activo, buzzer_silenciado
            FROM mediciones
            {where}
            ORDER BY recibida_en ASC
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql, tuple(params))
                return [_normalizar_fila_medicion(f) for f in cursor.fetchall()]
            finally:
                cursor.close()


class RepositorioModelos:
    """Acceso a las tablas ``entrenamientos`` y ``modelos``."""

    def __init__(self, pool: PoolMySQL) -> None:
        self._pool = pool

    def crear_entrenamiento(
        self,
        *,
        ejecutado_en: datetime,
        datos_desde: datetime,
        datos_hasta: datetime,
        version_sklearn: str,
    ) -> int:
        sql = """
            INSERT INTO entrenamientos (ejecutado_en, datos_desde, datos_hasta, version_sklearn)
            VALUES (%s, %s, %s, %s)
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor()
            try:
                cursor.execute(
                    sql,
                    (
                        _a_mysql_utc(ejecutado_en),
                        _a_mysql_utc(datos_desde),
                        _a_mysql_utc(datos_hasta),
                        version_sklearn,
                    ),
                )
                conexion.commit()
                return int(cursor.lastrowid)
            except MySQLError as exc:
                conexion.rollback()
                raise ErrorBaseDatos(f"Error al crear entrenamiento: {exc}") from exc
            finally:
                cursor.close()

    def registrar_modelo(
        self,
        *,
        entrenamiento_id: int,
        horizonte_min: int,
        algoritmo: str,
        conjunto_variables: str,
        mae_validacion: float,
        rmse_validacion: float,
        mae_prueba: float | None,
        rmse_prueba: float | None,
        filas_entrenamiento: int,
        filas_prueba: int,
        ruta_artefacto: str | None,
        sha256: str | None,
        activo: bool = False,
    ) -> int:
        sql = """
            INSERT INTO modelos (
                entrenamiento_id, horizonte_min, algoritmo, conjunto_variables,
                mae_validacion, rmse_validacion, mae_prueba, rmse_prueba,
                filas_entrenamiento, filas_prueba, ruta_artefacto, sha256, activo
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor()
            try:
                cursor.execute(
                    sql,
                    (
                        entrenamiento_id,
                        horizonte_min,
                        algoritmo,
                        conjunto_variables,
                        mae_validacion,
                        rmse_validacion,
                        mae_prueba,
                        rmse_prueba,
                        filas_entrenamiento,
                        filas_prueba,
                        ruta_artefacto,
                        sha256,
                        activo,
                    ),
                )
                conexion.commit()
                return int(cursor.lastrowid)
            except MySQLError as exc:
                conexion.rollback()
                raise ErrorBaseDatos(f"Error al registrar modelo: {exc}") from exc
            finally:
                cursor.close()

    def activar_modelo(self, horizonte_min: int, modelo_id: int) -> None:
        """Desactiva el modelo anterior del horizonte y activa el nuevo en una transacción."""
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor()
            try:
                cursor.execute(
                    "UPDATE modelos SET activo = FALSE WHERE horizonte_min = %s AND activo = TRUE",
                    (horizonte_min,),
                )
                cursor.execute(
                    "UPDATE modelos SET activo = TRUE WHERE id = %s AND horizonte_min = %s",
                    (modelo_id, horizonte_min),
                )
                if cursor.rowcount == 0:
                    raise ErrorBaseDatos(
                        f"No existe el modelo id={modelo_id} para horizonte {horizonte_min} min."
                    )
                conexion.commit()
            except MySQLError as exc:
                conexion.rollback()
                raise ErrorBaseDatos(f"Error al activar modelo: {exc}") from exc
            finally:
                cursor.close()

    def listar_activos(self) -> list[dict[str, Any]]:
        """Devuelve los modelos actualmente activos (máximo uno por horizonte)."""
        sql = """
            SELECT m.id, m.entrenamiento_id, m.horizonte_min, m.algoritmo,
                   m.conjunto_variables, m.mae_validacion, m.rmse_validacion,
                   m.mae_prueba, m.rmse_prueba, m.filas_entrenamiento, m.filas_prueba,
                   m.ruta_artefacto, m.sha256, m.activo, e.ejecutado_en AS entrenado_en
            FROM modelos m
            INNER JOIN entrenamientos e ON e.id = m.entrenamiento_id
            WHERE m.activo = TRUE
            ORDER BY m.horizonte_min ASC
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql)
                return [self._normalizar_modelo(f) for f in cursor.fetchall()]
            finally:
                cursor.close()

    def listar_ultimo_entrenamiento(self) -> list[dict[str, Any]]:
        """Devuelve todos los modelos candidatos registrados en el último entrenamiento."""
        sql = """
            SELECT m.id, m.entrenamiento_id, m.horizonte_min, m.algoritmo,
                   m.conjunto_variables, m.mae_validacion, m.rmse_validacion,
                   m.mae_prueba, m.rmse_prueba, m.filas_entrenamiento, m.filas_prueba,
                   m.ruta_artefacto, m.sha256, m.activo, e.ejecutado_en AS entrenado_en
            FROM modelos m
            INNER JOIN entrenamientos e ON e.id = m.entrenamiento_id
            WHERE m.entrenamiento_id = (SELECT MAX(id) FROM entrenamientos)
            ORDER BY m.horizonte_min ASC, m.mae_validacion ASC
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql)
                return [self._normalizar_modelo(f) for f in cursor.fetchall()]
            finally:
                cursor.close()

    @staticmethod
    def _normalizar_modelo(fila: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": int(fila["id"]),
            "entrenamiento_id": int(fila["entrenamiento_id"]),
            "horizonte_min": int(fila["horizonte_min"]),
            "algoritmo": str(fila["algoritmo"]),
            "conjunto_variables": str(fila["conjunto_variables"]),
            "mae_validacion": float(fila["mae_validacion"]),
            "rmse_validacion": float(fila["rmse_validacion"]),
            "mae_prueba": float(fila["mae_prueba"]) if fila["mae_prueba"] is not None else None,
            "rmse_prueba": float(fila["rmse_prueba"]) if fila["rmse_prueba"] is not None else None,
            "filas_entrenamiento": int(fila["filas_entrenamiento"]),
            "filas_prueba": int(fila["filas_prueba"]),
            "ruta_artefacto": str(fila["ruta_artefacto"]) if fila["ruta_artefacto"] else None,
            "sha256": str(fila["sha256"]) if fila["sha256"] else None,
            "activo": bool(fila["activo"]),
            "entrenado_en": _desde_mysql_utc(fila["entrenado_en"]),
        }


class RepositorioPredicciones:
    """Acceso a la tabla ``predicciones``."""

    def __init__(self, pool: PoolMySQL) -> None:
        self._pool = pool

    def guardar(self, medicion_id: int, modelo_id: int, valor_predicho: float) -> None:
        sql = """
            INSERT INTO predicciones (medicion_id, modelo_id, valor_predicho)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE valor_predicho = VALUES(valor_predicho)
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor()
            try:
                cursor.execute(sql, (medicion_id, modelo_id, round(float(valor_predicho), 2)))
                conexion.commit()
            except MySQLError as exc:
                conexion.rollback()
                raise ErrorBaseDatos(f"Error al guardar predicción: {exc}") from exc
            finally:
                cursor.close()

    def obtener_ultima_por_horizonte(self, horizonte_min: int) -> dict[str, Any] | None:
        sql = """
            SELECT p.medicion_id, p.modelo_id, p.valor_predicho,
                   med.recibida_en AS medicion_en,
                   mo.horizonte_min, mo.algoritmo
            FROM predicciones p
            INNER JOIN mediciones med ON med.id = p.medicion_id
            INNER JOIN modelos mo ON mo.id = p.modelo_id
            WHERE mo.horizonte_min = %s AND mo.activo = TRUE
            ORDER BY med.recibida_en DESC
            LIMIT 1
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql, (horizonte_min,))
                fila = cursor.fetchone()
                if not fila:
                    return None
                return {
                    "medicion_id": int(fila["medicion_id"]),
                    "modelo_id": int(fila["modelo_id"]),
                    "valor_predicho": _a_float_opcional(fila["valor_predicho"]),
                    "medicion_en": _desde_mysql_utc(fila["medicion_en"]),
                    "horizonte_min": int(fila["horizonte_min"]),
                    "algoritmo": str(fila["algoritmo"]),
                }
            finally:
                cursor.close()

    def listar_por_rango_objetivo(
        self,
        horizonte_min: int,
        desde_objetivo: datetime,
        hasta_objetivo: datetime,
    ) -> list[dict[str, Any]]:
        """Obtiene predicciones cuyo instante objetivo cae en ``[desde_objetivo, hasta_objetivo]``."""
        # Origen = final del minuto que contiene `medicion_en`; objetivo = origen + horizonte_min.
        # Con un margen de 1 minuto aseguramos traer todos los candidatos y filtrar con exactitud.
        desde_med = desde_objetivo - timedelta(minutes=horizonte_min + 1)
        hasta_med = hasta_objetivo - timedelta(minutes=horizonte_min - 1)
        sql = """
            SELECT p.medicion_id, p.modelo_id, p.valor_predicho,
                   med.recibida_en AS medicion_en,
                   mo.horizonte_min
            FROM predicciones p
            INNER JOIN mediciones med ON med.id = p.medicion_id
            INNER JOIN modelos mo ON mo.id = p.modelo_id
            WHERE mo.horizonte_min = %s
              AND med.recibida_en >= %s AND med.recibida_en <= %s
            ORDER BY med.recibida_en ASC
        """
        with self._pool.obtener_conexion() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                cursor.execute(sql, (horizonte_min, _a_mysql_utc(desde_med), _a_mysql_utc(hasta_med)))
                return [
                    {
                        "medicion_id": int(f["medicion_id"]),
                        "modelo_id": int(f["modelo_id"]),
                        "valor_predicho": _a_float_opcional(f["valor_predicho"]),
                        "medicion_en": _desde_mysql_utc(f["medicion_en"]),
                        "horizonte_min": int(f["horizonte_min"]),
                    }
                    for f in cursor.fetchall()
                ]
            finally:
                cursor.close()
