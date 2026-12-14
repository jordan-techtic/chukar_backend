# Infrastructure: logging, object storage, secrets, monitoring

This covers tickets CF-286 (centralized logging), CF-287 (S3 object storage), CF-288
(secrets management) and CF-289 (monitoring and alerting): what to provision, and the
settings the app reads. Every setting is an environment variable (or `.env` entry). Most
can also come from the secrets provider (see the secrets section below).

| Area | Code | Provisioning |
|------|------|--------------|
| Logging | `app/core/logging.py`, `app/core/log_handlers.py`, `app/middleware/request_context.py` | `infra/terraform/logs.tf` |
| Object storage | `app/clients/s3_client.py`, `app/services/storage_service.py`, `app/api/v1/endpoints/infrastructure_storage.py` | `infra/terraform/s3.tf`, `scripts/create_s3_bucket.sh` |
| Secrets | `app/services/secrets_service.py`, `app/clients/aws_secrets_manager_client.py`, `app/clients/vault_client.py`, `app/core/secret_field_map.py` | `infra/terraform/secrets.tf` |
| Monitoring | `app/middleware/metrics.py` | `scripts/monitoring/` |
| IAM | n/a | `infra/terraform/iam.tf` |

## 1. Provision AWS resources with Terraform

`infra/terraform/` is a small, standalone configuration. It creates:

- **An S3 bucket.** Public access is fully blocked and ACLs are disabled
  (BucketOwnerEnforced). Objects are encrypted with SSE-S3 and versioning is on. A bucket
  policy rejects any request not made over TLS. Lifecycle rules:
  - `healthchecks/` probes expire after 1 day.
  - Noncurrent versions expire after 30 days (configurable).
  - Incomplete multipart uploads are aborted after 7 days.
- **A CloudWatch log group** named `/chukar/backend/<environment>`, with retention set.
- **A Secrets Manager secret** named `chukar/<environment>/app`. Terraform creates the
  secret but sets no value. You add the values yourself, so they never land in Terraform
  state.
- **An IAM policy** with only the access the app needs, attached to the app role.
  Terraform creates the role (trusted by `ecs-tasks.amazonaws.com`) unless you set
  `create_app_role = false` and give an existing `app_role_name`. The policy allows:
  - `s3:ListBucket` on the bucket. Without it, a missing object returns 403 instead
    of 404.
  - `s3:GetObject` and `s3:PutObject` on `uploads/*`, `exports/*` and `healthchecks/*`.
  - `s3:DeleteObject` on `healthchecks/*` only.
  - `logs:CreateLogStream`, `logs:PutLogEvents` and `logs:DescribeLogStreams` on the
    app log group.
  - `secretsmanager:GetSecretValue` and `secretsmanager:DescribeSecret` on the app
    secret.

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # set environment, bucket_name, role options
# Add a remote state backend (S3 + DynamoDB lock, or Terraform Cloud) before real use.
terraform init
terraform plan -out tfplan
terraform apply tfplan
terraform output   # values for the app settings below
```

Then store the secret values:

```bash
aws secretsmanager put-secret-value --secret-id chukar/production/app \
  --secret-string file://secret.json   # delete secret.json afterwards
