# 15. Informe de auditoría técnica integral de ClimaPredict

**Fecha:** 2026-12-25  
**Alcance:** Inspección estática y dinámica (hasta donde lo permite el entorno sin hardware físico ni servicios externos) de firmware Arduino UNO R3, protocolo JSON serial, backend Flask, esquema MySQL 8, módulo de Machine Learning, frontend Astro/TypeScript, pruebas automatizadas y documentación.

---

## A. Resumen ejecutivo

La implementación actual de **ClimaPredict** respeta de forma consistente la arquitectura definida en `docs/01`–`docs/14`, mantiene una separación limpia de responsabilidades, no mezcla datos ficticios con mediciones reales y aplica prácticas sólidas de seguridad (SQL parametrizado, verificación SHA-256 antes de deserializar modelos, CORS restringido a origen local, API de solo lectura y renderizado seguro con `textContent`).

Durante la auditoría se detectaron **12 problemas reales** (0 críticos de seguridad/pérdida irreversible, 4 altos, 6 medios y 2 bajos) en precedencia de argumentos, zona horaria de agregación SQL, malla temporal de ML, control de spam en logs de rechazo, reinicio de timeout I²C en AVR y estados de error/paginación en el dashboard. **Todos los hallazgos de código fueron corregidos y re-verificados** en lo que el entorno permite ejecutar.

**Nivel de preparación actual:** Listo para instalar dependencias externas (`Flask`, `pyserial`, `mysql-connector-python`, `node_modules`) y ejecutar pruebas de integración locales; **no** validado todavía sobre hardware físico ni sobre MySQL Server 8 real.

---

## B. Problemas encontrados (clasificados por gravedad)

### Críticos
Ninguno en la lógica de negocio ni en seguridad de credenciales/inyección.

### Altos

| ID | Módulo / archivo | Problema | Impacto |
|---|---|---|---|
| A-01 | `backend/db/conexion.py` | El pool MySQL no fijaba `time_zone="+00:00"` por sesión. | Si el servidor MySQL opera en hora local (ej. `-05:00`), las conversiones dependientes de sesión desplazan las marcas temporales. |
| A-02 | `backend/db/repositorios.py` (`listar_agregadas`) | Se utilizaba `UNIX_TIMESTAMP(recibida_en)` para agrupar por cubo temporal (`1m`, `5m`, `1h`). | `UNIX_TIMESTAMP()` interpreta `DATETIME(3)` usando la zona horaria de sesión MySQL, produciendo desfases de varias horas en series agregadas si la sesión no está en UTC. |
| A-03 | `backend/serial_io/lector.py` | Precedencia incorrecta en expresión ternaria de `self._espera_reinicio_s`. | Al pasar `flujo_factory=None` y un valor explícito de `espera_reinicio_s`, el valor se ignoraba y siempre se usaba `2.0`. |
| A-04 | `machine_learning/climapredict_ml/caracteristicas.py` | `construir_caracteristicas` y `construir_dataset_horizonte` asumían malla regular sin llamar a `.asfreq("1min")`. | Si se invocan con un `DataFrame` con minutos ausentes eliminados, `shift(-h)` desplazaba `h` filas en vez de `h` minutos reales, desalineando el horizonte predicho. |

### Medios

