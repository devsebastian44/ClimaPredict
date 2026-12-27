# 12. Plan de implementación

| Fase | Trabajo | Depende de | Criterio de finalización |
|---|---|---|---|
| 0. Preparación | Repositorio, entorno, versiones fijadas, `.env.example` | — | Instalación limpia sin errores |
| 1. Hardware | Resolver P1–P4 y montar por partes | 0 | Lista de `03` completa y cada sensor probado |
| 2. Firmware | Sensores, alertas, pulsador, JSON | 1 | Pruebas de `alertas` y de hardware aprobadas; 1 h emitiendo sin líneas inválidas |
| 3. Base de datos | Esquema y usuario | 0 | `schema.sql` se ejecuta en limpio |
| 4. Ingesta | Lector, validador, persistencia | 3 (con simulación) y 2 (integración) | Reconexión probada; datos en MySQL |
| 5. API de mediciones | Actual, historial, estadísticas, estado, alertas | 4 | Pruebas de contrato aprobadas |
| 6. Dashboard base | Inicio e historial | 5 | Todos los estados de interfaz comprobados |
| 7. Recolección | Operar la estación y revisar huecos | 4 | Datos mínimos de `08` |
| 8. ML | Preparación, entrenamiento, evaluación | 7 (código desde 3 con datos sintéticos de prueba) | Tabla comparativa y modelos registrados |
| 9. Predicción | Inferencia, endpoints y página | 5, 8 | Real contra predicho visible |
| 10. Cierre | Pruebas completas y documentación | 9 | `13` aprobado y `README` actualizado |

**Iniciar la recolección (fase 7) en cuanto termine la fase 4**: los datos reales son el recurso que más tarda en obtenerse. El ordenador no debe suspenderse durante la captura.

Los datos sintéticos solo sirven para probar código: deben usar una base de datos separada y nunca presentarse como resultados.
