from generator import customers as cu
from generator import refdata as rd
from generator import sales as sa
from generator import stock as st
from generator.contracts import check_record


def _world(n_orders=400):
    crm, _ = cu.build_customers(42, 200)
    products, _ = rd.build_catalog(42, 60)
    pairs = sa.build_active_pairs(42, products, 120)
    orders, lines, returns = sa.build_sales(42, n_orders, crm, products, pairs)
    return pairs, orders, lines, returns, st.build_stock(42, orders, lines, returns, pairs)


def test_stock_is_deterministic():
    pairs, orders, lines, returns, a = _world()
    assert a == st.build_stock(42, orders, lines, returns, pairs)
    assert a != st.build_stock(43, orders, lines, returns, pairs)


def test_rows_match_contracts():
    *_, (opening, movements, counts) = _world()
    for row in opening:
        assert check_record("opening_stock", row) == []
    for row in movements:
        assert check_record("stock_movements", row) == []
    for row in counts:
        assert check_record("stock_counts", row) == []
    assert len({m["movement_id"] for m in movements}) == len(movements)


def test_opening_covers_every_active_pair():
    pairs, *_, (opening, movements, _) = _world()
    assert len(opening) == sum(len(v) for v in pairs.values())
    keys = {(o["store_id"], o["product_id"]) for o in opening}
    assert {(m["store_id"], m["product_id"]) for m in movements} <= keys


def test_movements_match_sales_and_returns():
    _, _, lines, returns, (_, movements, _) = _world(800)
    sold = sum(m["qty_signed"] for m in movements if m["movement_type"] == "SALE")
    assert sold == -sum(ln["qty_invoiced"] for ln in lines)
    back = sum(m["qty_signed"] for m in movements if m["movement_type"] == "RETURN")
    assert back == sum(r["qty_returned"] for r in returns
                       if r["status"] == "ACCEPTED" and r["restocked"])
    assert any(m["movement_type"] == "RECEIPT" for m in movements)


def test_stock_never_negative_and_stores_open():
    *_, (opening, movements, _) = _world(800)
    stores = {s["store_id"]: s for s in rd.build_stores()}
    qty = {(o["store_id"], o["product_id"]): o["opening_qty"] for o in opening}
    for m in movements:  # already sorted by time
        key = (m["store_id"], m["product_id"])
        qty[key] += m["qty_signed"]
        assert qty[key] >= 0
        day = m["movement_ts"].astimezone(m["movement_ts"].tzinfo).date()
        assert rd.store_is_open(stores[m["store_id"]], day)


def test_case_t05_stock_example():
    from datetime import date, datetime, timezone
    opening = [{"product_id": "P1", "store_id": "S01", "opening_qty": 10}]

    def mv(h, qty):
        return {"product_id": "P1", "store_id": "S01", "qty_signed": qty,
                "movement_ts": datetime(2025, 1, 10, h, 0, tzinfo=timezone.utc)}

    moves = [mv(8, 5), mv(10, -4), mv(12, 1)]
    assert st.end_of_day_stock(opening, moves, "P1", "S01", date(2025, 1, 10)) == 12
    assert st.end_of_day_stock(opening, moves, "P1", "S01", date(2025, 1, 9)) == 10


def test_counts_mostly_match_book_stock():
    *_, (opening, movements, counts) = _world(800)
    assert counts
    same = sum(
        c["observed_qty"] == st.end_of_day_stock(opening, movements, c["product_id"],
                                                 c["store_id"], c["count_date"])
        for c in counts
    )
    assert same / len(counts) > 0.7
    assert all(c["observed_qty"] >= 0 for c in counts)