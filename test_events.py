"""
Tests de demostracion para el Event Processor.
Ejecutar: python test_events.py
"""

import sys
import json

# Forzar UTF-8 en Windows para caracteres especiales
sys.stdout.reconfigure(encoding="utf-8")

from events_processor import process_events, calculate_metrics, get_metrics


# ─────────────────────────────────────────────
# DATOS DE PRUEBA
# ─────────────────────────────────────────────

SAMPLE_EVENTS = [
    # Válidos
    {"event_id": "evt_001", "user_id": "u_123", "event_type": "product_view",  "product_id": "p_10", "timestamp": "2026-05-03T10:15:00Z", "price": 0,    "country": "CR"},
    {"event_id": "evt_002", "user_id": "u_123", "event_type": "add_to_cart",   "product_id": "p_10", "timestamp": "2026-05-03T10:20:00Z", "price": 0,    "country": "CR"},
    {"event_id": "evt_003", "user_id": "u_123", "event_type": "purchase",      "product_id": "p_10", "timestamp": "2026-05-03T10:25:00Z", "price": 49.99,"country": "CR"},
    {"event_id": "evt_004", "user_id": "u_456", "event_type": "product_view",  "product_id": "p_20", "timestamp": "2026-05-03T11:00:00Z", "price": 0,    "country": "MX"},
    {"event_id": "evt_005", "user_id": "u_456", "event_type": "product_view",  "product_id": "p_10", "timestamp": "2026-05-03T11:05:00Z", "price": 0,    "country": "MX"},
    {"event_id": "evt_006", "user_id": "u_789", "event_type": "purchase",      "product_id": "p_20", "timestamp": "2026-05-04T08:00:00Z", "price": 99.99,"country": "CR"},
    {"event_id": "evt_007", "user_id": "u_789", "event_type": "product_view",  "product_id": "p_30", "timestamp": "2026-05-04T08:05:00Z", "price": 0,    "country": "CR"},

    # ── INVÁLIDOS ──
    # Sin event_id
    {"event_id": "",        "user_id": "u_999", "event_type": "product_view",  "product_id": "p_10", "timestamp": "2026-05-03T09:00:00Z", "price": 0,    "country": "CR"},
    # Sin user_id
    {"event_id": "evt_008", "user_id": None,    "event_type": "purchase",      "product_id": "p_10", "timestamp": "2026-05-03T09:05:00Z", "price": 25.0, "country": "CR"},
    # event_type inválido
    {"event_id": "evt_009", "user_id": "u_321", "event_type": "click",         "product_id": "p_10", "timestamp": "2026-05-03T09:10:00Z", "price": 0,    "country": "CR"},
    # timestamp inválido
    {"event_id": "evt_010", "user_id": "u_321", "event_type": "product_view",  "product_id": "p_10", "timestamp": "NOT_A_DATE",           "price": 0,    "country": "CR"},
    # purchase con price = 0
    {"event_id": "evt_011", "user_id": "u_321", "event_type": "purchase",      "product_id": "p_10", "timestamp": "2026-05-03T09:15:00Z", "price": 0,    "country": "CR"},

    # ── DUPLICADO ──
    {"event_id": "evt_001", "user_id": "u_123", "event_type": "product_view",  "product_id": "p_10", "timestamp": "2026-05-03T10:15:00Z", "price": 0,    "country": "CR"},
]


def pretty(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


def separator(title: str):
    print(f"\n{'═'*60}")
    print(f"  {title}")
    print('═'*60)


# ─────────────────────────────────────────────
# TEST 1: Parte 1 – Procesamiento y Validación
# ─────────────────────────────────────────────
separator("PARTE 1 – PROCESAMIENTO Y VALIDACIÓN")

result = process_events(SAMPLE_EVENTS)

print(f"  total_events      : {result['total_events']}")
print(f"  valid_events      : {result['valid_events']}")
print(f"  invalid_events    : {result['invalid_events']}")
print(f"  duplicated_events : {result['duplicated_events']}")

print("\n── Eventos inválidos y sus errores ──")
for item in result["details"]["invalid"]:
    eid = item["event"].get("event_id", "(sin id)")
    print(f"[{eid}]  →  {item['errors']}")

print("\n── Eventos duplicados ──")
for item in result["details"]["duplicated"]:
    print(f"[{item['event_id']}]")


# ─────────────────────────────────────────────
# TEST 2: Parte 2 – Métricas
# ─────────────────────────────────────────────
separator("PARTE 2 – MÉTRICAS")

valid_events = result["details"]["valid"]
metrics = calculate_metrics(valid_events)
print(pretty(metrics))


# ─────────────────────────────────────────────
# TEST 3: Parte 3 – API con filtros
# ─────────────────────────────────────────────
separator("PARTE 3 – API: Sin filtros")
api_all = get_metrics(SAMPLE_EVENTS)
print(pretty(api_all))

separator("PARTE 3 – API: Filtro por país = CR")
api_cr = get_metrics(SAMPLE_EVENTS, country="CR")
print(pretty(api_cr))

separator("PARTE 3 – API: Filtro por país = MX")
api_mx = get_metrics(SAMPLE_EVENTS, country="MX")
print(pretty(api_mx))

separator("PARTE 3 – API: Filtro por rango de fechas (solo 2026-05-03)")
api_date = get_metrics(
    SAMPLE_EVENTS,
    from_date="2026-05-03T00:00:00Z",
    to_date="2026-05-03T23:59:59Z"
)
print(pretty(api_date))

separator("PARTE 3 – API: Filtro combinado (CR + 2026-05-04)")
api_combined = get_metrics(
    SAMPLE_EVENTS,
    country="CR",
    from_date="2026-05-04T00:00:00Z",
    to_date="2026-05-04T23:59:59Z"
)
print(pretty(api_combined))

print(f"\n{'═'*60}")
print("Todos los tests completados")
print('═'*60)
