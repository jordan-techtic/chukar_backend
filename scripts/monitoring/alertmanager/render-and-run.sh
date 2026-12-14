#!/bin/sh
# Render alertmanager.yml.tmpl from environment variables, then start Alertmanager.
set -eu
for var in ALERT_SMTP_SMARTHOST ALERT_EMAIL_FROM ALERT_SMTP_USERNAME ALERT_EMAIL_TO ALERT_SLACK_CHANNEL; do
  eval "value=\${$var:-}"
  if [ -z "$value" ]; then
    echo "alertmanager: required environment variable $var is not set" >&2
    exit 1
  fi
done
awk '{
  out = ""; line = $0
  while (match(line, /\$\{[A-Za-z0-9_]+\}/)) {
    name = substr(line, RSTART + 2, RLENGTH - 3)
    value = ENVIRON[name]
    gsub(/\047/, "\047\047", value)  # placeholders sit in single-quoted YAML scalars
    out = out substr(line, 1, RSTART - 1) value
    line = substr(line, RSTART + RLENGTH)
  }
  print out line
}' /etc/alertmanager/alertmanager.yml.tmpl > /tmp/alertmanager.yml
exec /bin/alertmanager --config.file=/tmp/alertmanager.yml --storage.path=/alertmanager "$@"
