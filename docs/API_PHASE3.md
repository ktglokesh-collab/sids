# ResolveIQ — API & Demo Guide (Phases 1–3)

> **Notice:** All data in this repository is synthetic (`data/synthetic/`). Demo policy rules are illustrative (`DEMO_ASSUMPTION_NOT_OFFICIAL`). Role headers (`X-Role`, `X-Customer-Id`, `X-Actor-Id`) are for local demo switching only and are **not** production authentication.

## Running Locally

### 1. Backend (FastAPI + SQLite)
```powershell
cd backend
uv run uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173`.

### 3. Tests
```powershell
cd backend
uv run pytest -v
```

## API Endpoints

| Method | Path | Allowed Roles | Description |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Health check & seeded case/interaction counts |
| `POST` | `/api/v1/ingest` | Agent, Ops, QA, Customer | Idempotent ticket ingestion & repeat-contact case linkage |
| `GET` | `/api/v1/classifier-payload/{ticket_id}` | Agent, Ops, QA | Strict model-facing payload (`ticket_id`, `complaint_text`, `has_attachment` only) |
| `GET` | `/api/v1/cases` | Customer (own), Agent, Ops, QA | List cases (Admin blocked; Ops sees masked `customer_id`) |
| `GET` | `/api/v1/cases/{case_id}` | Customer (own), Agent, Ops, QA | Case detail; Customer sees `customer_safe_status` + approved comms only |
| `POST` | `/api/v1/cases/{case_id}/analyze` | Agent, Ops, QA | Run Phase 2 Understanding + Context Resolution |
| `POST` | `/api/v1/cases/{case_id}/recommend` | Agent, Ops, QA | Run Phase 2 + Phase 3 Deterministic Policy + Response Copilot |
| `POST` | `/api/v1/cases/{case_id}/decide` | Agent, Ops, QA | Record `APPROVE`, `MODIFY`, `REJECT`, `ESCALATE_QA`, `ESCALATE_OPS`, `RESOLVE` |
| `POST` | `/api/v1/cases/{case_id}/evidence` | Customer (own), Agent | Attach follow-up note/evidence reference |
| `GET` | `/api/v1/ops/escalations` | Ops Manager, QA Reviewer | Escalated QA/Ops investigation queue |
| `POST` | `/api/v1/ops/investigations/{id}` | Ops Manager, QA Reviewer | Update investigation status/notes (QA-only close for QA queue) |
| `GET` | `/api/v1/policy/rules` | Agent, Ops, QA, Admin | List effective-dated demo policy rules |
| `GET` | `/api/v1/audit` | Agent, Ops, QA, Admin | Append-only audit event ledger |
