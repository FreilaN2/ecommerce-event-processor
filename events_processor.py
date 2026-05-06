"""

Estructura de un evento:
{
    "event_id": "evt_001",
    "user_id": "u_123",
    "event_type": "product_view",
    "product_id": "p_10",
    "timestamp": "2026-05-03T10:15:00Z",
    "price": 0,
    "country": "CR"
}

Tipos válidos: product_view, add_to_cart, purchase
"""

from datetime import datetime, timezone
from collections import defaultdict
from typing import Optional


# ─────────────────────────────────────────────
# CONSTANTES
# ─────────────────────────────────────────────

VALID_EVENT_TYPES = {"product_view", "add_to_cart", "purchase"}


# ─────────────────────────────────────────────
# PARTE 1 – PROCESAMIENTO Y VALIDACIÓN
# ─────────────────────────────────────────────

def validate_event(event: dict) -> tuple[bool, list[str]]:
    """
    Valida un evento individual según las reglas de negocio.

    Returns:
        (is_valid: bool, errors: list[str])
    """
    errors = []

    # event_id requerido
    if not event.get("event_id"):
        errors.append("event_id es requerido")

    # user_id requerido
    if not event.get("user_id"):
        errors.append("user_id es requerido")

    # event_type válido
    event_type = event.get("event_type")
    if event_type not in VALID_EVENT_TYPES:
        errors.append(
            f"event_type inválido: '{event_type}'. "
            f"Debe ser uno de {VALID_EVENT_TYPES}"
        )

    # timestamp válido (ISO 8601)
    timestamp_str = event.get("timestamp")
    if not timestamp_str:
        errors.append("timestamp es requerido")
    else:
        try:
            datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            errors.append(f"timestamp inválido: '{timestamp_str}'")

    # purchase => price > 0
    if event_type == "purchase":
        price = event.get("price")
        if price is None or not isinstance(price, (int, float)) or price <= 0:
            errors.append(
                f"Los eventos de tipo 'purchase' deben tener price > 0. "
                f"Valor recibido: {price}"
            )

    return len(errors) == 0, errors


def process_events(events: list[dict]) -> dict:
    """
    PARTE 1: Procesa una lista de eventos y retorna un resumen de validación.

    Returns:
        {
            "total_events": int,
            "valid_events": int,
            "invalid_events": int,
            "duplicated_events": int,
            "details": {
                "valid": [...],
                "invalid": [...],   # incluye razón del error
                "duplicated": [...]
            }
        }
    """
    seen_event_ids: set[str] = set()

    total_events = len(events)
    valid_list = []
    invalid_list = []
    duplicated_list = []

    for event in events:
        event_id = event.get("event_id")

        # Verificar duplicado por event_id
        if event_id and event_id in seen_event_ids:
            duplicated_list.append({
                "event_id": event_id,
                "event": event
            })
            continue  # no cuenta como válido ni inválido

        if event_id:
            seen_event_ids.add(event_id)

        is_valid, errors = validate_event(event)

        if is_valid:
            valid_list.append(event)
        else:
            invalid_list.append({
                "event": event,
                "errors": errors
            })

    return {
        "total_events": total_events,
        "valid_events": len(valid_list),
        "invalid_events": len(invalid_list),
        "duplicated_events": len(duplicated_list),
        "details": {
            "valid": valid_list,
            "invalid": invalid_list,
            "duplicated": duplicated_list,
        }
    }


# ─────────────────────────────────────────────
# PARTE 2 – MÉTRICAS
# ─────────────────────────────────────────────

