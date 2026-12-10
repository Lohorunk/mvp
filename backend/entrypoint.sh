#!/bin/sh
set -e

echo "[backend] Ожидание PostgreSQL..."
python - <<'PY'
import time
from sqlalchemy import create_engine, text
from app.config import settings
engine = create_engine(settings.database_url)
for attempt in range(60):
    try:
        with engine.connect() as c:
            c.execute(text("select 1"))
        break
    except Exception:
        time.sleep(1)
else:
    raise SystemExit("PostgreSQL недоступен")
PY

echo "[backend] Миграции Alembic..."
alembic upgrade head

echo "[backend] Сид демо-данных (идемпотентно)..."
python -m app.seed

if [ "${RUN_TESTS_ON_START:-0}" = "1" ]; then
  echo "[backend] pytest..."
  python -m pytest
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
