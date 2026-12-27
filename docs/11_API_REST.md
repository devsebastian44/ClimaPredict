# 11. API REST

Base: `http://127.0.0.1:8000/api/v1`. Solo `GET`, respuestas JSON UTF-8, fechas ISO 8601 en UTC (`Z`). Los valores de los ejemplos son **ilustrativos**.

## Errores comunes

```json
{"error":{"codigo":"parametro_invalido","mensaje":"'desde' debe ser anterior a 'hasta'"}}
```

| HTTP | Código | Caso |
|---|---|---|
| 400 | `parametro_invalido`, `rango_demasiado_amplio` | Parámetros incorrectos |
| 404 | `no_encontrado`, `sin_datos` | Ruta inexistente o sin mediciones |
| 405 | `metodo_no_permitido` | Método distinto de GET |
| 503 | `base_datos_no_disponible` | MySQL caído |
| 500 | `error_interno` | Fallo no previsto, sin traza en la respuesta |

Todos los endpoints pueden devolver 405 y 500.

## GET /mediciones/actual

Última medición válida (memoria y, si no hay, base de datos). Sin parámetros. Códigos: 200, 404 `sin_datos`, 503.

```json
{"recibida_en":"2026-01-01T12:00:00.000Z","antiguedad_s":3,"vigente":true,
 "temperatura":24.0,"humedad":40.0,"presion_hpa":1013.3,"iluminacion":350,
 "estado_alerta":"normal","buzzer_activo":false,"buzzer_silenciado":false}
```

`vigente` es `true` si la antigüedad es ≤ 15 s.

## GET /mediciones

Historial o serie agregada.

| Parámetro | Tipo | Por defecto |
|---|---|---|
| `desde` | ISO 8601 con zona | `hasta` − 1 h |
| `hasta` | ISO 8601 con zona | ahora |
| `resolucion` | `cruda`, `1m`, `5m`, `1h` | `cruda` |
| `pagina` | entero ≥ 1 | 1 |
| `por_pagina` | 1–1000 | 200 |
| `orden` | `asc`, `desc` | `asc` |

Rango máximo: 7 días en `cruda` y `1m`, 31 en `5m`, 366 en `1h`. Códigos: 200 (lista vacía si no hay datos), 400, 503.

```json
{"resolucion":"cruda","pagina":1,"por_pagina":200,"total":1,
 "datos":[{"recibida_en":"2026-01-01T12:00:00.000Z","temperatura":24.0,"humedad":40.0,
 "presion_hpa":1013.3,"iluminacion":350,"estado_alerta":"normal",
 "buzzer_activo":false,"buzzer_silenciado":false}]}
```

En modo agregado, `recibida_en` es el inicio del intervalo, las variables son medias, `estado_alerta` es el más severo, los booleanos indican si ocurrió alguna vez y se añade `muestras`.

## GET /estadisticas

Parámetros: `desde`, `hasta` (por defecto, últimas 24 h; máximo 366 días). Códigos: 200, 400, 503.

```json
{"desde":"2026-01-01T00:00:00Z","hasta":"2026-01-02T00:00:00Z","muestras":2,
 "variables":{
  "temperatura":{"min":23.0,"max":25.0,"media":24.0,"validas":2},
  "humedad":{"min":39.0,"max":41.0,"media":40.0,"validas":2},
  "presion_hpa":{"min":1013.0,"max":1013.6,"media":1013.3,"validas":2},
  "iluminacion":{"min":300,"max":400,"media":350,"validas":2}},
 "alertas":{"normal":2,"advertencia":0,"critico":0}}
```

Sin datos: `muestras: 0` y estadísticos `null`.

## GET /sistema/estado

Sin parámetros. Siempre 200 si el backend responde.

```json
{"backend":"en_linea","base_datos":"conectada",
 "serial":{"estado":"conectado","puerto":"COM3"},
 "arduino":{"estado":"en_linea","ultimo_mensaje_en":"2026-01-01T12:00:00.000Z"},
 "mensajes_descartados":0,"pendientes_guardar":0}
```

| Campo | Valores |
|---|---|
| `base_datos` | `conectada`, `desconectada` |
| `serial.estado` | `conectado`, `desconectado` |
| `arduino.estado` | `en_linea` (mensaje ≤ 15 s), `sin_datos` |

## GET /alertas/estado

Sin parámetros. Códigos: 200, 404 `sin_datos`, 503.

```json
{"estado_alerta":"critico","led":"rojo","buzzer_activo":false,"buzzer_silenciado":true,
 "desde":"2026-01-01T11:58:00.000Z","recibida_en":"2026-01-01T12:00:00.000Z","vigente":true}
```

`led` se deriva de `estado_alerta`. `desde` es el inicio del tramo continuo con ese nivel, buscando como máximo 24 h.

## GET /predicciones

Última predicción por horizonte. Sin parámetros. Códigos: 200, 503.

```json
{"datos":[
 {"horizonte_min":15,"disponible":true,"origen":"2026-01-01T12:00:00Z",
  "objetivo":"2026-01-01T12:15:00Z","temperatura_predicha":24.2,
  "modelo":{"id":1,"algoritmo":"persistencia"}},
 {"horizonte_min":30,"disponible":false,"motivo":"sin_modelo"},
 {"horizonte_min":60,"disponible":false,"motivo":"historial_insuficiente"}]}
```

Una predicción cuyo origen tenga más de 3 min se informa como `disponible: false`, `motivo: "desactualizada"`.

## GET /predicciones/historial

Comparación real contra predicho.

| Parámetro | Regla |
|---|---|
| `horizonte` | Obligatorio: 15, 30 o 60 |
| `desde`, `hasta` | Sobre el instante objetivo; por defecto últimas 24 h; máximo 7 días |

Códigos: 200, 400, 503.

```json
{"horizonte_min":15,"datos":[
 {"objetivo":"2026-01-01T12:15:00Z","predicha":24.2,"real":24.1,"modelo_id":1}]}
```

`real` es `null` si aún no existe o faltan datos.

## GET /modelos/metricas

| Parámetro | Regla |
|---|---|
| `solo_activos` | `true` (defecto) o `false` (todos los del último entrenamiento) |

Códigos: 200 (lista vacía sin entrenamiento), 400, 503.

```json
{"datos":[{"id":1,"horizonte_min":15,"algoritmo":"persistencia","conjunto_variables":"A",
 "activo":true,"mae_validacion":0.3,"rmse_validacion":0.4,"mae_prueba":0.3,
 "rmse_prueba":0.4,"filas_prueba":200,"entrenado_en":"2026-01-01T00:00:00Z"}]}
```

La persistencia y el modelo seleccionado tienen métricas de prueba; en los demás candidatos son `null`.
