#!/usr/bin/env python3
"""Шаблон роликов «вид A + C» (выбор Нарека 17.12 20:15; отзывы 21:36 и 22:22) — сборщик по умолчанию с r32.

  PATH=$PWD/_bin:$PATH python3 tools/look_ac.py content/scenes/<имя>.json [--out <mp4>] [--fps 60] [--frames t1,t2 --dir <папка>]

Что умеет (docs/STUDIO.md §15–§19):
- виды планов: "card" (фото карточкой на бумаге + вопрос над ней — только в начале), "collage" (отпечатки на бумаге, вид C),
  "full" (фото во весь экран, вид A; здание читается и после среза боков площадкой);
- 60 к/с; движения — пружина с критическим затуханием (без перелёта), 0,45–0,7 с; на быстрых влётах — размытие движения;
- всё положение — с долями пикселя одним аффинным преобразованием (поворот + масштаб + сдвиг); после посадки карточка стоит;
- субтитры Black: тёмная плашка строки + цветная плашка ключевого слова; плашка по реальным границам букв (с хвостами),
  поля одинаковые, растёт плавно, слово появляется только когда плашка его уже накрыла; один текст за раз;
- залитые иконки на своей подложке, толстые стрелки, упирающиеся в предмет; печать, письмо с подписями; финал-девиз;
- звук: у каждого влёта, стрелки, иконки (вход и уход), печати, подписи, ключевой плашки — свой мягкий звук по смыслу,
  пик каждого звука = пик голоса − 9…−18 dB; голос + подложка + гул; −14 LUFS;
- рядом с mp4 пишет <mp4>.elements.json: рамки всех элементов на каждом кадре, замеры контраста по реальным пикселям,
  запас плашки, толщину линий, события звука — по нему гейты tools/law_ac.py (они же запускаются в конце сборки).
Рисунок/фото здания код не дорисовывает: только двигает, режет, смешивает (CLAUDE.md §4); графика ролика — кодом (решение 18.11).
"""
import json, math, os, subprocess, sys, tempfile
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
FFMPEG = str(ROOT / '_bin/ffmpeg') if (ROOT / '_bin/ffmpeg').exists() else 'ffmpeg'
W, H = 1080, 1920
FONT = str(ROOT / 'content/remotion/v5/NSA-Black.ttf')
LATIN = '/System/Library/Fonts/Supplemental/Arial Black.ttf'

# безопасное окно (дополнение 8, 17.12 22:22): после среза боков площадкой и под интерфейсом всё важное — здесь
SAFE = dict(x0=130, x1=950, y0=290, y1=1250, right_below_y=960, right_x1=890)
CX = 510          # центр композиции по x (окно ниже 960: 130–890)

# окно смысла (задача 126e, советник 18.12): Reels на iPhone во весь экран режет бока (видно x 97–983), лента Facebook и
# Instagram показывает 9:16 как 4:5 (видно y 285–1635). Смысловой кадр = их пересечение 886×1350 по центру. Режим сцены
# "frame": "win" (по умолчанию с g-afrikyan v9): сцена пишется в координатах прежнего кадра 1080×1920, шаблон сам «отъезжает»:
#  — (v10: раскладку теперь задаёт окно смысла MEAN ниже; K_FULL/_map_full — только история v9)
#  — фото во весь экран: прежний кадр целиком ложится в окно (K_FULL), снаружи — тот же снимок шире (больше стены/здания);
#    где снимка не хватает — продление краёв самим снимком (отражение от края, мягкое смягчение вдаль, без рамки и затемнения);
#  — карточка/коллаж: главная карточка ×K_PAPER (850 → 740 px), центр по высоте 625 → 900; подложки уходят за окно, снаружи
#    та же бумага. Текст (SAFE) не двигается. "frame": "full" — прежняя раскладка (старые сцены).
WIN = dict(x0=97, y0=285, x1=983, y1=1635)
WCX, WCY = 540.0, 960.0
K_FULL = min((WIN['x1'] - WIN['x0']) / W, (WIN['y1'] - WIN['y0']) / H)      # 0,703: прежний кадр 1080×1920 целиком в 886×1350
# окно смысла v10 (задача 126e-2, Нарек 18.12: «справа кнопки — лайки и всё такое, сверху тоже кнопки, снизу текст подписи»):
# всё, что зритель должен увидеть (здание/subject целиком, главная карточка, схема, печать, иконки, стрелки, текст, девиз), —
# в MEAN = срез боков iPhone ∩ лента 4:5 ∩ без колонки кнопок справа (x > 900 от y ≈ 700), шапки (y < 290) и подписи (y > 1250).
# WIN (886×1350) остаётся границей «видимого»: за MEAN — только продолжение того же фото или бумаги, края подложек.
MEAN = dict(x0=120, y0=300, x1=880, y1=1240)
MCX, MCY = 500.0, 770.0       # центр композиции
MEAN_PAD = 12.0               # запас от края окна смысла
PAPER_MAIN_BOTTOM = 945.0     # главное на бумаге — над субтитром (субтитр от y 956)
K_PAPER = 0.85
PAPER_CX = 500.0
PAPER_FROM_Y, PAPER_TO_Y = 625.0, 680.0
EXT_RAMP = 70.0             # продление края: на столько px от края снимка смягчение доходит до полного

YEL, INK, PAPER = (255, 200, 61), (27, 21, 18), (255, 253, 247)
TER_DARK = (158, 44, 28)
ICON_DISK = (130, 36, 22)   # круг иконки темнее: жёлтые части значка к нему ≥ 6:1      # плашка ключа под белым текстом: ≥ 7:1 (терракота v5 (200,65,43) даёт 4,9:1)
KEY_RED = (200, 65, 43)      # #C8412B — ключевое слово под белым (советник 18.12), 4,9:1
LARGE_TEXT = 80              # крупный текст: порог контраста С60 4,5:1 (меньше — 7:1)
PLATE = (29, 23, 20)
WHITE = (255, 255, 255)
CREAM = (255, 248, 236)

TEXT_SIZE = 80
MARGIN = 22                   # поля плашки вокруг реальных границ букв (гейт: ≥ 10 px)
MAX_LINE_W = SAFE['right_x1'] - SAFE['x0'] - 2 * MARGIN - 20


# ---------------- шрифт ----------------
@lru_cache(None)
def _f(sz):
    return ImageFont.truetype(FONT, int(sz))


@lru_cache(None)
def _fl(sz):
    return ImageFont.truetype(LATIN, int(sz * 0.86))


@lru_cache(None)
def _cmap():
    from fontTools.ttLib import TTFont
    return set(TTFont(FONT).getBestCmap())


def _runs(txt):
    out = []
    for ch in txt:
        arm = ord(ch) in _cmap()
        if out and out[-1][0] == arm:
            out[-1][1] += ch
        else:
            out.append([arm, ch])
    return out


def tlen(txt, sz):
    return sum(_f(sz).getlength(s) if a else _fl(sz).getlength(s) for a, s in _runs(txt))


def draw_text(d, xy, txt, sz, fill):
    x, y = xy
    for a, s in _runs(txt):
        if a:
            d.text((x, y), s, font=_f(sz), fill=fill)
            x += _f(sz).getlength(s)
        else:
            dy = _f(sz).getmetrics()[0] - _fl(sz).getmetrics()[0]
            d.text((x, y + dy), s, font=_fl(sz), fill=fill)
            x += _fl(sz).getlength(s)


@lru_cache(None)
def ink_band(sz):
    """Верх и низ букв строки (с хвостами գ ց ը ղ պ и знаками ՞) — одинаковые для всех строк: плашки не прыгают по высоте."""
    m = Image.new('L', (int(sz * 12), int(sz * 3)), 0)
    draw_text(ImageDraw.Draw(m), (10, 10), 'ԳՓՅՔգցըղպյփքՙ՞Ճchka.am19', sz, 255)
    b = m.getbbox()
    return b[1] - 10, b[3] - 10


# ---------------- движение ----------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def spring(tau, dur=0.6):
    """Пружина с критическим затуханием 0 → 1 без перелёта; к dur ровно 1 (ωd = 8, остаток скорости ≈ 0,04/с)."""
    if tau <= 0:
        return 0.0
    if tau >= dur:
        return 1.0
    w = 8.0 / dur
    end = 1 - (1 + w * dur) * math.exp(-w * dur)
    return (1 - (1 + w * tau) * math.exp(-w * tau)) / end


def smooth(x):
    x = clamp(x)
    return x * x * x * (x * (6 * x - 15) + 10)     # smootherstep: плавный вход и выход


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


# ---------------- картинки ----------------
POOL = ''


@lru_cache(None)
def img(name, crop=None):
    im = Image.open(ROOT / POOL / name).convert('RGB')
    return im.crop(tuple(crop)) if crop else im


def photo_of(p):
    """Фото плана «во весь экран» (с кропом "crop": [x0, y0, x1, y1] пикселей исходника) — все координаты плана в пикселях кропа."""
    return img(p['photo'], tuple(p['crop']) if p.get('crop') else None)


@lru_cache(None)
def paper_bg():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W * 0.5) / W) ** 2 + ((y - H * 0.4) / H) ** 2) / 0.75
    d = np.clip(d, 0, 1)[..., None]
    a, b = np.array([247, 240, 225], np.float32), np.array([230, 218, 194], np.float32)
    return Image.fromarray((a * (1 - d) + b * d).astype(np.uint8), 'RGB').convert('RGBA')


def affine_patch(src, cx, cy, rot, s, box=None):
    """Одно аффинное преобразование: src (RGBa, премноженная альфа) центром в (cx, cy) с долями пикселя, поворот rot° по часовой,
    масштаб s. Возвращает (патч RGBa, x0, y0) — патч ровно на целой сетке кадра, сдвиг дробный внутри выборки.
    Источник окружён прозрачной каймой 3 px: край карточки интерполируется (сглажен), а не включается/выключается целым пикселем."""
    src = _padded(src)
    w, h = src.size
    th = math.radians(rot)
    c, sn = math.cos(th), math.sin(th)
    if box is None:
        pts = [((u - w / 2) * s, (v - h / 2) * s) for u, v in ((0, 0), (w, 0), (0, h), (w, h))]
        xs = [cx + px * c - py * sn for px, py in pts]
        ys = [cy + px * sn + py * c for px, py in pts]
        box = (math.floor(min(xs)) - 2, math.floor(min(ys)) - 2, math.ceil(max(xs)) + 2, math.ceil(max(ys)) + 2)
    x0, y0, x1, y1 = box
    # обратное: экран (X,Y) → src (u,v):  u = ((X-cx)c + (Y-cy)sn)/s + w/2 ; v = (-(X-cx)sn + (Y-cy)c)/s + h/2
    a, b = c / s, sn / s
    d, e = -sn / s, c / s
    cc = ((x0 - cx) * c + (y0 - cy) * sn) / s + w / 2
    f = (-(x0 - cx) * sn + (y0 - cy) * c) / s + h / 2
    patch = src.transform((x1 - x0, y1 - y0), Image.AFFINE, (a, b, cc, d, e, f), Image.BICUBIC)
    return patch, x0, y0


_PAD_CACHE = {}


def _padded(src, pad=3):
    k = id(src)
    hit = _PAD_CACHE.get(k)
    if hit is not None and hit[0] is src:
        return hit[1]
    out = Image.new(src.mode, (src.width + 2 * pad, src.height + 2 * pad), (0, 0, 0, 0))
    out.paste(src, (pad, pad))
    if len(_PAD_CACHE) > 64:
        _PAD_CACHE.clear()
    _PAD_CACHE[k] = (src, out)
    return out


def comp(fr, patch_rgba, x, y):
    """alpha_composite с выходом за край кадра."""
    sx, sy = max(0, -x), max(0, -y)
    if sx >= patch_rgba.width or sy >= patch_rgba.height or x >= W or y >= H:
        return
    crop = patch_rgba.crop((sx, sy, min(patch_rgba.width, W - x), min(patch_rgba.height, H - y)))
    fr.alpha_composite(crop, (x + sx, y + sy))


def corners_box(w, h, cx, cy, rot, s):
    th = math.radians(rot)
    c, sn = math.cos(th), math.sin(th)
    pts = [((u - w / 2) * s, (v - h / 2) * s) for u, v in ((0, 0), (w, 0), (0, h), (w, h))]
    xs = [cx + px * c - py * sn for px, py in pts]
    ys = [cy + px * sn + py * c for px, py in pts]
    return [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)]


@lru_cache(None)
def card_src(name, w, h, fx=0.5, fy=0.5, crop=None, border=20):
    im = img(name)
    if crop:
        im = im.crop(tuple(crop))
    iw, ih = w - 2 * border, h - 2 * border
    s = max(iw / im.width, ih / im.height)
    ox, oy = (iw - im.width * s) * fx, (ih - im.height * s) * fy
    ph = im.transform((iw, ih), Image.AFFINE, (1 / s, 0, -ox / s, 0, 1 / s, -oy / s), Image.BICUBIC)
    c = Image.new('RGBA', (w, h), PAPER + (255,))
    c.paste(ph, (border, border))
    return c


SP = 70


@lru_cache(None)
def shadow_src(w, h):
    """Мягкая тень карточки с запасом SP по краям (край не режется прямоугольником), премноженная."""
    a = Image.new('L', (w + 2 * SP, h + 2 * SP), 0)
    a.paste(255, (SP, SP, SP + w, SP + h))
    a = a.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.42))
    sh = Image.new('RGBA', a.size, (0, 0, 0, 0))
    sh.putalpha(a)
    return sh.convert('RGBa')


# Тень «слоями» (эталоны Нарека 18.12 p2/p4, report/refs/narek-1812/README.md; CLAUDE.md «РАЗМЕРЫ И КАЧЕСТВО» п.3):
# контактная — узкая и плотная у самого края, общая — широкая и прозрачная ниже. Сцена: "shadow": "layered"; без ключа — прежняя одна тень.
SHADOW_MODE = 'one'
SHADOW_LAYERS = (  # (размытие px, непрозрачность, сдвиг x, сдвиг y) при 1080×1920
    (7, 0.30, 0, 6),      # контакт: карточка «стоит» на бумаге
    (34, 0.24, 4, 30),    # общая: глубина, отрыв от фона
)


@lru_cache(None)
def shadow_layer_src(w, h, blur, op):
    a = Image.new('L', (w + 2 * SP, h + 2 * SP), 0)
    a.paste(255, (SP, SP, SP + w, SP + h))
    a = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * op))
    sh = Image.new('RGBA', a.size, (0, 0, 0, 0))
    sh.putalpha(a)
    return sh.convert('RGBa')


