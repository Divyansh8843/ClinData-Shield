# ClinData Shield

**Secure. Validate. Analyse. Trust.**

Hackathon: Dumroo Hackathon — Mini Clinical Data Platform

Privacy-conscious clinical data analytics platform that uploads four clinical CSVs, validates quality, pseudonymizes identifiers, executes a deterministic research cohort query, explains verified results with an AI assistant, and exports reports.

## Features

- Drag-and-drop / multi-file CSV upload (patients, conditions, medications, observations)
- Schema validation, profiling, missing values, duplicates, invalid dates, broken references, unit checks
- Polars + Parquet processing with DuckDB clinical SQL
- Approved metformin / HbA1c research question with reproducible funnel + exclusions
- AI research assistant (LangChain / LangGraph) that never invents clinical counts
- Works without an LLM API key (deterministic fallback)
- Privacy/audit center and downloadable CSV/PDF reports
- Synthetic demo fixtures with known expected cohort count = 3

## Architecture

```
Researcher → React Dashboard → FastAPI → Clinical Engine (Polars/DuckDB)
                                      → PostgreSQL/SQLite metadata
                                      → AI explanation (optional LLM)
```

See [docs/architecture.md](docs/architecture.md).

## Technology stack

| Layer | Stack |
|-------|-------|
| Frontend | React, TypeScript, Vite, Tailwind, TanStack Query, Recharts |
| Backend | FastAPI, Pydantic, SQLAlchemy, Uvicorn |
| Data | Polars, DuckDB, Parquet, SQL |
| AI | LangChain, LangGraph, configurable LLM provider |
| Deploy | Docker Compose, Vercel-compatible frontend, Render-compatible backend |

## Repository structure

```
clindata-shield/
  frontend/          React dashboard
  backend/           FastAPI + clinical + AI engines
  data/sample/       Synthetic demo CSVs (safe to commit)
  data/raw|processed Excluded from git
  sql/               Reviewed query templates
  docs/              Architecture, rules, privacy, demo
  coherent-clinical-data-csv/  Optional official CSVs (gitignored)
```

## Local setup

### 1. Backend

```bash
cd backend
python -m pip install -r requirements.txt
python scripts/generate_sample_data.py
copy ..\.env.example ..\.env   # Windows
# or: cp ../.env.example ../.env
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

### Environment variables

See [.env.example](.env.example):

- `DATABASE_URL` — SQLite by default in config; Postgres for Compose
- `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL` — optional (`none` for demo mode)
- `PSEUDONYMIZATION_KEY`
- `DATA_DIRECTORY`
- `VITE_API_BASE_URL`

## Docker Compose

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- Postgres: localhost:5432

## Production notes (Render + Neon + Vercel)

| Issue | Fix |
|-------|-----|
| Load Demo empty | Backend now auto-generates sample CSVs on startup |
| Load Official 404 | Expected on Render — **drag-and-drop / Upload** the 4 coherent CSVs instead |
| Profile 500 after restart | Ephemeral disk lost files; stale DB rows are pruned; re-upload or Load Demo |
| Neon `postgres://` URL | Auto-normalized to `postgresql://` |

**Required Render env vars**
- `DATABASE_URL` = Neon connection string (`?sslmode=require`)
- `DATA_DIRECTORY` = `/opt/render/project/src/data`
- `CORS_ORIGINS` = your Vercel URL (or `*` for open demo)
- `VITE_API_BASE_URL` on Vercel = your Render API URL (e.g. `https://….onrender.com`)

**Official data on production:** upload `patients.csv`, `conditions.csv`, `medications.csv`, `observations.csv` via the Datasets drag-and-drop zone, then Process Pipeline → Research.

## Dataset requirements

Four CSVs with Synthea-like schemas (see [docs/data_dictionary.md](docs/data_dictionary.md)).

**Synthetic demo:** `POST /api/datasets/load-demo` or UI button. Expected cohort = **3**. Always labeled as demo.

**Official coherent set:** place files in `coherent-clinical-data-csv/` then use **Load Official CSVs** or `POST /api/datasets/load-coherent`.

Verified on the included coherent snapshot (computed by Clinical Engine, not hardcoded):

| Metric | Value |
|--------|-------|
| Patients | 3,539 |
| Conditions | 35,874 |
| Medications | 371,210 |
| Observations | 1,480,409 |
| T2D (44054006) | 382 |
| Cohort (`metformin_hba1c_v1`) | **66** |

Re-run verification anytime:

```bash
cd backend
python scripts/run_official_query.py
python -m pytest tests/test_official_coherent.py -v
```

## Clinical methodology

Documented in [docs/clinical_rules.md](docs/clinical_rules.md). Counts are never hardcoded.

## AI workflow

1. Understand question → extract structured criteria → validate against approved template  
2. Execute Clinical Engine only if approved  
3. Explain verified aggregates  
4. If LLM unavailable, still execute/explain via deterministic fallback  

## Reports

Generate from the UI (**Reports → Generate Report**) or API `POST /api/reports`.

Outputs (aggregate-only):
- **Branded PDF** — navy/teal header, KPI strip, funnel table, exclusions, rules, fingerprints, privacy box
- **Structured CSV** (Excel-friendly, UTF-8 BOM) — sectioned metadata, cohort summary, funnel with drop counts, rules, fingerprints
- **JSON** envelope for reproducibility

Official vs demo reports are clearly labeled in filenames and content.

## Testing

```bash
cd backend
python scripts/submission_smoke.py   # 0%→100% official+demo+reports
python -m pytest -v                 # expect 26 passed
cd ../frontend
npm run build
```

## Privacy

Pseudonymization ≠ anonymization. Not certified for real PHI/clinical deployment. See [docs/privacy_design.md](docs/privacy_design.md).

## Demo

Follow [docs/demo_script.md](docs/demo_script.md).

## Known limitations

- Only one approved clinical query template is executable
- Large observation CSVs need disk time/memory for first process
- LLM explanations require a configured provider; demo mode works without it
- SQLite is for local demo; use Postgres for multi-user deployments
