# Firmware de ClimaPredict (Arduino UNO R3)

Este módulo implementa la adquisición local de sensores, la evaluación autónoma de alertas con histéresis, la máquina de estados del buzzer con silenciamiento temporal, el antirrebote del pulsador y la emisión de una línea JSON por USB Serial cada 5 segundos.

## Estructura

| Archivo | Responsabilidad |
|---|---|
| `climapredict/climapredict.ino` | `setup()` y `loop()` sin bloqueos (`millis()`) |
| `climapredict/config.h` | Parámetros, umbrales, histéresis y rangos (sin `<Arduino.h>`) |
| `climapredict/pines.h` | Asignación definitiva de pines (ver `docs/03`) |
| `climapredict/tipos.h` | Estructuras y enumeraciones compartidas (sin `<Arduino.h>`) |
| `climapredict/sensores.h/.cpp` | Lectura y validación de DHT22, BMP180 y LDR |
| `climapredict/alertas.h/.cpp` | Niveles de alerta y máquina del buzzer (C++ puro, testeable en PC) |
| `climapredict/actuadores.h/.cpp` | LEDs (solo uno activo), buzzer y antirrebote del pulsador |
| `climapredict/protocolo.h/.cpp` | Serialización JSON estricta con `F()` y sin texto adicional |

## Placa y librerías requeridas

- **Placa en Arduino IDE:** `Arduino UNO` (ATmega328P, 5 V).
- **Lista de librerías:** [`libraries.txt`](libraries.txt) (Gestor de librerías de Arduino IDE):
  - `DHT sensor library` (Adafruit) — *anotar versión instalada aquí*
  - `Adafruit Unified Sensor` (Adafruit) — *anotar versión instalada aquí*
  - `Adafruit BMP085 Library` (Adafruit) — *anotar versión instalada aquí*
  - `Adafruit BusIO` (dependencia de librerías Adafruit) — *anotar versión instalada aquí*
  - `Wire` (incluida en el núcleo AVR)

## Decisiones pendientes antes de energizar el circuito (docs/03)

No energizar el prototipo hasta confirmar y anotar estas cuatro verificaciones físicas:

- [ ] **P1 — Niveles lógicos BMP180:** Verificar el esquema del módulo. El chip BMP180 opera a un máximo de 3,6 V. Si no incluye regulación y adaptación de niveles en SDA/SCL, usar conversor lógico bidireccional (LV a 3,3 V, HV a 5 V, GND común).
- [ ] **P2 — Resistencia pull-up DHT22:** Un DHT22 suelto necesita una resistencia de 4,7–10 kΩ entre DATA y VCC (las de 220 Ω **no** sirven). Recomendado usar módulo de 3 pines con pull-up integrada.
- [ ] **P3 — Consumo y polaridad del buzzer:** Medir corriente en serie a 5 V. Conectar directo a D7 solo si es ≤ 20 mA. Si es un módulo con transistor activo en LOW, cambiar `BUZZER_ACTIVO_EN_ALTO = false` en `config.h`.
- [ ] **P4 — Polaridad del módulo LDR:** Ejecutar prueba H-03 (tapar e iluminar). Si la lectura baja al iluminar, cambiar `LDR_INVERTIDO = true` en `config.h`.

## Carga y comprobación

1. Verificar continuidad y ausencias de corto entre rieles `5V` y `GND` antes de conectar el USB.
2. Abrir `firmware/climapredict/climapredict.ino` en Arduino IDE.
3. Seleccionar **Arduino UNO** y el puerto serial correspondiente.
4. Compilar y cargar.
5. Abrir el Monitor Serie a **115200 baudios** y comprobar que se emite únicamente una línea JSON válida cada 5 s.
6. **Cerrar el Monitor Serie** antes de iniciar el backend Python.

## Pruebas de lógica pura en PC (sin Arduino)

La lógica de `alertas.cpp` no depende de `<Arduino.h>`. Se puede compilar y probar en cualquier ordenador con `g++`:

```bash
g++ -std=c++17 -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
./test_alertas
```

## Estado de validación

- [x] Código fuente modular implementado conforme a `docs/03`, `docs/04` y `docs/05`.
- [ ] Compilación verificada en Arduino IDE (pendiente: entorno sin `arduino-cli`).
- [ ] Pruebas unitarias C++ (`tests/firmware/test_alertas.cpp`).
- [ ] Pruebas físicas H-01 a H-08 sobre hardware real (no realizadas: sin Arduino conectado).
