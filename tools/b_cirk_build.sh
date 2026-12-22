#!/usr/bin/env bash
# B-ЦИРК: пересборка одной командой, когда есть голос (советник, вторник 22.12).
#   tools/b_cirk_build.sh g-cirk-v1-words.json g-cirk-v1.mp3 ВЫХОД_ПАПКА
# Голос: Roger, одним куском, с метками слов (words.json того же вида, что g-gethsemane-q1-words.json).
# Склейки, слова на экране и звуки встают по меткам слов сами. Без голоса: tools/b_cirk_build.sh cirk-draft-words.json - ПАПКА
set -euo pipefail
WORDS="$1"; VOICE="$2"; OUT="$3"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
python3 "$HERE/b_cirk.py" --words "$WORDS" --work "$OUT"
if [ "$VOICE" = "-" ]; then
  python3 "$HERE/b_cirk_mix.py" "$WORDS" "$OUT/video.mp4" "$OUT/B-CIRK-master.mp4"
else
  python3 "$HERE/b_cirk_mix.py" "$WORDS" "$OUT/video.mp4" "$OUT/B-CIRK-master.mp4" "$VOICE"
fi
ffmpeg -v error -y -i "$OUT/B-CIRK-master.mp4" -c:v libx264 -crf 22 -preset slow -pix_fmt yuv420p -c:a copy -movflags +faststart "$OUT/B-CIRK.mp4"
python3 "$HERE/studio_ruler.py" compare "$OUT/B-CIRK.mp4" || true
echo "готово: $OUT/B-CIRK.mp4"
