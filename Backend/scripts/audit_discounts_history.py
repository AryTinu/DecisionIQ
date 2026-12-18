
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "processed"

FILE = DATA / "discounts_history.csv"
OUTPUT.mkdir(parents=True, exist_ok=True)

if not FILE.exists():
    raise FileNotFoundError(f"Missing file: {FILE}")

con = duckdb.connect()
file_path = FILE.as_posix().replace("'", "''")

try:
    row_count = con.execute(
       f"SELECT COUNT(*) FROM read_csv_auto('{file_path}')"
    ).fetchone()[0] # type: ignore

    print(f"Total rows: {row_count:,}")

    print("\nColumns and data types:")
    schema = con.execute(
        f"DESCRIBE SELECT * FROM read_csv_auto('{file_path}')"
    ).fetchall()

    for column in schema:
        print(f"  {column[0]}: {column[1]}")

    print("\nDate range:")
    print(
        con.execute(f"""
            SELECT MIN(TRY_CAST(date AS DATE)),
                   MAX(TRY_CAST(date AS DATE)),
                   COUNT(*) FILTER (
                       WHERE TRY_CAST(date AS DATE) IS NULL
                   )
            FROM read_csv_auto('{file_path}')
        """).fetchone()
    )

    print("\nDuplicate key analysis:")
    print(
        con.execute(f"""
            SELECT
                COUNT(*) AS duplicate_key_groups,
                COALESCE(SUM(n - 1), 0) AS extra_rows
            FROM (
                SELECT date, item_id, store_id, COUNT(*) AS n
                FROM read_csv_auto('{file_path}')
                GROUP BY date, item_id, store_id
                HAVING COUNT(*) > 1
            )
        """).fetchone()
    )

    print("\nSample rows:")
    print(
        con.execute(
            f"SELECT * FROM read_csv_auto('{file_path}') LIMIT 5"
        ).fetchdf().to_string(index=False)
    )

finally:
    con.close()
