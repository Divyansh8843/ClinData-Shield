"""Report generation quality and structure tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.clinical.engine import ClinicalEngine
from app.processing.pipeline import resolve_coherent_dir
from app.reports.generator import generate_clinical_report
from scripts.generate_sample_data import main as generate_sample


@pytest.fixture(scope="module", autouse=True)
def fixtures_ready():
    generate_sample()


def _assert_report_files(paths: dict[str, str], *, expect_demo: bool):
    csv_path = Path(paths["csv_path"])
    pdf_path = Path(paths["pdf_path"])
    json_path = Path(paths["json_path"])

    assert csv_path.exists() and csv_path.stat().st_size > 500
    assert pdf_path.exists() and pdf_path.stat().st_size > 2000
    assert json_path.exists() and json_path.stat().st_size > 200

    csv_text = csv_path.read_text(encoding="utf-8-sig")
    assert "CLINDATA SHIELD" in csv_text
    assert "SECTION" in csv_text
    assert "VERIFIED COHORT SUMMARY" in csv_text
    assert "INCLUSION FUNNEL" in csv_text
    assert "DATASET FINGERPRINTS" in csv_text
    assert "PRIVACY AND LIMITATIONS" in csv_text
    if expect_demo:
        assert "SYNTHETIC DEMO" in csv_text
    else:
        assert "OFFICIAL COHERENT DATASET" in csv_text

    # PDF should be a real PDF
    assert pdf_path.read_bytes()[:4] == b"%PDF"


def test_demo_report_structure(tmp_path):
    fixtures = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
    result = ClinicalEngine().run_metformin_hba1c_query(
        fixtures / "patients.csv",
        fixtures / "conditions.csv",
        fixtures / "medications.csv",
        fixtures / "observations.csv",
        is_demo_data=True,
    )
    paths = generate_clinical_report(result, tmp_path, is_demo_data=True)
    _assert_report_files(paths, expect_demo=True)
    csv_text = Path(paths["csv_path"]).read_text(encoding="utf-8-sig")
    assert ",3," in csv_text or "\n3," in csv_text or csv_text.find("3") > 0
    assert str(result["cohort_count"]) in csv_text


def test_official_report_structure(tmp_path):
    source = resolve_coherent_dir()
    if source is None:
        pytest.skip("Official coherent data unavailable")

    result = ClinicalEngine().run_metformin_hba1c_query(
        source / "patients.csv",
        source / "conditions.csv",
        source / "medications.csv",
        source / "observations.csv",
        is_demo_data=False,
    )
    assert result["cohort_count"] == 66
    paths = generate_clinical_report(result, tmp_path, is_demo_data=False)
    _assert_report_files(paths, expect_demo=False)
    csv_text = Path(paths["csv_path"]).read_text(encoding="utf-8-sig")
    assert "66" in csv_text
    assert "3539" in csv_text