def put_card(fr, src_rgba, cx, cy, rot, s, alpha=1.0, grey=0.0, shadow=True, blur=None):
    """Карточка с тенью; blur = список (cx,cy,rot,s) подвыборок для размытия движения."""
    src = src_rgba
    if grey > 0:
        src = Image.blend(src, src.convert('L').convert('RGBA'), grey)
    poses = blur or [(cx, cy, rot, s)]
    w, h = src.size
    if shadow and SHADOW_MODE == 'layered':
        for bl, op, ox, oy in SHADOW_LAYERS:
            _put(fr, shadow_layer_src(w, h, bl, op), [(p[0] + ox * p[3], p[1] + oy * p[3], p[2], p[3]) for p in poses], alpha)
    elif shadow:
        sh = shadow_src(w, h)
        _put(fr, sh, [(p[0] + 6, p[1] + 24, p[2], p[3]) for p in poses], alpha)
    _put(fr, src.convert('RGBa'), poses, alpha)


def _put(fr, src, poses, alpha):
    boxes = [corners_box(src.width, src.height, *p) for p in poses]
    box = (math.floor(min(b[0] for b in boxes)) - 2, math.floor(min(b[1] for b in boxes)) - 2,
           math.ceil(max(b[2] for b in boxes)) + 2, math.ceil(max(b[3] for b in boxes)) + 2)
    if box[2] <= 0 or box[3] <= 0 or box[0] >= W or box[1] >= H:
        return
    acc = None
    for p in poses:
        patch, x0, y0 = affine_patch(src, *p, box=box)
        a = np.asarray(patch, dtype=np.float32)
        acc = a if acc is None else acc + a
    acc /= len(poses)
    if alpha < 1:
        acc *= alpha
    rgba = Image.fromarray(np.clip(acc + 0.5, 0, 255).astype(np.uint8), 'RGBa').convert('RGBA')
    comp(fr, rgba, box[0], box[1])


# ---------------- окно смысла 886×1350 (frame "win") ----------------
def _map_paper(x, y):
    return PAPER_CX + K_PAPER * (float(x) - WCX), PAPER_TO_Y + K_PAPER * (float(y) - PAPER_FROM_Y)


def _half(w, h, rot, s=1.0, pad=0.0):
    th = math.radians(rot)
    c, sn = abs(math.cos(th)), abs(math.sin(th))
    return (w * c + h * sn) * s / 2 + pad, (w * sn + h * c) * s / 2 + pad


def _into_mean(cx, cy, hw, hh, bottom=None):
    """Сдвинуть центр предмета так, чтобы его рамка (полуширина hw, полувысота hh) легла в окно смысла MEAN с запасом;
    bottom — нижняя граница поуже (главное на бумаге — над субтитром), если по высоте помещается."""
    x0, x1 = MEAN['x0'] + MEAN_PAD + hw, MEAN['x1'] - MEAN_PAD - hw
    y0, y1 = MEAN['y0'] + MEAN_PAD + hh, MEAN['y1'] - MEAN_PAD - hh
    if bottom is not None and bottom - hh >= y0:
        y1 = min(y1, bottom - hh)
    cx = (x0 + x1) / 2 if x0 > x1 else min(x1, max(x0, cx))
    cy = (y0 + y1) / 2 if y0 > y1 else min(y1, max(y0, cy))
    return cx, cy


def _map_full(x, y):
    return WCX + K_FULL * (float(x) - WCX), WCY + K_FULL * (float(y) - WCY)


def fit_plan_win(p):
    """Сцена в координатах прежнего кадра → окно смысла MEAN (один раз на план). Фото во весь экран: камера — full_cam
    (p['_win']); иконки плана остаются на тех же местах снимка и прижимаются в окно. Карточка/коллаж: позиции и размеры
    карточек, схемы, печати, письма, иконок (×K_PAPER к центру x 500); главное (карточка вида «карточка», главные карточки
    там, где они главные, схема, печать, иконки) прижимается в MEAN, главная карточка и схема — над субтитром."""
    if p.get('_fit'):
        return
    p['_fit'] = True
    if p['view'] == 'full':
        p['_win'] = True
        if p.get('icons'):
            s0, ox0, oy0 = full_cam0(p, p['a'])
            s1, ox1, oy1 = full_cam(p, p['a'])
            for ic in p['icons']:
                x, y = ox1 + (ic['cx'] - ox0) / s0 * s1, oy1 + (ic['cy'] - oy0) / s0 * s1
                ic['cx'], ic['cy'] = _into_mean(x, y, *_icon_half(ic))
        return
    for c in ([p['card']] if p.get('card') else []) + list(p.get('cards') or []):
        c['cx'], c['cy'] = _map_paper(c['cx'], c['cy'])
        c['w'], c['h'] = int(round(c['w'] * K_PAPER)), int(round(c['h'] * K_PAPER))
        for m in c.get('moves') or []:
            m['cx'], m['cy'] = _map_paper(m['cx'], m['cy'])
    if p.get('card'):
        c = p['card']
        c['cx'], c['cy'] = _into_mean(c['cx'], c['cy'], *_half(c['w'], c['h'], c.get('rot', 0.0), 1.0, 4), bottom=PAPER_MAIN_BOTTOM)
    for c in p.get('cards') or []:
        if not c.get('main'):
            continue
        mu = c.get('main_until')
        c['cx'], c['cy'] = _into_mean(c['cx'], c['cy'], *_half(c['w'], c['h'], c['rot'], 1.0, 4), bottom=PAPER_MAIN_BOTTOM)
        for m in c.get('moves') or []:
            if mu is None or m['at'] < mu:
                m['cx'], m['cy'] = _into_mean(m['cx'], m['cy'], *_half(c['w'], c['h'], m['rot'], m.get('s', 1.0), 4),
                                              bottom=PAPER_MAIN_BOTTOM)
    sm = p.get('scheme')
    if sm:
        sm['cx'], sm['cy'] = _map_paper(sm['cx'], sm['cy'])
        sm['s'] = float(sm.get('s', 1.0)) * K_PAPER
        sm['cx'], sm['cy'] = _into_mean(sm['cx'], sm['cy'], *_half(sm['w'], sm['h'], sm.get('rot', 0.0), sm['s'], 6),
                                        bottom=PAPER_MAIN_BOTTOM)
    for key in ('stamp', 'letter'):
        if p.get(key):
            p[key]['cx'], p[key]['cy'] = _map_paper(p[key]['cx'], p[key]['cy'])
    if p.get('stamp'):
        st = p['stamp']
        src = stamp_src(st['text'])
        st['cx'], st['cy'] = _into_mean(st['cx'], st['cy'], *_half(src.width, src.height, st['rot'], 1.0, 4))
    for ic in p.get('icons') or []:
        ic['cx'], ic['cy'] = _map_paper(ic['cx'], ic['cy'])
        ic['cx'], ic['cy'] = _into_mean(ic['cx'], ic['cy'], *_icon_half(ic))


def _icon_half(ic):
    n = int(ic.get('size', 200)) - 72
    hw, hh = _half(n, n, 5, 1.04, 4)
    return hw, hh + 8                     # + покачивание ±6


# ---------------- сцена ----------------
class Scene:
    def __init__(self, S, fps=60):
        global POOL
        global SHADOW_MODE
        self.S = S
        POOL = S.get('pool', '')
        SHADOW_MODE = 'layered' if S.get('shadow') == 'layered' else 'one'   # эталоны 18.12: тень слоями только по ключу сцены
        self.fps = fps
        self.end = float(S['end'])
        v = S['voice']
        self.vo_at = float(v.get('at', 0.3))
        wj = json.loads((ROOT / v['words']).read_text(encoding='utf-8'))
        # "gaps": [[секунда голоса, пауза с]] — вставить тишину в голос (дубль один, пауза перед выводом длиннее; голос не переписан)
        self.gaps = sorted((float(a), float(b)) for a, b in v.get('gaps') or [])

        def sh(x):
            return x + sum(b for a, b in self.gaps if x >= a)
        self.words = [dict(w=x['w'], s=sh(x['start']) + self.vo_at, e=sh(x['end']) + self.vo_at) for x in wj['words']]
        self.keys = set(S.get('keys') or [])
        self.plans = S['plans']
        self.frame = S.get('frame', 'win')
        # вид по умолчанию с 18.12 — «Галерея 3D» (выбор Нарека 13:40, tools/look_g3d.py, STUDIO §23); прежний — "style": "flat"
        self.style = S.get('style', 'gallery3d')
        if self.style == 'gallery3d':
            _g3d().fit_scene(self)
        elif self.frame == 'win':
            for p in self.plans:
                fit_plan_win(p)
        self.final =next((p['final'] for p in self.plans if p.get('final')), None)
        sub = S.get('subs') or {}
        self.chunks = self.build_chunks(float(sub.get('from', 0)), float(sub.get('until', self.final['at'] if self.final else self.end)))

    # -- субтитры: ≤ 2 строк, ≤ 3 слов в строке, одна смысловая порция — один текст на экране --
    def build_chunks(self, t_from, t_until):
        chunks, cur = [], None
        for w in self.words:
            if w['s'] < t_from or w['s'] >= t_until:
                continue
            pi = self.plan_index(w['s'])
            newsent = cur is not None and cur['words'][-1]['w'][-1] in '։…՝'
            if cur is None or cur['plan'] != pi or newsent:
                cur = dict(plan=pi, lines=[[]], words=[])
                chunks.append(cur)
            ln = cur['lines'][-1]
            if ln and (len(ln) >= 3 or line_width(ln + [w], TEXT_SIZE, self.keys) + 2 * MARGIN > MAX_LINE_W):
                if len(cur['lines']) == 2:
                    cur = dict(plan=pi, lines=[[]], words=[])
                    chunks.append(cur)
                else:
                    cur['lines'].append([])
                ln = cur['lines'][-1]
            ln.append(w)
            cur['words'].append(w)
        for c in chunks:              # одно длинное слово шире окна — порция мельче, но не меньше 64 px (С68 / §14)
            size = TEXT_SIZE
            while size > 64 and max(line_width(l, size, self.keys) for l in c['lines']) + 2 * MARGIN > MAX_LINE_W:
                size -= 2
            c['size'] = size
        for j, c in enumerate(chunks):
            c['from'] = c['words'][0]['s'] - 0.2
        for j, c in enumerate(chunks):
            nxt = chunks[j + 1]['from'] if j + 1 < len(chunks) else 99
            pe = self.plans[c['plan']]['b']
            c['to'] = min(nxt, pe, c['words'][-1]['e'] + 0.9, t_until)
            c['from'] = max(c['from'], self.plans[c['plan']]['a'])
        return chunks

    def plan_index(self, t):
        for i, p in enumerate(self.plans):
            if p['a'] <= t < p['b']:
                return i
        return len(self.plans) - 1

    # -- события звука (детерминированы сценой) --
    def events(self):
        ev = []
        for i, p in enumerate(self.plans):
            if i:
                ev.append(dict(t=p['a'], kind='cut_' + p['view'], what=f'план {i + 1}'))
            if p.get('zoom') and abs(p['zoom'][1] - p['zoom'][0]) >= 0.05:      # наезд/отъезд камеры — мягкий воздух на разгоне
                ev.append(dict(t=p['a'] + 0.3, kind='cam', what=f'камера плана {i + 1}'))
                ev.append(dict(t=p['a'] + (p['b'] - p['a']) * 0.45, kind='cam', what=f'камера плана {i + 1}, середина'))
            for c in p.get('cards') or []:
                if not c.get('under'):                # подложка встаёт вместе со склейкой — её звук = звук склейки
                    ev.append(dict(t=c['at'], kind='card_in', what=c['name']))
                for m in c.get('moves') or []:
                    ev.append(dict(t=m['at'], kind='card_move', what=c['name']))
                if c.get('grey_at') is not None:
                    ev.append(dict(t=c['grey_at'], kind='card_grey', what=c['name']))
            for ic in p.get('icons') or []:
                ev.append(dict(t=ic['at'], kind='icon_in', what=ic['kind']))
                ev.append(dict(t=ic['out'], kind='icon_out', what=ic['kind']))
            for ar in p.get('arrows') or []:
                ev.append(dict(t=ar['at'], kind='arrow', what='стрелка'))
                if ar.get('out') is not None:
                    ev.append(dict(t=ar['out'], kind='arrow_out', what='стрелка'))
            st = p.get('stamp')
            if st:
                ev.append(dict(t=st['at'], kind='stamp', what=st['text']))
                if st.get('out') is not None:
                    ev.append(dict(t=st['out'], kind='stamp_out', what=st['text']))
            lt = p.get('letter')
            if lt:
                ev.append(dict(t=lt['at'], kind='letter_in', what='письмо'))
                n = int(lt.get('lines', 8))
                for k in range(n):
                    ev.append(dict(t=lt['sign_from'] + lt['sign_dur'] * k / n, kind='sign', what=f'подпись {k + 1}'))
            tg = p.get('tags')
            if tg:                                   # номер краской — звук через один (не трещотка), стирание — каждого
                for j, (k, x, y, txt, at, rot) in enumerate(tag_items(tg)):
                    if j % 2 == 0:
                        ev.append(dict(t=at, kind='tag_in', what=txt))
                    ea = tag_erase_at(tg, k)
                    if ea is not None:
                        ev.append(dict(t=ea, kind='tag_erase', what=txt))
            for rg in p.get('rings') or []:
                ev.append(dict(t=rg['at'], kind='ring', what='обвод номера'))
                if rg.get('out') is not None:
                    ev.append(dict(t=rg['out'], kind='ring_out', what='обвод уходит'))
            if p.get('wall'):
                wl = p['wall']
                if wl.get('dark'):
                    ev.append(dict(t=float(wl['dark']['at']), kind='wall_dark', what='стена темнеет'))
                for j, gt in enumerate(wall_group_times(p)):
                    ev.append(dict(t=gt, kind='wall_light', what=f'номера, группа {j + 1}'))
                for j, (k, et) in enumerate(wall_erase_times(p)):      # протирка — у каждой третьей (не трещотка), тихо
                    if j % 3 == 0:
                        ev.append(dict(t=et, kind='tag_erase', what=f'номер {k}'))
            sm = p.get('scheme')
            if sm:
                ev.append(dict(t=sm['at'], kind='card_in', what='схема'))
                ev.append(dict(t=sm['road_at'], kind='road', what='улица'))
                ev.append(dict(t=sm['house_at'], kind='house', what='дом'))
                if sm.get('dim_at') is not None:
                    ev.append(dict(t=sm['dim_at'], kind='dim', what=sm.get('dim', '4 մ')))
                if sm.get('widen_at') is not None:
                    ev.append(dict(t=sm['widen_at'], kind='widen', what='расширение'))
                if sm.get('hit_at') is not None:
                    ev.append(dict(t=sm['hit_at'], kind='dim', what='выступ'))
            if p.get('final'):
                f = p['final']
                ev.append(dict(t=f['at'], kind='motto1', what='девиз'))
                ev.append(dict(t=f['at2'], kind='motto2', what='девиз'))
                ev.append(dict(t=f['site_at'], kind='site', what='chka.am'))
        for c in self.chunks:
            for w in c['words']:
                if w['w'] in self.keys:
                    ev.append(dict(t=w['s'] - 0.04, kind='key_plate', what=disp(w['w'])))
        if self.style == 'gallery3d':
            return _g3d().events(self, ev)
        return sorted(ev, key=lambda e: e['t'])


