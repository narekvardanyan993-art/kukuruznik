#!/usr/bin/env python3
"""B-ПОВТОР (Duet B, 20.12): повтор устройства образца t2 на материале «Часовня Гефсимания».

  python3 tools/b_povtor_geth.py --in /path/geth-in --work /path/geth-work --out OUT.mp4 [--procs 4] [--from S --to S]

Вход (--in): g-gethsemane-v3.mp3, g-gethsemane-v3-words.json, zip/work/archive-pool/gethsemane/geth_*.jpg.
Рабочая папка (--work): map.png + map.json (карта Natural Earth, map-big.mjs).
Готовое из library/ready: бумага, зерно, пыль (overlays-own), переходы perlin / directional-easing / fadegrayscale
(gl-transitions, перенесены в numpy один в один по формулам шейдеров), шрифты Noto Serif/Sans Armenian, звуки lib_* (sfx-wyzowl).

Устройство (образец t2, 31 с, 16 склеек, план ≈1,8 с):
  слова появляются по одному под голос (размытие + подъём), ключевое слово — крупная антиква отдельной строкой;
  два мира: тёмный (архив, утрата) и светлый бумажный с миллиметровкой (объяснение); полароиды со скотчем;
  медальон с трещиной; счётчик года крупными цифрами; карта с наездом; «точки уходят» = камни разлетаются;
  финал — одна точка растёт в уцелевший камень. 60 к/с, всё движение каждый кадр. Авторов в кадре нет.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio_fx as fx   # приёмы студии: орбита с глубиной, кисть, призрак, осыпь, шкала лет

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(REPO, 'library', 'ready')
W, H, FPS = 1080, 1920, 60
Q = 6.0          # тёплый вопрос перед девизом (оценка Нарека 05:11, п. 3): голос вопроса g-gethsemane-q1 (5,3 с речи) + выдох; голос девиза сдвинут на Q
VQ = 25.5        # начало голоса вопроса
END = 28.6 + Q
SAFE = (120, 880, 300, 1240)   # окно смысла (П74): текст и всё важное внутри, площадки сами зумят и обрезают
OBJ_SHOTS = {1: 0.70, 2: 0.70, 6: 0.70, 7: 0.70, 8: 0.70, 9: 0.70, 10: 0.70}   # планы с предметами: мельче и в окно

PAPER = np.array([0xF3, 0xEA, 0xD8], np.float32) / 255
INK = np.array([0x1f, 0x18, 0x13], np.float32) / 255
ACCENT = np.array([0x8E, 0x3B, 0x2E], np.float32) / 255
DARK_BG = np.array([0x14, 0x10, 0x0d], np.float32) / 255

# ---------------------------------------------------------------- кривые
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def lin(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= b)

def out_expo(x):
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)

def in_out(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2

def out_cub(x):
    # быстрый старт, мягкая посадка (правка Нарека 01:20: никаких линейных и «разгонов с места»)
    return 1 - (1 - x) ** 3

def out_back(x, k=1.6):
    x -= 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2

def spring(t, t0, dur=0.4):
    return out_back(lin(t, t0, t0 + dur))

# ---------------------------------------------------------------- картинки
ARGS = None
ASSETS = {}

def rgba_from_pil(im):
    a = np.asarray(im.convert('RGBA'), np.float32) / 255
    a[..., :3] *= a[..., 3:4]          # премультипликация
    return a

def place(cv, src, cx, cy, s=1.0, rot=0.0, alpha=1.0):
    """Кладёт премультиплицированный RGBA src центром в (cx, cy), масштаб s, поворот rot (град), прозрачность alpha."""
    if alpha <= 0.002 or s <= 0.001:
        return
    h, w = src.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, s)
    M[0, 2] += cx - w / 2
    M[1, 2] += cy - h / 2
    pts = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ M.T
    x0, y0 = np.floor(pts.min(0)).astype(int)
    x1, y1 = np.ceil(pts.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return
    M2 = M.copy()
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    wa = cv2.warpAffine(src, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    if alpha < 1:
        wa = wa * alpha
    reg = cv[y0:y1, x0:x1]
    reg *= (1 - wa[..., 3:4])
    reg += wa[..., :3]

def cover(cv, img, zoom=1.0, fx=0.5, fy=0.5, rot=0.0, alpha=1.0):
    """Фото на весь кадр: zoom ≥ 1, (fx, fy) — точка фото, которая стоит в центре кадра."""
    h, w = img.shape[:2]
    s = max(W / w, H / h) * zoom
    # держим край фото за краем кадра
    fx = clamp(fx, W / (2 * w * s), 1 - W / (2 * w * s))
    fy = clamp(fy, H / (2 * h * s), 1 - H / (2 * h * s))
    cx = W / 2 + (0.5 - fx) * w * s
    cy = H / 2 + (0.5 - fy) * h * s
    place(cv, img, cx, cy, s, rot, alpha)

def load_photo(name, maxside=2200, tone=None):
    p = os.path.join(ARGS.inp, 'zip', 'work', 'archive-pool', 'gethsemane', name)
    im = Image.open(p).convert('RGB')
    im.thumbnail((maxside, maxside), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    if tone == 'sepia':
        g = a @ np.array([0.299, 0.587, 0.114], np.float32)
        a = np.stack([g * 1.05 + 0.03, g * 0.93 + 0.02, g * 0.78], -1).clip(0, 1)
    out = np.concatenate([a, np.ones(a.shape[:2] + (1,), np.float32)], -1)
    return out

def polaroid(img, width, border=0.06, bottom=0.18):
    """Фото в белой рамке полароида + мягкая тень (премультиплицировано)."""
    h, w = img.shape[:2]
    s = width / w
    ph = int(h * s)
    b = int(width * border)
    fw, fh = width + 2 * b, ph + b + int(width * bottom)
    pad = 60
    canvas = np.zeros((fh + 2 * pad, fw + 2 * pad, 4), np.float32)
    # тень
    sh = np.zeros(canvas.shape[:2], np.float32)
    sh[pad + 18:pad + 18 + fh, pad + 6:pad + 6 + fw] = 0.38
    sh = cv2.GaussianBlur(sh, (0, 0), 18)
    canvas[..., 3] = sh
    frame = np.zeros((fh, fw, 4), np.float32)
    frame[..., :3] = np.array([0.985, 0.975, 0.955], np.float32)
    frame[..., 3] = 1
    photo = cv2.resize(img, (width, ph), interpolation=cv2.INTER_AREA)
    frame[b:b + ph, b:b + width] = photo
    reg = canvas[pad:pad + fh, pad:pad + fw]
    reg *= (1 - frame[..., 3:4])
    reg += frame
    return canvas

def tape(w=170, h=52, rot=0):
    t = np.zeros((h, w, 4), np.float32)
    t[..., :3] = np.array([0.93, 0.88, 0.74], np.float32) * 0.62
    t[..., 3] = 0.62
    t[:, :3] *= 0.6
    t[:, -3:] *= 0.6
    return t

def disc(img, d, ring=True):
    """Круглый медальон из фото диаметра d с тенью."""
    pad = 70
    S = d + 2 * pad
    out = np.zeros((S, S, 4), np.float32)
    sh = np.zeros((S, S), np.float32)
    cv2.circle(sh, (S // 2 + 6, S // 2 + 22), d // 2, 0.45, -1)
    out[..., 3] = cv2.GaussianBlur(sh, (0, 0), 20)
    h, w = img.shape[:2]
    s = d / min(h, w)
    ph = cv2.resize(img, (int(w * s) + 1, int(h * s) + 1), interpolation=cv2.INTER_AREA)
    y0 = (ph.shape[0] - d) // 2
    x0 = (ph.shape[1] - d) // 2
    ph = ph[y0:y0 + d, x0:x0 + d]
    m = np.zeros((d, d), np.float32)
    cv2.circle(m, (d // 2, d // 2), d // 2 - 1, 1.0, -1, lineType=cv2.LINE_AA)
    lay = ph.copy()
    lay[..., :3] *= m[..., None]
    lay[..., 3] = m
    reg = out[pad:pad + d, pad:pad + d]
    reg *= (1 - lay[..., 3:4])
    reg += lay
    if ring:
        rr = np.zeros((S, S), np.float32)
        cv2.circle(rr, (S // 2, S // 2), d // 2, 1.0, 10, lineType=cv2.LINE_AA)
        a = rr[..., None] * 0.95
        out[..., :3] = out[..., :3] * (1 - a) + 0.985 * a
        out[..., 3:4] = out[..., 3:4] * (1 - a) + a
    return out

def vignette(strength):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    return (1 - strength * np.clip(d - 0.45, 0, 1.2) ** 1.6)[..., None]

def grid_paper():
    p = Image.open(os.path.join(LIB, 'overlays-own', 'paper-2.png')).convert('RGB').resize((W, H))
    d = ImageDraw.Draw(p, 'RGBA')
    for x in range(0, W, 36):
        d.line([(x, 0), (x, H)], fill=(31, 24, 19, 26 if x % 180 else 46), width=1)
    for y in range(0, H, 36):
        d.line([(0, y), (W, y)], fill=(31, 24, 19, 26 if y % 180 else 46), width=1)
    return np.asarray(p, np.float32) / 255

def load_video_frames(path, n, size, alpha=False):
    pix = 'rgba' if alpha else 'gray'
    ch = 4 if alpha else 1
    cmd = ['ffmpeg', '-v', 'error']
    if alpha:
        cmd += ['-c:v', 'libvpx-vp9']
    cmd += ['-i', path, '-frames:v', str(n), '-vf', f'scale={size[0]}:{size[1]}', '-f', 'rawvideo', '-pix_fmt', pix, '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, size[1], size[0], ch)

def init_assets():
    A = ASSETS
    A['paper'] = grid_paper()
    A['vig'] = vignette(0.9)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    fade = (0.88 * np.clip(1 - (yy - 0.30) / 0.14, 0, 1)).astype(np.float32)
    A['topfade'] = 1 - fade
    A['topadd'] = fade * PAPER
    A['grain'] = load_video_frames(os.path.join(LIB, 'overlays-own', 'grain-loop.mp4'), 60, (540, 960))
    A['dust'] = load_video_frames(os.path.join(LIB, 'overlays-own', 'dust-loop.webm'), 120, (540, 960), alpha=True)
    A['g09'] = load_photo('geth_09_commons.jpg', 1200)
    A['g09s'] = load_photo('geth_09_commons.jpg', 1200, 'sepia')
    A['g06'] = load_photo('geth_06_gethsemane_chapel_yerevan_1901.jpg', 600)
    A['g07s'] = load_photo('geth_07_yerevan_opera_construction.jpg', 2000, 'sepia')
    A['g08'] = load_photo('geth_08_pera_erev_n_armenia_2016_10_03_dd_13_cr.jpg', 1600)
    A['g03'] = load_photo('geth_03_fragment_of_gethsemane_chapel_yerevan.jpg', 2400)
    A['pol09'] = polaroid(A['g09'], 560)
    A['pol06'] = polaroid(A['g06'], 400)
    A['pol08'] = polaroid(A['g08'], 640)
    A['pol09s'] = polaroid(A['g09'], 250)
    A['pol08s'] = polaroid(A['g08'], 330)
    A['med09'] = disc(A['g09'], 560)
    # уцелевший камень: кроп на обломок (центр фото, чуть ниже)
    g3 = A['g03']
    h, w = g3.shape[:2]
    A['g03crop'] = g3[int(h * 0.12):int(h * 0.74), int(w * 0.24):int(w * 0.76)].copy()
    A['med03'] = disc(A['g03crop'], 620)
    A['tape'] = tape()
    # вырезки без дорисовки (tools/cutout.py, GrabCut): часовня geth_09 и уцелевший камень geth_03
    def load_cut(name):
        im = Image.open(os.path.join(ARGS.work, name)).convert('RGBA')
        im = im.crop(im.getbbox())
        return rgba_from_pil(im)
    A['c09'] = load_cut('c09.png')
    A['c03'] = load_cut('c03.png')
    A['c09S'], A['c09O'] = fx.cut_shadow(A['c09'])
    A['c03S'], A['c03O'] = fx.cut_shadow(A['c03'], blur=24, dy=28)
    A['c09dim'] = A['c09'].copy(); A['c09dim'][..., :3] *= 0.0   # силуэт для призрака
    m = np.asarray(Image.open(os.path.join(ARGS.work, 'map.png')).convert('RGB'), np.float32) / 255
    A['map'] = np.concatenate([m, np.ones(m.shape[:2] + (1,), np.float32)], -1)
    A['mapj'] = json.load(open(os.path.join(ARGS.work, 'map.json')))
    # камни разлетаются по силуэту вырезанной часовни (fx.crumble_tiles)
    tiles = fx.crumble_tiles(A['c09'], (560, 730), nx=9, ny=12)
    rng = np.random.default_rng(1679)
    for tl in tiles:
        tl.update(t0=19.80 + rng.random() * 1.05, dx=rng.normal(0, 520), dy=rng.normal(-80, 420), r=rng.normal(0, 140))
    A['tiles'] = tiles
    init_text()

# ---------------------------------------------------------------- рисованные линии (непрерывно, каждый кадр)
def stroke_poly(cv, pts, prog, color, width, alpha=1.0, dash=None):
    """Рисует ломаную на долю prog её длины (AA), прямо в кадр."""
    if prog <= 0:
        return
    pts = np.asarray(pts, np.float32)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    L = seg.sum() * prog
    out = [pts[0]]
    acc = 0
    for i, sl in enumerate(seg):
        if acc + sl >= L:
            out.append(pts[i] + (pts[i + 1] - pts[i]) * ((L - acc) / max(sl, 1e-6)))
            break
        acc += sl
        out.append(pts[i + 1])
    out = np.array(out)
    xs, ys = out[:, 0], out[:, 1]
    pad = width * 2 + 4
    x0, y0 = int(max(0, xs.min() - pad)), int(max(0, ys.min() - pad))
    x1, y1 = int(min(W, xs.max() + pad)), int(min(H, ys.max() + pad))
    if x1 <= x0 or y1 <= y0:
        return
    m = np.zeros((y1 - y0, x1 - x0), np.float32)
    o = ((out - [x0, y0]) * 16).astype(np.int32)
    if dash:
        # пунктир: рисуем отрезки по длине
        segs = np.linalg.norm(np.diff(out, axis=0), axis=1)
        d_on, d_off = dash
        pos = 0.0
        for i in range(len(out) - 1):
            a, b = out[i], out[i + 1]
            sl = segs[i]
            s = 0.0
            while s < sl:
                ph = (pos + s) % (d_on + d_off)
                if ph < d_on:
                    e = min(sl, s + (d_on - ph))
                    p0 = a + (b - a) * (s / max(sl, 1e-6)) - [x0, y0]
                    p1 = a + (b - a) * (e / max(sl, 1e-6)) - [x0, y0]
                    cv2.line(m, tuple((p0 * 16).astype(int)), tuple((p1 * 16).astype(int)), 1.0, width, cv2.LINE_AA, 4)
                    s = e
                else:
                    s = min(sl, s + (d_on + d_off - ph))
            pos += sl
    else:
        cv2.polylines(m, [o], False, 1.0, width, cv2.LINE_AA, 4)
    a = m[..., None] * alpha
    reg = cv[y0:y1, x0:x1]
    reg[:] = reg * (1 - a) + color * a

def ellipse_pts(cx, cy, rx, ry, start=-100, sweep=380, n=120, wob=0.0):
    a = np.radians(np.linspace(start, start + sweep, n))
    r = 1 + wob * np.sin(a * 3.0)
    return np.stack([cx + rx * r * np.cos(a), cy + ry * r * np.sin(a)], 1)

# ---------------------------------------------------------------- текст: слова по одному под голос
FONTS = {}

def font_pair(kind):
    base = os.path.join(LIB, 'fonts')
    if kind == 'k':
        return (os.path.join(base, 'noto-serif-armenian', 'noto-serif-armenian-armenian-700-normal.woff2'),
                os.path.join(base, 'noto-serif-armenian', 'noto-serif-armenian-latin-700-normal.woff2'))
    return (os.path.join(base, 'noto-sans-armenian', 'noto-sans-armenian-armenian-600-normal.woff2'),
            os.path.join(base, 'noto-sans-armenian', 'noto-sans-armenian-latin-600-normal.woff2'))

def get_font(path, size):
    k = (path, size)
    if k not in FONTS:
        FONTS[k] = (ImageFont.truetype(path, size), set(TTFont(path).getBestCmap().keys()))
    return FONTS[k]

def render_token(text, kind, size, color):
    """Слово в RGBA (премультипл.), символы без глифа в армянском файле — из латинского (цифры, «…»)."""
    pa, pl = font_pair(kind)
    fa, ca = get_font(pa, size)
    fl, cl = get_font(pl, size)
    runs = []
    for ch in text:
        f = fa if ord(ch) in ca or ord(ch) not in cl else fl
        if runs and runs[-1][0] is f:
            runs[-1][1] += ch
        else:
            runs.append([f, ch])
    widths = [f.getlength(s) for f, s in runs]
    asc, desc = fa.getmetrics()
    w = int(sum(widths)) + 40
    h = asc + desc + 40
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 20
    for (f, s), ww in zip(runs, widths):
        d.text((x, 20), s, font=f, fill=tuple(int(c * 255) for c in color) + (255,))
        x += ww
    return rgba_from_pil(im), asc

PHRASES = [
    # (номера слов → токены), ключевые — 'k'
    dict(t1=4.26, toks=[('Մի', 'n', 0), ('ամբողջ', 'n', 1), ('մատուռից', 'n', 2), ('փրկվել', 'n', 3), ('է', 'n', 4),
                        ('միայն', 'n', 5), ('մեկ բեկոր։', 'k', 6), ('Ինչո՞ւ։', 'k', 8)]),
    dict(t1=8.70, toks=[('Սա', 'n', 9), ('Գեթսեմանի', 'k', 10), ('մատուռն', 'n', 11), ('է՝', 'n', 12), ('հին', 'n', 13),
                        ('Երևանի', 'n', 14), ('Շահար', 'k', 15), ('թաղամասում։', 'n', 16)]),
    dict(t1=10.80, toks=[('Պատերի', 'n', 17), ('մեջ', 'n', 18), ('խաչքարեր', 'k', 19), ('կային։', 'n', 20)]),
    dict(t1=14.60, toks=[('1920-ականներին', 'n', 21), ('մատուռը', 'n', 25), ('տեղը', 'n', 26), ('զիջեց', 'n', 27),
                         ('Օպերային։', 'k', 28)]),
    dict(t1=18.50, toks=[('Թամանյանն', 'k', 29), ('առաջարկեց՝', 'n', 30), ('այն', 'n', 31), ('նորից', 'k', 32),
                         ('կառուցել', 'n', 33), ('ուրիշ', 'n', 34), ('տեղում։', 'n', 35)]),
    dict(t1=21.45, toks=[('Բայց…', 'n', 36), ('քարերն', 'n', 37), ('արդեն', 'n', 38), ('կորել էին։', 'k', 39)]),
    dict(t1=25.40, toks=[('Մնաց', 'n', 41), ('միայն', 'n', 42), ('մեկ', 'k', 43), ('սրբատաշ', 'n', 44), ('բեկոր։', 'n', 45),
                         ('Ահա այն։', 'k', 46)]),
    # тёплый вопрос (оценка Нарека 05:11, п. 3): голос советника g-gethsemane-q1 с 25,5 с, слова по его меткам (init_text)
    dict(t1=25.40 + Q, q1=True, toks=[]),
]
TEXT = []

def init_text():
    words = json.load(open(os.path.join(ARGS.inp, 'g-gethsemane-v3-words.json')))['words']
    qw = json.load(open(os.path.join(ARGS.inp, 'g-gethsemane-q1-words.json')))['words']
    KEYQ = {'քարե՞րը…': 'իր', 'տեղը,': 'թե՞'}   # ключевые слова вопроса — вместе со словом перед ними, своей строкой
    for ph in PHRASES:
        if ph.get('q1') and not ph['toks']:
            k = 0
            while k < len(qw):
                w = qw[k]
                nx = qw[k + 1] if k + 1 < len(qw) else None
                if nx and KEYQ.get(nx['w']) == w['w']:
                    ph['toks'].append((w['w'] + ' ' + nx['w'], 'k', VQ + w['start'] - 0.04))
                    k += 2
                else:
                    ph['toks'].append((w['w'], 'n', VQ + w['start'] - 0.04))
                    k += 1
        lay = []
        for world in ('light', 'dark'):
            toks = []
            for text, kind, wi in ph['toks']:
                size = 96 if kind == 'k' else 56
                col = (ACCENT if world == 'light' else np.array([0.96, 0.80, 0.62], np.float32)) if kind == 'k' else \
                      (INK if world == 'light' else PAPER)
                img, asc = render_token(text, kind, size, col)
                tt = wi if isinstance(wi, float) else words[wi]['start'] - 0.04
                toks.append(dict(img=img, kind=kind, t=tt, w=img.shape[1] - 40, h=img.shape[0] - 40))
            # раскладка: ключевые — своей строкой
            lines, cur = [], []
            for tk in toks:
                if tk['kind'] == 'k':
                    if cur:
                        lines.append(cur)
                    lines.append([tk])
                    cur = []
                else:
                    if cur and sum(x['w'] for x in cur) + 18 * len(cur) + tk['w'] > SAFE[1] - SAFE[0] - 20:
                        lines.append(cur)
                        cur = []
                    cur.append(tk)
            if cur:
                lines.append(cur)
            y = SAFE[2] + 10
            for ln in lines:
                lw = sum(x['w'] for x in ln) + 18 * (len(ln) - 1)
                x = SAFE[0] + 10.0   # левый край окна смысла (П74), строка растёт слева направо
                lh = max(x_['h'] for x_ in ln)
                for tk in ln:
                    tk['cx'] = x + tk['w'] / 2
                    tk['cy'] = y + lh / 2
                    x += tk['w'] + 18
                y += lh + (6 if ln[0]['kind'] == 'n' else 2)
            lay.append(toks)
        TEXT.append(dict(t0=lay[0][0]['t'], t1=ph['t1'], light=lay[0], dark=lay[1]))

def draw_text(cv, t, world):
    for ph in TEXT:
        if not (ph['t0'] - 0.01 <= t < ph['t1']):
            continue
        out = 1 - lin(t, ph['t1'] - 0.16, ph['t1'])
        toks = ph[world]
        if world == 'dark':
            # мягкая тень под строками для читаемости
            pass
        for tk in toks:
            if t < tk['t']:
                continue
            k = lin(t, tk['t'], tk['t'] + 0.24)
            e = out_expo(k)
            img = tk['img']
            blur = (1 - e) * 10 + (1 - out) * 8
            if blur > 0.6:
                img = cv2.GaussianBlur(img, (0, 0), blur)
            dy = (1 - e) * 24 - (1 - out) * 12
            s = (0.92 + 0.08 * e) if tk['kind'] == 'k' else 1.0
            if world == 'dark':
                sh = img.copy()
                sh[..., :3] = 0
                sh = cv2.GaussianBlur(sh, (0, 0), 9) * 0.85
                place(cv, sh, tk['cx'], tk['cy'] + dy + 4, s, 0, min(e, out))
            place(cv, img, tk['cx'], tk['cy'] + dy, s, 0, min(e, out))

# ---------------------------------------------------------------- планы
SHOTS = [  # (начало, конец, мир)
    (0.00, 2.00, 'dark'), (2.00, 4.26, 'light'), (4.26, 6.30, 'light'), (6.30, 8.70, 'light'), (8.70, 10.80, 'dark'),
    (10.80, 12.76, 'dark'), (12.76, 14.60, 'light'), (14.60, 16.50, 'light'), (16.50, 18.50, 'light'),
    (18.50, 21.45, 'dark'), (21.45, 23.30, 'light'), (23.30, 25.40, 'light'), (25.40, 25.40 + Q, 'dark'), (25.40 + Q, END, 'dark')]
TRANS = {2: ('perlin', 0.40), 6: ('push', 0.36), 4: ('gray', 0.36)}  # переход В план i (центр — на склейке)

def bg(world, t):
    if world == 'light':
        cv = ASSETS['paper'].copy()
    else:
        cv = np.empty((H, W, 3), np.float32)
        cv[:] = DARK_BG
    return cv

def post(cv, t, world, dust=False):
    if world == 'dark':
        cv *= ASSETS['vig']
    g = ASSETS['grain'][int(t * FPS) % 60, ..., 0]
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
    gg = g[..., None]
    soft = np.where(gg < 0.5, 2 * cv * gg + cv * cv * (1 - 2 * gg), 2 * cv * (1 - gg) + np.sqrt(np.clip(cv, 0, 1)) * (2 * gg - 1))
    cv[:] = cv * 0.72 + soft * 0.28
    if dust:
        d = ASSETS['dust'][int(t * FPS) % 120]
        d = cv2.resize(d, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
        a = d[..., 3:4] * (0.9 if world == 'dark' else 0.5)
        col = np.full(3, 0.85 if world == 'dark' else 0.12, np.float32)
        cv[:] = cv * (1 - a) + col * a

def shot(i, t):
    t0, t1, world = SHOTS[i]
    u = lin(t, t0, t1)
    A = ASSETS
    cv = bg(world, t)
    dust = False
    if i == 0:      # крючок: сквозь старое фото часовни, выход из размытия
        z = 1.12 + 0.42 * out_cub(u)
        cover(cv, A['g09s'], z, 0.5, 0.42 + 0.05 * u)
        cv *= 0.62
        b = (1 - lin(t, 0, 0.24)) * 18
        if b > 0.5:
            cv[:] = cv2.GaussianBlur(cv, (0, 0), b)
        dust = True
    elif i == 1:    # вырезанная часовня, орбита с глубиной, трещина и раскол на «մեկ բեկոր»
        s = spring(t, 2.0, 0.42) * (1.25 + 0.10 * u)
        rot = -5 * (1 - lin(t, 2.0, 2.5)) + 1.5 * u
        cy = 1230 - 50 * u
        crack = lin(t, 2.24, 2.62)
        split = out_expo(lin(t, 2.62, 3.0))
        O, S = A['c09O'], A['c09S']
        h, w = O.shape[:2]
        orb = min(1.0, spring(t, 2.08, 0.5))
        if orb > 0:
            fx.orbit_back(cv, 540, cy + 120 * s, 430 * s * orb, 115 * s * orb, t, ACCENT, 7)
        place(cv, S, 540, cy, s, rot)
        if split <= 0:
            place(cv, O, 540, cy, s, rot)
        else:
            m = np.zeros((h, w), np.float32)
            cx0 = w * 0.52
            poly = np.array([[cx0 + 0.03 * w, 0], [w, 0], [w, h], [cx0 - 0.02 * w, h], [cx0 + 0.04 * w, h * 0.78], [cx0 - 0.03 * w, h * 0.6],
                             [cx0 + 0.05 * w, h * 0.45], [cx0 - 0.02 * w, h * 0.28]], np.int32)
            cv2.fillPoly(m, [poly], 1.0)
            place(cv, O * (1 - m[..., None]), 540 - 16 * split, cy, s, rot - 2 * split)
            place(cv, O * m[..., None], 540 + 34 * split, cy + 14 * split, s, rot + 4 * split)
        if crack > 0:
            sw, sh = w * s, h * s
            pts = np.array([[0.03, -0.45], [-0.02, -0.22], [0.05, -0.05], [-0.03, 0.10], [0.04, 0.28], [-0.02, 0.45]]) * [sw, sh] + [540 + 0.02 * sw, cy]
            fx.taper_stroke(cv, pts, crack, INK, 7, 0.95)
            fx.taper_stroke(cv, np.array([[0.05, -0.05], [0.20, 0.02], [0.30, -0.01]]) * [sw, sh] + [540, cy], lin(t, 2.42, 2.62), INK, 4, 0.9)
        if orb > 0:
            fx.orbit_front(cv, 540, cy + 120 * s, 430 * s * orb, 115 * s * orb, t, ACCENT, 7)
    elif i == 2:    # полароиды со скотчем
        k1 = spring(t, 4.20, 0.45)
        k2 = spring(t, 4.42, 0.45)
        place(cv, A['pol06'], 690 + 30 * u, 1270 - 700 * (1 - k2), 1.0, 7 - 10 * (1 - k2))
        place(cv, A['pol09'], 470 - 30 * u, 1200 - 900 * (1 - k1), 1.0 + 0.06 * u, -5 + 12 * (1 - k1))
        if t > 4.62:
            place(cv, A['tape'], 470 - 30 * u - 210, 1200 - 360, 1, 35, lin(t, 4.62, 4.75))
            place(cv, A['tape'], 470 - 30 * u + 200, 1200 - 380, 1, -28, lin(t, 4.70, 4.83))
    elif i == 3:    # карта: наезд на Ереван, булавка «Շահար»
        mp = A['map']
        S = A['mapj']['size']
        yx, yy = A['mapj']['yerevan']
        z = 0.62 + 1.9 * out_cub(lin(t, 6.30, 7.55)) + 0.12 * u
        mfx = 0.5 + (yx / S - 0.5) * out_cub(lin(t, 6.3, 7.55))
        mfy = 0.5 + (yy / S - 0.5) * out_cub(lin(t, 6.3, 7.55)) - 0.10 * out_cub(lin(t, 6.3, 7.55)) / z
        sc = max(W / S, H / S) * z
        cx = W / 2 + (0.5 - mfx) * S * sc
        cy = H / 2 + (0.5 - mfy) * S * sc
        place(cv, mp, cx, cy, sc)
        cv *= A['topfade']; cv += A['topadd']
        px = cx + (yx - S / 2) * sc
        py = cy + (yy - S / 2) * sc
        kp = spring(t, 7.24, 0.36)
        if kp > 0:
            drop = (1 - kp) * -160
            cv2.circle(cv, (int(px), int(py)), int(10 * kp), INK.tolist(), -1, cv2.LINE_AA)
            stroke_poly(cv, np.array([[px, py + drop], [px, py - 120 + drop]]), 1.0, INK, 6)
            cv2.circle(cv, (int(px), int(py - 130 + drop)), int(26 * kp), ACCENT.tolist(), -1, cv2.LINE_AA)
            cv2.circle(cv, (int(px), int(py - 130 + drop)), int(26 * kp), INK.tolist(), 4, cv2.LINE_AA)
            ring = ellipse_pts(px, py, 150, 150, start=-90, sweep=360, n=140, wob=0.03)
            stroke_poly(cv, ring, lin(t, 7.32, 7.75), INK, 5, 0.9, dash=(22, 14))
    elif i == 4:    # стены с хачкарами: наезд на стену, обвод
        z = 1.55 + 0.35 * out_cub(u)
        cover(cv, A['g09s'], z, 0.40 - 0.06 * u, 0.62)
        cv *= 0.70
        rx, ry = 220, 180
        fx.ink_ellipse(cv, 470, 1000, rx, ry, out_expo(lin(t, 9.38, 9.90)), np.array([0.96, 0.80, 0.62], np.float32), 11, 0.95)
        dust = True
    elif i == 5:    # стройка Оперы + счётчик года
        cover(cv, A['g07s'], 1.04 + 0.10 * u, 0.30 + 0.35 * out_cub(u), 0.5)
        cv *= 0.48
        yv = int(round(1900 + 20 * out_expo(lin(t, 10.90, 11.85))))
        txt, _ = render_token(str(yv), 'k', 300, (0.96, 0.90, 0.80))
        sh = txt.copy(); sh[..., :3] = 0
        sh = cv2.GaussianBlur(sh, (0, 0), 14)
        k = spring(t, 10.86, 0.40)
        place(cv, sh, 540 + 14, 1000 + 24, 0.8 + 0.2 * k + 0.08 * u, 0, 0.8 * min(1, k))
        place(cv, txt, 540, 1000, 0.8 + 0.2 * k + 0.08 * u, 0, min(1, k))
        fx.year_ruler(cv, 1900 + 20 * out_expo(lin(t, 10.90, 11.85)) + 0.6 * u, 540, 1175, np.array([0.96, 0.90, 0.80], np.float32),
                      alpha=0.85 * min(1, k))
        dust = True
    elif i == 6:    # Опера сегодня выталкивает часовню
        push = out_expo(lin(t, 13.05, 13.45))
        place(cv, A['pol09'], 540 - 900 * push, 1180 + 40 * push, 0.95, -4 - 8 * push)
        place(cv, A['pol08'], 540 + 900 * (1 - push), 1180, 1.0 + 0.08 * u, 3 - 3 * push)
    elif i in (7, 8):   # план Таманяна: стрелка к пустому месту, карточка летит
        cam = 1.0 if i == 7 else 1.0 + 0.06 * out_cub(lin(t, 16.5, 17.3))
        camx = 0 if i == 7 else -90 * out_cub(lin(t, 16.5, 17.3))
        camy = 0 if i == 7 else -20 * out_cub(lin(t, 16.5, 17.3))
        drift = 20 * math.sin(t * 1.3)
        def P(x, y):
            return (540 + (x - 540) * cam + camx, 960 + (y - 960) * cam + camy + drift)
        ox, oy = P(290, 1230)
        place(cv, A['pol08s'], ox, oy, cam * spring(t, 14.62, 0.40), -6)
        tx, ty = P(780, 1300)
        # «другое место»: призрак часовни пунктиром тушью — тает, когда настоящая карточка садится
        gk = spring(t, 14.75, 0.5) if i == 7 else 1.0
        gh, _ = fx.ghost(A['c09'], 0.0 if t < 17.45 else lin(t, 17.45, 18.2), t, color=tuple(INK.tolist()))
        pulse = 1 + 0.05 * math.sin(max(0, t - 17.7) * 14) * (1 - lin(t, 17.7, 18.3)) if t > 17.7 else 1
        place(cv, gh, tx, ty, cam * 0.62 * gk * pulse, 0, 0.9)
        q, _ = render_token('?', 'k', 180, ACCENT)
        if t < 17.3:
            place(cv, q, tx, ty, cam * spring(t, 15.1, 0.4), 0, 1 - lin(t, 17.0, 17.3))
        arc = np.array([[ox + 120, oy - 60], [ox + 330, oy - 200], [tx - 200, ty - 300], [tx - 40, ty - 240]], np.float32)
        tt = np.linspace(0, 1, 60)[:, None]
        bez = ((1 - tt) ** 3) * arc[0] + 3 * ((1 - tt) ** 2) * tt * arc[1] + 3 * (1 - tt) * tt ** 2 * arc[2] + tt ** 3 * arc[3]
        fx.brush_path(cv, bez, out_cub(lin(t, 15.0, 15.9)) if i == 7 else 1.0, ACCENT, 11, 0.95)
        if t >= 16.6:
            f = out_cub(lin(t, 16.6, 17.45))
            j = min(59, int(f * 59))
            bx, by = bez[j]
            bx = bx + (tx - bx) * lin(t, 17.2, 17.45)
            by = by + (ty - by) * lin(t, 17.2, 17.45)
            land = spring(t, 17.45, 0.35) if t > 17.45 else 0
            sc = cam * (0.6 + 0.4 * f) * (1 + 0.06 * (1 - land) * (t > 17.45))
            place(cv, A['c09S'], bx, by + 10, sc * 0.62, -12 + 12 * f, 0.8)
            place(cv, A['c09O'], bx, by, sc * 0.62, -12 + 12 * f)
    elif i == 9:    # камни разлетаются, остаётся пустой контур
        z = 1.0 + 0.10 * u
        # призрак часовни остаётся на месте и тает пятнами, с контура поднимается пыль (пустота не пустая)
        gp = lin(t, 20.2, 21.45)
        gh, dust_pts = fx.ghost(A['c09'], gp * 0.95, t)
        gs = 560 / A['c09'].shape[1] * z
        place(cv, gh, 540, 1150, gs, 0, 0.85 * lin(t, 19.6, 20.1))
        if t > 20.0:
            for (dx_, dy_, r_, a_) in dust_pts:
                x = 540 + (dx_ - A['c09'].shape[1] / 2) * gs
                y = 1150 + (dy_ - A['c09'].shape[0] / 2) * gs
                cv2.circle(cv, (int(x), int(y)), int(r_ * 1.6), (0.92, 0.86, 0.76), -1, cv2.LINE_AA)
        for tl in A['tiles']:
            k = lin(t, tl['t0'], tl['t0'] + 0.9)
            e = k * k
            if k >= 1:
                continue
            x = 540 + tl['x'] * z + tl['dx'] * e
            y = 1150 + tl['y'] * z + tl['dy'] * e + 900 * e * e
            place(cv, tl['img'], x, y, z * (1 - 0.3 * e), tl['r'] * e, 1 - k ** 3)
        dust = True
    elif i == 10:   # одна точка растёт в уцелевший камень
        g = out_expo(lin(t, 21.50, 22.65))
        s = 0.08 + 0.92 * g + 0.06 * u
        sc = s * 0.55
        place(cv, A['c03S'], 540, 1180 - 40 * u, sc, 8 * (1 - g), min(1, g * 1.5))
        place(cv, A['c03O'], 540, 1180 - 40 * u, sc, 8 * (1 - g))
        rng = np.random.default_rng(7)
        for k in range(26):   # точки вокруг уходят (как в образце)
            ang = rng.random() * 6.283
            r0 = 300 + rng.random() * 260
            r = r0 + 500 * out_expo(lin(t, 21.6 + k * 0.02, 22.4 + k * 0.02))
            x, y = 540 + r * math.cos(ang), 1180 + r * math.sin(ang)
            if y < 800:
                continue
            cv2.circle(cv, (int(x), int(y)), int(14 + rng.random() * 14), INK.tolist(), -1, cv2.LINE_AA)
    elif i == 11:   # камень крупно, обвод на «Ահա այն»
        sc = 0.55 * (1.0 + 0.08 * out_cub(u))
        place(cv, A['c03S'], 540, 1000 - 15 * u, sc, 0)
        place(cv, A['c03O'], 540, 1000 - 15 * u, sc, 0)
        fx.ink_ellipse(cv, 540, 995 - 15 * u, 270, 235, out_expo(lin(t, 24.28, 24.85)), ACCENT, 12, 0.95)
    elif i == 12:   # тёплый вопрос перед девизом: камень в тёплом свете, пыль поднимается
        yy, xx = np.mgrid[0:H:4, 0:W:4].astype(np.float32)
        glow = np.exp(-(((xx - 540) / 380) ** 2 + ((yy - 1100) / 420) ** 2)) * (0.22 + 0.05 * math.sin(t * 1.7))
        glow = cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        cv += glow * np.array([0.95, 0.72, 0.45], np.float32)
        sc = 0.36 + 0.05 * out_cub(u)
        place(cv, A['c03S'], 540, 1100 - 30 * u, sc, 3 * u, 0.7)
        place(cv, A['c03O'], 540, 1100 - 30 * u, sc, 3 * u, 0.92)
        rng = np.random.default_rng(11)
        for k in range(22):
            x = 200 + rng.random() * 680
            y = 1300 - ((t - 25.4) * (40 + rng.random() * 70) + rng.random() * 700) % 800
            cv2.circle(cv, (int(x), int(y)), int(2 + rng.random() * 4), (0.95, 0.82, 0.62), -1, cv2.LINE_AA)
        dust = True
    elif i == 13:   # девиз
        med = A['c03O'].copy()
        med[..., :3] *= 0.38
        place(cv, med, 540, 1075 - 20 * u, 0.38 + 0.05 * u, 10 * u, 1.0)
        rng = np.random.default_rng(3)
        for k in range(18):   # точки-пылинки поднимаются
            x = 120 + rng.random() * 840
            y = 1900 - ((t - 25.4 - Q) * (60 + rng.random() * 90) + rng.random() * 1700) % 1800
            cv2.circle(cv, (int(x), int(y)), int(3 + rng.random() * 5), (0.6, 0.52, 0.42), -1, cv2.LINE_AA)
        k1 = spring(t, 25.62 + Q, 0.42)
        k2 = spring(t, 26.40 + Q, 0.42)
        dr = 1 + 0.10 * u
        a1, _ = render_token('Չկա,', 'k', 150, (0.96, 0.90, 0.80))
        a2, _ = render_token('բայց կա։', 'k', 150, (0.96, 0.80, 0.62))
        place(cv, a1, 540, 560 - 30 * u - 40 * (1 - k1), dr, 0, min(1, k1))
        place(cv, a2, 540, 720 - 30 * u - 40 * (1 - k2), dr, 0, min(1, k2))
        site = 'chka.am'
        n = int(len(site) * lin(t, 26.95 + Q, 27.55 + Q) + 0.999)
        if n:
            s_img, _ = render_token(site[:n], 'n', 64, (0.85, 0.80, 0.72))
            place(cv, s_img, 540, 880 - 20 * u, 1, 0, 1)
        dust = True
    if i in OBJ_SHOTS:
        # предметы мельче и в окно смысла: слой предметов (всё, что отличается от фона) сжимается к точке (540, 1180) → (540, 960)
        base = bg(world, t)
        k = OBJ_SHOTS[i]
        M = np.float32([[k, 0, 540 - 540 * k], [0, k, 940 - 1180 * k]])
        d = np.abs(cv - base).max(-1, keepdims=True)
        a = np.clip(d / 0.02, 0, 1)
        lay = cv2.warpAffine(cv * a, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
        am = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)[..., None]
        cv = base * (1 - am) + lay
    post(cv, t, world, dust)
    return cv

# ---------------------------------------------------------------- переходы (gl-transitions → numpy)
def tr_perlin(a, b, p, scale=4.0, smooth=0.09, seed=12.9898):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    uv = np.stack([xx / W, 1 - yy / H], -1) * scale
    i = np.floor(uv); f = uv - i
    def rnd(c):
        dt = c[..., 0] * seed + c[..., 1] * 78.233
        return np.modf(np.sin(np.mod(dt, 3.14)) * 43758.5453)[0] % 1.0
    aa, bb = rnd(i), rnd(i + [1, 0])
    cc, dd = rnd(i + [0, 1]), rnd(i + [1, 1])
    u = f * f * (3 - 2 * f)
    n = aa + (bb - aa) * u[..., 0] + (cc - aa) * u[..., 1] * (1 - u[..., 0]) + (dd - bb) * u[..., 0] * u[..., 1]
    pp = -smooth + (1 + 2 * smooth) * p
    q = np.clip((n - (pp - smooth)) / (2 * smooth), 0, 1)
    q = q * q * (3 - 2 * q)
    return a * q[..., None] + b * (1 - q[..., None])

def tr_push(a, b, p):
    e = math.sqrt((2 - p) * p)          # directional-easing, направление вверх
    off = int(round(e * H))
    out = np.empty_like(a)
    out[:H - off] = a[off:]
    out[H - off:] = b[:off]
    return out

def tr_gray(a, b, p, k=0.3):
    def gray(x):
        g = x @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        return np.repeat(g[..., None], 3, -1)
    def sm(e0, e1, x):
        tt = clamp((x - e0) / (e1 - e0)); return tt * tt * (3 - 2 * tt)
    fa = gray(a) * (1 - sm(1 - k, 0, p)) + a * sm(1 - k, 0, p)
    fb = gray(b) * (1 - sm(k, 1, p)) + b * sm(k, 1, p)
    return fa * (1 - p) + fb * p

def frame(t):
    idx = max(i for i, s in enumerate(SHOTS) if s[0] <= t)
    world = SHOTS[idx][2]
    cv = None
    for j, (kind, d) in TRANS.items():
        c = SHOTS[j][0]
        if c - d / 2 <= t < c + d / 2:
            p = (t - (c - d / 2)) / d
            a, b = shot(j - 1, t), shot(j, t)
            cv = {'perlin': tr_perlin, 'push': tr_push, 'gray': tr_gray}[kind](a, b, p)
            world = SHOTS[j][2] if p >= 0.5 else SHOTS[j - 1][2]
            break
    if cv is None:
        cv = shot(idx, t)
    # общая камера, как у образца: на каждой склейке рывок-наезд с быстрым стартом и мягкой посадкой (≈0,85 с),
    # между ними медленный круговой дрейф (ниже порога «движения» линейки — кадр не стоит, но и не плывёт)
    c0 = SHOTS[idx][0]
    e = out_expo(lin(t, c0, c0 + 1.0))
    sgn = 1 if idx % 2 else -1
    zs = 1.08 + 0.24 * (1 - e) + 0.02 * math.sin(0.5 * t)
    M = cv2.getRotationMatrix2D((W / 2, H / 2), 0.5 * math.sin(0.37 * t) + sgn * 1.2 * (1 - e), zs)
    M[0, 2] += 40 * math.cos(2.0 * t) + sgn * 120 * (1 - e)
    M[1, 2] += 40 * math.sin(2.0 * t) - 90 * (1 - e)
    cv = cv2.warpAffine(cv, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    draw_text(cv, t, world)      # текст — самый верхний слой (П73)
    return (np.clip(cv, 0, 1) * 255 + 0.5).astype(np.uint8)

def render_range(job):
    k, f0, f1, out = job
    init_assets()
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', out],
                         stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return out

def main():
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--still', type=float, nargs='*')
    ap.add_argument('--window', action='store_true', help='на кадрах --still нарисовать окно смысла')
    ARGS = ap.parse_args()
    if ARGS.still:
        init_assets()
        for t in ARGS.still:
            im = Image.fromarray(frame(t))
            if ARGS.window:
                ImageDraw.Draw(im).rectangle([SAFE[0], SAFE[2], SAFE[1], SAFE[3]], outline=(0, 160, 255), width=4)
            im.save(os.path.join(ARGS.work, f'still-{t:05.2f}.jpg'), quality=88)
        return
    nf = int(END * FPS)
    n = ARGS.procs * 2
    bounds = [nf * i // n for i in range(n + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(ARGS.work, f'seg{i:02d}.mp4')) for i in range(n)]
    with Pool(ARGS.procs, initializer=_set_args, initargs=(ARGS,)) as pool:
        segs = pool.map(render_range, jobs)
    lst = os.path.join(ARGS.work, 'segs.txt')
    with open(lst, 'w') as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy',
                    os.path.join(ARGS.work, 'video.mp4')], check=True)
    print('video ok')

def _set_args(a):
    global ARGS
    ARGS = a

if __name__ == '__main__':
    main()
