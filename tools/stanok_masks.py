"""Станок: производные файлы кадра для движка e2 (docs/STANOK.md §3 «маски», §4.1, §4.2). Считаются при сборке страницы
(tools/stanok.py build) из рисунков Gemini; в репозитории их нет — как и manifest, они живут только в собранной странице.
Ничего не рисуют: только сравнивают и размечают готовые рисунки (жёсткое правило lessons.md: видимое рисует Gemini).

  lights(day, night)  → <кадр>_lights.png (вдвое мельче кадра): R — мягкая маска огня, G — номер огня (момент включения); + список огней
  wx(snow)            → <кадр>_wx.webp (серая, вдвое мельче кадра): порядок появления снега по маске зимнего рисунка Gemini — сверху вниз
  atlas(flakes, rain) → wx_atlas.png: лист снежинок и капель Gemini одной текстурой (П2, weather)
  crown(bg, building) → <кадр>_crown.png (в размер кадра): крона отдельно от подложки — «что добавляет крона к заливке под ней» со знаком (П3, wind)
  windfield(…те же…)  → <кадр>_windfield.png (вдвое мельче кадра, два этажа): R — где качать, G — трепет, B — высота над корнем 0..1, нижний этаж R — фаза дерева (П3, wind)
  crownN(…+ night)    → <кадр>_crownN.png: та же маска зон ветра, разность от ночного рисунка — ветер ночью (e2.0.35)

Результат одинаков при одинаковых входных файлах (без времени и случайности: порядок огней — от содержимого кадра).
"""
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

VERSION = 'm11'          # меняется при правке алгоритмов: кэш производных файлов сбрасывается сам
MAX_LIGHTS = 64         # огней на кадр (docs/STANOK.md §4.1)
MAX_POOLS = 12          # из них пятен света (фонари и их свет на стенах и земле): только «дышат», не гаснут


def _box(a, r):
    """Размытие квадратом радиуса r по обеим осям (края — повтором)."""
    if r <= 0:
        return a
    for ax in (0, 1):
        pad = [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)]
        c = np.cumsum(np.pad(a, pad, mode='edge'), axis=ax, dtype=np.float64)
        n = a.shape[ax]
        hi = [slice(None)] * a.ndim
        lo = [slice(None)] * a.ndim
        hi[ax] = slice(2 * r + 1, 2 * r + 1 + n)
        lo[ax] = slice(0, n)
        a = (c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)
    return a


def _lum(x):
    return x[..., 0] * 0.299 + x[..., 1] * 0.587 + x[..., 2] * 0.114


