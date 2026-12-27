#ifndef CLIMAPREDICT_ALERTAS_H
#define CLIMAPREDICT_ALERTAS_H

#include <stdint.h>
#include "tipos.h"

// Inicializa el estado interno del módulo de alertas y buzzer.
void inicializarEstadoAlertas(EstadoAlertaSistema& estado);

// Evalúa una variable individual aplicando histéresis respecto a su nivel anterior.
NivelAlerta evaluarNivelVariable(
    float valor,
    NivelAlerta anterior,
    float advMin,
    float advMax,
    float critMin,
    float critMax,
    float histeresis);

// Evalúa el nivel global de alerta a partir de la lectura actual.
// Si temperatura, humedad o presión son inválidas, el nivel global será al menos ADVERTENCIA.
void evaluarAlertas(EstadoAlertaSistema& estado, const LecturaSensores& lectura);

// Actualiza la máquina de estados y el patrón intermitente del buzzer.
// Debe llamarse en cada iteración del bucle principal con el tiempo en ms.
void actualizarMaquinaBuzzer(
    EstadoAlertaSistema& estado,
    bool eventoPulsacion,
    uint32_t ahoraMs);

// True durante todo el estado SONANDO (también en la fase apagada del patrón).
bool estaBuzzerActivo(const EstadoAlertaSistema& estado);

// True únicamente durante el estado SILENCIADO.
bool estaBuzzerSilenciado(const EstadoAlertaSistema& estado);

// Representación textual del nivel para el protocolo JSON.
const char* nombreEstadoAlerta(NivelAlerta nivel);

#endif  // CLIMAPREDICT_ALERTAS_H
