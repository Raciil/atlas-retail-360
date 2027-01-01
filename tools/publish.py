"""Publish the STANDARD Gold tables only if the critical checks pass.

Usage, from the repo folder:
    python tools/publish.py            blocked if any sale is not valued
    python tools/publish.py --partial  publish anyway, flagged as partial
    python tools/publish.py --partial --crash   simulate a failure halfway (I10)

Dashboards must read workspace.certified.v_<table>. Those views show the last
certified publication only, and switch when one row is added to the register.
"""
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from databricks import sql

sys.path.insert(0, str(Path(__file__).resolve().parent))
import close_month  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLES = [
    "fct_std_ventes_retours", "fct_std_budget_vs_reel", "fct_std_marketing",
    "fct_std_stock_journalier", "dim_magasin", "dim_date", "dim_produit",
    "dim_client", "dim_canal", "dim_campagne", "mart_rentabilite",
    "mart_panier_moyen", "mart_croissance", "mart_couverture_stock",
    "mart_clients_recurrents", "mart_taux_retour", "mart_qualite", "std_rejets",
]
REGISTER = "workspace.certified.register"


def origin(table):
    """Table to copy: rejects live in Silver, everything else in Gold."""
    return f"workspace.{'silver_std' if table == 'std_rejets' else 'gold_std'}.{table}"


def confidence_views(cur):
    """Views for the trust and closing page: publication, closing totals and detail."""
    close_month.ensure(cur)
    cur.execute(f"create or replace view workspace.certified.v_publication as "
                f"select publication_id, certified_at, status, git_commit, batches, unvalued_sales "
                f"from {REGISTER} where status like 'CERTIFIED%' and publication_id = "
                f"(select max_by(publication_id, certified_at) from {REGISTER} "
                "where status like 'CERTIFIED%')")
    cur.execute("create or replace view workspace.certified.v_cloture as "
                "select period, publication_id as version, certified_at, nb_rows, net_sales_eur, "
                "net_cost_eur, margin_eur, git_commit, cause from "
                f"{close_month.REGISTER}")
    cur.execute("create or replace view workspace.certified.v_cloture_detail as "
                "select date_trunc('month', event_date) as mois, publication_id as version, "
                "store_id, channel, family_id, sum(ca_eur) as ca_net, sum(cost_eur) as cout_net "
                f"from {close_month.LINES} group by 1, 2, 3, 4, 5")


def one(cur, query):
    cur.execute(query)
    return cur.fetchone()[0]


def columns(cur, table):
    cur.execute(f"select * from {table} limit 0")
    return [d[0] for d in cur.description]


def run_checks(cur):
    """Return (blocking failures, number of sales not valued)."""
    failures = []
    fact = "workspace.gold_std.fct_std_ventes_retours"
    unvalued = one(cur, f"select count(*) from {fact} where status = 'NON_VALORISE'")
    if one(cur, f"select count(*) - count(distinct event_key) from {fact}"):
        failures.append("duplicate keys in sales and returns")
    if one(cur, "select count(*) from workspace.silver_std.silver_std_fx_rates "
                "where has_conflict"):
        failures.append("conflicting exchange rates")
    conflicts = one(cur, "select count(*) from workspace.silver_std.std_rejets "
                         "where reason = 'DOUBLON_CONFLICTUEL' "
                         "and resolution_status = 'OUVERT'")
    if conflicts:
        failures.append(f"{conflicts} conflicting duplicates in the sources")
    # Column contract: the first publication fixes the expected columns.
    broken = []
    for table in TABLES:
        target = f"workspace.certified.{table}"
        cur.execute(f"create table if not exists {target} as "
                    f"select cast(null as string) as publication_id, * "
                    f"from {origin(table)} limit 0")
        expected = columns(cur, target)[1:]
        actual = columns(cur, origin(table))
        if set(expected) != set(actual):
            broken.append(table)
            failures.append(f"columns changed in {table}: "
                            f"{sorted(set(expected) ^ set(actual))}")
    if "mart_rentabilite" not in broken:
        gap = one(cur, f"select abs((select sum(ca_eur) from {fact}) - "
                       "(select sum(ca_net) from workspace.gold_std.mart_rentabilite))")
        if gap is None or gap > 0.01:
            failures.append(f"sales mart does not match the facts (gap {gap})")
    return failures, unvalued


def main():
    partial, crash = "--partial" in sys.argv, "--crash" in sys.argv
    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    publication = "P" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    commit = subprocess.check_output(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()

    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            cur.execute("create schema if not exists workspace.certified")
            cur.execute(f"create table if not exists {REGISTER} (publication_id string, "
                        "certified_at timestamp, status string, git_commit string, "
                        "batches string, unvalued_sales bigint, failures string)")
            failures, unvalued = run_checks(cur)
            if unvalued and not partial:
                failures.append(f"{unvalued} sales not valued")
            batches = one(cur, "select concat_ws(', ', sort_array(collect_set(file_name))) "
                               "from workspace.bronze_std.order_lines")

            if failures:
                status = "BLOCKED"
            else:
                status = "CERTIFIED_PARTIAL" if unvalued else "CERTIFIED"
                for number, table in enumerate(TABLES):
                    if crash and number == 3:
                        sys.exit("Simulated crash: nothing was certified.")
                    cur.execute(
                        f"insert into workspace.certified.{table} by name "
                        f"select '{publication}' as publication_id, * "
                        f"from {origin(table)}")
                    cur.execute(
                        f"create or replace view workspace.certified.v_{table} as "
                        f"select * from workspace.certified.{table} where publication_id = "
                        f"(select max_by(publication_id, certified_at) from {REGISTER} "
                        "where status like 'CERTIFIED%')")
                    print(f"copied {table}")

            message = "; ".join(failures).replace("'", "")
            cur.execute(
                f"insert into {REGISTER} values ('{publication}', current_timestamp(), "
                f"'{status}', '{commit}', '{batches}', {unvalued}, '{message}')")
            if not failures:
                confidence_views(cur)
            print(f"{publication}: {status} {message}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
