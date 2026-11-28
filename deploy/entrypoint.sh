#!/bin/sh
set -e
python -m app.cli bootstrap
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${WEB_WORKERS:-2}" --proxy-headers --forwarded-allow-ips='*'
