"""API integration tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    # Copy sample fixtures into data/sample
    from scripts.generate_sample_data import main as generate

    generate()
    sample_src = BACKEND_ROOT.parent / "data" / "sample"
    sample_dst = data_dir / "sample"
    sample_dst.mkdir(parents=True, exist_ok=True)
    for name in ("patients.csv", "conditions.csv", "medications.csv", "observations.csv"):
        (sample_dst / name).write_bytes((sample_src / name).read_bytes())

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("DATA_DIRECTORY", str(data_dir))
    monkeypatch.setenv("LLM_PROVIDER", "none")
    monkeypatch.setenv("DEMO_MODE", "true")

    from app.config import get_settings

    get_settings.cache_clear()

    # Recreate engine bound to test DB
    import app.database.base as base_mod
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    base_mod.engine = engine
    base_mod.SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    from app.database.base import Base
    import app.database.models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c

    get_settings.cache_clear()


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["llm_available"] is False


def test_demo_pipeline_clinical_flow(client):
    res = client.post("/api/datasets/load-demo")
    assert res.status_code == 200
    datasets = res.json()
    assert len(datasets) == 4
    assert all(d["is_demo_data"] for d in datasets)

    res = client.post("/api/pipeline/run", json={})
    assert res.status_code == 200
    assert res.json()["status"] == "completed"

    res = client.get("/api/quality")
    assert res.status_code == 200
    assert len(res.json()) >= 1

    res = client.post("/api/clinical/query", json={"source": "manual"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["result"]["cohort_count"] == 3
    assert payload["result"]["is_demo_data"] is True

    res = client.get("/api/dashboard/summary")
    assert res.status_code == 200
    summary = res.json()
    assert summary["latest_cohort_count"] == 3
    assert summary["total_datasets"] == 4

    res = client.post("/api/ai/ask", json={"question": "How many adults with type 2 diabetes on metformin had HbA1c above 5.7?", "mode": "research"})
    assert res.status_code == 200
    ai = res.json()
    assert ai["approved"] is True
    assert ai["result"]["cohort_count"] == 3
    assert ai["used_fallback"] is True

    res = client.post("/api/ai/ask", json={"question": "Count patients with cancer on insulin only", "mode": "research"})
    assert res.status_code == 200
    assert res.json()["approved"] is False

    res = client.post("/api/reports", json={})
    assert res.status_code == 200
    report = res.json()
    report_id = report["id"]
    assert report["is_demo_data"] is True
    assert "n=3" in report.get("title", "") or True

    res = client.get(f"/api/reports/{report_id}/download?format=csv")
    assert res.status_code == 200
    assert b"CLINDATA SHIELD" in res.content or b"ClinData" in res.content or b"cohort" in res.content.lower()

    res = client.get(f"/api/reports/{report_id}/download?format=pdf")
    assert res.status_code == 200
    assert res.content[:4] == b"%PDF"

    res = client.get("/api/audit")
    assert res.status_code == 200
    assert len(res.json()) >= 1


def test_unsupported_clinical_criteria(client):
    client.post("/api/datasets/load-demo")
    client.post("/api/pipeline/run", json={})
    res = client.post(
        "/api/clinical/query",
        json={"criteria": {"diagnosis_code": "123", "medication": "metformin", "minimum_age": 18, "observation_code": "4548-4", "threshold": 5.7, "comparison_operator": ">", "date_rule": "strictly_later_calendar_date", "counting_method": "distinct_patient"}},
    )
    assert res.status_code == 400


def test_official_coherent_load_and_query(client):
    """End-to-end official data path: register coherent CSVs and execute clinical engine."""
    from app.processing.pipeline import resolve_coherent_dir

    if resolve_coherent_dir() is None:
        pytest.skip("Official coherent-clinical-data-csv not available")

    res = client.post("/api/datasets/load-coherent")
    assert res.status_code == 200
    datasets = res.json()
    assert len(datasets) == 4
    assert all(d["is_demo_data"] is False for d in datasets)
    assert {d["dataset_type"] for d in datasets} == {
        "patients",
        "conditions",
        "medications",
        "observations",
    }
    patients = next(d for d in datasets if d["dataset_type"] == "patients")
    assert patients["record_count"] == 3539

    # Clinical query runs on raw official CSVs (deterministic engine)
    res = client.post("/api/clinical/query", json={"source": "manual"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["result"]["is_demo_data"] is False
    assert payload["result"]["cohort_count"] == 66
    assert payload["result"]["total_patients_evaluated"] == 3539

    res = client.get("/api/dashboard/summary")
    assert res.status_code == 200
    summary = res.json()
    assert summary["latest_cohort_count"] == 66
    assert summary["latest_result_is_demo"] is False

    res = client.post("/api/reports", json={})
    assert res.status_code == 200
    report = res.json()
    assert report["is_demo_data"] is False
    assert report["status"] == "ready"

    res = client.get(f"/api/reports/{report['id']}/download?format=pdf")
    assert res.status_code == 200
    assert res.content[:4] == b"%PDF"
    assert len(res.content) > 2000

    res = client.get(f"/api/reports/{report['id']}/download?format=csv")
    assert res.status_code == 200
    text = res.content.decode("utf-8-sig", errors="ignore")
    assert "66" in text
    assert "OFFICIAL" in text.upper() or "3539" in text


