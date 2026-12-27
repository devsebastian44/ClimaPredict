#ifndef CLIMAPREDICT_PINES_H
#define CLIMAPREDICT_PINES_H

#include <Arduino.h>

// ============================================================================
// Asignación definitiva de pines para Arduino UNO R3 (docs/03)
// ============================================================================

// Sensores
const uint8_t PIN_DHT22 = 2;    // D2: DATA del DHT22 (requiere pull-up 4.7k-10k, ver P2)
const uint8_t PIN_LDR = A0;     // A0: salida analógica AO del módulo LDR (DO sin conectar)
// BMP180 usa I2C por hardware: SDA = A4, SCL = A5 (dirección 0x77, ver P1).

// Indicadores visuales (cada LED con resistencia de 220 ohmios en serie hacia GND)
const uint8_t PIN_LED_VERDE = 4;     // D4: estado normal
const uint8_t PIN_LED_AMARILLO = 5;  // D5: estado advertencia
const uint8_t PIN_LED_ROJO = 6;      // D6: estado crítico

// Alertas sonoras y control manual
const uint8_t PIN_BUZZER = 7;    // D7: buzzer activo 5 V (verificar consumo <= 20 mA, ver P3)
const uint8_t PIN_PULSADOR = 8;  // D8: pulsador con INPUT_PULLUP, activo en LOW

#endif  // CLIMAPREDICT_PINES_H
