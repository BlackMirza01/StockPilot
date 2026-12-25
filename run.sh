#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

# backend
cd "$ROOT/backend"
if [[ ! -d .venv ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
if [[ ! -f .env ]]; then
  printf 'STOCKPILOT_SECRET_KEY=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" > .env
fi
export PYTHONPATH=.
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8101 &
API_PID=$!

cleanup() {
  kill "$API_PID" 2>/dev/null || true
  kill "$UI_PID" 2>/dev/null || true
}
trap cleanup EXIT

# frontend
cd "$ROOT/frontend"
if [[ ! -d node_modules ]]; then
  npm install
fi
npm run dev -- --host 127.0.0.1 --port 5201 &
UI_PID=$!

echo "API  http://127.0.0.1:8101/docs"
echo "UI   http://127.0.0.1:5201"
echo "Demo users and their password are printed by the seed step above (first run only)."
wait
