#include "sensores.h"

#include <Adafruit_BMP085.h>
#include <Arduino.h>
#include <DHT.h>
#include <Wire.h>
#include <math.h>

#include "config.h"
#include "pines.h"

namespace {
DHT dht(PIN_DHT22, DHT22);
Adafruit_BMP085 bmp;
bool bmpDisponible = false;

void configurarTimeoutI2c() {
#ifdef WIRE_HAS_TIMEOUT
  Wire.setWireTimeout(WIRE_TIMEOUT_US, true);
  Wire.clearWireTimeoutFlag();
#endif
}

bool detectarBmp180() {
  Wire.beginTransmission(BMP180_DIRECCION_I2C);
  const uint8_t resultado = Wire.endTransmission();
#ifdef WIRE_HAS_TIMEOUT
  if (Wire.getWireTimeoutFlag()) {
    Wire.clearWireTimeoutFlag();
    return false;
  }
#endif
  return (resultado == 0);
}

bool inicializarBmp180() {
  const bool ok = bmp.begin();
  // Adafruit_BMP085::begin() llama a Wire.begin(); reaplicar timeout de seguridad.
  configurarTimeoutI2c();
  return ok;
}
}  // namespace

void inicializarSensores() {
  dht.begin();

  Wire.begin();
  configurarTimeoutI2c();

  bmpDisponible = detectarBmp180() && inicializarBmp180();
}

void leerSensores(LecturaSensores& lectura) {
  // --- DHT22: temperatura y humedad relativa ---
  const float temperatura = dht.readTemperature();
  const float humedad = dht.readHumidity();

  lectura.temperaturaValida = isfinite(temperatura) &&
                              temperatura >= TEMP_VALIDA_MIN &&
                              temperatura <= TEMP_VALIDA_MAX;
  lectura.temperatura = lectura.temperaturaValida ? temperatura : 0.0f;

  lectura.humedadValida = isfinite(humedad) &&
                          humedad >= HUM_VALIDA_MIN &&
                          humedad <= HUM_VALIDA_MAX;
  lectura.humedad = lectura.humedadValida ? humedad : 0.0f;

  // --- BMP180: presión atmosférica (Pa -> hPa) ---
  // Se comprueba presencia en 0x77 antes de cada lectura porque una desconexión no produce NaN.
  if (!detectarBmp180()) {
    bmpDisponible = false;
    lectura.presionValida = false;
    lectura.presionHpa = 0.0f;
  } else {
    if (!bmpDisponible) {
      bmpDisponible = inicializarBmp180();
    }
    if (bmpDisponible) {
      const float presionHpa = static_cast<float>(bmp.readPressure()) / 100.0f;
      lectura.presionValida = isfinite(presionHpa) &&
                              presionHpa >= PRESION_VALIDA_MIN &&
                              presionHpa <= PRESION_VALIDA_MAX;
      lectura.presionHpa = lectura.presionValida ? presionHpa : 0.0f;
    } else {
      lectura.presionValida = false;
      lectura.presionHpa = 0.0f;
    }
  }

  // --- Módulo LDR: lectura analógica relativa (NO lux calibrados) ---
  const int16_t rawLdr = static_cast<int16_t>(analogRead(PIN_LDR));
  const int16_t iluminacion = LDR_INVERTIDO ? static_cast<int16_t>(1023 - rawLdr) : rawLdr;
  lectura.iluminacionValida = (iluminacion >= LDR_VALIDO_MIN) && (iluminacion <= LDR_VALIDO_MAX);
  lectura.iluminacion = lectura.iluminacionValida ? iluminacion : 0;
}
