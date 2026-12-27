// ============================================================================
// Pruebas unitarias de la lógica pura de alertas y buzzer (docs/13: U-01 a U-11)
// Compilar con:
//   g++ -std=c++17 -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
// ============================================================================

#include <cassert>
#include <cstdint>
#include <cstring>
#include <iostream>

#include "alertas.h"
#include "config.h"

namespace {
LecturaSensores lecturaNormal(float temp = 24.0f, float hum = 45.0f) {
  LecturaSensores l{};
  l.temperatura = temp;
  l.temperaturaValida = true;
  l.humedad = hum;
  l.humedadValida = true;
  l.presionHpa = 1013.2f;
  l.presionValida = true;
  l.iluminacion = 400;
  l.iluminacionValida = true;
  return l;
}
}  // namespace

int main() {
  EstadoAlertaSistema estado;

  // U-01: T = 30.0 partiendo de normal -> normal
  inicializarEstadoAlertas(estado);
  evaluarAlertas(estado, lecturaNormal(30.0f));
  assert(estado.nivelGlobal == ALERTA_NORMAL);
  assert(std::strcmp(nombreEstadoAlerta(estado.nivelGlobal), "normal") == 0);

  // U-02: T = 30.1 -> advertencia
  evaluarAlertas(estado, lecturaNormal(30.1f));
  assert(estado.nivelGlobal == ALERTA_ADVERTENCIA);
  assert(std::strcmp(nombreEstadoAlerta(estado.nivelGlobal), "advertencia") == 0);

  // U-03: Desde advertencia, T = 29.8 -> advertencia (histéresis de 0.5)
  evaluarAlertas(estado, lecturaNormal(29.8f));
  assert(estado.nivelGlobal == ALERTA_ADVERTENCIA);

  // U-04: Desde advertencia, T = 29.4 -> normal
  evaluarAlertas(estado, lecturaNormal(29.4f));
  assert(estado.nivelGlobal == ALERTA_NORMAL);

  // U-05: T = 35.1 -> critico
  evaluarAlertas(estado, lecturaNormal(35.1f));
  assert(estado.nivelGlobal == ALERTA_CRITICO);

  // U-06: DHT22 inválido y resto correcto -> advertencia
  inicializarEstadoAlertas(estado);
  LecturaSensores sinTemp = lecturaNormal(24.0f);
  sinTemp.temperaturaValida = false;
  evaluarAlertas(estado, sinTemp);
  assert(estado.nivelGlobal == ALERTA_ADVERTENCIA);

  // BMP180 inválido también implica al menos advertencia (docs/04)
  inicializarEstadoAlertas(estado);
  LecturaSensores sinPres = lecturaNormal(24.0f);
  sinPres.presionValida = false;
  evaluarAlertas(estado, sinPres);
  assert(estado.nivelGlobal == ALERTA_ADVERTENCIA);

  // U-07: Pulsar sonando -> silenciado, buzzer_activo falso
  inicializarEstadoAlertas(estado);
  evaluarAlertas(estado, lecturaNormal(36.0f));
  actualizarMaquinaBuzzer(estado, false, 1000UL);
  assert(estado.estadoBuzzer == BUZZER_SONANDO);
  assert(estaBuzzerActivo(estado) == true);
  assert(estaBuzzerSilenciado(estado) == false);
  assert(estado.buzzerEncendido == true);

  // Verificar patrón intermitente (500 ms ON, 500 ms OFF) mientras buzzer_activo sigue true
  actualizarMaquinaBuzzer(estado, false, 1500UL);
  assert(estaBuzzerActivo(estado) == true);
  assert(estado.buzzerEncendido == false);

  actualizarMaquinaBuzzer(estado, true, 1600UL);
  assert(estado.estadoBuzzer == BUZZER_SILENCIADO);
  assert(estaBuzzerActivo(estado) == false);
  assert(estaBuzzerSilenciado(estado) == true);
  assert(estado.buzzerEncendido == false);

  // U-10: Pulsar durante el silencio -> no se prolonga
  actualizarMaquinaBuzzer(estado, true, 30000UL);
  assert(estado.estadoBuzzer == BUZZER_SILENCIADO);
  assert(estado.inicioSilencioMs == 1600UL);

  // U-08: Expira el silencio (60 s desde 1600) y sigue crítico -> sonando
  actualizarMaquinaBuzzer(estado, false, 61599UL);
  assert(estado.estadoBuzzer == BUZZER_SILENCIADO);
  actualizarMaquinaBuzzer(estado, false, 61600UL);
  assert(estado.estadoBuzzer == BUZZER_SONANDO);
  assert(estaBuzzerActivo(estado) == true);
  assert(estaBuzzerSilenciado(estado) == false);

  // U-09: Deja de ser crítico estando silenciado -> inactivo
  actualizarMaquinaBuzzer(estado, true, 62000UL);
  assert(estado.estadoBuzzer == BUZZER_SILENCIADO);
  evaluarAlertas(estado, lecturaNormal(24.0f));
  actualizarMaquinaBuzzer(estado, false, 63000UL);
  assert(estado.estadoBuzzer == BUZZER_INACTIVO);
  assert(estaBuzzerActivo(estado) == false);
  assert(estaBuzzerSilenciado(estado) == false);
  assert(estado.buzzerEncendido == false);

  // Pulsación en INACTIVO se ignora
  actualizarMaquinaBuzzer(estado, true, 64000UL);
  assert(estado.estadoBuzzer == BUZZER_INACTIVO);

  // U-11: Temporizador con desbordamiento de uint32_t millis()
  inicializarEstadoAlertas(estado);
  evaluarAlertas(estado, lecturaNormal(36.0f));
  const uint32_t cercaMax = UINT32_MAX - 10000UL;
  actualizarMaquinaBuzzer(estado, false, cercaMax);
  assert(estado.estadoBuzzer == BUZZER_SONANDO);
  actualizarMaquinaBuzzer(estado, true, cercaMax + 100UL);
  assert(estado.estadoBuzzer == BUZZER_SILENCIADO);

  // Aún no han pasado 60000 ms tras el wraparound
  const uint32_t antesDeExpirar = static_cast<uint32_t>((cercaMax + 100UL) + SILENCIO_MS - 1UL);
  actualizarMaquinaBuzzer(estado, false, antesDeExpirar);
  assert(estado.estadoBuzzer == BUZZER_SILENCIADO);

  // Exactamente al cumplir 60000 ms tras el wraparound
  const uint32_t alExpirar = static_cast<uint32_t>((cercaMax + 100UL) + SILENCIO_MS);
  actualizarMaquinaBuzzer(estado, false, alExpirar);
  assert(estado.estadoBuzzer == BUZZER_SONANDO);

  std::cout << "OK: Todas las pruebas U-01 a U-11 de alertas y buzzer pasaron.\n";
  return 0;
}
