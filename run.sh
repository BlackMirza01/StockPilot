#!/usr/bin/env bash
set -euo pipefail
# "pwd -W" gives a native path under Git Bash on Windows
ROOT="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"
PYTHON=python3
"$PYTHON" -c "" 2>/dev/null || PYTHON=python

# backend
cd "$ROOT/backend"
if [[ ! -d .venv ]]; then
  "$PYTHON" -m venv .venv
fi
# virtualenvs keep their programs in Scripts/ on Windows and bin/ elsewhere
VENV_BIN=.venv/bin
[[ -d .venv/Scripts ]] && VENV_BIN=.venv/Scripts
"$VENV_BIN/python" -m pip install -q -r requirements.txt
if [[ ! -f .env ]]; then
  printf 'STOCKPILOT_SECRET_KEY=%s\n' "$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(48))')" > .env
fi
export PYTHONPATH=.
"$VENV_BIN/python" -m app.seed
"$VENV_BIN/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8101 &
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
