#!/usr/bin/env bash
# One command to start everything:  scripts/start.sh            (API, MLflow, Postgres, monitoring)
#                                   scripts/start.sh --airflow  (plus Airflow)
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  secret() { python3 -c "import secrets;print(secrets.token_hex(16))"; }
  umask 077
  cat > .env <<ENV
POSTGRES_PASSWORD=$(secret)
GRAFANA_PASSWORD=$(secret)
AIRFLOW_PASSWORD=$(secret)
AIRFLOW_SECRET_KEY=$(secret)
AIRFLOW_UID=$(id -u)
ENV
  echo "Created .env with random passwords (never committed)."
fi
mkdir -p ../dvc-storage
profile=()
[ "${1:-}" = "--airflow" ] && profile=(--profile airflow)
docker compose -f docker/docker-compose.yml --env-file .env "${profile[@]}" up -d --build
echo "API :8000/docs | MLflow :5000 | Grafana :3000 | Prometheus :9090 | Airflow :8081 (user admin)"
