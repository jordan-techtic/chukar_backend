# chukar_backend

Production-ready FastAPI backend for the Chukar marketing calendar (PostgreSQL + local JWT).

## Requirements

- Python 3.12+
- PostgreSQL (for local development and migrations)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Edit .env with DATABASE_URL and JWT_SECRET
alembic upgrade head
```

## Run

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- API base: `http://127.0.0.1:8000/api/v1`
- Health: `GET /api/v1/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

## Database connectivity

```bash
python scripts/check_db.py
```

## Quality checks

```bash
pytest -q
ruff check .
```

## Project layout

See `app/` for API routes (`app/api/v1`), services, repositories, models, middleware, and Alembic migrations under `app/db/migrations`.