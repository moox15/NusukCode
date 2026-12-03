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
| POST | `/api/v1/codes` | Submit a code for review |
| POST | `/api/v1/codes/{id}/copy` | Record a copy event |
| POST | `/api/v1/codes/{id}/reports` | Report an active code |

## Code lifecycle and analytics

- New submissions are saved as `pending`; they are not publicly distributed automatically.
- Only codes with `active` status are returned to visitors.
- Rotation favors codes with fewer recorded impressions and randomizes among a small low-exposure band.
- Views, copies, and reports are separate events. A copy is not proof of successful redemption.
- A unique normalized-code constraint prevents duplicate submissions.

## Owner code

The supplied owner code is preserved in `backend/seed_owner_code.py` with owner attribution. Run it from the `backend` directory after installing dependencies:

```bash
python seed_owner_code.py
```

It inserts the code as `pending`, not as a live/approved code.

## Production checklist

Before public launch, add authenticated admin moderation, rate limiting and abuse controls, Alembic migrations, visitor history/opt-out logic, automated tests, production PostgreSQL credentials, monitoring, and deployment configuration. Do not expose database or admin operations without authentication.

## License

MIT


## Admin API (v0.2)

Admin endpoints require an HTTP Bearer token matching the `ADMIN_API_KEY` environment variable. Configure a long random secret in your local or hosting environment; do not commit the real secret.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/admin/stats` | Admin overview metrics |
| GET | `/api/v1/admin/codes/pending` | List pending submissions |
| PATCH | `/api/v1/admin/codes/{id}/status` | Approve, reject, or disable a code |
| GET | `/api/v1/admin/reports` | List open reports |
| PATCH | `/api/v1/admin/reports/{id}/status` | Mark a report reviewed or dismissed |

For local use, copy `.env.example` to `.env` in the backend working directory (or export the variables in your shell), then replace the placeholder `ADMIN_API_KEY` with a strong secret. The current admin authentication is a single shared bearer secret intended for the MVP; add individual admin accounts, password hashing, audit logs, and key rotation before a wider production launch.
