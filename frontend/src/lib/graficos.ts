// Utilidades Chart.js (docs/09) con la paleta exacta de la plantilla Stitch:
// - Un gráfico por variable.
// - Eje X lineal en milisegundos con formato de hora local (sin adaptador de fechas extra).
// - Huecos mostrados como cortes (`spanGaps: false`).
// - Mediciones: línea continua. Predicciones: línea discontinua, otro color y etiqueta "Predicción".

import {
  Chart,
  LineController,
  LineElement,
  PointElement,
  LinearScale,
  Tooltip,
  Legend,
  Filler,
  type ChartDataset,
} from 'chart.js';

Chart.register(LineController, LineElement, PointElement, LinearScale, Tooltip, Legend, Filler);

export interface PuntoXY {
  x: number;
  y: number | null;
}

const COLOR_GRID = '#1c2b3c';
const COLOR_TEXTO = '#94a3b8';

function formatearTickTiempo(
  valor: string | number,
  escala: { min?: number; max?: number },
): string {
  const fecha = new Date(Number(valor));
  if (Number.isNaN(fecha.getTime())) return '';
  const rangoMs =
    escala.min !== undefined && escala.max !== undefined ? escala.max - escala.min : 0;
  if (rangoMs > 24 * 60 * 60 * 1000) {
    return fecha.toLocaleString('es-EC', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  }
  return fecha.toLocaleTimeString('es-EC', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export function crearGraficoSerie(
  canvas: HTMLCanvasElement,
  opciones: {
    etiqueta: string;
    unidad: string;
    color: string;
    puntos: PuntoXY[];
    discontinua?: boolean;
    rellenar?: boolean;
  },
): Chart<'line', PuntoXY[]> {
  const dataset: ChartDataset<'line', PuntoXY[]> = {
    label: opciones.etiqueta,
    data: opciones.puntos,
    borderColor: opciones.color,
    backgroundColor: (context) => {
      if (!opciones.rellenar) return 'transparent';
      const { chart } = context;
      const { ctx, chartArea } = chart;
      if (!chartArea) return `${opciones.color}26`;
      const gradiente = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom);
      gradiente.addColorStop(0, `${opciones.color}48`);
      gradiente.addColorStop(1, `${opciones.color}00`);
      return gradiente;
    },
    borderWidth: 2.25,
    borderDash: opciones.discontinua ? [6, 5] : undefined,
    pointRadius: opciones.puntos.length <= 80 ? 2.5 : 0,
    pointHoverRadius: 4.5,
    pointBackgroundColor: '#051424',
    pointBorderColor: opciones.color,
    pointBorderWidth: 2,
    tension: 0.22,
    fill: Boolean(opciones.rellenar),
    spanGaps: false,
  };

  return new Chart<'line', PuntoXY[]>(canvas, {
    type: 'line',
    data: { datasets: [dataset] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: 'nearest', axis: 'x', intersect: false },
      plugins: {
        legend: {
          display: false,
        },
        tooltip: {
          backgroundColor: '#1c2b3c',
          borderColor: 'rgba(255, 255, 255, 0.1)',
          borderWidth: 1,
          titleColor: '#d4e4fa',
          bodyColor: '#d4e4fa',
          padding: 10,
          callbacks: {
            title: (items) => {
              const rawX = items[0]?.parsed?.x;
              if (rawX === undefined || rawX === null) return '';
              return new Date(rawX).toLocaleString('es-EC', { hour12: false });
            },
            label: (ctx) => {
              const val = ctx.parsed.y;
              if (val === null || val === undefined) return `${ctx.dataset.label}: Sin lectura`;
              return `${ctx.dataset.label}: ${val} ${opciones.unidad}`.trim();
            },
          },
        },
      },
      scales: {
        x: {
          type: 'linear',
          grid: { display: false },
          border: { color: '#273647' },
          ticks: {
            color: COLOR_TEXTO,
            font: { family: 'JetBrains Mono, monospace', size: 10 },
            maxTicksLimit: 7,
            callback: function (valor) {
              return formatearTickTiempo(valor, this);
            },
          },
        },
        y: {
          grid: { color: COLOR_GRID, tickLength: 0 },
          border: { display: false, dash: [3, 3] },
          ticks: {
            color: COLOR_TEXTO,
            font: { family: 'JetBrains Mono, monospace', size: 10 },
            padding: 8,
          },
          title: {
            display: opciones.unidad.length > 0,
            text: opciones.unidad,
            color: COLOR_TEXTO,
            font: { family: 'JetBrains Mono, monospace', size: 10 },
          },
        },
      },
    },
  });
}

export function crearGraficoComparacion(
  canvas: HTMLCanvasElement,
  real: PuntoXY[],
  predicha: PuntoXY[],
): Chart<'line', PuntoXY[]> {
  return new Chart(canvas, {
    type: 'line',
    data: {
      datasets: [
        {
          label: 'Temperatura real (°C)',
          data: real,
          borderColor: '#7bd0ff',
          backgroundColor: 'transparent',
          borderWidth: 2.25,
          pointRadius: real.length <= 80 ? 2.5 : 0,
          pointHoverRadius: 4.5,
          pointBackgroundColor: '#051424',
          pointBorderColor: '#7bd0ff',
          pointBorderWidth: 2,
          tension: 0.2,
          spanGaps: false,
        },
        {
          label: 'Predicción ML (°C)',
          data: predicha,
          borderColor: '#4be277',
          backgroundColor: 'transparent',
          borderWidth: 2.25,
          borderDash: [6, 5],
          pointRadius: predicha.length <= 80 ? 2.5 : 0,
          pointHoverRadius: 4.5,
          pointBackgroundColor: '#051424',
          pointBorderColor: '#4be277',
          pointBorderWidth: 2,
          tension: 0.2,
          spanGaps: false,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: 'nearest', axis: 'x', intersect: false },
      plugins: {
        legend: {
          display: true,
          labels: { color: '#d4e4fa', font: { family: 'Plus Jakarta Sans, sans-serif', size: 12 } },
        },
        tooltip: {
          backgroundColor: '#1c2b3c',
          borderColor: 'rgba(255, 255, 255, 0.1)',
          borderWidth: 1,
          titleColor: '#d4e4fa',
          bodyColor: '#d4e4fa',
          callbacks: {
            title: (items) => {
              const rawX = items[0]?.parsed?.x;
              if (rawX === undefined || rawX === null) return '';
              return new Date(rawX).toLocaleString('es-EC', { hour12: false });
            },
            label: (ctx) => {
              const val = ctx.parsed.y;
              if (val === null || val === undefined) return `${ctx.dataset.label}: Sin dato`;
              return `${ctx.dataset.label}: ${val} °C`;
            },
          },
        },
      },
      scales: {
        x: {
          type: 'linear',
          grid: { display: false },
          border: { color: '#273647' },
          ticks: {
            color: COLOR_TEXTO,
            font: { family: 'JetBrains Mono, monospace', size: 10 },
            maxTicksLimit: 7,
            callback: function (valor) {
              return formatearTickTiempo(valor, this);
            },
          },
        },
        y: {
          grid: { color: COLOR_GRID },
          border: { display: false },
          ticks: {
            color: COLOR_TEXTO,
            font: { family: 'JetBrains Mono, monospace', size: 10 },
            padding: 8,
          },
          title: {
            display: true,
            text: '°C',
            color: COLOR_TEXTO,
            font: { family: 'JetBrains Mono, monospace', size: 10 },
          },
        },
      },
    },
  });
}

export function actualizarPuntosGrafico(
  grafico: Chart<'line', PuntoXY[]>,
  puntosPorDataset: PuntoXY[][],
): void {
  puntosPorDataset.forEach((puntos, indice) => {
    if (grafico.data.datasets[indice]) {
      grafico.data.datasets[indice].data = puntos;
    }
  });
  grafico.update('none');
}