| ID | Módulo / archivo | Problema | Impacto |
|---|---|---|---|
| M-01 | `backend/servicios/ingesta.py` | La condición `self._rechazos_en_ventana == 1` reiniciaba el contador en cada rechazo. | Registraba una advertencia en el log por **cada** línea inválida recibida en lugar de resumir como máximo una vez por minuto (`docs/06`). |
| M-02 | `backend/servicios/predicciones.py` | `ejecutar_ciclo_inferencia` y `obtener_predicciones_actuales` no normalizaban `ahora` a UTC con zona horaria. | Pasar un `datetime` naive en pruebas o integraciones provocaba `TypeError` al restarlo contra timestamps UTC de Pandas. |
| M-03 | `frontend/src/pages/index.astro` | La URL del aviso de error estaba fijada a `http://127.0.0.1:8000/api/v1` y no diferenciaba `503` (DB caída) de `404` (sin datos). | Información engañosa si se cambia `PUBLIC_API_URL` o si MySQL está detenido. |
| M-04 | `frontend/src/pages/historial.astro` | Cuando la consulta devolvía `0` filas se retornaba antes de actualizar el texto y botones de paginación. | El usuario podía quedar viendo una página anterior (`Página 2 de 5`) con botones habilitados sobre una tabla vacía. |
| M-05 | `frontend/src/pages/historial.astro` | No mostraba mín/máx de iluminación ni conteo de alertas, y no advertía cuando el gráfico refleja solo la página visible (`total > datos.length`). | Posible mala interpretación de rangos grandes en resolución `cruda`. |
| M-06 | `frontend/src/pages/predicciones.astro` | Ante errores de red o HTTP `503` mantenía visible el símbolo `°C` junto al texto `"Sin conexión"` y trataba `503` como backend inaccesible. | Presentación incorrecta de error y confusión entre caída del backend vs caída de MySQL. |

### Bajos

| ID | Módulo / archivo | Problema | Impacto |
|---|---|---|---|
| B-01 | `firmware/climapredict/sensores.cpp` | `Adafruit_BMP085::begin()` invoca `Wire.begin()` internamente, lo que puede reiniciar `Wire.setWireTimeout` en AVR; tampoco se limpiaba explícitamente `Wire.getWireTimeoutFlag()` tras fallos de bus. | Menor resiliencia ante cuelgues I²C tras reintentar `begin()`. |
| B-02 | `backend/servicios/estadisticas.py` | `obtener_estado_alerta` volvía a consultar `obtener_ultima_medicion()` después de `obtener_actual()`, creando una pequeña ventana de carrera entre hilos. | Riesgo mínimo de desalineación entre el estado y la fecha mostrada. |
| B-03 | `frontend/src/lib/graficos.ts` | El eje X formateaba únicamente `HH:mm` incluso en rangos de varios días (`7d`, `31d`, `366d`). | Etiquetas horarias ambiguas en consultas históricas largas. |

### Limitación ambiental detectada (no es error de código)

- **Entorno Python global:** `Flask`, `pyserial` y `mysql-connector-python` no están instalados aún; por ello `python -m pytest` falla durante la colección de `tests/integration/`.
- **Entorno Node:** `frontend/node_modules/` no está instalado aún; no se pudo ejecutar `astro check` ni `astro build`.
- **Servicios / hardware:** no hay `mysql` CLI, `arduino-cli` ni Arduino UNO R3 conectado físicamente.

---

## C. Correcciones realizadas

