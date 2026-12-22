#!/usr/bin/env python3
"""Проверка удаления фона на зданиях (план советника до 22.12, п. 2; оценка Нарека 14:16, п. 2).

  python3 tools/cut_bench.py OUT_DIR ФОТО1 [ФОТО2 ...] [--width 1600]

Для каждого фото: вырезка tools/cutout.py (GrabCut, рамка с полями 4 %, светлое небо — фоном), оценка края edge_score,
решение «вырезка / фото целиком» (П77), лист проверки: фото | вырезка на сером | на чёрном | на бумаге с тенью.
Если в окружении есть rembg (модель isnet-general-use, MIT — её уже использует Duet A), та же проверка делается и для неё,
и в отчёт идёт лучшая из двух масок. Без rembg — только GrabCut (в облаке Duet B пакет не ставился)."""
import json, os, sys
import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cutout


def rembg_mask(img):
    try:
        from rembg import new_session, remove
    except Exception:
        return None
    s = new_session('isnet-general-use')
    rgba = remove(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), session=s)
    return np.asarray(rgba)[..., 3]


def sheet(img, rgba, path):
    h = 480
    s = h / img.shape[0]
    im = cv2.resize(img, (int(img.shape[1] * s), h))
    a = cv2.resize(rgba[..., 3], (im.shape[1], h)).astype(np.float32)[..., None] / 255
    fg = cv2.resize(rgba[..., :3], (im.shape[1], h)).astype(np.float32)
    tiles = [im]
    for bgc in ((128, 128, 128), (0, 0, 0), (216, 234, 243)):
        bg = np.full_like(fg, bgc)
        if bgc[2] == 243:   # бумага с мягкой тенью
            sh = cv2.GaussianBlur(a[..., 0], (0, 0), 9)
            sh = np.roll(sh, 10, 0)[..., None] * 0.35
            bg = bg * (1 - sh)
        tiles.append((bg * (1 - a) + fg * a).astype(np.uint8))
    cv2.imwrite(path, np.hstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 86])


def main():
    out = sys.argv[1]
    files = [f for f in sys.argv[2:] if not f.startswith('--')]
    width = 1600
    os.makedirs(out, exist_ok=True)
    rep = []
    for f in files:
        img = cv2.imread(f)
        if img.shape[1] > width:
            img = cv2.resize(img, (width, int(img.shape[0] * width / img.shape[1])), interpolation=cv2.INTER_AREA)
        h, w = img.shape[:2]
        m = int(0.04 * min(h, w))
        rgba = cutout.cutout(img, (m, m, w - m, h - 2), sky=True)
        dec, sc = cutout.decide(rgba[..., 3])
        r = dict(file=os.path.basename(f), tool='grabcut', score=round(sc, 4), decision=dec)
        rm = rembg_mask(img)
        if rm is not None:
            d2, s2 = cutout.decide(rm)
            r.update(rembg_score=round(s2, 4), rembg_decision=d2)
            if s2 < sc:
                rgba = np.dstack([img, rm]); r.update(tool='rembg isnet', score=round(s2, 4), decision=d2)
        name = os.path.splitext(os.path.basename(f))[0]
        cv2.imwrite(os.path.join(out, name + '-cut.png'), rgba)
        sheet(img, rgba, os.path.join(out, name + '-check.jpg'))
        rep.append(r)
        print(r)
    json.dump(rep, open(os.path.join(out, 'cut-bench.json'), 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
