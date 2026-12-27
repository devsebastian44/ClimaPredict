#ifndef CLIMAPREDICT_ACTUADORES_H
#define CLIMAPREDICT_ACTUADORES_H

#include <stdint.h>
#include "tipos.h"

// Configura pines de LEDs, buzzer y pulsador (INPUT_PULLUP) en estado seguro inicial.
void inicializarActuadores();

// Actualiza el antirrebote del pulsador (activo en LOW).
// Devuelve true una sola vez por pulsación válida (flanco de suelto a presionado).
bool actualizarPulsador(uint32_t ahoraMs);

// Refleja el estado del sistema en los tres LEDs (solo uno encendido) y en el buzzer.
void aplicarSalidas(const EstadoAlertaSistema& estado);

#endif  // CLIMAPREDICT_ACTUADORES_H
