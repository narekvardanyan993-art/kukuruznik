#!/bin/bash
# Мини-оптимизатор Мака (без ИИ). Запуск: launchd am.chka.optimize (при входе + каждую ночь в 05:00) или руками:
#   bash tools/mac_optimize.sh [--dry-run] [--list ФАЙЛ.md]   (--list: ничего не удалять, записать список с размерами)
# Что делает (и больше НИЧЕГО не удаляет; решение Нарека 17.12 — автоудаление навсегда по этим точным правилам):
#  (а) клоны Chrome <DARWIN_USER_TEMP_DIR>/../X/com.google.Chrome.code_sign_clone: ТОЛЬКО когда Google Chrome не запущен
#      (урок 28.11: чистка при открытом Chrome сломала расширение Claude) — старше 2 суток, кроме 2 новейших;
#  (б) временные файлы сборок прямо в DARWIN_USER_TEMP_DIR старше 1 суток: remotion-* puppeteer_dev_chrome_profile-* stanok-* chka-gate-* p5-site-* playwright*
#      (профиль puppeteer при запущенном Chrome не трогаем — он может быть чьим-то живым);
#  (в) отчёт: свободно на диске, своп, топ-5 процессов по памяти → _private/runs/mac-optimize.log;
#      строка для заставки «Мак: свободно N ГБ» → _private/runs/mac-free.txt;
#  (г) content/out/<имя>.mp4 роликов из _private/meta-done.tsv (дата<TAB>имя) — через 3 дня после выхода
#      (сцена .json, обложка, подпись остаются — ролик пересобирается);
#  (д) content/out/_v2/<имя>/ и содержимое content/out/_prev/ — старше 2 дней (и внутри ничего свежее);
#  (е) report/<папка> старше 7 дней (и внутри ничего свежее), КРОМЕ refs lessons-yt video-vision voice-* icons-* moves-library launchd script-train optimize-*.
#  Каждое удаление — строка с размером в mac-optimize.log.
# Для тестов: MAC_OPT_ROOT (корень репозитория), MAC_OPT_CLONES, MAC_OPT_TMP, MAC_OPT_OUT (папка логов), MAC_OPT_CHROME=1|0 (Chrome запущен / нет).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${MAC_OPT_OUT:-$ROOT/_private/runs}"
TMPD="${MAC_OPT_TMP:-$(getconf DARWIN_USER_TEMP_DIR)}"
CLONES="${MAC_OPT_CLONES:-$TMPD/../X/com.google.Chrome.code_sign_clone}"
DRY=0; LISTF=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --list) DRY=1; shift; LISTF="${1:-}"; [ -n "$LISTF" ] || { echo "--list ФАЙЛ" >&2; exit 2; } ;;
  esac
  shift
done
ROOT="${MAC_OPT_ROOT:-$ROOT}"
LOG="$OUT/mac-optimize.log"
mkdir -p "$OUT" || exit 1

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }
free_gb() { df -k / | awk 'NR==2 {printf "%d", $4/1048576}'; }
chrome_running() {
  if [ -n "${MAC_OPT_CHROME:-}" ]; then [ "$MAC_OPT_CHROME" = "1" ]; return; fi
  pgrep -x "Google Chrome" >/dev/null 2>&1
}
size_mb() { du -sk -- "$1" 2>/dev/null | awk '{printf "%.1f", $1/1024}'; }
# удалить (или показать при --dry-run / --list) один путь; симлинки не трогаем
drop() {
  [ -L "$1" ] && { log "  пропуск симлинка: $1"; return; }
  [ -e "$1" ] || return
  local sz; sz="$(size_mb "$1")"
  if [ -n "$LISTF" ]; then echo "| $1 | $sz |" >> "$LISTF"; log "  [список] $1 ($sz МБ)"
  elif [ "$DRY" = 1 ]; then log "  [dry-run] удалил бы: $1 ($sz МБ)"
  else rm -rf -- "$1"; log "  удалено: $1 ($sz МБ)"; fi
}
# внутри пути нет ничего новее N суток
stale_days() { [ -z "$(find "$1" -mmin "-$(( $2 * 1440 ))" -print -quit 2>/dev/null)" ]; }

if [ -n "$LISTF" ]; then
  mkdir -p "$(dirname "$LISTF")"
  printf '# Мак-оптимизатор: что будет удалено (%s)\n\n| путь | МБ |\n|---|---|\n' "$(date '+%Y-%m-%d %H:%M')" > "$LISTF"
fi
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

# (г) готовые ролики: mp4 через 3 дня после выхода (список выхода — _private/meta-done.tsv: дата<TAB>имя)
DONE="$ROOT/_private/meta-done.tsv"; g=0
if [ -f "$DONE" ]; then
  now="$(date +%s)"
  while IFS=$'\t' read -r d name _; do
    [[ "$d" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || continue
    [[ "$name" =~ ^[A-Za-z0-9._-]+$ ]] || continue
    # BSD date (Мак), иначе GNU date (Linux, облако) — T16: раньше на Linux дата не читалась и ролик не убирался
    ep="$(date -j -f '%Y-%m-%d %H:%M:%S' "$d 00:00:00" +%s 2>/dev/null || date -d "$d 00:00:00" +%s 2>/dev/null)" || continue
    [ $(( now - ep )) -ge $(( 3 * 86400 )) ] || continue
    f="$ROOT/content/out/$name.mp4"
    [ -f "$f" ] && { drop "$f"; g=$((g+1)); }
  done < "$DONE"
fi
log "ролики mp4 (вышли ≥ 3 дней назад): $g"

# (д) промежуточные сборки
e=0
if [ -d "$ROOT/content/out/_v2" ]; then
  for p in "$ROOT"/content/out/_v2/*/; do
    p="${p%/}"; [ -d "$p" ] || continue
    stale_days "$p" 2 && { drop "$p"; e=$((e+1)); }
  done
fi
if [ -d "$ROOT/content/out/_prev" ] && [ ! -L "$ROOT/content/out/_prev" ]; then
  for p in "$ROOT"/content/out/_prev/* "$ROOT"/content/out/_prev/.[!.]*; do
    [ -e "$p" ] || [ -L "$p" ] || continue
    stale_days "$p" 2 && { drop "$p"; e=$((e+1)); }
  done
fi
log "промежуточные сборки (_v2/<имя>, _prev) старше 2 дней: $e"

# (е) report/: папки старше 7 дней, кроме защищённых
r=0
if [ -d "$ROOT/report" ] && [ ! -L "$ROOT/report" ]; then
  for p in "$ROOT"/report/*/; do
    p="${p%/}"; [ -d "$p" ] || continue
    case "$(basename "$p")" in
      refs|lessons-yt|video-vision|voice-*|icons-*|moves-library|launchd|script-train|optimize-*) continue ;;
    esac
    stale_days "$p" 7 && { drop "$p"; r=$((r+1)); }
  done
fi
log "report/: папок старше 7 дней: $r"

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
