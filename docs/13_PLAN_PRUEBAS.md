# 13. Plan de pruebas

Herramientas: `pytest` para Python; un programa C++ con `assert` para la lógica de alertas; lista manual para hardware.

## Unitarias

| ID | Caso | Esperado |
|---|---|---|
| U-01 | T = 30,0 partiendo de normal | normal |
| U-02 | T = 30,1 | advertencia |
| U-03 | Desde advertencia, T = 29,8 | advertencia (histéresis) |
| U-04 | Desde advertencia, T = 29,4 | normal |
| U-05 | T = 35,1 | crítico |
| U-06 | DHT22 inválido y resto correcto | advertencia |
| U-07 | Pulsar sonando | silenciado, `buzzer_activo` falso |
| U-08 | Expira el silencio y sigue crítico | sonando |
| U-09 | Deja de ser crítico estando silenciado | inactivo |
| U-10 | Pulsar durante el silencio | no se prolonga |
| U-11 | Temporizador con desbordamiento de `millis` | duración correcta |
| U-12 | Validador: casos de la tabla de `05`, `NaN`, booleano como número, clave extra | según `05` |
| U-13 | Alterar datos posteriores a `t` | las características de `t` no cambian |
| U-14 | Huecos en el objetivo | la fila se descarta |
| U-15 | Purga entre bloques | ningún objetivo cruza el límite |
| U-16 | MAE y RMSE con un caso calculado a mano | coincide |

## Integración

| ID | Caso | Esperado |
|---|---|---|
| I-01 | Puerto simulado → ingesta → MySQL de pruebas | fila correcta en UTC |
| I-02 | MySQL detenido y reiniciado | cola vaciada sin duplicados |
| I-03 | Cada endpoint con datos y vacío | contrato de `11` |
| I-04 | Parámetros inválidos | 400 |
| I-05 | Entrenar → activar → predecir | predicción guardada y consultable |
| I-06 | Artefacto con `sha256` alterado | no se carga |

El lector serial debe aceptar un flujo inyectable para estas pruebas.

## Hardware

| ID | Prueba | Esperado |
|---|---|---|
| H-01 | Escaneo I²C | 0x77 |
| H-02 | Comparar T y H con un instrumento de referencia | diferencias anotadas |
| H-03 | Tapar e iluminar el LDR | el valor sube con la luz |
| H-04 | Forzar cada nivel con umbrales temporales | un solo LED correcto |
| H-05 | Pulsar en crítico | silencio de 60 s, LED rojo y JSON continúan |
| H-06 | Desconectar DHT22 (sin energía) y encender | `null`, amarillo, sin bloqueo |
| H-07 | Ídem con BMP180 | `presion_hpa: null`, sin bloqueo |
| H-08 | Funcionamiento sin software en el ordenador | alertas operativas |

Restaurar los umbrales después de H-04.

## Comunicación

| ID | Prueba | Esperado |
|---|---|---|
| C-01 | 1 h de captura | unas 720 líneas, sin texto ajeno |
| C-02 | Desconectar y reconectar USB | reconexión automática |
| C-03 | Monitor Serie abierto | error claro y reintento |
| C-04 | Conexión a mitad de línea | primera línea descartada sin fallo |

## Machine Learning

- Comparar siempre contra persistencia en las mismas filas.
- Mismos datos y semilla producen las mismas métricas.
- Las columnas en inferencia coinciden en nombre y orden con las de entrenamiento.
- Revisar la gráfica de residuos del conjunto de prueba.
- No existe un umbral de precisión como criterio de aprobación; el criterio es que el proceso sea correcto y los resultados se informen.

## Frontend

Revisión manual en móvil y escritorio de los estados de `09`; `astro check` sin errores.