def line_width(ln, size, keys):
    """Ширина строки так же, как её кладёт text_block (с отступами вокруг ключевых плашек)."""
    sp = _f(size).getlength(' ')
    keypad = MARGIN + 6
    x = 0.0
    for i, w in enumerate(ln):
        if w['w'] in keys and i:
            x += keypad - sp / 2
        x += tlen(disp(w['w']), size) + (sp + (keypad - sp / 2 if w['w'] in keys else 0) if i < len(ln) - 1 else 0)
    return x


def disp(w):
    return w.rstrip('։,՝')


def word_k(t, w):
    """Проявление слова субтитров и его куска плашки — одна кривая (0 → 1 за 0,12 с, с 0,05 с до начала слова в голосе)."""
    return smooth((t - (w['s'] - 0.05)) / 0.12)


# ---------------- текстовый блок ----------------
def text_block(fr, lines, t, cx, y_top, size, scene, mode, all_on=False, rec=None, kind='subs', reveal=True):
    """lines: [[{w,s,e}]]. mode: 'plate' — тёмная плашка строки + ключ на цветной; 'paper' — тушь на бумаге, ключ на TER_DARK.
    Плашка по реальным границам букв + MARGIN, растёт плавно впереди слова. Строки выровнены по левому краю, блок — по центру cx.
    Пишет в rec: рамку блока, запас букв до края плашки (по маскам), контраст текста к пикселям под ним."""
    sp = _f(size).getlength(' ')
    top, bot = ink_band(size)
    mv = MARGIN if mode != 'paper' else 12          # поле плашки по вертикали (на бумаге плашка только у ключа — строки плотнее)
    lh = (bot - top) + 2 * mv + (8 if mode != 'paper' else 2)
    keypad = MARGIN + 6

    def wx(ln):
        xs, x = [], 0.0
        for w in ln:
            if w['w'] in scene.keys and xs:
                x += keypad - sp / 2
            xs.append(x)
            x += tlen(disp(w['w']), size) + sp + (keypad - sp / 2 if w['w'] in scene.keys else 0)
        return xs
    widths = []
    for ln in lines:
        xs = wx(ln)
        widths.append(xs[-1] + tlen(disp(ln[-1]['w']), size))
    bw = max(widths)
    x_left = round(cx - bw / 2)
    # ключ: красный #C8412B под белым (советник 18.12: бордовый TER_DARK «потемнел»); 4,9:1 — только для крупного текста ≥ 80 px
    # (порог С60 для него 4,5:1); мельче 80 px — тёмная терракота (≥ 7:1)
    key_col = YEL if mode == 'plate_y' else (KEY_RED if size >= LARGE_TEXT else TER_DARK)
    key_txt = INK if mode == 'plate_y' else WHITE
    plate_ops = []          # (непрозрачность куска плашки, непрозрачность его слова) — для гейта С69 «пустая плашка»
    base_txt = INK if mode == 'paper' else WHITE
    lay_h = len(lines) * lh + 40
    lay = Image.new('RGBA', (W, lay_h), (0, 0, 0, 0))
    plates = Image.new('L', lay.size, 0)
    pd = ImageDraw.Draw(lay)
    md = ImageDraw.Draw(plates)
    ink_ops = []
    for li, ln in enumerate(lines):
        xs = wx(ln)
        py0 = 20 + li * lh
        ty = py0 + mv - top                  # верх букв = верх плашки + поле
        py1 = py0 + (bot - top) + 2 * mv
        # правый край плашки строки — плавно к правому краю видимых слов (плашка растёт впереди слова)
        if mode != 'paper':
            # плашка и слово — ВМЕСТЕ (советник 18.12: пустые чёрные полоски v6-test на 2,6 / 16,5 / 31,5 с): кусок плашки под словом
            # проявляется той же кривой, что и само слово; плашка впереди слова не растёт
            left = x_left + xs[0] - MARGIN
            settled = None
            for wi, w in enumerate(ln):
                k = 1.0 if (all_on or not reveal) else word_k(t, w)
                if k <= 0:
                    break
                r_full = x_left + xs[wi] + tlen(disp(w['w']), size) + MARGIN
                if k >= 1:
                    settled = r_full
                    continue
                l_seg = left if settled is None else settled - 12
                _rect_aa(lay, plates, l_seg, py0, r_full, py1, PLATE, alpha=k)
                plate_ops.append((k, k))
                break
            if settled is not None and settled - left > 4:
                _rect_aa(lay, plates, left, py0, settled, py1, PLATE)
        for wi, w in enumerate(ln):
            if not (all_on or not reveal) and word_k(t, w) <= 0:
                continue
            k = 1.0 if (all_on or not reveal) else word_k(t, w)
            a = k
            dy = 8 * (1 - k)
            txt = disp(w['w'])
            x = x_left + xs[wi]
            tw = tlen(txt, size)
            if w['w'] in scene.keys:
                kc = key_col
                _rect_aa(lay, plates, x - keypad + 6 if mode != 'paper' else x - MARGIN, py0, x + tw + keypad - 6 if mode != 'paper' else x + tw + MARGIN, py1,
                         kc, alpha=a)
                plate_ops.append((a, a))
                ink_ops.append((x, ty + dy, txt, key_txt, a, True))
            else:
                ink_ops.append((x, ty + dy, txt, base_txt, a, False))
    # буквы поверх всех плашек (следующая строка не закрывает хвосты предыдущей)
    under = np.asarray(lay, dtype=np.float32)
    ink = Image.new('L', lay.size, 0)
    idr = ImageDraw.Draw(ink)
    for x, y, txt, col, a, key in ink_ops:
        m = Image.new('L', lay.size, 0)
        draw_text(ImageDraw.Draw(m), (x, y), txt, size, 255)
        m = m.point(lambda v, a=a: int(v * a))
        col_l = Image.new('RGBA', lay.size, col + (0,))
        col_l.putalpha(m)
        lay.alpha_composite(col_l)
        ink = Image.fromarray(np.maximum(np.asarray(ink), np.asarray(m)))
    oy = int(round(y_top - 20))
    if rec is not None:
        inkm = np.asarray(ink) > 8
        bbs = [b for b in (ink.getbbox(), plates.getbbox()) if b]
        if not bbs:
            comp(fr, lay, 0, oy)
            return
        if ink.getbbox() is None:          # плашка без единой буквы: пустая, если сама уже видна (непрозрачность ≥ 0,2)
            rec.append(dict(kind=kind, box=[plates.getbbox()[0], plates.getbbox()[1] + oy, plates.getbbox()[2], plates.getbbox()[3] + oy],
                            important=True, text=True, size=size, center_x=round(x_left + bw / 2, 1), empty_plate=bool(under[..., 3].max() >= 0.2 * 255),
                            alpha=round(float(under[..., 3].max()) / 255, 3)))
            comp(fr, lay, 0, oy)
            return
        box = [min(b[0] for b in bbs), min(b[1] for b in bbs) + oy, max(b[2] for b in bbs), max(b[3] for b in bbs) + oy]
        el = dict(kind=kind, box=box, important=True, text=True, size=size, center_x=round(x_left + bw / 2, 1))
        # С69: плашка видна (≥ 0,2), а её слово ещё не читается (< половины плашки) — «пустая плашка»
        el['empty_plate'] = any(pa >= 0.2 and ta < 0.5 * pa for pa, ta in plate_ops)
        # запас: каждая буква на плашке — внутри плашки с запасом (по маскам, реальные границы букв)
        pm = np.asarray(plates) > 127
        if mode != 'paper':
            plated = inkm
        else:
            plated = inkm & pm
        if plated.any():
            dist = ndimage.distance_transform_edt(np.pad(pm, 1))[1:-1, 1:-1]
            el['plate_margin'] = round(float(dist[plated].min()), 1) if (pm[plated]).all() else 0.0
        # контраст: пиксели под буквами = кадр с плашками (до букв)
        full = all(op[4] >= 0.99 for op in ink_ops) and ink_ops
        if full and inkm.any():
            base = np.asarray(fr, dtype=np.float32)[max(0, oy):oy + lay.size[1]]
            ys = slice(max(0, -oy), max(0, -oy) + base.shape[0])
            ua = under[ys][..., 3:4] / 255.0
            uc = under[ys][..., :3] * ua + base[..., :3] * (1 - ua)
            cols = np.zeros(inkm.shape + (3,), np.float32)
            for x, y, txt, col, a, key in ink_ops:
                m = Image.new('L', lay.size, 0)
                draw_text(ImageDraw.Draw(m), (x, y), txt, size, 255)
                cols[np.asarray(m) > 8] = col
            sel = inkm[ys]
            # пиксели «под» — кольцо вокруг букв (сами буквы перекрывают фон: берём соседей по 3 px)
            ring = ndimage.binary_dilation(sel, iterations=3) & ~sel
            near = ndimage.distance_transform_edt(~sel, return_indices=True)[1]
            ry, rx = np.nonzero(ring)
            tc = cols[ys][near[0][ry, rx], near[1][ry, rx]]
            el['contrast'] = round(float(np.percentile(contrast_arr(tc, uc[ry, rx]), 5)), 2)
        rec.append(el)
    comp(fr, lay, 0, oy)


def _rect_aa(lay, mask, x0, y0, x1, y1, col, alpha=1.0, r=10):
    """Прямоугольник с долями пикселя по x (сглаженный край) — плашка растёт плавно, без скачка по пикселю."""
    ix0, ix1 = math.floor(x0), math.ceil(x1)
    w = ix1 - ix0
    if w <= 0:
        return
    S = 4
    m = Image.new('L', (w * S, (y1 - y0) * S), 0)
    ImageDraw.Draw(m).rounded_rectangle(((x0 - ix0) * S, 0, (x1 - ix0) * S, (y1 - y0) * S - 1), r * S, fill=255)
    m = m.resize((w, y1 - y0), Image.BOX)
    m2 = m.point(lambda v: int(v * alpha))
    c = Image.new('RGBA', m.size, col + (0,))
    c.putalpha(m2)
    lay.alpha_composite(c, (ix0, int(y0)))
    # маска плашки для С59 — её форма, а не прозрачность: при проявлении плашка и слово полупрозрачны вместе,
    # запас букв до края мерится по тому, где плашка будет (иначе на первом кадре «0 px»)
    cur = mask.crop((ix0, int(y0), ix1, int(y1)))
    mask.paste(Image.fromarray(np.maximum(np.asarray(cur), np.asarray(m))), (ix0, int(y0)))


def lum_arr(c):
    c = np.asarray(c, np.float32) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast_arr(a, b):
    la, lb = lum_arr(a), lum_arr(b)
    return (np.maximum(la, lb) + 0.05) / (np.minimum(la, lb) + 0.05)