def calculate_metrics(valid_events: list[dict]) -> dict:
    """
    PARTE 2: Calcula métricas de negocio a partir de eventos válidos.

    Métricas:
        - total_revenue      : suma de price en eventos purchase
        - purchases          : cantidad de eventos purchase
        - unique_users       : usuarios únicos en todos los eventos
        - conversion_rate    : usuarios que compraron / usuarios que vieron productos
        - top_products       : top 5 productos más vistos/comprados

    Returns:
        dict con las métricas calculadas
    """
    total_revenue = 0.0
    purchases = 0

    unique_users: set[str] = set()
    buyers: set[str] = set()
    viewers: set[str] = set()

    product_counts: dict[str, int] = defaultdict(int)

    for event in valid_events:
        user_id = event.get("user_id")
        event_type = event.get("event_type")
        product_id = event.get("product_id")
        price = event.get("price", 0)

        if user_id:
            unique_users.add(user_id)

        if event_type == "purchase":
            purchases += 1
            total_revenue += price or 0
            if user_id:
                buyers.add(user_id)

        if event_type == "product_view":
            if user_id:
                viewers.add(user_id)

        if product_id:
            product_counts[product_id] += 1

    # conversion_rate = usuarios que compraron / usuarios que vieron productos
    conversion_rate = (
        round(len(buyers) / len(viewers), 4)
        if viewers
        else 0.0
    )

    # Top 5 productos por frecuencia (vistas + compras)
    top_products = sorted(
        product_counts.items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]

    return {
        "total_revenue": round(total_revenue, 2),
        "purchases": purchases,
        "unique_users": len(unique_users),
        "conversion_rate": conversion_rate,
        "top_products": [
            {"product_id": pid, "count": cnt}
            for pid, cnt in top_products
        ],
    }


# ─────────────────────────────────────────────
# PARTE 3 – API SIN FRAMEWORK
# ─────────────────────────────────────────────

def get_metrics(
    events: list[dict],
    country: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> dict:
    """
    PARTE 3: API principal para obtener métricas filtradas.

    Parámetros:
        events    : lista cruda de eventos
        country   : filtrar por país (ej. "CR", "MX")
        from_date : fecha inicio ISO 8601 (ej. "2026-05-01T00:00:00Z")
        to_date   : fecha fin ISO 8601 (ej. "2026-05-31T23:59:59Z")

    Returns:
        {
            "filters_applied": {...},
            "processing_summary": {...},   # Parte 1
            "metrics": {...}               # Parte 2
        }
    """
    # 1. Procesar y validar todos los eventos (Parte 1)
    processing_result = process_events(events)
    valid_events: list[dict] = processing_result["details"]["valid"]

    # 2. Aplicar filtros sobre eventos válidos
    filters_applied = {
        "country": country,
        "from_date": from_date,
        "to_date": to_date,
    }

    filtered_events = _apply_filters(valid_events, country, from_date, to_date)

    # 3. Calcular métricas sobre eventos filtrados (Parte 2)
    metrics = calculate_metrics(filtered_events)

    return {
        "filters_applied": filters_applied,
        "processing_summary": {
            "total_events": processing_result["total_events"],
            "valid_events": processing_result["valid_events"],
            "invalid_events": processing_result["invalid_events"],
            "duplicated_events": processing_result["duplicated_events"],
            "events_after_filter": len(filtered_events),
        },
        "metrics": metrics,
    }


def _apply_filters(
    events: list[dict],
    country: Optional[str],
    from_date: Optional[str],
    to_date: Optional[str],
) -> list[dict]:
    """Filtra eventos válidos por país y/o rango de fechas."""
    result = events

    if country:
        result = [e for e in result if e.get("country") == country]

    if from_date:
        from_dt = datetime.fromisoformat(from_date.replace("Z", "+00:00"))
        result = [
            e for e in result
            if _parse_ts(e.get("timestamp")) >= from_dt
        ]

    if to_date:
        to_dt = datetime.fromisoformat(to_date.replace("Z", "+00:00"))
        result = [
            e for e in result
            if _parse_ts(e.get("timestamp")) <= to_dt
        ]

    return result


def _parse_ts(timestamp_str: Optional[str]) -> datetime:
    """Parsea un timestamp ISO 8601 a datetime con timezone."""
    if not timestamp_str:
        return datetime.min.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
