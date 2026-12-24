# Local & Docker Deployment Guide

## Prerequisites

- Python 3.12+ (tested on 3.13), Tesseract for scanned text
- Node.js 20.9+
- Docker & Docker Compose (optional for containerized deployment)

## Local Development Setup

### Configuration
Copy `.env.example` to `.env` and set `JWT_SECRET` and `POSTGRES_PASSWORD`.

### Backend Setup
```bash
cd backend
python -m pip install -r requirements.txt
python -m app.create_admin you@company.com
python -m uvicorn app.main:app --port 8000
```

### Frontend Setup
```bash
cd frontend
npm ci
npm run build
npm start
```

Visit `http://localhost:3000` to launch the dashboard.

## Docker Setup

```bash
docker compose up --build -d
```

Create the first administrator:

```bash
docker compose exec backend python -m app.create_admin you@company.com
```

Only port 3000 is published. It serves plain HTTP, so put a TLS reverse proxy in
front of it before other machines use it; otherwise passwords cross the network unencrypted.

## Upgrading

The database schema is migrated when the backend starts. Make a backup first; there is no way back other than the backup.

- **From Phase 2:** replace the project files, keep `.env`, and run `docker compose up --build -d`. Old documents go
  back into the queue and are indexed again. Remove `AI_MODEL`, `MODEL_SERVER_URL`, `EMBEDDING_MODEL` and
  `VECTOR_DB_TYPE` from `.env`; they no longer do anything. Without Docker, clear `QDRANT_URL` unless a Qdrant server runs.
- **From before Phase 2:** start with an empty database. Those versions created accounts with published or arbitrary
  passwords, and they would still work. This deletes all existing data: `docker compose down -v`.

## Backup

```bash
docker compose exec -T postgres pg_dump -U sovereign sovereign_db > backup.sql
tar czf uploads.tar.gz data/uploads
```

Keep `.env` in a safe place too: without its keys the audit log cannot be checked. The vectors need no backup;
`docker compose exec backend python -m app.reindex` rebuilds them from the files.
