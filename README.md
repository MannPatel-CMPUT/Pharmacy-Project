# 💊 PairWise Rx — Pharmacy workflow

A FastAPI + SQLite workflow system for pharmacy intake processing with deterministic drug interaction detection (from your `db_drug_interactions.csv`), template-based counseling text, and optional manual dataset ingestion for tests.

> **Disclaimer:** Educational prototype only. Not for diagnosis or prescribing.

---

## Features

- 7-stage deterministic workflow: `new → triage → waiting_info → ready_to_fill → filled → dispensed → completed`
- Deterministic interaction engine (no LLM detection/severity assignment)
- Drug interaction data: the full **`fastapi/data/db_drug_interactions.csv`** (Drug 1, Drug 2, Interaction Description) is **included in this repo** so Docker/Render has every pair with no paid add-ons. Override with **`DRUG_INTERACTIONS_CSV`** if you use a different file. **`fastapi/data/drug_interactions.json`** still merges extra pairs the CSV may omit (e.g. warfarin + aspirin). **`fastapi/data/curated_interactions.csv`** holds hand-entered severities that take priority over the bulk CSV.
- Doses and directions are ignored when matching, so `warfarin 5mg` is checked as `warfarin`. Every new medication is checked against the other new ones as well as the current ones.
- A name with no data is listed as "Not checked" instead of being treated as safe
- "Try the demo" button: opens the workspace with invented sample orders, no account needed
- Counseling generation: deterministic template output (no LLM)
- Frontend dashboard (vanilla HTML/CSS/JS):
  - intake creation
  - interaction/result visualization
  - workflow stage labels and optional browser pickup alerts

---

## Quick Setup

### 1) Clone and install

```bash
git clone <repo-url>
cd Pharmacy-Project
pip install -r requirements.txt
```

### 2) Configure environment

```bash
cp .env.example .env
```

Default `.env` values work locally with SQLite.

**Bundled interaction CSV:** `fastapi/data/db_drug_interactions.csv` is the full export (~21MB). The first time the API starts with an **empty** `pharmacy.db`, ingestion can take **several minutes** (normal); it runs **after** the server starts. To build the same ready-made database that Docker uses, run `python scripts/build_demo_db.py` with `DATABASE_URL` set to a new SQLite file.

**Docker and Render:** the image builds its SQLite database, including the sample orders, while the image is being built. Nothing loads at startup and no outside database is needed. **Leave `DATABASE_URL` unset on Render**, because it would replace the built-in database. New accounts and orders last until the app restarts, then the clean copy returns. See `DEPLOYMENT_ENV_GUIDE.md`.

### 3) Build PairWise Rx shell (splash, login, sign up)

```bash
cd portal
npm install
npm run build
cd ..
```

### 4) Start backend (serves API + portal + `/workspace` dashboard on port 8000)

```bash
cd fastapi
uvicorn main:app --reload --port 8000
```

Open **http://localhost:8000** — sign in or sign up, then you are sent to **`/workspace`** for the pharmacy dashboard.

### 5) Optional: legacy second origin

If you still serve `frontend/` from another port (e.g. 8080), keep that origin in **`FRONTEND_URL`** in `.env`.

---

## Environment Variables

See `.env.example`.

Key values:

- `DATABASE_URL` (default: `sqlite:///./pharmacy.db`)
- `FRONTEND_URL` — comma-separated CORS origins; default in code includes `http://localhost:8000` and `http://localhost:8080`
- `JWT_SECRET` — signing key for PairWise Rx auth cookies. Set it in production. If it is missing, or is one of the old values published in this repo, the app uses a random key and everyone is signed out on restart.
- `DRUG_INTERACTIONS_CSV` — absolute path to `db_drug_interactions.csv` (Drug 1, Drug 2, Interaction Description). Loaded once on startup if the DB has no rows from that source yet. Put this in a **repo-root `.env`** file (loaded automatically when you start `uvicorn` from `fastapi/`).
- `DDI_CSV_FORCE_RELOAD` — set to `1` **once** to delete existing CSV-backed interaction rows and re-import from `DRUG_INTERACTIONS_CSV` (slow on large files; unset afterward).
- `DDI_CSV_COMMIT_EVERY` (optional) — batch size during CSV ingest (default `2000`).

`GET /config/status` reports `counseling_engine: template` and `llm_enabled: false`.

---

## Example API Calls

### Health

```bash
curl http://localhost:8000/health
```

`database` says whether the database can be read, and `interactions` says whether the drug pairs are `loaded`.

### Create intake

```bash
curl -X POST http://localhost:8000/intakes \
  -H "Content-Type: application/json" \
  -d '{
    "patient_name": "Jane Doe",
    "patient_age": 67,
    "medications": "warfarin",
    "current_medications": "aspirin"
  }'
```

### Re-check interactions

```bash
curl -X POST http://localhost:8000/intakes/1/check-interactions
```

---

## Testing

```bash
pytest -q
```

---

## MVP vs Production-Level

### Current MVP strengths

- Deterministic interaction detection/prioritization and workflow transitions
- Bulk interaction pairs from `DRUG_INTERACTIONS_CSV` at startup
- Template-based counseling (deterministic)
- Automated test coverage for major backend paths

### Not yet production-level

- Accounts exist, but the order endpoints (`/intakes`) do not require sign-in and there are no roles. Everyone shares the same orders, so never enter real patient details.
- No password reset. The earlier version returned the reset link to whoever asked for it, so it was removed.
- No migration framework (uses lightweight SQLite backfill only)
- Interaction text comes from the CSV, and most severities are estimated from its wording. They have not been clinically reviewed.
- Brand names (e.g. Tylenol) are mostly not recognised and show as "Not checked"
- No background job queue for long CSV loads (the first start outside Docker can take time)
- No observability stack (metrics/traces/alerts)
- No hardened input sanitization/audit/PII compliance workflow
- Limited frontend UX polish and accessibility checks

