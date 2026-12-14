# chukar_backend

Production-ready FastAPI backend for the Chukar marketing calendar (PostgreSQL + local JWT).

## Requirements

- Python 3.12+
- PostgreSQL (for local development and migrations)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -c constraints.txt -e ".[dev]"
cp .env.example .env
# Edit .env with DATABASE_URL and JWT_SECRET
alembic upgrade head
```

### Configuration notes

- `ENVIRONMENT` is `development | staging | production` and **defaults to `production`**.
  `.env.example` sets `development` for local work.
- Outside `development` the app refuses to start unless `JWT_SECRET` is a real secret of
  at least 32 bytes (placeholders such as the `.env.example` value are rejected).
- In `production`, `/docs`, `/redoc` and `/openapi.json` are disabled unless `DOCS_ENABLED=true`.
- Database pool/timeouts: `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT_SECONDS`,
  `DB_POOL_RECYCLE_SECONDS`, `DB_CONNECT_TIMEOUT_SECONDS`, `DB_STATEMENT_TIMEOUT_MS`.
- Alembic reads only `DATABASE_URL` (environment, then `.env`) and always uses the
  psycopg 3 driver (`postgresql://`, `+psycopg2` and `+asyncpg` URLs are rewritten to
  `postgresql+psycopg://`).

## Run

Development (auto-reload, single process):

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Production (no reload, several workers, trust `X-Forwarded-*` from the load balancer so
client IPs used by the rate limiter and logs are real). Set `ENVIRONMENT=production` and a
strong `JWT_SECRET`, and run migrations before starting:

```bash
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 4 \
  --proxy-headers --forwarded-allow-ips="<load-balancer IP/CIDR>" --no-server-header
```

The rate limiter is in-memory and per worker process, so the effective limit is
`RATE_LIMIT_PER_MINUTE x workers` per client IP.

- API base: `http://127.0.0.1:8000/api/v1`
- Health: `GET /api/v1/health` (503 when the database is unreachable)
- Liveness: `GET /api/v1/health/live` (process up; never touches the DB)
- Readiness: `GET /api/v1/health/ready` (503 when the database is unreachable)
- Swagger UI: `http://127.0.0.1:8000/docs` (off in production unless `DOCS_ENABLED=true`)
- Every response carries `X-Request-ID` (a safe caller-supplied value is echoed, otherwise
  one is generated); the same id appears in request logs. Requests ending in 5xx are logged
  at error level.

## Migrations

```bash
alembic upgrade head          # apply all migrations
alembic downgrade -1          # roll back one revision
alembic check                 # fail if models and migrations have drifted
alembic revision --autogenerate -m "describe change"   # then review the generated file
```

`alembic check` must pass before merging: partial unique indexes and other constraints are
declared in the models, so drift between models and migrations is detected.

## Database connectivity

```bash
python scripts/check_db.py
```

## Data rules

Rows are soft-deleted (`is_active = false`). Name/code uniqueness (categories, holidays,
activity types, activities, saved filter presets) is enforced by **partial unique indexes
`WHERE is_active`**, declared in the models so SQLite tests enforce the same rules as
PostgreSQL. Constraint races surface as `409 CONFLICT` (unique) or `400` (other integrity
errors), never 500.

## Quality checks

```bash
pytest -q                                  # whole suite (in-memory SQLite by default)
pytest -q tests/contract                   # contract guards only
pytest -q tests/integration/test_health.py # a single file
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/marketing_cal_test pytest -q
ruff check .
```

Tests ignore `DATABASE_URL`; set `TEST_DATABASE_URL` to run them against PostgreSQL.

`tests/contract/` holds guard tests for whole classes of bugs rather than single cases.
They exist because each class below previously caused production 500s or silent data issues:

- `test_response_models.py`: response schemas never carry input constraints
  (`max_length`, patterns, ...), so legacy or out-of-band rows can always be read back.
- `test_request_vs_db_lengths.py`: request `max_length` never exceeds the DB column
  length (SQLite does not enforce `VARCHAR(n)`, PostgreSQL would fail at insert). Fields
  whose length is enforced in the service layer are listed explicitly as exemptions.
- `test_unique_rules_soft_delete.py`: deleting a category/holiday/activity type/activity/
  filter preset and re-creating the same name returns 201 (partial unique indexes), while
  a live duplicate still returns 409.
- `test_routes_snapshot.py`: the set of routes/methods matches `routes_snapshot.txt`, so
  endpoints are never added or removed by accident. After an intentional change, update
  `tests/contract/routes_snapshot.txt` in the same commit.

## Project layout

See `app/` for API routes (`app/api/v1`), services, repositories, models, middleware, and Alembic migrations under `app/db/migrations`.