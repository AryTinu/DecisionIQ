
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "raw" / "discounts_history.csv"

con = duckdb.connect()
path = FILE.as_posix().replace("'", "''")

try:
    print("Earliest future-dated records:")
    print(con.execute(f"""
        SELECT
            date,
            item_id,
            store_id,
            sale_price_before_promo,
            sale_price_time_promo,
            promo_type_code,
            doc_id,
            number_disc_day
        FROM read_csv_auto('{path}')
        WHERE date > DATE '2024-09-26'
        ORDER BY date
        LIMIT 15
    """).fetchdf().to_string(index=False))

    print("\nLatest future-dated records:")
    print(con.execute(f"""
        SELECT
            date,
            item_id,
            store_id,
            sale_price_before_promo,
            sale_price_time_promo,
            promo_type_code,
            doc_id,
            number_disc_day
        FROM read_csv_auto('{path}')
        WHERE date > DATE '2024-09-26'
        ORDER BY date DESC
        LIMIT 15
    """).fetchdf().to_string(index=False))

    print("\nFuture-date summary:")
    print(con.execute(f"""
        SELECT
            MIN(date) AS first_future_date,
            MAX(date) AS last_future_date,
            COUNT(*) AS future_rows,
            COUNT(DISTINCT doc_id) AS distinct_documents,
            COUNT(DISTINCT item_id) AS distinct_products
        FROM read_csv_auto('{path}')
        WHERE date > DATE '2024-09-26'
    """).fetchdf().to_string(index=False))

finally:
    con.close()
