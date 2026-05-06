# Parte 4 – Diseño en Tinybird

## 1. Cómo modelar en Tinybird

### Data Source principal: `ecommerce_events`

```sql
SCHEMA >
    `event_id`   String,
    `user_id`    String,
    `event_type` LowCardinality(String),  -- product_view | add_to_cart | purchase
    `product_id` String,
    `timestamp`  DateTime,
    `price`      Float32,
    `country`    LowCardinality(String)

ENGINE = ReplacingMergeTree
ENGINE_PARTITION_KEY = toYYYYMM(timestamp)
ENGINE_SORTING_KEY = (event_id, timestamp)
```

**Decisiones de diseño:**
- `LowCardinality(String)` en `event_type` y `country` → menos memoria, queries más rápidas.
- `ReplacingMergeTree` con `ENGINE_SORTING_KEY = (event_id, timestamp)` → Tinybird deduplica automáticamente usando el `event_id` como clave.
- `ENGINE_PARTITION_KEY = toYYYYMM(timestamp)` → queries por mes son eficientes al no leer particiones innecesarias.

---

## 2. Qué Pipes crear

### Pipe 1: `validate_events` (Materializada)

Filtra eventos inválidos antes de llegar a métricas.

```sql
SELECT
    event_id,
    user_id,
    event_type,
    product_id,
    timestamp,
    price,
    country
FROM ecommerce_events
WHERE
    event_id   != ''
    AND user_id != ''
    AND event_type IN ('product_view', 'add_to_cart', 'purchase')
    AND (event_type != 'purchase' OR price > 0)
```

### Pipe 2: `metrics_api` (API Endpoint)

El endpoint principal con parámetros opcionales de filtro.

```sql
%
SELECT
    countIf(event_type = 'purchase')                          AS purchases,
    sumIf(price, event_type = 'purchase')                     AS total_revenue,
    uniqExact(user_id)                                        AS unique_users,
    uniqExactIf(user_id, event_type = 'purchase') /
      nullIf(uniqExactIf(user_id, event_type = 'product_view'), 0) AS conversion_rate,
    topK(5)(product_id)                                       AS top_products
FROM validate_events
WHERE
    {% if defined(country) %}
        country = {{ String(country, '') }}
    {% end %}
    {% if defined(from_date) %}
        AND timestamp >= {{ DateTime(from_date, '1970-01-01 00:00:00') }}
    {% end %}
    {% if defined(to_date) %}
        AND timestamp <= {{ DateTime(to_date, '2099-12-31 23:59:59') }}
    {% end %}
```

### Pipe 3: `top_products_mv` (Vista Materializada)

Pre-agrega conteo de productos por hora para acelerar queries de `top_products`.

```sql
SELECT
    toStartOfHour(timestamp) AS hour,
    country,
    product_id,
    count() AS event_count
FROM validate_events
GROUP BY hour, country, product_id
```

### Pipe 4: `validation_report` (API Endpoint)

Retorna el resumen de validación (Parte 1) en tiempo real.

```sql
SELECT
    count()                                       AS total_events,
    countIf(
        event_id != '' AND user_id != ''
        AND event_type IN ('product_view','add_to_cart','purchase')
        AND (event_type != 'purchase' OR price > 0)
    )                                             AS valid_events,
    countIf(
        event_id = '' OR user_id = ''
        OR event_type NOT IN ('product_view','add_to_cart','purchase')
        OR (event_type = 'purchase' AND price <= 0)
    )                                             AS invalid_events
FROM ecommerce_events
```

---

## 3. Cómo evitar duplicados

### Estrategia 1 – `ReplacingMergeTree` (principal)
- Tinybird usa ClickHouse bajo el capó.
- Con `ENGINE = ReplacingMergeTree` y `ENGINE_SORTING_KEY = event_id`, las filas con el mismo `event_id` se consolidan automáticamente en el background.
- Para queries que requieran datos **100% deduplicados inmediatamente**, se usa `FINAL`:
  ```sql
  SELECT * FROM ecommerce_events FINAL WHERE ...
  ```
  > FINAL tiene mayor costo; usarlo solo en pipes críticos, no en alta frecuencia.

### Estrategia 2 – Deduplicación en ingestión (recomendada para tiempo real)
- Antes de enviar eventos a Tinybird, el productor corre `process_events()` (Parte 1).
- Solo se envían los `valid_events` ya deduplicados.
- Tinybird actúa como capa de almacenamiento y agregación, no como validador.

### Estrategia 3 – Quarantine Data Source
- Crear un segundo Data Source `events_quarantine` para almacenar eventos inválidos/duplicados.
- Permite auditoría y re-procesamiento sin contaminar los datos principales.

---

## 4. Cómo escalar

### Ingestión de alto volumen
- **Events API de Tinybird** soporta ingestión directa vía HTTP en tiempo real (batch o streaming).
- Para millones de eventos por segundo: usar **Kafka → Tinybird Kafka Connector**, que consume topics y escribe directamente al Data Source con particionado automático.

### Queries rápidas
- **Vistas Materializadas** (`top_products_mv`) pre-agregan datos por hora, queries en ms.
- **Particionado por mes** evita full scans; queries de "últimas 24h" solo leen 1-2 particiones.
- **LowCardinality** en `country` y `event_type` reduce memoria en filtros de alta cardinalidad.

### Multi-tenancy / Multi-región
- Usar el campo `country` como dimensión de partición adicional si el volumen por país es muy alto.
- Tinybird soporta múltiples **Workspaces** para aislar clientes o regiones.

### APIs escalables
- Los Pipes de Tinybird son endpoints HTTP serverless → escalan horizontalmente sin configuración.
- Añadir **caché de resultados** (Redis, etc.) en el consumer para queries repetitivas con mismos filtros.

### Observabilidad
- Activar **Tinybird Logs** para monitorear latencia de ingestión y queries.
- Crear un Pipe `health_check` que valide tasa de eventos inválidos en tiempo real y dispare alertas si supera un umbral.

---

## Diagrama de flujo

```
Productor de eventos
        │
        ▼
[process_events()]  ←── Parte 1: validación + deduplicación en Python
        │
        ├──── Inválidos/Duplicados ──► events_quarantine (auditoría)
        │
        ▼
Tinybird Events API / Kafka Connector
        │
        ▼
Data Source: ecommerce_events (ReplacingMergeTree)
        │
        ├──── Pipe: validate_events  (filtro SQL adicional)
        │           │
        │           ├──► Pipe: metrics_api      (API Endpoint con filtros)
        │           └──► Pipe: top_products_mv  (Vista Materializada)
        │
        └──── Pipe: validation_report  (reporte de calidad en tiempo real)
```
