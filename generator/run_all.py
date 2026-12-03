"""One command that rebuilds every dataset and checks it end to end.

Usage:
    python -m generator.run_all
    python -m generator.run_all --seed 43 --output-dir data/teacher

Steps: MICRO (T01-T16), clean dataset (+ independent invariants), perturbed dataset
(15 anomalies), incidents I01-I12. Every manifest is verified (checksums and files).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from generator import cli
from generator.anomalies import inject, write_perturbed
from generator.config import PROFILES, REFERENCE_SEED, Profile
from generator.manifest import build_manifest, verify_manifest, write_manifest
from generator.scenarios import BUILDERS, build_incident, write_incident
from oracles.invariants import check_dataset


def run_all(seed: int, spec: Profile, out_dir: Path) -> list[tuple[str, bool, str]]:
    """Return [(step, ok, detail)]. Nothing is raised: a failure is reported in the list."""
    out_dir = Path(out_dir)
    report: list[tuple[str, bool, str]] = []
    profile = spec.name.lower()

    micro_dir = out_dir / "micro" / "clean"
    written = cli.write_micro(micro_dir, seed)
    bad = [cid for cid in written if verify_manifest(micro_dir / cid)]
    report.append(("MICRO T01-T16", not bad, f"{len(written)} cases" + (f", bad: {bad}" if bad else "")))

    data = cli.build_all(seed, spec)
    clean_dir = out_dir / profile / "clean"
    results = cli.write_all(data, clean_dir)
    write_manifest(build_manifest(results, seed, spec.name, "clean"), clean_dir)
    problems = check_dataset(clean_dir)
    report.append(("clean dataset + invariants", not problems,
                   f"{len(results)} sources" if not problems else f"{len(problems)} violations"))

    perturbed, anomalies = inject(data, seed)
    pert_dir = out_dir / profile / "perturbed"
    results = write_perturbed(perturbed, pert_dir)
    manifest = build_manifest(results, seed, spec.name, "perturbed")
    manifest["anomalies"] = anomalies
    write_manifest(manifest, pert_dir)
    bad = verify_manifest(pert_dir)
    detected = len(check_dataset(pert_dir))
    report.append(("perturbed dataset", not bad and len(anomalies) == 15 and detected > 0,
                   f"{len(anomalies)} anomalies, {detected} invariant violations detected"))

    for incident_id in BUILDERS:
        inc_dir = out_dir / profile / incident_id
        write_incident(build_incident(incident_id, data, seed), inc_dir, seed, spec.name)
        bad = verify_manifest(inc_dir)
        report.append((f"incident {incident_id}", not bad, "ok" if not bad else str(bad)))
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Rebuild and check every Atlas Retail dataset")
    p.add_argument("--seed", type=int, default=REFERENCE_SEED)
    p.add_argument("--profile", default="STANDARD", choices=["STANDARD", "SCALE"])
    p.add_argument("--output-dir", default="data/raw")
    a = p.parse_args(argv)
    report = run_all(a.seed, PROFILES[a.profile], Path(a.output_dir))
    width = max(len(step) for step, _, _ in report)
    for step, ok, detail in report:
        print(f"{'OK  ' if ok else 'FAIL'}  {step:<{width}}  {detail}")
    failed = sum(1 for _, ok, _ in report if not ok)
    print(f"\n{len(report) - failed}/{len(report)} steps passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
