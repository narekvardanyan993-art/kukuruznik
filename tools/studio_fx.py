"""Приёмы студии для роликов на Python (Duet B, 20.12, по оценке Нарека 05:11 «графика богаче, графичнее»).

Все функции рисуют прямо в кадр cv (float32 H×W×3, 0..1), объекты — премультиплицированный RGBA float32.
Всё движение — каждый кадр (60 к/с), кривые — быстрый старт и мягкая посадка.

  orbit_back / orbit_front   кольцо-орбита с глубиной: задняя дуга ПОД предметом, передняя — НАД ним, по кольцу бежит
                             светлая «комета» со шлейфом (вместо плоской одиночной линии — правка Нарека к A-POVTOR-2)
  ink_ellipse / brush_path   обвод и стрелка «кистью»: два прохода с разной толщиной, сужение к концам, наконечник
  ghost                      призрачный контур предмета по его вырезке: тает пятнами, с краёв поднимается пыль
                             («пустота не пустая» — правка Нарека к A-POVTOR-2)
  crumble_tiles              плитки-камни только там, где есть вырезка (осыпь по силуэту здания)
  year_ruler                 шкала лет под счётчиком: деления едут, текущий год в центре
  cut_shadow                 мягкая тень по альфе вырезки
"""
import math

import cv2
import numpy as np


def _blend_mask(cv, m, x0, y0, color, alpha):
    a = (m * alpha)[..., None]
    reg = cv[y0:y0 + m.shape[0], x0:x0 + m.shape[1]]
    reg[:] = reg * (1 - a) + np.asarray(color, np.float32) * a


def _poly_mask(pts, width, H, W, pad=None):
    pts = np.asarray(pts, np.float32)
    pad = pad or width * 3 + 6
    x0, y0 = int(max(0, pts[:, 0].min() - pad)), int(max(0, pts[:, 1].min() - pad))
    x1, y1 = int(min(W, pts[:, 0].max() + pad)), int(min(H, pts[:, 1].max() + pad))
    if x1 <= x0 or y1 <= y0:
        return None, 0, 0
    m = np.zeros((y1 - y0, x1 - x0), np.float32)
    return m, x0, y0


def _cut(pts, prog):
    """Первые prog (0..1) длины ломаной."""
    pts = np.asarray(pts, np.float32)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    L = seg.sum() * prog
    out, acc = [pts[0]], 0.0
    for i, sl in enumerate(seg):
        if acc + sl >= L:
            out.append(pts[i] + (pts[i + 1] - pts[i]) * ((L - acc) / max(sl, 1e-6)))
            break
        acc += sl
        out.append(pts[i + 1])
    return np.array(out, np.float32)


def taper_stroke(cv, pts, prog, color, width, alpha=1.0, taper=0.35):
    """Линия кистью: толщина растёт от конца к середине и сужается к концу (сегменты разной толщины)."""
    if prog <= 0:
        return
    H, W = cv.shape[:2]
    p = _cut(pts, prog)
    if len(p) < 2:
        return
    m, x0, y0 = _poly_mask(p, width, H, W)
    if m is None:
        return
    n = len(p) - 1
    for i in range(n):
        f = (i + 0.5) / n
        wv = width * (taper + (1 - taper) * math.sin(math.pi * min(1.0, f * prog + (1 - prog) * f)))
        a = tuple(((p[i] - [x0, y0]) * 16).astype(int))
        b = tuple(((p[i + 1] - [x0, y0]) * 16).astype(int))
        cv2.line(m, a, b, 1.0, max(1, int(round(wv))), cv2.LINE_AA, 4)
    _blend_mask(cv, np.clip(m, 0, 1), x0, y0, color, alpha)


