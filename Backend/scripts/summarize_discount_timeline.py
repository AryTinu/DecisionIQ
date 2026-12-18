
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "raw" / "discounts_history.csv"

DOC_ID = "baa3d490-5529-11ed-bb91-005056afbcf1"

con = duckdb.connect()
path = FILE.as_posix().replace("'", "''")

try:
    print("Monthly timeline:")
    print(con.execute(f"""
        SELECT
            DATE_TRUNC('month', date)::DATE AS month,
            COUNT(*) AS rows,
            MIN(number_disc_day) AS min_disc_day,
            MAX(number_disc_day) AS max_disc_day,
            COUNT(DISTINCT sale_price_time_promo) AS promo_prices
        FROM read_csv_auto('{path}')
        WHERE doc_id = '{DOC_ID}'
        GROUP BY 1
        ORDER BY 1
    """).fetchdf().to_string(index=False))

    print("\nPrice changes for this document:")
    print(con.execute(f"""
        SELECT
            sale_price_before_promo,
            sale_price_time_promo,
            MIN(date) AS first_date,
            MAX(date) AS last_date,
            COUNT(*) AS rows
        FROM read_csv_auto('{path}')
        WHERE doc_id = '{DOC_ID}'
        GROUP BY 1, 2
        ORDER BY first_date
    """).fetchdf().to_string(index=False))

finally:
    con.close()
