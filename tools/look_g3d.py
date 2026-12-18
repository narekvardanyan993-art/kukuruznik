#!/usr/bin/env python3
"""Вид роликов «Галерея 3D» (выбор Нарека 18.12 13:40: вариант A + схема улицы D; образцы report/afrikyan/look-a2/) —
вид по умолчанию шаблона tools/look_ac.py с r32 (сцена без ключа "style" или "style": "gallery3d"; прежний — "style": "flat").

Что делает (docs/STUDIO.md §23):
- ФОТО ВО ВЕСЬ ЭКРАН НЕТ: каждый план — отпечатки-карточки внутри окна смысла MEAN (x 120–880, y 300–1240); план «во весь
  экран» сцены (view full) рисуется отпечатком «print»: предмет снимка (subject) целиком на главной карточке;
- фон: тёплый светлый градиент со светом сверху-слева, зерно бумаги (content/look/grain.png, 10 %, умножение), мягкая виньетка;
  по краям кадра ничего нет;
- глубина: карточка — 3D-плоскость (перспектива 1800 px, rotateZ/Y/X 3–10°), толщина края, тень 4 слоями (как mock-A2), блик-градиент
  по фото; задние карточки лежат СЗАДИ главной (translateZ −60) и выглядывают внутри окна; камера «дышит» 1,00 → 1,04 за план,
  задние двигаются вдвое медленнее (параллакс);
- плавность: появление — пружина без перелёта 0,55–0,65 с (сдвиг + масштаб + прозрачность вместе), уход тоже анимирован: на
  склейке старая стопка уходит (0,5 с), новая входит; переход главной карточки назад — пружина 0,6 с;
- звук: у каждого появления и ухода свой мягкий звук (вход и уход разные, один звук подряд не повторяется) — события events(),
  проверка law_ac С71 (появление/уход без звука — красный).
Рисунок/фото здания код не дорисовывает: только двигает, режет, смешивает; графика (схема, плашки, тени) — кодом (CLAUDE.md §4).
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

L = None            # модуль look_ac (ставит look_ac._g3d(): один и тот же модуль и в главном процессе, и в рабочих)

ROOT = Path(__file__).resolve().parents[1]
W, H = 1080, 1920
GRAIN = ROOT / 'content/look/grain.png'
PERSP = 1800.0                  # perspective: 1800px (mock-A2)
PO = (540.0, 960.0)             # perspective-origin — центр кадра
CC = (500.0, 640.0)             # центр «дыхания» камеры
BREATH = 0.04                   # наезд 1,00 → 1,04 за план
DRIFT = 10.0                    # и медленный подъём на 10 px
BACK_DEPTH = 0.5                # задние карточки двигаются вдвое медленнее (параллакс)
BACK_Z = -60.0
EXIT = 0.5                      # уход старой стопки на склейке
ENTER = 0.65                    # пружина влёта главной карточки
BACK_ENTER = 0.55
MOVE = 0.6
FRONT_W_MAX = 620.0
FRONT_TOP = 318.0
PAD_TEX = 3
CARD_PAPER = (255, 250, 242)
EDGE_B, EDGE_R = (232, 220, 198), (239, 228, 209)
THICK = (206, 191, 166)
SHADOW_COL = (60, 35, 10)
SH_FRONT = ((1.0, 0.18, 0, 1), (7.0, 0.16, 0, 8), (25.0, 0.22, 0, 30), (55.0, 0.28, 0, 70))   # σ, непрозрачность, dx, dy
SH_BACK_K = 0.7
BACK_BOX = (112.0, 294.0, 888.0, 1180.0)      # задние карточки целиком здесь (выглядывают внутри окна, не у краёв кадра)
BACK_WK = 0.6                                 # ширина задней карточки к ширине главной


def bind(mod):
    global L
    L = mod


# ---------------- фон ----------------
@lru_cache(None)
def bg():
    """radial-gradient(ellipse 90% 70% at 35% 25%, #fffaf0, #f1e6d1 45%, #d9c6a6) × зерно 10 % (multiply) + виньетка (mock-A2)."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    d = np.sqrt(((x - 0.35 * W) / (0.9 * W)) ** 2 + ((y - 0.25 * H) / (0.7 * H)) ** 2)
    st = [(0.0, (255, 250, 240)), (0.45, (241, 230, 209)), (1.0, (217, 198, 166))]
    out = np.zeros((H, W, 3), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(d, [s[0] for s in st], [s[1][ch] for s in st])
    if GRAIN.exists():
        g = Image.open(GRAIN).convert('L')
        tile = np.asarray(g, np.float32) / 255.0
        reps = (math.ceil(H / tile.shape[0]), math.ceil(W / tile.shape[1]))
        gr = np.tile(tile, reps)[:H, :W]
        out *= (1 - 0.10 * (1 - gr))[..., None]
    dv = np.sqrt(((x - 0.5 * W) / (0.6 * W)) ** 2 + ((y - 0.46 * H) / (0.45 * H)) ** 2)
    va = np.interp(dv, [0.55, 1.0], [0.0, 0.22])[..., None]
    out = out * (1 - va) + np.array([90, 60, 30], np.float32) * va
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')


# ---------------- 3D: проекция и перенос текстуры ----------------
def quad(pose, w, h, rect=None):
    """Углы (или прямоугольник rect=(u0,v0,u1,v1) в пикселях текстуры) карточки w×h в позе pose → экран (перспектива)."""
    s = pose['s']
    rz, ry, rx = (math.radians(pose[k]) for k in ('rz', 'ry', 'rx'))
    cz, sz, cy_, sy_, cx_, sx_ = math.cos(rz), math.sin(rz), math.cos(ry), math.sin(ry), math.cos(rx), math.sin(rx)
    u0, v0, u1, v1 = rect if rect else (0, 0, w, h)
    out = []
    for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
        x, y, z = (u - w / 2) * s, (v - h / 2) * s, 0.0
        x, y = x * cz - y * sz, x * sz + y * cz
        y, z = y * cx_ - z * sx_, y * sx_ + z * cx_
        x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_
        X, Y, Z = pose['cx'] + x, pose['cy'] + y, pose.get('z', 0.0) + z
        k = PERSP / (PERSP - Z)
        out.append((PO[0] + (X - PO[0]) * k, PO[1] + (Y - PO[1]) * k))
    return out


def homography(src, dst):
    """3×3 H: src → dst (по 4 точкам)."""
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b.append(v)
    h = np.linalg.solve(np.array(A, np.float64), np.array(b, np.float64))
    return np.append(h, 1.0).reshape(3, 3)


def apply_h(Hm, x, y):
    v = Hm @ np.array([x, y, 1.0])
    return float(v[0] / v[2]), float(v[1] / v[2])


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)]


