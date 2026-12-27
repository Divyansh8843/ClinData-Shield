"""Run the approved clinical query on official coherent CSVs and print verified results."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.clinical.engine import ClinicalEngine
from app.processing.pipeline import resolve_coherent_dir


def main() -> int:
    source = resolve_coherent_dir()
    if source is None:
        print("ERROR: coherent-clinical-data-csv not found at repo root.")
        return 1

    result = ClinicalEngine().run_metformin_hba1c_query(
        source / "patients.csv",
        source / "conditions.csv",
        source / "medications.csv",
        source / "observations.csv",
        is_demo_data=False,
    )
    print(json.dumps(result, indent=2, default=str))
    print("\nVERIFIED_COHORT_COUNT=", result["cohort_count"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
