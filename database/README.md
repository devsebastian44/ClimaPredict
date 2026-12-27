# Base de datos (MySQL Server 8)

Contiene la definición relacional de ClimaPredict conforme a `docs/07_ARQUITECTURA_BASE_DATOS.md`.

## Requisitos

- **MySQL Server 8.0.16 o superior** (necesario para hacer efectivas las restricciones `CHECK`).
- Motor **InnoDB** y codificación **utf8mb4**.
- Todas las marcas de tiempo se almacenan en **UTC** (`DATETIME(3)`).

## Archivos

| Archivo | Propósito |
|---|---|
| `schema.sql` | Crea la base de datos `climapredict` y las 4 tablas (`mediciones`, `entrenamientos`, `modelos`, `predicciones`) |
| `usuarios_permisos.sql.example` | Plantilla para crear el usuario `climapredict` con permisos mínimos (`SELECT`, `INSERT`, `UPDATE`) |

## Instalación

```bash
mysql -u root -p -e "source database/schema.sql"
```

Luego crear el usuario de la aplicación usando `usuarios_permisos.sql.example` (reemplazando la contraseña de ejemplo) y configurar `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD` en el archivo `.env`.

## Decisiones de modelado (evitar redundancia)

- El color del LED se deriva de `estado_alerta`.
- Los episodios de silenciamiento se derivan de las transiciones de `buzzer_silenciado`.
- El instante objetivo de una predicción se calcula a partir del final del minuto de la medición origen más `horizonte_min`.
- La columna generada `horizonte_activo` con índice único garantiza un único modelo activo por horizonte (15, 30 y 60 min).
- La clave única `uq_mediciones_recibida` sobre `recibida_en` acelera consultas por rango y evita duplicados durante reintentos de inserción.
