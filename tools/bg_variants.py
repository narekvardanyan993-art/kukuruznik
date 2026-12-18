#!/usr/bin/env python3
"""Три варианта фона роликов по эталонам Нарека 18.12 (p1, p2, p3 — report/refs/narek-1812/README.md) — картинки для выбора.

  python3 tools/bg_variants.py [--out report/refs/narek-1812]  → bg-1.jpg, bg-2.jpg, bg-3.jpg (1080×1920) + bg-compare.jpg

На каждом — наша карточка (настоящее фото из пула g-afrikyan, рамка-паспарту look_ac, тень слоями SHADOW_LAYERS)
и плашка субтитров нашего вида (тёмная плашка #1D1714, ключ на #C8412B, NSA-Black 80). Всё важное — в окне смысла x 120–880, y 300–1240.
Фон — только кодом (графика ролика, решение 18.11): бумага, сетка, свет, пятна. Чужой графики нет.
Функции bg_grid / bg_window / bg_glow отдают фон кадра t (np.float32 H×W×3) — после выбора Нарека look_ac берёт одну из них.
"""
import math, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import look_ac as L  # noqa: E402

W, H = 1080, 1920
ROOT = Path(__file__).resolve().parents[1]


def _grain(seed, amp):
    r = np.random.default_rng(seed).normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    r = np.asarray(Image.fromarray(r).resize((W, H), Image.BILINEAR))
    return r[..., None] * amp


