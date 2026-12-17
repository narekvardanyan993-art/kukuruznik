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

YEL, INK, PAPER = (255, 200, 61), (27, 21, 18), (255, 253, 247)
TER_DARK = (158, 44, 28)
ICON_DISK = (130, 36, 22)   # круг иконки темнее: жёлтые части значка к нему ≥ 6:1      # плашка ключа под белым текстом: ≥ 7:1 (терракота v5 (200,65,43) даёт 4,9:1)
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
def img(name):
    return Image.open(ROOT / POOL / name).convert('RGB')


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


def put_card(fr, src_rgba, cx, cy, rot, s, alpha=1.0, grey=0.0, shadow=True, blur=None):
    """Карточка с тенью; blur = список (cx,cy,rot,s) подвыборок для размытия движения."""
    src = src_rgba
    if grey > 0:
        src = Image.blend(src, src.convert('L').convert('RGBA'), grey)
    poses = blur or [(cx, cy, rot, s)]
    w, h = src.size
    if shadow:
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


# ---------------- сцена ----------------
class Scene:
    def __init__(self, S, fps=60):
        global POOL
        self.S = S
        POOL = S.get('pool', '')
        self.fps = fps
        self.end = float(S['end'])
        v = S['voice']
        self.vo_at = float(v.get('at', 0.3))
        wj = json.loads((ROOT / v['words']).read_text(encoding='utf-8'))
        self.words = [dict(w=x['w'], s=x['start'] + self.vo_at, e=x['end'] + self.vo_at) for x in wj['words']]
        self.keys = set(S.get('keys') or [])
        self.plans = S['plans']
        self.final = next((p['final'] for p in self.plans if p.get('final')), None)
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
            if p.get('final'):
                f = p['final']
                ev.append(dict(t=f['at'], kind='motto1', what='девиз'))
                ev.append(dict(t=f['at2'], kind='motto2', what='девиз'))
                ev.append(dict(t=f['site_at'], kind='site', what='chka.am'))
        for c in self.chunks:
            for w in c['words']:
                if w['w'] in self.keys:
                    ev.append(dict(t=w['s'] - 0.04, kind='key_plate', what=disp(w['w'])))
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
    key_col = YEL if mode == 'plate_y' else TER_DARK
    key_txt = INK if mode == 'plate_y' else WHITE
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
            right = None
            for wi, w in enumerate(ln):
                r_full = x_left + xs[wi] + tlen(disp(w['w']), size) + MARGIN
                l_full = x_left + (xs[wi - 1] + tlen(disp(ln[wi - 1]['w']), size) + MARGIN if wi else xs[0] - MARGIN)
                if all_on or not reveal:
                    g = 1.0
                else:
                    g = smooth((t - (w['s'] - 0.18)) / 0.13)
                if g <= 0:
                    break
                right = l_full + (r_full - l_full) * g if wi else (x_left + xs[0] - MARGIN) + (r_full - (x_left + xs[0] - MARGIN)) * g
                if g < 1:
                    break
            if right is not None:
                left = x_left + xs[0] - MARGIN
                if right - left > 4:
                    _rect_aa(lay, plates, left, py0, right, py1, PLATE)
        for wi, w in enumerate(ln):
            if not (all_on or not reveal) and t < w['s'] - 0.05:
                continue
            k = 1.0 if (all_on or not reveal) else smooth((t - (w['s'] - 0.05)) / 0.14)
            a = k
            dy = 8 * (1 - k)
            txt = disp(w['w'])
            x = x_left + xs[wi]
            tw = tlen(txt, size)
            if w['w'] in scene.keys:
                kc = key_col
                _rect_aa(lay, plates, x - keypad + 6 if mode != 'paper' else x - MARGIN, py0, x + tw + keypad - 6 if mode != 'paper' else x + tw + MARGIN, py1,
                         kc, alpha=a)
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
        box = [min(b[0] for b in bbs), min(b[1] for b in bbs) + oy, max(b[2] for b in bbs), max(b[3] for b in bbs) + oy]
        el = dict(kind=kind, box=box, important=True, text=True)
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
    cur = mask.crop((ix0, int(y0), ix1, int(y1)))
    mask.paste(Image.fromarray(np.maximum(np.asarray(cur), np.asarray(m2))), (ix0, int(y0)))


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
    else:
        raise ValueError(f'иконки «{kind}» нет: pencil / key / basket')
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
    """Фото во весь экран: масштаб так, чтобы предмет (subject, пиксели фото) целиком лёг в окно x 130–890;
    не покрытое фото — размытая затемнённая копия того же фото. Наезд ≤ 1,15 (zoom [z0, z1] за план)."""
    im = img(p['photo'])
    sx0, sy0, sx1, sy1 = p['subject']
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
    s, ox, oy = full_cam(p, t)
    return ox + x * s, oy + y * s


