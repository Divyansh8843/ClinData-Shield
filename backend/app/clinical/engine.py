"""Deterministic DuckDB/Polars clinical cohort calculation engine.

All patient counts are produced here. The AI layer must never invent counts.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from app.clinical.constants import (
    COMPARISON_OPERATOR,
    COUNTING_METHOD,
    DATE_RULE,
    HBA1C_LOINC,
    HBA1C_THRESHOLD_PERCENT,
    IFCC_TO_NGSP_INTERCEPT,
    IFCC_TO_NGSP_SLOPE,
    METFORMIN_RXNORM_CODES,
    MINIMUM_AGE,
    QUERY_DESCRIPTION,
    QUERY_NAME,
    QUERY_VERSION,
    T2D_SNOMED,
)


def _file_fingerprint(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _normalize_hba1c_expr() -> str:
    """SQL expression that normalizes supported HbA1c units to NGSP percent."""
    codes = ", ".join(f"'{c}'" for c in sorted(METFORMIN_RXNORM_CODES))
    _ = codes  # kept for documentation parity with metformin filter
    return f"""
        CASE
            WHEN lower(trim(coalesce(UNITS, ''))) IN ('%', 'percent', 'pct') THEN TRY_CAST(VALUE AS DOUBLE)
            WHEN lower(trim(coalesce(UNITS, ''))) IN ('mmol/mol', 'mmol/mol hb')
                THEN (TRY_CAST(VALUE AS DOUBLE) * {IFCC_TO_NGSP_SLOPE}) + {IFCC_TO_NGSP_INTERCEPT}
            ELSE NULL
        END
    """


class ClinicalEngine:
    """Execute the approved metformin / HbA1c research query."""

    def __init__(self, data_dir: Path | str | None = None):
        self.data_dir = Path(data_dir) if data_dir else None

    def run_metformin_hba1c_query(
        self,
        patients_path: Path | str,
        conditions_path: Path | str,
        medications_path: Path | str,
        observations_path: Path | str,
        *,
        is_demo_data: bool = False,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        run_id = str(uuid.uuid4())

        patients_path = Path(patients_path)
        conditions_path = Path(conditions_path)
        medications_path = Path(medications_path)
        observations_path = Path(observations_path)

        for p in (patients_path, conditions_path, medications_path, observations_path):
            if not p.exists():
                raise FileNotFoundError(f"Dataset file not found: {p}")

        fingerprints = {
            "patients": _file_fingerprint(patients_path),
            "conditions": _file_fingerprint(conditions_path),
            "medications": _file_fingerprint(medications_path),
            "observations": _file_fingerprint(observations_path),
        }

        con = duckdb.connect()
        try:
            con.execute("SET memory_limit='256MB'; SET threads=1; SET preserve_insertion_order=false;")
            self._register_tables(
                con, patients_path, conditions_path, medications_path, observations_path
            )
            metrics = self._execute_cohort_sql(con)
            warnings = self._collect_warnings(con)
        finally:
            con.close()

        duration_ms = int((time.perf_counter() - started) * 1000)

        return {
            "run_id": run_id,
            "query_version": QUERY_VERSION,
            "query_name": QUERY_NAME,
            "query_description": QUERY_DESCRIPTION,
            "cohort_count": int(metrics["cohort_count"]),
            "total_patients_evaluated": int(metrics["total_patients"]),
            "funnel": metrics["funnel"],
            "exclusions": metrics["exclusions"],
            "data_quality_warnings": warnings,
            "rules": {
                "diagnosis_code": T2D_SNOMED,
                "medication": "metformin",
                "minimum_age": MINIMUM_AGE,
                "observation_code": HBA1C_LOINC,
                "threshold": HBA1C_THRESHOLD_PERCENT,
                "comparison_operator": COMPARISON_OPERATOR,
                "date_rule": DATE_RULE,
                "counting_method": COUNTING_METHOD,
            },
            "dataset_fingerprints": fingerprints,
            "execution_duration_ms": duration_ms,
            "is_demo_data": is_demo_data,
            "result_source": "clinical_engine",
        }

    def _register_tables(
        self,
        con: duckdb.DuckDBPyConnection,
        patients_path: Path,
        conditions_path: Path,
        medications_path: Path,
        observations_path: Path,
    ) -> None:
        """Create streaming DuckDB views directly over Parquet/CSV (low memory)."""

        def register_view(view_name: str, path: Path, mapping: dict[str, list[str]]) -> None:
            escaped = str(path.resolve()).replace("\\", "/").replace("'", "''")
            if path.suffix.lower() == ".parquet":
                source_sql = f"read_parquet('{escaped}')"
            else:
                source_sql = f"read_csv_auto('{escaped}', ignore_errors=true, sample_size=10000)"

            cols = [row[0] for row in con.execute(f"SELECT * FROM {source_sql} LIMIT 0").description]
            cols_lower = {c.lower(): c for c in cols}
            select_parts: list[str] = []
            used_canonical: set[str] = set()

            for canonical, aliases in mapping.items():
                if canonical in cols:
                    select_parts.append(f'"{canonical}" AS "{canonical}"')
                    used_canonical.add(canonical)
                    continue
                matched = None
                for alias in aliases:
                    if alias in cols:
                        matched = alias
                        break
                    if alias.lower() in cols_lower:
                        matched = cols_lower[alias.lower()]
                        break
                if matched:
                    select_parts.append(f'"{matched}" AS "{canonical}"')
                    used_canonical.add(canonical)

            # Ensure all remaining columns are still available
            already_aliased = set()
            for part in select_parts:
                src_col = part.split('"')[1]
                already_aliased.add(src_col)
            for c in cols:
                if c not in already_aliased and c not in used_canonical:
                    select_parts.append(f'"{c}"')

            projection = ", ".join(select_parts) if select_parts else "*"
            con.execute(f"CREATE OR REPLACE TEMP VIEW {view_name} AS SELECT {projection} FROM {source_sql}")

        register_view(
            "patients_raw",
            patients_path,
            {
                "Id": ["Id", "ID", "PATIENT_ID", "id"],
                "BIRTHDATE": ["BIRTHDATE", "BIRTH_DATE", "birthdate"],
            },
        )
        register_view(
            "conditions_raw",
            conditions_path,
            {
                "PATIENT": ["PATIENT", "PATIENT_ID", "patient"],
                "CODE": ["CODE", "code"],
                "DESCRIPTION": ["DESCRIPTION", "description"],
                "START": ["START", "START_DATE", "start"],
            },
        )
        register_view(
            "medications_raw",
            medications_path,
            {
                "PATIENT": ["PATIENT", "PATIENT_ID", "patient"],
                "CODE": ["CODE", "code"],
                "DESCRIPTION": ["DESCRIPTION", "description"],
                "START": ["START", "START_DATE", "start"],
            },
        )
        register_view(
            "observations_raw",
            observations_path,
            {
                "PATIENT": ["PATIENT", "PATIENT_ID", "patient"],
                "CODE": ["CODE", "code"],
                "DESCRIPTION": ["DESCRIPTION", "description"],
                "DATE": ["DATE", "OBSERVATION_DATE", "date"],
                "VALUE": ["VALUE", "value"],
                "UNITS": ["UNITS", "UNIT", "units"],
            },
        )

    @staticmethod
    def _ensure_columns(df: pl.DataFrame, mapping: dict[str, list[str]]) -> pl.DataFrame:
        cols = {c.lower(): c for c in df.columns}
        rename: dict[str, str] = {}
        for canonical, aliases in mapping.items():
            if canonical in df.columns:
                continue
            for alias in aliases:
                if alias in df.columns:
                    rename[alias] = canonical
                    break
                if alias.lower() in cols:
                    rename[cols[alias.lower()]] = canonical
                    break
        if rename:
            df = df.rename(rename)
        return df

    def _execute_cohort_sql(self, con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
        metformin_codes = ", ".join(f"'{c}'" for c in sorted(METFORMIN_RXNORM_CODES))
        hba1c_norm = _normalize_hba1c_expr()

        con.execute(
            f"""
            CREATE OR REPLACE TEMP VIEW patients_n AS
            SELECT
                CAST(Id AS VARCHAR) AS patient_id,
                TRY_CAST(BIRTHDATE AS DATE) AS birth_date
            FROM patients_raw;

            CREATE OR REPLACE TEMP VIEW t2d_patients AS
            SELECT DISTINCT CAST(PATIENT AS VARCHAR) AS patient_id
            FROM conditions_raw
            WHERE CAST(CODE AS VARCHAR) = '{T2D_SNOMED}';

            CREATE OR REPLACE TEMP VIEW metformin_starts AS
            SELECT
                CAST(PATIENT AS VARCHAR) AS patient_id,
                TRY_CAST(START AS DATE) AS metformin_start
            FROM medications_raw
            WHERE (
                lower(coalesce(DESCRIPTION, '')) LIKE '%metformin%'
                OR CAST(CODE AS VARCHAR) IN ({metformin_codes})
            )
            AND TRY_CAST(START AS DATE) IS NOT NULL;

            CREATE OR REPLACE TEMP VIEW first_metformin AS
            SELECT patient_id, MIN(metformin_start) AS first_metformin_date
            FROM metformin_starts
            GROUP BY patient_id;

            CREATE OR REPLACE TEMP VIEW age_at_start AS
            SELECT
                f.patient_id,
                f.first_metformin_date,
                p.birth_date,
                CASE
                    WHEN p.birth_date IS NULL OR f.first_metformin_date IS NULL THEN NULL
                    ELSE date_diff('year', p.birth_date, f.first_metformin_date)
                        - CASE
                            WHEN make_date(
                                year(f.first_metformin_date),
                                month(p.birth_date),
                                least(day(p.birth_date),
                                      day(last_day(make_date(year(f.first_metformin_date), month(p.birth_date), 1))))
                            ) > f.first_metformin_date
                            THEN 1 ELSE 0
                          END
                END AS age_at_first_metformin
            FROM first_metformin f
            LEFT JOIN patients_n p ON p.patient_id = f.patient_id;

            CREATE OR REPLACE TEMP VIEW eligible_adults AS
            SELECT *
            FROM age_at_start
            WHERE age_at_first_metformin IS NOT NULL
              AND age_at_first_metformin >= {MINIMUM_AGE};

            CREATE OR REPLACE TEMP VIEW hba1c_obs AS
            SELECT
                CAST(PATIENT AS VARCHAR) AS patient_id,
                TRY_CAST(DATE AS DATE) AS obs_date,
                TRY_CAST(VALUE AS DOUBLE) AS raw_value,
                UNITS AS units,
                ({hba1c_norm}) AS hba1c_percent
            FROM observations_raw
            WHERE CAST(CODE AS VARCHAR) = '{HBA1C_LOINC}';

            CREATE OR REPLACE TEMP VIEW qualifying_hba1c AS
            SELECT DISTINCT e.patient_id
            FROM eligible_adults e
            INNER JOIN hba1c_obs o ON o.patient_id = e.patient_id
            WHERE o.hba1c_percent IS NOT NULL
              AND o.hba1c_percent > {HBA1C_THRESHOLD_PERCENT}
              AND o.obs_date IS NOT NULL
              AND o.obs_date > e.first_metformin_date;

            CREATE OR REPLACE TEMP VIEW final_cohort AS
            SELECT DISTINCT q.patient_id
            FROM qualifying_hba1c q
            INNER JOIN t2d_patients t ON t.patient_id = q.patient_id;
            """
        )

        total_patients = con.execute("SELECT COUNT(*) FROM patients_n").fetchone()[0]
        with_t2d = con.execute("SELECT COUNT(*) FROM t2d_patients").fetchone()[0]
        with_metformin = con.execute("SELECT COUNT(*) FROM first_metformin").fetchone()[0]
        t2d_and_metformin = con.execute(
            """
            SELECT COUNT(*) FROM first_metformin f
            INNER JOIN t2d_patients t ON t.patient_id = f.patient_id
            """
        ).fetchone()[0]
        adults = con.execute(
            """
            SELECT COUNT(*) FROM eligible_adults e
            INNER JOIN t2d_patients t ON t.patient_id = e.patient_id
            """
        ).fetchone()[0]
        cohort_count = con.execute("SELECT COUNT(*) FROM final_cohort").fetchone()[0]

        missing_birth = con.execute(
            """
            SELECT COUNT(*) FROM first_metformin f
            INNER JOIN t2d_patients t ON t.patient_id = f.patient_id
            LEFT JOIN patients_n p ON p.patient_id = f.patient_id
            WHERE p.birth_date IS NULL
            """
        ).fetchone()[0]

        under_18 = con.execute(
            """
            SELECT COUNT(*) FROM age_at_start a
            INNER JOIN t2d_patients t ON t.patient_id = a.patient_id
            WHERE a.age_at_first_metformin IS NOT NULL
              AND a.age_at_first_metformin < {MINIMUM_AGE}
            """.format(MINIMUM_AGE=MINIMUM_AGE)
        ).fetchone()[0]

        no_qualifying_hba1c = adults - cohort_count

        invalid_units = con.execute(
            f"""
            SELECT COUNT(*) FROM observations_raw
            WHERE CAST(CODE AS VARCHAR) = '{HBA1C_LOINC}'
              AND ({hba1c_norm}) IS NULL
              AND TRY_CAST(VALUE AS DOUBLE) IS NOT NULL
            """
        ).fetchone()[0]

        broken_refs = con.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT CAST(PATIENT AS VARCHAR) AS patient_id FROM conditions_raw
                UNION ALL
                SELECT CAST(PATIENT AS VARCHAR) FROM medications_raw
                UNION ALL
                SELECT CAST(PATIENT AS VARCHAR) FROM observations_raw
            ) x
            LEFT JOIN patients_n p ON p.patient_id = x.patient_id
            WHERE p.patient_id IS NULL
            """
        ).fetchone()[0]

        return {
            "cohort_count": cohort_count,
            "total_patients": total_patients,
            "funnel": [
                {"step": "total_patients", "label": "Total patients evaluated", "count": total_patients},
                {"step": "t2d_diagnosis", "label": f"Type 2 diabetes (SNOMED {T2D_SNOMED})", "count": with_t2d},
                {"step": "metformin_start", "label": "Has valid metformin start date", "count": with_metformin},
                {"step": "t2d_and_metformin", "label": "T2D with metformin start", "count": t2d_and_metformin},
                {"step": "age_eligible", "label": f"Age ≥ {MINIMUM_AGE} at first metformin", "count": adults},
                {
                    "step": "elevated_hba1c_after",
                    "label": f"HbA1c > {HBA1C_THRESHOLD_PERCENT}% after first metformin",
                    "count": cohort_count,
                },
            ],
            "exclusions": [
                {
                    "reason": "missing_birthdate",
                    "label": "Missing birth date among T2D metformin patients",
                    "count": missing_birth,
                },
                {
                    "reason": "under_18_at_first_metformin",
                    "label": "Under 18 at first metformin start",
                    "count": under_18,
                },
                {
                    "reason": "no_qualifying_hba1c",
                    "label": "No qualifying HbA1c after first metformin",
                    "count": max(no_qualifying_hba1c, 0),
                },
                {
                    "reason": "incompatible_hba1c_units",
                    "label": "HbA1c observations with incompatible/unknown units",
                    "count": invalid_units,
                },
                {
                    "reason": "invalid_patient_references",
                    "label": "Records referencing unknown patients",
                    "count": broken_refs,
                },
            ],
        }

    def _collect_warnings(self, con: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
        warnings: list[dict[str, Any]] = []
        missing_birth = con.execute(
            "SELECT COUNT(*) FROM patients_n WHERE birth_date IS NULL"
        ).fetchone()[0]
        if missing_birth:
            warnings.append(
                {
                    "code": "missing_birthdate",
                    "severity": "warning",
                    "message": f"{missing_birth} patients missing birth dates",
                    "count": missing_birth,
                }
            )

        invalid_dates = con.execute(
            """
            SELECT COUNT(*) FROM medications_raw
            WHERE START IS NOT NULL AND TRY_CAST(START AS DATE) IS NULL
            """
        ).fetchone()[0]
        if invalid_dates:
            warnings.append(
                {
                    "code": "invalid_medication_dates",
                    "severity": "warning",
                    "message": f"{invalid_dates} medication rows with malformed START dates",
                    "count": invalid_dates,
                }
            )
        return warnings
