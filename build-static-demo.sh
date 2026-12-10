#!/usr/bin/env sh
# Статическая демо-версия (без бэкенда): ./build-static-demo.sh [папка]  → по умолчанию ./demo-static
# Нужны Node 20+ и Python 3.12 с зависимостями backend/requirements.txt (база не нужна — SQLite в памяти).
set -e
ROOT=$(cd "$(dirname "$0")" && pwd)
OUT=$(mkdir -p "${1:-$ROOT/demo-static}" && cd "${1:-$ROOT/demo-static}" && pwd)
PY=${PYTHON:-python3}
cd "$ROOT/frontend"
[ -d node_modules ] || npm ci
npx tsc -b
VITE_STATIC_DEMO=1 npx vite build --outDir "$OUT" --emptyOutDir
cd "$ROOT/backend"
"$PY" scripts/export_static_demo.py "$OUT/data"
echo "Готово: $OUT — можно выложить на любой статический хостинг (в том числе в подпапку)."
