"""Dataset ingestion helpers using Polars."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from app.ingestion.schema_map import detect_dataset_type, validate_required_columns


def file_fingerprint(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv_lazy(path: Path) -> pl.LazyFrame:
    return pl.scan_csv(path, infer_schema_length=10000, ignore_errors=False)


def read_csv(path: Path, n_rows: int | None = None) -> pl.DataFrame:
    if n_rows is not None:
        return pl.read_csv(path, n_rows=n_rows, infer_schema_length=10000)
    return pl.read_csv(path, infer_schema_length=10000)


def save_upload(upload_bytes: bytes, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(upload_bytes)
    return destination


def copy_sample_dataset(sample_path: Path, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sample_path, destination)
    return destination


def inspect_csv(path: Path) -> dict[str, Any]:
    preview = pl.read_csv(path, n_rows=10, infer_schema_length=2000, ignore_errors=True, low_memory=True)
    columns = preview.columns
    # Count rows with bounded DuckDB streaming (tiny RAM even on 200+ MB CSVs)
    escaped = str(path.resolve()).replace("\\", "/").replace("'", "''")
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='128MB'; SET threads=1; SET preserve_insertion_order=false;")
        row_count = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_csv_auto('{escaped}', all_varchar=true, ignore_errors=true, sample_size=2000)"
            ).fetchone()[0]
        )
    finally:
        con.close()
    dataset_type = detect_dataset_type(path.name, columns)
    schema_errors = (
        validate_required_columns(dataset_type, columns) if dataset_type else ["Unable to detect dataset type"]
    )
    return {
        "filename": path.name,
        "dataset_type": dataset_type,
        "columns": columns,
        "record_count": int(row_count),
        "file_size_bytes": path.stat().st_size,
        "fingerprint": file_fingerprint(path),
        "schema_errors": schema_errors,
        "preview": preview.head(10).to_dicts(),
    }


def write_parquet(df: pl.DataFrame, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(destination)
    return destination
