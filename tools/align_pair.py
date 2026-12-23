#!/usr/bin/env python3
"""Совмещение двух настоящих снимков одной точки съёмки (до / во время сноса): снимок B кладётся в кадр снимка A.

  python3 tools/align_pair.py <a> <b> --pts <точки.json> --out <b_в_кадре_a.png> [--check <лист.jpg>]

Точки (json): {"main": [[ax, ay, bx, by], ...], "local": [{"pts": [[ax, ay, bx, by], ...], "y0": 300, "y1": 335}]}
  main  — ориентиры главного предмета (фронтон, окно, ниши) в пикселях снимков: по ним — подобие (сдвиг, масштаб, поворот);
  local — часть предмета, снятая с чуть другой точки (барабан стоит глубже — параллакс): свой сдвиг выше y0 (кадр A),
          между y0 и y1 — плавный переход к главному; или poly — жёсткий сдвиг внутри многоугольника (кадр A): нижний край —
          по линии, где передняя часть перекрывает заднюю (feather), боковые края — мягко в небе (x0, x1, xf). Каждая точка сначала уточняется по месту (ECC, сдвиг в окне 64 px).
Выход: B в размере A (пиксели настоящего снимка B только сдвинуты, растянуты, повёрнуты; ничего не дорисовано; где B нет —
прозрачно) + <out>.json: подобие, сдвиги, промах каждой точки до и после. Красное (код 1) — промах главной точки > 0,25 % ширины A (на карточке ролика ≈ 3 px).
--check: лист — A, B в кадре A, шахматка A/B 48 px и разница вокруг предмета.
Код только двигает и смешивает снимки (CLAUDE.md §4).
"""
import argparse
import json
import sys

import cv2
import numpy as np


def fit(src, dst):
    """Подобие по всем точкам (наименьшие квадраты: все точки — ориентиры, выбросов нет)."""
    M, _ = cv2.estimateAffinePartial2D(np.ascontiguousarray(src, np.float32), np.ascontiguousarray(dst, np.float32), method=cv2.RANSAC, ransacReprojThreshold=1e4)
    return M


def grad(x):
    x = cv2.GaussianBlur(x.astype(np.float32), (0, 0), 1.6)
    return cv2.magnitude(cv2.Sobel(x, cv2.CV_32F, 1, 0), cv2.Sobel(x, cv2.CV_32F, 0, 1))


