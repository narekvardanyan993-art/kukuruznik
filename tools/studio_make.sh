#!/usr/bin/env bash
# Студия 2.0 (T04, Duet B, 22.12): НОВЫЙ РОЛИК ОДНОЙ КОМАНДОЙ — один движок «повтора» на грамматике сцен Duet A.
#
#   tools/studio_make.sh content/studio/ИМЯ            # чистовик: при красном гейте стоп (код 1)
#   tools/studio_make.sh content/studio/ИМЯ --draft    # черновик: красное печатается, сборка идёт дальше
#   tools/studio_make.sh content/studio/ИМЯ --mac      # картинка через Remotion (npx remotion render) — на Маке
#
# На входе в папке ролика: story.json (история, рамка, финал), shots.json (устройство образца: планы, типы сцен, приёмы,
# события на словах), голос одним куском — voice.mp3 и voice.words в shots.json, по желанию caption.txt (подпись поста).
# На выходе в content/out/studio/ИМЯ/: ИМЯ.mp4 (60 к/с, −14 LUFS), ИМЯ-cover.jpg, ИМЯ-sheet.jpg, ИМЯ-caption.txt, отчёт гейтов.
# Порядок: раскадровка по голосу → гейты студии → картинка → звук → линейка и паспорт → обложка и подпись.
# Пороги здесь не живут: всё решают tools/studio_gates.py (книга docs/STUDIO-RULES.md) и правила роликов docs/VIDEO.md.
set -euo pipefail
DIR="${1:?папка ролика: content/studio/ИМЯ}"; shift || true
DRAFT=0; MAC=0
for a in "$@"; do case "$a" in --draft) DRAFT=1;; --mac) MAC=1;; *) echo "неизвестный ключ $a"; exit 2;; esac; done
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
SC=content/remotion/src/scenes
NAME="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$DIR/shots.json")"
OUT="content/out/studio/$NAME"; mkdir -p "$OUT"

echo "1/6 раскадровка по голосу: $DIR/shots.json → board.json"
node "$SC/storyboard.mjs" "$DIR/shots.json"

echo "2/6 гейты студии (книга docs/STUDIO-RULES.md)"
set +e
python3 tools/studio_gates.py check "$DIR" > "$OUT/$NAME-gates.txt" 2>&1; G=$?
set -e
grep -E "^(КРАСНЫЙ|ЖЁЛТЫЙ)|красных" "$OUT/$NAME-gates.txt" || true
if [ $G -ne 0 ] && [ $DRAFT -eq 0 ]; then echo "стоп: красные гейты (отчёт $OUT/$NAME-gates.txt); черновик — с --draft"; exit 1; fi

echo "3/6 картинка"
if [ $MAC -eq 1 ]; then
  (cd content/remotion && npx remotion render src/index.ts studio "../../$OUT/$NAME-draft.mp4" --props="$(python3 -I -c 'import json,sys; print(json.dumps({"board": json.load(open(sys.argv[1]))}))' "../../$DIR/board.json")")
else
  node "$SC/preview.mjs" "$DIR/board.json" --sheet --mp4
fi

echo "4/6 звук: голос целиком + звуки событий → −14 LUFS"
VOICE="$(python3 -I -c 'import json,sys; print((json.load(open(sys.argv[1])).get("voice") or {}).get("mp3",""))' "$DIR/shots.json")"
if [ -n "$VOICE" ] && [ -f "$VOICE" ]; then
  node "$SC/mix.mjs" "$DIR/board.json" --video "$OUT/$NAME-draft.mp4"
else
  echo "   голоса $VOICE нет — ролик остаётся немым черновиком ($NAME-draft.mp4)"
  cp "$OUT/$NAME-draft.mp4" "$OUT/$NAME.mp4"
fi

echo "5/6 линейка движения и паспорт ролика"
python3 tools/studio_ruler.py compare "$OUT/$NAME.mp4" > "$OUT/$NAME-ruler.txt" 2>&1 || true
python3 tools/studio_viewer_a.py "$OUT/$NAME.mp4" > "$OUT/$NAME-passport.txt" 2>&1 || echo "   паспорт не собран (нужен scipy): $OUT/$NAME-passport.txt"

echo "6/6 обложка и подпись"
ffmpeg -v error -y -ss 1.5 -i "$OUT/$NAME.mp4" -frames:v 1 -q:v 2 "$OUT/$NAME-cover.jpg"
if [ -f "$DIR/caption.txt" ]; then cp "$DIR/caption.txt" "$OUT/$NAME-caption.txt"; else echo "   подписи нет: положите $DIR/caption.txt"; fi
echo "готово: $OUT/$NAME.mp4 (лист кадров $OUT/$NAME-sheet.jpg, гейты $OUT/$NAME-gates.txt). Ничего не публикуется."
