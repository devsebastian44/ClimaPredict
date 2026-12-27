-- =============================================================================
-- ClimaPredict - Esquema inicial de base de datos MySQL
-- Requiere: MySQL Server 8.0.16 o superior (restricciones CHECK).
-- Motor: InnoDB | Codificación: utf8mb4 | Fechas: UTC (DATETIME(3)).
-- Referencia obligatoria: docs/07_ARQUITECTURA_BASE_DATOS.md
-- =============================================================================

CREATE DATABASE IF NOT EXISTS climapredict
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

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
  id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  entrenamiento_id    INT UNSIGNED NOT NULL,
  horizonte_min       SMALLINT UNSIGNED NOT NULL,
  algoritmo           VARCHAR(40) NOT NULL,
  conjunto_variables  VARCHAR(20) NOT NULL,
  mae_validacion      DOUBLE NOT NULL,
  rmse_validacion     DOUBLE NOT NULL,
  mae_prueba          DOUBLE NULL,
  rmse_prueba         DOUBLE NULL,
  filas_entrenamiento INT UNSIGNED NOT NULL,
  filas_prueba        INT UNSIGNED NOT NULL,
  ruta_artefacto      VARCHAR(255) NULL,
  sha256              CHAR(64) NULL,
  activo              BOOLEAN NOT NULL DEFAULT FALSE,
  horizonte_activo    SMALLINT UNSIGNED
      GENERATED ALWAYS AS (IF(activo, horizonte_min, NULL)) STORED,
  FOREIGN KEY (entrenamiento_id) REFERENCES entrenamientos(id),
  UNIQUE KEY uq_modelo_activo (horizonte_activo),
  CHECK (horizonte_min IN (15, 30, 60))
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
