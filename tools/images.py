# -*- coding: utf-8 -*-
"""Картинки для сайта Չկա: берёт исходники и делает лёгкие версии для телефона.

   Первый экран главной:
     assets/source/hero-photo.jpg   архивное фото (квадрат)
     assets/source/hero-sketch.jpg  карандашный рисунок — ТОТ ЖЕ кадр, та же рамка
   -> assets/hero-photo-720.webp, -1080.webp, -1080.jpg (и то же для sketch)

   Карточка здания:
     <папка здания>/card-source.jpg (или .png)
   -> <папка здания>/card.webp (ширина 480)

   Листы стопки главной (портрет 4:5, здание целиком, 480×600):
     python3 tools/images.py --sheets   -> assets/hub-sheets/<slug>.webp (вырезка из полного кадра, ничего не дорисовывается)

   Карточки главной «до и после» и набросок строящегося здания (07.12):
     python3 tools/images.py --hub-cards  -> assets/hub-cards/<slug>-draw|photo.webp, assets/hub-wip/<slug>-ink|under.webp
     python3 tools/images.py --hub-cards <slug>  -> только пара этого здания (остальные файлы не пересобираются)
     python3 tools/images.py --og-card <slug>    -> tests/<slug>/og.jpg (1200×630) и card.webp (480×480): обрезка рисунка (OG_CARD)

   Запуск:  python3 tools/images.py
"""
import os, sys
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = ('.jpg', '.jpeg', '.png', '.webp')


def find(base):
    for e in EXT:
        if os.path.exists(base + e):
            return base + e
    return None


def square(img):
    s = min(img.size)
    return ImageOps.fit(img, (s, s), Image.LANCZOS)


def hero(name):
    src = find(os.path.join(HERE, 'assets', 'source', name))
    if not src:
        return
    img = square(ImageOps.exif_transpose(Image.open(src)).convert('RGB'))
    out = os.path.join(HERE, 'assets', name)
    for w in (720, 1080):
        img.resize((w, w), Image.LANCZOS).save('%s-%d.webp' % (out, w), 'WEBP', quality=72, method=6)
    img.resize((1080, 1080), Image.LANCZOS).save(out + '-1080.jpg', 'JPEG', quality=76, optimize=True, progressive=True)
    print('первый экран  <- %s' % os.path.relpath(src, HERE))


def cards():
    for d in sorted(os.listdir(HERE)):
        src = find(os.path.join(HERE, d, 'card-source'))
        if not src:
            continue
        img = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
        w = 480
        h = round(img.height * w / img.width)
        img.resize((w, h), Image.LANCZOS).save(os.path.join(HERE, d, 'card.webp'), 'WEBP', quality=74, method=6)
        print('карточка  %s/card.webp  (%dx%d — впиши эти числа в карточку)' % (d, w, h))


# slug -> (исходник, верх вырезки в пикселях исходника; ширина вырезки = ширина исходника, высота = ширина × 5/4)
SHEETS = {
    'pogos-petros': ('tests/pogos-petros/frames/pogos_a.webp', 250),
    'lenin': ('tests/lenin/frames/lenin_1.webp', 250),
    'kukuruznik': ('assets/compare-kuk-drawing-1080.jpg', 0),
}


def sheets():
    """Листы стопки главной: вырезка 4:5 из полного кадра дня (здание видно целиком, не обрезано снизу)."""
    out = os.path.join(HERE, 'assets', 'hub-sheets')
    os.makedirs(out, exist_ok=True)
    for slug, (rel, y0) in sorted(SHEETS.items()):
        img = Image.open(os.path.join(HERE, rel)).convert('RGB')
        h = round(img.width * 5 / 4)
        img = img.crop((0, y0, img.width, min(img.height, y0 + h)))
        img.resize((480, 600), Image.LANCZOS).save(os.path.join(out, slug + '.webp'), 'WEBP', quality=76, method=6)
        print('лист  assets/hub-sheets/%s.webp  <- %s (y0=%d)' % (slug, rel, y0))


def galleries(dirs=None):
    """Галерея архивных фото на странице здания — необязательный блок.

       Кладёшь снимки в <папка здания>/gallery-source/что-угодно.jpg —
       имя файла станет и именем в gallery/, и его нужно будет
       подставить в data-full/src на странице (см. docs/NOVOE-ZDANIE.md).
       dirs — папки зданий (по умолчанию все папки верхнего уровня); тестовое здание:
       python3 tools/images.py --gallery tests/lenin   (только его галерея, остальное не трогается)
    """
    for d in (dirs if dirs is not None else sorted(os.listdir(HERE))):
        src_dir = os.path.join(HERE, d, 'gallery-source')
        if not os.path.isdir(src_dir):
            continue
        out_dir = os.path.join(HERE, d, 'gallery')
        os.makedirs(out_dir, exist_ok=True)
        for fname in sorted(os.listdir(src_dir)):
            base, ext = os.path.splitext(fname)
            if ext.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
                continue
            img = ImageOps.exif_transpose(Image.open(os.path.join(src_dir, fname))).convert('RGB')
            w, h = img.size
            full_w = min(1200, w)
            full = img.resize((full_w, round(h * full_w / w)), Image.LANCZOS)
            full.save(os.path.join(out_dir, base + '.webp'), 'WEBP', quality=76, method=6)
            s = min(w, h)
            thumb = ImageOps.fit(img, (s, s), Image.LANCZOS).resize((480, 480), Image.LANCZOS)
            thumb.save(os.path.join(out_dir, base + '-thumb.webp'), 'WEBP', quality=72, method=6)
            print('галерея  %s/gallery/%s.webp + %s-thumb.webp' % (d, base, base))


