#!/bin/bash
# Еженедельная резервная копия важного в Google Drive аккаунта pro.gemini.one1 (папка chka-backup/).
# rsync без удаления на стороне Drive. Секреты не копируются никогда.
# Запуск: tools/backup_weekly.sh [--dry-run] [--force-mirror]
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DRY=""; FORCE=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY="--dry-run" ;;
    --force-mirror) FORCE=1 ;;
  esac
done
LOG="$REPO/report/backup/last.log"; mkdir -p "$REPO/report/backup"
log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

# 1. Путь Drive: только pro.gemini.one1, основной аккаунт не трогаем
DRIVE=""
for d in "$HOME"/Library/CloudStorage/GoogleDrive-pro.gemini.one1*; do
  if [ -d "$d" ]; then DRIVE="$d"; break; fi
done
if [ -z "$DRIVE" ]; then log "СТОП: GoogleDrive-pro.gemini.one1* не найден в ~/Library/CloudStorage"; exit 2; fi
ROOT="$DRIVE/My Drive"
[ -d "$ROOT" ] || ROOT="$DRIVE/Мой диск"
if [ ! -d "$ROOT" ]; then log "СТОП: нет My Drive / Мой диск в $DRIVE"; exit 2; fi
DEST="$ROOT/chka-backup"

# 2. Режим Drive: Mirror хранит копию на Маке -> не запускаем
MODE=$(defaults read com.google.drivefs.settings MirrorPath 2>/dev/null || true)
if { [ -n "$MODE" ] || [ -d "$HOME/Google Drive" ]; } && [ "$FORCE" = 0 ]; then
  log "СТОП: похоже на режим Mirror (MirrorPath='$MODE'); нужен Stream, либо --force-mirror"
  exit 3
fi

# 3. Свободное место на Маке (бэкап не должен его съедать)
mac_free() { df -k "$HOME" | awk 'NR==2{print int($4/1024)}'; }  # МБ
F0=$(mac_free); MAXDROP=1500
log "старт; Drive=$DRIVE; свободно на Маке ${F0} МБ"
mkdir -p "$DEST" 2>/dev/null || { log "СТОП: нет записи в $DEST"; exit 2; }

# 4. Исключения (секреты, профили браузеров, мусор)
EXC=(--exclude='.claude-b-token' --exclude='*.key' --exclude='google-pool*.json'
  --exclude='*.pem' --exclude='.env*' --exclude='.DS_Store' --exclude='node_modules/'
  --exclude='.venv*/' --exclude='chrome-agent/' --exclude='*profile*/'
  --exclude='Cookies*' --exclude='Login Data*' --exclude='__pycache__/')

step() {  # step <имя> <src> <dst> [доп. опции rsync]
  local name="$1" src="$2" dst="$3"; shift 3
  if [ ! -e "$src" ]; then log "пропуск $name: нет $src"; return 0; fi
  mkdir -p "$dst" 2>/dev/null
  log "-> $name"
  rsync -rltD --size-only --partial --no-perms --no-owner --no-group $DRY "${EXC[@]}" "$@" "$src" "$dst" >>"$LOG" 2>&1
  local rc=$?
  [ $rc -ne 0 ] && log "!! $name rc=$rc"
  local drop=$(( F0 - $(mac_free) ))
  if [ "$drop" -gt "$MAXDROP" ] && [ -z "$DRY" ]; then
    log "СТОП: свободное место на Маке упало на ${drop} МБ (>${MAXDROP}): Drive кэширует локально"
    exit 4
  fi
  return 0
}

# 5. Порядок: самое ценное первым
step "журнал" "$REPO/chka-log.md" "$DEST/"
step "уроки" "$REPO/lessons.md" "$DEST/"
step "work" "$REPO/work/" "$DEST/work/" --exclude='*.mov' --exclude='*.tmp' --exclude='_tmp*/' --exclude='cache/' --exclude='.cache/'
for t in "$REPO"/tests/*/; do
  s=$(basename "$t")
  [ "$s" = local ] && continue
  [ -f "$t/building.json" ] && step "tests/$s/building.json" "$t/building.json" "$DEST/tests/$s/"
  [ -d "$t/frames" ] && step "tests/$s/frames" "$t/frames/" "$DEST/tests/$s/frames/"
done
# _private: runs/*.log старше 30 дней не берём
OLD=$(mktemp)
(cd "$REPO/_private" 2>/dev/null && find runs -name '*.log' -mtime +30 2>/dev/null) > "$OLD"
step "_private" "$REPO/_private/" "$DEST/_private/" --exclude-from="$OLD"
rm -f "$OLD"

date '+%F %T' > "$LOG.stamp"
log "готово; объём копии: $(du -sh "$DEST" 2>/dev/null | cut -f1); на Маке свободно $(mac_free) МБ"
