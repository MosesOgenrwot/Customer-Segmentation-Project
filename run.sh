#!/bin/sh
# Run without Docker. Usage: ./run.sh            (http://localhost:8000, or http://troyreece:8000 with a hosts entry)
#                         sudo PORT=80 ./run.sh  (http://troyreece)
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install --quiet -r requirements.txt
python -m app.cli bootstrap
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers
