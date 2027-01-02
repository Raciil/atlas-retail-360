"""Checks to run before every push. GitHub runs the same ones. No Databricks needed.

Usage, from the repo folder:  python tools/ci_local.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET = re.compile(r"dapi[0-9a-f]{32}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
FORBIDDEN = {"profiles.yml", ".env"}


def tool(name):
    found = shutil.which(name, path=str(Path(sys.executable).parent)) or shutil.which(name)
    if not found:
        sys.exit(f"{name} not found. Run: pip install -r requirements.txt")
    return found


def secrets_in_git():
    """Files tracked by Git that hold a token or should never be tracked."""
    listed = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8")
    bad = []
    for name in filter(None, listed.split("\0")):
        path = ROOT / name
        if path.name in FORBIDDEN:
            bad.append(name)
        elif path.is_file() and SECRET.search(path.read_text(encoding="utf-8", errors="ignore")):
            bad.append(name)
    return bad


def main():
    results = {}
    bad = secrets_in_git()
    results["secrets"] = not bad
    if bad:
        print("Secret or forbidden file in Git: " + ", ".join(bad))

    with tempfile.TemporaryDirectory() as folder:
        # dbt parse needs a profile, but never connects: the example is enough.
        shutil.copy(ROOT / "profiles.yml.example", Path(folder) / "profiles.yml")
        boards = [str(p.relative_to(ROOT)) for p in sorted((ROOT / "charts").glob("*.yml"))]
        env = {**os.environ, "DBT_PROFILES_DIR": folder, "DO_NOT_TRACK": "1"}
        commands = {
            "pytest": [sys.executable, "-m", "pytest", "-q"],
            "sqlfluff": [tool("sqlfluff"), "lint", "atlas/models", "atlas/tests"],
            "dbt parse": [tool("dbt"), "parse", "--project-dir", "atlas",
                          "--profiles-dir", folder, "--target-path", folder],
            "dct validate": [tool("dct"), "validate", *boards],
        }
        for name, command in commands.items():
            print(f"\n=== {name} ===", flush=True)
            results[name] = subprocess.run(command, cwd=ROOT, env=env).returncode == 0

    print("\n" + "\n".join(f"{'OK  ' if ok else 'FAIL'}  {name}" for name, ok in results.items()))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
