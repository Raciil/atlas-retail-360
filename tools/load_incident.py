"""Load incidents into bronze_std, rebuild with dbt and save before/after proof.

Usage, from the repo folder:  python tools/load_incident.py I05 I06 I09
    python tools/load_incident.py I07 [--migrate]

The files are sent to the volume first. Order for a complete replay:
    I01 I02, close_month.py 2026-01, I03, close_month.py 2026-01 --cause "...",
    I04 I05 I06 I09 I08 I07, I07 --migrate, I11
I10 is publish.py --crash, and I12 is a renamed column (see docs/FICHES_INCIDENTS.md).
"""
import subprocess
import sys
from pathlib import Path

import yaml
from databricks import sql
from databricks.sdk import WorkspaceClient

ROOT = Path(__file__).resolve().parent.parent
VOLUME = "/Volumes/workspace/bronze_std/raw"
SUPPORTED = ("I01", "I02", "I03", "I04", "I11", "I05", "I06", "I07", "I08", "I09")
# Incidents whose batches must be loaded one after the other, with a rebuild between.
STEPS = {"I02": ["B0002", "B0003"], "I04": ["B0002", "B0003"], "I08": ["B0002", "B0003"], "I07": ["B0002", "B0003", "B0004"]}
# Data contract: columns a file must have, and those that must be numbers.
REQUIRED = {
    "orders": ["order_id", "source_version", "customer_id", "store_id", "channel",
               "order_ts", "status", "currency", "campaign_id", "order_discount",
               "updated_at"],
    "order_lines": ["order_id", "line_id", "source_version", "product_id",
                    "qty_ordered", "qty_invoiced", "unit_price_ht",
                    "line_discount_ht", "invoice_ts", "is_cancelled", "updated_at"],
}
NUMERIC = {
    "orders": ["order_discount"],
    "order_lines": ["qty_ordered", "qty_invoiced", "unit_price_ht", "line_discount_ht"],
}
REFUSED = "workspace.silver_std.refused_files"
FORMATS = {
    ".csv": "format => 'csv', header => true, inferColumnTypes => false",
    ".jsonl": "format => 'json', primitivesAsString => true",
    ".parquet": "format => 'parquet'",
}
TOTALS = """select event_type, status, count(*) as nb_rows,
    round(sum(ca_eur), 2) as sales, round(sum(cost_eur), 2) as cost
    from workspace.gold_std.fct_std_ventes_retours group by all order by 1, 2"""
PROOFS = {
    "I01": [
        """select source_version, count(*) as nb_bronze, count(distinct order_id, line_id) as nb_keys
           from workspace.bronze_std.order_lines where file_name like 'I01/%' group by 1""",
    ],
    "I02": [
        """select source_version, unit_price_ht, file_name from workspace.bronze_std.order_lines
           where order_id = 'O024193' and line_id = 'L2' order by cast(source_version as int)""",
        """select source_version, unit_price_ht from workspace.silver_std.silver_std_order_lines
           where order_id = 'O024193' and line_id = 'L2'""",
    ],
    "I03": [
        """select round(sum(ca_eur), 2) as sales_january_2026
           from workspace.gold_std.fct_std_ventes_retours
           where event_date between '2026-01-01' and '2026-01-31'""",
        """select publication_id, net_sales_eur, margin_eur from workspace.closure.register
           where period = '2026-01' order by certified_at""",
    ],
    "I04": [
        """select entity_key, reason, resolution_status from workspace.silver_std.std_rejets
           where entity_key like 'O92%' order by entity_key""",
    ],
    "I11": [
        """select count(distinct canonical_customer_id) as buyers, round(sum(ca_eur), 2) as sales
           from workspace.gold_std.fct_std_ventes_retours
           where event_type = 'VENTE' and status = 'VALORISE'""",
    ],
    "I07": [
        """select file_name, reason from workspace.silver_std.refused_files
           order by detected_at""",
        """select file_name, count(*) as nb_rows from workspace.bronze_std.orders
           where file_name like 'I07/%' group by file_name""",
        """select file_name, count(*) as nb_rows from workspace.bronze_std.order_lines
           where file_name like 'I07/%' group by file_name""",
    ],
    "I08": [
        """select event_key, ca_eur, status from workspace.gold_std.fct_std_ventes_retours
           where event_key = 'S|O022534|L2'""",
        """select source_version, op, unit_price_ht from workspace.bronze_std.order_lines
           where order_id = 'O022534' and line_id = 'L2'
           order by cast(source_version as int)""",
    ],
    "I05": [
        """select count(*) as nb_rows, round(sum(ca_eur), 2) as sales,
           round(sum(cost_eur), 2) as cost from workspace.gold_std.fct_std_ventes_retours
           where product_id = 'P0635' and status = 'VALORISE'""",
        """select effective_from, effective_to, unit_cost, has_overlap
           from workspace.silver_std.silver_std_product_versions
           where product_id = 'P0635' order by effective_from""",
    ],
    "I06": [
        """select return_id, qty_event, ca_eur, status, reason
           from workspace.gold_std.fct_std_ventes_retours
           where order_id = 'O015026' and event_type = 'RETOUR' order by return_id""",
    ],
    "I09": [
        """select order_id, currency, net_sale, net_sale_eur, status, reason
           from workspace.intermediate_std.int_std_sales_lines
           where order_id like 'O93%' order by order_id""",
    ],
}


