"""Подготовка материала для новых приёмов сборки sbor (content/remotion/sbor/README.md, «Приёмы 24.12»). Только режет и смешивает
настоящие снимки: ничего не дорисовывает (ни ИИ, ни кодом). Вход — снимок уже через tools/kadr.py whole (тот же вид, что у карточек).

  python3 tools/priemy.py depth  <снимок.png> --out <папка/имя> --box 732,912
      слои глубины (Depth Anything V2 Small, ONNX из ~/Documents/chka-kitchen/models): <имя>-far.png (весь снимок),
      <имя>-mid.png и <имя>-near.png (RGBA: пиксели снимка ближе порога, край мягкий 1,5 px). Пороги — по квантилям глубины.
      Дыр нет по устройству приёма: камера «входит» от низа кадра, ближний слой растёт поверх дальнего (сам себя закрывает).
  python3 tools/priemy.py field  <снимок.png> --out <поле.png> --box 732,912 --poly <json [[x,y],…] доли кадра карточки>
      поле «было — стало»: расстояние от контура предмета (внутри 0) → 16 бит в R (старший) и G (младший). Граница идёт по контуру.
  python3 tools/priemy.py lines  <снимок.png> --out <папка/имя> --box 732,912
      рисунок из линий: <имя>-lines.png (RGBA графит: края самого снимка, Canny по сглаженному), <имя>-tline.png (16 бит: когда
      рисуется каждая точка линии — длинные линии раньше, вдоль линии от верхнего конца), <имя>-tfill.png (16 бит: когда точка
      становится фотографией — ближе к ранней линии раньше).
  python3 tools/priemy.py grow   <karta/data/<slug>-years.json> --out <grow.json> --box 732,912 --r 600 [--anchor x,y]
      город растёт: дома OSM в радиусе r (м) от места → многоугольники в пикселях карточки; год — только из тегов OSM (нет — null).
Пишет рядом <выход>.json с замером (сколько слоёв, долей, линий, домов с годом).
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

MODELS = Path.home() / 'Documents/chka-kitchen/models'


def load_box(src, box):
    im = Image.open(src).convert('RGB')
    if im.size != tuple(box):
        # cover: снимок уже обрезан под карточку (kadr --trim по frameCard) — тут только точный размер
        k = max(box[0] / im.width, box[1] / im.height)
        im = im.resize((max(box[0], round(im.width * k)), max(box[1], round(im.height * k))), Image.LANCZOS)
        x0, y0 = (im.width - box[0]) // 2, (im.height - box[1]) // 2
        im = im.crop((x0, y0, x0 + box[0], y0 + box[1]))
    return im


def save16(field01, path):
    v = np.clip(np.round(field01 * 65535), 0, 65535).astype(np.uint32)
    rgb = np.dstack([(v >> 8).astype(np.uint8), (v & 255).astype(np.uint8), np.zeros_like(v, np.uint8)])
    Image.fromarray(rgb, 'RGB').save(path, optimize=True)


def otsu2(d):
    """Два порога глубины по долинам гистограммы (Оцу на три класса): дальний / средний / ближний план."""
    h, _ = np.histogram(d, 128, (0, 1)); p = h / h.sum(); c = np.arange(128) + 0.5
    P, M = np.cumsum(p), np.cumsum(p * c); mt = M[-1]; best = (-1, 0, 0)
    for i in range(4, 120):
        for j in range(i + 4, 124):
            w = [P[i], P[j] - P[i], 1 - P[j]]
            if min(w) < 0.06:
                continue
            m = [M[i] / w[0], (M[j] - M[i]) / w[1], (mt - M[j]) / w[2]]
            v = sum(wk * (mk - mt) ** 2 for wk, mk in zip(w, m))
            if v > best[0]:
                best = (v, i, j)
    return (best[1] + 1) / 128, (best[2] + 1) / 128


def cmd_depth(a):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_building_layers import session, depth_map   # noqa: E402
    box = tuple(map(int, a.box.split(',')))
    im = load_box(a.src, box)
    W, H = box
    rgb = np.asarray(im).astype(np.float32) / 255
    d = depth_map(session(MODELS / 'depth_anything_v2_vits.onnx'), rgb, W, H)   # 1 — ближе
    d = ndimage.gaussian_filter(d, 1.2)
    q_mid, q_near = otsu2(d) if a.q_mid < 0 else (np.quantile(d, a.q_mid), np.quantile(d, a.q_near))
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    im.save(f'{out}-far.png')
    rep = {'box': box, 'q': [a.q_mid, a.q_near], 'thr': [round(float(q_mid), 4), round(float(q_near), 4)], 'layers': {}}
    # между средним и ближним — ещё один план (ближнее здание перед дальним): середина глубин среднего плана
    band = d[(d >= q_mid) & (d < q_near)]
    q_m2 = float(np.quantile(band, 0.6)) if band.size else (q_mid + q_near) / 2
    rep['thr'].insert(1, round(q_m2, 4))
    for name, thr in (('mid', q_mid), ('mid2', q_m2), ('near', q_near)):
        m = d >= thr
        # слой = связные куски, касающиеся низа кадра (то, что стоит на земле перед камерой); мелочь и висящие пятна — в дальний
        lab, n = ndimage.label(m)
        keep = np.zeros_like(m)
        for i in range(1, n + 1):
            part = lab == i
            if part[-3:, :].any() and part.sum() > 0.002 * W * H:
                keep |= part
        keep = ndimage.binary_fill_holes(ndimage.binary_closing(keep, structure=np.ones((5, 5))))
        alpha = np.clip(ndimage.gaussian_filter(keep.astype(np.float32), 1.5) * 1.1, 0, 1)
        Image.fromarray(np.dstack([np.asarray(im), (alpha * 255).astype(np.uint8)]), 'RGBA').save(f'{out}-{name}.png', optimize=True)
        ys = np.nonzero(keep.any(1))[0]
        rep['layers'][name] = {'share': round(float(keep.mean()), 3), 'top': int(ys.min()) if len(ys) else None,
                               'touch_sides': bool(keep[:, :3].any() and keep[:, -3:].any())}
    Image.fromarray((d * 255).astype(np.uint8)).save(f'{out}-depth.png')
    Path(f'{out}.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print('depth', json.dumps(rep, ensure_ascii=False))


def cmd_field(a):
    box = tuple(map(int, a.box.split(',')))
    W, H = box
    poly = np.array([[x * W, y * H] for x, y in json.loads(Path(a.poly).read_text())], np.int32)
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [poly], 255)
    dist = ndimage.distance_transform_edt(m == 0)   # внутри предмета 0, дальше — расстояние до контура: граница идёт его формой
    f = dist / max(1.0, dist.max())
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    save16(f, out)
    rep = {'box': box, 'inside': round(float((m > 0).mean()), 3), 'max_px': round(float(dist.max()), 1)}
    Path(f'{out}.json').write_text(json.dumps(rep, ensure_ascii=False))
    print('field', json.dumps(rep, ensure_ascii=False))


def cmd_lines(a):
    box = tuple(map(int, a.box.split(',')))
    W, H = box
    im = load_box(a.src, box)
    # линии — XDoG (разность гауссианов с мягким порогом) по самому снимку: штрих карандаша там, где у снимка край
    g = cv2.bilateralFilter(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY), 9, 30, 7).astype(np.float32) / 255
    med = float(np.median(g))
    D = ndimage.gaussian_filter(g, a.sigma) - 0.985 * ndimage.gaussian_filter(g, a.sigma * 1.6)
    ink_a = 1 - np.where(D >= 0, 1.0, 1 + np.tanh(60 * D))
    ink_a[ink_a < 0.25] = 0
    e = ink_a > 0.3
    lab, n = ndimage.label(e, structure=np.ones((3, 3)))
    sizes = ndimage.sum(e, lab, range(1, n + 1))
    keep_ids = [i + 1 for i in np.argsort(-sizes) if sizes[i] >= a.min_len]
    keep = np.isin(lab, keep_ids)
    # время рисования: длинные линии первыми (по длине), вдоль линии — от верхней точки (геодезически, BFS по 8 соседям)
    tline = np.ones((H, W), np.float32)
    total = float(sum(sizes[i - 1] for i in keep_ids)) or 1.0
    acc = 0.0
    for i in keep_ids:
        part = lab == i
        ys, xs = np.nonzero(part)
        s0 = np.argmin(ys)
        geo = geodesic(part, (ys[s0], xs[s0]))
        L = sizes[i - 1] / total
        tline[part] = acc + L * (geo[part] / max(1.0, geo[part].max()))
        acc += L
    tline = np.clip(tline, 0, 1) * 0.98
    # графит: сила штриха XDoG только у оставленных линий (мелкая крошка зерна — нет)
    thick = ndimage.binary_dilation(keep, iterations=1)
    alpha = np.where(thick, np.clip(ink_a * 1.15, 0, 1), 0)
    # время для утолщённой линии — от ближайшей точки линии
    _, (iy, ix) = ndimage.distance_transform_edt(~keep, return_indices=True)
    tl_full = tline[iy, ix]
    # когда точка становится фотографией: ближе к линии и к ранней линии — раньше
    dist = ndimage.distance_transform_edt(~keep)
    dn = np.clip(dist / a.fill_px, 0, 1)
    tfill = np.clip(0.55 * dn + 0.45 * tl_full, 0, 1)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    ink = np.array([52, 44, 38], np.uint8)
    rgba = np.dstack([np.broadcast_to(ink, (H, W, 3)), (alpha * 255).astype(np.uint8)])
    Image.fromarray(rgba, 'RGBA').save(f'{out}-lines.png', optimize=True)
    save16(np.where(thick, tl_full, 1.0), f'{out}-tline.png')
    save16(tfill, f'{out}-tfill.png')
    im.save(f'{out}-photo.png')
    rep = {'box': box, 'lines': len(keep_ids), 'ink_share': round(float(thick.mean()), 4), 'median': med}
    Path(f'{out}.json').write_text(json.dumps(rep, ensure_ascii=False))
    print('lines', json.dumps(rep, ensure_ascii=False))


def geodesic(mask, start):
    """Расстояние по линии (8 соседей, шаг 1 / √2) от start внутри mask; вне — 0."""
    H, W = mask.shape
    INF = 1e9
    d = np.full((H, W), INF, np.float32)
    ys, xs = np.nonzero(mask)
    y0, x0, y1, x1 = ys.min(), xs.min(), ys.max() + 1, xs.max() + 1
    sub = mask[y0:y1, x0:x1]
    ds = np.full(sub.shape, INF, np.float32)
    from collections import deque
    q = deque([(start[0] - y0, start[1] - x0)])
    ds[q[0]] = 0
    nb = [(-1, -1, 1.414), (-1, 0, 1), (-1, 1, 1.414), (0, -1, 1), (0, 1, 1), (1, -1, 1.414), (1, 0, 1), (1, 1, 1.414)]
    h, w = sub.shape
    while q:
        y, x = q.popleft()
        c = ds[y, x]
        for dy, dx, s in nb:
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and sub[yy, xx] and ds[yy, xx] > c + s + 1e-3:
                ds[yy, xx] = c + s
                q.append((yy, xx))
    ds[ds >= INF] = 0
    d[y0:y1, x0:x1] = ds
    d[d >= INF] = 0
    return d


def cmd_grow(a):
    box = tuple(map(int, a.box.split(',')))
    W, H = box
    j = json.loads(Path(a.src).read_text())
    ax, ay = map(float, a.anchor.split(',')) if a.anchor else (0.0, 0.0)
    R = a.r
    k = min(W, H) / (2 * R)          # метры → пиксели: круг радиуса R вписан в карточку
    cx, cy = W / 2, H / 2
    out = {'box': box, 'r_m': R, 'px_per_m': round(k, 4), 'buildings': [], 'anchor': None, 'attribution': j.get('attribution')}
    best = None
    for b in j['buildings']:
        dx, dy = b['c'][0] - ax, b['c'][1] - ay
        if abs(dx) > W / 2 / k + 40 or abs(dy) > H / 2 / k + 40:
            continue
        p = [[round(cx + (x - ax) * k, 1), round(cy + (y - ay) * k, 1)] for x, y in b['p']]
        rec = {'p': p, 'y': b.get('y'), 'd': round(math.hypot(dx, dy), 1)}
        if b.get('n'):
            rec['n'] = b['n']
        if b.get('tag'):
            rec['tag'] = b['tag']
        out['buildings'].append(rec)
        # место, которое стоит: дом, внутри которого (или ближе всех к краю которого) точка места
        inside = cv2.pointPolygonTest(np.array(b['p'], np.float32), (ax, ay), True)
        if best is None or inside > best[0]:
            best = (inside, rec)
    out['buildings'].sort(key=lambda r: r['d'])
    if best is not None and best[0] > -a.snap:
        out['anchor'] = out['buildings'].index(best[1])
        out['anchor_miss_m'] = round(max(0.0, -best[0]), 1)
    dated = [r for r in out['buildings'] if r['y']]
    out['stats'] = {'all': len(out['buildings']), 'dated': len(dated), 'years': sorted({r['y'] for r in dated})}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False))
    print('grow', json.dumps(out['stats'], ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('depth'); d.add_argument('src'); d.add_argument('--out', required=True); d.add_argument('--box', default='732,912')
    d.add_argument('--q-mid', dest='q_mid', type=float, default=-1); d.add_argument('--q-near', dest='q_near', type=float, default=0.78)
    f = sub.add_parser('field'); f.add_argument('src'); f.add_argument('--out', required=True); f.add_argument('--box', default='732,912'); f.add_argument('--poly', required=True)
    li = sub.add_parser('lines'); li.add_argument('src'); li.add_argument('--out', required=True); li.add_argument('--box', default='732,912')
    li.add_argument('--sigma', type=float, default=1.0); li.add_argument('--min-len', dest='min_len', type=int, default=25); li.add_argument('--fill-px', dest='fill_px', type=float, default=70)
    g = sub.add_parser('grow'); g.add_argument('src'); g.add_argument('--out', required=True); g.add_argument('--box', default='732,912')
    g.add_argument('--r', type=float, default=600); g.add_argument('--anchor'); g.add_argument('--snap', type=float, default=25)
    a = ap.parse_args()
    {'depth': cmd_depth, 'field': cmd_field, 'lines': cmd_lines, 'grow': cmd_grow}[a.cmd](a)


if __name__ == '__main__':
    main()
