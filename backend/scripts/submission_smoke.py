"""0% → 100% submission smoke checklist for ClinData Shield."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))


def step(n: int, total: int, msg: str) -> None:
    pct = int((n / total) * 100)
    print(f"[{pct:3d}%] {msg}")


def main() -> int:
    total = 8
    step(1, total, "Import clinical engine + report generator")
    from app.clinical.engine import ClinicalEngine
    from app.processing.pipeline import resolve_coherent_dir
    from app.reports.generator import generate_clinical_report
    from scripts.generate_sample_data import main as gen

    step(2, total, "Generate synthetic fixtures")
    gen()
    fixtures = BACKEND / "tests" / "fixtures"

    step(3, total, "Run demo clinical query (expect 3)")
    demo = ClinicalEngine().run_metformin_hba1c_query(
        fixtures / "patients.csv",
        fixtures / "conditions.csv",
        fixtures / "medications.csv",
        fixtures / "observations.csv",
        is_demo_data=True,
    )
    assert demo["cohort_count"] == 3, demo["cohort_count"]
    assert demo["is_demo_data"] is True

    step(4, total, "Generate demo PDF/CSV report")
    out = ROOT / "data" / "reports" / "smoke"
    demo_paths = generate_clinical_report(demo, out, is_demo_data=True)
    assert Path(demo_paths["pdf_path"]).read_bytes()[:4] == b"%PDF"

    source = resolve_coherent_dir()
    if source is None:
        print("ERROR: coherent-clinical-data-csv missing")
        return 1

    step(5, total, "Run official coherent clinical query (expect 66)")
    official = ClinicalEngine().run_metformin_hba1c_query(
        source / "patients.csv",
        source / "conditions.csv",
        source / "medications.csv",
        source / "observations.csv",
        is_demo_data=False,
    )
    assert official["cohort_count"] == 66, official["cohort_count"]
    assert official["total_patients_evaluated"] == 3539
    assert official["is_demo_data"] is False

    step(6, total, "Generate official PDF/CSV report")
    official_paths = generate_clinical_report(official, out, is_demo_data=False)
    pdf = Path(official_paths["pdf_path"])
    csv_file = Path(official_paths["csv_path"])
    assert pdf.read_bytes()[:4] == b"%PDF"
    assert "66" in csv_file.read_text(encoding="utf-8-sig")
    assert pdf.stat().st_size > 3000

    step(7, total, "Reproducibility check")
    again = ClinicalEngine().run_metformin_hba1c_query(
        source / "patients.csv",
        source / "conditions.csv",
        source / "medications.csv",
        source / "observations.csv",
        is_demo_data=False,
    )
    assert again["cohort_count"] == official["cohort_count"] == 66
    assert again["dataset_fingerprints"] == official["dataset_fingerprints"]

    step(8, total, "All smoke checks passed")
    print()
    print("OFFICIAL_COHORT=", official["cohort_count"])
    print("DEMO_COHORT=", demo["cohort_count"])
    print("OFFICIAL_PDF=", official_paths["pdf_path"])
    print("OFFICIAL_CSV=", official_paths["csv_path"])
    print("DEMO_PDF=", demo_paths["pdf_path"])
    print("STATUS=READY_FOR_SUBMISSION")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