def _label(mask):
    """Связные области (4-связность): номера с 1, 0 — фон. Объединение отрезков строк; без scipy."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    parent = [0]

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    prev = []
    for y in range(h):
        dx = np.diff(np.concatenate(([0], mask[y].astype(np.int8), [0])))
        cur = []
        for s, e in zip(np.where(dx == 1)[0], np.where(dx == -1)[0]):
            l = 0
            for ps, pe, pl in prev:
                if ps < e and pe > s:
                    r = find(pl)
                    if l == 0:
                        l = r
                    elif r != l:
                        a, b = min(r, l), max(r, l)
                        parent[b] = a
                        l = a
            if l == 0:
                l = len(parent)
                parent.append(l)
            lab[y, s:e] = l
            cur.append((s, e, l))
        prev = cur
    roots = np.array([find(i) for i in range(len(parent))], np.int32)
    return roots[lab]


def _rgb(path):
    return np.asarray(Image.open(path).convert('RGB'), dtype=np.float64) / 255


def _png(arr):
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format='PNG', optimize=False, compress_level=9)
    return buf.getvalue()


def _grow(lab, steps):
    """Расширить области номеров на steps пикселей (ближайший номер; при равенстве — больший)."""
    for _ in range(steps):
        p = np.pad(lab, 1)
        nb = np.maximum(np.maximum(p[:-2, 1:-1], p[2:, 1:-1]), np.maximum(p[1:-1, :-2], p[1:-1, 2:]))
        lab = np.where(lab > 0, lab, nb)
    return lab


def lights(day_path, night_path):
    """Маска огней кадра (docs/STANOK.md §4.1): где ночной рисунок заметно ярче и теплее «дня × затемнение».
    Два вида пятен:
      window — излучатель: ночью ярче, чем этот же пиксель ДНЁМ (окно, стекло фонаря, дверной проём). Гаснет и зажигается.
      lamp   — свет на поверхности (пятно фонаря на стене и земле): тёплое и яркое, но не ярче дня. Только «дышит».
    Возвращает (png, meta). PNG вдвое мельче кадра: R — мягкая маска, G — номер огня: (место в очереди + 0,5) / число огней;
    первые места — lamp. meta: n, lamps, tone (отношение ночь/день вокруг огней — «погашенное» окно = день × tone), list."""
    D, N = _rgb(day_path), _rgb(night_path)
    if D.shape != N.shape:
        raise SystemExit('ОШИБКА сборки: ночной рисунок %s другого размера, чем дневной (%s против %s)' % (Path(night_path).name, N.shape[1::-1], D.shape[1::-1]))
    H, W = D.shape[:2]
    lD, lN = _lum(D), _lum(N)
    paper = (lD > 0.90) & (lN > 0.85)                      # поля бумаги: белые и днём, и ночью — не свет
    med = float(np.median((lN / np.maximum(lD, 0.05))[~paper])) if (~paper).any() else 0.4
    warm = N[..., 0] - N[..., 2]
    glow = (lN > 0.40) & (warm > 0.15) & (lN - lD * med > 0.16) & ~paper
    emit = glow & (lN > 1.12 * lD)                         # ярче, чем днём, — излучатель
    emit = _box(emit.astype(np.float64), 1) > 0.45
    pool = (_box(glow.astype(np.float64), 1) > 0.45) & ~(_box(emit.astype(np.float64), 2) > 0.02)
    area = H * W

    def blobs(mask, amin, amax, top):
        lab = _label(mask)
        ids, cnt = np.unique(lab[lab > 0], return_counts=True)
        keep = sorted(((int(c), int(i)) for i, c in zip(ids, cnt) if amin <= c <= amax), reverse=True)[:top]
        out = []
        for c, i in keep:
            ys, xs = np.where(lab == i)
            out.append({'area': c, 'box': [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1], 'm': lab == i})
        return out
    pools = blobs(pool, 40, 0.03 * area, MAX_POOLS)
    wins = blobs(emit, 14, 0.012 * area, MAX_LIGHTS - len(pools))
    # очередь включения окон: «случайная», но одна и та же для одного кадра (от содержимого, не от часов)
    seed = int(hashlib.sha256(Path(day_path).name.encode()).hexdigest()[:8], 16)
    rs = np.random.RandomState(seed)
    wins.sort(key=lambda b: (b['box'][1], b['box'][0]))
    order = list(rs.permutation(len(wins)))
    wins = [wins[i] for i in order]
    items = [('lamp', b) for b in pools] + [('window', b) for b in wins]
    n = len(items)
    lab = np.zeros((H, W), np.int32)
    for k, (_, b) in enumerate(items):
        lab[b['m']] = k + 1
    core = lab > 0
    M = np.clip(_box(core.astype(np.float64), 3) * 2.2, 0, 1)
    # тон «погашенного»: ночь / день в кольце вокруг окон (сами огни не считаем)
    wm = np.zeros((H, W), bool)
    for _, b in items[len(pools):]:
        wm |= b['m']
    ring = (_box(wm.astype(np.float64), 9) > 0.02) & (_box(core.astype(np.float64), 4) < 0.01) & ~paper
    if ring.sum() > 50:
        tone = [float(np.median(N[..., c][ring] / np.maximum(D[..., c][ring], 0.03))) for c in range(3)]
    else:
        tone = [med * 0.9, med, med * 1.5]
    tone = [round(min(max(t, 0.05), 1.2), 4) for t in tone]
    # вдвое мельче (как карта окон движка): маска — средним, номер — от ближайшего огня
    hw, hh = (W + 1) // 2, (H + 1) // 2
    Mh = np.asarray(Image.fromarray((M * 255).astype(np.uint8)).resize((hw, hh), Image.BOX), dtype=np.float64) / 255
    labh = np.zeros((hh, hw), np.int32)
    sub = lab[::2, ::2]
    labh[:sub.shape[0], :sub.shape[1]] = sub
    sub = lab[1::2, 1::2]
    labh[:sub.shape[0], :sub.shape[1]] = np.maximum(labh[:sub.shape[0], :sub.shape[1]], sub)
    labh = _grow(labh, 6)
    # стык двух разных огней: маска в ноль (линейная выборка текстуры смешала бы номера — чужой момент включения)
    p = np.pad(labh, 1, mode='edge')
    seam = np.zeros(labh.shape, bool)
    for nb in (p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]):
        seam |= (nb != labh) & (nb > 0) & (labh > 0)
    Mh[seam] = 0
    Mh[labh == 0] = 0
    Mh = _box(Mh, 1) * (labh > 0)
    out = np.zeros((hh, hw, 3), np.uint8)
    out[..., 0] = np.round(np.clip(Mh, 0, 1) * 255)
    if n:
        out[..., 1] = np.where(labh > 0, np.round((labh - 0.5) / n * 255), 0)
    meta = {'n': n, 'lamps': len(pools), 'tone': tone,
            'list': [[t, round(b['box'][0] / W, 4), round(b['box'][1] / H, 4), round(b['box'][2] / W, 4), round(b['box'][3] / H, 4)] for t, b in items]}
    return _png(out), meta


def wx(snow_path):
    """Порядок появления снега на кадре (docs/STANOK.md §4.2). Вход — маска снега кадра (<кадр>_snow.webp: «что стало белым»
    в зимнем рисунке Gemini; сама маска идёт на сайт как есть). Выход — серая картинка вдвое мельче кадра (WebP), 0..255:
    снег проявляется сверху вниз — сначала кромки крыш и верх предметов (верх каждого пятна маски), потом плоскости (земля — от
    дальнего края к ближнему). Тает в обратном порядке. Движок кладёт маску в альфу ночной текстуры земли, порядок — в альфу
    ночной текстуры здания (отдельных текстур под маски у телефона нет)."""
    S = np.asarray(Image.open(snow_path).convert('RGB'), dtype=np.float64)[..., 0] / 255
    H, W = S.shape
    m = _box((S > 0.2).astype(np.float64), 4) > 0.3              # пятна без мелких дыр: иначе порядок рвётся полосами по столбцам
    # расстояние вниз от верха своего пятна (по столбцу): счётчик подряд идущих точек маски
    run = np.zeros((H, W), np.float64)
    cur = np.zeros(W, np.float64)
    for y in range(H):
        cur = np.where(m[y], cur + 1, 0)
        run[y] = cur
    depth_in = np.clip(run / (0.12 * H), 0, 1) ** 0.8            # 12 % высоты кадра вниз от кромки — уже «плоскость»
    # сгладить по соседям внутри пятна (среднее только по точкам маски): соседние столбцы идут вместе, без «гребёнки»
    mm = m.astype(np.float64)
    for r in (10, 6):
        depth_in = _box(depth_in * mm, r) / np.maximum(_box(mm, r), 1e-3)
    vv = np.linspace(0, 1, H)[:, None] * np.ones((1, W))
    O = np.clip(0.82 * depth_in + 0.18 * vv, 0, 1)
    im = Image.fromarray(np.round(O * 255).astype(np.uint8), 'L').resize(((W + 1) // 2, (H + 1) // 2), Image.BOX)
    buf = io.BytesIO()
    im.save(buf, format='WEBP', quality=84, method=4)
    return buf.getvalue(), {'cover': round(float((S > 0.2).mean()), 4)}


ATLAS = (512, 256)      # лист частиц: сверху 8 клеток 64×64 — снежинки, ниже 8 клеток 24×192 — капли


def atlas(flakes, rain):
    """Лист частиц осадков: снежинки и капли Gemini (show_flake_*.png, show_rain_*.png) одной текстурой 512×256.
    Код частицы только двигает и красит под время суток; здесь они лишь уменьшаются и раскладываются по клеткам с полями."""
    aw, ah = ATLAS
    sheet = Image.new('RGBA', (aw, ah), (0, 0, 0, 0))
    meta = {'flakes': [], 'rain': []}

    def put(path, x0, y0, cw, ch, pad):
        im = Image.open(path).convert('RGBA')
        k = min((cw - 2 * pad) / im.width, (ch - 2 * pad) / im.height)
        w, h = max(1, round(im.width * k)), max(1, round(im.height * k))
        im = im.resize((w, h), Image.LANCZOS)
        ox, oy = x0 + (cw - w) // 2, y0 + (ch - h) // 2
        sheet.paste(im, (ox, oy))
        return [round(ox / aw, 5), round(oy / ah, 5), round((ox + w) / aw, 5), round((oy + h) / ah, 5)]
    for i, pth in enumerate(list(flakes)[:8]):
        meta['flakes'].append(put(pth, i * 64, 0, 64, 64, 4))
    for i, pth in enumerate(list(rain)[:8]):
        meta['rain'].append(put(pth, i * 24, 64, 24, 192, 4))
    a = np.asarray(sheet).copy()
    a[a[..., 3] == 0] = 0
    return _png(a), meta


# ---------------------------------------------------------------- П3, wind: крона отдельно от подложки (docs/STANOK.md §4.3)
# Идея: качается только сама крона, фон стоит. Станок находит крону на подложке (_bg) по рисунку — зелень и тёмный штрих внутри
# «дыр» слоя здания (там, где вырезка кадра пуста), в пределах заданного прямоугольника кадра (box), и считает заливку под ней
# (обычная заливка по соседям, cv2.inpaint). В файл идёт разность D = w · (подложка − заливка), w — вес вынимания (1 над кроной и на 2 пикселя шире): ноль везде, кроме кроны. Движок при
# качании берёт D в сдвинутой точке и вычитает D на месте: крона уходит, под ней — заливка, вокруг — те же пиксели, что были.
# Ничего не рисуется: заливка — только соседи, крона — сам рисунок.
D_ZERO = 128            # байт «разности нет»; в шейдере D = (байт·255 − 128) / 127
_CROWN_CACHE = {}


def _push_pull(img, known):
    """Заливка по соседям, гладкая: каждая неизвестная точка берёт среднее ближайших известных, чем ближе круг, тем лучше (круги 1,5…48 px).
    Тонкий штрих заливается своим же соседним фоном; крона целиком — плавным полем от её границы (без полос и пятен, как у Telea)."""
    import cv2
    out = img.copy()
    filled = known.copy()
    kf = known.astype(np.float32)
    num_src = img * kf[..., None]
    est = None
    for sigma in (1.5, 3, 6, 12, 24, 48, 96):
        w = cv2.GaussianBlur(kf, (0, 0), sigma)
        est = cv2.GaussianBlur(num_src, (0, 0), sigma) / np.maximum(w, 1e-6)[..., None]
        use = (~filled) & (w > 0.2)
        out[use] = est[use]
        filled |= use
    out[~filled] = est[~filled]
    return np.clip(out, 0, 255)


def _crown_calc(src, params):
    import cv2
    key = (VERSION, json.dumps(params, sort_keys=True), tuple(sorted((k, str(v)) for k, v in src.items())))
    if key in _CROWN_CACHE:
        return _CROWN_CACHE[key]
    if params.get('zones'):          # зоны ветра кадра (деревья, кусты, трава, ткань, тенты) — свой путь; без зон — как было (Погос, байт в байт)
        out = _zones_calc(src, params)
        _CROWN_CACHE[key] = out
        return out
    bg = np.asarray(Image.open(src['bg']).convert('RGB')).copy()
    H, W = bg.shape[:2]
    ab = np.asarray(Image.open(src['building']).convert('RGBA'))[..., 3].astype(np.float32) / 255
    mx = int(np.ceil(params.get('maxPx', 9)))
    box = np.zeros((H, W), bool)
    bx = params.get('box') or [0, 0, 1, 1]
    box[int(bx[1] * H):int(np.ceil(bx[3] * H)), int(bx[0] * W):int(np.ceil(bx[2] * W))] = True
    for r in params.get('exclude') or []:       # чужое внутри прямоугольника: карниз, кладка, руина — стоит
        box[int(r[1] * H):int(np.ceil(r[3] * H)), int(r[0] * W):int(np.ceil(r[2] * W))] = False
    om = box
    holes = ab < 0.02                  # крона лежит на подложке: где слой здания есть, он закрывает подложку
    hsv = cv2.cvtColor(bg, cv2.COLOR_RGB2HSV).astype(np.int32)
    env = np.asarray(Image.open(src['env']).convert('RGB'))
    sky = env[..., 0] > 128                       # небо, доведённое до силуэта кроны (маска кадра): небо кроной не бывает
    green = (hsv[..., 0] >= 21) & (hsv[..., 0] <= 95) & (hsv[..., 1] >= 70) & (hsv[..., 2] < 235)     # листва: оливковая, плотнее и темнее неба и стен
    dark = hsv[..., 2] < 120
    m = ((green | dark) & om & holes & ~sky).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 40
    m = keep[lab].astype(np.uint8)
    inv = (1 - m).astype(np.uint8)       # мелкие просветы внутри кроны — часть кроны
    n, lab, st, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    small = np.zeros(n, bool)
    small[1:] = st[1:, cv2.CC_STAT_AREA] < 90
    m = (m | small[lab].astype(np.uint8)) & (om & holes).astype(np.uint8)
    # дерево = всё, что ближе 15 px друг к другу (кроны из нескольких кусков качаются вместе, одной фазой и высотой)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))), connectivity=8)
    trees = []
    for i in range(1, n):
        ys, xs = np.nonzero((lab == i) & (m > 0))
        if len(ys) >= 120:
            trees.append((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, len(ys)))
    keepm = np.zeros((H, W), np.uint8)
    for q in trees:
        keepm[q[1]:q[3], q[0]:q[2]] = 1
    m = m * keepm      # куски кроны, отставшие от деревьев, не качаем: стоят
    # тёмный контур у края кроны (штрихи тоньше порога классификации) — тоже крона: иначе он остаётся на месте «призраком» (замер G1)
    near = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    m = (m | ((hsv[..., 2] < 150) & (near > 0) & om & holes & ~sky)).astype(np.uint8)
    a = np.clip(cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.8) * 1.4, 0, 1) * holes
    cov = cv2.dilate((a > 0.004).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255          # заливка нужна под кроной и чуть шире
    fill = _push_pull(bg.astype(np.float32), cov == 0)
    # вес вынимания: 1 над кроной и на 5 пикселей шире, дальше мягко до 0 (там подложка и заливка почти совпадают). Не α кроны: мягкий край α оставил бы
    # на месте кроны «призрак» (1 − α)·(кадр − заливка) — тёмные штрихи контура (замер G1)
    w = np.clip(cv2.GaussianBlur(cv2.dilate((a > 0.004).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))).astype(np.float32), (0, 0), 1.3), 0, 1) * holes
    D = np.clip(w[..., None] * (bg.astype(np.float32) - fill.astype(np.float32)), -255, 255)
    enc = np.round(D_ZERO + D / 255 * 127).astype(np.uint8)
    # поле качания: где качать (R), высота над корнем (B), фаза дерева (нижний этаж, R)
    hull = cv2.dilate((a > 0.004).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (4 * mx + 13, 4 * mx + 13))).astype(np.float32)
    hmap = np.zeros((H, W), np.float32)
    ph = np.zeros((H, W), np.uint8)
    yy = np.arange(H, dtype=np.float32)[:, None]
    info = []
    for k, (x0, y0, x1, y1, area) in enumerate(trees):
        ytop, ybot = y0, y1
        col = np.clip((ybot - yy) / max(1.0, ybot - ytop), 0, 1) ** 1.3
        xs = slice(max(0, x0 - 2 * mx - 4), min(W, x1 + 2 * mx + 4))
        reg = np.zeros((H, W), bool)
        reg[:, xs] = True
        cell = np.where(reg, np.broadcast_to(col, (H, W)), 0).astype(np.float32)
        take = (cell > hmap) & (hull > 0)
        hmap = np.where(take, cell, hmap)
        ph = np.where(take, np.uint8(round(255 * ((0.17 + 0.2753 * k) % 1.0))), ph)
        info.append({'bbox': [x0, y0, x1, y1], 'area': area})
    ew, eh = (W + 1) >> 1, (H + 1) >> 1
    top = np.zeros((eh, ew, 3), np.uint8)
    top[..., 0] = np.round(cv2.resize(cv2.GaussianBlur(hull, (0, 0), 2.0), (ew, eh), interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)
    top[..., 2] = np.round(cv2.resize(hmap * hull, (ew, eh), interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)
    bot = np.zeros((eh, ew, 3), np.uint8)
    bot[..., 0] = cv2.resize(ph, (ew, eh), interpolation=cv2.INTER_NEAREST)
    meta = {'trees': len(trees), 'crownPx': int((a > 0.5).sum()), 'info': info, 'maxPx': mx,
            'size': max([max(q['bbox'][2] - q['bbox'][0], q['bbox'][3] - q['bbox'][1]) for q in info] or [0])}
    out = (_png(enc), _png(np.vstack([top, bot])), meta)
    _CROWN_CACHE[key] = out
    return out


# ---------------------------------------------------------------- ветер по зонам (e2.0.35, docs/STANOK.md §4.3.1)
# Зона — прямоугольник кадра вокруг ОДНОЙ породы качающегося: дерево, куст, трава, ткань (бельё, занавес, флаг), тент/вывеска.
# Каждая порода: насколько качается (amp, доля размаха кроны), где корень (снизу — растёт из земли; сверху — висит), трепет (flutter: мелкая
# дрожь лёгкого в порыв), чем выбирать пиксели (green — листва и тёмный штрих, как у кроны; all — всё, что отличается от фона вокруг зоны).
# Предмет может лежать и на подложке (дыры слоя здания), и в самом слое здания (деревца перед собором): тогда разность считается от рисунка дня
# (color), а движок берёт её в координатах здания. Герои (actors) не качаются: их прямоугольники + запас вычитаются из зон (guard).
# Поле: верх R — оболочка, G — трепет 0..1, B — высота над корнем × amp; низ R — фаза группы. Ночью — та же маска, разность от ночного рисунка (crownN).
WIND_KINDS = {
    'tree':   {'amp': 1.0,  'flutter': 0.15, 'root': 'bottom', 'pick': 'green', 'group': 31, 'minArea': 40, 'minGroup': 120},
    'bush':   {'amp': 0.6,  'flutter': 0.3,  'root': 'bottom', 'pick': 'green', 'group': 13, 'minArea': 20, 'minGroup': 50},
    'grass':  {'amp': 0.5,  'flutter': 0.7,  'root': 'bottom', 'pick': 'green', 'group': 5,  'minArea': 6,  'minGroup': 12},
    'cloth':  {'amp': 0.6,  'flutter': 0.9,  'root': 'top',    'pick': 'all',   'group': 9,  'minArea': 12, 'minGroup': 30},
    'awning': {'amp': 0.3,  'flutter': 0.6,  'root': 'top',    'pick': 'all',   'group': 41, 'minArea': 12, 'minGroup': 30},
}


GUARD_FADE_PX = 24      # затихание качания у края героя, пикселей кадра


def _rect_mask(r, H, W, grow=0):
    m = np.zeros((H, W), bool)
    m[max(0, int(r[1] * H) - grow):min(H, int(np.ceil(r[3] * H)) + grow), max(0, int(r[0] * W) - grow):min(W, int(np.ceil(r[2] * W)) + grow)] = True
    return m


def _zones_masks(src, params):
    """Маски качающегося по зонам: (a_bg, a_bld, groups, info). groups — [(маска группы, kind-настройки)], a_* — мягкие маски 0..1."""
    import cv2
    bg = np.asarray(Image.open(src['bg']).convert('RGB')).copy()
    color = np.asarray(Image.open(src['color']).convert('RGB')).copy()
    H, W = bg.shape[:2]
    ab = np.asarray(Image.open(src['building']).convert('RGBA'))[..., 3].astype(np.float32) / 255
    env = np.asarray(Image.open(src['env']).convert('RGB'))
    sky = env[..., 0] > 128
    mx = int(np.ceil(params.get('maxPx', 9)))
    holes, solid = ab < 0.02, ab > 0.5
    hsv = cv2.cvtColor(color, cv2.COLOR_RGB2HSV).astype(np.int32)
    green = (hsv[..., 0] >= 21) & (hsv[..., 0] <= 95) & (hsv[..., 1] >= 70) & (hsv[..., 2] < 235)
    dark = hsv[..., 2] < 120
    guard = np.zeros((H, W), bool)
    for r in params.get('guard') or []:          # герои: их ролик закрывает рисунок — под ним ничего не качается, у края — затихает (см. _zones_calc)
        guard |= _rect_mask(r, H, W, mx + 2)
    groups, info = [], []
    for zi, z in enumerate(params['zones']):
        K = dict(WIND_KINDS[z.get('kind', 'tree')])
        for k in ('amp', 'flutter', 'root', 'pick'):
            if z.get(k) is not None:
                K[k] = z[k]
        zm = _rect_mask(z['box'], H, W) & ~guard
        for r in z.get('exclude') or []:
            zm &= ~_rect_mask(r, H, W)
        allowed = zm & (holes | solid)
        if K['pick'] == 'green':
            m = (green | (dark & ~sky)) & allowed
        else:                                    # all: что отличается от фона вокруг зоны (фон зоны — заливка по её краю)
            est = _push_pull(color.astype(np.float32), ~cv2.dilate(zm.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool))
            diff = np.abs(color.astype(np.float32) - est).max(axis=2)
            m = ((diff > 26) | dark) & allowed & ~sky
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) & allowed.astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        keep = np.zeros(n, bool)
        keep[1:] = st[1:, cv2.CC_STAT_AREA] >= K['minArea']
        m = keep[lab].astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats((1 - m).astype(np.uint8), connectivity=4)
        small = np.zeros(n, bool)
        small[1:] = st[1:, cv2.CC_STAT_AREA] < 90
        m = (m | small[lab].astype(np.uint8)) & allowed.astype(np.uint8)
        near = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))     # тонкий тёмный контур у края — тоже предмет (иначе «призрак»)
        m = (m | ((hsv[..., 2] < 150) & (near > 0) & allowed & ~sky)).astype(np.uint8)
        g = K['group']
        n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (g, g))), connectivity=8)
        cnt = 0
        for i in range(1, n):
            gm = (lab == i) & (m > 0)
            if gm.sum() >= K['minGroup']:
                groups.append((gm, K))
                cnt += 1
        info.append({'zone': zi, 'kind': z.get('kind', 'tree'), 'groups': cnt, 'px': int(sum(q[0].sum() for q in groups[len(groups) - cnt:])),
                     'bldPx': int(sum((q[0] & solid).sum() for q in groups[len(groups) - cnt:]))})
    allm = np.zeros((H, W), np.uint8)
    for gm, _ in groups:
        allm |= gm.astype(np.uint8)
    a = np.clip(cv2.GaussianBlur(allm.astype(np.float32), (0, 0), 0.8) * 1.4, 0, 1)
    return bg, color, ab, a * holes, a * solid, groups, info, mx, guard


def _zones_D(img, a_part, layer_mask):
    """Разность «предмет − заливка под ним» для одной картинки (день — подложка/рисунок, ночь — ночной рисунок): вес = 1 над предметом и на ~5 px шире."""
    import cv2
    on = (a_part > 0.004).astype(np.uint8)
    if not on.any():
        return np.zeros(img.shape, np.float32)
    cov = cv2.dilate(on, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    fill = _push_pull(img.astype(np.float32), cov == 0)
    w = np.clip(cv2.GaussianBlur(cv2.dilate(on, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))).astype(np.float32), (0, 0), 1.3), 0, 1) * layer_mask
    return w[..., None] * (img.astype(np.float32) - fill.astype(np.float32))


def _zones_calc(src, params):
    import cv2
    bg, color, ab, a_bg, a_bld, groups, zinfo, mx, guard = _zones_masks(src, params)
    H, W = bg.shape[:2]
    holes, solid = (ab < 0.02).astype(np.float32), (ab > 0.5).astype(np.float32)
    D = _zones_D(bg, a_bg, holes) + _zones_D(color, a_bld, solid)
    enc = np.round(D_ZERO + np.clip(D, -255, 255) / 255 * 127).astype(np.uint8)
    a = np.maximum(a_bg, a_bld)
    hull = cv2.dilate((a > 0.004).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (4 * mx + 13, 4 * mx + 13))).astype(np.float32)
    hmap = np.zeros((H, W), np.float32)
    fmap = np.zeros((H, W), np.float32)
    ph = np.zeros((H, W), np.uint8)
    yy = np.arange(H, dtype=np.float32)[:, None]
    info = []
    for k, (gm, K) in enumerate(groups):
        ys, xs = np.nonzero(gm)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        span = max(1.0, y1 - y0)
        col = np.clip(((y1 - yy) if K['root'] == 'bottom' else (yy - y0)) / span, 0, 1) ** 1.3 * K['amp']
        reg = np.zeros((H, W), bool)
        reg[max(0, y0 - 2 * mx - 4):min(H, y1 + 2 * mx + 4), max(0, x0 - 2 * mx - 4):min(W, x1 + 2 * mx + 4)] = True
        cell = np.where(reg, np.broadcast_to(col, (H, W)), 0).astype(np.float32)
        take = reg & (hull > 0) & ((cell > hmap) | (hmap == 0))
        hmap = np.where(take, cell, hmap)
        fmap = np.where(take, np.float32(K['flutter']), fmap)
        ph = np.where(take, np.uint8(round(255 * ((0.17 + 0.2753 * k) % 1.0))), ph)
        info.append({'bbox': [x0, y0, x1, y1], 'area': int(gm.sum())})
    if guard.any():      # у края героя качание затихает к нулю (24 px): предмет, уходящий под ролик героя, там прибит — без шва на краю ролика
        dist = cv2.distanceTransform((~guard).astype(np.uint8), cv2.DIST_L2, 5)
        hmap = hmap * np.clip(dist / GUARD_FADE_PX, 0, 1)
    ew, eh = (W + 1) >> 1, (H + 1) >> 1
    top = np.zeros((eh, ew, 3), np.uint8)
    top[..., 0] = np.round(cv2.resize(cv2.GaussianBlur(hull, (0, 0), 2.0), (ew, eh), interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)
    top[..., 1] = np.round(cv2.resize(fmap * hull, (ew, eh), interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)
    top[..., 2] = np.round(cv2.resize(hmap * hull, (ew, eh), interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)
    bot = np.zeros((eh, ew, 3), np.uint8)
    bot[..., 0] = cv2.resize(ph, (ew, eh), interpolation=cv2.INTER_NEAREST)
    meta = {'trees': len(groups), 'crownPx': int((a > 0.5).sum()), 'bldPx': int((a_bld > 0.5).sum()), 'info': info, 'zones': zinfo, 'maxPx': mx,
            'size': max([max(q['bbox'][2] - q['bbox'][0], q['bbox'][3] - q['bbox'][1]) for q in info] or [0])}
    return _png(enc), _png(np.vstack([top, bot])), meta


def crown_night(src, params):
    """Ночная разность по той же маске, что днём: ночной рисунок Gemini (<кадр>_night.webp) — свой цвет кроны и своя заливка под ней."""
    zn = [z for z in params['zones'] if z.get('night', True)]      # night: false — на ночном рисунке в зоне чужое (фонарь у кроны): ночью зона стоит
    if not zn:
        bg = np.asarray(Image.open(src['bg']).convert('RGB'))
        return _png(np.full(bg.shape, D_ZERO, np.uint8)), {'crownPx': 0, 'groups': 0}
    bg, color, ab, a_bg, a_bld, groups, zinfo, mx, _ = _zones_masks(src, dict(params, zones=zn))
    night = np.asarray(Image.open(src['night']).convert('RGB').resize((bg.shape[1], bg.shape[0]), Image.LANCZOS))
    holes, solid = (ab < 0.02).astype(np.float32), (ab > 0.5).astype(np.float32)
    D = _zones_D(night, a_bg, holes) + _zones_D(night, a_bld, solid)
    enc = np.round(D_ZERO + np.clip(D, -255, 255) / 255 * 127).astype(np.uint8)
    return _png(enc), {'crownPx': int((np.maximum(a_bg, a_bld) > 0.5).sum()), 'groups': len(groups)}


def crown(src, params):
    d, _, meta = _crown_calc(src, params)
    return d, meta


def windfield(src, params):
    _, f, meta = _crown_calc(src, params)
    return f, meta


MAKERS = {'lights': lambda src: lights(src['color'], src['night']),
          'wx': lambda src: wx(src['snow']),
          'atlas': lambda src: atlas(src.get('flakes', []), src.get('rain', [])),
          'crown': lambda src, params: crown(src, params or {}),
          'windfield': lambda src, params: windfield(src, params or {}),
          'crownN': lambda src, params: crown_night(src, params or {})}


PARAM_KINDS = ('crown', 'windfield', 'crownN')      # производные файлы, которым нужны настройки кадра (params)


def make(kind, src, cache=None, params=None):
    """Производный файл с кэшем по содержимому входных файлов и настройкам. src: {ключ: путь}. Возвращает (bytes, meta)."""
    h = hashlib.sha256((VERSION + '\0' + kind + '\0' + json.dumps(params, sort_keys=True) + '\0').encode())
    for k in sorted(src):
        v = src[k]
        for p in (v if isinstance(v, (list, tuple)) else [v]):
            h.update(k.encode() + b'\0' + Path(p).read_bytes() + b'\0')
    key = h.hexdigest()[:24]
    cdir = Path(cache or os.environ.get('STANOK_CACHE') or (Path(tempfile.gettempdir()) / 'stanok-derived'))
    fb, fm = cdir / (key + '.bin'), cdir / (key + '.json')
    if fb.is_file() and fm.is_file():
        return fb.read_bytes(), json.loads(fm.read_text(encoding='utf-8'))
    data, meta = MAKERS[kind](src, params) if kind in PARAM_KINDS else MAKERS[kind](src)
    try:
        cdir.mkdir(parents=True, exist_ok=True)
        fb.write_bytes(data)
        fm.write_text(json.dumps(meta), encoding='utf-8')
    except OSError:
        pass
    return data, meta
