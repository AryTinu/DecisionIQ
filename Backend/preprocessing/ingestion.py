import pandas as pd
import io
import fsspec
from typing import Union, Optional, BinaryIO
from pathlib import Path

FileSource = Union[
    str , Path , bytes, BinaryIO
]

SUPPORTED_SPREADSHEET_EXTENSIONS = {
    # Modern & legacy Excel
    ".xlsx", ".xls", ".xlsm", ".xlsb",
    # Delimited plain text
    ".csv", ".tsv",
    # OpenDocument format dropped ".ods"
}

def ingest_from_file(
    source : FileSource ,
    file_format : Optional[str] = None ,
    storage_options : Optional[dict] = None, 
    **kwargs 
) -> pd.DataFrame :
    """
    Ingests tabular data directly into memory from a local path, 
    cloud bucket URI (s3://, gs://, abfs://), or an in-memory byte stream.
    Zero local disk usage.

    :param source: Cloud URI, file path, file-like object, or raw bytes.
    :param file_format: Explicit extension ('csv', 'parquet', 'xlsx'). Inferred if omitted.
    :param storage_options: Cloud credentials/parameters (e.g. AWS S3 keys, endpoint_url).
    :param kwargs: Additional arguments passed to the underlying Pandas reader.
    """

    storage_options = storage_options or {}
    stream_or_path = source
    

    if isinstance(source, bytes) :
        stream_or_path = io.BytesIO(source)

    if file_format is None:
        if isinstance(source, (str, Path)):
            suffix = Path(str(source).split("?")[0]).suffix.lower().lstrip(".")
            file_format = suffix
        elif hasattr(source, "name"):
            # Handles files from frameworks like FastAPI (UploadFile.filename) or open()
            file_format = Path(getattr(source, "name")).suffix.lower().lstrip(".")
        else:
            raise ValueError("Cannot infer file format from an anonymous byte stream. Specify `file_format=` explicitly.")

    file_format = file_format.lower().lstrip(".")

    if isinstance(source, (str, Path)) and "://" in str(source):
        # Open virtual stream over the network
        stream_or_path = fsspec.open(str(source), mode="rb", **storage_options).open()

    try :

        match file_format :
            case "csv" | "tsv" | "txt" :
                delimiter = "\t" if file_format == "tsv" else kwargs.pop("sep", ",")
                return pd.read_csv(
                    stream_or_path ,
                    sep = delimiter,
                    engine="pyarrow", 
                    dtype_backend="pyarrow",
                    **kwargs
                ) 
            case "xlsx" | "xls" | "xlsm" | "xlsb" :
                return pd.read_excel(stream_or_path, **kwargs)
            case _:
                raise ValueError(f"Unsupported file format: .{file_format}")

    finally :
        if hasattr(stream_or_path, "close") and stream_or_path is not source:
            stream_or_path.close()