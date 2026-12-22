#!/usr/bin/env python3
"""Входная дверь (П50), Duet B, 20.12: демо пяти кандидатов на тестовом ролике kukuruznik-test.

  python3 tools/b_door_demo.py --words kukuruznik-test-words.json --out DEMO.mp4 [--procs 4] [--still T ...]

Кадр 1080×1920, 60 к/с. Каждая карточка — отрезок тестового ролика (слова и время — из words.json голоса Roger,
фото — kukuruznik/gallery-source): сверху «БЕЗ» (как сейчас), снизу «С ПРИЁМОМ». Звуковая карточка (4) идёт дважды:
сначала звучит «без», потом «с» — активная половина ярче. Подписи слов — верхний слой. Авторов в кадре нет.
Цифры для карточек — tools/b_door_measure.py.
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

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
import cutout  # noqa: E402

W, H, HH = 1080, 1920, 960          # кадр и половина
FPS = 60
GAL = os.path.join(REPO, 'kukuruznik', 'gallery-source')
FONTS = os.path.join(REPO, 'library', 'ready', 'fonts')
PAPER = np.array([0.95, 0.93, 0.89], np.float32)
INK = np.array([0.16, 0.14, 0.13], np.float32)
WARM = np.array([0.93, 0.62, 0.30], np.float32)

# отрезки: (карточка, начало слов в голосе, конец, длительность на экране)
SEGS = [
    ('scene-ground-under-subject', 0.00, 4.40, 4.4),
    ('move-push-on-key-word', 4.80, 10.40, 5.6),
    ('move-film-pulse-on-words', 10.80, 13.80, 3.0),
    ('sound-riser-into-turn', 13.90, 18.30, 8.8),     # 4,4 с дважды: «без», потом «с»
    ('frame-question-to-memory', 18.70, 24.20, 7.5),
]
TITLES = {
    'scene-ground-under-subject': 'Земля и город под зданием',
    'move-push-on-key-word': 'Толчок камеры на ключевом слове',
    'move-film-pulse-on-words': 'Плёнка шагает по словам',
    'sound-riser-into-turn': 'Подъём звука в поворот',
    'frame-question-to-memory': 'Финал — вопрос к памяти зрителя',
}
FINAL_Q = 'Հիշո՞ւմ եք՝ ինչպես էր այն պտտվում…'   # черновик агента — вычитать носителем; первые два слова не как у финала цирка (П79)
ARGS = None
A = {}
WD = []


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lin(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= b)


def out_cub(x):
    return 1 - (1 - clamp(x)) ** 3


# ---------------------------------------------------------------- текст
_F = {}


def font(path, size):
    k = (path, size)
    if k not in _F:
        _F[k] = (ImageFont.truetype(path, size), set(TTFont(path).getBestCmap().keys()))
    return _F[k]


def text_rgba(s, size, color, kind='hy', stroke=0):
    """Строка с подбором шрифта по знаку: армянский — Noto Sans Armenian, остальное — DejaVu Sans."""
    chain = [os.path.join(FONTS, 'noto-sans-armenian', 'noto-sans-armenian-armenian-600-normal.woff2'),
             os.path.join(FONTS, 'noto-sans-armenian', 'noto-sans-armenian-latin-600-normal.woff2'),
             '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    if kind == 'label':
        chain = ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    runs = []
    for ch in s:
        p = next((p for p in chain if ord(ch) in font(p, size)[1]), chain[-1])
        if runs and runs[-1][0] == p:
            runs[-1][1] += ch
        else:
            runs.append([p, ch])
    wsum = sum(int(font(p, size)[0].getlength(r)) for p, r in runs) + 2 * stroke + 4
    im = Image.new('RGBA', (wsum, int(size * 1.5) + 2 * stroke), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = stroke + 2
    for p, r in runs:
        f = font(p, size)[0]
        d.text((x, stroke), r, font=f, fill=tuple(int(c * 255) for c in color) + (255,),
               stroke_width=stroke, stroke_fill=(20, 18, 16, 200) if stroke else None)
        x += int(f.getlength(r))
    a = np.asarray(im, np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    return a


def place(cv, src, cx, cy, s=1.0, alpha=1.0):
    if alpha <= 0.002 or s <= 0.001:
        return
    h, w = src.shape[:2]
    Hc, Wc = cv.shape[:2]
    M = np.array([[s, 0, cx - w * s / 2], [0, s, cy - h * s / 2]], np.float32)
    x0, y0 = int(max(0, math.floor(cx - w * s / 2))), int(max(0, math.floor(cy - h * s / 2)))
    x1, y1 = int(min(Wc, math.ceil(cx + w * s / 2))), int(min(Hc, math.ceil(cy + h * s / 2)))
    if x1 <= x0 or y1 <= y0:
        return
    M[0, 2] -= x0
    M[1, 2] -= y0
    wa = cv2.warpAffine(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                        borderValue=(0, 0, 0, 0))
    if alpha < 1:
        wa = wa * alpha
    reg = cv[y0:y1, x0:x1]
    reg *= (1 - wa[..., 3:4])
    reg += wa[..., :3]


def cover(cv, img, zoom=1.0, fx=0.5, fy=0.5):
    Hc, Wc = cv.shape[:2]
    h, w = img.shape[:2]
    s = max(Wc / w, Hc / h) * zoom
    fx = clamp(fx, Wc / (2 * w * s), 1 - Wc / (2 * w * s))
    fy = clamp(fy, Hc / (2 * h * s), 1 - Hc / (2 * h * s))
    place(cv, img, Wc / 2 + (0.5 - fx) * w * s, Hc / 2 + (0.5 - fy) * h * s, s)


def photo(name, maxside=1800):
    im = Image.open(os.path.join(GAL, name)).convert('RGB')
    im.thumbnail((maxside, maxside), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    return np.concatenate([a, np.ones(a.shape[:2] + (1,), np.float32)], -1)


def framed(img, width, border=18):
    """Фото целиком в светлой рамке с тенью (когда вырезка «кривая» — П77)."""
    h, w = img.shape[:2]
    s = (width - 2 * border) / w
    small = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    out = np.zeros((small.shape[0] + 2 * border + 24, width + 24, 4), np.float32)
    sh = np.zeros(out.shape[:2], np.float32)
    cv2.rectangle(sh, (14, 18), (width + 10, small.shape[0] + 2 * border + 14), 0.35, -1)
    sh = cv2.GaussianBlur(sh, (0, 0), 7)
    out[..., 3] = sh
    out[..., 3:4] *= 1
    out[:small.shape[0] + 2 * border, :width, :3] = PAPER * 0.99
    out[:small.shape[0] + 2 * border, :width, 3] = 1
    out[border:border + small.shape[0], border:border + small.shape[1]] = small
    return out


# ---------------------------------------------------------------- окружение (из B-ЦИРК v2)
def make_env():
    rng = np.random.default_rng(39)
    cw, ch = 1800, 360
    im = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = tuple(int(c * 255) for c in INK)
    x = 0
    while x < cw:
        bw = int(rng.integers(70, 170)); bh = int(rng.integers(100, 290))
        d.rectangle([x, ch - bh, x + bw, ch], fill=ink + (34,))
        for wy in range(ch - bh + 24, ch - 20, 40):
            for wx in range(x + 14, x + bw - 14, 28):
                if rng.random() < 0.6:
                    d.rectangle([wx, wy, wx + 10, wy + 16], fill=ink + (24,))
        x += bw + int(rng.integers(6, 30))
        if rng.random() < 0.35:
            r = int(rng.integers(26, 46))
            d.ellipse([x, ch - 2 * r - 40, x + 2 * r, ch - 40], fill=ink + (30,))
            d.rectangle([x + r - 4, ch - 44, x + r + 4, ch], fill=ink + (30,))
            x += 2 * r + 10
    a = np.asarray(im, np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    A['city'] = a
    yy, xx = np.mgrid[0:HH, 0:W].astype(np.float32)
    g = np.exp(-(((xx - 540) / 620) ** 2 + ((yy - 470) / 520) ** 2))[..., None]
    A['tone_mul'] = (0.86 + 0.14 * g).astype(np.float32)
    A['tone_add'] = (g * np.array([0.05, 0.03, 0.0], np.float32)).astype(np.float32)
    hz = 640
    gr = np.zeros((HH, W, 4), np.float32)
    fade = np.clip((np.arange(HH, dtype=np.float32) - hz) / 50, 0, 1)[:, None]
    gr[..., :3] = np.array([0.84, 0.76, 0.62], np.float32) * fade[..., None] * 0.55
    gr[..., 3] = fade * 0.55
    gl = (gr * 255).astype(np.uint8)
    for k in range(-40, 60):
        x0 = 540 + k * 46
        cv2.line(gl, (x0, hz + 6), (540 + (x0 - 540) * 3, HH), (5, 4, 4, 30), 2, cv2.LINE_AA)
    A['ground'] = gl.astype(np.float32) / 255
    A['hz'] = hz


def env(cv, t):
    cv *= A['tone_mul']
    cv += A['tone_add']
    place(cv, A['city'], 540 - (18 * t) % 200 + 100, A['hz'] - 180)
    g = A['ground']
    cv[:] = cv * (1 - g[..., 3:4]) + g[..., :3]
    cv2.line(cv, (60, A['hz']), (1020, A['hz']), tuple(float(c) for c in INK), 3, cv2.LINE_AA)


# ---------------------------------------------------------------- подписи слов
def words_in(a, b):
    return [w for w in WD if w['start'] >= a - 0.01 and w['start'] < b]


def subtitle(cv, tv, a, b, y=820):
    """Слова отрезка по одному появляются (вылет 0,3 с, out_cub); текущая строка — до 3 слов."""
    ws = words_in(a, b)
    if not ws:
        return
    shown = [w for w in ws if w['start'] <= tv]
    if not shown:
        return
    k = len(shown) - 1
    line = shown[max(0, k - 1):k + 1]
    toks = [A['tok'][w['w']] for w in line]
    total = sum(t.shape[1] for t in toks) + 18 * (len(toks) - 1)
    sc = min(1.0, 960 / total)
    x = 540 - total * sc / 2
    for w, tk in zip(line, toks):
        p = out_cub(lin(tv, w['start'], w['start'] + 0.3))
        place(cv, tk, x + tk.shape[1] * sc / 2, y + 26 * (1 - p), sc, p)
        x += (tk.shape[1] + 18) * sc


# ---------------------------------------------------------------- пять карточек: половина «без» и «с»
def c1(cv, tv, on):
    """Земля и город: здание (фасад) не висит в пустом белом поле."""
    cv[:] = 1.0 if not on else PAPER
    if on:
        env(cv, tv)
    p = out_cub(lin(tv, 0.0, 0.45))
    if A['fac_ok'] == 'cut':
        place(cv, A['fac_cut'], 540, (A['hz'] - A['fac_cut'].shape[0] * 0.55 / 2 + 6) if on else 420, 0.55 + 0.05 * p)
    else:   # П77: вырезка «кривая» — фото целиком в рамке, стоит на земле
        fr = A['fac_frame']
        place(cv, fr, 540, (A['hz'] - fr.shape[0] / 2 + 20) if on else 420, 0.96 + 0.04 * p, p)
    subtitle(cv, tv, 0.0, 4.4)


def c2(cv, tv, on):
    """Толчок на слове: без — ровный дрейф всё время; с — неподвижно, на «կափարիչներից» и «հաստատեցին» толчок 1,4 с."""
    t0 = 4.8
    if not on:
        z = 1.0 + 0.04 * (tv - t0)
        fx = 0.5 + 0.01 * (tv - t0)
    else:
        z, fx = 1.0, 0.5
        for kw in A['push_words']:
            p = out_cub(lin(tv, kw, kw + 1.4))
            z += 0.23 * p
            fx += 0.04 * p
    cover(cv, A['plan'], z, fx, 0.42)
    subtitle(cv, tv, t0, 10.4)


def film_steps():
    """Шаги плёнки: начала слов отрезка, не чаще раза в 0,5 с (иначе линейка склеивает шаги в один всплеск)."""
    out = []
    for w in words_in(10.8, 13.8):
        if not out or w['start'] - out[-1] >= 0.5:
            out.append(w['start'])
    return out


def c3(cv, tv, on):
    """Плёнка: без — едет ровно; с — стоит и шагает на кадр со словом (0,35 с, out_cub; шаги не чаще 0,5 с)."""
    cv[:] = np.array([0.12, 0.11, 0.10], np.float32)
    ws = words_in(10.8, 13.8)
    fw = 360
    if not on:
        off = 120 * (tv - 10.8)
    else:
        off = sum(out_cub(lin(tv, t, t + 0.35)) for t in film_steps()) * fw
    band = (np.array([0.20, 0.18, 0.16], np.float32))
    y = 430
    cv[y - 180:y + 180] = band
    for k in range(-2, 12):
        hx = int(k * 60 - off % 60)
        cv2.rectangle(cv, (hx, y - 168), (hx + 28, y - 146), (0.8, 0.75, 0.66), -1)
        cv2.rectangle(cv, (hx, y + 146), (hx + 28, y + 168), (0.8, 0.75, 0.66), -1)
    base = int(off // fw)
    for k in range(-2, 5):
        x0 = k * fw - (off % fw) + 380
        im = A['film'][(k + base) % len(A['film'])]
        place(cv, im, x0, y, 1.0)
    subtitle(cv, tv, 10.8, 13.8)


def c4(cv, tv, on, active):
    """Поворот: картинка одна; звук — у активной половины. Без активности половина приглушена."""
    t0 = 13.9
    cover(cv, A['hill'], 1.06 + 0.10 * out_cub(lin(tv, 15.36, 16.76)), 0.5, 0.45)
    if tv >= 15.36:   # поворот: снос — снимок сереет
        k = out_cub(lin(tv, 15.36, 15.76))
        g = cv @ np.array([0.299, 0.587, 0.114], np.float32)
        cv[:] = cv * (1 - 0.8 * k) + g[..., None] * 0.8 * k
    if on:   # видимый след звука: полоса уровня
        lv = A['lvl_on'] if on else A['lvl_off']
        i = int(clamp((tv - t0) / 4.4) * (len(lv) - 1))
        cv2.rectangle(cv, (60, 60), (60 + int(960 * lv[i]), 80), tuple(float(c) for c in WARM), -1)
    else:
        lv = A['lvl_off']
        i = int(clamp((tv - t0) / 4.4) * (len(lv) - 1))
        cv2.rectangle(cv, (60, 60), (60 + int(960 * lv[i]), 80), (0.7, 0.7, 0.7), -1)
    subtitle(cv, tv, 13.9, 18.3)
    if not active:
        cv *= 0.38


def c5(cv, tv, on):
    """Финал: без — девиз «Չկա, բայց կա» (формула), с — после девиза вопрос к памяти зрителя."""
    t0 = 18.7
    cover(cv, A['sculpt'], 1.04 + 0.02 * (tv - t0), 0.5, 0.35)
    cv *= 0.55
    if tv < 22.35:
        subtitle(cv, tv, 18.7, 22.3)
    if tv >= 22.3:
        p = out_cub(lin(tv, 22.3, 22.7))
        place(cv, A['motto'], 540, 470, 1.0, p if not on or tv < 23.4 else p * (1 - out_cub(lin(tv, 23.4, 23.8))))
    if on and tv >= 23.5:
        p = out_cub(lin(tv, 23.5, 23.95))
        place(cv, A['question'], 540, 470 + 30 * (1 - p), 1.0, p)


# ---------------------------------------------------------------- сборка кадра
def seg_at(t):
    acc = 0.0
    for i, (cid, a, b, d) in enumerate(SEGS):
        if t < acc + d or i == len(SEGS) - 1:
            return i, t - acc
        acc += d
    return len(SEGS) - 1, 0.0


def half(i, lt, on):
    cv = np.empty((HH, W, 3), np.float32)
    cv[:] = PAPER
    cid, a, b, d = SEGS[i]
    if i == 3:
        pass_ = 0 if lt < 4.4 else 1
        tv = a + (lt - 4.4 * pass_)
        c4(cv, tv, on, active=(pass_ == 1) == on)
    else:
        tv = a + lt   # время голоса 1:1; последний отрезок держит финал дольше слов
        [c1, c2, c3, None, c5][i](cv, tv, on)
    # метка половины — верхний слой
    lab = A['lab_on'][i] if on else A['lab_off']
    place(cv, lab, 40 + lab.shape[1] / 2, 120 if not on else 120)
    return cv


def frame(t):
    i, lt = seg_at(t)
    top = half(i, lt, False)
    bot = half(i, lt, True)
    cv = np.concatenate([top, bot], 0)
    cv[HH - 3:HH + 3] = INK
    # смена карточки: шторка 0,4 с (out_cub), новая картинка с первого кадра шторки — не свайп без смены
    acc = sum(s[3] for s in SEGS[:i])
    if i > 0 and t - acc < 0.4:
        p = out_cub((t - acc) / 0.4)
        j, lt2 = i - 1, SEGS[i - 1][3] - 1e-3
        prev = np.concatenate([half(j, lt2, False), half(j, lt2, True)], 0)
        x = int(W * p)
        cv[:, x:] = prev[:, :W - x] if x < W else cv[:, x:]
    num = A['num'][i]
    place(cv, num, W - 40 - num.shape[1] / 2, HH + 40)
    return (np.clip(cv, 0, 1) * 255).astype(np.uint8)


def init():
    make_env()
    A['tok'] = {w['w']: text_rgba(w['w'], 64, (1, 1, 1), stroke=4) for w in WD}
    A['lab_off'] = text_rgba('БЕЗ', 34, (0.55, 0.55, 0.55), 'label', stroke=2)
    A['lab_on'] = [text_rgba('С ПРИЁМОМ: ' + TITLES[s[0]], 34, WARM, 'label', stroke=2) for s in SEGS]
    A['num'] = [text_rgba('B-ДВЕРЬ %d/5' % (k + 1), 26, (0.6, 0.6, 0.6), 'label', stroke=2) for k in range(5)]
    fac = cv2.imread(os.path.join(ARGS.work, 'fac-cut.png'), cv2.IMREAD_UNCHANGED)
    A['fac_ok'] = cutout.decide(fac[..., 3])[0]
    a = fac[..., [2, 1, 0, 3]].astype(np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    A['fac_cut'] = a
    A['fac_frame'] = framed(photo('facade.jpg'), 560)
    A['plan'] = photo('design-plan.jpg')
    A['hill'] = photo('hillview.jpg')
    A['sculpt'] = photo('sculpture.jpg')
    A['film'] = [framed(photo(n), 300, 10) for n in ('entrance-1999.jpg', 'bar.jpg', 'facade.jpg', 'hillview.jpg', 'sculpture.jpg')]
    for k, f in enumerate(A['film']):
        h = f.shape[0]
        if h > 300:
            A['film'][k] = cv2.resize(f, (int(f.shape[1] * 300 / h), 300), interpolation=cv2.INTER_AREA)
    ws = WD
    A['push_words'] = [w['start'] for w in ws if w['w'].startswith('կափարիչներից') and w['start'] > 6] + \
                      [w['start'] for w in ws if w['w'].startswith('հաստատեցին')]
    A['motto'] = text_rgba('Չկա, բայց կա։', 92, (1, 1, 1), stroke=5)
    q1, q2 = FINAL_Q.split('՝ ', 1)
    l1 = text_rgba(q1 + '՝', 58, (1.0, 0.92, 0.78), stroke=4)
    l2 = text_rgba(q2, 58, (1.0, 0.92, 0.78), stroke=4)
    q = np.zeros((l1.shape[0] + l2.shape[0], max(l1.shape[1], l2.shape[1]), 4), np.float32)
    q[:l1.shape[0], (q.shape[1] - l1.shape[1]) // 2:(q.shape[1] - l1.shape[1]) // 2 + l1.shape[1]] = l1
    q[l1.shape[0]:, (q.shape[1] - l2.shape[1]) // 2:(q.shape[1] - l2.shape[1]) // 2 + l2.shape[1]] = l2
    A['question'] = q
    lv = json.load(open(os.path.join(ARGS.work, 'levels.json'))) if os.path.exists(os.path.join(ARGS.work, 'levels.json')) else {}
    A['lvl_off'] = lv.get('off', [0.3] * 100)
    A['lvl_on'] = lv.get('on', [0.3] * 100)


def render_range(job):
    k, f0, f1, path = job
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', '-pix_fmt', 'yuv420p',
                          path], stdin=subprocess.PIPE)
    for n in range(f0, f1):
        p.stdin.write(frame(n / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return path


def _set(a):
    global ARGS, WD
    ARGS = a
    WD = json.load(open(a.words))['words']
    init()


def total():
    return sum(s[3] for s in SEGS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--still', type=float, nargs='*')
    a = ap.parse_args()
    _set(a)
    if a.still:
        for t in a.still:
            Image.fromarray(frame(t)).save(os.path.join(a.work, 'still-%05.2f.jpg' % t), quality=88)
        return
    n = int(round(total() * FPS))
    parts = []
    step = math.ceil(n / 8)
    for k in range(8):
        parts.append((k, k * step, min(n, (k + 1) * step), os.path.join(a.work, 'part%d.mp4' % k)))
    with Pool(a.procs, initializer=_set, initargs=(a,)) as pool:
        pool.map(render_range, parts)
    lst = os.path.join(a.work, 'parts.txt')
    with open(lst, 'w') as fh:
        fh.write(''.join("file '%s'\n" % p[3] for p in parts))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', a.out], check=True)


if __name__ == '__main__':
    main()