def _pad(tex):
    out = Image.new('RGBa', (tex.width + 2 * PAD_TEX, tex.height + 2 * PAD_TEX), (0, 0, 0, 0))
    out.paste(tex.convert('RGBa'), (PAD_TEX, PAD_TEX))
    return out


def warp(fr, tex_padded, w, h, pts, alpha=1.0, offset=(0.0, 0.0)):
    """Текстура (премноженная, с каймой PAD_TEX) на экран по 4 углам pts — с долями пикселя (перспективный перенос BICUBIC)."""
    pts = [(x + offset[0], y + offset[1]) for x, y in pts]
    x0, y0, x1, y1 = bbox(pts)
    bx0, by0 = max(0, math.floor(x0) - 2), max(0, math.floor(y0) - 2)
    bx1, by1 = min(W, math.ceil(x1) + 2), min(H, math.ceil(y1) + 2)
    if bx1 <= bx0 or by1 <= by0 or alpha <= 0.002:
        return
    src = [(PAD_TEX, PAD_TEX), (PAD_TEX + w, PAD_TEX), (PAD_TEX + w, PAD_TEX + h), (PAD_TEX, PAD_TEX + h)]
    Hm = homography([(x - bx0, y - by0) for x, y in pts], src)          # экран → текстура (так PIL и хочет)
    coef = tuple((Hm / Hm[2, 2]).flatten()[:8])
    patch = tex_padded.transform((bx1 - bx0, by1 - by0), Image.PERSPECTIVE, coef, Image.BICUBIC)
    if alpha < 0.999:
        a = np.asarray(patch, np.float32) * alpha
        patch = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), 'RGBa')
    fr.alpha_composite(patch.convert('RGBA'), (bx0, by0))


def shadow(fr, pts, alpha=1.0, back=False):
    """Тень 4 слоями (контакт → длинный мягкий хвост), форма — сама проекция карточки."""
    if alpha <= 0.002:
        return
    k = SH_BACK_K if back else 1.0
    m = 3 * SH_FRONT[-1][0] + SH_FRONT[-1][3] + 4
    x0, y0, x1, y1 = bbox(pts)
    bx0, by0 = max(0, math.floor(x0 - m)), max(0, math.floor(y0 - m))
    bx1, by1 = min(W, math.ceil(x1 + m)), min(H, math.ceil(y1 + m))
    if bx1 <= bx0 or by1 <= by0:
        return
    bw, bh = bx1 - bx0, by1 - by0
    keep = np.ones((bh, bw), np.float32)
    for sg, op, dx, dy in SH_FRONT:
        r = 1 if sg < 3 else (2 if sg < 15 else 4)
        cw, ch = math.ceil(bw / r), math.ceil(bh / r)
        lay = Image.new('L', (cw, ch), 0)
        ImageDraw.Draw(lay).polygon([((x - bx0 + dx) / r, (y - by0 + dy) / r) for x, y in pts], fill=255)
        lay = lay.filter(ImageFilter.GaussianBlur(sg / r))
        if r > 1:
            lay = lay.resize((cw * r, ch * r), Image.BILINEAR).crop((0, 0, bw, bh))
        keep *= 1 - np.asarray(lay, np.float32) / 255.0 * op * k * alpha
    A = 1 - keep
    sh = np.zeros((bh, bw, 4), np.uint8)
    sh[..., :3] = SHADOW_COL
    sh[..., 3] = np.clip(A * 255 + 0.5, 0, 255).astype(np.uint8)
    fr.alpha_composite(Image.fromarray(sh, 'RGBA'), (bx0, by0))


# ---------------- текстуры карточек ----------------
@lru_cache(None)
def _glare(iw, ih):
    """linear-gradient(125deg, белый .28 → 0 на 38 %, чёрный 0 на 70 % → .12) — блик по фото (mock-A2)."""
    y, x = np.mgrid[0:ih, 0:iw].astype(np.float32) + 0.5
    a = math.radians(125)
    dx, dy = math.sin(a), -math.cos(a)
    lg = abs(iw * dx) + abs(ih * dy)
    pos = ((x - iw / 2) * dx + (y - ih / 2) * dy) / lg + 0.5
    wa = np.interp(pos, [0.0, 0.38], [0.28, 0.0])
    ba = np.interp(pos, [0.70, 1.0], [0.0, 0.12])
    out = np.zeros((ih, iw, 4), np.float32)
    out[..., :3] = np.where((wa > 0)[..., None], 255.0, 0.0)
    out[..., 3] = (wa + ba) * 255
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), 'RGBA')


def border_of(w, h):
    return int(max(12, round(min(w, h) * 0.032)))


def frame_photo(ph, w, h):
    """Отпечаток: бумажное поле, фото, блик, кромка снизу/справа (толщина бумаги)."""
    bd = border_of(w, h)
    c = Image.new('RGBA', (w, h), CARD_PAPER + (255,))
    c.paste(ph.convert('RGB'), (bd, bd))
    c.alpha_composite(_glare(w - 2 * bd, h - 2 * bd), (bd, bd))
    d = ImageDraw.Draw(c)
    e = max(3, round(w / 160))
    d.rectangle((0, h - e, w, h), fill=EDGE_B + (255,))
    d.rectangle((w - e, 0, w, h - e), fill=EDGE_R + (255,))
    return c


@lru_cache(maxsize=128)
def photo_card(name, w, h, fx=0.5, fy=0.5, crop=None, grey=0):
    im = L.img(name)
    if crop:
        im = im.crop(tuple(crop))
    bd = border_of(w, h)
    iw, ih = w - 2 * bd, h - 2 * bd
    s = max(iw / im.width, ih / im.height)
    ox, oy = (iw - im.width * s) * fx, (ih - im.height * s) * fy
    ph = im.transform((iw, ih), Image.AFFINE, (1 / s, 0, -ox / s, 0, 1 / s, -oy / s), Image.BICUBIC)
    if grey:
        ph = Image.blend(ph, ph.convert('L').convert('RGB'), grey / 100.0)
    return _pad(frame_photo(ph, w, h))


@lru_cache(maxsize=16)
def solid(w, h):
    return _pad(Image.new('RGBA', (w, h), THICK + (255,)))


