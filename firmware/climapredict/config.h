#ifndef CLIMAPREDICT_CONFIG_H
#define CLIMAPREDICT_CONFIG_H

#include <stdint.h>

// ============================================================================
// Parámetros generales de operación (según docs/04_ARQUITECTURA_FIRMWARE.md)
// Este archivo NO debe incluir <Arduino.h> para permitir pruebas unitarias en PC.
// ============================================================================

// Intervalo entre ciclos de lectura y transmisión JSON (ms). Mínimo: 2000 ms (DHT22).
const uint32_t INTERVALO_MEDICION_MS = 5000UL;

// Velocidad del puerto serial USB (baudios, 8N1).
const uint32_t SERIAL_BAUDIOS = 115200UL;

// Duración del silenciamiento temporal del buzzer (ms).
const uint32_t SILENCIO_MS = 60000UL;

// Tiempo mínimo de estabilidad para antirrebote del pulsador (ms).
const uint32_t ANTIRREBOTE_MS = 30UL;

// Semiperiodo del patrón sonoro intermitente del buzzer (500 ms ON, 500 ms OFF).
const uint32_t BUZZER_PERIODO_MS = 500UL;

// Polaridad del buzzer activo.
// true  -> activo en HIGH (conexión directa con corriente <= 20 mA).
// false -> activo en LOW (módulos con etapa de transistor inversora, ver P3 en docs/03).
const bool BUZZER_ACTIVO_EN_ALTO = true;

// Polaridad de la salida analógica del módulo LDR (ver P4 en docs/03 y H-03 en docs/13).
// false -> mayor lectura analógica significa mayor iluminación.
// true  -> se invierte (1023 - lectura) para mantener el mismo criterio.
const bool LDR_INVERTIDO = false;

// Configuración del bus I2C para BMP180.
const uint8_t BMP180_DIRECCION_I2C = 0x77;
const uint32_t WIRE_TIMEOUT_US = 25000UL;

// ============================================================================
// Umbrales operativos de alerta (no son estándares meteorológicos ni sanitarios)
// ============================================================================

// Temperatura (°C) - DHT22
const float TEMP_ADV_MIN = 15.0f;
const float TEMP_ADV_MAX = 30.0f;
const float TEMP_CRIT_MIN = 10.0f;
const float TEMP_CRIT_MAX = 35.0f;
const float TEMP_HISTERESIS = 0.5f;

// Humedad relativa (% HR) - DHT22
const float HUM_ADV_MIN = 30.0f;
const float HUM_ADV_MAX = 70.0f;
const float HUM_CRIT_MIN = 20.0f;
const float HUM_CRIT_MAX = 85.0f;
const float HUM_HISTERESIS = 2.0f;

// ============================================================================
// Rangos físicos válidos para validación (docs/04 y docs/05)
// ============================================================================

const float TEMP_VALIDA_MIN = -40.0f;
const float TEMP_VALIDA_MAX = 80.0f;

const float HUM_VALIDA_MIN = 0.0f;
const float HUM_VALIDA_MAX = 100.0f;

const float PRESION_VALIDA_MIN = 300.0f;
const float PRESION_VALIDA_MAX = 1100.0f;

const int16_t LDR_VALIDO_MIN = 0;
const int16_t LDR_VALIDO_MAX = 1023;

#endif  // CLIMAPREDICT_CONFIG_H
