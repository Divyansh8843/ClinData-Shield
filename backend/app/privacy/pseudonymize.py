"""Consistent pseudonymization of patient identifiers.

IMPORTANT: Pseudonymization is NOT anonymization. Re-identification risk remains
if the secret key or linkage materials are compromised.
"""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

import polars as pl
import pyarrow as pa
import pyarrow.csv as pa_csv
import pyarrow.parquet as pq

from app.config import get_settings


def pseudonymize_value(value: str, key: str | None = None) -> str:
    secret = (key or get_settings().pseudonymization_key).encode("utf-8")
    digest = hmac.new(secret, str(value).encode("utf-8"), hashlib.sha256).hexdigest()
    return f"PSEUDO_{digest[:16]}"


def pseudonymize_dataframe(
    df: pl.DataFrame,
    columns: list[str],
    key: str | None = None,
    cache: dict[str, str] | None = None,
) -> pl.DataFrame:
    """Pseudonymize ID columns via unique-value join (efficient on large tables)."""
    out = df
    for col in columns:
        if col not in out.columns:
            continue
        series = out.get_column(col).cast(pl.Utf8)
        uniques = [u for u in series.unique().to_list() if u is not None and str(u).strip() != ""]
        if not uniques:
            continue
        if cache is not None:
            for u in uniques:
                su = str(u)
                if su not in cache:
                    cache[su] = pseudonymize_value(su, key)
            pseudo_vals = [cache[str(u)] for u in uniques]
        else:
            pseudo_vals = [pseudonymize_value(str(u), key) for u in uniques]
        mapping = pl.DataFrame({"_orig": uniques, "_pseudo": pseudo_vals})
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
    """Stream-pseudonymize CSV to Parquet or CSV in bounded batches (low RAM)."""
    id_cols = {
        "patients": ["Id"],
        "conditions": ["PATIENT"],
        "medications": ["PATIENT"],
        "observations": ["PATIENT"],
    }.get(dataset_type, [])
    pii_cols = {"SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "MAIDEN", "ADDRESS"}

    destination.parent.mkdir(parents=True, exist_ok=True)
    id_cache: dict[str, str] = {}

    if destination.suffix.lower() == ".parquet":
        # Read header once so every streamed batch shares an identical all-string Arrow schema
        header = pl.read_csv(source, n_rows=0, infer_schema_length=0, ignore_errors=True).columns
        if not header:
            pl.DataFrame().write_parquet(destination)
            return destination

        col_types = {c: pa.string() for c in header}
        read_opts = pa_csv.ReadOptions(block_size=8 * 1024 * 1024)
        parse_opts = pa_csv.ParseOptions(invalid_row_handler=lambda _row: "skip")
        convert_opts = pa_csv.ConvertOptions(
            strings_can_be_null=True,
            column_types=col_types,
            include_columns=header,
        )

        writer: pq.ParquetWriter | None = None
        try:
            reader = pa_csv.open_csv(
                source,
                read_options=read_opts,
                parse_options=parse_opts,
                convert_options=convert_opts,
            )
            for record_batch in reader:
                if record_batch.num_rows == 0:
                    continue
                batch = pl.from_arrow(record_batch)
                if not isinstance(batch, pl.DataFrame):
                    batch = pl.DataFrame()
                drop_cols = [c for c in batch.columns if c in pii_cols]
                if drop_cols:
                    batch = batch.drop(drop_cols)
                batch = pseudonymize_dataframe(batch, id_cols, key, cache=id_cache)
                table = batch.to_arrow()
                if writer is None:
                    writer = pq.ParquetWriter(
                        destination,
                        table.schema,
                        compression="snappy",
                    )
                writer.write_table(table)
            if writer is None:
                empty_df = pl.read_csv(source, n_rows=0, infer_schema_length=0, ignore_errors=True)
                drop_cols = [c for c in empty_df.columns if c in pii_cols]
                if drop_cols:
                    empty_df = empty_df.drop(drop_cols)
                empty_df.write_parquet(destination)
        finally:
            if writer is not None:
                writer.close()
        return destination

    df = pl.read_csv(source, infer_schema_length=0, ignore_errors=True, low_memory=True)
    drop_cols = [c for c in df.columns if c in pii_cols]
    if drop_cols:
        df = df.drop(drop_cols)
    df = pseudonymize_dataframe(df, id_cols, key, cache=id_cache)
    df.write_csv(destination)
    return destination
