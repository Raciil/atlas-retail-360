"""Run the whole chain in one command, and stop at the first failure.

    dbt seed -> dbt run -> dbt snapshot -> dbt test -> publish

Usage, from the repo folder:
    python tools/run_pipeline.py                 publish only if every sale is valued
    python tools/run_pipeline.py --partial       accept sales not valued, flagged as partial
    python tools/run_pipeline.py --no-publish    build and test only
    python tools/run_pipeline.py --full-refresh  rebuild the incremental models from Bronze

Each run adds one line to logs/pipeline.jsonl (not in Git).
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "pipeline.jsonl"


def dbt_command():
    """The dbt installed next to this Python, otherwise the one on the PATH."""
    found = shutil.which("dbt", path=str(Path(sys.executable).parent)) or shutil.which("dbt")
    if not found:
        sys.exit("dbt not found. Activate .venv and run: pip install -r requirements.txt")
    return found


def build_steps(dbt, args):
    common = ["--project-dir", str(ROOT / "atlas"), "--profiles-dir", str(ROOT)]
    run = [dbt, "run", *common] + (["--full-refresh"] if args.full_refresh else [])
    steps = [("seed", [dbt, "seed", *common]), ("run", run), ("snapshot", [dbt, "snapshot", *common]),
             ("test", [dbt, "test", *common])]
    if not args.no_publish:
        publish = [sys.executable, str(ROOT / "tools" / "publish.py")]
        steps.append(("publish", publish + (["--partial"] if args.partial else [])))
    return steps


def slowest_models(path, count=5):
    """Slowest models of the last dbt run, read from dbt's own result file."""
    if not path.exists():
        return []
    results = json.loads(path.read_text(encoding="utf-8"))["results"]
    timed = sorted(((r["execution_time"], r["unique_id"].split(".")[-1]) for r in results),
                   reverse=True)
    return [{"model": name, "seconds": round(seconds, 1)} for seconds, name in timed[:count]]


def run_steps(steps, execute=None):
    """Run the steps in order. Nothing runs after a failure, so nothing bad is published."""
    execute = execute or (lambda command: subprocess.run(command, cwd=ROOT).returncode)
    report = {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "status": "OK", "steps": []}
    for name, command in steps:
        print(f"\n=== {name} ===", flush=True)
        start = time.monotonic()
        code = execute(command)
        report["steps"].append({"step": name, "seconds": round(time.monotonic() - start, 1),
                                "ok": code == 0})
        if name == "run" and code == 0:
            report["slowest"] = slowest_models(ROOT / "atlas" / "target" / "run_results.json")
        if code != 0:
            report["status"] = f"FAILED at {name}"
            break
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build, test and publish Atlas Retail")
    for flag in ("--partial", "--no-publish", "--full-refresh"):
        parser.add_argument(flag, action="store_true")
    args = parser.parse_args(argv)
    if not (ROOT / "profiles.yml").exists():
        sys.exit("profiles.yml is missing: copy profiles.yml.example and fill it in.")
    report = run_steps(build_steps(dbt_command(), args))
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(report) + "\n")
    print("\n" + json.dumps(report, indent=2))
    return 0 if report["status"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