def region_tex(im, region, w, h):
    """Часть снимка region=(x0,y0,x1,y1) (пиксели im, доли пикселя) → внутреннее поле отпечатка w×h."""
    bd = border_of(w, h)
    iw, ih = w - 2 * bd, h - 2 * bd
    x0, y0, x1, y1 = region
    sx, sy = (x1 - x0) / iw, (y1 - y0) / ih
    ph = im.transform((iw, ih), Image.AFFINE, (sx, 0, x0, 0, sy, y0), Image.BICUBIC)
    return frame_photo(ph, w, h)


# ---------------- отпечаток плана «во весь экран» (print) ----------------
def _print_geom(p, w, h):
    """Область снимка (в пикселях кропа плана) для отпечатка w×h: предмет + 6 % поля, по пропорции внутреннего поля,
    в пределах показываемой части снимка (limit)."""
    sx0, sy0, sx1, sy1 = L._subject(p)
    ex0, ey0, ex1, ey1 = L._photo_ext(p)
    bd = border_of(w, h)
    ar = (w - 2 * bd) / (h - 2 * bd)
    mx, my = (sx1 - sx0) * 0.06, (sy1 - sy0) * 0.06
    rx0, ry0, rx1, ry1 = sx0 - mx, sy0 - my, sx1 + mx, sy1 + my
    cw, ch = rx1 - rx0, ry1 - ry0
    if cw / ch < ar:
        cw = ch * ar
    else:
        ch = cw / ar
    cx, cy = (rx0 + rx1) / 2, (ry0 + ry1) / 2
    k = min(1.0, (ex1 - ex0) / cw, (ey1 - ey0) / ch)
    cw, ch = cw * k, ch * k
    cx = min(ex1 - cw / 2, max(ex0 + cw / 2, cx))
    cy = min(ey1 - ch / 2, max(ey0 + ch / 2, cy))
    return cx, cy, cw, ch


def print_aspect(p):
    sx0, sy0, sx1, sy1 = L._subject(p)
    return max(0.72, min(1.45, (sx1 - sx0) / (sy1 - sy0)))


def print_region(p, e, t):
    """Область снимка в момент t: внутренний наезд — половина "zoom" сцены (камера целиком ещё «дышит» отдельно)."""
    cx, cy, cw, ch = _print_geom(p, e['w'], e['h'])
    z0, z1 = p.get('zoom', [1.0, 1.0])
    u = L.smooth((t - p['a']) / (p['b'] - p['a']))
    z = 1 + 0.5 * ((z0 + (z1 - z0) * u) - 1)
    hw, hh = cw / 2 / z, ch / 2 / z
    return cx - hw, cy - hh, cx + hw, cy + hh


def print_tex(p, e, t):
    c = p.get('crop') or (0, 0)
    if p.get('wall'):
        im = L.wall_image(p, t, full=True)
    else:
        im = L.img(p['photo'])
    x0, y0, x1, y1 = print_region(p, e, t)
    return _pad(region_tex(im, (x0 + c[0], y0 + c[1], x1 + c[0], y1 + c[1]), e['w'], e['h']))


def img_to_tex(p, e, t, x, y):
    """Пиксель кропа плана → пиксель текстуры отпечатка."""
    x0, y0, x1, y1 = print_region(p, e, t)
    bd = border_of(e['w'], e['h'])
    iw, ih = e['w'] - 2 * bd, e['h'] - 2 * bd
    return bd + (x - x0) / (x1 - x0) * iw, bd + (y - y0) / (y1 - y0) * ih


def hookcard_tex(p, e, t):
    im = L.img(p['photo'])
    bd = border_of(e['w'], e['h'])
    iw, ih = e['w'] - 2 * bd, e['h'] - 2 * bd
    z0, z1 = p.get('zoom', [1.0, 1.0])
    z = z0 + (z1 - z0) * L.smooth((t - p['a']) / (p['b'] - p['a']))
    s = max(iw / im.width, ih / im.height)
    cw, ch = iw / s / z, ih / s / z
    ax, ay = p.get('anchor', [0.5, 0.5])
    cx = min(im.width - cw / 2, max(cw / 2, ax * im.width))
    cy = min(im.height - ch / 2, max(ch / 2, ay * im.height))
    return _pad(region_tex(im, (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2), e['w'], e['h']))


# ---------------- схема улицы D (Vid-D / mock-D) ----------------
S_RED = (200, 65, 43)
S_GRID = (120, 100, 70)


def scheme_times(sm, enter):
    road = max(float(sm['road_at']), enter + 0.15)
    house = max(float(sm['house_at']), road + 0.5)
    line = max(float(sm.get('widen_at', house + 0.6)), house + 0.5)
    fill = line + 0.75
    dim = max(float(sm.get('dim_at', fill + 0.6)), fill + 0.3)
    hit = max(float(sm.get('hit_at', dim + 0.6)), dim + 0.4)
    fade = hit + 0.55
    return dict(road=road, label=road + 0.45, house=house, line=line, fill=fill, dim=dim, hit=hit, fade=fade)


def _pill(d, x, y, txt, size, bgc, k, S):
    """Плашка-«таблетка» с белым текстом; k — пружина появления (масштаб 0,85 → 1 + прозрачность)."""
    if k <= 0:
        return None
    tw = L.tlen(txt, size)
    top, bot = L.ink_band(size)
    ph, pw = (bot - top) + 2 * 12, tw + 44
    sc = 0.85 + 0.15 * k
    cx, cy = x + pw / 2, y + ph / 2
    w2, h2 = pw / 2 * sc, ph / 2 * sc
    a = int(255 * L.clamp(k * 1.6))
    d.rounded_rectangle(((cx - w2) * S, (cy - h2) * S, (cx + w2) * S, (cy + h2) * S), h2 * S, fill=bgc + (a,))
    return (cx, cy, sc, a, tw, top, bot)