```

If you can't use Terraform, `scripts/create_s3_bucket.sh` creates a bucket with the same
hardening using the AWS CLI. It does not create IAM, the log group or the secret.

**AWS credentials:** the app uses the default boto3 credential chain. In AWS, run it with
the app role (ECS task role or EC2 instance profile). Locally, use `AWS_PROFILE` or
`AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`. No AWS keys are stored in Settings.

## 2. Centralized logging (CF-286)

Every log line is a single JSON object with these fields:

- Always: `timestamp`, `level`, `logger`, `message`, `service`, `environment`.
- `request_id`, while handling a request. It is taken from `X-Request-ID` or generated;
  see `RequestLoggingMiddleware` and `RequestContextMiddleware`.
- `exc_info`: the full traceback in one string field, when there is one.
- Any `extra={...}` fields passed to the log call.

| Setting | Default | Meaning |
|---------|---------|---------|
| `LOG_LEVEL` | `INFO` | Root log level |
| `LOG_DESTINATION` | `stdout` | `stdout`, or `cloudwatch` (stdout **and** CloudWatch Logs) |
| `CLOUDWATCH_LOG_GROUP` | none | Required for `cloudwatch`, e.g. `/chukar/backend/production` |
| `CLOUDWATCH_LOG_STREAM` | hostname | Stream name |
| `AWS_REGION` | `us-east-1` | Region for CloudWatch, S3 and Secrets Manager |

The app does not create the log group; Terraform does. The app falls back to stdout only
in three cases: the group is unset, watchtower is missing, or the CloudWatch client can't
be created. In each case it logs a JSON `WARNING` once the stdout handler is attached.

On ECS you can also keep `LOG_DESTINATION=stdout` and use the `awslogs` log driver, which
ships the same JSON lines to CloudWatch.

## 3. Object storage (CF-287)

| Setting | Default | Meaning |
|---------|---------|---------|
| `S3_BUCKET_NAME` | none | Bucket name (Terraform output `s3_bucket_name`). Storage routes return 503 when unset |
| `S3_ENDPOINT_URL` | none | Only for LocalStack or MinIO |
| `STORAGE_MAX_UPLOAD_BYTES` | `26214400` (25 MB) | Largest file accepted |
| `STORAGE_ALLOWED_CONTENT_TYPES` | pdf, png, jpeg, webp, csv, plain text | Comma list or JSON array |
| `INFRASTRUCTURE_API_KEY` | none | Operator key, at least 32 characters. Generate with `openssl rand -hex 32` |

Routes under `/api/v1/infrastructure/storage`:

| Route | Who can call it | What it does |
|-------|-----------------|--------------|
| `POST /objects` (multipart field `file`) | `X-Infrastructure-Api-Key`, **or** an active `marketing-team-member` bearer JWT | Stores the file at `uploads/<uuid>/<name>` |
| `GET /objects/{key}` | Same as above | Streams `uploads/...` or `exports/...` as an attachment |
| `POST /verification` | API key only | Writes, reads back and deletes a `healthchecks/` probe |

Requests are never let through unauthenticated, in any environment. If
`INFRASTRUCTURE_API_KEY` is unset (or shorter than 32 characters), API-key access is
turned off; it is never opened up. Keys are compared in constant time.

Upload rules:

- Auth runs before the request body is read.
- A request whose `Content-Length` is over the limit is rejected straight away.
- Chunked request bodies are counted as they arrive and cut off at the limit (413).
- The file's content type must be on the allowlist (otherwise 422 `UNSUPPORTED_MEDIA_TYPE`).
- The file is streamed to S3 with `upload_fileobj`, using multipart upload for large files.

To check from a shell: `python scripts/verify_s3_storage.py`, or
`curl -X POST -H "X-Infrastructure-Api-Key: $KEY" https://<api>/api/v1/infrastructure/storage/verification`.

## 4. Secrets management (CF-288)

| Setting | Default | Meaning |
|---------|---------|---------|
| `SECRET_MANAGER_TYPE` | `env` | `env`, `aws_secrets_manager` or `vault` |
| `AWS_SECRETS_MANAGER_SECRET_ID` | none | e.g. `chukar/production/app` |
| `VAULT_ADDR` / `VAULT_SECRET_PATH` / `VAULT_TOKEN` | none | Vault KV v2. The path includes `data/`, e.g. `secret/data/chukar/production` |
| `SECRETS_TIMEOUT_SECONDS` | `10` | Timeout for Vault HTTP requests |

