# 04. Arquitectura del firmware

## Organización

```text
firmware/climapredict/
├── climapredict.ino   setup() y loop(): planificación
├── config.h           parámetros (sin dependencias de Arduino)
├── pines.h            asignación de pines
├── tipos.h            estructuras y enumeraciones compartidas
├── sensores.h/.cpp    lectura y validación
├── alertas.h/.cpp     niveles y máquina del buzzer (lógica pura)
├── actuadores.h/.cpp  LEDs, buzzer y antirrebote del pulsador
└── protocolo.h/.cpp   serialización JSON
```

`alertas.*` no incluye `Arduino.h` y recibe el tiempo como parámetro, para poder probarlo en el ordenador.

## Librerías

| Librería (Gestor de librerías) | Uso |
|---|---|
| DHT sensor library (Adafruit) y Adafruit Unified Sensor | DHT22 |
| Adafruit BMP085 Library | BMP085/BMP180 |
| Wire (núcleo AVR) | I²C |

El JSON se escribe con `Serial.print` y cadenas `F()`, sin librería adicional. Anotar las versiones instaladas en `firmware/README.md`.

## Parámetros (`config.h`)

| Constante | Valor inicial |
|---|---|
| `INTERVALO_MEDICION_MS` | 5000 (mínimo 2000) |
| `SERIAL_BAUDIOS` | 115200 |
| `SILENCIO_MS` | 60000 |
| `ANTIRREBOTE_MS` | 30 |
| `BUZZER_PERIODO_MS` | 500 (500 encendido, 500 apagado) |
| `BUZZER_ACTIVO_EN_ALTO` | true |
| `LDR_INVERTIDO` | según calibración (P4) |

### Umbrales operativos

| Variable | Advertencia | Crítico | Histéresis |
|---|---|---|---|
| Temperatura (°C) | < 15 o > 30 | < 10 o > 35 | 0,5 |
| Humedad (% HR) | < 30 o > 70 | < 20 o > 85 | 2 |
| Presión, iluminación | Desactivados | Desactivados | — |

Son parámetros configurables del proyecto, no estándares. Presión e iluminación se registran y analizan, pero no generan alertas en la versión inicial.

## Lecturas y errores

| Variable | Válida si | Si falla |
|---|---|---|
| Temperatura | No es NaN y −40 ≤ T ≤ 80 | `null` |
| Humedad | No es NaN y 0 ≤ H ≤ 100 | `null` |
| Presión | El sensor responde en 0x77 y 300 ≤ P ≤ 1100 hPa | `null`; reintentar `begin()` en el siguiente ciclo |
| Iluminación | 0 ≤ lectura ≤ 1023 | `null` |

- La librería entrega la presión en Pa: dividir por 100.
- Comprobar la presencia del BMP180 antes de cada lectura, ya que una desconexión no produce NaN.
- Configurar `Wire.setWireTimeout(25000, true)` para que un bus bloqueado no detenga el programa.
- Iluminación: `valor = LDR_INVERTIDO ? 1023 - analogRead(A0) : analogRead(A0)`, de modo que un número mayor signifique más luz. Una entrada desconectada no puede detectarse de forma fiable.

## Nivel de alerta

Niveles ordenados: `NORMAL < ADVERTENCIA < CRITICO`. Cada variable conserva su nivel anterior para aplicar histéresis:

```text
h_c = (anterior == CRITICO) ? H : 0
h_w = (anterior >= ADVERTENCIA) ? H : 0
si v < CRIT_MIN + h_c  o  v > CRIT_MAX - h_c  -> CRITICO
si no, si v < ADV_MIN + h_w  o  v > ADV_MAX - h_w  -> ADVERTENCIA
si no -> NORMAL
```

El nivel global es el máximo de los niveles de las variables válidas. Si temperatura, humedad o presión son inválidas, el global es como mínimo `ADVERTENCIA`: no se puede afirmar que todo esté en rango.

| Estado | LED encendido | Buzzer |
|---|---|---|
| Antes de la primera medición | Ninguno | Apagado |
| `normal` | Verde | Apagado |
| `advertencia` | Amarillo | Apagado |
| `critico` | Rojo | Intermitente, salvo silenciado |

## Máquina de estados del buzzer

```mermaid
stateDiagram-v2
    [*] --> INACTIVO
    INACTIVO --> SONANDO: nivel critico
    SONANDO --> SILENCIADO: pulsación válida
    SONANDO --> INACTIVO: nivel no critico
    SILENCIADO --> INACTIVO: nivel no critico
    SILENCIADO --> SONANDO: expira el tiempo y sigue critico
```

- Una pulsación en `INACTIVO` o `SILENCIADO` se ignora (no acumula ni prolonga).
- Si la condición desaparece, el silencio se cancela; un episodio nuevo vuelve a sonar.
- `buzzer_activo` es `true` en todo el estado `SONANDO`, también en la fase apagada del patrón.
- `buzzer_silenciado` es `true` solo en `SILENCIADO`.

## Antirrebote y tiempo

Se acepta un cambio del pulsador cuando la lectura permanece estable 30 ms; el evento es la transición de suelto a presionado. Mantenerlo presionado genera un solo evento.

Todos los temporizadores usan `millis()` con la forma `ahora - inicio >= duracion` (segura ante desbordamiento). No usar `delay()` en el código del proyecto. Las librerías de sensores tienen bloqueos internos breves, de decenas de milisegundos como máximo, que se aceptan; una pulsación muy corta que coincida con ellos podría perderse.

## Bucle principal

1. Actualizar el antirrebote y aplicar la pulsación a la máquina del buzzer.
2. Actualizar la máquina y el patrón sonoro.
3. Si venció el intervalo: leer, validar, evaluar, actualizar estado y salidas, y emitir JSON.

## Comunicación serial

Una línea por ciclo, terminada en `\n`. No se imprime ningún otro texto: ni bienvenida ni depuración. Formato en [05](05_PROTOCOLO_COMUNICACION.md).
