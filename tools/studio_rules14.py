#!/usr/bin/env python3
"""studio_rules14 — 4 правила студии из «ОЦЕНКИ НАРЕКА (20.12 14:16)», каждое = гейт.

R14-1 SWIPE  свайп-переход только при реальной смене кадра (не на том же плане, не дважды).
R14-2 CUT    вырезка чистая (края, куски, ореол фона, бахрома); красный → НЕ вырезать, фото целиком.
R14-3 VOID   вырезка никогда не висит в пустоте: под ней фактура/фото/тон + тень.
R14-5 CONTENT в каждом плане есть предмет (фото/вырез/рисунок), не один заголовок на фоне (жёлтый <22 %, красный <10 %).
R14-4 FINAL  финальная мысль не повторяет формулу и слова финалов последних 5 роликов.

Цвета: green — ок, yellow — посмотреть глазами, red — переделать.
Запуск:
  python3 tools/studio_rules14.py swipe  ролик.mp4 [--swipes 2.6,5.0,...]
  python3 tools/studio_rules14.py cut    вырез.png [исходное_фото.jpg]
  python3 tools/studio_rules14.py void   кадр.png  [альфа_героя.png]
  python3 tools/studio_rules14.py voidmp4 ролик.mp4 --cuts 0,2.6,5.0,...,30.8
  python3 tools/studio_rules14.py content кадр.png      (R14-5: мало содержания)
  python3 tools/studio_rules14.py contentmp4 ролик.mp4 --cuts 0,2.6,...
  python3 tools/studio_rules14.py final  "финальная фраза" [--video имя] [--add]
T12: свайп, пустота в ролике и финал для ролика смотрит паспорт `studio_viewer.py passport` гейтами книги
(П76/П78/П75/П79); команды swipe/voidmp4/final здесь — для разбора по одной, это не второй гейт.
Реестр финалов: content/studio/finals.json (последние 5 сравниваются; --add дописывает).
Зависимости: numpy, scipy, Pillow, ffmpeg (для mp4). Без cv2.
"""
import json, os, re, subprocess, sys
import numpy as np
try:   # T12: чтение кадров и поиск склеек (паспорт studio_viewer) работают и без scipy; вырез и пустота — только с ним
    from scipy import ndimage as nd
except ImportError:  # pragma: no cover
    nd = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINALS = os.path.join(ROOT, 'content', 'studio', 'finals.json')

# ---------------- общее ----------------
def worst(cols):
    return 'red' if 'red' in cols else ('yellow' if 'yellow' in cols else 'green')


def read_gray(mp4, fps=30, w=108, h=192):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', f'fps={fps},scale={w}:{h},format=gray',
                          '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def aligned_diff(a, b, max_shift=6):
    """Разница двух кадров после лучшего сдвига (до 6 px на 108×192): дрейф/зум камеры не считается сменой кадра."""
    best = 1e9
    for dy in range(-max_shift, max_shift + 1, 2):
        for dx in range(-max_shift, max_shift + 1, 2):
            sa = a[max(0, dy):a.shape[0] + min(0, dy), max(0, dx):a.shape[1] + min(0, dx)]
            sb = b[max(0, -dy):b.shape[0] + min(0, -dy), max(0, -dx):b.shape[1] + min(0, -dx)]
            best = min(best, float(np.abs(sa - sb).mean()))
    return best


# ---------------- R14-1 SWIPE ----------------
SAME_RED, SAME_YEL = 9.0, 13.0      # разница «до/после» (0–255) после выравнивания


def swipe_events(fr, fps=30, k=4.0, floor=7.0, merge=0.15):
    """Находит рывки (свайп/смаз/склейка) по пикам движения. Возвращает [(t0, t1)]."""
    e = np.r_[0, np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))]
    thr = max(floor, k * float(np.median(e)))
    hot = np.where(e > thr)[0]
    ev = []
    for i in hot:
        t = i / fps
        if ev and t - ev[-1][1] <= merge:
            ev[-1][1] = t
        else:
            ev.append([t, t])
    return [tuple(x) for x in ev]


