from decimal import Decimal

from generator import customers as cu
from generator import refdata as rd
from generator import sales as sa
from generator.contracts import check_record
import pytest


def _world(n_orders=300):
    crm, _ = cu.build_customers(42, 200)
    products, _ = rd.build_catalog(42, 60)
    pairs = sa.build_active_pairs(42, products, 120)
    return crm, products, pairs, sa.build_sales(42, n_orders, crm, products, pairs)


def _group(lines):
    out = {}
    for ln in lines:
        out.setdefault(ln["order_id"], []).append(ln)
    return out


def test_sales_are_deterministic():
    crm, products, pairs, a = _world()
    assert a == sa.build_sales(42, 300, crm, products, pairs)
    assert a != sa.build_sales(43, 300, crm, products, pairs)


def test_counts_and_unique_ids():
    _, _, _, (orders, lines, returns) = _world()
    assert len(orders) == 300
    assert len({o["order_id"] for o in orders}) == 300
    assert len({(ln["order_id"], ln["line_id"]) for ln in lines}) == len(lines)
    assert len({r["return_id"] for r in returns}) == len(returns)
    assert len(lines) >= len(orders)


def test_rows_match_contracts():
    _, _, _, (orders, lines, returns) = _world()
    for o in orders:
        assert check_record("orders", o) == []
    for ln in lines:
        assert check_record("order_lines", ln) == []
    for r in returns:
        assert check_record("returns", r) == []


def test_orders_respect_stores_and_customers():
    crm, _, _, (orders, _, _) = _world(500)
    stores = {s["store_id"]: s for s in rd.build_stores()}
    signup = {c["customer_id"]: c["signup_date"] for c in crm}
    country = {c["customer_id"]: c["country"] for c in crm}
    for o in orders:
        store = stores[o["store_id"]]
        assert rd.store_is_open(store, o["order_ts"].date())
        assert (o["channel"] == "WEB") == (o["store_id"] == "S05")
        if o["customer_id"]:
            assert signup[o["customer_id"]] <= o["order_ts"].date()
            assert country[o["customer_id"]] == store["country"]
        assert o["order_ts"].utcoffset() is not None


def test_line_invariants():
    _, _, pairs, (orders, lines, _) = _world(500)
    store_of = {o["order_id"]: o["store_id"] for o in orders}
    for ln in lines:
        assert ln["product_id"] in pairs[store_of[ln["order_id"]]]
        assert 0 <= ln["qty_invoiced"] <= ln["qty_ordered"]
        assert ln["unit_price_ht"] > 0
        if ln["qty_invoiced"] == 0:
            assert ln["invoice_ts"] is None and ln["line_discount_ht"] == 0
        else:
            assert ln["invoice_ts"] is not None and not ln["is_cancelled"]
            assert sa.line_base(ln) > 0
            assert ln["invoice_ts"].tzinfo is None  # local time, no offset


def test_allocation_case_t01():
    result = sa.allocate_order_discount(
        Decimal("23"), [("L1", Decimal("180")), ("L2", Decimal("50"))]
    )
    assert result == {"L1": Decimal("18.00"), "L2": Decimal("5.00")}


def test_allocation_rounding_leftover_goes_to_smallest_line_id():
    bases = [("L3", Decimal("100")), ("L1", Decimal("100")), ("L2", Decimal("100"))]
    result = sa.allocate_order_discount(Decimal("10"), bases)
    assert result == {"L1": Decimal("3.34"), "L2": Decimal("3.33"), "L3": Decimal("3.33")}
    assert sum(result.values()) == Decimal("10")


def test_order_discounts_are_fully_allocated():
    _, _, _, (orders, lines, _) = _world(500)
    by_order = _group(lines)
    for o in orders:
        alloc = sa.order_allocations(o, by_order[o["order_id"]])
        assert sum(alloc.values()) == o["order_discount"]
        assert o["order_discount"] >= 0


def test_returns_never_exceed_sold_or_paid():
    _, _, _, (orders, lines, returns) = _world(1500)
    assert returns, "expected some returns"
    by_order = _group(lines)
    order_by_id = {o["order_id"]: o for o in orders}
    line_by_key = {(ln["order_id"], ln["line_id"]): ln for ln in lines}
    assert len({(r["order_id"], r["line_id"]) for r in returns}) == len(returns)
    for r in returns:
        ln = line_by_key[(r["order_id"], r["line_id"])]
        order = order_by_id[r["order_id"]]
        net = sa.line_base(ln) - sa.order_allocations(order, by_order[r["order_id"]])[ln["line_id"]]
        assert 0 < r["qty_returned"] <= ln["qty_invoiced"]
        assert 0 < r["refund_ht"] <= net
        assert r["return_ts"].date() > ln["invoice_ts"].date()


def test_active_pairs():
    products, _ = rd.build_catalog(42, 1000)
    pairs = sa.build_active_pairs(42, products, 1500)
    assert len(pairs) == 12
    assert sum(len(v) for v in pairs.values()) == 1500
    assert pairs == sa.build_active_pairs(42, products, 1500)

def test_active_pairs_too_small_raises():
    products, _ = rd.build_catalog(42, 20)
    with pytest.raises(ValueError):
        sa.build_active_pairs(42, products, 10)


def test_small_profile_still_produces_lines():
    crm, _ = cu.build_customers(42, 10)
    products, _ = rd.build_catalog(42, 20)
    pairs = sa.build_active_pairs(42, products, 24)  # 2 produits par magasin
    orders, lines, _ = sa.build_sales(42, 20, crm, products, pairs)
    assert len(orders) == 20
    assert len(lines) >= len(orders)