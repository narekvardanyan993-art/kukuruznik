#!/usr/bin/env python3
"""Один лист из вырезок комментариев-стикеров: report/comments/stickers/<id>.png → report/comments/stickers.jpg.
Подпись — площадка, автор, дата, id из _private/comments/seen.json. Нет вырезки — серая плитка «не найден».
  python3 tools/comments_stickers_sheet.py [id1 id2 …]     # без id — все png в папке stickers/ (кроме error-*)
Только читает картинки и seen.json; в сеть не ходит."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / 'report' / 'comments' / 'stickers'
OUT = ROOT / 'report' / 'comments' / 'stickers.jpg'
TILE_W, PAD, COLS, CAP_H = 640, 24, 2, 64


def font(size):
    for f in ('/System/Library/Fonts/Supplemental/Arial Unicode.ttf', '/System/Library/Fonts/Helvetica.ttc'):
        try:
            return ImageFont.truetype(f, size)
        except Exception:
            pass
    return ImageFont.load_default()


def main(ids):
    items = {}
    try:
        items = json.loads((ROOT / '_private' / 'comments' / 'seen.json').read_text(encoding='utf-8')).get('items', {})
    except Exception:
        pass
    ids = ids or [p.stem for p in sorted(DIR.glob('*.png')) if not p.stem.startswith('error')]
    tiles = []
    F, FS = font(26), font(22)
    for i in ids:
        c = items.get(i, {})
        cap1 = '%s · %s' % (c.get('platform', '?'), c.get('author', '?'))
        cap2 = '%s · #c=%s' % ((c.get('when') or '')[:16].replace('T', ' '), i)
        p = DIR / (i + '.png')
        if p.exists():
            im = Image.open(p).convert('RGB')
            im = im.resize((TILE_W, max(1, round(im.height * TILE_W / im.width))), Image.LANCZOS) if im.width != TILE_W else im
            ok = True
        else:
            im, ok = Image.new('RGB', (TILE_W, 200), (225, 225, 225)), False
            ImageDraw.Draw(im).text((20, 80), 'вырезка не найдена', font=F, fill=(120, 40, 40))
        tiles.append((im, cap1 + ('' if ok else ' (не найден)'), cap2))
    if not tiles:
        print('нет вырезок'); return 1
    rows = [tiles[k:k + COLS] for k in range(0, len(tiles), COLS)]
    heights = [max(t[0].height for t in r) + CAP_H + PAD for r in rows]
    sheet = Image.new('RGB', (COLS * (TILE_W + PAD) + PAD, sum(heights) + PAD), (245, 241, 232))
    d, y = ImageDraw.Draw(sheet), PAD
    for r, h in zip(rows, heights):
        for k, (im, a, b) in enumerate(r):
            x = PAD + k * (TILE_W + PAD)
            d.rectangle([x - 2, y - 2, x + TILE_W + 1, y + im.height + 1], outline=(190, 184, 170))
            sheet.paste(im, (x, y))
            d.text((x, y + im.height + 8), a, font=F, fill=(30, 30, 30))
            d.text((x, y + im.height + 38), b, font=FS, fill=(110, 110, 110))
        y += h
    sheet.save(OUT, quality=88)
    print('%s: %d плиток' % (OUT.relative_to(ROOT), len(tiles)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
