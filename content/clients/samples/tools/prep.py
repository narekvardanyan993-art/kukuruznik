#!/usr/bin/env python3
"""Подготовка ассетов для рендера (повторяемо, без сети):
  - фото из assets/photos/ → remotion/public/photos/ (длинная сторона ≤ 2400 px, JPEG 92, без EXIF-поворота-сюрпризов)
  - шрифты OFL из репозитория → remotion/public/fonts/
python3 tools/prep.py"""
import os, shutil
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))
SRC = os.path.join(ROOT, "assets", "photos")
DST = os.path.join(ROOT, "remotion", "public", "photos")
FD = os.path.join(ROOT, "remotion", "public", "fonts")
os.makedirs(DST, exist_ok=True)
os.makedirs(FD, exist_ok=True)

for f in sorted(os.listdir(SRC)):
    if not f.lower().endswith((".jpg", ".jpeg", ".png")):
        continue
    out = os.path.join(DST, os.path.splitext(f)[0] + ".jpg")
    im = ImageOps.exif_transpose(Image.open(os.path.join(SRC, f))).convert("RGB")
    im.thumbnail((3600, 3600), Image.LANCZOS)   # короткая сторона пейзажного фото ≥ 1920 — кадр 9:16 без растяжения
    im.save(out, quality=92, subsampling=0)
    print("фото", f, im.size)

for src in ["engine/fonts/NotoSerifArmenian-armenian.woff2", "engine/fonts/NotoSerif-latin.woff2",
            "content/remotion/fonts/NotoSansArmenian-Medium.woff2", "content/remotion/fonts/NotoSansArmenian-Bold.woff2",
            "content/remotion/fonts/LICENSE-OFL.txt"]:
    d = os.path.join(FD, os.path.basename(src))
    if not os.path.exists(d):
        shutil.copyfile(os.path.join(REPO, src), d)
        print("шрифт", os.path.basename(src))
