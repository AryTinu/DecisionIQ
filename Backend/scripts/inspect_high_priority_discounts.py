
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "discounts_history.csv"
AUDIT = ROOT / "data" / "processed" / "discount_document_audit.csv"
OUTPUT = ROOT / "data" / "processed" / "high_priority_discount_details.csv"

con = duckdb.connect()

raw_path = RAW.as_posix().replace("'", "''")
audit_path = AUDIT.as_posix().replace("'", "''")
output_path = OUTPUT.as_posix().replace("'", "''")

try:
    con.execute(f"""
        COPY (
            WITH flagged AS (
                SELECT doc_id
                FROM read_csv_auto('{audit_path}')
                WHERE audit_flag = 'HIGH_PRIORITY_REVIEW'
            )
            SELECT
                d.doc_id,
                MIN(d.date) AS first_date,
                MAX(d.date) AS last_date,
                COUNT(*) AS rows,
                COUNT(DISTINCT d.item_id) AS products,
                COUNT(DISTINCT d.store_id) AS stores,
                MIN(d.number_disc_day) AS min_disc_day,
                MAX(d.number_disc_day) AS max_disc_day,
                COUNT(DISTINCT d.sale_price_before_promo)
                    AS distinct_regular_prices,
                COUNT(DISTINCT d.sale_price_time_promo)
                    AS distinct_promo_prices,
                COUNT(*) FILTER (
                    WHERE d.date <= DATE '2024-09-26'
                ) AS rows_in_demand_period,
                COUNT(*) FILTER (
                    WHERE d.date > DATE '2024-09-26'
                ) AS future_rows
            FROM read_csv_auto('{raw_path}') d
            INNER JOIN flagged f USING (doc_id)
            GROUP BY d.doc_id
            ORDER BY future_rows DESC
        ) TO '{output_path}' (HEADER, DELIMITER ',')
    """)

    print("Saved:", OUTPUT)
    print(con.execute(f"""
        SELECT * FROM read_csv_auto('{output_path}')
    """).fetchdf().to_string(index=False))

finally:
    con.close()
