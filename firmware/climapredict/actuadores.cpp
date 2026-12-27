#include "actuadores.h"

#include <Arduino.h>

#include "config.h"
#include "pines.h"

namespace {
bool estadoEstable = HIGH;      // INPUT_PULLUP: reposo en HIGH
bool ultimaLecturaCruda = HIGH;
uint32_t inicioCambioMs = 0UL;

void escribirBuzzer(bool encendido) {
  const uint8_t nivelActivo = BUZZER_ACTIVO_EN_ALTO ? HIGH : LOW;
  const uint8_t nivelInactivo = BUZZER_ACTIVO_EN_ALTO ? LOW : HIGH;
  digitalWrite(PIN_BUZZER, encendido ? nivelActivo : nivelInactivo);
}
}  // namespace

void inicializarActuadores() {
  pinMode(PIN_LED_VERDE, OUTPUT);
  pinMode(PIN_LED_AMARILLO, OUTPUT);
  pinMode(PIN_LED_ROJO, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_PULSADOR, INPUT_PULLUP);

  digitalWrite(PIN_LED_VERDE, LOW);
  digitalWrite(PIN_LED_AMARILLO, LOW);
  digitalWrite(PIN_LED_ROJO, LOW);
  escribirBuzzer(false);

  const bool lecturaInicial = digitalRead(PIN_PULSADOR);
  estadoEstable = lecturaInicial;
  ultimaLecturaCruda = lecturaInicial;
  inicioCambioMs = millis();
}

bool actualizarPulsador(uint32_t ahoraMs) {
  const bool lecturaCruda = digitalRead(PIN_PULSADOR);

  if (lecturaCruda != ultimaLecturaCruda) {
    ultimaLecturaCruda = lecturaCruda;
    inicioCambioMs = ahoraMs;
    return false;
  }

  if (lecturaCruda != estadoEstable &&
      static_cast<uint32_t>(ahoraMs - inicioCambioMs) >= ANTIRREBOTE_MS) {
    estadoEstable = lecturaCruda;
    // Evento solo en transición de suelto (HIGH) a presionado (LOW).
    return (estadoEstable == LOW);
  }

  return false;
}

void aplicarSalidas(const EstadoAlertaSistema& estado) {
  if (!estado.tieneMedicion) {
    digitalWrite(PIN_LED_VERDE, LOW);
    digitalWrite(PIN_LED_AMARILLO, LOW);
    digitalWrite(PIN_LED_ROJO, LOW);
    escribirBuzzer(false);
    return;
  }

  // Enciende exactamente un LED según el nivel global.
  digitalWrite(PIN_LED_VERDE, estado.nivelGlobal == ALERTA_NORMAL ? HIGH : LOW);
  digitalWrite(PIN_LED_AMARILLO, estado.nivelGlobal == ALERTA_ADVERTENCIA ? HIGH : LOW);
  digitalWrite(PIN_LED_ROJO, estado.nivelGlobal == ALERTA_CRITICO ? HIGH : LOW);

  escribirBuzzer(estado.buzzerEncendido);
}
