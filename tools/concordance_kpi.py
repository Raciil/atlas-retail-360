"""Write the 5 reference KPIs of the last certified publication in proofs/concordance_kpi.csv.

Usage, from the repo folder:  python tools/concordance_kpi.py
Then copy the values read in Power BI and dbt Charts into the two empty columns.
Scope: September 2024 to August 2026, all countries. Same definitions as docs/CATALOGUE_KPI.md.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CERTIFIED = "workspace.certified"
PERIOD = "mois between date '2024-09-01' and date '2026-08-31'"
KPIS = {
    "CA net (EUR)": f"select round(sum(ca_net), 2) from {CERTIFIED}.v_mart_rentabilite where {PERIOD}",
    "Marge (EUR)": f"select round(sum(marge), 2) from {CERTIFIED}.v_mart_rentabilite where {PERIOD}",
    "Budget de CA (EUR)": f"select round(sum(budget_ca_eur), 2) from {CERTIFIED}.v_fct_std_budget_vs_reel "
                          "where budget_month between '2024-09' and '2026-08'",
    "Retours (EUR)": f"select round(-sum(ca_eur), 2) from {CERTIFIED}.v_fct_std_ventes_retours "
                     "where event_type = 'RETOUR' "
                     "and event_date between date '2024-09-01' and date '2026-08-31'",
    "Stock au 31/08/2026 (unites)": f"select sum(stock_fin_jour) from {CERTIFIED}.v_fct_std_stock_journalier "
                                    "where stock_date = date '2026-08-31'",
}


def compute(run):
    """run(query) returns one value. Kept apart from the connection so it can be tested."""
    return {name: run(query) for name, query in KPIS.items()}


def main():
    import yaml
    from databricks import sql

    profile = yaml.safe_load((ROOT / "profiles.yml").read_text())["atlas"]["outputs"]["dev"]
    with sql.connect(server_hostname=profile["host"], http_path=profile["http_path"],
                     access_token=profile["token"]) as connection:
        with connection.cursor() as cur:
            def run(query):
                cur.execute(query)
                return cur.fetchone()[0]

            values = compute(run)
            publication = run(f"select max(publication_id) from {CERTIFIED}.v_mart_rentabilite")
    out = ROOT / "proofs" / "concordance_kpi.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["publication", "kpi", "sql", "power_bi", "dbt_charts"])
        writer.writerows([publication, name, value, "", ""] for name, value in values.items())
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    sys.exit(main())
