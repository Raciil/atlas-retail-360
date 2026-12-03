"""Button: build a dataset, save its sources and the manifest.

Usage:
    python -m generator.cli --profile STANDARD
    python -m generator.cli --profile STANDARD --scenario perturbed
    python -m generator.cli --profile STANDARD --scenario I03
    python -m generator.cli --profile MICRO
"""
from __future__ import annotations

import argparse
from pathlib import Path

from generator import customers, finance, micro, micro_extra, refdata, sales, stock
from generator.anomalies import inject, write_perturbed
from generator.config import PROFILES, REFERENCE_SEED, SCENARIOS, GeneratorConfig, Profile
from generator.contracts import column_names
from generator.manifest import build_manifest, load_manifest, write_manifest
from generator.scenarios import BUILDERS, build_incident, write_incident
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


def _extra_columns(name: str, rows: list[dict]) -> list[str]:
    """Columns present in the rows but not in the contract (for example the CDC `op`)."""
    known = set(column_names(name))
    extras: list[str] = []
    for r in rows:
        extras += [k for k in r if k not in known and k not in extras]
    return extras


def write_micro(out_dir: Path, seed: int = REFERENCE_SEED,
                scenario: str = "clean") -> dict[str, list[dict]]:
    """Write the MICRO cases T01..T16: one folder per case, each with its own manifest.

    T01-T10 come from the PDF (section 18), T11-T16 are the six group-designed oracle cases.
    Empty sources are not written. Returns {case_id: [file infos]}.
    """
    written: dict[str, list[dict]] = {}
    cases = {**micro.build_micro(), **micro_extra.build_micro_extra()}
    for cid, case in cases.items():
        case_dir = Path(out_dir) / cid
        results = [write_source(name, rows, case_dir, extra_columns=_extra_columns(name, rows))
                   for name, rows in case.items() if rows]
        write_manifest(build_manifest(results, seed, "MICRO", scenario), case_dir)
        written[cid] = results
    return written


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Atlas Retail data generator")
    p.add_argument("--seed", type=int, default=REFERENCE_SEED)
    p.add_argument("--profile", default="STANDARD", choices=sorted(PROFILES))
    p.add_argument("--output-dir", default="data/raw")
    p.add_argument("--scenario", default="clean", choices=SCENARIOS)
    a = p.parse_args(argv)

    cfg = GeneratorConfig(seed=a.seed, profile=a.profile, output_dir=Path(a.output_dir), scenario=a.scenario)
    is_incident = cfg.scenario in BUILDERS
    if cfg.scenario not in ("clean", "perturbed") and not is_incident:
        raise SystemExit(f"Unknown scenario {cfg.scenario}.")

    out_dir = cfg.output_dir / cfg.profile.lower() / cfg.scenario
    print(f"Generating {cfg.profile} / {cfg.scenario} / seed {cfg.seed} ...")

    if cfg.profile == "MICRO":
        if cfg.scenario != "clean":
            raise SystemExit("MICRO only has the clean scenario (incidents need STANDARD or SCALE).")
        written = write_micro(out_dir, cfg.seed, cfg.scenario)
        print(f"\nWritten to {out_dir}\n")
        for cid, results in written.items():
            print(f"{cid}  " + "  ".join(f"{r['source']}={r['rows']}" for r in results))
        print(f"\nOne manifest.json per case folder, for example: {out_dir / 'T01' / 'manifest.json'}")
        return

    data = build_all(cfg.seed, cfg.spec)

    if is_incident:
        incident = build_incident(cfg.scenario, data, cfg.seed)
        manifest_path = write_incident(incident, out_dir, cfg.seed, cfg.profile)
        manifest = load_manifest(out_dir)
        print(f"\n{incident.incident_id} - {incident.title}")
        print(f"Situation : {incident.situation}")
        print(f"Written to {out_dir}\n")
        for b in manifest["batches"]:
            print(f"{b['batch_id']:<18}{b['mode']:<6}{b['source']:<26}{b['rows']:>5} rows")
        for act in incident.actions:
            print(f"Action    : {act}")
        print(f"\nManifest : {manifest_path}")
        return

    anomalies: list[dict] = []
    if cfg.scenario == "perturbed":
        data, anomalies = inject(data, cfg.seed)
        results = write_perturbed(data, out_dir)
    else:
        results = write_all(data, out_dir)

    manifest = build_manifest(results, cfg.seed, cfg.profile, cfg.scenario)
    manifest["anomalies"] = anomalies
    manifest_path = write_manifest(manifest, out_dir)

    print(f"\nWritten to {out_dir}\n")
    for r in results:
        print(f"{r['source']:<26}{r['fmt']:<9}{r['rows']:>9} rows   {r['file_name']}")
    if anomalies:
        print(f"\nAnomalies injected: {len(anomalies)}")
        for e in anomalies:
            print(f"  {e['anomaly_id']}  {e['type']:<22}{e['source']:<18}{e['severity']}")
    print(f"\nManifest : {manifest_path}")


if __name__ == "__main__":
    main()
