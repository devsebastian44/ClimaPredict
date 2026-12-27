#ifndef CLIMAPREDICT_SENSORES_H
#define CLIMAPREDICT_SENSORES_H

#include "tipos.h"

// Inicializa el bus I2C (con timeout de seguridad), el DHT22 y el BMP180.
void inicializarSensores();

// Realiza un ciclo de lectura de DHT22, BMP180 y LDR, validando rangos físicos.
// Si un sensor falla, su bandera *Valida queda en false para emitirse como null.
void leerSensores(LecturaSensores& lectura);

#endif  // CLIMAPREDICT_SENSORES_H
