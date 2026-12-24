#!/usr/bin/env python3
"""Кофейня: ролик-образец 14 секунд (24.12, ZADACHA-14).

    python3 content/clients/kafe/k14.py                 # полная сборка → content/out/kafe-14.mp4 + листы + check.json
    python3 content/clients/kafe/k14.py --still 1.6,4.4 # отдельные кадры → work/kafe/k14/still/
    python3 content/clients/kafe/k14.py --audio         # только звук; --sheets — только листы и замеры по готовому mp4

Картинка — живые съёмки Pexels (work/kafe/stok/k14-*). Кодом: движение камеры, маски букв, текст, цвет.
Съёмка идёт целым числом исходных кадров на кадр ролика (без смешанных «двойных» кадров); медленный план у окна — поток DIS.
Переходы: хлыст = одна длинная лента из двух планов, смаз — вдоль движения; нырок в молоко и полёт сквозь Օ — без склейки вообще
(маска закрывается/раскрывается внутри одной и той же съёмки). Стыки — на долях pogos-walk-110 (0,5456 с).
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
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
W, H, FPS, T = 1080, 1920, 60, 14.0
NF = int(T * FPS)
BEAT = 0.5456
STOK = os.path.join(ROOT, 'work/kafe/stok')
WORK = os.path.join(ROOT, 'work/kafe/k14')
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
C1, C2, C3, C4, C5, C6, C7, C8 = b(3), b(6), b(8), b(11), b(14), b(16), b(19), b(21)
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
        L = np.arange(256) / 255.0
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

    def clip(self, n):
        if n not in self.cl:
            self.cl[n] = Clip(n)
        return self.cl[n]

    # ---- планы: (кадр ролика) → готовый кадр 1080×1920 ----
    def p1(self, t):
        f = F(t)
        i = 40 + f + max(0, f - F(C1 - 0.30)) * 2
        k = lg(1.17, 1.27, ss(t / C1))
        return G['esp'](self.clip('k14-17422066').raw(i)), mat((548, 850), (540, 880), k)

    def p2(self, t):
        f = F(t) - F(C1)
        i = int(11.2 * 23.976) + f + max(0, F(t) - F(C2 - 0.25))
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
        return self.clip('k14-pitcher').raw(int(9.0 * 50) + F(t) - F(C2))

    def cam4(self, t):
        """Узор: в дырке Օ едет вместе с буквой; когда дырка больше экрана — плавно приходит на место и чуть наезжает."""
        w = self.w
        need = w.hh * self.S(min(t, C4)) / 1440
        k = ((1.25 * need) ** -6 + 1.47 ** -6) ** (-1 / 6)
        v = ss((t - C4) / (C5 - C4))
        o = lerp(w.pO, np.array([540.0, 955.0]), ss((t - (C4 - 0.15)) / 0.55))
        return np.array([1290.0 + 70 * v, 716.0]), o, k * lg(1.0, 1.05, v)

    def raw4(self, t):
        f = F(t) - F(C4)
        i = int(9.0 * 23.976) + (f if f < 0 else 2 * f + min(f, 45))
        return self.clip('k14-uzor').raw(i)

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
        f = F(t) - F(C5)
        i = int(0.72 * 25) + f + 2 * min(max(f, 0), 11) + max(0, F(t) - F(C6 - 0.2))   # рывок: разлом раскрывается за 11 кадров
        k = 1.38 * lg(1.14, 1.0, eo((t - C5) / 0.28, 3)) * lg(1.0, 1.05, ss((t - C5) / (C6 - C5)))
        c = (lerp(1300, 1330, ss((t - C5) / 1.0)), 706)
        return G['cro'](self.clip('k14-kruassan-a').raw(i)), mat(c, (540, 960), k)

    RIM = np.array([600.0, 1150.0])            # общая точка чашек планов 6 и 7

    def cam6(self, t):
        """Съёмка отражена: рука подаёт чашку слева направо. Ободок (544, 1000)."""
        k = lg(1.17, 1.20, ss((t - C6) / (C7 - C6 - 0.2)))
        D = 0.26
        u = ei((t - (C7 - D)) / D, 2.6)
        k = lg(k, 1.30, u) if t < C7 else 1.30 * lg(1.0, 1.03, (t - C7) / 0.15)
        o = np.array([lerp(544 * k, self.RIM[0], max(u, ss((t - C6 - 0.3) / 1.2) * 0.6)), lerp(1075.0, self.RIM[1], u)])
        o[0] = min(o[0], 544 * k)
        return np.array([544.0, 1000.0]), o, k

    def p6(self, t):
        f = F(t) - F(C6)
        im = cv2.flip(self.clip('k14-podacha-b').raw(int(0.44 * 50) + f + min(max(f, 0), 18)), 1)
        im = G['pod'](im)
        return im, mat(*self.cam6(t))

    def cam7(self, t):
        u = eo((t - C7) / 0.75, 3)
        return np.array([720.0, 1560.0]), lerp(self.RIM, np.array([655.0, 1212.0]), ss((t - C7) / 1.25)), lg(0.912, 0.965, u)

    def raw7(self, t):
        return self.clip('k14-okno-latte').flow_at(60 + (t - C7) * 23.976 * 0.8)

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
        """План с настоящим смазом наезда."""
        im, _ = p(t)
        c = lambda x: cam(min(max(x, lo), hi))
        return self.sub(lambda x: warp(im, mat(*c(x))), t, lambda x: 1000 * math.log(c(x)[2]))

    def frame(self, t):
        if t < C1 - self.WA:
            im, M = self.p1(t)
            return warp(im, M)
        if t < C1 + self.WB:
            return self.whip(t, C1, self.p1, self.p2, 0, 1, 330, 380)
        if t < C2 - self.WA:
            im, M = self.p2(t)
            return warp(im, M)
        if t < C2 + self.WB:
            return self.whip(t, C2, self.p2, self.p3, 1, -1, 900, 380)
        if t < C3:
            return self.zoom(self.p3, self.cam3, t, C2, C3)
        if t < C4:
            milk, uz = G['pit'](self.raw3(t)), G['uz'](self.raw4(t))
            pr = lambda x: 1000 * math.log(self.Mword(max(x, C3))[0, 0])
            return self.sub(lambda x: self.word_frame(min(max(x, C3), C4), t, milk, uz), t, pr, shutter=0.42)
        if t < C5:
            return self.zoom(lambda x: (G['uz'](self.raw4(x)), None), self.cam4, t, C4, C5)
        if t < C6 - self.WA:
            im, M = self.p5(t)
            return warp(im, M)
        if t < C6 + self.WB:
            return self.whip(t, C6, self.p5, self.p6, 1, -1, 900, 175)
        w0, w1 = C7 - 8 / FPS, C7 + 10 / FPS
        if t < w0:
            return self.zoom(self.p6, self.cam6, t, C6, C7)
        win = self.window(t)
        if t >= w1:
            return self.titles(win, t)
        # полоса дневного света идёт вправо по совпавшим чашкам: до неё — стойка, за ней — стол у окна
        im, M = self.p6(t)
        bar = warp(im, M)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        x = xx + (yy - 1100) * 0.22                              # наклон, как у света из окна
        c = lerp(-620.0, 1700.0, ss((t - w0) / (w1 - w0)) * 0.55 + 0.45 * (t - w0) / (w1 - w0))
        m = np.clip((c - x) / 260 + 0.5, 0, 1)
        m = m * m * (3 - 2 * m)
        glow = np.exp(-((x - c) / 250) ** 2)[..., None] * 0.86 + np.exp(-((x - c) / 620) ** 2)[..., None] * 0.22
        f = mix(win, bar, m).astype(np.float32)
        return np.clip(255 - (255 - f) * (1 - np.clip(glow, 0, 0.97) * np.array([0.80, 0.92, 1.0], np.float32)), 0, 255).astype(np.uint8)

    def window(self, t):
        im = G['win'](self.raw7(t))
        f = warp(im, mat(*self.cam7(t)))
        # пар над чашкой: ободок кружки-источника (493,1075) r318 → ободок нашей чашки
        c, o, k = self.cam7(t)
        st = warp(self.steam(t), mat((500, 1062), (o[0], o[1] - 20), 0.95))
        st = np.clip(st * 1.25 / 255, 0, 0.75)[..., None]
        return np.clip(f + (np.array([214, 232, 246], np.float32) - f) * st, 0, 255).astype(np.uint8)

    # ---- финальный текст ----
    def lines(self):
        lat = next((p for p in ['/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
                                '/System/Library/Fonts/Supplemental/Georgia Bold.ttf'] if os.path.exists(p)), None)
        L = [('ԱՅՍՕՐ', 44, 700, 0.30, 402, C8 - 0.14, 0.02), ('Ծիրանաբակ', 92, 800, 0.0, 502, C8, 0.028),
             ('ձեր հասցեն այստեղ', 50, 600, 0.0, 640, b(21.75), 0.0), ('մինչև 22:00', 50, 600, 0.0, 716, b(22), 0.0)]
        out = []
        for s, z, wg, tr, y, t0, stg in L:
            fa, fl = font(SERIF, z, wg), font(lat, z * 0.97)
            cmap = lambda ch: fl if ch in '0123456789:' else fa
            ws = [cmap(ch).getlength(ch) + tr * z for ch in s]
            x = 430 - (sum(ws) - tr * z) / 2
            gl = []
            for j, ch in enumerate(s):
                if ch != ' ':
                    im = Image.new('L', (int(ws[j] + z), int(z * 2)), 0)
                    ImageDraw.Draw(im).text((z * 0.4, z * 1.45), ch, font=cmap(ch), fill=255, anchor='ls')
                    gl.append((np.asarray(im, np.float32) / 255, x - z * 0.4, t0 + stg * j))
                x += ws[j]
            out.append((gl, y, z))
        self.txt = out

    def titles(self, f, t):
        if t < C8 - 0.2:
            return f
        if self.txt is None:
            self.lines()
        A = np.zeros((H, W), np.float32)
        for gl, y, z in self.txt:
            clip = int(y + z * 0.40)                                 # невидимая полка: буквы поднимаются из-за неё
            for m, x, t0 in gl:
                u = (t - t0) / 0.38
                if u <= 0:
                    continue
                dy = (1 - eo(u, 4)) * z * 1.35
                M = np.float32([[1, 0, x - int(x)], [0, 1, dy - math.floor(dy)]])
                g = cv2.warpAffine(m, M, (m.shape[1], m.shape[0]))
                yy, xx = int(y - z * 1.45 + math.floor(dy)), int(x)
                h = min(g.shape[0], clip - yy)
                if h > 0:
                    A[yy:yy + h, xx:xx + g.shape[1]] = np.maximum(A[yy:yy + h, xx:xx + g.shape[1]], g[:h])
        ink = np.full_like(f, 0)
        ink[:] = (20, 30, 52)
        out = mix(ink, f, A * 0.97)
        # честная пометка: образец, кофейня выдумана — стоит с начала текста, без выезда
        if not hasattr(self, '_note'):
            im = Image.new('L', (W, H), 0)
            ImageDraw.Draw(im).text((430, 800), 'օրինակ՝ հորինված սրճարան', font=font(SERIF, 36, 650), fill=255, anchor='ms')
            self._note = np.asarray(im, np.float32) / 255
        return mix(ink, out, self._note * 0.92 * ss((t - b(22.4)) / 0.3))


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
                          '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-threads', '1',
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


def grains(rng, times, amps, f0, f1, d0, d1, pan):
    """Дробь: короткие сухие щелчки (зёрна о дерево, крошка корочки). Каждый — затухающий шум с одной-двумя нотами дерева."""
    n = int(SR * (max(times) + 0.2))
    out = np.zeros((n, 2))
    for t, a in zip(times, amps):
        d = rng.uniform(d0, d1)
        m = int(SR * d * 6)
        x = np.arange(m) / SR
        f = math.exp(rng.uniform(math.log(f0), math.log(f1)))
        g = (0.7 * np.sin(2 * math.pi * f * x + rng.uniform(0, 6)) + 0.4 * np.sin(2 * math.pi * f * 1.73 * x) + 0.55 * rng.normal(0, 1, m)) * np.exp(-x / d)
        g[:24] *= np.linspace(0, 1, 24)
        p = rng.uniform(-pan, pan)
        i = int(t * SR)
        out[i:i + m, 0] += g * a * (1 - p)
        out[i:i + m, 1] += g * a * (1 + p)
    return out


def audio(wav):
    N = int(T * SR)
    mixb = np.zeros((N + SR * 3, 2))
    S = lambda n: load(f'content/sfx/{n}.mp3')

    def put(x, t, db, dur=None, fin=0.004, fout=0.06, lo=None, hi=None, pan=None, skip=0.0):
        x = x[int(skip * SR):]
        if dur:
            x = x[:int(dur * SR)]
        x = filt(x, lo, hi) if (lo or hi) else x.copy()
        a, c = int(fin * SR), min(len(x), int(fout * SR))
        x[:a] *= np.linspace(0, 1, a)[:, None]
        x[len(x) - c:] *= np.linspace(1, 0, c)[:, None]
        if pan:                                     # проезд слева направо
            q = np.linspace(pan[0], pan[1], len(x))
            x *= np.stack([np.cos((q + 1) * math.pi / 4), np.sin((q + 1) * math.pi / 4)], 1) * 1.3
        i = int(t * SR)
        if i < 0:
            x, i = x[-i:], 0
        mixb[i:i + len(x)] += x * 10 ** (db / 20)
    # музыка: доля 17 трека = начало ролика, удары фразы приходятся на доли 6, 14, 22
    m = load('content/music/pogos-walk-110.mp3')[int(9.815 * SR):][:N]
    low = filt(m, hi=420)
    e = env([(0, -7), (C3 - 0.30, -7), (C3 + 0.10, -17), (C4 - 0.40, -19), (C4 - 0.02, -38), (C5 - 0.03, -38), (C5, -5.5), (13.0, -6.5), (13.95, -40)], N)
    wet = np.interp(np.arange(N) / SR, [0, C3 - 0.3, C3 + 0.1, C5 - 0.03, C5], [0, 0, 1, 1, 0])[:, None]
    mixb[:N] += (m * (1 - wet) + low * wet * 1.3) * e
    room = load('content/sfx/cafe_room-1.mp3')
    room = np.vstack([room, room])[:N]
    mixb[:N] += room * env([(0, -20), (C3, -20), (C3 + 0.3, -36), (C5 - 0.05, -40), (C5 + 0.1, -20), (13, -20), (13.95, -50)], N)
    pour, wh, thin, imp = S('cafe_pour-1'), S('whoosh_simple'), S('whoosh_thin'), S('impact_soft-1')
    # 1 эспрессо: струя с первого кадра
    put(pour, 0.0, -7, 1.0, fin=0.02, fout=0.3, skip=0.10)
    put(pour, 0.62, -7, 0.95, fin=0.3, fout=0.2, skip=0.12)
    put(wh, C1 - 0.53, -13, lo=120)
    put(imp, C1 + 0.02, -8)
    # 2 зёрна о дерево
    rng = np.random.default_rng(5)
    tt = np.sort(np.concatenate([rng.uniform(0.02, 1.45, 95), rng.uniform(0.55, 1.4, 50)]))
    put(grains(rng, tt, rng.uniform(0.15, 1.0, len(tt)) ** 1.6, 700, 3400, 0.0022, 0.0065, 0.55), C1 + 0.08, -12, 1.5, fout=0.12, hi=8500)
    put(wh, C2 - 0.53, -12, pan=(-0.7, 0.8), lo=140)
    put(imp, C2 + 0.02, -10)
    # 3 питчер: пар взбивает молоко
    put(S('cafe_steam-1'), C2 + 0.02, -15, 0.95, fin=0.06, fout=0.25, hi=7000)
    put(thin, C3 - 0.60, -14, 1.2, hi=1600)                 # нырок
    put(S('soft_bloom-1'), C3, -13, 1.2, fout=0.5)
    # 4 буквы наливаются: струйка и по капле на букву
    for k in range(4):
        put(S('soft_drop-1'), C3 + 0.10 + 0.13 * k + 0.12, -17 + k, 0.3)
    put(pour, C3 + 0.10, -15, 1.2, fin=0.15, fout=0.3, hi=5000)
    put(thin, C4 - 0.60, -11, 1.1, hi=1400)                 # полёт
    # тишина: только струйка
    put(pour, C4 - 0.12, -11, 0.95, fin=0.12, fout=0.3, skip=0.08, lo=250)
    put(pour, C4 + 0.62, -14, 0.75, fin=0.25, fout=0.45, skip=0.15, lo=350)
    # 5 хруст: разрыв + корочка + крошка
    put(S('snow_steps-1'), C5 - 0.02, -1, 0.34, skip=0.17, fin=0.002, fout=0.12, lo=350)
    put(S('paper_tear-1'), C5 - 0.02, -1, 0.42, skip=0.56, fin=0.002, fout=0.15, hi=9000)
    tt = np.concatenate([rng.uniform(0, 0.07, 34), 0.05 + rng.exponential(0.12, 46)])
    put(grains(rng, tt, rng.uniform(0.2, 1, len(tt)) ** 1.4, 1500, 6500, 0.0008, 0.0030, 0.35), C5 - 0.005, -3, 0.75, fin=0.001, fout=0.2)
    put(imp, C5, -4)
    # 6 подача: проезд, чашка встала
    put(wh, C6 - 0.53, -12, pan=(-0.7, 0.8), lo=140)
    put(S('soft_plate-1'), C6 + 0.30, -13, 0.4)
    put(S('cafe_cup-1'), C6 + 0.42, -7, 0.3)
    # 7 окно
    put(thin, C7 - 0.60, -15, 1.1, hi=1800)
    put(S('soft_bloom-1'), C7 - 0.08, -12, 1.2, fin=0.08, fout=0.6)
    put(S('cafe_steam-1'), C7 + 0.15, -22, 1.4, fin=0.3, fout=0.6, hi=5000)
    # 8 текст
    put(S('soft_settle-1'), C8 + 0.10, -13)
    put(S('soft_tap-1') if os.path.exists(os.path.join(ROOT, 'content/sfx/soft_tap-1.mp3')) else S('soft_drop-1'), b(21.75) + 0.12, -16, 0.4)
    put(S('soft_drop-1'), b(22) + 0.10, -14, 0.4)
    x = filt(mixb[:N], hi=16000)
    x[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))[:, None]
    # громкость −14 LUFS, пик ≤ −1 dBTP: усиление + лимитер, подгонка в три захода
    g = 0.0
    for _ in range(5):
        p = subprocess.run([FF, '-v', 'error', '-y', '-f', 'f64le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af',
                            f'volume={g}dB,aresample=192000,alimiter=limit=0.70:level=0:attack=2:release=60,aresample=48000', '-c:a', 'pcm_s24le', '-ar', str(SR), wav], input=x.tobytes())
        I, pk = loud(wav)
        if abs(I + 14) < 0.1:
            break
        g += -14 - I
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
    want = {F(0.5 * k) for k in range(28)}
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
    t = [cv2.resize(fr[F(0.5 * k)], (270, 480), interpolation=cv2.INTER_AREA) for k in range(28)]
    for k, q in enumerate(t):
        cv2.putText(q, f'{0.5 * k:.1f}', (8, 26), 0, 0.7, (0, 0, 0), 4)
        cv2.putText(q, f'{0.5 * k:.1f}', (8, 26), 0, 0.7, (255, 255, 255), 2)
    cv2.imwrite(os.path.join(OUT, 'kafe-14-sheet.jpg'), np.vstack([np.hstack(t[r:r + 7]) for r in range(0, 28, 7)]), [1, 88])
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
    cv2.imwrite(os.path.join(OUT, 'kafe-14-perehody.jpg'), np.vstack(out), [1, 86])
    small = np.stack(small)
    d = np.abs(np.diff(small, axis=0)).mean((1, 2, 3))
    return {'frames': len(small), 'repeat_frames': int((d < 0.05).sum()), 'max_step': [round(float(d.max()), 1), int(d.argmax()) + 1]}


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    if '--still' in sys.argv:
        stills([float(x) for x in sys.argv[sys.argv.index('--still') + 1].split(',')])
        return
    wav, mp4 = os.path.join(WORK, 'k14.wav'), os.path.join(OUT, 'kafe-14.mp4')
    silent = os.path.join(WORK, 'k14-video.mp4')
    if '--sheets' not in sys.argv:
        if '--audio' not in sys.argv:
            if shutil.disk_usage(ROOT).free < 3e9:
                raise SystemExit('мало места на диске (< 3 ГБ)')
            Film().steam(C7)                                    # тарелка пара — один раз, до процессов
            e = [0, 150, 262, 330, 400, 458, 560, 622, 720, NF]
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
    rep = {'out': 'content/out/kafe-14.mp4', 'size': [v['width'], v['height']], 'fps': v['r_frame_rate'], 'frames': int(v['nb_frames']),
           'dur': round(float(info['format']['duration']), 2), 'mb': round(int(info['format']['size']) / 1e6, 1), 'lufs': I, 'peak_dbtp': pk,
           'cuts': {n: round(c, 3) for n, c in CUTS}, **sheets(mp4)}
    bad = [k for k, ok in {'размер': rep['size'] == [W, H], 'к/с': rep['fps'] == '60/1', 'длина': rep['frames'] == NF, 'вес': rep['mb'] <= 48,
                           'громкость': abs(I + 14) <= 0.5, 'пик': pk <= -1, 'повторы кадров': rep['repeat_frames'] == 0}.items() if not ok]
    rep['bad'] = bad
    json.dump(rep, open(os.path.join(OUT, 'kafe-14-check.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False))
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
