# chukar_backend

FastAPI backend for the marketing calendar (PostgreSQL, JWT auth, versioned REST under `/api/v1`).

## Setup

1. Copy `.env.example` to `.env` and set `DATABASE_URL`, `JWT_SECRET`, and other variables.
2. Install dependencies (handled by your environment): `pip install -e ".[dev]"` or `pip install -r requirements.txt`.
3. Run migrations: `alembic upgrade head`
4. Verify database: `python scripts/check_database.py`
5. Run the API: `uvicorn app.main:app --reload --port 8000`

## Tooling

```bash
pytest -q
ruff check .
alembic upgrade head
```

Health: `GET /health` (simple) and `GET /api/v1/health` (includes DB connectivity).  
OpenAPI: `/docs` and `/openapi.json`.

## S3 bucket (DevOps)

```bash
export S3_BUCKET_NAME=my-app-bucket
export AWS_REGION=us-east-1
chmod +x scripts/create_s3_bucket.sh
./scripts/create_s3_bucket.sh
```

Configure `S3_BUCKET_NAME`, `AWS_REGION`, and credentials in the vault / environment.

## Verify application storage

```bash
python scripts/verify_s3_storage.py
```

Or use the API (with the app running):

- `POST /api/v1/infrastructure/storage/verification` — round-trip check
- `POST /api/v1/infrastructure/storage/objects` — multipart upload
- `GET /api/v1/infrastructure/storage/objects/{key}` — download

## Monitoring and alerting (Prometheus / Grafana)

1. Enable application metrics: set `MONITORING_ENABLED=true` in `.env` and restart the API.
2. Scrape `http://<host>:<PORT>/metrics` (documented in OpenAPI when enabled).
3. Start local Prometheus + Grafana:

```bash
cd scripts/monitoring
docker compose -f docker-compose.monitoring.yml up -d
```

- Prometheus UI: http://localhost:9090  
- Grafana UI: http://localhost:3001 (admin / admin) — **Chukar Backend** dashboard is provisioned automatically.

Alert rules live in `scripts/monitoring/alert_rules.yml` (`ChukarBackendDown`, `ChukarHigh5xxRate`, `ChukarHighRequestLatency`).  
Rollback: set `MONITORING_ENABLED=false` and stop the compose stack.

## Centralized logging

Backend logs are JSON-formatted for aggregation. Configure in `.env`:

- `LOG_LEVEL` — `DEBUG`, `INFO`, `WARNING`, `ERROR` (default `INFO`)
- `LOG_DESTINATION` — `stdout` (local) or `cloudwatch`
- `CLOUDWATCH_LOG_GROUP` / `CLOUDWATCH_LOG_STREAM` — required when using CloudWatch

Uvicorn and application loggers share the same handlers. HTTP access lines are emitted via `RequestLoggingMiddleware`.

React frontend: use `src/lib/logger.ts` with `VITE_LOG_LEVEL` and optional `VITE_CENTRALIZED_LOG_INGEST_URL` for forwarding to your log aggregator.

## Tests

```bash
pytest -q
```