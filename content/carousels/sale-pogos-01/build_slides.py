#!/usr/bin/env python3
"""sale-pogos-01: слайды продающей карусели «надпись» (Погос-Петрос), 1080×1920.
Только раскладка готовых картинок сайта + текст, рамки, тени, метки мест (как «Выбрать» на витрине).
Фигуры и надписи на рисунках не дорисовываются.
Запуск из корня репозитория: python3 content/carousels/sale-pogos-01/build_slides.py
Шрифт: Noto Serif (армянский и латинский подмножества из e2/lib/fonts, woff2 → ttf через fontTools+brotli).
Безопасная зона TikTok: текст внутри x 80..960, y 160..1430."""
import json, os, sys, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from fontTools.ttLib import TTFont

ROOT = os.getcwd()
OUT = os.path.join(ROOT, 'content/carousels/sale-pogos-01')
FDIR = os.environ.get('CHKA_FONT_TMP', os.path.expanduser('~/fonttmp'))
W, H = 1080, 1920
CX = 520                      # центр безопасной зоны (x 80..960)
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 80, 960, 160, 1430

BG = (241, 230, 207); SURF = (251, 246, 234); INK = (42, 36, 32); ACC = (138, 44, 51)
INDIGO = (45, 63, 94); FAINT = (91, 78, 67)

# ---------- шрифты ----------
def ensure_fonts():
    os.makedirs(FDIR, exist_ok=True)
    for src, dst in [('NotoSerifArmenian-armenian', 'NotoSerifArmenian'), ('NotoSerif-latin', 'NotoSerif-latin')]:
        p = os.path.join(FDIR, dst + '.ttf')
        if not os.path.exists(p):
            f = TTFont(os.path.join(ROOT, 'e2/lib/fonts', src + '.woff2')); f.flavor = None; f.save(p)
ensure_fonts()
_cache = {}
def font(kind, size, wght):
    k = (kind, size, wght)
    if k not in _cache:
        f = ImageFont.truetype(os.path.join(FDIR, ('NotoSerifArmenian' if kind == 'hy' else 'NotoSerif-latin') + '.ttf'), size)
        f.set_variation_by_axes([wght]); _cache[k] = f
    return _cache[k]
_cm = {k: set(TTFont(os.path.join(FDIR, n + '.ttf')).getBestCmap()) for k, n in [('hy', 'NotoSerifArmenian'), ('la', 'NotoSerif-latin')]}
def kind_of(ch):
    if 0x530 <= ord(ch) <= 0x58F: return 'hy'
    if ord(ch) in _cm['la']: return 'la'
    if ord(ch) in _cm['hy']: return 'hy'
    return 'la'
def runs(s):
    out = []
    for ch in s:
        k = kind_of(ch)
        if ch in ' ' and out: k = out[-1][0]
        if out and out[-1][0] == k: out[-1][1] += ch
        else: out.append([k, ch])
    return out
def tw(s, size, wght):
    return sum(font(k, size, wght).getlength(t) for k, t in runs(s))
def draw_line(d, x, y, s, size, wght, fill):
    """y — верх строки; x — левый край."""
    for k, t in runs(s):
        f = font(k, size, wght)
        d.text((x, y), t, font=f, fill=fill, anchor='la')
        x += f.getlength(t)
def wrap(s, size, wght, maxw):
    words, lines, cur = s.split(' '), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if tw(t, size, wght) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines
def block(d, s, y, size, wght=500, fill=INK, maxw=SAFE_R - SAFE_L, lh=1.28, cx=CX, align='c'):
    """Рисует абзац, возвращает y под ним."""
    for line in (wrap(s, size, wght, maxw) if '\n' not in s else s.split('\n')):
        w = tw(line, size, wght)
        x = cx - w / 2 if align == 'c' else SAFE_L
        draw_line(d, x, y, line, size, wght, fill)
        assert x >= SAFE_L - 4 and x + w <= SAFE_R + 4, ('вне безопасной зоны по x', line, x, x + w)
        y += int(size * lh)
    assert y - int(size * (lh - 1)) <= SAFE_B + 2, ('вне безопасной зоны по y', s, y)
    return y

# ---------- фон, карточки ----------
def paper(seed):
    rnd = random.Random(seed)
    base = Image.new('RGB', (W, H), BG)
    noise = Image.effect_noise((W, H), 14).convert('L')
    noise = ImageChops.multiply(noise, Image.new('L', (W, H), 255))
    base = Image.blend(base, Image.merge('RGB', [noise] * 3), 0.05)
    # виньетка
    vg = Image.new('L', (W, H), 0); vd = ImageDraw.Draw(vg)
    vd.ellipse((-260, -200, W + 260, H + 200), fill=255)
    vg = vg.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new('RGB', (W, H), (205, 186, 150))
    base = Image.composite(base, dark, vg)
    d = ImageDraw.Draw(base)
    # полоса как на сайте: бордо / бумага / индиго
    x = 0
    pat = [(ACC, 14), (SURF, 7), (INDIGO, 14), (SURF, 7)]
    while x < W:
        for c, wd in pat:
            d.rectangle((x, 0, x + wd, 14), fill=c); x += wd
    return base

