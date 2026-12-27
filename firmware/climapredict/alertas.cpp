#include "alertas.h"
#include "config.h"

void inicializarEstadoAlertas(EstadoAlertaSistema& estado) {
  estado.tieneMedicion = false;
  estado.nivelTemperatura = ALERTA_NORMAL;
  estado.nivelHumedad = ALERTA_NORMAL;
  estado.nivelGlobal = ALERTA_NORMAL;
  estado.estadoBuzzer = BUZZER_INACTIVO;
  estado.buzzerEncendido = false;
  estado.inicioFaseMs = 0UL;
  estado.inicioSilencioMs = 0UL;
}

NivelAlerta evaluarNivelVariable(
    float valor,
    NivelAlerta anterior,
    float advMin,
    float advMax,
    float critMin,
    float critMax,
    float histeresis) {
  const float hCritico = (anterior == ALERTA_CRITICO) ? histeresis : 0.0f;
  const float hAdvertencia = (anterior >= ALERTA_ADVERTENCIA) ? histeresis : 0.0f;

  if (valor < (critMin + hCritico) || valor > (critMax - hCritico)) {
    return ALERTA_CRITICO;
  }
  if (valor < (advMin + hAdvertencia) || valor > (advMax - hAdvertencia)) {
    return ALERTA_ADVERTENCIA;
  }
  return ALERTA_NORMAL;
}

void evaluarAlertas(EstadoAlertaSistema& estado, const LecturaSensores& lectura) {
  NivelAlerta global = ALERTA_NORMAL;

  if (lectura.temperaturaValida) {
    estado.nivelTemperatura = evaluarNivelVariable(
        lectura.temperatura,
        estado.nivelTemperatura,
        TEMP_ADV_MIN,
        TEMP_ADV_MAX,
        TEMP_CRIT_MIN,
        TEMP_CRIT_MAX,
        TEMP_HISTERESIS);
    if (estado.nivelTemperatura > global) {
      global = estado.nivelTemperatura;
    }
  } else {
    estado.nivelTemperatura = ALERTA_NORMAL;
  }

  if (lectura.humedadValida) {
    estado.nivelHumedad = evaluarNivelVariable(
        lectura.humedad,
        estado.nivelHumedad,
        HUM_ADV_MIN,
        HUM_ADV_MAX,
        HUM_CRIT_MIN,
        HUM_CRIT_MAX,
        HUM_HISTERESIS);
    if (estado.nivelHumedad > global) {
      global = estado.nivelHumedad;
    }
  } else {
    estado.nivelHumedad = ALERTA_NORMAL;
  }

  // Presión e iluminación no generan alertas por umbral en la versión inicial,
  // pero un fallo de DHT22 o BMP180 impide afirmar que todo esté en rango.
  if (!lectura.temperaturaValida || !lectura.humedadValida || !lectura.presionValida) {
    if (global < ALERTA_ADVERTENCIA) {
      global = ALERTA_ADVERTENCIA;
    }
  }

  estado.nivelGlobal = global;
  estado.tieneMedicion = true;
}

void actualizarMaquinaBuzzer(
    EstadoAlertaSistema& estado,
    bool eventoPulsacion,
    uint32_t ahoraMs) {
  const bool esCritico = estado.tieneMedicion && (estado.nivelGlobal == ALERTA_CRITICO);

  switch (estado.estadoBuzzer) {
    case BUZZER_INACTIVO:
      if (esCritico) {
        estado.estadoBuzzer = BUZZER_SONANDO;
        estado.buzzerEncendido = true;
        estado.inicioFaseMs = ahoraMs;
      } else {
        estado.buzzerEncendido = false;
      }
      break;

    case BUZZER_SONANDO:
      if (!esCritico) {
        estado.estadoBuzzer = BUZZER_INACTIVO;
        estado.buzzerEncendido = false;
      } else if (eventoPulsacion) {
        // Solo una pulsación en SONANDO activa el silenciamiento temporal.
        estado.estadoBuzzer = BUZZER_SILENCIADO;
        estado.buzzerEncendido = false;
        estado.inicioSilencioMs = ahoraMs;
      } else if (static_cast<uint32_t>(ahoraMs - estado.inicioFaseMs) >= BUZZER_PERIODO_MS) {
        estado.buzzerEncendido = !estado.buzzerEncendido;
        estado.inicioFaseMs = ahoraMs;
      }
      break;

    case BUZZER_SILENCIADO:
      if (!esCritico) {
        // Si la condición crítica desaparece, el silencio se cancela.
        estado.estadoBuzzer = BUZZER_INACTIVO;
        estado.buzzerEncendido = false;
      } else if (static_cast<uint32_t>(ahoraMs - estado.inicioSilencioMs) >= SILENCIO_MS) {
        estado.estadoBuzzer = BUZZER_SONANDO;
        estado.buzzerEncendido = true;
        estado.inicioFaseMs = ahoraMs;
      } else {
        // Las pulsaciones durante el silencio se ignoran (no acumulan ni prolongan).
        estado.buzzerEncendido = false;
      }
      break;
  }
}

bool estaBuzzerActivo(const EstadoAlertaSistema& estado) {
  return estado.estadoBuzzer == BUZZER_SONANDO;
}

bool estaBuzzerSilenciado(const EstadoAlertaSistema& estado) {
  return estado.estadoBuzzer == BUZZER_SILENCIADO;
}

const char* nombreEstadoAlerta(NivelAlerta nivel) {
  switch (nivel) {
    case ALERTA_ADVERTENCIA:
      return "advertencia";
    case ALERTA_CRITICO:
      return "critico";
    case ALERTA_NORMAL:
    default:
      return "normal";
  }
}
