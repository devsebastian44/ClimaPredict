// ============================================================================
// ClimaPredict - Firmware Arduino UNO R3
// Laboratorio Inteligente de Monitoreo, Análisis y Predicción Ambiental
//
// Arquitectura según docs/04_ARQUITECTURA_FIRMWARE.md y protocolo docs/05.
// IMPORTANTE: No imprimir mensajes de bienvenida ni de depuración por Serial.
// ============================================================================

#include "actuadores.h"
#include "alertas.h"
#include "config.h"
#include "protocolo.h"
#include "sensores.h"
#include "tipos.h"

namespace {
EstadoAlertaSistema estadoAlertas;
LecturaSensores ultimaLectura;
uint32_t ultimoCicloMs = 0UL;
}  // namespace

void setup() {
  Serial.begin(SERIAL_BAUDIOS);
  inicializarEstadoAlertas(estadoAlertas);
  inicializarActuadores();
  inicializarSensores();

  // Antes de la primera medición: LEDs apagados y buzzer apagado.
  aplicarSalidas(estadoAlertas);
  ultimoCicloMs = millis();
}

void loop() {
  const uint32_t ahoraMs = millis();

  // 1. Actualizar antirrebote del pulsador y aplicar evento a la máquina del buzzer.
  const bool eventoPulsacion = actualizarPulsador(ahoraMs);
  actualizarMaquinaBuzzer(estadoAlertas, eventoPulsacion, ahoraMs);

  // 2. Verificar intervalo de medición sin bloqueos (seguro ante desbordamiento de millis).
  if (static_cast<uint32_t>(ahoraMs - ultimoCicloMs) >= INTERVALO_MEDICION_MS) {
    ultimoCicloMs = ahoraMs;

    leerSensores(ultimaLectura);
    evaluarAlertas(estadoAlertas, ultimaLectura);

    // Actualizar la máquina del buzzer inmediatamente con el nuevo nivel evaluado.
    actualizarMaquinaBuzzer(estadoAlertas, false, ahoraMs);

    aplicarSalidas(estadoAlertas);
    emitirMedicionJson(ultimaLectura, estadoAlertas);
    return;
  }

  // 3. Mantener actualizadas las salidas físicas (patrón del buzzer / silencio).
  aplicarSalidas(estadoAlertas);
}
