#!/usr/bin/env python3
"""Обложка вида «загадка» (29.11, zagadka-01; Нарек 28.11 23:00: «обложки тоже разные, сетка канала не однообразна»).

Не как у прошлых роликов (бумага в клетку + карточка −1,2° + вопрос тушью — tools/build_video.py make_cover):
тёмный лист туши, сегодняшнее фото места высокой карточкой с наклоном вправо, поверх места — большая «?» цветом акцента,
вопрос светлыми буквами сверху, снизу бирка «Հանելուկ · պատասխանը՝ վաղը». Ответ (что стояло) на обложке не показывается.
Фото не перерисовывается — только режется и масштабируется; «?» и бирка — типографика ролика (CLAUDE.md §4, «Ролики»).

    python3 content/remotion/cover_riddle.py content/scenes/<имя>.json  →  content/out/<имя>-cover.jpg (1080×1920, JPEG)
Поля сцены: meta.hook_text (вопрос), meta.cover_src (фото), meta.cover_crop [x0, y0, x1, y1] в долях (необязательно),
meta.cover_mark [x, y] — где «?» в долях карточки (по умолчанию 0.5, 0.42), meta.cover_tag — текст бирки.
Затем ролик собирается с этой обложкой первым кадром: build.mjs … --cover content/out/<имя>-cover.jpg --cover-hold 0.3.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import build_video as bv  # noqa: E402  (шрифты и армянская раскладка — те же, что у обычной обложки)

W, H = bv.COVER_W, bv.COVER_H
INK_BG = (40, 33, 29)
PAPER_TXT = (243, 234, 216)
ACCENT = (163, 38, 46)


def make(scene_path):
    from PIL import Image, ImageDraw, ImageFilter
    S = json.loads(Path(scene_path).read_text(encoding='utf-8'))
    name = S.get('name') or Path(scene_path).stem
    m = S.get('meta') or {}
    hook = str(m['hook_text']).replace('*', '').strip()
    src = bv._repo(m['cover_src'])
    # --- фон: тушь + лёгкое зерно бумаги + виньетка ---
    im = Image.new('RGB', (W, H), INK_BG)
    pf = ROOT / 'engine/paper/old-paper-2.webp'
    if pf.exists():
        pp = Image.open(pf).convert('L').resize((W, H)).convert('RGB')
        im = Image.blend(im, pp, 0.07)
    v = Image.new('L', (W, H), 0)
    ImageDraw.Draw(v).ellipse([-200, -120, W + 200, H + 160], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(240))
    im = Image.composite(im, Image.blend(im, Image.new('RGB', (W, H), (12, 9, 8)), 0.55), v)
    # --- фото: высокая карточка 3:4, паспарту, наклон +2,2° (у прошлых −1,2°) ---
    art = Image.open(src).convert('RGB')
    aw, ah = art.size
    if m.get('cover_crop'):
        x0, y0, x1, y1 = m['cover_crop']
        art = art.crop((round(x0 * aw), round(y0 * ah), round(x1 * aw), round(y1 * ah)))
    else:
        r = 0.75
        if aw / ah > r:
            w = round(ah * r); x = max(0, min(aw - w, round(aw * 0.55 - w / 2))); art = art.crop((x, 0, x + w, ah))
    box_w, box_h = 700, 900
    s = min(box_w / art.width, box_h / art.height)
    art = art.resize((round(art.width * s), round(art.height * s)), Image.LANCZOS)
    mat = 18
    card = Image.new('RGB', (art.width + 2 * mat, art.height + 2 * mat), (250, 246, 236))
    card.paste(art, (mat, mat))
    # «?» на месте снесённого — поверх фото, в карточке (вращается вместе с ней)
    mk = m.get('cover_mark') or [0.5, 0.42]
    cd = ImageDraw.Draw(card, 'RGBA')
    fq = bv._font(bv.LAT_FONT, 520, 700)
    qw = cd.textlength('?', font=fq)
    qx, qy = mat + mk[0] * art.width - qw / 2, mat + mk[1] * art.height - 330
    sh = Image.new('L', card.size, 0)
    ImageDraw.Draw(sh).text((qx + 10, qy + 22), '?', font=fq, fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    card = Image.composite(Image.new('RGB', card.size, (20, 14, 10)), card, sh)
    cd = ImageDraw.Draw(card, 'RGBA')
    cd.text((qx, qy), '?', font=fq, fill=ACCENT + (255,), stroke_width=10, stroke_fill=(250, 246, 236, 255))
    card_a = card.convert('RGBA').rotate(-2.2, resample=Image.BICUBIC, expand=True)
    px, py = (W - card_a.width) // 2, 640
    shd = Image.new('L', (W, H), 0)
    ImageDraw.Draw(shd).rectangle([px + 20, py + 40, px + card_a.width - 20, py + card_a.height + 24], fill=200)
    shd = shd.filter(ImageFilter.GaussianBlur(34))
    im = Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), im, shd.point(lambda q: int(q * 0.7)))
    im.paste(card_a, (px, py), card_a)
    # --- вопрос: светлые буквы, слово с вопросом — акцентом; y 300…620 ---
    d = ImageDraw.Draw(im)
    words = hook.split()
    for size in range(108, 50, -4):
        f = bv._font(bv.HY_FONT, size, 700)
        lines = bv._wrap(d, words, f, 820)
        lh = round(size * 1.22)
        if len(lines) <= 3 and lh * len(lines) <= 320:
            break
    y = 300 + (320 - lh * len(lines)) // 2
    for ln in lines:
        x = (W - bv._mixed(d, (0, 0), ln, f, measure=True)) / 2
        for w in ln.split(' '):
            col = ACCENT if re.search('[՞?]', w) else PAPER_TXT
            x += bv._mixed(d, (x, y), w, f, fill=col)
            x += d.textlength(' ', font=f)
        y += lh
    # --- бирка снизу (в обрезке 3:4, выше 1680) ---
    tag = str(m.get('cover_tag') or 'Հանելուկ · պատասխանը՝ վաղը')
    ft = bv._font(bv.HY_FONT, 40, 700)
    tw = bv._mixed(d, (0, 0), tag, ft, measure=True)
    ty = min(1610, py + card_a.height + 26)
    d.rounded_rectangle([(W - tw) / 2 - 28, ty - 10, (W + tw) / 2 + 28, ty + 58], radius=14, fill=ACCENT)
    bv._mixed(d, ((W - tw) / 2, ty), tag, ft, fill=PAPER_TXT)
    out = bv.cover_path(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, 'JPEG', quality=92, optimize=True, progressive=True)
    return out


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('python3 content/remotion/cover_riddle.py content/scenes/<имя>.json', file=sys.stderr)
        sys.exit(2)
    print(f'обложка «загадка»: {make(sys.argv[1]).relative_to(ROOT)}')
