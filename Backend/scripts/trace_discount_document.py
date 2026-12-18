
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "raw" / "discounts_history.csv"

DOC_ID = "baa3d490-5529-11ed-bb91-005056afbcf1"

con = duckdb.connect()
path = FILE.as_posix().replace("'", "''")

try:
    print("Document date range and summary:")
    print(con.execute(f"""
        SELECT
            doc_id,
            MIN(date) AS first_date,
            MAX(date) AS last_date,
            COUNT(*) AS rows,
            COUNT(DISTINCT item_id) AS products,
            COUNT(DISTINCT store_id) AS stores,
            MIN(number_disc_day) AS min_disc_day,
            MAX(number_disc_day) AS max_disc_day
        FROM read_csv_auto('{path}')
        WHERE doc_id = '{DOC_ID}'
        GROUP BY doc_id
    """).fetchdf().to_string(index=False))

    print("\nRecords for this document near the demand cutoff:")
    print(con.execute(f"""
        SELECT date, item_id, store_id,
               sale_price_before_promo,
               sale_price_time_promo,
               number_disc_day
        FROM read_csv_auto('{path}')
        WHERE doc_id = '{DOC_ID}'
          AND date BETWEEN DATE '2024-09-20'
                       AND DATE '2024-10-05'
        ORDER BY date, item_id, store_id
        LIMIT 30
    """).fetchdf().to_string(index=False))

    print("\nRecords for this document at the far-future date:")
    print(con.execute(f"""
        SELECT date, item_id, store_id,
               sale_price_before_promo,
               sale_price_time_promo,
               number_disc_day
        FROM read_csv_auto('{path}')
        WHERE doc_id = '{DOC_ID}'
          AND date >= DATE '2045-12-01'
        ORDER BY date, item_id, store_id
        LIMIT 30
    """).fetchdf().to_string(index=False))

finally:
    con.close()
