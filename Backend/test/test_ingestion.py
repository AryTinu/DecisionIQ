import pytest
import pandas as pd
from settings import settings
from preprocessing.ingestion import ingest_from_file

def test_ingestion_from_local_file() :
    sample_file = settings.DATA_DIR / "sales.csv"
    assert sample_file.exists() , f"Test file not found {sample_file}"

    df = ingest_from_file(sample_file) 
    assert isinstance(df, pd.DataFrame)
    assert not df.empty 

def test_ingest_from_bytes_with_explicit_format():
    raw_csv = b"a,b\n1,2\n3,4\n"
    df = ingest_from_file(raw_csv, file_format="csv")

    assert list(df.columns) == ["a", "b"]
    assert len(df) == 2


def test_ingest_anonymous_bytes_without_format_raises():
    with pytest.raises(ValueError, match="file_format"):
        ingest_from_file(b"a,b\n1,2\n")

def test_ingest_unsupported_format_raises():
    with pytest.raises(ValueError, match="Unsupported file format"):
        ingest_from_file(b"{}", file_format="json")


# add test for the aws sql when application is in mind 
