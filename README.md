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

## Production checklist

The MVP now includes per-IP in-memory rate limits: rotation 60/minute, single submissions 5/hour, bulk submissions 3/hour, reports 5/hour, copy events 60/minute, and admin endpoints 60/minute. The bulk endpoint accepts at most 50 extracted codes per request, and visitor identifiers are format-checked before hashing.

These limits are process-local and reset when the API restarts. They are suitable as a first MVP guard, not a substitute for a shared Redis-backed limiter in multi-worker or multi-instance production. Before public launch, add Redis-backed limits, CAPTCHA or risk-based challenges, visitor-history opt-out controls, production PostgreSQL credentials, monitoring, and deployment configuration. Alembic migrations and an initial automated API test suite are included, but must be run and verified in your environment. Do not expose database or admin operations without authentication.

## Production infrastructure\n\n- Redis: set `REDIS_URL` (for example `redis://localhost:6379/0`) to enable shared rate limits. Keep Redis private and use TLS/authentication with a managed Redis service in production.\n- PostgreSQL: set `DATABASE_URL` to the production PostgreSQL DSN and apply migrations before starting the API. GitHub Actions validates migrations against both SQLite and PostgreSQL 16.\n- Admin audit: code/report status changes are recorded in `admin_audit_logs`; protect audit access with the same admin bearer authentication.\n\n## Database migrations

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

For local use, copy `.env.example` to `.env` in the backend working directory (or export the variables in your shell), then replace the placeholder `ADMIN_API_KEY` with a unique random secret of at least 32 characters. The current admin authentication is a single shared bearer secret intended for the MVP; add individual admin accounts, password hashing, audit logs, and key rotation before a wider production launch.
