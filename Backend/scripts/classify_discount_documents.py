
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "raw" / "discounts_history.csv"
OUTPUT = ROOT / "data" / "processed" / "discount_document_audit.csv"

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()
path = FILE.as_posix().replace("'", "''")
output_path = OUTPUT.as_posix().replace("'", "''")

try:
    con.execute(f"""
        COPY (
            WITH document_stats AS (
                SELECT
                    doc_id,
                    MIN(date) AS first_date,
                    MAX(date) AS last_date,
                    COUNT(*) AS total_rows,
                    COUNT(DISTINCT item_id) AS products,
                    COUNT(DISTINCT store_id) AS stores,
                    MIN(number_disc_day) AS min_disc_day,
                    MAX(number_disc_day) AS max_disc_day,
                    COUNT(DISTINCT sale_price_before_promo)
                        AS distinct_regular_prices,
                    COUNT(DISTINCT sale_price_time_promo)
                        AS distinct_promo_prices,
                    COUNT(*) FILTER (
                        WHERE date > DATE '2024-09-26'
                    ) AS future_rows
                FROM read_csv_auto('{path}')
                GROUP BY doc_id
            )
            SELECT *,
                CASE
                    WHEN last_date > DATE '2030-01-01'
                         OR max_disc_day >= 8000
                        THEN 'HIGH_PRIORITY_REVIEW'
                    WHEN last_date > DATE '2024-09-26'
                        THEN 'FUTURE_DATE_REVIEW'
                    WHEN max_disc_day > 1000
                        THEN 'LONG_DURATION_REVIEW'
                    ELSE 'NO_MAJOR_DATE_FLAG'
                END AS audit_flag
            FROM document_stats
            ORDER BY future_rows DESC, max_disc_day DESC
        ) TO '{output_path}' (HEADER, DELIMITER ',')
    """)

    print("Document audit created:", OUTPUT)
    print(con.execute(f"""
        SELECT audit_flag, COUNT(*) AS documents,
               SUM(total_rows) AS rows,
               SUM(future_rows) AS future_rows
        FROM read_csv_auto('{output_path}')
        GROUP BY audit_flag
        ORDER BY documents DESC
    """).fetchdf().to_string(index=False))

finally:
    con.close()
