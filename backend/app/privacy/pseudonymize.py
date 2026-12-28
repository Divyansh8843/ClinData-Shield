"""Consistent pseudonymization of patient identifiers.

IMPORTANT: Pseudonymization is NOT anonymization. Re-identification risk remains
if the secret key or linkage materials are compromised.
"""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

import polars as pl

from app.config import get_settings


def pseudonymize_value(value: str, key: str | None = None) -> str:
    secret = (key or get_settings().pseudonymization_key).encode("utf-8")
    digest = hmac.new(secret, str(value).encode("utf-8"), hashlib.sha256).hexdigest()
    return f"PSEUDO_{digest[:16]}"


def pseudonymize_dataframe(df: pl.DataFrame, columns: list[str], key: str | None = None) -> pl.DataFrame:
    """Pseudonymize ID columns via unique-value join (efficient on large tables)."""
    out = df
    for col in columns:
        if col not in out.columns:
            continue
        series = out.get_column(col).cast(pl.Utf8)
        uniques = [u for u in series.unique().to_list() if u is not None and str(u).strip() != ""]
        if not uniques:
            continue
        mapping = pl.DataFrame(
            {
                "_orig": uniques,
                "_pseudo": [pseudonymize_value(str(u), key) for u in uniques],
            }
        )
        out = (
            out.with_columns(pl.col(col).cast(pl.Utf8).alias("_orig"))
            .join(mapping, on="_orig", how="left")
            .with_columns(pl.col("_pseudo").alias(col))
            .drop(["_orig", "_pseudo"])
        )
    return out


def pseudonymize_file(
    source: Path,
    destination: Path,
    dataset_type: str,
    key: str | None = None,
) -> Path:
    df = pl.read_csv(source, infer_schema_length=10000, ignore_errors=True)
    id_cols = {
        "patients": ["Id"],
        "conditions": ["PATIENT"],
        "medications": ["PATIENT"],
        "observations": ["PATIENT"],
    }.get(dataset_type, [])
    drop_cols = [
        c
        for c in ["SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "MAIDEN", "ADDRESS"]
        if c in df.columns
    ]
    if drop_cols:
        df = df.drop(drop_cols)
    df = pseudonymize_dataframe(df, id_cols, key)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.suffix.lower() == ".parquet":
        df.write_parquet(destination)
    else:
        df.write_csv(destination)
    return destination
