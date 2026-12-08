import re 
from enum import Enum
from typing import Any , Literal , Optional
from pydantic import BaseModel, Field
import numpy as np
import pandas as pd

class InferredType(str, Enum) :
    INTEGER = "integer"
    FLOAT = "float"
    DATETIME = "datetime"
    BOOLEAN = "boolean"
    STRING = "string"

class SemanticRole(str, Enum):
    TIMESTAMP = "timestamp"
    TARGET_METRIC = "target_metric"
    DRIVER = "driver"
    DIMENSION = "dimension"
    IDENTIFIER = "identifier"
    IGNORE = "ignore"

class ColumnProfile(BaseModel):
    column_name: str
    inferred_type: InferredType
    semantic_role: SemanticRole
    null_count: int
    null_ratio: float
    unique_count: int
    confidence: float
    sample_values: list[Any]
    warningss: list[str] = Field(default_factory=list)

class ValidationReport(BaseModel):
    row_count: int
    column_count: int
    duplicate_row_count: int
    is_valid_for_analysis: bool
    global_warningss: list[str] = Field(default_factory=list)
    columns: list[ColumnProfile]

class ConfirmedColumnSpec(BaseModel) :
    column_name : str
    confirmed_type : InferredType
    confirmed_role : SemanticRole
    nullable : bool = True
    drop_invalid_rows : bool = True

TIMESTAMP_HINTS = {"date", "time", "timestamp", "created", "updated", "month", "year", "day", "period"}
METRIC_HINTS = {"revenue", "sales", "amount", "profit", "cost", "stock", "inventory", "demand", "count", "total", "latency", "churn"}
DRIVER_HINTS = {"price", "discount", "lead", "delay", "rate", "spend", "budget", "capacity", "qty", "quantity", "hours"}
ID_HINTS = {"id", "uuid", "code", "sku", "order_no", "invoice", "key"}
BOOL_TOKENS = {"true", "false", "yes", "no", "y", "n", "1", "0"}

def _clean_headers(
    df: pd.DataFrame
) -> tuple[pd.DataFrame, list[str]] : 
    """
    """

    warnings : list[str] = []
    seen : dict[str, int] = {}
    new_cols : list[str] = []

    for idx, col in enumerate(df.columns) :
        name = col.strip()
        if not name :
            name = f"unnamed_col_{idx}" 
            warnings.append(f"Blank col detected; renamed to unnamed")
        if name.startswith("Unnamed:") :
            name = f"unnamed_col_{idx}"
            warnings.append(f"Column {idx} had no header; renamed to '{name}'.")
        if name in seen :
            seen[name] += 1
            deduped = f"{name}_{seen[name]}"
            warnings.append(f"Duplicate header '{name}'; renamed to '{deduped}'.")
            new_cols.append(deduped)
        else :
            seen[name] = 0 
            new_cols.append(name)

    df = df.copy()
    df.columns = new_cols

    return df, warnings


def _infer_series_type(
    series: pd.Series
) -> tuple[InferredType, float, list[str]] : 
    ""

    warningss : list[str] = []
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null.str.lower().isin({"", "null", "none", "na", "n/a", "-"}) == False]

    if len(non_null) == 0 :
        return InferredType.STRING, 0.0, ["Column contains only empty or null values."]
    
    # Stratified sample (head + random middle + tail) up to 500 values
    if len(non_null) > 500 :
        sample = pd.concat([
            non_null.iloc[:200] ,
            non_null.iloc[200 : -100].sample(min(200, len(non_null) - 300), random_state=42),
            non_null.iloc[-100:] ,
        ])
    else :
        sample  = non_null

    n = len(sample)

    # check boolean
    bool_hits = sample.str.lower().isin(BOOL_TOKENS).sum()
    if bool_hits == n and sample.str.lower().nunique() <= 2:
        return InferredType.BOOLEAN , 1.0, warningss

    # preserve leading zeros for pincode mobile skus 
    has_leading_zeros = sample.str.match(r"^0\d+$").mean() > 0.2
    if has_leading_zeros :
        warningss.append("Leading zeros detected; preserved as string to prevent ID truncation.")
        return InferredType.STRING, 0.95, warningss

    # replace symbols for numbers (currency)
    numeric_clean = sample.str.replace(r"[₹$€£,\s]", "", regex=True)
    numeric_parsed = pd.to_numeric(numeric_clean, errors="coerce")
    num_ratio = float(numeric_parsed.notna().mean())

    if num_ratio >= 0.85 : 
        if num_ratio < 1.0 :
            bad_count = int(numeric_parsed.isna().sum())
            warningss.append(f"{bad_count} sampled values could not be parsed as numbers.")
        is_in = (numeric_parsed.dropna() % 1 == 0).all()
        return (InferredType.INTEGER if is_in else InferredType.FLOAT) , round(num_ratio, 2), warningss

    # handeling date data

    if not sample.str.match(r"^\d{1,6}$").all() :
        dt_parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
        dt_ratio = float(dt_parsed.notna().mean())
        if dt_ratio >= 0.85 :
            if dt_ratio < 1.0 :
                warningss.append("Mixed or ambiguous date formats detected across rows.")
            return InferredType.DATETIME, round(dt_ratio, 2), warningss

    return InferredType.STRING , 1.0, warningss

