#!/usr/bin/env python3
"""«Светлая ночь»: ролик, освещённый только тем светом, о котором говорят, и одна графика — тлеющая нить накаливания.

  python3 tools/svet.py prep   content/vitrina/svetlaya-1.json [имя,имя]
  python3 tools/svet.py stills content/vitrina/svetlaya-1.json 0.3,6.9 [--out папка]
  python3 tools/svet.py render content/vitrina/svetlaya-1.json [--to 8] [--from 20] [--procs 2] [--out файл]
  python3 tools/svet.py cover | check | subs | light | sheet  content/vitrina/svetlaya-1.json

Съёмки и фото настоящие (Pexels, Wikimedia; список в json). Код ставит свет: синяя ночь снаружи, огонь дышит, окна НАСТОЯЩЕГО
дома на снимке включаются и гаснут по маскам. Дом, людей и предметы код не рисует. Нить — единственная графика.
Движок съёмок, субтитров и сборки — tools/vitrina2.py. Время событий — по словам голоса; голос не меняется.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vitrina as v1                                                    # noqa: E402
import vitrina2 as v2                                                   # noqa: E402
from vitrina import FF, FP, FPS, H, ROOT, W, Desc, ease, ease_io, ramp, sh   # noqa: E402
from vitrina2 import CX, SUB_W, SUB_Y, Clip, grade, lerp, spline        # noqa: E402

cv2.setNumThreads(1)
QW, QH = W // 4, H // 4
YY, XX = np.mgrid[0:QH, 0:QW].astype(np.float32) * 4                    # координаты полного кадра на сетке вчетверо реже

# окна настоящего дома на снимке ng_13 (пиксели снимка): имя → многоугольник; «-» — что стоит перед окном
WIN = {
    'a1': [(359, 228), (409, 300), (398, 475), (355, 416)], 'a2': [(472, 384), (517, 455), (507, 614), (464, 557)],
    'a3': [(570, 600), (650, 612), (648, 665), (570, 665)], 'a4': [(790, 859), (805, 875), (805, 993), (788, 972)],
    'a5': [(837, 922), (849, 933), (847, 1046), (835, 1027)], 'a6': [(874, 1001), (887, 1011), (885, 1069), (874, 1067)],
    'b1': [(350, 603), (395, 648), (395, 850), (345, 810)], 'b2': [(459, 721), (505, 775), (501, 948), (462, 905)],
    'b3': [(556, 862), (610, 885), (640, 905), (640, 955), (556, 955)], 'b4': [(784, 1130), (799, 1133), (799, 1217), (783, 1201)],
    'b5': [(830, 1138), (844, 1146), (842, 1254), (829, 1246)], 'b6': [(918, 1232), (933, 1238), (933, 1277), (918, 1277)],
    'b7': [(976, 1117), (995, 1138), (987, 1227), (976, 1206)], 'b8': [(1021, 1190), (1039, 1201), (1039, 1254), (1021, 1254)],
    'c1': [(325, 1120), (383, 1135), (383, 1222), (325, 1195)], 'c2': [(445, 1110), (495, 1145), (495, 1285), (442, 1252)],
    'c3': [(556, 1135), (620, 1195), (622, 1270), (590, 1230)], 'c4': [(667, 1230), (697, 1250), (695, 1325), (665, 1320)],
    'c5': [(829, 1353), (845, 1356), (842, 1459), (827, 1443)], 'c6': [(803, 1327), (813, 1333), (813, 1412), (800, 1412)],
    'c7': [(974, 1288), (987, 1298), (984, 1385), (974, 1375)], 'c8': [(1000, 1317), (1011, 1322), (1011, 1401), (1000, 1396)],
    'c9': [(1018, 1338), (1047, 1354), (1047, 1404), (1018, 1404)], 'c0': [(911, 1412), (929, 1417), (929, 1469), (913, 1464)],
    'd1': [(300, 1355), (380, 1390), (372, 1597), (300, 1582)], 'd2': [(429, 1407), (496, 1430), (486, 1617), (422, 1607)],
    'd3': [(540, 1470), (595, 1485), (590, 1650), (535, 1650)], 'd4': [(717, 1522), (735, 1525), (732, 1650), (715, 1650)],
    'd5': [(772, 1535), (808, 1545), (805, 1690), (770, 1680)], 'd6': [(818, 1551), (850, 1559), (847, 1685), (816, 1675)],
    'd7': [(905, 1601), (914, 1601), (913, 1693), (905, 1693)], 'd8': [(1013, 1501), (1032, 1501), (1032, 1551), (1013, 1551)]}
FRONT = [[(440, 803), (482, 803), (500, 830), (500, 902), (440, 902)]]     # блок перед окном b2
ORDER = ['a2', 'b1', 'c2', 'a1', 'b3', 'd2', 'c4', 'b2', 'd1', 'b5', 'c1', 'a4', 'd6', 'c5', 'a3', 'b7', 'd3', 'c7', 'a5', 'c3', 'b4', 'd5',
         'c0', 'b8', 'c9', 'a6', 'd4', 'c6', 'b6', 'd8', 'c8', 'd7']
HX, HY, HWD = 233, 6, 934                                               # весь дом в кадре: левый верхний угол и ширина (пиксели снимка)


def fl(t, s=0.0, k=1.0):
    """Огонь дышит: медленная волна и мелкая дрожь."""
    return 1 + k * (0.07 * math.sin(t * 5.1 + s) + 0.05 * math.sin(t * 11.7 + s * 2.3) + 0.035 * math.sin(t * 23.1 + s * 3.7))


# ------------------------------------------------------------------ материал
def pipe(out, w, h):
    return subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-',
                             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-g', '10', '-pix_fmt', 'yuv420p', str(out)], stdin=subprocess.PIPE)


def prep_watch(D):
    """Карманные часы: съёмка идёт назад (от 12:06 к 11:48) — ставим задом наперёд, время снова идёт вперёд и проходит полночь."""
    cap = cv2.VideoCapture(str(ROOT / 'work/novygod/stok/13719546.mp4'))
    fr, k, n = [], 0, int(cap.get(7))
    while cap.grab():
        if k % 9 == 0:
            f = cap.retrieve()[1]
            s, x, y = 0.80, 1282, 790
            M = np.array([[s, 0, 540 - x * s], [0, s, 900 - y * s]])
            fr.append(cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_AREA))
        k += 1
    p = pipe(D.prep / 'watch.mp4', W, H)
    for f in fr[::-1]:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    p.wait()
    print('watch', len(fr), 'кадров из', n)


def prep_bulbs(D):
    """Та же лампочка маленькой, висит цоколем вверх (для сцены с часами): включается и гаснет."""
    for nm, t0, d in (('sbon', 8.26, 1.4), ('sboff', 6.45, 1.0)):
        cap = cv2.VideoCapture(str(ROOT / 'work/novygod/stok/853772.mp4'))
        p = pipe(D.prep / f'{nm}.mp4', 480, 540)
        for k in range(int(d * 60)):
            f = (t0 + k / 60) * 25
            cap.set(1, int(f))
            a, b = cap.read()[1], cap.read()[1]
            q = f - int(f)
            i = cv2.addWeighted(a, 1 - q, b, q, 0)[:, 430:1390]
            p.stdin.write(cv2.rotate(cv2.resize(i, (480, 540), interpolation=cv2.INTER_AREA), cv2.ROTATE_180).tobytes())
        p.stdin.close()
        p.wait()


def prep_orange(D):
    """Настоящий апельсин из съёмки на чёрном: он сам вращается — вырезаем его по кадрам, дальше код только катит его по столу."""
    cap = cv2.VideoCapture(str(ROOT / 'work/novygod/stok/8212410.mp4'))
    out, n = [], 620
    for k in range(234, 254):
        cap.set(1, k)
        f = cap.read()[1]
        m = (f[:, :, 2] > 80).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
        c, _, s, ce = cv2.connectedComponentsWithStats(m)
        b = max((j for j in range(1, c) if ce[j][0] < 700), key=lambda j: s[j][4])
        x, y, w, h = s[b][:4]
        x0 = x if x > 2 else 0                                                    # левый край чуть срезан кадром — растягиваем на эти проценты
        z = np.dstack([f, m * 255])[y:y + h, x0:x + w]
        im = np.zeros((n, n, 4), np.uint8)
        im[n // 2 - 264:n // 2 + 264, n // 2 - 276:n // 2 + 276] = cv2.resize(z, (552, 528), interpolation=cv2.INTER_CUBIC)
        yy, xx = np.mgrid[0:n, 0:n]
        el = np.clip((1 - np.hypot((xx - n / 2) / 276, (yy - n / 2) / 264)) / 0.02, 0, 1)
        im[:, :, 3] = cv2.GaussianBlur((255 * el).astype(np.uint8), (0, 0), 2.2)
        im[:, :, :3] = np.maximum(im[:, :, :3], np.array([0, 20, 48], np.uint8))      # тень на корке — тёмно-оранжевая, не чёрная
        lg = np.clip(1.16 - 0.62 * np.clip(((xx - n * 0.36) + (yy - n * 0.34)) / n, 0, 1) ** 1.2 - 0.30 * np.clip(np.hypot((xx - n / 2) / 276, (yy - n / 2) / 264) - 0.6, 0, 1), 0.3, 1.2)
        im[:, :, :3] = np.clip(im[:, :, :3] * lg[:, :, None], 0, 255).astype(np.uint8)      # свечу он видит слева сверху
        out.append(cv2.resize(im, (n // 2, n // 2), interpolation=cv2.INTER_AREA))
    np.save(D.prep / 'orange.npy', np.stack(out))
    print('orange', len(out), [round(float(o[:, :, 3].mean())) for o in out])


def prep_flame(D):
    cap = cv2.VideoCapture(str(ROOT / 'work/novygod/stok/35888103.mp4'))
    cap.set(1, 84)
    y, x = np.mgrid[0:470, 0:300].astype(np.float32)
    m = np.clip(1.25 - np.hypot((x - 140) / 150, (y - 230) / 235), 0, 0.35)[:, :, None] / 0.35 * np.clip((448 - y) / 60, 0, 1)[:, :, None]
    out = [(cv2.subtract(cap.read()[1][170:640, 1172:1472], (16, 16, 20, 0)) * m).astype(np.uint8) for _ in range(40)]
    np.save(D.prep / 'flame.npy', np.stack(out))


def prep(D, only=None):
    from multiprocessing import Pool
    D.prep.mkdir(parents=True, exist_ok=True)
    for n, f in (('watch', prep_watch), ('bulbs', prep_bulbs), ('orange', prep_orange), ('flame', prep_flame)):
        if not only or n in only:
            f(D)
    jobs = [(str(D.path), n) for n in D.d['clips'] if not only or n in only]
    if jobs:
        with Pool(2) as p:
            p.map(v2._prep_one, jobs, chunksize=1)


# ------------------------------------------------------------------ нить накаливания
class Thread:
    """Набор линий, свитых в тонкую спираль. q — сколько вытянуто, heat 0…1 — от красного тления до ровного белого накала."""
    def __init__(self, strokes, seed=0, coil=2.3, wire=2, hop=26):
        self.seg, self.len, self.wire = [], 0.0, wire
        rs = np.random.RandomState(seed)
        for s in strokes:
            s = np.asarray(s, float)
            if np.ptp(s[:, 0]) + np.ptp(s[:, 1]) < 14:                                  # точка — крошечный виток
                a = np.linspace(0, 4 * math.pi, 24)
                s = s.mean(0) + np.stack([np.cos(a), np.sin(a)], 1) * 5
            c = spline(s, 2.0)
            if len(c) < 3:
                continue
            tn = np.gradient(c, axis=0)
            nr = np.stack([-tn[:, 1], tn[:, 0]], 1) / (np.hypot(*tn.T)[:, None] + 1e-6)
            d = np.arange(len(c)) * 2.0
            e = np.clip(np.minimum(d, d[::-1]) / 14, 0, 1)
            c = c + nr * (coil * np.sin(d * 2 * math.pi / 8.0) * e)[:, None]
            self.seg.append((c, nr, self.len, rs.uniform(0, 50)))
            self.len += len(c) * 2.0 + hop
        a = np.vstack([x[0] for x in self.seg])
        self.box = (a[:, 0].min(), a[:, 0].max(), a[:, 1].min(), a[:, 1].max())
        self.start = self.seg[0][0][0]

    def head(self, q):
        go = q * self.len
        p = self.start
        for c, _, s0, _ in self.seg:
            if go < s0:
                break
            p = c[int(min(max((go - s0) / 2.0, 0), len(c) - 1))]
        return p

    def draw(self, lay, t, q=1.0, br=1.0, live=1.0, tail=0.0, M=None):
        """lay — слой uint8; br — яркость; live — сколько дрожит (1 — тлеет, 0 — ровно); tail — сколько уже погасло с начала."""
        if br <= 0.01 or q <= 0:
            return
        go, lo = q * self.len, tail * self.len
        for c, nr, s0, ph in self.seg:
            n = int(min((go - s0) / 2.0, len(c)))
            if n < 2:
                continue
            d = (np.arange(n) * 2.0 + s0)
            p = c[:n]
            if live > 0:
                p = p + nr[:n] * (live * 1.6 * np.sin(d / 47 + t * 7.3 + ph) * np.sin(t * 3.1 + d / 190))[:, None]
            if M is not None:
                p = p @ M[:, :2].T + M[:, 2]
            v = 1 - live * (0.30 + 0.24 * np.sin(d / 61 - t * 5.2 + ph) + 0.18 * np.sin(d / 23 + t * 9.7))
            v = v + 0.9 * np.exp(-((go - d) / 38) ** 2) * (q < 1)                          # у острия горячее
            if tail > 0:
                v = v * np.clip((d - lo) / 40, 0, 1)
            v = np.clip(v * br, 0, 1) * 255
            pi = np.int32(np.round(p * 16))
            for j in range(0, n - 1, 6):
                g = int(v[min(j + 3, n - 1)])
                if g > 5:
                    cv2.polylines(lay, [pi[j:j + 7]], False, g, self.wire, cv2.LINE_AA, 4)


def letters(D, text, y, size, center=CX, fit=None, gap=0.0, x=None):
    """Слово → средние линии букв (рукописный шрифт из pen.json)."""
    P = json.loads((ROOT / D.d['pen']).read_text())
    k, cx, st = size / 1000, 0.0, []
    for ch in text:
        if ch == ' ':
            cx += 240 * k
            continue
        adv, ss = P[ch]
        for q in ss:
            st.append(np.array(q, float).reshape(-1, 2) * k + [cx, y])
        cx += (adv + gap) * k
    a = np.vstack(st)
    x0, x1 = a[:, 0].min(), a[:, 0].max()
    f = min(1.0, fit / (x1 - x0)) if fit else 1.0
    off = (center - (x0 + x1) / 2 * f) if x is None else x - x0 * f
    return [np.stack([s[:, 0] * f + off, (s[:, 1] - y) * f + y], 1) for s in st]


def arc(cx, cy, rx, ry, h0, h1, rot=0.0):
    """Дуга циферблата от часа h0 до часа h1."""
    a = np.radians(np.linspace(h0, h1, max(6, int(abs(h1 - h0) * 8))) * 30 - 90)
    p = np.stack([np.cos(a) * rx, np.sin(a) * ry], 1)
    c, s = math.cos(rot), math.sin(rot)
    return p @ np.array([[c, s], [-s, c]]) + [cx, cy]


# ------------------------------------------------------------------ сцены
class Svet(v2.Vit2):
    def __init__(self, D):
        self.D = D
        P = D.prep
        self.clip = {n: Clip(P / f'{n}.mp4') for n in list(D.d['clips']) + ['watch', 'sbon', 'sboff'] if (P / f'{n}.mp4').exists()}
        self.house = cv2.imread(str(ROOT / D.d['house']))[:1720, :1420]
        self.now = [cv2.imread(str(ROOT / f)) for f in D.d['now']]
        self.orange = np.load(P / 'orange.npy') if (P / 'orange.npy').exists() else None
        self.flm = np.load(P / 'flame.npy') if (P / 'flame.npy').exists() else None
        self.masks()
        self.city()
        self.T = self.timeline()
        self.T['end'] = D.dur
        self.threads()
        self.toks = v1.sub_tokens(D)
        self.fA = ImageFont.truetype(str(ROOT / D.d['font_arm']), v2.SUB_SIZE)
        self.fL = ImageFont.truetype(str(ROOT / D.d['font_lat']), v2.SUB_SIZE)
        self.chunks = self.sub_chunks()
        self.subc = {}
        rs = np.random.RandomState(7)
        self.grain = [cv2.GaussianBlur(rs.normal(0, 1, (H + 64, W + 64)).astype(np.float32), (0, 0), 0.9) for _ in range(3)]
        self.grain = [np.clip(g / g.std() * 32 + 128, 0, 255).astype(np.uint8) for g in self.grain]
        d = np.hypot((XX - 520) / 800, (YY - 860) / 1200)
        self.vig = np.clip(1 - 0.55 * np.clip(d - 0.42, 0, 1) ** 1.3, 0, 1)

    def timeline(self):
        D = self.D
        w, we = D.w, D.we
        return dict(
            glow=w(2), blink=w(6) - 0.04, out=w(7) - 0.04, snowin=w(9) - 0.1, strike=w(11) - 0.70, y90=w(11) - 0.02, candle=w(11) + 0.20, dim90=w(14) - 0.42,
            clock=w(14) - 0.18, one=w(15) - 0.06, lamp=w(17) - 0.14, lampoff=we(19) + 0.02, whole=w(21) - 0.14, wait=w(24) - 0.05,
            jar=w(27) - 0.34, tree=w(27) - 0.06, nofir=w(29) - 0.10, twig=w(31) + 0.04, ball=w(35) - 0.52, stove=w(37) - 0.06, stoveon=w(38), page=w(41) - 0.10, burn=w(43),
            table=w(46) - 0.24, hands=w(48), market=w(50) - 0.05, orange=w(52) - 0.42, rest=w(53) + 0.10,
            fil=w(54) - 0.20, new=w(57) - 0.06, watch2=w(59) - 0.16, pass_=w(61) - 0.02, hush=we(62) - 0.06, ember=w(63), surge=w(65) - 0.06, full=w(66) + 0.34,
            room=we(66) + 0.05, two=w(67) - 0.10, floors=w(68), three=w(69) - 0.10, city=w(70) - 0.06, dawn=w(71) - 0.10, light=w(72) - 0.04, bright=w(72) + 0.30,
            piano=w(73) - 0.12, keys=w(76), glass=w(79) - 0.08, clap=w(80) - 0.02, sing=w(81) + 0.10, now=w(83) - 0.22, now2=w(84) + 0.02, click=w(89) - 0.30, lit=w(92),
            home=w(94) - 0.24, near=w(98) - 0.10, them=w(101) - 0.10, sing2=w(104) - 0.05, all=w(106) - 0.10,
            gather=D.voice_end + 0.20, motto=D.voice_end + 0.95, motto2=D.voice_end + 1.75, site=D.voice_end + 2.75, ny=D.voice_end + 3.55, rest2=D.voice_end + 5.0)

    # --- окна настоящего дома
    def masks(self):
        h, w = self.house.shape[:2]
        g = cv2.cvtColor(self.house, cv2.COLOR_BGR2GRAY).astype(np.float32)
        self.wm, self.wc = {}, {}
        fr = np.zeros((h, w), np.uint8)
        for p in FRONT:
            cv2.fillPoly(fr, [np.int32(p)], 255)
        for k, p in WIN.items():
            m = np.zeros((h, w), np.uint8)
            cv2.fillPoly(m, [np.int32(np.array(p) * 16)], 255, cv2.LINE_AA, 4)
            m[fr > 0] = 0
            x0, y0 = np.min(p, 0) - 6
            x1, y1 = np.max(p, 0) + 6
            r = (slice(max(y0, 0), min(y1, h)), slice(max(x0, 0), min(x1, w)))
            mm, gg = m[r].astype(np.float32) / 255, g[r]
            v = gg[mm > 0.5]
            lo, hi = np.percentile(v, 12), np.percentile(v, 96)
            n = np.clip((gg - lo) / (hi - lo + 12), 0, 1)
            yy = np.linspace(0, 1, mm.shape[0], dtype=np.float32)[:, None]
            glass = 1 - 0.80 * np.clip((n - 0.62) / 0.25, 0, 1)                            # белые рамы против света темнеют
            tex = (0.78 + 0.30 * n) * glass * (1.05 - 0.38 * np.abs(yy - 0.42))           # свет гуще посередине, занавеска видна
            self.wm[k] = (r, cv2.GaussianBlur(mm * tex, (0, 0), 0.9))
            self.wc[k] = np.mean(p, 0)
        # ветки и снег перед домом ловят свет окон
        self.haz = None

    def lights(self, on):
        """on: {окно: (яркость, тепло 0 — свеча … 1 — лампа)} → слой света в пикселях снимка."""
        h, w = self.house.shape[:2]
        E = np.zeros((h, w, 3), np.uint8)
        for k, (b, q) in on.items():
            if b <= 0.01:
                continue
            r, m = self.wm[k]
            c = [lerp(a, z, q) for a, z in zip((38, 128, 255), (100, 184, 255))]
            if q < 0.5:                                                                 # свеча: светлое у подоконника, выше темнее
                yy = np.linspace(0, 1, m.shape[0], dtype=np.float32)[:, None]
                m = m * np.exp(-((yy - 0.66) / 0.34) ** 2)
            z = np.clip(m * b, 0, 1.6)[:, :, None] * np.array(c, np.float32)
            E[r] = np.maximum(E[r], np.clip(z, 0, 255).astype(np.uint8))
        return E

    def home(self, t, on, cam, amb=1.0, snow=0.8, warm=0.0, blur=0.0, spill=1.0):
        """Дом ночью: cam = (x, y, ширина) в пикселях снимка."""
        x, y, w = cam
        s = W / w
        M = np.array([[s, 0, -x * s], [0, s, -y * s]])
        base = self._night(warm)
        o = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        if amb != 1.0:
            o = cv2.convertScaleAbs(o, alpha=amb)
        if on:
            E = cv2.warpAffine(self.lights(on), M, (W, H), flags=cv2.INTER_LINEAR)
            e4 = cv2.resize(E, (QW, QH), interpolation=cv2.INTER_AREA)
            g1 = cv2.GaussianBlur(e4, (0, 0), 5 * s)
            g2 = cv2.GaussianBlur(cv2.resize(e4, (QW // 4, QH // 4), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 7 * s)
            sp = cv2.resize(cv2.addWeighted(g1.astype(np.float32), 1.0, cv2.resize(g2, (QW, QH)), 2.6, 0) * spill, (W, H))
            rel = cv2.warpAffine(self._relief(), M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            k = cv2.multiply(np.clip(sp, 0, 255).astype(np.uint8), rel, scale=1 / 110)      # свет ложится на стену, балконы и ветки
            o = cv2.add(o, k)
            o = cv2.max(o, E)
            o = cv2.add(o, cv2.resize(cv2.convertScaleAbs(g1, alpha=0.40 * spill), (W, H)))
        if snow:
            o = self.snowfall(o, t, snow)
        if blur > 0.3:
            o = cv2.resize(cv2.GaussianBlur(cv2.resize(o, (QW, QH), interpolation=cv2.INTER_AREA), (0, 0), blur), (W, H), interpolation=cv2.INTER_CUBIC)
        return o

    def _night(self, warm):
        k = round(warm * 20) / 20
        if getattr(self, '_nk', None) != k:
            i = cv2.GaussianBlur(self.house, (0, 0), 0.6)
            a = grade(i, (0.30, 0.47, 0.72), 0.40, 1.16, 4, 1.06)
            if k > 0:
                a = cv2.addWeighted(a, 1 - k, grade(i, (0.66, 0.62, 0.74), 0.80, 1.08, 4), k, 0)
            a = (a * lerp(self._dull(), 1.0, min(1.0, k * 2.5))).astype(np.uint8)
            self._nk, self._ni = k, a
        return self._ni

    def _dull(self):
        """Тарелку и блоки кондиционеров (их в те годы не было) прячет тень: только темнее, ничего не дорисовано."""
        h, w = self.house.shape[:2]
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        m = np.ones((h, w), np.float32)
        for cx, cy, rx, ry in ((378, 1068, 78, 80), (464, 853, 42, 60), (455, 1060, 50, 50), (585, 1325, 70, 52), (720, 885, 40, 36), (690, 975, 36, 40), (795, 1085, 34, 34), (735, 1275, 30, 45)):
            m *= 1 - 0.24 * np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) ** 2)
        return m[:, :, None]

    def _relief(self):
        if getattr(self, '_rl', None) is None:
            g = cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(self.house, cv2.COLOR_BGR2GRAY))
            sky = cv2.inRange(cv2.cvtColor(self.house, cv2.COLOR_BGR2HSV), (95, 40, 120), (125, 255, 255))
            g[sky > 0] = g[sky > 0] // 4
            g = (g * (0.4 + 0.6 * self._dull()[:, :, 0])).astype(np.uint8)
            self._rl = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        return self._rl

    def snowfall(self, o, t, k, warm=0.0):
        s = self.clip['snow'].at((t * 0.8) % 12.5)
        s = cv2.multiply(s, (1.15 * k, 1.05 * k, (0.95 + 0.3 * warm) * k, 0))
        s = cv2.subtract(s, (6, 6, 6, 0))
        return cv2.add(o, s)

    def on1(self, t, b=1.0):
        """Одно окно: старая лампа горит чуть неровно."""
        return {'a2': (b * fl(t, 1, 0.35), 0.75)}

    def candles(self, t, t0, d, n=17):
        on = {}
        for k, w in enumerate(ORDER[1:n + 1]):
            s = t0 + d * k / n
            on[w] = ((0.70 if w in ('d1', 'd2', 'd3', 'd6') else 0.98) * ease(ramp(t, s, 0.22)) * fl(t, k * 1.9, 1.5), 0.12)
        return on

    def allon(self, t, t0, d, k0=0, warm=0.85, br=0.74):
        on = {}
        for k, w in enumerate(ORDER):
            s = t0 + d * (k - k0) / max(1, len(ORDER) - 1 - k0)
            b = 1.0 if k < k0 else ease(ramp(t, s, 0.16)) * (1 + 0.35 * math.exp(-max(t - s - 0.1, 0) / 0.18))
            on[w] = (b * (0.70 if w in ('d1', 'd2', 'd3', 'd6') else 1.0) * (br + 0.20 * ((k * 7) % 5) / 4) * (1 + 0.05 * math.sin(t * (1.3 + 0.17 * (k % 7)) + k * 2.1)), warm - (0.25 if br < 1 else 0.40) * ((k * 3) % 4) / 3)
        return on

    # --- свет по кадру
    def relight(self, img, amb, src=(), vig=1.0):
        """amb — синий свет ночи (B, G, R); src: (x, y, rx, ry, сила, (B, G, R))."""
        L = np.empty((QH, QW, 3), np.float32)
        L[:] = amb
        for x, y, rx, ry, a, c in src:
            g = a / (1 + ((XX - x) / rx) ** 2 + ((YY - y) / ry) ** 2) ** 1.5
            L += g[:, :, None] * np.array(c, np.float32)
        if vig:
            L *= (1 - vig * (1 - self.vig))[:, :, None]
        L = cv2.resize(np.clip(L * 96, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
        return cv2.multiply(img, L, scale=1 / 96)

    FIRE = (0.42, 0.86, 1.45)
    GOLD = (0.10, 0.74, 1.40)
    LAMP = (0.80, 1.05, 1.25)

    def halo(self, img, x, y, r, a, c=(40, 120, 255)):
        g = a / (1 + ((XX - x) / r) ** 2 + ((YY - y) / r) ** 2) ** 1.6
        return cv2.add(img, cv2.resize(np.clip(g[:, :, None] * np.array(c, np.float32), 0, 255).astype(np.uint8), (W, H)))

    def bloom(self, img, k, thr=150):
        q = cv2.resize(img, (QW, QH), interpolation=cv2.INTER_AREA)
        q = cv2.subtract(q, (thr, thr, thr, 0))
        q = cv2.GaussianBlur(q, (0, 0), 14)
        return cv2.add(img, cv2.resize(cv2.convertScaleAbs(q, alpha=k * 2.2), (W, H)))

    # --- город точками
    def city(self):
        d = json.loads((ROOT / self.D.d['map']).read_text())
        pts, big = [], []
        for r in d['roads']:
            p = np.array(r['p'], float)
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            st = 46 if r['r'] <= 3 else 62
            u = np.arange(0, s[-1], st)
            q = np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1)
            pts.append(q)
            big.append(np.full(len(q), r['r'] <= 3))
        p, b = np.vstack(pts), np.concatenate(big)
        c0 = np.array([-520.0, 620.0])                                               # центр: внутри Кольцевого бульвара
        k = np.hypot(*(p - c0).T) < 2000
        p, b = p[k] - c0, b[k]
        _, i = np.unique(np.round(p / 34), axis=0, return_index=True)                # не ставить точки друг на друга
        self.cp, self.cb = p[i], b[i]
        rs = np.random.RandomState(12)
        # районы: 11 зёрен, каждый загорается целиком, волной от своего зерна
        s = np.array([[0, 60], [-700, -380], [520, -620], [760, 380], [-300, 820], [-1150, 420], [180, 1300], [1300, -260], [-420, -1250], [1050, 1150], [-1300, -900]], float)
        dd = np.hypot(self.cp[:, None, 0] - s[None, :, 0], self.cp[:, None, 1] - s[None, :, 1])
        self.cd = dd.argmin(1)
        self.cw = dd.min(1) / 900 + rs.uniform(0, 0.12, len(dd))
        self.cs = rs.uniform(0, 6.28, len(dd))

    def map_layer(self, t, cx, cy, scale, br):
        """br — яркость каждой точки 0…1 → слой."""
        lay = np.zeros((H, W), np.uint8)
        p = np.int32(np.round((self.cp * scale + [cx, cy]) * 16))
        for j in np.nonzero(br > 0.02)[0]:
            cv2.circle(lay, (int(p[j, 0]), int(p[j, 1])), int((2.9 if self.cb[j] else 2.1) * 16), int(min(br[j], 1) * 255), -1, cv2.LINE_AA, 4)
        return lay

    # --- нить: все события
    def threads(self):
        D = self.D
        T = lambda *a, **k: Thread(*a, **k)                                          # noqa: E731
        self.n90 = T(letters(D, '90-ականներ', 430, 225, fit=750), 1, wire=3)
        self.n1 = T(letters(D, '1 ժամ', 1050, 330, center=530, fit=560), 2, wire=3)
        # часы: центр и радиусы настоящего циферблата в кадре
        self.dial = (554, 923, 418, 402)                                              # чуть снаружи корпуса; «12» на снимке повёрнуто на −23°
        cx, cy, rx, ry = self.dial
        rot = 0.0
        self.h1 = T([arc(cx, cy, rx, ry, -0.69, 0.30, rot)], 3, wire=3)
        self.fir = T(self.fir_lines(), 4)
        self.big = [T([arc(500, 760, 372, 372, a, b)], 10 + a, wire=3) for a, b in ((0, 1), (1, 2), (2, 3), (3, 12))]
        self.n2 = T(letters(D, '2', 880, 420, center=500), 5, wire=3)
        self.n3 = T(letters(D, '3', 880, 420, center=500), 6, wire=3)
        self.nl = T(letters(D, 'մինչև լույս', 640, 230, fit=750), 7, wire=3)
        self.l1 = letters(D, '«Չկա,', 470, 265, center=CX - 10, fit=560) + letters(D, 'բայց կա»', 700, 255, center=CX, fit=750)
        self.m1 = T(self.l1, 8, wire=3)
        self.m3 = T(letters(D, 'chka.am', 880, 200, center=CX, fit=480), 10, wire=3)
        self.m4 = T(letters(D, 'Շնորհավոր', 1070, 215, center=CX, fit=620) + letters(D, 'Նոր տարի', 1225, 215, center=CX, fit=560), 11, wire=3)
        self.frames = {}
        for k in ('a2', 'b1', 'b2', 'a3', 'c2', 'a1', 'd2', 'b3', 'c4'):
            p = np.array(WIN[k], float)
            c = p.mean(0)
            p = c + (p - c) * [1.20, 1.05]
            q = np.vstack([np.linspace(a, b, 8, endpoint=False) for a, b in zip(p, np.roll(p, -1, 0))] + [p[:1]])
            self.frames[k] = q

    def fir_lines(self):
        """Ёлка, которой нет: пушистый контур из ярусов вокруг настоящей ветки."""
        cx, top, bot = 535, 262, 1150
        L, R = [], []
        n = 5
        for k in range(n):
            y0 = top + (bot - top) * k / n
            y1 = top + (bot - top) * (k + 1) / n
            w0, w1 = 60 + 165 * (k / n) ** 0.9, 108 + 236 * ((k + 1) / n) ** 0.95
            for S, s in ((L, -1), (R, 1)):
                S += [(cx + s * w0 * 0.55 if k else cx, y0), (cx + s * (w0 + w1) * 0.42, lerp(y0, y1, 0.60)), (cx + s * w1, y1 - 8), (cx + s * w1 * 0.80, y1 + 14)]
        st = [np.array(L, float), np.array(R, float)]
        for k in range(1, n):                                                        # гирлянда хвоинок внутри
            y = top + (bot - top) * (k + 0.55) / n
            w = 90 + 270 * (k / n)
            st.append(np.array([(cx - w * 0.92, y - 26), (cx - w * 0.4, y + 20), (cx + w * 0.2, y + 16), (cx + w * 0.85, y - 30)], float))
        return st

    def glowmix(self, img, lay, heat, k=1.0, shade=0.0):
        """Слой нити → свет: красное тление (heat 0) … белый накал (heat 1)."""
        if not lay.any():
            return img
        q4 = cv2.resize(lay, (QW, QH), interpolation=cv2.INTER_AREA)
        g1 = cv2.GaussianBlur(q4, (0, 0), 1.6)
        g2 = cv2.GaussianBlur(q4.astype(np.float32), (0, 0), 7)
        if shade:
            m = np.clip(cv2.GaussianBlur(q4.astype(np.float32), (0, 0), 9) / 26, 0, 1) * shade
            img = cv2.multiply(img, cv2.cvtColor(cv2.resize(((1 - m) * 255).astype(np.uint8), (W, H)), cv2.COLOR_GRAY2BGR), scale=1 / 255)
        core = [lerp(a, b, heat) for a, b in zip((26, 96, 255), (176, 234, 255))]
        glow = [lerp(a, b, heat) for a, b in zip((6, 58, 235), (40, 140, 255))]
        G = np.clip(g1.astype(np.float32) * 1.5 * k + g2 * 2.4 * k, 0, 255)
        gl = cv2.resize(np.dstack([G * c / 255 for c in glow]).astype(np.uint8), (W, H))
        co = cv2.merge([cv2.convertScaleAbs(lay, alpha=c / 255) for c in core])
        return cv2.add(cv2.add(img, gl), co)

    # --- кадр
    def scene(self, n, t):
        T, c = self.T, self.clip
        u = t - self.D.d['clips'][n]['at'] if self.D.d['clips'].get(n, {}).get('at') is not None else 0
        F = self.FIRE
        if n == 'home1':                                                             # одно окно; гаснет; камера уходит в тёмное стекло
            q = ease_io(ramp(t, -0.5, T['out'] + 0.5)) * 0.58 + 0.42 * ease_io(ramp(t, T['out'] + 0.10, T['strike'] - T['out'] + 0.1))
            cam = (lerp(HX, 372, q), lerp(8, 250, q), lerp(HWD, 330, q))
            b = 0.92 + 0.35 * math.exp(-((t - T['glow'] - 0.25) / 0.35) ** 2)
            b *= 1 - 0.60 * math.exp(-((t - T['blink'] - 0.06) / 0.05) ** 2) - 0.40 * math.exp(-((t - T['blink'] - 0.26) / 0.04) ** 2)      # свет мигнул — скоро уйдёт
            b *= 1 - ease_io(ramp(t, T['out'], 0.16))
            return self.home(t, self.on1(t, b), cam, amb=lerp(1.26, 1.44, ramp(t, T['out'], 0.8)), snow=0.95)
        if n == 'match':
            m = c[n].at(u)
            k = ease(ramp(t, T['strike'], 0.35))
            bg = self.home(t, {}, (372, 250, 330), amb=1.15, snow=0.6, blur=7)
            bg = self.relight(bg, (0.95, 0.80, 0.70), [(520, 760, 420, 520, 1.5 * k * fl(t, 2), F)], 0.4)
            m = cv2.multiply(m, (1.0, 1.05, 1.1, 0))
            return self.halo(cv2.add(bg, m), 510, 820, 230, 0.34 * k * fl(t, 2))
        if n == 'room':
            i = grade(c[n].at(u), (1.10, 1.0, 1.02), 1.08, 0.88)
            z = lerp(1.22, 1.0, ease_io(ramp(t, T['candle'], 1.0)))
            i = self.zoom(i, z, 549, 573)
            q = ease(ramp(t, T['candle'], 0.8))
            i = self.relight(i, (0.92, 0.80, 0.72), [(549, 573, 200 + 330 * q, 230 + 420 * q, 0.75 * fl(t, 3), F)], 0.35)
            k = 1 - 0.5 * ramp(t, T['dim90'], 0.4)
            return cv2.convertScaleAbs(i, alpha=k) if k < 1 else i
        if n in ('clock', 'watch2'):
            return self.clock(t, n)
        if n == 'home2':                                                             # весь дом ждёт: свечи одна за другой
            q = ease_io(ramp(t, T['lampoff'], T['jar'] - T['lampoff'] - 0.3))
            cam = (lerp(330, HX, q), lerp(560, 6, q), lerp(560, HWD, q))
            return self.home(t, self.candles(t, T['whole'], T['jar'] - T['whole'] - 0.55), cam, amb=1.30, snow=0.85, spill=1.10)
        if n == 'jar':
            i = c[n].at(u)
            i = self.unlabel(i)
            i = grade(i, (1.05, 1.02, 1.12), 1.15, 1.0)
            k = ease(ramp(t, T['twig'], 0.35))
            i = self.relight(i, (1.12, 0.74, 0.50), [(190, 1300, 360, 470, (1.10 + 0.65 * k) * fl(t, 4), self.GOLD), (560, 850, 330, 420, 0.50 * k * fl(t, 4), self.GOLD)], 0.55)
            i = self.zoom(i, 1 + 0.10 * ease_io(ramp(t, T['twig'], 0.9)), 520, 760)
            return self.halo(i, 130, 1330, 170, (0.40 + 0.2 * k) * fl(t, 4))
        if n == 'ball':                                                              # огонь отражается в шаре — и мы идём в этот огонь
            i = grade(c[n].at(u), (0.80, 0.82, 0.92), 0.55, 1.75)
            i = self.relight(i, (1.05, 0.66, 0.44), [(300, 1420, 420, 560, 1.5 * fl(t, 5), self.GOLD), (480, 1080, 240, 240, 1.1 * fl(t, 5), self.GOLD)], 0.5)
            f = self.flame(t, 0.30)
            i = self.stick(i, f, 470, 1122, 0.38)
            i = self.stick(i, f, 622, 1040, 0.16)
            q = ramp(t, T['stove'] - 0.42, 0.50)
            z = 1 + 5.5 * ease_io(q) ** 2.2
            return self.zoom(i, z, 470, 1030) if z > 1.001 else i
        if n == 'stove':
            i = grade(c[n].at(u), (1.10, 0.98, 0.92), 0.98, 0.96)
            z = lerp(1.55, 1.0, ease(ramp(t, T['stove'], 0.55))) + 4.2 * ease_io(ramp(t, T['page'] - 0.30, 0.42)) ** 2
            i = self.zoom(i, z, 548, 950)
            return self.relight(i, (1.0, 0.92, 0.90), [(548, 950, 380, 420, 0.35 * fl(t, 6, 1.6), F)], 0.25)
        if n == 'page':
            i = c[n].at(u)
            i = self.unread(i)
            z = lerp(1.35, 1.0, ease(ramp(t, T['page'], 0.6)))
            return grade(self.zoom(i, z, 480, 820), (0.98, 0.90, 0.82), 1.02, 1.12)
        if n == 'table':
            i = grade(c[n].at(u), (1.05, 1.0, 1.05), 0.95, 1.0)
            o = ease_io(ramp(t, T['orange'], 0.9))                                    # апельсин вкатился — вокруг теплеет
            k = fl(t, 7)
            mk = ease_io(ramp(t, T['market'] - 0.15, 0.3)) * (1 - ease_io(ramp(t, T['orange'] - 0.05, 0.4)))
            i = cv2.convertScaleAbs(i, alpha=1 - 0.26 * mk) if mk > 0 else i
            i = self.relight(i, (0.98, 0.72, 0.54), [(470, 760, 380 + 220 * o, 460 + 260 * o, (1.10 + 0.42 * o) * k, F)], 0.75)
            return self.roll(i, t)
        if n == 'fil':
            v = t - T['fil']                                                        # сперва еле тлеет, потом разгорается
            i = grade(c[n].at(lerp(0.06, 0.70, ramp(v, 0.10, 0.65)) + 3.1 * ease_io(ramp(v, 0.60, 1.20))), (1.06, 1.0, 1.04), 1.02, 0.86, 3)
            i = self.zoom(i, lerp(1.30, 1.0, ease_io(ramp(t, T['fil'], 1.5))), 500, 960)
            b = ease_io(ramp(t, T['fil'] + 0.3, 1.4))
            i = cv2.add(i, self.blue(1.7 - 1.2 * b))
            return self.halo(i, 500, 940, 330, 0.06 + 0.40 * b, (46, 132, 255))
        if n == 'bulb':                                                              # тишина: нить остывает… и не гаснет
            return self.climax(t)
        if n == 'room2':
            i = grade(c[n].at(u), (1.22, 1.10, 0.94), 1.02, 0.72)
            q = ease(ramp(t, T['room'], 0.6))
            i = self.relight(i, (1.0, 1.0, 1.0), [(560, 200, 300 + 900 * q, 300 + 1200 * q, 0.75, self.LAMP)], 0.15)
            return self.zoom(i, lerp(1.16, 1.0, q), 700, 400)
        if n == 'home3':                                                             # «երկու ժամ»: дом загорается этаж за этажом
            q = ease_io(ramp(t, T['two'], 1.0))
            return self.home(t, self.allon(t, T['two'] + 0.02, 0.95, 5), (lerp(300, HX, q), lerp(150, 6, q), lerp(760, HWD, q)), amb=1.2, snow=0.6, warm=0.25 * q, spill=0.80)
        if n == 'city':
            return self.mapscene(t)
        if n == 'dawn':
            q = ease_io(ramp(t, T['dawn'], 0.95))
            a, b = grade(c[n].at(u), (0.52, 0.70, 1.12), 0.45, 0.95), grade(c[n].at(u), (1.28, 1.14, 0.96), 1.05, 0.78)
            i = cv2.addWeighted(a, 1 - q, b, q, 0)
            return self.halo(i, 480, 560, 420, 0.36 * q, (90, 170, 255))
        if n == 'piano':
            i = grade(c[n].at(u), (1.90, 1.56, 1.20), 0.98, 0.70, 3)
            return self.relight(self.zoom(i, 1 + 0.07 * ease_io(ramp(t, T['keys'], 0.6)), 500, 900), (1.0, 0.98, 0.95), [(420, 700, 420, 520, 0.42, self.LAMP)], 0.3)
        if n == 'glass':
            i = grade(c[n].at(u), (1.18, 1.06, 0.90), 1.02, 0.80)
            return i
        if n == 'clap':
            i = c[n].at(u)
            b_, g_, r_ = cv2.split(i)
            i = cv2.merge([cv2.min(b_, r_), cv2.min(g_, cv2.addWeighted(r_, 0.90, r_, 0, 0)), r_])      # зелень за спинами уходит в тёплое
            i = grade(i, (1.26, 1.02, 0.70), 0.72, 0.92)
            return self.relight(i, (0.98, 0.98, 1.0), [(560, 700, 420, 460, 0.35, self.LAMP)], 0.55)
        if n == 'dinner':
            return grade(c[n].at(u), (1.18, 1.10, 1.02), 0.98, 0.76)
        if n in ('now', 'now2'):
            return self.yerevan(t, n)
        if n == 'switch':
            q = ease(ramp(u, 0.50, 0.24))
            i = cv2.GaussianBlur(c[n].at(u), (0, 0), 1.2)
            i = cv2.addWeighted(grade(i, (1.9, 1.9, 1.75), 0.8, 0.74, 16), 1 - q, grade(i, (1.34, 1.20, 1.06), 0.95, 0.62, 8), q, 0)
            i = self.relight(i, (1.25 - 0.2 * q, 1.12, 1.05), [(-60, 300, 700, 700, 0.55 * q, self.LAMP)], 0.2)
            return self.zoom(i, 1 + 0.06 * ease(ramp(t, T['click'], 0.7)), 560, 1200)
        if n == 'home4':
            return self.last(t)
        raise KeyError(n)

    def blue(self, k):
        """Синий воздух комнаты: темнота никогда не чёрная."""
        g = np.clip(1 - np.hypot((XX - 820) / 1000, (YY - 300) / 1500), 0, 1) ** 1.2 * k
        return cv2.resize(np.dstack([g * 74, g * 40, g * 20]).astype(np.uint8), (W, H))

    def flame(self, t, k):
        """Маленькое живое пламя для отражений — настоящая спичка на чёрном."""
        return self.flm[int(t * 25) % len(self.flm)].astype(np.float32)

    def stick(self, img, f, x, y, s):
        z = cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        z = cv2.GaussianBlur(z, (0, 0), 1.2)
        h, w = z.shape[:2]
        x0, y0 = int(x - w / 2), int(y - h)
        r = img[y0:y0 + h, x0:x0 + w]
        r[:] = np.clip(r + z * 0.95, 0, 255).astype(np.uint8)
        return img

    def unlabel(self, i):
        """Надписи на чужих банках по бокам размыты: видно только вазу с веткой."""
        m = np.zeros((QH, QW), np.uint8)
        cv2.fillPoly(m, [np.int32([(0, 0), (150, 0), (146, 20), (120, 60), (0, 128)])], 255)       # гирлянда над полкой — только стена
        m = cv2.resize(cv2.GaussianBlur(m, (0, 0), 6), (W, H))[:560, :660, None].astype(np.float32) / 255
        q = cv2.resize(i[:560, :660], (66, 56), interpolation=cv2.INTER_AREA)
        q = cv2.morphologyEx(cv2.morphologyEx(q, cv2.MORPH_CLOSE, np.ones((13, 13), np.uint8)), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        q = cv2.resize(cv2.GaussianBlur(q, (0, 0), 3), (660, 560), interpolation=cv2.INTER_CUBIC)
        i = i.copy()
        i[:44] = i[44:88][::-1]
        i[:560, :660] = (i[:560, :660] * (1 - m) + q * m).astype(np.uint8)
        for x0, x1 in ((0, 370), (700, W)):
            r = i[1180:1640, x0:x1]
            b = cv2.resize(cv2.GaussianBlur(cv2.resize(r, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA), (0, 0), 4), (r.shape[1], r.shape[0]))
            m = np.ones(r.shape[:2], np.float32)
            m = cv2.GaussianBlur(cv2.copyMakeBorder(m[40:-40, (0 if x0 == 0 else 40):(-40 if x0 == 0 else None)], 40, 40, 0 if x0 == 0 else 40, 40 if x0 == 0 else 0, cv2.BORDER_CONSTANT, value=0), (0, 0), 14)[:, :, None]
            r[:] = (r * (1 - m) + b * m).astype(np.uint8)
        return i

    def unread(self, i):
        """Строчки на горящей странице не читаются: мелкие тёмные штрихи убраны, огонь остаётся резким."""
        cl = cv2.morphologyEx(i, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        b = cv2.GaussianBlur(cl, (0, 0), 5)
        g = cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY), (0, 0), 14).astype(np.float32)
        m = np.clip((g - 90) / 30, 0, 1) * np.clip((236 - g) / 20, 0, 1)
        m = cv2.GaussianBlur(m, (0, 0), 8)[:, :, None]
        return (i * (1 - m) + b * m).astype(np.uint8)

    def clock(self, t, n):
        """Часы под лампочкой. Первый раз лампа через «час» гаснет, второй — стрелка проходит ту же отметку."""
        T, c = self.T, self.clip
        if n == 'clock':
            u = lerp(1.05, 2.35, ease_io(ramp(t, T['clock'], T['lampoff'] - T['clock'])))
            on = ramp(t, T['lamp'], 0.22)
            off = ramp(t, T['lampoff'], 0.40)
            lamp = ease(on) * (1 - ease(ramp(off, 0, 0.6)))
            b = c['sbon'].at(t - T['lamp'] + 0.03) if t < T['lampoff'] else c['sboff'].at(0.18 + (t - T['lampoff']))
        else:
            u = lerp(1.35, 3.10, ease_io(ramp(t, T['watch2'], T['hush'] - T['watch2'] + 0.10)))
            lamp, b = 1.0 * fl(t, 9, 0.3), c['sbon'].at(1.2)
        w = c['watch'].at(u)
        w = grade(w, (1.06, 0.98, 0.90), 1.0, 0.92)
        bg = self.home(t, {}, (300, 560, 330), amb=1.25, snow=0.0, blur=9)
        w = self.relight(w, (0.52, 0.38, 0.28), [(620, 300, 560, 700, 1.05 * lamp, self.LAMP)], 0.0)
        o = cv2.max(self.relight(bg, (1, 0.9, 0.8), [(620, 120, 460, 560, 1.5 * lamp, self.FIRE)], 0.2), w)
        z = np.zeros_like(o)
        b = cv2.subtract(cv2.resize(b, (400, 450), interpolation=cv2.INTER_AREA), (12, 12, 12, 0))
        z[0:420, 450:850] = b[30:450]
        o = cv2.add(o, z)
        return self.halo(o, 650, 170, 230, 0.20 * lamp, (52, 140, 255))

    def roll(self, img, t):
        """Настоящий апельсин вкатывается снизу в круг света и останавливается у чашки."""
        T = self.T
        q = ramp(t, T['orange'], 1.05)
        if q <= 0:
            return img
        e = 1 - (1 - q) ** 2.3
        x, y = lerp(790, 745, e), lerp(2080, 962, e)
        s = lerp(1.42, 1.18, e)
        kf = e * (len(self.orange) - 1.001)
        k = int(kf)
        f = cv2.addWeighted(self.orange[k], 1 - kf + k, self.orange[k + 1], kf - k, 0)
        n = int(f.shape[0] * s)
        f = cv2.resize(f, (n, n), interpolation=cv2.INTER_LINEAR if s > 1 else cv2.INTER_AREA).astype(np.float32)
        # тень и тёплый отсвет на столе
        sh_ = 0.82 * np.exp(-(((XX - x - 34) / (n * 0.44)) ** 2 + ((YY - y - n * 0.30) / (n * 0.24)) ** 2) ** 1.4)
        m = cv2.resize(((1 - sh_) * 255).astype(np.uint8), (W, H))
        img = cv2.multiply(img, cv2.cvtColor(m, cv2.COLOR_GRAY2BGR), scale=1 / 255)
        img = self.halo(img, x - 20, y + 40, 250, 0.36 * e, (16, 92, 235))
        x0, y0 = int(x - n / 2), int(y - n / 2)
        ya, yb = max(0, -y0), min(n, H - y0)
        if yb > ya:
            r = img[y0 + ya:y0 + yb, x0:x0 + n]
            a = f[ya:yb, :, 3:] / 255
            r[:] = np.clip(r * (1 - a) + (f[ya:yb, :, :3] * [1.25, 1.0, 1.28] + [4, 8, 20]) * a, 0, 255).astype(np.uint8)
        return img

    def climax(self, t):
        T, c = self.T, self.clip
        if t < T['surge']:
            u = lerp(0.05, 0.62, ease(ramp(t, T['hush'] - 0.02, T['ember'] - T['hush'] + 0.06))) + 0.012 * math.sin(t * 31)
            i = c['bulboff'].at(u)
            i = cv2.convertScaleAbs(i, alpha=1.15 * fl(t, 3, 1.6))
        else:
            i = c['bulbon'].at(0.06 + (t - T['surge']) * 0.62)
        k = ease_io(ramp(t, T['surge'], T['full'] - T['surge'] + 0.25))
        i = self.zoom(i, lerp(1.16, 1.0, ease_io(ramp(t, T['surge'], 1.0))) if t > T['surge'] else lerp(1.24, 1.16, ease_io(ramp(t, T['hush'], 0.8))), 500, 780)
        bg = self.home(t, {}, (300, 560, 330), amb=1.95, snow=0.0, blur=9)
        bg = self.relight(bg, (1.0, 0.9, 0.8), [(500, 760, 500 + 500 * k, 560 + 700 * k, 1.9 * k, self.FIRE)], 0.3)
        o = cv2.add(bg, i)
        o = self.halo(o, 500, 760, 170 + 520 * k, 0.08 + 0.40 * k, (56, 146, 255))
        return o

    def mapscene(self, t, k=None):
        T = self.T
        base = np.empty((H, W, 3), np.uint8)
        base[:] = (74, 44, 24)
        base = cv2.add(base, self.blue(0.8))
        q = t - T['three']
        d = np.clip((q - 0.04 - self.cd * 0.062 - self.cw * 0.30) / 0.10, 0, 1)
        dg = np.clip(np.hypot(self.cp[:, 0] / 1.0, self.cp[:, 1] - 20) / 260 - 1.6, 0.10, 1)          # вокруг цифры город тише
        br = d * (0.80 + 0.20 * np.sin(self.cs + t * 4)) + 0.8 * np.exp(-((q - 0.12 - self.cd * 0.062 - self.cw * 0.30) / 0.09) ** 2)
        br = br * dg
        s = 760 / 3400 * lerp(1.18, 1.0, ease_io(ramp(t, T['three'], 1.0)))
        lay = self.map_layer(t, 500, 730, s * 0.93, br)
        g = ease_io(ramp(t, T['three'], 0.9))
        o = self.halo(base, 500, 760, 430, 0.72 * g, (34, 110, 235))
        return self.glowmix(o, lay, 0.80, 1.5)

    def yerevan(self, t, n):
        """Сегодняшний ночной Ереван: настоящие фото, отражения чуть дрожат."""
        T = self.T
        im = self.now[0 if n == 'now' else 1]
        if n == 'now':
            q = ease_io(ramp(t, T['now'], 1.5))
            x, y, w, water = lerp(800, 850, q), lerp(280, 440, q), lerp(1130, 1000, q), 1730
        else:
            q = ease_io(ramp(t, T['now2'], 0.9))
            x, y, w, water = lerp(1330, 1300, q), lerp(20, 60, q), lerp(1390, 1330, q), 1790
        s = W / w
        gx = x + XX / s
        gy = y + YY / s
        wv = np.clip((gy - water) / 160, 0, 1)
        gx2 = gx + wv * (3.2 * np.sin(gy / 9 + t * 5) + 2.0 * np.sin(gy / 23 - t * 3.4))
        o = cv2.remap(im, cv2.resize(gx2, (W, H)), cv2.resize(gy, (W, H)), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        o = grade(o, (1.12, 1.04, 0.98), 1.02, 0.74 if n == 'now' else 0.82, 6)
        return self.bloom(o, 0.30 * (1 + 0.06 * math.sin(t * 9)), 170)

    def last(self, t):
        """Тот же дом: горят все окна; потом свет расплывается в тёплые круги и нить складывается в девиз."""
        T = self.T
        q = ease_io(ramp(t, T['home'], T['sing2'] - T['home']))
        b = ease_io(ramp(t, T['gather'], 1.0))
        cam = (lerp(372, HX, q) - 0 * b, lerp(300, 6, q), lerp(520, HWD, q))
        on = self.allon(t, T['home'] + 0.05, T['all'] - T['home'], 1, 1.0, 1.05)
        o = self.home(t, on, cam, amb=lerp(1.25, 1.35, q) , snow=0.7, warm=0.35 + 0.35 * q, spill=lerp(0.75, 1.0, q))
        if b > 0:
            e = cv2.warpAffine(self.lights(on), np.array([[W / cam[2], 0, -cam[0] * W / cam[2]], [0, W / cam[2], -cam[1] * W / cam[2]]]), (W, H))
            r = int(3 + 15 * b)
            e4 = cv2.resize(e, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
            ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)).astype(np.float32)
            bk = cv2.filter2D(e4, cv2.CV_32F, ker / ker.sum() * (1 + 2.6 * b))
            bk = cv2.resize(np.clip(bk, 0, 255).astype(np.uint8), (W, H))
            sf = cv2.resize(cv2.GaussianBlur(cv2.resize(o, (QW, QH), interpolation=cv2.INTER_AREA), (0, 0), 0.5 + 6 * b), (W, H), interpolation=cv2.INTER_CUBIC)
            sf = self.relight(sf, (0.95, 0.95, 1.0), [(500, 800, 700, 900, 0.62 * b, self.LAMP)], 0.20)
            o2 = cv2.add(cv2.convertScaleAbs(sf, alpha=lerp(1, 0.70, b)), cv2.convertScaleAbs(bk, alpha=0.50))
            o = cv2.addWeighted(o, 1 - b, o2, b, 0)
            b_, g_, r_ = cv2.split(o)
            mx = cv2.max(r_, b_)
            hi = cv2.convertScaleAbs(cv2.subtract(mx, 150), alpha=1.6)                 # на самих окнах цвет не трогаем
            g_ = cv2.min(g_, cv2.add(cv2.convertScaleAbs(mx, alpha=lerp(1.0, 0.84, b), beta=4), hi))      # синяя стена + жёлтый свет не должны зеленеть
            o = self.snowfall(cv2.merge([b_, g_, r_]), t + 3, 0.55 * b)
        return o

    # --- порядок сцен; стык держит свет: огонь одной сцены стоит там же, где огонь следующей
    def cuts(self):
        T = self.T
        return [('home1', None, 0, 0), ('match', 'x', T['strike'], 0.16), ('room', 'fire', T['candle'], 0.30), ('clock', 'dim', T['clock'], 0.26),
                ('home2', 'dim', T['lampoff'] + 0.06, 0.30), ('jar', 'fire', T['jar'], 0.34), ('ball', 'x', T['ball'], 0.22), ('stove', 'fire', T['stove'], 0.24),
                ('page', 'fire', T['page'], 0.24), ('table', 'fire', T['table'], 0.34), ('fil', 'orange', T['fil'], 0.42), ('watch2', 'fire', T['watch2'], 0.26),
                ('bulb', 'x', T['hush'], 0.22), ('room2', 'white', T['room'], 0.34), ('home3', 'white', T['two'], 0.30), ('city', 'x', T['three'], 0.26),
                ('dawn', 'white', T['dawn'], 0.34), ('piano', 'white', T['piano'], 0.26), ('glass', 'cut', T['glass'], 0.10), ('clap', 'cut', T['clap'], 0.10),
                ('dinner', 'cut', T['sing'], 0.10), ('now', 'white', T['now'], 0.34), ('now2', 'x', T['now2'], 0.24), ('switch', 'dim', T['click'], 0.24),
                ('home4', 'white', T['home'], 0.40)]

    JOIN = {'room': (520, 700), 'jar': (300, 1000), 'stove': (500, 950), 'page': (500, 860), 'table': (470, 800), 'watch2': (520, 500), 'room2': (500, 760),
            'home3': (400, 700), 'dawn': (500, 620), 'piano': (500, 800), 'now': (500, 700), 'home4': (400, 620), 'fil': (610, 960)}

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
        if kind in ('x', 'cut'):
            return cv2.addWeighted(A, 1 - qe, B, qe, 0)
        if kind == 'dim':                                                            # свет уходит, в той же темноте проступает другое место
            a, b = 1 - ease_io(ramp(q, 0.10, 0.90)), ease_io(ramp(q, 0.0, 0.70))
            return cv2.add(cv2.convertScaleAbs(A, alpha=a), cv2.convertScaleAbs(B, alpha=b))
        x, y = self.JOIN[n]
        r = np.hypot(XX - x, (YY - y) * 0.86) / 1500
        k = np.clip((qe * 1.35 - r) / 0.30, 0, 1)                                    # новая сцена проступает от огня наружу
        mk = cv2.cvtColor(cv2.resize((k * 255).astype(np.uint8), (W, H)), cv2.COLOR_GRAY2BGR)
        o = cv2.add(cv2.multiply(A, cv2.bitwise_not(mk), scale=1 / 255), cv2.multiply(B, mk, scale=1 / 255))
        a = math.sin(math.pi * q)
        am, col, R = {'fire': (0.55, (34, 116, 255), 300), 'orange': (0.42, (10, 96, 250), 260), 'white': (0.80, (120, 196, 255), 520)}[kind]
        return self.halo(o, x, y, R, am * a, col)

    # --- нить поверх кадра
    def thread_pass(self, o, t):
        T = self.T
        L = np.zeros((H, W), np.uint8)

        def go(lay, heat, k=1.0, shade=0.0):
            nonlocal o, L
            o = self.glowmix(o, lay, heat, k, shade)
            L = np.zeros((H, W), np.uint8)

        if T['y90'] <= t < T['clock'] + 0.25:
            f = 1 - ease_io(ramp(t, T['dim90'], 0.55))
            self.n90.draw(L, t, ease_io(ramp(t, T['y90'], 0.95)), 0.95 * f, 0.9)
            go(L, 0.45, 1.5, 0.45)
        if T['one'] - 0.1 <= t < T['lampoff'] + 0.6:                                 # дуга одного часа вспыхивает и гаснет
            f = 1 - ease_io(ramp(t, T['lampoff'] - 0.02, 0.45))
            self.h1.draw(L, t, ease_io(ramp(t, T['one'], T['lampoff'] - T['one'] - 0.1)), f, 0.7)
            self.n1.draw(L, t, ease_io(ramp(t, T['one'] + 0.02, 0.62)), 0.95 * f, 0.8)
            go(L, lerp(0.10, 0.50, f), 1.5, 0.62)
        if T['tree'] <= t < T['twig'] + 0.5:                                         # ёлка, которой нет
            f = 1 - ease_io(ramp(t, T['nofir'] + 0.15, 0.75))
            fk = 1 - 0.55 * (math.sin(t * 47) > 0.2) * ramp(t, T['nofir'], 0.05) * (f > 0.1)
            self.fir.draw(L, t, ease_io(ramp(t, T['tree'], 0.95)), f * fk, 1.0)
            go(L, 0.25 * f + 0.12, 1.1)
        if T['market'] <= t < T['orange'] + 0.75:                                    # карта на столе: тлеют одна-две точки — где же апельсин?
            f = ease(ramp(t, T['market'], 0.3)) * (1 - ease_io(ramp(t, T['orange'] + 0.2, 0.5)))
            q = t - T['market']
            br = np.full(len(self.cp), 0.0)
            br[:] = 0.24 * np.clip(1 - np.hypot(*(self.cp - [0, 0]).T) / 1900 + 0.35, 0, 1)
            for (x, y), s in (((-520, 260), 0.12), ((430, -120), 0.48), ((60, 640), 0.84)):
                d = np.hypot(self.cp[:, 0] - x, self.cp[:, 1] - y)
                br += 1.6 * np.exp(-(d / 130) ** 2) * ease(ramp(q, s, 0.14)) * (1 - 0.75 * ramp(q, s + 0.34, 0.25)) * 1.3
            M = np.array([[0.235, -0.060, 500], [0.085, 0.185, 780]])                # лежит на столе в перспективе
            p = self.cp @ M[:, :2].T + M[:, 2]
            pi = np.int32(np.round(p * 16))
            for j in np.nonzero(br * f > 0.03)[0]:
                cv2.circle(L, (int(pi[j, 0]), int(pi[j, 1])), int((3.2 if self.cb[j] else 2.2) * 16), int(min(br[j] * f, 1) * 255), -1, cv2.LINE_AA, 4)
            go(L, 0.45, 1.6, 0.12)
        if T['watch2'] + 0.08 <= t < T['hush'] + 0.30:                               # та же дуга: дошла до отметки
            f = 1 - 0.8 * ease_io(ramp(t, T['hush'] - 0.05, 0.30))
            self.h1.draw(L, t, ease_io(ramp(t, T['watch2'] + 0.08, T['hush'] - T['watch2'] - 0.06)), f, 0.6)
            go(L, 0.55, 1.2, 0.35)
        if T['room'] + 0.15 <= t < T['dawn'] + 0.55:                                 # и пошла дальше, и не гаснет
            f = 1 - ease_io(ramp(t, T['dawn'] + 0.15, 0.40))
            for k, (a, d) in enumerate(((T['room'] + 0.15, 0.36), (T['two'] + 0.04, 0.55), (T['three'] + 0.04, 0.55), (T['dawn'] - 0.10, 0.55))):
                self.big[k].draw(L, t, ease_io(ramp(t, a, d)), f, 0.12)
            if t < T['three'] + 0.2:
                self.n2.draw(L, t, ease_io(ramp(t, T['two'] + 0.04, 0.42)), 1 - ease_io(ramp(t, T['three'] - 0.08, 0.24)), 0.12)
            else:
                self.n3.draw(L, t, ease_io(ramp(t, T['three'] + 0.06, 0.42)), 1 - ease_io(ramp(t, T['dawn'] - 0.02, 0.24)), 0.12)
            go(L, 0.92, 1.35, 0.55)
        if T['dawn'] <= t < T['piano'] + 0.30:
            self.nl.draw(L, t, ease_io(ramp(t, T['dawn'] + 0.02, 0.74)), 1 - ease_io(ramp(t, T['piano'] - 0.02, 0.28)), 0.08)
            go(L, 0.95, 1.2, 0.62)
        if t >= T['near']:                                                           # нить обводит окна, потом собирается в девиз
            q = ease_io(ramp(t, T['home'], T['sing2'] - T['home']))
            cam = (lerp(372, HX, q), lerp(300, 6, q), lerp(520, HWD, q))
            s = W / cam[2]
            names = ('a2', 'a3', 'b1', 'c2', 'a1', 'b3', 'd2', 'c4')
            if t < T['gather'] + 0.30:
                for k, (w, a) in enumerate(zip(names, np.linspace(T['near'], T['sing2'] + 0.35, 8))):
                    if t >= a:
                        Thread([(self.frames[w] - cam[:2]) * s], k, wire=3, hop=0).draw(L, t, ease_io(ramp(t, a, 0.50)), 1.0, 0.10)
                go(L, 0.92, 1.4, 0.12)
            elif t < T['site'] - 0.1:                                                    # нити окон слетаются и гнутся в буквы
                n = len(self.l1)
                for j, st in enumerate(self.l1):
                    q = ramp(t, T['gather'] + 0.30 + 0.95 * j / n, 1.05)
                    w0 = (self.frames[names[j % 8]] - cam[:2]) * s
                    if q <= 0:
                        if j < 8:
                            Thread([w0], j, wire=3, hop=0).draw(L, t, 1.0, 1.0, 0.10)
                        continue
                    if q >= 1:
                        Thread([st], 8 + j, wire=3, hop=0).draw(L, t, 1.0, 1.0, 0.06)
                        continue
                    b = spline(st, 6.0) if np.ptp(st[:, 0]) + np.ptp(st[:, 1]) > 14 else st[:1] + np.array([[0, 0], [4, 4], [8, 8]])
                    a0, b0 = w0[-1], b[0]
                    d1 = (b[min(3, len(b) - 1)] - b[0]) / (np.hypot(*(b[min(3, len(b) - 1)] - b[0])) + 1e-6)
                    L0 = np.hypot(*(b0 - a0)) * 0.55 + 60
                    u = np.linspace(0, 1, 26)[1:-1, None]
                    c1, c2 = a0 + [L0 * 0.8, -L0 * (0.25 + 0.12 * (j % 4))], b0 - d1 * L0          # плавная петля от окна к букве
                    bz = (1 - u) ** 3 * a0 + 3 * (1 - u) ** 2 * u * c1 + 3 * (1 - u) * u * u * c2 + u ** 3 * b0
                    P_ = np.vstack([w0, bz, b]) if j < 8 else np.vstack([w0[-1:], bz, b])
                    ln = np.r_[0, np.cumsum(np.hypot(*np.diff(P_, axis=0).T))]
                    lb = ln[-1] - ln[len(P_) - len(b)]
                    h0 = ln[len(w0) - 1] / ln[-1] if j < 8 else 0.0
                    hd, tl = lerp(h0, 1.0, ease_io(ramp(q, 0, 0.88))), (1 - lb / ln[-1]) * ease_io(ramp(q, 0.12, 0.88))
                    Thread([P_], 8 + j, wire=3, hop=0).draw(L, t, max(hd, tl + 0.01), 1.0, 0.10, tail=tl)
                go(L, 0.94, 1.35, 0.60)
            else:
                self.m1.draw(L, t, 1.0, 1.0, 0.06)
                for m, a, d in ((self.m3, T['site'], 0.75), (self.m4, T['ny'], 1.35)):
                    if t >= a:
                        m.draw(L, t, ease_io(ramp(t, a, d)), 1.0, 0.06)
                go(L, 0.96, 1.35, 0.62)
        return o

    # --- субтитры: цвет от света сцены
    def warmth(self, t):
        return ramp(t, self.T['surge'], 0.8)

    def sub_img(self, ci, wi):
        T = self.T
        s = self.chunks[ci]['toks'][0]['s']
        q = 1.0 if s >= T['surge'] - 0.3 else (0.55 if s < T['out'] else 0.0)
        base = tuple(int(lerp(a, b, q)) for a, b in zip((255, 224, 178), (255, 252, 244)))
        gold = tuple(int(lerp(a, b, q)) for a, b in zip((255, 168, 58), (255, 206, 92)))
        if (ci, wi) not in self.subc:
            words = [x['t'] for x in self.chunks[ci]['toks']]
            full = self.tw(' '.join(words))
            im = Image.new('RGBA', (int(full) + 100, 190), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            x, y = 50.0, 118
            for k, word in enumerate(words):
                for tx, f in self.runs(word + ' '):
                    d.text((x, y), tx, font=f, fill=(gold if k == wi else base) + (255,), anchor='ls')
                    x += f.getlength(tx)
            a = np.asarray(im).astype(np.float32) / 255
            if full > SUB_W:
                a = cv2.resize(a, None, fx=SUB_W / full, fy=SUB_W / full, interpolation=cv2.INTER_AREA)
            al = a[:, :, 3]
            sha = np.clip(cv2.GaussianBlur(al, (0, 0), 15) * 1.15 + cv2.GaussianBlur(al, (0, 0), 3.2) * 0.9, 0, 0.90)
            self.subc[ci, wi] = (a[:, :, 2::-1] * 255, al[:, :, None], sha[:, :, None])
        return self.subc[ci, wi]

    def film(self, o, t):
        """Старая плёнка: зерно и теплота, к концу чище."""
        k = lerp(0.40, 0.12, ease_io(ramp(t, self.T['surge'], 1.2)))
        f = int(t * 30)
        rs = np.random.RandomState(f)
        g = self.grain[f % 3]
        x, y = rs.randint(0, 64, 2)
        g = cv2.cvtColor(g[y:y + H, x:x + W], cv2.COLOR_GRAY2BGR)
        return cv2.addWeighted(o, 1.0, g, 0.42 * k, -128 * 0.42 * k)

    def frame(self, t, subs=True):
        o = self.world(t)
        o = self.thread_pass(o, t)
        o = self.film(o, t)
        return self.subs(o, t) if subs else o

    def cover(self, path):
        o = self.home(0.6, {'a2': (1.25, 0.8)}, (HX, 6, HWD), amb=1.18, snow=0.9, spill=1.5)
        o = self.film(o, 0.5)
        im = Image.fromarray(cv2.cvtColor(o, cv2.COLOR_BGR2RGB)).convert('RGBA')
        for txt, y, fit in (('Ամենալուսավոր', 1040, 760), ('գիշերը', 1180, 760)):
            sz = 140
            f = ImageFont.truetype(str(ROOT / self.D.d['font_arm']), sz)
            while f.getlength(txt) > fit:
                sz -= 2
                f = ImageFont.truetype(str(ROOT / self.D.d['font_arm']), sz)
            lay = Image.new('RGBA', im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((CX, y), txt, font=f, fill=(255, 216, 128, 255), anchor='ms')
            a = np.asarray(lay)[:, :, 3].astype(np.float32) / 255
            sha = np.clip(cv2.GaussianBlur(a, (0, 0), 26) * 1.3 + cv2.GaussianBlur(a, (0, 0), 6) * 0.9, 0, 0.9)
            base = np.asarray(im.convert('RGB')).astype(np.float32) * (1 - sha[:, :, None])
            base += cv2.GaussianBlur(a, (0, 0), 30)[:, :, None] * np.array([90, 44, 8])
            im = Image.alpha_composite(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert('RGBA'), lay)
        im.convert('RGB').save(path, quality=93)


# ------------------------------------------------------------------ звук: пианино, огонь, часы и лампа собраны здесь же
SR = 48000


def bp(x, lo, hi, n=2):
    from scipy.signal import butter, sosfilt
    if lo and hi:
        return sosfilt(butter(n, [lo, hi], 'band', fs=SR, output='sos'), x, axis=0)
    return sosfilt(butter(n, lo or hi, 'high' if lo else 'low', fs=SR, output='sos'), x, axis=0)


def key(m, vel, dur, rs):
    """Одна нота войлочного пианино: обертоны чуть расстроены, гаснут каждый по-своему, слышен мягкий молоточек."""
    f = 440 * 2 ** ((m - 69) / 12)
    n = int((dur + 0.5) * SR)
    t = np.arange(n) / SR
    o = np.zeros((n, 2))
    pan = np.clip((m - 60) / 60, -0.35, 0.35)
    for k in range(1, 15):
        fk = k * f * math.sqrt(1 + 3.6e-4 * k * k)
        if fk > 5200:
            break
        a = vel * math.exp(-k * (0.62 - 0.26 * vel)) * (0.35 + abs(math.sin(k * math.pi / 7.6)))
        ts = 2.6 * (220 / f) ** 0.45 / (1 + 0.22 * k)
        for d, c in ((-0.28, 0), (0.31, 1)):
            w = np.sin(2 * math.pi * fk * 2 ** (d / 1200) * t + rs.uniform(0, 6.28)) * a * (0.45 * np.exp(-t / (ts * 0.22)) + 0.55 * np.exp(-t / ts))
            o[:, c] += w * 0.75
            o[:, 1 - c] += w * 0.45
    th = bp(rs.normal(0, 1, n) * np.exp(-t / 0.018), 90, 420) * 0.22 * vel
    o += th[:, None]
    o[:, 0] *= 1 - pan
    o[:, 1] *= 1 + pan
    o *= np.clip(t / 0.005, 0, 1)[:, None]
    e = np.clip((dur + 0.5 - t) / 0.5, 0, 1)[:, None]
    return o * e


def piano(T, n, rs):
    """Темнота: редкие одинокие ноты. Тишина. После «չի անջատվում» пианино оживает — ноты стоят на стыках сцен."""
    out = np.zeros((n, 2))
    ev = []

    def p(t, ms, v, d=2.6, roll=0.0):
        for i, m in enumerate(ms if isinstance(ms, (list, tuple)) else [ms]):
            ev.append((t + i * roll, m, v * (1 - 0.06 * i), d))
    # редко и тихо: ля минор, каждая нота — у своего света
    for t, m, v in ((0.25, 69, .34), (1.45, 76, .28), (2.55, 72, .26), (T['out'] + 0.12, 57, .34), (T['strike'] + 0.45, 64, .26), (T['candle'] + 0.15, 71, .30), (T['candle'] + 0.95, 72, .26),
                    (T['clock'] + 0.05, 69, .30), (T['lampoff'] + 0.08, 53, .34), (T['whole'] + 0.45, 65, .24), (T['whole'] + 1.10, 69, .26), (T['whole'] + 1.65, 72, .24),
                    (T['tree'], 76, .30), (T['nofir'] + 0.1, 74, .24), (T['twig'] + 0.1, 72, .30), (T['ball'] + 0.1, 79, .22), (T['stove'] + 0.05, 48, .36), (T['stove'] + 0.60, 67, .24),
                    (T['page'] + 0.25, 64, .26), (T['table'] + 0.1, 57, .34), (T['table'] + 0.75, 69, .26), (T['market'] + 0.1, 71, .24), (T['market'] + 0.7, 74, .22), (T['orange'] + 0.55, [60, 76], .32),
                    (T['fil'] + 0.25, 53, .32), (T['fil'] + 0.80, 69, .26), (T['new'] + 0.35, 72, .30), (T['watch2'] + 0.1, 55, .32), (T['pass_'] + 0.05, 74, .26)):
        p(t, m, v, 3.2)
    # свет не погас: рассыпанный аккорд и живые, тёплые шаги, чуть ускоряясь
    p(T['surge'] + 0.02, [36, 48, 55, 60, 64, 67, 72, 76], .88, 3.4, 0.050)
    A = [(T['two'], 2, 'C', (76, 79, 76, 74)), (T['three'], 2, 'F', (77, 81, 77, 76)), (T['dawn'], 3, 'G', (74, 79, 83, 79, 77, 74)), (T['piano'], 3, 'C', (76, 79, 84, 83, 79, 76)),
         (T['glass'], 2, 'Am', (81, 84, 81, 79)), (T['clap'], 1, 'F', (77, 81)), (T['sing'], 2, 'G', (83, 79, 77, 74)), (T['now'], 0, 'C', ())]
    CH = {'C': (36, 52, 55, 60), 'F': (41, 53, 57, 60), 'G': (43, 50, 55, 59), 'Am': (45, 52, 57, 60), 'Dm': (38, 53, 57, 62)}
    for (t, k, c, mel), nx in zip(A, A[1:]):
        b = (nx[0] - t) / k
        p(t, CH[c][0], .56, 1.6)
        p(t, CH[c][0] + 12, .40, 1.4)
        for j in range(k):
            p(t + b * (j + 0.5), CH[c][1:], .30, 0.8, 0.008)
        for j, m in enumerate(mel):
            p(t + b * j * k / len(mel), m, .60 if j % 2 == 0 else .46, 1.4)
    # сегодня: тот же аккорд, рассеянно
    p(T['now'], [36, 48, 55, 60, 64], .46, 3.0, 0.03)
    p(T['now'] + 0.95, 79, .30)
    p(T['now2'] + 0.35, 76, .28)
    p(T['click'] + 0.55, [53, 57, 64], .30, 2.4, 0.02)
    p(T['lit'] + 0.25, 72, .26)
    # дом: тема возвращается целиком и собирается в последний аккорд
    b, t0 = 0.50, T['home'] + 0.02
    F = [('Am', (76, 0, 72, 76, 81, 79)), ('F', (77, 0, 76, 72, 69, 72)), ('C', (76, 0, 79, 84, 83, 79)), ('G', (74, 0, 79, 77, 76, 74)),
         ('Am', (72, 76, 81, 84, 83, 81)), ('F', (81, 0, 79, 77, 76, 77)), ('G', (79, 0, 74, 77, 76, 74))]
    for i, (c, mel) in enumerate(F):
        t = t0 + i * 3 * b * 0.92
        v = 1.0 if t > T['gather'] - 0.3 else 0.85
        p(t, CH[c][0], .50 * v, 2.0)
        p(t, CH[c][0] + 12, .34 * v, 1.6)
        for j in (1, 2):
            p(t + b * 0.92 * j, CH[c][1:], .28 * v, 1.0, 0.010)
        for j, m in enumerate(mel):
            if m:
                p(t + b * 0.92 * j / 2, m, (.56 if j % 2 == 0 else .42) * v, 1.7)
    e = t0 + len(F) * 3 * b * 0.92
    p(e, [36, 48, 55, 60, 64, 67, 72, 76, 84], .56, 5.0, 0.045)
    for t, m, v, d in ev:
        x = key(m, v, d, rs)
        i = int(max(t, 0) * SR)
        k = min(len(x), n - i)
        if k > 0:
            out[i:i + k] += x[:k]
    from scipy.signal import fftconvolve
    m = int(1.9 * SR)
    ir = rs.normal(0, 1, (m, 2)) * np.exp(-np.arange(m) / SR / 0.42)[:, None]
    ir = bp(ir, 160, 3200)
    ir /= np.sqrt((ir ** 2).sum(0))
    wet = np.stack([fftconvolve(out[:, c], ir[:, c])[:n] for c in (0, 1)], 1)
    return bp(out + 0.42 * np.roll(wet, int(0.014 * SR), 0), None, 5200)


def sound(D, V, out):
    T, n = V.T, int(D.dur * SR) + SR
    rs = np.random.RandomState(5)
    tt = np.arange(n) / SR
    fx, ev = np.zeros((n, 2)), []

    def load(p):
        r = subprocess.run([FF, '-v', 'error', '-i', str(p), '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True)
        return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)

    def put(x, at, db, fin=0.01, fout=0.10, fc=None, nm=''):
        x = np.array(x if x.ndim == 2 else np.stack([x, x], 1))
        if fc:
            x = bp(x, None, fc)
        a, b = max(1, min(int(fin * SR), len(x))), max(1, min(int(fout * SR), len(x)))
        x[:a] *= np.linspace(0, 1, a)[:, None]
        x[-b:] *= np.linspace(1, 0, b)[:, None]
        g = 10 ** (db / 20) / max(np.sqrt((x ** 2).mean()) * 2.2, np.abs(x).max() * 0.55, 1e-6)
        i = int(max(at, 0) * SR)
        k = min(len(x), n - i)
        fx[i:i + k] += x[:k] * g
        ev.append([nm, round(at, 2), db])

    def f(name, at, db, dur=None, fc=None, fin=0.01, fout=0.12):
        x = load(ROOT / f'content/sfx/{name}.mp3')
        if dur and len(x) < dur * SR:
            h = int(0.4 * SR)
            r = np.linspace(0, 1, h)[:, None]
            y = x
            while len(y) < dur * SR:
                y = np.vstack([y[:-h], y[-h:] * (1 - r) + x[:h] * r, x[h:]])
            x = y
        put(x[:int(dur * SR)] if dur else x, at, db, fin, fout, fc, name)

    def noise(d):
        return rs.normal(0, 1, (int(d * SR), 2))

    def crackle(d, rate, lo=350, hi=1900):
        """Треск огня: редкие глухие щелчки разной силы над тихим гулом тяги."""
        k = int(d * SR)
        x = np.zeros((k, 2))
        for _ in range(rs.poisson(rate * d)):
            m = int(rs.uniform(0.004, 0.022) * SR)
            q = np.arange(m) / SR
            c = np.sin(2 * math.pi * rs.uniform(lo, hi) * q + rs.uniform(0, 6)) * np.exp(-q / rs.uniform(0.0012, 0.005)) + rs.normal(0, 0.35, m) * np.exp(-q / 0.002)
            i = rs.randint(0, k - m)
            g = min(rs.lognormal(-1.1, 0.75), 1.6)
            pn = rs.uniform(0.35, 0.65)
            x[i:i + m] += c[:, None] * g * [1 - pn, pn] * 2
        w = bp(noise(d), 60, 320) * (0.10 + 0.05 * np.sin(np.arange(k) / SR * 7.1) + 0.04 * np.sin(np.arange(k) / SR * 2.3))[:, None]
        return bp(x, None, 2600) + w

    def tick(hi):
        q = np.arange(int(0.05 * SR)) / SR
        return np.sin(2 * math.pi * (1180 if hi else 920) * q) * np.exp(-q / 0.005) + 0.6 * np.sin(2 * math.pi * 410 * q) * np.exp(-q / 0.010)

    def hum(d):
        q = np.arange(int(d * SR)) / SR
        return (np.sin(2 * math.pi * 100 * q) + 0.45 * np.sin(2 * math.pi * 200 * q + 1) + 0.16 * np.sin(2 * math.pi * 300 * q)) * (1 + 0.10 * np.sin(2 * math.pi * 5.3 * q))

    # воздух сцен
    f('amb_night-1', 0, -31, T['strike'] + 0.4, 1100, 0.05, 0.5)
    f('snow_steps-1', 0.35, -33, None, 1400)
    f('amb_night-1', T['lampoff'], -31, T['jar'] - T['lampoff'] + 0.3, 1100, 0.25, 0.4)
    f('amb_room-1', T['candle'], -40, T['hush'] - T['candle'], 1500, 0.3, 0.1)
    f('amb_night-1', T['two'], -35, T['dawn'] - T['two'] + 0.3, 1100, 0.3, 0.4)
    f('amb_night-1', T['now'], -31, T['click'] - T['now'] + 0.2, 900, 0.2, 0.3)
    f('amb_night-1', T['home'], -33, D.dur - T['home'] - 0.3, 1100, 0.4, 0.8)
    # лампа в окне гаснет; спичка; огонь
    put(hum(T['out']), 0, -39, 0.2, 0.03, 700, 'hum')
    f('eleven/light_off_buzz-1', T['blink'], -36, None, 1100)
    f('light_click-1', T['out'] - 0.02, -26, None, 1800)
    d = np.arange(int(0.16 * SR)) / SR
    put(bp(noise(0.16), 700, 2400) * ((d / 0.16) ** 1.4)[:, None], T['strike'] + 0.02, -24, 0.02, 0.03, 2400, 'strike')
    d = np.arange(int(1.1 * SR)) / SR
    put(bp(noise(1.1), 140, 1500) * (np.exp(-d / 0.24) * (1 + 0.35 * np.sin(d * 58)))[:, None], T['strike'] + 0.17, -21, 0.03, 0.3, 1700, 'flare')
    put(crackle(T['clock'] - T['strike'], 5), T['strike'] + 0.3, -36, 0.2, 0.3, 1800, 'wick')
    # часы и лампа: тик-так ровный, лампа гудит, гаснет
    for k in range(3):
        put(tick(k % 2), T['clock'] + 0.10 + 0.50 * k, -29, 0.001, 0.02, 1700, 'tick')
    f('light_click-1', T['lamp'] - 0.02, -27, None, 1800)
    put(hum(T['lampoff'] - T['lamp']), T['lamp'], -31, 0.08, 0.06, 700, 'hum')
    f('eleven/light_off_buzz-1', T['lampoff'] - 0.05, -27, None, 1300)
    for k in range(17):
        put(bp(noise(0.05), 200, 900), T['whole'] + (T['jar'] - T['whole'] - 0.55) * k / 17, -39, 0.004, 0.04, 900, 'candle')
    # ветка, шар, печка, страница
    put(crackle(T['stove'] - T['jar'] + 0.2, 4), T['jar'], -37, 0.3, 0.3, 1700, 'wick')
    f('eleven/glass_ting-1', T['ball'] + 0.10, -34, None, 2200)
    put(crackle(T['table'] - T['stove'] + 0.3, 17), T['stove'], -23, 0.15, 0.4, 2300, 'stove')
    put(bp(noise(1.5), 90, 700) * (0.6 + 0.4 * np.sin(np.arange(int(1.5 * SR)) / SR * 9))[:, None], T['page'] + 0.05, -29, 0.4, 0.5, 800, 'flames')
    # стол, апельсин
    put(crackle(T['fil'] - T['table'], 5), T['table'], -36, 0.3, 0.3, 1700, 'wick')
    f('cafe_cup-1', T['hands'] - 0.05, -31, None, 2200)
    f('soft/soft_glow-1', T['market'] + 0.05, -34, None, 1500)
    d = np.arange(int(1.05 * SR)) / SR
    put(bp(noise(1.05), 70, 420) * ((1 - d / 1.05) ** 0.8 * (0.65 + 0.35 * np.sin(2 * math.pi * 7 * d * (1 - 0.3 * d))))[:, None], T['orange'], -24, 0.05, 0.1, 520, 'roll')
    # лампочка: гудит, часы, стихает… и не гаснет
    put(hum(T['watch2'] - T['fil']), T['fil'] + 0.1, -35, 0.9, 0.1, 700, 'hum')
    for k in range(3):
        put(tick(k % 2), T['watch2'] + 0.08 + 0.34 * k, -28, 0.001, 0.02, 1700, 'tick')
    f('eleven/light_off_buzz-1', T['hush'] - 0.02, -31, None, 1100)
    put(hum(T['two'] - T['surge']), T['surge'], -27, 0.10, 0.4, 800, 'hum')
    f('soft_bloom-1', T['surge'] - 0.02, -24, None, 2200)
    # праздник
    f('eleven/glass_ting-1', T['glass'] + 0.42, -28, None, 2600)
    for k, a in enumerate((0.02, 0.27, 0.52, 0.78, 1.04)):
        q = np.arange(int(0.11 * SR)) / SR
        for _ in range(4):
            put(bp(noise(0.11), 420, 1500) * np.exp(-q / 0.016)[:, None], T['clap'] + a + rs.uniform(0, 0.022), -31, 0.002, 0.04, 1800, 'clap')
    # выключатель, дом, девиз
    f('light_click-1', T['click'] + 0.50, -23, None, 2200)
    for k in range(12):
        put(bp(noise(0.05), 180, 800), T['home'] + 0.1 + (T['all'] - T['home']) * k / 12, -39, 0.004, 0.04, 900, 'window')
    f('soft/soft_dreamy-1', T['gather'] + 0.2, -33, None, 1800)
    mu = piano(T, n, rs)
    # тишина перед «չի անջատվում»: всё смолкает, остаётся голос
    q = 1 - 0.97 * np.clip(np.minimum((tt - T['hush'] + 0.02) / 0.16, (T['surge'] - 0.01 - tt) / 0.03), 0, 1)
    fx *= (0.10 + 0.90 * q)[:, None]
    mu *= q[:, None]
    vo = load(ROOT / D.d['voice']['file'])
    m = min(n, len(vo))
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    e = np.abs(vo[:m]).max(1)
    talk = np.zeros(n)
    talk[:m] = np.clip(uniform_filter1d(maximum_filter1d(e, int(0.14 * SR)), int(0.12 * SR)) / 0.10, 0, 1)
    on = talk > 0.5
    vr = np.sqrt((vo[on[:len(vo)]][:m] ** 2).mean())
    a, b = tt < T['hush'], tt > T['surge']
    lev = np.where(tt < T['surge'], 10 ** (-19.5 / 20), 10 ** (-17 / 20))                # музыка ниже голоса на 17–20 дБ
    for z in (a, b):
        z &= on
    ra, rb = np.sqrt((mu[a] ** 2).mean()), np.sqrt((mu[b] ** 2).mean())
    g = np.where(tt < T['surge'], lev * vr / ra, lev * vr / rb) / 0.80
    k = np.clip((tt - D.voice_end) / 0.9, 0, 1)
    g = g * (1 - 0.30 * talk) * (1 + 0.45 * (1 - talk) * (1 - k)) * (1 + 1.9 * k)         # в паузах чуть выше, после голоса выходит вперёд
    mu = mu * uniform_filter1d(g, int(0.05 * SR))[:, None]
    fx *= (1 - 0.35 * talk)[:, None]
    mix = fx + mu
    mix[:m] += vo[:m]
    mix = mix[:int(D.dur * SR)]
    h = int(0.6 * SR)
    mix[-h:] *= np.linspace(1, 0, h)[:, None]
    raw = out.with_suffix('.raw.wav')
    subprocess.run([FF, '-y', '-v', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-c:a', 'pcm_f32le', str(raw)], input=mix.astype(np.float32).tobytes(), check=True)
    gain = D.d['target_lufs'] - v1.measure_lufs(raw)
    for _ in range(4):
        sh([FF, '-y', '-v', 'error', '-i', str(raw), '-af', f'volume={gain:.2f}dB,alimiter=limit=0.87:attack=5:release=60:level=0', '-ar', str(SR), str(out)])
        fix = D.d['target_lufs'] - v1.measure_lufs(out)
        if abs(fix) < 0.15:
            break
        gain += fix
    db = lambda x, w: round(20 * math.log10(vr / (np.sqrt((x[w[:len(x)]] ** 2).mean()) + 1e-9)), 1)      # noqa: E731
    return {'lufs': v1.measure_lufs(out), 'gain': round(gain, 2), 'voice_over_rest_db': db(fx + mu, on), 'voice_over_music_db': {'темнота': db(mu, a), 'свет': db(mu, b)},
            'voice_over_fx_db': db(fx, on), 'events': ev}


def check(D, V):
    """Общие проверки — vitrina2.check; рамки надписей и события берутся из этого ролика."""
    V.f5, V.f37, V.m2, V.m3 = V.n90, V.n1, V.nl, V.m4
    return v2.check(D, V)


def light(D, V, ref):
    """Средняя яркость тёмной половины против первых 10 секунд «Детского мира» v2: темнее не больше чем на треть."""
    def mean(i):
        return float(cv2.cvtColor(cv2.resize(i, (270, 480), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).mean())
    c = cv2.VideoCapture(str(ref))
    r = []
    for k in range(20):
        c.set(cv2.CAP_PROP_POS_MSEC, k * 500)
        r.append(mean(c.read()[1]))
    r = sum(r) / len(r)
    a = [(round(t, 2), round(mean(V.frame(t)), 1)) for t in np.arange(0.25, D.dur, 0.75).tolist()]
    print('Детский мир v2, первые 10 с:', round(r, 1), '→ нижняя граница', round(r * 2 / 3, 1))
    print('темнее границы:', [x for x in a if x[1] < r * 2 / 3])
    print(a)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['prep', 'stills', 'render', 'mux', 'cover', 'check', 'subs', 'sheet', 'light'])
    ap.add_argument('desc')
    ap.add_argument('arg', nargs='?')
    ap.add_argument('--to', type=float)
    ap.add_argument('--from', dest='frm', type=float, default=0.0)
    ap.add_argument('--procs', type=int, default=2)
    ap.add_argument('--only', help='перерисовать только эти секунды (5.4-7.2,23-25) и собрать заново')
    ap.add_argument('--out')
    a = ap.parse_args()
    D = Desc(a.desc)
    D.rep.mkdir(parents=True, exist_ok=True)
    if a.cmd == 'prep':
        return prep(D, a.arg.split(',') if a.arg else None)
    V = Svet(D)
    if a.cmd == 'stills':
        od = Path(a.out) if a.out else D.rep / 'stills'
        od.mkdir(parents=True, exist_ok=True)
        for t in [float(x) for x in a.arg.split(',')]:
            cv2.imwrite(str(od / f't{t:05.2f}.jpg'), V.frame(t), [1, 92])
    elif a.cmd in ('render', 'mux'):
        v2.Vit2, v2.sound = Svet, sound                                              # сборка и рендер частями — из vitrina2
        if a.cmd == 'render' and a.only:
            from multiprocessing import Pool
            pd, b = D.rep / 'parts', int(round(D.dur * FPS))
            k = max(1, math.ceil(b / 120))
            bd = [round(b * j / k) for j in range(k + 1)]
            sp = [tuple(float(x) * FPS for x in z.split('-')) for z in a.only.split(',')]
            jobs = [(str(D.path), bd[j], bd[j + 1], str(pd / f'p{j:03d}.mp4'), 14) for j in range(k) if any(x < bd[j + 1] and y > bd[j] for x, y in sp)]
            with Pool(a.procs) as p:
                p.map(v2.part, jobs, chunksize=1)
            sh([FF, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(pd / 'list.txt'), '-c', 'copy', str(D.rep / 'master.mp4')])
            v2.mux(D, D.rep / 'master.mp4', a.out)
        elif a.cmd == 'render':
            v2.render(D, a.to, a.procs, a.frm, a.out)
        else:
            v2.mux(D, D.rep / 'master.mp4', a.out)
    elif a.cmd == 'check':
        sys.exit(1 if check(D, V) else 0)
    elif a.cmd == 'light':
        light(D, V, a.arg or ROOT / 'content/out/detskiy-2.mp4')
    elif a.cmd == 'sheet':
        v1.sheet(ROOT / D.d['out'], ROOT / D.d['out'].replace('.mp4', '-sheet.jpg'))
    elif a.cmd == 'cover':
        V.cover(ROOT / D.d['cover'])
    elif a.cmd == 'subs':
        for c in V.chunks:
            print(f"{c['s']:6.2f}–{c['e']:6.2f}  " + ' '.join(x['t'] for x in c['toks']))
        print('subsVsVoice:', v1.subs_vs_voice(D) or 'ok')
        print(json.dumps({k: round(x, 2) for k, x in V.T.items()}, ensure_ascii=False))


if __name__ == '__main__':
    main()
