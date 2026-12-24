#!/usr/bin/env python3
"""«Одна линия» (kafe-15): перо, буквы одним росчерком, слежение за предметом.

- strokes()/word(): осевая линия глифа (скелет → граф → путь с возвратами) — слово пишет то же перо, что и рисунок;
- track(): куда уехал предмет съёмки относительно опорного кадра (LK + подобие);
- Path: весь ролик — одна цепочка отрезков; у линии есть голова и хвост, видно то, что между ними.
"""
import math
import os

import cv2
import networkx as nx
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import splev, splprep
from scipy.ndimage import gaussian_filter1d
from skimage.morphology import skeletonize

EM = 360
N8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
_st = {}



def _contract(g):
    key = [n for n in g if g.degree(n) != 2] or [min(g, key=lambda n: (n[1], -n[0]))]
    M, ks, seen = nx.MultiGraph(), set(key), set()
    M.add_nodes_from(key)
    for s in key:
        for nb in list(g[s]):
            if (s, nb) in seen:
                continue
            path = [s, nb]
            while path[-1] not in ks:
                path.append([q for q in g[path[-1]] if q != path[-2]][0])
            seen.add((s, nb))
            seen.add((path[-1], path[-2]))
            M.add_edge(s, path[-1], path=path)
    return M


def strokes(ch, fonts):
    """Буква → [ломаная одним росчерком], шаг. Координаты в долях кегля от базовой линии."""
    k = (ch, fonts)
    if k in _st:
        return _st[k]
    fp = fonts[0] if 0x530 <= ord(ch) <= 0x58F else fonts[1]      # армянские буквы; цифры и ° — во втором файле
    ft = ImageFont.truetype(fp, EM)
    adv, pad, base = ft.getlength(ch), 80, int(EM * 1.15)
    im = Image.new('L', (int(adv) + 2 * pad, int(EM * 1.6)), 0)
    ImageDraw.Draw(im).text((pad, base), ch, font=ft, fill=255, anchor='ls')
    a = np.asarray(im) > 128
    if not a.any():
        _st[k] = ([], adv / EM)
        return _st[k]
    hw = np.median(cv2.distanceTransform(a.astype(np.uint8), cv2.DIST_L2, 5)[skeletonize(a)])
    pts = set(map(tuple, np.argwhere(skeletonize(cv2.GaussianBlur(a.astype(np.float32), (0, 0), 4) > .5))))
    G = nx.Graph()
    G.add_nodes_from(pts)
    for p in pts:
        for d in N8:
            q = (p[0] + d[0], p[1] + d[1])
            if q in pts and not (d[0] and d[1] and ((q[0], p[1]) in pts or (p[0], q[1]) in pts)):
                G.add_edge(p, q)
    out = []
    for comp in nx.connected_components(G):
        g = G.subgraph(comp).copy()
        if len(g) < 12:
            c = np.mean([[p[1], p[0]] for p in g], 0)
            out.append(c + np.array([[-3, 0], [0, 2], [3, 0]], float))
            continue
        M = _contract(g)
        for _ in range(4):                               # усики короче толщины штриха — прочь
            cut = [q['path'] for u, v, q in M.edges(data=True) if len(q['path']) < hw * 1.15 and (M.degree(u) == 1) != (M.degree(v) == 1)]
            if not cut:
                break
            for path in cut:
                e = path if g.degree(path[0]) == 1 else path[::-1]
                g.remove_nodes_from(e[:-1])
            M = _contract(g)
        odd = [n for n in M if M.degree(n) % 2]
        E = nx.MultiGraph(M)
        wt = lambda a_, b_, D: min(len(x['path']) for x in D.values())
        if odd:
            start = min(odd, key=lambda n: n[1] - 0.35 * n[0])
            rest = [n for n in odd if n != start]
            rest.remove(max(rest, key=lambda n: n[1] + 0.35 * n[0]))
            while rest:                                  # остальное — вернуться по уже нарисованному
                u = rest.pop(0)
                d = nx.single_source_dijkstra(M, u, weight=wt)
                v = min(rest, key=lambda n: d[0].get(n, 1e9))
                rest.remove(v)
                for x, y in zip(d[1][v][:-1], d[1][v][1:]):
                    E.add_edge(x, y, path=min(M[x][y].values(), key=lambda q: len(q['path']))['path'])
            it = nx.eulerian_path(E, source=start, keys=True)
        else:
            it = nx.eulerian_circuit(E, source=min(M, key=lambda n: n[1]), keys=True)
        line = []
        for u, v, kk in it:
            p = E[u][v][kk]['path']
            p = p if p[0] == u else p[::-1]
            line += p if not line else p[1:]
        L = np.array([[p[1], p[0]] for p in line], float)
        out.append(np.stack([gaussian_filter1d(L[:, i], 5, mode='nearest') for i in (0, 1)], 1))
    res = sorted([(L - [pad, base]) / EM for L in out], key=lambda L: L[:, 0].min())
    _st[k] = (res, adv / EM)
    return _st[k]


