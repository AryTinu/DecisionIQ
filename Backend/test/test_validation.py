import pytest
import pandas as pd
from settings import settings
from preprocessing import validation as val

def test_clean_headers():
    df = pd.DataFrame(
        [[10, 20, 30, 40]],
        columns=["Sales", "Sales", "", "Quantity"]
    )

    cleaned, warnings = val._clean_headers(df)

    assert list(cleaned.columns) == [
        "Sales",
        "Sales_1",
        "unnamed_col_2",
        "Quantity"
    ]

    assert len(warnings) == 2
    assert cleaned.columns.is_unique

def test_infer_integer():
    series = pd.Series([10, 20, 30, 40])

    dtype, confidence, warnings = val._infer_series_type(series)

    assert dtype == val.InferredType.INTEGER
    assert confidence == 1.0
    assert warnings == []

def test_infer_float():
    series = pd.Series([10.5, 20.5, 30.2])

    dtype, confidence, warnings = val._infer_series_type(series)

    assert dtype == val.InferredType.FLOAT
    assert confidence == 1.0


def test_infer_boolean():
    series = pd.Series(["true", "false", "true"])

    dtype, confidence, warnings = val._infer_series_type(series)

    assert dtype == val.InferredType.BOOLEAN
    assert confidence == 1.0


def test_infer_datetime():
    series = pd.Series([
        "2024-01-01",
        "2024-02-01",
        "2024-03-01"
    ])

    dtype, confidence, warnings = val._infer_series_type(series)

    assert dtype == val.InferredType.DATETIME
    assert confidence == 1.0


def test_infer_string_with_leading_zeros():
    series = pd.Series(["00123", "00456", "00789"])

    dtype, confidence, warnings = val._infer_series_type(series)

    assert dtype == val.InferredType.STRING
    assert confidence == 0.95
    assert len(warnings) > 0


def test_infer_empty_column():
    series = pd.Series([None, None, None])

    dtype, confidence, warnings = val._infer_series_type(series)

    assert dtype == val.InferredType.STRING
    assert confidence == 0.0
    assert len(warnings) > 0

def test_suggest_timestamp_role():
    role = val._suggest_role(
        "order_date",
        val.InferredType.DATETIME,
        0.5,
        10
    )

    assert role == val.SemanticRole.TIMESTAMP


def test_suggest_identifier_role():
    role = val._suggest_role(
        "customer_id",
        val.InferredType.INTEGER,
        1.0,
        100
    )

    assert role == val.SemanticRole.IDENTIFIER


def test_suggest_driver_role():
    role = val._suggest_role(
        "quantity",
        val.InferredType.FLOAT,
        0.5,
        20
    )

    assert role == val.SemanticRole.DRIVER


def test_suggest_target_metric():
    role = val._suggest_role(
        "revenue",
        val.InferredType.FLOAT,
        0.5,
        100
    )

    assert role == val.SemanticRole.TARGET_METRIC


def test_suggest_dimension_role():
    role = val._suggest_role(
        "category",
        val.InferredType.STRING,
        0.2,
        5
    )

    assert role == val.SemanticRole.DIMENSION

def test_profile_dataframe():

    df = pd.DataFrame({
        "date": [
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",
            "2024-01-04",
            "2024-01-05"
        ],
        "quantity": [10, 20, 30, 40, 50],
        "revenue": [100, 200, 300, 400, 500]
    })

    cleaned, report = val.profile_dataframe(df)

    assert report.row_count == 5
    assert report.column_count == 3
    assert report.duplicate_row_count == 0
    assert report.is_valid_for_analysis is True

    assert cleaned.columns.is_unique

    assert report.columns[0].inferred_type == val.InferredType.DATETIME
    assert report.columns[1].inferred_type == val.InferredType.INTEGER
    assert report.columns[2].semantic_role == val.SemanticRole.TARGET_METRIC


def test_profile_dataframe_empty():

    df = pd.DataFrame()

    cleaned, report = val.profile_dataframe(df)

    assert report.row_count == 0
    assert report.is_valid_for_analysis is False


def test_profile_dataframe_duplicates():

    df = pd.DataFrame({
        "quantity": [10, 10, 20, 30, 40],
        "revenue": [100, 100, 200, 300, 400]
    })

    cleaned, report = val.profile_dataframe(df)

    assert report.duplicate_row_count == 1

def test_enforce_confirmed_schema():

    df = pd.DataFrame({
        "quantity": ["10", "20", "30"],
        "revenue": ["100.5", "200.5", "300.5"],
        "category": ["A", "B", "C"]
    })

    specs = [
        val.ConfirmedColumnSpec(
            column_name="quantity",
            confirmed_type=val.InferredType.INTEGER,
            confirmed_role=val.SemanticRole.DRIVER
        ),
        val.ConfirmedColumnSpec(
            column_name="revenue",
            confirmed_type=val.InferredType.FLOAT,
            confirmed_role=val.SemanticRole.TARGET_METRIC
        ),
        val.ConfirmedColumnSpec(
            column_name="category",
            confirmed_type=val.InferredType.STRING,
            confirmed_role=val.SemanticRole.DIMENSION
        )
    ]

    validated, errors = val.enforce_confirmed_schema(df, specs)

    assert str(validated["quantity"].dtype) == "Int64"
    assert validated["revenue"].dtype == "float64"
    assert validated["category"].tolist() == ["A", "B", "C"]

    assert errors == []


def test_enforce_schema_invalid_numeric():

    df = pd.DataFrame({
        "quantity": ["10", "invalid", "30"]
    })

    specs = [
        val.ConfirmedColumnSpec(
            column_name="quantity",
            confirmed_type=val.InferredType.INTEGER,
            confirmed_role=val.SemanticRole.DRIVER,
            drop_invalid_rows=True
        )
    ]

    validated, errors = val.enforce_confirmed_schema(df, specs)

    assert len(validated) == 2
    assert len(errors) == 1
    assert errors[0]["column"] == "quantity"
    assert errors[0]["value"] == "invalid"