| ID | Archivo modificado | Solución aplicada |
|---|---|---|
| A-01 | `backend/db/conexion.py` | Se añadió `time_zone="+00:00"` a `MySQLConnectionPool`. |
| A-02 | `backend/db/repositorios.py` | Se reemplazó `UNIX_TIMESTAMP(recibida_en)` por `TIMESTAMPDIFF(SECOND, '1970-01-01 00:00:00', recibida_en)` en `listar_agregadas`. |
| A-03 | `backend/serial_io/lector.py` | Se corrigió la expresión de `self._espera_reinicio_s` para respetar el valor explícito cuando `flujo_factory` es `None`. |
| A-04 | `machine_learning/climapredict_ml/caracteristicas.py` | Se aplicó `.asfreq("1min")` en `construir_caracteristicas` y `construir_dataset_horizonte`. |
| M-01 | `backend/servicios/ingesta.py` | Se corrigió la lógica de ventana de 60 s usando `_ultimo_resumen_rechazos: float | None = None` para registrar el primer rechazo y luego resumir como máximo una vez por minuto. |
| M-02 | `backend/servicios/predicciones.py` | Se añadió `_asegurar_utc()` y se aplicó en `ejecutar_ciclo_inferencia` y `obtener_predicciones_actuales`. |
| M-03 | `frontend/src/pages/index.astro` | Se usa `obtenerUrlBaseApi()` en el aviso y se diferencia HTTP `503` (DB no disponible) de `404` (sin datos). |
| M-04 | `frontend/src/pages/historial.astro` | Se actualizan texto y estado `disabled` de paginación antes del retorno temprano cuando `filas.length === 0`. |
| M-05 | `frontend/src/pages/historial.astro` | Se muestran mín/máx de iluminación, distribución de alertas `N/A/C` y aviso explícito cuando `med.total > med.datos.length`. |
| M-06 | `frontend/src/pages/predicciones.astro` | Se oculta `°C` en estados de error y se diferencia HTTP `503` de error de red (`status === 0`). |
| B-01 | `firmware/climapredict/sensores.cpp` | Se encapsuló `configurarTimeoutI2c()` reaplicando el timeout tras `bmp.begin()` y limpiando `Wire.getWireTimeoutFlag()` en `detectarBmp180()`. |
| B-02 | `backend/servicios/estadisticas.py` | `obtener_estado_alerta` reutiliza la marca temporal de `actual["recibida_en"]` sin doble lectura de memoria. |
| B-03 | `frontend/src/lib/graficos.ts` | `formatearTickTiempo()` muestra `dd/MM HH:mm` cuando el rango visible supera 24 h. |
| Regresión | `tests/unit/test_caracteristicas.py` | Se añadió prueba de malla regular ante minutos ausentes. |
| Regresión | `tests/integration/test_ingesta.py` | Se añadieron pruebas de resumen de rechazos (1/min) y `espera_reinicio_s` explícito. |

---

## D. Pruebas

### Ejecutadas y aprobadas

| Prueba / verificación | Resultado | Observaciones |
|---|---|---|
| `g++ -std=c++17 -Wall -Wextra` + `tests/firmware/test_alertas.cpp` | **Aprobada** | Compilación limpia sin advertencias; casos `U-01` a `U-11` (incluyendo histéresis, silencio 60 s, fallos de sensores y desbordamiento `uint32_t`). |
| `python -m pytest tests/unit -v` | **Aprobada (22/22)** | Incluye `U-12` (validador JSON), configuración, `U-13` (sin leakage futuro), `U-14` (sin relleno de objetivo), regresión `.asfreq("1min")`, regla ≥ 6/12, `U-15` (purga), `U-16` (MAE/RMSE), `I-06` (SHA-256 alterado) y reproducibilidad ML con datos sintéticos en memoria. |
| `python -m compileall -q backend machine_learning scripts tests` | **Aprobada** | Sin errores de sintaxis en todo el código Python. |
| `python -m ruff check backend machine_learning scripts tests` | **Aprobada** | `All checks passed!` (0 errores). |
| `python scripts/probar_sin_hardware.py` | **Aprobada** | Acepta normal, `null` válido y crítico silenciado; rechaza humedad `140`. |

### Ejecutadas con error por dependencias externas no instaladas

| Prueba | Resultado | Motivo |
|---|---|---|
| `python -m pytest` (suite completa) | **3 errores de colección en `tests/integration/`** | Faltan `flask` y `mysql-connector-python` en el entorno Python global (definidos en `requirements.txt`). |

### Pendientes por falta de hardware o servicios externos

| Área | Pruebas pendientes | Motivo |
|---|---|---|
| Firmware Arduino | Compilación con librerías Adafruit (`DHT`, `Unified Sensor`, `BMP085`) y verificación de RAM/Flash | Sin `arduino-cli` ni Arduino IDE ejecutado. |
| Hardware físico | `H-01` a `H-08` y verificaciones eléctricas `P1`–`P4` | Sin Arduino UNO R3 ni sensores conectados. |
| Comunicación real | `C-01` a `C-04` (1 h continua, reconexión USB, puerto ocupado) | Requiere estación física. |
| Base de datos | Ejecución de `database/schema.sql`, usuario mínimo y `test_mysql_real_integracion` | Sin MySQL Server 8 disponible en el entorno. |
| Frontend | `npm install`, `npm run check` (`astro check`) y `npm run build` | `frontend/node_modules/` no instalado aún. |
| Machine Learning real | `python -m machine_learning.entrenar` y `I-05` sobre datos reales | Sin mediciones reales recolectadas (mínimo 1000 entrenamiento y 200 prueba por horizonte). |

