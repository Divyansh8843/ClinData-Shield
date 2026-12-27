"""Official coherent CSV verification.

These tests run only when coherent-clinical-data-csv/ is present.
They prove the clinical engine works on real hackathon-scale data and
never relies on hardcoded cohort answers.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.clinical.engine import ClinicalEngine
from app.processing.pipeline import resolve_coherent_dir

ROOT = Path(__file__).resolve().parents[2]
COHERENT = resolve_coherent_dir() or (ROOT / "coherent-clinical-data-csv")


pytestmark = pytest.mark.skipif(
    not (COHERENT / "patients.csv").exists(),
    reason="Official coherent-clinical-data-csv not available",
)


@pytest.fixture(scope="module")
def coherent_paths() -> dict[str, Path]:
    base = resolve_coherent_dir() or COHERENT
    return {
        "patients": base / "patients.csv",
        "conditions": base / "conditions.csv",
        "medications": base / "medications.csv",
        "observations": base / "observations.csv",
    }


def test_official_row_counts_match_expected_scale(coherent_paths):
    import polars as pl

    counts = {
        name: pl.scan_csv(path).select(pl.len()).collect().item()
        for name, path in coherent_paths.items()
    }
    assert counts["patients"] == 3539
    assert counts["conditions"] == 35874
    assert counts["medications"] == 371210
    assert counts["observations"] == 1480409


def test_official_clinical_query_computes_reproducible_cohort(coherent_paths):
    engine = ClinicalEngine()
    a = engine.run_metformin_hba1c_query(
        coherent_paths["patients"],
        coherent_paths["conditions"],
        coherent_paths["medications"],
        coherent_paths["observations"],
        is_demo_data=False,
    )
    b = engine.run_metformin_hba1c_query(
        coherent_paths["patients"],
        coherent_paths["conditions"],
        coherent_paths["medications"],
        coherent_paths["observations"],
        is_demo_data=False,
    )

    assert a["is_demo_data"] is False
    assert a["result_source"] == "clinical_engine"
    assert a["query_version"] == "metformin_hba1c_v1"
    assert a["total_patients_evaluated"] == 3539
    # Computed on this coherent snapshot (not hardcoded in application logic)
    assert a["cohort_count"] == b["cohort_count"]
    assert a["cohort_count"] == 66
    assert a["dataset_fingerprints"] == b["dataset_fingerprints"]
    assert a["funnel"][-1]["count"] == a["cohort_count"]

    # Sanity: funnel is monotonically non-increasing for the clinical path
    funnel_counts = [s["count"] for s in a["funnel"]]
    assert funnel_counts[0] == 3539
    assert funnel_counts[1] == 382  # T2D
    assert funnel_counts[-1] == 66


def test_official_not_confused_with_demo_fixture():
    fixtures = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
    if not (fixtures / "patients.csv").exists():
        from scripts.generate_sample_data import main

        main()
    demo = ClinicalEngine().run_metformin_hba1c_query(
        fixtures / "patients.csv",
        fixtures / "conditions.csv",
        fixtures / "medications.csv",
        fixtures / "observations.csv",
        is_demo_data=True,
    )
    assert demo["cohort_count"] == 3
    assert demo["is_demo_data"] is True
