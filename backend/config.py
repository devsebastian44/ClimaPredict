"""Carga y validación de variables de entorno del backend y ML (docs/06 y docs/14)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


class ErrorConfiguracion(ValueError):
    """Error producido cuando falta o es inválida una variable de entorno."""


@dataclass(frozen=True)
class Configuracion:
    """Configuración inmutable del sistema cargada desde variables de entorno."""

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "climapredict"
    db_user: str = "climapredict"
    db_password: str = ""
    db_pool_size: int = 5

    serial_port: str = "auto"
    serial_baudrate: int = 115200

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    frontend_origin: str = "http://localhost:4321"

    zona_horaria: str = "America/Guayaquil"
    log_level: str = "INFO"
    prediccion_intervalo_s: int = 60

    ml_exclusiones: tuple[tuple[datetime, datetime], ...] = field(default_factory=tuple)
    ml_umbral_mejora_relativa: float = 0.02


def _leer_entero(env: Mapping[str, str], clave: str, defecto: int, minimo: int, maximo: int) -> int:
    bruto = env.get(clave, str(defecto)).strip()
    try:
        valor = int(bruto)
    except ValueError as exc:
        raise ErrorConfiguracion(f"La variable {clave} debe ser un número entero (valor: '{bruto}').") from exc
    if not (minimo <= valor <= maximo):
        raise ErrorConfiguracion(
            f"La variable {clave} debe estar entre {minimo} y {maximo} (valor: {valor})."
        )
    return valor


def _leer_float(env: Mapping[str, str], clave: str, defecto: float, minimo: float, maximo: float) -> float:
    bruto = env.get(clave, str(defecto)).strip()
    try:
        valor = float(bruto)
    except ValueError as exc:
        raise ErrorConfiguracion(f"La variable {clave} debe ser un número decimal (valor: '{bruto}').") from exc
    if not (minimo <= valor <= maximo):
        raise ErrorConfiguracion(
            f"La variable {clave} debe estar entre {minimo} y {maximo} (valor: {valor})."
        )
    return valor


def _parsear_exclusiones(texto: str) -> tuple[tuple[datetime, datetime], ...]:
    limpio = texto.strip()
    if not limpio:
        return ()

    intervalos: list[tuple[datetime, datetime]] = []
    for item in limpio.split(","):
        pedazo = item.strip()
        if not pedazo:
            continue
        if "/" not in pedazo:
            raise ErrorConfiguracion(
                f"Intervalo ML_EXCLUSIONES inválido ('{pedazo}'): use el formato 'inicio/fin'."
            )
        ini_txt, fin_txt = pedazo.split("/", 1)
        try:
            ini = datetime.fromisoformat(ini_txt.strip().replace("Z", "+00:00"))
            fin = datetime.fromisoformat(fin_txt.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise ErrorConfiguracion(
                f"Fecha ISO 8601 inválida en ML_EXCLUSIONES ('{pedazo}')."
            ) from exc
        if ini.tzinfo is None or fin.tzinfo is None:
            raise ErrorConfiguracion(
                f"Las fechas en ML_EXCLUSIONES deben incluir zona horaria ('{pedazo}')."
            )
        ini_utc = ini.astimezone(timezone.utc)
        fin_utc = fin.astimezone(timezone.utc)
        if ini_utc >= fin_utc:
            raise ErrorConfiguracion(
                f"El inicio debe ser anterior al fin en ML_EXCLUSIONES ('{pedazo}')."
            )
        intervalos.append((ini_utc, fin_utc))

    return tuple(intervalos)


def cargar_configuracion(
    env: Mapping[str, str] | None = None,
    *,
    cargar_dotenv: bool = True,
    exigir_password: bool = False,
) -> Configuracion:
    """Lee, valida y devuelve la configuración de ClimaPredict.

    Falla con un mensaje descriptivo si alguna variable no cumple su contrato.
    """
    if env is None:
        if cargar_dotenv:
            load_dotenv(RAIZ_PROYECTO / ".env")
        fuente: Mapping[str, str] = os.environ
    else:
        fuente = env

    db_host = fuente.get("DB_HOST", "127.0.0.1").strip()
    if not db_host:
        raise ErrorConfiguracion("La variable DB_HOST no puede estar vacía.")

    db_name = fuente.get("DB_NAME", "climapredict").strip()
    if not db_name:
        raise ErrorConfiguracion("La variable DB_NAME no puede estar vacía.")

    db_user = fuente.get("DB_USER", "climapredict").strip()
    if not db_user:
        raise ErrorConfiguracion("La variable DB_USER no puede estar vacía.")

    db_password = fuente.get("DB_PASSWORD", "")
    if exigir_password and not db_password:
        raise ErrorConfiguracion(
            "La variable DB_PASSWORD es obligatoria. Defínala en `.env` (no use credenciales en el código)."
        )

    zona_horaria = fuente.get("ZONA_HORARIA", "America/Guayaquil").strip()
    try:
        ZoneInfo(zona_horaria)
    except ZoneInfoNotFoundError as exc:
        raise ErrorConfiguracion(
            f"La zona horaria '{zona_horaria}' no es válida. En Windows verifique tener instalado `tzdata`."
        ) from exc

    log_level = fuente.get("LOG_LEVEL", "INFO").strip().upper()
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ErrorConfiguracion(
            f"LOG_LEVEL inválido ('{log_level}'). Use DEBUG, INFO, WARNING, ERROR o CRITICAL."
        )

    serial_port = fuente.get("SERIAL_PORT", "auto").strip()
    if not serial_port:
        raise ErrorConfiguracion("SERIAL_PORT no puede estar vacío (use 'auto' o un puerto explícito).")

    frontend_origin = fuente.get("FRONTEND_ORIGIN", "http://localhost:4321").strip().rstrip("/")
    if not frontend_origin.startswith(("http://", "https://")):
        raise ErrorConfiguracion(
            f"FRONTEND_ORIGIN inválido ('{frontend_origin}'). Debe iniciar con http:// o https://."
        )

    return Configuracion(
        db_host=db_host,
        db_port=_leer_entero(fuente, "DB_PORT", 3306, 1, 65535),
        db_name=db_name,
        db_user=db_user,
        db_password=db_password,
        db_pool_size=_leer_entero(fuente, "DB_POOL_SIZE", 5, 1, 32),
        serial_port=serial_port,
        serial_baudrate=_leer_entero(fuente, "SERIAL_BAUDRATE", 115200, 1200, 2000000),
        api_host=fuente.get("API_HOST", "127.0.0.1").strip() or "127.0.0.1",
        api_port=_leer_entero(fuente, "API_PORT", 8000, 1, 65535),
        frontend_origin=frontend_origin,
        zona_horaria=zona_horaria,
        log_level=log_level,
        prediccion_intervalo_s=_leer_entero(fuente, "PREDICCION_INTERVALO_S", 60, 10, 3600),
        ml_exclusiones=_parsear_exclusiones(fuente.get("ML_EXCLUSIONES", "")),
        ml_umbral_mejora_relativa=_leer_float(fuente, "ML_UMBRAL_MEJORA_RELATIVA", 0.02, 0.0, 0.5),
    )
