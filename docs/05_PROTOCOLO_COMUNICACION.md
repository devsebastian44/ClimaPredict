# 05. Protocolo de comunicación

## Capa física

| Parámetro | Valor |
|---|---|
| Medio | USB Serial (puerto COM virtual) |
| Velocidad | 115200 baudios, 8N1 |
| Dirección | Arduino → ordenador |
| Frecuencia | Cada 5 s |
| Codificación | ASCII (subconjunto de UTF-8) |
| Delimitador | `\n` (tolerar `\r\n`) |
| Longitud máxima | 256 bytes por línea |

## Mensaje

Ejemplo ilustrativo (no son datos reales):

```json
{"temperatura":24.0,"humedad":40.0,"presion_hpa":1013.3,"iluminacion":350,"estado_alerta":"normal","buzzer_activo":false,"buzzer_silenciado":false}
```

| Campo | Tipo | Rango | Significado |
|---|---|---|---|
| `temperatura` | número o null | −40 a 80 | °C, DHT22, 1 decimal |
| `humedad` | número o null | 0 a 100 | % HR, 1 decimal |
| `presion_hpa` | número o null | 300 a 1100 | hPa a nivel de la estación, sin reducir al nivel del mar |
| `iluminacion` | entero o null | 0 a 1023 | Lectura analógica relativa, **no lux** |
| `estado_alerta` | texto | `normal`, `advertencia`, `critico` | Nivel aplicado a los LEDs |
| `buzzer_activo` | booleano | | Alarma sonora en curso |
| `buzzer_silenciado` | booleano | | Silenciamiento vigente |

Los siete campos son obligatorios y no se admiten otros. Nunca se transmiten `NaN` ni `Infinity`. Arduino no envía fecha: la asigna el backend al recibir.

## Secuencia

```mermaid
sequenceDiagram
    participant A as Arduino
    participant B as Backend
    participant D as MySQL
    B->>A: abre el puerto (el UNO se reinicia)
    B->>B: espera 2 s y vacía el búfer
    loop cada 5 s
        A->>B: línea JSON
        B->>B: marca hora UTC y valida
        alt válida
            B->>D: INSERT
        else inválida o incompleta
            B->>B: descarta, cuenta y registra
        end
    end
```

## Validación en el backend

En este orden:

1. Acumular bytes hasta `\n`. Si se superan 256 sin delimitador, descartar hasta el siguiente.
2. Decodificar ASCII.
3. Interpretar JSON, rechazando `NaN` e `Infinity` (`parse_constant`).
4. Exigir un objeto con exactamente las siete claves.
5. Verificar tipos. En Python `bool` es subclase de `int`: rechazarlo en campos numéricos.
6. Verificar rangos.
7. Verificar coherencia: `buzzer_activo` y `buzzer_silenciado` no pueden ser ambos `true`; si alguno es `true`, `estado_alerta` es `critico`.

Cualquier incumplimiento descarta el mensaje completo. No se corrigen ni completan valores. Un JSON truncado falla en el paso 3; no se añade suma de verificación porque el enlace USB es corto y la validación estructural es suficiente para este alcance.

| Entrada | Resultado |
|---|---|
| `{"temperatura":24.0,"hume` | Descartada: JSON incompleto |
| `Iniciando...` | Descartada: no es JSON |
| `"humedad": null` con el resto correcto | Aceptada |
| `"humedad": 140` | Descartada: fuera de rango |
| Falta `iluminacion` | Descartada: esquema |

## Puerto serial

La variable `SERIAL_PORT` admite un nombre o `auto`.

| Sistema | Nombre típico | Cómo encontrarlo |
|---|---|---|
| Windows | `COM3`, `COM4`… | Administrador de dispositivos → Puertos (COM y LPT) |
| macOS | `/dev/cu.usbmodem…`; clones CH340: `/dev/cu.usbserial…` o `/dev/cu.wchusbserial…` | `ls /dev/cu.*` antes y después de conectar |

En ambos sistemas: `python -m serial.tools.list_ports -v`.

En modo `auto` se buscan los identificadores USB `0x2341`, `0x2A03` (Arduino) y `0x1A86` (CH340). Si hay cero o varios candidatos, no se elige ninguno y se registra la lista.

Solo un programa puede abrir el puerto: cerrar el Monitor Serie del IDE antes de iniciar el backend, y detener el backend antes de cargar firmware.

## Errores de conexión

| Situación | Acción |
|---|---|
| Puerto inexistente u ocupado | Reintentar tras 1, 2, 5 y luego cada 10 s |
| Desconexión durante la lectura | Capturar `SerialException`, cerrar y reintentar |
| Puerto abierto sin mensajes válidos > 15 s | Estado `sin_datos` |