def swipe_gate(mp4=None, swipes=None, frames=None, fps=30, pre=0.25, post=0.45):
    """Для каждого рывка/свайпа: кадр за pre до и через post после. Та же картинка → red.
    swipes — явные времена свайпов (из плана монтажа); иначе ищем сами."""
    fr = frames if frames is not None else read_gray(mp4, fps)
    n = len(fr)
    g = lambda t: fr[int(np.clip(round(t * fps), 0, n - 1))]
    ev = [(t, t) for t in swipes] if swipes else swipe_events(fr, fps)
    rows = []
    for t0, t1 in ev:
        if t0 - pre < 0 or t1 + post > (n - 1) / fps:
            continue
        d = aligned_diff(g(t0 - pre), g(t1 + post))
        col = 'red' if d < SAME_RED else ('yellow' if d < SAME_YEL else 'green')
        rows.append(dict(t=round(t0, 2), diff=round(d, 1), col=col,
                         why='' if col == 'green' else 'свайп без смены кадра (картинка до и после та же)'))
    # два свайпа ближе 0,6 с — почти всегда «дребезг»
    for a, b in zip(rows, rows[1:]):
        if b['t'] - a['t'] < 0.6 and b['col'] != 'red':
            b['col'] = 'red'; b['why'] = f'второй свайп через {b["t"] - a["t"]:.2f} с после предыдущего'
    return worst([r['col'] for r in rows] or ['green']), rows


# ---------------- R14-2 CUT ----------------
CUT_LIMITS = dict(parts=2, holes=(0.01, 0.06), jag=(1.30, 1.55), leak=(0.18, 0.30), fringe=(0.35, 0.70), fill=0.04,
                  mush=(2.5, 4.0), side=(0.10, 0.25), top=(0.02, 0.10), frame=0.70, boxfill=0.92)


def _perim(b):
    return float((b ^ nd.binary_erosion(b)).sum())


def cut_metrics(alpha, rgb=None):
    """alpha: float 0..1 (H,W); rgb: исходное фото (H,W,3) того же размера или None.
    parts  — кусков > 0,5 % площади героя
    holes  — дыры внутри силуэта / площадь
    jag    — периметр / периметр сглаженного (σ=6): зубцы, лесенка, «пила»
    fringe — бахрома: площадь, которая уходит при открытии r=3, на 1 px периметра (ветки, волоски, крошки у края)
    leak   — ореол: доля пикселей полосы края 2 px, цвет которых ближе к фону снаружи, чем к телу внутри"""
    b = alpha > 0.5
    area = max(1, int(b.sum()))
    lab, n = nd.label(b)
    sz = nd.sum(b, lab, range(1, n + 1)) if n else []
    parts = int(sum(1 for s in sz if s > 0.005 * area))
    filled = nd.binary_fill_holes(b)
    holes = float((filled & ~b).sum()) / area
    sm = nd.gaussian_filter(b.astype(np.float32), 6) > 0.5
    jag = _perim(b) / max(1.0, _perim(sm))
    disk = np.hypot(*np.mgrid[-3:4, -3:4]) <= 3
    op = nd.binary_opening(b, structure=disk)
    fringe = float((b & ~op).sum()) / max(1.0, _perim(b))
    leak = None
    if rgb is not None:
        im = np.asarray(rgb, np.float32)[..., :3]
        band = b & ~nd.binary_erosion(b, iterations=2)
        inner = nd.binary_erosion(b, iterations=4) & ~nd.binary_erosion(b, iterations=10)
        outer = nd.binary_dilation(b, iterations=10) & ~nd.binary_dilation(b, iterations=3)
        if band.sum() > 50 and inner.sum() > 50 and outer.sum() > 50:
            # локальные средние: тело и фон рядом с каждым пикселем края (окно 31 px)
            def local_mean(mask):
                m = mask.astype(np.float32)
                den = nd.uniform_filter(m, 31) + 1e-6
                return np.stack([nd.uniform_filter(im[..., c] * m, 31) / den for c in range(3)], -1), den
            mi, di = local_mean(inner); mo, do = local_mean(outer)
            ok = band & (di > 0.02) & (do > 0.02)
            px = im[ok]
            d_in = np.linalg.norm(px - mi[ok], axis=1); d_out = np.linalg.norm(px - mo[ok], axis=1)
            contrast = np.linalg.norm(mi[ok] - mo[ok], axis=1)
            sel = contrast > 25          # где тело и фон похожи, ореол не виден и не считается
            leak = float((d_out[sel] < 0.7 * d_in[sel]).mean()) if sel.sum() > 30 else 0.0
    # mush — «размазня»: полупрозрачная каша у края (px с альфой 0,1–0,9 на 1 px периметра)
    mush = float(((alpha > 0.1) & (alpha < 0.9)).sum()) / max(1.0, _perim(b))
    # край кадра: вырез обрезан рамкой фото (бок/верх). Низ можно — если растворить.
    H, W = b.shape
    side = float((b[:, :2].any(1) | b[:, -2:].any(1)).mean())
    top = float(b[:2, :].any(0).mean())
    ys, xs = np.where(b)
    boxfill = float(area / max(1, (np.ptp(ys) + 1) * (np.ptp(xs) + 1))) if len(ys) else 0.0
    return dict(parts=parts, holes=round(holes, 4), jag=round(jag, 3), fringe=round(fringe, 3),
                leak=None if leak is None else round(leak, 3), fill=round(float(b.mean()), 3),
                mush=round(mush, 2), side=round(side, 3), top=round(top, 3), boxfill=round(boxfill, 3))


