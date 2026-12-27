# Frontend de ClimaPredict (Dashboard Astro · Estilo Stitch)

Interfaz web estática desarrollada con **Astro 5**, **TypeScript estricto**, **Tailwind CSS 4** y **Chart.js 4**, siguiendo la estética visual de la plantilla `stitch_ecosense_ai_iot_dashboard/` (*EcoSense Precision Intelligence*), pero conectada exclusivamente al **hardware y contrato API real de ClimaPredict** (`docs/03`, `docs/05`, `docs/09`, `docs/11`).

Consume únicamente la API REST Flask (`/api/v1`) y nunca se conecta directamente a MySQL.

## Páginas

| Ruta | Contenido |
|---|---|
| `/` | **Overview:** cabecera con filtros rápidos (`1h`, `24h`, `7d`, `30d`), exportación CSV real, 4 tarjetas KPI con sparkline SVG real, gráficos 2×2 con gradientes, bus IoT (`Arduino UNO R3`, `DHT22`, `BMP180`, `LDR`) y última trama JSON reconstruida + espejo de LEDs/buzzer |
| `/monitoreo` | **Monitoreo ambiental:** diagnóstico por módulo físico real (`DHT22` con gauge circular de humedad y estimación Magnus, `BMP180`, `LDR` con barra relativa `0–1023`, espejo físico de LEDs `D4–D6`, buzzer `D7` y silencio `D8`) y bitácora serial reciente |
| `/historial` | Filtros por rango y resolución (`cruda`, `1m`, `5m`, `1h`), estadísticas resumidas, gráficos por variable y tabla paginada |
| `/predicciones` | Predicciones a 15, 30 y 60 min, comparación real contra predicho y tabla MAE/RMSE |

## Adaptaciones realizadas respecto a la plantilla Stitch

- Se sustituyeron los componentes ajenos al hardware real (`MQ-135`, `BME280`, `OLED SSD1306`, `SQLite`, `9600 baud`, avatar ficticio y protocolo `$ECO`) por los reales de ClimaPredict (`BMP180` en `0x77`, `LDR` en `A0`, `LEDs D4–D6`, `Buzzer D7`, `Pulsador D8`, `MySQL 8`, `115200 baud` y JSON de 7 campos).
- No se incluyen datos simulados ni *jitter* artificial en el cliente: todos los valores, sparklines, gauges, bitácora y exportación CSV provienen exclusivamente de la API REST Flask.

## Configuración

Copiar `.env.example` a `.env` dentro de `frontend/`:

```dotenv
PUBLIC_API_URL=http://127.0.0.1:8000/api/v1
```

## Ejecución

```bash
cd frontend
npm install
npm run dev
```

Verificación de tipos y compilación estática:

```bash
npm run check
npm run build
```

## Sistema visual (tokens Stitch en `src/styles/global.css`)

- Fondo raíz (`surface`): `#051424`
- Contenedores (`surface-container-low` / `surface-container`): `#0d1c2d` / `#122131`
- Acento primario (`primary` / `primary-container`): `#4be277` / `#22c55e`
- Acento secundario (`secondary` / `secondary-container`): `#7bd0ff` / `#00a6e0`
- Alerta / iluminación (`tertiary`): `#ffba61`
- Tipografías: `Plus Jakarta Sans` (interfaz y títulos), `JetBrains Mono` (métricas, etiquetas `label-caps` y datos seriales)
- Iconos: `Material Symbols Outlined`
