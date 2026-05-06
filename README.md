# E-Commerce Event Processor

Solución a la prueba técnica de procesamiento de eventos de e-commerce en tiempo real.

## Estructura del proyecto

```
script_validator/
├── events_processor.py        # Lógica principal (Partes 1, 2 y 3)
├── test_events.py             # Script de demostración con casos de prueba
├── parte4_diseno_tinybird.md  # Diseño de arquitectura en Tinybird (Parte 4)
└── README.md
```

---

## Cómo ejecutar

Requiere **Python 3.10+** (se usan type hints con `tuple[...]` y `list[...]` nativos).

```bash
# Correr los tests de demostración
python -X utf8 test_events.py
```

> `-X utf8` asegura la salida correcta de caracteres en Windows.

---

## Uso como módulo

```python
from events_processor import get_metrics

events = [
    {
        "event_id": "evt_001",
        "user_id": "u_123",
        "event_type": "product_view",
        "product_id": "p_10",
        "timestamp": "2026-05-03T10:15:00Z",
        "price": 0,
        "country": "CR"
    },
    {
        "event_id": "evt_002",
        "user_id": "u_123",
        "event_type": "purchase",
        "product_id": "p_10",
        "timestamp": "2026-05-03T10:25:00Z",
        "price": 49.99,
        "country": "CR"
    },
]

# Sin filtros
resultado = get_metrics(events)

# Con filtros opcionales (todos combinables)
resultado = get_metrics(
    events,
    country="CR",
    from_date="2026-05-01T00:00:00Z",
    to_date="2026-05-31T23:59:59Z"
)
```

---

## Parte 1 — Validaciones aplicadas

| Regla            | Campo          | Condición                                                |
| ---------------- | -------------- | --------------------------------------------------------- |
| Requerido        | `event_id`   | No vacío y no `None`                                   |
| Requerido        | `user_id`    | No vacío y no `None`                                   |
| Dominio válido  | `event_type` | Debe ser `product_view`, `add_to_cart` o `purchase` |
| Formato válido  | `timestamp`  | Parseable como ISO 8601                                   |
| Regla de negocio | `price`      | Si `event_type == "purchase"` → `price > 0`          |
| Sin repeticiones | `event_id`   | Duplicados detectados y contados por separado             |

Un evento **duplicado** no se cuenta como válido ni como inválido: se reporta en su propia categoría para no distorsionar las métricas.

### Formato de respuesta

```json
{
  "total_events": 13,
  "valid_events": 7,
  "invalid_events": 5,
  "duplicated_events": 1,
  "details": {
    "valid": [...],
    "invalid": [{ "event": {...}, "errors": ["..."] }],
    "duplicated": [{ "event_id": "evt_001", "event": {...} }]
  }
}
```

---

## Parte 2 — Métricas calculadas

| Métrica            | Descripción                                           |
| ------------------- | ------------------------------------------------------ |
| `total_revenue`   | Suma de `price` en eventos `purchase`              |
| `purchases`       | Cantidad de eventos `purchase` válidos              |
| `unique_users`    | Usuarios únicos en todos los eventos válidos         |
| `conversion_rate` | Usuarios que compraron / usuarios que vieron productos |
| `top_products`    | Top 5 productos por frecuencia de aparición           |

> `conversion_rate` se calcula sobre **usuarios únicos**, no sobre conteo de eventos. Si ningún usuario vio un producto, la tasa es `0.0`.

---

## Parte 3 — API `get_metrics()`

Función principal que orquesta el pipeline completo:

```
eventos crudos
    → validación y deduplicación   (Parte 1)
    → filtrado por país / fechas
    → cálculo de métricas          (Parte 2)
    → resultado consolidado
```

**Firma:**

```python
get_metrics(
    events: list[dict],
    country: str | None = None,
    from_date: str | None = None,   # ISO 8601, ej: "2026-05-01T00:00:00Z"
    to_date: str | None = None      # ISO 8601, ej: "2026-05-31T23:59:59Z"
) -> dict
```

Los filtros son **opcionales e independientes**: se pueden usar solos o combinados.
Los filtros se aplican sobre eventos ya validados, **antes** de calcular métricas.

---

## Parte 4 — Diseño en Tinybird

Ver [`parte4_diseno_tinybird.md`](./parte4_diseno_tinybird.md) para el diseño completo de:

- Modelado del Data Source con `ReplacingMergeTree`
- Pipes de validación, métricas y vistas materializadas
- Estrategias anti-duplicados (3 capas)
- Consideraciones de escala con Kafka y ClickHouse

---

## Decisiones de diseño

**Separación de responsabilidades:** cada función hace exactamente una cosa.
`validate_event()` evalúa un evento. `process_events()` coordina el lote y detecta duplicados. `calculate_metrics()` solo calcula — no valida. `get_metrics()` orquesta el pipeline completo.

**Duplicados fuera de la validación:** un evento duplicado es estructuralmente válido; contarlo como inválido distorsionaría las métricas de calidad de datos. Se reporta por separado.

**Un solo recorrido para métricas:** `calculate_metrics()` acumula todos los contadores en un único `for` — complejidad `O(n)` independiente del número de métricas calculadas.

**Filtros post-validación:** los filtros de `get_metrics()` se aplican sobre el conjunto ya limpio, garantizando que las métricas de un país o período nunca incluyan datos inválidos.

---

## Recomendación para el lector

Para una mejor experiencia al leer este README y el documento de diseño en Tinybird, se recomienda instalar la extensión **Office Viewer (Markdown Editor)** en Visual Studio Code.

Permite visualizar archivos `.md` con formato enriquecido directamente en el editor, sin necesidad de un navegador externo.

**Cómo instalarla:**
1. Abrir VS Code
2. Ir a la pestaña de Extensiones (`Ctrl+Shift+X`)
3. Buscar: `Office Viewer`
4. Instalar la publicada por **cweijan**
5. Abrir cualquier archivo `.md` y hacer clic en el ícono de vista previa (`Ctrl+Shift+V`)
