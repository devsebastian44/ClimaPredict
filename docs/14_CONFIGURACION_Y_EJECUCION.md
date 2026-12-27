# 14. Configuración y ejecución

> Instrucciones **previstas**: funcionarán cuando exista la implementación.

## Requisitos

- Windows o macOS, puerto USB.
- Arduino IDE, Python 3 en versión compatible con las dependencias fijadas, MySQL Server 8, Node.js LTS compatible con la versión de Astro instalada.

## Firmware

1. Instalar las librerías de `04`.
2. Abrir `firmware/climapredict/climapredict.ino`.
3. Seleccionar **Arduino UNO** y el puerto; cargar.
4. Comprobar el JSON en el Monitor Serie a 115200 y **cerrarlo**.

## Base de datos

```bash
mysql -u root -p -e "source database/schema.sql"
```

Luego, en la consola de MySQL (con una contraseña propia):

```sql
CREATE USER 'climapredict'@'localhost' IDENTIFIED BY 'CAMBIAR';
GRANT SELECT, INSERT, UPDATE ON climapredict.* TO 'climapredict'@'localhost';
```

## Variables de entorno (`.env`)

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=climapredict
DB_USER=climapredict
DB_PASSWORD=CAMBIAR
SERIAL_PORT=auto
SERIAL_BAUDRATE=115200
API_HOST=127.0.0.1
API_PORT=8000
FRONTEND_ORIGIN=http://localhost:4321
ZONA_HORARIA=America/Guayaquil
LOG_LEVEL=INFO
```

`ZONA_HORARIA` debe ser la del lugar donde está la estación. En Windows, `zoneinfo` puede requerir el paquete `tzdata`; incluirlo en `requirements.txt`.

## Backend

Windows (PowerShell), desde la raíz:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m backend.main
```

macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m backend.main
```

Editar `.env` antes de arrancar.

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Crear `frontend/.env` a partir de su ejemplo y abrir `http://localhost:4321`.

## Entrenamiento y pruebas

```bash
python -m machine_learning.entrenar
pip install -r requirements-dev.txt
pytest
g++ -std=c++17 -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
```

Ejecutar después `./test_alertas` (`.\test_alertas.exe` en Windows). Requiere un compilador C++.

## Solución de problemas

| Síntoma | Causa probable y acción |
|---|---|
| «Acceso denegado» al puerto | Otro programa lo usa: cerrar el Monitor Serie |
| No aparece el puerto | Probar otro cable o puerto; clones CH340 pueden requerir controlador |
| Todas las líneas descartadas | Baudios distintos o firmware con texto de depuración |
| Presión siempre `null` | Revisar niveles, SDA/SCL y escaneo I²C |
| Temperatura siempre `null` | Pull-up, pin D2 y tipo `DHT22` en el código |
| La luz baja al iluminar | Cambiar `LDR_INVERTIDO` |
| Error CORS | `FRONTEND_ORIGIN` debe coincidir exactamente (`localhost` no es `127.0.0.1`) |
| Sin predicciones | Falta modelo activo o 30 min continuos de datos |
| Activar `.venv` falla en PowerShell | `Set-ExecutionPolicy -Scope Process RemoteSigned` |
