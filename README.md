# NusukCode

A community platform for discovering, sharing, and reporting NG codes. The first MVP foundation includes a FastAPI API, SQLAlchemy persistence, fair-rotation selection, and an Olive & Cream React interface.

## Stack

- Frontend: React, TypeScript, Vite
- Backend: FastAPI, SQLAlchemy 2, Pydantic
- Database: SQLite locally; PostgreSQL through `DATABASE_URL`
- API docs: FastAPI Swagger UI at `/docs`

## Run locally

### 1. Backend

Use Python 3.10+.

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`.

### 2. Frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The Vite development server prints its local URL (normally `http://localhost:5173`). To point it to another API, create `frontend/.env` from `frontend/.env.example`.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/v1/codes` | List active codes |
| GET | `/api/v1/codes/rotate` | Select a fairly rotated active code |
| POST | `/api/v1/codes` | Submit one code for review |
| POST | `/api/v1/codes/bulk` | Extract and submit multiple codes from pasted text |
| POST | `/api/v1/codes/{id}/copy` | Record a copy event |
| POST | `/api/v1/codes/{id}/reports` | Report an active code |

## Code lifecycle and analytics

- New submissions are saved as `pending`; they are not publicly distributed automatically.
- Only codes with `active` status are returned to visitors.
- Rotation favors codes with fewer recorded impressions and randomizes among a small low-exposure band.
- When the browser sends an `X-Visitor-ID`, the API hashes it before storage and prefers codes that visitor has not previously seen or copied. If all active codes have been seen, rotation falls back to the full active pool.
- The browser keeps a random visitor identifier in local storage; it is not an account identity. Clearing browser storage resets this history.
- A visitor cannot submit repeated reports for the same code using the same browser identifier.
- Views, copies, and reports are separate events. A copy is not proof of successful redemption.
- A unique normalized-code constraint prevents duplicate submissions.

## Owner code

The supplied owner code is preserved in `backend/seed_owner_code.py` with owner attribution. Run it from the `backend` directory after installing dependencies:

```bash
python seed_owner_code.py
```

It inserts the code as `pending`, not as a live/approved code.

## Production deployment

A Render Blueprint is included in `render.yaml`. It defines the API (Docker) and frontend (static site), prompts for the API URL, frontend origin, PostgreSQL URL, and Redis URL, and generates a strong `ADMIN_API_KEY`.

During Blueprint creation, supply the prompted values: `DATABASE_URL` (managed PostgreSQL URL), `REDIS_URL` (managed Redis URL), `CORS_ORIGINS` (the exact public frontend origin, e.g. `https://your-frontend.onrender.com`), and `VITE_API_URL` (the API base URL ending in `/api/v1`, e.g. `https://your-api.onrender.com/api/v1`). Render Blueprint files do not support variable interpolation, so the two public service URLs are intentionally entered explicitly. Neither secrets nor private connection strings belong in Git. PostgreSQL URLs in either `postgres://` or `postgresql://` form are normalized to the installed psycopg 3 driver. Use a Redis URL beginning with `redis://` or `rediss://`.

The API runs Alembic migrations before starting Uvicorn. The health check is `/health`. The frontend build receives `VITE_API_URL` from the API service URL. Review the selected Render plans and the managed database/cache providers' pricing, region, backup, and retention policies before provisioning. Render's free web service plan may spin down when idle; use an always-on plan for a production service with predictable availability.

The production limiter requires Redis. If Redis is configured but unavailable, protected requests fail closed with HTTP 503. Local development without `REDIS_URL` continues to use the in-memory limiter.

## Database migrations

Apply the schema from the backend directory:

```bash
alembic upgrade head
```

After changing SQLAlchemy models, generate a migration with `alembic revision --autogenerate -m "describe change"` and review it before applying. Set `DATABASE_URL` to `postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME` to use PostgreSQL; the `psycopg` driver is included. Keep credentials in the hosting provider's environment settings, never in Git. The application no longer creates tables automatically at startup.

## Automated tests

From the backend directory, install requirements and run:

```bash
pytest
```

The suite covers code submission and duplicates, bulk extraction and limits, visitor-aware rotation, visitor ID validation, report deduplication (including the database unique index), and admin authentication/approval/secret strength. Tests use an isolated in-memory SQLite database and run in GitHub Actions on pushes and pull requests.

## License

MIT


## Admin API (v0.2)

Admin endpoints require an HTTP Bearer token matching the `ADMIN_API_KEY` environment variable. Configure a unique cryptographically random secret of at least 32 characters in your local or hosting environment; shorter values are rejected with HTTP 503. Do not commit the real secret. Changes to code and report statuses are written to the `admin_audit_logs` table with action, target, previous/new status, request peer IP, and timestamp. Retrieve the latest records through `GET /api/v1/admin/audit-logs` (maximum 200 per request).

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/admin/stats` | Admin overview metrics |
| GET | `/api/v1/admin/codes/pending` | List pending submissions |
| PATCH | `/api/v1/admin/codes/{id}/status` | Approve, reject, or disable a code |
| GET | `/api/v1/admin/reports` | List open reports |
| PATCH | `/api/v1/admin/reports/{id}/status` | Mark a report reviewed or dismissed |

For local use, copy `.env.example` to `.env` in the backend working directory (or export the variables in your shell), then replace the placeholder `ADMIN_API_KEY` with a unique random secret of at least 32 characters. The current admin authentication is a single shared bearer secret intended for the MVP; add individual admin accounts, password hashing, and key rotation before a wider production launch. Code and report status changes are recorded in the admin audit log.
