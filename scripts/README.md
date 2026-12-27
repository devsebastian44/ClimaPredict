# Scripts auxiliares

| Script | Propósito |
|---|---|
| `listar_puertos.py` | Lista puertos USB Serial disponibles y resalta VID compatibles con Arduino / CH340 |
| `probar_sin_hardware.py` | Valida el protocolo JSON de `docs/05` con mensajes de prueba claramente identificados (sin Arduino ni escritura en MySQL) |

Uso desde la raíz del proyecto:

```bash
python scripts/listar_puertos.py
python scripts/probar_sin_hardware.py
```
