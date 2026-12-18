
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed"

DEMAND_FILE = DATA / "demand_enriched.csv"
PRICE_FILE = DATA / "transaction_price_features.csv"
OUTPUT_FILE = DATA / "demand_with_transaction_prices.csv"

for file_path in (DEMAND_FILE, PRICE_FILE):
    if not file_path.exists():
        raise FileNotFoundError(f"Missing file: {file_path}")

con = duckdb.connect()

try:
    demand_path = DEMAND_FILE.as_posix().replace("'", "''")
    price_path = PRICE_FILE.as_posix().replace("'", "''")
    output_path = OUTPUT_FILE.as_posix().replace("'", "''")

    demand_count = con.execute(
        f"SELECT COUNT(*) FROM read_csv_auto('{demand_path}')"
    ).fetchone()[0] # type: ignore

    price_count = con.execute(
        f"SELECT COUNT(*) FROM read_csv_auto('{price_path}')"
    ).fetchone()[0] # type: ignore

    print(f"Demand rows: {demand_count:,}")
    print(f"Transaction-price rows: {price_count:,}")

    if demand_count != price_count:
        raise ValueError(
            "Input row counts differ. Investigate before joining."
        )

    duplicate_keys = con.execute(f"""
        SELECT COUNT(*)
        FROM (
            SELECT date, item_id, store_id
            FROM read_csv_auto('{price_path}')
            GROUP BY date, item_id, store_id
            HAVING COUNT(*) > 1
        )
    """).fetchone()[0] # type: ignore

    print(f"Duplicate price key groups: {duplicate_keys:,}")

    if duplicate_keys > 0:
        raise ValueError("Duplicate price keys found. Join stopped.")

    unmatched = con.execute(f"""
        SELECT COUNT(*)
        FROM read_csv_auto('{demand_path}') AS d
        WHERE NOT EXISTS (
            SELECT 1
            FROM read_csv_auto('{price_path}') AS p
            WHERE CAST(d.date AS DATE) = CAST(p.date AS DATE)
              AND d.item_id = p.item_id
              AND d.store_id = p.store_id
        )
    """).fetchone()[0] # type: ignore

    print(f"Unmatched demand rows: {unmatched:,}")

    if unmatched > 0:
        raise ValueError(
            "Some demand rows have no price match. Join stopped."
        )

    con.execute(f"""
        COPY (
            SELECT
                d.*,
                p.price_base,
                p.price_is_zero,
                p.price_is_negative
            FROM read_csv_auto('{demand_path}') AS d
            INNER JOIN read_csv_auto('{price_path}') AS p
                ON CAST(d.date AS DATE) = CAST(p.date AS DATE)
               AND d.item_id = p.item_id
               AND d.store_id = p.store_id
        )
        TO '{output_path}'
        (HEADER, DELIMITER ',')
    """)

    output_count = con.execute(
        f"SELECT COUNT(*) FROM read_csv_auto('{output_path}')"
    ).fetchone()[0] # type: ignore

    print(f"Output rows: {output_count:,}")

    if output_count != demand_count:
        OUTPUT_FILE.unlink(missing_ok=True)
        raise ValueError(
            "Output row count mismatch. Output file removed."
        )

    print(f"Integration successful: {OUTPUT_FILE}")

finally:
    con.close()
