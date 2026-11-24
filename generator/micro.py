"""MICRO dataset: the hand-checkable cases T01-T10 of PDF section 18.

Each case is a tiny isolated world {source_name: [rows]} in the same row format as
the other generator modules. Defaults (section 18): EUR, no discount, no
cancellation, eligible invoice, valid cost, no other event.
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

UTC = timezone.utc
D = Decimal
TZ = {"S01": ZoneInfo("Europe/Paris"), "S06": ZoneInfo("Europe/Zurich")}
CASE_IDS = tuple(f"T{n:02d}" for n in range(1, 11))
SALE_DAY = date(2026, 1, 10)
SOURCES = ("orders", "order_lines", "returns", "product_versions",
           "fx_rates", "opening_stock", "stock_movements", "budgets")


def _empty() -> dict[str, list[dict]]:
    return {name: [] for name in SOURCES}


def _pv(pid, cost, currency="EUR", start=date(2024, 1, 1), end=None, family="F1"):
    return {
        "product_id": pid, "effective_from": start, "family_id": family,
        "label": f"MICRO {pid}", "unit_cost": D(cost), "cost_currency": currency,
        "effective_to": end, "updated_at": datetime.combine(start, time.min, tzinfo=UTC),
    }


def _fx(currency, day, rate):
    return {"currency": currency, "rate_date": day, "eur_per_unit": D(rate),
            "updated_at": datetime.combine(day, time.min, tzinfo=UTC)}


def _order(order_id, store="S01", currency="EUR", discount="0", day=SALE_DAY):
    ts = datetime.combine(day, time(10, 0), tzinfo=TZ[store])
    return {
        "order_id": order_id, "source_version": 1, "customer_id": None,
        "store_id": store, "channel": "STORE", "order_ts": ts, "status": "SHIPPED",
        "currency": currency, "campaign_id": None, "order_discount": D(discount),
        "updated_at": ts.astimezone(UTC),
    }


def _line(order_id, line_id, pid, qty, price, line_discount="0", store="S01",
          day=SALE_DAY, version=1, cancelled=False):
    invoice_ts = datetime.combine(day, time(10, 1))  # local store time, no offset
    return {
        "order_id": order_id, "line_id": line_id, "source_version": version,
        "product_id": pid, "qty_ordered": qty, "qty_invoiced": qty,
        "unit_price_ht": D(price), "line_discount_ht": D(line_discount),
        "invoice_ts": invoice_ts, "is_cancelled": cancelled,
        "updated_at": invoice_ts.replace(tzinfo=TZ[store]).astimezone(UTC),
    }


def _return(return_id, order_id, line_id, qty, refund, restocked,
            day=date(2026, 1, 20), store="S01"):
    ts = datetime.combine(day, time(15, 0), tzinfo=TZ[store])
    return {
        "return_id": return_id, "source_version": 1, "order_id": order_id,
        "line_id": line_id, "return_ts": ts, "qty_returned": qty,
        "refund_ht": D(refund), "restocked": restocked, "status": "ACCEPTED",
        "updated_at": ts.astimezone(UTC),
    }


def _movement(n, mtype, qty, hour):
    ts = datetime(2026, 1, 10, hour, 0, tzinfo=TZ["S01"])
    return {
        "movement_id": f"M{n}", "source_version": 1, "product_id": "P5",
        "store_id": "S01", "movement_ts": ts, "movement_type": mtype,
        "qty_signed": qty, "related_order_id": None, "related_return_id": None,
        "updated_at": ts.astimezone(UTC),
    }


def _t01():  # global discount: bases 180 and 50, discount 23
    c = _empty()
    c["orders"] = [_order("O1", discount="23")]
    c["order_lines"] = [_line("O1", "L1", "P1", 2, "100", "20"),
                        _line("O1", "L2", "P2", 1, "50")]
    c["product_versions"] = [_pv("P1", "60"), _pv("P2", "20")]
    return c


def _t02():  # T01 + restocked return of 1 unit of L1, refund 81
    c = _t01()
    c["returns"] = [_return("R1", "O1", "L1", 1, "81", True)]
    return c


def _t03():  # T01 + same return, NOT restocked
    c = _t01()
    c["returns"] = [_return("R1", "O1", "L1", 1, "81", False)]
    return c


def _t04():  # CHF sale 100, cost 60 CHF, rate 1.05
    c = _empty()
    c["orders"] = [_order("O4", store="S06", currency="CHF")]
    c["order_lines"] = [_line("O4", "L1", "P4", 1, "100", store="S06")]
    c["product_versions"] = [_pv("P4", "60", "CHF")]
    c["fx_rates"] = [_fx("CHF", SALE_DAY, "1.05")]
    return c


def _t05():  # stock: opening 10, +5, -4, +1 (restocked return)
    c = _empty()
    c["opening_stock"] = [{"product_id": "P5", "store_id": "S01", "opening_qty": 10,
                           "opening_ts": datetime(2024, 8, 31, 23, 59, 59, tzinfo=TZ["S01"])}]
    c["stock_movements"] = [_movement(1, "RECEIPT", 5, 8),
                            _movement(2, "SALE", -4, 10),
                            _movement(3, "RETURN", 1, 12)]
    return c


def _t06():  # cancelled line that carries an invoiced quantity
    c = _empty()
    c["orders"] = [_order("O6")]
    c["order_lines"] = [_line("O6", "L1", "P6", 2, "100", cancelled=True)]
    c["product_versions"] = [_pv("P6", "40")]
    return c


def _t07():  # CDC: version 1, then 3, then 2 arrives last
    c = _empty()
    c["orders"] = [_order("O7")]
    c["order_lines"] = [_line("O7", "L1", "P7", 1, "100", version=1),
                        _line("O7", "L1", "P7", 1, "120", version=3),
                        _line("O7", "L1", "P7", 1, "110", version=2)]
    c["product_versions"] = [_pv("P7", "40")]
    return c


def _t08():  # two sales (60 and 40), one budget of 200 at the same grain
    c = _empty()
    c["orders"] = [_order("O81"), _order("O82")]
    c["order_lines"] = [_line("O81", "L1", "P8", 1, "60"), _line("O82", "L1", "P8", 1, "40")]
    c["product_versions"] = [_pv("P8", "20")]
    c["budgets"] = [{
        "budget_month": "2026-01", "country": "FR", "channel": "STORE",
        "family_id": "F1", "version": "V1", "budget_ca_eur": D("200"),
        "budget_margin_eur": D("80"), "approved_at": datetime(2025, 12, 15, 10, 0, tzinfo=UTC),
    }]
    return c


def _t09():  # cost 40 before 15/01, 50 from 15/01; sale on 15/01
    day = date(2026, 1, 15)
    c = _empty()
    c["orders"] = [_order("O9", day=day)]
    c["order_lines"] = [_line("O9", "L1", "P9", 2, "80", day=day)]
    c["product_versions"] = [_pv("P9", "40", end=day), _pv("P9", "50", start=day)]
    return c


def _t10():  # CHF invoice on 10/01, only rate is from 01/01 (more than 7 days back)
    c = _empty()
    c["orders"] = [_order("O10", store="S06", currency="CHF")]
    c["order_lines"] = [_line("O10", "L1", "P10", 1, "100", store="S06")]
    c["product_versions"] = [_pv("P10", "60", "CHF")]
    c["fx_rates"] = [_fx("CHF", date(2026, 1, 1), "1.05")]
    return c


def build_micro() -> dict[str, dict[str, list[dict]]]:
    """{case_id: {source_name: [rows]}} for T01..T10."""
    builders = {"T01": _t01, "T02": _t02, "T03": _t03, "T04": _t04, "T05": _t05,
                "T06": _t06, "T07": _t07, "T08": _t08, "T09": _t09, "T10": _t10}
    return {cid: builders[cid]() for cid in CASE_IDS}