The secret is a JSON object. Only the keys in `app/core/secret_field_map.py` are used:
`DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM`, `CORS_ORIGINS`, `KLAVIYO_API_KEY`,
`SENDGRID_API_KEY`, `S3_BUCKET_NAME`, `INFRASTRUCTURE_API_KEY`, `METRICS_TOKEN`. Any
other key is ignored. In particular, a secret payload can't change `ENVIRONMENT` or which
provider is used.

How settings are loaded (`app.core.config.load_settings`):

1. The provider selection is read from the environment.
2. The secret is fetched.
3. The mapped values are passed to `Settings(**overrides)`, so they get full validation.
   Remote values win over env values, and invalid values (for example a short
   `JWT_SECRET` outside development) stop startup.

If the provider fails or returns no recognized keys:

- With `ENVIRONMENT=production`, startup **fails** (fail closed).
- In any other environment, the app logs a warning and uses environment variables only.

Alembic can read the same `DATABASE_URL`:
`app.services.secrets_service.resolve_database_url(fallback)` returns the remote
`DATABASE_URL`, or the fallback when the provider is `env`. It uses the same fail-closed
rule.

To check: `python scripts/verify_secrets.py`. It prints key names only, never values.

## 5. Monitoring and alerting (CF-289)

| Setting | Default | Meaning |
|---------|---------|---------|
| `MONITORING_ENABLED` | `false` | Turns on Prometheus instrumentation |
| `METRICS_TOKEN` | none | Required. Without it, `/metrics` is not exposed even when monitoring is enabled |

`GET /metrics` needs `Authorization: Bearer $METRICS_TOKEN` and does not appear in
OpenAPI. Health routes and `/metrics` itself are left out of the request metrics.

The stack in `scripts/monitoring/` runs Prometheus, Alertmanager and Grafana:

```bash
cp scripts/monitoring/.env.example scripts/monitoring/.env   # fill in every value
docker compose -f scripts/monitoring/docker-compose.monitoring.yml \
  --env-file scripts/monitoring/.env up -d
```

- **Prometheus** (localhost:9090) scrapes `host.docker.internal:8000/metrics`. It sends
  the token from the compose secret `metrics_token`. Edit `prometheus.yml` to point it at
  your API hosts.
- **Alert rules** (`alert_rules.yml`): API down, 5xx rate above 5%, p95 latency above 2s,
  and Alertmanager down.
- **Alertmanager** (localhost:9093): every alert goes to email (`ALERT_EMAIL_TO`), and
  critical alerts also go to Slack (`ALERT_SLACK_CHANNEL`). The SMTP password and Slack
  webhook URL are passed as compose secrets. `render-and-run.sh` builds the config from
  `alertmanager.yml.tmpl` at startup.
- **Grafana** (localhost:3001): there are no default credentials;
  `GRAFANA_ADMIN_USER`/`GRAFANA_ADMIN_PASSWORD` must be set. The Prometheus data source
  and the "Chukar Backend" dashboard are set up automatically.

For production, a managed alternative also works: Amazon Managed Prometheus/Grafana, or
CloudWatch alarms on ALB 5xx and latency. Use the same thresholds.

## 6. What a human must do

1. Provide an AWS account and region, and a Terraform state backend.
2. Choose a bucket name, then review and apply `infra/terraform`.
3. Put the real values into the Secrets Manager secret. Generate fresh
   `JWT_SECRET`, `INFRASTRUCTURE_API_KEY` and `METRICS_TOKEN` values.
4. Run the app with the app role, and set `SECRET_MANAGER_TYPE`,
   `AWS_SECRETS_MANAGER_SECRET_ID`, `AWS_REGION`, `LOG_DESTINATION=cloudwatch` and
   `CLOUDWATCH_LOG_GROUP` from the Terraform outputs.
5. Set up the alert receivers: an SMTP relay and credentials, a Slack incoming webhook,
   and the on-call email address. Set the Grafana admin credentials.
6. Run `scripts/verify_secrets.py` and `scripts/verify_s3_storage.py` in the deployed
   environment.
