"""Close a month: freeze its sales and returns as V1, then V2 after a correction.

Usage, from the repo folder:
    python tools/close_month.py 2026-01                      first closing, V1
    python tools/close_month.py 2026-01 --cause "I03: ..."   restated closing, V2

A published closing is never changed: a correction always adds a new version.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINES = "workspace.closure.lines"
REGISTER = "workspace.closure.register"
FACT = "workspace.gold_std.fct_std_ventes_retours"
TOTALS = ("count(*), round(sum(ca_eur), 2), round(sum(cost_eur), 2), "
          "round(sum(ca_eur) - sum(cost_eur), 2)")


def ensure(cur):
    """Create the closing tables if they do not exist. Never changes existing rows."""
    cur.execute("create schema if not exists workspace.closure")
    cur.execute(f"create table if not exists {LINES} as "
                f"select cast(null as string) as publication_id, * from {FACT} limit 0")
    cur.execute(f"create table if not exists {REGISTER} (period string, publication_id string, "
                "certified_at timestamp, batches string, git_commit string, nb_rows bigint, "
                "net_sales_eur decimal(18,2), net_cost_eur decimal(18,2), "
                "margin_eur decimal(18,2))")
    cur.execute(f"select * from {REGISTER} limit 0")
    if "cause" not in [d[0] for d in cur.description]:
        cur.execute(f"alter table {REGISTER} add column cause string")


def close(cur, period, cause, commit):
    """Add the next version of the month and return its name."""
    ensure(cur)
    month = f"event_date >= date '{period}-01' and event_date < add_months(date '{period}-01', 1)"
    cur.execute(f"select publication_id, net_sales_eur, net_cost_eur from {REGISTER} "
                f"where period = '{period}' order by certified_at")
    done = cur.fetchall()
    cur.execute(f"select {TOTALS} from {FACT} where {month}")
    rows, sales, cost, margin = cur.fetchone()
    if not rows:
        sys.exit(f"No sales in {period}: nothing to close.")
    if done and not cause:
        sys.exit(f"{period} is already closed ({done[-1][0]}). "
                 "Give --cause to publish a restated version.")
    if done and (float(done[-1][1]), float(done[-1][2])) == (float(sales), float(cost)):
        sys.exit(f"Same totals as {done[-1][0]}: no new version needed.")
    version = f"V{len(done) + 1}"
    text = (cause or "Premiere cloture").replace("'", " ")
    # Lines first, register last: a version without a register row is not published.
    cur.execute(f"delete from {LINES} where publication_id = '{version}' and {month}")
    cur.execute(f"insert into {LINES} by name "
                f"select '{version}' as publication_id, * from {FACT} where {month}")
    cur.execute("select distinct file_name from workspace.bronze_std.order_lines")
    batches = ", ".join(sorted(r[0] for r in cur.fetchall() if r[0]))
    cur.execute(f"insert into {REGISTER} (period, publication_id, certified_at, batches, "
                "git_commit, nb_rows, net_sales_eur, net_cost_eur, margin_eur, cause) "
                f"values ('{period}', '{version}', current_timestamp(), '{batches}', "
                f"'{commit}', {rows}, {sales}, {cost}, {margin}, '{text}')")
    print(f"{period} {version}: CA net {sales} EUR, marge {margin} EUR, {rows} lignes")
    if done:
        print(f"Ecart de CA avec {done[-1][0]}: {float(sales) - float(done[-1][1]):+.2f} EUR")
    return version


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("period", help="month to close, for example 2026-01")
    parser.add_argument("--cause", help="reason of the restated version")
    args = parser.parse_args()
    if not re.fullmatch(r"\d{4}-\d{2}", args.period):
        sys.exit("The month must look like 2026-01.")

    import yaml
    from databricks import sql

    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    commit = subprocess.check_output(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            close(cur, args.period, args.cause, commit)


if __name__ == "__main__":
    main()
