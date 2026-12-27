# 03. Arquitectura de hardware

> Diseño no verificado sobre el hardware real. Completar la lista de comprobación antes de energizar.

## Lista de materiales

| Componente | Cant. |
|---|---|
| Arduino UNO R3 | 1 |
| Sensor DHT22 | 1 |
| Sensor BMP180 (módulo) | 1 |
| Módulo LDR | 1 |
| LED verde, amarillo, rojo | 1 c/u |
| Resistencia 220 Ω | 3 |
| Buzzer activo 5 V | 1 |
| Pulsador táctil de 4 pines | 1 |
| Protoboard de 830 puntos | 1 |
| Cables Dupont macho-macho | los necesarios |
| Cable USB-A a USB-B | 1 |

Componentes condicionales, solo si la verificación lo exige: conversor lógico bidireccional (P1) y resistencia pull-up para DHT22 suelto (P2).

## Conexiones

| Elemento | Pin del elemento | Conexión | Señal |
|---|---|---|---|
| DHT22 | VCC | Riel 5 V | Alimentación |
| DHT22 | DATA | D2 | Digital bidireccional, 5 V |
| DHT22 | GND | Riel GND | |
| BMP180 | VIN | Según serigrafía y esquema del módulo | Ver P1 |
| BMP180 | GND | Riel GND | |
| BMP180 | SDA | A4 | I²C, dirección 0x77 |
| BMP180 | SCL | A5 | I²C |
| Módulo LDR | VCC | Riel 5 V | |
| Módulo LDR | GND | Riel GND | |
| Módulo LDR | AO | A0 | Analógica 0–5 V |
| Módulo LDR | DO | Sin conectar | |
| LED verde | ánodo | D4 → 220 Ω → ánodo | Activo en HIGH |
| LED amarillo | ánodo | D5 → 220 Ω → ánodo | Activo en HIGH |
| LED rojo | ánodo | D6 → 220 Ω → ánodo | Activo en HIGH |
| LEDs | cátodo | Riel GND | |
| Buzzer | + | D7 | Ver P3 |
| Buzzer | − | Riel GND | |
| Pulsador | terminal 1 | D8 | `INPUT_PULLUP`, activo en LOW |
| Pulsador | terminal 2 (diagonal) | Riel GND | |

Pines físicos del DHT22 suelto, visto de frente (rejilla hacia el observador): 1 VCC, 2 DATA, 3 sin conexión, 4 GND. En módulos de 3 pines, seguir la serigrafía, porque el orden varía.

## Montaje

- Llevar `5V` y `GND` del Arduino a los rieles rojo y azul/negro. En muchas protoboards de 830 puntos los rieles están interrumpidos a la mitad: comprobar continuidad.
- Colocar el pulsador a caballo del canal central y usar dos terminales en diagonal; así se evita elegir un par unido internamente.
- Alejar el DHT22 y el BMP180 de los LEDs y del Arduino para reducir la influencia térmica.
- Orientar el LDR de forma que los LEDs no incidan directamente sobre él.
- Hacer y modificar conexiones con el USB desconectado.

## Niveles eléctricos y verificaciones

### P1. BMP180 con Arduino de 5 V

El chip BMP180 admite como máximo 3,6 V de alimentación en operación. El UNO trabaja a 5 V y la librería `Wire` activa además las resistencias pull-up internas a 5 V.

1. Identificar el modelo y conseguir su esquema.
2. **Si incluye regulador y adaptación de niveles** en SDA y SCL: alimentar por `VIN` a 5 V y conectar directo.
3. **Si tiene regulador, pero no adaptación de niveles, o no se puede comprobar:** usar un conversor bidireccional (LV a `3.3V`, HV a `5V`, GND común). Es la opción recomendada ante la duda.
4. **Si no tiene regulador:** alimentar desde `3.3V` y usar el conversor.

Conectar directo con pull-ups a 3,3 V y las internas desactivadas es una práctica extendida, pero deja poco margen (el ATmega328P a 5 V reconoce nivel alto a partir de 3,0 V). No se adopta como diseño base.

El BMP180 es un componente descontinuado por su fabricante; verificar que el módulo responde en 0x77 antes de montar el resto.

### P2. Pull-up del DHT22

Un DHT22 suelto necesita 4,7–10 kΩ entre DATA y VCC. Las resistencias de 220 Ω **no** sirven para esto. Recomendación: usar un módulo de 3 pines con pull-up integrada. Si solo hay sensor suelto, añadir la resistencia a la lista de materiales. La pull-up interna del Arduino no se considera sustituto fiable.

### P3. Buzzer

El diseño conecta el buzzer directo a D7 solo si su corriente es ≤ 20 mA (límite absoluto del pin: 40 mA). Medir en serie con un multímetro alimentándolo a 5 V. Si lo supera, se necesita una etapa de transistor, que no está en la lista actual y debe aprobarse. Si es un módulo con transistor (VCC, GND, I/O), alimentar VCC a 5 V, conectar I/O a D7 y comprobar si activa en LOW (`BUZZER_ACTIVO_EN_ALTO = false`).

### LEDs

Corriente aproximada (5 V − Vf) / 220 Ω: entre 8 y 14 mA según el color. El firmware enciende un solo LED a la vez.

## Alimentación

Exclusivamente por USB desde el ordenador. No conectar fuentes externas a los pines `5V` o `3.3V`. El consumo estimado del conjunto está muy por debajo de los 500 mA del puerto USB.

## Lista de comprobación previa

- [ ] Sin continuidad entre los rieles 5 V y GND.
- [ ] P1, P2 y P3 resueltas y anotadas.
- [ ] Cada LED tiene su resistencia en serie y polaridad correcta.
- [ ] Ningún componente se calienta en el primer encendido (si ocurre, desconectar).
- [ ] Un escaneo I²C detecta 0x77.
