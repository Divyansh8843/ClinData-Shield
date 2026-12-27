# ClinData Shield Architecture

## Overview

ClinData Shield is a modular monolith that separates deterministic clinical computation from AI explanation.

```
Researcher
  → React Dashboard (Vite + TypeScript)
  → FastAPI Backend
  → Dataset Ingestion / Validation (Polars)
  → Clinical Data Engine (DuckDB + SQL templates)
  → Verified aggregate results
  → PostgreSQL/SQLite metadata + audit
  → Dashboard, Reports, AI explanations
```

## Engines

### Clinical Data Engine

- Technologies: Polars, DuckDB, SQL, Parquet
- Owns all patient counts and eligibility math
- Uses fixed reviewed query template `metformin_hba1c_v1`
- Produces funnel steps, exclusions, fingerprints, run metadata

### AI Intelligence Engine

- Technologies: LangChain, LangGraph, Pydantic structured outputs
- Interprets natural language into approved criteria
- Explains verified results and data-quality metrics
- Never invents clinical counts
- Falls back to deterministic mode when LLM is unavailable

## Persistence

| Store | Purpose |
|-------|---------|
| PostgreSQL / SQLite | Datasets, processing runs, quality reports, query results, audit logs, generated reports |
| Parquet (local disk) | Processed analytical tables |
| DuckDB (ephemeral) | Cohort SQL execution |

## API surface

Documented via FastAPI OpenAPI at `/docs`.

Key groups: datasets, pipeline, quality, clinical, ai, audit, reports, dashboard, health.

## Deployment shapes

- Local: SQLite + Vite + Uvicorn
- Compose: Postgres + backend container + frontend nginx
- Frontend: Vercel-compatible static build
- Backend: Render-compatible FastAPI/Uvicorn process
