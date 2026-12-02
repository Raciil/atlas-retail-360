"""CDC envelope (PDF section 06) and a reference state machine.

A CDC event is a COMPLETE image of the record after the change (never a partial patch),
plus the mandatory metadata: source_system, entity_key, op (I/U/D), source_version,
event_ts, ingested_at, batch_id and schema_version.
The authority order is source_version; event_ts and ingested_at only describe time.
"""
from __future__ import annotations

from datetime import datetime

from generator.contracts import CDC_OPS, CONTRACTS, SCHEMA_VERSION, get_contract

CDC_SOURCES = tuple(name for name, c in CONTRACTS.items() if "CDC" in c.load_modes)

SOURCE_SYSTEM = {
    "orders": "erp_sales",
    "order_lines": "erp_sales",
    "returns": "erp_sales",
    "customer_segment_events": "crm",
    "product_versions": "erp_catalog",
    "stock_movements": "wms",
}
assert set(SOURCE_SYSTEM) == set(CDC_SOURCES), "SOURCE_SYSTEM must cover every CDC source"


def entity_key(source: str, row: dict) -> str:
    """Business key of the record (contract key without source_version), joined with '|'."""
    fields = [f for f in get_contract(source).key if f != "source_version"]
    return "|".join("" if row.get(f) is None else str(row[f]) for f in fields)


def make_event(source: str, row: dict, *, op: str, version: int, batch_id: str,
               ingested_at: datetime, event_ts: datetime | None = None,
               schema_version: str = SCHEMA_VERSION) -> dict:
    """Return the full-image CDC event: the row plus the CDC metadata."""
    if source not in SOURCE_SYSTEM:
        raise ValueError(f"{source} is not a CDC source")
    if op not in CDC_OPS:
        raise ValueError(f"unknown op: {op}")
    ev = dict(row)
    ev["source_version"] = version
    ev.update(
        source_system=SOURCE_SYSTEM[source],
        entity_key=entity_key(source, ev),
        op=op,
        event_ts=event_ts or row.get("updated_at") or row.get("recorded_at") or ingested_at,
        ingested_at=ingested_at,
        batch_id=batch_id,
        schema_version=schema_version,
    )
    return ev


def current_state(events: list[dict]) -> dict[str, dict]:
    """Reference state machine: highest source_version wins per entity_key; D = removed.

    Replaying events, or receiving an old version late, never changes the result.
    """
    best: dict[str, dict] = {}
    for e in events:
        k = e["entity_key"]
        if k not in best or e["source_version"] > best[k]["source_version"]:
            best[k] = e
    return {k: e for k, e in best.items() if e["op"] != "D"}
