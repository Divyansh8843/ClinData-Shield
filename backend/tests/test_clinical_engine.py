"""Correctness tests for the deterministic clinical engine."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from app.clinical.engine import ClinicalEngine
from scripts.generate_sample_data import (
    _condition,
    _med,
    _obs,
    _patient,
    write_csv,
)


def test_sample_cohort_count_is_three(fixture_paths):
    engine = ClinicalEngine()
    result = engine.run_metformin_hba1c_query(
        fixture_paths["patients"],
        fixture_paths["conditions"],
        fixture_paths["medications"],
        fixture_paths["observations"],
        is_demo_data=True,
    )
    assert result["cohort_count"] == 3
    assert result["query_version"] == "metformin_hba1c_v1"
    assert result["is_demo_data"] is True
    assert result["result_source"] == "clinical_engine"


def _run(engine: ClinicalEngine, paths: dict, **kwargs):
    return engine.run_metformin_hba1c_query(
        paths["patients"],
        paths["conditions"],
        paths["medications"],
        paths["observations"],
        **kwargs,
    )


def test_reproducibility(fixture_paths):
    engine = ClinicalEngine()
    a = _run(engine, fixture_paths, is_demo_data=True)
    b = _run(engine, fixture_paths, is_demo_data=True)
    assert a["cohort_count"] == b["cohort_count"] == 3
    assert a["dataset_fingerprints"] == b["dataset_fingerprints"]


def _write_bundle(tmp_path: Path, patients, conditions, medications, observations):
    paths = {
        "patients": tmp_path / "patients.csv",
        "conditions": tmp_path / "conditions.csv",
        "medications": tmp_path / "medications.csv",
        "observations": tmp_path / "observations.csv",
    }
    write_csv(paths["patients"], patients)
    write_csv(paths["conditions"], conditions)
    write_csv(paths["medications"], medications)
    write_csv(paths["observations"], observations)
    return paths


def test_adult_meeting_all_criteria(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1980-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2018-01-01")],
        [_obs("P1", "2018-06-01", "6.0")],
    )
    result = _run(ClinicalEngine(), paths)
    assert result["cohort_count"] == 1


def test_under_18_excluded(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "2010-01-01")],
        [_condition("P1", "44054006", "T2D", "2020-01-01")],
        [_med("P1", "2020-06-01")],
        [_obs("P1", "2020-09-01", "8.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_turns_18_after_first_start_excluded(tmp_path):
    # Born 2005-12-31, metformin 2023-06-01 => still 17
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "2005-12-31")],
        [_condition("P1", "44054006", "T2D", "2022-01-01")],
        [_med("P1", "2023-06-01")],
        [_obs("P1", "2023-09-01", "8.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_hba1c_exactly_5_7_excluded(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2015-01-01")],
        [_obs("P1", "2016-01-01", "5.7")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_hba1c_above_5_7_included(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2015-01-01")],
        [_obs("P1", "2016-01-01", "5.7001")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 1


def test_observation_before_metformin_excluded(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2018-06-01")],
        [_obs("P1", "2018-01-01", "9.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_same_calendar_date_excluded(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2018-06-15")],
        [_obs("P1", "2018-06-15T23:59:59", "9.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_multiple_observations_count_once(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2015-01-01")],
        [_obs("P1", "2016-01-01", "6.0"), _obs("P1", "2017-01-01", "7.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 1


def test_earliest_metformin_start_used(tmp_path):
    # First start 2010 when patient is 16 -> exclude even if later adult start exists
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1994-01-01")],
        [_condition("P1", "44054006", "T2D", "2008-01-01")],
        [_med("P1", "2010-01-01"), _med("P1", "2018-01-01")],
        [_obs("P1", "2019-01-01", "8.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_missing_birth_date_excluded_and_flagged(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2018-01-01")],
        [_obs("P1", "2019-01-01", "8.0")],
    )
    result = _run(ClinicalEngine(), paths)
    assert result["cohort_count"] == 0
    reasons = {e["reason"]: e["count"] for e in result["exclusions"]}
    assert reasons["missing_birthdate"] >= 1


def test_missing_diagnosis_excluded(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "38341003", "Hypertension", "2010-01-01")],
        [_med("P1", "2018-01-01")],
        [_obs("P1", "2019-01-01", "8.0")],
    )
    assert _run(ClinicalEngine(), paths)["cohort_count"] == 0


def test_invalid_patient_references_reported(fixture_paths):
    result = ClinicalEngine().run_metformin_hba1c_query(
        fixture_paths["patients"],
        fixture_paths["conditions"],
        fixture_paths["medications"],
        fixture_paths["observations"],
    )
    reasons = {e["reason"]: e["count"] for e in result["exclusions"]}
    assert reasons["invalid_patient_references"] >= 1


def test_invalid_units_not_compared(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "1970-01-01")],
        [_condition("P1", "44054006", "T2D", "2010-01-01")],
        [_med("P1", "2018-01-01")],
        [_obs("P1", "2019-01-01", "8.0", "mg/dL")],
    )
    result = _run(ClinicalEngine(), paths)
    assert result["cohort_count"] == 0
    reasons = {e["reason"]: e["count"] for e in result["exclusions"]}
    assert reasons["incompatible_hba1c_units"] >= 1


def test_empty_datasets(tmp_path):
    # Minimal headers only
    for name, fields in [
        ("patients.csv", ["Id", "BIRTHDATE"]),
        ("conditions.csv", ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"]),
        ("medications.csv", ["START", "STOP", "PATIENT", "PAYER", "ENCOUNTER", "CODE", "DESCRIPTION", "BASE_COST", "PAYER_COVERAGE", "DISPENSES", "TOTALCOST", "REASONCODE", "REASONDESCRIPTION"]),
        ("observations.csv", ["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"]),
    ]:
        with (tmp_path / name).open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields).writeheader()

    result = ClinicalEngine().run_metformin_hba1c_query(
        tmp_path / "patients.csv",
        tmp_path / "conditions.csv",
        tmp_path / "medications.csv",
        tmp_path / "observations.csv",
    )
    assert result["cohort_count"] == 0
    assert result["total_patients_evaluated"] == 0


def test_malformed_dates_do_not_crash(tmp_path):
    paths = _write_bundle(
        tmp_path,
        [_patient("P1", "not-a-date")],
        [_condition("P1", "44054006", "T2D", "bad-date")],
        [_med("P1", "also-bad")],
        [_obs("P1", "nope", "8.0")],
    )
    result = _run(ClinicalEngine(), paths)
    assert result["cohort_count"] == 0
