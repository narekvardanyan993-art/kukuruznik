#!/usr/bin/env python3
"""«Замёрзшая витрина», второй проход (24.12): камера проходит сквозь протёртый круг внутрь, сцена во весь экран, иней — живая рамка.

  python3 tools/vitrina2.py prep   content/vitrina/detskiy-2.json [имя,имя]     # съёмки → 1080×1920, 60 к/с (потоки DIS), иней, ладонь
  python3 tools/vitrina2.py stills content/vitrina/detskiy-2.json 0.3,6.9       # опорные кадры
  python3 tools/vitrina2.py render content/vitrina/detskiy-2.json [--to 8] [--procs 2]
  python3 tools/vitrina2.py cover | check | subs  content/vitrina/detskiy-2.json

Съёмки и старые снимки — настоящие (Pexels, Wikimedia; список в json). Код двигает камеру, открывает и закрывает стекло:
иней (кристаллы съёмки p12), дыхание, след пальца и ладони. Ладонь — силуэт из съёмки q11. Предметов, людей и зданий код не рисует.
Стекло считает tools/vitrina_glass.c (собирается сам, нужен cc). Время событий — по словам голоса; голос не меняется.
"""
import argparse
import ctypes
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vitrina as v1                                                    # слова, субтитры = голос, громкость, лист кадров
from vitrina import FF, FP, FPS, H, ROOT, W, Desc, ease, ease_io, ramp, sh   # noqa: F401

cv2.setNumThreads(1)
hW, hH = W // 2, H // 2
CX = 500                                  # середина окна смысла (x 120–880)
SUB_Y, SUB_SIZE, SUB_W = 1178, 77, 756    # субтитры на треть крупнее, чем в первом проходе (58)
GOLD = (255, 205, 92)


def lib():
    src = ROOT / 'tools/vitrina_glass.c'
    so = Path(tempfile.gettempdir()) / f'vitrina_glass_{os.getuid()}_{int(src.stat().st_mtime)}.so'
    if not so.exists():
        sh([os.environ.get('CC', 'cc'), '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', str(so) + f'.{os.getpid()}', str(src)])
        os.replace(str(so) + f'.{os.getpid()}', so)
    L = ctypes.CDLL(str(so))
    P, F = ctypes.c_void_p, ctypes.c_float
    L.glass.argtypes = [P] * 10 + [ctypes.c_int, F, F, P, F, F, F, P, F, F]
    L.mix.argtypes = [P] * 4 + [ctypes.c_int]
    return L


def lerp(a, b, q):
    return a + (b - a) * q


def keys(ks, u):
    """[(u, a, b, …)] → значения в момент u (плавно между ключами)."""
    if u <= ks[0][0]:
        return ks[0][1:]
    for a, b in zip(ks, ks[1:]):
        if u <= b[0]:
            q = (u - a[0]) / (b[0] - a[0])
            return tuple(lerp(x, y, q) for x, y in zip(a[1:], b[1:]))
    return ks[-1][1:]


