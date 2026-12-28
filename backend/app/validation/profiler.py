"""Data profiling and quality validation.

Uses Polars lazy scans where possible so large observation CSVs remain tractable.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import polars as pl

from app.clinical.constants import HBA1C_LOINC, SUPPORTED_HBA1C_UNITS
from app.ingestion.schema_map import DATASET_SCHEMAS


def _parseable_date_expr(col: str) -> pl.Expr:
    """Synthea/coherent dates are ISO date or datetime — take YYYY-MM-DD prefix.

    Polars 1.x+ requires an explicit format for str.to_date(); auto-infer raises
    "could not find an appropriate format to parse dates".
    """
    text = pl.col(col).cast(pl.Utf8).str.strip_chars()
    # Handle YYYY-MM-DD and YYYY-MM-DDTHH:MM:SS(.sss)(Z)
    return text.str.slice(0, 10).str.to_date("%Y-%m-%d", strict=False)


def profile_dataset(
    path: Path,
    dataset_type: str,
    patients_path: Path | None = None,
) -> dict[str, Any]:
    schema = DATASET_SCHEMAS.get(dataset_type, {})
    # ignore_errors: some official CSVs have ragged / quoted edge rows
    lazy = pl.scan_csv(path, infer_schema_length=10000, ignore_errors=True, low_memory=True)
    total = int(lazy.select(pl.len()).collect().item())

    # Materialize a bounded sample for column-level null/empty stats + preview
    sample_n = min(total, 20_000) if total else 0
    sample = (
        pl.read_csv(
            path,
            n_rows=sample_n or 1,
            infer_schema_length=10000,
            ignore_errors=True,
            low_memory=True,
        )
        if total
        else pl.DataFrame()
    )
    preview_df = sample.head(10) if total else pl.DataFrame()

    missing: dict[str, Any] = {}
    for col in sample.columns if total else []:
        nulls = int(sample[col].null_count())
        empty = 0
        if sample[col].dtype == pl.Utf8:
            empty = int(sample.filter(pl.col(col).str.strip_chars() == "").height)
        denom = sample.height or 1
        missing[col] = {
            "null_count": nulls,
            "empty_count": empty,
            "missing_pct": round(((nulls + empty) / denom) * 100, 2),
            "note": "estimated_from_sample" if total > sample_n else "exact",
            "sample_rows": sample.height,
        }

    # Exact duplicate count on full file can be expensive; use sample for large sets
    if total <= 100_000 and total > 0:
        full = pl.read_csv(path, infer_schema_length=10000, ignore_errors=True, low_memory=True)
        duplicates = {"exact_duplicate_rows": int(full.height - full.unique().height), "scope": "full"}
        del full
    else:
        duplicates = {
            "exact_duplicate_rows": int(sample.height - sample.unique().height) if total else 0,
            "scope": "sample",
            "sample_rows": sample.height,
        }

    invalid_dates: dict[str, Any] = {}
    for col in schema.get("date_columns", []):
        if col not in (sample.columns if total else []):
            continue
        # Exact invalid date count via lazy scan (explicit ISO date format)
        bad = (
            lazy.filter(
                pl.col(col).is_not_null()
                & (pl.col(col).cast(pl.Utf8).str.strip_chars() != "")
                & _parseable_date_expr(col).is_null()
            )
            .select(pl.len())
            .collect()
            .item()
        )
        invalid_dates[col] = {"invalid_count": int(bad)}

    invalid_references: dict[str, Any] = {"broken_patient_refs": 0}
    if patients_path and patients_path.exists() and dataset_type != "patients":
        id_col = schema.get("id_column", "PATIENT")
        patient_ids = (
            pl.scan_csv(patients_path, infer_schema_length=10000, ignore_errors=True, low_memory=True)
            .select(pl.col("Id").cast(pl.Utf8).alias("pid"))
            .unique()
        )
        broken = (
            lazy.select(pl.col(id_col).cast(pl.Utf8).alias("pid"))
            .join(patient_ids, on="pid", how="anti")
            .select(pl.len())
            .collect()
            .item()
        )
        invalid_references["broken_patient_refs"] = int(broken)

    unit_issues: dict[str, Any] = {"incompatible_hba1c_units": 0}
    if dataset_type == "observations":
        supported = list({u.lower() for u in SUPPORTED_HBA1C_UNITS})
        bad_units = (
            lazy.filter(pl.col("CODE").cast(pl.Utf8) == HBA1C_LOINC)
            .filter(
                ~pl.col("UNITS")
                .cast(pl.Utf8)
                .str.strip_chars()
                .str.to_lowercase()
                .is_in(supported)
            )
            .select(pl.len())
            .collect()
            .item()
        )
        unit_issues["incompatible_hba1c_units"] = int(bad_units)

    column_profile = []
    for col in sample.columns if total else []:
        series = sample[col]
        column_profile.append(
            {
                "name": col,
                "dtype": str(series.dtype),
                "null_count": int(series.null_count()),
                "approx_unique": int(series.n_unique()),
            }
        )

    error_count = (
        sum(v.get("invalid_count", 0) for v in invalid_dates.values())
        + invalid_references.get("broken_patient_refs", 0)
        + unit_issues.get("incompatible_hba1c_units", 0)
    )
    warning_count = duplicates.get("exact_duplicate_rows", 0)

    return {
        "dataset_type": dataset_type,
        "record_count": total,
        "column_count": len(column_profile),
        "missing_values": missing,
        "duplicates": duplicates,
        "invalid_dates": invalid_dates,
        "invalid_references": invalid_references,
        "unit_issues": unit_issues,
        "column_profile": column_profile,
        "summary": {
            "status": (
                "failed"
                if error_count > 0 and total == 0
                else ("warning" if error_count or warning_count else "passed")
            ),
            "error_count": error_count,
            "warning_count": warning_count,
        },
        "preview": preview_df.to_dicts() if total else [],
    }
