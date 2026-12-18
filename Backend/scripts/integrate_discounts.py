
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"

DEMAND_FILE = DATA / "demand_with_transaction_prices.csv"
DISCOUNT_FILE = RAW / "discounts_history.csv"
OUTPUT_FILE = DATA / "demand_with_discounts.csv"

CUTOFF_DATE = "2024-09-26"


def main():
    for file in (DEMAND_FILE, DISCOUNT_FILE):
        if not file.exists():
            raise FileNotFoundError(f"Required file not found: {file}")

    DATA.mkdir(parents=True, exist_ok=True)

    demand_path = DEMAND_FILE.as_posix().replace("'", "''")
    discount_path = DISCOUNT_FILE.as_posix().replace("'", "''")
    output_path = OUTPUT_FILE.as_posix().replace("'", "''")

    con = duckdb.connect()

    try:
        print("Building demand dataset with validated discount features...")
        print("Historical cutoff:", CUTOFF_DATE)

        con.execute(f"""
            COPY (
                WITH demand AS (
                    SELECT *
                    FROM read_csv_auto('{demand_path}')
                ),
                discounts AS (
                    SELECT
                        CAST(date AS DATE) AS discount_date,
                        TRIM(CAST(item_id AS VARCHAR)) AS discount_item_id,
                        store_id AS discount_store_id,
                        sale_price_before_promo,
                        sale_price_time_promo,
                        promo_type_code,
                        number_disc_day,
                        doc_id
                    FROM read_csv_auto('{discount_path}')
                    WHERE CAST(date AS DATE)
                        BETWEEN DATE '2022-08-28'
                            AND DATE '{CUTOFF_DATE}'
                ),
                joined AS (
                    SELECT
                        d.*,
                        x.discount_item_id AS matched_discount_item_id,
                        x.sale_price_before_promo,
                        x.sale_price_time_promo,
                        x.promo_type_code,
                        x.number_disc_day,
                        x.doc_id AS discount_doc_id
                    FROM demand d
                    LEFT JOIN discounts x
                        ON CAST(d.date AS DATE) = x.discount_date
                        AND TRIM(CAST(d.item_id AS VARCHAR))
                            = x.discount_item_id
                        AND d.store_id = x.discount_store_id
                )
                SELECT
                    * EXCLUDE (
                        matched_discount_item_id
                    ),

                    matched_discount_item_id IS NOT NULL
                        AS has_discount_record,

                    CASE
                        WHEN matched_discount_item_id IS NULL
                            THEN NULL
                        WHEN sale_price_before_promo > 0
                         AND sale_price_time_promo > 0
                         AND sale_price_time_promo
                             <= sale_price_before_promo
                            THEN TRUE
                        ELSE FALSE
                    END AS discount_prices_valid,

                    CASE
                        WHEN matched_discount_item_id IS NULL
                            THEN NULL
                        WHEN sale_price_before_promo <= 0
                          OR sale_price_time_promo <= 0
                          OR sale_price_time_promo
                             > sale_price_before_promo
                            THEN TRUE
                        ELSE FALSE
                    END AS discount_price_anomaly,

                    CASE
                        WHEN matched_discount_item_id IS NOT NULL
                         AND sale_price_before_promo > 0
                         AND sale_price_time_promo > 0
                         AND sale_price_time_promo
                             < sale_price_before_promo
                            THEN TRUE
                        ELSE FALSE
                    END AS has_price_reduction,

                    CASE
                        WHEN sale_price_before_promo > 0
                         AND sale_price_time_promo > 0
                         AND sale_price_time_promo
                             <= sale_price_before_promo
                            THEN sale_price_before_promo
                                 - sale_price_time_promo
                        ELSE NULL
                    END AS discount_amount,

                    CASE
                        WHEN sale_price_before_promo > 0
                         AND sale_price_time_promo > 0
                         AND sale_price_time_promo
                             <= sale_price_before_promo
                            THEN 100.0
                                 * (sale_price_before_promo
                                    - sale_price_time_promo)
                                 / sale_price_before_promo
                        ELSE NULL
                    END AS discount_percent

                FROM joined
            ) TO '{output_path}'
            (HEADER, DELIMITER ',')
        """)

        print("\nOutput created:", OUTPUT_FILE)
        print("Validating output...")

        result = con.execute(f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT (date, item_id, store_id))
                    AS unique_demand_keys,
                COUNT(*) FILTER (
                    WHERE has_discount_record
                ) AS matched_rows,
                COUNT(*) FILTER (
                    WHERE NOT has_discount_record
                ) AS unmatched_rows,
                COUNT(*) FILTER (
                    WHERE has_price_reduction
                ) AS rows_with_price_reduction,
                COUNT(*) FILTER (
                    WHERE discount_price_anomaly IS TRUE
                ) AS rows_with_price_anomaly
            FROM read_csv_auto('{output_path}')
        """).fetchdf()

        print(result.to_string(index=False))

        total_rows = int(result.iloc[0]["total_rows"])
        unique_keys = int(result.iloc[0]["unique_demand_keys"])

        if total_rows != 7_432_685:
            raise RuntimeError(
                f"Expected 7,432,685 rows, found {total_rows}"
            )

        if total_rows != unique_keys:
            raise RuntimeError(
                "Duplicate demand keys detected in output."
            )

        print("\nSUCCESS: Row count and demand-key uniqueness validated.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
