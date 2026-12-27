# 02. Arquitectura general

## Vista de componentes

```mermaid
flowchart TB
    subgraph EST["Estación física"]
        SEN["DHT22 (D2)<br/>BMP180 (I2C)<br/>LDR (A0)"]
        ARD["Arduino UNO R3"]
        ACT["LEDs D4-D6<br/>Buzzer D7"]
        BTN["Pulsador D8"]
        SEN --> ARD
        BTN --> ARD
        ARD --> ACT
    end
    subgraph PC["Ordenador local"]
        ING["Ingesta serial"]
        API["API REST Flask"]
        PRE["Servicio de predicción"]
        TRN["Entrenamiento ML (manual)"]
        DB[("MySQL")]
        ART["Artefactos .joblib"]
        WEB["Dashboard Astro"]
    end
    ARD -->|"USB Serial, JSON, 115200"| ING
    ING --> DB
    ING -->|"último mensaje en memoria"| API
    DB --> API
    DB --> PRE
    ART --> PRE
    PRE --> DB
    DB --> TRN
    TRN --> ART
    TRN -->|"métricas"| DB
    WEB -->|"HTTP GET"| API
```

## Separación de responsabilidades

| Función | Responsable | No debe |
|---|---|---|
| Adquisición | Firmware (`sensores`) | Guardar historial |
| Control físico de alertas | Firmware (`alertas`, `actuadores`) | Depender del ordenador |
| Transporte | Firmware (`protocolo`) y `backend/serial_io` | Mezclar depuración con datos |
| Procesamiento | `backend/servicios` | Recalcular el estado de alerta |
| Persistencia | `backend/db` | Exponer SQL fuera de los repositorios |
| Analítica | `servicios/estadisticas` | Ejecutarse en el navegador sobre datos crudos |
| Predicción | `machine_learning` + `servicios/predicciones` | Usar información futura |
| Visualización | `frontend` | Conectarse a MySQL |

## Flujo de adquisición

```mermaid
flowchart TD
    T{"¿Pasaron 5 s?"} -->|No| L["Atender pulsador y patrón del buzzer"]
    L --> T
    T -->|Sí| R["Leer DHT22, BMP180 y LDR"]
    R --> V{"¿Lectura válida?"}
    V -->|Sí| K["Conservar valor"]
    V -->|No| N["Marcar como null"]
    K --> E["Evaluar nivel de alerta"]
    N --> E
    E --> O["Actualizar LEDs y buzzer"]
    O --> J["Emitir una línea JSON"]
    J --> T
```

## Flujo de información

1. Arduino lee los sensores y decide el estado de alerta.
2. Actualiza los indicadores físicos y emite el mensaje.
3. El backend recibe la línea, asigna la fecha y hora UTC de recepción y la valida.
4. Guarda la medición y la mantiene como último estado en memoria.
5. Cada 60 s el servicio de predicción usa el historial reciente y los modelos activos.
6. El dashboard consulta la API periódicamente.

## Decisiones de arquitectura

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| Lógica de alertas en Arduino | Funciona sin ordenador | Comandos desde el backend |
| Comunicación unidireccional | No se requiere control remoto | Protocolo bidireccional |
| Un solo proceso backend con hilos | Un único dueño del puerto serial; simplicidad | Ingesta y API separadas con broker |
| Sondeo HTTP cada 5 s | Coincide con la frecuencia de datos | WebSockets |
| Entrenamiento separado de la API | No bloquear la ingesta | Entrenar desde un endpoint |
| Ejecución solo local (`127.0.0.1`) | Sin autenticación no debe exponerse a la red | Publicar en la red local |

## Comportamiento ante fallos

| Fallo | Comportamiento esperado |
|---|---|
| Ordenador apagado o sin backend | La estación sigue midiendo y alertando (con alimentación) |
| Cable USB desconectado | La estación se apaga (es su alimentación); el backend reintenta |
| Sensor con error | Campo `null`, LED según `04` |
| MySQL caído | El backend retiene hasta 720 mediciones (≈1 h) en memoria y reintenta |
| Sin modelo entrenado | La API indica `disponible: false`; el resto funciona |
| Backend caído | El dashboard lo señala y marca los datos como desactualizados |