def scheme_tex(sm, t, side):
    """Карта на карточке (740 единиц дизайна → side px): сетка, улица с разметкой, красная пунктирная граница расширения,
    полоса закрашивается, дом-блок с объёмной тенью (фото дома умножением), плашки «Տերյան» и «+4 մ», стрелка."""
    T = sm['_t']
    U = 740.0
    S = 2
    k = side / U * S                       # единица дизайна → пиксели холста (×2 для сглаживания)
    cv = Image.new('RGBA', (side * S, side * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(cv)
    d.rounded_rectangle((0, 0, side * S - 1, side * S - 1), 28 * k, fill=(247, 241, 230, 255))
    g = Image.new('RGBA', cv.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for v in range(60, int(U), 60):
        gd.line((v * k, 0, v * k, side * S), fill=S_GRID + (18,), width=max(1, int(k)))
        gd.line((0, v * k, side * S, v * k), fill=S_GRID + (18,), width=max(1, int(k)))
    cv.alpha_composite(g)
    # улица прорисовывается сверху вниз
    kr = L.smooth((t - T['road']) / 0.6)
    if kr > 0:
        yb = -20 + 800 * kr
        d.rounded_rectangle((430 * k, -20 * k, 660 * k, yb * k), 12 * k, fill=(201, 191, 174, 255))
        for yy in range(0, int(yb) - 40, 80):
            d.rectangle((542 * k, (yy + 40) * k, 548 * k, min(yb, yy + 80) * k), fill=(255, 255, 255, 255))
    # полоса расширения закрашивается (сверху вниз) после того, как проведена граница
    kf = L.smooth((t - T['fill']) / 0.6)
    if kf > 0:                             # полупрозрачная заливка — отдельным слоем (ImageDraw на RGBA не смешивает)
        fl = Image.new('RGBA', cv.size, (0, 0, 0, 0))
        ImageDraw.Draw(fl).rectangle((300 * k, 0, 430 * k, U * kf * k), fill=S_RED + (int(255 * 0.16),))
        cv.alpha_composite(fl)
    # дом: блок с объёмной тенью, фото дома умножением; на «hit» краснеет, потом мягко сдвигается и гаснет
    kh = L.spring(t - T['house'], 0.55)
    if kh > 0:
        hit = L.smooth((t - T['hit']) / 0.4)
        fade = L.smooth((t - T['fade']) / 0.8)
        sc = 1.12 - 0.12 * kh
        ha = L.clamp(kh * 1.7) * (1 - 0.6 * fade)
        hx0, hy0, hx1, hy1 = 120, 250, 450, 480
        cx, cy = (hx0 + hx1) / 2 - 14 * fade, (hy0 + hy1) / 2 + 6 * fade
        hw, hh = (hx1 - hx0) / 2 * sc, (hy1 - hy0) / 2 * sc
        box = ((cx - hw) * k, (cy - hh) * k, (cx + hw) * k, (cy + hh) * k)
        lay = Image.new('RGBA', cv.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        sh_off = (16 * k * kh, 22 * k * kh)
        ld.rounded_rectangle((box[0] + sh_off[0], box[1] + sh_off[1], box[2] + sh_off[0], box[3] + sh_off[1]), 10 * k,
                             fill=(120, 60, 40, int(255 * 0.35 * ha)))
        soft = Image.new('L', cv.size, 0)
        ImageDraw.Draw(soft).rounded_rectangle((box[0], box[1] + 30 * k, box[2], box[3] + 30 * k), 10 * k, fill=int(255 * 0.35 * ha))
        soft = soft.filter(ImageFilter.GaussianBlur(26 * k))
        sl = Image.new('RGBA', cv.size, (60, 30, 10, 0))
        sl.putalpha(soft)
        cv.alpha_composite(sl)
        cv.alpha_composite(lay)
        base = np.array([184, 115, 90], np.float32) * (1 - 0.25 * hit) + np.array(S_RED, np.float32) * 0.25 * hit
        bw_, bh_ = int(round(box[2] - box[0])), int(round(box[3] - box[1]))
        if bw_ > 2 and bh_ > 2:
            ph = photo_card_plain(sm.get('photo') or 'afr_03_yerevan_house_of_afrikyans_panoramio.jpg', bw_, bh_)
            arr = np.asarray(ph, np.float32) / 255.0
            mul = base * (1 - 0.55 + 0.55 * arr)                # фото умножением с непрозрачностью .55
            blk = np.zeros((bh_, bw_, 4), np.float32)
            blk[..., :3] = mul
            msk = Image.new('L', (bw_, bh_), 0)
            ImageDraw.Draw(msk).rounded_rectangle((0, 0, bw_ - 1, bh_ - 1), 10 * k, fill=255)
            blk[..., 3] = np.asarray(msk, np.float32) * ha
            cv.alpha_composite(Image.fromarray(np.clip(blk + 0.5, 0, 255).astype(np.uint8), 'RGBA'),
                               (int(round(box[0])), int(round(box[1]))))
    # красная пунктирная граница проводится сверху вниз
    kl = L.smooth((t - T['line']) / 0.7)
    if kl > 0:
        yy = 0.0
        while yy < U * kl:
            d.rectangle((297 * k, yy * k, 303 * k, min(yy + 14, U * kl) * k), fill=S_RED + (255,))
            yy += 24
    # стрелка (дом → в новую проезжую часть)
    ka = L.smooth((t - T['dim'] - 0.15) / 0.4)
    if ka > 0:
        xe = 330 + (410 - 330) * ka
        d.line((330 * k, 380 * k, xe * k, 380 * k), fill=S_RED + (255,), width=int(16 * k))
        d.ellipse(((330 - 8) * k, (380 - 8) * k, (330 + 8) * k, (380 + 8) * k), fill=S_RED + (255,))
        if ka > 0.6:
            a = int(255 * L.smooth((ka - 0.6) / 0.4))
            hx = xe - 15
            d.polygon([(hx * k, 352 * k), ((hx + 45) * k, 380 * k), (hx * k, 408 * k)], fill=S_RED + (a,))
    labels = []
    kt = L.spring(t - T['label'], 0.5)
    pt = _pill(d, 470, 40, sm.get('label', 'Տերյան'), 44, (29, 25, 22), kt, S * side / U)
    if pt:
        labels.append(('label-street', pt, 44, sm.get('label', 'Տերյան')))
    kd = L.spring(t - T['dim'], 0.5)
    dim_txt = '+' + sm.get('dim', '4 մ').lstrip('+')
    pd_ = _pill(d, 250, 520, dim_txt, 40, S_RED, kd, S * side / U)
    if pd_:
        labels.append(('label-dim', pd_, 40, dim_txt))
    out = cv.resize((side, side), Image.LANCZOS)
    od = ImageDraw.Draw(out)
    boxes = []
    for lid, (cx, cy, sc, a, tw, top, bot), size, txt in labels:
        ks = side / U
        fs = size * ks * sc
        msk = Image.new('L', out.size, 0)
        L.draw_text(ImageDraw.Draw(msk), (cx * ks - tw * ks * sc / 2, cy * ks - (bot - top) * ks * sc / 2 - top * ks * sc), txt, max(8, int(round(fs))), a)
        wl = Image.new('RGBA', out.size, (255, 255, 255, 0))
        wl.putalpha(msk)
        out.alpha_composite(wl)
        boxes.append((lid, a / 255.0))
    # закруглённые углы карточки — альфа
    m = Image.new('L', out.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, side - 1, side - 1), 28 * side / U, fill=255)
    out.putalpha(m)
    d2 = ImageDraw.Draw(out)
    e = max(3, round(side / 160))
    d2.rectangle((28 * side / U, side - e, side - 28 * side / U, side), fill=EDGE_B + (255,))
    return _pad(out), boxes


@lru_cache(maxsize=32)
def photo_card_plain(name, w, h):
    im = L.img(name)
    s = max(w / im.width, h / im.height)
    ox, oy = (w - im.width * s) / 2, (h - im.height * s) / 2
    return im.transform((w, h), Image.AFFINE, (1 / s, 0, -ox / s, 0, 1 / s, -oy / s), Image.BICUBIC)


# ---------------- раскладка сцены ----------------
def hook_top(scene, p):
    hk = p['hook']
    q = [w for w in scene.words if w['s'] < p['b'] - 0.01]
    size = int(hk.get('size', 84))
    lines, k = [], 0
    for n in hk['lines']:
        lines.append(q[k:k + n])
        k += n
    lines = [l for l in lines if l]
    while size > 64 and max(L.line_width(l, size, scene.keys) for l in lines) + 2 * L.MARGIN > L.MAX_LINE_W:
        size -= 2
    top, bot = L.ink_band(size)
    lh = (bot - top) + 2 * L.MARGIN + 8
    return int(hk.get('bottom', L.SAFE['y1'] - 14)) - len(lines) * lh + 8


def _breath(pose, u, d):
    zb = 1 + BREATH * u * d
    q = dict(pose)
    q['cx'] = CC[0] + (pose['cx'] - CC[0]) * zb
    q['cy'] = CC[1] + (pose['cy'] - CC[1]) * zb - DRIFT * u * d
    q['s'] = pose['s'] * zb
    return q


def _fit_front(w0, h0, bottom, rz, ry, rx):
    """Размер и центр главной карточки: целиком в окне смысла (x 132–868, y 318–bottom) на всём «дыхании» плана."""
    aw, ah = (L.MEAN['x1'] - L.MEAN['x0']) - 2 * 16, bottom - FRONT_TOP
    ar = w0 / h0
    w = min(FRONT_W_MAX, aw / 1.1)
    h = w / ar
    if h > ah / 1.1:
        h = ah / 1.1
        w = h * ar
    for _ in range(40):
        cy = (FRONT_TOP + bottom) / 2
        pose = dict(cx=CC[0], cy=cy, s=1.0, rz=rz, ry=ry, rx=rx, z=0.0)
        ok = True
        for u in (0.0, 1.0):
            b = bbox(quad(_breath(pose, u, 1.0), w, h))
            if b[0] < L.MEAN['x0'] + 14 or b[2] > L.MEAN['x1'] - 14 or b[1] < L.MEAN['y0'] + 12 or b[3] > bottom:
                ok = False
        if ok:
            break
        w, h = w * 0.97, h * 0.97
    return int(round(w)), int(round(h)), CC[0], cy


SLOTS = {   # задние места: (доля ширины/высоты главной от её центра, rz, ry, rx)
    'TR': (0.40, -0.42, 8, -10, 4),
    'BL': (-0.40, 0.40, -8, 8, 4),
    'TL': (-0.40, -0.44, -6, 9, 3),
    'BR': (0.40, 0.42, 6, -9, 3),
}


def slot_of(cx, cy):
    top = cy < 700
    right = cx >= 540
    return ('TR' if right else 'TL') if top else ('BR' if right else 'BL')


def _back_pose(fbox, slot, n, w, h, s):
    fcx, fcy, fw, fh = fbox
    fx, fy, rz, ry, rx = SLOTS[slot]
    sx = 1 if fx > 0 else -1
    pose = dict(cx=fcx + fx * fw + sx * 14 * n, cy=fcy + fy * fh + 12 * n, s=s, rz=rz + 3 * n * sx, ry=ry, rx=rx, z=BACK_Z)
    for _ in range(3):                       # целиком в BACK_BOX на всём «дыхании»
        dx = dy = 0.0
        for u in (0.0, 1.0):
            b = bbox(quad(_breath(pose, u, BACK_DEPTH), w, h))
            if b[0] < BACK_BOX[0]:
                dx = max(dx, BACK_BOX[0] - b[0])
            if b[2] > BACK_BOX[2]:
                dx = min(dx, BACK_BOX[2] - b[2])
            if b[1] < BACK_BOX[1]:
                dy = max(dy, BACK_BOX[1] - b[1])
            if b[3] > BACK_BOX[3]:
                dy = min(dy, BACK_BOX[3] - b[3])
        if not dx and not dy:
            break
        pose['cx'] += dx * 1.04
        pose['cy'] += dy * 1.04
    return pose


def _auto_backs(scene, i, p):
    """Задние карточки для плана-отпечатка: снимки из соседних планов сцены (не главный), детерминированно."""
    if p.get('backs') is not None:
        return list(p['backs'])
    names = []
    for j in list(range(i + 1, len(scene.plans))) + list(range(i - 1, -1, -1)):
        q = scene.plans[j]
        for c in q.get('cards') or []:
            if c['name'] not in names and c['name'] != p.get('photo'):
                names.append(c['name'])
        if q.get('photo') and q['photo'] not in names and q['photo'] != p.get('photo'):
            names.append(q['photo'])
    return names[:2]


def fit_scene(scene):
    """Сцена в координатах прежнего кадра → раскладка «Галереи 3D» (один раз). Голос, тайминг и тексты не трогаются."""
    ry_seq = [-7.0, 6.0, -6.0, 7.0, -5.0, 6.5]
    for i, p in enumerate(scene.plans):
        if p.get('_g'):
            continue
        a = p['a'] if i else -1.0                # кадр 0 — всё уже на месте (обложка)
        bottom = L.PAPER_MAIN_BOTTOM
        if p['view'] == 'full' and p.get('hook'):
            bottom = min(bottom, hook_top(scene, p) - 22)
        entries = []
        fronts = []
        nfront = [0]

        def front(kind, name, w0, h0, enter, rot=0.0, frm=(0.0, -1.0), spin=0.0, **kw):
            ry = ry_seq[(i + nfront[0]) % len(ry_seq)]
            nfront[0] += 1
            rz = max(-2.5, min(2.5, float(rot)))
            w, h, cx, cy = _fit_front(w0, h0, bottom, rz, ry, 3.0)
            e = dict(kind=kind, name=name, w=w, h=h, enter=enter, slot0='F', frm=frm, spin=spin,
                     F=dict(cx=cx, cy=cy, s=1.0, rz=rz, ry=ry, rx=3.0, z=0.0), d0=1.0, **kw)
            entries.append(e)
            fronts.append(e)
            return e
        if p['view'] == 'full':      # влёт снизу и коротко: предмет и во время влёта — в окне смысла (С70)
            # над крючком (3 строки) места по высоте мало — отпечаток шире: больше той же стены вокруг предмета (С63/3С: кадр не пустой)
            ar = max(print_aspect(p), 1.15) if p.get('hook') else print_aspect(p)
            front('print', p['photo'], ar, 1.0, a, frm=(0.0, 1.0), id='print@' + str(p['a']), small=True)
        elif p['view'] == 'card':
            cd = p['card']
            front('hookcard', p['photo'], cd['w'], cd['h'], a, rot=cd.get('rot', 0.0), frm=(0.0, 1.0), id='hook-card', small=True)
        sm = p.get('scheme')
        if sm:
            en = max(float(sm['at']), a)
            e = front('scheme', 'scheme', 1.0, 1.0, en, frm=tuple(sm.get('from', (-900, 0))), spin=-6,
                      id='scheme@' + str(sm['at']), main_until=sm.get('main_until'))
            sm['_t'] = scheme_times(sm, en)
            if sm.get('main_until') is not None:
                e['moves'] = [dict(at=float(sm['main_until']), slot=slot_of(sm['cx'], sm['cy']), s=None)]
        unders = [c for c in p.get('cards') or [] if c.get('under')]
        mains = [c for c in p.get('cards') or [] if not c.get('under')]
        for c in mains:
            en = max(float(c['at']), a)
            e = front('photo', c['name'], c['w'], c['h'], en, rot=c.get('rot', 0.0), frm=tuple(c.get('from', (0, 900))),
                      spin=float(c.get('spin', -12)), id=c['name'] + '@' + str(c['at']), fx=c.get('fx', 0.5), fy=c.get('fy', 0.5),
                      crop=tuple(c['crop']) if c.get('crop') else None, main_until=c.get('main_until'), grey_at=c.get('grey_at'))
            mv = []
            for m in c.get('moves') or []:
                if 400 <= m['cy'] <= 900 and 300 <= m['cx'] <= 780:          # «осесть / чуть крупнее» — остаётся главной
                    mv.append(dict(at=float(m['at']), slot='F', s=float(m.get('s', 1.0)), rot=m.get('rot')))
                else:
                    mv.append(dict(at=float(m['at']), slot=slot_of(m['cx'], m['cy']), s=None))
            e['moves'] = mv
        # задние: из подложек сцены — одна сверху и одна снизу (как Vid-A2), у отпечатков — из соседних планов
        backs = []
        if unders:
            top = [c for c in unders if c['cy'] < 700]
            bot = [c for c in unders if c['cy'] >= 700]
            for c in (top[:1] + bot[:1]):
                backs.append((c['name'], slot_of(c['cx'], c['cy']), c.get('fx', 0.5), c.get('fy', 0.5)))
        elif p['view'] == 'full':
            for name, sl in zip(_auto_backs(scene, i, p), ('TR', 'BL')):
                backs.append((name, sl, 0.5, 0.5))
        ref = fronts[0] if fronts else None
        fbox = (ref['F']['cx'], ref['F']['cy'], ref['w'], ref['h']) if ref else (CC[0], 630.0, 560.0, 440.0)
        bw = int(round(fbox[2] * BACK_WK))
        bh = int(round(bw * 0.78))
        occ = {}
        for j, (name, sl, fx, fy) in enumerate(backs):
            n = occ.get(sl, 0)
            occ[sl] = n + 1
            en = a if a < 0 else p['a'] + 0.18 + 0.12 * j
            entries.insert(j, dict(kind='photo', name=name, w=bw, h=bh, enter=en, slot0=sl, back=True, fx=fx, fy=fy, crop=None,
                                   id=name + '@back' + str(p['a']), d0=BACK_DEPTH, moves=[],
                                   B=_back_pose(fbox, sl, n, bw, bh, 1.0)))
        for e in fronts:
            for m in e.get('moves') or []:
                if m['slot'] == 'F':
                    continue
                n = occ.get(m['slot'], 0)
                occ[m['slot']] = n + 1
                s = bw / e['w']
                m['pose'] = _back_pose(fbox, m['slot'], n, e['w'], e['h'], s)
        p['_g'] = dict(entries=entries, a=a, bottom=bottom, fbox=fbox)
        # иконки, печать, письмо — в окне смысла (как раньше в режиме окна)
        _fit_marks(p, ref)


def _fit_marks(p, ref):
    if p['view'] == 'full':
        for ic in p.get('icons') or []:          # место на снимке → на отпечатке → в окно смысла
            try:
                s0, ox0, oy0 = L.full_cam0(p, p['a'])
                x, y = (ic['cx'] - ox0) / s0, (ic['cy'] - oy0) / s0
                tx, ty = img_to_tex(p, ref, p['a'] + 0.7, x, y)
                Hm = homography([(0, 0), (ref['w'], 0), (ref['w'], ref['h']), (0, ref['h'])], quad(ref['F'], ref['w'], ref['h']))
                sx, sy = apply_h(Hm, tx, ty)
            except Exception:
                sx, sy = L._map_paper(ic['cx'], ic['cy'])
            ic['cx'], ic['cy'] = L._into_mean(sx, sy, *L._icon_half(ic))
        return
    for key in ('stamp', 'letter'):
        if p.get(key):
            p[key]['cx'], p[key]['cy'] = L._map_paper(p[key]['cx'], p[key]['cy'])
    if p.get('stamp'):
        st = p['stamp']
        src = L.stamp_src(st['text'])
        st['cx'], st['cy'] = L._into_mean(st['cx'], st['cy'], *L._half(src.width, src.height, st['rot'], 1.0, 4))
    for ic in p.get('icons') or []:
        ic['cx'], ic['cy'] = L._map_paper(ic['cx'], ic['cy'])
        ic['cx'], ic['cy'] = L._into_mean(ic['cx'], ic['cy'], *L._icon_half(ic))
    if p['view'] == 'card':
        p['card']['cx'] = ref['F']['cx']          # субтитр по центру карточки (С64)
        p['card']['cy'] = ref['F']['cy']


# ---------------- позы во времени ----------------
def _lerp(a, b, k):
    out = dict(a)
    for key in ('cx', 'cy', 's', 'rz', 'ry', 'rx', 'z', 'al', 'd'):
        out[key] = a.get(key, 1.0) + (b.get(key, 1.0) - a.get(key, 1.0)) * k
    return out


def entry_pose(e, t):
    """Поза записи в момент t (без «дыхания»): влёт → место → переходы (назад в стопку / осесть); moving."""
    if e.get('back'):
        land = dict(e['B'], al=1.0, d=BACK_DEPTH)
        fcx, fcy = CC
        vx, vy = land['cx'] - fcx, land['cy'] - fcy
        n = math.hypot(vx, vy) or 1.0
        start = dict(land, cx=land['cx'] + 60 * vx / n, cy=land['cy'] + 60 * vy / n, s=land['s'] * 0.9, al=0.0)
        k = L.spring(t - e['enter'], BACK_ENTER)
        pose = _lerp(start, land, k)
        pose['al'] = L.smooth(min(1.0, k * 1.8))
        return pose, t < e['enter'] + BACK_ENTER
    land = dict(e['F'], al=1.0, d=1.0)
    fx, fy = e.get('frm') or (0.0, -1.0)
    n = math.hypot(fx, fy) or 1.0
    sh = 60.0 if e.get('small') else 170.0
    start = dict(land, cx=land['cx'] + sh * fx / n, cy=land['cy'] + sh * fy / n, s=0.92, al=0.0,
                 rz=land['rz'] + 0.4 * float(e.get('spin') or 0.0), ry=land['ry'] + (8 if land['ry'] < 0 else -8))
    k = L.spring(t - e['enter'], ENTER)
    pose = _lerp(start, land, k)
    pose['al'] = L.smooth(min(1.0, k * 1.8))
    moving = t < e['enter'] + ENTER
    for m in e.get('moves') or []:
        km = L.spring(t - m['at'], MOVE)
        if km <= 0:
            break
        if m['slot'] == 'F':
            tgt = dict(pose, s=float(m.get('s') or 1.0))
            if m.get('rot') is not None:
                tgt['rz'] = max(-2.5, min(2.5, float(m['rot'])))
        else:
            tgt = dict(m['pose'], al=1.0, d=BACK_DEPTH)
        pose = _lerp(pose, tgt, km)
        if m['at'] <= t < m['at'] + MOVE:
            moving = True
    if e.get('grey_at') is not None and t > e['grey_at']:
        gk = L.smooth((t - e['grey_at']) / 0.8)
        pose['cy'] += 30 * gk
        pose['rz'] += 2 * gk
        pose['al'] *= 1 - 0.45 * gk
        pose['grey'] = gk
        if t < e['grey_at'] + 0.8:
            moving = True
    return pose, moving


def is_front_now(e, t):
    if e.get('back'):
        return False
    for m in e.get('moves') or []:
        if m['slot'] != 'F' and t >= m['at']:
            return False
    return True


def texture(p, e, t, grey=0.0):
    if e['kind'] == 'print':
        return print_tex(p, e, t), []
    if e['kind'] == 'hookcard':
        return hookcard_tex(p, e, t), []
    if e['kind'] == 'scheme':
        sm = p['scheme']
        sm.setdefault('photo', 'afr_03_yerevan_house_of_afrikyans_panoramio.jpg')
        return scheme_tex(sm, t, e['w'])
    return photo_card(e['name'], e['w'], e['h'], e.get('fx', 0.5), e.get('fy', 0.5), e.get('crop'), int(round(grey * 20)) * 5), []


# ---------------- кадр ----------------
def draw_stack(fr, p, t, rec, exit_k=None, t_exit=None):
    """Стопка плана: задние → главные (в порядке сцены). exit_k — уход стопки на склейке (0 → 1)."""
    g = p['_g']
    u = L.smooth((t - p['a']) / (p['b'] - p['a']))
    out_ids = []
    front_map = None
    order = sorted(range(len(g['entries'])), key=lambda j: (0 if g['entries'][j].get('back') else 1, j))
    # главные, ушедшие назад, — под теми, что спереди: сначала все задние, потом ушедшие назад (по времени ухода), потом передние
    backs_now = [j for j in order if g['entries'][j].get('back')]
    moved = sorted([j for j in order if not g['entries'][j].get('back') and not is_front_now(g['entries'][j], t)
                    and t >= g['entries'][j]['enter']],
                   key=lambda j: next(m['at'] for m in g['entries'][j]['moves'] if m['slot'] != 'F'))
    fronts = [j for j in order if not g['entries'][j].get('back') and is_front_now(g['entries'][j], t)]
    for j in backs_now + moved + fronts:
        e = g['entries'][j]
        if t < e['enter'] - 1e-6:
            continue
        pose, moving = entry_pose(e, t)
        pose = _breath(pose, u, pose.get('d', 1.0))
        if exit_k is not None:
            ke = L.spring(t_exit, EXIT)
            vx, vy = pose['cx'] - CC[0], pose['cy'] - CC[1]
            n = math.hypot(vx, vy) or 1.0
            push = 50.0 if not e.get('back') else 70.0
            pose['cx'] += push * ke * (vx / n if e.get('back') else -0.3)
            pose['cy'] += push * ke * (vy / n if e.get('back') else -1.0)
            pose['s'] *= 1 - 0.06 * ke
            pose['ry'] += 6 * ke
            pose['al'] *= 1 - L.smooth(t_exit / EXIT)
            moving = True
        al = pose['al']
        if al <= 0.003:
            continue
        w, h = e['w'], e['h']
        pts = quad(pose, w, h)
        shadow(fr, pts, alpha=al, back=bool(e.get('back')) or pose.get('d', 1.0) < 0.75)
        warp(fr, solid(w, h), w, h, pts, alpha=al, offset=(0.8, 2.6))
        tex, labels = texture(p, e, t, pose.get('grey', 0.0))
        warp(fr, tex, w, h, pts, alpha=al)
        front_now = is_front_now(e, t)
        important = front_now and not e.get('back') and exit_k is None and \
            not (e.get('main_until') is not None and t >= e['main_until'])
        eid = e['id'] + ('@out' if exit_k is not None else '')
        rec.append(dict(kind='card', id=eid, box=bbox(pts), important=important, moving=moving, alpha=round(al, 3),
                        pos=[round(pose['cx'], 3), round(pose['cy'], 3), round(pose['rz'], 3), round(pose['s'], 4)],
                        depth='back' if pose.get('d', 1.0) < 0.75 else 'front'))
        if exit_k is None and e['kind'] == 'scheme':
            Hm = homography([(0, 0), (w, 0), (w, h), (0, h)], pts)
            for lid, la in labels:
                rec.append(dict(kind='label', id=lid, box=bbox(pts), important=False, alpha=round(la * al, 3)))
        if exit_k is None and e['kind'] == 'print' and front_now:
            Hm = homography([(0, 0), (w, 0), (w, h), (0, h)], pts)
            sx0, sy0, sx1, sy1 = L._subject(p)
            bd = border_of(w, h)
            c0 = img_to_tex(p, e, t, sx0, sy0)
            c1 = img_to_tex(p, e, t, sx1, sy1)
            r = (max(bd, c0[0]), max(bd, c0[1]), min(w - bd, c1[0]), min(h - bd, c1[1]))
            sp = [apply_h(Hm, x, y) for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]))]
            if al >= 0.05:
                rec.append(dict(kind='subject', box=bbox(sp), important=True, moving=moving))

            def _m(tt, x, y, Hm=Hm, e=e):
                tx, ty = img_to_tex(p, e, tt, x, y)
                return apply_h(Hm, tx, ty)
            front_map = _m
    return front_map


