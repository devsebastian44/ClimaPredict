# 07. Arquitectura de la base de datos

Requiere MySQL Server 8.0.16 o superior (restricciones `CHECK`). Motor InnoDB, `utf8mb4`. Todas las fechas se guardan en UTC.

## Modelo relacional

```mermaid
erDiagram
    MEDICIONES ||--o{ PREDICCIONES : "origen de"
    MODELOS ||--o{ PREDICCIONES : genera
    ENTRENAMIENTOS ||--|{ MODELOS : produce
    MEDICIONES {
        bigint id PK
        datetime recibida_en
        decimal temperatura
        decimal humedad
        decimal presion_hpa
        smallint iluminacion
        enum estado_alerta
        boolean buzzer_activo
        boolean buzzer_silenciado
    }
    ENTRENAMIENTOS {
        int id PK
        datetime ejecutado_en
        datetime datos_desde
        datetime datos_hasta
    }
    MODELOS {
        int id PK
        int entrenamiento_id FK
        smallint horizonte_min
        varchar algoritmo
        boolean activo
    }
    PREDICCIONES {
        bigint medicion_id PK
        int modelo_id PK
        decimal valor_predicho
    }
```

## Criterios para evitar redundancia

- El color del LED se deriva de `estado_alerta`; no se guarda.
- Los episodios de silenciamiento se derivan de los cambios de `buzzer_silenciado`; no hay tabla aparte. Su precisión es la del intervalo de 5 s.
- El instante objetivo de una predicción se deriva de la medición de origen y el horizonte.
- El valor real comparado se calcula a partir de `mediciones`.

## SQL inicial (`database/schema.sql`)

```sql
CREATE DATABASE IF NOT EXISTS climapredict CHARACTER SET utf8mb4;
USE climapredict;

CREATE TABLE IF NOT EXISTS mediciones (
  id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  recibida_en        DATETIME(3) NOT NULL,
  temperatura        DECIMAL(4,1) NULL,
  humedad            DECIMAL(4,1) NULL,
  presion_hpa        DECIMAL(5,1) NULL,
  iluminacion        SMALLINT UNSIGNED NULL,
  estado_alerta      ENUM('normal','advertencia','critico') NOT NULL,
  buzzer_activo      BOOLEAN NOT NULL,
  buzzer_silenciado  BOOLEAN NOT NULL,
  UNIQUE KEY uq_mediciones_recibida (recibida_en),
  CHECK (temperatura BETWEEN -40 AND 80),
  CHECK (humedad BETWEEN 0 AND 100),
  CHECK (presion_hpa BETWEEN 300 AND 1100),
  CHECK (iluminacion <= 1023)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS entrenamientos (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  ejecutado_en    DATETIME(3) NOT NULL,
  datos_desde     DATETIME(3) NOT NULL,
  datos_hasta     DATETIME(3) NOT NULL,
  version_sklearn VARCHAR(20) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS modelos (
  id                 INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  entrenamiento_id   INT UNSIGNED NOT NULL,
  horizonte_min      SMALLINT UNSIGNED NOT NULL,
  algoritmo          VARCHAR(40) NOT NULL,
  conjunto_variables VARCHAR(20) NOT NULL,
  mae_validacion     DOUBLE NOT NULL,
  rmse_validacion    DOUBLE NOT NULL,
  mae_prueba         DOUBLE NULL,
  rmse_prueba        DOUBLE NULL,
  filas_entrenamiento INT UNSIGNED NOT NULL,
  filas_prueba       INT UNSIGNED NOT NULL,
  ruta_artefacto     VARCHAR(255) NULL,
  sha256             CHAR(64) NULL,
  activo             BOOLEAN NOT NULL DEFAULT FALSE,
  horizonte_activo   SMALLINT UNSIGNED
      GENERATED ALWAYS AS (IF(activo, horizonte_min, NULL)) STORED,
  FOREIGN KEY (entrenamiento_id) REFERENCES entrenamientos(id),
  UNIQUE KEY uq_modelo_activo (horizonte_activo),
  CHECK (horizonte_min IN (15,30,60))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS predicciones (
  medicion_id    BIGINT UNSIGNED NOT NULL,
  modelo_id      INT UNSIGNED NOT NULL,
  valor_predicho DECIMAL(5,2) NOT NULL,
  PRIMARY KEY (medicion_id, modelo_id),
  KEY idx_predicciones_modelo (modelo_id, medicion_id),
  FOREIGN KEY (medicion_id) REFERENCES mediciones(id),
  FOREIGN KEY (modelo_id) REFERENCES modelos(id)
) ENGINE=InnoDB;
```

## Índices y volumen

La clave única sobre `recibida_en` cubre las consultas por rango y evita duplicados al reintentar; una inserción duplicada se trata como ya guardada. A un registro cada 5 s hay unas 17 280 filas al día y 6,3 millones al año, manejable sin particionado.

## Activación de modelos

En una transacción: desactivar el modelo activo del horizonte y activar el nuevo. La clave única garantiza un solo activo por horizonte.

## Consultas con atención especial

- El máximo de un `ENUM` se compara como texto. Para obtener el estado más severo usar `MAX(estado_alerta + 0)` y convertir el índice a etiqueta.
- Origen de una predicción: final del minuto que contiene a la medición asociada. Objetivo: origen más `horizonte_min`.

## Conversión de tipos

El conector devuelve `Decimal`; convertir a `float` antes de serializar o usar Pandas.