def refine(A, Bw, p, r=64):
    """Точка p кадра A: где та же точка в Bw (B уже в кадре A) — сдвиг ECC в окне r. → (dx, dy, cc) или None."""
    x, y = int(round(p[0])), int(round(p[1]))
    h, w = A.shape
    if x - r < 0 or y - r < 0 or x + r > w or y + r > h:
        return None
    ta, tb = A[y - r:y + r, x - r:x + r], Bw[y - r:y + r, x - r:x + r]
    if tb.std() < 1e-3:
        return None
    W = np.eye(2, 3, dtype=np.float32)
    try:
        cc, W = cv2.findTransformECC(ta, tb, W, cv2.MOTION_TRANSLATION, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-5), None, 3)
    except cv2.error:
        return None
    if abs(W[0, 2]) > r / 3 or abs(W[1, 2]) > r / 3:
        return None
    return float(W[0, 2]), float(W[1, 2]), float(cc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--pts', required=True); ap.add_argument('--out', required=True); ap.add_argument('--check')
    ap.add_argument('--max-miss', type=float, default=0.0025, help='допуск промаха главной точки — доля ширины A (0,25 %%: 4 px на 1686; на карточке ролика ≈ 3 px)')
    o = ap.parse_args()
    P = json.load(open(o.pts))
    a_rgb = cv2.imread(o.a, cv2.IMREAD_COLOR)
    b_raw = cv2.imread(o.b, cv2.IMREAD_UNCHANGED)
    if b_raw.ndim == 2:
        b_raw = cv2.cvtColor(b_raw, cv2.COLOR_GRAY2BGRA)
    elif b_raw.shape[2] == 3:
        b_raw = cv2.cvtColor(b_raw, cv2.COLOR_BGR2BGRA)
    h, w = a_rgb.shape[:2]
    A = grad(cv2.cvtColor(a_rgb, cv2.COLOR_BGR2GRAY))
    Bg = grad(cv2.cvtColor(b_raw[:, :, :3], cv2.COLOR_BGR2GRAY))
    main_pts = np.float32(P['main'])
    pa, pb = np.ascontiguousarray(main_pts[:, :2]), np.ascontiguousarray(main_pts[:, 2:])
    M = fit(pb, pa)
    rep = {'main_before': [], 'main_after': [], 'local': []}

    def miss(M, pa, pb):
        q = pb @ M[:, :2].T + M[:, 2]
        return np.hypot(*(q - pa).T)

    rep['main_before'] = [round(float(v), 2) for v in miss(M, pa, pb)]
    # уточнение: каждую главную точку — по месту (B в кадре A), потом подобие заново
    for _ in range(2):
        Bw = cv2.warpAffine(Bg, M, (w, h))
        Minv = cv2.invertAffineTransform(M)
        newb = []
        for (ax, ay), (bx, by) in zip(pa, pb):
            r = refine(A, Bw, (ax, ay))
            if r and r[2] > 0.25:
                # точка A лежит в Bw на (ax+dx, ay+dy) → в B
                q = Minv @ np.float32([ax + r[0], ay + r[1], 1])
                newb.append(q)
            else:
                newb.append([bx, by])
        pb = np.ascontiguousarray(np.float32(newb))
        M = fit(pb, pa)
    after = miss(M, pa, pb)
    rep['main_after'] = [round(float(v), 2) for v in after]
    s = float(np.hypot(M[0, 0], M[1, 0])); ang = float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
    rep['similarity'] = {'M': M.round(6).tolist(), 'scale': round(s, 5), 'rot_deg': round(ang, 4)}
    # карта сдвига: главное подобие + местные сдвиги (параллакс части предмета)
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    dxm = np.zeros((h, w), np.float32); dym = np.zeros((h, w), np.float32)
    Bw = cv2.warpAffine(Bg, M, (w, h))
    for L in P.get('local', []):
        pts = np.float32(L['pts'])
        d = []
        for ax, ay, bx, by in pts:
            q = M @ np.float32([bx, by, 1])
            dx0, dy0 = q[0] - ax, q[1] - ay
            r = refine(A, Bw, (ax + dx0, ay + dy0))     # точка B в кадре A ↔ точка A
            if r and r[2] > 0.2:
                # где в Bw стоит точка A: ищем сдвиг вокруг точки A
                r2 = refine(A, Bw, (ax, ay))
                if r2 and r2[2] > 0.2:
                    dx0, dy0 = r2[0], r2[1]
            d.append((float(dx0), float(dy0)))
        d = np.float32(d)
        mx, my = float(np.median(d[:, 0])), float(np.median(d[:, 1]))
        if 'poly' in L:
            # часть стоит глубже и перекрыта передней (барабан за кровлей фронтона): жёсткий сдвиг внутри многоугольника (кадр A),
            # нижний край — по линии перекрытия (feather px), края в небе — мягко (x0, x1, xf)
            pm = np.zeros((h, w), np.float32)
            cv2.fillPoly(pm, [np.int32(L['poly'])], 1.0)
            k = cv2.GaussianBlur(pm, (0, 0), L.get('feather', 2.5))
        else:
            k = np.clip((L['y1'] - gy) / max(1, L['y1'] - L['y0']), 0, 1)   # 1 выше y0, 0 ниже y1
            k = k * k * (3 - 2 * k)
        if 'x0' in L:
            kx = np.clip((gx - L['x0'] + L.get('xf', 40)) / L.get('xf', 40), 0, 1) * np.clip((L['x1'] + L.get('xf', 40) - gx) / L.get('xf', 40), 0, 1)
            k = k * kx
        dxm += k * mx; dym += k * my
        rep['local'].append({'shift': [round(mx, 2), round(my, 2)], 'per_point': d.round(2).tolist(), 'area': L.get('poly') or [L.get('y0'), L.get('y1')]})
    # B в кадре A: для пикселя A берём пиксель B в M⁻¹(x + d)
    Minv = cv2.invertAffineTransform(M)
    X = gx + dxm; Y = gy + dym
    mapx = (Minv[0, 0] * X + Minv[0, 1] * Y + Minv[0, 2]).astype(np.float32)
    mapy = (Minv[1, 0] * X + Minv[1, 1] * Y + Minv[1, 2]).astype(np.float32)
    out = cv2.remap(b_raw, mapx, mapy, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    cv2.imwrite(o.out, out)
    # проверка после: каждая точка — по месту в готовом B
    Bfin = grad(cv2.cvtColor(out[:, :, :3], cv2.COLOR_BGR2GRAY))
    chk = []
    for grp, pts in [('main', P['main'])] + [(f'local{i}', L['pts']) for i, L in enumerate(P.get('local', []))]:
        for ax, ay, _, _ in pts:
            r = refine(A, Bfin, (ax, ay), 48)
            chk.append({'grp': grp, 'a': [ax, ay], 'miss_px': round(float(np.hypot(r[0], r[1])), 2) if r else None, 'cc': round(r[2], 3) if r else None})
    rep['check'] = chk
    bad = [c for c in chk if c['grp'] == 'main' and c['miss_px'] is not None and c['miss_px'] > o.max_miss * w]
    rep['bad'] = bad
    json.dump(rep, open(o.out + '.json', 'w'), ensure_ascii=False, indent=1)
    if o.check:
        x0, y0, x1, y1 = P.get('check_box', [0, 0, w, h])
        ca, cb = a_rgb[y0:y1, x0:x1], out[y0:y1, x0:x1, :3]
        yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
        board = np.where((((xx // 48) + (yy // 48)) % 2 == 0)[..., None], ca, cb)
        diff = cv2.absdiff(cv2.cvtColor(ca, cv2.COLOR_BGR2GRAY), cv2.cvtColor(cb, cv2.COLOR_BGR2GRAY))
        diff = cv2.cvtColor(255 - cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX), cv2.COLOR_GRAY2BGR)
        sheet = np.hstack([ca, cb, board, diff])
        cv2.imwrite(o.check, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(json.dumps({'scale': rep['similarity']['scale'], 'rot_deg': rep['similarity']['rot_deg'], 'main_before': rep['main_before'], 'main_after': rep['main_after'],
                      'local': [l['shift'] for l in rep['local']], 'check': [(c['grp'], c['miss_px']) for c in chk]}, ensure_ascii=False))
    if bad:
        print('КРАСНОЕ: промах главной точки >', round(o.max_miss * w, 2), 'px:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
