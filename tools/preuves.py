"""Run and archive the evidence asked by the assignment. Needs Databricks.

Usage, from the repo folder:
    python tools/preuves.py snapshot      three observed CRM states, two changes
    python tools/preuves.py trace         raw lines with row number, hash and payload
    python tools/preuves.py convergence   incremental, replay and full rebuild give the same data
        --before 2027-01-02T16:20:27Z     read the incremental state at that time (Delta history)
    python tools/preuves.py conservation  what happened to every raw row, per file

Every command can be run again: nothing is loaded twice.
"""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_pipeline import dbt_command, slowest_models  # noqa: E402

RAW = ROOT / "data" / "raw" / "standard"
BRONZE = "workspace.bronze_std"
CRM = "workspace.bronze_micro.crm_customers"
STATES = (("GOLD", "2026-09-01"), ("PLATINUM", "2026-09-10"), ("VIP", "2026-09-20"))
# Execution metadata, left out of content comparisons.
TECHNICAL = {"file_name", "ingested_at", "batch_id"}
CRITICAL = (
    "workspace.silver_std.silver_std_order_lines",
    "workspace.silver_std.silver_std_returns",
    "workspace.silver_std.silver_std_stock_movements",
    "workspace.gold_std.fct_std_ventes_retours",
    "workspace.gold_std.fct_std_stock_journalier",
    "workspace.gold_std.mart_rentabilite",
)
SUMS = {"fct_std_ventes_retours": "ca_eur", "mart_rentabilite": "ca_net",
        "fct_std_stock_journalier": "stock_fin_jour", "silver_std_stock_movements": "qty_signed",
        "silver_std_returns": "refund_ht", "silver_std_order_lines": "qty_invoiced"}


def dbt(*args):
    command = [dbt_command(), *args, "--project-dir", str(ROOT / "atlas"),
               "--profiles-dir", str(ROOT)]
    subprocess.run(command, cwd=ROOT, check=True)


def save(name, rows, header):
    out = ROOT / "proofs" / name
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(out.read_text(encoding="utf-8"))


def snapshot(cur, _upload):
    for number, (segment, day) in enumerate(STATES, start=1):
        tag = f"SNAP/{number}"
        cur.execute(f"select count(*) from {CRM} where file_name = '{tag}'")
        if cur.fetchone()[0]:
            print(f"state {number} ({segment}): already captured")
            continue
        cur.execute(f"insert into {CRM} (case_id, customer_id, country, segment, signup_date, "
                    "email_synthetic, updated_at, file_name) values ('SNAP', 'CSNAP', 'FR', "
                    f"'{segment}', '2025-01-01', 'csnap@example.test', '{day}T08:00:00Z', '{tag}')")
        dbt("run", "--select", "silver_crm_customers")
        dbt("snapshot")
    cur.execute("select customer_id, segment, cast(dbt_valid_from as string), "
                "cast(dbt_valid_to as string) from workspace.default.snap_crm_customers "
                "where case_id = 'SNAP' order by dbt_valid_from")
    save("snapshot_crm.csv", cur.fetchall(), ["customer_id", "segment", "valid_from", "valid_to"])


def raw_records(folder=RAW):
    """Every raw line of the clean dataset and of the incidents, as it is in the file."""
    import pyarrow.parquet as pq

    lots = [folder / "clean"] + sorted(folder.glob("I[0-9][0-9]"))
    for lot in lots:
        for path in sorted(lot.glob("*/*")):
            name = path.name if lot.name == "clean" else f"{lot.name}/{path.name}"
            if path.suffix == ".parquet":
                lines = [json.dumps(r, default=str, ensure_ascii=False)
                         for r in pq.read_table(path).to_pylist()]
            else:
                lines = path.read_text(encoding="utf-8").splitlines()
                if path.suffix == ".csv":
                    lines = lines[1:]
            for number, line in enumerate(lines, start=1):
                yield {"source_name": path.parent.name, "file_name": name, "row_number": number,
                       "record_hash": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                       "payload": line}


def trace(cur, upload):
    import pyarrow as pa
    import pyarrow.parquet as pq

    local = ROOT / "data" / "raw" / "raw_records.parquet"
    pq.write_table(pa.Table.from_pylist(list(raw_records())), local)
    remote = "/Volumes/workspace/bronze_std/raw/_trace/raw_records.parquet"
    upload(local, remote)
    cur.execute(f"create or replace table {BRONZE}.raw_records as select source_name, file_name, "
                "row_number, record_hash, payload, current_timestamp() as extracted_at "
                f"from read_files('{remote}', format => 'parquet')")
    cur.execute(f"select source_name, file_name, count(*), count(distinct record_hash) "
                f"from {BRONZE}.raw_records group by 1, 2 order by 1, 2")
    save("trace_bronze.csv", cur.fetchall(),
         ["source_name", "file_name", "rows", "distinct_hashes"])


