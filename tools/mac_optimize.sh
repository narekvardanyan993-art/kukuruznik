#!/bin/bash
# Мини-оптимизатор Мака (без ИИ). Запуск: launchd am.chka.optimize (при входе + каждую ночь в 05:00) или руками:
#   bash tools/mac_optimize.sh [--dry-run]
# Что делает (и больше НИЧЕГО не удаляет):
#  (а) клоны Chrome <DARWIN_USER_TEMP_DIR>/../X/com.google.Chrome.code_sign_clone: ТОЛЬКО когда Google Chrome не запущен
#      (урок 28.11: чистка при открытом Chrome сломала расширение Claude) — старше 2 суток, кроме 2 новейших;
#  (б) временные файлы сборок прямо в DARWIN_USER_TEMP_DIR старше 1 суток: remotion-* puppeteer_dev_chrome_profile-* stanok-* chka-gate-* p5-site-* playwright*
#      (профиль puppeteer при запущенном Chrome не трогаем — он может быть чьим-то живым);
#  (в) отчёт: свободно на диске, своп, топ-5 процессов по памяти → _private/runs/mac-optimize.log;
#      строка для заставки «Мак: свободно N ГБ» → _private/runs/mac-free.txt.
# Для тестов: MAC_OPT_CLONES, MAC_OPT_TMP, MAC_OPT_OUT (папка логов), MAC_OPT_CHROME=1|0 (Chrome запущен / нет).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${MAC_OPT_OUT:-$ROOT/_private/runs}"
TMPD="${MAC_OPT_TMP:-$(getconf DARWIN_USER_TEMP_DIR)}"
CLONES="${MAC_OPT_CLONES:-$TMPD/../X/com.google.Chrome.code_sign_clone}"
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1
LOG="$OUT/mac-optimize.log"
mkdir -p "$OUT" || exit 1

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }
free_gb() { df -k / | awk 'NR==2 {printf "%d", $4/1048576}'; }
chrome_running() {
  if [ -n "${MAC_OPT_CHROME:-}" ]; then [ "$MAC_OPT_CHROME" = "1" ]; return; fi
  pgrep -x "Google Chrome" >/dev/null 2>&1
}
# удалить (или показать при --dry-run) один путь; симлинки не трогаем
drop() { [ -L "$1" ] && { log "  пропуск симлинка: $1"; return; }; if [ "$DRY" = 1 ]; then log "  [dry-run] удалил бы: $1"; else rm -rf -- "$1"; fi; }

before="$(free_gb)"
log "== старт$([ "$DRY" = 1 ] && echo ' (dry-run)'); свободно $before ГБ"

# (а) клоны Chrome
if chrome_running; then
  log "клоны Chrome: Chrome запущен — пропуск (28.11 уборка при открытом Chrome сломала расширение Claude)"
elif [ -d "$CLONES" ]; then
  total="$(ls -1 "$CLONES" | wc -l | tr -d ' ')"; n=0
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    p="$CLONES/$name"
    if [ -n "$(find "$p" -maxdepth 0 -mmin +2880 2>/dev/null)" ]; then drop "$p"; n=$((n+1)); fi
  done < <(ls -1t "$CLONES" | tail -n +3)     # 2 новейших пропускаем
  log "клоны Chrome: было $total, убрано $n (старше 2 суток, 2 новейших оставлены)"
else
  log "клоны Chrome: папки нет — нечего чистить"
fi

# (б) временные файлы сборок
if [ -d "$TMPD" ] && [ "$TMPD" != "/" ]; then
  k=0; chrome_running && chrome=1 || chrome=0
  while IFS= read -r -d '' p; do
    case "$(basename "$p")" in
      puppeteer_dev_chrome_profile-*) [ "$chrome" = 1 ] && { log "  пропуск (Chrome запущен): $p"; continue; } ;;
    esac
    drop "$p"; k=$((k+1))
  done < <(find "$TMPD" -mindepth 1 -maxdepth 1 \( -name 'remotion-*' -o -name 'puppeteer_dev_chrome_profile-*' -o -name 'stanok-*' -o -name 'chka-gate-*' -o -name 'p5-site-*' -o -name 'playwright*' \) -mmin +1440 -print0 2>/dev/null)
  log "временные файлы сборок: убрано $k (старше 1 суток)"
fi

# (в) отчёт
after="$(free_gb)"
{
  echo "  диск: свободно $after ГБ (до чистки $before)"
  echo "  своп: $(sysctl -n vm.swapusage 2>/dev/null || echo н/д)"
  echo "  топ-5 по памяти:"
  ps -Axo rss=,comm= 2>/dev/null | sort -rn | head -5 | while read -r rss comm; do echo "    $((rss/1024)) МБ  ${comm##*/}"; done
} >> "$LOG"
echo "Мак: свободно $after ГБ" > "$OUT/mac-free.txt"
# журнал не растёт бесконечно
if [ "$(wc -l < "$LOG")" -gt 600 ]; then tail -n 400 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"; fi
exit 0
