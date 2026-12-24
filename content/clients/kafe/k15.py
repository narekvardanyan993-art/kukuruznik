#!/usr/bin/env python3
"""Кофейня: ролик-образец «Одна линия» (24.12, ZADACHA-15; съёмки и переходы — из k14.py).

    python3 content/clients/kafe/k15.py                 # полная сборка → content/out/kafe-15.mp4 + листы + check.json
    python3 content/clients/kafe/k15.py --still 1.6,4.4 # отдельные кадры → work/kafe/k15/still/
    python3 content/clients/kafe/k15.py --audio         # только звук; --sheets — только листы и замеры по готовому mp4

Картинка — живые съёмки Pexels (work/kafe/stok/k14-*). Кодом: движение камеры, маски букв, текст, цвет.
Съёмка идёт целым числом исходных кадров на кадр ролика (без смешанных «двойных» кадров); медленный план у окна — поток DIS.
Переходы: хлыст = одна длинная лента из двух планов, смаз — вдоль движения; нырок в молоко и полёт сквозь Օ — без склейки вообще
(маска закрывается/раскрывается внутри одной и той же съёмки). Стыки — на долях «Dreamy Jazz» (110 BPM). Линия и слова — liniya.py: один путь через весь ролик, едет за предметами.
"""
import json
import math
import os
import shutil
import subprocess
import sys
from multiprocessing import Pool

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import liniya as LN  # noqa: E402
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
W, H, FPS = 1080, 1920, 60
BEAT = 60 / 110.01
T = round(30 * BEAT * FPS) / FPS
NF = int(round(T * FPS))
STOK = os.path.join(ROOT, 'work/kafe/stok')
WORK = os.path.join(ROOT, 'work/kafe/k15')
OUT = os.path.join(ROOT, 'content/out')
SERIF = os.path.join(ROOT, 'content/remotion/fonts/NotoSerifArmenian-var.woff2')
BLACK = os.path.join(ROOT, 'content/remotion/fonts/NotoSansArmenian-Black.woff2')
cv2.setNumThreads(1)


def tool(n):
    p = os.path.join(ROOT, '_bin', n)
    if sys.platform == 'darwin' and os.path.exists(p):
        return p
    return shutil.which(n) or p


FF, FP = tool('ffmpeg'), tool('ffprobe')


def b(k):
    return round(k * BEAT * FPS) / FPS


# стыки (доли)
C1, C2, C3, C4, C5, C6, C7, C8 = b(4), b(7), b(10), b(13), b(16), b(19), b(22), b(24)
CUTS = [('1 хлыст вниз: эспрессо → зёрна', C1), ('2 хлыст вбок: зёрна → питчер', C2), ('3 нырок в молоко → буквы', C3),
        ('4 полёт сквозь Օ → чашка', C4), ('5 хруст: узор → круассан', C5), ('6 хлыст за рукой: круассан → подача', C6),
        ('7 полоса света, чашка в чашку: стойка → окно', C7)]


def F(t):
    return int(round(t * FPS))


def cl(x):
    return min(1.0, max(0.0, x))


def eo(x, p=3.0):
    return 1 - (1 - cl(x)) ** p


def ei(x, p=3.0):
    return cl(x) ** p


def ss(x):
    x = cl(x)
    return x * x * (3 - 2 * x)


def lerp(a, c, u):
    return a + (c - a) * u


def lg(a, c, u):
    return math.exp(lerp(math.log(a), math.log(c), u))


def mat(c, o, k):
    return np.array([[k, 0, o[0] - k * c[0]], [0, k, o[1] - k * c[1]]], np.float64)


def comp(A, B):
    return (np.vstack([A, [0, 0, 1]]) @ np.vstack([B, [0, 0, 1]]))[:2]


def warp(img, M, border=cv2.BORDER_REFLECT_101, val=0):
    k = abs(M[0, 0])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC if k > 1.05 and img.ndim == 3 else cv2.INTER_LINEAR, borderMode=border, borderValue=val)


def mix(a, c, m):
    """a·m + c·(1−m), m — float32 маска 0..1."""
    m = np.clip(m, 0, 1).astype(np.float32)
    return cv2.blendLinear(a, c, m, 1 - m)