def spline(p, step=3.0):
    """Ломаная → гладкая кривая с ровным шагом (Катмулл — Ром)."""
    p = np.asarray(p, np.float64)
    if len(p) > 2:
        q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
        out = []
        for i in range(1, len(q) - 2):
            t = np.linspace(0, 1, 8, endpoint=False)[:, None]
            a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        p = np.vstack(out + [p[-1:]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = max(2, int(s[-1] / step))
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1)


def grade(img, gain=(1, 1, 1), sat=1.0, gamma=1.0, lift=0, con=1.0):
    """Цвет сцены: насыщенность → таблица на канал (gain — R, G, B)."""
    if sat != 1.0:
        g = np.array([[0.114, 0.587, 0.299]] * 3) * (1 - sat) + np.eye(3) * sat
        img = cv2.transform(img, g)
    x = np.arange(256) / 255
    lut = np.empty((1, 256, 3), np.uint8)
    for c in range(3):
        y = np.clip(x, 0, 1) ** gamma
        y = (y - 0.5) * con + 0.5
        lut[0, :, c] = np.clip(y * gain[2 - c] * 255 + lift, 0, 255)
    return cv2.LUT(img, lut)


# ------------------------------------------------------------------ материал
def prep_clip(D, name, S):
    """Одна съёмка: кусок времени, обрез (может ехать за предметом), 60 к/с через поток DIS."""
    out = D.prep / f'{name}.mp4'
    cap = cv2.VideoCapture(str(ROOT / S['file']))
    fps, N = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    pos, cache = -1, {}

    def raw(i):
        nonlocal pos
        i = min(max(i, 0), N - 1)
        if i in cache:
            return cache[i]
        if pos < 0 or i < pos or i > pos + 60:
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            pos = i
        fr = None
        while pos <= i:
            ok, fr = cap.read()
            pos += 1
            if not ok:
                break
        if fr is None:
            fr = cache[max(cache)]
        for k in [k for k in cache if k < i - 2]:
            del cache[k]
        cache[i] = fr
        return fr

    def crop(fr, box):
        x, y, w = box
        s = W / w
        M = np.array([[s, 0, -x * s], [0, s, -y * s]])
        return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

    p = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '13', '-g', '15', '-pix_fmt', 'yuv420p', str(out)], stdin=subprocess.PIPE)
    n = int(round(S['dur'] * FPS))
    flow, fk = None, None
    stop = S.get('stop')
    for k in range(n):
        u = k / FPS
        su = u if not stop else (u - u * u / (2 * stop) if u < stop else stop / 2)      # карусель замирает
        ts = S['t0'] + su * S.get('speed', 1.0)
        f = ts * fps
        i0, q = int(f), f - int(f)
        box = keys([(kk[0], *kk[1:]) for kk in S['crop']], ts)
        a = crop(raw(i0), box)
        if q > 0.03 and fps < 100 and not S.get('hold'):
            b = crop(raw(i0 + 1), box)
            if S.get('blend'):                                            # меняется только яркость (лампа) — без потока
                p.stdin.write(cv2.addWeighted(a, 1 - q, b, q, 0).tobytes())
                continue
            if fk != (i0, box):
                ga, gb = [cv2.cvtColor(cv2.resize(z, (hW, hH), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for z in (a, b)]
                flow = cv2.resize(cv2.GaussianBlur(dis.calc(ga, gb, None), (0, 0), 2), (W, H)) * 2
                fk = (i0, box)
            fa = cv2.remap(a, gx - flow[..., 0] * q, gy - flow[..., 1] * q, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            fb = cv2.remap(b, gx + flow[..., 0] * (1 - q), gy + flow[..., 1] * (1 - q), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            a = cv2.addWeighted(fa, 1 - q, fb, q, 0)
        p.stdin.write(a.tobytes())
    p.stdin.close()
    p.wait()
    print('prep', name, n, 'кадров')


def prep_frost(D):
    """Кристаллы p12 в полном качестве (кадр повёрнут), четыре поворота вместе — плотный иней без пустот."""
    S = D.d['src']['frost']
    cap = cv2.VideoCapture(str(ROOT / S['file']))
    cap.set(cv2.CAP_PROP_POS_MSEC, S['t'] * 1000)
    g = cv2.cvtColor(cap.read()[1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    hp = g - cv2.GaussianBlur(g, (0, 0), 40)
    en = cv2.GaussianBlur(np.abs(g - cv2.GaussianBlur(g, (0, 0), 3)), (0, 0), 5)
    A = np.clip((en - 2.4) / 4.0, 0, 1)
    nm = hp / (cv2.GaussianBlur(np.abs(hp), (0, 0), 60) + 7)              # ровная сила рисунка по всему стеклу
    Lm = cv2.GaussianBlur(np.clip(0.52 + 0.17 * nm, 0, 1), (0, 0), 0.8)
    gh, gw = g.shape

    def view(ang, sc, cx, cy, fl):                                        # кусок съёмки под своим углом и в своём масштабе
        M = cv2.getRotationMatrix2D((cx * gw, cy * gh), ang, sc)
        M[:, 2] += [W / 2 - cx * gw, H / 2 - cy * gh]
        f = [cv2.warpAffine(z, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT) for z in (A, Lm)]
        return [cv2.flip(z, 1) if fl else z for z in f]

    a, l = view(84, 1.45, 0.36, 0.52, False)
    for v in ((112, 1.6, 0.72, 0.42, True),):
        a2, l2 = view(*v)
        k = np.clip((a2 * 0.92 - a) * 3 + 0.2, 0, 1)
        k = cv2.GaussianBlur(k, (0, 0), 2.0)
        a, l = a * (1 - k) + a2 * k, l * (1 - k) + l2 * k
    cv2.imwrite(str(D.prep / 'ice_a.png'), (np.clip(a, 0, 1) * 255).astype(np.uint8))
    cv2.imwrite(str(D.prep / 'ice_l.png'), (np.clip(l, 0, 1) * 255).astype(np.uint8))


def prep_hand(D):
    """Силуэт ладони из съёмки q11 (чёрная рука против света): только светлота → маска, самый большой кусок целиком."""
    S = D.d['src']['hand']
    cap = cv2.VideoCapture(str(ROOT / S['file']))
    cap.set(cv2.CAP_PROP_POS_MSEC, S['t'] * 1000)
    x, y, w, h = S['crop']
    out = []
    for _ in range(int(S['n'])):
        g = cv2.cvtColor(cap.read()[1], cv2.COLOR_BGR2GRAY)[y:y + h, x:x + w]
        m = (g < 62).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cs, key=cv2.contourArea)
        z = np.zeros_like(g)
        cv2.drawContours(z, [c], -1, 255, -1)
        z = z.astype(np.float32)
        far = cv2.GaussianBlur(z, (0, 0), 34)
        q = np.clip((np.arange(h, dtype=np.float32) / h - 0.60) / 0.36, 0, 1)[:, None]      # к локтю рука дальше от стекла — мягче и бледнее
        z = (z * (1 - q) + far * q) * (1 - q) ** 1.3
        out.append(cv2.resize(cv2.GaussianBlur(z, (0, 0), 2.2), (w // 2, h // 2), interpolation=cv2.INTER_AREA).astype(np.uint8))
    np.save(D.prep / 'hand.npy', np.stack(out))


def prep_photo(D):
    """1939 и 2013 в одной сетке кадра 1939 (подобие по двум ориентирам, как в первом проходе); глубина 1939 — из первого прохода."""
    S = D.d['src']
    d1 = cv2.imread(str(ROOT / S['d01']['file']), cv2.IMREAD_GRAYSCALE)
    d1 = cv2.GaussianBlur(d1, (0, 0), 1.1)                               # сетка печати
    cl = cv2.createCLAHE(1.4, (6, 6)).apply(d1)
    cv2.imwrite(str(D.prep / 'd01.png'), cv2.addWeighted(d1, 0.5, cl, 0.5, 0))
    x, y, w, h = S['d01']['depth_box']
    dep = np.zeros(d1.shape, np.uint8)
    dd = cv2.resize(cv2.imread(str(ROOT / S['d01']['depth']), cv2.IMREAD_GRAYSCALE), (w, h))
    dep[y:y + h, x:x + w] = dd
    dep[:y] = dd[:1]
    dep = cv2.GaussianBlur(cv2.dilate(dep, np.ones((9, 9), np.uint8)), (0, 0), 7)
    cv2.imwrite(str(D.prep / 'd01_dep.png'), dep)
    pts = np.array(S['d10']['pts'], np.float64)
    b, a = pts[:, :2], pts[:, 2:]
    vb, va = b[1] - b[0], a[1] - a[0]
    s = np.linalg.norm(va) / np.linalg.norm(vb)
    ang = math.atan2(va[1], va[0]) - math.atan2(vb[1], vb[0])
    R = s * np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
    M = np.hstack([R, (a[0] - R @ b[0])[:, None]])
    d10 = cv2.imread(str(ROOT / S['d10']['file']))
    sz = (d1.shape[1], d1.shape[0])
    cv2.imwrite(str(D.prep / 'd10.png'), cv2.warpAffine(d10, M, sz, flags=cv2.INTER_AREA))
    cov = cv2.warpAffine(np.full(d10.shape[:2], 255, np.uint8), M, sz)
    vx, vy, vw = S['d10']['view']
    share = float((cov[vy:vy + int(vw * 16 / 9), vx:vx + vw] > 250).mean())
    print(f'2013 → 1939: масштаб {s:.3f}, поворот {math.degrees(ang):.2f}°, покрытие кадра {share:.4f}')
    if share < 0.999:
        sys.exit('СТОП: 2013 не закрывает кадр')


def prep(D, only=None):
    D.prep.mkdir(parents=True, exist_ok=True)
    if not only or 'frost' in only:
        prep_frost(D)
        prep_hand(D)
        prep_photo(D)
    from multiprocessing import Pool
    jobs = [(str(D.path), n) for n in D.d['clips'] if not only or n in only]
    with Pool(2) as p:
        p.map(_prep_one, jobs, chunksize=1)


def _prep_one(a):
    D = Desc(a[0])
    prep_clip(D, a[1], D.d['clips'][a[1]])


class Clip:
    def __init__(self, path):
        self.path, self.cap, self.i, self.last = str(path), None, -1, None
        self.n = int(cv2.VideoCapture(self.path).get(cv2.CAP_PROP_FRAME_COUNT))

    def at(self, u):
        i = int(min(max(round(u * FPS), 0), self.n - 1))
        if i == self.i:
            return self.last
        if self.cap is None or i < self.i or i > self.i + 20:
            self.cap = cv2.VideoCapture(self.path)
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            self.i = i - 1
        while self.i < i:
            ok, f = self.cap.read()
            self.i += 1
            if ok:
                self.last = f
        return self.last


# ------------------------------------------------------------------ след пальца
class Finger:
    """Надпись пальцем: средние линии букв рукописного шрифта, толщина живая, линия ведётся с ровной скоростью."""
    def __init__(self, D, text, x, y, size, th, seed=1, gap=0.0, center=None, fit=None):
        P = json.loads((ROOT / D.d['pen']).read_text())
        rs = np.random.RandomState(seed)
        k = size / 1000
        strokes, cx = [], x
        for ch in text:
            if ch == ' ':
                cx += 230 * k
                continue
            adv, st = P[ch]
            dy, rot, sc = rs.uniform(-10, 10) * k, rs.uniform(-0.035, 0.035), rs.uniform(0.96, 1.05)
            self.glyph = getattr(self, 'glyph', []) + [list(range(len(strokes), len(strokes) + len(st)))]
            for q in st:
                p = np.array(q, float).reshape(-1, 2) * k * sc
                p = p @ np.array([[math.cos(rot), math.sin(rot)], [-math.sin(rot), math.cos(rot)]]) + [cx, y + dy]
                strokes.append(p)
            cx += (adv + gap) * k * sc
        if fit:                                                          # ужать до ширины окна смысла
            allp = np.vstack(strokes)
            f = min(1.0, fit / (allp[:, 0].max() - allp[:, 0].min()))
            strokes = [(p - [0, y]) * f + [0, y] for p in strokes]
        if center is not None:
            allp = np.vstack(strokes)
            off = center - (allp[:, 0].min() + allp[:, 0].max()) / 2
            strokes = [s + [off, 0] for s in strokes]
        self.box = (min(s[:, 0].min() for s in strokes), max(s[:, 0].max() for s in strokes))
        self.st, self.len = [], 0.0
        for s in strokes:
            c = spline(s)
            n = len(c)
            w = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, max(4, n // 26)), rs.uniform(0.82, 1.18, max(4, n // 26)))
            e = np.minimum(np.arange(n), np.arange(n)[::-1]) * 3.0
            w *= 0.80 + 0.20 * np.clip(e / (th * 0.8), 0, 1)
            self.st.append((c, w * th / 2, self.len))
            self.len += n * 3.0 + th * 1.1                              # перенос пальца между штрихами
        self.end = self.st[-1][0][-1]
        self.bottoms = []                                                # низ каждого знака: (x, y, –)
        for g in self.glyph:
            c = np.vstack([self.st[i][0] for i in g])
            k = int(c[:, 1].argmax())
            self.bottoms.append((float(c[k, 0]), float(c[k, 1]), 0))
        self.key, self.im = None, None

    def mask(self, q):
        go = q * self.len
        if self.key == go:
            return self.im
        im = np.zeros((H, W), np.uint8)
        for c, r, s0 in self.st:
            n = int(min((go - s0) / 3.0, len(c)))
            for j in range(0, max(n, 0), 2):
                cv2.circle(im, (int(c[j, 0] * 16), int(c[j, 1] * 16)), int(r[j] * 16), 255, -1, cv2.LINE_AA, 4)
        self.key, self.im = go, im
        return im


def drip(im, x, y, q, length, w=9, seed=3):
    """Капля стекает: дорожка сужается, внизу тяжёлая головка, путь чуть петляет."""
    if q <= 0:
        return im
    rs = np.random.RandomState(seed)
    L = length * q
    n = max(2, int(L / 3))
    ph, am = rs.uniform(0, 6), rs.uniform(5, 9)
    for j in range(n):
        d = j * 3.0
        px = x + am * math.sin(d / 62 + ph) - am * math.sin(ph)
        r = w * (0.42 + 0.10 * math.sin(d / 23 + ph)) if d < L - 8 else w
        cv2.circle(im, (int(px * 16), int((y + d) * 16)), int(r * 16), 255, -1, cv2.LINE_AA, 4)
    px = x + am * math.sin(L / 62 + ph) - am * math.sin(ph)
    cv2.ellipse(im, (int(px), int(y + L)), (int(w * 1.05), int(w * 1.7)), 0, 0, 360, 255, -1, cv2.LINE_AA)
    return im


# ------------------------------------------------------------------ сцены
class Vit2:
    def __init__(self, D):
        self.D, self.C = D, lib()
        P = D.prep
        self.iA0, self.iL0 = [cv2.imread(str(P / f), cv2.IMREAD_GRAYSCALE) for f in ('ice_a.png', 'ice_l.png')]
        self.clip = {n: Clip(P / f'{n}.mp4') for n in D.d['clips'] if (P / f'{n}.mp4').exists()}
        self.d01, self.dep = [cv2.imread(str(P / f), cv2.IMREAD_GRAYSCALE) for f in ('d01.png', 'd01_dep.png')]
        self.d10 = cv2.imread(str(P / 'd10.png'))
        self.hand = np.load(P / 'hand.npy')
        yy, xx = np.mgrid[0:hH, 0:hW].astype(np.float32)
        self.xx, self.yy = xx * 2, yy * 2                                # координаты полного кадра, сетка вдвое реже
        n = cv2.GaussianBlur(cv2.resize(self.iA0, (hW, hH), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 16)
        self.N = np.clip((n - n.mean()) / (n.std() * 2.2), -1, 1)        # крупный неровный край инея
        rs = np.random.RandomState(4)
        fl = cv2.resize(rs.rand(10, 6).astype(np.float32), (hW, hH), interpolation=cv2.INTER_CUBIC)
        self.F0 = (fl - 0.5) * 2                                         # клубы дыхания
        self.vig = cv2.resize(np.clip(1 - 0.36 * np.clip(np.hypot((self.xx - 540) / 760, (self.yy - 900) / 1250) - 0.45, 0, 1) ** 1.2, 0, 1), (W, H))
        self.vig = (self.vig * 256).astype(np.uint16)
        self.T = self.timeline()
        T = self.T
        self.f5 = Finger(D, '5', 0, 800, 620, 62, seed=5, center=CX)
        self.f37 = Finger(D, '1937', 0, 800, 560, 50, seed=11, gap=10, center=CX)
        self.m1 = Finger(D, 'Չկա,', 0, 640, 300, 37, seed=21, gap=20, center=CX - 10)
        self.m2 = Finger(D, 'բայց կա', 0, 885, 240, 31, seed=22, gap=0, center=CX, fit=745)
        self.m3 = Finger(D, 'chka.am', 0, 1105, 175, 18, seed=23, gap=14, center=CX - 60)
        self.toks = v1.sub_tokens(D)
        self.fA = ImageFont.truetype(str(ROOT / D.d['font_arm']), SUB_SIZE)
        self.fL = ImageFont.truetype(str(ROOT / D.d['font_lat']), SUB_SIZE)
        self.chunks = self.sub_chunks()
        self.subc = {}
        self.T['end'] = D.dur

    def timeline(self):
        D = self.D
        w, we = D.w, D.we
        T = dict(
            wipe1=0.06, push1=0.98, lights=w(4), refl=w(7) - 0.42, ice3=w(12) - 0.10, melt4=w(13) + 0.06, breath5=w(15) + 1.04,
            open5=w(17) - 0.10, breath6=w(21) - 0.36, five=w(21) - 0.02, palm6=w(23) - 0.02, ride=w(27), ice7=w(29) - 0.42, melt7=w(29) - 0.06, crowd=w(31) - 0.12,
            creak=w(34) - 0.12, glint8=w(37) - 0.16, glare=w(40) - 0.10, dive=w(43) - 0.22, touch=w(46) - 0.10, hat=w(48), box=w(49) - 0.34, ice10=we(50) + 0.10, hush=w(51) - 0.04,
            hole11=w(54) - 0.10, shrink=w(57) - 0.02, breath12=we(60) + 0.05, write=we(60) + 0.30, digit3=we(60) + 1.30, drip=we(65) - 0.12, sign=w(67), stop=w(69),
            spray=w(72) - 0.24, facet=w(73) - 0.08, cloth=w(74) - 0.12, breath14=w(75) - 0.44, sleeve=w(75) - 0.05, rack=w(80) - 0.10,
            cold=w(81) - 0.12, snow=w(83) - 0.10, top=w(86) - 0.08, dark=w(88) + 0.02, toys=w(89) - 0.10, stopped=w(91), close16=w(92) + 0.10,
            dawn=w(93) - 0.36, melt17=w(93) - 0.22, day=w(96) - 0.08, sun=w(100), breath18=w(102) - 0.30, open18=w(102) + 0.06, top18=w(105) + 0.36,
            fall=D.voice_end + 0.22, breath19=D.voice_end + 1.30, motto=D.voice_end + 1.70, motto2=D.voice_end + 2.62, site=D.voice_end + 4.05)
        return T

    # --- субтитры: ≤ 3 слов и не шире окна смысла, слово, которое звучит, золотое
    def runs(self, s):
        out = []
        for ch in s:
            f = self.fA if '\u0530' <= ch <= '\u058f' else self.fL
            if out and out[-1][1] is f:
                out[-1][0] += ch
            else:
                out.append([ch, f])
        return out

    def tw(self, s):
        return sum(f.getlength(t) for t, f in self.runs(s))

    def sub_chunks(self):
        import itertools
        ch, cl = [], []
        for k, tk in enumerate(self.toks):
            cl.append(tk)
            nx = self.toks[k + 1]['s'] - tk['e'] if k + 1 < len(self.toks) else 9
            if not (tk['t'].rstrip('»')[-1:] in '։,՝' or nx > 0.45):
                continue
            best = None                                                  # лучшее деление фразы: влезает, ≤ 3 слов, без одиноких «է»
            for cut in itertools.product((0, 1), repeat=len(cl) - 1):
                g = [[cl[0]]]
                for c, x in zip(cut, cl[1:]):
                    g.append([x]) if c else g[-1].append(x)
                ws = [self.tw(' '.join(x['t'] for x in y)) for y in g]
                cost = len(g) * 1.0 + sum(9 for y in g if len(y) > 3) + sum(20 for y, w in zip(g, ws) if w > SUB_W and len(y) > 1)
                cost += sum(3 for y, w in zip(g, ws) if w < 130) + max(ws) / 1500 + sum(0.6 for y in g if y[-1]['e'] - y[0]['s'] < 0.35)
                if best is None or cost < best[0]:
                    best = (cost, g)
            ch += best[1]
            cl = []
        out = []
        for i, c in enumerate(ch):
            e = c[-1]['e'] + 0.30
            if i + 1 < len(ch):
                e = min(e, ch[i + 1][0]['s'] - 0.06)
            out.append({'s': c[0]['s'] - (0.07 if i else 0.4), 'e': max(e, c[-1]['e'] + 0.04), 'toks': c})
        return out

    def sub_img(self, ci, wi):
        if (ci, wi) not in self.subc:
            words = [x['t'] for x in self.chunks[ci]['toks']]
            full = self.tw(' '.join(words))
            w = int(full) + 100
            im = Image.new('RGBA', (w, 190), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            x, base = 50.0, 118
            for k, word in enumerate(words):
                for t, f in self.runs(word + ' '):
                    d.text((x, base), t, font=f, fill=(GOLD if k == wi else (255, 255, 255)) + (255,), anchor='ls')
                    x += f.getlength(t)
            a = np.asarray(im).astype(np.float32) / 255
            if full > SUB_W:
                s = SUB_W / full
                a = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            al = a[:, :, 3]
            sha = np.clip(cv2.GaussianBlur(al, (0, 0), 15) * 1.25 + cv2.GaussianBlur(al, (0, 0), 3.2) * 0.9, 0, 0.93)
            self.subc[ci, wi] = (a[:, :, 2::-1] * 255, al[:, :, None], sha[:, :, None])
        return self.subc[ci, wi]

    def subs(self, img, t):
        for ci, c in enumerate(self.chunks):
            if c['s'] <= t < c['e']:
                wi = max([k for k, x in enumerate(c['toks']) if x['s'] - 0.05 <= t], default=-1)
                rgb, al, sha = self.sub_img(ci, wi)
                op = ease(ramp(t, c['s'], 0.12)) * (1 - ramp(t, c['e'] - 0.09, 0.09))
                h, w = al.shape[:2]
                x0, y0 = int(CX - w / 2), int(SUB_Y - h / 2 + 8 * (1 - ease(ramp(t, c['s'], 0.14))))
                reg = img[y0:y0 + h, x0:x0 + w].astype(np.float32)
                reg = reg * (1 - sha * op)
                reg = reg * (1 - al * op) + rgb * op
                img[y0:y0 + h, x0:x0 + w] = np.clip(reg + 0.5, 0, 255).astype(np.uint8)
                return img
        return img

    def band(self, img, q, k=60, ang=(0.8, 0.25), wd=0.012, mask=None):
        """Полоса света идёт по кадру: q 0…1."""
        if not 0 < q < 1:
            return img
        g = np.exp(-((self.xx * ang[0] + self.yy * ang[1]) / (W * ang[0] + H * ang[1]) - lerp(-0.2, 1.2, ease_io(q))) ** 2 / wd) * k
        if mask is not None:
            g = g * mask
        return cv2.add(img, cv2.resize(np.dstack([g * 0.70, g * 0.92, g]).astype(np.uint8), (W, H)))

    # --- камера
    def zoom(self, img, z, cx=CX, cy=770, dy=0.0):
        if abs(z - 1) < 1e-4 and abs(dy) < 0.05:
            return img
        M = np.array([[z, 0, cx * (1 - z)], [0, z, cy * (1 - z) + dy]])
        return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def photo(self, cam, amt=0.0, d0=0.35, tone=None, src=None):
        """Снимок 1939/2013: cam = (центр x, центр y, ширина кадра в пикселях снимка); amt — ход камеры в глубину."""
        cx, cy, w = cam
        s = W / w
        M = np.array([[1 / s, 0, cx - W / 2 / s], [0, 1 / s, cy - H / 2 / s]], np.float32)     # кадр → снимок
        img = self.d01 if src is None else src
        fl = cv2.WARP_INVERSE_MAP | (cv2.INTER_AREA if s < 0.8 else cv2.INTER_CUBIC)
        if abs(amt) < 1e-4:
            o = cv2.warpAffine(img, M, (W, H), flags=fl, borderMode=cv2.BORDER_REFLECT)
        else:
            Mh = M.copy()
            Mh[:, :2] *= 2
            d = cv2.warpAffine(self.dep, Mh, (hW, hH), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
            k = 1 / (1 + amt * (d - d0))
            mx = cv2.resize(cx + (self.xx - W / 2) / s * k, (W, H))
            my = cv2.resize(cy + (self.yy - H / 2) / s * k, (W, H))
            o = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if o.ndim == 2:
            o = cv2.LUT(cv2.cvtColor(o, cv2.COLOR_GRAY2BGR), tone)
        return o

    @staticmethod
    def tone(lo, mid, hi, k=1.0):
        """Ч/б снимок → тон эпохи: тень, середина, свет (R, G, B)."""
        x = np.arange(256) / 255
        lut = np.empty((1, 256, 3), np.uint8)
        for c in range(3):
            lut[0, :, 2 - c] = np.clip(np.interp(x, [0, 0.42, 1], [lo[c], mid[c], hi[c]]) * k, 0, 255)
        return lut

    AMBER = ((20, 9, 3), (150, 96, 44), (255, 226, 166))
    GOLDP = ((24, 14, 8), (156, 112, 66), (255, 236, 196))
    NIGHT = ((3, 7, 18), (44, 70, 112), (168, 196, 226))
    PAPER = ((16, 15, 14), (124, 120, 112), (246, 242, 232))

    def mixtone(self, a, b, q, k=1.0):
        return self.tone(*[tuple(lerp(x, y, q) for x, y in zip(p, r)) for p, r in zip(a, b)], k=k)

    # --- что за стеклом в момент t (все сцены во весь экран)
    def scene(self, n, t):
        T, c = self.T, self.clip
        u = t - self.D.d['clips'][n]['at'] if n in self.D.d['clips'] else 0
        if n == 'bear':
            z = lerp(0.94, 1.0, ease_io(ramp(t, T['push1'], 0.9))) + 0.06
            i = self.zoom(c[n].at(u), z)
            k = 1 + 0.20 * math.exp(-((t - T['lights'] - 0.22) / 0.20) ** 2)              # «Նոր տարի» — огни вспыхнули
            return grade(i, (1.10 * k, 1.0 * k, 0.86 * k), 1.05, 0.95)
        if n == 'snow':
            return grade(c[n].at(u), (0.70, 0.76, 0.96), 0.85, 1.45)
        if n == 'shop':
            z = 1.0 + 0.16 * ease_io(ramp(t, T['melt4'], 1.3))
            return grade(self.zoom(c[n].at(u), z, CX, 900), (1.14, 0.98, 0.78), 1.05, 1.08)
        if n == 'carG':
            return grade(self.zoom(c[n].at(u), 1 + 0.10 * ease_io(ramp(t, T['open5'], 1.2)), 620, 900), (1.12, 1.03, 0.92), 1.05, 0.92)
        if n == 'carL':
            z = 1.0 + 0.10 * ease_io(ramp(t, T['palm6'], 0.9)) + 0.26 * ease_io(ramp(t, T['ride'] - 0.1, 1.0))      # «ձիու վրա» — камера у лошадки
            return grade(self.zoom(c[n].at(u), z, 560, 960), (1.10, 1.0, 0.84), 1.0, 0.94)
        if n == 'crowd':
            q = ease_io(ramp(t, T['crowd'], 1.30))
            return self.photo((lerp(1250, 720, q), lerp(1800, 2240, q), lerp(1500, 980, q)), 0.34 * (q - 0.5), 0.45, self.tone(*self.GOLDP, k=1.12))
        if n == 'feet':
            return grade(c[n].at(u), (2.1, 1.62, 1.14), 0.82, 0.86, 2)
        if n == 'mirror':
            z = 1.0 + 0.10 * ease_io(ramp(t, T['glint8'], 1.5)) + 1.9 * ease_io(ramp(t, T['dive'], 0.95)) ** 1.4
            i = c[n].at(u)
            m = np.clip((1 - np.hypot((self.xx - 462) / 335, (self.yy - 772) / 455)) / 0.05, 0, 1)
            i = self.band(i, ramp(t, T['glare'], 0.80), 120, (0.9, 0.35), 0.006, m)       # блик проходит по зеркалу
            return grade(self.zoom(i, z, 500, 960), (1.16, 1.0, 0.86), 0.95, 0.96)
        if n == 'boke':
            i = c[n].at(u)
            return grade(i, (1.05, 0.90, 0.72), 1.0, 1.15)
        if n == 'box':
            i = c[n].at(u)
            f = 1 - ease(ramp(t, T['box'], 0.45))
            if f > 0.02:                                                                 # резкость наводится на коробку
                s = cv2.GaussianBlur(cv2.resize(i, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 1 + 13 * f)
                i = cv2.resize(s, (W, H), interpolation=cv2.INTER_LINEAR)
            return grade(self.zoom(i, 1.10 - 0.06 * ease(ramp(t, T['box'], 0.7)), 560, 1000), (0.96, 0.90, 0.72), 0.74, 1.12)
        if n == 'horse':
            return grade(c[n].at(u), (1.16, 1.03, 0.88), 1.05, 0.90)
        if n == 'amberwall':
            k = lerp(0.62, 1.45, ease_io(ramp(t, T['write'], T['drip'] - T['write'])))       # с каждой цифрой за стеклом светлее
            return self.photo((1950, 2000, 760), 0, 0.3, self.tone(*self.AMBER, k=k))
        if n == 'sign':                                                                  # от дверей вверх, к буквам УНИВЕРМ…
            q = ease_io(ramp(t, T['drip'] + 0.25, T['stop'] - T['drip'] + 0.15))
            i = self.photo((lerp(2010, 1960, q), lerp(2200, 1912, q), lerp(560, 690, q)), 0.16 * (1 - q), 0.3, self.tone(*self.AMBER, k=1.12))
            m = np.exp(-((self.yy - 1005) / 95) ** 2)
            return self.band(i, ramp(t, T['stop'] + 0.10, 0.95), 120, (1.0, 0.0), 0.012, m)  # свет пробегает по буквам УНИВЕРМ…
        if n == 'perfume':
            i = grade(c[n].at(u), (1.05, 0.80, 0.52), 0.92, 1.35)
            return self.zoom(i, 1.0 + 0.05 * ease(ramp(t, T['spray'], 0.6)), 560, 850)
        if n == 'crystal':
            return grade(c[n].at(u), (1.10, 0.92, 0.66), 0.85, 1.25)
        if n == 'cloth':
            return grade(c[n].at(u), (1.06, 0.84, 0.52), 0.95, 1.15)
        if n == 'top80':
            return grade(c[n].at(u), (1.16, 1.02, 0.84), 1.05, 0.88)
        if n == 'bear2':
            f = 1 - ease(ramp(t, T['rack'], 0.42))
            i = c[n].at(u)
            if f > 0.02:
                s = cv2.GaussianBlur(cv2.resize(i, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 1 + 10 * f)
                i = cv2.resize(s, (W, H), interpolation=cv2.INTER_LINEAR)
            q = ramp(t, T['cold'], 0.45)
            return grade(i, (lerp(1.12, 0.45, q), lerp(1.0, 0.62, q), lerp(0.84, 0.95, q)), lerp(1.05, 0.25, q), lerp(0.92, 1.25, q))
        if n == 'cold':                                                                  # стоп-кадр: тон уходит в ночь
            q = ease_io(ramp(t, T['cold'] + 0.05, 0.95))
            return self.photo((1452, 1560, 1716), 0, 0.3, self.mixtone(self.AMBER, self.NIGHT, q, lerp(1.05, 0.80, q)))
        if n == 'night':
            return grade(c[n].at(u), (0.52, 0.72, 1.10), 0.50, 1.10)
        if n == 'topfl':
            q = ease_io(ramp(t, T['top'], 0.75))
            k = lerp(0.95, 0.14, ease_io(ramp(t, T['dark'], 0.50)))
            i = self.photo((lerp(1840, 1890, q), lerp(1180, 730, q), lerp(960, 810, q)), 0.0, 0.3, self.tone(*self.NIGHT, k=k))
            return i
        if n == 'carD':
            k = 1 - 0.80 * ease_io(ramp(t, T['stopped'] + 0.05, 0.5))
            return grade(self.zoom(c[n].at(u), 1.06, 560, 1000), (0.74 * k, 0.88 * k, 1.14 * k), 0.42, 0.90)
        if n in ('dawn', 'today'):
            vx, vy, vw = self.D.d['src']['d10']['view']
            cam = (vx + vw / 2, vy + vw * 8 / 9, vw)
            if n == 'dawn':
                return self.photo(cam, 0, 0.3, self.mixtone(self.NIGHT, self.PAPER, ease_io(ramp(t, T['dawn'], 0.9)), 1.05))
            i = grade(self.photo(cam, src=self.d10), (1.07, 1.01, 0.93), 1.05, 0.92)
            i = self.band(i, ramp(t, T['sun'], 0.75), 62)                                 # солнце проходит по стёклам
            return i
        if n == 'boxT':
            return grade(self.zoom(c[n].at(u), 1.0 + 0.10 * ease_io(ramp(t, T['open18'], 1.4)), 640, 980), (1.26, 0.94, 0.64), 0.80, 0.85)
        if n == 'topF':
            i = c[n].at(u)
            f = 1 - ease(ramp(t, T['top18'], 0.40))
            if f > 0.02:
                s = cv2.GaussianBlur(cv2.resize(i, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 1 + 9 * f)
                i = cv2.resize(s, (W, H), interpolation=cv2.INTER_LINEAR)
            i = grade(i, (1.12, 0.84, 0.50), 0.95, 1.75)                                  # белый стол → тёплый свет лампы
            return ((i.astype(np.uint16) * self.vig[:, :, None]) >> 8).astype(np.uint8)
        if n == 'bokeE':
            return grade(self.clip['bokeE'].at(u), (1.10, 0.86, 0.60), 1.0, 0.95)
        raise KeyError(n)

    # --- порядок сцен и чем закрыт стык: x — под инеем/дыханием (просто меняем), остальное — своё движение
    def cuts(self):
        T = self.T
        return [('bear', None, 0, 0), ('snow', 'reflect', T['refl'], 0.42), ('shop', 'x', T['ice3'] + 0.36, 0.14), ('carG', 'x', T['breath5'] + 0.20, 0.14),
                ('carL', 'x', T['palm6'] - 0.10, 0.12), ('crowd', 'x', T['ice7'] + 0.30, 0.12), ('feet', 'tilt', T['creak'], 0.36), ('mirror', 'glint', T['glint8'], 0.42),
                ('boke', 'x', T['dive'] + 0.66, 0.30), ('box', 'x', T['box'], 0.34), ('horse', 'x', T['hush'] + 0.45, 0.30), ('amberwall', 'x', T['breath12'] + 0.05, 0.25),
                ('sign', 'x', T['drip'] + 0.10, 0.16), ('perfume', 'x', T['spray'] + 0.10, 0.16), ('crystal', 'flash', T['facet'], 0.22), ('cloth', 'fold', T['cloth'], 0.36),
                ('top80', 'x', T['breath14'] + 0.22, 0.12), ('bear2', 'x', T['rack'] - 0.02, 0.24), ('cold', 'snowy', T['cold'] + 0.02, 0.36), ('night', 'snowy', T['snow'], 0.40),
                ('topfl', 'x', T['top'] - 0.06, 0.24), ('carD', 'x', T['toys'] - 0.02, 0.30), ('dawn', 'x', T['dawn'], 0.20), ('today', 'day', T['day'], 0.85),
                ('boxT', 'x', T['breath18'] + 0.16, 0.12), ('topF', 'x', T['top18'] - 0.02, 0.24), ('bokeE', 'x', T['breath19'] + 0.22, 0.30)]

    def world(self, t):
        cu = self.cuts()
        i = max(k for k, c in enumerate(cu) if c[2] <= t)
        n, kind, t0, d = cu[i]
        q = ramp(t, t0, d)
        B = self.scene(n, t)
        if q >= 1 or i == 0:
            return B
        A = self.scene(cu[i - 1][0], t)
        qe = ease_io(q)
        if kind == 'x':
            return cv2.addWeighted(A, 1 - qe, B, qe, 0)
        if kind == 'reflect':                                                            # улица сперва отражается в стекле, потом витрина гаснет
            A = cv2.resize(cv2.GaussianBlur(cv2.resize(A, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 0.6 + 12 * ease(q)), (W, H))
            a = cv2.convertScaleAbs(A, alpha=1 - ease_io(ramp(q, 0.15, 0.75)))
            b = cv2.convertScaleAbs(B, alpha=ease_io(ramp(q, 0.0, 0.85)))
            return cv2.subtract(cv2.add(a, b), cv2.convertScaleAbs(cv2.multiply(a, b, scale=1 / 255), alpha=1))
        if kind == 'tilt':                                                               # взгляд вниз, на пол
            dy = int(H * ease_io(q))
            o = np.empty_like(A)
            o[:H - dy] = A[dy:]
            o[H - dy:] = B[:dy]
            sp = abs(ease_io(min(q + 0.05, 1)) - ease_io(max(q - 0.05, 0))) * H / (0.1 * d) / FPS * 0.5
            return cv2.blur(o, (1, max(1, int(sp)))) if sp > 2 else o
        if kind in ('glint', 'fold', 'day', 'snowy'):
            X, Y = self.xx, self.yy
            if kind == 'glint':
                f = (X * 0.55 + Y * 0.83) / 2190
                m, wd = (q * 1.35 - 0.10 - f), 0.05
            elif kind == 'fold':
                f = (X * 0.92 + Y * 0.25 + 70 * np.sin(Y / 210)) / 1500
                m, wd = (q * 1.3 - 0.08 - f), 0.035
            elif kind == 'day':
                f = (W - X) / W * 0.75 + Y / H * 0.25 + 0.07 * self.N
                m, wd = (qe * 1.25 - 0.12 - f), 0.05
            else:
                f = 0.5 + 0.42 * self.N + 0.25 * (Y / H - 0.5)
                m, wd = (qe * 1.6 - 0.3 - f), (0.22 if n == 'night' else 0.05)
            k = np.clip(m / wd * 0.5 + 0.5, 0, 1)
            mk = cv2.resize((k * 255).astype(np.uint8), (W, H))
            o = np.empty_like(A)
            self.C.mix(o.ctypes.data, A.ctypes.data, B.ctypes.data, mk.ctypes.data, W * H)
            if kind in ('glint', 'day', 'fold'):
                wb = {'glint': 0.085, 'day': 0.06, 'fold': 0.07}[kind]
                am = {'glint': 150, 'day': 95, 'fold': -80}[kind] * math.sin(math.pi * min(q, 1)) ** 0.5
                g = np.exp(-(m / wb) ** 2) * abs(am)
                g3 = cv2.resize(np.dstack([g * 0.72, g * 0.92, g]).astype(np.uint8), (W, H))
                o = cv2.add(o, g3) if am > 0 else cv2.subtract(o, g3)
            return o
        if kind == 'flash':                                                              # блик флакона → грани хрусталя
            r = np.hypot(self.xx - 560, self.yy - 700) / 1500
            mk = cv2.resize((np.clip((q * 1.3 - r) / 0.12, 0, 1) * 255).astype(np.uint8), (W, H))
            o = np.empty_like(A)
            self.C.mix(o.ctypes.data, A.ctypes.data, B.ctypes.data, mk.ctypes.data, W * H)
            return cv2.convertScaleAbs(o, alpha=1 + 0.40 * math.sin(math.pi * q), beta=16 * math.sin(math.pi * q))
        raise KeyError(kind)

    # --- стекло
    def edge(self, r, cx=CX + 20, cy=860, rx=620, ry=1080, p=3.2):
        """Иней от краёв: r — сколько закрыто (0,1 — рамка, 1,3 — всё стекло)."""
        d = (np.abs((self.xx - cx) / rx) ** p + np.abs((self.yy - cy) / ry) ** p) ** (1 / p)
        return r - (1.12 - d) + 0.16 * self.N

    def hole(self, R, cx, cy):
        return np.hypot(self.xx - cx, self.yy - cy) / 560 - R / 560 + 0.10 * self.N

    def palm(self, pts, q, th, seed=0):
        """След ладони по пути pts: широкая полоса и бороздки от пальцев."""
        c = spline(pts, 8.0)
        n = int(len(c) * q)
        m = np.zeros((hH, hW), np.uint8)
        if n > 1:
            cv2.polylines(m, [np.int32(c[:n] * 8)], False, 255, th // 2, cv2.LINE_AA, 4)
            for k, o in enumerate((-0.60, -0.36, 0.40, 0.62)):
                tn = np.gradient(c[:n], axis=0)
                nr = np.stack([-tn[:, 1], tn[:, 0]], 1) / (np.hypot(*tn.T)[:, None] + 1e-6)
                cv2.polylines(m, [np.int32((c[:n] + nr * o * th) * 8)], False, 255 if k % 2 else 200, max(4, th // 11), cv2.LINE_AA, 4)
        m = cv2.GaussianBlur(m, (0, 0), 3)
        return cv2.resize(m, (W, H)), (c[max(n - 1, 0)] if n else c[0])

    def put_hand(self, img, x, y, t, scale=1.0, rot=0.0, op=0.92):
        """Ладонь на стекле: силуэт из съёмки, ладонь у точки (x, y)."""
        h = self.hand[int(t * 30) % len(self.hand)]
        hh, hw = h.shape
        c, s = math.cos(rot) * scale, math.sin(rot) * scale
        ax, ay = self.D.d['src']['hand']['palm']
        M = np.array([[c, -s, x - c * ax + s * ay], [s, c, y - s * ax - c * ay]])
        m = cv2.warpAffine(h, M, (W, H), flags=cv2.INTER_AREA)
        soft = cv2.resize(cv2.GaussianBlur(cv2.resize(m, (W // 4, H // 4)), (0, 0), 9), (W, H))
        img = cv2.convertScaleAbs(img, alpha=1.0) if op <= 0 else img
        k = (soft.astype(np.uint16) * int(op * 90)) // 255                              # мягкая тень на стекле
        img = ((img.astype(np.uint16) * (256 - k)[:, :, None]) >> 8).astype(np.uint8)
        k = (m.astype(np.uint16) * int(op * 256)) // 255
        dark = np.array([20, 17, 24], np.uint16)
        return ((img.astype(np.uint16) * (256 - k)[:, :, None] + dark * k[:, :, None]) >> 8).astype(np.uint8)

    def fog(self, g, cx, cy, rx, ry):
        """Дыхание: облако с рваным краем; g — сила 0…1,4."""
        d = np.hypot((self.xx - cx) / rx, (self.yy - cy) / ry) + 0.16 * self.F0 + 0.07 * self.N
        return np.clip((g - d * 0.9) / 0.42, 0, 1)

    def frame(self, t, subs=True):
        T = self.T
        S = self.world(t)
        if T['hush'] - 0.1 < t < T['hole11'] + 0.2:           # тишина: за инеем один раз проходит свет
            S = self.band(cv2.convertScaleAbs(S, alpha=0.72), ramp(t, T['hush'] + 0.05, 1.0), 150, (0.8, 0.3), 0.020)
        # рамка инея дышит: чуть нарастает внутри сцены
        marks = [0.0] + [T[k] for k in ('push1', 'melt4', 'open5', 'palm6', 'melt7', 'hole11', 'drip', 'sleeve', 'melt17', 'open18')]
        j = max(k for k, m in enumerate(marks) if m <= t)     # рамка нарастает, пока сцена открыта, и оттаивает на новой
        grown = lambda k, x: 0.070 + 0.013 * min(x - marks[k], 5.0)
        rim = lerp(grown(j - 1, marks[j]), grown(j, t), ease_io(ramp(t, marks[j], 0.4))) if j else 0.08
        L, G, Wm, z, zc = None, None, None, 1.0, (CX, 770)
        amb = np.array([64, 46, 34], np.float32)          # холодный свет улицы на инее (B, G, R)
        fogm, foga, iceop, gain, hand = 0.80, (30, 28, 27), 0.93, 0.10, None

        def nar(t0, d, a, b):                              # иней: от a к b за d секунд
            return lerp(a, b, ease_io(ramp(t, t0, d)))

        if t < T['refl'] + 0.5:                            # 1 — вечер, витрина, ладонь, проход внутрь
            zc = (CX, 760)
            z = 1 + 2.2 * ease_io(ramp(t, T['push1'], 0.85)) ** 1.6
            q0 = 0.26 + 0.74 * ease_io(ramp(t, T['wipe1'], 1.05))
            pts = [(330, 560), (520, 500), (700, 610), (720, 820), (560, 960), (360, 900), (300, 720), (430, 640), (590, 700), (560, 820), (460, 800)]
            Wm, hp = self.palm(pts, q0, 235)
            G = self.fog(1.36, CX, 760, 560, 700) * (1 - ramp(t, T['push1'] + 0.25, 0.5))
            r = nar(T['push1'] + 0.05, 0.8, 0.50, 0.05)
            L = np.maximum(self.edge(r, CX, 760, 560, 900, 2.2), -9)
            if t < T['push1'] + 0.5:
                ko = ramp(t, T['push1'] - 0.06, 0.34)
                hand = (hp[0] + 40 + 420 * ko ** 2, hp[1] + 60 + 760 * ko ** 2, 0.95, -0.10 + 0.16 * math.sin(t * 5))
            if z > 1.6:
                rim *= ramp(t, T['push1'] + 0.6, 0.5)
        elif t < T['breath5']:                             # 3–4 — снег стал инеем, иней растаял от витрины
            if t < T['melt4'] - 0.02:
                q = ease_io(ramp(t, T['ice3'], 0.42))
                L = q * 2.1 - (H - self.yy) / H * 1.25 - 0.35 + 0.30 * self.N
            else:
                r = nar(T['melt4'], 0.75, 1.45, rim)
                L = self.edge(r, CX, 1050)
        elif t < T['breath6']:                             # 5 — дыхание во всё стекло, сохнет к середине
            g = 1.9 * ease(ramp(t, T['breath5'], 0.24)) - 2.1 * ease_io(ramp(t, T['open5'] - 0.05, 0.75))
            if g > 0:
                d = 1 - np.hypot((self.xx - 520) / 900, (self.yy - 860) / 1250) * 0.9 + 0.12 * self.F0
                q = ramp(t, T['open5'] - 0.05, 0.75)
                G = self.fog(g if q <= 0 else 1.9, CX, 860, 620, 900)
                if q > 0:
                    G = G * np.clip((d - ease_io(q) * 1.25) / 0.25, 0, 1)
        elif t < T['ice7']:                                # 6 — дыхание, «5» пальцем, ладонь стирает, карусель
            G = self.fog(1.75 * ease(ramp(t, T['breath6'], 0.26)), CX, 760, 620, 900) * (1 - ramp(t, T['palm6'] + 0.5, 0.35))
            Wm = self.f5.mask(ease_io(ramp(t, T['five'], 0.46))).copy()
            q = ease_io(ramp(t, T['palm6'], 0.55))
            gain, fogm, foga = 0.45, 0.50, (20, 20, 20)
            if q > 0:
                m, hp = self.palm([(150, 560), (860, 470), (900, 640), (160, 780), (130, 960), (880, 900), (900, 1130), (150, 1240)], q, 290)
                Wm = np.maximum(Wm, m)
                z = 1 + 0.5 * ease_io(ramp(t, T['palm6'] + 0.3, 0.6))
                rim *= 1 - 0.4 * ramp(t, T['palm6'] + 0.3, 0.5)
                ko = ramp(t, T['palm6'] + 0.50, 0.25)
                if ko < 1:
                    hand = (hp[0] + 60, hp[1] + 90 + 900 * ko, 1.05, -0.12)
        elif t < T['creak'] + 0.4:                         # 7 — иней закрыл, растаял от тепла внутри
            amb = np.array([lerp(64, 44, ramp(t, T['ice7'], 0.3)), 62, lerp(34, 92, ramp(t, T['ice7'], 0.3))], np.float32) if t < T['melt7'] + 0.7 else amb
            r = nar(T['ice7'], 0.34, rim, 1.5) if t < T['melt7'] else nar(T['melt7'], 0.60, 1.5, rim)
            L = self.edge(r, CX - 40, 900)
        elif T['dive'] <= t < T['ice10']:                  # 8–9 — сквозь зеркало; у самого стекла — дыхание
            rim *= 1 - 0.55 * math.sin(math.pi * ramp(t, T['dive'], 1.3))
            g = 0.95 * ease(ramp(t, T['hat'], 0.25)) - 1.2 * ease_io(ramp(t, T['hat'] + 0.32, 0.55))
            if g > 0:
                G = self.fog(g, CX, 960, 420, 420) * 0.9
            if t < T['box'] - 0.1:                            # ладонь ложится на зеркало: «դու ես»
                a, b = ease(ramp(t, T['touch'], 0.22)), ease_io(ramp(t, T['hat'] + 0.22, 0.35))
                if a > 0 and b < 1:
                    hand = (CX + 60 + 40 * b, 800 + 60 * (1 - a) + 330 * b, 1.12 + 0.10 * (1 - a), 0.05 + 0.10 * b, 0.90 * a * (1 - b))
        elif T['ice10'] <= t < T['breath12']:              # 10–11 — тишина под инеем; маленький кружок, который зарастает
            r = nar(T['ice10'], 0.55, rim, 1.55)
            L = self.edge(r)
            if t > T['hole11'] - 0.1:
                R = 330 * ease(ramp(t, T['hole11'], 0.45)) - 380 * ease_io(ramp(t, T['shrink'], 0.95)) + 6 * math.sin(t * 7)
                L = np.minimum(L, self.hole(R, CX, 740) * 1.6)
            iceop = 0.95
        elif T['breath12'] <= t < T['spray']:              # 12 — «1937» пальцем, капля открывает 1939 год
            r = nar(T['drip'] + 0.10, 0.6, 0.36, rim) if t > T['drip'] else lerp(1.55, 0.36, ease(ramp(t, T['breath12'], 0.34)))
            L = self.edge(r, CX, 820)
            if t > T['drip']:                               # у дверей иней держится гуще снизу слева
                L = np.maximum(L, self.edge(0.27, 640, 700, 640, 1080) * ease_io(ramp(t, T['drip'] + 0.2, 0.4)) - 0.4 * (1 - ramp(t, T['drip'] + 0.2, 0.4)))
            G = self.fog(1.7, CX, 760, 640, 820) * ease(ramp(t, T['breath12'] - 0.02, 0.24))
            fogm, foga, gain = 0.50, (10, 15, 20), 0.70
            Wm = self.f37.mask(ramp(t, T['write'], T['drip'] - T['write'] - 0.10)).copy()
            ex, ey = self.f37.end
            qd = ease_io(ramp(t, T['drip'] - 0.12, 0.42))
            drip(Wm, ex, ey, qd, 420, 11)
            for (bx, by, _), t0, ln, sd in zip(self.f37.bottoms, (0.62, 1.06, 1.60), (150, 250, 110), (4, 6, 9)):
                drip(Wm, bx, by, ease(ramp(t, T['write'] + t0, 0.9)), ln, 6, seed=sd)      # тонкие капли с первых цифр
            q = ease_io(ramp(t, T['drip'] + 0.20, 0.55))
            if q > 0:                                       # дорожка капли расходится в окно
                d = np.abs(self.xx - ex) / 1050 + 0.05 * self.N + 0.10 * np.clip((ey - self.yy) / 900, 0, 1)
                Wm = np.maximum(Wm, cv2.resize((np.clip((q * 1.15 - d) / 0.05, 0, 1) * 255).astype(np.uint8), (W, H)))
                gain *= 1 - q
        elif T['spray'] <= t < T['facet']:                 # 13 — брызги духов оседают облаком
            q = ramp(t, T['spray'], 0.24)
            g = 1.9 * ease(q)
            G = self.fog(g, 560, 660, 760, 1100) * (1 - ease_io(ramp(t, T['spray'] + 0.26, 0.42)))
            fogm, foga = 0.86, (26, 34, 42)
        elif T['breath14'] <= t < T['cold']:               # 14 — рукав
            G = self.fog(1.75 * ease(ramp(t, T['breath14'], 0.22)), CX, 800, 640, 1000) * (1 - ramp(t, T['sleeve'] + 0.42, 0.3))
            q = ease_io(ramp(t, T['sleeve'], 0.42))
            Wm, _ = self.palm([(-80, 520), (1160, 420), (1160, 760), (-80, 900), (-80, 1240), (1160, 1180), (1160, 1640), (-80, 1700)], q, 400)
        elif T['cold'] <= t < T['toys']:                   # 15 — холод: иней ползёт внутрь
            r = nar(T['cold'], 1.1, rim, 0.25) - 0.08 * ease_io(ramp(t, T['top'] - 0.2, 0.5))
            L = self.edge(r)
            amb = np.array([lerp(64, 92, ramp(t, T['cold'], 0.8)), 60, 40], np.float32)
        elif T['toys'] <= t < T['day'] + 0.9:              # 16–17 — игрушки гаснут, всё замерзает; рассвет топит иней сверху вниз
            if t < T['dawn'] + 0.12:
                r = nar(T['toys'] - 0.05, 0.4, 0.45, 0.17) + (nar(T['close16'], 0.75, 0, 1.2) if t > T['close16'] else 0)
                L = self.edge(r)
                amb = np.array([92, 60, 40], np.float32) * lerp(1, 0.7, ramp(t, T['stopped'], 0.6))
            else:
                qd = ease_io(ramp(t, T['dawn'], 0.5))
                amb = np.array([92, 60, 40], np.float32) * lerp(0.7, 1.7, qd)
                q = ease_io(ramp(t, T['melt17'] - 0.10, 0.95))
                run = 0.10 * np.sin(self.xx / 47) + 0.07 * np.sin(self.xx / 19 + 2)     # талая вода бежит дорожками
                L = np.maximum(1.25 - (q * 2.45 - self.yy / H * 1.05 + run * math.sin(math.pi * q)) + 0.22 * self.N, self.edge(rim))
        elif T['breath18'] <= t < T['breath19']:           # 18 — тёплый огонёк: дыхание, кружок пальцами, проход
            G = self.fog(1.75 * ease(ramp(t, T['breath18'], 0.24)), CX, 800, 640, 1000) * (1 - ease_io(ramp(t, T['open18'] + 0.40, 0.45)))
            q = ease_io(ramp(t, T['open18'], 0.62))
            Wm, _ = self.palm([(500, 780), (560, 730), (610, 800), (540, 890), (420, 860), (400, 720), (520, 620), (700, 700), (710, 900), (540, 1020), (320, 930), (300, 680)], q, 200)
            r = nar(T['open18'] + 0.25, 0.6, 0.50, rim) if t > T['breath18'] + 0.15 else nar(T['breath18'], 0.15, rim, 0.50)
            L = self.edge(r, CX, 800)
        elif t >= T['breath19']:                           # 19 — девиз
            q = ease(ramp(t, T['breath19'], 0.42))
            r = lerp(rim, 0.22, ease_io(ramp(t, T['breath19'], 0.8)))
            L = self.edge(r, CX, 860)
            G = self.fog(1.75 * q, CX, 830, 660, 950)
            fogm, foga, gain = 0.48, (8, 16, 26), 0.75
            Wm = np.maximum(self.m1.mask(ramp(t, T['motto'], 0.86)), self.m2.mask(ramp(t, T['motto2'], 1.30)))
            Wm = np.maximum(Wm, self.m3.mask(ramp(t, T['site'], 0.85)))
            ex, ey = self.m2.end
            drip(Wm, ex, ey - 6, ease_io(ramp(t, T['site'] - 0.25, 1.5)), 250, 8, seed=8)
        E = self.edge(rim)
        L = E if L is None else np.maximum(L, E if z < 1.6 else -9)
        if G is None:
            G = np.zeros((hH, hW), np.float32)
        out = self.glass(S, L, G, Wm, z, zc, amb, iceop, fogm, foga, gain)
        if hand:
            out = self.put_hand(out, *hand[:2], t, *hand[2:])
        return self.subs(out, t) if subs else out

    def glass(self, S, L, G, Wm, z, zc, amb, iceop, fogm, foga, gain):
        iA, iL = self.iA0, self.iL0
        L = L.astype(np.float32)
        G = G.astype(np.float32)
        if z > 1.001:                                      # камера идёт сквозь стекло: иней и круг уходят за край
            M = np.array([[z, 0, zc[0] * (1 - z)], [0, z, zc[1] * (1 - z)]])
            Mh = np.array([[z, 0, zc[0] / 2 * (1 - z)], [0, z, zc[1] / 2 * (1 - z)]])
            iA = cv2.warpAffine(iA, M, (W, H), borderMode=cv2.BORDER_REFLECT)
            iL = cv2.warpAffine(iL, M, (W, H), borderMode=cv2.BORDER_REFLECT)
            L = cv2.warpAffine(L, Mh, (hW, hH), borderMode=cv2.BORDER_REPLICATE)
            G = cv2.warpAffine(G, Mh, (hW, hH), borderMode=cv2.BORDER_REPLICATE)
            if Wm is not None:
                Wm = cv2.warpAffine(Wm, M, (W, H))
        L, G = cv2.resize(L, (W, H)), cv2.resize(G, (W, H))
        s8 = cv2.resize(S, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        B = cv2.resize(cv2.GaussianBlur(s8, (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR)
        M_ = cv2.resize(cv2.GaussianBlur(s8, (0, 0), 3.2), (W, H), interpolation=cv2.INTER_LINEAR)
        if Wm is None:
            Wm = self._z = getattr(self, '_z', None) if getattr(self, '_z', None) is not None else np.zeros((H, W), np.uint8)
            R = Wm
        else:                                              # валик воды по краю следа
            w4 = cv2.resize(Wm, (hW, hH), interpolation=cv2.INTER_AREA)
            R = cv2.resize(cv2.subtract(cv2.GaussianBlur(w4, (0, 0), 3.0), w4), (W, H))
        o = np.empty_like(S)
        fa = np.array(foga, np.float32)
        am = np.ascontiguousarray(amb, np.float32) * 1.5
        c = np.ascontiguousarray
        a = [c(x) for x in (S, B, M_, iL, iA, L, G, Wm, R)]
        self.C.glass(o.ctypes.data, *[x.ctypes.data for x in a], W * H, 0.42, 0.13, am.ctypes.data, 1.25, iceop, fogm, fa.ctypes.data, gain, 0.9)
        return o

    def cover(self, path):
        S = self.photo((1570, 1130, 1480), 0, 0.3, self.tone(*self.GOLDP, k=1.14))
        bk = cv2.GaussianBlur(cv2.resize(self.scene('boke', self.D.d['clips']['boke']['at'] + 1), (W // 4, H // 4)), (0, 0), 3)
        bk = cv2.resize(bk, (W, H))
        m = np.hypot(self.xx - 520, self.yy - 790) / 500 + 0.03 * self.N
        mk = cv2.resize((np.clip((1.02 - m) / 0.10, 0, 1) * 255).astype(np.uint8), (W, H))
        o = np.empty_like(S)
        self.C.mix(o.ctypes.data, c_(bk), c_(S), c_(mk), W * H)
        Wm, _ = self.palm([(x - 20, (y - 860) * 1.06 + 790) for x, y in ((540, 860), (640, 760), (720, 900), (560, 1010), (380, 900), (430, 660), (640, 560), (840, 760), (800, 1060), (540, 1180), (270, 1010), (260, 740), (400, 580))], 1, 270)
        o = self.glass(o, self.edge(0.48, 520, 790, 620, 960, 2.4), self.fog(1.6, 520, 790, 660, 880), Wm, 1.0, (520, 790), np.array([64, 46, 34], np.float32), 0.93, 0.80, (24, 30, 38), 0.05)
        im = Image.fromarray(cv2.cvtColor(o, cv2.COLOR_BGR2RGB)).convert('RGBA')
        for k, (txt, y) in enumerate((('Մանկական', 1108), ('աշխարհ', 1222))):
            f = ImageFont.truetype(str(ROOT / self.D.d['font_arm']), 121)
            lay = Image.new('RGBA', im.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            d.text((CX, y), txt, font=f, fill=(255, 226, 150, 255), anchor='ms')
            a = np.asarray(lay)[:, :, 3].astype(np.float32) / 255
            sha = np.clip(cv2.GaussianBlur(a, (0, 0), 26) * 1.5 + cv2.GaussianBlur(a, (0, 0), 6) * 0.9, 0, 0.92)
            base = np.asarray(im.convert('RGB')).astype(np.float32) * (1 - sha[:, :, None])
            im = Image.alpha_composite(Image.fromarray(base.astype(np.uint8)).convert('RGBA'), lay)
        im.convert('RGB').save(path, quality=93)


def c_(x):
    return np.ascontiguousarray(x).ctypes.data


# ------------------------------------------------------------------ звук
def sound(D, V, out):
    """Голос + события + две среды: улица глухо (снаружи), тепло внутри; проход сквозь стекло слышен."""
    T, sr = V.T, 48000
    n = int(D.dur * sr) + sr
    mix = np.zeros((n, 2), np.float64)

    def load(p):
        r = subprocess.run([FF, '-v', 'error', '-i', str(p), '-f', 'f32le', '-ac', '2', '-ar', str(sr), '-'], capture_output=True)
        return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)

    def lp(x, fc):                                           # глуше: «за стеклом»
        a = 1 - math.exp(-2 * math.pi * fc / sr)
        from scipy.signal import lfilter
        return lfilter([a], [1, a - 1], lfilter([a], [1, a - 1], x, axis=0), axis=0)

    def add(name, at, db, fc=None, dur=None, fin=0.02, fout=0.12, speed=None):
        p = next((q for q in (ROOT / f'content/sfx/eleven/{name}.mp3', ROOT / f'content/sfx/{name}.mp3') if q.exists()), None)
        if p is None:
            sys.exit(f'СТОП: нет звука {name}')
        x = load(p)
        if dur and len(x) < dur * sr:                        # среда длиннее файла — петля с перехлёстом
            f = int(0.4 * sr)
            while len(x) < dur * sr:
                r = np.linspace(0, 1, f)[:, None]
                x = np.vstack([x[:-f], x[-f:] * (1 - r) + x[:f] * r, x[f:]])
        if dur:
            x = x[:int(dur * sr)]
        if fc:
            x = lp(x, fc)
        a, b = min(int(fin * sr), len(x)), min(int(fout * sr), len(x))
        x = x.copy()
        x[:a] *= np.linspace(0, 1, a)[:, None]
        x[-b:] *= np.linspace(1, 0, b)[:, None]
        rms = np.sqrt((x ** 2).mean() + 1e-12)
        pk = np.abs(x).max() + 1e-9
        g = 10 ** (db / 20) / max(rms * 2.2, pk * 0.55)      # ровнять файлы между собой
        i = max(0, int(at * sr))
        m = min(len(x), n - i)
        mix[i:i + m] += x[:m] * g
        ev.append([name, round(at, 2), db])

    ev = []
    # среды
    add('amb_night-1', 0, -33, 700, T['push1'] + 0.7, 0.05, 0.6)
    add('carousel_far-1', 0, -30, 600, T['push1'] + 0.5, 0.05, 0.5)
    add('carousel_far-1', T['push1'] + 0.35, -25, None, T['refl'] - T['push1'], 0.5, 0.4)
    add('snow_steps-1', T['refl'] + 0.12, -17, 3500, None, 0.05, 0.25)
    add('amb_night-1', T['refl'], -27, 1500, T['melt4'] - T['refl'] + 0.2, 0.3, 0.4)
    add('amb_room-1', T['melt4'], -31, None, T['hush'] - T['melt4'], 0.5, 0.35)
    add('carousel_far-1', T['open5'], -24, None, T['breath6'] - T['open5'] + 0.2, 0.3, 0.4)
    add('carousel_far-1', T['palm6'] + 0.1, -20, None, T['ice7'] - T['palm6'] + 0.2, 0.25, 0.4)
    add('crowd_shop_far-1', T['melt7'], -20, None, T['glint8'] - T['melt7'] + 0.2, 0.25, 0.5)
    add('warm_hum-1', T['hole11'], -26, 900, 2.2, 0.3, 0.6)
    add('crowd_shop_far-1', T['drip'] + 0.25, -26, 1800, T['cold'] - T['drip'], 0.4, 0.3)
    add('amb_night-1', T['cold'], -24, 1600, T['dawn'] - T['cold'], 0.4, 0.4)
    add('era_night-1', T['cold'] + 0.05, -20, 900, None, 0.1, 0.6)
    add('amb_still-1', T['melt17'], -30, None, T['breath18'] - T['melt17'], 0.4, 0.4)
    add('amb_room-1', T['open18'], -34, None, T['fall'] - T['open18'], 0.4, 0.1)
    # события
    for a in [('breath_glass-1', 0.0, -17), ('glass_wipe-1', T['wipe1'] + 0.04, -15), ('air_move-1', T['push1'] + 0.05, -17), ('soft_bloom-1', T['lights'], -21),
              ('frost_grow-1', T['ice3'], -17), ('ice_melt_drip-1', T['melt4'], -20), ('breath_glass-1', T['breath5'] - 0.05, -17), ('coin_drop-1', T['five'] + 0.10, -13),
              ('finger_squeak-1', T['five'], -20), ('glass_wipe-1', T['palm6'], -16), ('air_move-1', T['palm6'] + 0.2, -20), ('soft_bloom-1', T['ride'], -23),
              ('frost_grow-1', T['ice7'], -18), ('air_move-1', T['melt7'], -21), ('parquet_creak-1', T['creak'] + 0.22, -13), ('mirror_shimmer-1', T['glint8'], -18),
              ('air_move-1', T['dive'] + 0.1, -18), ('breath_glass-1', T['hat'], -20), ('box_thud-1', T['box'] + 0.12, -19), ('frost_grow-1', T['ice10'] - 0.12, -21),
              ('frost_grow-1', T['shrink'], -16), ('breath_glass-1', T['breath12'], -17), ('finger_squeak-1', T['write'], -15), ('ice_melt_drip-1', T['drip'] - 0.1, -17),
              ('air_move-1', T['drip'] + 0.25, -20), ('glass_ting-1', T['spray'] + 0.02, -21), ('breath_glass-1', T['spray'], -20), ('glass_ting-1', T['facet'], -14),
              ('fabric_swish-1', T['cloth'], -14), ('breath_glass-1', T['breath14'], -19), ('glass_wipe-1', T['sleeve'], -15), ('top_spin-1', T['sleeve'] + 0.2, -21),
              ('soft_bloom-1', T['rack'], -23), ('frost_grow-1', T['cold'], -16), ('light_off_buzz-1', T['dark'] - 0.1, -14), ('frost_grow-1', T['close16'], -18),
              ('ice_melt_drip-1', T['melt17'], -17), ('ice_melt_drip-1', T['melt17'] + 0.6, -21), ('soft_bloom-1', T['day'] + 0.1, -21), ('glass_ting-1', T['sun'], -24),
              ('breath_glass-1', T['breath18'], -17), ('glass_wipe-1', T['open18'], -18), ('air_move-1', T['open18'] + 0.3, -21), ('top_spin-1', T['top18'], -20),
              ('top_fall-1', T['fall'] - 1.35, -13), ('breath_glass-1', T['breath19'], -14), ('finger_squeak-1', T['motto'], -16), ('finger_squeak-1', T['motto2'], -16),
              ('finger_squeak-1', T['site'], -19), ('final_chord-1', T['motto'] - 0.1, -20)]:
        add(*a)
    # тишина: на «Բայց գիտե՞ս ինչ» и после падения юлы — только голос и воздух
    env = np.ones(n)
    tt = np.arange(n) / sr
    for a, b, k in ((T['hush'] - 0.10, T['hole11'] - 0.10, 0.06), (T['breath18'] - 0.75, T['breath18'] - 0.12, 0.25), (T['fall'] + 0.75, T['breath19'] - 0.04, 0.03)):
        env *= 1 - (1 - k) * np.clip(np.minimum((tt - a) / 0.22, (b - tt) / 0.10), 0, 1)
    mix *= env[:, None]
    vo = load(ROOT / D.d['voice']['file'])
    ve = np.abs(vo).max(1)
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    duck = np.zeros(n)
    m = min(n, len(ve))
    duck[:m] = np.clip(uniform_filter1d(maximum_filter1d(ve[:m], int(0.12 * sr)), int(0.10 * sr)) / 0.12, 0, 1)
    mix *= (1 - 0.40 * duck)[:, None]                         # под голосом тише
    mix[:m] += vo[:m]
    raw = out.with_suffix('.raw.wav')
    mix = mix[:int(D.dur * sr)]
    mix[-int(0.35 * sr):] *= np.linspace(1, 0, int(0.35 * sr))[:, None]
    subprocess.run([FF, '-y', '-v', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(sr), '-i', '-', '-c:a', 'pcm_f32le', str(raw)], input=mix.astype(np.float32).tobytes(), check=True)
    gain = D.d['target_lufs'] - v1.measure_lufs(raw)
    for _ in range(3):
        sh([FF, '-y', '-v', 'error', '-i', str(raw), '-af', f'volume={gain:.2f}dB,alimiter=limit=0.87:attack=5:release=60:level=0', '-ar', str(sr), str(out)])
        fix = D.d['target_lufs'] - v1.measure_lufs(out)
        if abs(fix) < 0.15:
            break
        gain += fix
    # насколько всё остальное ниже голоса, пока он звучит
    talk = duck[:len(mix)] > 0.5
    vv = np.zeros_like(mix)
    vv[:min(m, len(mix))] = vo[:min(m, len(mix))]
    rest = mix - vv
    db = 20 * math.log10(np.sqrt((vv[talk] ** 2).mean()) / (np.sqrt((rest[talk] ** 2).mean()) + 1e-9))
    return {'lufs': v1.measure_lufs(out), 'gain': round(gain, 2), 'voice_over_rest_db': round(db, 1), 'events': ev}


# ------------------------------------------------------------------ рендер
def part(a):
    desc, f0, f1, out, crf = a
    D = Desc(desc)
    V = Vit2(D)
    p = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), '-pix_fmt', 'yuv420p', '-threads', '1', str(out)], stdin=subprocess.PIPE)
    for i in range(f0, f1):
        p.stdin.write(V.frame(i / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return out


def render(D, to=None, procs=2, frm=0.0, out=None):
    """Мастер частями (crf 14) → один файл до 48 МБ двумя проходами."""
    from multiprocessing import Pool
    pd = D.rep / 'parts'
    pd.mkdir(parents=True, exist_ok=True)
    dur = D.dur if to is None else min(to, D.dur)
    a, b = int(round(frm * FPS)), int(round(dur * FPS))
    k = max(1, math.ceil((b - a) / 120))
    bd = [a + round((b - a) * j / k) for j in range(k + 1)]
    jobs = [(str(D.path), bd[j], bd[j + 1], str(pd / f'p{j:03d}.mp4'), 14) for j in range(k)]
    with Pool(procs) as p:
        for i, _ in enumerate(p.imap(part, jobs)):
            print(f'{i + 1}/{k}', flush=True)
    (pd / 'list.txt').write_text(''.join(f"file '{j[3]}'\n" for j in jobs))
    master = D.rep / 'master.mp4'
    sh([FF, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(pd / 'list.txt'), '-c', 'copy', str(master)])
    return mux(D, master, out, frm, dur)


def mux(D, master, out=None, frm=0.0, dur=None):
    dur = dur or D.dur
    V = Vit2(D)
    wav = D.rep / 'mix.wav'
    snd = sound(D, V, wav)
    (D.rep / 'sound.json').write_text(json.dumps(snd, ensure_ascii=False, indent=1))
    out = Path(out) if out else ROOT / D.d['out']
    out.parent.mkdir(parents=True, exist_ok=True)
    kb = int(min(D.d.get('mb', 45) * 8192 / (dur - frm) - 200, 12000))
    log = str(D.rep / 'x264')
    base = [FF, '-y', '-v', 'error', '-i', str(master)]
    enc = ['-c:v', 'libx264', '-preset', 'medium', '-b:v', f'{kb}k', '-maxrate', f'{int(kb * 1.6)}k', '-bufsize', f'{kb * 2}k', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-passlogfile', log]
    sh(base + enc + ['-pass', '1', '-an', '-f', 'null', '-'])
    sh(base + ['-ss', f'{frm:.3f}', '-i', str(wav), '-map', '0:v', '-map', '1:a'] + enc + ['-pass', '2', '-c:a', 'aac', '-b:a', '192k', '-t', f'{dur - frm:.3f}', '-movflags', '+faststart', str(out)])
    print('готово', out, snd['lufs'], 'LUFS, голос выше остального на', snd['voice_over_rest_db'], 'дБ')
    return out


def check(D, V):
    """Размер, к/с, вес, громкость, субтитры = голос, окно смысла, самая длинная пауза без события, самые тихие две секунды картинки."""
    red, out = [], ROOT / D.d['out']
    info = json.loads(sh([FP, '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate:format=duration,size', '-of', 'json', str(out)]))
    vs = [s for s in info['streams'] if s['codec_type'] == 'video'][0]
    if (vs['width'], vs['height']) != (W, H):
        red.append('размер')
    if vs['r_frame_rate'] != '60/1':
        red.append('к/с ' + vs['r_frame_rate'])
    mb = int(info['format']['size']) / 1e6
    if mb > 48:
        red.append(f'файл {mb:.1f} МБ > 48')
    lufs = v1.measure_lufs(out)
    if abs(lufs - D.d['target_lufs']) > 1:
        red.append(f'громкость {lufs:.1f}')
    e = v1.subs_vs_voice(D)
    if e or [x for c in V.chunks for x in c['toks']] != V.toks:
        red.append('субтитры ≠ голос')
    for c in V.chunks:
        if max(c['s'], 0) < c['toks'][0]['s'] - 0.15 or c['e'] > c['toks'][-1]['e'] + 0.4:
            red.append('субтитр не вовремя: ' + c['toks'][0]['t'])
        if min(V.tw(' '.join(x['t'] for x in c['toks'])), SUB_W) > 760:
            red.append('субтитр шире окна')
    for f in (V.f5, V.f37, V.m1, V.m2, V.m3):
        if f.box[0] < 120 or f.box[1] > 880:
            red.append(f'надпись пальцем вне окна: {f.box}')
    ev = sorted(set(round(x, 2) for k, x in V.T.items() if k != 'end') | {0.0})
    gap = [(a, b) for a, b in zip(ev, ev[1:]) if b - a > 2.0]
    if gap:
        red.append(f'без события > 2 с: {gap}')
    cap, prev, mv = cv2.VideoCapture(str(out)), None, []
    i = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if i % 12 == 0:
            g = cv2.resize(cv2.cvtColor(cap.retrieve()[1], cv2.COLOR_BGR2GRAY), (108, 192), interpolation=cv2.INTER_AREA).astype(np.float32)
            if prev is not None:
                mv.append(float((np.abs(g - prev) > 3).mean()))
            prev = g
        i += 1
    two = [(round(sum(mv[j:j + 10]) / 10, 3), round(j / 5, 1)) for j in range(len(mv) - 9)]
    rep = {'size_mb': round(mb, 2), 'fps': vs['r_frame_rate'], 'lufs': lufs, 'dur': float(info['format']['duration']), 'frames': i,
           'quietest_2s': sorted(two)[:4], 'red': red}
    (D.rep / 'check.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return red


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['prep', 'stills', 'render', 'mux', 'cover', 'check', 'subs', 'sheet'])
    ap.add_argument('desc')
    ap.add_argument('arg', nargs='?')
    ap.add_argument('--to', type=float)
    ap.add_argument('--from', dest='frm', type=float, default=0.0)
    ap.add_argument('--procs', type=int, default=2)
    ap.add_argument('--out')
    a = ap.parse_args()
    D = Desc(a.desc)
    D.rep.mkdir(parents=True, exist_ok=True)
    if a.cmd == 'prep':
        return prep(D, a.arg.split(',') if a.arg else None)
    V = Vit2(D)
    if a.cmd == 'stills':
        od = Path(a.out) if a.out else D.rep / 'stills'
        od.mkdir(parents=True, exist_ok=True)
        for t in [float(x) for x in a.arg.split(',')]:
            cv2.imwrite(str(od / f't{t:05.2f}.jpg'), V.frame(t), [1, 92])
    elif a.cmd == 'render':
        render(D, a.to, a.procs, a.frm, a.out)
    elif a.cmd == 'mux':
        mux(D, D.rep / 'master.mp4', a.out)
    elif a.cmd == 'sheet':
        v1.sheet(ROOT / D.d['out'], ROOT / D.d['out'].replace('.mp4', '-sheet.jpg'))
    elif a.cmd == 'cover':
        V.cover(ROOT / D.d['cover'])
    elif a.cmd == 'subs':
        for c in V.chunks:
            print(f"{c['s']:6.2f}–{c['e']:6.2f}  " + ' '.join(x['t'] for x in c['toks']))
        print('subsVsVoice:', v1.subs_vs_voice(D) or 'ok')
        print(json.dumps({k: round(x, 2) for k, x in V.T.items()}, ensure_ascii=False))
    elif a.cmd == 'check':
        sys.exit(1 if check(D, V) else 0)


if __name__ == '__main__':
    main()
