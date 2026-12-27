# ClimaPredict

[![CI](https://github.com/devsebastian44/ClimaPredict/actions/workflows/ci.yml/badge.svg)](https://github.com/devsebastian44/ClimaPredict/actions/workflows/ci.yml)

**Laboratorio Inteligente de Monitoreo, Análisis y Predicción Ambiental**

ClimaPredict integra una estación física basada en **Arduino UNO R3** con una plataforma local de software que recopila variables ambientales, transmite mediciones por USB Serial en formato JSON, las valida y almacena en MySQL, las analiza y visualiza en un dashboard web con Astro, y entrena modelos de Machine Learning para predecir la temperatura a **15, 30 y 60 minutos**.

## Tabla de contenido

1. [Objetivos](#1-objetivos)
2. [Características](#2-características)
3. [Hardware definitivo](#3-hardware-definitivo)
4. [Tecnologías](#4-tecnologías)
5. [Arquitectura](#5-arquitectura)
6. [Estructura de directorios](#6-estructura-de-directorios)
7. [Requisitos por sistema operativo](#7-requisitos-por-sistema-operativo)
8. [Instalación (Windows, Linux y macOS)](#8-instalación-windows-linux-y-macos)
9. [Configuración y variables de entorno](#9-configuración-y-variables-de-entorno)
10. [Configuración e inicio de MySQL 8](#10-configuración-e-inicio-de-mysql-8)
11. [Configuración del puerto serial](#11-configuración-del-puerto-serial)
12. [Ejecución](#12-ejecución)
13. [Firmware y carga en Arduino UNO R3](#13-firmware-y-carga-en-arduino-uno-r3)
14. [Machine Learning](#14-machine-learning)
15. [Pruebas y validación](#15-pruebas-y-validación)
16. [Solución de problemas por sistema operativo](#16-solución-de-problemas-por-sistema-operativo)
17. [Estado real de desarrollo](#17-estado-real-de-desarrollo)
18. [Cómo contribuir](#18-cómo-contribuir)
19. [Documentación técnica](#19-documentación-técnica)

---

## 1. Objetivos

1. Medir temperatura, humedad relativa, presión atmosférica e iluminación relativa cada 5 segundos.
2. Indicar localmente el estado ambiental mediante LEDs y buzzer activo, sin depender del ordenador.
3. Transmitir mediciones por USB Serial en JSON estrictamente validado.
4. Persistir el historial en MySQL 8 con marcas de tiempo en UTC.
5. Exponer lecturas, estadísticas, alertas y predicciones mediante una API REST local.
6. Visualizar datos reales, históricos y predicciones en un dashboard moderno y responsivo.
7. Entrenar y comparar modelos (persistencia, regresión lineal y Random Forest) para horizontes de 15, 30 y 60 minutos.

## 2. Características

- **Monitoreo autónomo:** evaluación de alertas con histéresis y control de LEDs/buzzer ejecutados en Arduino UNO R3 sin depender del backend.
- **Silenciamiento temporal:** pulsador con antirrebote (30 ms) que silencia el buzzer durante 60 s sin detener las mediciones ni los LEDs.
- **Protocolo robusto:** JSON ASCII de una línea con 7 campos exactos, rechazo de `NaN`/`Infinity`, validación de tipos/rangos y coherencia lógica.
- **Backend resiliente:** lectura serial en hilo dedicado (no bloquea HTTP), reconexión progresiva y cola FIFO en memoria (hasta 720 mediciones) ante caídas temporales de MySQL.
- **ML sin data leakage:** remuestreo `closed="left", label="right"` con regla ≥ 6/12 muestras, malla regular obligatoria `.asfreq("1min")`, purga cronológica 70/15/15, predicción del cambio `T(t+h) - T(t)` y carga segura verificada por SHA-256.
- **Dashboard técnico (estilo Stitch):** tema oscuro de alta legibilidad, actualización no bloqueante (5 s tiempo real / 60 s gráficos y predicciones), vistas `/`, `/monitoreo`, `/historial` y `/predicciones`, diferenciación visual entre mediciones reales y predicciones, y exportación CSV real.

## 3. Hardware definitivo

| Componente | Pin Arduino UNO R3 | Notas |
|---|---|---|
| Arduino UNO R3 | — | Alimentación por cable USB-A a USB-B |
| DHT22 (temperatura y humedad) | `D2` | Requiere pull-up 4,7–10 kΩ si es sensor suelto (ver `P2`) |
| BMP180 (presión atmosférica) | `A4` (SDA), `A5` (SCL) | I²C `0x77`; verificar niveles lógicos 3,3 V / 5 V (ver `P1`) |
| Módulo LDR (iluminación relativa) | `A0` | Lectura 0–1023 (no lux calibrados); calibrar `LDR_INVERTIDO` (`P4`) |
| LED verde + resistencia 220 Ω | `D4` | Estado `normal` |
| LED amarillo + resistencia 220 Ω | `D5` | Estado `advertencia` |
| LED rojo + resistencia 220 Ω | `D6` | Estado `critico` |
| Buzzer activo 5 V | `D7` | Medir consumo ≤ 20 mA antes de conectar directo (ver `P3`) |
| Pulsador táctil (4 pines) | `D8` | `INPUT_PULLUP`, activo en `LOW` |
| Protoboard 830 puntos y Dupont M-M | — | Sin componentes adicionales fuera de especificación |

## 4. Tecnologías

| Capa | Tecnologías |
|---|---|
| Firmware | C/C++, Arduino UNO R3, Arduino IDE |
| Backend | Python 3, Flask, PySerial, Pandas, NumPy, python-dotenv |
| Base de datos | MySQL Server 8.0.16+, MySQL Connector/Python |
| Machine Learning | Scikit-learn, Joblib, Pandas, NumPy |
| Frontend | Astro 7 (`^7.5.3`), TypeScript 5, Tailwind CSS 4, Chart.js 4 |
| Pruebas y calidad | pytest, ruff, g++ (C++17), astro check |

## 5. Arquitectura

```mermaid
flowchart LR
    S["DHT22 · BMP180 · LDR"] --> A["Arduino UNO R3"]
    B["Pulsador (D8)"] --> A
    A --> I["LEDs (D4–D6) y buzzer (D7)"]
    A -->|"USB Serial · JSON · 115200"| F["Backend Flask (127.0.0.1:8000)"]
    F <--> D[("MySQL 8 (UTC)")]
    D --> M["Entrenamiento ML (manual)"]
    M -->|"Artefactos .joblib + SHA-256"| F
    F -->|"API REST GET /api/v1"| W["Dashboard Astro (127.0.0.1:4321)"]
```

## 6. Estructura de directorios

```text
ClimaPredict/
├── .env.example                 Plantilla de variables de entorno (backend y ML)
├── .gitignore                   Excluye .env, .venv/, logs/, artefactos, node_modules/, dist/
├── requirements.txt             Dependencias de ejecución (backend y ML)
├── requirements-dev.txt         Dependencias de desarrollo y pruebas
├── firmware/                    Estación física Arduino UNO R3 (C/C++)
│   ├── README.md                Placa, librerías, checklist P1–P4 y carga
│   ├── libraries.txt            Lista de librerías de Arduino IDE
│   └── climapredict/            Sketch modular Arduino UNO R3
├── backend/
│   ├── main.py                  Punto de entrada (`python -m backend.main`)
│   ├── app.py                   Fábrica Flask, CORS y manejo de errores JSON
│   ├── config.py                Carga y validación de variables de entorno
│   ├── api/rutas.py             Endpoints REST GET /api/v1
│   ├── serial_io/               Lector con reconexión y validador puro JSON
│   ├── servicios/               Ingesta resiliente, estado, estadísticas y predicciones
│   └── db/                      Pool MySQL (UTC) y repositorios SQL parametrizados
├── database/
│   ├── schema.sql               Esquema MySQL 8.0.16+ (4 tablas, CHECK e índices)
│   ├── usuarios_permisos.sql.example
│   └── README.md
├── machine_learning/
│   ├── entrenar.py              CLI manual (`python -m machine_learning.entrenar`)
│   └── climapredict_ml/         Datos, características, evaluación, modelos y artefactos
├── frontend/
│   ├── package.json             Astro 7, TypeScript, Tailwind CSS, Chart.js y overrides svgo
│   ├── .env.example             PUBLIC_API_URL
│   └── src/                     layouts/, pages/, components/, lib/, styles/
├── scripts/
│   ├── listar_puertos.py        Detección de puertos seriales Arduino / CH340
│   └── probar_sin_hardware.py   Prueba local de validación JSON sin Arduino ni DB
├── tests/
│   ├── firmware/test_alertas.cpp
│   ├── unit/                    Pruebas unitarias Python (validador, config, ML)
│   └── integration/             Pruebas de ingesta, contrato API y repositorios
└── docs/                        Especificación (01–14) e informe de auditoría (15)
```

## 7. Requisitos por sistema operativo

### Requisitos comunes

- **Puerto USB** disponible para Arduino UNO R3.
- **Python 3.11+** (recomendado 3.12 o 3.13; incluye `pip` y `venv`).
- **Node.js `>= 22.23.4`** (exigido por `astro@^7.5.3`) y `npm >= 9.6.5`.
- **MySQL Server 8.0.16 o superior** (necesario para restricciones `CHECK`).
- **Arduino IDE** con las librerías:
  - `DHT sensor library` (Adafruit)
  - `Adafruit Unified Sensor` (Adafruit)
  - `Adafruit BMP085 Library` (Adafruit)
- **Compilador C++17 (`g++`)** *(opcional, solo para ejecutar `tests/firmware/test_alertas.cpp`)*.

### Instalación de herramientas base

#### Windows (PowerShell / `winget`)

```powershell
winget install Python.Python.3.13
winget install OpenJS.NodeJS.LTS
winget install Oracle.MySQL
winget install ArduinoSA.IDE.stable
```

*(Opcional para pruebas C++: instalar MinGW-w64 o WinLibs, por ejemplo `winget install BrechtSanders.WinLibs.POSIX.UCRT`.)*

#### Linux (Ubuntu / Debian)

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip mysql-server g++ curl
```

Para instalar **Node.js `>= 22.23.4`** en Linux (se recomienda `nvm` para controlar la versión exacta):

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
source ~/.bashrc
nvm install 22
nvm use 22
node --version   # Verificar que sea >= v22.23.4
```

Para Arduino IDE en Linux, descargar el `.AppImage` oficial desde [arduino.cc](https://www.arduino.cc/en/software).

*(En Fedora usar `sudo dnf install python3 python3-pip mysql-server gcc-c++`; en Arch usar `sudo pacman -S python mysql gcc`.)*

#### macOS (Homebrew)

```bash
brew install python@3.13 node@22 mysql
brew install --cask arduino-ide
```

Añadir `node@22` al `PATH` si Homebrew lo indica (`echo 'export PATH="$(brew --prefix node@22)/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc`) y comprobar `node --version >= v22.23.4`. macOS ya incluye compilador C++ mediante Xcode Command Line Tools (`xcode-select --install`).

---

## 8. Instalación (Windows, Linux y macOS)

### Paso 1: Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd ClimaPredict
```

### Paso 2: Entorno Python y archivo `.env` (raíz del proyecto)

#### Windows (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

> Si PowerShell bloquea la activación de `.venv`, ejecuta antes:
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`

#### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
cp .env.example .env
```

#### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
cp .env.example .env
```

*(Si solo vas a ejecutar el sistema sin pruebas ni linter, puedes usar `requirements.txt` en lugar de `requirements-dev.txt`. En Windows, `requirements.txt` instala automáticamente `tzdata` para soporte de zonas horarias.)*

### Paso 3: Frontend Astro

#### Windows (PowerShell)

```powershell
cd frontend
Copy-Item .env.example .env
npm install
cd ..
```

#### Linux / macOS

```bash
cd frontend
cp .env.example .env
npm install
cd ..
```

> `frontend/package.json` incluye `overrides` temporales para las dependencias transitivas de `svgo` (`css-select`, `css-what` y `domutils`) que dejan `npm audit` en **0 vulnerabilidades**. No ejecutes `npm audit fix --force`, ya que degradaría `astro` a `5.15.9`.

---

## 9. Configuración y variables de entorno

Editar `.env` en la raíz del proyecto (plantilla en [`.env.example`](.env.example)):

| Variable | Ejemplo / defecto | Descripción |
|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME` | `127.0.0.1`, `3306`, `climapredict` | Dirección y base de datos MySQL |
| `DB_USER`, `DB_PASSWORD` | `climapredict`, `CAMBIAR` | Usuario de mínimo privilegio (nunca `root`) |
| `DB_POOL_SIZE` | `5` | Tamaño del pool de conexiones MySQL |
| `SERIAL_PORT` | `auto` | `auto` o puerto explícito (`COM3`, `/dev/ttyACM0`, `/dev/cu.usbmodem...`) |
| `SERIAL_BAUDRATE` | `115200` | Velocidad serial 8N1 |
| `API_HOST`, `API_PORT` | `127.0.0.1`, `8000` | Servidor local Flask (solo local, sin autenticación) |
| `FRONTEND_ORIGIN` | `http://127.0.0.1:4321` | **Origen CORS exacto** del navegador (`127.0.0.1` ≠ `localhost`) |
| `ZONA_HORARIA` | `America/Guayaquil` | Zona horaria IANA para características ML |
| `LOG_LEVEL` | `INFO` | Nivel de registro (`logs/backend.log`, rotativo 1 MB × 3) |
| `PREDICCION_INTERVALO_S` | `60` | Frecuencia del ciclo de inferencia ML |
| `ML_EXCLUSIONES` | vacío | Intervalos ISO `inicio/fin` excluidos al entrenar |
| `ML_UMBRAL_MEJORA_RELATIVA` | `0.02` | Mejora mínima (2 %) para adoptar conjuntos B–E sobre A |

> **Importante sobre CORS:** `npm run dev` en `frontend/` levanta el servidor en `http://127.0.0.1:4321`. Si abres el dashboard con `http://127.0.0.1:4321`, define `FRONTEND_ORIGIN=http://127.0.0.1:4321` en `.env`. Si lo abres con `http://localhost:4321`, ajusta `FRONTEND_ORIGIN` para que coincida exactamente.

En `frontend/.env`:

```dotenv
PUBLIC_API_URL=http://127.0.0.1:8000/api/v1
```

*(Las variables `PUBLIC_*` son visibles en el navegador: nunca incluyas contraseñas ni secretos allí.)*

---

## 10. Configuración e inicio de MySQL 8

### Iniciar el servicio MySQL

- **Windows (PowerShell como administrador):**
  ```powershell
  Get-Service -Name "MySQL*"
  Start-Service -Name "MySQL80"   # Ajusta el nombre si tu servicio tiene otra versión
  ```
- **Linux (`systemd`):**
  ```bash
  sudo systemctl enable --now mysql    # En Fedora/Arch suele ser mysqld
  sudo systemctl status mysql
  ```
- **macOS (Homebrew):**
  ```bash
  brew services start mysql
  brew services list
  ```

### Cargar el esquema y crear el usuario de la aplicación

Ejecutar desde la raíz del proyecto (en Linux puede requerir `sudo mysql`):

```bash
mysql -u root -p -e "source database/schema.sql"
```

En Windows PowerShell, si `mysql` no está en `PATH`, añade la ruta (ej. `"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"`).

Luego crear el usuario de mínimo privilegio (`SELECT`, `INSERT`, `UPDATE`) tomando como base [`database/usuarios_permisos.sql.example`](database/usuarios_permisos.sql.example) (reemplazando la contraseña de ejemplo y colocándola únicamente en `.env`):

```sql
CREATE USER IF NOT EXISTS 'climapredict'@'localhost' IDENTIFIED BY 'CAMBIAR_POR_CONTRASENA_SEGURA';
CREATE USER IF NOT EXISTS 'climapredict'@'127.0.0.1' IDENTIFIED BY 'CAMBIAR_POR_CONTRASENA_SEGURA';
GRANT SELECT, INSERT, UPDATE ON climapredict.* TO 'climapredict'@'localhost';
GRANT SELECT, INSERT, UPDATE ON climapredict.* TO 'climapredict'@'127.0.0.1';
FLUSH PRIVILEGES;
```

El pool de conexiones fija automáticamente `time_zone="+00:00"` por sesión para mantener consistencia UTC.

---

## 11. Configuración del puerto serial

- **Detección automática (`SERIAL_PORT=auto`):** el backend busca VIDs USB `0x2341`, `0x2A03` (Arduino oficial) y `0x1A86` (clones CH340). Si hay cero o varios candidatos ambiguos, lo informa en consola/log.
- **Listar puertos manualmente** (con el entorno `.venv` activo):
  ```bash
  python scripts/listar_puertos.py
  # o directamente con PySerial:
  python -m serial.tools.list_ports -v
  ```

### Nombres típicos y permisos por sistema operativo

| Sistema | Nombre típico | Permisos / controladores |
|---|---|---|
| **Windows** | `COM3`, `COM4`… | Verificar en *Administrador de dispositivos → Puertos (COM y LPT)*. Clones CH340 pueden requerir driver WCH. |
| **Linux** | `/dev/ttyACM0` (UNO original) o `/dev/ttyUSB0` (CH340) | Añadir tu usuario al grupo `dialout` (Debian/Ubuntu/Fedora) o `uucp` (Arch) y **cerrar/abrir sesión**. |
| **macOS** | `/dev/cu.usbmodem*` (original) o `/dev/cu.usbserial*` / `/dev/cu.wchusbserial*` (CH340) | Comprobar con `ls /dev/cu.*` antes y después de conectar. |

Comando de permisos en **Linux**:

```bash
# Ubuntu / Debian / Fedora:
sudo usermod -aG dialout "$USER"
# Arch Linux:
sudo usermod -aG uucp "$USER"
# Aplicar sin reiniciar todo el equipo:
newgrp dialout   # (o cerrar y volver a iniciar sesión)
```

> **Regla importante:** Solo un programa puede abrir el puerto serial a la vez. Cierra el **Monitor Serie** de Arduino IDE antes de iniciar el backend, y detén el backend antes de cargar nuevo firmware.

---

## 12. Ejecución

Siempre necesitas **dos terminales** (ambas desde la raíz del proyecto):

### Terminal 1 — Backend Flask + ingesta serial + inferencia ML

- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  python -m backend.main
  ```
- **Linux / macOS:**
  ```bash
  source .venv/bin/activate
  python -m backend.main
  ```

Disponible en `http://127.0.0.1:8000/api/v1` (prueba rápida: `http://127.0.0.1:8000/api/v1/sistema/estado`).

### Terminal 2 — Dashboard web Astro

Funciona igual en Windows, Linux y macOS:

```bash
cd frontend
npm run dev
```

Abrir `http://127.0.0.1:4321` en el navegador.

Rutas disponibles:

- `/` — **Overview** (KPIs con sparkline, gráficos 2×2, filtros `1h`/`24h`/`7d`/`30d`, exportación CSV, bus IoT y última trama JSON).
- `/monitoreo` — **Monitoreo ambiental** (diagnóstico DHT22/BMP180/LDR, espejo LEDs `D4–D6`/buzzer `D7`/silencio `D8` y bitácora serial).
- `/historial` — **Historial de mediciones** (filtros por fecha/resolución, estadísticas y tabla paginada).
- `/predicciones` — **Predicciones ML** (horizontes +15/+30/+60 min, comparación real vs predicho y métricas MAE/RMSE).

*(Para compilar y previsualizar versión estática: `cd frontend && npm run build && npm run preview`.)*

---

## 13. Firmware y carga en Arduino UNO R3

1. Resolver **antes de energizar** las verificaciones físicas **P1–P4** en [`firmware/README.md`](firmware/README.md) y [`docs/03_ARQUITECTURA_HARDWARE.md`](docs/03_ARQUITECTURA_HARDWARE.md):
   - **P1:** niveles lógicos 3,3 V / 5 V del módulo BMP180.
   - **P2:** resistencia pull-up de 4,7–10 kΩ si el DHT22 es suelto.
   - **P3:** consumo (≤ 20 mA) y polaridad del buzzer activo.
   - **P4:** polaridad analógica del módulo LDR (`LDR_INVERTIDO`).
2. Abrir `firmware/climapredict/climapredict.ino` en Arduino IDE.
3. Instalar las librerías (`DHT sensor library`, `Adafruit Unified Sensor`, `Adafruit BMP085 Library`).
4. Seleccionar placa **Arduino UNO** y el puerto serial correspondiente, compilar y cargar.
5. Verificar en el Monitor Serie a **115200 baudios** que se emita una única línea JSON cada 5 s (sin texto de depuración) y **cerrar el Monitor Serie**.

---

## 14. Machine Learning

El entrenamiento se ejecuta manualmente bajo demanda con el entorno `.venv` activo, cuando existan suficientes mediciones **reales** en MySQL (mínimo operativo: **1000 filas útiles de entrenamiento y 200 de prueba por horizonte**):

```bash
python -m machine_learning.entrenar
# Solo evaluar sin activar los modelos en MySQL:
python -m machine_learning.entrenar --sin-activar
# Filtrar por rango ISO 8601 con zona:
python -m machine_learning.entrenar --desde 2026-01-01T00:00:00Z --hasta 2026-02-01T00:00:00Z
```

Los artefactos `.joblib` se almacenan en `machine_learning/artefactos/` (excluidos de Git) junto con su hash `sha256` registrado en MySQL, que el backend verifica antes de deserializar.

---

## 15. Pruebas y validación

### Python (backend, validador, ML) — Windows, Linux y macOS

Con `.venv` activo:

```bash
# Suite completa (unitarias + integración)
python -m pytest -v

# Solo pruebas unitarias (no requieren MySQL real ni hardware)
python -m pytest tests/unit -v

# Linter y estilo
python -m ruff check backend machine_learning scripts tests

# Prueba del protocolo JSON sin Arduino ni MySQL
python scripts/probar_sin_hardware.py
```

### Firmware (lógica pura C++17, sin Arduino)

- **Windows (PowerShell):**
  ```powershell
  g++ -std=c++17 -Wall -Wextra -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas.exe
  .\test_alertas.exe
  ```
- **Linux / macOS:**
  ```bash
  g++ -std=c++17 -Wall -Wextra -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
  ./test_alertas
  ```

### Frontend (Astro, TypeScript y seguridad npm)

```bash
cd frontend
npm audit
npm run check
npm run build
```

---

## 16. Solución de problemas por sistema operativo

| Síntoma | SO | Causa probable y solución |
|---|---|---|
| `Node.js v22.15.0 is not supported by Astro!` | Todos | `astro@^7.5.3` exige **`Node.js >= 22.23.4`**. Actualizar Node.js (`nvm install 22`, `brew upgrade node@22` o `winget upgrade OpenJS.NodeJS.LTS`). |
| `ModuleNotFoundError: flask` / `mysql` | Todos | Activar `.venv` y ejecutar `pip install -r requirements-dev.txt`. |
| «Acceso denegado» / `Permission denied` en puerto serial | Windows / macOS | Cerrar el Monitor Serie u otro programa que use el puerto. |
| `Permission denied: '/dev/ttyACM0'` o `/dev/ttyUSB0` | Linux | Ejecutar `sudo usermod -aG dialout "$USER"` (o `uucp` en Arch) y volver a iniciar sesión. |
| Activar `.venv` falla con error de scripts | Windows | Ejecutar `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` en PowerShell. |
| `ZoneInfoNotFoundError` | Windows | Verificar que `tzdata` esté instalado (`pip install tzdata`). |
| El puerto `5000` está ocupado | macOS | ClimaPredict usa el puerto `8000` por defecto para evitar AirPlay Receiver. |
| Error CORS en el navegador | Todos | `FRONTEND_ORIGIN` en `.env` debe coincidir exactamente con la URL del navegador (`http://127.0.0.1:4321` ≠ `http://localhost:4321`). |
| `base_datos: "desconectada"` | Todos | Comprobar que MySQL 8 esté encendido, que `schema.sql` se cargó y que `.env` tiene las credenciales correctas. |
| `EPERM` en telemetría de Astro | Windows | Ejecutar con `ASTRO_TELEMETRY_DISABLED=1` (PowerShell: `$env:ASTRO_TELEMETRY_DISABLED="1"`). |
| Sin predicciones (`sin_modelo` / `historial_insuficiente`) | Todos | Falta entrenar con datos reales o no hay 30 min continuos recientes. |
| La luz baja al iluminar el LDR | Todos | Cambiar `LDR_INVERTIDO = true` en `firmware/climapredict/config.h` y volver a cargar el firmware. |
| `npm audit` sugiere `npm audit fix --force` | Todos | No ejecutarlo: degradaría `astro` a `5.15.9`. Mantener los `overrides` actuales en `frontend/package.json`. |

---

## 17. Estado real de desarrollo

| Módulo | Estado | Validación |
|---|---|---|
| Firmware (`firmware/climapredict/`) | Implementado | Lógica C++ `U-01`–`U-11` aprobada con `g++ 13.2.0`; compilación Arduino IDE y hardware físico `H-01`–`H-08` pendientes |
| Comunicación serial | Implementado | Validador y `scripts/probar_sin_hardware.py` aprobados; pruebas reales `C-01`–`C-04` pendientes |
| Backend Flask (`backend/`) | Implementado y auditado | Sintaxis, `ruff` y suite `pytest` en `.venv`: **30 aprobadas, 1 omitida** (integración con MySQL 8 real pendiente) |
| MySQL (`database/`) | Esquema listo | UTC forzado en pool y agregaciones con `TIMESTAMPDIFF`; ejecución en MySQL 8 real pendiente |
| Machine Learning (`machine_learning/`) | Implementado y auditado | Unitarias `U-13`–`U-16`, `I-06`, `.asfreq("1min")` y reproducibilidad aprobadas; entrenamiento con datos reales pendiente |
| Frontend Astro (`frontend/`) | Implementado (estilo Stitch + `/monitoreo`) | `npm audit`: **0 vulnerabilidades** con `overrides` verificados en `svgo`. `astro check` (0 errores) y `astro build` (4 páginas) verificados previamente en `astro@7.3.8`; tras actualizar a `astro@7.5.3` requiere **Node.js `>= 22.23.4`** |
| Auditoría técnica | Completa | Ver [`docs/15_INFORME_AUDITORIA.md`](docs/15_INFORME_AUDITORIA.md) |

---

## 18. Cómo contribuir

Las contribuciones son bienvenidas mediante **fork + Pull Request** sobre la rama `main`:

1. Haz un **fork** del repositorio en GitHub y clona tu copia.
2. Crea una rama con propósito claro:
   ```bash
   git checkout -b feature/descripcion-corta
   ```
3. Realiza cambios pequeños, bien documentados y sin incluir credenciales (`.env`, tokens ni `*.joblib`).
4. Ejecuta localmente las comprobaciones que valida el pipeline de GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):
   ```bash
   python -m ruff check backend machine_learning scripts tests
   python -m pytest -v
   python scripts/probar_sin_hardware.py
   g++ -std=c++17 -Wall -Wextra -Werror -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
   ./test_alertas   # Windows: .\test_alertas.exe
   cd frontend && npm audit --audit-level=moderate && npm run build
   ```
5. Usa **[Conventional Commits](https://www.conventionalcommits.org/)** (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `ci:`, `chore:`, `security:`) y abre un Pull Request hacia `main`.

Consulta todos los detalles en [`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## 19. Documentación técnica

1. [Visión general](docs/01_VISION_GENERAL.md)
2. [Arquitectura general](docs/02_ARQUITECTURA_GENERAL.md)
3. [Hardware](docs/03_ARQUITECTURA_HARDWARE.md)
4. [Firmware](docs/04_ARQUITECTURA_FIRMWARE.md)
5. [Protocolo de comunicación](docs/05_PROTOCOLO_COMUNICACION.md)
6. [Backend](docs/06_ARQUITECTURA_BACKEND.md)
7. [Base de datos](docs/07_ARQUITECTURA_BASE_DATOS.md)
8. [Machine Learning](docs/08_ARQUITECTURA_MACHINE_LEARNING.md)
9. [Frontend](docs/09_ARQUITECTURA_FRONTEND.md)
10. [Estructura del proyecto](docs/10_ESTRUCTURA_PROYECTO.md)
11. [API REST](docs/11_API_REST.md)
12. [Plan de implementación](docs/12_PLAN_IMPLEMENTACION.md)
13. [Plan de pruebas](docs/13_PLAN_PRUEBAS.md)
14. [Configuración y ejecución](docs/14_CONFIGURACION_Y_EJECUCION.md)
15. [Informe de auditoría técnica](docs/15_INFORME_AUDITORIA.md)