# ---------- съёмки ----------
class Clip:
    def __init__(self, name):
        self.cap = cv2.VideoCapture(os.path.join(STOK, name + '.mp4'))
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.pos, self.last, self.keep = -1, None, {}

    def raw(self, i):
        i = int(max(0, min(self.n - 2, i)))
        if i in self.keep:
            return self.keep[i]
        if i <= self.pos or i > self.pos + 40:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            self.pos = i - 1
        while self.pos < i - 1:
            self.cap.grab()
            self.pos += 1
        ok, f = self.cap.read()
        self.pos = i
        if len(self.keep) > 2:
            self.keep.pop(min(self.keep))
        self.keep[i] = f
        return f

    def flow_at(self, x):
        """Промежуточный кадр по оптическому потоку (DIS, половинный размер)."""
        i = int(math.floor(x))
        u = x - i
        a = self.raw(i)
        if u < 0.02:
            return a
        c = self.raw(i + 1)
        if getattr(self, '_fi', None) != i:
            h, w = a.shape[:2]
            ga, gc = [cv2.cvtColor(cv2.resize(q, (w // 2, h // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for q in (a, c)]
            dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
            self._fw = cv2.resize(dis.calc(ga, gc, None), (w, h)) * 2
            self._bw = cv2.resize(dis.calc(gc, ga, None), (w, h)) * 2
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            self._g = np.dstack([xx, yy])
            self._fi = i
        A = cv2.remap(a, self._g - self._fw * u, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        C = cv2.remap(c, self._g - self._bw * (1 - u), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return cv2.addWeighted(A, 1 - u, C, u, 0)


# ---------- цвет: один тёплый тёмный вид ----------
def curve(gain, gamma, black=0.0, knee=0.86):
    x = np.arange(256) / 255.0
    y = np.clip(x * gain, 0, 4)
    y = np.where(y > knee, knee + (1 - knee) * (1 - np.exp(-(y - knee) / (1 - knee))), y)
    y = np.clip(y, 0, 1) ** gamma
    y = y + 0.09 * np.sin((y - 0.5) * 2 * math.pi) * -1 * -0.5 * 1.0
    return np.clip((y * (1 - black) + black) * 255, 0, 255).astype(np.uint8)


class Grade:
    """L — экспозиция, a/b — сдвиг к тёплому, cold — сколько оставить от холодных (синих, лиловых, зелёных) тонов, sat — насыщенность."""

    def __init__(self, gain=1.0, gamma=1.0, da=0.0, db=0.0, sat=1.0, cold=0.35, black=0.012, ab=0.0, mag=0.0):
        self.mag = mag                          # лиловое и розовое → нейтральное
        self.ab = np.float32([[1, 0, 0, 0], [0, 1, ab, -ab * (128 + db)], [0, 0, 1, 0]]) if ab else None
        x = np.arange(256).astype(np.float32) - 128
        A = np.where(x < 0, x * cold, x) * sat
        B = np.where(x < 0, x * cold, x) * sat
        self.lut = np.dstack([curve(gain, gamma, black), np.clip(A + da + 128, 0, 255), np.clip(B + db + 128, 0, 255)]).astype(np.uint8).reshape(1, 256, 3)

    def __call__(self, img):
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2Lab)
        if self.mag:
            l, a, bb = cv2.split(lab)
            neg = cv2.subtract(np.full_like(bb, 128), bb)
            lab = cv2.merge([l, cv2.addWeighted(a, 1.0, neg, -self.mag, 0), bb])
        lab = cv2.LUT(lab, self.lut)
        if self.ab is not None:                 # зелень пенки → карамель: чем желтее, тем краснее
            lab = cv2.transform(lab, self.ab)
        return cv2.cvtColor(lab, cv2.COLOR_Lab2BGR)


G = {
    'esp': Grade(gain=1.16, gamma=0.96, da=3, db=9, sat=1.12, cold=0.2),
    'bean': Grade(gain=1.16, gamma=0.92, da=2, db=5, sat=1.05, cold=0.3),
    'pit': Grade(gain=0.98, gamma=1.12, da=5, db=15, sat=1.0, cold=0.15),
    'uz': Grade(gain=1.42, gamma=1.02, da=1, db=5, sat=1.18, cold=0.3),
    'cro': Grade(gain=1.02, gamma=1.08, da=4, db=11, sat=1.12, cold=0.1),
    'pod': Grade(gain=1.02, gamma=1.0, da=0, db=5, sat=0.98, cold=0.05, mag=0.9),
    'win': Grade(gain=1.02, gamma=1.0, da=2, db=12, sat=1.2, cold=0.15, ab=0.45, mag=0.6),
}


# ---------- буквы ----------
def font(path, size, wght=None):
    ft = ImageFont.truetype(path, int(size))
    if wght:
        ft.set_variation_by_axes([wght])
    return ft


def word_masks(rows, path, width, sc, gap=0.07, track=0.02):
    """Слово строками на всю ширину: общая маска + маска каждой буквы (float32), масштаб sc."""
    def rw(ft, r):
        return sum(ft.getlength(c) for c in r) + track * ft.size * (len(r) - 1)
    fts = [font(path, 400 * width * sc / rw(font(path, 400), r)) for r in rows]
    bbs = [ft.getbbox(r) for ft, r in zip(fts, rows)]
    hs = [q[3] - q[1] for q in bbs]
    g, pad = int(gap * max(hs)), 40 * sc
    Wc, Hc = int(width * sc + 2 * pad), int(sum(hs) + g * (len(rows) - 1) + 2 * pad)
    letters, y = [], pad
    for ft, r, q, h in zip(fts, rows, bbs, hs):
        x = (Wc - rw(ft, r)) / 2
        for ch in r:
            im = Image.new('L', (Wc, Hc), 0)
            ImageDraw.Draw(im).text((x, y - q[1]), ch, font=ft, fill=255)
            letters.append(np.asarray(im, np.float32) / 255)
            x += ft.getlength(ch) + track * ft.size
        y += h + g
    return np.maximum.reduce(letters), letters


class Word:
    SC = 3

    def __init__(self):
        self.a, self.let = word_masks(['ԱՅՍ', 'ՕՐ'], BLACK, 690, self.SC)
        h, w = self.a.shape
        m = (self.a > 0.5).astype(np.uint8)
        n, lab, st, cen = cv2.connectedComponentsWithStats(1 - m)
        out = lab[2, 2]
        # дырка Օ — самая большая закрытая область внутри нижней строки
        ids = [i for i in range(1, n) if i != out and cen[i][1] > h * 0.5]
        io = max(ids, key=lambda i: st[i, cv2.CC_STAT_AREA])
        hole = (lab == io).astype(np.uint8)
        # чуть шире края буквы, чтобы между буквой и чашкой не было щели
        self.hole = cv2.GaussianBlur(cv2.dilate(hole, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 1.2)
        cO = np.array(cen[io])
        self.hw, self.hh = st[io, cv2.CC_STAT_WIDTH] / self.SC, st[io, cv2.CC_STAT_HEIGHT] / self.SC
        self.y0 = 955.0 - (cO[1] - h / 2) / self.SC            # центр Օ на y 955 — чашка закрывает весь кадр после пролёта
        self.M0 = np.array([[1 / self.SC, 0, 540 - w / 2 / self.SC], [0, 1 / self.SC, self.y0 - h / 2 / self.SC]])
        self.pO = cv2.transform(cO[None, None], self.M0)[0, 0]
        # самая толстая точка первой строки — из неё выходим после молока
        d = cv2.distanceTransform(m, cv2.DIST_L2, 5)
        y = int(cO[1])
        x = int(cO[0]) + int(np.argmax(d[y, int(cO[0]):int(cO[0] + 1.6 * self.hw * self.SC)]))
        self.pT = cv2.transform(np.array([[[x, y]]], float), self.M0)[0, 0]
        self.rT = d[y, x] / self.SC
        self.needT = 1.15 * max(math.hypot(self.pT[0] - cx, self.pT[1] - cy) for cx in (0, W) for cy in (0, H)) / self.rT
        # полуоси дырки: насколько увеличить, чтобы эллипс закрыл кадр
        self.needO = 1.10 * max(math.hypot((self.pO[0] - cx) / (self.hw / 2), (self.pO[1] - cy) / (self.hh / 2)) for cx in (0, W) for cy in (0, H))
        # тени внутри букв (буквы — вырез, в котором стоит молоко)
        s = self.SC
        inv = 1 - self.a
        off = np.float32([[1, 0, 5 * s], [0, 1, 9 * s]])
        sh = cv2.GaussianBlur(cv2.warpAffine(inv, off, (w, h), borderValue=1), (0, 0), 7 * s)
        self.inner = np.clip(sh * 1.15, 0, 1) * self.a
        hi = cv2.GaussianBlur(cv2.warpAffine(self.a, np.float32([[1, 0, 0], [0, 1, 2.0 * s]]), (w, h)), (0, 0), 1.0 * s) * inv
        self.rim = np.clip(hi, 0, 1)                             # тонкий свет по нижней кромке выреза
        self.bot = [np.where(l.max(1) > 0.5)[0].max() for l in self.let]
        self.top = [np.where(l.max(1) > 0.5)[0].min() for l in self.let]
        self.seed = max(range(5), key=lambda i: self.let[i][y, x])
        self.yy = np.arange(h, dtype=np.float32)[:, None]
        self.xx = np.arange(w, dtype=np.float32)[None, :]


# ======================= РОЛИК =======================
class Film:
    PM = np.array([590.0, 1560.0])             # середина молока в питчере (без носика пара)
    WA, WB = 0.17, 0.30                        # хлыст: разгон до стыка, торможение после

    def __init__(self):
        self.cl = {}
        self.w = Word()
        self.txt = None
        self._plate = None
        self.shift = {}
        self.lines()

    def clip(self, n):
        if n not in self.cl:
            self.cl[n] = Clip(n)
        return self.cl[n]

    # ---- планы: (кадр ролика) → готовый кадр 1080×1920 ----
    def i1(self, t):
        return 40 + F(t) + max(0, F(t) - F(C1 - 0.30)) * 2

    def i2(self, t):
        return int(11.2 * 23.976) + F(t) - F(C1) + max(0, F(t) - F(C2 - 0.25))

    def i3(self, t):
        return int(9.0 * 50) + F(t) - F(C2)

    def i4(self, t):
        f = F(t) - F(C4)
        return int(9.0 * 23.976) + (f if f < 0 else 2 * f + min(f, 45))

    def i5(self, t):
        f = F(t) - F(C5)
        return int(0.72 * 25) + f + 2 * min(max(f, 0), 11)

    def i6(self, t):
        f = F(t) - F(C6)
        return int(0.44 * 50) + f + min(max(f, 0), 18)

    def i7(self, t):
        return 60 + (t - C7) * 23.976 * 0.8

    def m1(self, t):
        return mat((548, 850), (480, 970), lg(1.155, 1.24, ss(t / C1)))

    def m2(self, t):
        return mat((1190, 1436), (540, 1920), lg(1.60, 1.70, ss((t - C1) / (C2 - C1))))

    def m5(self, t):
        k = 1.38 * lg(1.14, 1.0, eo((t - C5) / 0.28, 3)) * lg(1.0, 1.05, ss((t - C5) / (C6 - C5)))
        return mat((lerp(1300, 1330, ss((t - C5) / 1.0)), 706), (540, 960), k)

    def p1(self, t):
        i = self.i1(t)
        k = lg(1.155, 1.24, ss(t / C1))
        return G['esp'](self.clip('k14-17422066').raw(i)), mat((548, 850), (480, 970), k)

    def p2(self, t):
        i = self.i2(t)
        k = lg(1.60, 1.70, ss((t - C1) / (C2 - C1)))
        # низ съёмки — у низа экрана: весь запас по высоте сверху, оттуда и приезжаем
        return G['bean'](self.clip('k14-zerna-miska2').raw(i)), mat((1190, 1436), (540, 1920), k)

    def p3(self, t):
        return G['pit'](self.raw3(t)), mat(*self.cam3(t))

    def cam3(self, t):
        """Питчер: спокойный ход, затем нырок в молоко (к C3 молоко закрыло весь кадр)."""
        k0 = lg(1.06, 1.10, ss((t - C2) / (C3 - C2)))
        o0 = np.array([562.0, 1050.0])
        D = 0.34
        if t < C3 - D:
            return self.PM, o0, k0
        if t < C3:
            u = (t - (C3 - D)) / D
            k = lg(k0, 5.2, ei(u, 2.4))
            return self.PM, lerp(o0, np.array([540.0, 960.0]), ss(u)), k
        return self.PM, np.array([540.0, 960.0]), lg(5.2, 3.5, eo((t - C3) / 0.9, 2.2))

    def raw3(self, t):
        return self.clip('k14-pitcher').raw(self.i3(t))

    def cam4(self, t):
        """Узор: в дырке Օ едет вместе с буквой; когда дырка больше экрана — плавно приходит на место и чуть наезжает."""
        w = self.w
        need = w.hh * self.S(min(t, C4)) / 1440
        k = ((1.25 * need) ** -6 + 1.47 ** -6) ** (-1 / 6)
        v = ss((t - C4) / (C5 - C4))
        o = lerp(w.pO, np.array([540.0, 955.0]), ss((t - (C4 - 0.15)) / 0.55))
        return np.array([1290.0 + 70 * v, 716.0]), o, k * lg(1.0, 1.05, v)

    def raw4(self, t):
        return self.clip('k14-uzor').raw(self.i4(t))

    def S(self, t):
        """Масштаб слова: выход из штриха (C3) → стоит → полёт в Օ (C4)."""
        w = self.w
        D = 0.36
        if t < C3 + 0.42:
            return 1.0
        if t < C4 - D:
            return lg(1.0, 1.05, ss((t - C3 - 0.42) / (C4 - D - C3 - 0.42)))
        return lg(1.05, w.needO, ei((t - (C4 - D)) / D, 2.6))

    def Mword(self, t):
        w = self.w
        M = w.M0
        if t < C3 + 0.42:
            s = lg(w.needT, 1.0, eo((t - C3) / 0.42, 2.8))
            return comp(mat(w.pT, w.pT, s), M)
        return comp(mat(w.pO, w.pO, self.S(t)), M)

    def plate(self):
        """Стена за буквами — съёмка тёмных зёрен, не в фокусе."""
        if self._plate is None:
            im = self.clip('k14-zerna-steklo').raw(int(28 * 23.976))
            im = Grade(gain=1.16, gamma=0.92, da=3, db=8, sat=1.0, cold=0.1, mag=0.6)(warp(im, mat((1280, 720), (540, 960), 1.45)))
            im = cv2.convertScaleAbs(cv2.GaussianBlur(im, (0, 0), 4), alpha=1.9)
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            v = 0.80 - 0.42 * np.clip(np.hypot((xx - 540) / 900, (yy - 860) / 1250), 0, 1) ** 1.5
            self._plate = np.clip(im * v[..., None], 0, 255).astype(np.uint8)
        return self._plate

    def level(self, j, t):
        """Сколько молока в букве j (0..1): первая полна, остальные наливаются по очереди."""
        w = self.w
        if j == w.seed:
            return 1.05
        order = [i for i in [0, 1, 2, 4, 3] if i != w.seed]
        k = order.index(j)
        return 1.05 * ss((t - (C3 + 0.10 + 0.13 * k)) / 0.42)

    def word_frame(self, t, tc, milk, uz):
        """Кадр букв в момент t (подкадр), содержимое съёмок — из tc."""
        w = self.w
        Mw = self.Mword(t)
        s = Mw[0, 0] * w.SC
        bg = warp(self.plate(), mat((540, 960), (540, 960), min(1.6, 1.02 * s ** 0.22)))
        cw = cv2.convertScaleAbs(warp(milk, mat(*self.cam3(t))), alpha=1 + 0.17 * ss((t - C3) / 0.35))
        full = t > C3 + 1.3
        ins = warp(w.inner, Mw, cv2.BORDER_CONSTANT, 1.0 if False else 0)
        A = warp(w.a, Mw, cv2.BORDER_CONSTANT)
        rim = warp(w.rim, Mw, cv2.BORDER_CONSTANT)
        bg = np.clip(bg + rim[..., None] * np.array([26, 40, 58], np.float32), 0, 255).astype(np.uint8)
        # молоко в букве: свет сверху, мягкая тень от кромки
        lit = cv2.multiply(cw, cv2.merge([1 - 0.60 * ins, 1 - 0.52 * ins, 1 - 0.44 * ins]).astype(np.float32), dtype=cv2.CV_8U)
        if full:
            inside = lit
        else:
            lv = np.zeros_like(w.a)
            for j, l in enumerate(w.let):
                q = self.level(j, t)
                if q >= 1.05:
                    lv = np.maximum(lv, l)
                elif q > 0:
                    y = w.bot[j] + 6 - (w.bot[j] - w.top[j] + 12) * q
                    am = 9 * w.SC * math.sin(math.pi * cl(q / 1.05))
                    wave = y + am * np.sin(w.xx / (34 * w.SC) + t * 26 + j) * 0.6 + am * np.sin(w.xx / (19 * w.SC) - t * 19) * 0.4
                    lv = np.maximum(lv, l * np.clip((w.yy - wave) / (1.5 * w.SC) + 0.5, 0, 1))
            fill = warp(lv, Mw, cv2.BORDER_CONSTANT)
            fill = np.clip(fill / np.maximum(A, 1e-3), 0, 1)
            empty = cv2.multiply(bg, cv2.merge([0.42 - 0.24 * ins] * 3).astype(np.float32), dtype=cv2.CV_8U)
            inside = mix(lit, empty, fill)
        out = mix(inside, bg, A)
        hole = warp(w.hole, Mw, cv2.BORDER_CONSTANT)
        Mc = mat(*self.cam4(t))
        if t < C3 + 0.42:
            Mc = comp(mat(w.pT, w.pT, Mw[0, 0] / w.M0[0, 0]), Mc)
        cup = warp(uz, Mc, cv2.BORDER_REPLICATE)
        return mix(cup, out, hole)

    def p5(self, t):
        """Круассан: стык — на хрусте; короткая отдача камеры, дальше почти стоит."""
        i = self.i5(t)
        k = 1.38 * lg(1.14, 1.0, eo((t - C5) / 0.28, 3)) * lg(1.0, 1.05, ss((t - C5) / (C6 - C5)))
        c = (lerp(1300, 1330, ss((t - C5) / 1.0)), 706)
        return G['cro'](self.clip('k14-kruassan-a').raw(i)), mat(c, (540, 960), k)

    RIM = np.array([600.0, 1060.0])            # общая точка чашек планов 6 и 7

    def cam6(self, t):
        """Съёмка отражена: рука подаёт чашку слева направо. Ободок (544, 1000)."""
        k = lg(1.17, 1.20, ss((t - C6) / (C7 - C6 - 0.2)))
        D = 0.26
        u = ei((t - (C7 - D)) / D, 2.6)
        k = lg(k, 1.30, u) if t < C7 else 1.30 * lg(1.0, 1.03, (t - C7) / 0.15)
        o = np.array([lerp(544 * k, self.RIM[0], max(u, ss((t - C6 - 0.3) / 1.2) * 0.6)), lerp(985.0, self.RIM[1], u)])
        o[0] = min(o[0], 544 * k)
        return np.array([544.0, 1000.0]), o, k

    def p6(self, t):
        im = cv2.flip(self.clip('k14-podacha-b').raw(self.i6(t)), 1)
        im = G['pod'](im)
        return im, mat(*self.cam6(t))

    def cam7(self, t):
        u = eo((t - C7) / 0.75, 3)
        return np.array([720.0, 1560.0]), lerp(self.RIM, np.array([655.0, 1212.0]), ss((t - C7) / 1.25)), lg(0.912, 0.965, u)

    def raw7(self, t):
        return self.clip('k14-okno-latte').flow_at(self.i7(t))

    def steam(self, t):
        """Пар — из съёмки par-okno: кадр минус «тарелка» без пара."""
        p = os.path.join(WORK, 'steam-plate.npy')
        c = self.clip('par-okno')
        if not hasattr(self, '_sp'):
            if not os.path.exists(p):
                fr = np.stack([c.raw(int(c.n * (k + 0.5) / 40)) for k in range(40)])
                np.save(p, np.percentile(fr, 12, axis=0).astype(np.uint8))
            self._sp = np.load(p)
            yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32)
            # только столб над кружкой: сверху и по бокам сходит в ноль, ниже ободка нет
            self._sm = np.clip((1062 - yy) / 50, 0, 1) * np.clip((yy - 560) / 260, 0, 1) * np.clip((330 - np.abs(xx - 500)) / 130, 0, 1)
        d = cv2.subtract(c.flow_at(90 + (t - C7) * 30), self._sp)
        d = cv2.GaussianBlur(cv2.cvtColor(d, cv2.COLOR_BGR2GRAY), (0, 0), 2.2).astype(np.float32)
        return np.clip(d - 5, 0, 255) * self._sm

    # ---- стыки ----
    def whip(self, t, tc, pa, pb, axis, sign, sa, sb, feather=320):
        """Хлыст: два плана лежат на одной длинной ленте настоящими полями съёмок (без зеркал) и мягко переходят один в другой;
        камера проезжает ленту. sign +1 — камера вниз/вправо, −1 — вверх/влево. sa, sb — сколько настоящего поля за краем кадра."""
        L = H if axis == 0 else W
        D = L + sa + sb - feather
        da, db = self.WA, self.WB
        SA = D * da / (da + db)

        def pos(x):
            x -= tc
            return SA * ei((x + da) / da, 3) if x < 0 else SA + (D - SA) * eo(x / db, 3)
        p = pos(t)
        v = pos(t + 0.5 / FPS) - pos(t - 0.5 / FPS)
        ln = int(abs(v) * 0.85) | 1
        pad = ln // 2 + 2
        size = (W, H + 2 * pad) if axis == 0 else (W + 2 * pad, H)

        def lay(f, shift, tt):
            im, M = f(tt)
            M = M.copy()
            M[1 - axis, 2] += shift + pad
            return cv2.warpAffine(im, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # координата вдоль движения (0 — начало плана A) для каждой точки окна
        x = np.arange(L + 2 * pad, dtype=np.float32) - pad
        x = x + p if sign > 0 else (L - x) + p
        r = np.clip((x - (L + sa - feather)) / feather, 0, 1)
        r = r * r * (3 - 2 * r)
        if r.min() >= 1:
            out = lay(pb, sign * (D - p), t)
        elif r.max() <= 0:
            out = lay(pa, -sign * p, t)
        else:
            A, B = lay(pa, -sign * p, t), lay(pb, sign * (D - p), t)
            m = np.repeat(r[:, None], W, 1) if axis == 0 else np.repeat(r[None, :], H, 0)
            out = mix(B, A, m)
        off = lambda q: np.array([0.0, q + pad]) if axis == 0 else np.array([q + pad, 0.0])
        n = {C1: 1, C2: 2, C6: 5}[tc]
        self.shift = {n: off(-sign * p), n + 1: off(sign * (D - p))}
        out = self.draw(out, t, size)
        self.shift = {}
        if ln > 1:
            out = cv2.blur(out, (1, ln) if axis == 0 else (ln, 1), borderType=cv2.BORDER_REPLICATE)
        return np.ascontiguousarray(out[pad:pad + H] if axis == 0 else out[:, pad:pad + W])

    def sub(self, one, t, probe, shutter=0.5, step=5.0, nmax=20):
        """Смаз наезда: среднее подкадров; probe(t) — сдвиг угла кадра."""
        dt = shutter / FPS
        d = abs(probe(t + dt / 2) - probe(t - dt / 2))
        n = int(min(nmax, max(1, math.ceil(d / step))))
        if n == 1:
            return one(t)
        acc = np.zeros((H, W, 3), np.float32)
        for j in range(n):
            cv2.accumulate(one(t - dt / 2 + dt * (j + 0.5) / n), acc)
        return cv2.convertScaleAbs(acc, alpha=1 / n)

    def zoom(self, p, cam, t, lo, hi):
        """План с настоящим смазом наезда; линия рисуется в каждом подкадре."""
        im, _ = p(t)
        c = lambda x: cam(min(max(x, lo), hi - 1e-4))
        return self.sub(lambda x: self.draw(warp(im, mat(*c(x))), min(max(x, lo), hi - 1e-4)), t, lambda x: 1000 * math.log(c(x)[2]))

    def frame(self, t):
        if t < C1 - self.WA:
            im, M = self.p1(t)
            return self.draw(warp(im, M), t)
        if t < C1 + self.WB:
            return self.whip(t, C1, self.p1, self.p2, 0, 1, 330, 380)
        if t < C2 - self.WA:
            im, M = self.p2(t)
            return self.draw(warp(im, M), t)
        if t < C2 + self.WB:
            return self.whip(t, C2, self.p2, self.p3, 1, -1, 900, 380)
        if t < C3:
            return self.zoom(self.p3, self.cam3, t, C2, C3)
        if t < C4:
            milk, uz = G['pit'](self.raw3(t)), G['uz'](self.raw4(t))
            pr = lambda x: 1000 * math.log(self.Mword(max(x, C3))[0, 0])
            cx = lambda x: min(max(x, C3), C4 - 1e-4)
            return self.sub(lambda x: self.draw(self.word_frame(cx(x), t, milk, uz), cx(x)), t, pr, shutter=0.42)
        if t < C5:
            return self.zoom(lambda x: (G['uz'](self.raw4(x)), None), self.cam4, t, C4, C5)
        if t < C6 - self.WA:
            im, M = self.p5(t)
            return self.draw(warp(im, M), t)
        if t < C6 + self.WB:
            return self.whip(t, C6, self.p5, self.p6, 1, -1, 900, 175)
        w0, w1 = C7 - 8 / FPS, C7 + 10 / FPS
        if t < w0:
            return self.zoom(self.p6, self.cam6, t, C6, C7)
        win = self.window(t)
        if t >= w1:
            return self.draw(win, t)
        # полоса дневного света идёт вправо по совпавшим чашкам: до неё — стойка, за ней — стол у окна
        im, M = self.p6(t)
        bar = warp(im, M)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        x = xx + (yy - 1100) * 0.22                              # наклон, как у света из окна
        c = lerp(-620.0, 1700.0, ss((t - w0) / (w1 - w0)) * 0.55 + 0.45 * (t - w0) / (w1 - w0))
        m = np.clip((c - x) / 260 + 0.5, 0, 1)
        m = m * m * (3 - 2 * m)
        glow = np.exp(-((x - c) / 250) ** 2)[..., None] * 0.86 + np.exp(-((x - c) / 620) ** 2)[..., None] * 0.22
        f = self.draw(mix(win, bar, m), t).astype(np.float32)
        return np.clip(255 - (255 - f) * (1 - np.clip(glow, 0, 0.97) * np.array([0.80, 0.92, 1.0], np.float32)), 0, 255).astype(np.uint8)

    def window(self, t):
        im = G['win'](self.raw7(t))
        f = warp(im, mat(*self.cam7(t)))
        # пар над чашкой: ободок кружки-источника (493,1075) r318 → ободок нашей чашки
        c, o, k = self.cam7(t)
        st = warp(self.steam(t), mat((500, 1062), (o[0], o[1] - 20), 0.95))
        st = np.clip(st * 1.25 / 255, 0, 0.75)[..., None]
        return np.clip(f + (np.array([214, 232, 246], np.float32) - f) * st, 0, 255).astype(np.uint8)

    # ======================= ОДНА ЛИНИЯ =======================
    SHOT = {'s1': 1, 's2': 2, 's3': 3, 's5': 5, 's5L': 5, 's6': 6}

    def tracks(self):
        """Куда уехали предметы: чашка, питчер, узор, половина круассана, чашка на стойке, чашка у окна."""
        d = os.path.join(WORK, 'track')
        T_ = lambda n, *a, **k: LN.track(self.clip(n), *a, **k)
        self.tr = {
            's1': T_('k14-17422066', 112, 38, 245, (250, 570, 860, 1480), d + '/s1.npz'),
            's3': T_('k14-pitcher', 498, 446, 552, (100, 950, 1180, 2300), d + '/s3.npz', holes=[(180, 1290, 1180, 1850)]),
            's4': T_('k14-uzor', 422, 196, 460, (300, 60, 2300, 1400), d + '/s4.npz'),
            's5L': T_('k14-kruassan-a', 106, 17, 160, (880, 60, 1300, 540), d + '/s5L.npz'),
            's6': T_('k14-podacha-b', 100, 20, 142, (170, 900, 960, 1430), d + '/s6.npz', flip=True),
            's7': T_('k14-okno-latte', 110, 58, 148, (60, 1430, 1400, 2250), d + '/s7.npz'),
        }

    def obj(self, space, t):
        """Подобие «опорный кадр → сейчас» для предмета."""
        lo, M = self.tr[space]
        x = {'s1': self.i1, 's3': self.i3, 's4': self.i4, 's5L': self.i5, 's6': self.i6, 's7': self.i7}[space](t) - lo
        x = min(max(x, 0), len(M) - 1.001)
        i = int(x)
        return M[i] * (1 - (x - i)) + M[i + 1] * (x - i)

    def xf(self, space, P, t):
        """Точки линии → экран (вместе с предметом, камерой и лентой хлыста) и масштаб толщины."""
        k = 1.0
        if space in ('s2', 's5'):
            M = (self.m2 if space == 's2' else self.m5)(t)
        elif space == 'w':
            w = self.w
            s = self.Mword(t)[0, 0] / w.M0[0, 0]
            c = w.pT if t < C3 + 0.42 else w.pO
            M, k = mat(c, c, s), min(4.0, s ** 0.62)
        elif space == 's7':
            M = comp(mat(*self.cam7(t)), self.obj('s7', t))
        else:
            cam = {'s1': self.m1, 's3': lambda x: mat(*self.cam3(x)), 's4': lambda x: mat(*self.cam4(x)), 's5L': self.m5, 's6': lambda x: mat(*self.cam6(x))}[space]
            C = cam(t)
            M = comp(C, self.obj(space, t))
            if space == 's3':
                k = max(1.0, (C[0, 0] / 1.08) ** 0.75)
            elif space == 's4':
                k = min(1.0, (C[0, 0] / 1.45) ** 0.8)
        Q = cv2.transform(np.asarray(P, float)[None], M)[0]
        n = self.SHOT.get(space)
        if n in self.shift:
            Q = Q + self.shift[n]
        return Q, k

    def lines(self):
        """Весь путь линии: через восемь планов, не прерываясь. Точки — в координатах опорных кадров съёмок."""
        self.tracks()
        self.pen = LN.Pen('pero', W, H)
        f = os.path.dirname(SERIF)
        FT = (SERIF, f + '/NotoSerif-latin-var.woff2')         # армянские буквы и цифры — одна гарнитура
        sp, tx = LN.spline, lambda s, z, x, y, tr=0.02, **k: LN.text(s, FT, z, x, y, tr, **k)
        width = lambda s, z, tr=0.02: LN.text_width(s, FT, z, tr)
        L = self.path = LN.Path()

        def word(space, s, z, x, y, h, e, k=1.0, tone=0.0, **kw):
            P, V = tx(s, z, x, y, **kw)
            L.add(space, P, h, e, V=V, k=k, tone=tone)
        # 1 — струя эспрессо становится линией: по пенке, по ободку, «25 վայրկյան», вниз за чашку
        L.add('s1', sp([(496, 1026), (470, 1056), (400, 1064), (330, 1046), (308, 1020), (350, 994), (440, 978), (550, 976), (650, 992), (715, 988),
                        (762, 960), (818, 890), (846, 820), (833, 745), (793, 688), (732, 638), (655, 600), (560, 572), (508, 520), (512, 420), (566, 345)]), (0.06, 0.78), (1.40, 1.86), ease='io')
        word('s1', '25', 190, 580, 440, (0.78, 1.04), (1.88, 1.97), k=1.5)
        L.link((1.04, 1.12), (1.97, 2.00), k=0.0)
        word('s1', 'վայրկյան', 73, 556, 540, (1.12, 1.50), (2.00, 2.12), k=1.0)
        L.add('s1', sp([(900, 512), (928, 565), (940, 700), (905, 900), (862, 1100), (880, 1300), (905, 1480), (890, 1600)]), (1.52, 2.06), (2.12, 2.26), tone=0.0)
        L.link((2.06, 2.20), (2.26, 2.42))
        # 2 — между зёрнами, «18 գրամ», петлёй обратно влево
        L.add('s2', sp([(1290, 330), (1240, 420), (1130, 455), (1120, 540), (1240, 570), (1330, 640), (1270, 720), (1130, 690), (1010, 660), (940, 700), (915, 760), (930, 792)]), (2.20, 2.62), (2.95, 3.40), tone=0.0, ease='io')
        word('s2', '18', 172, 936, 890, (2.62, 2.84), (3.62, 3.70), k=1.45)
        L.link((2.84, 2.88), (3.70, 3.72), k=0.0)
        word('s2', 'գրամ', 82, 1136, 890, (2.88, 3.12), (3.72, 3.80), k=1.05)
        L.add('s2', sp([(1352, 900), (1372, 950), (1290, 985), (1130, 960), (980, 965), (860, 985), (740, 960), (640, 900)]), (3.14, 3.76), (3.80, 3.93), tone=0.0)
        L.link((3.76, 3.88), (3.93, 4.06))
        # 3 — ободок питчера, «65°», капля в молоко и узор-спираль, в которую ныряем
        L.add('s3', sp([(1210, 1212), (1085, 1147), (950, 1078), (820, 1013), (720, 978), (600, 963), (450, 990), (300, 1070), (195, 1180), (190, 1270), (270, 1290), (370, 1230), (440, 1150)]), (3.88, 4.30), (4.62, 5.02), ease='io')
        word('s3', '65°', 196, 408, 1283, (4.30, 4.60), (5.12, 5.26), k=1.45)
        a = np.linspace(-0.12 * math.pi, 4.65 * math.pi, 90)
        r = np.linspace(1, 0.03, 90)
        spir = np.stack([590 + 235 * r * np.cos(a), 1565 + 128 * r * np.sin(a)], 1)
        L.link((4.60, 4.64), (5.26, 5.27), k=0.0)
        spir = np.vstack([sp([(790, 1172), (832, 1230), (838, 1330), (800, 1410), spir[0]]), spir[1:]])
        L.add('s3', spir, (4.64, C3 - 0.02), (5.27, C3), ease='io', k=1.05)
        # 4 — та же линия обводит буквы изнутри; по ним наливается молоко
        w = self.w

        def inset(m, d, near, inner=False, rev=False):
            er = cv2.erode((m > 0.5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * d * w.SC + 1,) * 2))
            cs, hi = cv2.findContours(er, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
            sel = [c for c, q in zip(cs, hi[0]) if (q[3] >= 0) == inner]
            c = max(sel, key=len)[:, 0].astype(float)
            c = np.stack([LN.gaussian_filter1d(c[:, i], 9, mode='wrap') for i in (0, 1)], 1)
            c = cv2.transform(c[None], w.M0)[0]
            j = int(np.argmin(np.hypot(*(c - near).T)))
            c = np.vstack([c[j:], c[:j + 1]])
            return c[::-1] if rev else c
        t0, near = C3, w.pT
        for j, (h0, h1, e0, e1) in {3: (0.03, 0.34, 1.08, 1.14), 0: (0.38, 0.60, 1.15, 1.20), 1: (0.63, 0.82, 1.21, 1.25), 2: (0.85, 1.00, 1.26, 1.30), 4: (1.03, 1.17, 1.31, 1.36)}.items():
            c = inset(w.let[j], 15, near)
            if j != 3:
                L.link((t0 + h0 - 0.04, t0 + h0), (t0 + e0 - 0.01, t0 + e0), k=0.0)
            L.add('w', c, (t0 + h0, t0 + h1), (t0 + e0, t0 + e1), k=0.62, fine=True)
            near = c[-1]
        L.link((t0 + 1.17, t0 + 1.20), (t0 + 1.36, t0 + 1.37), k=0.0)
        L.add('w', inset(w.let[3], 13, near, inner=True), (t0 + 1.20, t0 + 1.34), (C4 - 0.06, C4), k=0.62, fine=True)
        # 5 — обводит сердце узора и уходит по его стеблю вниз; на хрусте стебель становится разломом
        L.add('s4', sp([(1452, 338), (1435, 262), (1385, 215), (1310, 198), (1210, 218), (1115, 285), (1066, 400), (1062, 530), (1110, 655), (1200, 755), (1285, 825), (1328, 900), (1345, 985)]),
              (C4 - 0.10, C4 + 0.52), (C5 - 0.34, C5 - 0.18), tone=1.0, ease='io', k=1.1)
        L.add('s4', sp([(1345, 985), (1395, 905), (1500, 835), (1630, 765), (1735, 650), (1785, 510), (1775, 390), (1705, 295), (1605, 246), (1520, 250), (1468, 295), (1452, 345)]),
              (C4 + 0.52, C4 + 1.02), (C5 - 0.18, C5 - 0.05), tone=1.0, ease='io', k=1.1)
        L.add('s4', sp([(1452, 345), (1436, 460), (1412, 600), (1392, 760), (1368, 900), (1346, 1050), (1332, 1190), (1322, 1290)]), (C4 + 1.06, C5 - 0.02), (C5 - 0.015, C5), tone=1.0, ease='in', k=1.25)
        # 6 — разлом круассана, как рисунок в меню; «խրթխրթան»; по корочке — влево
        L.add('s5L', sp([(1012, 12), (1075, 40), (1132, 58), (1188, 90), (1250, 114), (1306, 118), (1316, 178), (1350, 205), (1356, 240), (1294, 290), (1250, 352), (1185, 420), (1094, 485), (1032, 538), (950, 545), (895, 520)]),
              (C5 - 0.08, C5 + 0.60), (C5 + 1.02, C5 + 1.34), k=1.1, ease='in')
        L.add('s5', sp([(895, 548), (872, 620), (868, 710), (892, 800), (945, 842), (1000, 832)]), (C5 + 0.59, C5 + 0.68), (C5 + 1.33, C5 + 1.43), tone=0.0, k=0.9)
        word('s5', 'խրթխրթան', 66, 1018, 896, (C5 + 0.68, C5 + 1.04), (C6 - 0.13, C6 - 0.03), k=1.12, tone=0.0, tr=0.035)
        L.add('s5', sp([(1428, 902), (1444, 940), (1410, 1010), (1330, 1075), (1290, 1130), (1262, 1200), (1185, 1262), (1070, 1244), (960, 1168), (870, 1080), (770, 1010), (640, 960)]), (C5 + 1.06, C6 - 0.06), (C6 - 0.03, C6 + 0.06), ease='in', tone=0.0)
        L.link((C6 - 0.06, C6 + 0.10), (C6 + 0.06, C6 + 0.22))
        # 7 — блюдце, ручка, «քեզ համար» на чашке, ободок
        L.add('s6', sp([(962, 1262), (945, 1330), (860, 1390), (725, 1424), (560, 1434), (415, 1417), (295, 1380), (205, 1325), (160, 1262)]), (C6 + 0.10, C6 + 0.46), (C6 + 0.92, C6 + 1.18), ease='out')
        L.add('s6', sp([(160, 1262), (190, 1212), (255, 1180), (205, 1120), (167, 1060), (186, 1000), (240, 975), (292, 985), (330, 1060)]), (C6 + 0.46, C6 + 0.68), (C6 + 1.18, C6 + 1.32), tone=None)
        word('s6', 'քեզ համար', 76, 366, 1160, (C6 + 0.70, C6 + 1.10), (C7 - 0.12, C7 + 0.02), k=1.05, bend=(565, 230, 20))
        L.link((C6 + 1.10, C6 + 1.16), (C7 + 0.02, C7 + 0.04), k=0.0)
        L.add('s6', sp([(822, 1022), (806, 1020), (775, 1046), (670, 1074), (545, 1083), (420, 1070), (325, 1036), (282, 1000)]), (C6 + 1.16, C7 - 0.06), (C7 + 0.02, C7 + 0.16), tone=0.0)
        # 8 — ободок у окна, пар, название
        S7 = lambda x, y: ((x - 655) / 0.965 + 720, (y - 1212) / 0.965 + 1560)
        L.add('s7', sp([(334, 1610), (348, 1555), (420, 1505), (520, 1468), (630, 1446), (720, 1441)]), (C7 - 0.06, C7 + 0.22), (C7 + 1.10, C7 + 1.40), tone=0.0)
        st = sp([(720, 1441), (800, 1418), (842, 1350), (800, 1275), (700, 1235), (640, 1180), (668, 1110), (650, 1040), (540, 1000), (400, 985), (270, 975), (180, 930), (140, 860), (160, 800)])
        L.add('s7', st, (C7 + 0.22, C7 + 0.88), (C7 + 1.40, C7 + 2.15), soft=1.0, k=1.15)
        z = 604 / width('Ծիրանաբակ', 1)
        x, y = S7(126, 548)
        word('s7', 'Ծիրանաբակ', z / 0.965, x, y, (C7 + 0.88, C7 + 1.70), (T + 9, T + 10), k=1.25, tone=1.0)
        for s, z, y, h, k in [('ձեր հասցեն այստեղ', 54, 654, (1.80, 2.24), 0.62), ('մինչև 22:00', 54, 734, (2.30, 2.58), 0.62), ('օրինակ՝ հորինված սրճարան', 37, 808, (2.68, 3.10), 0.42)]:
            x, y = S7(428 - width(s, z, 0.03) / 2, y)
            word('s7', s, z / 0.965, x, y, (C7 + h[0], C7 + h[1]), (T + 9, T + 10), k=k, tone=1.0, tr=0.03)

    def draw(self, img, t, size=None):
        """Положить линию на кадр в момент t."""
        for (soft, tone, fine), it in sorted(self.path.items(t, self.xf, self.pen).items(), key=lambda q: -q[0][0]):
            if soft > 0:                                         # пар: над чашкой колышется и размыт, у названия снова чёткая линия
                sf = lambda y: np.clip((y - 640) / 170, 0, 1) * np.clip((1075 - y) / 110, 0, 1)
                it = [(Q + np.stack([np.sin(Q[:, 1] / 70 - t * 4.2) * 10 * sf(Q[:, 1]), np.zeros(len(Q))], 1), w_ * (1 + 1.5 * sf(Q[:, 1])), s) for Q, w_, s in it]
            m = self.pen.mask(it, F(t), size, boil=0.3 if tone is not None else 0.55)
            if soft > 0:
                u = np.repeat(sf(np.arange(H, dtype=np.float32))[:, None], W, 1).astype(np.float32)
                m2, m1 = cv2.GaussianBlur(m, (0, 0), 7.5), cv2.GaussianBlur(m, (0, 0), 3)
                v = u * 2
                m = m * np.clip(1 - v, 0, 1) + m1 * (1 - np.abs(v - 1)) + m2 * np.clip(v - 1, 0, 1)
                m = m * (1 - 0.12 * u)
            img = LN.ink(img, m, tone, shadow=0.0 if soft else 0.38, fine=fine)
        return img


GR = None


def finish(f, i):
    """Лёгкая плёнка: зерно и мягкое затемнение краёв — одно на весь ролик."""
    global GR
    if GR is None:
        rng = np.random.default_rng(7)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        v = 1 - 0.20 * np.clip(np.hypot((xx - 540) / 760, (yy - 940) / 1350) - 0.45, 0, 1) ** 1.4
        GR = ([cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.8) * 3.0 for _ in range(6)], cv2.merge([v] * 3))
    g = GR[0][i % 6]
    return cv2.add(cv2.multiply(f, GR[1], dtype=cv2.CV_32F), cv2.merge([g] * 3), dtype=cv2.CV_8U)


FILM = None


def render_part(a):
    i0, i1, path = a
    film = Film()
    p = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'medium', '-b:v', '20M', '-maxrate', '24M', '-bufsize', '24M', '-threads', '1',
                          '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', path], stdin=subprocess.PIPE)
    for i in range(i0, i1):
        p.stdin.write(cv2.cvtColor(finish(film.frame(i / FPS), i), cv2.COLOR_BGR2RGB).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit('ffmpeg: ошибка записи куска')
    return path


def stills(ts, name=None, cols=0, size=None):
    film = Film()
    os.makedirs(os.path.join(WORK, 'still'), exist_ok=True)
    out = []
    for t in ts:
        i = F(t)
        out.append(finish(film.frame(i / FPS), i))
        if not name:
            cv2.imwrite(os.path.join(WORK, 'still', f'{t:.3f}.jpg'), out[-1], [1, 92])
    if name:
        out = [cv2.resize(o, size, interpolation=cv2.INTER_AREA) for o in out]
        cv2.imwrite(name, np.vstack([np.hstack(out[r:r + cols]) for r in range(0, len(out), cols)]), [1, 90])


# ======================= звук =======================
SR = 48000


def load(path):
    r = subprocess.run([FF, '-v', 'error', '-i', os.path.join(ROOT, path), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def filt(x, lo=None, hi=None, order=2):
    from scipy.signal import butter, sosfilt
    if lo:
        x = sosfilt(butter(order, lo, 'hp', fs=SR, output='sos'), x, axis=0)
    if hi:
        x = sosfilt(butter(order, hi, 'lp', fs=SR, output='sos'), x, axis=0)
    return x


def env(pts, n):
    t = np.arange(n) / SR
    return 10 ** (np.interp(t, [q[0] for q in pts], [q[1] for q in pts]) / 20)[:, None]


def room(n=int(0.42 * SR)):
    """Небольшая комната: несколько ранних отражений и короткий тёмный хвост — одна на все звуки."""
    rng = np.random.default_rng(11)
    t = np.arange(n) / SR
    ir = rng.normal(0, 1, (n, 2)) * np.exp(-t / 0.075)[:, None] * 0.5
    for d, g in [(0.007, 0.9), (0.013, 0.7), (0.021, 0.55), (0.034, 0.4)]:
        ir[int(d * SR)] += [g * 6, g * 5.2]
    ir = filt(ir, 180, 3800)
    return ir / np.sqrt((ir ** 2).sum(0))


def kw(x):
    """Громкость «для уха» (упрощённая K-кривая): срез низа и подъём верха."""
    return filt(x, 100) + 0.6 * filt(x, 1500)


def rms(x):
    return 10 * math.log10(float((x ** 2).mean()) + 1e-12)


UNDER = -9.0                                        # каждый звук тише музыки на столько дБ


def audio(wav):
    from scipy.signal import fftconvolve
    N = int(T * SR)
    Z = 'work/kafe/zvuk/'
    # музыка: первый аккорд — первый кадр; доля 16 (вход баса и щёток) — хруст круассана
    m = load(Z + 'dreamy-jazz-mixkit-646.mp3')[int(2.195 * SR):][:N].copy()
    m *= env([(0, 0), (T - 1.5, 0), (T - 0.5, -11), (T - 0.03, -45)], N)
    m[:int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))[:, None]
    ir, fx, rows = room(), np.zeros((N + SR, 2)), []

    def put(name, src, t, dur, skip=0.0, fin=0.02, fout=0.25, lo=140, hi=6500, under=UNDER, wet=0.22):
        x = load(Z + src)[int(skip * SR):int((skip + dur) * SR)]
        x = filt(filt(x, lo, hi, 2), None, 7500, 4)
        a, c = int(fin * SR), int(fout * SR)
        x[:a] *= (np.sin(np.linspace(0, math.pi / 2, a)) ** 2)[:, None]
        x[-c:] *= (np.cos(np.linspace(0, math.pi / 2, c)) ** 2)[:, None]
        w = np.stack([fftconvolve(x[:, i], ir[:, i]) for i in (0, 1)], 1)
        y = np.zeros_like(w)
        y[:len(x)] = x
        y = y * (1 - wet) + w * wet * 0.9
        i = int(t * SR)
        y = y[:len(fx) - i]
        # уровень: громкая часть звука против музыки в том же окне (не короче 0,4 с)
        k = kw(y)
        h = int(0.05 * SR)
        e = np.array([(k[j:j + h] ** 2).mean() for j in range(0, max(h, len(k) - h), h)])
        act = np.sqrt(np.sort(e)[::-1][:max(1, int(len(e) * 0.4))].mean() + 1e-12)
        j0, j1 = max(0, i - int(0.1 * SR)), min(N, i + max(int(0.4 * SR), len(x)))
        mus = math.sqrt((kw(m[max(0, j0 - 4800):j1])[-(j1 - j0):] ** 2).mean() + 1e-12)
        g = mus / act * 10 ** (under / 20)
        fx[i:i + len(y)] += y * g
        rows.append({'звук': name, 'с': round(t, 2), 'длина': dur, 'музыка_дБ': round(20 * math.log10(mus), 1), 'звук_дБ': round(20 * math.log10(act * g), 1), 'разница_дБ': round(under, 1)})
    put('струя эспрессо в чашку', 'struya-mixkit-1310.wav', 0.0, 2.05, skip=0.75, fin=0.06, fout=0.35, hi=4200)
    put('зёрна о дерево', 'zerna-mixkit-1272.wav', C1 + 0.04, 1.62, skip=0.15, fin=0.08, fout=0.4, lo=220, hi=4200)
    put('пар питчера', 'par-mixkit-1817.wav', C2 + 0.05, 1.45, skip=5.0, fin=0.25, fout=0.5, lo=300, hi=3600, under=-12.0)
    put('молоко в чашку', 'struya-mixkit-1310.wav', C4 - 0.05, 1.50, skip=2.0, fin=0.2, fout=0.5, hi=3200, under=-12.0)
    put('корочка круассана', 'korochka-mixkit-2428.wav', C5 - 0.01, 0.50, fin=0.006, fout=0.12, lo=260, hi=6000, under=-8.0)
    put('корочка, второй надлом', 'korochka2-mixkit-2430.wav', C5 + 0.62, 0.38, fin=0.01, fout=0.1, lo=260, hi=5200, under=-11.0)
    put('блюдце на стойку', 'blyudce-mixkit-2933.wav', C6 + 0.49, 0.45, fin=0.004, fout=0.2, lo=120, hi=3800, under=-8.0)
    x = m + fx[:N]
    g = 0.0
    for _ in range(8):
        subprocess.run([FF, '-v', 'error', '-y', '-f', 'f64le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af',
                        f'volume={g}dB,aresample=192000,alimiter=limit=0.62:level=0:attack=8:release=120,aresample=48000', '-c:a', 'pcm_s24le', '-ar', str(SR), wav],
                       input=x.tobytes())
        I, pk = loud(wav)
        if abs(I + 16) < 0.08:
            break
        g += -16 - I
    json.dump(rows, open(os.path.join(WORK, 'zvuki.json'), 'w'), ensure_ascii=False, indent=1)
    for r in rows:
        print(r)
    return I, pk


def loud(p):
    e = subprocess.run([FF, '-hide_banner', '-nostats', '-i', p, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = e[e.rindex('Summary:'):]
    f = lambda k: float(tail.split(k)[1].split()[0])
    return f('I:'), f('Peak:')


# ======================= листы и замеры =======================
def sheets(mp4):
    cap = cv2.VideoCapture(mp4)
    fr = {}
    want = {min(NF - 1, F(0.5 * k + 0.25)) for k in range(35) if 0.5 * k + 0.25 < T}
    rows = []
    for name, c in CUTS:
        st = 2 if name[0] in '123467' else 1
        ids = [F(c) + st * (j - 4) for j in range(8)]
        rows.append((name, c, ids))
        want |= set(ids)
    small, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if i in want:
            fr[i] = f
        small.append(cv2.resize(f, (90, 160), interpolation=cv2.INTER_AREA).astype(np.int16))
        i += 1
    ks = [k for k in range(35) if 0.5 * k + 0.25 < T]
    t = [cv2.resize(fr[min(NF - 1, F(0.5 * k + 0.25))], (324, 576), interpolation=cv2.INTER_AREA) for k in ks]
    for k, q in zip(ks, t):
        cv2.putText(q, f'{0.5 * k + 0.25:.2f}', (8, 26), 0, 0.7, (0, 0, 0), 4)
        cv2.putText(q, f'{0.5 * k + 0.25:.2f}', (8, 26), 0, 0.7, (255, 255, 255), 2)
    t += [np.zeros_like(t[0])] * (-len(t) % 7)
    cv2.imwrite(os.path.join(OUT, 'kafe-15-sheet.jpg'), np.vstack([np.hstack(t[r:r + 7]) for r in range(0, len(t), 7)]), [1, 86])
    out = []
    for name, c, ids in rows:
        r = np.hstack([cv2.resize(fr[j], (360, 640), interpolation=cv2.INTER_AREA) for j in ids])
        bar = np.zeros((44, r.shape[1], 3), np.uint8)
        im = Image.fromarray(bar)
        try:
            ft = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 26)
        except OSError:
            ft = ImageFont.load_default()
        ImageDraw.Draw(im).text((12, 7), f'{name} · {c:.2f} с · кадры {ids[0]}–{ids[-1]}', font=ft, fill=(255, 255, 255))
        out += [np.asarray(im), r]
    cv2.imwrite(os.path.join(OUT, 'kafe-15-perehody.jpg'), np.vstack(out), [1, 86])
    small = np.stack(small)
    d = np.abs(np.diff(small, axis=0)).mean((1, 2, 3))
    return {'frames': len(small), 'repeat_frames': int((d < 0.05).sum()), 'max_step': [round(float(d.max()), 1), int(d.argmax()) + 1]}


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    if '--still' in sys.argv:
        stills([float(x) for x in sys.argv[sys.argv.index('--still') + 1].split(',')])
        return
    wav, mp4 = os.path.join(WORK, 'k15.wav'), os.path.join(OUT, 'kafe-15.mp4')
    silent = os.path.join(WORK, 'k15-video.mp4')
    if '--sheets' not in sys.argv:
        if '--audio' not in sys.argv:
            if shutil.disk_usage(ROOT).free < 3e9:
                raise SystemExit('мало места на диске (< 3 ГБ)')
            Film().steam(C7)                                    # тарелка пара и слежение — один раз, до процессов
            e = [0, 118, F(C1) + 60, F(C2) + 40, F(C3), F(C3) + 50, F(C4) + 30, F(C5), F(C6) + 20, F(C7) - 10, F(C7) + 90, NF]
            parts = [(e[i], e[i + 1], os.path.join(WORK, f'part-{i}.mp4')) for i in range(len(e) - 1)]
            with Pool(2) as pool:
                pool.map(render_part, parts, 1)
            lst = os.path.join(WORK, 'parts.txt')
            open(lst, 'w').write(''.join(f"file '{p[2]}'\n" for p in parts))
            subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', silent], check=True)
        print('звук', audio(wav))
        subprocess.run([FF, '-v', 'error', '-y', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k',
                        '-movflags', '+faststart', mp4], check=True)
    info = json.loads(subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,nb_frames:format=duration,size',
                                      '-of', 'json', mp4], capture_output=True, text=True).stdout)
    v, (I, pk) = info['streams'][0], loud(mp4)
    rep = {'out': 'content/out/kafe-15.mp4', 'size': [v['width'], v['height']], 'fps': v['r_frame_rate'], 'frames': int(v['nb_frames']),
           'dur': round(float(info['format']['duration']), 2), 'mb': round(int(info['format']['size']) / 1e6, 1), 'lufs': I, 'peak_dbtp': pk,
           'cuts': {n: round(c, 3) for n, c in CUTS}, **sheets(mp4)}
    bad = [k for k, ok in {'размер': rep['size'] == [W, H], 'к/с': rep['fps'] == '60/1', 'длина': rep['frames'] == NF, 'вес': rep['mb'] <= 48,
                           'громкость': abs(I + 16) <= 0.5, 'пик': pk <= -3, 'повторы кадров': rep['repeat_frames'] == 0}.items() if not ok]
    rep['bad'] = bad
    json.dump(rep, open(os.path.join(OUT, 'kafe-15-check.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False))
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
