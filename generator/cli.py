"""Button: build the clean dataset, save all 14 sources and the manifest.

Usage:
    python -m generator.cli --profile STANDARD
"""
from __future__ import annotations

import argparse
from pathlib import Path

from generator import customers, finance, refdata, sales, stock
from generator.config import PROFILES, REFERENCE_SEED, SCENARIOS, GeneratorConfig, Profile
from generator.manifest import build_manifest, write_manifest
from generator.writers import write_source


def build_all(seed: int, spec: Profile) -> dict[str, list[dict]]:
    crm, events = customers.build_customers(seed, spec.n_customers)
    products, versions = refdata.build_catalog(seed, spec.n_products)
    pairs = sales.build_active_pairs(seed, products, spec.n_active_pairs)
    orders, lines, returns = sales.build_sales(seed, spec.n_orders, crm, products, pairs)
    opening, movements, counts = stock.build_stock(seed, orders, lines, returns, pairs)
    return {
        "stores": refdata.build_stores(),
        "calendar": refdata.build_calendar(),
        "product_versions": versions,
        "crm_customers": crm,
        "customer_segment_events": events,
        "orders": orders,
        "order_lines": lines,
        "returns": returns,
        "opening_stock": opening,
        "stock_movements": movements,
        "stock_counts": counts,
        "fx_rates": finance.build_fx_rates(seed),
        "budgets": finance.build_budgets(seed, spec.n_orders),
        "campaign_spend": finance.build_campaign_spend(seed),
    }


def write_all(data: dict[str, list[dict]], out_dir: Path, batch_id: str = "B0001_FULL") -> list[dict]:
    return [write_source(name, rows, out_dir, batch_id) for name, rows in data.items()]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Atlas Retail data generator")
    p.add_argument("--seed", type=int, default=REFERENCE_SEED)
    p.add_argument("--profile", default="STANDARD", choices=sorted(PROFILES))
    p.add_argument("--output-dir", default="data/raw")
    p.add_argument("--scenario", default="clean", choices=SCENARIOS)
    a = p.parse_args(argv)

    cfg = GeneratorConfig(seed=a.seed, profile=a.profile, output_dir=Path(a.output_dir), scenario=a.scenario)
    if cfg.profile == "MICRO":
        raise SystemExit("MICRO is built from fixtures (micro.py), not written yet.")
    if cfg.scenario != "clean":
        raise SystemExit(f"Scenario {cfg.scenario} is not written yet (only 'clean').")

    out_dir = cfg.output_dir / cfg.profile.lower() / cfg.scenario
    print(f"Generating {cfg.profile} / {cfg.scenario} / seed {cfg.seed} ...")
    results = write_all(build_all(cfg.seed, cfg.spec), out_dir)
    manifest_path = write_manifest(build_manifest(results, cfg.seed, cfg.profile, cfg.scenario), out_dir)
    print(f"\nWritten to {out_dir}\n")
    for r in results:
        print(f"{r['source']:<26}{r['fmt']:<9}{r['rows']:>9} rows   {r['file_name']}")
    print(f"\nManifest : {manifest_path}")


if __name__ == "__main__":
    main()