def render_frame(scene, t):
    pi = scene.plan_index(t)
    p = scene.plans[pi]
    rec = []
    fr = bg().copy()
    if pi > 0 and t < p['a'] + EXIT:          # старая стопка уходит (в манифест без «важного»: гейт С71 видит уход и его звук)
        q = scene.plans[pi - 1]
        draw_stack(fr, q, q['b'] - 1e-4, rec, exit_k=True, t_exit=t - p['a'])
    fmap = draw_stack(fr, p, t, rec)
    p['_g_map'] = fmap
    view = p['view']
    if view == 'full':
        if p.get('tags') and fmap:
            L.draw_tags(fr, p['tags'], t, lambda x, y: fmap(t, x, y), rec)
        if fmap:
            L.draw_rings(fr, p, t, rec)
        if p.get('hook'):
            L.draw_full_hook(fr, p, t, scene, rec)
        for ar in p.get('arrows') or []:
            ar = dict(ar)
            if ar.get('target_img') and fmap:
                x0, y0 = fmap(ar['at'] + 0.45, *ar['target_img'][:2])
                x1, y1 = fmap(ar['at'] + 0.45, *ar['target_img'][2:])
                ar['target'] = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
            L.draw_arrow(fr, t, ar, L.YEL, rec)
    L.overlay(fr, p, t, scene, rec, view, gallery=True)
    return fr, rec