# ---------------- иконки (залитые, на своей подложке) ----------------
@lru_cache(None)
def icon_src(kind, size=200):
    S = 4 * size
    c = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    s = S / 240.0

    def P(x, y):
        return (x * s, y * s)
    d.ellipse([P(6, 6), P(234, 234)], fill=CREAM + (255,))          # подложка
    d.ellipse([P(20, 20), P(220, 220)], fill=ICON_DISK + (255,))
    g = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    if kind == 'pencil':
        gd.rounded_rectangle([P(94, 40), P(146, 68)], int(8 * s), fill=YEL + (255,))
        gd.rectangle([P(94, 74), P(146, 156)], fill=WHITE + (255,))
        gd.polygon([P(94, 162), P(146, 162), P(120, 208)], fill=YEL + (255,))
        g = g.rotate(-45, center=P(120, 124), resample=Image.BICUBIC)
    elif kind == 'key':
        gd.ellipse([P(40, 72), P(128, 160)], fill=WHITE + (255,))
        gd.ellipse([P(70, 102), P(98, 130)], fill=ICON_DISK + (255,))
        gd.polygon([P(118, 100), P(200, 100), P(200, 132), P(188, 132), P(188, 156), P(164, 156), P(164, 132), P(118, 132)], fill=WHITE + (255,))
    elif kind == 'basket':
        gd.arc([P(76, 48), P(164, 136)], 180, 360, fill=WHITE + (255,), width=int(22 * s))
        gd.polygon([P(50, 98), P(190, 98), P(168, 180), P(72, 180)], fill=WHITE + (255,))
        for xx in (98, 120, 142):
            gd.rounded_rectangle([P(xx - 7, 116), P(xx + 7, 164)], int(5 * s), fill=ICON_DISK + (255,))
    elif kind == 'pin':            # «здесь» — булавка карты (g-afrikyan, 18.12)
        gd.ellipse([P(72, 44), P(168, 140)], fill=WHITE + (255,))
        gd.polygon([P(80, 112), P(160, 112), P(120, 200)], fill=WHITE + (255,))
        gd.ellipse([P(100, 72), P(140, 112)], fill=ICON_DISK + (255,))
    elif kind == 'clock':          # «прошло N лет»
        gd.ellipse([P(44, 44), P(196, 196)], fill=WHITE + (255,))
        gd.ellipse([P(66, 66), P(174, 174)], fill=ICON_DISK + (255,))
        gd.line([P(120, 82), P(120, 122)], fill=YEL + (255,), width=int(22 * s))
        gd.line([P(120, 122), P(152, 142)], fill=YEL + (255,), width=int(22 * s))
        gd.ellipse([P(106, 108), P(134, 136)], fill=YEL + (255,))
    else:
        raise ValueError(f'иконки «{kind}» нет: pencil / key / basket / pin / clock')
    c.alpha_composite(g)
    c = c.resize((size, size), Image.LANCZOS)
    pad = 36
    out = Image.new('RGBA', (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('RGBA', out.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 120), (pad, pad + 12), c.getchannel('A'))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    out.alpha_composite(c, (pad, pad))
    gs = g.resize((size, size), Image.LANCZOS)
    glyph = np.asarray(gs.getchannel('A')) > 127
    return out, stroke_px(glyph)


@lru_cache(None)
def icon_line_contrast(kind, size=200):
    """С60 для иконки на своей подложке: цвет линий значка против реальных пикселей вокруг них (3 px) на готовом растре иконки —
    как у текста на плашке. Подложка непрозрачная, поэтому фон кадра под линиями не виден."""
    out, _ = icon_src(kind, size)
    a = np.asarray(out, np.float32)
    S = 4 * size
    c = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    # маска линий — та же фигура, что в icon_src (перерисовываем только значок)
    full = np.asarray(icon_src.__wrapped__(kind, size)[0], np.float32) if False else a
    disk = np.array(ICON_DISK, np.float32)
    rgb = full[..., :3]
    pad = 36
    core = rgb[pad:pad + size, pad:pad + size]
    alpha = full[pad:pad + size, pad:pad + size, 3]
    yy, xx = np.mgrid[0:size, 0:size]
    r = np.hypot(yy - size / 2, xx - size / 2)
    inner = (r < size * 0.37) & (alpha > 250)
    diff = np.abs(core - disk).sum(-1)
    soft = inner & (diff > 24)                                  # линии вместе со сглаженным краем
    pal = np.array([WHITE, YEL], np.float32)
    lines = inner & (np.abs(core[..., None, :] - pal).sum(-1).min(-1) < 30)   # сами линии — чистый цвет значка (без сглаженного края)
    ring = ndimage.binary_dilation(soft, iterations=3) & ~ndimage.binary_dilation(soft, iterations=1) & inner
    if not lines.any() or not ring.any():
        return None
    near = ndimage.distance_transform_edt(~lines, return_indices=True)[1]
    ry, rx = np.nonzero(ring)
    lc = core[near[0][ry, rx], near[1][ry, rx]]
    return round(float(np.percentile(contrast_arr(lc, core[ry, rx]), 5)), 2)


def stroke_px(mask):
    """Толщина значка по пикселям: у каждой связной части — 2 × наибольшее расстояние до края (вписанный круг, т. е. ширина полосы);
    берём самую тонкую часть. Полоса 16 px → 16, линия «Пера» 3 px → 3. Части меньше 30 px (сглаживание) не в счёт."""
    lab, n = ndimage.label(mask)
    edt = ndimage.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
    best = 999.0
    for i in range(1, n + 1):
        part = lab == i
        if part.sum() < 30:
            continue
        best = min(best, 2.0 * float(edt[part].max()))
    return round(best, 1)


# ---------------- стрелка ----------------
def bez(p0, p1, p2, p3, n=80):
    out = []
    for i in range(n + 1):
        u = i / n
        out.append(tuple((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def arrow_geom(curve, head_len=70, head_w=86):
    pts = bez(*curve)
    (x1, y1), (x0, y0) = pts[-1], pts[-6]
    L = math.hypot(x1 - x0, y1 - y0) or 1
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    tip = (x1 + ux * head_len * 0.75, y1 + uy * head_len * 0.75)
    base = (tip[0] - ux * head_len, tip[1] - uy * head_len)
    head = [tip, (base[0] - uy * head_w / 2, base[1] + ux * head_w / 2), (base[0] + uy * head_w / 2, base[1] - ux * head_w / 2)]
    return pts, head, tip


def draw_arrow(fr, t, ar, color, rec):
    if t < ar['at'] or (ar.get('out') is not None and t > ar['out'] + 0.35):
        return
    k = smooth((t - ar['at']) / 0.45)
    alpha = 1.0 if ar.get('out') is None or t <= ar['out'] else 1 - smooth((t - ar['out']) / 0.35)
    pts, head, tip = arrow_geom(ar['curve'])
    m = max(2, int(len(pts) * k))
    xs = [p[0] for p in pts] + [p[0] for p in head]
    ys = [p[1] for p in pts] + [p[1] for p in head]
    x0, y0, x1, y1 = int(min(xs)) - 40, int(min(ys)) - 40, int(max(xs)) + 40, int(max(ys)) + 40
    S = 3
    lay = Image.new('RGBA', ((x1 - x0) * S, (y1 - y0) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    def tr(p):
        return ((p[0] - x0) * S, (p[1] - y0) * S)
    seg = [tr(p) for p in pts[:m]]
    show_head = k > 0.85
    hd = [tr(p) for p in head]
    core, edge = int(ar.get('width', 28)), int(ar.get('width', 28)) + 16
    for wdt, col in ((edge, INK if color == YEL else CREAM), (core, color)):
        d.line(seg, fill=col + (255,), width=wdt * S, joint='curve')
        for p in (seg[0], seg[-1]):
            r = wdt * S / 2
            d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=col + (255,))
        if show_head:
            d.polygon(hd, fill=col + (255,))
            d.line(hd + [hd[0]], fill=col + (255,), width=max(1, (wdt - core) + 2) * S, joint='curve')
    lay = lay.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    if alpha < 1:
        lay.putalpha(lay.getchannel('A').point(lambda v: int(v * alpha)))
    comp(fr, lay, x0, y0)
    bb = lay.getbbox()
    if bb:
        rec.append(dict(kind='arrow', box=[bb[0] + x0, bb[1] + y0, bb[2] + x0, bb[3] + y0], important=True, stroke=core,
                        tip=[round(tip[0], 1), round(tip[1], 1)] if show_head else None, target=ar['target'], alpha=round(alpha, 2)))


# ---------------- письмо и печать (графика ролика) ----------------
def letter_src(t, lt, w=540, h=620):
    c = Image.new('RGBA', (w, h), (251, 250, 247, 255))
    d = ImageDraw.Draw(c)
    draw_text(d, (44, 30), lt.get('title', 'Բաց նամակ'), 62, INK)
    d.rectangle((44, 120, 120, 125), fill=TER_DARK)
    n_all = int(lt.get('lines', 8))
    for i in range(n_all):
        y = 152 + i * 54
        ts = lt['sign_from'] + lt['sign_dur'] * i / n_all
        on = t >= ts
        d.text((44, y), str(i + 1), font=_fl(44), fill=INK if on else (205, 200, 192))
        d.rectangle((104, y + 42, w - 44, y + 43), fill=(220, 214, 205))
        if on:
            k = smooth((t - ts) / 0.2)
            ln = (w - 44 - 104) * (0.45 + 0.4 * ((i * 37) % 10) / 10) * k
            d.rounded_rectangle((104, y + 32, 104 + ln, y + 38), 3, fill=(31, 24, 19))
    return c


@lru_cache(None)
def stamp_src(text):
    f = _f(76)
    tw = int(tlen(text, 76))
    top, bot = ink_band(76)
    w, h = tw + 2 * 40 + 24, (bot - top) + 2 * 30 + 24
    c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=(246, 236, 217, 255), outline=(170, 34, 24, 255), width=14)
    draw_text(d, ((w - tw) / 2, 12 + 30 - top), text, 76, (170, 34, 24))
    return c


# ---------------- номера на камнях (g-afrikyan, 18.12) — моушн-графика поверх фото, камни не дорисовываются ----------------
def tag_items(tg):
    """Номера сеткой по рамке box (пиксели фото): cols × rows, лёгкий сдвиг от сетки (детерминированно), порядок появления вразброс.
    tg: {box, cols, rows, from, every, n0, size, skip:[k…], erase:{at, dur, step, only:[k…]}}. → [(k, x, y, текст, at, rot)]."""
    pts = tg.get('points')             # точки на камнях, выбранные по фото глазами (не на окнах и проёмах) — вместо сетки
    if pts:
        n = len(pts)
    else:
        x0, y0, x1, y1 = tg['box']
        cols, rows = int(tg['cols']), int(tg['rows'])
        n = cols * rows
        cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    skip = set(tg.get('skip') or [])
    order = sorted(range(n), key=lambda k: (k * 7 + 3) % n)
    out = []
    j = 0
    for k in order:
        if k in skip:
            continue
        if pts:
            px, py = pts[k]
        else:
            r, c = divmod(k, cols)
            px = x0 + (c + 0.5) * cw + (((k * 37) % 11) - 5) / 10 * cw * 0.22
            py = y0 + (r + 0.5) * ch + (((k * 53) % 9) - 4) / 8 * ch * 0.18
        out.append((k, px, py, str(int(tg.get('n0', 11)) + k),
                    float(tg['from']) + j * float(tg.get('every', 0.1)), ((k * 29) % 9 - 4) * 1.2))
        j += 1
    return out


def tag_erase_at(tg, k):
    er = tg.get('erase')
    if not er:
        return None
    only = er.get('only')
    if only is not None and k not in only:
        return None
    idx = only.index(k) if only is not None else k
    return float(er['at']) + idx * float(er.get('step', 0.08))


@lru_cache(None)
def tag_src(txt, size, blur_q=0):
    """Белый номер краской (как на настоящих камнях) с тёмной обводкой; blur_q — размытие стирания (шаг 0,5 px)."""
    f = _fl(size / 0.86)
    tw = int(f.getlength(txt)) + 24
    th = int(size * 1.5) + 24
    c = Image.new('RGBA', (tw + 16, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.text((20, 8), txt, font=f, fill=(250, 248, 240, 255), stroke_width=max(2, int(size * 0.07)), stroke_fill=(38, 30, 26, 235))
    if blur_q:
        c = c.filter(ImageFilter.GaussianBlur(blur_q * 0.5))
    return c


def draw_tags(fr, tg, t, to_screen, rec, scale=1.0):
    """to_screen(x, y) пикселей фото → экран. Появление: пружина 0,35 с (масштаб 1,5 → 1); стирание: протирка вбок с размытием,
    от номера остаётся бледный след (15 %)."""
    size = float(tg.get('size', 44)) * scale
    for k, x, y, txt, at, rot in tag_items(tg):
        if t < at:
            continue
        kk = spring(t - at, 0.35)
        sc = 1.5 - 0.5 * kk
        al = clamp(kk * 2.2)
        dx = 0.0
        blur_q = 0
        ea = tag_erase_at(tg, k)
        if ea is not None and t >= ea:
            e = smooth((t - ea) / float(tg['erase'].get('dur', 0.7)))
            al *= 1 - 0.85 * e
            dx = 26 * e * scale
            blur_q = int(round(e * 12))
        sx, sy = to_screen(x, y)
        src = tag_src(txt, int(round(size)), blur_q)
        put_card(fr, src, sx + dx, sy, rot, sc, alpha=al, shadow=False)
        rec.append(dict(kind='tag', box=corners_box(src.width, src.height, sx + dx, sy, rot, sc), important=False, alpha=round(al, 2)))


# ---------------- схема улицы (дом выступает на проезжую часть) — графика ролика кодом ----------------
ASPHALT, WALK, BLOCK = (112, 108, 103), (214, 206, 192), (196, 186, 168)


def scheme_src(t, sm):
    """Карточка-схема 700×560: улица сверху вниз, соседние дома по линии застройки, наш дом (терракота) выступает в проезжую часть;
    размер «4 մ»; потом проезжая часть расширяется до линии застройки, выступ дома подсвечивается жёлтым."""
    w, h = int(sm.get('w', 700)), int(sm.get('h', 560))
    c = Image.new('RGBA', (w, h), PAPER + (255,))
    S = 2
    L = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    bl, front, road_r = 300, 380, 620                    # линия застройки, фасад нашего дома, правый край проезжей части
    kr = smooth((t - sm['road_at']) / 0.6)              # улица прорисовывается сверху вниз
    yb = 30 + (h - 60) * kr
    widen = smooth((t - sm['widen_at']) / 0.8) if sm.get('widen_at') is not None else 0.0
    road_l = 400 - (400 - bl) * widen
    if kr > 0:
        d.rectangle((bl * S, 30 * S, road_r * S, yb * S), fill=WALK + (255,))            # тротуар
        d.rectangle((road_l * S, 30 * S, (road_r - 20) * S, yb * S), fill=ASPHALT + (255,))
        for yy in range(40, int(yb) - 30, 70):                                           # разметка по оси
            cxm = (road_l + road_r - 20) / 2
            d.rounded_rectangle(((cxm - 5) * S, yy * S, (cxm + 5) * S, (yy + 36) * S), 4 * S, fill=(236, 230, 214, 255))
        for (y0, y1) in ((30, 150), (430, h - 30)):                                      # соседи — по линии застройки
            yy1 = min(y1, yb)
            if yy1 > y0:
                d.rectangle((40 * S, y0 * S, bl * S, yy1 * S), fill=BLOCK + (255,))
    kh = spring(t - sm['house_at'], 0.5)
    if kh > 0:
        hy0, hy1 = 170, 410
        sx = 1.0 + 0.25 * (1 - kh)
        cxh, cyh = (40 + front) / 2, (hy0 + hy1) / 2
        hw, hh = (front - 40) / 2 * sx, (hy1 - hy0) / 2 * sx
        a = int(255 * clamp(kh * 2))
        d.rectangle(((cxh - hw) * S, (cyh - hh) * S, (cxh + hw) * S, (cyh + hh) * S), fill=TER_DARK + (a,))
        hit = smooth((t - sm['hit_at']) / 0.3) if sm.get('hit_at') is not None else widen
        if hit > 0:                                                                       # выступ дома — в новой проезжей части
            ov = (bl, hy0, front, hy1)
            d.rectangle((ov[0] * S, ov[1] * S, ov[2] * S, ov[3] * S), fill=YEL + (int(255 * hit * clamp(kh * 2)),))
    if kr > 0.9:                                                                          # линия застройки пунктиром
        for yy in range(30, h - 30, 28):
            d.line((bl * S, yy * S, bl * S, (yy + 14) * S), fill=INK + (255,), width=4 * S)
    L = L.resize((w, h), Image.LANCZOS)
    c.alpha_composite(L)
    d2 = ImageDraw.Draw(c)
    if kr > 0.6:                                                                          # название улицы
        a = int(255 * smooth((kr - 0.6) / 0.4))
        lab = sm.get('label', 'Տերյան')
        tw = tlen(lab, 40)
        draw_text(d2, ((road_l + road_r - 20) / 2 - tw / 2 + 0, 52), lab, 40, WHITE + (a,))
    if sm.get('dim_at') is not None and t >= sm['dim_at']:                                # размер выступа
        k = smooth((t - sm['dim_at']) / 0.35)
        yy = 446
        xa, xb = bl, bl + (front - bl) * k
        d2.line((xa, yy, xb, yy), fill=INK, width=6)
        d2.line((xa, yy - 14, xa, yy + 14), fill=INK, width=6)
        if k > 0.95:
            d2.line((front, yy - 14, front, yy + 14), fill=INK, width=6)
        txt = sm.get('dim', '4 մ')
        tw = tlen(txt, 44)
        draw_text(d2, ((bl + front) / 2 - tw / 2, yy + 12), txt, 44, INK + (int(255 * k),))
    return c


def draw_scheme(fr, t, sm, rec):
    if t < sm['at'] - 0.001:
        return
    k = spring(t - sm['at'], 0.6)
    ss = float(sm.get('s', 1.0))                          # масштаб схемы целиком (g-afrikyan v8: схема ≈ 820 px, как карточка)
    fx, fy = sm.get('from', (-900, 0))
    cx, cy, rot = sm['cx'] + fx * (1 - k), sm['cy'] + fy * (1 - k), sm.get('rot', 0) - 10 * (1 - k)
    src = scheme_src(t, sm)
    poses = None
    if k < 0.97:
        poses = []
        for j in range(5):
            kj = spring(t - (j / 4) * 0.5 / 60 - sm['at'], 0.6)
            poses.append((sm['cx'] + fx * (1 - kj), sm['cy'] + fy * (1 - kj), sm.get('rot', 0) - 10 * (1 - kj), ss))
    put_card(fr, src, cx, cy, rot, ss, blur=poses)
    busy = [sm['at'] + 0.6, sm['road_at'] + 0.6, sm['house_at'] + 0.5]
    if sm.get('dim_at') is not None:
        busy.append(sm['dim_at'] + 0.35)
    if sm.get('widen_at') is not None:
        busy.append(sm['widen_at'] + 0.8)
    if sm.get('hit_at') is not None:
        busy.append(sm['hit_at'] + 0.3)
    moving = any(b - 1.0 <= t < b for b in busy)
    rec.append(dict(kind='card', id='scheme@' + str(sm['at']), box=corners_box(src.width, src.height, cx, cy, rot, ss),
                    important=bool(sm.get('main', True)) and not (sm.get('main_until') and t >= sm['main_until']), moving=moving,
                    pos=[round(cx, 3), round(cy, 3), round(rot, 3), ss]))


def scheme_to_screen(sm, x, y):
    """Точка схемы (пиксели карточки) → экран после посадки (для стрелок и булавки)."""
    w, h = int(sm.get('w', 700)), int(sm.get('h', 560))
    th = math.radians(sm.get('rot', 0))
    ss = float(sm.get('s', 1.0))
    px, py = (x - w / 2) * ss, (y - h / 2) * ss
    return sm['cx'] + px * math.cos(th) - py * math.sin(th), sm['cy'] + px * math.sin(th) + py * math.cos(th)


# ---------------- настоящие номера на стене (g-afrikyan v7, советник 18.12 «Б») ----------------
# Номера НЕ рисуются: на фото afr_01 они уже есть (краска на камнях, 2012). Код только находит их места на снимке и
#  — затемняет стену и высвечивает места номеров группами (свет = маска по местам номеров);
#  — «стирает» номер: ретушь маской по его месту (inpaint по соседнему камню), сверху видимый мазок кистью — явно графика.
@lru_cache(None)
def wall_marks(name, crop=None, exclude=()):
    """Места номеров краской на фото: тонкие светлые мазки (белый «цилиндр» по яркости ≥ 32 над окрестностью 15 px, V ≥ 140,
    S < 80), буквы склеены в надписи; резьба и окно — в exclude сцены (их не трогать).
    → (marks: [dict(box=(x0,y0,x1,y1), cx, cy)], paint: bool-маска краски, retouched: float32 фото без номеров)."""
    import cv2
    im = np.asarray(img(name, crop))
    hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV)
    v, s = hsv[..., 2].astype(np.float32), hsv[..., 1].astype(np.float32)
    th = v - cv2.morphologyEx(v, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    m = (th > 32) & (v > 140) & (s < 80)
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1))
    keep = np.isin(lab, 1 + np.nonzero((sizes >= 12) & (sizes < 4000))[0])
    lab2, _ = ndimage.label(ndimage.binary_dilation(keep, structure=np.ones((9, 25))))
    marks, paint = [], np.zeros(keep.shape, bool)
    for i, sl in enumerate(ndimage.find_objects(lab2), 1):
        if sl is None:
            continue
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        own = keep[sl] & (lab2[sl] == i)
        if not (25 <= h <= 130 and 30 <= w <= 300 and own.sum() >= 150):
            continue
        box = (sl[1].start, sl[0].start, sl[1].stop, sl[0].stop)
        if any(box[0] < ex[2] and box[2] > ex[0] and box[1] < ex[3] and box[3] > ex[1] for ex in exclude):
            continue
        paint[sl] |= own
        marks.append(dict(box=box, cx=(box[0] + box[2]) / 2, cy=(box[1] + box[3]) / 2))
    hole = ndimage.binary_dilation(paint, iterations=4).astype(np.uint8) * 255
    ret = cv2.inpaint(np.ascontiguousarray(im), hole, 9, cv2.INPAINT_TELEA)
    return marks, paint, ret.astype(np.float32)


def _wall_cfg(p):
    w = p['wall']
    ex = tuple(tuple(int(v) for v in b) for b in (w.get('exclude') or []))
    return w, wall_marks(p['photo'], tuple(p['crop']) if p.get('crop') else None, ex)


def wall_groups(p):
    """Номера → n групп полосами сверху вниз; внутри группы — слева направо (порядок стирания тот же)."""
    w, (marks, _, _) = _wall_cfg(p)
    n = int((w.get('groups') or {}).get('n', 5))
    order = sorted(range(len(marks)), key=lambda k: marks[k]['cy'])
    per = math.ceil(len(order) / n) if order else 1
    groups = [sorted(order[g * per:(g + 1) * per], key=lambda k: marks[k]['cx']) for g in range(n)]
    return [g for g in groups if g]


@lru_cache(None)
def _wall_light(key):
    """Мягкий свет по местам номеров каждой группы (эллипс вокруг надписи, размытие 22 px), float32 0..1."""
    """Холст с полем LIGHT_PAD вокруг кропа: свет у номера на краю кропа не обрезается прямой линией (окно 126e: снаружи кропа
    тоже видна стена). Возвращает список масок размером (h + 2·pad) × (w + 2·pad)."""
    p = _WALL_PLANS[key]
    _, (marks, paint, _) = _wall_cfg(p)
    pad = LIGHT_PAD
    out = []
    for g in wall_groups(p):
        L = Image.new('L', (paint.shape[1] + 2 * pad, paint.shape[0] + 2 * pad), 0)
        d = ImageDraw.Draw(L)
        for k in g:
            x0, y0, x1, y1 = marks[k]['box']
            d.ellipse((x0 - 34 + pad, y0 - 30 + pad, x1 + 34 + pad, y1 + 30 + pad), fill=255)
        out.append(np.asarray(L.filter(ImageFilter.GaussianBlur(22)), np.float32)[..., None] / 255.0)
    return out


LIGHT_PAD = 90


@lru_cache(None)
def _wall_erase_mask(key, k):
    p = _WALL_PLANS[key]
    _, (marks, paint, _) = _wall_cfg(p)
    x0, y0, x1, y1 = marks[k]['box']
    x0, y0, x1, y1 = max(0, x0 - 8), max(0, y0 - 8), min(paint.shape[1], x1 + 8), min(paint.shape[0], y1 + 8)
    m = ndimage.binary_dilation(paint[y0:y1, x0:x1], iterations=4).astype(np.float32)
    m = ndimage.gaussian_filter(m, 1.5)
    return (x0, y0, x1, y1), np.clip(m * 1.4, 0, 1)[..., None]


_WALL_PLANS = {}


def wall_key(p):
    k = f"{p['photo']}@{p['a']}"
    _WALL_PLANS[k] = p
    return k


def wall_erase_times(p):
    """[(k, когда начинает стираться)] — по группам, внутри группы слева направо."""
    w = p['wall']
    er = w.get('erase')
    if not er:
        return []
    out, j = [], 0
    for g in wall_groups(p):
        for k in g:
            out.append((k, float(er['at']) + j * float(er.get('step', 0.04))))
            j += 1
    return out


def wall_group_times(p):
    gr = p['wall'].get('groups') or {}
    if gr.get('from') is None:
        return []
    return [float(gr['from']) + i * float(gr.get('every', 0.5)) for i in range(len(wall_groups(p)))]


@lru_cache(None)
def _photo_f32(name):
    return np.asarray(img(name), np.float32)


def wall_image(p, t, full=False):
    """Кадр стены в момент t: затемнение → свет по группам номеров → стирание номеров ретушью + мазок кистью.
    full=False — пиксели кропа; full=True (окно 126e) — весь снимок: номера и свет те же (найдены в кропе, звук не меняется),
    затемнение — на всём снимке, свет у края кропа не обрезан."""
    w, (marks, paint, ret) = _wall_cfg(p)
    key = wall_key(p)
    if full:
        c = p.get('crop') or (0, 0, 0, 0)
        return _wall_full(p, t, w, marks, ret, key, int(c[0]), int(c[1]))
    base = np.asarray(photo_of(p), np.float32)
    out = base
    er = w.get('erase')
    if er:
        ghost = float(er.get('ghost', 0.12))
        dur = float(er.get('dur', 0.3))
        acts = [(k, at) for k, at in wall_erase_times(p) if t >= at]
        if acts:
            out = base.copy()
            strokes = []
            for k, at in acts:
                e = smooth((t - at) / dur)
                (x0, y0, x1, y1), m = _wall_erase_mask(key, k)
                a = m * e * (1 - ghost)
                out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + ret[y0:y1, x0:x1] * a
                if e < 1:
                    strokes.append((k, e))
            for k, e in strokes:                # мазок кистью: светлая полоса проходит по надписи слева направо — видно, что это графика
                bx0, by0, bx1, by1 = marks[k]['box']
                xc = bx0 - 20 + (bx1 - bx0 + 40) * e
                ys, ye = max(0, by0 - 14), min(out.shape[0], by1 + 14)
                bw_ = float(er.get('brush_w', 26))
                xs_, xe = max(0, int(xc - bw_)), min(out.shape[1], int(xc + bw_))
                if xe <= xs_:
                    continue
                xx = np.arange(xs_, xe, dtype=np.float32)
                yy = np.arange(ys, ye, dtype=np.float32)
                yc, hh = (by0 + by1) / 2, (by1 - by0) / 2 + 14
                vert = np.clip(1 - ((yy - yc) / hh) ** 2, 0, 1)[:, None, None]          # мягкий мазок и по высоте (без прямоугольных краёв)
                band = vert * (np.clip(1 - np.abs(xx - xc) / bw_, 0, 1) ** 1.5)[None, :, None] * float(er.get('brush', 0.55)) * math.sin(math.pi * e)
                out[ys:ye, xs_:xe] = out[ys:ye, xs_:xe] * (1 - band) + np.array(CREAM, np.float32) * band
    dk = w.get('dark')
    if dk:
        D = 1 - (1 - float(dk.get('level', 0.32))) * smooth((t - float(dk['at'])) / float(dk.get('dur', 0.5)))
        if D < 0.999:
            lights = _wall_light(key)
            gdur = float((w.get('groups') or {}).get('dur', 0.35))
            L = None
            pd = LIGHT_PAD
            for g, gt in zip(lights, wall_group_times(p)):
                kg = smooth((t - gt) / gdur)
                if kg > 0:
                    g = g[pd:pd + out.shape[0], pd:pd + out.shape[1]]
                    L = g * kg if L is None else np.maximum(L, g * kg)
            lum = D if L is None else D + (1 - D) * L
            out = out * lum
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), 'RGB')


def _wall_full(p, t, w, marks, ret, key, cx0, cy0):
    """wall_image на всём снимке: всё, что найдено в кропе, — со сдвигом (cx0, cy0) кропа в снимке."""
    base = _photo_f32(p['photo'])
    out = base.copy()
    HH, WW = out.shape[:2]
    er = w.get('erase')
    if er:
        ghost = float(er.get('ghost', 0.12))
        dur = float(er.get('dur', 0.3))
        for k, at in wall_erase_times(p):
            if t < at:
                continue
            e = smooth((t - at) / dur)
            (x0, y0, x1, y1), m = _wall_erase_mask(key, k)
            a = m * e * (1 - ghost)
            sl = (slice(y0 + cy0, y1 + cy0), slice(x0 + cx0, x1 + cx0))
            out[sl] = out[sl] * (1 - a) + ret[y0:y1, x0:x1] * a
        for k, at in wall_erase_times(p):
            if t < at:
                continue
            e = smooth((t - at) / dur)
            if e >= 1:
                continue
            bx0, by0, bx1, by1 = marks[k]['box']
            bx0, bx1, by0, by1 = bx0 + cx0, bx1 + cx0, by0 + cy0, by1 + cy0
            xc = bx0 - 20 + (bx1 - bx0 + 40) * e
            ys, ye = max(0, by0 - 14), min(HH, by1 + 14)
            bw_ = float(er.get('brush_w', 26))
            xs_, xe = max(0, int(xc - bw_)), min(WW, int(xc + bw_))
            if xe <= xs_:
                continue
            xx = np.arange(xs_, xe, dtype=np.float32)
            yy = np.arange(ys, ye, dtype=np.float32)
            yc, hh = (by0 + by1) / 2, (by1 - by0) / 2 + 14
            vert = np.clip(1 - ((yy - yc) / hh) ** 2, 0, 1)[:, None, None]
            band = vert * (np.clip(1 - np.abs(xx - xc) / bw_, 0, 1) ** 1.5)[None, :, None] * float(er.get('brush', 0.55)) * math.sin(math.pi * e)
            out[ys:ye, xs_:xe] = out[ys:ye, xs_:xe] * (1 - band) + np.array(CREAM, np.float32) * band
    dk = w.get('dark')
    if dk:
        D = 1 - (1 - float(dk.get('level', 0.32))) * smooth((t - float(dk['at'])) / float(dk.get('dur', 0.5)))
        if D < 0.999:
            lights = _wall_light(key)
            gdur = float((w.get('groups') or {}).get('dur', 0.35))
            L = None
            for g, gt in zip(lights, wall_group_times(p)):
                kg = smooth((t - gt) / gdur)
                if kg > 0:
                    L = g * kg if L is None else np.maximum(L, g * kg)
            if L is None:
                out *= D
            else:
                pd = LIGHT_PAD
                gx0, gy0 = cx0 - pd, cy0 - pd                       # холст света в координатах снимка
                sx0, sy0 = max(0, gx0), max(0, gy0)
                sx1, sy1 = min(WW, gx0 + L.shape[1]), min(HH, gy0 + L.shape[0])
                reg = out[sy0:sy1, sx0:sx1].copy()
                out *= D
                out[sy0:sy1, sx0:sx1] = reg * (D + (1 - D) * L[sy0 - gy0:sy1 - gy0, sx0 - gx0:sx1 - gx0])
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), 'RGB')


