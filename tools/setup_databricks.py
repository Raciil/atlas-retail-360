"""Prepare a NEW Databricks account: schemas, volumes, files and Bronze tables.

Usage, from the repo folder, once profiles.yml is filled in:
    python -m generator.run_all
    python tools/setup_databricks.py

It refuses to run when Bronze already exists, because it would erase the loaded incidents.
Use --reset only to start again from zero on your own account.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CATALOG = "workspace"
SCHEMAS = ("bronze_micro", "bronze_std")
CDC = ("source_system STRING, entity_key STRING, op STRING, event_ts STRING, "
       "ingested_at STRING, batch_id STRING, schema_version STRING")
AFTER_BRONZE = [
    f"ALTER TABLE {CATALOG}.bronze_std.orders ADD COLUMNS ({CDC})",
    f"ALTER TABLE {CATALOG}.bronze_std.order_lines ADD COLUMNS ({CDC})",
    f"CREATE TABLE IF NOT EXISTS {CATALOG}.bronze_std.customer_merge_map "
    "(source_customer_id STRING, canonical_customer_id STRING, valid_from STRING, "
    "map_version STRING, recorded_at STRING, file_name STRING)",
]


def statements(path):
    """SQL statements of a file, without the comment lines."""
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if not line.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def uploads():
    """(local file, path in the volume) for the clean STANDARD files and the MICRO cases."""
    pairs = []
    for folder, schema in (("micro_flat", "bronze_micro"), ("standard_flat", "bronze_std")):
        base = RAW / folder
        for path in sorted(p for p in base.rglob("*") if p.is_file()):
            target = f"/Volumes/{CATALOG}/{schema}/raw/{path.relative_to(base).as_posix()}"
            pairs.append((path, target))
    return pairs


def prepare(execute, upload, reset=False):
    """execute(sql) returns the rows, upload(local, remote) sends one file."""
    for schema in SCHEMAS:
        execute(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{schema}")
        execute(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{schema}.raw")
    found = [s for s in SCHEMAS if execute(f"SHOW TABLES IN {CATALOG}.{s} LIKE 'orders'")]
    if found and not reset:
        sys.exit(f"Bronze already exists in {', '.join(found)}. Nothing was changed. "
                 "--reset would erase it and rebuild it.")
    files = uploads()
    for number, (local, remote) in enumerate(files, start=1):
        print(f"[{number}/{len(files)}] {remote}", flush=True)
        upload(local, remote)
    todo = (statements(ROOT / "ingestion" / "bronze_micro.sql")
            + statements(ROOT / "ingestion" / "bronze_standard.sql") + AFTER_BRONZE)
    for number, query in enumerate(todo, start=1):
        print(f"SQL {number}/{len(todo)}", flush=True)
        execute(query)
    print("Bronze is ready. Next: dbt seed, then dbt run.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="erase and rebuild Bronze")
    args = parser.parse_args()

    import yaml
    from databricks import sql
    from databricks.sdk import WorkspaceClient

    if not (ROOT / "profiles.yml").exists():
        sys.exit("profiles.yml is missing: copy profiles.yml.example and fill it in.")
    if not (RAW / "standard" / "clean").exists():
        sys.exit("No data yet. Run first: python -m generator.run_all")
    for script in ("flatten_for_upload.py", "flatten_standard.py"):
        subprocess.run([sys.executable, str(ROOT / "tools" / script)], cwd=ROOT, check=True)

    profile = yaml.safe_load((ROOT / "profiles.yml").read_text(encoding="utf-8"))
    profile = profile["atlas"]["outputs"]["dev"]
    client = WorkspaceClient(host=f"https://{profile['host']}", token=profile["token"],
                             auth_type="pat")

    def upload(local, remote):
        client.files.create_directory(remote.rsplit("/", 1)[0])
        with open(local, "rb") as f:
            client.files.upload(remote, f, overwrite=True)

    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            def execute(query):
                cur.execute(query)
                return cur.fetchall() if cur.description else []

            prepare(execute, upload, args.reset)


if __name__ == "__main__":
    main()
