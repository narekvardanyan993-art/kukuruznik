#!/bin/zsh
# Meta (Instagram Reels + Facebook) по расписанию без ИИ-агента (разрешение Нарека 12.12 05:45).
# launchd am.chka.metadue запускает в 20:00. Список — _private/meta-due.tsv: строка «ГГГГ-ММ-ДД<TAB>имя» (content/out/<имя>.mp4, -cover.jpg, -caption.txt).
# Уже выложенное — _private/meta-done.tsv. Дубль проверяет и сам publish_social.mjs.
cd /Users/narekvardanyan/chka.am || exit 1
LOG=_private/runs/meta-due.log; DUE=_private/meta-due.tsv; DONE=_private/meta-done.tsv
today=$(TZ=Asia/Yerevan date +%Y-%m-%d)
touch "$DONE"; [ -f "$DUE" ] || exit 0
grep "^$today	" "$DUE" | while IFS=$'\t' read -r d name; do
  grep -q "^$d	$name$" "$DONE" && continue
  echo "$(date '+%F %T') старт $name" >> "$LOG"
  touch /Users/narekvardanyan/chka-helper/inbox/agent-chrome; sleep 25
  if node tools/publish_social.mjs --video "content/out/$name.mp4" --cover "content/out/$name-cover.jpg" \
       --caption "content/out/$name-caption.txt" --platforms meta --go --now >> "$LOG" 2>&1; then
    printf '%s\t%s\n' "$d" "$name" >> "$DONE"; echo "$(date '+%F %T') ГОТОВО $name" >> "$LOG"
  else echo "$(date '+%F %T') ОШИБКА $name" >> "$LOG"; fi
done
