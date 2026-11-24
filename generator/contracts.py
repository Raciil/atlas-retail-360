"""Source contracts (PDF sections 05-06).

Single source of truth for the columns, types, keys and load modes of every
raw source. The generator writes against these contracts, tests verify them,
and the Bronze ingestion will read them.

Raw representation notes:
- Amounts are exposed as `decimal` (written as text in CSV/JSONL so that
  malformed amounts can be injected; casting belongs to dbt preparation).
- Source identifiers are strings.
"""
from __future__ import annotations

from dataclasses import dataclass

import pyarrow as pa

from generator.config import CHANNELS, SEGMENTS  # noqa: F401  (single source of truth)

SCHEMA_VERSION = "1.0"

DTYPES = {"string", "int", "decimal", "timestamp", "date", "bool"}

# Allowed business values (used by the generator and by later dbt tests).
# CHANNELS and SEGMENTS come from config.py.
ORDER_STATUSES = ("PENDING", "CONFIRMED", "SHIPPED", "CANCELLED")
RETURN_STATUSES = ("PENDING", "ACCEPTED", "REJECTED")
MOVEMENT_TYPES = ("RECEIPT", "SALE", "RETURN", "ADJUSTMENT", "TRANSFER_IN", "TRANSFER_OUT")
CDC_OPS = ("I", "U", "D")


@dataclass(frozen=True)
class Column:
    name: str
    dtype: str
    nullable: bool = False
    note: str = ""


@dataclass(frozen=True)
class SourceContract:
    name: str
    fmt: str                      # jsonl | csv | parquet
    grain: str
    key: tuple[str, ...]
    columns: tuple[Column, ...]
    load_modes: tuple[str, ...]   # subset of ("FULL", "CDC")
    timestamp_policy: str = ""
    note: str = ""


def _c(name: str, dtype: str, nullable: bool = False, note: str = "") -> Column:
    assert dtype in DTYPES, dtype
    return Column(name, dtype, nullable, note)


# --------------------------------------------------------------------------
# Metadata (section 06)
# --------------------------------------------------------------------------
CDC_METADATA: tuple[Column, ...] = (
    _c("source_system", "string"),
    _c("entity_key", "string", note="business key of the record, concatenated with '|'"),
    _c("op", "string", note="I / U / D"),
    _c("source_version", "int", note="strictly increasing integer per entity_key"),
    _c("event_ts", "timestamp"),
    _c("ingested_at", "timestamp"),
    _c("batch_id", "string"),
    _c("schema_version", "string"),
)

# For FULL files these live in the manifest, not in the records.
FULL_METADATA_FIELDS = ("batch_id", "extracted_at", "schema_version", "checksum")

# Columns added by the Bronze ingestion (never by the generator).
BRONZE_ADDED_COLUMNS = ("file_name", "row_number", "record_hash", "payload")