def cut_gate(alpha, rgb=None, lim=CUT_LIMITS, target_h=None):
    """target_h — высота героя в ролике (px). Растяжение > ×2 = мыло и рыжий ореол → red (как С80)."""
    m = cut_metrics(alpha, rgb)
    why, cols = [], []
    if target_h:
        ys = np.where((alpha > 0.5).any(1))[0]
        hh = int(np.ptp(ys) + 1) if len(ys) else 1
        m['upscale'] = round(target_h / hh, 2)
        if m['upscale'] > 2.0:
            cols.append('red'); why.append(f'растяжение ×{m["upscale"]} > ×2 — герой слишком мелкий в фото')
        elif m['upscale'] > 1.5:
            cols.append('yellow'); why.append(f'растяжение ×{m["upscale"]}')
    def chk(name, val, yr, text):
        if val is None:
            return
        y, r = yr
        if val > r:
            cols.append('red'); why.append(f'{text} {val}')
        elif val > y:
            cols.append('yellow'); why.append(f'{text} {val} (жёлтый)')
    if m['fill'] < lim['fill']:
        cols.append('red'); why.append(f'герой мал: {m["fill"]:.0%} кадра')
    if m['parts'] > lim['parts']:
        cols.append('red'); why.append(f'кусков {m["parts"]}')
    chk('holes', m['holes'], lim['holes'], 'дыры (арки/окна насквозь — ок, проверь глазами)')
    chk('jag', m['jag'], lim['jag'], 'рваный край ×')
    chk('fringe', m['fringe'], lim['fringe'], 'бахрома')
    chk('leak', m['leak'], lim['leak'], 'ореол фона')
    chk('mush', m['mush'], lim['mush'], 'размазанный край')
    chk('side', m['side'], lim['side'], 'обрезан боком кадра')
    chk('top', m['top'], lim['top'], 'обрезан верхом кадра')
    if m['fill'] > lim['frame'] or (m['boxfill'] > lim['boxfill'] and m['fill'] > 0.45):
        cols.append('red'); why.append('это не вырез, а фото целиком — ставь фото-карточку')
    col = worst(cols or ['green'])
    return col, why, m


def agreement(masks):
    """Согласие моделей: IoU каждой маски с голосованием большинства. <0,75 → эта модель потеряла/добавила кусок
    (колокольня, крыло, земля). masks: {имя: альфа}. Возвращает {имя: iou}."""
    bs = {k: v > 0.5 for k, v in masks.items()}
    if len(bs) == 2:
        a, b = bs.values(); iou = round(float((a & b).sum() / max(1, (a | b).sum())), 3)
        return {k: iou for k in bs}
    vote = np.mean(list(bs.values()), axis=0) >= 0.5
    return {k: round(float((b & vote).sum() / max(1, (b | vote).sum())), 3) for k, b in bs.items()}


def cut_or_card(rgb, alpha):
    """Правило R14-2 одной функцией: вернуть ('cut', rgba) если вырез зелёный/жёлтый, иначе ('card', rgb) — фото целиком."""
    col, why, m = cut_gate(alpha, rgb)
    if col == 'red':
        return 'card', rgb, why
    rgba = np.dstack([np.asarray(rgb, np.uint8)[..., :3], (np.clip(alpha, 0, 1) * 255).astype(np.uint8)])
    return 'cut', rgba, why


# ---------------- R14-3 VOID ----------------
VOID_FLAT = (0.35, 0.50)


