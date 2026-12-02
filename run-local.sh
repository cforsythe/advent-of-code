#!/usr/bin/env bash
# Run the workbench locally without Docker: http://localhost:8000
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] && set -a && . ./.env && set +a
export AOC_DATA_DIR="${AOC_DATA_DIR:-$PWD/data}"
exec uv run --python 3.12 --with-requirements requirements.txt \
  uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}" --reload --reload-dir app
