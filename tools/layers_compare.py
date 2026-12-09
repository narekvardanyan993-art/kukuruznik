#!/usr/bin/env python3
"""Сравнение слоёв: станок (`stanok layers`: <кадр>_building.webp с альфой) против слоёв внешней модели (напр. Nano Banana 3).
python3 tools/layers_compare.py --frame tests/pogos-petros/frames/pogos_a.webp --layers sky.png,building.png,fg.png,heroes.png
        [--names sky,building,fg,heroes] [--building-index 1] --out report/nb3-test
Пишет <out>/sheet.jpg (оригинал | слой здания станка | слои модели на шахматке | сборка слоёв модели | разница сборки с оригиналом)
и <out>/numbers.json: размер и пропорция каждого слоя, есть ли настоящая прозрачность, доля непрозрачного,
сборка слоёв против оригинала (средняя разница 0–255), IoU силуэта здания модели против станка, сдвиг слоя здания относительно оригинала.
Ничего в здание не пишет."""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def checker(w, h, s=16):
    y, x = np.mgrid[0:h, 0:w]
    c = (((x // s) + (y // s)) % 2) * 40 + 190
    return np.stack([c, c, c], -1).astype(np.float32)


def on_checker(rgba):
    a = rgba[..., 3:4] / 255.0
    return rgba[..., :3] * a + checker(rgba.shape[1], rgba.shape[0]) * (1 - a)


def load_rgba(p, size):
    im = Image.open(p)
    info = {'file': p, 'size': list(im.size), 'mode': im.mode, 'aspect': round(im.size[0] / im.size[1], 4)}
    im = im.convert('RGBA')
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    al = a[..., 3]
    info['has_alpha'] = bool((al < 250).mean() > 0.01)
    info['opaque_share'] = round(float((al > 127).mean()), 4)
    return a, info


def best_shift(src, ref, mask, r=12):
    """Сдвиг (dx, dy) слоя относительно оригинала по непрозрачным точкам (перебор ±r px)."""
    g = src[..., :3].mean(-1)
    gr = ref.mean(-1)
    best = (1e9, 0, 0)
    ys, xs = np.nonzero(mask)
    if len(xs) < 500:
        return None
    sel = np.random.default_rng(0).choice(len(xs), min(len(xs), 40000), replace=False)
    ys, xs = ys[sel], xs[sel]
    H, W = g.shape
    for dy in range(-r, r + 1, 2):
        for dx in range(-r, r + 1, 2):
            yy, xx = np.clip(ys + dy, 0, H - 1), np.clip(xs + dx, 0, W - 1)
            e = float(np.abs(g[ys, xs] - gr[yy, xx]).mean())
            if e < best[0]:
                best = (e, dx, dy)
    return {'dx': best[1], 'dy': best[2], 'err': round(best[0], 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frame', required=True)
    ap.add_argument('--stanok-building')
    ap.add_argument('--layers', required=True)
    ap.add_argument('--names', default='')
    ap.add_argument('--building-index', type=int, default=1)
    ap.add_argument('--out', required=True)
    ap.add_argument('--tag', default='NB3', help='подпись модели на листе (NB3, Gemini-web …)')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    orig = Image.open(a.frame).convert('RGB')
    W, H = orig.size
    O = np.asarray(orig).astype(np.float32)
    sb = a.stanok_building or a.frame.replace('.webp', '_building.webp')
    S = np.asarray(Image.open(sb).convert('RGBA').resize((W, H), Image.LANCZOS)).astype(np.float32)
    files = [f for f in a.layers.split(',') if f]
    names = a.names.split(',') if a.names else ['layer%d' % (i + 1) for i in range(len(files))]
    L, infos = [], []
    for f, n in zip(files, names):
        arr, info = load_rgba(f, (W, H))
        info['name'] = n
        L.append(arr)
        infos.append(info)
    # сборка слоёв модели по порядку (первый — низ) поверх чёрного
    comp = np.zeros((H, W, 3), np.float32)
    cov = np.zeros((H, W), np.float32)
    for arr in L:
        al = arr[..., 3:4] / 255.0
        comp = arr[..., :3] * al + comp * (1 - al)
        cov = np.maximum(cov, arr[..., 3] / 255.0)
    diff = np.abs(comp - O).mean(-1)
    num = {'frame': a.frame, 'frame_size': [W, H], 'stanok_building': sb, 'layers': infos,
           'recomposite_mean_diff': round(float(diff.mean()), 2),
           'recomposite_mean_diff_covered': round(float(diff[cov > 0.5].mean()), 2) if (cov > 0.5).any() else None,
           'uncovered_share': round(float((cov < 0.5).mean()), 4)}
    sm = S[..., 3] > 127
    num['stanok_building_share'] = round(float(sm.mean()), 4)
    bi = a.building_index
    if 0 <= bi < len(L):
        bm = L[bi][..., 3] > 127
        inter, uni = float((bm & sm).sum()), float((bm | sm).sum())
        num['building_iou_vs_stanok'] = round(inter / uni, 4) if uni else None
        num['building_layer_shift_vs_orig'] = best_shift(L[bi], O, bm)
        num['building_layer_mean_diff_vs_orig'] = round(float(np.abs(L[bi][..., :3] - O).mean(-1)[bm].mean()), 2) if bm.any() else None
    # лист
    tw = 300
    th = int(round(H * tw / W))
    tiles = [('оригинал', O), ('станок: здание', on_checker(S))] + [(a.tag + ': ' + i['name'], on_checker(l)) for i, l in zip(infos, L)] + \
            [(a.tag + ': сборка', comp), ('|сборка − ориг| ×4', np.repeat(np.clip(diff * 4, 0, 255)[..., None], 3, -1))]
    sheet = Image.new('RGB', (tw * len(tiles), th + 28), 'white')
    d = ImageDraw.Draw(sheet)
    try:  # кириллица: шрифт по умолчанию PIL рисует квадратики
        fnt = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 16)
    except OSError:
        fnt = ImageFont.load_default()
    for k, (t, img) in enumerate(tiles):
        sheet.paste(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((tw, th), Image.LANCZOS), (k * tw, 28))
        d.text((k * tw + 6, 6), t, fill='black', font=fnt)
    sheet.save(os.path.join(a.out, 'sheet.jpg'), quality=88)
    with open(os.path.join(a.out, 'numbers.json'), 'w') as f:
        json.dump(num, f, ensure_ascii=False, indent=1)
    print(json.dumps(num, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
