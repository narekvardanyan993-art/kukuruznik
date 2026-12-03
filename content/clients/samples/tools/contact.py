#!/usr/bin/env python3
"""Контактный лист картинок папки: python3 contact.py <папка> <out.jpg> [колонок] — с именем и размером."""
import os, sys
from PIL import Image, ImageDraw

src, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 6
files = sorted(f for f in os.listdir(src) if f.lower().endswith((".jpg", ".png", ".webp")))
W, H = 300, 360
sheet = Image.new("RGB", (cols * W, ((len(files) + cols - 1) // cols) * H), "white")
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    im = Image.open(os.path.join(src, f))
    w, h = im.size
    im = im.convert("RGB")
    im.thumbnail((W - 10, H - 40))
    x, y = (i % cols) * W, (i // cols) * H
    sheet.paste(im, (x + 5, y + 5))
    d.text((x + 6, y + H - 30), "%s %dx%d" % (f, w, h), fill="black")
sheet.save(out, quality=85)
print(out, len(files))