---

## E. Estado por módulo

| Módulo | Estado | Notas |
|---|---|---|
| Firmware (`firmware/climapredict/`) | Implementado y lógica pura verificada | Pines exactos (`D2`, `D4`–`D8`, `A0`, `A4`/`A5`), sin `delay()`, JSON puro. Falta compilar en Arduino IDE y validar hardware (`P1`–`P4`). |
| Comunicación serial | Implementado y validado en simulación | 7 campos exactos, 115200 baudios, 5 s, sin depuración, reconexión y flujo inyectable. |
| Backend Flask (`backend/`) | Implementado y auditado | Arquitectura limpia por capas, cola resiliente FIFO de 720 registros, errores JSON consistentes. Falta instalar dependencias y correr `tests/integration/`. |
| MySQL (`database/`) | Esquema completo y consultas auditadas | UTC forzado en sesión y agregaciones con `TIMESTAMPDIFF`. Falta ejecutar sobre MySQL 8 real. |
| Machine Learning (`machine_learning/`) | Implementado y probado en unidad | Sin data leakage, purga temporal, SHA-256 verificado, persistencia/RL/RF. Sin modelos reales hasta recolectar datos. |
| Frontend Astro (`frontend/`) | Implementado y auditado | Tipado estricto, `textContent`, Chart.js con `spanGaps: false`, diferenciación real vs predicción. Falta ejecutar `npm install` y `astro check/build`. |
| Integración extremo a extremo | Diseñada y alineada contractualmente | Contratos verificados estáticamente entre firmware ↔ validador ↔ MySQL ↔ ML ↔ API ↔ Astro. Ejecución en vivo pendiente de dependencias y hardware. |

---

## F. Pendientes obligatorios antes de operación real

1. Instalar dependencias Python (`pip install -r requirements-dev.txt`) en un entorno virtual `.venv` y ejecutar `python -m pytest`.
2. Instalar dependencias del dashboard (`cd frontend && npm install`) y ejecutar `npm run check && npm run build`.
3. Ejecutar `database/schema.sql` en MySQL Server 8.0.16+ y crear el usuario `climapredict` según `database/usuarios_permisos.sql.example`.
4. Configurar `.env` y `frontend/.env` a partir de sus plantillas `.env.example`.
5. Resolver físicamente **P1** (niveles 3,3 V / 5 V del BMP180), **P2** (pull-up del DHT22), **P3** (consumo y polaridad del buzzer) y **P4** (calibración de `LDR_INVERTIDO`) antes de energizar el circuito.
6. Compilar y cargar `firmware/climapredict/climapredict.ino`, ejecutar pruebas `H-01`–`H-08` y `C-01`–`C-04`.
7. Recolectar mediciones reales continuas y, al superar el mínimo operativo (`docs/08`), ejecutar `python -m machine_learning.entrenar`.

---

## G. Conclusión

El proyecto ClimaPredict está **listo para pruebas de integración** (una vez instaladas las dependencias Python/Node y levantado MySQL Server 8) y **listo para validación física guiada** (siguiendo la lista previa `P1`–`P4` de `docs/03`).

**No se declara terminado en su totalidad** porque aún requieren ejecución externa: la instalación de `Flask`/`pyserial`/`mysql-connector-python` y `node_modules`, la validación de `schema.sql` en MySQL 8 real, la compilación/carga del firmware en Arduino IDE, las pruebas físicas de hardware (`H-01`–`H-08`) y el entrenamiento de modelos con datos ambientales reales.
