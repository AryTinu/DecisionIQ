
from contextlib import asynccontextmanager
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"

CSV_FILE = DATA_DIR / "demand_with_discounts.csv"
PARQUET_FILE = DATA_DIR / "demand_with_discounts.parquet"

CUTOFF_DATE = "2024-09-26"


def prepare_data():
    """Create a compressed columnar copy once for dashboard queries."""
    if PARQUET_FILE.exists():
        return

    if not CSV_FILE.exists():
        raise FileNotFoundError(f"Dataset not found: {CSV_FILE}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with duckdb.connect() as con:
        csv_path = CSV_FILE.as_posix().replace("'", "''")
        parquet_path = PARQUET_FILE.as_posix().replace("'", "''")

        print("Creating Parquet cache. This may take several minutes...")

        con.execute(f"""
            COPY (
                SELECT *
                FROM read_csv_auto('{csv_path}')
            )
            TO '{parquet_path}'
            (FORMAT PARQUET, COMPRESSION ZSTD)
        """)

    print(f"Parquet cache created: {PARQUET_FILE}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    prepare_data()
    yield


app = FastAPI(
    title="DecisionIQ Dashboard API",
    description="Dashboard analytics from the Phase 1 retail dataset.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


def query_df(sql: str, params=None):
    """Run a read-only analytical query against the Parquet dataset."""
    if not PARQUET_FILE.exists():
        raise HTTPException(
            status_code=503,
            detail="Dashboard dataset is not ready.",
        )

    parquet_path = PARQUET_FILE.as_posix().replace("'", "''")

    try:
        with duckdb.connect(":memory:") as con:
            con.execute("SET threads = 4")
            con.execute(
                f"""
                CREATE VIEW dashboard_data AS
                SELECT *
                FROM read_parquet('{parquet_path}')
                """
            )

            result = con.execute(sql, params or []).fetchdf()
            result = result.astype(object).where(result.notna(), None)
            return result.to_dict(orient="records")

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Dashboard query failed: {exc}",
        ) from exc


@app.get("/")
def root():
    return {
        "name": "DecisionIQ Dashboard API",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "dataset_ready": PARQUET_FILE.exists(),
    }


@app.get("/api/dashboard/summary")
def dashboard_summary():
    rows = query_df("""
        SELECT
            COUNT(*) AS total_records,
            COUNT(DISTINCT item_id) AS unique_products,
            COUNT(DISTINCT store_id) AS unique_stores,
            MIN(date) AS start_date,
            MAX(date) AS end_date,
            ROUND(AVG(demand), 3) AS average_demand,
            COUNT(*) FILTER (WHERE demand < 0) AS negative_demand_rows,
            COUNT(*) FILTER (WHERE demand = 0) AS zero_demand_rows
        FROM dashboard_data
    """)

    return rows[0]


@app.get("/api/dashboard/demand-trend")
def demand_trend(
    granularity: str = Query(default="month", pattern="^(day|month)$"),
):
    if granularity == "day":
        date_expression = "CAST(date AS DATE)"
    else:
        date_expression = "DATE_TRUNC('month', date)::DATE"

    rows = query_df(f"""
        SELECT
            {date_expression} AS period,
            ROUND(SUM(demand), 2) AS total_demand,
            COUNT(*) AS record_count
        FROM dashboard_data
        WHERE date <= DATE '{CUTOFF_DATE}'
        GROUP BY period
        ORDER BY period
    """)

    return {
        "granularity": granularity,
        "data": rows,
    }


@app.get("/api/dashboard/discount-coverage")
def discount_coverage():
    rows = query_df("""
        SELECT
            COUNT(*) AS total_records,
            COUNT(*) FILTER (
                WHERE has_discount_record
            ) AS matched_rows,
            COUNT(*) FILTER (
                WHERE NOT has_discount_record
            ) AS unmatched_rows,
            COUNT(*) FILTER (
                WHERE has_price_reduction
            ) AS price_reduction_rows,
            COUNT(*) FILTER (
                WHERE discount_price_anomaly
            ) AS price_anomaly_rows
        FROM dashboard_data
    """)

    result = rows[0]
    total = result["total_records"] or 0

    result["matched_percent"] = round(
        result["matched_rows"] * 100 / total, 2
    ) if total else 0

    result["unmatched_percent"] = round(
        result["unmatched_rows"] * 100 / total, 2
    ) if total else 0

    return result


@app.get("/api/dashboard/data-quality")
def data_quality():
    rows = query_df("""
        SELECT
            COUNT(*) AS total_records,
            COUNT(DISTINCT (date, item_id, store_id))
                AS unique_demand_keys,
            COUNT(*) FILTER (
                WHERE dept_name IS NULL
            ) AS rows_without_department,
            COUNT(*) FILTER (
                WHERE price_is_zero
            ) AS zero_transaction_price_rows,
            COUNT(*) FILTER (
                WHERE price_is_negative
            ) AS negative_transaction_price_rows,
            COUNT(*) FILTER (
                WHERE discount_price_anomaly
            ) AS discount_price_anomaly_rows
        FROM dashboard_data
    """)

    result = rows[0]
    result["duplicate_demand_key_rows"] = (
        result["total_records"] - result["unique_demand_keys"]
    )

    return result
