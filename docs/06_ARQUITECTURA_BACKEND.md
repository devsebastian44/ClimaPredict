# 06. Arquitectura del backend

## Capas

```mermaid
flowchart TB
    R["Rutas Flask /api/v1"] --> S["Servicios"]
    L["Hilo lector serial"] --> V["Validador"]
    V --> I["Servicio de ingesta"]
    I --> C["Estado en memoria"]
    I --> RP["Repositorios"]
    S --> C
    S --> RP
    H["Hilo de predicción (60 s)"] --> P["Servicio de predicciones"]
    P --> ML["climapredict_ml"]
    P --> RP
    RP --> DB[("MySQL")]
```

Las rutas solo validan parámetros y serializan. Los servicios contienen las reglas. Solo los repositorios escriben SQL.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `main.py` | Cargar configuración, iniciar hilos y servidor |
| `app.py` | Fábrica `create_app()`, CORS y manejadores de error |
| `config.py` | Leer y validar variables de entorno; fallar con mensaje claro |
| `serial_io/lector.py` | Abrir puerto, delimitar líneas, reconectar |
| `serial_io/validador.py` | Reglas de [05](05_PROTOCOLO_COMUNICACION.md); función pura |
| `servicios/ingesta.py` | Sellar hora, guardar, cola de reintento |
| `servicios/estado.py` | Último mensaje y estado de conexión, protegidos con `threading.Lock` |
| `servicios/estadisticas.py` | Agregados y series con SQL o Pandas |
| `servicios/predicciones.py` | Inferencia periódica y comparación con reales |
| `db/conexion.py` | `MySQLConnectionPool` |
| `db/repositorios.py` | Consultas parametrizadas |
| `api/rutas.py` | Endpoints de [11](11_API_REST.md) |

## Ejecución y concurrencia

- Un solo proceso: `python -m backend.main` desde la raíz.
- Hilo lector serial y hilo de predicción como `daemon`, con `threading.Event` para detenerlos.
- `use_reloader=False`: el recargador de Flask duplicaría el proceso y disputaría el puerto.
- Servidor integrado de Flask con `threaded=True`, enlazado a `127.0.0.1:8000`. Es adecuado solo para uso local. Se usa 8000 porque macOS puede ocupar el 5000.
- Ningún hilo debe terminar por una excepción: capturar, registrar y continuar.

## Persistencia resiliente

Si el `INSERT` falla por conexión, la medición (con su hora original) pasa a una cola `deque(maxlen=720)`. Antes de cada nueva inserción se intenta vaciar la cola en orden. Si se llena, se pierde la más antigua y se registra. La cola no sobrevive a un reinicio.

## Procesamiento

El backend no modifica valores ni recalcula alertas. La limpieza, el remuestreo y las características se realizan con `climapredict_ml`, compartido entre entrenamiento e inferencia para evitar diferencias.

## Seguridad y configuración

- Credenciales solo en `.env` (excluido de Git); publicar `.env.example` sin secretos.
- Usuario MySQL propio con `SELECT`, `INSERT`, `UPDATE`; nunca `root`.
- SQL siempre parametrizado.
- CORS limitado a `FRONTEND_ORIGIN`; la API es de solo lectura (`GET`).
- `debug=False` por defecto; las respuestas de error no incluyen trazas ni datos de conexión.

## Registro

Módulo `logging` a consola y archivo rotativo `logs/backend.log` (1 MB × 3). Se registran conexiones, desconexiones, rechazos (con motivo), fallos de base de datos y errores de predicción. Los rechazos repetidos se resumen como máximo una vez por minuto.

## Dependencias

`flask`, `pyserial`, `mysql-connector-python`, `pandas`, `numpy`, `scikit-learn`, `joblib` y `python-dotenv` (carga de `.env`). `tzdata` en Windows (zonas horarias). `pytest` para desarrollo. En la fase 0 se fijan versiones compatibles exactas.
