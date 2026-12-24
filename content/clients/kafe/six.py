#!/usr/bin/env python3
"""Кофейня: первые 6 секунд, два варианта (без склеек и растворений).

    python3 content/clients/kafe/six.py A            # «всё через круг» → content/out/kafe-A-6s.mp4
    python3 content/clients/kafe/six.py B            # «слово из кофе»  → content/out/kafe-B-6s.mp4
    python3 content/clients/kafe/six.py A --still 1.6,2.7   # отдельные кадры в work/kafe/six/still/

Картинка — только съёмки work/kafe/stok/ (Pexels). Кодом — движение камеры, маски, буквы-текст.
Смазанность — настоящая: кадр = среднее подкадров движения камеры (затвор 0,75 кадра), шов плана —
внутри экспозиции самого быстрого кадра. Каждый стык — на долю музыки (pogos-walk-110, доля 0,5456 с).
Рендер: 2 процесса Python + 2 ffmpeg (≤ 4).
"""
import json, math, os, subprocess, sys
from multiprocessing import Pool

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.dirname(__file__))
FF = os.path.join(ROOT, '_bin', 'ffmpeg')
FP = os.path.join(ROOT, '_bin', 'ffprobe')
W, H, FPS, T = 1080, 1920, 60, 6.0
NF = int(T * FPS)
BEAT = 0.5456
SAFE = (120, 300, 880, 1240)
STOK = os.path.join(ROOT, 'work', 'kafe', 'stok')
WORK = os.path.join(ROOT, 'work', 'kafe', 'six')
OUT = os.path.join(ROOT, 'content', 'out')
O = np.array([540.0, 1000.0])          # общая точка круга на экране (вариант A)
SERIF = os.path.join(ROOT, 'content/remotion/fonts/NotoSerifArmenian-var.woff2')
BLACK = os.path.join(ROOT, 'content/remotion/fonts/NotoSansArmenian-Black.woff2')
WORD = 'ԱՅՍՕՐ'


def b(k):
    return k * BEAT


# ---------- кривые ----------
def cl(x):
    return min(1.0, max(0.0, x))


def eo(x, p=3.0):
    x = cl(x)
    return 1 - (1 - x) ** p


def ei(x, p=3.0):
    return cl(x) ** p


def ss(x):
    x = cl(x)
    return x * x * (3 - 2 * x)


def lerp(a, b_, u):
    return a + (b_ - a) * u


def lg(a, b_, u):      # масштаб — в логарифме
    return math.exp(lerp(math.log(a), math.log(b_), u))


def track3(t, t_in, t_out, cut_in, settle, hold, cut_out, de=0.22, dx=0.13, log=False, p_in=3.0, p_out=3.0):
    """Параметр плана: вход из шва (быстро → тормоз), медленный ход, замедление до нуля перед долей, рывок в шов."""
    f = lg if log else lerp
    if t < t_in + de:
        return f(cut_in, settle, eo((t - t_in) / de, p_in))
    if t > t_out - dx:
        return f(hold, cut_out, ei((t - (t_out - dx)) / dx, p_out))
    return f(settle, hold, ss((t - t_in - de) / max(1e-6, (t_out - dx - 0.05) - (t_in + de))))


def speed_map(t_in, t_out, s0, base, de=0.22, dx=0.13, slow=0.4, fast=2.2):
    """Время съёмки: на рывках быстрее, перед долей — замедление."""
    ts = np.linspace(t_in, t_out, 600)
    v = np.full_like(ts, base)
    v[ts < t_in + de * 0.6] = base * fast
    v[(ts > t_out - dx - 0.30) & (ts <= t_out - dx)] = base * slow
    v[ts > t_out - dx] = base * fast
    k = np.exp(-np.linspace(-2, 2, 41) ** 2)
    k /= k.sum()
    v = np.convolve(np.pad(v, 20, mode='edge'), k, mode='valid')
    s = s0 + np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(ts))])
    return lambda t: float(np.interp(t, ts, s))


def mat(c, o, k, sy=1.0, th=0.0):
    """Точка съёмки c → точка экрана o; масштаб k, вертикальное растяжение sy, поворот th (градусы)."""
    a = math.radians(th)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    A = R @ np.diag([k, k * sy])
    tv = np.asarray(o, float) - A @ np.asarray(c, float)
    return np.hstack([A, tv[:, None]])


def warp(img, M, border=cv2.BORDER_REFLECT_101):
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=border)


