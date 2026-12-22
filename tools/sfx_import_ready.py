#!/usr/bin/env python3
"""Звуки из библиотеки готового (library/ready/sfx-wyzowl, CC0) → content/sfx/ в нашем формате.

  python3 tools/sfx_import_ready.py            — сделать недостающие mp3 (есть — пропустить)
  python3 tools/sfx_import_ready.py --dry-run  — список: имя в шаблоне ← файл библиотеки, ничего не пишет
  python3 tools/sfx_import_ready.py --names    — только имена (для events.json и проверок)

Имя в шаблоне: lib_<id через _>-1.mp3 (например lib_writing_pen_write-1.mp3; 1s/2s → short/long).
Формат как у остальных content/sfx: mp3 128k, пик выровнен до −6 dB (тише делает db плана).
mp3 в git не входят (content/.gitignore): FLAC-исходники лежат в library/ready/sfx-wyzowl, этот скрипт пересобирает mp3 на любой машине.
Если есть content/remotion/public/content/sfx — кладёт копию и туда (Remotion читает staticFile).
Лицензия: CC0 (library/ready/sfx-wyzowl/LICENSE); строки — в content/sfx/SOURCES.md, раздел «20.12 библиотека готового».
"""
import json
import os
import re
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(REPO, "library", "ready", "sfx-wyzowl")
SFX = os.path.join(REPO, "content", "sfx")
PUB = os.path.join(REPO, "content", "remotion", "public", "content", "sfx")
PEAK_DB = -6.0


def name_of(lib_id):
    # в имени шаблона только буквы и _ до «-N» (так их узнаёт plan.mjs по SOURCES.md): 1s/2s → short/long
    base = lib_id.replace("1s", "short").replace("2s", "long")
    return "lib_" + base.replace("-", "_") + "-1"


def catalog():
    with open(os.path.join(KIT, "catalog.json"), encoding="utf-8") as f:
        return json.load(f)


def normalize(src, dst):
    ff = shutil.which("ffmpeg")
    if not ff:
        sys.exit("нет ffmpeg")
    r = subprocess.run([ff, "-hide_banner", "-i", src, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    peak = float(re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr).group(1))
    subprocess.run([ff, "-v", "error", "-y", "-i", src, "-af", f"volume={PEAK_DB - peak:.2f}dB", "-c:a", "libmp3lame", "-b:a", "128k", dst], check=True)


def main(argv):
    rows = catalog()
    if "--names" in argv:
        for r in rows:
            print(name_of(r["id"]))
        return 0
    dry = "--dry-run" in argv
    os.makedirs(SFX, exist_ok=True)
    made = 0
    for r in rows:
        n = name_of(r["id"])
        dst = os.path.join(SFX, n + ".mp3")
        src = os.path.join(KIT, r["file"])
        if dry:
            print(f"{n}.mp3 ← {r['file']}  ({r['cat']}, {r['duration']:.2f} с)")
            continue
        if not os.path.exists(dst):
            normalize(src, dst)
            made += 1
        if os.path.isdir(PUB) and not os.path.exists(os.path.join(PUB, n + ".mp3")):
            shutil.copy(dst, PUB)
    if not dry:
        print(f"готово: {made} новых, всего {len(rows)} в content/sfx")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
