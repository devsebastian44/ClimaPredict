#include "protocolo.h"

#include <Arduino.h>
#include <math.h>

#include "alertas.h"

namespace {
void imprimirFloatONull(float valor, bool valido) {
  if (valido && isfinite(valor)) {
    Serial.print(valor, 1);
  } else {
    Serial.print(F("null"));
  }
}

void imprimirEnteroONull(int16_t valor, bool valido) {
  if (valido) {
    Serial.print(valor);
  } else {
    Serial.print(F("null"));
  }
}
}  // namespace

void emitirMedicionJson(const LecturaSensores& lectura, const EstadoAlertaSistema& estado) {
  Serial.print(F("{\"temperatura\":"));
  imprimirFloatONull(lectura.temperatura, lectura.temperaturaValida);

  Serial.print(F(",\"humedad\":"));
  imprimirFloatONull(lectura.humedad, lectura.humedadValida);

  Serial.print(F(",\"presion_hpa\":"));
  imprimirFloatONull(lectura.presionHpa, lectura.presionValida);

  Serial.print(F(",\"iluminacion\":"));
  imprimirEnteroONull(lectura.iluminacion, lectura.iluminacionValida);

  Serial.print(F(",\"estado_alerta\":\""));
  Serial.print(nombreEstadoAlerta(estado.nivelGlobal));
  Serial.print(F("\""));

  Serial.print(F(",\"buzzer_activo\":"));
  Serial.print(estaBuzzerActivo(estado) ? F("true") : F("false"));

  Serial.print(F(",\"buzzer_silenciado\":"));
  Serial.print(estaBuzzerSilenciado(estado) ? F("true") : F("false"));

  Serial.print(F("}\n"));
}
