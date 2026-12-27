// Cliente HTTP tipado hacia la API REST Flask (docs/09 y docs/11).
// El frontend NUNCA se conecta directamente a MySQL.

import type {
  ErrorApiRespuesta,
  HorizonteMin,
  MedicionActual,
  Resolucion,
  RespuestaAlertaEstado,
  RespuestaEstadisticas,
  RespuestaHistorialPredicciones,
  RespuestaMediciones,
  RespuestaMetricasModelos,
  RespuestaPredicciones,
  RespuestaSistemaEstado,
} from './tipos';

const API_BASE_DEFAULT = 'http://127.0.0.1:8000/api/v1';
const TIMEOUT_MS = 4000;

export function obtenerUrlBaseApi(): string {
  const configurada = import.meta.env.PUBLIC_API_URL as string | undefined;
  return (configurada && configurada.trim().length > 0 ? configurada : API_BASE_DEFAULT).replace(
    /\/+$/,
    '',
  );
}

export class ErrorApi extends Error {
  readonly status: number;
  readonly codigo: string;

  constructor(status: number, codigo: string, mensaje: string) {
    super(mensaje);
    this.name = 'ErrorApi';
    this.status = status;
    this.codigo = codigo;
  }
}

async function solicitarGet<T>(
  ruta: string,
  params?: Record<string, string | number | boolean | undefined>,
): Promise<T> {
  const url = new URL(`${obtenerUrlBaseApi()}${ruta}`);
  if (params) {
    for (const [clave, valor] of Object.entries(params)) {
      if (valor !== undefined && valor !== '') {
        url.searchParams.set(clave, String(valor));
      }
    }
  }

  const controlador = new AbortController();
  const temporizador = window.setTimeout(() => controlador.abort(), TIMEOUT_MS);

  try {
    const respuesta = await fetch(url.toString(), {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controlador.signal,
    });

    if (!respuesta.ok) {
      let codigo = `http_${respuesta.status}`;
      let mensaje = `Error HTTP ${respuesta.status} al consultar la API.`;
      try {
        const cuerpo = (await respuesta.json()) as Partial<ErrorApiRespuesta>;
        if (cuerpo?.error?.codigo) codigo = cuerpo.error.codigo;
        if (cuerpo?.error?.mensaje) mensaje = cuerpo.error.mensaje;
      } catch {
        // Mantener mensaje genérico si el cuerpo no es JSON.
      }
      throw new ErrorApi(respuesta.status, codigo, mensaje);
    }

    return (await respuesta.json()) as T;
  } catch (error) {
    if (error instanceof ErrorApi) {
      throw error;
    }
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ErrorApi(0, 'tiempo_agotado', 'La API no respondió dentro de 4 segundos.');
    }
    throw new ErrorApi(0, 'api_no_disponible', 'No se pudo conectar con el backend Flask.');
  } finally {
    window.clearTimeout(temporizador);
  }
}

export function obtenerMedicionActual(): Promise<MedicionActual> {
  return solicitarGet<MedicionActual>('/mediciones/actual');
}

export function obtenerMediciones(params: {
  desde?: string;
  hasta?: string;
  resolucion?: Resolucion;
  pagina?: number;
  por_pagina?: number;
  orden?: 'asc' | 'desc';
}): Promise<RespuestaMediciones> {
  return solicitarGet<RespuestaMediciones>('/mediciones', params);
}

export function obtenerEstadisticas(params: {
  desde?: string;
  hasta?: string;
}): Promise<RespuestaEstadisticas> {
  return solicitarGet<RespuestaEstadisticas>('/estadisticas', params);
}

export function obtenerEstadoSistema(): Promise<RespuestaSistemaEstado> {
  return solicitarGet<RespuestaSistemaEstado>('/sistema/estado');
}

export function obtenerEstadoAlerta(): Promise<RespuestaAlertaEstado> {
  return solicitarGet<RespuestaAlertaEstado>('/alertas/estado');
}

export function obtenerPredicciones(): Promise<RespuestaPredicciones> {
  return solicitarGet<RespuestaPredicciones>('/predicciones');
}

export function obtenerHistorialPredicciones(params: {
  horizonte: HorizonteMin;
  desde?: string;
  hasta?: string;
}): Promise<RespuestaHistorialPredicciones> {
  return solicitarGet<RespuestaHistorialPredicciones>('/predicciones/historial', params);
}

export function obtenerMetricasModelos(soloActivos = true): Promise<RespuestaMetricasModelos> {
  return solicitarGet<RespuestaMetricasModelos>('/modelos/metricas', {
    solo_activos: soloActivos,
  });
}

export function formatearHoraLocal(iso: string | null | undefined): string {
  if (!iso) return '—';
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return '—';
  return fecha.toLocaleTimeString('es-EC', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

export function formatearFechaHoraLocal(iso: string | null | undefined): string {
  if (!iso) return '—';
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return '—';
  return fecha.toLocaleString('es-EC', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}