# ---------- съёмки ----------
class Clip:
    def __init__(self, name):
        self.path = os.path.join(STOK, name + '.mp4')
        self.cap = cv2.VideoCapture(self.path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.pos = -1
        self.cache = {}
        self.name = name

    def raw(self, i):
        i = max(0, min(self.n - 1, i))
        if i in self.cache:
            return self.cache[i]
        if i != self.pos + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = self.cap.read()
        self.pos = i
        if len(self.cache) > 6:
            self.cache.pop(min(self.cache))
        self.cache[i] = f
        return f

    def at(self, s):
        """Кадр съёмки в момент s (с): смешение двух соседних кадров по доле."""
        x = s * self.fps
        i = int(math.floor(x))
        u = x - i
        a = self.raw(i).astype(np.float32)
        if u < 0.02:
            return a
        return a * (1 - u) + self.raw(i + 1).astype(np.float32) * u


# цвет: все съёмки к одному тёплому виду (среднее Lab к цели + общая кривая)
GRADE_T = (52.0, 7.0, 19.0)


def clip_stats(name):
    p = os.path.join(WORK, 'cache', f'stats-{name}.json')
    if os.path.exists(p):
        return json.load(open(p))
    c = Clip(name)
    acc = []
    for k in range(6):
        f = c.raw(int(c.n * (k + 0.5) / 6)).astype(np.float32) / 255
        lab = cv2.cvtColor(cv2.resize(f, (480, 480)), cv2.COLOR_BGR2Lab)
        acc.append(lab.reshape(-1, 3).mean(0))
    m = np.mean(acc, 0).tolist()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(m, open(p, 'w'))
    return m


def grade(img, st, keepL=False):
    """img float32 BGR 0..255 → тёплый общий вид."""
    f = img / 255.0
    lab = cv2.cvtColor(f, cv2.COLOR_BGR2Lab)
    L, A, B = cv2.split(lab)
    if not keepL:
        L = L + (GRADE_T[0] - st[0]) * 0.45
    A = A + (GRADE_T[1] - st[1]) * 0.7
    B = B + (GRADE_T[2] - st[2]) * 0.7
    lab = cv2.merge([np.clip(L, 0, 100), A * 1.05, B * 1.05])
    f = cv2.cvtColor(lab, cv2.COLOR_Lab2BGR)
    # мягкая S-кривая, тёплые тени
    f = np.clip(f, 0, 1)
    f = f + 0.10 * (f - 0.5) * (1 - np.abs(2 * f - 1))
    f[..., 2] += 0.012 * (1 - f[..., 2])
    f[..., 0] -= 0.010 * (1 - f[..., 0])
    return np.clip(f, 0, 1) * 255


# ---------- трекинг круга ----------
def track_ruki():
    p = os.path.join(WORK, 'cache', 'track-ruki.json')
    if os.path.exists(p):
        return json.load(open(p))
    c = Clip('ruki')
    cx, cy, r = 686.0, 1118.0, 249.0
    out = {}
    for i in range(int(2.0 * c.fps), int(5.5 * c.fps)):
        g = cv2.cvtColor(c.raw(i), cv2.COLOR_BGR2GRAY)
        x0, y0 = int(cx - 400), int(cy - 400)
        roi = cv2.medianBlur(g[y0:y0 + 800, x0:x0 + 800], 7)
        ci = cv2.HoughCircles(roi, cv2.HOUGH_GRADIENT, 1.5, 300, param1=80, param2=50, minRadius=int(r * 0.85), maxRadius=int(r * 1.15))
        if ci is not None:
            best = min(ci[0], key=lambda q: (q[0] + x0 - cx) ** 2 + (q[1] + y0 - cy) ** 2)
            if (best[0] + x0 - cx) ** 2 + (best[1] + y0 - cy) ** 2 < 60 ** 2:
                cx, cy, r = best[0] + x0, best[1] + y0, best[2]
        out[i] = [float(cx), float(cy), float(r)]
    ks = sorted(out)
    arr = np.array([out[k] for k in ks])
    ker = np.ones(9) / 9
    sm = np.stack([np.convolve(np.pad(arr[:, j], 4, mode='edge'), ker, mode='valid') for j in range(3)], 1)
    sm[:, 2] = np.median(arr[:, 2])          # размер чашки не меняется — без дрожи радиуса
    res = {'fps': c.fps, 'i0': ks[0], 'v': sm.tolist()}
    json.dump(res, open(p, 'w'))
    return res


def track_temper():
    p = os.path.join(WORK, 'cache', 'track-temper.json')
    if os.path.exists(p):
        return json.load(open(p))
    c = Clip('temper')
    i_ref = int(5.0 * c.fps)
    ref = cv2.cvtColor(c.raw(i_ref), cv2.COLOR_BGR2GRAY)
    cx, cy = 740.0, 1150.0
    # шаблон — нижняя часть холдера (металл, руки сверху его не закрывают)
    tx0, ty0, tw, th = int(cx - 300), int(cy + 40), 600, 260
    tpl = ref[ty0:ty0 + th, tx0:tx0 + tw]
    out = {}
    for i in range(int(4.5 * c.fps), int(6.3 * c.fps)):
        g = cv2.cvtColor(c.raw(i), cv2.COLOR_BGR2GRAY)
        sx0, sy0 = tx0 - 80, ty0 - 80
        roi = g[sy0:sy0 + th + 160, sx0:sx0 + tw + 160]
        r = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
        _, _, _, mx = cv2.minMaxLoc(r)
        out[i] = [cx + (mx[0] - 80), cy + (mx[1] - 80)]
    ks = sorted(out)
    arr = np.array([out[k] for k in ks])
    ker = np.ones(7) / 7
    sm = np.stack([np.convolve(np.pad(arr[:, j], 3, mode='edge'), ker, mode='valid') for j in range(2)], 1)
    res = {'fps': c.fps, 'i0': ks[0], 'v': sm.tolist()}
    json.dump(res, open(p, 'w'))
    return res


def tr_at(tr, s):
    x = s * tr['fps'] - tr['i0']
    v = np.array(tr['v'])
    x = min(max(x, 0), len(v) - 1)
    i = int(x)
    j = min(i + 1, len(v) - 1)
    return v[i] * (1 - (x - i)) + v[j] * (x - i)


# ---------- буквы ----------
def word_alpha(text_rows, font, width, scale=2, track=0.0, var=None, gap=0.08, fit_rows=False):
    """Маска слова (строки по центру), высокое разрешение ×scale. fit_rows — каждая строка на всю ширину."""
    def mk(size):
        ft = ImageFont.truetype(font, max(8, int(size)))
        if var:
            ft.set_variation_by_axes([var])
        return ft

    def row_w(ft, row):
        bb = ft.getbbox(row)
        return bb[2] - bb[0] + track * ft.size * (len(row) - 1)
    base = 400 * scale
    fts = []
    for row in text_rows:
        ft = mk(base)
        fts.append(base * width * scale / row_w(ft, row))
    if not fit_rows:
        fts = [min(fts)] * len(fts)
    fts = [mk(z) for z in fts]
    boxes = [ft.getbbox(row) for ft, row in zip(fts, text_rows)]
    hs = [bb[3] - bb[1] for bb in boxes]
    G = int(gap * max(hs))
    Wc = int(width * scale) + 60 * scale
    Hc = int(sum(hs) + G * (len(text_rows) - 1)) + 60 * scale
    im = Image.new('L', (Wc, Hc), 0)
    d = ImageDraw.Draw(im)
    y = 30 * scale
    for ft, row, bb, h in zip(fts, text_rows, boxes, hs):
        x = (Wc - row_w(ft, row)) / 2 - bb[0]
        for ch in row:
            d.text((x, y - bb[1]), ch, font=ft, fill=255)
            x += ft.getlength(ch) + track * ft.size
        y += h + G
    a = np.asarray(im, np.float32) / 255
    return a, scale


def place(alpha, scale, center, s=1.0, extra=None):
    """Матрица: маска слова (высокое разрешение) → экран, центр center, масштаб s."""
    h, w = alpha.shape
    k = s / scale
    M = mat((w / 2, h / 2), center, k)
    if extra is not None:
        M = compose(extra, M)
    return M


def compose(A, B):
    """A∘B для аффинных 2×3."""
    A3 = np.vstack([A, [0, 0, 1]])
    B3 = np.vstack([B, [0, 0, 1]])
    return (A3 @ B3)[:2]


def inv(M):
    return cv2.invertAffineTransform(M)


def bbox_of(alpha_screen, thr=0.5):
    ys, xs = np.where(alpha_screen > thr)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]


def blur_motion(render, t, probe, shutter=0.75):
    """Настоящая смазанность: среднее подкадров. probe(t) → точки экрана для оценки скорости."""
    dt = shutter / FPS
    p0, p1 = probe(t - dt / 2), probe(t + dt / 2)
    d = float(np.max(np.linalg.norm(p1 - p0, axis=1)))
    n = int(min(28, max(1, math.ceil(d / 2.5))))
    if n == 1:
        return render(t)
    acc = None
    for j in range(n):
        tj = t - dt / 2 + dt * (j + 0.5) / n
        f = render(tj)
        acc = f if acc is None else acc + f
    return acc / n


PROBE_PTS = np.array([[540, 1000], [140, 340], [940, 340], [140, 1660], [940, 1660], [540, 400], [540, 1600]], float)


