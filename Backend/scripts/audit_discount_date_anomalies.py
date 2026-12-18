
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "raw" / "discounts_history.csv"

con = duckdb.connect()
path = FILE.as_posix().replace("'", "''")

try:
    print("Overall date and duration summary:")
    print(con.execute(f"""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT doc_id) AS documents,
            COUNT(*) FILTER (
                WHERE date > DATE '2024-09-26'
            ) AS rows_after_demand_period,
            COUNT(DISTINCT doc_id) FILTER (
                WHERE date > DATE '2024-09-26'
            ) AS documents_after_demand_period,
            COUNT(*) FILTER (
                WHERE number_disc_day > 1000
            ) AS rows_duration_over_1000_days,
            COUNT(*) FILTER (
                WHERE number_disc_day >= 8000
            ) AS rows_duration_over_8000_days
        FROM read_csv_auto('{path}')
    """).fetchdf().to_string(index=False))

    print("\nDocuments with the most future-dated rows:")
    print(con.execute(f"""
        SELECT
            doc_id,
            MIN(date) AS first_date,
            MAX(date) AS last_date,
            COUNT(*) AS total_rows,
            COUNT(*) FILTER (
                WHERE date > DATE '2024-09-26'
            ) AS future_rows,
            COUNT(DISTINCT item_id) AS products,
            COUNT(DISTINCT store_id) AS stores,
            MIN(number_disc_day) AS min_disc_day,
            MAX(number_disc_day) AS max_disc_day,
            COUNT(DISTINCT sale_price_time_promo) AS promo_prices
        FROM read_csv_auto('{path}')
        GROUP BY doc_id
        ORDER BY future_rows DESC
        LIMIT 15
    """).fetchdf().to_string(index=False))

finally:
    con.close()
