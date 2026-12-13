# WorkFlow AI — Business Operations Software

A full-stack software-development career project built to demonstrate the complete
software life cycle for IT Ausbildung and international IT programme applications.

## What it does
- Register / login with hashed passwords and token auth
- Admin and member roles; invoices and user invites are admin-only
- Customers, projects, tasks and invoices (create and list APIs, task completion)
- CSV customer import with per-row error reporting
- Dashboard statistics with overdue-task and unpaid-invoice tracking
- Rule-based AI-style business summary in English and German
- Audit log of user actions

## Stack
- Backend: Python, FastAPI, SQLite (schema designed to move to PostgreSQL)
- Frontend: React + TypeScript dashboard (Vite, not yet served by the backend), plus a simple HTML dashboard the backend serves
- Tests: pytest with FastAPI TestClient
- Packaging: Docker, GitHub Actions CI

## Run locally
```bash
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn pytest httpx pydantic python-multipart
cd backend && ../.venv/bin/uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000 and use the demo login.

## Test
```bash
cd backend && ../.venv/bin/pytest -q
```

## Roadmap
1. PostgreSQL migration with Alembic
2. Screenshots and a short demo recording
3. Kaggle-powered AI analytics module
4. Deployment with Docker and CI/CD

## Interview notes
See `docs/INTERVIEW_NOTES.md` for a plain-language explanation of every part.

## Decisions and trade-offs
- Money will move to integer cents before production use; floats are v0.1 only.
- Every query filters by owner; tenant-isolation is covered by an automated test.
- AI summary uses aggregate numbers only, never customer names or emails.
- PostgreSQL via Docker Compose is the deployment target; SQLite keeps v0.1 runnable anywhere.
