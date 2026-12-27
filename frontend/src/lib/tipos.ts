// Tipos TypeScript que reflejan exactamente el contrato JSON de docs/11_API_REST.md.

export type EstadoAlerta = 'normal' | 'advertencia' | 'critico';
export type ColorLed = 'verde' | 'amarillo' | 'rojo';
export type Resolucion = 'cruda' | '1m' | '5m' | '1h';
export type HorizonteMin = 15 | 30 | 60;

export interface ErrorApiRespuesta {
  error: {
    codigo: string;
    mensaje: string;
  };
}

export interface MedicionActual {
  recibida_en: string;
  antiguedad_s: number;
  vigente: boolean;
  temperatura: number | null;
  humedad: number | null;
  presion_hpa: number | null;
  iluminacion: number | null;
  estado_alerta: EstadoAlerta;
  buzzer_activo: boolean;
  buzzer_silenciado: boolean;
}

export interface RegistroMedicion {
  recibida_en: string;
  temperatura: number | null;
  humedad: number | null;
  presion_hpa: number | null;
  iluminacion: number | null;
  estado_alerta: EstadoAlerta;
  buzzer_activo: boolean;
  buzzer_silenciado: boolean;
  muestras?: number;
}

export interface RespuestaMediciones {
  resolucion: Resolucion;
  pagina: number;
  por_pagina: number;
  total: number;
  datos: RegistroMedicion[];
}

export interface EstadisticaVariable {
  min: number | null;
  max: number | null;
  media: number | null;
  validas: number;
}

export interface RespuestaEstadisticas {
  desde: string;
  hasta: string;
  muestras: number;
  variables: {
    temperatura: EstadisticaVariable;
    humedad: EstadisticaVariable;
    presion_hpa: EstadisticaVariable;
    iluminacion: EstadisticaVariable;
  };
  alertas: {
    normal: number;
    advertencia: number;
    critico: number;
  };
}

export interface RespuestaSistemaEstado {
  backend: 'en_linea';
  base_datos: 'conectada' | 'desconectada';
  serial: {
    estado: 'conectado' | 'desconectado';
    puerto: string | null;
  };
  arduino: {
    estado: 'en_linea' | 'sin_datos';
    ultimo_mensaje_en: string | null;
  };
  mensajes_descartados: number;
  pendientes_guardar: number;
}

export interface RespuestaAlertaEstado {
  estado_alerta: EstadoAlerta;
  led: ColorLed;
  buzzer_activo: boolean;
  buzzer_silenciado: boolean;
  desde: string;
  recibida_en: string;
  vigente: boolean;
}

export interface PrediccionDisponible {
  horizonte_min: HorizonteMin;
  disponible: true;
  origen: string;
  objetivo: string;
  temperatura_predicha: number;
  modelo: {
    id: number;
    algoritmo: string;
  };
}

export interface PrediccionNoDisponible {
  horizonte_min: HorizonteMin;
  disponible: false;
  motivo: 'sin_modelo' | 'historial_insuficiente' | 'desactualizada' | string;
}

export type ItemPrediccion = PrediccionDisponible | PrediccionNoDisponible;

export interface RespuestaPredicciones {
  datos: ItemPrediccion[];
}

export interface PuntoHistorialPrediccion {
  objetivo: string;
  predicha: number;
  real: number | null;
  modelo_id: number;
}

export interface RespuestaHistorialPredicciones {
  horizonte_min: HorizonteMin;
  datos: PuntoHistorialPrediccion[];
}

export interface MetricaModelo {
  id: number;
  horizonte_min: HorizonteMin;
  algoritmo: string;
  conjunto_variables: string;
  activo: boolean;
  mae_validacion: number;
  rmse_validacion: number;
  mae_prueba: number | null;
  rmse_prueba: number | null;
  filas_prueba: number;
  entrenado_en: string;
}

export interface RespuestaMetricasModelos {
  datos: MetricaModelo[];
}
