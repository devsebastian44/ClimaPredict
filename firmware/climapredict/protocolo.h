#ifndef CLIMAPREDICT_PROTOCOLO_H
#define CLIMAPREDICT_PROTOCOLO_H

#include "tipos.h"

// Emite una única línea JSON (ASCII, terminada en '\n') por el puerto serial,
// cumpliendo exactamente el esquema definido en docs/05_PROTOCOLO_COMUNICACION.md.
void emitirMedicionJson(const LecturaSensores& lectura, const EstadoAlertaSistema& estado);

#endif  // CLIMAPREDICT_PROTOCOLO_H