def _lines(step, width, phase_x=0.0, phase_y=0.0, dash=None):
    """маска сетки 0..1 с долями пикселя (сглаженные линии)"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    def m(v, ph):
        d = np.abs(((v - ph) % step) - step / 2)
        return np.clip(width / 2 + 0.5 - (step / 2 - d), 0, 1)
    gx, gy = m(x, phase_x), m(y, phase_y)
    if dash:
        on, off = dash
        gx *= (((y - phase_y) % (on + off)) < on)
        gy *= (((x - phase_x) % (on + off)) < on)
    return np.maximum(gx, gy)


def _arc(cx, cy, r, w, blur):
    a = Image.new('L', (W, H), 0)
    ImageDraw.Draw(a).ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=w)
    return np.asarray(a.filter(ImageFilter.GaussianBlur(blur)), np.float32)[..., None] / 255


def bg_grid(t=0.0):
    """bg-1 «Сетка» по p1: тёплая серая бумага, сетка 63 px (как p1: 42 px на 720), линия 2 px −7 % тона, две большие мягкие дуги −3 %.
    Движение (в ролике): сетка стоит; дуги поворачиваются ≤ 4°/с вокруг центра окна смысла — фон «живёт», не отвлекая."""
    base = np.array([226, 221, 212], np.float32)           # p1 #dadada, у нас теплее (бумага музея)
    f = np.ones((H, W, 3), np.float32) * base
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = np.clip(np.hypot((x - 500) / W, (y - 770) / H) / 0.75, 0, 1)[..., None]
    f *= 1 - 0.06 * vig ** 2
    f -= _lines(63, 2.0, 500 % 63, 770 % 63)[..., None] * 16
    a = math.radians(4 * t)
    for cx, cy, r in ((-160, 1500, 900), (1250, 260, 760)):
        rx, ry = 500 + (cx - 500) * math.cos(a) - (cy - 770) * math.sin(a), 770 + (cx - 500) * math.sin(a) + (cy - 770) * math.cos(a)
        f -= _arc(rx, ry, r, 70, 6) * 7
    return f + _grain(1, 2.0)


def bg_window(t=0.0):
    """bg-2 «Свет из окна» по p2: почти белая тёплая бумага, косые полосы света (угол 35°, период 300 px, ±3 % яркости, мягкие),
    пунктирная сетка только под карточкой (растворяется к краям), серая дуга в углах −7 %. Движение: полосы ползут 6 px/с (p2 ≈ стоят)."""
    base = np.array([244, 240, 232], np.float32)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (x * math.cos(math.radians(35)) + y * math.sin(math.radians(35)) + 6 * t) / 300.0
    band = 0.5 + 0.5 * np.sin(2 * math.pi * u) ** 3                # полоса света с длинной полутенью
    f = np.ones((H, W, 3), np.float32) * base * (0.955 + 0.06 * band)[..., None]
    g = _lines(60, 1.6, 500 % 60, 700 % 60, dash=(8, 7))
    fade = np.clip(1 - np.hypot((x - 500) / 640, (y - 720) / 760), 0, 1) ** 1.2
    f -= (g * fade)[..., None] * 30
    f -= _arc(0, 0, 330, 34, 3) * 18
    f -= _arc(W, H, 330, 34, 3) * 18
    return np.minimum(f + _grain(2, 1.6), 255)


def bg_glow(t=0.0):
    """bg-3 «Тёплые пятна» по p3 (светлая тема) + p1: кремовая бумага #EFE9DF, 2 больших размытых пятна (терракота и пыльная роза,
    радиус 520–560 px, смешение 55–62 % в центре), точечная сетка 36 px. Движение: пятна дрейфуют по кругу 25 px за 6 с (p3 ≈ 15–40 px за план)."""
    base = np.array([239, 233, 223], np.float32)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    f = np.ones((H, W, 3), np.float32) * base
    for (cx, cy, r, col, k, ph) in ((160, 480, 560, (226, 138, 110), 0.62, 0.0), (920, 1180, 520, (238, 170, 112), 0.55, 2.1)):
        cx += 25 * math.cos(2 * math.pi * t / 6 + ph); cy += 25 * math.sin(2 * math.pi * t / 6 + ph)
        d = np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * (r * 0.55) ** 2))[..., None]
        f = f * (1 - k * d) + np.array(col, np.float32) * k * d
    dots = np.zeros((H, W), np.float32)
    dy, dx = (y - 770) % 36, (x - 500) % 36
    dots[(np.minimum(dx, 36 - dx) < 1.6) & (np.minimum(dy, 36 - dy) < 1.6)] = 1
    f -= np.asarray(Image.fromarray((dots * 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(0.6)), np.float32)[..., None] / 255 * 18
    return f + _grain(3, 1.8)


VARIANTS = [('bg-1', 'Сетка (по p1)', bg_grid), ('bg-2', 'Свет из окна (по p2)', bg_window), ('bg-3', 'Тёплые пятна (по p3)', bg_glow)]


def plate_line(fr, words, key, cy, size=80):
    """одна строка субтитров нашего вида по центру окна смысла: тёмная плашка, ключевое слово на красной"""
    d = ImageDraw.Draw(fr)
    sp = L._f(size).getlength(' ')
    ws = [L.tlen(w, size) for w in words]
    total = sum(ws) + sp * (len(words) - 1)
    x = L.CX - total / 2
    top, bot = L.ink_band(size)
    y0 = cy - (bot - top) / 2 - top
    lay = Image.new('RGBA', fr.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    m = L.MARGIN
    dl.rounded_rectangle((x - m, y0 + top - m, x + total + m, y0 + bot + m), 12, fill=L.PLATE + (255,))
    xx = x
    for w, wl in zip(words, ws):
        if w == key:
            dl.rounded_rectangle((xx - 10, y0 + top - m + 6, xx + wl + 10, y0 + bot + m - 6), 10, fill=L.KEY_RED + (255,))
        xx += wl + sp
    fr.alpha_composite(lay)
    xx = x
    for w, wl in zip(words, ws):
        L.draw_text(d, (xx, y0), w, size, L.WHITE)
        xx += wl + sp
    return (x - m, y0 + top - m, x + total + m, y0 + bot + m)


def compose(bgf, label):
    fr = Image.fromarray(np.clip(bgf + 0.5, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    L.POOL = 'work/archive-pool/afrikyan/'
    L.SHADOW_MODE = 'layered'
    card = L.card_src('afr_03_yerevan_house_of_afrikyans_panoramio.jpg', 680, 740, border=22)
    L.put_card(fr, card, 500, 690, -2.0, 1.0)
    box = plate_line(fr, ['Ի՞նչ', 'կար'], 'կար', 1165)
    assert L.MEAN['x0'] <= box[0] and box[2] <= L.MEAN['x1'] and box[3] <= L.MEAN['y1'], box
    d = ImageDraw.Draw(fr)
    d.text((40, 40), label, font=L._fl(40), fill=(90, 80, 70))      # подпись варианта — вне окна смысла, только на картинке выбора
    return fr.convert('RGB')


def main(argv):
    out = Path(argv[argv.index('--out') + 1]) if '--out' in argv else ROOT / 'report/refs/narek-1812'
    out.mkdir(parents=True, exist_ok=True)
    ims = []
    for name, label, fn in VARIANTS:
        im = compose(fn(0.0), f'{name} · {label}')
        im.save(out / f'{name}.jpg', quality=92)
        ims.append(im)
        print(out / f'{name}.jpg')
    S = Image.new('RGB', (3 * 540 + 40, 960 + 20), (30, 30, 30))
    for i, im in enumerate(ims):
        S.paste(im.resize((540, 960), Image.LANCZOS), (10 + i * 550, 10))
    S.save(out / 'bg-compare.jpg', quality=90)
    print(out / 'bg-compare.jpg')


if __name__ == '__main__':
    main(sys.argv[1:])
