<div align="center">

# 🛡️ ClinData Shield

### Secure. Validate. Analyse. Trust.

A privacy-conscious mini clinical data platform that ingests four clinical CSV datasets
(**patients, conditions, medications, observations**), validates data quality, stream-pseudonymizes
patient identifiers to Parquet, executes a **deterministic DuckDB cohort query**, and explains
verified results through a structured AI Research Assistant — with zero fabricated counts.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/UI-React%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)
![DuckDB](https://img.shields.io/badge/Engine-DuckDB%20%2B%20Polars-FFF000?logo=duckdb&logoColor=black)
![PyArrow](https://img.shields.io/badge/Streaming-PyArrow%20Parquet-E34F26)
![LangGraph](https://img.shields.io/badge/AI-LangGraph%20%2B%20LangChain-1C3C3C)
![Tests](https://img.shields.io/badge/tests-26%20passing-23866a)

</div>

---

## The problem

Every clinical research analysis runs into the same three blockers before a single cohort number can be trusted:

| ❓ | Challenge | Risk without guardrails |
|---|---|---|
| 1 | **Are the uploaded clinical files clean?** | Missing birthdates, malformed dates, broken patient references, and incompatible lab units silently skew results |
| 2 | **Are patient identifiers protected?** | Raw PII (`SSN`, `FIRST`, `LAST`, `ADDRESS`, patient IDs) leaks into analytics tables, logs, or reports |
| 3 | **Can we trust the cohort count?** | LLMs hallucinate numbers, and large `observations.csv` files crash free-tier servers (OOM) |

## The solution

Upload your four official CSVs (or click **Load Demo** for an instant walkthrough). ClinData Shield:

1. **Ingests & enforces clean-slate isolation.** Demo and Official datasets are never mixed; every load/upload starts clean.
2. **Validates quality & previews cleanly.** Profiles missingness, duplicates, invalid ISO dates, broken patient references, and HbA1c unit compatibility — rendered in a structured tabbed **Dataset Preview** (Overview, Columns & Missingness, Sample Rows, Raw JSON).
3. **Stream-pseudonymizes with low memory.** Streams CSV → Parquet in 8 MB PyArrow batches, drops direct PII columns, and applies consistent **HMAC-SHA256** pseudonymization to patient IDs without loading multi-hundred-MB `observations.csv` files into RAM.
4. **Computes verified cohorts deterministically.** Runs the approved `metformin_hba1c_v1` clinical query directly over Parquet/CSV via streaming DuckDB views — returning reproducible counts, inclusion funnel, exclusions, and execution duration.
5. **Explains via a guarded AI Assistant & exports reports.** LangGraph extracts criteria and explains verified results in structured cards, funnel bars, and formatted breakdowns — safely refusing unsupported queries and falling back cleanly when no LLM key is configured. Generates aggregate-only **PDF** and **CSV** reports with full audit logging.

> **Approved Research Question (`metformin_hba1c_v1`):**
> *How many adult patients (age ≥ 18 at first metformin start) with Type 2 diabetes (SNOMED `44054006`) started metformin and subsequently had an HbA1c observation (LOINC `4548-4`) strictly `> 5.7%` on a strictly later calendar date?* (Distinct patients.)

---

## ⚡ Quick start

```bash
git clone https://github.com/Divyansh8843/ClinData-Shield.git && cd clindata-shield
```

### 1. Backend (FastAPI + DuckDB + Polars)

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/generate_sample_data.py
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + TypeScript + Vite)

```bash
cd frontend
npm install
npm run dev                                              # open http://localhost:5173
```

**Environment variables** (in `.env`, never committed):

| Variable | Purpose | Default / Example |
|---|---|---|
| `DATABASE_URL` | PostgreSQL (Neon/Render) or local SQLite | `sqlite:///./clindata.db` |
| `DATA_DIRECTORY` | Storage path for raw/processed/sample files | `./data` |
| `PSEUDONYMIZATION_KEY` | Secret key for HMAC-SHA256 ID pseudonymization | Generated / strong random string |
| `DEMO_MODE` | Enables synthetic demo helper endpoints | `true` |
| `LLM_PROVIDER` | `none`, `openai`, or `anthropic` | `none` (deterministic fallback works with no key) |
| `LLM_API_KEY` | Optional API key for LLM explanations | Optional |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173` |
| `MAX_UPLOAD_MB` | Maximum CSV upload size per file | `512` |

> No LLM key? Everything still works 100% — the AI Assistant uses the deterministic clinical engine fallback and never invents counts.

---

## 🖥️ Three ways to use it

| | How | Best for |
|---|---|---|
| **Web dashboard (React)** | `npm run dev` (or deployed Vercel URL) | Full hackathon demo: drag-and-drop upload, structured previews, funnel charts, AI Assistant, PDF/CSV reports |
| **REST API (FastAPI + Swagger)** | `http://localhost:8000/docs` | Automated testing, dataset profiling, pipeline triggers, and audit inspection |
| **Docker Compose** | `docker compose up --build` | Reproducible one-command local stack (backend + frontend) |

---

## 🧭 How it works

```mermaid
flowchart LR
    A([4 Clinical CSVs<br/>Demo or Official]) --> B[Clean-Slate Upload<br/>& Schema Detection]
    B --> C[Quality Profiler<br/>Nulls, Dates, Refs, Units]
    C --> D[PyArrow Streaming<br/>HMAC-SHA256 → Parquet]
    D --> E[DuckDB Views<br/>metformin_hba1c_v1]
    E --> F([Verified Cohort<br/>Funnel + Exclusions])
    F --> G[AI Assistant<br/>Structured Explanation]
    F --> H([Aggregate Reports<br/>PDF + CSV + Audit Log])
```

**The key design idea: the AI explains, the engine counts.**
The optional LLM (via LangGraph/LangChain) only extracts structured criteria and formats explanations.
Every patient count, inclusion funnel step, exclusion reason, and quality metric is computed deterministically in DuckDB/Polars.

<details>
<summary><b>Technical details: pipeline, privacy, and API</b></summary>

<br/>

| Capability | Implementation |
|---|---|
| Clean-slate ingestion & schema detection | [`api/datasets.py`](backend/app/api/datasets.py), [`ingestion/loader.py`](backend/app/ingestion/loader.py) |
| Data quality profiling & sample previews | [`validation/profiler.py`](backend/app/validation/profiler.py) (bounded samples, lazy Polars scans) |
| Low-memory streaming pseudonymization | [`privacy/pseudonymize.py`](backend/app/privacy/pseudonymize.py) (`pyarrow.csv.open_csv` 8 MB batches → `ParquetWriter`, HMAC-SHA256 ID cache, PII dropped) |
| Pipeline orchestration & restart recovery | [`processing/pipeline.py`](backend/app/processing/pipeline.py), [`bootstrap.py`](backend/app/bootstrap.py) (`recover_stale_running_runs`) |
| Deterministic clinical cohort engine | [`clinical/engine.py`](backend/app/clinical/engine.py) (streaming DuckDB `read_parquet` / `read_csv_auto` views) |
| Guarded AI workflow & fallback | [`ai/graph/workflow.py`](backend/app/ai/graph/workflow.py), [`api/ai.py`](backend/app/api/ai.py) |
| Aggregate-only PDF & CSV reporting | [`reports/generator.py`](backend/app/reports/generator.py) |
| Structured Dataset Preview UI | [`DatasetPreview.tsx`](frontend/src/components/DatasetPreview.tsx) (Overview, Columns & Missingness, Sample Rows, Raw JSON) |
| Structured AI Assistant UI | [`AssistantPage.tsx`](frontend/src/pages/AssistantPage.tsx) (formatted answers, criteria card/JSON toggle, inclusion funnel card) |

**Clinical rules (`metformin_hba1c_v1`)**
- Diagnosis: Type 2 Diabetes (SNOMED `44054006`)
- Medication: Metformin (description match or RxNorm code), earliest valid `START` date
- Eligibility: Age `≥ 18` at first metformin start date
- Observation: HbA1c (LOINC `4548-4`), normalized to `%` (supports `%`, `percent`, `pct`, and `mmol/mol` IFCC→NGSP conversion)
- Threshold & timing: HbA1c strictly `> 5.7%` on a calendar date strictly **after** first metformin start
- Counting method: distinct patient IDs

**Privacy safeguards**
- Direct PII columns (`SSN`, `DRIVERS`, `PASSPORT`, `FIRST`, `LAST`, `MAIDEN`, `ADDRESS`) are dropped during processing.
- Patient IDs are consistently pseudonymized via HMAC-SHA256 (`PSEUDO_<16-hex>`).
- No raw patient identifiers are logged (`raw_identifiers_logged: false`).
- Reports export aggregate cohort statistics only (`patient_level_reports: false`).
- *Note: Pseudonymization is not full anonymization; protect `PSEUDONYMIZATION_KEY`.*

</details>

---

## 📁 Dataset modes (never mixed)

| Mode | Source | Expected Cohort | Use Case |
|---|---|---|---|
| **Synthetic Demo** | Click **Load Demo** (`data/sample/`) | **3** | Instant walkthrough, judging without large uploads |
| **Official Coherent** | Upload `patients.csv`, `conditions.csv`, `medications.csv`, `observations.csv` | Reproducible official count | Full-scale validation on hackathon clinical CSVs |

> Uploading official files or loading demo data automatically clears prior datasets so Demo and Official counts are never mixed.

---

## 🚀 Live deployment

| Service | Host | Config |
|---|---|---|
| **Frontend (React)** | Vercel | [`frontend/vercel.json`](frontend/vercel.json) — set `VITE_API_BASE_URL` to your Render API URL |
| **Backend (FastAPI)** | Render | [`render.yaml`](render.yaml) — set `DATABASE_URL` and `CORS_ORIGINS` |

1. **Render:** Connect the repo → deploy Blueprint using `render.yaml` → add `DATABASE_URL` (e.g., Neon Postgres) and `CORS_ORIGINS` (your Vercel URL).
2. **Vercel:** Import the repo with root directory `frontend` → set `VITE_API_BASE_URL` → deploy.
3. Verify `GET <render-url>/api/health` returns `200 OK`.

---

## ✅ Testing & Verification

Run the offline backend test suite and frontend production build:

```bash
# Backend (26 tests: API, clinical rules, edge cases, official coherent scale, reports)
cd backend && pytest -v

# Frontend (TypeScript check + Vite production build)
cd frontend && npm run build
```

**End-to-end smoke test (0% → 100%):**
1. **Demo flow:** Datasets → **Clear All** → **Load Demo** → **Process Pipeline** → **Preview** (check all 4 tabs) → **Research** (verify cohort = `3`).
2. **Official flow:** **Clear All** → upload the 4 official CSVs → **Process Pipeline** (confirm `100%` with no OOM/restart) → **Preview** → **Quality** → **Research**.
3. **AI Assistant:** Run the approved question in **Research** mode (verify formatted card + funnel + criteria snapshot toggle), test **Dictionary** mode, and confirm an out-of-scope question is refused safely.
4. **Privacy & Reports:** Verify status on **Privacy**, generate a report on **Reports**, and download both **PDF** and **CSV**.

---

<details>
<summary><b>Project layout</b></summary>

```text
clindata-shield/
  frontend/
    src/components/DatasetPreview.tsx   Structured 4-tab dataset preview
    src/pages/DatasetsPage.tsx          Upload, clean slate, pipeline runs
    src/pages/AssistantPage.tsx         Formatted AI assistant + funnel card
    src/pages/ResearchPage.tsx          Clinical query execution & funnel
    src/pages/QualityPage.tsx           Validation reports & metrics
    src/pages/PrivacyPage.tsx           Pseudonymization & audit status
    src/pages/ReportsPage.tsx           Aggregate CSV/PDF report exports
    src/pages/OverviewPage.tsx          Dashboard summary & charts
  backend/
    app/api/                            FastAPI routers (datasets, pipeline, clinical, ai, quality, reports, audit, health)
    app/ingestion/                      CSV schema detection & inspection
    app/validation/                     Low-memory Polars quality profiler
    app/privacy/                        Streaming PyArrow HMAC-SHA256 pseudonymization
    app/processing/                     Pipeline orchestration (CSV → Parquet)
    app/clinical/                       Deterministic DuckDB cohort engine
    app/ai/                             LangGraph/LangChain workflow & fallback
    app/reports/                        CSV/PDF report generator
    app/bootstrap.py                    Startup recovery, sample data, stale pruning
    tests/                              26 pytest tests (API, engine, official scale, reports)
  data/sample/                          Synthetic demo CSVs (safe to commit)
  sql/                                  Reviewed SQL query template (metformin_hba1c_v1.sql)
  docker-compose.yml                    Local multi-container setup
  render.yaml                           Render backend deployment blueprint
```

</details>

<details>
<summary><b>Known limitations</b></summary>

- **Ephemeral disk on Render free tier:** Files written to local disk are cleared on container restart or redeploy. On restart, ClinData Shield safely prunes orphaned DB rows and marks interrupted `running` jobs as `failed · interrupted`; simply re-upload the CSVs and re-run the pipeline.
- **Single approved query template:** The clinical engine intentionally executes only the reviewed `metformin_hba1c_v1` query to prevent arbitrary SQL or unvalidated cohort logic.
- **Pseudonymization ≠ anonymization:** HMAC-SHA256 protects direct identifiers in analytics, but key governance and re-identification controls remain important in production.
- **LLM optional:** Without `LLM_API_KEY`, explanations use deterministic templates rather than free-form generative prose.

</details>

<details>
<summary><b>Troubleshooting</b></summary>

- **`POST /api/datasets/load-coherent` returns `404` on Render:** Expected — the official CSV folder is not bundled in production hosts. Upload the 4 CSVs via **Upload Official** or drag-and-drop instead.
- **`Network Error` during pipeline processing:** Upgrade backend memory or ensure you are running the latest streaming PyArrow pseudonymization build (redeploy after pulling latest commits).
- **Pipeline fails with `Mixed demo and official datasets detected`:** Click **Clear All** on the **Datasets** page, then load Demo OR upload Official — never both.
- **CORS error in browser:** Ensure `CORS_ORIGINS` on Render includes your exact Vercel frontend URL (no trailing slash).

</details>

<div align="center">
<br/>
Built for the <b>Dumroo Hackathon — Mini Clinical Data Platform</b>.
</div>