@lru_cache(None)
def blurred_fill(name):
    im = img(name)
    s = max(W / im.width, H / im.height) * 1.1
    b = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    b = b.crop(((b.width - W) // 2, (b.height - H) // 2, (b.width - W) // 2 + W, (b.height - H) // 2 + H))
    b = b.resize((W // 8, H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR)
    return Image.eval(b, lambda v: int(v * 0.5)).convert('RGBA')


def draw_full(fr, p, t):
    im = img(p['photo'])
    s, ox, oy = full_cam(p, t)
    covers = ox <= 0 and oy <= 0 and ox + im.width * s >= W and oy + im.height * s >= H
    base = fr if covers else None
    if not covers:
        fr.alpha_composite(blurred_fill(p['photo']))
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


@lru_cache(None)
def _bottom_grad():
    y = np.linspace(0, 1, H)
    a = np.interp(y, [0, 0.15, 0.45, 0.75, 1.0], [0.2, 0.0, 0.0, 0.45, 0.6])
    g = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    g.putalpha(Image.fromarray((a * 255).astype(np.uint8)[:, None].repeat(W, 1), 'L'))
    return g


def render_frame(scene, t):
    fps = scene.fps
    pi = scene.plan_index(t)
    p = scene.plans[pi]
    rec = []
    view = p['view']
    if view == 'full':
        fr = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        box = draw_full(fr, p, t)
        rec.append(dict(kind='photo', box=box, important=False, moving=True))
        for ar in p.get('arrows') or []:
            ar = dict(ar)
            if ar.get('target_img'):
                x0, y0 = img_to_screen(p, ar['at'] + 0.45, *ar['target_img'][:2])
                x1, y1 = img_to_screen(p, ar['at'] + 0.45, *ar['target_img'][2:])
                ar['target'] = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
            draw_arrow(fr, t, ar, YEL, rec)
    else:
        fr = paper_bg().copy()
    if view == 'card':
        draw_hook_card(fr, p, t, scene, rec)
    for c in p.get('cards') or []:
        if t < c['at'] - 0.25 and t >= p['a']:
            pass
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
    if view == 'collage':
        for ar in p.get('arrows') or []:
            draw_arrow(fr, t, ar, TER_DARK, rec)
    st = p.get('stamp')
    if st and st['at'] <= t < (st.get('out') or 1e9) + 0.4:
        k = smooth((t - st['at']) / 0.16)
        sc = 1.35 - 0.35 * k
        dy = 0.0
        al = clamp(k * 1.5)
        if st.get('out') is not None and t > st['out']:
            e = smooth((t - st['out']) / 0.35)
            dy, al, sc = -120 * e, 1 - e, sc * (1 - 0.15 * e)
        src = stamp_src(st['text'])
        put_card(fr, src, st['cx'], st['cy'] + dy, st['rot'], sc, alpha=al, shadow=False)
        rec.append(dict(kind='stamp', box=corners_box(src.width, src.height, st['cx'], st['cy'] + dy, st['rot'], sc), important=True,
                        moving=k < 1 or (st.get('out') is not None and t > st['out'])))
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
    # тряска на ударе печати (весь кадр, доли пикселя)
    if st and st['at'] <= t < st['at'] + 0.2:
        a = 7 * (1 - (t - st['at']) / 0.2)
        fr = fr.transform((W, H), Image.AFFINE, (1, 0, a * math.sin(t * 90), 0, 1, a * math.cos(t * 70)), Image.BICUBIC)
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
    rec.append(dict(kind='card', id='hook-card', box=corners_box(cw, ch, cd['cx'], cd['cy'], cd.get('rot', 0.0), 1.0), important=True, moving=z1 != z0))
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
    el = dict(kind='icon', box=box, important=True, stroke=stroke, alpha=round(alpha, 2), contrast=icon_line_contrast(ic['kind'], int(ic.get('size', 200))))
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
                'basket': [('soft/soft_plate-1', -12), ('soft/soft_pop-1', -15), ('soft/soft_glow-1', -17)]},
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
    v = np.zeros(n, np.float32)
    o = int(sc.vo_at * SR)
    v[o:o + len(voice)] = voice[:max(0, n - o)]
    vpk = float(np.abs(v).max())
    mix = v.copy()
    for lay in S.get('beds') or []:
        a = _decode(ROOT / lay['file'])
        st, en = int(lay.get('from', 0) * SR), int(min(lay.get('to', sc.end), sc.end) * SR)
        seg = a[:en - st]
        g = 10 ** (lay['db'] / 20)
        env = np.ones(len(seg), np.float32)
        fi, fo = int(lay.get('fade_in', 0.4) * SR), int(lay.get('fade_out', 0.8) * SR)
        env[:fi] = np.linspace(0, 1, fi)[:len(env[:fi])]
        if fo:
            env[-fo:] = np.linspace(1, 0, fo)[-len(env[-fo:]):]
        mix[st:st + len(seg)] += seg * g * env
    events = []
    counters = {}
    for e in sc.events():
        spec = SFX.get(e['kind'])
        if spec is None:
            continue
        if isinstance(spec, dict):
            layers = spec.get(e['what']) or next(iter(spec.values()))
        else:
            j = counters.get(e['kind'], 0)
            counters[e['kind']] = j + 1
            layers = spec[j % len(spec)]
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