def ellipse_pts(cx, cy, rx, ry, a0, a1, n=160, rot=0.0, wob=0.0, seed=0):
    a = np.radians(np.linspace(a0, a1, n))
    r = 1 + wob * np.sin(a * 3.0 + seed)
    x, y = rx * r * np.cos(a), ry * r * np.sin(a)
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def ink_ellipse(cv, cx, cy, rx, ry, prog, color, width=9, alpha=0.95, seed=1):
    """Обвод от руки: первый проход толще, второй тоньше со сдвигом и перехлёстом (как маркером дважды)."""
    taper_stroke(cv, ellipse_pts(cx, cy, rx, ry, -110, 265, wob=0.035, seed=seed), prog, color, width, alpha)
    taper_stroke(cv, ellipse_pts(cx + 6, cy - 4, rx * 1.03, ry * 0.97, -95, 300, wob=0.05, seed=seed + 2),
                 max(0.0, (prog - 0.25) / 0.75), color, width * 0.45, alpha * 0.8)


def brush_path(cv, pts, prog, color, width=10, alpha=0.95, head=34):
    """Стрелка кистью по ломаной + наконечник, когда линия почти дорисована."""
    taper_stroke(cv, pts, prog, color, width, alpha, taper=0.45)
    if prog > 0.85:
        p = _cut(pts, prog)
        if len(p) >= 2:
            tip, prev = p[-1], p[max(0, len(p) - 4)]
            d = tip - prev
            d = d / (np.linalg.norm(d) + 1e-6)
            nrm = np.array([-d[1], d[0]])
            k = min(1.0, (prog - 0.85) / 0.15)
            h = head * k
            taper_stroke(cv, [tip - d * h + nrm * h * 0.6, tip], 1.0, color, width * 0.8, alpha, taper=0.6)
            taper_stroke(cv, [tip - d * h - nrm * h * 0.6, tip], 1.0, color, width * 0.8, alpha, taper=0.6)


def _orbit(cv, cx, cy, rx, ry, t, color, width, front, speed=70.0, rot=-8.0, alpha=0.9):
    """Половина кольца: front=True — нижняя (ближняя) дуга, иначе верхняя (дальняя, тоньше и тусклее)."""
    a0, a1 = (0, 180) if front else (180, 360)
    w = width if front else width * 0.55
    al = alpha if front else alpha * 0.55
    taper_stroke(cv, ellipse_pts(cx, cy, rx, ry, a0, a1, 120, rot), 1.0, color, w, al, taper=0.5)
    # комета: светлая точка со шлейфом бежит по кругу; рисуется в той половине, где она сейчас
    head = (t * speed) % 360
    on_front = 0 <= head < 180
    if on_front == front:
        tail = np.linspace(head - 55, head, 24)
        P = ellipse_pts(cx, cy, rx, ry, tail[0], tail[-1], 24, rot)
        H, W = cv.shape[:2]
        for k in range(len(P) - 1):
            f = (k + 1) / len(P)
            m, x0, y0 = _poly_mask(P[k:k + 2], w * 2, H, W)
            if m is None:
                continue
            a = tuple(((P[k] - [x0, y0]) * 16).astype(int))
            b = tuple(((P[k + 1] - [x0, y0]) * 16).astype(int))
            cv2.line(m, a, b, 1.0, max(1, int(w * (0.4 + 1.4 * f))), cv2.LINE_AA, 4)
            m = cv2.GaussianBlur(m, (0, 0), 2.5)
            _blend_mask(cv, np.clip(m * 1.6, 0, 1), x0, y0, (1.0, 0.95, 0.85), al * f)


def orbit_back(cv, cx, cy, rx, ry, t, color, width=6, **kw):
    _orbit(cv, cx, cy, rx, ry, t, color, width, False, **kw)


def orbit_front(cv, cx, cy, rx, ry, t, color, width=6, **kw):
    _orbit(cv, cx, cy, rx, ry, t, color, width, True, **kw)


