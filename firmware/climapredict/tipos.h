#ifndef CLIMAPREDICT_TIPOS_H
#define CLIMAPREDICT_TIPOS_H

#include <stdint.h>

// Niveles ordenados: NORMAL < ADVERTENCIA < CRITICO
enum NivelAlerta : uint8_t {
  ALERTA_NORMAL = 0,
  ALERTA_ADVERTENCIA = 1,
  ALERTA_CRITICO = 2
};

// Estados de la máquina del buzzer (docs/04)
enum EstadoBuzzer : uint8_t {
  BUZZER_INACTIVO = 0,
  BUZZER_SONANDO = 1,
  BUZZER_SILENCIADO = 2
};

// Lectura cruda validada de los sensores en un ciclo de medición.
struct LecturaSensores {
  float temperatura;
  bool temperaturaValida;

  float humedad;
  bool humedadValida;

  float presionHpa;
  bool presionValida;

  int16_t iluminacion;
  bool iluminacionValida;
};

// Estado interno del subsistema de alertas y buzzer (sin dependencias de Arduino).
struct EstadoAlertaSistema {
  bool tieneMedicion;

  NivelAlerta nivelTemperatura;
  NivelAlerta nivelHumedad;
  NivelAlerta nivelGlobal;

  EstadoBuzzer estadoBuzzer;
  bool buzzerEncendido;       // Salida física instantánea (respeta el patrón intermitente)
  uint32_t inicioFaseMs;      // Último cambio de fase ON/OFF del buzzer
  uint32_t inicioSilencioMs;  // Instante en que inició el silenciamiento
};

#endif  // CLIMAPREDICT_TIPOS_H