# ---------------- события звука ----------------
DROP = {'cut_full', 'cut_collage', 'cut_card', 'cam', 'card_in', 'card_move', 'card_grey', 'road', 'house', 'dim', 'widen'}


def events(scene, base):
    ev = [e for e in base if e['kind'] not in DROP]
    for i, p in enumerate(scene.plans):
        g = p['_g']
        if i > 0:
            ev.append(dict(t=p['a'], kind='stack_out', what=f'план {i} уходит'))
        for e in g['entries']:
            if e['enter'] >= 0:
                ev.append(dict(t=e['enter'], kind='back_in' if e.get('back') else ('scheme_in' if e['kind'] == 'scheme' else 'card_in'),
                               what=e['name']))
            for m in e.get('moves') or []:
                ev.append(dict(t=m['at'], kind='card_back' if m['slot'] != 'F' else 'card_settle', what=e['name']))
            if e.get('grey_at') is not None:
                ev.append(dict(t=float(e['grey_at']), kind='card_grey', what=e['name']))
        sm = p.get('scheme')
        if sm:
            T = sm['_t']
            for key, kind, what in (('road', 'road', 'улица'), ('label', 'label_in', sm.get('label', 'Տերյան')), ('house', 'house', 'дом'),
                                    ('line', 'border', 'граница расширения'), ('fill', 'fill', 'полоса'),
                                    ('dim', 'dim', '+4 մ'), ('hit', 'hit', 'дом на пути'), ('fade', 'house_out', 'дом гаснет')):
                ev.append(dict(t=T[key], kind=kind, what=what))
    return sorted(ev, key=lambda e: e['t'])


