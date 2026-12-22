#!/usr/bin/env python3
"""Тесты R14-5 CONTENT (Duet A, 21.12). Запуск: python3 tools/test_studio_rules14_content.py [ролик_звартноц_v2.mp4]"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testenv as E
E.need_module('scipy')
from scipy import ndimage as nd
from PIL import Image, ImageDraw, ImageFont
import studio_rules14 as R

ok = bad = 0
def check(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print('FAIL', name)

rng = np.random.default_rng(1)
W, H = 1080, 1920
def paper(v=(236, 228, 210)):
    return np.full((H, W, 3), v, np.uint8)
def blurred_photo():
    x = rng.normal(128, 60, (H // 8, W // 8, 3))
    x = nd.zoom(x, (8, 8, 1), order=1)
    return np.clip(nd.gaussian_filter(x, (25, 25, 0)), 0, 255).astype(np.uint8)
def font(sz):
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf']:
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()
def title(a, text='1970', y=400, sz=150):
    im = Image.fromarray(a); d = ImageDraw.Draw(im); d.text((260, y), text, fill=(30, 30, 30), font=font(sz)); return np.asarray(im)
def photo_card(a, box=(200, 650, 880, 1150)):
    a = a.copy(); x0, y0, x1, y1 = box
    t = rng.integers(0, 255, ((y1 - y0) // 6 + 1, (x1 - x0) // 6 + 1, 3)).astype(np.float32)
    t = nd.zoom(t, (6, 6, 1), order=0)[:y1 - y0, :x1 - x0]
    a[y0:y1, x0:x1] = t.astype(np.uint8); return a
def puzzle(a):
    im = Image.fromarray(a); d = ImageDraw.Draw(im)
    d.rounded_rectangle((150, 600, 500, 950), 40, fill=(30, 30, 30)); d.rounded_rectangle((560, 600, 910, 950), 40, fill=(240, 90, 20))
    d.ellipse((380, 1000, 700, 1200), fill=(240, 90, 20)); return np.asarray(im)

# 1 пустая бумага
c, why, info = R.content_gate(paper()); check('пустая бумага красная', c == 'red')
# 2 только заголовок на бумаге
c, why, info = R.content_gate(title(paper())); check('заголовок на бумаге не зелёный', c in ('red', 'yellow')); check('причина названа', bool(why))
# 3 заголовок на размытом фото
c, why, info = R.content_gate(title(blurred_photo())); check('заголовок на размытом фото не зелёный', c != 'green')
check('размытое фото без заголовка красное', R.content_gate(blurred_photo())[0] == 'red')
# 4 фото-карточка + заголовок
c, why, info = R.content_gate(photo_card(title(paper()))); check('фото-карточка зелёная', c == 'green')
# 5 плоские фигуры с чёткой кромкой (как пазл narek-2)
c, why, info = R.content_gate(puzzle(paper())); check('плоские фигуры зелёные', c == 'green'); check('фигуры посчитаны', info['shapes'] > 0.05)
# 6 содержание вне окна студии не считается
a = paper(); a[1300:1900] = photo_card(paper(), (0, 1300, 1080, 1900))[1300:1900]
check('фото под окном (зона подписей) не спасает', R.content_gate(a)[0] == 'red')
# 7 зерно/пыль не считаются содержанием
a = paper().astype(np.int16); a += rng.integers(-4, 5, a.shape).astype(np.int16); a = np.clip(a, 0, 255).astype(np.uint8)
check('зерно не содержание', R.content_gate(a)[0] == 'red')
# 8 серый кадр 2D тоже работает
check('серый кадр', R.content_gate(paper()[..., 0])[0] == 'red')
# 9 порядок порогов
check('пороги', R.CONTENT_LIM[0] > R.CONTENT_LIM[1] > 0)
# 10 content_share в диапазоне
s = R.content_share(photo_card(paper())); check('доли 0..1', all(0 <= x <= 1 for x in s))

# 11–14 на настоящем ролике (если дан): Звартноц v2 — жёлтый только план 3
mp4 = sys.argv[1] if len(sys.argv) > 1 else '/home/user/zv/zv2.mp4'
if os.path.exists(mp4):
    cuts = [0.0, 2.53, 4.9, 7.33, 9.53, 11.73, 13.93, 16.53, 18.93, 21.33, 23.73, 26.0, 28.73, 30.8]
    col, rows = R.content_gate_mp4(mp4, cuts)
    check('звартноц: итог жёлтый', col == 'yellow')
    check('звартноц: 12 планов (заставка не считается)', len(rows) == 12)
    check('звартноц: жёлтый только план 3', [r['plan'] for r in rows if r['col'] != 'green'] == [3])
    check('звартноц: остальные ≥0,25', min(r['content'] for r in rows if r['plan'] != 3) >= 0.25)
else:
    print('(ролик не дан — 4 теста на настоящем видео пропущены)')
print(f'{ok}/{ok + bad}')
sys.exit(1 if bad else 0)
