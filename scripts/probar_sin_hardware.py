"""Prueba local de validación JSON del backend SIN Arduino físico ni escritura en MySQL.

Los mensajes utilizados son únicamente DATOS DE PRUEBA claramente identificados
para validar el protocolo de docs/05.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from backend.serial_io.validador import validar_linea_serial  # noqa: E402

MENSAJES_PRUEBA = [
    (
        "PRUEBA_NORMAL",
        {
            "temperatura": 24.0,
            "humedad": 45.0,
            "presion_hpa": 1013.3,
            "iluminacion": 350,
            "estado_alerta": "normal",
            "buzzer_activo": False,
            "buzzer_silenciado": False,
        },
    ),
    (
        "PRUEBA_SENSOR_NULL",
        {
            "temperatura": 24.0,
            "humedad": None,
            "presion_hpa": 1013.3,
            "iluminacion": 350,
            "estado_alerta": "advertencia",
            "buzzer_activo": False,
            "buzzer_silenciado": False,
        },
    ),
    (
        "PRUEBA_CRITICO_SILENCIADO",
        {
            "temperatura": 36.2,
            "humedad": 50.0,
            "presion_hpa": 1010.0,
            "iluminacion": 800,
            "estado_alerta": "critico",
            "buzzer_activo": False,
            "buzzer_silenciado": True,
        },
    ),
    (
        "PRUEBA_INVALIDA_RANGO",
        {
            "temperatura": 24.0,
            "humedad": 140.0,
            "presion_hpa": 1013.3,
            "iluminacion": 350,
            "estado_alerta": "normal",
            "buzzer_activo": False,
            "buzzer_silenciado": False,
        },
    ),
]


def main() -> int:
    print("=== Validación de protocolo serial (DATOS DE PRUEBA, sin hardware) ===\n")
    for nombre, payload in MENSAJES_PRUEBA:
        linea = json.dumps(payload)
        resultado = validar_linea_serial(linea)
        estado = "ACEPTADO" if resultado.valida else f"RECHAZADO ({resultado.motivo})"
        print(f"[{nombre}] -> {estado}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