def _suggest_role(
    col_name : str ,
    dtype : InferredType ,
    unique_ratio : float ,
    unique_count : int 
) -> SemanticRole : 
    """
    """

    tokens = set(re.split(r"[^a-z0-9]+", col_name.lower()))

    if dtype == InferredType.DATETIME or tokens & TIMESTAMP_HINTS:
        return SemanticRole.TIMESTAMP

    if (tokens & ID_HINTS) or (unique_ratio == 1.0 and dtype in {InferredType.STRING, InferredType.INTEGER} and unique_count > 10):
        return SemanticRole.IDENTIFIER

    if dtype in {InferredType.INTEGER, InferredType.FLOAT}:
        if tokens & DRIVER_HINTS:
            return SemanticRole.DRIVER
        if tokens & METRIC_HINTS:
            return SemanticRole.TARGET_METRIC
        return SemanticRole.DRIVER if unique_count < 25 else SemanticRole.TARGET_METRIC

    return SemanticRole.DIMENSION

def profile_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, ValidationReport]:
    """
    Profiles an ingested DataFrame and returns cleaned headers + a ValidationReport
    for the Data Onboarding preview UI.
    """
    global_warningss: list[str] = []

    if df.empty:
        report = ValidationReport(
            row_count=0,
            column_count=0,
            duplicate_row_count=0,
            is_valid_for_analysis=False,
            global_warningss=["Uploaded dataset has 0 rows."],
            columns=[],
        )
        return df, report

    # Drop completely empty rows
    df = df.dropna(how="all").reset_index(drop=True)
    df, header_warningss = _clean_headers(df)
    global_warningss.extend(header_warningss)

    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        global_warningss.append(f"{dup_count} exact duplicate rows detected.")

    profiles: list[ColumnProfile] = []
    total_rows = len(df)

    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        null_ratio = round(null_count / total_rows, 4) if total_rows else 0.0
        unique_count = int(series.nunique(dropna=True))
        unique_ratio = (unique_count / (total_rows - null_count)) if (total_rows - null_count) > 0 else 0.0

        inferred_type, confidence, col_warningss = _infer_series_type(series)
        if null_ratio > 0.3:
            col_warningss.append(f"High missing value rate ({null_ratio * 100:.1f}%).")

        role = _suggest_role(col, inferred_type, unique_ratio, unique_count)
        samples = series.dropna().head(3).tolist()

        profiles.append(
            ColumnProfile(
                column_name=col,
                inferred_type=inferred_type,
                semantic_role=role,
                confidence=confidence,
                null_count=null_count,
                null_ratio=null_ratio,
                unique_count=unique_count,
                sample_values=samples,
                warningss=col_warningss,
            )
        )

    has_numeric = any(p.inferred_type in {InferredType.INTEGER, InferredType.FLOAT} for p in profiles)
    if not has_numeric:
        global_warningss.append("No numeric columns detected; forecasting and What-If simulation require at least one metric.")

    report = ValidationReport(
        row_count=total_rows,
        column_count=len(df.columns),
        duplicate_row_count=dup_count,
        is_valid_for_analysis=has_numeric and total_rows >= 5,
        global_warningss=global_warningss,
        columns=profiles,
    )
    return df, report

def enforce_confirmed_schema(
    df: pd.DataFrame,
    specs: list[ConfirmedColumnSpec],
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """
    Coerces DataFrame columns strictly according to user-confirmed types
    and quarantines invalid rows instead of crashing.
    """
    df = df.copy()
    row_errors: list[dict[str, Any]] = []
    active_cols = [s.column_name for s in specs if s.confirmed_role != SemanticRole.IGNORE and s.column_name in df.columns]
    df = df[active_cols]

    for spec in specs:
        if spec.confirmed_role == SemanticRole.IGNORE or spec.column_name not in df.columns:
            continue

        col = spec.column_name
        s = df[col]

        if spec.confirmed_type in {InferredType.INTEGER, InferredType.FLOAT}:
            cleaned = s.astype(str).str.replace(r"[₹$€£,\s]", "", regex=True)
            cleaned = cleaned.replace({"": np.nan, "None": np.nan, "nan": np.nan, "null": np.nan})
            coerced = pd.to_numeric(cleaned, errors="coerce")

            bad_mask = s.notna() & coerced.isna()
            if bad_mask.any():
                for idx in df.index[bad_mask]:
                    row_errors.append({"row": int(idx), "column": col, "value": s.loc[idx], "error": f"Invalid {spec.confirmed_type.value}"})
                if spec.drop_invalid_rows:
                    df = df[~bad_mask]
                    coerced = coerced[~bad_mask]

            df[col] = coerced.astype("Int64") if spec.confirmed_type == InferredType.INTEGER else coerced.astype("float64")

        elif spec.confirmed_type == InferredType.DATETIME:
            coerced = pd.to_datetime(s, errors="coerce", format="mixed")
            bad_mask = s.notna() & coerced.isna()
            if bad_mask.any():
                for idx in df.index[bad_mask]:
                    row_errors.append({"row": int(idx), "column": col, "value": str(s.loc[idx]), "error": "Invalid datetime"})
                if spec.drop_invalid_rows:
                    df = df[~bad_mask]
                    coerced = coerced[~bad_mask]
            df[col] = coerced

        elif spec.confirmed_type == InferredType.BOOLEAN:
            mapped = s.astype(str).str.strip().str.lower().map(
                {"true": True, "yes": True, "y": True, "1": True, "false": False, "no": False, "n": False, "0": False}
            )
            df[col] = mapped

        else:
            df[col] = s.astype(str).where(s.notna(), None)

    return df.reset_index(drop=True), row_errors