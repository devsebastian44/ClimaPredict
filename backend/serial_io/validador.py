"""Validador puro de tramas JSON emitidas por Arduino (docs/05_PROTOCOLO_COMUNICACION.md)."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Final

MAX_BYTES_LINEA: Final[int] = 256

CLAVES_ESPERADAS: Final[frozenset[str]] = frozenset(
    {
        "temperatura",
        "humedad",
        "presion_hpa",
        "iluminacion",
        "estado_alerta",
        "buzzer_activo",
        "buzzer_silenciado",
    }
)

ESTADOS_ALERTA_VALIDOS: Final[frozenset[str]] = frozenset({"normal", "advertencia", "critico"})

RANGOS_NUMERICOS: Final[dict[str, tuple[float, float]]] = {
    "temperatura": (-40.0, 80.0),
    "humedad": (0.0, 100.0),
    "presion_hpa": (300.0, 1100.0),
}


@dataclass(frozen=True)
class ResultadoValidacion:
    """Resultado de validar una línea recibida por el puerto serial."""

    valida: bool
    datos: dict[str, Any] | None = None
    motivo: str | None = None


def _rechazar_constante(token: str) -> Any:
    raise ValueError(f"Constante JSON no permitida: {token}")


def _es_numero_real(valor: Any) -> bool:
    # En Python bool es subclase de int; debe rechazarse explícitamente.
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def _es_entero_puro(valor: Any) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def validar_linea_serial(linea: bytes | str) -> ResultadoValidacion:
    """Valida una línea serial siguiendo el orden exacto de docs/05.

    No corrige ni completa valores: cualquier incumplimiento descarta el mensaje.
    """
    if isinstance(linea, bytes):
        crudo = linea.rstrip(b"\r\n")
        if not crudo:
            return ResultadoValidacion(valida=False, motivo="linea_vacia")
        if len(crudo) > MAX_BYTES_LINEA:
            return ResultadoValidacion(valida=False, motivo="linea_excede_256_bytes")
        try:
            texto = crudo.decode("ascii")
        except UnicodeDecodeError:
            return ResultadoValidacion(valida=False, motivo="no_ascii")
    else:
        texto = linea.rstrip("\r\n")
        if not texto:
            return ResultadoValidacion(valida=False, motivo="linea_vacia")
        try:
            codificado = texto.encode("ascii")
        except UnicodeEncodeError:
            return ResultadoValidacion(valida=False, motivo="no_ascii")
        if len(codificado) > MAX_BYTES_LINEA:
            return ResultadoValidacion(valida=False, motivo="linea_excede_256_bytes")

    # Paso 3: Interpretar JSON rechazando NaN, Infinity y -Infinity.
    try:
        payload = json.loads(texto, parse_constant=_rechazar_constante)
    except (json.JSONDecodeError, ValueError) as exc:
        return ResultadoValidacion(valida=False, motivo=f"json_invalido: {exc}")

    # Paso 4: Exigir objeto con exactamente las siete claves obligatorias.
    if not isinstance(payload, dict):
        return ResultadoValidacion(valida=False, motivo="json_no_es_objeto")

    claves_recibidas = frozenset(payload.keys())
    if claves_recibidas != CLAVES_ESPERADAS:
        faltantes = sorted(CLAVES_ESPERADAS - claves_recibidas)
        extras = sorted(claves_recibidas - CLAVES_ESPERADAS)
        detalle = []
        if faltantes:
            detalle.append(f"faltan={','.join(faltantes)}")
        if extras:
            detalle.append(f"extras={','.join(extras)}")
        return ResultadoValidacion(valida=False, motivo=f"esquema_invalido ({'; '.join(detalle)})")

    # Pasos 5 y 6: Verificar tipos estrictos y rangos físicos.
    normalizado: dict[str, Any] = {}

    for campo, (minimo, maximo) in RANGOS_NUMERICOS.items():
        valor = payload[campo]
        if valor is None:
            normalizado[campo] = None
            continue
        if not _es_numero_real(valor):
            return ResultadoValidacion(valida=False, motivo=f"tipo_invalido_{campo}")
        numero = float(valor)
        if not math.isfinite(numero):
            return ResultadoValidacion(valida=False, motivo=f"valor_no_finito_{campo}")
        if not (minimo <= numero <= maximo):
            return ResultadoValidacion(valida=False, motivo=f"rango_invalido_{campo}")
        normalizado[campo] = numero

    iluminacion = payload["iluminacion"]
    if iluminacion is None:
        normalizado["iluminacion"] = None
    else:
        if not _es_entero_puro(iluminacion):
            return ResultadoValidacion(valida=False, motivo="tipo_invalido_iluminacion")
        if not (0 <= iluminacion <= 1023):
            return ResultadoValidacion(valida=False, motivo="rango_invalido_iluminacion")
        normalizado["iluminacion"] = int(iluminacion)

    estado_alerta = payload["estado_alerta"]
    if not isinstance(estado_alerta, str) or estado_alerta not in ESTADOS_ALERTA_VALIDOS:
        return ResultadoValidacion(valida=False, motivo="estado_alerta_invalido")
    normalizado["estado_alerta"] = estado_alerta

    buzzer_activo = payload["buzzer_activo"]
    buzzer_silenciado = payload["buzzer_silenciado"]
    if not isinstance(buzzer_activo, bool) or not isinstance(buzzer_silenciado, bool):
        return ResultadoValidacion(valida=False, motivo="tipo_invalido_buzzer")
    normalizado["buzzer_activo"] = buzzer_activo
    normalizado["buzzer_silenciado"] = buzzer_silenciado

    # Paso 7: Verificar coherencia lógica del buzzer respecto al nivel de alerta.
    if buzzer_activo and buzzer_silenciado:
        return ResultadoValidacion(valida=False, motivo="coherencia_buzzer_activo_y_silenciado")
    if (buzzer_activo or buzzer_silenciado) and estado_alerta != "critico":
        return ResultadoValidacion(valida=False, motivo="coherencia_buzzer_sin_estado_critico")

    return ResultadoValidacion(valida=True, datos=normalizado, motivo=None)
