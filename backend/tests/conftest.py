"""Pytest fixtures for ClinData Shield."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

FIXTURES = BACKEND_ROOT / "tests" / "fixtures"


@pytest.fixture(scope="session", autouse=True)
def ensure_fixtures() -> None:
    from scripts.generate_sample_data import main as generate

    generate()


@pytest.fixture
def fixture_paths() -> dict[str, Path]:
    return {
        "patients": FIXTURES / "patients.csv",
        "conditions": FIXTURES / "conditions.csv",
        "medications": FIXTURES / "medications.csv",
        "observations": FIXTURES / "observations.csv",
    }
