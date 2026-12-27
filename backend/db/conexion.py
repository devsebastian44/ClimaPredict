"""Pool de conexiones MySQL con inicialización diferida y manejo seguro de errores."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from mysql.connector import Error as MySQLError
from mysql.connector import pooling

from backend.config import Configuracion

logger = logging.getLogger("climapredict.db")


class ErrorBaseDatos(RuntimeError):
    """Error operativo al comunicarse con MySQL."""


class PoolMySQL:
    """Administra un ``MySQLConnectionPool`` sin impedir el arranque si MySQL está caído."""

    def __init__(self, config: Configuracion) -> None:
        self._config = config
        self._pool: pooling.MySQLConnectionPool | None = None
        self._lock = threading.Lock()

    def _asegurar_pool(self) -> pooling.MySQLConnectionPool:
        if self._pool is not None:
            return self._pool
        with self._lock:
            if self._pool is None:
                try:
                    self._pool = pooling.MySQLConnectionPool(
                        pool_name="climapredict_pool",
                        pool_size=self._config.db_pool_size,
                        pool_reset_session=True,
                        host=self._config.db_host,
                        port=self._config.db_port,
                        database=self._config.db_name,
                        user=self._config.db_user,
                        password=self._config.db_password,
                        charset="utf8mb4",
                        collation="utf8mb4_unicode_ci",
                        time_zone="+00:00",
                        autocommit=False,
                        connection_timeout=5,
                    )
                except MySQLError as exc:
                    raise ErrorBaseDatos(f"No se pudo inicializar el pool MySQL: {exc}") from exc
            return self._pool

    @contextmanager
    def obtener_conexion(self) -> Iterator[Any]:
        """Entrega una conexión del pool y asegura su devolución."""
        pool = self._asegurar_pool()
        conexion = None
        try:
            conexion = pool.get_connection()
            yield conexion
        except MySQLError as exc:
            raise ErrorBaseDatos(f"Error de conexión o consulta MySQL: {exc}") from exc
        finally:
            if conexion is not None:
                try:
                    conexion.close()
                except Exception:
                    pass

    def verificar_conexion(self) -> bool:
        """Comprueba si MySQL responde a una consulta mínima."""
        try:
            with self.obtener_conexion() as conexion:
                cursor = conexion.cursor()
                try:
                    cursor.execute("SELECT 1")
                    cursor.fetchone()
                finally:
                    cursor.close()
            return True
        except ErrorBaseDatos as exc:
            logger.debug("Verificación MySQL fallida: %s", exc)
            return False
