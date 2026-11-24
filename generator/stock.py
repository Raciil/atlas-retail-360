"""Stock: opening stock, movements, periodic counts (clean dataset).

Movements come from the sales data (SALE out, restocked ACCEPTED RETURN in),
plus receipts (added just before a sale would empty the shelf) and a few
adjustments. Clean data never goes negative.
"""
from __future__ import annotations

import random
from bisect import bisect_right
from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from generator.config import OPENING_STOCK_DATE, PERIOD_END, PERIOD_START
from generator.refdata import build_stores, store_is_open

UTC = timezone.utc


def _tzs() -> dict[str, ZoneInfo]:
    return {s["store_id"]: ZoneInfo(s["timezone"]) for s in build_stores()}


def end_of_day_stock(opening: list[dict], movements: list[dict], product_id: str,
                     store_id: str, day: date) -> int:
    """Opening + all movements up to the end of the LOCAL day (oracle helper)."""
    tz = _tzs()[store_id]
    qty = next(o["opening_qty"] for o in opening
               if o["product_id"] == product_id and o["store_id"] == store_id)
    for m in movements:
        if (m["product_id"] == product_id and m["store_id"] == store_id
                and m["movement_ts"].astimezone(tz).date() <= day):
            qty += m["qty_signed"]
    return qty


def build_stock(seed, orders, lines, returns, active_pairs):
    """Return (opening_stock, stock_movements, stock_counts)."""
    rng = random.Random(f"{seed}:stock")
    stores = {s["store_id"]: s for s in build_stores()}
    tzs = _tzs()
    order_store = {o["order_id"]: o["store_id"] for o in orders}
    line_product = {(ln["order_id"], ln["line_id"]): ln["product_id"] for ln in lines}

    # 1. Opening stock
    opening, opening_qty = [], {}
    for sid in sorted(active_pairs):
        for pid in active_pairs[sid]:
            opened = stores[sid]["opening_date"] <= OPENING_STOCK_DATE
            qty = rng.randint(5, 25) if opened else 0
            opening_qty[(sid, pid)] = qty
            opening.append({
                "product_id": pid, "store_id": sid, "opening_qty": qty,
                "opening_ts": datetime.combine(OPENING_STOCK_DATE, time(23, 59, 59), tzinfo=tzs[sid]),
            })

    # 2. Events coming from sales and returns
    events: dict[tuple[str, str], list[dict]] = {k: [] for k in opening_qty}
    for ln in lines:
        if ln["qty_invoiced"] > 0:
            sid = order_store[ln["order_id"]]
            ts = ln["invoice_ts"].replace(tzinfo=tzs[sid]).astimezone(UTC)
            events[(sid, ln["product_id"])].append(
                {"ts": ts, "type": "SALE", "qty": -ln["qty_invoiced"], "oid": ln["order_id"], "rid": None})
    for r in returns:
        if r["status"] == "ACCEPTED" and r["restocked"]:
            sid = order_store[r["order_id"]]
            pid = line_product[(r["order_id"], r["line_id"])]
            events[(sid, pid)].append(
                {"ts": r["return_ts"].astimezone(UTC), "type": "RETURN", "qty": r["qty_returned"],
                 "oid": None, "rid": r["return_id"]})

    # 3. A few adjustments (stock-take corrections)
    for key in sorted(events):
        if rng.random() < 0.10:
            st = stores[key[0]]
            first = max(st["opening_date"], PERIOD_START)
            last = min(st["closing_date"] or PERIOD_END, PERIOD_END)
            day = first + timedelta(days=rng.randint(0, (last - first).days))
            ts = datetime.combine(day, time(10, 0), tzinfo=tzs[key[0]]).astimezone(UTC)
            events[key].append({"ts": ts, "type": "ADJUSTMENT", "qty": rng.choice([-2, -1, 1, 2, 3]),
                                "oid": None, "rid": None})

    # 4. Walk each pair in time order, adding receipts so stock never goes negative
    rows, book = [], {}
    for key in sorted(events):
        sid, pid = key
        stock = opening_qty[key]
        evs = sorted(events[key], key=lambda e: (e["ts"], e["type"], e["oid"] or "", e["rid"] or ""))
        out = []
        for e in evs:
            qty = e["qty"]
            if e["type"] == "SALE" and stock + qty < 0:
                need = -qty - stock + rng.randint(3, 10)
                out.append({"ts": e["ts"] - timedelta(hours=2), "type": "RECEIPT", "qty": need,
                            "oid": None, "rid": None})
                stock += need
            if e["type"] == "ADJUSTMENT" and stock + qty < 0:
                qty = abs(qty)
            stock += qty
            out.append({**e, "qty": qty})
        out.sort(key=lambda e: (e["ts"], e["type"]))
        cum, running = [], opening_qty[key]
        for e in out:
            running += e["qty"]
            cum.append(running)
        book[key] = ([e["ts"] for e in out], cum)
        for e in out:
            rows.append((e, sid, pid))

    rows.sort(key=lambda t: (t[0]["ts"], t[1], t[2], t[0]["type"]))
    movements = []
    for n, (e, sid, pid) in enumerate(rows, start=1):
        movements.append({
            "movement_id": f"M{n:07d}", "source_version": 1,
            "product_id": pid, "store_id": sid,
            "movement_ts": e["ts"].astimezone(tzs[sid]),
            "movement_type": e["type"], "qty_signed": e["qty"],
            "related_order_id": e["oid"], "related_return_id": e["rid"],
            "updated_at": e["ts"],
        })

    # 5. Monthly counts on a sample of pairs (mostly equal to the book stock)
    counts = []
    for y, m in [(2024 + (8 + i) // 12, (8 + i) % 12 + 1) for i in range(24)]:
        day = date(y, m, monthrange(y, m)[1])
        for key in sorted(events):
            sid, pid = key
            pick, noisy = rng.random() < 0.04, rng.random() < 0.15
            delta = rng.choice([-2, -1, 1, 2])
            if not pick or not store_is_open(stores[sid], day):
                continue
            eod = datetime.combine(day, time(23, 59, 59), tzinfo=tzs[sid]).astimezone(UTC)
            ts_list, cum = book[key]
            i = bisect_right(ts_list, eod)
            qty = opening_qty[key] if i == 0 else cum[i - 1]
            if noisy:
                qty = max(0, qty + delta)
            count_ts = datetime.combine(day, time(22, 0), tzinfo=tzs[sid]).astimezone(UTC)
            counts.append({"product_id": pid, "store_id": sid, "count_date": day,
                           "observed_qty": qty, "count_ts": count_ts, "updated_at": count_ts})
    return opening, movements, counts