def flat_share(gray, mask=None, bs=12, thr=1.5, coarse=4):
    """Доля «пустых» блоков среди блоков фона (mask — где можно мерить).
    Блок пустой, только если ровный и сам (σ < thr), и в окрестности ×4 (σ < 2·thr): размытое фото/градиент
    тона даёт крупную вариацию и пустым НЕ считается — пустота = ровная бумага/заливка."""
    h, w = gray.shape
    H, W = h // bs * bs, w // bs * bs
    g = gray[:H, :W].reshape(H // bs, bs, W // bs, bs)
    sd = g.std(axis=(1, 3))
    mean = g.mean(axis=(1, 3))
    k = coarse
    cm = np.sqrt(np.maximum(nd.uniform_filter(mean ** 2, k, mode='nearest') - nd.uniform_filter(mean, k, mode='nearest') ** 2, 0))
    empty = (sd < thr) & (cm < 2 * thr)
    if mask is None:
        use = np.ones_like(sd, bool)
    else:
        use = mask[:H, :W].reshape(H // bs, bs, W // bs, bs).mean(axis=(1, 3)) > 0.9
    return float(empty[use].mean()) if use.any() else 0.0


def void_gate(frame, alpha=None):
    """frame: кадр (H,W,3 uint8), alpha: где стоит вырезанный герой (H,W 0..1) или None.
    Красный: фон вокруг героя пустой (>50 % ровных блоков) и/или под героем нет тени."""
    f = np.asarray(frame, np.float32)
    gray = f[..., :3].mean(-1) if f.ndim == 3 else f
    why, cols = [], []
    if alpha is None:
        fs = flat_share(gray)
        info = dict(flat=round(fs, 2))
    else:
        hero = alpha > 0.5
        around = nd.binary_dilation(hero, iterations=60) & ~nd.binary_dilation(hero, iterations=6)
        fs = flat_share(gray, around)
        # тень: полоса под нижней кромкой героя темнее фона рядом
        ys, xs = np.where(hero)
        shadow = None
        if len(ys):
            y1, x0, x1 = ys.max(), xs.min(), xs.max()
            below = gray[min(gray.shape[0] - 1, y1 + 2):min(gray.shape[0], y1 + 40), x0:min(gray.shape[1], x1 + 30)]
            side = gray[max(0, y1 - 40):y1, max(0, x0 - 80):max(1, x0 - 10)]
            if below.size and side.size:
                shadow = float(np.median(side) - np.median(below))
        info = dict(flat=round(fs, 2), shadow=None if shadow is None else round(shadow, 1))
        if shadow is not None and shadow < 3:
            cols.append('yellow'); why.append('под героем не видно тени')
    y, r = VOID_FLAT
    if fs > r:
        cols.append('red'); why.append(f'пустой фон {fs:.0%}')
    elif fs > y:
        cols.append('yellow'); why.append(f'фон почти пустой {fs:.0%}')
    if alpha is not None and fs > r and 'под героем не видно тени' in why:
        why.append('вырез висит в пустоте')
    return worst(cols or ['green']), why, info


def void_gate_mp4(mp4, cuts, fps=30):
    """По середине каждого плана (последний план = заставка, не считается)."""
    fr = read_gray(mp4, fps, 216, 384)
    rows = []
    for i in range(len(cuts) - 2):
        t = (cuts[i] + cuts[i + 1]) / 2
        col, why, info = void_gate(fr[min(len(fr) - 1, int(t * fps))])
        rows.append(dict(plan=i + 1, t=round(t, 2), col=col, why=why, **info))
    return worst([r['col'] for r in rows] or ['green']), rows


# ---------------- R14-5 CONTENT («мало содержания») ----------------
# Кадр = только заголовок на размытом/ровном фоне, без предмета (Звартноц v2, план 3 «1970 մրցույթ»).
# Содержание = резкие края (текст, рисунок, фото в фокусе; крупинки <400 px не считаются)
#            + плоские фигуры с чёткой кромкой (пазл, плашка) — их края в счёт почти не попадают.
# Мерим в окне студии x110–890 × y250–1240 (из 1080×1920). Последний план (заставка) не считается.
# Калибровка 21.12: Звартноц v2 — план 3 0,15, остальные 0,27–0,57; narek-1/narek-2 — 0,29–0,85, заставка 0,08.
CONTENT_LIM = (0.22, 0.10)   # жёлтый ниже 0,22, красный ниже 0,10
CONTENT_WIN = (110, 250, 890, 1240)


def content_share(frame, win=CONTENT_WIN):
    """frame: (H,W,3) uint8. Возвращает (доля содержания, доля резких краёв, доля плоских фигур) в окне."""
    im = np.asarray(frame)
    if im.ndim == 2:
        im = np.stack([im] * 3, -1)
    H0, W0 = im.shape[:2]
    try:
        from PIL import Image
        a = np.asarray(Image.fromarray(im[..., :3].astype(np.uint8)).resize((540, 960)), np.float32)
    except Exception:
        a = im[..., :3].astype(np.float32)
    h, w = a.shape[:2]
    g = a.mean(-1)
    lap = np.abs(nd.laplace(nd.gaussian_filter(g, 0.7)))
    obj = nd.binary_dilation(lap > 6, iterations=6)
    lab, n = nd.label(obj)
    edges = np.zeros_like(obj)
    if n:
        sz = nd.sum(obj, lab, range(1, n + 1))
        edges = np.isin(lab, 1 + np.where(sz >= 400)[0])
    G = np.sqrt(sum(nd.sobel(nd.gaussian_filter(a[..., c], 1), ax) ** 2 for c in range(3) for ax in (0, 1)))
    flat = G < 12
    lab, n = nd.label(flat)
    shapes = np.zeros_like(flat)
    if n:
        sz = nd.sum(flat, lab, range(1, n + 1))
        big = int(np.argmax(sz)) + 1
        for i in np.where(sz > 1500)[0] + 1:
            if i == big:
                continue
            m = lab == i
            ring = nd.binary_dilation(m, iterations=3) & ~m
            if ring.any() and G[ring].mean() > 60:
                shapes |= m
    x0, y0, x1, y1 = win
    sx, sy = w / 1080, h / 1920
    sl = (slice(int(y0 * sy), int(y1 * sy)), slice(int(x0 * sx), int(x1 * sx)))
    u = edges | shapes
    return float(u[sl].mean()), float(edges[sl].mean()), float(shapes[sl].mean())


def content_gate(frame):
    c, e, s = content_share(frame)
    y, r = CONTENT_LIM
    info = dict(content=round(c, 2), edges=round(e, 2), shapes=round(s, 2))
    if c < r:
        return 'red', [f'почти нет содержания {c:.0%} (нужен предмет: фото, вырез, рисунок)'], info
    if c < y:
        return 'yellow', [f'мало содержания {c:.0%} — один заголовок на фоне?'], info
    return 'green', [], info


def grab_rgb(mp4, t, w=540, h=960):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, t):.3f}', '-i', mp4, '-frames:v', '1',
                        '-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
    b = np.frombuffer(p.stdout, np.uint8)
    return b[:w * h * 3].reshape(h, w, 3) if b.size >= w * h * 3 else None