def shadow(img, box_xy, size, blur=26, off=(0, 18), alpha=95):
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    x, y = box_xy; w, h = size
    ImageDraw.Draw(sh).rectangle((x + off[0], y + off[1], x + w + off[0], y + h + off[1]), fill=(40, 28, 18, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    img.paste(sh, (0, 0), sh)

def corner(d, x, y, dx, dy, ln=34, wd=5):
    d.line((x, y + dy * ln, x, y, x + dx * ln, y), fill=ACC, width=wd, joint='curve')

def card(base, im, cx, top, width, crop=None, pad=14, rot=0.0, corners=True):
    """Рисунок в рамке-карточке с тенью; возвращает (низ, left, top, scale, pic_left, pic_top)."""
    if crop: im = im.crop(crop)
    sc = width / im.width
    pic = im.resize((width, round(im.height * sc)), Image.LANCZOS).convert('RGB')
    cw, ch = pic.width + 2 * pad, pic.height + 2 * pad
    c = Image.new('RGB', (cw, ch), SURF)
    c.paste(pic, (pad, pad))
    ImageDraw.Draw(c).rectangle((0, 0, cw - 1, ch - 1), outline=(214, 198, 168), width=2)
    left = round(cx - cw / 2)
    if rot:
        lay = Image.new('RGBA', (cw + 120, ch + 120), (0, 0, 0, 0))
        sh = Image.new('RGBA', lay.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle((60, 78, 60 + cw, 78 + ch), fill=(40, 28, 18, 95))
        sh = sh.filter(ImageFilter.GaussianBlur(24)); lay.alpha_composite(sh)
        lay.paste(c, (60, 60)); lay = lay.rotate(rot, resample=Image.BICUBIC, expand=False)
        base.paste(lay, (left - 60, top - 60), lay)
    else:
        shadow(base, (left, top), (cw, ch))
        base.paste(c, (left, top))
    d = ImageDraw.Draw(base)
    if corners:
        o = 10
        corner(d, left - o, top - o, 1, 1); corner(d, left + cw + o, top - o, -1, 1)
        corner(d, left - o, top + ch + o, 1, -1); corner(d, left + cw + o, top + ch + o, -1, -1)
    return top + ch, left, top, sc, left + pad, top + pad

def pill(base, x, y, text, size=34, fill=ACC, ink=SURF):
    d = ImageDraw.Draw(base)
    w = int(tw(text, size, 700)) + 44; h = size + 24
    d.rounded_rectangle((x, y, x + w, y + h), radius=4, fill=fill)
    draw_line(d, x + 22, y + 9, text, size, 700, ink)
    return w, h

def kicker(base, text='Չկա · թանգարան', y=168):
    d = ImageDraw.Draw(base)
    block(d, text, y, 32, 600, ACC)

def pin(base, x, y, r=15):
    d = ImageDraw.Draw(base)
    d.ellipse((x - r - 5, y - r - 5, x + r + 5, y + r + 5), fill=(251, 246, 234))
    d.ellipse((x - r, y - r, x + r, y + r), fill=ACC)
    d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=SURF)

def A(p): return Image.open(os.path.join(ROOT, 'assets', p)).convert('RGB')

# ---------- слайды ----------
# каждая функция sN(dy, save): dy — сдвиг блока под кикером; возвращает низ контента.
def finish(b, name, save):
    if save: b.convert('RGB').save(os.path.join(OUT, name), quality=93, subsampling=0)

def s1(dy=0, save=True):
    b = paper(1); d = ImageDraw.Draw(b)
    kicker(b)
    parts = [('A', ACC), (' + ', INK), ('L', ACC)]
    size = 300; wg = 800
    total = sum(tw(t, size, wg) for t, _ in parts)
    x = CX - total / 2; y = 200 + dy
    for t, col in parts:
        draw_line(d, x, y, t, size, wg, col); x += tw(t, size, wg)
    y = block(d, 'Քո ու նրա տառերը՝ հին Երևանի նկարում', y + 380, 62, 700, INK, lh=1.22)
    bottom, *_ = card(b, A('spots/frame-a.webp'), CX, y + 40, 740, crop=(0, 230, 1000, 1000), rot=-1.1)
    finish(b, '01.jpg', save); return bottom

def s2(dy=0, save=True):
    b = paper(2); d = ImageDraw.Draw(b)
    kicker(b)
    y = block(d, 'Անուն քարի վրա', 235 + dy, 96, 800, INK)
    bottom, left, top, sc, pl, pt = card(b, A('spots/ex-b1-1.webp'), CX, y + 60, 860, crop=(0, 100, 640, 560), rot=0.0)
    sb, bl, bt, *_ = card(b, A('spots/ex-b1-0.webp'), left + 180, top - 20, 380, crop=(0, 120, 640, 520), rot=-3.0, pad=10, corners=False)
    pill(b, bl + 8, bt + 8, 'Առաջ', 34, INDIGO)
    pill(b, pl + 860 - 190, pt + round(860 * 460 / 640) - 74, 'Հետո', 38, ACC)
    d = ImageDraw.Draw(b)
    y = block(d, 'Ասես հին Երևանի մարդիկ դա վաղուց են փորագրել', max(bottom, sb) + 70, 60, 600, INK, lh=1.28)
    finish(b, '02.jpg', save); return y

def s3(dy=0, save=True):
    b = paper(3); d = ImageDraw.Draw(b)
    kicker(b)
    y = block(d, 'Կամ՝ երկու տառ', 235 + dy, 96, 800, INK)
    bottom, left, top, sc, pl, pt = card(b, A('spots/ex-c1-1.webp'), CX, y + 50, 740, crop=(0, 0, 640, 640), rot=1.0)
    pill(b, left + 26, top + 26, 'Երկու տառ ծառի վրա', 34, ACC)
    d = ImageDraw.Draw(b)
    y = block(d, 'Ցույց տուր նրան՝ «տե՛ս, իմ անունը այնտեղ է»', bottom + 56, 60, 700, INK, lh=1.25)
    finish(b, '03.jpg', save); return y

def s4(dy=0, save=True):
    b = paper(4); d = ImageDraw.Draw(b)
    kicker(b)
    y = block(d, 'Ընդամենը 8 տեղ', 225 + dy, 92, 800, INK)
    y = block(d, 'Պատ, ծառ, շատրվան՝ ընտրիր քեզ համար', y + 6, 40, 500, FAINT)
    spots = json.load(open(os.path.join(ROOT, 'assets/spots/spots.json')))['spots']
    tw_, gap = 370, 24
    gx0 = CX - tw_ - gap // 2
    th = round(1094 * tw_ / 1000) + 24
    gy0 = y + 36
    n = 0
    for i, fid in enumerate(['A', 'B', 'C', 'F']):
        cxx = gx0 + (i % 2) * (tw_ + gap + 24) + tw_ // 2 + 12
        top = gy0 + (i // 2) * (th + gap)
        _, left, tp, sc, pl, pt = card(b, A(f'spots/frame-{fid.lower()}.webp'), cxx, top, tw_, corners=False, pad=12)
        for s in [s for s in spots if s['frame'] == fid]:
            pin(b, round(pl + s['x'] / 100 * tw_), round(pt + s['y'] / 100 * round(1094 * tw_ / 1000)), 16)
            n += 1
    assert n == 8, n
    finish(b, '04.jpg', save); return gy0 + 2 * th + gap

def s5(dy=0, save=True):
    b = paper(5); d = ImageDraw.Draw(b)
    kicker(b)
    y = block(d, 'Ինչպես ստանալ', 235 + dy, 96, 800, INK)
    steps = [('1', 'Բացիր chka.am-ը, ընտրիր տեղը նկարում'),
             ('2', 'Գրիր անուն կամ երկու տառ'),
             ('3', 'Վճարիր քարտով')]
    y += 56
    for num, t in steps:
        lines = wrap(t, 52, 600, 640)
        lh_ = 66
        hh = max(150, len(lines) * lh_ + 40)
        d.rounded_rectangle((SAFE_L, y, SAFE_R, y + hh), radius=4, fill=SURF, outline=(214, 198, 168), width=2)
        d.ellipse((SAFE_L + 24, y + hh / 2 - 44, SAFE_L + 112, y + hh / 2 + 44), fill=ACC)
        draw_line(d, SAFE_L + 68 - tw(num, 54, 800) / 2, y + hh / 2 - 36, num, 54, 800, SURF)
        yy = y + (hh - len(lines) * lh_) / 2 + 4
        for ln in lines:
            draw_line(d, SAFE_L + 144, yy, ln, 52, 600, INK); yy += lh_
        y += hh + 26
    y += 30
    y = block(d, '$15 · մինչև 7 օր', y, 110, 800, ACC)
    y = block(d, 'Անձնական հղումը կգա էլ. փոստով', y + 12, 46, 600, INK)
    y = block(d, 'Եթե դուր չգա՝ անվճար կվերանկարենք', y + 14, 40, 500, FAINT)
    finish(b, '05.jpg', save); return y

def s6(dy=0, save=True):
    b = paper(6); d = ImageDraw.Draw(b)
    bottom, *_ = card(b, A('spots/frame-f.webp'), CX, 190 + dy, 760, crop=(0, 40, 1000, 940), rot=-0.8)
    y = bottom + 80
    y = block(d, 'Չկա, բայց կա', y, 120, 800, INK)
    y = block(d, 'chka.am', y + 10, 110, 800, ACC)
    y = block(d, 'Քո անունը թանգարանում՝ ընդմիշտ', y + 10, 44, 600, INK)
    finish(b, '06.jpg', save); return y

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f in (s1, s2, s3, s4, s5, s6):
        try:
            b0 = f(0, False)
        except AssertionError:
            b0 = SAFE_B
        dy = max(0, int((SAFE_B - 6 - b0) / 2)) if f is not s6 else max(0, int((SAFE_B - 6 - b0) / 2) - 20)
        print(f.__name__, 'низ', b0, 'сдвиг', dy, '→', f(dy, True))