SFX = {   # «Галерея 3D»: вход и уход разными звуками; пик −12…−18 dB к голосу (STUDIO §23); у каждого вида ≥ 2 варианта
    'stack_out': [[('soft/soft_swish-1', -16)], [('gal_out-2', -16)], [('soft/soft_swish-2', -16)]],
    'card_in': [[('paper_slide-1', -13)], [('gal_card-1', -13)], [('paper_slide-2', -13)], [('gal_card-2', -13)], [('paper_card-1', -13)]],
    'back_in': [[('soft_tap-1', -15)], [('soft_drop-1', -15)], [('pop_drop-1', -15)]],   # пик после фейда 20 мс ниже на 1–4 dB
    'scheme_in': [[('gal_card-2', -13), ('soft/soft_land-1', -17)], [('paper_card-1', -13)]],
    'card_back': [[('soft_paper-1', -15)], [('whoosh_page', -16)], [('paper_turn-1', -15)]],
    'card_settle': [[('soft_settle-1', -16)], [('soft/soft_land-1', -16)]],
    'card_grey': [[('paper_turn-1', -14)], [('soft_paper-1', -14)]],
    'road': [[('pencil_line-1', -14)], [('pen_stroke-1', -14)]],
    'label_in': [[('soft/soft_plate-1', -15)], [('gal_label-2', -15)]],
    'house': [[('stone_settle-1', -13), ('soft/soft_land-1', -17)], [('soft_drop-1', -14)]],
    'border': [[('pen_stroke-1', -13)], [('pencil_line-1', -13)]],
    'fill': [[('ink_bleed-1', -15)], [('soft_bloom-1', -15)]],
    'dim': [[('soft_plate-1', -14), ('soft/soft_pop-1', -15)], [('gal_label-2', -14)]],
    'hit': [[('soft_tick-1', -14)], [('gal_accent-1', -15)]],
    'house_out': [[('out_pop-2', -16)], [('soft/soft_swish-2', -16)]],
    'stamp': [[('stamp_1', -12), ('impact_soft-1', -16)]],
    'stamp_out': [[('soft/soft_swish-1', -15)], [('gal_out-2', -15)]],
    'motto1': [[('final_chord-1', -12), ('soft/soft_land-1', -16)]],
    'ring_out': [[('soft/soft_swish-2', -15)], [('gal_out-2', -16)]],
    'icon_out': [[('soft/soft_swish-2', -14)], [('out_pop-2', -15)]],
    'ring': [[('pen_circle-1', -13), ('soft/soft_glow-1', -17)], [('pen_stroke-1', -13), ('soft/soft_glow-1', -17)]],
}


def sfx_spec(kind):
    return SFX.get(kind)