# 07.12 (волна 1): карточки главной «до и после» — архивное фото и наш рисунок ОДНОЙ рамкой 4:5 (600×750). Ничего не дорисовывается:
# фото кладётся на кадр по его fit из building.e2.json (effects.original.photo.fit — та же привязка, что у «Оригинала»), либо кадрируется
# по своему центру (у Ленина свободного снимка того же ракурса нет — фото 1940-х, PD-Armenia). Кукурузник — готовая пара compare-kuk.
# slug -> (рисунок, фото, режим, параметры)
HUB_PAIRS = {
    'pogos-petros': ('tests/pogos-petros/frames/pogos_a.webp', 'tests/pogos-petros/frames/pogos_a_orig.webp', 'fit', (0.1333, 0.089, 1.05, 0.8595)),
    'lenin': ('tests/lenin/frames/lenin_1.webp', 'tests/lenin/gallery/lenin-1940s.webp', 'center', ((0.62, 0.42), (0.42, 0.45))),
    'kukuruznik': ('assets/compare-kuk-drawing-1080.jpg', 'assets/compare-kuk-photo-1080.jpg', 'same', None),
    # 23.12: рисунок — исходник кадра a (шаг intake, journal.json): в nikolay_a.webp у правой главы заплатки слоя (отчёт nik-live-1223);
    # фото — открытка 1906 (Ф2, pastvu 1370700) по своему центру: её fit на кадре покрывает только верх кадра
    'surb-nikolay': ('work/surb-nikolay/day/a.jpeg', 'tests/surb-nikolay/frames/nikolay_a_orig.webp', 'center', ((0.5, 0.5), (0.51, 0.5))),
}
HUB_W, HUB_H = 600, 750


def _crop45(img, cx, cy, scale=1.0):
    """Окно 4:5 вокруг точки (cx, cy в долях), максимально большое (scale < 1 — ближе), в пределах картинки."""
    w, h = img.size
    cw = min(w, h * 4 / 5) * scale
    ch = cw * 5 / 4
    x0 = min(max(0, cx * w - cw / 2), w - cw)
    y0 = min(max(0, cy * h - ch / 2), h - ch)
    return img.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((HUB_W, HUB_H), Image.LANCZOS)


def hub_cards(only=None):
    out = os.path.join(HERE, 'assets', 'hub-cards')
    os.makedirs(out, exist_ok=True)
    for slug, (dr, ph, mode, par) in sorted(HUB_PAIRS.items()):
        if only and slug != only:
            continue
        d = Image.open(os.path.join(HERE, dr)).convert('RGB')
        f = ImageOps.exif_transpose(Image.open(os.path.join(HERE, ph))).convert('RGB')
        if mode == 'same':
            a, b = d.resize((HUB_W, HUB_H), Image.LANCZOS), f.resize((HUB_W, HUB_H), Image.LANCZOS)
        elif mode == 'fit':   # фото на холсте кадра по fit; окно — где есть и фото, и рисунок
            fx, fy, fw, fh = par
            W, H = d.size
            rx, ry, rw, rh = fx * W, fy * H, fw * W, fh * H
            x0, x1 = max(0, rx), min(W, rx + rw)
            y0, y1 = max(0, ry), min(H, ry + rh)
            cw = min(x1 - x0, (y1 - y0) * 4 / 5); ch = cw * 5 / 4
            cx0 = x0 + (x1 - x0 - cw) / 2; cy0 = y0 + (y1 - y0 - ch) * 0.35
            box = (cx0, cy0, cx0 + cw, cy0 + ch)
            a = d.crop(tuple(round(v) for v in box)).resize((HUB_W, HUB_H), Image.LANCZOS)
            sx, sy = f.width / rw, f.height / rh   # тот же прямоугольник в пикселях фото
            pb = ((box[0] - rx) * sx, (box[1] - ry) * sy, (box[2] - rx) * sx, (box[3] - ry) * sy)
            b = f.crop(tuple(round(v) for v in pb)).resize((HUB_W, HUB_H), Image.LANCZOS)
        else:
            (dx, dy), (px, py) = par
            a, b = _crop45(d, dx, dy), _crop45(f, px, py)
        a.save(os.path.join(out, slug + '-draw.webp'), 'WEBP', quality=78, method=6)
        b.save(os.path.join(out, slug + '-photo.webp'), 'WEBP', quality=78, method=6)
        print('карточка  assets/hub-cards/%s-draw.webp + -photo.webp  (%s)' % (slug, mode))