def content_gate_mp4(mp4, cuts):
    """По середине каждого плана; последний план (заставка) не считается."""
    rows = []
    for i in range(len(cuts) - 2):
        t = (cuts[i] + cuts[i + 1]) / 2
        fr = grab_rgb(mp4, t)
        if fr is None:
            continue
        col, why, info = content_gate(fr)
        rows.append(dict(plan=i + 1, t=round(t, 2), col=col, why=why, **info))
    return worst([r['col'] for r in rows] or ['green']), rows


# ---------------- R14-4 FINAL ----------------
# Формулы финалов (класс смысла). Одинаковый класс с одним из последних 5 = red.
FORMULAS = [
    ('either_or', r'(՞.{0,40}թե՞)|(\bթե\b.{0,30}՞)|\bили\b.*\?'),               # «камни или место?»
    ('remember', r'հիշ\w*՞|\bпомните\b|\bпомнишь\b'),                              # «а вы помните?»
    ('you_question', r'^\s*(իսկ\s+)?(դուք|դու)\b.*՞|^\s*а\s+вы\b.*\?'),          # «а вы кого провожали?»
    ('motto', r'չկա,?\s*բայց\s*կա|нет,?\s*но\s*есть'),                              # «Չկա, բայց կա»
    ('still_stands', r'(դեռ|մինչ\s*օրս)\s+\w+|до\s+сих\s+пор|всё\s+ещё'),          # «а X всё ещё …»
    ('gone_only', r'(այլևս\s+չկա|больше\s+нет)$'),
]


def norm_words(s):
    s = s.lower().replace('՝', ' ').replace('։', ' ')
    return [w for w in re.findall(r'\w+', s) if len(w) > 2]