def fetch(cur, query):
    cur.execute(query)
    names = [d[0] for d in cur.description]
    return [" | ".join(names)] + [" | ".join(str(v) for v in row) for row in cur.fetchall()]


def columns(cur, query):
    cur.execute(query)
    return [d[0] for d in cur.description]


def proof(cur, incident, title):
    lines = [f"=== {title} ==="]
    for query in [TOTALS] + PROOFS[incident]:
        try:
            lines += fetch(cur, query) + [""]
        except Exception as error:  # a proof query must not stop the load
            lines += [f"query failed: {error}", ""]
    return lines


def broken_contract(cur, table, source, new):
    """Return why a file breaks the contract, or None if it is compatible."""
    if table not in REQUIRED:
        return None
    lacking = [c for c in REQUIRED[table] if c not in new]
    if lacking:
        return "missing columns: " + ", ".join(lacking)
    for column in NUMERIC[table]:
        cur.execute(f"select count(*) from {source} where `{column}` is not null "
                    f"and try_cast(`{column}` as decimal(18,4)) is null")
        bad = cur.fetchone()[0]
        if bad:
            return f"{column} is not a number in {bad} rows"
    return None


def check_january_closed(cur):
    """I03 corrects January 2026: the month must be closed first, or V1 would be lost."""
    try:
        cur.execute("select count(*) from workspace.closure.register where period = '2026-01'")
        closed = cur.fetchone()[0]
    except Exception:  # the register does not exist yet
        closed = 0
    if not closed:
        sys.exit("Close January first: python tools/close_month.py 2026-01")


def load(cur, incident, batch, migrate, upload):
    folder = ROOT / "data" / "raw" / "standard" / incident
    files = sorted(f for f in folder.glob("*/*") if f.suffix in FORMATS and batch in f.name)
    if not files:
        sys.exit(f"No files in {folder}. Run: python -m generator.run_all")
    tables = []
    for f in files:
        table = f.parent.name
        target = f"workspace.bronze_std.{table}"
        tag = f"{incident}/{f.name}"
        cur.execute(f"select count(*) from {target} where file_name = '{tag}'")
        if cur.fetchone()[0]:
            print(f"{tag}: already loaded, skipped")
            tables.append(table)
            continue
        upload(f, f"{VOLUME}/{incident}/{table}/{f.name}")
        source = f"read_files('{VOLUME}/{incident}/{table}/{f.name}', {FORMATS[f.suffix]})"
        have = {c.lower() for c in columns(cur, f"select * from {target} limit 0")}
        new = columns(cur, f"select * from {source} limit 0")
        if migrate and "unit_price" in new and "unit_price_ht" not in new:
            source = (f"(select * except (unit_price), unit_price as unit_price_ht "
                      f"from {source})")
            new = ["unit_price_ht" if c == "unit_price" else c for c in new]
            print(f"{tag}: migration applied, unit_price -> unit_price_ht")
        reason = broken_contract(cur, table, source, new)
        if reason:
            cur.execute(f"insert into {REFUSED} values "
                        f"('{tag}', '{reason}', current_timestamp())")
            print(f"{tag}: REFUSED, {reason}")
            continue
        missing = [c for c in new if c.lower() not in have]
        if missing:
            added = ", ".join(f"`{c}` STRING" for c in missing)
            cur.execute(f"alter table {target} add columns ({added})")
        cur.execute(
            f"insert into {target} by name "
            f"select *, '{tag}' as file_name from {source}"
        )
        print(f"{tag}: loaded")
        tables.append(table)
    return sorted(set(tables))


def main():
    migrate = "--migrate" in sys.argv
    incidents = [a for a in sys.argv[1:] if a != "--migrate"]
    if not incidents or any(i not in SUPPORTED for i in incidents):
        sys.exit(f"Give one or more of: {', '.join(SUPPORTED)}")
    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    (ROOT / "proofs").mkdir(exist_ok=True)
    client = WorkspaceClient(host=f"https://{profile['host']}", token=profile["token"],
                             auth_type="pat")

    def upload(local, remote):
        client.files.create_directory(remote.rsplit("/", 1)[0])
        with open(local, "rb") as f:
            client.files.upload(remote, f, overwrite=True)

    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            cur.execute(f"create table if not exists {REFUSED} "
                        "(file_name string, reason string, detected_at timestamp)")
            for incident in incidents:
                if incident == "I03":
                    check_january_closed(cur)
                report = proof(cur, incident, f"{incident} BEFORE")
                for batch in STEPS.get(incident, [""]):
                    tables = load(cur, incident, batch, migrate, upload)
                    if not tables:
                        continue
                    selectors = [f"source:bronze_std.{t}+" for t in tables]
                    subprocess.run(
                        ["dbt", "run", "--select", *selectors,
                         "--project-dir", str(ROOT / "atlas"), "--profiles-dir", str(ROOT)],
                        check=True,
                    )
                    report += proof(cur, incident, f"{incident} AFTER {batch}")
                suffix = "_migrated" if migrate else ""
                out = ROOT / "proofs" / f"{incident}{suffix}.txt"
                out.write_text("\n".join(report), encoding="utf-8")
                print("\n".join(report))
                print(f"Proof saved in {out}")


if __name__ == "__main__":
    main()
