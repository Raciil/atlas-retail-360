"""Collect the dbt evidence and the generator manifests of the release in proofs/.

Usage, from the repo folder:  python tools/dossier.py
Runs dbt run, dbt test and dbt docs. Writes proofs/dbt/ and proofs/manifests/.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_pipeline import dbt_command  # noqa: E402

TARGET = ROOT / "atlas" / "target"


def copy_manifests(raw, out):
    """One manifest per delivery, same folders as data/raw. Returns the number of files."""
    found = [p for folder in ("micro/clean", "standard")
             for p in sorted((raw / folder).glob("*/manifest.json"))]
    for path in found:
        target = out / path.relative_to(raw)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return len(found)


def copy_checked(source, target, secrets):
    """Copy an artefact, unless it holds a connection secret."""
    text = source.read_text(encoding="utf-8")
    if any(secret in text for secret in secrets):
        raise SystemExit(f"{source.name} holds a connection secret: not copied")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def main():
    import yaml

    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    secrets = [profile["token"], profile["host"]]
    count = copy_manifests(ROOT / "data" / "raw", ROOT / "proofs" / "manifests")
    if not count:
        raise SystemExit("no manifest in data/raw: run python -m generator.run_all first")
    out = ROOT / "proofs" / "dbt"
    options = ["--project-dir", str(ROOT / "atlas"), "--profiles-dir", str(ROOT)]
    for step, copies in (
        (["run"], {"run_results.json": "run_results_run.json"}),
        (["test"], {"run_results.json": "run_results_test.json"}),
        (["docs", "generate", "--static"], {"manifest.json": "manifest.json",
                                            "static_index.html": "lineage.html"}),
    ):
        subprocess.run([dbt_command(), *step, *options], cwd=ROOT, check=True)
        for source, target in copies.items():
            copy_checked(TARGET / source, out / target, secrets)
    print(f"Release evidence written: {count} manifests, dbt results and lineage.")


if __name__ == "__main__":
    main()
