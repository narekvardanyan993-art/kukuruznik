#!/usr/bin/env python3
"""Второй шрифт бренда роликов — Noto Sans Armenian (SIL OFL 1.1) из системной коллекции macOS
/System/Library/Fonts/NotoSansArmenian.ttc → content/remotion/fonts/NotoSansArmenian-<Вес>.woff2.
Запуск (один раз, файлы лежат в git): python3 content/remotion/fonts/extract_fonts.py
Нужно: pip install fonttools brotli."""
import os
import sys

from fontTools.ttLib import TTCollection

SRC = "/System/Library/Fonts/NotoSansArmenian.ttc"
HERE = os.path.dirname(os.path.abspath(__file__))
WANT = ("Black", "Bold", "Medium")

if not os.path.exists(SRC):
    sys.exit(f"нет {SRC} — взять Noto Sans Armenian с https://github.com/notofonts/armenian (OFL)")
for f in TTCollection(SRC).fonts:
    full = f["name"].getDebugName(4)
    lic = f["name"].getDebugName(13) or ""
    for w in WANT:
        if full == "Noto Sans Armenian " + w:
            if "Open Font License" not in lic:
                sys.exit("лицензия не OFL: " + full)
            f.flavor = "woff2"
            out = os.path.join(HERE, "NotoSansArmenian-" + w + ".woff2")
            f.save(out)
            print("ok", os.path.basename(out), os.path.getsize(out))