# 07.12: строящееся здание на главной — карандашный набросок ИЗ ГОТОВОГО рисунка (обработка, ничего не рисуется):
# серый → «осветление основы» (карандашные линии) → тон графита на бумаге; второй слой — только контур (подмалёвок).
HUB_WIP = {'surb-nikolay': ('work/surb-nikolay/day/a.jpeg', (150, 420, 1530, 2145))}


def hub_wip():
    from PIL import ImageFilter, ImageChops
    out = os.path.join(HERE, 'assets', 'hub-wip')
    os.makedirs(out, exist_ok=True)
    for slug, (rel, box) in HUB_WIP.items():
        src = os.path.join(HERE, rel)
        if not os.path.isfile(src):
            print('нет исходника %s — пропуск' % rel); continue
        g = ImageOps.grayscale(Image.open(src).convert('RGB').crop(box)).resize((HUB_W, HUB_H), Image.LANCZOS)
        inv = ImageOps.invert(g).filter(ImageFilter.GaussianBlur(9))
        # color dodge: g / (1 - blur)
        import numpy as np
        G = np.asarray(g, dtype=np.float32) / 255; B = np.asarray(inv, dtype=np.float32) / 255
        dodge = np.clip(G / np.maximum(1e-3, 1 - B), 0, 1)
        line = np.clip((dodge - 0.55) / 0.45, 0, 1) ** 1.6          # 1 = бумага, 0 = штрих
        tone = np.clip(G * 1.15, 0, 1)
        full = np.clip(line * (0.82 + 0.18 * tone), 0, 1)           # штрих + лёгкая тень тона
        under = np.clip(1 - (1 - line) * 0.2, 0, 1)                 # подмалёвок: тот же штрих, бледно (20 %)
        paper, ink = np.array([246, 240, 228.]), np.array([52, 48, 46.])
        for name, v in (('ink', full), ('under', under)):
            rgb = (ink + (paper - ink) * v[..., None]).astype('uint8')
            Image.fromarray(rgb).save(os.path.join(out, '%s-%s.webp' % (slug, name)), 'WEBP', quality=80, method=6)
        print('набросок  assets/hub-wip/%s-ink.webp + -under.webp  <- %s' % (slug, rel))


# 23.12: превью для соцсетей og.jpg (1200×630, JPEG) и картинка карточки card.webp (480×480) живого здания — только обрезка готового
# рисунка и размер, ничего не дорисовывается. slug -> (рисунок, рамка og (x0, y0, x1, y1) в px рисунка, рамка card, папка здания)
OG_CARD = {
    # исходник кадра a (шаг intake) — 1536×2752; в nikolay_a.webp у правой главы заплатки слоя (отчёт nik-live-1223)
    'surb-nikolay': ('work/surb-nikolay/day/a.jpeg', (0, 470, 1536, 1276), (0, 470, 1536, 2006), 'tests/surb-nikolay'),
}


def og_card(slug):
    src, og_box, card_box, dst = OG_CARD[slug]
    img = Image.open(os.path.join(HERE, src)).convert('RGB')
    for box, size, name in ((og_box, (1200, 630), 'og.jpg'), (card_box, (480, 480), 'card.webp')):
        w, h = box[2] - box[0], box[3] - box[1]
        if abs(w / h - size[0] / size[1]) > 0.01:
            raise SystemExit('рамка %s для %s — %d×%d, не в пропорции %d×%d' % (box, name, w, h, size[0], size[1]))
        im = img.crop(box).resize(size, Image.LANCZOS)
        f = os.path.join(HERE, dst, name)
        if name.endswith('.jpg'):
            im.save(f, 'JPEG', quality=84, optimize=True, progressive=True)
        else:
            im.save(f, 'WEBP', quality=74, method=6)
        print('%s/%s  %d×%d  <- %s %s' % (dst, name, size[0], size[1], src, box))


if len(sys.argv) == 3 and sys.argv[1] == '--og-card':
    og_card(sys.argv[2])
elif len(sys.argv) == 3 and sys.argv[1] == '--hub-cards':
    hub_cards(sys.argv[2])
elif len(sys.argv) == 2 and sys.argv[1] == '--sheets':
    sheets()
elif len(sys.argv) == 2 and sys.argv[1] == '--hub-cards':
    hub_cards()
    hub_wip()
elif len(sys.argv) == 3 and sys.argv[1] == '--gallery':
    galleries([sys.argv[2].rstrip('/')])
else:
    hero('hero-photo')
    hero('hero-sketch')
    cards()
    galleries()
