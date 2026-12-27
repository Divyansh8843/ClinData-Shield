# Demo Script (Dumroo Hackathon)

## 1. Start the app

```bash
# Terminal 1 — backend
cd backend
python -m pip install -r requirements.txt
python scripts/generate_sample_data.py
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## 2. Synthetic demo path (fast)

1. Datasets → **Load synthetic demo data**
2. Run processing pipeline
3. Review Data Quality Center (duplicates, broken refs, unit issues)
4. Research Workspace → Execute approved query
5. Confirm cohort count **3** and funnel breakdown
6. Clearly show **SYNTHETIC DEMO DATA** banner
7. AI Assistant → ask the approved research question (works without LLM key)
8. Generate and download a report
9. Privacy/Audit → show processing history

## 3. Official coherent CSV path (primary hackathon demo)

1. Ensure `coherent-clinical-data-csv/` contains the four CSVs at repo root
2. Datasets → **Load Official CSVs** (references files in place; no huge copy)
3. Optionally run Process Pipeline for quality reports + pseudonymized parquet
4. Research Workspace → Execute research query
5. Present verified cohort count from the clinical engine (**66** on the current coherent snapshot)
6. Confirm dashboard shows `is_demo_data = false` / no synthetic banner
7. Do **not** mix synthetic demo counts with official results

CLI verification:

```bash
cd backend
python scripts/run_official_query.py
```

## 4. Talking points

- Deterministic engine owns all counts
- AI only explains verified aggregates
- Works without LLM API key
- Privacy-conscious pseudonymization with clear limitations
