#!/usr/bin/env python3
"""B-ЦИРК (Duet B, 20.12): «Ереванский цирк» по методу повтора — устройство образца t2 (как B-ПОВТОР «Гефсимания»).

  python3 tools/b_cirk.py --words WORDS.json --work /path/cirk-work [--procs 4] [--still T ...] [--window]

ЧЕРНОВИК ПОД ТИШИНУ: голоса ещё нет, слова идут по оценке (cirk-draft-words.json, 14 зн/с). Когда советник пришлёт
голос Roger с метками слов (words.json того же вида, что g-gethsemane-q1-words.json), подставить его в --words: склейки
и события привязаны к словам (WI), а не к секундам.
Фото с Commons в облаке недоступны, поэтому здание, манеж, мим и новое здание — РИСУНКИ (условные, без лиц и вывесок).
Когда придут свободные фото (PD/CC0 сначала), здание меняется на вырезку tools/cutout.py без перестройки планов.

Приёмы, что понравились Нареку: здание кружит (орбита с глубиной), купол и стены осыпаются по силуэту, остаётся призрак,
тьма/свет, удар перед склейкой; общая камера и переходы — из tools/b_povtor_geth.py (gl-transitions в numpy).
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
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio_fx as fx            # орбита, кисть, призрак, осыпь, шкала лет
import b_povtor_geth as bp        # place, render_token, переходы, зерно и пыль, плавные кривые

W, H, FPS = bp.W, bp.H, bp.FPS
SAFE = bp.SAFE
PAPER, INK, ACCENT, DARK_BG = bp.PAPER, bp.INK, bp.ACCENT, bp.DARK_BG
WARM = np.array([0.96, 0.80, 0.62], np.float32)
LIGHT = np.array([0.96, 0.90, 0.80], np.float32)
lin, spring, out_expo, out_cub, clamp = bp.lin, bp.spring, bp.out_expo, bp.out_cub, bp.clamp
place, render_token = bp.place, bp.render_token

ARGS = None
A = bp.ASSETS
WD = []          # слова (w, start, end)

J = list(range(35))   # номер слова черновика (35 слов, годы одним словом) → номер слова голоса

def WI(i):
    return WD[J[i]]['start']

def WR(i):
    return WD[i]['start']

# голос Roger v3 после вычитки (22.12): годы одним словом (склейка words), фразы 3, 5, 6 длиннее — 41 слово
J_V3 = list(range(10)) + [10, 13, 14, 15] + list(range(16, 22)) + [22, 23, 26, 27] + [28, 29, 31, 33, 34] + list(range(35, 41))
PH_V3 = [
    dict(cut=1, toks=[([0], 'k'), ([1, 2], 'k')]),
    dict(cut=2, toks=[([3], 'k'), ([4], 'n'), ([5], 'n'), ([6], 'n'), ([7, 8], 'k'), ([9], 'n')]),   # «800 տեղ» дальше показывает круг мест
    dict(cut=4, toks=[([10, 11, 12], 'n'), ([13], 'n'), ([14], 'n'), ([15], 'k')]),
    dict(cut=7, toks=[([16], 'k'), ([17], 'n'), ([18], 'n'), ([19], 'k'), ([20], 'n'), ([21], 'k')]),
    dict(cut=8, toks=[([22], 'k'), ([23], 'n'), ([24, 25], 'n'), ([26], 'n'), ([27], 'k')]),
    dict(cut=9, toks=[([28], 'k'), ([29], 'n'), ([30, 31], 'n'), ([32], 'n'), ([33, 34], 'k')]),
    dict(cut=10, toks=[([35], 'k'), ([36], 'n'), ([37], 'k')]),
]

# фразы: номера слов; ключевые ('k') — своей строкой и крупно; cut — план, на начале которого фраза уходит
# (22.12: фраза про Енгибарова уходила раньше, чем появлялась, «պատերը» не успевало — сдвинуто на план позже)
PH = [
    dict(cut=1, toks=[([0], 'k'), ([1, 2], 'k')]),
    dict(cut=2, toks=[([3], 'k'), ([4], 'n'), ([5], 'n'), ([6], 'n'), ([7, 8], 'k'), ([9], 'n')]),   # «800 տեղ» дальше показывает круг мест
    dict(cut=4, toks=[([10], 'n'), ([11], 'n'), ([12], 'n'), ([13], 'k')]),
    dict(cut=7, toks=[([14], 'k'), ([15], 'n'), ([16], 'n'), ([17], 'k'), ([18], 'n'), ([19], 'k')]),
    dict(cut=8, toks=[([20], 'k'), ([21], 'n'), ([22], 'n'), ([23], 'k')]),
    dict(cut=9, toks=[([24], 'k'), ([25], 'n'), ([26], 'n'), ([27, 28], 'k')]),
    # финал (оценка Нарека 14:16): свой угол — память зрителя о первом цирке, не формула «что такое Х»
    dict(cut=10, toks=[([29], 'n'), ([30], 'k'), ([31], 'n'), ([32], 'n'), ([33], 'n'), ([34, 35], 'k')]),
]

def build_shots():
    """Склейки — по словам голоса (J-cut: за 0,25 с до первого слова фразы)."""
    c = lambda i: WI(i) - 0.25
    end = WD[-1]['end'] + 1.7
    if len(WD) == len(J_V3) + 6:          # голос v3: 41 слово
        J[:] = J_V3
        PH[:] = PH_V3
    else:
        J[:] = list(range(len(WD)))
    M = len(J) - 3                        # девиз: последние три слова «Չկա, բայց կա։» (номера черновика)
    if len(WD) != len(J_V3) + 6:
        # финал v3 черновика (правило Нарека 20.12 19:46) — слова 29…M−1, первое и последнее крупно
        PH[-1] = dict(cut=10, toks=[([i], 'k' if i in (29, M - 1) else 'n') for i in range(29, M)])
    PUSH[:] = [p for p in PUSH_ALL if p < 29] + [M - 1, M]   # толчок на последнем слове финала и на девизе (в v2: 31 и 35)
    cuts = [0.0, c(3), WI(7) - 0.55, c(10), c(14), WI(17) - 0.35, WI(19) - 0.3, c(20), c(24), c(29), c(M), end]
    worlds = ['dark', 'light', 'light', 'dark', 'light', 'light', 'light', 'dark', 'light', 'dark', 'dark']
    return [(cuts[i], cuts[i + 1], worlds[i]) for i in range(len(worlds))], end

SHOTS, END = [], 0.0
DRIFT = 0.0     # кругового дрейфа нет: любой дрейф выше 20 px ломает паузы между толчками (линейка: всплески ≤ 2 с)
PUSH_ALL = [7, 11, 13, 16, 21, 25, 27, 31, 35]
PUSH = list(PUSH_ALL)   # слова, на которых камера толкается внутрь плана (≥ 1,5 с друг от друга — между толчками пауза)
TRANS = {1: ('perlin', 0.40), 3: ('gray', 0.36), 7: ('perlin', 0.40), 8: ('push', 0.36)}
TEXT = []

# ---------------------------------------------------------------- рисунки (условные, без лиц и вывесок)
def _rgba(im):
    return bp.rgba_from_pil(im)

def draw_circus(S=2):
    """Старый цирк спереди: барабан с арочными окнами и входом, ребристый купол с фонарём и флажком.
    Возвращает (всё здание, только купол) — RGBA премультипл., 900×900 при S=1."""
    w, h = 900 * S, 900 * S
    ink = tuple(int(c * 255) for c in INK) + (255,)
    acc = tuple(int(c * 255) for c in ACCENT) + (255,)
    wall = (236, 224, 202, 255)
    dome_l = (226, 210, 186, 255)
    lw = 6 * S
    full = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    dome = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(full)
    dd = ImageDraw.Draw(dome)
    # барабан
    x0, x1, y0, y1 = 110 * S, 790 * S, 440 * S, 800 * S
    d.rectangle([x0, y0, x1, y1], fill=wall)
    d.ellipse([x0, y1 - 50 * S, x1, y1 + 50 * S], fill=wall, outline=ink, width=lw)
    d.rectangle([x0 + lw, y1 - 60 * S, x1 - lw, y1], fill=wall)
    d.line([(x0, y0), (x0, y1)], fill=ink, width=lw)
    d.line([(x1, y0), (x1, y1)], fill=ink, width=lw)
    # карниз
    d.rectangle([x0 - 14 * S, y0 - 6 * S, x1 + 14 * S, y0 + 30 * S], fill=acc, outline=ink, width=lw)
    # окна-арки по кругу (ближе к краям уже: цилиндр)
    n = 9
    for k in range(n):
        a = -math.pi / 2 + math.pi * (k + 0.5) / n
        cx = 450 * S + 340 * S * math.sin(a)
        ww = 46 * S * math.cos(a) + 6 * S
        d.rounded_rectangle([cx - ww / 2, 520 * S, cx + ww / 2, 690 * S], radius=int(ww / 2), fill=(70, 56, 46, 255))
    # вход: портал с колоннами
    d.rectangle([360 * S, 600 * S, 540 * S, 830 * S], fill=wall, outline=ink, width=lw)
    d.rounded_rectangle([395 * S, 650 * S, 505 * S, 830 * S], radius=55 * S, fill=(52, 40, 32, 255))
    d.polygon([(340 * S, 600 * S), (450 * S, 540 * S), (560 * S, 600 * S)], fill=acc, outline=ink)
    for cx in (372, 528):
        d.rectangle([(cx - 8) * S, 600 * S, (cx + 8) * S, 830 * S], fill=(250, 244, 230, 255), outline=ink, width=3 * S)
    # купол: полуэллипс с рёбрами-меридианами, полосы через одну — акцент (цирковой шатёр в камне)
    cx, base, rx, ry = 450 * S, 440 * S, 320 * S, 290 * S
    nr = 14
    for k in range(nr):
        a0, a1 = math.pi * k / nr, math.pi * (k + 1) / nr
        pts = [(cx, base - ry)]
        for j in range(25):
            a = a0 + (a1 - a0) * j / 24
            pts.append((cx - rx * math.cos(a), base - 4 * S))
        # меридианные дольки: от вершины к основанию, ширина по косинусу
        poly = [(cx, base - ry + 6 * S)]
        for j in range(25):
            tt = j / 24
            yy = base - ry * (1 - tt) ** 1.0 * 0.98
            ang0, ang1 = math.cos(a0), math.cos(a1)
            poly.append((cx - rx * math.sqrt(max(0, 1 - (1 - tt) ** 2)) * ang0, base - ry * (1 - tt)))
        for j in range(24, -1, -1):
            tt = j / 24
            poly.append((cx - rx * math.sqrt(max(0, 1 - (1 - tt) ** 2)) * math.cos(a1), base - ry * (1 - tt)))
        col = acc if k % 2 else dome_l
        dd.polygon(poly, fill=col)
    for k in range(nr + 1):
        a = math.pi * k / nr
        ln = [(cx - rx * math.sqrt(max(0, 1 - (1 - j / 30) ** 2)) * math.cos(a), base - ry * (1 - j / 30)) for j in range(31)]
        dd.line(ln, fill=ink, width=3 * S)
    dd.arc([cx - rx, base - ry, cx + rx, base + ry], 180, 360, fill=ink, width=lw)
    # фонарь и флажок
    dd.rectangle([cx - 34 * S, base - ry - 64 * S, cx + 34 * S, base - ry + 8 * S], fill=wall, outline=ink, width=4 * S)
    dd.line([(cx, base - ry - 64 * S), (cx, base - ry - 150 * S)], fill=ink, width=4 * S)
    dd.polygon([(cx, base - ry - 150 * S), (cx + 70 * S, base - ry - 132 * S), (cx, base - ry - 112 * S)], fill=acc, outline=ink)
    full.alpha_composite(dome)
    full = full.resize((900, 900), Image.LANCZOS)
    dome = dome.resize((900, 900), Image.LANCZOS)
    return _rgba(full), _rgba(dome)

def draw_glass(S=2):
    """Новое здание: стеклянный цилиндр без купола и без вывесок (у нового сохранили только форму цилиндра)."""
    w, h = 900 * S, 900 * S
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = tuple(int(c * 255) for c in INK) + (255,)
    x0, x1, y0, y1 = 100 * S, 800 * S, 250 * S, 800 * S
    glass = (196, 208, 206, 255)
    d.rectangle([x0, y0, x1, y1], fill=glass)
    d.ellipse([x0, y1 - 55 * S, x1, y1 + 55 * S], fill=glass, outline=ink, width=6 * S)
    d.rectangle([x0 + 6 * S, y1 - 60 * S, x1 - 6 * S, y1], fill=glass)
    d.ellipse([x0, y0 - 55 * S, x1, y0 + 55 * S], fill=(222, 228, 224, 255), outline=ink, width=6 * S)
    for k in range(1, 22):
        a = -math.pi / 2 + math.pi * k / 22
        x = 450 * S + 350 * S * math.sin(a)
        d.line([(x, y0 + 55 * S * math.cos(a)), (x, y1 + 55 * S * math.cos(a))], fill=(60, 70, 72, 200), width=3 * S)
    for yy in range(y0 + 110 * S, y1, 110 * S):
        d.arc([x0, yy - 55 * S, x1, yy + 55 * S], 0, 180, fill=(60, 70, 72, 200), width=3 * S)
    # блик
    d.polygon([(260 * S, y0 + 60 * S), (330 * S, y0 + 60 * S), (250 * S, y1), (180 * S, y1)], fill=(255, 255, 255, 70))
    d.line([(x0, y0), (x0, y1)], fill=ink, width=6 * S)
    d.line([(x1, y0), (x1, y1)], fill=ink, width=6 * S)
    return _rgba(im.resize((900, 900), Image.LANCZOS))

def mime(cv, x, y, s, phase, pose, color, alpha=1.0):
    """Силуэт мима без лица (толстые штрихи): pose 'walk' — шаг по канату с балансом руками, 'sit' — сидит на краю манежа."""
    col = tuple(float(c) for c in color)
    th = max(2, int(26 * s))
    def P(px, py):
        return (int(x + px * s), int(y + py * s))
    lay = np.zeros_like(cv)
    m = np.zeros(cv.shape[:2], np.float32)
    def ln(a, b, t_=th):
        cv2.line(m, P(*a), P(*b), 1.0, t_, cv2.LINE_AA)
    if pose == 'walk':
        sw = math.sin(phase)
        hip = (0, -150)
        ln(hip, (-26 * sw, -80)); ln((-26 * sw, -80), (-40 * sw, 0))
        ln(hip, (26 * sw, -80)); ln((26 * sw, -80), (40 * sw, 0))
        ln(hip, (0, -290), int(th * 2.4))
        arm = 0.25 * math.sin(phase * 0.5 + 1.0)
        ln((0, -270), (-130, -280 + 60 * arm)); ln((0, -270), (130, -280 - 60 * arm))
        cv2.circle(m, P(0, -335), int(38 * s), 1.0, -1, cv2.LINE_AA)
    else:   # sit
        sw = 0.15 * math.sin(phase)
        ln((0, -10), (70, 0)); ln((70, 0), (80 + 20 * sw, 110))
        ln((0, -10), (55, 10)); ln((55, 10), (60 - 20 * sw, 115))
        ln((0, -10), (-10, -150), int(th * 2.4))
        ln((-10, -130), (40, -60)); ln((40, -60), (70, -40))
        cv2.circle(m, P(5, -195), int(38 * s), 1.0, -1, cv2.LINE_AA)
    a = (m * alpha)[..., None]
    cv[:] = cv * (1 - a) + np.array(col, np.float32) * a

def spotlight(cv, x_top, y_top, x_bot, y_bot, w_bot, strength, color=(1.0, 0.92, 0.75)):
    m = np.zeros((H // 4, W // 4), np.float32)
    pts = np.array([[x_top - 30, y_top], [x_top + 30, y_top], [x_bot + w_bot, y_bot], [x_bot - w_bot, y_bot]], np.float32) / 4
    cv2.fillPoly(m, [pts.astype(np.int32)], 1.0)
    cv2.ellipse(m, (int(x_bot / 4), int(y_bot / 4)), (int(w_bot / 4), int(w_bot / 16)), 0, 0, 360, 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), 8)
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] * strength
    cv += m * np.array(color, np.float32) * 0.55

def seats(cv, cx, cy, rx, ry, prog, color, rows=8, per=100, t=0.0):
    """800 мест = 8 рядов × 100: все ряды сразу расходятся от манежа к своим местам (prog уже с кривой: быстрый старт,
    мягкая посадка). 22.12: раньше точки «выскакивали» по одной, и в конце заполнения линейка видела частые поздние всплески."""
    if prog <= 0:
        return
    lay = 0.55 + 0.45 * prog
    for r in range(rows):
        f = (1 + 0.09 * r) * lay
        for j in range(per):
            a = 2 * math.pi * j / per - math.pi / 2 + 0.02 * r
            x = cx + rx * f * math.cos(a)
            y = cy + ry * f * math.sin(a)
            cv2.circle(cv, (int(x), int(y)), 6, color, -1, cv2.LINE_AA)

def film_strip(cv, y, off, color, frame_fn=None, alpha=1.0):
    """Плёнка с перфорацией едет влево; кадры — тёмные окна (мим в кадре — рисунок)."""
    hh = 230
    band = np.zeros_like(cv)
    m = np.zeros(cv.shape[:2], np.float32)
    cv2.rectangle(m, (0, int(y - hh / 2)), (W, int(y + hh / 2)), 1.0, -1)
    holes = np.zeros_like(m)
    fw = 270
    for k in range(-2, W // 54 + 3):
        hx = int(k * 54 - off % 54)
        cv2.rectangle(holes, (hx, int(y - hh / 2 + 12)), (hx + 26, int(y - hh / 2 + 34)), 1.0, -1)
        cv2.rectangle(holes, (hx, int(y + hh / 2 - 34)), (hx + 26, int(y + hh / 2 - 12)), 1.0, -1)
    for k in range(-1, W // fw + 2):
        fx0 = int(k * fw - off % fw) + 12
        cv2.rectangle(holes, (fx0, int(y - hh / 2 + 50)), (fx0 + fw - 24, int(y + hh / 2 - 50)), 0.55, -1)
    a = (m * alpha)[..., None]
    cv[:] = cv * (1 - a) + np.array(color, np.float32) * a
    hl = (holes * alpha)[..., None]
    cv[:] = cv * (1 - hl) + np.array([0.86, 0.80, 0.70], np.float32) * hl * 0.9
    if frame_fn:
        for k in range(-1, W // fw + 2):
            fx0 = int(k * fw - off % fw) + 12
            frame_fn(fx0 + (fw - 24) / 2, y + 30)


def make_env():
    """Окружение светлых планов: тёплый тон к центру, бледный городской силуэт за зданием, земля со штриховкой.
    Оценка Нарека 20.12 14:16, п. 3: вырезанный предмет никогда не висит в пустом белом поле."""
    rng = np.random.default_rng(39)
    # город: полоса силуэтов 1800×420 (кварталы, пара куполов, деревья) — тушью 14 %
    cw, ch = 1800, 420
    im = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = tuple(int(c * 255) for c in INK)
    x = 0
    while x < cw:
        bw = int(rng.integers(70, 170)); bh = int(rng.integers(120, 330))
        d.rectangle([x, ch - bh, x + bw, ch], fill=ink + (34,))
        for wy in range(ch - bh + 24, ch - 20, 40):
            for wx in range(x + 14, x + bw - 14, 28):
                if rng.random() < 0.6:
                    d.rectangle([wx, wy, wx + 10, wy + 16], fill=ink + (24,))
        if rng.random() < 0.18:
            d.pieslice([x + 6, ch - bh - bw // 2, x + bw - 6, ch - bh + bw // 2], 180, 360, fill=ink + (34,))
        x += bw + int(rng.integers(6, 30))
        if rng.random() < 0.35:   # дерево
            r = int(rng.integers(26, 46))
            d.ellipse([x, ch - 2 * r - 40, x + 2 * r, ch - 40], fill=ink + (30,))
            d.rectangle([x + r - 4, ch - 44, x + r + 4, ch], fill=ink + (30,))
            x += 2 * r + 10
    A['city'] = _rgba(im)
    # тон: тёплый центр, края темнее (бумага при лампе)
    yy, xx = np.mgrid[0:H:4, 0:W:4].astype(np.float32)
    g = np.exp(-(((xx - 540) / 620) ** 2 + ((yy - 980) / 760) ** 2))
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
    A['tone_mul'] = (0.86 + 0.14 * g).astype(np.float32)
    A['tone_add'] = (g * np.array([0.05, 0.03, 0.0], np.float32)).astype(np.float32)
    # земля: охра со штриховкой от горизонта вниз
    gr = np.zeros((H, W, 4), np.float32)
    hz = 1150
    col = np.array([0.84, 0.76, 0.62], np.float32)
    fade = np.clip((np.arange(H, dtype=np.float32) - hz) / 60, 0, 1)[:, None]
    gr[..., :3] = col * fade[..., None] * 0.55
    gr[..., 3] = (fade * 0.55)
    gl = (gr * 255).astype(np.uint8)
    for k in range(-40, 60):
        x0 = 540 + k * 46
        cv2.line(gl, (x0, hz + 8), (540 + (x0 - 540) * 3, H), (int(INK[0] * 255 * 0.12), int(INK[1] * 255 * 0.12), int(INK[2] * 255 * 0.12), 30), 2, cv2.LINE_AA)
    gr = gl.astype(np.float32) / 255
    A['ground'] = gr
    A['hz'] = hz

def env(cv, t, shift=0.0):
    cv *= A['tone_mul']
    cv += A['tone_add']
    # город стоит (правило монтажа 22.12 21:10: дрейф «для живости» запрещён)
    place(cv, A['city'], 640 + shift, A['hz'] - 200, 1.0, 0, 1.0)
    g = A['ground']
    cv[:] = cv * (1 - g[..., 3:4]) + g[..., :3]
    fx.taper_stroke(cv, np.array([[60, A['hz']], [1020, A['hz']]], np.float32), 1.0, INK, 3, 0.45, taper=0.2)

# ---------------------------------------------------------------- ассеты и текст
def init_assets():
    global WD, SHOTS, END
    WD = json.load(open(ARGS.words))['words']
    SHOTS, END = build_shots()
    bp.ASSETS['paper'] = bp.grid_paper()
    bp.ASSETS['vig'] = bp.vignette(0.9)
    bp.ASSETS['grain'] = bp.load_video_frames(os.path.join(bp.LIB, 'overlays-own', 'grain-loop.mp4'), 60, (540, 960))
    bp.ASSETS['dust'] = bp.load_video_frames(os.path.join(bp.LIB, 'overlays-own', 'dust-loop.webm'), 120, (540, 960), alpha=True)
    A['circ'], A['dome'] = draw_circus()
    A['circS'], A['circO'] = fx.cut_shadow(A['circ'])
    A['drum'] = np.clip(A['circ'] * (1 - A['dome'][..., 3:4]), 0, 1)   # без купола
    A['circ_edge'] = contour_mask(A['circ'])
    A['dome_edge'] = contour_mask(A['dome'])
    A['glass'] = draw_glass()
    make_env()
    A['glassS'], A['glassO'] = fx.cut_shadow(A['glass'])
    # осыпь: купол, потом стены — по силуэту рисунка (fx.crumble_tiles)
    rng = np.random.default_rng(1939)
    A['tiles_dome'] = fx.crumble_tiles(A['dome'], (900, 900), nx=10, ny=8)
    A['tiles_drum'] = fx.crumble_tiles(A['drum'], (900, 900), nx=10, ny=9)
    t_d, t_w = WI(17) - 0.1, WI(19) - 0.1
    for tl in A['tiles_dome']:
        tl.update(t0=t_d + rng.random() * 0.5, dx=rng.normal(0, 420), dy=rng.normal(380, 260), r=rng.normal(0, 140))
    for tl in A['tiles_drum']:
        tl.update(t0=t_w + rng.random() * 0.6, dx=rng.normal(0, 520), dy=rng.normal(260, 300), r=rng.normal(0, 120))
    init_text()

def init_text():
    TEXT.clear()
    for ph in PH:
        lay = []
        for world in ('light', 'dark'):
            toks = []
            for ids, kind in ph['toks']:
                text = ' '.join(WD[i]['w'] for i in ids)
                size = 96 if kind == 'k' else 56
                col = (ACCENT if world == 'light' else WARM) if kind == 'k' else (INK if world == 'light' else PAPER)
                img, _ = render_token(text, kind, size, col)
                toks.append(dict(img=img, kind=kind, t=WR(ids[0]) - 0.04, w=img.shape[1] - 40, h=img.shape[0] - 40))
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
                x = SAFE[0] + 10.0
                lh = max(x_['h'] for x_ in ln)
                for tk in ln:
                    tk['cx'] = x + tk['w'] / 2
                    tk['cy'] = y + lh / 2
                    x += tk['w'] + 18
                y += lh + (6 if ln[0]['kind'] == 'n' else 2)
            lay.append(toks)
        TEXT.append(dict(t0=lay[0][0]['t'], t1=SHOTS[ph['cut']][0], light=lay[0], dark=lay[1]))

def draw_text(cv, t, world):
    for ph in TEXT:
        if not (ph['t0'] - 0.01 <= t < ph['t1']):
            continue
        out = 1 - lin(t, ph['t1'] - 0.16, ph['t1'])
        for tk in ph[world]:
            if t < tk['t']:
                continue
            e = out_cub(lin(t, tk['t'] - 0.08, tk['t'] + 0.5))   # v2: слово входит мягче (линейка: вход 0,25–1,27 с)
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
            else:   # v2: бумажный ореол под строкой — текст читается и поверх рисунка
                sh = img.copy()
                a_ = cv2.dilate(sh[..., 3], np.ones((9, 9), np.uint8))
                a_ = cv2.GaussianBlur(a_, (0, 0), 7)
                sh = np.zeros_like(sh)
                sh[..., :3] = PAPER * a_[..., None]
                sh[..., 3] = a_
                place(cv, sh, tk['cx'], tk['cy'] + dy, s, 0, 0.92 * min(e, out))
            place(cv, img, tk['cx'], tk['cy'] + dy, s, 0, min(e, out))

def contour_mask(cut_rgba):
    """Контур вырезки (край силуэта и внутренние линии рисунка) и угол каждой его точки вокруг центра — чтобы контур рисовался обходом."""
    a = cut_rgba[..., 3]
    m = (a > 0.5).astype(np.uint8)
    edge = cv2.morphologyEx(m, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))).astype(np.float32)
    lum = cut_rgba[..., :3].mean(axis=2)
    inner = ((cv2.Canny((np.clip(lum, 0, 1) * 255).astype(np.uint8), 60, 140) > 0) & (m > 0)).astype(np.float32)
    edge = np.clip(edge + 0.8 * cv2.dilate(inner, np.ones((2, 2), np.uint8)), 0, 1)
    edge = cv2.GaussianBlur(edge, (0, 0), 0.9)
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = (np.arctan2(yy - h * 0.62, xx - w / 2) + math.pi * 0.5) % (2 * math.pi) / (2 * math.pi)
    return edge, ang

def contour(cut_key, prog, color, dashed=False):
    """Контур рисуется обходом по кругу (prog 0…1) и дальше стоит; линия непрозрачная, без мерцания и пылинок."""
    edge, ang = A[cut_key + '_edge']
    keep = np.clip((prog * 1.04 - ang) / 0.04, 0, 1)
    al = edge * keep
    if dashed:
        h, w = al.shape
        yy, xx = np.mgrid[0:h, 0:w]
        al = al * (((xx + yy) // 22) % 2 == 0)
    out = np.zeros(edge.shape + (4,), np.float32)
    out[..., :3] = np.asarray(color, np.float32) * al[..., None]
    out[..., 3] = al
    return out

TL_Y = 1236          # линия лет — по нижнему краю окна смысла
TL_X = (250, 540, 830)
TL_Y_LBL = (1939, 2012, 2025)

def timeline(cv, t, color, stage):
    """Линия лет 1939 → 2012 → 2025: линия рисуется от года к году, точка садится пружиной, подпись проявляется и стоит.
    stage — список (номер станции, время её прихода); пунктир между 2012 и 2025 — годы без цирка."""
    col = np.asarray(color, np.float32)
    for n, ts in stage:
        if n > 0:
            prev = [x for m, x in stage if m == n - 1]
            if not prev:
                continue
            dur = 0.7 if n == 1 else 1.4
            p = out_cub(lin(t, ts - dur, ts))
            if p <= 0:
                continue
            x0, x1 = TL_X[n - 1], TL_X[n - 1] + (TL_X[n] - TL_X[n - 1]) * p
            if n == 2:   # пунктир — годы без цирка
                xs = np.arange(x0, x1, 28.0)
                for xa in xs:
                    xb = min(xa + 16, x1)
                    cv2.line(cv, (int(xa), TL_Y), (int(xb), TL_Y), col.tolist(), 5, cv2.LINE_AA)
            else:
                cv2.line(cv, (int(x0), TL_Y), (int(x1), TL_Y), col.tolist(), 6, cv2.LINE_AA)
    for n, ts in stage:
        k = spring(t, ts, 0.62)
        if k <= 0:
            continue
        r = int(15 * min(1.25, max(0.0, k)))
        cv2.circle(cv, (TL_X[n], TL_Y), r, col.tolist(), -1, cv2.LINE_AA)
        txt, _ = render_token(str(TL_Y_LBL[n]), 'k', 64, color)
        place(cv, txt, TL_X[n], TL_Y - 56 + 14 * (1 - min(1, k)), 1.0, 0, min(1.0, k))

def year(cv, yv, cy, color, alpha=1.0):
    """Шкала лет и год над ней (подпись сменяется каждый год)."""
    fx.year_ruler(cv, yv, 540, cy, color, alpha=0.85 * alpha)
    txt, _ = render_token(str(int(round(yv))), 'k', 84, color)
    place(cv, txt, 540, cy - 80, 1.0, 0, alpha)

def big_number(cv, val, cx, cy, size, color, k, u):
    txt, _ = render_token(val, 'k', size, color)
    sh = txt.copy(); sh[..., :3] = 0
    sh = cv2.GaussianBlur(sh, (0, 0), 14)
    sc = 0.8 + 0.2 * k
    place(cv, sh, cx + 12, cy + 20, sc, 0, 0.7 * min(1, k))
    place(cv, txt, cx, cy, sc, 0, min(1, k))

# ---------------------------------------------------------------- планы
def tl_stage(i):
    """Станции линии лет на плане i: (номер, время прихода)."""
    st = [(0, WI(3) + 0.05)]
    if i >= 4:
        st.append((1, WI(15)))
    if i >= 8:
        st.append((2, WI(25)))
    return st

def shot(i, t):
    """v2 (правило монтажа 22.12 21:10): движется только то, что рисуется, появляется, раскрывается, исчезает или ведёт взгляд.
    Приехало — встало. Камера не дрейфует и не толкается, город стоит, полупрозрачных призраков нет — вместо них контур, который рисуется."""
    t0, t1, world = SHOTS[i]
    cv = bp.bg(world, t)
    dust = False
    BX, BY, BS = 540, 880, 0.66  # здание — в окне смысла (П74), над линией лет
    if i == 0:      # крючок: в темноте луч прожектора находит купол — луч ведёт взгляд и встаёт
        sx = 540 - 300 + 520 * out_expo(lin(t, 0.10, 1.00)) + 80 * out_expo(lin(t, 1.10, 2.0))
        spotlight(cv, 540, -40, sx, 1150, 260, 0.9)
        k = out_expo(lin(t, 0.15, 1.2))
        place(cv, A['dome'], BX, BY + 80, 1.0, 0, 0.18 + 0.55 * k * clamp(1 - abs(sx - 540) / 600))
    elif i == 1:    # 1939: контур цирка рисуется обходом, потом проявляется рисунок; на линии лет садится 1939
        env(cv, t)
        pc = out_cub(lin(t, t0 + 0.05, t0 + 1.15))
        fill = out_cub(lin(t, t0 + 0.85, t0 + 1.45))
        if fill > 0:
            place(cv, A['circS'], BX, BY, BS, 0, fill)
            place(cv, A['circO'], BX, BY, BS, 0, fill)
        place(cv, contour('circ', pc, INK), BX, BY, BS, 0, 1.0 - 0.6 * fill)
        timeline(cv, t, INK, tl_stage(1))
    elif i == 2:    # план манежа сверху: круги манежа и купола чертятся линией, ряды мест встают один за другим, «800»
        cv *= A['tone_mul']; cv += A['tone_add']
        MC = (540, 900)
        z = 0.80
        col_l = (INK * 0.35 + PAPER * 0.65).tolist()
        for n_, rr in enumerate(range(470, 1100, 70)):   # опилки манежа: следы-круги чертятся от центра наружу
            pr = out_cub(lin(t, t0 + 0.05 * n_, t0 + 0.05 * n_ + 0.5))
            if pr > 0:
                cv2.ellipse(cv, MC, (rr, rr), -90, 0, 360 * pr, col_l, 2, cv2.LINE_AA)
        pf = out_cub(lin(t, t0 + 0.10, t0 + 0.45))
        if pf > 0:
            ov = cv.copy()
            cv2.ellipse(ov, MC, (int(200 * z), int(200 * z)), 0, 0, 360, ACCENT.tolist(), -1, cv2.LINE_AA)
            cv2.ellipse(ov, MC, (int(150 * z), int(150 * z)), 0, 0, 360, (0.93, 0.86, 0.72), -1, cv2.LINE_AA)
            cv[:] = cv * (1 - pf) + ov * pf
        fx.ink_ellipse(cv, MC[0], MC[1], 200 * z, 200 * z, out_cub(lin(t, t0, t0 + 0.6)), INK, 6, 1.0)
        # купол сверху: 12 рёбер от кольца к центру — чертятся по одному
        for r_ in range(12):
            pr = out_cub(lin(t, t0 + 0.35 + 0.04 * r_, t0 + 0.65 + 0.04 * r_))
            if pr <= 0:
                continue
            ang = r_ * math.pi / 6
            R0, R1 = 520 * z, 300 * z
            p0 = (MC[0] + R0 * math.cos(ang), MC[1] + R0 * math.sin(ang))
            p1 = (MC[0] + (R0 - (R0 - R1) * pr) * math.cos(ang), MC[1] + (R0 - (R0 - R1) * pr) * math.sin(ang))
            cv2.line(cv, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), (INK * 0.55 + PAPER * 0.45).tolist(), 3, cv2.LINE_AA)
        fx.ink_ellipse(cv, MC[0], MC[1], 520 * z, 520 * z, out_cub(lin(t, t0 + 0.2, t0 + 0.9)), (INK * 0.55 + PAPER * 0.45), 4, 1.0)
        p = out_cub(lin(t, t0 + 0.3, t0 + 1.3))
        seats(cv, MC[0], MC[1], 240 * z, 240 * z, p, INK.tolist())
        k = spring(t, WI(7) - 0.05, 0.62)
        if k > 0:
            big_number(cv, '800', MC[0], MC[1], 120, INK, k, 0)
    elif i == 3:    # тёмный манеж: мим идёт по канату из света; кадры плёнки появляются по одному и стоят (фильм снимали здесь)
        kf = out_expo(lin(t, WI(11) - 0.2, WI(11) + 0.4))
        if kf > 0:
            def fr(cx, cy):
                mime(cv, cx, cy + 60, 0.26, 1.2 + cx * 0.01, 'walk', (0.30, 0.26, 0.22), kf)
            film_strip(cv, 1000, 400, (0.08, 0.07, 0.06), fr, kf)
        spotlight(cv, 540, -40, 540, 1200, 300, 0.85)
        rope_y = 1230
        cv2.line(cv, (0, rope_y + 20), (W, rope_y - 20), (1.0, 0.92, 0.72), 5, cv2.LINE_AA)
        stp = (t - t0) / 0.62                         # шаг за шагом: каждый шаг — толчок и мягкая постановка ноги
        nst = max(1.0, (t1 + 0.6 - t0) / 0.62)
        fr_ = stp - math.floor(stp)
        mx = 180 + 720 * clamp((math.floor(stp) + out_cub(fr_)) / nst)
        mime(cv, mx, rope_y - 20 * (mx - 540) / 540, 0.95, math.pi * (math.floor(stp) + out_cub(fr_)), 'walk', LIGHT)
    elif i == 4:    # снова здание; линия лет дочерчивается до 2012 — дрожь перед ударом
        env(cv, t)
        shake = 6 * math.sin(t * 61) * lin(t, WI(16) - 0.3, t1)
        place(cv, A['circS'], BX + shake, BY, BS, 0)
        place(cv, A['circO'], BX + shake, BY, BS, 0)
        timeline(cv, t, INK, tl_stage(4))
    elif i in (5, 6):   # купол осыпается (лето), потом стены (осень); на месте обрушенного рисуется пунктирный контур
        env(cv, t)
        pg = out_cub(lin(t, WI(17) + 0.3, WI(17) + 1.3)) if i == 5 else 1.0
        place(cv, contour('dome', pg, INK, dashed=True), BX, BY, BS, 0, 1.0)
        if i == 6:
            pw = out_cub(lin(t, WI(19) + 0.4, WI(19) + 1.4))
            place(cv, contour('circ', pw, INK, dashed=True), BX, BY, BS, 0, 1.0)
        if i == 5:
            place(cv, A['drum'], BX, BY, BS, 0)
        tiles = A['tiles_dome'] + (A['tiles_drum'] if i == 6 else [])
        for tl in tiles:
            k = lin(t, tl['t0'], tl['t0'] + 0.9)
            if k >= 1:
                continue
            x = BX + tl['x'] * BS + tl['dx'] * out_cub(k)
            y = BY + tl['y'] * BS + tl['dy'] * k * k
            place(cv, tl['img'], x, y, BS * (1 - 0.3 * k), tl['r'] * k, 1 - k ** 3)
        timeline(cv, t, INK, tl_stage(5))
        dust = True    # пыль — от обрушения
    elif i == 7:    # годы без цирка: на месте здания — пунктир контура, линия лет идёт пунктиром к 2025
        spotlight(cv, 540, -40, 540, 1160, 330, 0.55)     # пустое место в луче: свет стоит, не ездит
        place(cv, contour('circ', 1.0, WARM, dashed=True), BX, BY, BS, 0, 1.0)
        st = tl_stage(4) + [(2, t1 + 0.9)]
        timeline(cv, t, LIGHT, [s_ for s_ in st if s_[0] < 2])
        # пунктир к 2025 чертится весь план: годы идут (точку 2025 ставит следующий план)
        p = out_cub(lin(t, t0 + 0.15, t1 - 0.1))
        x0, x1 = TL_X[1], TL_X[1] + (TL_X[2] - TL_X[1]) * p
        for xa in np.arange(x0, x1, 28.0):
            cv2.line(cv, (int(xa), TL_Y), (int(min(xa + 16, x1)), TL_Y), LIGHT.tolist(), 5, cv2.LINE_AA)
    elif i == 8:    # новое здание растёт из линии земли, обвод кистью на «նոր շենքում»; 2025 садится на линию лет
        env(cv, t, 300)
        g = out_expo(lin(t, t0 + 0.1, t0 + 1.4))
        h_ = A['glass'].shape[0]
        crop = A['glass'].copy()
        cut = int(h_ * (1 - g))
        crop[:cut] = 0
        place(cv, A['glassS'], BX, BY + 20, BS, 0, g)
        place(cv, crop, BX, BY + 20, BS, 0)
        if g < 0.999:
            yline = BY + 20 + (cut - 450) * BS
            fx.taper_stroke(cv, np.array([[BX - 360 * BS, yline], [BX + 360 * BS, yline]], np.float32), 1.0, ACCENT, 8, 0.9)
        fx.ink_ellipse(cv, BX, BY + 40, 430 * BS, 400 * BS, out_expo(lin(t, WI(27) - 0.1, WI(27) + 0.5)), ACCENT, 11, 0.95)
        timeline(cv, t, INK, tl_stage(8))
        for xa in np.arange(TL_X[1], TL_X[2], 28.0):   # пунктир лет без цирка остаётся
            cv2.line(cv, (int(xa), TL_Y), (int(min(xa + 16, TL_X[2])), TL_Y), INK.tolist(), 5, cv2.LINE_AA)
    elif i == 9:    # финал-память: луч сужается на мима и встаёт, ряды мест загораются и стоят, контур купола над манежем
        spotlight(cv, 540, -40, 560, 1120, 300 - 150 * out_cub(lin(t, t0, t0 + 0.9)), 0.95)
        cv2.ellipse(cv, (540, 1160), (400, 86), 0, 0, 360, (0.30, 0.20, 0.14), 6, cv2.LINE_AA)
        place(cv, contour('dome', out_cub(lin(t, t0 + 0.3, t0 + 1.3)), (0.92, 0.86, 0.76)), 540, 720, 0.62, 0, 1.0)
        seats(cv, 540, 1160, 430, 92, 0.15 + 0.85 * out_cub(lin(t, t0 + 0.2, t0 + 1.4)), (WARM * 0.55).tolist(), rows=4, per=90)
        mime(cv, 600, 1160, 0.85, 0.0, "sit", LIGHT)
        mime(cv, 330, 1245, 0.48, 1.0, "sit", WARM * 0.85, 0.9)   # ребёнок в первом ряду (силуэт без лица)
    elif i == 10:   # девиз текстом и chka.am: появляются и стоят; под ними — контур старого цирка
        uu = out_cub(lin(t, t0, t0 + 1.0))
        spotlight(cv, 540, -40, 540, 1120, 150 + 60 * uu, 0.55 * (1 - 0.4 * uu))
        place(cv, contour('circ', 1.0, WARM), 540, 1140, 0.52, 0, 0.85 * uu)
        M = len(J) - 3
        k1 = spring(t, min(WI(M) - 0.02, t0 + 0.08), 0.62)
        k2 = spring(t, WI(M + 1) - 0.02, 0.62)
        a1, _ = render_token('Չկա,', 'k', 150, LIGHT)
        a2, _ = render_token('բայց կա։', 'k', 150, WARM)
        place(cv, a1, 540, 530 - 40 * (1 - min(1, k1)), 1.1, 0, min(1, k1))
        place(cv, a2, 540, 690 - 40 * (1 - min(1, k2)), 1.1, 0, min(1, k2))
        ks = out_cub(lin(t, WI(M + 2) + 0.3, WI(M + 2) + 0.7))   # адрес проявляется целиком
        if ks > 0:
            s_img, _ = render_token('chka.am', 'n', 64, (0.85, 0.80, 0.72))
            place(cv, s_img, 540, 860 + 16 * (1 - ks), 1, 0, ks)
    bp.post(cv, t, world, dust)
    return cv

def frame(t):
    idx = max(i for i, s in enumerate(SHOTS) if s[0] <= t)
    cv = None
    world = SHOTS[idx][2]
    for j, (kind, d) in TRANS.items():
        c = SHOTS[j][0]
        if c - d / 2 <= t < c + d / 2:
            p = out_cub((t - (c - d / 2)) / d)   # переход: быстрый старт, мягкая посадка
            a, b = shot(j - 1, t), shot(j, t)
            cv = {'perlin': bp.tr_perlin, 'push': bp.tr_push, 'gray': bp.tr_gray}[kind](a, b, p)
            world = SHOTS[j][2] if p >= 0.5 else SHOTS[j - 1][2]
            break
    if cv is None:
        cv = shot(idx, t)
    # v2: камера стоит — ни рывков на склейках, ни толчков на словах, ни «дыхания» (правило монтажа 22.12 21:10)
    cv = np.ascontiguousarray(cv)
    draw_text(cv, t, world)      # текст — верхний слой (П73)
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

def _set_args(a):
    global ARGS
    ARGS = a
    bp.ARGS = a

def main():
    global SHOTS, END, WD
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--still', type=float, nargs='*')
    ap.add_argument('--window', action='store_true')
    a = ap.parse_args()
    _set_args(a)
    if a.still:
        init_assets()
        for t in a.still:
            im = Image.fromarray(frame(t))
            if a.window:
                ImageDraw.Draw(im).rectangle([SAFE[0], SAFE[2], SAFE[1], SAFE[3]], outline=(0, 160, 255), width=4)
            im.save(os.path.join(a.work, f'still-{t:05.2f}.jpg'), quality=88)
        print('shots', [(round(s0, 2), round(s1, 2), w) for s0, s1, w in SHOTS], 'end', round(END, 2))
        return
    WD = json.load(open(a.words))['words']
    SHOTS, END = build_shots()
    nf = int(END * FPS)
    n = a.procs * 2
    bounds = [nf * i // n for i in range(n + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(a.work, f'seg{i:02d}.mp4')) for i in range(n)]
    with Pool(a.procs, initializer=_set_args, initargs=(a,)) as pool:
        segs = pool.map(render_range, jobs)
    lst = os.path.join(a.work, 'segs.txt')
    with open(lst, 'w') as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy',
                    os.path.join(a.work, 'video.mp4')], check=True)
    print('video ok', round(END, 2))

if __name__ == '__main__':
    main()
