#!/usr/bin/env bash
# Start the FastAPI backend.
# Run from project root: ./backend/run_server.sh
# With no .env: uses SQLite (./vrp.db) and in-process solver (no Redis).

cd "$(dirname "$0")"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