def fingerprints(cur, before=None):
    """{table: (rows, control sum, content hash)}, without execution metadata.

    before: read the tables as they were at that time, with Delta time travel.
    """
    at = f" timestamp as of '{before}'" if before else ""
    result = {}
    for table in CRITICAL:
        cur.execute(f"select * from {table} limit 0")
        columns = ", ".join(sorted(d[0] for d in cur.description if d[0] not in TECHNICAL))
        short = table.split(".")[-1]
        query = (f"select count(*), cast(sum({SUMS[short]}) as string), "
                 f"cast(sum(cast(xxhash64(to_json(struct({columns}))) as decimal(38, 0))) "
                 f"as string) from {table}")
        try:
            cur.execute(query + at)
        except Exception as error:
            # Table unchanged since that time: its current state is the state we want.
            if "DELTA_TIMESTAMP_GREATER_THAN_COMMIT" not in str(error):
                raise
            cur.execute(query)
        result[short] = tuple(cur.fetchone())
    return result


def convergence(cur, _upload, before=None):
    dbt("seed")
    states = [("incremental_par_lots", fingerprints(cur, before))]

    # Replay every correction a second time, highest version first: duplicates and disorder.
    cur.execute(f"select count(*) from {BRONZE}.order_lines where file_name like 'REPLAY/%'")
    if not cur.fetchone()[0]:
        cur.execute("select distinct cast(source_version as int) as v "
                    f"from {BRONZE}.order_lines where file_name like 'I%' order by v desc")
        for (version,) in cur.fetchall():
            cur.execute(f"insert into {BRONZE}.order_lines by name "
                        "select * except (file_name), concat('REPLAY/', file_name) as file_name "
                        f"from {BRONZE}.order_lines where file_name like 'I%' "
                        f"and cast(source_version as int) = {version}")
            dbt("run", "--select", "silver_std_order_lines")
    dbt("run", "--select", "tag:standard")
    states.append(("replay_desordonne_avec_doublons", fingerprints(cur)))

    dbt("run", "--full-refresh", "--select", "tag:standard")
    slow = slowest_models(ROOT / "atlas" / "target" / "run_results.json")
    states.append(("reconstruction_complete", fingerprints(cur)))

    save("modeles_couteux.csv", [(s["model"], s["seconds"]) for s in slow], ["model", "seconds"])
    rows = [(table, name, *values[table]) for table in states[0][1] for name, values in states]
    save("convergence.csv", rows, ["table", "execution", "rows", "control_sum", "content_hash"])
    different = [t for t in states[0][1] if len({values[t] for _, values in states}) > 1]
    print("DIFFERENT: " + ", ".join(different) if different else "The three runs converge.")
    return 1 if different else 0


def conservation(cur, _upload):
    dbt("compile", "--select", "conservation_des_lots")
    path = (ROOT / "atlas" / "target" / "compiled" / "atlas" / "analyses"
            / "conservation_des_lots.sql")
    cur.execute(path.read_text(encoding="utf-8"))
    header = [d[0] for d in cur.description]
    rows = [tuple(r) for r in cur.fetchall()]
    save("conservation_lots.csv", rows, header)
    bad = [r for r in rows if r[2] != sum(r[3:])]
    print(f"NOT BALANCED: {bad}" if bad else "Every raw row has exactly one outcome.")
    return 1 if bad else 0


COMMANDS = {f.__name__: f for f in (snapshot, trace, convergence, conservation)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", choices=sorted(COMMANDS))
    parser.add_argument("--before", help="for convergence, for example 2027-01-02T16:20:27Z")
    args = parser.parse_args()
    if args.before and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", args.before):
        sys.exit("--before must look like 2027-01-02T16:20:27Z")

    import yaml
    from databricks import sql
    from databricks.sdk import WorkspaceClient

    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    client = WorkspaceClient(host=f"https://{profile['host']}", token=profile["token"],
                             auth_type="pat")

    def upload(local, remote):
        client.files.create_directory(remote.rsplit("/", 1)[0])
        with open(local, "rb") as f:
            client.files.upload(remote, f, overwrite=True)

    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            if args.evidence == "convergence":
                return convergence(cur, upload, args.before)
            return COMMANDS[args.evidence](cur, upload)


if __name__ == "__main__":
    sys.exit(main())
