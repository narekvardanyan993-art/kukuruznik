#!/usr/bin/env python3
"""Картинки 1080x1350 для постов Facebook-групп (content/facebook/posts.md).
Только кадрирование готовых рисунков проекта (без текста поверх, ничего не рисуется)."""
import os
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(R, 'content/facebook/img')
W, H = 1080, 1350

def load(p): return Image.open(os.path.join(R, p)).convert('RGB')

def cover(im, cy=0.5, cx=0.5):
    iw, ih = im.size
    if iw / ih > W / H: ch, cw = ih, round(ih * W / H)
    else: cw, ch = iw, round(iw * H / W)
    x = min(max(round(iw * cx - cw / 2), 0), iw - cw)
    y = min(max(round(ih * cy - ch / 2), 0), ih - ch)
    return im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)

JOBS = [
 # (файл, источник, cy)
 ('p1_kuk_1_day.jpg',     'test-assets/frames/v_angle_0.png', 0.42),
 ('p1_kuk_2_sunset.jpg',  'test-assets/frames/v_angle_0_sunset.png', 0.42),
 ('p1_kuk_3_night.jpg',   'test-assets/frames/v_angle_0_night.png', 0.42),
 ('p2_pogos_1_day.jpg',   'tests/pogos-petros/frames/pogos_c.webp', 0.5),
 ('p2_pogos_2_sunset.jpg','tests/pogos-petros/frames/pogos_b_sunset.webp', 0.62),
 ('p3_lenin_1_day.jpg',   'tests/lenin/frames/lenin_1.webp', 0.5),
 ('p3_lenin_2_square.jpg','tests/lenin/frames/lenin_6.webp', 0.45),
 ('p3_lenin_3_night.jpg', 'tests/lenin/frames/lenin_3_night.webp', 0.5),
 ('p4_door_1.jpg',        'tests/pogos-petros/frames/pogos_d.webp', 0.5),
 ('p4_door_2_night.jpg',  'tests/pogos-petros/frames/pogos_d_night.webp', 0.5),
 ('p5_kuk_1.jpg',         'test-assets/frames/v_angle_1.png', 0.5),
 ('p5_kuk_2_night.jpg',   'test-assets/frames/v_angle_1_night.png', 0.5),
]
os.makedirs(OUT, exist_ok=True)
for name, src, cy in JOBS:
    cover(load(src), cy=cy).save(os.path.join(OUT, name), quality=92, optimize=True)
    print(name)
