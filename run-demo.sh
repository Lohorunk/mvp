#!/usr/bin/env bash
# Быстрый локальный запуск. Не удаляет и не сбрасывает данные.
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"
export APP_PORT="${APP_PORT:-8001}"
PROJECT_NAME="${DEMO_PROJECT:-r191audit}"
OPEN_BROWSER=1
REBUILD=0
STOP=0

usage() {
  cat <<'HELP'
Запуск: ./run-demo.sh [--no-open] [--rebuild] [--stop]

  --no-open  Не открывать браузер.
  --rebuild  Пересобрать приложение после изменения исходников.
  --stop     Остановить демонстрацию, сохранив данные.
  --help     Показать эту справку.

По умолчанию: http://127.0.0.1:8001
Другой порт: APP_PORT=8010 ./run-demo.sh
Требуется Docker с Compose либо Podman с Compose-провайдером.
HELP
}
for arg in "$@"; do
  case "$arg" in
    --no-open) OPEN_BROWSER=0 ;;
    --rebuild) REBUILD=1 ;;
    --stop) STOP=1 ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Неизвестный параметр: %s\n' "$arg" >&2; usage >&2; exit 2 ;;
  esac
done
if [[ ! "$APP_PORT" =~ ^[0-9]{1,5}$ ]] || (( 10#$APP_PORT < 1 || 10#$APP_PORT > 65535 )); then
  echo 'APP_PORT должен быть числом от 1 до 65535.' >&2
  exit 2
fi

COMPOSE=()
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v podman >/dev/null 2>&1 && podman info >/dev/null 2>&1; then
  if command -v podman-compose >/dev/null 2>&1; then
    COMPOSE=(podman-compose)
  elif [[ -x "$PROJECT_DIR/.venv/bin/podman-compose" ]]; then
    COMPOSE=("$PROJECT_DIR/.venv/bin/podman-compose")
  elif podman compose version >/dev/null 2>&1; then
    COMPOSE=(podman compose)
  fi
fi
if (( ${#COMPOSE[@]} == 0 )); then
  cat >&2 <<'MESSAGE'
Не найден доступный Docker Compose или Podman Compose.
Запустите Docker Desktop/Engine либо установите Podman и podman-compose,
затем повторите ./run-demo.sh. Python и Node на хосте не требуются.
MESSAGE
  exit 1
fi
compose() { "${COMPOSE[@]}" -p "$PROJECT_NAME" -f "$PROJECT_DIR/compose.yaml" "$@"; }
if (( STOP )); then
  compose down
  echo 'Демонстрация остановлена. Данные сохранены.'
  exit 0
fi

on_error() {
  local status=$?
  trap - ERR
  printf '\nНе удалось запустить демонстрацию (код %s).\n' "$status" >&2
  compose logs --tail=35 app db >&2 || true
  printf 'Проверьте свободный порт %s и доступ к Интернету при первой сборке.\n' "$APP_PORT" >&2
  exit "$status"
}
trap on_error ERR
printf 'Запускаем демонстрацию через %s…\n' "${COMPOSE[*]}"
if (( REBUILD )); then
  compose build app
  compose up -d --force-recreate app
else
  # При первом запуске Compose сам соберёт недостающий образ.
  # При повторном — использует готовый образ и существующие данные.
  compose up -d
fi

printf 'Ожидаем готовности приложения'
READY=0
for (( attempt=1; attempt<=60; attempt++ )); do
  if compose exec -T app python -c 'import json,urllib.request; base="http://127.0.0.1:8000"; health=json.load(urllib.request.urlopen(base+"/api/health",timeout=3)); assert health["status"]=="ok"; assert urllib.request.urlopen(base+"/",timeout=3).status==200' >/dev/null 2>&1; then
    READY=1
    break
  fi
  printf '.'
  sleep 2
done
printf '\n'
if (( ! READY )); then
  echo 'Приложение не ответило за отведённое время.' >&2
  false
fi
URL="http://127.0.0.1:$APP_PORT"
# Дополнительно проверяем опубликованный порт, если curl уже установлен.
if command -v curl >/dev/null 2>&1; then
  curl --fail --silent --max-time 5 "$URL/api/health" >/dev/null
fi
cat <<MESSAGE

Демонстрация готова: $URL

Локальные демонстрационные учётные записи:
  Начальник станции: chief / chief-demo
  Администратор:    admin / admin-demo

Для показа: Миасс 1 → III квартал 2026 → показатели → расчёт → рейтинг.
Остановить: ./run-demo.sh --stop
После изменения кода: ./run-demo.sh --rebuild
MESSAGE
if (( OPEN_BROWSER )); then
  if command -v xdg-open >/dev/null 2>&1; then
    nohup xdg-open "$URL" >/dev/null 2>&1 </dev/null &
  elif command -v open >/dev/null 2>&1; then
    nohup open "$URL" >/dev/null 2>&1 </dev/null &
  else
    echo "Откройте в браузере: $URL"
  fi
fi