def draw_rings(fr, p, t, rec):
    """Обвод настоящего номера на фото «от руки»: толстое жёлтое кольцо с тёмной каймой рисуется дугой за 0,35 с."""
    for rg in p.get('rings') or []:
        if t < rg['at'] or (rg.get('out') is not None and t > rg['out'] + 0.3):
            continue
        k = smooth((t - rg['at']) / 0.35)
        al = 1.0 if rg.get('out') is None or t <= rg['out'] else 1 - smooth((t - rg['out']) / 0.3)
        x0, y0 = img_to_screen(p, t, rg['box'][0], rg['box'][1])
        x1, y1 = img_to_screen(p, t, rg['box'][2], rg['box'][3])
        pad = 26
        x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
        S, core, edge = 3, int(rg.get('width', 16)), int(rg.get('width', 16)) + 10
        ox, oy = int(x0) - edge, int(y0) - edge
        lw, lh = int(x1 - x0) + 2 * edge + 2, int(y1 - y0) + 2 * edge + 2
        lay = Image.new('RGBA', (lw * S, lh * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        bb = ((x0 - ox) * S, (y0 - oy) * S, (x1 - ox) * S, (y1 - oy) * S)
        end = -100 + 360 * k
        for wdt, col in ((edge, INK), (core, YEL)):
            d.arc(bb, -100, end, fill=col + (255,), width=wdt * S)
        lay = lay.resize((lw, lh), Image.LANCZOS)
        if al < 1:
            lay.putalpha(lay.getchannel('A').point(lambda v: int(v * al)))
        comp(fr, lay, ox, oy)
        b = lay.getbbox()
        if b:
            rec.append(dict(kind='ring', id='ring@' + str(rg['at']), box=[b[0] + ox, b[1] + oy, b[2] + ox, b[3] + oy], important=True, stroke=core, alpha=round(al, 2)))


def draw_full_hook(fr, p, t, scene, rec):
    """Крючок на фото во весь экран (кадр 0 = обложка): весь вопрос на тёмной плашке с кадра 0, низ блока — hook.bottom."""
    hk = p['hook']
    q = [w for w in scene.words if w['s'] < p['b'] - 0.01]
    size = int(hk.get('size', 84))
    lines, k = [], 0
    for n in hk['lines']:
        lines.append(q[k:k + n])
        k += n
    lines = [l for l in lines if l]
    while size > 64 and max(line_width(l, size, scene.keys) for l in lines) + 2 * MARGIN > MAX_LINE_W:
        size -= 2
    top, bot = ink_band(size)
    lh = (bot - top) + 2 * MARGIN + 8
    y_top = int(hk.get('bottom', SAFE['y1'] - 14)) - len(lines) * lh + 8
    text_block(fr, lines, t, CX, y_top, size, scene, 'plate', all_on=True, rec=rec, kind='hook')


# ---------------- кадр ----------------
def card_pose(c, t, fps):
    """Поза карточки в момент t: влёт пружиной из (dx,dy)+spin, потом moves (тоже пружиной); после посадки — неподвижно."""
    dur = float(c.get('dur', 0.6))
    k = spring(t - c['at'], dur)
    fx, fy = c.get('from', (0, 900))
    cx, cy, rot, s = c['cx'] + fx * (1 - k), c['cy'] + fy * (1 - k), c['rot'] + c.get('spin', -12) * (1 - k), 1.0 + 0.06 * (1 - k)
    for m in c.get('moves') or []:
        km = spring(t - m['at'], float(m.get('dur', 0.6)))
        if km <= 0:
            break
        cx += (m['cx'] - cx) * km
        cy += (m['cy'] - cy) * km
        rot += (m['rot'] - rot) * km
        s += (m.get('s', 1.0) - s) * km
    grey = 0.0
    if c.get('grey_at') is not None and t > c['grey_at']:
        grey = smooth((t - c['grey_at']) / 0.8)
        cy += 36 * grey
        rot += 2 * grey
    moving = t < c['at'] + dur or any(m['at'] <= t < m['at'] + float(m.get('dur', 0.6)) for m in c.get('moves') or []) \
        or (c.get('grey_at') is not None and c['grey_at'] <= t < c['grey_at'] + 0.8)
    return cx, cy, rot, s, grey, moving


def full_cam(p, t):
    """Камера плана «во весь экран» в пикселях кропа плана (crop). В режиме окна (p['_win']): прежняя камера (full_cam0)
    уменьшается ровно настолько, чтобы предмет (subject) на всём плане лёг в окно смысла MEAN (крупнее прежнего не бывает),
    центр предмета — в центр композиции (500, 770); снимок берётся целиком (не кроп); край снимка прижимается к краю кадра
    (иначе — к краю видимого WIN), если предмет при этом остаётся в MEAN; где снимка нет — продление края."""
    s, ox, oy = full_cam0(p, t)
    if not p.get('_win'):
        return s, ox, oy
    f, cx0, cy0, dx, dy = _win_fit(p)
    s2 = s * f
    ox2, oy2 = MCX + dx + f * (ox - cx0), MCY + dy + f * (oy - cy0)
    ex0, ey0, ex1, ey1 = _photo_ext(p)
    spans = _win_modes(p)
    if spans[0]:
        ox2 = _clamp_axis(ox2, s2, ex0, ex1, spans[0])
    if spans[1]:
        oy2 = _clamp_axis(oy2, s2, ey0, ey1, spans[1])
    return s2, ox2, oy2


def _subject(p):
    im = photo_of(p)
    return tuple(p.get('subject') or (0, 0, im.width, im.height))


def subject_box(p, t):
    """Рамка предмета плана «во весь экран» на экране (для манифеста и гейта окна смысла)."""
    s, ox, oy = full_cam(p, t)
    sx0, sy0, sx1, sy1 = _subject(p)
    return [round(ox + sx0 * s, 1), round(oy + sy0 * s, 1), round(ox + sx1 * s, 1), round(oy + sy1 * s, 1)]


def _win_fit(p):
    """Один раз на план: масштаб f ≤ 1 к прежней камере и сдвиг (dx, dy): предмет на всех моментах плана — внутри MEAN."""
    if p.get('_wfit'):
        return p['_wfit']
    sx0, sy0, sx1, sy1 = _subject(p)
    smp = [full_cam0(p, p['a'] + (p['b'] - p['a']) * j / 8) for j in range(9)]
    mw = max((sx1 - sx0) * s for s, _, _ in smp)
    mh = max((sy1 - sy0) * s for s, _, _ in smp)
    f = min(1.0, (MEAN['x1'] - MEAN['x0'] - 2 * MEAN_PAD) / mw, (MEAN['y1'] - MEAN['y0'] - 2 * MEAN_PAD) / mh)
    cx0 = sum(ox + (sx0 + sx1) / 2 * s for s, ox, _ in smp) / len(smp)
    cy0 = sum(oy + (sy0 + sy1) / 2 * s for s, _, oy in smp) / len(smp)
    dxy = []
    for ax, (a0, a1, mc, c0, lo, hi) in enumerate(((sx0, sx1, MCX, cx0, MEAN['x0'], MEAN['x1']),
                                                    (sy0, sy1, MCY, cy0, MEAN['y0'], MEAN['y1']))):
        los = [mc + f * (o[1 + ax] + a0 * o[0] - c0) for o in smp]
        his = [mc + f * (o[1 + ax] + a1 * o[0] - c0) for o in smp]
        d = 0.0
        if min(los) < lo + MEAN_PAD:
            d = lo + MEAN_PAD - min(los)
        if max(his) + d > hi - MEAN_PAD:
            d = hi - MEAN_PAD - max(his)
        dxy.append(d)
    p['_wfit'] = (f, cx0, cy0, dxy[0], dxy[1])
    return p['_wfit']


def _photo_ext(p):
    """Какую часть снимка можно показывать, в координатах кропа плана: (x0, y0, x1, y1). По умолчанию — весь снимок;
    "limit": [x0, y0, x1, y1] (тоже в координатах кропа) — не показывать лишнего (случайные люди, мусор у края)."""
    full = img(p['photo'])
    c = p.get('crop') or (0, 0, full.width, full.height)
    e = [-c[0], -c[1], full.width - c[0], full.height - c[1]]
    if p.get('limit'):
        lm = p['limit']
        e = [max(e[0], lm[0]), max(e[1], lm[1]), min(e[2], lm[2]), min(e[3], lm[3])]
    return tuple(e)


def _clamp_axis(o, s, e0, e1, span):
    lo, hi = span
    a, b = hi - e1 * s, lo - e0 * s          # o ≥ a — снимок дотягивается до hi; o ≤ b — начинается до lo
    if a <= b:
        return min(b, max(a, o))
    return o                                 # снимок меньше пролёта: как в прежней раскладке (лишнее — продление края)


def _win_modes(p):
    """Для каждой оси один раз на план — к чему прижимать край снимка: к краю кадра (0, W/H), иначе к краю видимого WIN,
    иначе не прижимать (None); берётся первое, при котором предмет на всём плане остаётся в MEAN. Один выбор на план —
    камера без скачков."""
    if p.get('_modes'):
        return p['_modes']
    ex0, ey0, ex1, ey1 = _photo_ext(p)
    sx0, sy0, sx1, sy1 = _subject(p)
    f, cx0, cy0, dx, dy = _win_fit(p)
    modes = []
    for ax in (0, 1):
        pick = None
        for span in ((0, (W, H)[ax]), ((WIN['x0'], WIN['y0'])[ax], (WIN['x1'], WIN['y1'])[ax])):
            ok = True
            for j in range(9):
                s, ox, oy = full_cam0(p, p['a'] + (p['b'] - p['a']) * j / 8)
                s2 = s * f
                o = (MCX + dx + f * (ox - cx0)) if ax == 0 else (MCY + dy + f * (oy - cy0))
                o = _clamp_axis(o, s2, (ex0, ey0)[ax], (ex1, ey1)[ax], span)
                lo, hi = o + (sx0, sy0)[ax] * s2, o + (sx1, sy1)[ax] * s2
                if lo < (MEAN['x0'], MEAN['y0'])[ax] + 0.5 or hi > (MEAN['x1'], MEAN['y1'])[ax] - 0.5:
                    ok = False
                    break
            if ok:
                pick = span
                break
        modes.append(pick)
    p['_modes'] = tuple(modes)
    return p['_modes']


def full_cam0(p, t):
    """Фото во весь экран: масштаб так, чтобы предмет (subject, пиксели фото) целиком лёг в окно x 130–890;
    не покрытое фото — размытая затемнённая копия того же фото. Наезд ≤ 1,15 (zoom [z0, z1] за план)."""
    im = photo_of(p)
    sx0, sy0, sx1, sy1 = p.get('subject') or (0, 0, im.width, im.height)
    s_cover = max(W / im.width, H / im.height)
    s_fit = (SAFE['right_x1'] - SAFE['x0'] - 40) / (sx1 - sx0)
    s0 = min(s_cover, s_fit) if not p.get('cover') else s_cover
    z0, z1 = p.get('zoom', [1.0, 1.06])
    z = z0 + (z1 - z0) * smooth((t - p['a']) / (p['b'] - p['a']))
    s = s0 * z
    scx, scy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
    tx, ty = p.get('at_xy', (CX, 760))
    ox, oy = tx - scx * s, ty - scy * s
    if p.get('cover'):          # фото обязано закрыть кадр: сдвиг в пределах краёв фото
        ox = min(0.0, max(W - im.width * s, ox))
        oy = min(0.0, max(H - im.height * s, oy))
    return s, ox, oy


def img_to_screen(p, t, x, y):
    if p.get('_g_map'):                  # «Галерея 3D»: пиксель снимка → отпечаток в 3D → экран
        return p['_g_map'](t, x, y)
    s, ox, oy = full_cam(p, t)
    return ox + x * s, oy + y * s


@lru_cache(None)
def blurred_fill(name, crop=None):
    im = img(name, crop)
    s = max(W / im.width, H / im.height) * 1.1
    b = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    b = b.crop(((b.width - W) // 2, (b.height - H) // 2, (b.width - W) // 2 + W, (b.height - H) // 2 + H))
    b = b.resize((W // 8, H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR)
    return Image.eval(b, lambda v: int(v * 0.5)).convert('RGBA')


def extend_edges(arr, L, T, R, B):
    """Окно 126e: часть кадра, куда снимок не дотянулся, — продолжение того же снимка: отражение от края (на шве пиксель в
    пиксель, границы нет), дальше от края — всё мягче (смешивание с размытой копией продления, EXT_RAMP px). Главное (сам
    снимок) не размывается и не затемняется. arr — кадр H×W×3 uint8, снимок занимает [L, R) × [T, B) (доли пикселя)."""
    li, ri = max(0, math.ceil(L)), min(W, math.floor(R))
    ti, bi = max(0, math.ceil(T)), min(H, math.floor(B))
    if li >= ri or ti >= bi or (li == 0 and ri == W and ti == 0 and bi == H):
        return arr

    def refl(n, a, b):
        i = np.arange(n)
        span = b - a
        j = np.where(i < a, a + (a - 1 - i), np.where(i >= b, b - 1 - (i - b), i))
        return np.clip(j, a, b - 1) if span > 0 else np.full(n, a)
    xi, yi = refl(W, li, ri), refl(H, ti, bi)
    ext = arr[yi][:, xi].astype(np.float32)
    dx = np.maximum(np.maximum(li - np.arange(W), np.arange(W) - (ri - 1)), 0).astype(np.float32)
    dy = np.maximum(np.maximum(ti - np.arange(H), np.arange(H) - (bi - 1)), 0).astype(np.float32)
    dist = np.sqrt(dy[:, None] ** 2 + dx[None, :] ** 2)
    small = Image.fromarray(ext.astype(np.uint8)).resize((W // 8, H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    blur = np.asarray(small.resize((W, H), Image.BICUBIC), np.float32)
    x = np.clip(dist / EXT_RAMP, 0, 1)
    wgt = (1 - (1 - x) ** 2)[..., None]          # быстро от шва: отражение не читается (зеркальные цифры), шва нет
    out = ext * (1 - wgt) + blur * wgt
    inside = (dist == 0)[..., None]
    return np.where(inside, arr, np.clip(out + 0.5, 0, 255).astype(np.uint8))


def draw_full(fr, p, t):
    if p.get('_win'):
        return draw_full_win(fr, p, t)
    im = wall_image(p, t) if p.get('wall') else photo_of(p)
    s, ox, oy = full_cam(p, t)
    covers = ox <= 0 and oy <= 0 and ox + im.width * s >= W and oy + im.height * s >= H
    if not covers:
        fr.alpha_composite(blurred_fill(p['photo'], tuple(p['crop']) if p.get('crop') else None))
    a = 1 / s
    ph = im.transform((W, H), Image.AFFINE, (a, 0, -ox * a, 0, a, -oy * a), Image.BICUBIC, fillcolor=None)
    if covers:
        fr.paste(ph.convert('RGBA'))
    else:
        x0, y0 = max(0, math.floor(ox)), max(0, math.floor(oy))
        x1, y1 = min(W, math.ceil(ox + im.width * s)), min(H, math.ceil(oy + im.height * s))
        fr.alpha_composite(ph.crop((x0, y0, x1, y1)).convert('RGBA'), (x0, y0))
    # мягкое затемнение снизу под субтитры (фото — не до чёрного)
    fr.alpha_composite(_bottom_grad())
    return [round(max(0, ox), 1), round(max(0, oy), 1), round(min(W, ox + im.width * s), 1), round(min(H, oy + im.height * s), 1)]


def draw_full_win(fr, p, t):
    """Окно 126e: весь снимок (не кроп), камера full_cam; где снимка нет — extend_edges."""
    im = wall_image(p, t, full=True) if p.get('wall') else img(p['photo'])
    s, ox, oy = full_cam(p, t)
    c = p.get('crop') or (0, 0)
    ex0, ey0, ex1, ey1 = (int(round(v)) for v in _photo_ext(p))
    im = im.crop((ex0 + c[0], ey0 + c[1], ex1 + c[0], ey1 + c[1]))  # показываемая часть снимка (limit)
    oxe, oye = ox + ex0 * s, oy + ey0 * s                   # сдвиг для пикселей этой части
    a = 1 / s
    ph = im.transform((W, H), Image.AFFINE, (a, 0, -oxe * a, 0, a, -oye * a), Image.BICUBIC)
    L, T, R, B = oxe, oye, oxe + im.width * s, oye + im.height * s
    arr = extend_edges(np.asarray(ph), L, T, R, B)
    fr.paste(Image.fromarray(arr, 'RGB').convert('RGBA'))
    fr.alpha_composite(_bottom_grad())
    return [round(max(0, L), 1), round(max(0, T), 1), round(min(W, R), 1), round(min(H, B), 1)]


@lru_cache(None)
def _bottom_grad():
    y = np.linspace(0, 1, H)
    a = np.interp(y, [0, 0.15, 0.45, 0.75, 1.0], [0.2, 0.0, 0.0, 0.45, 0.6])
    g = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    g.putalpha(Image.fromarray((a * 255).astype(np.uint8)[:, None].repeat(W, 1), 'L'))
    return g


def _g3d():
    """Модуль «Галереи 3D» с привязкой к ЭТОМУ модулю (в рабочих процессах spawn он — __mp_main__, не look_ac)."""
    import look_g3d as G
    G.bind(sys.modules[__name__])
    return G


def render_frame(scene, t):
    if getattr(scene, 'style', 'flat') == 'gallery3d':
        return _g3d().render_frame(scene, t)
    fps = scene.fps
    pi = scene.plan_index(t)
    p = scene.plans[pi]
    rec = []
    view = p['view']
    if view == 'full':
        fr = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        box = draw_full(fr, p, t)
        rec.append(dict(kind='photo', box=box, important=False, moving=True))
        if p.get('_win'):                 # предмет плана (здание, стена с номерами, резьба) — гейт окна смысла
            rec.append(dict(kind='subject', box=subject_box(p, t), important=True, moving=True))
        if p.get('tags'):
            draw_tags(fr, p['tags'], t, lambda x, y: img_to_screen(p, t, x, y), rec)
        draw_rings(fr, p, t, rec)
        if p.get('hook'):
            draw_full_hook(fr, p, t, scene, rec)
        for ar in p.get('arrows') or []:
            ar = dict(ar)
            if ar.get('target_img'):
                x0, y0 = img_to_screen(p, ar['at'] + 0.45, *ar['target_img'][:2])
                x1, y1 = img_to_screen(p, ar['at'] + 0.45, *ar['target_img'][2:])
                ar['target'] = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
            draw_arrow(fr, t, ar, YEL, rec)
    else:
        fr = paper_bg().copy()
    # карточки-подложки (under: true) — под главной карточкой вида «карточка» (g-afrikyan v8: бумага не пустая)
    cards = sorted(p.get('cards') or [], key=lambda c: not c.get('under'))
    n_under = sum(1 for c in cards if c.get('under'))
    for ci, c in enumerate(cards + [None]):
        if ci == n_under:
            if view == 'card':
                draw_hook_card(fr, p, t, scene, rec)
            if p.get('scheme'):
                draw_scheme(fr, t, p['scheme'], rec)
        if c is None:
            break
        if t < c['at'] - 0.001 and not c.get('pre'):
            continue
        cx, cy, rot, s, grey, moving = card_pose(c, t, fps)
        poses = None
        if moving:
            pc = card_pose(c, t - 1 / fps, fps)
            if math.hypot(cx - pc[0], cy - pc[1]) > 12:       # быстрый влёт → размытие движения (5 подвыборок за полкадра)
                poses = [card_pose(c, t - (j / 4) * 0.5 / fps, fps)[:4] for j in range(5)]
        src = card_src(c['name'], c['w'], c['h'], c.get('fx', 0.5), c.get('fy', 0.5), tuple(c['crop']) if c.get('crop') else None)
        put_card(fr, src, cx, cy, rot, s, alpha=1 - 0.5 * grey, grey=grey, blur=poses)
        rec.append(dict(kind='card', id=c['name'] + '@' + str(c['at']), box=corners_box(c['w'], c['h'], cx, cy, rot, s),
                        important=bool(c.get('main')) and not (c.get('main_until') and t >= c['main_until']), moving=moving,
                        pos=[round(cx, 3), round(cy, 3), round(rot, 3), round(s, 4)]))
    return overlay(fr, p, t, scene, rec, view)


def overlay(fr, p, t, scene, rec, view, gallery=False):
    """Верхний слой кадра (общий для видов flat и «Галерея 3D»): стрелки коллажа, печать, письмо, иконки, текст / девиз.
    gallery=True: печать входит пружиной 0,35 с с тенью и без тряски кадра (Нарек 18.12: «анимации не везде плавные»)."""
    if view == 'collage':
        for ar in p.get('arrows') or []:
            draw_arrow(fr, t, ar, TER_DARK, rec)
    st = p.get('stamp')
    if st and st['at'] <= t < (st.get('out') or 1e9) + 0.4:
        if gallery:
            k = spring(t - st['at'], 0.35)
            sc = 1.18 - 0.18 * k
            al = smooth(min(1.0, k * 1.6))
        else:
            k = smooth((t - st['at']) / 0.16)
            sc = 1.35 - 0.35 * k
            al = clamp(k * 1.5)
        dy = 0.0
        if st.get('out') is not None and t > st['out']:
            e = smooth((t - st['out']) / 0.35)
            dy, al, sc = -120 * e, al * (1 - e), sc * (1 - 0.15 * e)
        src = stamp_src(st['text'])
        put_card(fr, src, st['cx'], st['cy'] + dy, st['rot'], sc, alpha=al, shadow=gallery)
        rec.append(dict(kind='stamp', id='stamp@' + str(st['at']), box=corners_box(src.width, src.height, st['cx'], st['cy'] + dy, st['rot'], sc),
                        important=True, alpha=round(al, 3), moving=k < 1 or (st.get('out') is not None and t > st['out'])))
    lt = p.get('letter')
    if lt and t >= lt['at']:
        k = spring(t - lt['at'], 0.6)
        cx, cy, rot = lt['cx'], lt['cy'] + 1000 * (1 - k), lt['rot'] - 15 * (1 - k)
        src = letter_src(t, lt)
        poses = None
        if k < 0.97:
            poses = []
            for j in range(5):
                kj = spring(t - (j / 4) * 0.5 / fps - lt['at'], 0.6)
                poses.append((lt['cx'], lt['cy'] + 1000 * (1 - kj), lt['rot'] - 15 * (1 - kj), 1.0))
        put_card(fr, src, cx, cy, rot, 1.0, blur=poses)
        rec.append(dict(kind='letter', box=corners_box(src.width, src.height, cx, cy, rot, 1.0), important=True, moving=k < 1))
    for ic in p.get('icons') or []:
        draw_icon(fr, t, ic, rec)
    if p.get('final') and t >= p['final']['at']:
        draw_final(fr, t, p['final'], rec)
    else:
        for c in scene.chunks:
            if c['from'] <= t < c['to']:
                mode = 'plate_y' if view == 'full' else 'plate'
                band_bottom = SAFE['y1'] - 14
                top, bot = ink_band(c['size'])
                lh = (bot - top) + 2 * MARGIN + 8
                y_top = band_bottom - len(c['lines']) * lh + 8
                cxx = CX
                if view == 'card':
                    cxx = p['card']['cx']
                text_block(fr, c['lines'], t, cxx, y_top, c['size'], scene, mode, rec=rec, kind='subs')
                break
    # тряска на ударе печати (весь кадр, доли пикселя) — только в прежнем виде
    if st and not gallery and st['at'] <= t < st['at'] + 0.2:
        a = 7 * (1 - (t - st['at']) / 0.2)
        fr = fr.transform((W, H), Image.AFFINE, (1, 0, a * math.sin(t * 90), 0, 1, a * math.cos(t * 70)), Image.BICUBIC)
        for e in rec:                    # тряска двигает весь кадр — в манифесте ничего не «стоит» (С65 не мерит удар печати)
            e['moving'] = True
    return fr, rec


def draw_hook_card(fr, p, t, scene, rec):
    cd = p['card']
    im = img(p['photo'])
    cw, ch, bd = cd['w'], cd['h'], 20
    iw, ih = cw - 2 * bd, ch - 2 * bd
    z0, z1 = p.get('zoom', [1.0, 1.0])
    z = z0 + (z1 - z0) * smooth((t - p['a']) / (p['b'] - p['a'])) if z1 != z0 else z0
    s = max(iw / im.width, ih / im.height) * z
    ax, ay = p.get('anchor', [0.5, 0.5])
    ax, ay = ax * im.width, ay * im.height
    ox = iw / 2 - ax * s
    oy = ih * 0.62 - ay * s
    ox = min(0, max(iw - im.width * s, ox))
    oy = min(0, max(ih - im.height * s, oy))
    if z == 1.0:
        ox, oy = (iw - im.width * s) / 2, (ih - im.height * s) / 2
    ph = im.transform((iw, ih), Image.AFFINE, (1 / s, 0, -ox / s, 0, 1 / s, -oy / s), Image.BICUBIC)
    card = Image.new('RGBA', (cw, ch), PAPER + (255,))
    card.paste(ph, (bd, bd))
    put_card(fr, card, cd['cx'], cd['cy'], cd.get('rot', 0.0), 1.0)
    rec.append(dict(kind='card', id='hook-card', box=corners_box(cw, ch, cd['cx'], cd['cy'], cd.get('rot', 0.0), 1.0), important=True,
                    moving=z1 != z0 or bool(p.get('tags'))))
    if p.get('tags'):                    # номера на камнях карточки: пиксели фото → карточка → экран (с поворотом карточки)
        th = math.radians(cd.get('rot', 0.0))

        def to_screen(x, y):
            px, py = bd + ox + x * s - cw / 2, bd + oy + y * s - ch / 2
            return cd['cx'] + px * math.cos(th) - py * math.sin(th), cd['cy'] + px * math.sin(th) + py * math.cos(th)
        draw_tags(fr, p['tags'], t, to_screen, rec)
    if p.get('hook') is False:            # карточка без вопроса (не первый план): под ней обычные субтитры
        return
    q = [w for w in scene.words if w['s'] < p['b'] - 0.01]
    size = p.get('hook_size', 78)
    if p.get('hook_lines'):              # разбивка вопроса задана сценой (смысловые куски), кегль подгоняется под окно, ≥ 64
        lines, k = [], 0
        for n in p['hook_lines']:
            lines.append(q[k:k + n])
            k += n
        lines = [l for l in lines if l]
        while size > 64 and max(line_width(l, size, scene.keys) for l in lines) + 2 * MARGIN > MAX_LINE_W:
            size -= 2
    else:
        lines, cur = [], []
        for w in q:
            if cur and (len(cur) >= 3 or line_width(cur + [w], size, scene.keys) + 2 * MARGIN > MAX_LINE_W):
                lines.append(cur)
                cur = []
            cur.append(w)
        if cur:
            lines.append(cur)
    text_block(fr, lines, t, cd['cx'], p.get('hook_top', SAFE['y0'] + 6), size, scene, 'paper', all_on=True, rec=rec, kind='hook')


def draw_icon(fr, t, ic, rec):
    at, out = ic['at'], ic['out']
    if t < at or t > out + 0.4:
        return
    src, stroke = icon_src(ic['kind'], int(ic.get('size', 200)))
    k = spring(t - at, 0.5)
    life = t - at
    sc = 0.2 + 0.8 * k
    bob = 6 * math.sin(life * 3.0) * k                        # «живёт»: дыхание и покачивание
    breath = 1 + 0.025 * math.sin(life * 4.2) * k
    rot = 5 * math.sin(life * 2.2) * k
    alpha, dx, dy = clamp(k * 2), 0.0, 0.0
    if t > out:                                               # уходит движением к центру окна, уменьшаясь (не гаснет на месте)
        e = smooth((t - out) / 0.4)
        sc *= 1 - 0.55 * e
        alpha *= 1 - e
        vx, vy = CX - ic['cx'], 770 - ic['cy']
        L = math.hypot(vx, vy) or 1
        dx, dy = 130 * e * vx / L, 130 * e * vy / L
    cx, cy = ic['cx'] + dx, ic['cy'] + bob + dy
    put_card(fr, src.convert('RGBA'), cx, cy, rot, sc * breath, alpha=alpha, shadow=False)
    box = corners_box(src.width - 72, src.height - 72, cx, cy, rot, sc * breath)
    el = dict(kind='icon', id=f"{ic['kind']}@{ic['at']}", box=box, important=True, stroke=stroke, alpha=round(alpha, 2), contrast=icon_line_contrast(ic['kind'], int(ic.get('size', 200))))
    rec.append(el)


def draw_final(fr, t, f, rec):
    size = f.get('size', 128)
    top, bot = ink_band(size)
    lh = (bot - top) + 2 * MARGIN
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    t1, t2, site = f['motto']
    w1, w2 = tlen(t1, size), tlen(t2, size)
    y = f.get('y', 620)
    items = []
    k1 = smooth((t - f['at']) / 0.35)
    items.append((t1, size, CX - w1 / 2, y + 26 * (1 - k1), PLATE, WHITE, k1, 'motto'))
    if t >= f['at2']:
        k2 = smooth((t - f['at2']) / 0.3)
        items.append((t2, size, CX - w2 / 2, y + lh + 14 + 20 * (1 - k2), YEL, INK, k2, 'motto'))
    if t >= f['site_at']:
        k3 = smooth((t - f['site_at']) / 0.3)
        ss = f.get('site_size', 96)
        ws = tlen(site, ss)
        items.append((site, ss, CX - ws / 2, y + 2 * (lh + 14) + 40, PLATE, WHITE, k3, 'site'))
    for txt, sz, x, yy, pc, tc, k, kind in items:
        tp, bt = ink_band(sz)
        x0, y0, x1, y1 = x - MARGIN - 8, yy, x + tlen(txt, sz) + MARGIN + 8, yy + (bt - tp) + 2 * MARGIN
        a = int(255 * k)
        plate = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(plate).rounded_rectangle((x0, y0, x1, y1), 12, fill=pc + (a,))
        fr.alpha_composite(plate)
        under = np.asarray(fr, np.float32)[int(y0):int(y1), int(x0):int(x1), :3]
        m = Image.new('L', (W, H), 0)
        draw_text(ImageDraw.Draw(m), (x, yy + MARGIN - tp), txt, sz, a)
        cl = Image.new('RGBA', (W, H), tc + (0,))
        cl.putalpha(m)
        fr.alpha_composite(cl)
        el = dict(kind=kind, box=[round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)], important=True, text=True, alpha=round(k, 2))
        if k >= 0.99:
            inkm = np.asarray(m)[int(y0):int(y1), int(x0):int(x1)] > 8
            ring = ndimage.binary_dilation(inkm, iterations=3) & ~inkm
            el['contrast'] = round(float(np.percentile(contrast_arr(np.array(tc, np.float32)[None], under[ring]), 5)), 2)
            pm = np.zeros(inkm.shape, bool)
            pm[1:-1, 1:-1] = True
            dist = ndimage.distance_transform_edt(pm)
            el['plate_margin'] = round(float(dist[inkm].min()), 1) if inkm.any() else None
        rec.append(el)


# ---------------- контраст иконок к реальным пикселям ----------------
def icon_contrast(fr_before, el):
    x0, y0, x1, y1 = [int(round(v)) for v in el['box']]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return None
    under = np.asarray(fr_before, np.float32)[y0:y1, x0:x1, :3].reshape(-1, 3)
    c = np.maximum(contrast_arr(np.array(CREAM, np.float32)[None], under), contrast_arr(np.array(ICON_DISK, np.float32)[None], under))
    return round(float(np.percentile(c, 5)), 2)


# ---------------- рендер ----------------
_SCENE = None


def _init(path, fps):
    global _SCENE
    S = json.loads(Path(path).read_text(encoding='utf-8'))
    _SCENE = Scene(S, fps)


def _work(i):
    sc = _SCENE
    t = min(i / sc.fps, sc.end - 1e-3)
    fr, rec = render_frame(sc, t)
    # контраст иконки — к кадру под ней: рисуем кадр без иконок (раз в 4 кадра, иконки живут ≥ 1 с)
    icons = [e for e in rec if e['kind'] == 'icon' and e.get('alpha', 1) >= 0.99]
    if icons and i % 4 == 0:
        p = sc.plans[sc.plan_index(t)]
        saved = p.get('icons')
        p['icons'] = []
        try:
            fr0, _ = render_frame(sc, t)
        finally:
            p['icons'] = saved
        for e in icons:
            e['plate_contrast'] = icon_contrast(fr0, e)     # кольцо подложки к фото под иконкой — справочно, гейт по линиям значка
    return fr.convert('RGB').tobytes(), dict(i=i, t=round(t, 4), el=rec)


def render(scene_path, out_mp4, fps=60, procs=8):
    S = json.loads(Path(scene_path).read_text(encoding='utf-8'))
    sc = Scene(S, fps)
    n = int(round(sc.end * fps))
    tmp_v = str(out_mp4) + '.video.mp4'
    ff = subprocess.Popen([FFMPEG, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(fps), tmp_v], stdin=subprocess.PIPE)
    frames = []
    with Pool(procs, initializer=_init, initargs=(scene_path, fps)) as pool:
        for j, (b, r) in enumerate(pool.imap(_work, range(n), chunksize=2)):
            ff.stdin.write(b)
            frames.append(r)
            if j % 300 == 0:
                print('кадр', j, '/', n, flush=True)
    ff.stdin.close()
    ff.wait()
    events, audio_info = build_audio(sc, str(out_mp4) + '.audio.m4a')
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', tmp_v, '-i', str(out_mp4) + '.audio.m4a', '-c:v', 'copy', '-c:a', 'copy',
                    '-movflags', '+faststart', '-shortest', str(out_mp4)], check=True)
    os.replace(tmp_v, str(out_mp4) + '.video-only.mp4') if False else os.remove(tmp_v)
    os.remove(str(out_mp4) + '.audio.m4a')
    man = dict(scene=str(scene_path), mp4=str(out_mp4), fps=fps, W=W, H=H, end=sc.end, safe=SAFE,
               plans=[dict(a=p['a'], b=p['b'], view=p['view']) for p in sc.plans],
               final=sc.final, events=events, audio=audio_info, frames=frames,
               cards_static_note='карточка moving=false — стоит; гейт дёрганья мерит её по mp4')
    man['style'] = sc.style
    if sc.frame == 'win' or sc.style == 'gallery3d':
        man['mean'] = MEAN               # окно смысла: гейт law_ac «главное внутри x 120–880, y 300–1240»
    Path(str(out_mp4) + '.elements.json').write_text(json.dumps(man, ensure_ascii=False), encoding='utf-8')
    return man


# ---------------- звук ----------------
SFX = {   # смысл → слои: (файл, отн. dB к пику голоса). Основной −12, акцент −15, хвост −17: в коридоре −9…−18 (С43 и правило 6г)
    'card_in': [[('paper_slide-1', -12)], [('paper_slide-2', -12)], [('gal_card-1', -12)], [('gal_card-2', -12)], [('paper_card-1', -12)]],
    'card_move': [[('soft/soft_swish-1', -14)], [('soft/soft_swish-2', -14)], [('soft_paper-1', -14)]],
    'card_grey': [[('paper_turn-1', -13)]],
    'cam': [[('air_move-1', -16)], [('soft/soft_dreamy-1', -17)], [('gal_pan-1', -16)], [('gal_pan-2', -16)]],
    'cut_full': [[('soft/soft_swish-1', -13), ('soft_settle-1', -17)], [('whoosh_simple', -14), ('soft_settle-1', -17)]],
    'cut_collage': [[('soft_paper-1', -13)], [('whoosh_page', -14)]],
    'cut_card': [[('soft_paper-1', -13)]],
    'icon_in': {'pencil': [('pencil_line-1', -12), ('soft/soft_pop-1', -15), ('soft/soft_glow-1', -17)],
                'key': [('soft/key_turn-1', -12), ('soft/soft_pop-1', -15), ('soft/soft_glow-1', -17)],
                'basket': [('soft/soft_plate-1', -12), ('soft/soft_pop-1', -15), ('soft/soft_glow-1', -17)],
                'pin': [('pin_drop-1', -12), ('soft/soft_pop-1', -15), ('soft/soft_glow-1', -17)],
                'clock': [('tick_1', -13), ('soft/soft_pop-1', -15), ('soft/soft_glow-1', -17)]},
    'tag_in': [[('pen_dot-1', -15)], [('soft/pen_dot-1', -15)], [('print_dot-1', -16)]],
    'tag_erase': [[('brush_swipe-1', -14)], [('soft_paper-1', -15)]],
    'ring': [[('pen_stroke-1', -13), ('soft/soft_glow-1', -17)]],
    'ring_out': [[('soft/soft_swish-2', -15)]],
    'wall_dark': [[('air_move-1', -15)]],
    'wall_light': [[('soft/soft_glow-1', -14)], [('soft/soft_pop-1', -15)]],
    'road': [[('pen_stroke-1', -13)]],
    'house': [[('stone_settle-1', -13), ('soft/soft_land-1', -16)]],
    'dim': [[('soft_tick-1', -14)]],
    'widen': [[('split_slide-1', -13), ('soft/soft_swish-2', -16)]],
    'icon_out': [[('soft/soft_swish-2', -14)], [('out_pop-2', -15)]],
    'arrow': [[('pen_stroke-1', -12), ('whoosh_thin', -16)]],
    'arrow_out': [[('soft_tick-1', -16)]],
    'stamp': [[('stamp_1', -10), ('impact_soft-1', -14)]],
    'stamp_out': [[('soft/soft_swish-1', -15)]],
    'letter_in': [[('gal_card-2', -12), ('soft_land-1', -16)]],
    'sign': [[('pen_sign-1', -14)], [('soft/pen_dot-1', -15)], [('pen_dot-1', -15)]],
    'key_plate': [[('soft_plate-1', -15)], [('soft/soft_plate-1', -15)], [('gal_label-2', -15)]],
    'motto1': [[('final_chord-1', -11), ('soft/soft_land-1', -15)]],
    'motto2': [[('soft/soft_enter-1', -14)]],
    'site': [[('soft/gal_label-2', -15)]],
}
SR = 48000


def _decode(path):
    r = subprocess.run([FFMPEG, '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def _sfx_path(name):
    for base in (ROOT / 'content/sfx', ROOT / 'content/sfx/soft'):
        for ext in ('.mp3', '.wav'):
            p = base / (name + ext)
            if p.exists():
                return p
    raise FileNotFoundError(f'звука content/sfx/{name} нет')


def build_audio(sc, out_m4a):
    S = sc.S
    n = int(sc.end * SR)
    voice = _decode(ROOT / S['voice']['mp3'])
    for a, b in reversed(sc.gaps):                   # тишина внутри голоса (с конца, чтобы секунды раньше не сдвигались)
        i = int(a * SR)
        voice = np.concatenate([voice[:i], np.zeros(int(b * SR), np.float32), voice[i:]])
    v = np.zeros(n, np.float32)
    o = int(sc.vo_at * SR)
    v[o:o + len(voice)] = voice[:max(0, n - o)]
    vpk = float(np.abs(v).max())
    mix = v.copy()
    # приседание подложек под голос ("duck_db" сцены): в паузах подложка громче (С34 «не тихо под движением»), под словом — тише на duck_db;
    # огибающая голоса — RMS 50 мс, атака 60 мс / отпускание 350 мс, чтобы подложка не «качалась» между слогами
    duck_db = float(S.get('duck_db', 0) or 0)
    duck = None
    if duck_db > 0:
        hop = int(0.01 * SR)
        fr_ = len(v) // hop
        rms = np.sqrt(np.convolve((v[:fr_ * hop].reshape(fr_, hop) ** 2).mean(1), np.ones(5) / 5, mode='same'))
        on = (rms > vpk * 10 ** (-30 / 20)).astype(np.float32)
        env = np.zeros(fr_, np.float32)
        a_up, a_dn = 1 - math.exp(-1 / float(S.get('duck_attack', 0.06)) / 100), 1 - math.exp(-1 / float(S.get('duck_release', 0.35)) / 100)
        for i in range(fr_):
            prev = env[i - 1] if i else 0.0
            env[i] = prev + (on[i] - prev) * (a_up if on[i] > prev else a_dn)
        g_ = 10 ** (-duck_db * env / 20)
        duck = np.ones(n, np.float32)
        duck[:fr_ * hop] = np.repeat(g_, hop)
    for lay in S.get('beds') or []:
        a = _decode(ROOT / lay['file'])
        st, en = int(lay.get('from', 0) * SR), int(min(lay.get('to', sc.end), sc.end) * SR)
        off = int(float(lay.get('offset', 0)) * SR)          # с какой секунды файла играть (пропустить тихое вступление)
        seg = a[off:off + en - st]
        g = 10 ** (lay['db'] / 20)
        env = np.ones(len(seg), np.float32)
        fi, fo = int(lay.get('fade_in', 0.4) * SR), int(lay.get('fade_out', 0.8) * SR)
        env[:fi] = np.linspace(0, 1, fi)[:len(env[:fi])]
        if fo:
            env[-fo:] = np.linspace(1, 0, fo)[-len(env[-fo:]):]
        if duck is not None and lay.get('duck', True):
            env = env * duck[st:st + len(seg)]
        mix[st:st + len(seg)] += seg * g * env
    events = []
    counters = {}
    gal = getattr(sc, 'style', 'flat') == 'gallery3d'
    G = _g3d() if gal else None
    last = None
    for e in sc.events():
        spec = (G.sfx_spec(e['kind']) if gal else None) or SFX.get(e['kind'])
        if spec is None:
            continue
        if isinstance(spec, dict):
            layers = spec.get(e['what']) or next(iter(spec.values()))
        else:
            j = counters.get(e['kind'], 0)
            layers = spec[j % len(spec)]
            # «Галерея 3D»: один и тот же звук подряд не идёт (С71) — берём следующий вариант этого же смысла
            if gal and last is not None and layers[0][0] == last and len(spec) > 1:
                j += 1
                layers = spec[j % len(spec)]
            counters[e['kind']] = j + 1
        last = layers[0][0]
        for li, (f, rel) in enumerate(layers):
            a = _decode(_sfx_path(f))
            pk = float(np.abs(a).max()) or 1.0
            g = vpk * 10 ** (rel / 20) / pk
            at = int(max(0.0, e['t'] - 0.01) * SR) + li * int(0.03 * SR)
            seg = a[:max(0, n - at)] * g
            fade = min(len(seg), int(0.02 * SR))
            seg[:fade] *= np.linspace(0, 1, fade)
            mix[at:at + len(seg)] += seg
            events.append(dict(t=round(e['t'], 3), kind=e['kind'], what=e['what'], file=f, rel_db=rel, layer=li,
                               dur=round(len(a) / SR, 2), peak_rel_db=round(20 * math.log10(float(np.abs(seg).max()) / vpk + 1e-9), 1)))
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d) / 'mix.f32'
        raw.write_bytes(mix.astype(np.float32).tobytes())
        meas = subprocess.run([FFMPEG, '-hide_banner', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', str(raw), '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json',
                               '-f', 'null', '-'], capture_output=True, text=True).stderr
        j = json.loads(meas[meas.rindex('{'):meas.rindex('}') + 1])
        gain = -14.0 - float(j['input_i'])
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', str(raw),
                        '-af', f'volume={gain:.2f}dB,alimiter=limit=0.84:level=false,aresample=48000', '-ac', '2', '-c:a', 'aac', '-b:a', '192k', out_m4a], check=True)
    return events, dict(voice_peak=round(vpk, 4), gain_db=round(gain, 2), input_i=j['input_i'])


def remix_audio(scene_path, out_mp4, fps=60):
    """--audio-only: картинка уже собрана этой же сценой — пересобрать только звук (подложки, события) и вклеить в mp4 без
    перекодирования видео; манифест: новые events/audio, кадры прежние. Если в сцене менялись планы/тексты — нужен полный рендер."""
    S = json.loads(Path(scene_path).read_text(encoding='utf-8'))
    sc = Scene(S, fps)
    man = json.loads(Path(str(out_mp4) + '.elements.json').read_text(encoding='utf-8'))
    if [dict(a=p['a'], b=p['b'], view=p['view']) for p in sc.plans] != man['plans'] or abs(sc.end - man['end']) > 1e-6:
        raise SystemExit('--audio-only: планы сцены не совпадают с манифестом mp4 — нужен полный рендер')
    m4a = str(out_mp4) + '.audio.m4a'
    events, audio_info = build_audio(sc, m4a)
    tmp = str(out_mp4) + '.remix.mp4'
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(out_mp4), '-i', m4a, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'copy',
                    '-movflags', '+faststart', '-shortest', tmp], check=True)
    os.replace(tmp, str(out_mp4))
    os.remove(m4a)
    man['events'], man['audio'] = events, audio_info
    Path(str(out_mp4) + '.elements.json').write_text(json.dumps(man, ensure_ascii=False), encoding='utf-8')
    return man


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(2)
    scene = a[0]
    fps = int(a[a.index('--fps') + 1]) if '--fps' in a else 60
    if '--frames' in a:
        S = json.loads(Path(scene).read_text(encoding='utf-8'))
        sc = Scene(S, fps)
        d = Path(a[a.index('--dir') + 1])
        d.mkdir(parents=True, exist_ok=True)
        for t in [float(x) for x in a[a.index('--frames') + 1].split(',')]:
            fr, rec = render_frame(sc, t)
            fr.convert('RGB').save(d / f'f_{t:06.2f}.jpg', quality=90)
            print(t, json.dumps(rec, ensure_ascii=False)[:400])
        return
    out = a[a.index('--out') + 1] if '--out' in a else str(ROOT / 'content/out' / (Path(scene).stem + '.mp4'))
    procs = int(a[a.index('--procs') + 1]) if '--procs' in a else 4
    if '--audio-only' in a:
        man = remix_audio(scene, out, fps)
    else:
        man = render(scene, out, fps, procs)
    sys.path.insert(0, str(ROOT / 'tools'))
    import law_ac
    err = law_ac.check(man, out)
    print('ГЕЙТЫ:', 'ЗЕЛЁНЫЕ' if not err else f'КРАСНЫХ {len(err)}')
    for e in err:
        print('  -', e)
    sys.exit(4 if err else 0)


if __name__ == '__main__':
    main()
