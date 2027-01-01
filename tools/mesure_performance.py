"""Compare full rebuild and incremental run of the 3 incremental models.

Usage, from the repo folder:  python tools/mesure_performance.py [--repeat 3]
Writes proofs/performance.csv. Load a small batch first for a realistic incremental run.
"""
import argparse
import csv
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_pipeline import dbt_command  # noqa: E402

MODELS = ["silver_std_order_lines", "silver_std_returns", "silver_std_stock_movements"]


def measure(dbt, full):
    command = [dbt, "run", "--select", *MODELS, "--project-dir", str(ROOT / "atlas"),
               "--profiles-dir", str(ROOT)] + (["--full-refresh"] if full else [])
    subprocess.run(command, cwd=ROOT, check=True)
    path = ROOT / "atlas" / "target" / "run_results.json"
    return {r["unique_id"].split(".")[-1]: r["execution_time"]
            for r in json.loads(path.read_text(encoding="utf-8"))["results"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", type=int, default=3)
    repeat = parser.parse_args().repeat
    dbt = dbt_command()
    rows = []
    for mode, full in (("full_refresh", True), ("incremental", False)):
        runs = [measure(dbt, full) for _ in range(repeat)]
        for model in MODELS:
            rows.append({"model": model, "mode": mode, "runs": repeat,
                         "median_seconds": round(statistics.median(r[model] for r in runs), 2)})
    out = ROOT / "proofs" / "performance.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
