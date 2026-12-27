# ClimaPredict

![Arduino](https://img.shields.io/badge/Arduino-UNO_R3-00979D?style=flat&logo=arduino&logoColor=white)
![C++](https://img.shields.io/badge/C++-17-00599C?style=flat&logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1.2-000000?style=flat&logo=flask&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.0.16+-4479A1?style=flat&logo=mysql&logoColor=white)
![Astro](https://img.shields.io/badge/Astro-7-BC52EE?style=flat&logo=astro&logoColor=white)

## 🧠 Overview

**ClimaPredict** es una estación de monitoreo ambiental con predicción de temperatura. Integra hardware (IoT), backend, base de datos, machine learning y un dashboard web, todo pensado para ejecutarse en local.

Un Arduino UNO R3 mide temperatura, humedad, presión atmosférica e iluminación relativa, evalúa alertas y envía cada lectura como JSON por USB serial. Un backend en Python valida y almacena esos datos en MySQL, ejecuta modelos predictivos a 15, 30 y 60 minutos y los expone mediante una API REST de solo lectura que consume un dashboard construido con Astro.

```mermaid
flowchart LR
    S["DHT22 · BMP180 · LDR"] --> A["Arduino UNO R3"]
    A -->|"JSON / USB 115200"| B["Backend Python"]
    B <--> DB[("MySQL 8")]
    T["Entrenamiento ML"] <--> DB
    T --> M["Artefactos .joblib"]
    M --> B
    B -->|"API REST /api/v1"| F["Dashboard Astro"]
```

## ⚙️ Features

### Estación física (firmware)

- Lectura cada 5 segundos, sin bloquear el ciclo principal.
- LED verde, amarillo o rojo según el estado: `normal`, `advertencia` o `critico`.
- Umbrales de temperatura y humedad con histéresis. El fallo de un sensor de temperatura, humedad o presión impide reportar estado normal.
- Buzzer intermitente en estado crítico, silenciable durante 60 segundos con un pulsador con antirrebote.

### Ingesta y persistencia

- Detección automática del puerto serial (Arduino y CH340) y reconexión con esperas progresivas.
- Validación estricta de cada trama: tamaño, ASCII, esquema, tipos, rangos y coherencia del buzzer.
- Cola en memoria de hasta 720 mediciones (cerca de 1 hora) si MySQL deja de responder.

### Machine Learning

- Modelos por horizonte de 15, 30 y 60 minutos: regresión lineal y Random Forest, comparados contra una línea base de persistencia.
- Cinco conjuntos de variables (A–E) con rezagos, medias móviles y codificación cíclica de la hora.
- División cronológica 70/15/15 con purga para evitar fuga temporal.
- Métricas MAE y RMSE, y verificación SHA-256 de cada artefacto antes de cargarlo.

### API REST

| Endpoint (`GET`, prefijo `/api/v1`) | Descripción |
|---|---|
| `/mediciones/actual` | Última lectura y su vigencia |
| `/mediciones` | Historial paginado (`cruda`, `1m`, `5m`, `1h`) |
| `/estadisticas` | Estadísticas por rango de fechas |
| `/sistema/estado` | Estado de base de datos, serial y Arduino |
| `/alertas/estado` | Alerta activa y desde cuándo |
| `/predicciones` | Predicciones vigentes por horizonte |
| `/predicciones/historial` | Valor real frente a predicho (`horizonte` obligatorio) |
| `/modelos/metricas` | Métricas de los modelos |

### Dashboard

- Vistas de resumen, monitoreo ambiental, historial y predicciones.
- Sondeo periódico que se pausa cuando la pestaña está oculta.

## 🛠️ Tech Stack

| Capa | Tecnologías |
|---|---|
| Hardware | Arduino UNO R3, DHT22, BMP180, módulo LDR, LEDs, buzzer, pulsador |
| Firmware | C++ (Arduino), librerías DHT y Adafruit |
| Backend | Python, Flask, PySerial, mysql-connector-python, python-dotenv |
| Datos y ML | pandas, NumPy, scikit-learn, joblib |
| Base de datos | MySQL 8.0.16+ (InnoDB) |
| Frontend | Astro, TypeScript, Tailwind CSS 4, Chart.js |
| Calidad | pytest, Ruff, pruebas C++17, GitHub Actions |

## 📦 Installation

### Requisitos

- Python 3.12 (versión usada en CI)
- Node.js 22.23.4 o superior
- MySQL Server 8.0.16 o superior
- Arduino IDE o `arduino-cli`
- Git

### 1. Clonar el repositorio

```bash
git clone https://github.com/devsebastian44/ClimaPredict.git
cd ClimaPredict
```

### 2. Entorno de Python

```bash
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Base de datos

Copie `database/usuarios_permisos.sql.example`, reemplace la contraseña de ejemplo y ejecute ambos scripts como administrador:

```bash
mysql -u root -p -e "source database/schema.sql"
mysql -u root -p -e "source database/usuarios_permisos.sql"
```

### 4. Variables de entorno

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env
```

Configure al menos estas variables en `.env`:

| Variable | Descripción | Ejemplo |
|---|---|---|
| `DB_PASSWORD` | Contraseña del usuario de la aplicación | — |
| `SERIAL_PORT` | Puerto del Arduino | `auto`, `COM3` |
| `FRONTEND_ORIGIN` | Origen permitido por CORS | `http://127.0.0.1:4321` |
| `ZONA_HORARIA` | Zona IANA de la estación | `America/Guayaquil` |

### 5. Dashboard

```bash
cd frontend
npm ci
cd ..
```

### 6. Firmware

Instale las librerías indicadas en `firmware/libraries.txt`, abra `firmware/climapredict/climapredict.ino`, seleccione **Arduino UNO** y cargue el sketch.

| Componente | Pin |
|---|---|
| DHT22 (DATA, con pull-up) | D2 |
| BMP180 (SDA / SCL) | A4 / A5 |
| LDR (salida analógica) | A0 |
| LED verde / amarillo / rojo (220 Ω) | D4 / D5 / D6 |
| Buzzer activo | D7 |
| Pulsador (a GND) | D8 |

#### Esquema en simulador

![Simulador del circuito ClimaPredict con Arduino UNO R3, DHT22, BMP180, LDR, LEDs, buzzer y pulsador](img/simulador_circuito.png)

> Diagrama de referencia en simulador. En montaje físico real, comprobar previamente las verificaciones eléctricas `P1`–`P4` (en particular niveles lógicos 3,3 V / 5 V del BMP180 y pull-up del DHT22) descritas en [`docs/03_ARQUITECTURA_HARDWARE.md`](docs/03_ARQUITECTURA_HARDWARE.md).

## ▶️ Usage

### Iniciar el sistema

Cierre el Monitor Serie de Arduino antes de iniciar el backend, ya que ambos usan el mismo puerto.

```bash
# Terminal 1: backend (API en http://127.0.0.1:8000/api/v1)
python -m backend.main

# Terminal 2: dashboard (http://127.0.0.1:4321)
cd frontend
npm run dev
```

### Entrenar los modelos

El entrenamiento es manual y requiere historial suficiente: al menos 1000 filas de entrenamiento y 200 de prueba por horizonte.

```bash
python -m machine_learning.entrenar

# Evaluar sin activar modelos
python -m machine_learning.entrenar --sin-activar

# Limitar el rango de datos
python -m machine_learning.entrenar --desde 2026-01-01T00:00:00Z --hasta 2026-02-01T00:00:00Z
```

Con `ML_EXCLUSIONES` puede descartar periodos de manipulación o traslado de la estación.

### Utilidades y pruebas

```bash
# Listar puertos seriales
python scripts/listar_puertos.py

# Validar el protocolo sin hardware
python scripts/probar_sin_hardware.py

# Pruebas y linter de Python
pip install -r requirements-dev.txt
python -m pytest -v
python -m ruff check backend machine_learning scripts tests

# Pruebas del firmware en PC
g++ -std=c++17 -Wall -Wextra -Werror -Ifirmware/climapredict \
  tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
./test_alertas

# Verificar y compilar el dashboard
cd frontend && npm run build
```

## 📁 Project Structure

```text
ClimaPredict/
├── .github/               # CI y plantillas de colaboración
├── backend/
│   ├── api/               # Rutas REST
│   ├── db/                # Pool de conexiones y repositorios
│   ├── serial_io/         # Lector serial y validador de tramas
│   ├── servicios/         # Ingesta, estado, estadísticas y predicciones
│   ├── app.py             # Fábrica Flask, CORS y errores
│   ├── config.py          # Carga y validación del entorno
│   └── main.py            # Punto de entrada
├── database/              # Esquema SQL y usuario de mínimo privilegio
├── docs/                  # Documentación técnica
├── firmware/climapredict/ # Sketch, sensores, alertas, actuadores y protocolo
├── frontend/src/          # Páginas, componentes y cliente de la API
├── img/                   # Imagen del circuito en simulador
├── machine_learning/
│   ├── climapredict_ml/   # Datos, características, modelos y evaluación
│   └── entrenar.py        # Entrenamiento manual
├── scripts/               # Diagnóstico sin hardware y puertos
├── tests/                 # Pruebas unitarias, de integración y de firmware
├── .env.example
├── requirements.txt
└── requirements-dev.txt
```

## 🔐 Security

### Controles presentes en el código

- API de solo lectura, enlazada por defecto a `127.0.0.1`.
- CORS limitado a un único origen y cabecera `X-Content-Type-Options: nosniff`.
- Usuario MySQL de la aplicación sin permisos de borrado ni de modificación del esquema.
- Entrada serial tratada como no confiable.
- Verificación SHA-256 previa a la deserialización de modelos.
- Secretos fuera del control de versiones, con comprobación en CI y auditoría `npm audit`.

### Consideraciones

- **La API no tiene autenticación.** No cambie `API_HOST` para exponerla a una red sin añadir autenticación, TLS y un servidor WSGI de producción.
- **Los archivos `joblib` pueden ejecutar código al cargarse.** El hash se guarda en la base de datos, por lo que no protege frente a un atacante que pueda modificar a la vez la base y los artefactos. Use solo modelos generados localmente.
- **Las variables `PUBLIC_*` son visibles en el navegador.** No coloque secretos en ellas.
- **El dashboard carga fuentes desde Google Fonts**, lo que genera peticiones a terceros.
- **No es un sistema de seguridad certificado.** Los umbrales son operativos, no estándares sanitarios ni meteorológicos, y la iluminación es un valor relativo, no lux calibrados.

## 🚀 Roadmap

- [ ] Autenticación y despliegue con servidor WSGI para acceso en red.
- [ ] Contenedores (Docker Compose) para MySQL, backend y dashboard.
- [ ] Reentrenamiento programado y seguimiento de la degradación de los modelos.
- [ ] Política de retención o particionado de mediciones antiguas.
- [ ] Persistencia en disco de la cola de reintento para sobrevivir a reinicios.
- [ ] Exportación del historial a CSV.
- [ ] Umbrales configurables sin recompilar el firmware.
- [ ] Notificaciones remotas ante alertas críticas.

## 📄 License

No se detectó un archivo de licencia en el repositorio. Por inferencia, se aplican todos los derechos reservados al autor hasta que se publique una licencia explícita.

## 👨‍💻 Author

**Devsebastian44**

[![GitHub](https://img.shields.io/badge/GitHub-devsebastian44-181717?style=flat&logo=github)](https://github.com/devsebastian44)