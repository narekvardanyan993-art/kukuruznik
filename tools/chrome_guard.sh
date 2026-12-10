#!/bin/bash
# Сторож рабочего Chrome «C» (порт 9222). Код 0 — отвечает (или поднят), 1 — не поднялся за ~30 с.
# Нет ответа → пустой файл ~/chka-helper/inbox/agent-chrome (его подхватывает хелпер);
# через 12 с без отклика — запасной запуск тем же профилем ~/chka-helper/chrome-agent (профиль Нарека не трогаем).
# Лог — _private/runs/chrome-guard.log. Вызов: bash tools/chrome_guard.sh
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG="$ROOT/_private/runs/chrome-guard.log"; mkdir -p "$(dirname "$LOG")"
H="$HOME/chka-helper"; URL=http://127.0.0.1:9222/json/version
up() { curl -s -m 3 "$URL" 2>/dev/null | grep -q Browser; }
lg() { echo "$(date '+%F %T') $*" >> "$LOG"; }
# Фокус Нарека не трогаем: запуск только `open -g` (в фоне) и с флагами против душения фоновых вкладок. Окно никогда не активируем.
FLAGS=(--user-data-dir="$H/chrome-agent" --remote-debugging-port=9222 --no-first-run --no-default-browser-check --disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows)
busy() { pgrep -f "tools/(publish_social|google_jobs|google_pool|google_fleet|comments_collect|stats_collect|pin_comment|trend_sounds|notebook_audit)" >/dev/null 2>&1; }
if up; then
  if ! busy; then n=$(node "$ROOT/tools/chrome_tabs_blank.mjs" 2>/dev/null); [ "${n:-0}" != 0 ] && lg "задач нет: $n вкладок закрыто (соцсети и лишние about:blank)"; fi
  lg "ok: 9222 отвечает"; exit 0
fi
lg "9222 молчит, кладу inbox/agent-chrome"
mkdir -p "$H/inbox"; : > "$H/inbox/agent-chrome"
for i in $(seq 1 30); do
  sleep 1
  if up; then lg "поднят за $i с"; exit 0; fi
  if [ "$i" = 12 ]; then
    lg "хелпер не откликнулся за 12 с, запасной запуск"
    open -g -na "Google Chrome" --args "${FLAGS[@]}" file:///Users/narekvardanyan/chka-helper/idle/index.html
  fi
done
lg "FAIL: 9222 не поднялся за 30 с"; exit 1
