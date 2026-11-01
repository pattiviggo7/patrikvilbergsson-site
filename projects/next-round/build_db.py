"""Load the CSVs into SQLite, create the views, run every query and write the
results to extracts/ as CSV files for Tableau Public.

    python3 build_db.py

Tableau Public cannot connect to SQLite, so the SQL layer does the modelling and
Tableau reads the extracts. venture.db is rebuilt on every run and not committed.
"""
from pathlib import Path
import sqlite3
import pandas as pd

HERE = Path(__file__).resolve().parent
DB = HERE / "venture.db"
EXTRACTS = {
    "03_graduation_by_vintage.sql": "graduation_by_vintage.csv",
    "04_graduation_by_era.sql": "graduation_by_era.csv",
    "05_seed_curve.sql": "seed_curve.csv",
    "06_months_between_rounds.sql": "months_between_rounds.csv",
    "07_capital_by_year.sql": "capital_by_year.csv",
    "08_headline_figures.sql": "headline_figures.csv",
    "09_months_by_period.sql": "months_by_period.csv",
}


def main():
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript((HERE / "sql/00_schema.sql").read_text())
    for table in ["companies", "investors", "stages", "rounds"]:
        df = pd.read_csv(HERE / f"data/{table}.csv")
        df.to_sql(table, con, if_exists="append", index=False)
    con.executescript((HERE / "sql/01_round_steps.sql").read_text())
    con.executescript((HERE / "sql/02_stage_cohorts.sql").read_text())
    out = HERE / "extracts"
    out.mkdir(exist_ok=True)
    for sql_file, csv_name in EXTRACTS.items():
        df = pd.read_sql_query((HERE / "sql" / sql_file).read_text(), con)
        df.to_csv(out / csv_name, index=False)
        print(f"{csv_name}: {len(df)} rows")
    # Flat table for Tableau: one row per company and stage reached.
    flat = pd.read_sql_query("""
        SELECT c.*, co.sector, co.hq_region, co.status
        FROM v_stage_cohorts c JOIN companies co USING (company_id)""", con)
    flat.to_csv(out / "stage_cohorts.csv", index=False)
    print(f"stage_cohorts.csv: {len(flat)} rows")
    con.close()


if __name__ == "__main__":
    main()
