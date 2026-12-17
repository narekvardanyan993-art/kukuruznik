"""g-market v5 (Нарек 17.12, 20:07: МИКС A + C по report/market/v5/Variant-A/C.jpg, mock-A/C.html).
Голос, сценарий и вопрос — v3 без изменений (content/vo/g-market.mp3 + words). Рендер кадров PIL -> ffmpeg, звук ffmpeg.
Запуск из корня: PATH=$PWD/_bin:$PATH python3 report/market/v5/build/render_v5.py [--frames t1,t2,...] [--fps 30]"""
import json, math, os, subprocess, sys
from functools import lru_cache
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, 'NSA-Black.ttf')
POOL = 'work/archive-pool/market/'
VO_AT = 0.3
YEL, TER, INK, PAPER = (255, 200, 61), (200, 65, 43), (27, 21, 18), (255, 253, 247)
PLATE = (29, 23, 20)

def F(sz):
    return _font(int(sz))
@lru_cache(None)
def _font(sz):
    return ImageFont.truetype(FONT, sz)

LATIN = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
from fontTools.ttLib import TTFont as _TT
_CMAP = set(_TT(FONT).getBestCmap())
@lru_cache(None)
def FL(sz):
    return ImageFont.truetype(LATIN, int(sz * 0.86))
def _runs(txt):
    out = []
    for ch in txt:
        arm = ord(ch) in _CMAP
        if out and out[-1][0] == arm:
            out[-1][1] += ch
        else:
            out.append([arm, ch])
    return out
def tlen(txt, sz):
    return sum(F(sz).getlength(s) if a else FL(sz).getlength(s) for a, s in _runs(txt))
def ttext(d, xy, txt, sz, fill):
    x, y = xy
    for a, s in _runs(txt):
        if a:
            d.text((x, y), s, font=F(sz), fill=fill); x += F(sz).getlength(s)
        else:
            fl = FL(sz)
            # базовая линия как у армянского
            dy = F(sz).getmetrics()[0] - fl.getmetrics()[0]
            d.text((x, y + dy), s, font=fl, fill=fill); x += fl.getlength(s)

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))
def ease(x):
    x = clamp(x); return 1 - (1 - x) ** 3
def back(x):
    x = clamp(x); c = 1.6; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def spring(x):          # 0 -> 1 с перелётом
    if x <= 0: return 0.0
    return 1 - math.exp(-7 * x) * math.cos(13 * x)

@lru_cache(None)
def img(name):
    return Image.open(POOL + name).convert('RGB')

# ---------- фон ----------
@lru_cache(None)
def paper_bg():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W * 0.5) / W) ** 2 + ((y - H * 0.35) / H) ** 2) / 0.75
    d = np.clip(d, 0, 1)[..., None]
    a, b = np.array([247, 240, 225], np.float32), np.array([230, 218, 194], np.float32)
    return Image.fromarray((a * (1 - d) + b * d).astype(np.uint8), 'RGB')

@lru_cache(None)
def bottom_grad():
    # мягкое затемнение: сверху чуть, середина чистая, низ до 0.72 (не до чёрного)
    y = np.linspace(0, 1, H)
    a = np.interp(y, [0, 0.2, 0.5, 0.78, 1.0], [0.28, 0.0, 0.0, 0.66, 0.72])
    al = (a * 255).astype(np.uint8)[:, None].repeat(W, 1)
    g = Image.new('RGBA', (W, H), (0, 0, 0, 0)); g.putalpha(Image.fromarray(al, 'L'))
    return g

def full_photo(name, h_target, px, py, z=1.0, anchor=(540, 960), shift=(0, 0)):
    """фото на весь кадр как в mock-A: background-size auto h_target, background-position px% py%; наезд z вокруг anchor"""
    im = img(name)
    s0 = h_target / im.height
    iw = im.width * s0
    ox = (W - iw) * px + shift[0]
    oy = (H - h_target) * py + shift[1]
    ax, ay = anchor
    a = 1 / (z * s0)
    c = (ax - ax / z - ox) / s0
    f = (ay - ay / z - oy) / s0
    return im.transform((W, H), Image.AFFINE, (a, 0, c, 0, a, f), Image.BILINEAR)