# --------------------------------------------------------------------------
# Business sources (section 05)
# --------------------------------------------------------------------------
_CONTRACT_LIST: list[SourceContract] = [
    SourceContract(
        name="orders", fmt="jsonl",
        grain="One version of one order",
        key=("order_id", "source_version"),
        load_modes=("FULL", "CDC"),
        timestamp_policy="order_ts: ISO 8601 WITH offset. updated_at: UTC 'Z'.",
        columns=(
            _c("order_id", "string"),
            _c("source_version", "int"),
            _c("customer_id", "string", True, "NULL = anonymous customer"),
            _c("store_id", "string"),
            _c("channel", "string", note="STORE | WEB"),
            _c("order_ts", "timestamp"),
            _c("status", "string"),
            _c("currency", "string"),
            _c("campaign_id", "string", True),
            _c("order_discount", "decimal", note="total extra discount, order currency"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="order_lines", fmt="csv",
        grain="One version of one order line",
        key=("order_id", "line_id", "source_version"),
        load_modes=("FULL", "CDC"),
        timestamp_policy=("invoice_ts: LOCAL store time, NO offset; interpreted with the "
                          "store timezone (via orders.store_id). updated_at: UTC 'Z'."),
        note="CSV UTF-8. is_cancelled written as true/false. One invoice max per line.",
        columns=(
            _c("order_id", "string"),
            _c("line_id", "string"),
            _c("source_version", "int"),
            _c("product_id", "string"),
            _c("qty_ordered", "int"),
            _c("qty_invoiced", "int"),
            _c("unit_price_ht", "decimal"),
            _c("line_discount_ht", "decimal", note="TOTAL discount on the invoiced line"),
            _c("invoice_ts", "timestamp", True, "NULL = not invoiced = no revenue"),
            _c("is_cancelled", "bool"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="returns", fmt="jsonl",
        grain="One version of one return event",
        key=("return_id", "source_version"),
        load_modes=("FULL", "CDC"),
        timestamp_policy="return_ts: ISO 8601 WITH offset. updated_at: UTC 'Z'.",
        columns=(
            _c("return_id", "string"),
            _c("source_version", "int"),
            _c("order_id", "string"),
            _c("line_id", "string"),
            _c("return_ts", "timestamp"),
            _c("qty_returned", "int"),
            _c("refund_ht", "decimal", note="positive, order currency"),
            _c("restocked", "bool"),
            _c("status", "string", note="PENDING | ACCEPTED | REJECTED"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="crm_customers", fmt="csv",
        grain="Current state of one customer (complete extract)",
        key=("customer_id",),
        load_modes=("FULL",),
        timestamp_policy="signup_date: date. updated_at: UTC 'Z'.",
        note="A customer missing from a certified FULL extract may be interpreted as removed.",
        columns=(
            _c("customer_id", "string"),
            _c("country", "string"),
            _c("segment", "string"),
            _c("signup_date", "date"),
            _c("email_synthetic", "string", note="fake e-mail; never exposed in executive marts"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="customer_segment_events", fmt="jsonl",
        grain="One business event of segment change",
        key=("event_id",),
        load_modes=("FULL", "CDC"),
        timestamp_policy="effective_from: date. recorded_at: UTC 'Z'.",
        columns=(
            _c("event_id", "string"),
            _c("customer_id", "string"),
            _c("segment", "string"),
            _c("effective_from", "date", note="business validity start"),
            _c("source_version", "int"),
            _c("recorded_at", "timestamp", note="when the source recorded the change"),
        ),
    ),
    SourceContract(
        name="product_versions", fmt="parquet",
        grain="One business version of a product",
        key=("product_id", "effective_from"),
        load_modes=("FULL", "CDC"),
        timestamp_policy="effective_from/effective_to: dates, intervals [from, to[. updated_at: UTC.",
        columns=(
            _c("product_id", "string"),
            _c("effective_from", "date"),
            _c("family_id", "string"),
            _c("label", "string"),
            _c("unit_cost", "decimal"),
            _c("cost_currency", "string"),
            _c("effective_to", "date", True, "NULL = open period"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="stores", fmt="csv",
        grain="One store",
        key=("store_id",),
        load_modes=("FULL",),
        columns=(
            _c("store_id", "string"),
            _c("country", "string"),
            _c("timezone", "string", note="IANA timezone"),
            _c("opening_date", "date"),
            _c("closing_date", "date", True),
            _c("label", "string"),
        ),
    ),
    # ---------------------------------------------------------------- section 06
    SourceContract(
        name="opening_stock", fmt="csv",
        grain="Product x store at 2024-08-31",
        key=("product_id", "store_id"),
        load_modes=("FULL",),
        timestamp_policy="opening_ts: ISO 8601 WITH offset.",
        columns=(
            _c("product_id", "string"),
            _c("store_id", "string"),
            _c("opening_qty", "int"),
            _c("opening_ts", "timestamp"),
        ),
    ),
    SourceContract(
        name="stock_movements", fmt="csv",
        grain="One version of one stock movement",
        key=("movement_id", "source_version"),
        load_modes=("FULL", "CDC"),
        timestamp_policy="movement_ts: ISO 8601 WITH offset. updated_at: UTC 'Z'.",
        columns=(
            _c("movement_id", "string"),
            _c("source_version", "int"),
            _c("product_id", "string"),
            _c("store_id", "string"),
            _c("movement_ts", "timestamp"),
            _c("movement_type", "string"),
            _c("qty_signed", "int"),
            _c("related_order_id", "string", True),
            _c("related_return_id", "string", True),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="stock_counts", fmt="parquet",
        grain="Observed count, product x store x date",
        key=("product_id", "store_id", "count_date"),
        load_modes=("FULL",),
        timestamp_policy="count_ts: UTC timestamp. Independent observation, never replaces movements.",
        columns=(
            _c("product_id", "string"),
            _c("store_id", "string"),
            _c("count_date", "date"),
            _c("observed_qty", "int"),
            _c("count_ts", "timestamp"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="fx_rates", fmt="csv",
        grain="Currency x validity date",
        key=("currency", "rate_date"),
        load_modes=("FULL",),
        note="No EUR row (EUR = 1). Two different rates for the same key = CRITICAL anomaly.",
        columns=(
            _c("currency", "string"),
            _c("rate_date", "date"),
            _c("eur_per_unit", "decimal"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="budgets", fmt="csv",
        grain="Month x country x channel x family x version",
        key=("budget_month", "country", "channel", "family_id", "version"),
        load_modes=("FULL",),
        columns=(
            _c("budget_month", "string", note="YYYY-MM"),
            _c("country", "string"),
            _c("channel", "string"),
            _c("family_id", "string"),
            _c("version", "string"),
            _c("budget_ca_eur", "decimal"),
            _c("budget_margin_eur", "decimal"),
            _c("approved_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="campaign_spend", fmt="jsonl",
        grain="Campaign x date x country",
        key=("campaign_id", "spend_date", "country"),
        load_modes=("FULL",),
        timestamp_policy="spend_date: date. updated_at: UTC 'Z'.",
        columns=(
            _c("campaign_id", "string"),
            _c("spend_date", "date"),
            _c("country", "string"),
            _c("channel", "string"),
            _c("spend", "decimal"),
            _c("currency", "string"),
            _c("updated_at", "timestamp"),
        ),
    ),
    SourceContract(
        name="calendar", fmt="csv",
        grain="One date",
        key=("calendar_date",),
        load_modes=("FULL",),
        note="dbt seed. comparable_day = same weekday one year earlier (date - 364 days).",
        columns=(
            _c("calendar_date", "date"),
            _c("month", "int"),
            _c("quarter", "int"),
            _c("year", "int"),
            _c("comparable_day", "date", True, "NULL for the first 364 days"),
            _c("year_month", "string"),
            _c("day_of_week", "int", note="ISO: Monday = 1"),
            _c("is_weekend", "bool"),
        ),
    ),
]

CONTRACTS: dict[str, SourceContract] = {c.name: c for c in _CONTRACT_LIST}

# Contracts introduced by an incident (section 12 / I11): a contract change to trace.
INCIDENT_CONTRACTS: dict[str, SourceContract] = {
    "customer_merge_map": SourceContract(
        name="customer_merge_map", fmt="csv",
        grain="One versioned mapping source customer -> canonical customer",
        key=("source_customer_id", "map_version"),
        load_modes=("FULL",),
        timestamp_policy="valid_from: date. recorded_at: UTC 'Z'.",
        note="Introduced by incident I11. No cycles, no contradictory simultaneous mappings.",
        columns=(
            _c("source_customer_id", "string"),
            _c("canonical_customer_id", "string"),
            _c("valid_from", "date"),
            _c("map_version", "int"),
            _c("recorded_at", "timestamp"),
        ),
    ),
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def get_contract(name: str) -> SourceContract:
    if name in CONTRACTS:
        return CONTRACTS[name]
    if name in INCIDENT_CONTRACTS:
        return INCIDENT_CONTRACTS[name]
    raise KeyError(f"Unknown source contract: {name}")


def column_names(name: str) -> list[str]:
    return [c.name for c in get_contract(name).columns]


def required_columns(name: str) -> list[str]:
    return [c.name for c in get_contract(name).columns if not c.nullable]


def cdc_envelope_columns(name: str) -> list[str]:
    """CDC metadata columns not already present in the business contract."""
    existing = set(column_names(name))
    return [c.name for c in CDC_METADATA if c.name not in existing]


def check_record(name: str, record: dict) -> list[str]:
    """Generator self-check: missing columns or None in a non-nullable column.

    This is NOT the data-quality logic (that belongs to dbt); extra columns are allowed
    (additive schema evolution, incident I07).
    """
    problems: list[str] = []
    for col in get_contract(name).columns:
        if col.name not in record:
            problems.append(f"missing:{col.name}")
        elif record[col.name] is None and not col.nullable:
            problems.append(f"null:{col.name}")
    return problems


_PA_TYPES = {
    "string": pa.string(),
    "int": pa.int64(),
    "decimal": pa.decimal128(18, 4),
    "timestamp": pa.timestamp("us", tz="UTC"),
    "date": pa.date32(),
    "bool": pa.bool_(),
}


def pyarrow_schema(name: str) -> pa.Schema:
    """Typed schema, used for the parquet sources."""
    return pa.schema(
        [pa.field(c.name, _PA_TYPES[c.dtype], nullable=c.nullable) for c in get_contract(name).columns]
    )