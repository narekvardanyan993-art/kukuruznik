#!/usr/bin/env python3
"""Тесты правил R14-1…R14-4 (studio_rules14) и cut_best. Без моделей и без сети: python3 tools/test_studio_rules14.py"""
import os, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testenv as E
E.need_module('scipy')
import studio_rules14 as R
import cut_best as C

ok = 0; bad = 0
def check(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print('FAIL', name)

rng = np.random.default_rng(1)
def scene(seed, h=192, w=108):
    r = np.random.default_rng(seed)
    base = nd_blur(r.uniform(0, 255, (h // 8, w // 8)))
    return np.kron(base, np.ones((8, 8)))[:h, :w].astype(np.float32)
def nd_blur(x):
    from scipy import ndimage as nd
    return nd.gaussian_filter(x, 1.0) * 1.0

# ---------- R14-1 SWIPE ----------
A, B = scene(1), scene(2)
def clip(pics, fps=30):
    out = []
    for p, n in pics: out += [p] * n
    return np.stack(out)
smear = np.roll(A, 30, axis=1) * 0.5 + A * 0.5
fr_same = clip([(A, 30), (smear, 2), (np.roll(A, 60, axis=1) * 0.3 + A * 0.7, 1), (A, 40)])
col, rows = R.swipe_gate(frames=fr_same)
check('swipe: тот же кадр после свайпа = red', col == 'red' and rows and rows[0]['col'] == 'red')
fr_new = clip([(A, 30), (smear, 2), (B * 0.5 + A * 0.5, 1), (B, 40)])
col, rows = R.swipe_gate(frames=fr_new)
check('swipe: новый кадр = green', col == 'green' and len(rows) >= 1)
fr_double = clip([(A, 30), (smear, 2), (B, 12), (np.roll(B, 30, axis=1), 2), (scene(3), 40)])
col, rows = R.swipe_gate(frames=fr_double)
check('swipe: два свайпа за 0,4 с = red', col == 'red' and any('второй свайп' in r['why'] for r in rows))
col, rows = R.swipe_gate(frames=fr_same, swipes=[1.05])
check('swipe: по явному списку свайпов', col == 'red' and len(rows) == 1)
drift = np.stack([np.roll(A, i // 6, axis=1) for i in range(90)])
col, rows = R.swipe_gate(frames=drift)
check('swipe: медленный дрейф камеры — не свайп', col == 'green')
check('aligned_diff: сдвиг на 4 px ≈ та же картинка', R.aligned_diff(A, np.roll(A, 4, axis=1)) < R.SAME_RED)
check('aligned_diff: другая картинка > порога', R.aligned_diff(A, B) > R.SAME_YEL)

# ---------- R14-2 CUT ----------
H, W = 400, 300
yy, xx = np.mgrid[:H, :W]
disk = (((yy - 200) / 120) ** 2 + ((xx - 150) / 90) ** 2 <= 1).astype(np.float32)
rgb = np.zeros((H, W, 3), np.uint8); rgb[...] = (60, 120, 230)           # небо
rgb[disk > 0.5] = (200, 190, 170)                                        # здание
col, why, m = R.cut_gate(disk, rgb)
check('cut: ровный силуэт = green', col == 'green')
check('cut: метрики есть', all(k in m for k in ('jag', 'fringe', 'leak', 'mush', 'side', 'top', 'boxfill')))
noise = disk * (rng.uniform(0, 1, disk.shape) > 0.35)
from scipy import ndimage as nd
edge = disk.astype(bool) ^ nd.binary_erosion(disk.astype(bool), iterations=8)
jag = np.where(edge, noise, disk)
col, why, m = R.cut_gate(jag, rgb)
check('cut: рваный край = red', col == 'red' and (m['jag'] > R.CUT_LIMITS['jag'][1] or m['fringe'] > R.CUT_LIMITS['fringe'][1]))
halo = nd.binary_dilation(disk > 0.5, iterations=4).astype(np.float32)
col, why, m = R.cut_gate(halo, rgb)
check('cut: ореол неба 4 px = red по leak', m['leak'] is not None and m['leak'] > R.CUT_LIMITS['leak'][1] and col == 'red')
full = np.ones((H, W), np.float32); full[:5] = 0
col, why, m = R.cut_gate(full, rgb)
check('cut: «вырез» = всё фото → карточка', col == 'red' and any('фото целиком' in w for w in why))
side = np.zeros((H, W), np.float32); side[100:390, 0:150] = 1
col, why, m = R.cut_gate(side, rgb)
check('cut: обрезан боком кадра = red', col == 'red' and any('боком' in w for w in why))
smear_a = nd.gaussian_filter(disk, 12)
col, why, m = R.cut_gate(smear_a, rgb)
check('cut: размазня по краю = red', col == 'red' and m['mush'] > R.CUT_LIMITS['mush'][1])
arch = disk.copy(); arch[180:220, 130:170] = 0
col, why, m = R.cut_gate(arch, rgb)
check('cut: арка насквозь 2 % = только yellow', col == 'yellow' and m['holes'] < R.CUT_LIMITS['holes'][1])
two = disk.copy(); two[20:60, 10:50] = 1; two[340:380, 250:290] = 1
col, why, m = R.cut_gate(two, rgb)
check('cut: 3 куска = red', col == 'red' and m['parts'] == 3)
kind, out, why = R.cut_or_card(rgb, jag)
check('cut_or_card: красный → фото целиком', kind == 'card' and out.shape == rgb.shape)
kind, out, why = R.cut_or_card(rgb, disk)
check('cut_or_card: зелёный → RGBA', kind == 'cut' and out.shape == (H, W, 4))

col, why, m = R.cut_gate(disk, rgb, target_h=700)
check('cut: растяжение ×2,9 = red', col == 'red' and m['upscale'] > 2)
col, why, m = R.cut_gate(disk, rgb, target_h=300)
check('cut: растяжение ×1,25 = ок', col == 'green')

# ---------- agreement ----------
lost = disk.copy(); lost[:220] = 0
ag = R.agreement({'a': disk, 'b': disk, 'c': lost})
check('agreement: модель потеряла верх → IoU < 0,75', ag['c'] < 0.75 and ag['a'] > 0.95)

# ---------- cut_best (маски подставлены, без rembg) ----------
d = tempfile.mkdtemp(); p = os.path.join(d, 'b.png'); Image.fromarray(rgb).save(p)
r = C.cut_best(p, ['m1', 'm2'], masks={'m1': disk, 'm2': disk})
check('cut_best: чистый вырез', r['kind'] == 'cut' and r['rgba'].shape == (H, W, 4) and r['model'] == 'm1')
r = C.cut_best(p, ['m1', 'm2'], masks={'m1': jag * 0 + side, 'm2': disk})
check('cut_best: первая модель красная → берёт вторую', r['kind'] == 'cut' and r['model'] == 'm2')
r = C.cut_best(p, ['m1', 'm2'], masks={'m1': full, 'm2': full})
check('cut_best: обе красные → фото-карточка', r['kind'] == 'card' and r['rgba'] is None)
r = C.cut_best(p, ['m1', 'm2'], masks={'m1': disk, 'm2': lost})
check('cut_best: модели не согласны → yellow', r['col'] == 'yellow' and any('не согласны' in w for w in r['why']))
cl = C.clean(np.maximum(disk, (np.abs(xx - 150) < 2) & (yy < 90) & (yy > 40)).astype(np.float32))
check('clean: тонкий шпиль 4 px отрезан как волосок', cl[60, 150] == 0)
bell = disk.copy(); bell[30:85, 135:165] = 1; bell[80:90, 145:155] = 1
cl = C.clean(bell)
check('clean: колокольня на перемычке 10 px сохранена', cl[50, 150] > 0.5)
dot = disk.copy(); dot[10:14, 10:14] = 1
check('clean: крошка вне здания убрана', C.clean(dot)[12, 12] == 0)
win = disk.copy(); win[200:204, 150:154] = 0
check('clean: окно 4×4 закрыто', C.clean(win)[202, 152] > 0.5)

# ---------- R14-3 VOID ----------
frame = np.full((640, 360, 3), 236, np.uint8)
hero = np.zeros((640, 360), np.float32); hero[200:450, 100:260] = 1
frame[hero > 0.5] = (120, 110, 100)
col, why, info = R.void_gate(frame, hero)
check('void: вырез на пустой бумаге без тени = red', col == 'red' and any('пустоте' in w for w in why))
tex = (np.random.default_rng(5).uniform(150, 220, (320, 180)))
tex = np.kron(nd.gaussian_filter(tex, 1.0), np.ones((2, 2)))[..., None].repeat(3, -1).astype(np.uint8)
tex[452:480, 100:260] = (tex[452:480, 100:260] * 0.6).astype(np.uint8)     # тень под героем
tex[hero > 0.5] = (120, 110, 100)
col, why, info = R.void_gate(tex, hero)
check('void: фото-фон + тень = green', col == 'green' and info['shadow'] > 3)
col, why, info = R.void_gate(frame)
check('void: кадр целиком пустой (без альфы) = red', col == 'red')
blur = np.kron(nd.gaussian_filter(np.random.default_rng(7).uniform(0, 255, (24, 14)), 1.0), np.ones((16, 16)))
blur = nd.gaussian_filter(blur, 10)
check('flat_share: размытое фото — не пустота', R.flat_share(blur) < 0.45)
check('flat_share: ровная бумага — пустота', R.flat_share(np.full((384, 216), 230.0)) > 0.95)
check('flat_share: шум = 0', R.flat_share(np.random.default_rng(2).uniform(0, 255, (192, 108))) < 0.05)

# ---------- R14-4 FINAL ----------
hist = [dict(video='a', final='քարե՞ր, թե՞ տեղ'), dict(video='b', final='Իսկ դուք հիշո՞ւմ եք'),
        dict(video='c', final='Չկա, բայց կա')]
col, why, info = R.final_gate('Շե՞նք, թե՞ հիշողություն', hist)
check('final: та же формула «X или Y?» = red', col == 'red' and 'either_or' in info['formula'])
col, why, info = R.final_gate('Իսկ դուք հիշո՞ւմ եք այն ամառը', hist)
check('final: «а вы помните…» второй раз = red', col == 'red')
col, why, info = R.final_gate('Կրկեսի գմբեթը հիմա ուրիշ քաղաքում է', hist)
check('final: новая мысль = green', col == 'green')
col, why, info = R.final_gate('Չկա, բայց կա', [dict(video='x', final='Կրկեսի գմբեթը հիմա ուրիշ է')])
check('final: только девиз = yellow (подпись, не мысль)', col == 'yellow')
col, why, info = R.final_gate('Камни или место?', [dict(video='g', final='Что это: камни или место?')])
check('final: русский вариант формулы ловится', col == 'red')
check('final: сравнивает только последние 5', R.final_gate('քարե՞ր, թե՞ տեղ', hist + [dict(final=f'новая мысль {i}') for i in range(5)])[0] == 'green')
tmp = os.path.join(d, 'f.json'); R.add_final('v', 'тест', '2026-12-20', tmp)
check('finals: реестр дописывается', R.load_finals(tmp)[-1]['final'] == 'тест')
real = R.load_finals()
check('finals.json: в репо 5 записей с текстом', len(real) >= 5 and all(x['final'] for x in real))

print(f'{ok}/{ok + bad}')
sys.exit(1 if bad else 0)