def cut_shadow(rgba, blur=18, alpha=0.42, dy=22, pad=60):
    """Тень по альфе вырезки, на холсте с полями pad; возвращает (тень, вырезка) одинакового размера."""
    h, w = rgba.shape[:2]
    S = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
    S[pad + dy:pad + dy + h, pad:pad + w, 3] = rgba[..., 3]
    S[..., 3] = cv2.GaussianBlur(S[..., 3], (0, 0), blur) * alpha
    O = np.zeros_like(S)
    O[pad:pad + h, pad:pad + w] = rgba
    return S, O


def ghost(cut_rgba, prog, t, color=(0.92, 0.86, 0.76), seed=5):
    """Призрак предмета: контур вырезки + слабая заливка; тает пятнами шума по prog (0 — целый, 1 — исчез).
    Возвращает RGBA (премультипл.) того же размера, что вырезка, и список пылинок [(x, y, r, a)] в его координатах."""
    a = cut_rgba[..., 3]
    m = (a > 0.5).astype(np.uint8)
    edge = cv2.morphologyEx(m, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))).astype(np.float32)
    edge = cv2.GaussianBlur(edge, (0, 0), 1.2)
    h, w = a.shape
    rng = np.random.default_rng(seed)
    noise = cv2.resize(rng.random((max(2, h // 24), max(2, w // 24))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    keep = np.clip((noise - prog * 1.15 + 0.08) / 0.08, 0, 1)
    shimmer = 0.85 + 0.15 * math.sin(t * 6.0)
    al = np.clip(edge * 0.9 + a * 0.12, 0, 1) * keep * shimmer
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = np.asarray(color, np.float32) * al[..., None]
    out[..., 3] = al
    # пылинки поднимаются с тающих мест контура
    ys, xs = np.nonzero((edge > 0.3) & (np.abs(noise - prog * 1.15) < 0.12))
    dust = []
    if len(xs):
        idx = rng.choice(len(xs), size=min(40, len(xs)), replace=False)
        for i in idx:
            ph = rng.random()
            dust.append((float(xs[i]) + 10 * math.sin(t * 2 + ph * 6), float(ys[i]) - 60 * ((t * 0.8 + ph) % 1.0),
                         1.5 + 2.5 * rng.random(), 0.7 * (1 - ((t * 0.8 + ph) % 1.0))))
    return out, dust


def crumble_tiles(cut_rgba, size, nx=8, ny=10, seed=1679):
    """Плитки-камни из вырезки (только где альфа > 0): [{img, x, y}] относительно центра вырезки после resize к size."""
    w, h = size
    src = cv2.resize(cut_rgba, (w, h), interpolation=cv2.INTER_AREA)
    tw, th = w // nx, h // ny
    out = []
    for j in range(ny):
        for i in range(nx):
            t = src[j * th:(j + 1) * th, i * tw:(i + 1) * tw].copy()
            if t[..., 3].mean() < 0.15:
                continue
            t[:2] *= 0.75; t[-2:] *= 0.75; t[:, :2] *= 0.75; t[:, -2:] *= 0.75
            out.append(dict(img=t, x=(i + 0.5) * tw - w / 2, y=(j + 0.5) * th - h / 2))
    return out


def year_ruler(cv, year, cx, cy, color, span=36, step_px=26, alpha=0.85, label=None):
    """Шкала лет: деления каждые 1 год, длинные каждые 10 с подписью (label(y) → RGBA или None); едет с year."""
    H, W = cv.shape[:2]
    y0 = int(math.floor(year - span / 2))
    for y in range(y0, y0 + span + 1):
        x = cx + (y - year) * step_px
        if x < 20 or x > W - 20:
            continue
        L = 46 if y % 10 == 0 else (24 if y % 5 == 0 else 12)
        fade = alpha * max(0.0, 1 - abs(x - cx) / (span * step_px / 2))
        taper_stroke(cv, [(x, cy - L / 2), (x, cy + L / 2)], 1.0, color, 4 if y % 10 == 0 else 2.5, fade, taper=1.0)
    taper_stroke(cv, [(cx - span * step_px / 2, cy + 30), (cx + span * step_px / 2, cy + 30)], 1.0, color, 2, alpha * 0.5, taper=0.2)
