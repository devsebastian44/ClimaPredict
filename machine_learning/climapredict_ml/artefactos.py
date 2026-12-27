"""Guardado y carga segura de artefactos ML con verificación SHA-256 (docs/08)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Final

import joblib
import sklearn

DIRECTORIO_ARTEFACTOS: Final[Path] = Path(__file__).resolve().parent.parent / "artefactos"


class ErrorArtefacto(RuntimeError):
    """Error al verificar o cargar un artefacto de modelo."""


def calcular_sha256(ruta: Path) -> str:
    """Calcula el hash SHA-256 hexadecimal de un archivo."""
    digest = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(65536), b""):
            digest.update(bloque)
    return digest.hexdigest()


def guardar_artefacto(
    *,
    modelo: Any,
    algoritmo: str,
    horizonte_min: int,
    conjunto_variables: str,
    columnas: tuple[str, ...] | list[str],
    zona_horaria: str,
    hiperparametros: dict[str, Any] | None = None,
    directorio: Path = DIRECTORIO_ARTEFACTOS,
    etiqueta: str | None = None,
) -> tuple[Path, str]:
    """Serializa el artefacto con ``joblib`` y devuelve ``(ruta, sha256)``."""
    directorio.mkdir(parents=True, exist_ok=True)
    marca = etiqueta or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    nombre = f"h{horizonte_min}_{algoritmo}_{conjunto_variables}_{marca}.joblib"
    ruta = directorio / nombre

    contenido = {
        "modelo": modelo,
        "algoritmo": algoritmo,
        "horizonte_min": int(horizonte_min),
        "conjunto_variables": conjunto_variables,
        "columnas": list(columnas),
        "version_sklearn": sklearn.__version__,
        "zona_horaria": zona_horaria,
        "hiperparametros": hiperparametros or {},
        "creado_en": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    joblib.dump(contenido, ruta)
    return ruta, calcular_sha256(ruta)


def cargar_artefacto(
    ruta: Path | str,
    sha256_esperado: str,
    *,
    verificar_version_sklearn: bool = True,
) -> dict[str, Any]:
    """Verifica SHA-256 ANTES de deserializar y valida la versión de scikit-learn."""
    ruta_path = Path(ruta)
    if not ruta_path.is_file():
        raise ErrorArtefacto(f"No se encontró el artefacto del modelo: {ruta_path}")

    if not sha256_esperado or len(sha256_esperado) != 64:
        raise ErrorArtefacto("SHA-256 esperado ausente o inválido; se omite la carga del artefacto.")

    sha256_actual = calcular_sha256(ruta_path)
    if sha256_actual.lower() != sha256_esperado.lower():
        raise ErrorArtefacto(
            f"Verificación SHA-256 fallida para {ruta_path}: se bloquea la deserialización."
        )

    contenido = joblib.load(ruta_path)
    if not isinstance(contenido, dict):
        raise ErrorArtefacto("Estructura inválida del artefacto de modelo.")

    claves_requeridas = {"modelo", "algoritmo", "horizonte_min", "columnas", "version_sklearn"}
    if not claves_requeridas.issubset(contenido.keys()):
        raise ErrorArtefacto("El artefacto carece de metadatos obligatorios.")

    if verificar_version_sklearn and contenido["version_sklearn"] != sklearn.__version__:
        raise ErrorArtefacto(
            f"Versión de scikit-learn incompatible (artefacto={contenido['version_sklearn']}, "
            f"entorno={sklearn.__version__}). Se requiere reentrenar."
        )

    return contenido
