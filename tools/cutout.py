#!/usr/bin/env python3
"""Вырезка здания из фона без ИИ-дорисовки (оценка Нарека 20.12 05:11, п. 1): OpenCV GrabCut + чистка краёв.

  python3 tools/cutout.py ФОТО OUT.png --rect x0 y0 x1 y1 [--width 1920] [--sky] [--fg x0 y0 x1 y1 ...] [--bg x0 y0 x1 y1 ...] [--feather 1.5] [--erode 1]

--rect   — рамка вокруг здания (в пикселях фото): всё снаружи — фон.
--sky    — светлое небо сверху: пиксели светлее неба и с малой детализацией выше крыши заранее помечаются фоном.
--fg/--bg — прямоугольники «точно здание» / «точно фон» для трудных мест.
Здание не дорисовывается: пиксели только остаются или уходят. Края: открытие/закрытие маски, самая большая связная
область, перо 1–2 px. Рядом кладётся OUT-check.jpg: вырезка на сером и на чёрном фоне, чтобы глазом увидеть ореол.
"""
import argparse
import cv2
import numpy as np


def cutout(img, rect, fg=(), bg=(), sky=False, iters=6, feather=1.5, erode=1):
    h, w = img.shape[:2]
    mask = np.full((h, w), cv2.GC_BGD, np.uint8)
    x0, y0, x1, y1 = rect
    mask[y0:y1, x0:x1] = cv2.GC_PR_FGD
    if sky:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        det = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
        det = cv2.GaussianBlur(np.abs(det), (0, 0), 3)
        top = gray[: max(4, h // 12)].mean()
        skyish = (gray > top - 18) & (det < np.percentile(det, 35))
        skyish[int(h * 0.75):] = False
        mask[skyish & (mask == cv2.GC_PR_FGD)] = cv2.GC_PR_BGD
    for a, b, c, d in fg:
        mask[b:d, a:c] = cv2.GC_FGD
    for a, b, c, d in bg:
        mask[b:d, a:c] = cv2.GC_BGD
    bgm, fgm = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, mask, None, bgm, fgm, iters, cv2.GC_INIT_WITH_MASK)
    m = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    k = max(3, int(round(min(h, w) / 250)) | 1)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        m = np.where(lab == big, 255, 0).astype(np.uint8)
        # дыры внутри здания (окна, арки) оставляем, если они меньше 1 % площади — заливаем
        inv = 255 - m
        n2, lab2, st2, _ = cv2.connectedComponentsWithStats(inv)
        area = (m > 0).sum()
        for i in range(1, n2):
            x, y, ww, hh, a = st2[i]
            if a < 0.01 * area and x > 0 and y > 0 and x + ww < w and y + hh < h:
                m[lab2 == i] = 255
    if erode > 0:   # снять 1 px края — там смешан цвет фона (ореол)
        m = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erode + 1, 2 * erode + 1)))
    a = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), feather) if feather > 0 else m / 255.0
    rgba = np.dstack([img, (np.clip(a, 0, 1) * 255).astype(np.uint8)])
    return rgba


EDGE_MAX = 0.03   # П77 (калибровка 20.12: прямоугольник и эллипс 0,00; вырезки Гефсимании c09 0,046 и c03 0,039 — Нарек назвал их кривыми): шероховатость края выше — вырезка «кривая», показываем фото целиком


def edge_score(alpha):
    """Шероховатость края вырезки: насколько контур длиннее своего сглаженного варианта (0 — гладкий).
    Зубцы, лохмотья от веток и проводов, ступеньки по пикселям дают 0,08–0,3; ровная кромка здания — 0,01–0,04."""
    a = alpha.astype(np.float32)
    if a.max() > 1.5:
        a = a / 255.0
    m = (a > 0.5).astype(np.uint8)
    if m.sum() < 50:
        return 1.0
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea).reshape(-1, 2).astype(np.float32)
    if len(c) < 20:
        return 1.0
    side = np.sqrt(cv2.contourArea(c.reshape(-1, 1, 2)))

    def smooth(q, k):
        k = int(k) | 1
        pad = np.concatenate([q[-k:], q, q[:k]])
        ker = np.ones(k, np.float32) / k
        return np.stack([np.convolve(pad[:, 0], ker, 'same'), np.convolve(pad[:, 1], ker, 'same')], 1)[k:-k]
    per = lambda q: float(np.linalg.norm(np.diff(np.vstack([q, q[:1]]), axis=0), axis=1).sum())
    fine = smooth(c, 5)                         # снять пиксельную лесенку (она есть у любой маски)
    coarse = smooth(c, max(9, side / 25))       # форма без зубцов
    return max(0.0, per(fine) / max(1e-6, per(coarse)) - 1.0)


def decide(alpha):
    """Решение по оценке Нарека 14:16, п. 2: 'cut' — вырезка чистая; 'photo' — показать фото целиком."""
    sc = edge_score(alpha)
    return ('cut' if sc <= EDGE_MAX else 'photo'), sc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--rect', type=int, nargs=4, required=True)
    ap.add_argument('--fg', type=int, nargs=4, action='append', default=[])
    ap.add_argument('--bg', type=int, nargs=4, action='append', default=[])
    ap.add_argument('--sky', action='store_true')
    ap.add_argument('--feather', type=float, default=1.5)
    ap.add_argument('--erode', type=int, default=1)
    ap.add_argument('--width', type=int, default=0, help='уменьшить фото до этой ширины (координаты — в уменьшенном)')
    a = ap.parse_args()
    img = cv2.imread(a.src)
    if a.width and img.shape[1] > a.width:
        img = cv2.resize(img, (a.width, int(img.shape[0] * a.width / img.shape[1])), interpolation=cv2.INTER_AREA)
    rgba = cutout(img, a.rect, a.fg, a.bg, a.sky, feather=a.feather, erode=a.erode)
    cv2.imwrite(a.out, rgba)
    al = rgba[..., 3:4].astype(np.float32) / 255
    g = np.full_like(img, 128); k = np.zeros_like(img)
    chk = np.hstack([(img * al + g * (1 - al)).astype(np.uint8), (img * al + k * (1 - al)).astype(np.uint8)])
    cv2.imwrite(a.out.rsplit('.', 1)[0] + '-check.jpg', chk, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print('ok', a.out, 'доля здания %.2f' % al.mean())


if __name__ == '__main__':
    main()
