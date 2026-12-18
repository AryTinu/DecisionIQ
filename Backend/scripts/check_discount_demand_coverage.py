
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"

DEMAND = DATA / "demand_with_transaction_prices.csv"
DISCOUNTS = RAW / "discounts_history.csv"

con = duckdb.connect()
demand_path = DEMAND.as_posix().replace("'", "''")
discount_path = DISCOUNTS.as_posix().replace("'", "''")

try:
    query = f"""
        WITH demand AS (
            SELECT date, item_id, store_id
            FROM read_csv_auto('{demand_path}')
        ),
        discounts AS (
            SELECT
                CAST(date AS DATE) AS date,
                TRIM(CAST(item_id AS VARCHAR)) AS item_id,
                store_id,
                sale_price_before_promo,
                sale_price_time_promo
            FROM read_csv_auto('{discount_path}')
            WHERE CAST(date AS DATE)
                  BETWEEN DATE '2022-08-28' AND DATE '2024-09-26'
        ),
        coverage AS (
            SELECT
                COUNT(*) AS demand_rows,
                COUNT(*) FILTER (
                    WHERE d.date IS NOT NULL
                ) AS matched_rows,
                COUNT(*) FILTER (
                    WHERE d.date IS NULL
                ) AS unmatched_rows
            FROM demand x
            LEFT JOIN discounts d
                ON x.date = d.date
               AND TRIM(CAST(x.item_id AS VARCHAR)) = d.item_id
               AND x.store_id = d.store_id
        )
        SELECT *,
            ROUND(
                100.0 * matched_rows / NULLIF(demand_rows, 0),
                2
            ) AS matched_percent
        FROM coverage
    """

    print(con.execute(query).fetchdf().to_string(index=False))

finally:
    con.close()