# ======================= ВАРИАНТ A: всё через круг =======================
class VarA:
    cuts = [b(3), b(5), b(7)]          # 1.637, 2.728, 3.819
    land = b(9)                        # 4.910 — слово встаёт на долю

    def __init__(self):
        self.mv = Clip('moloko-verh')
        self.te = Clip('temper')
        self.ru = Clip('ruki')
        self.po = Clip('par-okno')
        self.st = {n: clip_stats(n) for n in ('moloko-verh', 'temper', 'ruki', 'par-okno')}
        self.trr = track_ruki()
        self.trt = track_temper()
        c1, c2, c3 = self.cuts
        self.s1 = speed_map(0, c1, 4.35, 1.55)
        self.s2 = speed_map(c1, c2, 4.98, 0.55)
        self.s3 = speed_map(c2, c3, 2.70, 0.85)
        self.s4 = speed_map(c3, T + 0.3, 3.10, 0.9, dx=0.01)
        # буквы на кофе (план 1): засечки 800, кремовые, лежат на поверхности
        self.w1, self.w1s = word_alpha([WORD], SERIF, 640, var=800)
        # слово за чашкой (план 4): две строки, тёмный эспрессо
        self.w4, self.w4s = word_alpha(['ԱՅՍ', 'ՕՐ'], SERIF, 760, var=800, gap=0.05, fit_rows=True)
        self.prep_po()
        self._src = {}

    # --- план 4: тарелка без пара, маска кружки ---
    def prep_po(self):
        p = os.path.join(WORK, 'cache', 'po-plate.npz')
        if os.path.exists(p):
            z = np.load(p)
            self.po_plate, self.po_mug = z['plate'], z['mug']
            return
        c = self.po
        fr = [c.raw(int(c.n * (k + 0.5) / 48)).astype(np.float32) for k in range(48)]
        st = np.stack(fr)
        plate = np.percentile(st, 12, axis=0).astype(np.float32)
        med = np.median(st, axis=0).astype(np.uint8)
        hsv = cv2.cvtColor(med, cv2.COLOR_BGR2HSV)
        orange = ((hsv[..., 0] < 22) | (hsv[..., 0] > 170)) & (hsv[..., 1] > 120) & (hsv[..., 2] > 60)
        m = orange.astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
        n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
        keep = np.zeros_like(m)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] > 20000:
                keep[lab == i] = 255
        # отверстие кружки (обод и кофе) — тоже передний план: эллипс по ободу
        cv2.ellipse(keep, (493, 1080), (318, 76), 0, 0, 360, 255, -1)
        # дырка ручки — фон: заливаем только то, что закрыто
        ff = keep.copy()
        hh, ww = ff.shape
        msk = np.zeros((hh + 2, ww + 2), np.uint8)
        cv2.floodFill(ff, msk, (5, 5), 128)
        mug = keep.astype(np.float32) / 255
        mug = cv2.GaussianBlur(mug, (0, 0), 1.6)
        self.po_plate, self.po_mug = plate, mug
        np.savez_compressed(p, plate=plate, mug=mug)

    # --- камера по планам: (план, c, o, k, sy, th) ---
    def cam(self, t):
        c1, c2, c3 = self.cuts
        if t < c1:
            rho = track3(t, -1, c1, 558, 558, 610, 950, de=0.01, log=True)
            if t < 1.45:
                rho = lg(558, 610, ss(t / 1.45))
            k = rho / 393
            return 1, (1305, 728), O, k, 1.0, 0.0
        if t < c2:
            s = self.s2(t)
            c = tr_at(self.trt, s)
            rho = track3(t, c1, c2, 950, 330, 346, 430, log=True, de=0.24)
            sy = track3(t, c1, c2, 2.22, 1.0, 1.0, 2.22, de=0.24)
            th = track3(t, c1, c2, 0, 0, 0, 38, de=0.24)
            return 2, c, O, rho / 260, sy, th
        if t < c3:
            s = self.s3(t)
            cx, cy, r = tr_at(self.trr, s)
            rho = track3(t, c2, c3, 430, 330, 346, 560, log=True, de=0.24, p_out=4.0)
            th = track3(t, c2, c3, -38, 0, 0, 0, de=0.24)
            sy = track3(t, c2, c3, 1.0, 1.0, 1.0, 0.47, de=0.24)
            return 3, (cx, cy), O, rho / r, sy, th
        de = 0.30
        u = eo((t - c3) / de, 3)
        k = lg(560 / 312, 1.04, u)
        sy = lerp(0.47 / 0.224, 1.0, u)
        o = O + (np.array([500.0, 1090.0]) - O) * u
        return 4, (493, 1080), o, k, sy, 0.0

    def M(self, t):
        _, c, o, k, sy, th = self.cam(t)
        return mat(c, o, k, sy, th)

    def M_shot(self, shot, t):
        """Камера плана shot в момент t (подкадр за швом — продолжение рывка этого же плана)."""
        c1, c2, c3 = self.cuts
        lo, hi = [(-1, c1), (c1, c2), (c2, c3), (c3, 99)][shot - 1]
        tt = min(max(t, lo + 1e-4), hi - 1e-4)
        M = self.M(tt)
        if tt != t:
            d = 1e-3 if t > tt else -1e-3
            M2 = self.M(tt - d)
            M = M + (M - M2) * (t - tt) / d
        return M

    def probe(self, t):
        M = self.M(t)
        # точки на круге/экране: где окажется центр и край круга
        Mi = inv(self.M(t))
        pts = cv2.transform(PROBE_PTS[None], Mi)[0]   # точки съёмки под экранными точками
        M2 = self.M(t)
        return cv2.transform(pts[None], M2)[0]

    def probe_pts(self, t):
        return None

    # --- исходный кадр плана в пространстве съёмки, уже с буквами ---
    def src(self, shot, tc):
        key = (shot, round(tc, 4))
        if key in self._src:
            return self._src[key]
        c1, c2, c3 = self.cuts
        if shot == 1:
            s = self.s1(tc)
            f = self.mv.at(s)
            g = grade(f, self.st['moloko-verh'])
            # буквы на поверхности кофе: в пространстве съёмки, k0 = 558/393
            k0 = 558 / 393
            Mw = place(self.w1, self.w1s, (540, 905))           # экран при k0
            Ms = compose(inv(mat((1305, 728), O, k0)), Mw)      # маска → съёмка
            a = cv2.warpAffine(self.w1, Ms, (f.shape[1], f.shape[0]), flags=cv2.INTER_AREA if False else cv2.INTER_LINEAR)
            # молоко, кувшин, блики — всё светлое над кофе стоит ПЕРЕД буквами
            L = cv2.cvtColor(f.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
            Lb = cv2.GaussianBlur(L, (0, 0), 2.0)
            front = np.clip((Lb - 34) / 40, 0, 1)
            disc = np.zeros(L.shape, np.float32)
            cv2.circle(disc, (1305, 728), 372, 1.0, -1)
            disc = cv2.GaussianBlur(disc, (0, 0), 6)
            a = a * (1 - front) * disc * 0.94
            ink = np.array([168, 214, 240], np.float32)       # тёплый крем (BGR)
            # буквы чуть тонут в кофе: их яркость берёт рябь поверхности
            rip = np.clip(0.85 + (Lb - 20) / 120, 0.75, 1.1)[..., None]
            g = g * (1 - a[..., None]) + (ink * rip) * a[..., None]
            out = g
        elif shot == 2:
            out = grade(self.te.at(self.s2(tc)), self.st['temper'], keepL=True) * 0.9
        elif shot == 3:
            out = grade(self.ru.at(self.s3(tc)), self.st['ruki'])
        else:
            s = self.s4(tc)
            f = self.po.at(s)
            steam = np.clip(f - self.po_plate - 3, 0, None)
            steam = cv2.GaussianBlur(steam, (0, 0), 1.2)
            f = grade(f, self.st['par-okno'])
            u = cl((tc - (self.land - 0.36)) / 0.36)
            if u > 0:
                sc = lerp(1.45, 1.0, eo(u, 3))
                al = cl(u / 0.35)
                Mw = place(self.w4, self.w4s, (540, 790), sc)   # экран при финальной камере
                Ms = compose(inv(mat((493, 1080), (500, 1090), 1.04)), Mw)
                a = cv2.warpAffine(self.w4, Ms, (f.shape[1], f.shape[0]), flags=cv2.INTER_LINEAR) * al
                # тени на стене: две мягкие (глубина), под кружкой не видны
                sh1 = cv2.GaussianBlur(np.roll(a, (22, 14), (0, 1)), (0, 0), 16) * 0.32
                sh2 = cv2.GaussianBlur(np.roll(a, (6, 4), (0, 1)), (0, 0), 4) * 0.22
                sh = np.clip(sh1 + sh2, 0, 0.6) * (1 - a)
                front = self.po_mug
                ink = np.array([10, 20, 36], np.float32)       # тёмный эспрессо
                base = f * (1 - sh[..., None])
                lay = base * (1 - a[..., None]) + (ink + steam) * a[..., None]
                comp = lay * (1 - front[..., None]) + f * front[..., None]
                f = comp
            out = f
        if len(self._src) > 8:
            self._src.clear()
        self._src[key] = out
        return out

    def render(self, tc):
        """Кадр в момент tc (центр кадра); подкадры берут ту же съёмку, своё положение камеры."""
        def one(tj):
            shot = self.cam(tj)[0]
            return warp(self.src(shot, tc if self.cam(tc)[0] == shot else tj), self.M(tj))
        fr = blur_motion(one, tc, self.probe)
        return fr


# ======================= ВАРИАНТ B: слово из кофе =======================
CORN = np.array([(0, 0), (W, 0), (0, H), (W, H)], float)


def cover(p, r):
    """Во сколько раз увеличить, чтобы круг радиуса r вокруг p закрыл весь кадр."""
    return 1.12 * float(np.max(np.linalg.norm(CORN - p, axis=1))) / r


class VarB:
    t_fly = b(4)        # 2.182 пролёт сквозь дырку Օ
    t_in2 = b(6)        # 3.274 слово прилетает окнами следующего плана
    t_cut2 = b(7)       # 3.819 сквозь штрих буквы
    t_out = b(9)        # 4.910 план уходит обратно в буквы
    D_FLY_IN, D_FLY_OUT = 0.17, 0.14
    D_ARR, D_WHIP = 0.30, 0.15
    D_BACK = 0.40

    def __init__(self):
        self.vi = Clip('moloko-vihr')
        self.po = Clip('par-okno')
        self.mv = Clip('moloko-verh')
        self.st = {n: clip_stats(n) for n in ('moloko-vihr', 'par-okno', 'moloko-verh')}
        self.wa, self.ws = word_alpha(['ԱՅՍ', 'ՕՐ'], BLACK, 760, gap=0.07, track=0.02, fit_rows=True)
        self.center = np.array([540.0, 770.0])
        self.M0 = place(self.wa, self.ws, self.center)
        a0 = warp(self.wa, self.M0, cv2.BORDER_CONSTANT)
        self.a0 = a0
        self.bb = bbox_of(a0)
        m = (a0 > 0.5).astype(np.uint8)
        n, lab, stt, cen = cv2.connectedComponentsWithStats((1 - m).astype(np.uint8))
        cand = [i for i in range(1, n) if stt[i, cv2.CC_STAT_AREA] < 200000 and cen[i][1] > self.center[1] and stt[i, cv2.CC_STAT_LEFT] > 0]
        rnd = lambda i: stt[i, cv2.CC_STAT_AREA] / (stt[i, cv2.CC_STAT_WIDTH] * stt[i, cv2.CC_STAT_HEIGHT])
        io = max(cand, key=lambda i: stt[i, cv2.CC_STAT_AREA] * rnd(i))
        self.pO = np.array(cen[io], float)
        self.rO = math.sqrt(stt[io, cv2.CC_STAT_AREA] / math.pi)
        self.hole_full = (lab == io).astype(np.float32)
        dist = cv2.distanceTransform(m, cv2.DIST_L2, 5)
        # самая толстая точка первой строки (сквозь неё — в следующий план)
        d1 = dist.copy()
        d1[int(self.pO[1] - self.rO * 1.6):] = 0
        y, x = np.unravel_index(np.argmax(d1), d1.shape)
        self.pT, self.rT = np.array([x, y], float), float(d1[y, x])
        # толстая точка кольца Օ (правая сторона)
        y = int(self.pO[1])
        xs = np.arange(int(self.pO[0]), min(W, int(self.pO[0] + 3 * self.rO + 80)))
        j = int(np.argmax(dist[y, xs]))
        self.pR, self.rR = np.array([xs[j], y], float), float(dist[y, xs[j]])
        self.needO, self.needT, self.needR = cover(self.pO, self.rO), cover(self.pT, self.rT), cover(self.pR, self.rR)
        self.s_vi = lambda t: 0.8 + 0.85 * t
        self.s_po = lambda t: 2.4 + 0.9 * t
        self.s_mv = lambda t: 8.4 + 1.0 * (t - 3.0)
        # кадр «кофе сверху»: центр кофе на слове, k 1,5 — кадр закрыт съёмкой всегда (зум ≥ 1)
        self.MV = mat((1305, 728), (540, 900), 1.5)
        self.PO = mat((493, 1080), (500, 1090), 1.04)

    # ---- масштабы во времени ----
    def S1(self, t):
        """Слой слова, фаза 1: вокруг дырки Օ."""
        t0 = self.t_fly - self.D_FLY_IN
        if t < 0.55:
            return 1.0
        if t < t0:
            return lg(1.0, 1.05, ss((t - 0.55) / (t0 - 0.06 - 0.55)))
        if t <= self.t_fly:
            return lg(1.05, self.needO, ei((t - t0) / self.D_FLY_IN, 3))
        return lg(self.needO, self.needO * 4, eo((t - self.t_fly) / self.D_FLY_OUT, 2))

    def po_M(self, t, S):
        """Кружка у окна: в дырке Օ — далеко, растёт медленнее слова (параллакс); после пролёта садится."""
        if t <= self.t_fly:
            z = lg(0.45, 1.25, ei(math.log(S) / math.log(self.needO), 1.0))
            return compose(mat(self.pO, self.pO, z), compose(mat((500, 1090), self.pO, 1.0), self.PO))
        u = eo((t - self.t_fly) / 0.45, 3)
        z = lg(1.25, 1.0, u)
        o = self.pO + (np.array([500.0, 1090.0]) - self.pO) * u
        return compose(mat((500, 1090), o, z), self.PO)

    def S2(self, t):
        """Слой слова, фаза 2: прилёт (0,55 → 1) и рывок в толщу штриха."""
        t0 = self.t_cut2 - self.D_WHIP
        if t < t0:
            return lg(0.55, 1.0, eo((t - self.t_in2) / self.D_ARR, 3))
        return lg(1.0, self.needT, ei((t - t0) / self.D_WHIP, 3))

    def mv_z(self, t):
        """Зум «кофе сверху» вокруг pT: в буквах — 1, рывок — до needT^0,35, после шва садится в 1."""
        if t < self.t_cut2:
            return max(1.0, self.S2(t)) ** 0.2
        return lg(self.needT ** 0.2, 1.0, eo((t - self.t_cut2) / 0.26, 3))

    def S3(self, t):
        """Слой слова, фаза 3: из толщи кольца Օ обратно к слову (сцена стоит, стена с окнами опускается)."""
        return lg(self.needR, 1.0, eo((t - self.t_out) / self.D_BACK, 3))

    def word_M(self, t):
        if t < self.t_in2:
            return compose(mat(self.pO, self.pO, self.S1(t)), self.M0)
        if t < self.t_cut2:
            return compose(mat(self.pT, self.pT, self.S2(t)), self.M0)
        if t < self.t_out:
            return None
        return compose(mat(self.pR, self.pR, self.S3(t)), self.M0)

    def scene_M(self, t):
        if t < self.t_in2:
            return self.po_M(t, self.S1(t))
        if t < self.t_out:
            return compose(mat(self.pT, self.pT, self.mv_z(t)), self.MV)
        return self.MV

    def probe(self, tc):
        def pts(t):
            t = min(max(t, 0), T - 1e-6)
            M = self.word_M(t)
            if M is None or self.phase(t) != self.phase(tc):
                M = self.scene_M(t)
            return M
        Mc = pts(tc)
        return lambda t: cv2.transform(PROBE_PTS[None], compose(pts(t), inv(Mc)))[0]

    def phase(self, t):
        return 0 if t < self.t_fly else 1 if t < self.t_in2 else 2 if t < self.t_cut2 else 3 if t < self.t_out else 4

    # ---- слои ----
    def plate(self, img):
        """Спокойная тёмная «стена» с фактурой: та же съёмка, сильно размытая и приглушённая."""
        sm = cv2.resize(img, (W // 16, H // 16), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), 6)
        bg = cv2.resize(sm, (W, H), interpolation=cv2.INTER_CUBIC)
        g = bg.mean(2, keepdims=True)
        bg = g * 0.5 + bg * 0.5
        return bg * np.array([0.17, 0.20, 0.25], np.float32) + np.array([5, 8, 12], np.float32)

    def windows(self, inside, outside, M_word):
        a = warp(self.wa, M_word, cv2.BORDER_CONSTANT)
        sc = math.sqrt(abs(np.linalg.det(M_word[:, :2]))) * self.ws
        r = min(60.0, max(1.5, 9 * sc))
        off = np.float32([[1, 0, 0.6 * r], [0, 1, 0.9 * r]])
        sh = cv2.GaussianBlur(cv2.warpAffine(1 - a, off, (W, H), borderValue=1), (0, 0), r) * a
        inside = np.clip(inside * 1.12 + 6, 0, 255) * (1 - 0.5 * sh[..., None])
        amb = cv2.GaussianBlur(a, (0, 0), 2.5 * r) * (1 - a)
        outside = outside * (1 - 0.30 * amb[..., None])
        return inside * a[..., None] + outside * (1 - a[..., None])

    def render(self, tc):
        cache = {}

        def src(name):
            if name not in cache:
                if name == 'vi':
                    cache[name] = grade(self.vi.at(self.s_vi(tc)), self.st['moloko-vihr'])
                elif name == 'po':
                    cache[name] = grade(self.po.at(self.s_po(tc)), self.st['par-okno'])
                else:
                    cache[name] = grade(self.mv.at(self.s_mv(tc)), self.st['moloko-verh'])
            return cache[name]
        ph = self.phase(tc)
        if ph == 0:
            cache['plate'] = self.plate(warp(src('vi'), mat((1265, 760), (540, 960), 1.4)))
        if ph == 4:
            cache['plate'] = self.plate(warp(src('mv'), self.MV))

        def one(t):
            return self.frame(t, src, ph, cache)
        return blur_motion(one, tc, self.probe(tc))

    def frame(self, t, src, ph, cache):
        if ph == 0:
            S = self.S1(t)
            Mw = compose(mat(self.pO, self.pO, S), self.M0)
            vi = warp(src('vi'), compose(mat(self.pO, self.pO, S ** 0.5), mat((1265, 760), (540, 960), 1.4)))
            comp = self.windows(vi, cache['plate'], Mw)
            if t < 0.5:    # окна наполняются снизу вверх
                y_lvl = self.bb[3] + 30 - (self.bb[3] - self.bb[1] + 60) * eo(t / 0.5, 2.2)
                yy = np.arange(H, dtype=np.float32)[:, None]
                fm = np.clip((yy - y_lvl) / 18 + 0.5, 0, 1)[..., None]
                comp = comp * fm + cache['plate'] * (1 - fm)
            hole = warp(self.hole_full, mat(self.pO, self.pO, S), cv2.BORDER_CONSTANT)
            hole = cv2.GaussianBlur(hole, (0, 0), 0.7) * eo((t - 0.3) / 0.3, 2)
            po = warp(src('po'), self.po_M(t, S))
            return comp * (1 - hole[..., None]) + po * hole[..., None]
        if ph == 1:
            return warp(src('po'), self.po_M(t, self.S1(t)))
        if ph == 2:
            po = warp(src('po'), self.PO)
            mv = warp(src('mv'), compose(mat(self.pT, self.pT, self.mv_z(t)), self.MV))
            comp = self.windows(mv, po, compose(mat(self.pT, self.pT, self.S2(t)), self.M0))
            al = eo((t - self.t_in2) / 0.05, 2)
            return comp * al + po * (1 - al)
        if ph == 3:
            return warp(src('mv'), compose(mat(self.pT, self.pT, self.mv_z(t)), self.MV))
        mv = warp(src('mv'), self.MV)
        return self.windows(mv, cache['plate'], compose(mat(self.pR, self.pR, self.S3(t)), self.M0))


# ======================= ВАРИАНТ C: буквы → Օ → кофе сверху → спираль → следующая чашка =======================
C_PT = np.array([540.0, 960.0])     # центр круга кофе на экране (планы 2 и 3)


class VarC:
    """Лучшее из A и B. Доли: пролёт сквозь Օ — b(4); замирание (слышно только, как льётся) — перед спиралью;
    шов спирали — b(7) в самой быстрой точке вращения; последняя буква слова садится на b(9)."""
    t_fly = b(4)                    # 2.182
    t_cut = b(7)                    # 3.819
    t_land = b(9)                   # 4.910
    D_FLY_IN, D_FLY_OUT = 0.18, 0.14
    FZ0, FZ1 = 2.86, 3.36           # замирание: кадр стоит, музыка уходит, льётся кофе
    SP0 = 3.52                      # начало спирали (разгон 0,30 с — смазанных кадров мало)
    D_IN = 0.40                     # спираль во второй чашке — торможение
    A_OUT = 100.0                   # угол разгона, градусы
    MV_C, MV_R, KM = (1300.0, 729.0), 376.0, 1.25       # moloko-verh: круг кофе в съёмке
    CH_C, CH_R, KC = (888.0, 678.0), 316.0, 1.41        # chashka-sverhu
    Z_OUT = 1.06                    # наезд в круг на разгоне спирали (мал: вторая чашка входит без апскейла)

    def __init__(self):
        self.vi = Clip('moloko-vihr')
        self.mv = Clip('moloko-verh')
        self.ch = Clip('chashka-sverhu')
        self.st = {n: clip_stats(n) for n in ('moloko-vihr', 'moloko-verh', 'chashka-sverhu')}
        # слово-окна (как B, но уже — всё в окне смысла x 120–880)
        self.wa, self.ws = word_alpha(['ԱՅՍ', 'ՕՐ'], BLACK, 680, gap=0.07, track=0.02, fit_rows=True)
        self.center = np.array([540.0, 790.0])
        self.M0 = place(self.wa, self.ws, self.center)
        a0 = warp(self.wa, self.M0, cv2.BORDER_CONSTANT)
        self.bb = bbox_of(a0)
        m = (a0 > 0.5).astype(np.uint8)
        n, lab, stt, cen = cv2.connectedComponentsWithStats((1 - m).astype(np.uint8))
        cand = [i for i in range(1, n) if stt[i, cv2.CC_STAT_AREA] < 200000 and cen[i][1] > self.center[1] and stt[i, cv2.CC_STAT_LEFT] > 0]
        rnd = lambda i: stt[i, cv2.CC_STAT_AREA] / (stt[i, cv2.CC_STAT_WIDTH] * stt[i, cv2.CC_STAT_HEIGHT])
        io = max(cand, key=lambda i: stt[i, cv2.CC_STAT_AREA] * rnd(i))
        self.pO = np.array(cen[io], float)
        self.rO = math.sqrt(stt[io, cv2.CC_STAT_AREA] / math.pi)
        self.hole_full = (lab == io).astype(np.float32)
        self.needO = cover(self.pO, self.rO)
        # кадры планов (финальные)
        self.MVf = mat(self.MV_C, C_PT, self.KM)
        self.CHf = mat(self.CH_C, C_PT, self.KC)
        # в дырке Օ — вся чашка (белый обод чуть меньше дырки), растёт медленнее слова (параллакс)
        self.z0 = 0.92 * self.rO / (505 * self.KM)
        self.zfly = 1.10
        self.q = math.log(self.zfly / self.z0) / math.log(self.needO)
        # согласование шва спирали: радиусы круга равны, угловые скорости равны
        self.r_cut = self.MV_R * self.KM * self.Z_OUT
        self.z_in = self.r_cut / (self.CH_R * self.KC)
        D_OUT = self.t_cut - self.SP0
        self.B_IN = self.A_OUT * self.D_IN / D_OUT
        self.s_mv = self._s_mv()
        self.prep_ch()
        self.wfin, self.wfs = word_alpha([WORD], SERIF, 660, var=800, track=0.04)
        self.letters = self._split_letters()
        self.match = None

    # ---- время съёмок ----
    def _s_mv(self):
        """moloko-verh: в дырке Օ — 1×; после пролёта 1,5× с замедлением к замиранию; стоп; разгон в спираль."""
        ts = np.linspace(0, self.t_cut + 0.2, 800)
        v = np.ones_like(ts)
        v[ts >= self.t_fly] = 1.5
        k = (ts > self.FZ0 - 0.30) & (ts < self.FZ0)
        v[k] = np.interp(ts[k], [self.FZ0 - 0.30, self.FZ0], [1.5, 0.0])
        v[(ts >= self.FZ0) & (ts < self.FZ1)] = 0.0
        k = ts >= self.FZ1
        v[k] = np.clip((ts[k] - self.FZ1) / 0.35, 0, 1) * 2.2
        s = 3.55 + np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(ts))])
        return lambda t: float(np.interp(t, ts, s))

    def s_ch(self, t):
        return 3.0 + 0.8 * max(0.0, t - self.t_cut)

    def prep_ch(self):
        """Пар второй чашки: кадр минус «тарелка» (нижний процентиль по времени) — настоящий пар съёмки."""
        p = os.path.join(WORK, 'cache', 'ch-plate.npz')
        if os.path.exists(p):
            self.ch_plate = np.load(p)['plate']
            return
        c = self.ch
        fr = [c.raw(int(c.fps * (2.6 + 6.8 * k / 31))).astype(np.float32) for k in range(32)]
        self.ch_plate = np.percentile(np.stack(fr), 10, axis=0).astype(np.float32)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        np.savez_compressed(p, plate=self.ch_plate)

    def _split_letters(self):
        """Маска слова → отдельные буквы (по столбцам), чтобы садились по одной."""
        a = self.wfin
        cols = np.where(a.max(0) > 0.1)[0]
        groups, st = [], cols[0]
        for x0, x1 in zip(cols[:-1], cols[1:]):
            if x1 - x0 > 6:
                groups.append((st, x0 + 1))
                st = x1
        groups.append((st, cols[-1] + 1))
        out = []
        for x0, x1 in groups:
            m = np.zeros_like(a)
            m[:, x0:x1] = a[:, x0:x1]
            ys = np.where(m.max(1) > 0.1)[0]
            out.append((m, np.array([(x0 + x1) / 2, (ys.min() + ys.max()) / 2])))
        return out

    # ---- масштабы и камеры ----
    def S1(self, t):
        t0 = self.t_fly - self.D_FLY_IN
        if t < 0.6:
            return 1.0
        if t < t0 - 0.12:          # медленный наезд, к концу — почти стоп (замедление перед ударом)
            return lg(1.0, 1.06, eo((t - 0.6) / (t0 - 0.12 - 0.6), 2.2))
        if t < t0:
            return 1.06
        if t <= self.t_fly:
            return lg(1.06, self.needO, ei((t - t0) / self.D_FLY_IN, 3))
        return lg(self.needO, self.needO * 4, eo((t - self.t_fly) / self.D_FLY_OUT, 2))

    def mv_M(self, t):
        """Кадр moloko-verh: в Օ — привязан к дырке, после пролёта садится; на спирали — поворот и наезд вокруг круга."""
        if t <= self.t_fly:
            z = self.z0 * self.S1(t) ** self.q
            return compose(mat(self.pO, self.pO, z), compose(mat(C_PT, self.pO, 1.0), self.MVf))
        u = eo((t - self.t_fly) / 0.50, 3)
        z = lg(self.zfly, 1.0, u)
        o = self.pO + (C_PT - self.pO) * u
        M = compose(mat(C_PT, o, z), self.MVf)
        if t > self.SP0:
            w = cl((t - self.SP0) / (self.t_cut - self.SP0))
            th = self.A_OUT * ei(w, 6)
            zs = lg(1.0, self.Z_OUT, ei(w, 3))
            M = compose(mat(C_PT, C_PT, zs, 1.0, th), M)
        return M

    def ch_M(self, t):
        u = cl((t - self.t_cut) / self.D_IN)
        th = -self.B_IN * (1 - eo(u, 6))
        z = lg(self.z_in, 1.0, eo(u, 3))
        return compose(mat(C_PT, C_PT, z, 1.0, th), self.CHf)

    def phase(self, t):
        return 0 if t < self.t_fly else 1 if t < self.t_cut else 2

    def cam(self, t, ph):
        """Матрица, по которой меряем смазанность (то, что движется в кадре этой фазы)."""
        t = min(max(t, 0.0), T - 1e-6)
        lo, hi = [(0, self.t_fly), (self.t_fly, self.t_cut), (self.t_cut, T)][ph]
        tt = min(max(t, lo + 1e-4), hi - 1e-4)
        f = (lambda x: compose(mat(self.pO, self.pO, self.S1(x)), self.M0)) if ph == 0 else self.mv_M if ph == 1 else self.ch_M
        M = f(tt)
        if tt != t:                      # подкадр за швом — продолжение движения этой же фазы
            d = 1e-3 if t > tt else -1e-3
            M = M + (M - f(tt - d)) * (t - tt) / d
        return M

    # ---- цвет на шве спирали ----
    def disc_lab(self, img, M, r):
        msk = np.zeros((H, W), np.uint8)
        cv2.circle(msk, (int(C_PT[0]), int(C_PT[1])), int(r * 0.92), 255, -1)
        f = warp(img, M).astype(np.float32) / 255
        lab = cv2.cvtColor(f, cv2.COLOR_BGR2Lab)
        return np.array(cv2.mean(lab, msk)[:3])

    def prep_match(self):
        if self.match is not None:
            return
        a = self.disc_lab(grade(self.mv.at(self.s_mv(self.t_cut - 1 / FPS)), self.st['moloko-verh']), self.mv_M(self.t_cut - 1e-4), self.r_cut)
        bb = self.disc_lab(grade(self.ch.at(self.s_ch(self.t_cut)), self.st['chashka-sverhu']), self.ch_M(self.t_cut), self.r_cut)
        self.match = a - bb          # сдвиг Lab второй чашки на шве; уходит за 0,6 с

    def shift(self, img, d, k):
        if k <= 0:
            return img
        lab = cv2.cvtColor(img / 255.0, cv2.COLOR_BGR2Lab)
        lab = lab + (d * k).astype(np.float32)
        lab[..., 0] = np.clip(lab[..., 0], 0, 100)
        return np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2BGR), 0, 1) * 255

    # ---- слои ----
    def plate(self, img):
        sm = cv2.resize(img, (W // 16, H // 16), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), 6)
        bg = cv2.resize(sm, (W, H), interpolation=cv2.INTER_CUBIC)
        g = bg.mean(2, keepdims=True)
        bg = g * 0.5 + bg * 0.5
        return bg * np.array([0.17, 0.20, 0.25], np.float32) + np.array([5, 8, 12], np.float32)

    windows = VarB.windows

    def word_layer(self, base, steam, tc):
        """Слово на кофе второй чашки: буквы садятся по одной (плотные, без прозрачности), над ними — пар."""
        n = len(self.letters)
        step, dur = 0.11, 0.17
        t0 = self.t_land - dur - step * (n - 1)
        Mw = place(self.wfin, self.wfs, (540, 960))
        A = np.zeros((H, W), np.float32)
        for j, (m, c) in enumerate(self.letters):
            u = cl((tc - (t0 + j * step)) / dur)
            if u <= 0:
                continue
            sc = lg(1.9, 1.0, eo(u, 3))
            pc = cv2.transform(c[None, None], Mw)[0, 0]
            Mj = compose(mat(pc, pc, sc), Mw)
            A = np.maximum(A, warp(m, Mj, cv2.BORDER_CONSTANT))
        if A.max() <= 0:
            return base
        L = cv2.cvtColor(np.clip(base, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
        Lb = cv2.GaussianBlur(L, (0, 0), 2.0)
        rip = np.clip(0.88 + (Lb - 20) / 140, 0.8, 1.08)[..., None]
        sh1 = cv2.GaussianBlur(np.roll(A, (18, 10), (0, 1)), (0, 0), 12) * 0.45
        sh2 = cv2.GaussianBlur(np.roll(A, (5, 3), (0, 1)), (0, 0), 3) * 0.30
        sh = np.clip(sh1 + sh2, 0, 0.7) * (1 - A)
        ink = np.array([168, 214, 240], np.float32)
        out = base * (1 - sh[..., None])
        out = out * (1 - A[..., None]) + (ink * rip + steam * 1.6) * A[..., None]
        return out

    def render(self, tc):
        ph = self.phase(tc)
        cache = {}
        if ph == 0:
            vi = grade(self.vi.at(0.8 + 0.85 * tc), self.st['moloko-vihr'])
            cache['vi'] = vi
            cache['plate'] = self.plate(warp(vi, mat((1265, 760), (540, 960), 1.4)))
            cache['mv'] = grade(self.mv.at(self.s_mv(tc)), self.st['moloko-verh'])
        elif ph == 1:
            cache['mv'] = grade(self.mv.at(self.s_mv(tc)), self.st['moloko-verh'])
        else:
            self.prep_match()
            raw = self.ch.at(self.s_ch(tc))
            steam = cv2.GaussianBlur(np.clip(raw - self.ch_plate - 2, 0, None), (0, 0), 1.5)
            g = grade(raw, self.st['chashka-sverhu'])
            cache['ch'] = self.shift(g, self.match, 1 - ss((tc - self.t_cut) / 0.6))
            cache['steam'] = steam
        Mc = self.cam(tc, ph)

        def probe(t):
            return cv2.transform(PROBE_PTS[None], compose(self.cam(t, ph), inv(Mc)))[0]

        def one(t):
            return self.frame(t, ph, cache)
        f = blur_motion(one, tc, probe, shutter=0.25 if ph else 0.35)
        if ph == 2:
            steam_s = warp(cache['steam'], self.ch_M(tc))
            f = self.word_layer(f, steam_s, tc)
        return f

    def frame(self, t, ph, cache):
        if ph == 0:
            S = self.S1(t)
            Mw = compose(mat(self.pO, self.pO, S), self.M0)
            vi = warp(cache['vi'], compose(mat(self.pO, self.pO, S ** 0.5), mat((1265, 760), (540, 960), 1.4)))
            comp = self.windows(vi, cache['plate'], Mw)
            if t < 0.5:     # окна наполняются снизу вверх — как молоко в стакан
                y_lvl = self.bb[3] + 30 - (self.bb[3] - self.bb[1] + 60) * eo(t / 0.5, 2.2)
                yy = np.arange(H, dtype=np.float32)[:, None]
                fm = np.clip((yy - y_lvl) / 18 + 0.5, 0, 1)[..., None]
                comp = comp * fm + cache['plate'] * (1 - fm)
            hole = warp(self.hole_full, mat(self.pO, self.pO, S), cv2.BORDER_CONSTANT)
            hole = cv2.GaussianBlur(hole, (0, 0), 0.7) * eo((t - 0.3) / 0.3, 2)
            mv = warp(cache['mv'], self.mv_M(t))
            return comp * (1 - hole[..., None]) + mv * hole[..., None]
        if ph == 1:
            return warp(cache['mv'], self.cam(t, 1))
        return warp(cache['ch'], self.cam(t, 2))


# ---------- проба скорости (общая) ----------
def make_probe(var):
    def pr(t):
        return var.probe(t)
    return pr


# ======================= рендер =======================
_VAR = None


def _init(which):
    global _VAR
    _VAR = VarA() if which == 'A' else VarB() if which == 'B' else VarC()


def _speed_pts(var, t, dt):
    """Сдвиг экранных точек за dt: через обратную матрицу кадра t → положение тех же точек съёмки в t+dt."""
    return None


def render_range(args):
    which, i0, i1, path = args
    _init(which)
    var = _VAR
    # проба: положения точек съёмки, видимых в центре кадра, в моменты t±
    if which == 'A':
        def probe(t):
            Mc = var.M(min(max(t, 0), T))
            return cv2.transform(PROBE_PTS[None], compose(Mc, inv(var.M(var._tc))))[0]
    else:
        probe = None
    p = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'medium', '-crf', '15', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for i in range(i0, i1):
        tc = i / FPS
        f = frame_at(var, which, tc)
        p.stdin.write(f.tobytes())
    p.stdin.close()
    p.wait()
    return path


GRAIN = None


def finish(f, i):
    global GRAIN
    if GRAIN is None:
        rng = np.random.default_rng(7)
        GRAIN = [cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.7) for _ in range(6)]
    g = GRAIN[i % 6] * 2.2
    f = f + g[..., None]
    return np.clip(f + 0.5, 0, 255).astype(np.uint8)


def frame_at(var, which, tc):
    var._tc = tc
    dt = 0.75 / FPS
    if which == 'A':
        def probe(t):
            return cv2.transform(PROBE_PTS[None], compose(var.M(min(max(t, 0), T - 1e-6)), inv(var.M(tc))))[0]

        def one(tj):
            # план кадра выбирается по центру кадра: шов — чистый, без двойной экспозиции
            return warp(var.src(shot_c, tc), var.M_shot(shot_c, tj))
        shot_c = var.cam(tc)[0]
        f = blur_motion(one, tc, probe)
    else:
        f = var.render(tc)
    return finish(f, int(round(tc * FPS)))


def stills(which, times):
    _init(which)
    os.makedirs(os.path.join(WORK, 'still'), exist_ok=True)
    for t in times:
        f = frame_at(_VAR, which, t)
        p = os.path.join(WORK, 'still', f'{which}-{t:.3f}.jpg')
        cv2.imwrite(p, f, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(p)


def audio(which, out_wav):
    import build as K
    cfg = {'T': T,
           'music': {'file': os.path.join(ROOT, 'content/music/pogos-walk-110.mp3'), 'offset': 0.54, 'db': -8},
           'ambience': {'file': os.path.join(ROOT, 'content/sfx/cafe_room-1.mp3'), 'db': -17}}
    S = lambda n: os.path.join(ROOT, 'content/sfx', n + '.mp3')
    ev = []
    if which == 'A':
        cuts = VarA.cuts
        ev += [(0.0, S('cafe_pour-1'), -6, 1.4)]
        for c in cuts:
            ev += [(c - 0.20, S('whoosh_thin'), -9, 0.5), (c, S('impact_soft-1'), -4, 0.6)]
        ev += [(VarA.cuts[2] + 0.1, S('cafe_steam-1'), -14, 1.5), (VarA.land - 0.02, S('impact_soft-1'), -6, 0.6), (VarA.land, S('cafe_cup-1'), -12, 0.5)]
    elif which == 'C':
        C = VarC
        cfg['music']['duck'] = (C.FZ0 - 0.04, C.FZ1, 0.06)     # замирание: музыка уходит, слышно только, как льётся
        cfg['ambience']['duck'] = (C.FZ0 - 0.04, C.FZ1, 0.0)
        ev += [(0.0, S('cafe_pour-1'), -8, 1.6), (0.05, S('soft_bloom-1'), -14, 1.2),
               (C.t_fly - 0.20, S('whoosh_thin'), -9, 0.5), (C.t_fly, S('impact_soft-1'), -4, 0.6),
               (C.FZ0 - 0.10, S('cafe_pour-1'), -3, C.FZ1 - C.FZ0 + 0.25),
               (C.t_cut - 0.34, S('whoosh_simple'), -9, 0.5), (C.t_cut, S('impact_soft-1'), -3, 0.6),
               (C.t_cut + 0.15, S('cafe_steam-1'), -13, 1.6)]
        n = 5
        for j in range(n):
            ev += [(C.t_land - 0.11 * (n - 1 - j) - 0.03, S('soft_drop-1'), -16 + 2 * j, 0.35)]
        ev += [(C.t_land, S('cafe_cup-1'), -11, 0.5), (C.t_land + 0.02, S('soft_settle-1'), -12, 0.6)]
    else:
        ev += [(0.0, S('cafe_pour-1'), -6, 1.4), (0.05, S('soft_bloom-1'), -14, 1.2)]
        for c in (VarB.t_fly, VarB.t_cut2):
            ev += [(c - 0.20, S('whoosh_thin'), -9, 0.5), (c, S('impact_soft-1'), -4, 0.6)]
        ev += [(VarB.t_fly + 0.1, S('cafe_steam-1'), -14, 1.5), (VarB.t_in2, S('soft_drop-1'), -10, 0.6),
               (VarB.t_out - 0.05, S('whoosh_simple'), -12, 0.45), (VarB.t_out, S('impact_soft-1'), -5, 0.6), (VarB.t_out + VarB.D_BACK, S('soft_settle-1'), -12, 0.6)]
    K.build_audio(cfg, ev, out_wav)
    return K.measure(out_wav)


def joints(mp4, cuts, out_jpg):
    """На каждом переходе 8 кадров подряд (−4…+3 от кадра шва)."""
    cap = cv2.VideoCapture(mp4)
    rows = []
    for c in cuts:
        i0 = int(round(c * FPS)) - 4
        tiles = []
        for i in range(i0, i0 + 8):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, f = cap.read()
            f = cv2.resize(f, (216, 384), interpolation=cv2.INTER_AREA)
            cv2.putText(f, f'{i}', (6, 20), 0, 0.6, (0, 255, 255), 2)
            tiles.append(f)
        row = np.hstack(tiles)
        cv2.putText(row, f'{c:.3f}s', (8, 378), 0, 0.7, (0, 255, 255), 2)
        rows.append(row)
    cv2.imwrite(out_jpg, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])


def measure_joints(mp4, cuts, r=300, segs=None):
    """Замер стыков по готовому mp4: круг r вокруг (540, 960) — скачок яркости Y и цвета a/b (доля шкалы 0..255)
    между соседними кадрами −4…+3 от шва; мутные кадры — резкость Лапласа < 0,35 медианы всего ролика, самая длинная серия."""
    cap = cv2.VideoCapture(mp4)
    msk = np.zeros((H, W), np.uint8)
    cv2.circle(msk, (540, 960), r, 255, -1)
    lab, sharp = [], []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        lab.append(np.array(cv2.mean(cv2.cvtColor(f, cv2.COLOR_BGR2Lab), msk)[:3]))
        g = cv2.cvtColor(cv2.resize(f, (540, 960), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        sharp.append(float(cv2.Laplacian(g, cv2.CV_32F).var()))
    lab, sharp = np.array(lab), np.array(sharp)
    med = float(np.median(sharp))
    # опора резкости — своя у каждого плана (80-й процентиль плана): съёмки разные по фактуре
    edges = [0] + [int(round(c * FPS)) for c in (segs or [])] + [len(sharp)]
    ref = np.zeros_like(sharp)
    for a, b_ in zip(edges[:-1], edges[1:]):
        ref[a:b_] = np.percentile(sharp[a:b_], 80)
    mud = sharp < 0.35 * ref
    runs, cur, worst = [], 0, (0, 0)
    for i, m in enumerate(mud):
        cur = cur + 1 if m else 0
        if cur > worst[0]:
            worst = (cur, i - cur + 1)
    res = []
    for c in cuts:
        i0 = int(round(c * FPS))
        d = np.abs(np.diff(lab[max(0, i0 - 4):i0 + 4], axis=0)) / 255
        res.append({'t': round(c, 3), 'dY': round(float(d[:, 0].max()) * 100, 1), 'da': round(float(d[:, 1].max()) * 100, 1),
                    'db': round(float(d[:, 2].max()) * 100, 1)})
    return {'joints': res, 'mud_max_run': worst[0], 'mud_run_at_frame': worst[1], 'mud_frames': int(mud.sum()), 'sharp_median': round(med, 1)}


def main():
    which = sys.argv[1]
    if '--measure' in sys.argv:
        cuts = {'C': [VarC.t_fly, VarC.FZ0, VarC.t_cut, VarC.t_land]}[which]
        print(json.dumps(measure_joints(os.path.join(OUT, f'kafe-{which}-6s.mp4'), cuts, segs=[VarC.t_fly, VarC.t_cut, VarC.t_land - 0.61]), ensure_ascii=False))
        return
    if '--still' in sys.argv:
        stills(which, [float(x) for x in sys.argv[sys.argv.index('--still') + 1].split(',')])
        return
    free = os.statvfs(ROOT)
    if free.f_bavail * free.f_frsize < 3e9:
        print('мало места на диске (< 3 ГБ)')
        sys.exit(8)
    os.makedirs(os.path.join(WORK, 'tmp'), exist_ok=True)
    # подготовка кешей (трекинг, тарелка) — один раз, до пула
    _init(which)
    half = NF // 2
    parts = [(which, 0, half, os.path.join(WORK, 'tmp', f'{which}-0.mp4')), (which, half, NF, os.path.join(WORK, 'tmp', f'{which}-1.mp4'))]
    with Pool(2) as pool:
        pool.map(render_range, parts)
    lst = os.path.join(WORK, 'tmp', f'{which}.txt')
    open(lst, 'w').write(''.join(f"file '{p[3]}'\n" for p in parts))
    wav = os.path.join(WORK, 'tmp', f'{which}.wav')
    I, pk = audio(which, wav)
    out = os.path.join(OUT, f'kafe-{which}-6s.mp4')
    subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-shortest', '-movflags', '+faststart', out], check=True)
    for p in parts:
        os.remove(p[3])
    cuts = VarA.cuts + [VarA.land] if which == 'A' else [VarB.t_fly, VarB.t_in2, VarB.t_cut2, VarB.t_out] if which == 'B' else [VarC.t_fly, VarC.FZ0, VarC.t_cut, VarC.t_land]
    joints(out, cuts, os.path.join(OUT, f'kafe-{which}-6s-joints.jpg'))
    o = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,nb_frames', '-of', 'json', out],
                       capture_output=True, text=True)
    info = json.loads(o.stdout)['streams'][0]
    I2, pk2 = K_measure(out)
    rep = {'out': out, 'video': info, 'lufs': I2, 'peak': pk2, 'cuts': cuts}
    if which == 'C':
        rep['joints_check'] = measure_joints(out, cuts, segs=[VarC.t_fly, VarC.t_cut, VarC.t_land - 0.61])
    json.dump(rep, open(os.path.join(OUT, f'kafe-{which}-6s-check.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False))
    ok = info['width'] == W and info['height'] == H and info['r_frame_rate'] == '60/1' and abs(I2 + 14) <= 1
    sys.exit(0 if ok else 1)


def K_measure(p):
    import build as K
    return K.measure(p)


if __name__ == '__main__':
    main()
