"""Load the raw CSVs into a DuckDB database.

Runs the three create_raw_*.sql files, which read the CSVs in data/raw and
build the raw_beneficiary, raw_inpatient and raw_outpatient tables. Then prints
the row count for each table so we can confirm the load worked.
"""

import os

import duckdb

# project root is one level up from this scripts folder
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.path.join(ROOT, "data", "processed", "medicare.duckdb")
SQL_DIR = os.path.join(ROOT, "sql")

SQL_FILES = [
    "create_raw_beneficiary.sql",
    "create_raw_inpatient.sql",
    "create_raw_outpatient.sql",
]

def run_sql_file(con, path):
    with open(path, "r", encoding="utf-8") as f:
        con.execute(f.read())


def query_sql_file(con, path):
    with open(path, "r", encoding="utf-8") as f:
        return con.execute(f.read()).fetchall()


def main():
    # the SQL globs use paths like data/raw/..., so run from the project root
    os.chdir(ROOT)
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    con = duckdb.connect(DB_PATH)
    for name in SQL_FILES:
        print("running", name)
        run_sql_file(con, os.path.join(SQL_DIR, name))

    print()
    print("Row counts:")
    total_claims = 0
    counts = query_sql_file(con, os.path.join(SQL_DIR, "row_counts.sql"))
    for table, n in counts:
        print(f"  {table:<18} {n}")
        if table in ("raw_inpatient", "raw_outpatient"):
            total_claims += n
    print()
    print("Total claims (inpatient + outpatient):", total_claims)
    con.close()


if __name__ == "__main__":
    main()