def text_width(s, fonts, size, track=0.0):
    return sum(strokes(c, fonts)[1] * size + track * size for c in s) - track * size


def text(s, fonts, size, x, y, track=0.0, bend=None):
    """Слово → (точки, относительная толщина): буквы полной толщиной, между ними перо в воздухе."""
    P, V = [], []
    for ch in s:
        st, adv = strokes(ch, fonts)
        for L in st:
            q = resample(L * size + [x, y], 2.0)
            if P:
                a, c = P[-1][-1], q[0]                   # перо в воздухе: место в пути есть, следа нет
                n = max(4, int(np.hypot(*(c - a)) / 6))
                P.append(a + (c - a) * np.linspace(0, 1, n)[1:-1, None])
                V.append(np.zeros(n - 2))
            P.append(q)
            V.append(np.ones(len(q)))
        x += adv * size + track * size
    P, V = np.vstack(P), np.concatenate(V)
    if bend:                                             # строка по дуге: прогиб bend px на полуширине
        cx, hw, d = bend
        P[:, 1] += d * (1 - ((P[:, 0] - cx) / hw) ** 2)
    return P, V


def resample(P, step):
    P = np.asarray(P, float)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    keep = np.concatenate([[True], np.diff(d) > 1e-6])
    P, d = P[keep], d[keep]
    s = np.arange(0, d[-1], step) if d[-1] > step else np.array([0.0])
    s = np.append(s, d[-1])
    return np.stack([np.interp(s, d, P[:, i]) for i in (0, 1)], 1)


def spline(pts, step=3.0, smooth=0.0):
    """Плавная кривая через опорные точки."""
    P = np.asarray(pts, float)
    tck, _ = splprep(P.T, s=smooth * len(P), k=min(3, len(P) - 1))
    return resample(np.stack(splev(np.linspace(0, 1, 60 * len(P)), tck), 1), step)


