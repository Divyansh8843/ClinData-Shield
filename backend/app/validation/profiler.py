"""Data profiling and quality validation.

Uses bounded DuckDB streaming scans (`memory_limit='96MB'`, single thread,
`preserve_insertion_order=false`) so 200+ MB observation CSVs fit easily inside
512 MB free-tier hosts without OOM kills.
"""

from __future__ import annotations

import gc
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from app.clinical.constants import HBA1C_LOINC, SUPPORTED_HBA1C_UNITS
from app.ingestion.schema_map import DATASET_SCHEMAS


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace("'", "''")


def profile_dataset(
    path: Path,
    dataset_type: str,
    patients_path: Path | None = None,
) -> dict[str, Any]:
    schema = DATASET_SCHEMAS.get(dataset_type, {})
    escaped_path = _sql_path(path)

    # Single-pass streaming stats via DuckDB (tiny RAM footprint on large CSVs)
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='128MB'; SET threads=1; SET preserve_insertion_order=false;")
        con.execute(
            f"CREATE TEMP VIEW src AS SELECT * FROM read_csv_auto('{escaped_path}', "
            "all_varchar=true, ignore_errors=true, sample_size=2000);"
        )
        total = int(con.execute("SELECT COUNT(*) FROM src").fetchone()[0])
        src_cols = [row[0] for row in con.execute("SELECT * FROM src LIMIT 0").description]

        invalid_dates: dict[str, Any] = {}
        for col in schema.get("date_columns", []):
            if col not in src_cols:
                continue
            bad = con.execute(
                f"""
                SELECT COUNT(*) FROM src
                WHERE "{col}" IS NOT NULL
                  AND trim(CAST("{col}" AS VARCHAR)) != ''
                  AND try_strptime(substr(trim(CAST("{col}" AS VARCHAR)), 1, 10), '%Y-%m-%d') IS NULL
                """
            ).fetchone()[0]
            invalid_dates[col] = {"invalid_count": int(bad)}

        invalid_references: dict[str, Any] = {"broken_patient_refs": 0}
        if patients_path and patients_path.exists() and dataset_type != "patients" and total > 0:
            id_col = schema.get("id_column", "PATIENT")
            if id_col in src_cols:
                escaped_pat = _sql_path(patients_path)
                con.execute(
                    f"CREATE TEMP VIEW pat AS SELECT DISTINCT CAST(\"Id\" AS VARCHAR) AS pid "
                    f"FROM read_csv_auto('{escaped_pat}', all_varchar=true, ignore_errors=true, sample_size=2000);"
                )
                broken = con.execute(
                    f"""
                    SELECT COUNT(*) FROM src
                    LEFT JOIN pat ON CAST(src."{id_col}" AS VARCHAR) = pat.pid
                    WHERE pat.pid IS NULL
                    """
                ).fetchone()[0]
                invalid_references["broken_patient_refs"] = int(broken)

        unit_issues: dict[str, Any] = {"incompatible_hba1c_units": 0}
        if dataset_type == "observations" and "CODE" in src_cols and "UNITS" in src_cols and total > 0:
            supported_sql = ", ".join(
                "'" + u.lower().replace("'", "''") + "'" for u in sorted({u.lower() for u in SUPPORTED_HBA1C_UNITS})
            )
            bad_units = con.execute(
                f"""
                SELECT COUNT(*) FROM src
                WHERE CAST("CODE" AS VARCHAR) = '{HBA1C_LOINC}'
                  AND lower(trim(COALESCE(CAST("UNITS" AS VARCHAR), ''))) NOT IN ({supported_sql})
                """
            ).fetchone()[0]
            unit_issues["incompatible_hba1c_units"] = int(bad_units)
    finally:
        con.close()

    # Materialize a small bounded sample for column-level missingness, schema profile, and 10-row preview
    sample_n = min(total, 10_000) if total else 0
    sample = (
        pl.read_csv(
            path,
            n_rows=sample_n or 1,
            infer_schema_length=2000,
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

    # Exact duplicate count on small datasets; bounded sample on large datasets
    if 0 < total <= 50_000:
        full = pl.read_csv(path, infer_schema_length=2000, ignore_errors=True, low_memory=True)
        duplicates = {"exact_duplicate_rows": int(full.height - full.unique().height), "scope": "full"}
        del full
    else:
        duplicates = {
            "exact_duplicate_rows": int(sample.height - sample.unique().height) if total else 0,
            "scope": "sample",
            "sample_rows": sample.height,
        }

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

    preview_dicts = preview_df.to_dicts() if total else []
    del sample, preview_df
    gc.collect()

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
        "preview": preview_dicts,
    }
