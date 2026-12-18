
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "raw" / "discounts_history.csv"

con = duckdb.connect()
path = FILE.as_posix().replace("'", "''")

try:
    print("Date distribution:")
    print(con.execute(f"""
        SELECT
            YEAR(date) AS year,
            COUNT(*) AS rows
        FROM read_csv_auto('{path}')
        GROUP BY YEAR(date)
        ORDER BY year
    """).fetchdf().to_string(index=False))

    print("\nPrice quality:")
    print(con.execute(f"""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(*) FILTER (
                WHERE sale_price_before_promo IS NULL
            ) AS missing_before_price,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo IS NULL
            ) AS missing_promo_price,
            COUNT(*) FILTER (
                WHERE sale_price_before_promo <= 0
            ) AS nonpositive_before_price,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo <= 0
            ) AS nonpositive_promo_price,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo > sale_price_before_promo
            ) AS promo_price_above_before_price
        FROM read_csv_auto('{path}')
    """).fetchdf().to_string(index=False))

    print("\nRows after demand date range:")
    print(con.execute(f"""
        SELECT COUNT(*)
        FROM read_csv_auto('{path}')
        WHERE date > DATE '2024-09-26'
    """).fetchone()[0]) # type: ignore

finally:
    con.close()
