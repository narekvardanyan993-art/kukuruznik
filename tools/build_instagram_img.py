#!/usr/bin/env python3
"""Картинки 1080x1350 для первых музейных постов Instagram (content/instagram/posts.md).
Только кадрирование/вписывание готовых рисунков и фото; ничего не рисуется."""
import os
from PIL import Image, ImageFilter, ImageEnhance
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(R, 'content/instagram/img')
W, H = 1080, 1350
PAPER = (233, 222, 197)

def load(p): return Image.open(os.path.join(R, p)).convert('RGB')

def cover(im, cy=0.5, cx=0.5):
    """4:5 кадр без полей; cy/cx — где центр кадрирования (доля)."""
    iw, ih = im.size
    if iw / ih > W / H: ch, cw = ih, round(ih * W / H)
    else: cw, ch = iw, round(iw * H / W)
    x = min(max(round(iw * cx - cw / 2), 0), iw - cw)
    y = min(max(round(ih * cy - ch / 2), 0), ih - ch)
    return im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)

def matted(im, margin=90, top=None):
    """Вписать целиком на бумажный фон с рамкой."""
    c = Image.new('RGB', (W, H), PAPER)
    box_w, box_h = W - 2 * margin, H - 2 * margin
    s = min(box_w / im.width, box_h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (W - im.width) // 2, (H - im.height) // 2
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh.paste((60, 40, 20, 90), (x + 6, y + 10, x + im.width + 6, y + im.height + 10))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    c.paste(sh, (0, 0), sh)
    c.paste(im, (x, y))
    return c

def save(im, name):
    im.save(os.path.join(OUT, name), quality=92, optimize=True)
    print(name)

os.makedirs(OUT, exist_ok=True)
# пост 1 — знакомство
save(cover(load('tests/pogos-petros/frames/pogos_b.webp'), cy=0.62), 'post1_intro.jpg')
# пост 2 — Кукурузник (карусель)
save(cover(load('kukuruznik/gallery/hillview.webp'), cy=0.5), 'post2_kuk_1.jpg')
save(cover(load('kukuruznik/gallery/facade.webp'), cx=0.6), 'post2_kuk_2.jpg')
save(cover(load('kukuruznik/gallery/bar.webp')), 'post2_kuk_3.jpg')
save(cover(load('kukuruznik/gallery/entrance-1999.webp'), cy=0.45), 'post2_kuk_4.jpg')
# пост 3 — Погос-Петрос: день / закат / ночь / снег
def snow_frame():
    # pogos_b_snow.webp — маска снега, не картинка: смешиваем её с дневным рисунком (как делает движок, упрощённо)
    d = load('tests/pogos-petros/frames/pogos_b.webp')
    m = load('tests/pogos-petros/frames/pogos_b_snow.webp').convert('L')
    c = ImageEnhance.Color(d).enhance(0.55)
    c = Image.blend(c, Image.new('RGB', d.size, (150, 175, 215)), 0.22)
    return Image.composite(Image.new('RGB', d.size, (244, 247, 252)), c, m.point(lambda v: int(v * 0.92)))

for i, (n, t) in enumerate([('pogos_b', 'day'), ('pogos_b_sunset', 'sunset'), ('pogos_b_night', 'night'), (None, 'snow')], 1):
    im = load(f'tests/pogos-petros/frames/{n}.webp') if n else snow_frame()
    save(cover(im, cy=0.62), f'post3_pogos_{i}_{t}.jpg')
