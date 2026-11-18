#!/usr/bin/env python3
"""Мягкие звуки для шаблона роликов v3c — ElevenLabs Sound Effects (/v1/sound-generation) на текущем тарифе.

  python3 content/remotion/sfx_eleven.py            — сделать недостающие файлы из списка SOUNDS (есть — пропустить)
  python3 content/remotion/sfx_eleven.py --dry-run  — что уйдёт в ElevenLabs, без запроса

Ключ — только _private/elevenlabs.key, читает tools/vo_eleven.read_key (не печатается, не логируется). Нет ключа — выход 2.
Лицензия: звуки ElevenLabs на платном тарифе можно ставить в свои ролики и посты (как Eleven Music) — строка в content/sfx/SOURCES.md.
После генерации: python3 content/remotion/sfx_check.py <файл> — без свиста (R23), иначе файл в content/sfx/_old/.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools"))
import vo_eleven as V  # noqa: E402  (read_key, api)

SFX = os.path.join(REPO, "content", "sfx")
# имя файла → (описание для генератора, длина, с). Роль по началу имени (plans.mjs SND): paper_ — движение камеры / шторка.
SOUNDS = {
    # paper_slide-1 (лист по столу) вышел шипящим (выше 4 кГц 82 %, −42 dB) — в _old/paper_slide-1_hiss.mp3
    "paper_slide-2.mp3": ("soft light rustle of an old paper photograph moved by hand on a table, short, close, quiet, dry, no whoosh, no wind", 0.6),
    "paper_card-1.mp3": ("a thick cardboard photo card softly placed down on a cloth-covered table, muted low soft tap with a tiny paper rustle, close, dry, no whoosh, no hiss", 0.5),
    # paper_card-2 («открытку согнули») нарастает 0,25 с и шипит 49 % — похоже на свист, в _old/paper_card-2_swish.mp3
}
PEAK_DB = -6.0   # файлы выравниваются по пику, как остальные звуки content/sfx/ (−0 … −9 dB): тише делает SND_GAIN


def normalize(src, dst):
    ff = os.path.join(REPO, "_bin", "ffmpeg")
    ff = ff if os.path.exists(ff) else "ffmpeg"
    r = subprocess.run([ff, "-hide_banner", "-i", src, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    peak = float(re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr).group(1))
    subprocess.run([ff, "-v", "error", "-y", "-i", src, "-af", f"volume={PEAK_DB - peak:.2f}dB", "-c:a", "libmp3lame", "-b:a", "128k", dst], check=True)


def main():
    dry = "--dry-run" in sys.argv
    todo = {k: v for k, v in SOUNDS.items() if not os.path.exists(os.path.join(SFX, k))}
    if not todo:
        print("все звуки уже есть")
        return
    for name, (text, dur) in todo.items():
        body = {"text": text, "duration_seconds": dur, "prompt_influence": 0.6}
        if dry:
            print(f"{name}: {json.dumps(body, ensure_ascii=False)}")
            continue
        key = V.read_key()
        if not key:
            V.no_key()
        data = V.api("POST", "/v1/sound-generation?output_format=mp3_44100_128", key, body)
        raw = os.path.join(SFX, "_old", f"raw-{name}")
        os.makedirs(os.path.dirname(raw), exist_ok=True)
        with open(raw, "wb") as f:
            f.write(data)
        normalize(raw, os.path.join(SFX, name))
        print(f"{name}: {len(data)} байт (сырой — content/sfx/_old/raw-{name})")


if __name__ == "__main__":
    main()