def stems(s, k=4):
    return {w[:k] for w in norm_words(s)}


def trigram_sim(a, b):
    A = {a[i:i + 3] for i in range(len(a) - 2)}; B = {b[i:i + 3] for i in range(len(b) - 2)}
    return len(A & B) / max(1, len(A | B))


def formula_of(s):
    t = s.strip().lower()
    return [name for name, rx in FORMULAS if re.search(rx, t)]


def load_finals(path=FINALS):
    if not os.path.exists(path):
        return []
    return json.load(open(path, encoding='utf-8'))['finals']


def final_gate(text, history=None, last=5):
    """Сравнивает финал с последними 5: формула (класс смысла), основы слов (Жаккар по первым 4 буквам), триграммы."""
    hist = (history if history is not None else load_finals())[-last:]
    mine = formula_of(text)
    rows, cols = [], []
    for h in hist:
        ht = h['final'] if isinstance(h, dict) else h
        js = len(stems(text) & stems(ht)) / max(1, len(stems(text) | stems(ht)))
        tg = trigram_sim(text.lower(), ht.lower())
        same = sorted(set(mine) & set(formula_of(ht)) - {'motto'})
        col = 'red' if (same or js >= 0.4 or tg >= 0.45) else ('yellow' if js >= 0.25 or tg >= 0.3 else 'green')
        rows.append(dict(video=h.get('video', '?') if isinstance(h, dict) else '?', final=ht, stems=round(js, 2),
                         tri=round(tg, 2), formula=same, col=col))
        cols.append(col)
    why = [f'похоже на «{r["final"]}» ({r["video"]}): ' + (f'та же формула {r["formula"]}' if r['formula'] else f'слова {r["stems"]}, буквы {r["tri"]}')
           for r in rows if r['col'] != 'green']
    if 'motto' in mine and len(mine) == 1:
        cols.append('yellow'); why.append('финал = только девиз «Չկա, բայց կա» — это подпись, а не мысль ролика')
    return worst(cols or ['green']), why, dict(formula=mine, rows=rows)


def add_final(video, text, date, path=FINALS):
    data = {'finals': load_finals(path)}
    data['finals'].append(dict(video=video, date=date, final=text))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------------- CLI ----------------
def _arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else default


def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    cmd, x = sys.argv[1], sys.argv[2]
    from PIL import Image
    if cmd == 'swipe':
        sw = _arg('--swipes'); sw = [float(v) for v in sw.split(',')] if sw else None
        col, rows = swipe_gate(x, sw); out = dict(rule='R14-1 SWIPE', col=col, rows=rows)
    elif cmd == 'cut':
        im = Image.open(x).convert('RGBA'); a = np.asarray(im)[..., 3] / 255.0
        src = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else None
        rgb = np.asarray(Image.open(src).convert('RGB').resize(im.size)) if src else np.asarray(im)[..., :3]
        col, why, m = cut_gate(a, rgb if src else None); out = dict(rule='R14-2 CUT', col=col, why=why, **m)
    elif cmd == 'void':
        fr = np.asarray(Image.open(x).convert('RGB'))
        al = np.asarray(Image.open(sys.argv[3]).convert('L').resize(fr.shape[1::-1])) / 255.0 if len(sys.argv) > 3 else None
        col, why, info = void_gate(fr, al); out = dict(rule='R14-3 VOID', col=col, why=why, **info)
    elif cmd == 'content':
        from PIL import Image
        col, why, info = content_gate(np.asarray(Image.open(x).convert('RGB'))); out = dict(rule='R14-5 CONTENT', col=col, why=why, **info)
    elif cmd == 'contentmp4':
        col, rows = content_gate_mp4(x, [float(v) for v in _arg('--cuts').split(',')]); out = dict(rule='R14-5 CONTENT', col=col, rows=rows)
    elif cmd == 'voidmp4':
        cuts = [float(v) for v in _arg('--cuts').split(',')]
        col, rows = void_gate_mp4(x, cuts); out = dict(rule='R14-3 VOID', col=col, rows=rows)
    elif cmd == 'final':
        col, why, info = final_gate(x); out = dict(rule='R14-4 FINAL', col=col, why=why, **info)
        if '--add' in sys.argv:
            add_final(_arg('--video', '?'), x, _arg('--date', ''))
    else:
        print(__doc__); return 2
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 1 if out['col'] == 'red' else 0


if __name__ == '__main__':
    sys.exit(main())