# ---------- карточки-отпечатки ----------
@lru_cache(None)
def card_img(name, w, h, fx=0.5, fy=0.5, ih=None, border=22, crop=None):
    im = img(name)
    if crop:
        im = im.crop(crop)
    iw2, ih2 = w - 2 * border, h - 2 * border
    if ih:      # фиксированная высота картинки (как background-size auto ih)
        s = ih / im.height
    else:
        s = max(iw2 / im.width, ih2 / im.height)
    sw, shh = im.width * s, im.height * s
    ox, oy = (iw2 - sw) * fx, (ih2 - shh) * fy
    ph = im.transform((iw2, ih2), Image.AFFINE, (1 / s, 0, -ox / s, 0, 1 / s, -oy / s), Image.BICUBIC)
    c = Image.new('RGBA', (w, h), PAPER + (255,))
    c.paste(ph, (border, border))
    return c

def paste_card(fr, card, cx, cy, rot, scale=1.0, alpha=1.0, grey=0.0, shadow=True):
    c = card
    if grey > 0:
        g = c.convert('L').convert('RGBA')
        c = Image.blend(c, g, grey)
    if scale != 1.0:
        c = c.resize((max(1, int(c.width * scale)), max(1, int(c.height * scale))), Image.BILINEAR)
    r = c.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        r.putalpha(r.getchannel('A').point(lambda v: int(v * alpha)))
    x, y = int(cx - r.width / 2), int(cy - r.height / 2)
    if shadow:
        # тень с запасом SP по краям: размытие не упирается в прямоугольник карточки (мягкий край)
        SP = 64
        a0 = Image.new('L', (r.width + 2 * SP, r.height + 2 * SP), 0); a0.paste(r.getchannel('A'), (SP, SP))
        sm = a0.resize((max(1, a0.width // 8), max(1, a0.height // 8))).filter(ImageFilter.GaussianBlur(3))
        sm = sm.resize(a0.size, Image.BILINEAR).point(lambda v: int(v * 0.42 * alpha))
        sh = Image.new('RGBA', a0.size, (0, 0, 0, 255)); sh.putalpha(sm)
        _ac(fr, sh, x + 6 - SP, y + 26 - SP)
    _ac(fr, r, x, y)

def _ac(fr, im, x, y):
    # alpha_composite с отрицательными координатами
    sx, sy = max(0, -x), max(0, -y)
    if sx >= im.width or sy >= im.height or x >= W or y >= H:
        return
    crop = im.crop((sx, sy, min(im.width, W - x), min(im.height, H - y)))
    fr.alpha_composite(crop, (x + sx, y + sy))

def fly(t, at, dur=0.45):
    """0..1 влёт; возвращает (k, landed)"""
    return back((t - at) / dur)

def card_in(fr, t, spec):
    """spec: dict(name,w,h,left,top,rot,at,frm=(dx,dy),fx,fy,ih,crop,grey_at,drop_at)"""
    if t < spec['at']:
        return
    k = fly(t, spec['at'])
    dx, dy = spec.get('frm', (0, 900))
    rot0 = spec['rot'] + spec.get('spin', -14)
    cx0 = spec['left'] + spec['w'] / 2
    cy0 = spec['top'] + spec['h'] / 2
    # лёгкая жизнь после посадки — дрейф 6 px
    drift = 6 * math.sin((t - spec['at']) * 0.9 + spec['w'] * 0.01)
    cx = cx0 + dx * (1 - k)
    cy = cy0 + dy * (1 - k) + drift * clamp(k)
    rot = rot0 + (spec['rot'] - rot0) * k
    sc = 1.0 + 0.08 * (1 - clamp(k))
    grey, alpha = 0.0, 1.0
    if spec.get('grey_at') is not None and t > spec['grey_at']:
        g = ease((t - spec['grey_at']) / 0.8)
        grey, alpha = g, 1 - 0.55 * g
        cy += 40 * g; rot += 2 * g
    cw, chh = spec['w'], spec['h']
    if spec.get('big'):      # сначала крупно (big = w, cx, cy, rot), с back_at уезжает назад на своё место
        bw, bcx, bcy, brot = spec['big']
        e = ease((t - spec['back_at']) / 0.5) if t >= spec['back_at'] else 0.0
        q = bw / spec['w']
        cw, chh = bw, int(round(spec['h'] * q))
        cx = bcx + (cx0 - bcx) * e + (cx - cx0)       # (cx - cx0) — смещение влёта
        cy = bcy + (cy0 - bcy) * e + (cy - cy0)
        rot = rot + (brot - spec['rot']) * (1 - e)
        sc = sc * (1 + (1 / q - 1) * e)
    card = card_img(spec['name'], cw, chh, spec.get('fx', 0.5), spec.get('fy', 0.5), spec.get('ih'), 22, spec.get('crop'))
    paste_card(fr, card, cx, cy, -rot, sc, alpha, grey)

# ---------- письмо (моушн-графика, не здание) ----------
def letter_card(t, at, sign_from, sign_dur):
    w, h = 700, 780
    c = Image.new('RGBA', (w, h), (251, 250, 247, 255))
    d = ImageDraw.Draw(c)
    d.text((56, 40), 'Բաց նամակ', font=F(78), fill=INK)
    d.rectangle((56, 150, 146, 156), fill=TER)
    n = 0 if t < sign_from else min(8, 1 + int(8 * clamp((t - sign_from) / sign_dur)))
    for i in range(8):
        y = 196 + i * 68
        on = i < n
        d.text((56, y), str(i + 1), font=FL(52), fill=INK if on else (205, 200, 192))
        d.rectangle((130, y + 50, w - 56, y + 51), fill=(220, 214, 205))
        if on:
            k = clamp((t - (sign_from + sign_dur * i / 8)) / 0.18)
            ln = (w - 56 - 130) * (0.45 + 0.4 * ((i * 37) % 10) / 10) * ease(k)
            d.rounded_rectangle((130, y + 40, 130 + ln, y + 46), 3, fill=(31, 24, 19))
    return c

# ---------- печать ----------
@lru_cache(None)
def stamp_img():
    f = F(92)
    tw = int(f.getlength('ՎԱՃԱՌՎԵՑ'))
    w, h = tw + 2 * 38 + 28, 150
    c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 18, fill=(246, 236, 217, 255), outline=(179, 38, 27, 255), width=14)
    d.text((w / 2, h / 2 - 4), 'ՎԱՃԱՌՎԵՑ', font=f, fill=(179, 38, 27), anchor='mm')
    return c

def stamp_in(fr, t, at, cx, cy, rot=-9):
    if t < at:
        return 0.0
    k = clamp((t - at) / 0.14)
    sc = 1.15 * (2.0 - 1.0 * ease(k))
    paste_card(fr, stamp_img(), cx, cy, -rot, sc, alpha=clamp(k * 1.6))
    return k

# ---------- иконки ----------
@lru_cache(None)
def icon_img(kind, size=230):
    S = 4 * size
    c = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    s = S / 240.0
    def P(x, y): return (x * s, y * s)
    cx = cy = 120
    d.ellipse([P(cx - 112, cy - 112), P(cx + 112, cy + 112)], fill=(255, 250, 240, 255))
    d.ellipse([P(cx - 100, cy - 100), P(cx + 100, cy + 100)], fill=TER + (255,))
    g = Image.new('RGBA', (S, S), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    if kind == 'pencil':
        gd.rounded_rectangle([P(96, 42), P(144, 68)], int(8 * s), fill=YEL + (255,))
        gd.rectangle([P(96, 74), P(144, 156)], fill=(255, 255, 255, 255))
        gd.polygon([P(96, 162), P(144, 162), P(120, 206)], fill=YEL + (255,))
        g = g.rotate(-45, center=P(120, 124), resample=Image.BICUBIC)
    elif kind == 'key':
        gd.ellipse([P(44, 76), P(124, 156)], fill=(255, 255, 255, 255))
        gd.ellipse([P(70, 102), P(98, 130)], fill=TER + (255,))
        gd.polygon([P(118, 102), P(198, 102), P(198, 130), P(186, 130), P(186, 152), P(164, 152), P(164, 130), P(118, 130)], fill=(255, 255, 255, 255))
    elif kind == 'basket':
        gd.arc([P(78, 52), P(162, 136)], 180, 360, fill=(255, 255, 255, 255), width=int(16 * s))
        gd.polygon([P(52, 100), P(188, 100), P(168, 178), P(72, 178)], fill=(255, 255, 255, 255))
        for xx in (96, 120, 144):
            gd.rounded_rectangle([P(xx - 6, 116), P(xx + 6, 164)], int(5 * s), fill=TER + (255,))
    c.alpha_composite(g)
    c = c.resize((size, size), Image.LANCZOS)
    # тень
    pad = 40
    out = Image.new('RGBA', (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('RGBA', out.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 140), (pad, pad + 14), c.getchannel('A'))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    out.alpha_composite(sh); out.alpha_composite(c, (pad, pad))
    return out

def icon_in(fr, t, kind, cx, cy, at, out):
    if t < at or t > out + 0.4:
        return
    k = spring((t - at) / 0.55)
    sc = max(0.01, k)
    bob = 7 * math.sin((t - at) * 3.1)
    rot = 4 * math.sin((t - at) * 2.3)
    alpha, dx = 1.0, 0.0
    if t > out:
        e = ease((t - out) / 0.35)
        sc *= 1 - 0.6 * e; alpha = 1 - e; dx = 160 * e
    ic = icon_img(kind)
    paste_card(fr, ic, cx + dx, cy + bob, rot, sc, alpha, shadow=False)

# ---------- стрелка ----------
def bez(p0, p1, p2, p3, n=60):
    pts = []
    for i in range(n + 1):
        u = i / n
        x = (1 - u) ** 3 * p0[0] + 3 * (1 - u) ** 2 * u * p1[0] + 3 * (1 - u) * u * u * p2[0] + u ** 3 * p3[0]
        y = (1 - u) ** 3 * p0[1] + 3 * (1 - u) ** 2 * u * p1[1] + 3 * (1 - u) * u * u * p2[1] + u ** 3 * p3[1]
        pts.append((x, y))
    return pts

def arrow_in(fr, t, at, curve, head, color, outline, dur=0.45, out=None):
    if t < at or (out is not None and t > out + 0.3):
        return
    k = ease((t - at) / dur)
    alpha = 1.0 if out is None or t <= out else 1 - ease((t - out) / 0.3)
    pts = bez(*curve)
    m = max(2, int(len(pts) * k))
    xs = [p[0] for p in pts] + [p[0] for p in head]; ys = [p[1] for p in pts] + [p[1] for p in head]
    x0, y0, x1, y1 = int(min(xs)) - 60, int(min(ys)) - 60, int(max(xs)) + 60, int(max(ys)) + 60
    S = 2
    lay = Image.new('RGBA', ((x1 - x0) * S, (y1 - y0) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    def tr(p): return ((p[0] - x0) * S, (p[1] - y0) * S)
    seg = [tr(p) for p in pts[:m]]
    showhead = k > 0.8
    hd = [tr(p) for p in head]
    for wdt, col in ((48, outline), (30, color)):
        d.line(seg, fill=col + (255,), width=wdt * S, joint='curve')
        for p in (seg[0], seg[-1]):
            r = wdt * S / 2; d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=col + (255,))
        if showhead:
            d.polygon(hd, fill=col + (255,))
            d.line(hd + [hd[0]], fill=col + (255,), width=(18 if wdt == 48 else 4) * S, joint='curve')
    lay = lay.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    if alpha < 1:
        lay.putalpha(lay.getchannel('A').point(lambda v: int(v * alpha)))
    _ac(fr, lay, x0, y0)

# ---------- слова и субтитры ----------
WORDS = [dict(w=x['w'], s=x['start'] + VO_AT, e=x['end'] + VO_AT) for x in json.load(open('content/vo/g-market-words.json', encoding='utf-8'))['words']]
KEYS = {'կամարի', 'զարդերը։', 'չկա։', 'համեմունքները', 'ձեռքով', 'վաճառվեց,', 'վերակառուցում', 'նամակ', 'բացվեցին…', 'սուպերմարկետ', 'տեղում', 'ոչ։', 'գնում'}
def disp(w):
    return w.rstrip('։,՝')

# планы: (начало, конец, вид)
PLANS = [(0.0, 3.034, 'P1'), (3.034, 9.46, 'C'), (9.46, 14.9, 'A'), (14.9, 22.66, 'C'), (22.66, 27.61, 'A'), (27.61, 31.53, 'C'), (31.53, 37.38, 'A')]
END = 37.38
def plan_at(t):
    for i, (a, b, k) in enumerate(PLANS):
        if a <= t < b:
            return i, a, b, k
    return len(PLANS) - 1, *PLANS[-1]

FS, LH, MAXW = 90, 128, 840
def build_chunks():
    chunks, cur = [], None
    for i, w in enumerate(WORDS):
        if w['s'] < 3.0 or w['s'] >= 34.0:      # вопрос-крючок целиком в плане 1; девиз — отдельным финалом
            continue
        pi = plan_at(w['s'])[0]
        newsent = cur is not None and cur['words'] and cur['words'][-1]['w'][-1] in '։…,՝'
        if cur is None or cur['plan'] != pi or newsent or len(cur['lines']) == 3 and _line_full(cur):
            cur = dict(plan=pi, lines=[[]], words=[]); chunks.append(cur)
        ln = cur['lines'][-1]
        wtest = ' '.join(disp(x['w']) for x in ln + [w])
        if ln and (len(ln) >= 3 or F(FS).getlength(wtest) + 60 > MAXW):
            if len(cur['lines']) == 3:
                cur = dict(plan=pi, lines=[[]], words=[]); chunks.append(cur)
            else:
                cur['lines'].append([])
            ln = cur['lines'][-1]
        ln.append(w); cur['words'].append(w)
    chunks = [c for c in chunks if c['words']]
    for c in chunks:
        c['lines'] = [l for l in c['lines'] if l]
    for j, c in enumerate(chunks):
        c['from'] = c['words'][0]['s'] - 0.08
    for j, c in enumerate(chunks):
        c['from'] = c['words'][0]['s'] - 0.08
        nxt = chunks[j + 1]['from'] if j + 1 < len(chunks) else 99
        pe = PLANS[c['plan']][1]
        c['to'] = min(nxt, pe, c['words'][-1]['e'] + 0.9)
    return chunks
def _line_full(c):
    ln = c['lines'][-1]
    return len(ln) >= 3
CHUNKS = build_chunks()

def draw_words(fr, lines, t, x0, y0, mode, size=FS, lh=LH, all_on=False, rot=0.0):
    """mode A: белый с тенью, ключ на жёлтой плашке тёмным; C: строки на тёмных плашках, ключ на терракоте белым; P: тушь на бумаге, ключ на терракоте"""
    f = F(size)
    lay = Image.new('RGBA', (W, len(lines) * lh + 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    shadow = Image.new('RGBA', lay.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(shadow)
    sp = f.getlength(' ')
    pad = 30 if mode == 'C' else 22
    def pb(y):      # плашка: хвосты букв (գ ց ը ղ պ до 1,33 размера) внутри, запас сверху и снизу на глаз ровный
        return y + int(0.13 * size), y + int(1.42 * size)
    # «կամարի»: строка не ближе 60 px к правому краю кадра
    xs0 = []
    for ln in lines:
        wl = sum(tlen(disp(w['w']), size) + (28 if w['w'] in KEYS else 0) for w in ln) + sp * (len(ln) - 1)
        xs0.append(min(x0, max(30, W - 60 - pad - wl)))
    xs0 = [min(xs0)] * len(xs0)      # все строки с одного левого края
    txt_ops = []
    for li, ln in enumerate(lines):
        y = 20 + li * lh
        x = x0 = xs0[li]
        vis = [w for w in ln if all_on or t >= w['s'] - 0.06]
        if mode == 'C' and vis:
            # тёмная плашка строки растёт со словами (ключ — на своей)
            xe = x0 + sum(tlen(disp(w['w']), size) + sp + (28 if w['w'] in KEYS else 0) for w in vis) - sp
            if vis[-1]['w'] in KEYS: xe -= 14
            if vis[0]['w'] in KEYS: xe -= 14
            d.rectangle((x0 - 30, pb(y)[0], xe + 30, pb(y)[1]), fill=PLATE + (255,))
        for w in ln:
            txt = disp(w['w']); tw = tlen(txt, size)
            if w['w'] in KEYS and x > x0:
                x += 14
            on = all_on or t >= w['s'] - 0.06
            if on:
                k = 1.0 if all_on else ease((t - (w['s'] - 0.06)) / 0.14)
                a = int(255 * k); dy = int(14 * (1 - k))
                key = w['w'] in KEYS
                if key:
                    pc = YEL if mode == 'A' else TER
                    tc = INK if mode == 'A' else (255, 255, 255)
                    py0, py1 = pb(y)
                    if mode == 'C': dy = 0      # красная ровно по тёмной: чёрного края не торчит
                    d.rounded_rectangle((x - pad, py0 + dy, x + tw + pad, py1 + dy), 14 if mode == 'A' else 0, fill=pc + (a,))
                    txt_ops.append((x, y + dy, txt, tc + (a,)))
                else:
                    tc = INK if mode == 'P' else (255, 255, 255)
                    if mode == 'A':
                        ttext(sd, (x, y + dy + 4), txt, size, (0, 0, 0, int(a * 0.8)))
                    txt_ops.append((x, y + dy, txt, tc + (a,)))
            x += tw + sp + (14 if w['w'] in KEYS else 0)
    for (tx, ty, txt, col) in txt_ops:      # текст поверх всех плашек: следующая строка не закрывает хвосты
        ttext(d, (tx, ty), txt, size, col)
    if mode == 'A':
        shadow = shadow.filter(ImageFilter.GaussianBlur(9))
        shadow.alpha_composite(shadow)
        lay = Image.alpha_composite(shadow, lay)
    if rot:
        lay = lay.rotate(rot, resample=Image.BICUBIC, expand=False)
    _ac(fr, lay, 0, int(y0 - 20))

def subs(fr, t, mode):
    for c in CHUNKS:
        if c['from'] <= t < c['to']:
            mw = max(sum(tlen(disp(w['w']), FS) for w in l) + F(FS).getlength(' ') * (len(l) - 1) for l in c['lines'])
            sz = min(FS, int(FS * 850 / mw))
            if mode == 'A':
                y0 = 1130 + (3 - len(c['lines'])) * LH
                draw_words(fr, c['lines'], t, 70, y0, 'A', size=sz)
            else:
                y0 = 1185 + (3 - len(c['lines'])) * LH // 2
                draw_words(fr, c['lines'], t, 90, y0, 'C', size=min(sz, int(FS * 830 / mw)), rot=2.0)
            return

# ---------- планы ----------
def frame(t):
    pi, a, b, kind = plan_at(t)
    lt = t - a
    if kind == 'P1':
        fr = paper_bg().convert('RGBA')
        # фото фасада карточкой 1000×780, заметный медленный наезд на арку с кадра 0
        z = 1.0 + 0.75 * (lt / 3.034) ** 1.15
        im = img('market_01_facade_2010.jpg')
        cw, ch, bd = 1000, 960, 22
        iw, ih = cw - 2 * bd, ch - 2 * bd
        s = max(iw / im.width, ih / im.height) * z
        ax, ay = 0.53 * im.width, 0.7 * im.height     # дверь под аркой
        ox = iw / 2 - ax * s + (0.5 - 0.5) * 0
        oy = ih * (0.62 - 0.1 * (z - 1)) - ay * s
        ox = min(0, max(iw - im.width * s, ox)); oy = min(0, max(ih - im.height * s, oy))
        ph = im.transform((iw, ih), Image.AFFINE, (1 / s, 0, -ox / s, 0, 1 / s, -oy / s), Image.BILINEAR)
        card = Image.new('RGBA', (cw, ch), PAPER + (255,)); card.paste(ph, (bd, bd))
        paste_card(fr, card, 540, 1030, 1.5)
        q = [w for w in WORDS if w['s'] < 3.0]
        lines = [q[0:3], q[3:6], q[6:]]
        for w in q:
            if w['w'] == 'կամարի':
                KEYS.add('կամարի')
        draw_words(fr, lines, t, 70, 140, 'P', size=92, lh=124, all_on=True)
        return fr
    if kind == 'A':
        if pi == 2:      # специи — 1:1 mock-A
            z = 1.0 + 0.07 * ease(lt / 5.4)
            fr = full_photo('market_04_spices_2010.jpg', 1980, 0.72, 0.6, z, anchor=(690, 935)).convert('RGBA')
            fr.alpha_composite(bottom_grad())
            icon_in(fr, t, 'pencil', 240, 450, 13.55, 14.45)
            arrow_in(fr, t, 13.85, ((250, 560), (260, 760), (420, 860), (560, 900)),
                     [(545, 815), (690, 935), (515, 985)], YEL, INK, out=14.5)
        elif pi == 4:    # эскалатор / супермаркет 2018
            z = 1.14 - 0.14 * ease(lt / 4.9)
            fr = full_photo('market_14_escalator_2018.jpg', 1920, 0.5, 0.5, z, anchor=(540, 800)).convert('RGBA')
            fr.alpha_composite(bottom_grad())
            icon_in(fr, t, 'basket', 890, 350, 26.0, 27.15)
        else:            # ночной фасад — вопрос и финал
            z = 1.0 + 0.08 * ease(lt / 5.8)
            fr = full_photo('market_23_facade_night_2020.jpg', 1920, 0.5, 0.5, z, anchor=(540, 900)).convert('RGBA')
            fr.alpha_composite(bottom_grad())
            if t >= 34.2:
                final(fr, t)
                return fr
        subs(fr, t, 'A')
        return fr
    # C — коллаж на бумаге
    fr = paper_bg().convert('RGBA')
    if pi == 1:
        card_in(fr, t, dict(name='market_01_facade_2010.jpg', w=820, h=640, left=-90, top=110, rot=-7, at=3.06, frm=(-900, -200), fy=0.45,
                            big=(920, 540, 740, -3), back_at=4.85))
        card_in(fr, t, dict(name='market_12_arch_2018.jpg', w=1040, h=800, left=110, top=440, rot=4, at=5.0, frm=(1000, 300), spin=14))
        card_in(fr, t, dict(name='market_06_hall_2009.jpg', w=960, h=740, left=-60, top=300, rot=-3, at=7.92, frm=(-1000, 500)))
    elif pi == 3:
        card_in(fr, t, dict(name='market_15_facade_crane_2014.jpg', w=820, h=640, left=-90, top=110, rot=-7, at=14.92, frm=(-900, -200)))
        card_in(fr, t, dict(name='market_06_hall_2009.jpg', w=1040, h=800, left=110, top=440, rot=4, at=15.2, frm=(1000, 300), spin=14, fx=0.6, fy=0.6))
        if t < 19.2:
            stamp_in(fr, t, 15.55, 560, 800, -9)
        icon_in(fr, t, 'key', 895, 345, 15.75, 18.35)
        if t >= 18.82:
            k = fly(t, 18.82)
            lc = letter_card(t, 18.82, 19.1, 2.2)
            paste_card(fr, lc, 500 + 0 * k, 820 + 1000 * (1 - k), 3 - 17 * (1 - k))
    elif pi == 5:
        card_in(fr, t, dict(name='market_11_facade_2023.jpg', w=840, h=640, left=-80, top=110, rot=-6, at=27.63, frm=(-900, -200)))
        card_in(fr, t, dict(name='market_04_spices_2010.jpg', w=840, h=700, left=160, top=430, rot=3, at=29.25, frm=(1000, 300), spin=14,
                            crop=(1100, 650, 1920, 1340), grey_at=30.6))
        arrow_in(fr, t, 29.6, ((900, 1320), (1010, 1180), (960, 1010), (830, 950)),
                 [(900, 880), (700, 900), (790, 1060)], TER, (255, 250, 240), out=30.55)
    subs(fr, t, 'C')
    return fr

def final(fr, t):
    k = ease((t - 34.2) / 0.3)
    f = F(150)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    y = 1000 + int(30 * (1 - k))
    t1, t2 = 'Չկա,', 'բայց կա'
    w1, w2 = tlen(t1, 150), tlen(t2, 150)
    d.rectangle((70 - 34, y + 20, 70 + w1 + 34, y + 213), fill=PLATE + (int(255 * k),))
    ttext(d, (70, y), t1, 150, (255, 255, 255, int(255 * k)))
    if t >= 34.85:
        k2 = ease((t - 34.85) / 0.25)
        y2 = y + 215 + int(20 * (1 - k2))
        d.rounded_rectangle((110 - 34, y2 + 20, 110 + w2 + 34, y2 + 213), 18, fill=YEL + (int(255 * k2),))
        d.text((110, y2), t2, font=f, fill=INK + (int(255 * k2),))
    if t >= 35.6:
        k3 = ease((t - 35.6) / 0.3)
        y3 = 1480      # ×1,6 к v5a (66 -> 106)
        w3 = FL(106).getlength('chka.am')
        d.rectangle((110 - 35, y3 - 10, 110 + w3 + 35, y3 + 147), fill=PLATE + (int(255 * k3),))
        d.text((110, y3 + 6), 'chka.am', font=FL(106), fill=(255, 255, 255, int(255 * k3)))
    fr.alpha_composite(lay)

def render(i_fps):
    i, fps = i_fps
    t = min(i / fps, END - 1e-3)
    # тряска кадра на ударе печати
    fr = frame(t)
    if 15.55 <= t < 15.75:
        a = 9 * (1 - (t - 15.55) / 0.2)
        fr = fr.transform((W, H), Image.AFFINE, (1, 0, a * math.sin(t * 90), 0, 1, a * math.cos(t * 70)), Image.BILINEAR)
    return fr.convert('RGB').tobytes()

if __name__ == '__main__':
    fps = 30
    if '--frames' in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index('--frames') + 1].split(',')]
        out = sys.argv[sys.argv.index('--out') + 1]
        os.makedirs(out, exist_ok=True)
        for t in ts:
            Image.frombytes('RGB', (W, H), render((t, 1))).save(f'{out}/f_{t:05.2f}.jpg', quality=88)
        sys.exit(0)
    n = int(END * fps)
    dst = sys.argv[1] if len(sys.argv) > 1 else 'report/market/v5/build/video.mp4'
    ff = subprocess.Popen([__import__('os').path.abspath('_bin/ffmpeg'), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', dst], stdin=subprocess.PIPE)
    with Pool(8) as p:
        for j, b in enumerate(p.imap(render, [(i, fps) for i in range(n)], chunksize=6)):
            ff.stdin.write(b)
            if j % 150 == 0:
                print('frame', j, '/', n, flush=True)
    ff.stdin.close(); ff.wait()
    print('done', dst)
