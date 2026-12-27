# 10. Estructura del proyecto

Estructura **real actual** del repositorio ClimaPredict. Al tratarse de un sistema híbrido (firmware embebido C/C++, backend/API Python, base de datos MySQL, Machine Learning y frontend web Astro/TypeScript), se organiza por **dominio/módulo** en la raíz en lugar de agrupar todo bajo una única carpeta `src/`.

```text
ClimaPredict/
├── README.md                    Documentación principal (Windows, Linux y macOS)
├── .gitignore                   Excluye .env, .venv/, logs/, artefactos, node_modules/, dist/
├── .env.example                 Plantilla de configuración de backend y ML
├── requirements.txt             Dependencias de ejecución (Python)
├── requirements-dev.txt         Dependencias de desarrollo y pruebas (pytest, ruff)
├── firmware/                    Estación física Arduino UNO R3 (C/C++)
│   ├── README.md                Placa, librerías, checklist P1–P4 y carga
│   ├── libraries.txt            Lista de librerías de Arduino IDE
│   └── climapredict/            Sketch modular (ver documento 04)
├── backend/                     Servicio local Flask, ingesta serial e inferencia
│   ├── __init__.py
│   ├── main.py                  Punto de entrada (`python -m backend.main`)
│   ├── app.py                   Fábrica Flask, CORS y manejo de errores JSON
│   ├── config.py                Carga y validación de variables de entorno
│   ├── api/                     __init__.py, rutas.py (GET /api/v1)
│   ├── serial_io/               __init__.py, lector.py, validador.py
│   ├── servicios/               __init__.py, ingesta.py, estado.py,
│   │                            estadisticas.py, predicciones.py
│   └── db/                      __init__.py, conexion.py, repositorios.py
├── database/                    Esquema y permisos MySQL Server 8
│   ├── README.md
│   ├── schema.sql               Tablas, claves, CHECK e índices (UTC)
│   └── usuarios_permisos.sql.example
├── machine_learning/            Pipeline de datos, entrenamiento y artefactos
│   ├── __init__.py
│   ├── entrenar.py              CLI manual (`python -m machine_learning.entrenar`)
│   └── climapredict_ml/         __init__.py, datos.py, caracteristicas.py,
│                                modelos.py, evaluacion.py, artefactos.py
├── frontend/                    Dashboard web estático (Astro 7 + TS + Tailwind + Chart.js)
│   ├── README.md
│   ├── package.json
│   ├── package-lock.json
│   ├── astro.config.mjs
│   ├── tsconfig.json
│   ├── .env.example
│   ├── public/favicon.svg
│   └── src/
│       ├── layouts/             Base.astro
│       ├── pages/               index.astro, monitoreo.astro, historial.astro, predicciones.astro
│       ├── components/          TarjetaVariable, EstadoEstacion, IndicadorConexion,
│       │                        Grafico, TablaMediciones, TarjetaPrediccion
│       ├── lib/                 api.ts, sondeo.ts, graficos.ts, tipos.ts
│       └── styles/              global.css
├── scripts/                     Utilidades operativas sin hardware y diagnóstico
│   ├── README.md
│   ├── listar_puertos.py
│   └── probar_sin_hardware.py
├── tests/                       Pruebas automatizadas por capa
│   ├── unit/                    test_validador.py, test_caracteristicas.py,
│   │                            test_evaluacion.py, test_config.py, test_modelos_ml.py
│   ├── integration/             test_api.py, test_ingesta.py, test_repositorios.py
│   └── firmware/                test_alertas.cpp
└── docs/                        Especificación técnica (01–14) e informe de auditoría (15)
```

## Decisiones de organización (por qué no se usan `src/`, `configs/` ni `data/` en la raíz)

- **`src/` en raíz:** se descarta porque el proyecto mezcla cuatro ecosistemas distintos (`Arduino`, `Python`, `MySQL`, `Astro`). `frontend/src/` ya utiliza `src/` internamente, mientras que `backend/` y `machine_learning/` son paquetes Python importables (`python -m backend.main`, `python -m machine_learning.entrenar`).
- **`configs/` en raíz:** no aporta valor actualmente porque `.env.example`, `astro.config.mjs` y `tsconfig.json` deben permanecer en sus respectivas raíces de herramienta.
- **`data/` en raíz:** innecesaria porque los datos reales se almacenan en MySQL Server 8 y no se versionan datasets sintéticos. Los modelos entrenados se guardan en `machine_learning/artefactos/` (excluido de Git).

## Reglas de dependencia

- `backend` puede importar `machine_learning.climapredict_ml`; nunca al revés.
- `machine_learning/entrenar.py` puede usar `backend.config` y `backend.db` para acceder a MySQL.
- `frontend` solo conoce el contrato HTTP (`/api/v1`).
- `backend/api` no importa `backend/db` directamente: pasa por `backend/servicios`.
