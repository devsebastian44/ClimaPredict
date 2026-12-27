# 09. Arquitectura del frontend

## Enfoque

Astro en modo estático, lógica de cliente en TypeScript, estilos con Tailwind CSS y gráficos con Chart.js. Consume exclusivamente la API REST. No se necesita React ni otra librería de interfaz.

```mermaid
flowchart LR
    API["API Flask"] --> CL["lib/api.ts<br/>fetch tipado"]
    CL --> PO["lib/sondeo.ts"]
    PO --> CO["Componentes"]
    CL --> CH["lib/graficos.ts<br/>Chart.js"]
    CO --> PG["Páginas Astro"]
    CH --> PG
```

## Páginas

| Ruta | Contenido |
|---|---|
| `/` | Valores actuales, estado de la estación, conexión y gráfico de la última hora |
| `/historial` | Filtro de fechas, gráficos, estadísticas y tabla paginada |
| `/predicciones` | Predicciones a 15, 30 y 60 min, real contra predicho y métricas |

## Componentes

| Componente | Muestra |
|---|---|
| `TarjetaVariable.astro` | Valor, unidad y hora |
| `EstadoEstacion.astro` | Estado general, LEDs, buzzer y silencio |
| `IndicadorConexion.astro` | Backend, base de datos, serial y Arduino |
| `Grafico.astro` | Contenedor de un gráfico |
| `TablaMediciones.astro` | Historial |
| `TarjetaPrediccion.astro` | Valor, horizonte, instante objetivo y modelo |

Layout común `Base.astro` con navegación.

## Actualización

| Datos | Frecuencia |
|---|---|
| Medición actual, alertas, conexión | 5 s |
| Gráficos y predicciones | 60 s |

No lanzar una petición si la anterior sigue pendiente; cancelar a los 4 s y pausar con la pestaña oculta.

## Estados de la interfaz

| Situación | Presentación |
|---|---|
| Cargando | Marcadores de posición |
| Backend inaccesible | Aviso visible; últimos valores atenuados con su hora |
| Arduino sin datos | «Sin datos de la estación», valores marcados como no vigentes |
| Campo `null` | «Sin lectura», nunca 0 |
| Sin modelo o sin historial | Explicar el motivo que devuelve la API |

## Gráficos

- Un gráfico por variable, porque las escalas son distintas.
- Eje X lineal en milisegundos con formato de hora local; así se respetan los huecos sin añadir un adaptador de fechas.
- Los huecos se muestran como cortes (`spanGaps: false`).
- Mediciones: línea continua. Predicciones: línea discontinua, otro color y etiqueta «Predicción».
- Iluminación: rotulada «Iluminación relativa (0–1023)».

## Diseño y accesibilidad

Rejilla de 1 columna en móvil, 2 en tableta y 4 en escritorio. Cada estado se indica con texto además de color. El dashboard indica que los LEDs y el buzzer son **el estado reportado por la estación**; no los controla. Insertar datos con `textContent`, no con `innerHTML`.

## Configuración

`frontend/.env`: `PUBLIC_API_URL=http://127.0.0.1:8000/api/v1`. Las variables `PUBLIC_` son visibles en el navegador: no poner secretos.
