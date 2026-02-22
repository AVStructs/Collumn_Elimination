# Start the FastAPI backend (Windows PowerShell).
# Run from project root: .\backend\run_server.ps1  OR  from backend: .\run_server.ps1
# With no .env: uses SQLite (./vrp.db) and in-process solver (no Redis).
# With .env setting DATABASE_URL and REDIS_URL: uses Postgres + Redis (start Celery separately).

Set-Location $PSScriptRoot
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
