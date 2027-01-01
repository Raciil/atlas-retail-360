"""Load incidents into bronze_std, rebuild with dbt and save before/after proof.

Usage, from the repo folder:  python tools/load_incident.py I05 I06 I09
"""
import subprocess
import sys
from pathlib import Path

import yaml
from databricks import sql

ROOT = Path(__file__).resolve().parent.parent
VOLUME = "/Volumes/workspace/bronze_std/raw"
SUPPORTED = ("I05", "I06", "I08", "I09")
# Incidents whose batches must be loaded one after the other, with a rebuild between.
STEPS = {"I08": ["B0002", "B0003"]}
FORMATS = {
    ".csv": "format => 'csv', header => true, inferColumnTypes => false",
    ".jsonl": "format => 'json', primitivesAsString => true",
    ".parquet": "format => 'parquet'",
}
TOTALS = """select event_type, status, count(*) as nb_rows,
    round(sum(ca_eur), 2) as sales, round(sum(cost_eur), 2) as cost
    from workspace.gold_std.fct_std_ventes_retours group by all order by 1, 2"""
PROOFS = {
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


def load(cur, incident, batch):
    folder = ROOT / "data" / "raw" / "standard" / incident
    files = sorted(f for f in folder.glob("*/*") if f.suffix in FORMATS and batch in f.name)
    if not files:
        sys.exit(f"No files in {folder}. Run: python -m generator.run_all")
    tables = []
    for f in files:
        table = f.parent.name
        target = f"workspace.bronze_std.{table}"
        tag = f"{incident}/{f.name}"
        tables.append(table)
        cur.execute(f"select count(*) from {target} where file_name = '{tag}'")
        if cur.fetchone()[0]:
            print(f"{tag}: already loaded, skipped")
            continue
        source = f"read_files('{VOLUME}/{incident}/{table}/{f.name}', {FORMATS[f.suffix]})"
        have = {c.lower() for c in columns(cur, f"select * from {target} limit 0")}
        new = columns(cur, f"select * from {source} limit 0")
        missing = [c for c in new if c.lower() not in have]
        if missing:
            added = ", ".join(f"`{c}` STRING" for c in missing)
            cur.execute(f"alter table {target} add columns ({added})")
        cur.execute(
            f"insert into {target} by name "
            f"select *, '{tag}' as file_name from {source}"
        )
        print(f"{tag}: loaded")
    return sorted(set(tables))


def main():
    incidents = sys.argv[1:]
    if not incidents or any(i not in SUPPORTED for i in incidents):
        sys.exit(f"Give one or more of: {', '.join(SUPPORTED)}")
    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    (ROOT / "proofs").mkdir(exist_ok=True)
    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            for incident in incidents:
                report = proof(cur, incident, f"{incident} BEFORE")
                for batch in STEPS.get(incident, [""]):
                    tables = load(cur, incident, batch)
                    selectors = [f"source:bronze_std.{t}+" for t in tables]
                    subprocess.run(
                        ["dbt", "run", "--select", *selectors,
                         "--project-dir", str(ROOT / "atlas"), "--profiles-dir", str(ROOT)],
                        check=True,
                    )
                    report += proof(cur, incident, f"{incident} AFTER {batch}")
                out = ROOT / "proofs" / f"{incident}.txt"
                out.write_text("\n".join(report), encoding="utf-8")
                print("\n".join(report))
                print(f"Proof saved in {out}")


if __name__ == "__main__":
    main()