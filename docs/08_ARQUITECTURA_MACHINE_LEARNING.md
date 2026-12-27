# 08. Arquitectura de Machine Learning

## Objetivo

Predecir la temperatura a 15, 30 y 60 minutos con un modelo independiente por horizonte (estrategia directa). No se garantiza ninguna precisión antes de evaluar con datos reales.

## Flujo

```mermaid
flowchart TD
    A[("mediciones")] --> B["Limpieza y validación"]
    B --> C["Remuestreo a 1 minuto"]
    C --> D["Características con solo el pasado"]
    D --> E["Objetivo T(t+h)"]
    E --> F["División cronológica con purga"]
    F --> G["Entrenar y comparar en validación"]
    G --> H["Evaluación final en prueba"]
    H --> I["Guardar artefacto y métricas"]
    I --> J["Activar modelo"]
    J --> K["Inferencia cada 60 s"]
```

## Preparación de datos

1. Leer en orden cronológico; descartar valores fuera de rango.
2. Remuestrear a intervalos de 1 min con `closed="left", label="right"`: la fila `t` solo contiene datos anteriores a `t`.
3. Usar la media de cada variable. Un minuto es válido para una variable con al menos 6 de 12 muestras.
4. Rellenar hacia adelante huecos de predictores de hasta 2 min. **Nunca** rellenar el objetivo ni interpolar con datos posteriores.
5. Descartar filas cuya ventana o cuyo objetivo falten.

Revisar antes de entrenar periodos de manipulación de la estación (pruebas con calor, traslados) y excluirlos mediante una lista de intervalos en la configuración.

## Características

| Grupo | Variables |
|---|---|
| Temperatura | T(t), retardos 1, 5, 15, 30 min; cambios a 5 y 15 min; media y desviación de 15 y 30 min |
| Tiempo | seno y coseno de la hora local (zona configurable) |
| Humedad, presión, iluminación | valor actual, cambio a 15 min, media de 15 min |

Se requieren 30 minutos de historial continuo para predecir.

## ¿Aportan las variables adicionales?

| Conjunto | Contenido |
|---|---|
| A | Temperatura y tiempo |
| B | A + humedad |
| C | A + presión |
| D | A + iluminación |
| E | Todas |

Se comparan sobre **las mismas filas**. Se adopta un conjunto mayor que A solo si reduce el MAE de validación al menos un 2 % (criterio operativo configurable). Las importancias de Random Forest son orientativas y no sustituyen esta comparación.

## Modelos

| Modelo | Definición |
|---|---|
| Persistencia | T̂(t+h) = T(t). Referencia obligatoria |
| Regresión lineal | `LinearRegression` |
| Random Forest | `RandomForestRegressor`, `random_state` fijo, rejilla pequeña de `max_depth` y `min_samples_leaf` |

Los modelos entrenables predicen el cambio `T(t+h) − T(t)` y se suma `T(t)`. Así Random Forest no queda limitado a las temperaturas vistas en entrenamiento. No se proponen otros modelos hasta comprobar que estos tres son insuficientes.

## División y evaluación

- Cronológica: 70 % entrenamiento, 15 % validación, 15 % prueba. Sin mezclar al azar.
- Purga: eliminar de cada bloque las filas cuyo objetivo `t+h` cae en el bloque siguiente.
- Hiperparámetros, conjunto de variables y algoritmo se eligen **solo** con validación.
- El elegido se reentrena con entrenamiento + validación (con purga) y se evalúa una vez en prueba. Ese mismo artefacto se despliega.
- Si ningún modelo mejora a la persistencia en validación, el activo es la persistencia.

MAE = media de |real − predicho|. RMSE = raíz de la media del error al cuadrado; penaliza más los errores grandes. Informar ambos por horizonte, junto a los de persistencia en las mismas filas. Diferencias menores que la exactitud del DHT22 (±0,5 °C típica) deben interpretarse con cautela.

## Cantidad de datos

Mínimos operativos para permitir el entrenamiento: 1000 filas útiles de entrenamiento y 200 de prueba. Recomendado: al menos 7 días casi continuos, idealmente varias semanas. Cumplir el mínimo no asegura buenos resultados.

## Persistencia e inferencia

- Artefactos `joblib` en `machine_learning/artefactos/` (se crea al entrenar, excluido de Git), con lista ordenada de características y horizonte.
- Cargar solo artefactos propios y verificar `sha256`: deserializar un archivo ajeno puede ejecutar código. Si la versión de scikit-learn difiere, reentrenar.
- Cada 60 s se toman los minutos cerrados recientes. El origen es el último minuto válido (antigüedad ≤ 2 min) y la predicción se asocia a su última medición. El objetivo es el origen más `h`.
- Para comparar, el valor real es la media del minuto que termina en el objetivo. Si falta, se muestra vacío.

## Orden de ejecución

`python -m machine_learning.entrenar` entrena, compara, imprime una tabla, registra los resultados y activa el mejor de cada horizonte. Con `--sin-activar` solo evalúa. La API toma el modelo activo en el siguiente ciclo.