# ---------- слежение ----------
def track(clip, ref, lo, hi, roi, cache, flip=False, holes=()):
    """Подобие «опорный кадр → кадр i» для i в [lo, hi]: LK от кадра к кадру, оценка по всем точкам сразу от опорного."""
    if os.path.exists(cache):
        z = np.load(cache)
        return z['lo'].item(), z['M']

    def gray(i):
        f = clip.raw(i)
        g = cv2.cvtColor(cv2.resize(f, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        g = cv2.flip(g, 1) if flip else g
        return cv2.createCLAHE(3.0, (8, 8)).apply(g)
    fr = {i: gray(i) for i in range(lo, hi + 1)}
    m = np.zeros_like(fr[ref])
    x0, y0, x1, y1 = [int(v / 2) for v in roi]
    m[y0:y1, x0:x1] = 255
    for h in holes:
        a0, b0, a1, b1 = [int(v / 2) for v in h]
        m[b0:b1, a0:a1] = 0
    p0 = cv2.goodFeaturesToTrack(fr[ref], 500, 0.01, 7, mask=m)
    out = {ref: np.eye(3)[:2]}
    for step in (1, -1):
        p, base, i = p0.copy(), p0.copy(), ref
        while lo <= i + step <= hi:
            q, st, _ = cv2.calcOpticalFlowPyrLK(fr[i], fr[i + step], p, None, winSize=(31, 31), maxLevel=4)
            r, st2, _ = cv2.calcOpticalFlowPyrLK(fr[i + step], fr[i], q, None, winSize=(31, 31), maxLevel=4)
            ok = (st.ravel() == 1) & (st2.ravel() == 1) & (np.abs(r - p).max((1, 2)) < 1.0)
            i += step
            if ok.sum() < 12:
                out[i] = out[i - step]
                continue
            p, base = q[ok], base[ok]
            A, inl = cv2.estimateAffinePartial2D(base, p, ransacReprojThreshold=2.0)
            out[i] = A if A is not None else out[i - step]
            if inl is not None and inl.sum() > 40:
                p, base = p[inl.ravel() == 1], base[inl.ravel() == 1]
    M = np.stack([out[i] for i in range(lo, hi + 1)])
    M[:, :, 2] *= 2                                      # обратно в полный размер
    M = gaussian_filter1d(M, 1.5, axis=0, mode='nearest')
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    np.savez(cache, lo=lo, M=M)
    return lo, M


# ---------- характер пера ----------
STYLES = {
    # base — толщина px, nib — разница тонкого и толстого, ang — угол пера, rough — неровность, dry — сухая кисть
    'pero': dict(base=10.5, nib=0.55, ang=38, rough=0.10, dry=0.0),
    'kist': dict(base=17.0, nib=0.35, ang=60, rough=0.22, dry=0.75),
    'mel': dict(base=8.0, nib=0.0, ang=0, rough=0.06, dry=0.35),
}
LIGHT, DARK = np.array([196, 226, 246], np.float32), np.array([20, 31, 54], np.float32)


class Pen:
    def __init__(self, style, W, H):
        self.s, self.W, self.H = STYLES[style], W, H
        rng = np.random.default_rng(3)
        self.n1 = gaussian_filter1d(rng.normal(0, 1, 60000), 22) * 9.0      # живая толщина
        self.n2 = [gaussian_filter1d(rng.normal(0, 1, (60000, 2)), 9, axis=0) * 3.6 for _ in range(4)]   # дыхание контура
        g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
        self.paper = cv2.resize(cv2.GaussianBlur(g, (0, 0), 0.9) * 2.2 + cv2.GaussianBlur(g, (5, 1), 0) * 0.6, (W, H))

    def widths(self, P, V, s0, k):
        d = np.gradient(gaussian_filter1d(P, 2.5, axis=0, mode='nearest'), axis=0)
        a = np.arctan2(d[:, 1], d[:, 0]) - math.radians(-self.s['ang'])
        w = 1 - self.s['nib'] / 2 + self.s['nib'] * np.abs(np.sin(a))
        w = gaussian_filter1d(w, 3, mode='nearest')
        i = (np.arange(len(P)) + int(s0)) % 60000
        return self.s['base'] * k * V * w * (1 + self.s['rough'] * np.clip(self.n1[i], -2, 2))

    def mask(self, items, frame, size=None, boil=0.55):
        """items: [(точки экрана, толщина, начало для шума)] → маска float32 0..1."""
        W, H = size or (self.W, self.H)
        m = np.zeros((H * 2, W * 2), np.uint8)
        nb = self.n2[(frame // 6) % 4]
        for P, w, s0 in items:
            i = (np.arange(len(P)) + int(s0)) % 60000
            Q = ((P + nb[i] * boil) * 2 * 16).round()
            ok = (np.abs(Q) < 2 ** 27).all(1)
            Q, th = Q.astype(np.int64), np.maximum(0, np.round(w * 2)).astype(int)
            for j in range(len(P) - 1):
                t = (th[j] + th[j + 1] + 1) // 2
                if t > 0 and th[j] and th[j + 1] and ok[j] and ok[j + 1]:
                    cv2.line(m, (int(Q[j, 0]), int(Q[j, 1])), (int(Q[j + 1, 0]), int(Q[j + 1, 1])), 255, int(t), cv2.LINE_8, 4)
        m = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        if self.s['dry'] and size is None:
            m = m * np.clip(1.25 + self.paper * self.s['dry'] * 0.55, 1 - self.s['dry'] * 0.75, 1)
        return m


def ink(img, m, tone=None, shadow=0.38, fine=False, alpha=0.97):
    """Положить линию: светлая на тёмном, тёмная на светлом (tone: 0 — светлая, 1 — тёмная, None — по фону)."""
    if m.max() <= 0:
        return img
    if tone is None:
        g = cv2.cvtColor(cv2.resize(img, None, fx=0.125, fy=0.125, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 1.6 if fine else 4)
        u = np.clip((g - 128) / 26, 0, 1)
        u = cv2.resize(u, (img.shape[1], img.shape[0]))[..., None]
    else:
        u = np.float32(tone)
    col = LIGHT * (1 - u) + DARK * u
    f = img.astype(np.float32)
    sh = cv2.GaussianBlur(cv2.warpAffine(m, np.float32([[1, 0, 2], [0, 1, 4]]), (m.shape[1], m.shape[0])), (0, 0), 7)[..., None]
    f = f * (1 - shadow * np.clip(sh * 1.5, 0, 1) * (1 - u))
    a = np.clip(m, 0, 1)[..., None] * alpha
    return np.clip(f * (1 - a) + col * a, 0, 255).astype(np.uint8)


class Path:
    """Цепочка отрезков. Отрезок: пространство (за каким предметом едет), точки, толщина вдоль, время головы h и хвоста e."""

    def __init__(self):
        self.seg = []

    def add(self, space, P, h, e, V=None, k=1.0, soft=0.0, tone=None, ease=None, fine=False, step=3.0):
        P = resample(P, step) if V is None else np.asarray(P, float)
        V = np.ones(len(P)) if V is None else V
        self._put(dict(space=space, P=P, V=V, h=h, e=e, k=k, soft=soft, tone=tone, ease=ease, fine=fine))

    def link(self, h, e, bow=0.0, k=0.8, tone=None):
        """Мостик от конца прошлого отрезка к началу следующего; концы считаются заново в каждом кадре."""
        u = np.linspace(0, 1, 160)
        self._put(dict(space='link', P=np.stack([u, bow * np.sin(np.pi * u)], 1), V=np.ones(160), h=h, e=e, k=k, soft=0.0, tone=tone, ease=None, fine=False))

    def _put(self, g):
        g['d'] = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(g['P'], axis=0).T))])
        g['s0'] = self.seg[-1]['s0'] + len(self.seg[-1]['P']) if self.seg else 0
        self.seg.append(g)

    @staticmethod
    def pos(t, a, b, L, ease=None):
        u = min(1.0, max(0.0, (t - a) / max(1e-6, b - a)))
        u = u * u if ease == 'in' else 1 - (1 - u) ** 2 if ease == 'out' else u * u * (3 - 2 * u) if ease == 'io' else u
        return u * L

    def items(self, t, xf, pen):
        """xf(space, P, t) → (точки экрана, масштаб толщины). Возвращает группы (soft, tone, fine) → [(точки, толщина, шум)]."""
        out = {}
        for n, g in enumerate(self.seg):
            if t <= g['h'][0] or t >= g['e'][1]:
                continue
            L = g['d'][-1]
            hd, tl = self.pos(t, *g['h'], L, g['ease']), self.pos(t, *g['e'], L)
            i0, i1 = np.searchsorted(g['d'], tl), np.searchsorted(g['d'], hd, 'right')
            if i1 - i0 < 2:
                continue
            if g['space'] == 'link':
                a = xf(self.seg[n - 1]['space'], self.seg[n - 1]['P'][-6:], t)[0]
                c = xf(self.seg[n + 1]['space'], self.seg[n + 1]['P'][:6], t)[0]
                ta, tc, D = a[-1] - a[0], c[-1] - c[0], np.hypot(*(c[0] - a[-1]))
                ta, tc = ta / (np.hypot(*ta) + 1e-6) * D * 0.9, tc / (np.hypot(*tc) + 1e-6) * D * 0.9
                u = g['P'][i0:i1, :1]
                Q = (2 * u**3 - 3 * u**2 + 1) * a[-1] + (u**3 - 2 * u**2 + u) * ta + (3 * u**2 - 2 * u**3) * c[0] + (u**3 - u**2) * tc
                k = 1.0
                d = g['d'][i0:i1] / L * D
                hd, tl, L = hd / L * D, tl / L * D, D
            else:
                Q, k = xf(g['space'], g['P'][i0:i1], t)
                m = np.hypot(*(Q[-1] - Q[0])) / max(1e-6, np.hypot(*(g['P'][i1 - 1] - g['P'][i0]))) if len(Q) > 3 else 1.0
                m = min(6.0, max(0.05, m)) if np.isfinite(m) else 1.0
                d = g['d'][i0:i1] * m
                hd, tl, L = hd * m, tl * m, L * m
            w = pen.widths(Q, g['V'][i0:i1], g['s0'] + i0, g['k'] * k)
            if hd < L - 1:                               # кончик пера и хвост сходят на нет
                w = w * np.clip((hd - d) / 24 + 0.35, 0, 1)
            if tl > 0:
                w = w * np.clip((d - tl) / 50 + 0.05, 0, 1)
            out.setdefault((g['soft'], g['tone'], g['fine']), []).append((Q, w, g['s0'] + i0))
        return out
