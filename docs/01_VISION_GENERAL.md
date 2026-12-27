# 01. Visión general

## Descripción

ClimaPredict es un sistema de monitoreo ambiental formado por una estación física (Arduino UNO R3) y una plataforma de software que almacena, analiza, visualiza y predice a partir de las mediciones.

## Problema

Una lectura aislada de un sensor no permite revisar la evolución del ambiente, relacionar variables ni anticipar cambios. Se necesita un registro continuo, con marca temporal, que avise localmente de condiciones fuera de rango y sirva como base de datos propia para modelos predictivos.

## Objetivo general

Construir un laboratorio de monitoreo ambiental que capture datos reales y permita analizar su comportamiento y predecir la temperatura a corto plazo.

## Objetivos específicos

1. Medir temperatura, humedad, presión atmosférica e iluminación relativa cada 5 s.
2. Indicar localmente el estado ambiental con LEDs y buzzer, sin depender del ordenador.
3. Transmitir las mediciones por USB Serial en JSON.
4. Validar y persistir cada mensaje en MySQL.
5. Exponer los datos mediante una API REST.
6. Visualizar valores actuales, históricos y predicciones en un dashboard.
7. Entrenar y comparar modelos para predecir la temperatura a 15, 30 y 60 min.

## Alcance

**Incluido:** una estación, un ordenador local, un usuario local, alimentación USB, almacenamiento en MySQL, entrenamiento manual bajo demanda e inferencia periódica.

**Excluido:** pantallas, actuadores distintos de LEDs y buzzer, conectividad inalámbrica, despliegue en la nube, autenticación de usuarios, varias estaciones, control remoto de la estación desde el dashboard y predicción meteorológica regional.

## Funcionalidades

| Ámbito | Funcionalidad |
|---|---|
| Estación | Lecturas, tres estados de alerta, alerta sonora, silenciamiento temporal |
| Backend | Ingesta, validación, reconexión, persistencia, API |
| Analítica | Estadísticas por rango y series agregadas |
| Predicción | Temperatura a 15, 30 y 60 min con métricas MAE y RMSE |
| Dashboard | Estado actual, conexión, gráficos, historial, real contra predicho |

## Límites conocidos

- Las predicciones describen el entorno donde se recopilaron los datos. Trasladar la estación invalida en la práctica los modelos.
- La precisión no puede anticiparse: depende de la cantidad, continuidad y calidad de los datos.
- La iluminación es una lectura relativa (0–1023), no lux.
- Los umbrales de alerta son parámetros operativos del proyecto, no estándares meteorológicos ni sanitarios.
