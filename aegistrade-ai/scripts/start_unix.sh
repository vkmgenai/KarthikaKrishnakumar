#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -x .venv/bin/python ]]; then
  python=.venv/bin/python
else
  if command -v python3.11 >/dev/null 2>&1; then
    interpreter=python3.11
  elif command -v python3.12 >/dev/null 2>&1; then
    interpreter=python3.12
  else
    echo 'Install Python 3.11 or 3.12, then run this script again.' >&2
    exit 2
  fi
  "$interpreter" -m venv .venv
  python=.venv/bin/python
fi
"$python" -m pip install -r requirements.txt
"$python" scripts/bootstrap.py
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  echo 'Starting Grafana and Prometheus with Docker Compose...'
  if docker compose up -d prometheus grafana; then
    echo 'Grafana: http://127.0.0.1:3000'
  else
    echo 'Could not start Grafana; check that Docker is running and try: docker compose up -d grafana' >&2
  fi
else
  echo 'Docker Compose is unavailable; starting the main app without Grafana.' >&2
  echo 'Install/start Docker Desktop, then run: docker compose up -d grafana' >&2
fi
"$python" scripts/launch_local.py
