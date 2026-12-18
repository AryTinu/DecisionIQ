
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
    print("1. Historical discount key quality")

    print(con.execute(f"""
        SELECT
            COUNT(*) AS discount_rows,
            COUNT(DISTINCT (date, item_id, store_id)) AS unique_keys,
            COUNT(*) - COUNT(DISTINCT (date, item_id, store_id))
                AS duplicate_extra_rows,
            COUNT(*) FILTER (
                WHERE sale_price_before_promo <= 0
            ) AS nonpositive_regular_prices,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo <= 0
            ) AS nonpositive_promo_prices,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo < sale_price_before_promo
            ) AS rows_with_price_reduction,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo = sale_price_before_promo
            ) AS rows_with_equal_prices,
            COUNT(*) FILTER (
                WHERE sale_price_time_promo > sale_price_before_promo
            ) AS rows_with_higher_promo_prices
        FROM read_csv_auto('{discount_path}')
        WHERE CAST(date AS DATE)
            BETWEEN DATE '2022-08-28' AND DATE '2024-09-26'
    """).fetchdf().to_string(index=False))

    print("\n2. Discount price behavior on matched demand rows")

    print(con.execute(f"""
        WITH discounts AS (
            SELECT
                CAST(date AS DATE) AS date,
                TRIM(CAST(item_id AS VARCHAR)) AS item_id,
                store_id,
                sale_price_before_promo,
                sale_price_time_promo
            FROM read_csv_auto('{discount_path}')
            WHERE CAST(date AS DATE)
                BETWEEN DATE '2022-08-28' AND DATE '2024-09-26'
        )
        SELECT
            COUNT(*) AS matched_demand_rows,
            COUNT(*) FILTER (
                WHERE d.sale_price_time_promo < d.sale_price_before_promo
            ) AS matched_with_price_reduction,
            COUNT(*) FILTER (
                WHERE d.sale_price_time_promo = d.sale_price_before_promo
            ) AS matched_with_equal_prices,
            COUNT(*) FILTER (
                WHERE d.sale_price_time_promo > d.sale_price_before_promo
            ) AS matched_with_higher_promo_prices,
            COUNT(*) FILTER (
                WHERE d.sale_price_before_promo IS NULL
                   OR d.sale_price_time_promo IS NULL
            ) AS matched_with_missing_prices
        FROM read_csv_auto('{demand_path}') x
        INNER JOIN discounts d
            ON x.date = d.date
           AND TRIM(CAST(x.item_id AS VARCHAR)) = d.item_id
           AND x.store_id = d.store_id
    """).fetchdf().to_string(index=False))

finally:
    con.close()
