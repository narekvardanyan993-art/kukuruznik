#!/usr/bin/env python3
"""kadr — один скрипт подготовки кадра (T20, 23.12): живая съёмка или старый снимок → клип 1080×1920, 60 к/с, без звука,
одного тёплого светлого вида (бумага «живой карты»). Настройки вида — content/look/kadr.json (одни на все ролики).

  python3 tools/kadr.py one  вход.mp4|снимок.jpg --start 3.2 --len 2.5 --poi 0.62,0.40 --out out/kadr/a.mp4 [--prev out/kadr/z.mp4.json]
  python3 tools/kadr.py batch content/look/kadr-demo.json --out out/kadr-demo      # клипы по списку + лист «до / после» + 10 с подряд
  python3 tools/kadr.py sheet out/kadr-demo   |   python3 tools/kadr.py reel out/kadr-demo --total 10
  python3 tools/kadr.py whole снимок.jpg|съёмка.mp4 --out x.png|x.mp4 [--trim 0,0,0,0.024] [--start --len] [--prev]
      # ЦЕЛИКОМ, без вертикального кропа — для сборки роликов content/remotion/sbor (фото на весь экран нельзя);
      # trim срезает полосу архива (pastvu) и поля скана; отказ — увеличение на экране > whole.max_upscale

Что делает:
1. Вход: видео (start, len) или снимок (len — сколько стоит). --poi — точка интереса в долях исходного кадра (x, y).
2. Вертикаль вокруг точки: кроп 9:16 так, чтобы точка легла в окно смысла x 120–880, y 300–1240; не выходит — кроп ближе
   (до max_zoom); всё равно нет — отказ.
3. 24/25/30 к/с → 60: пробует minterpolate на секунде из середины и меряет промежуточные кадры: не мягче оригинала и не
   «два кадра наложены». Плохо — честный повтор кадров. Что выбрано и почему — в отчёте <out>.json.
4. Вид: уровни без мрака (самое тёмное ≥ 9 %, самое светлое не белее бумаги), середина светлая, цвет сдвинут к тону бумаги,
   мягкое зерно; ч/б снимок — тёплая тонировка (тень коричневая → свет бумага). --prev: яркость и цвет подгоняются к соседнему клипу.
5. Отказ с причиной (код 3, mp4 не пишется): короткая сторона < 1080 у видео / < 1000 у снимка, тряска, водяной знак,
   полосы по краям, точка интереса не входит в окно.
Только ffmpeg + numpy + Pillow. Кадр не дорисовывается: режется, масштабируется, красится.
"""
import argparse
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.path.join(ROOT, 'content', 'look', 'kadr.json')
if os.path.isdir(os.path.join(ROOT, '_bin')):  # ffmpeg/ffprobe репозитория — без PATH=$PWD/_bin снаружи
    os.environ['PATH'] = os.path.join(ROOT, '_bin') + os.pathsep + os.environ.get('PATH', '')
STILL_EXT =('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.bmp')
REFUSED = 3


def load_cfg(path=None):
    with open(path or CFG_PATH, encoding='utf-8') as f:
        return json.load(f)


def hex_rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def lum(x):
    x = np.asarray(x, dtype=np.float64)
    return 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]


# ------------------------------------------------------------------ вход

def probe(path):
    if path.lower().endswith(STILL_EXT):
        with Image.open(path) as im:
            w, h = im.size
        return {'kind': 'still', 'w': w, 'h': h, 'fps': None, 'dur': None}
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate,avg_frame_rate:format=duration', '-of', 'json', path],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('kadr: не читается вход %s: %s' % (path, r.stderr.strip()[:200]))
    j = json.loads(r.stdout)
    s = j['streams'][0]
    num, den = (s.get('avg_frame_rate') or s['r_frame_rate']).split('/')
    fps = float(num) / float(den) if float(den) else 0.0
    if not fps:
        num, den = s['r_frame_rate'].split('/')
        fps = float(num) / float(den)
    return {'kind': 'video', 'w': int(s['width']), 'h': int(s['height']), 'fps': round(fps, 3),
            'dur': float(j.get('format', {}).get('duration') or 0)}


def ff_frames(path, start, length, width, fps=None, gray=False, vf_pre='', src_wh=None):
    """Кадры видео как numpy (n, h, w[, 3]) uint8, уменьшенные до ширины width. src_wh — размер кадра после vf_pre."""
    if src_wh is None:
        pr = probe(path)
        src_wh = (pr['w'], pr['h'])
    w = int(width)
    h = max(2, int(round(src_wh[1] * w / src_wh[0] / 2)) * 2)
    pix = 'gray' if gray else 'rgb24'
    vf = (vf_pre + ',' if vf_pre else '') + 'scale=%d:%d:flags=area' % (w, h)
    if fps:
        vf += ',fps=%s' % fps
    cmd = ['ffmpeg', '-v', 'error', '-ss', '%.3f' % start, '-t', '%.3f' % length, '-i', path, '-an', '-vf', vf,
           '-f', 'rawvideo', '-pix_fmt', pix, '-']
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise SystemExit('kadr: ffmpeg не отдал кадры: ' + r.stderr.decode('utf-8', 'replace')[-300:])
    ch = 1 if gray else 3
    n = len(r.stdout) // (w * h * ch)
    a = np.frombuffer(r.stdout[:n * w * h * ch], dtype=np.uint8)
    return a.reshape((n, h, w) if gray else (n, h, w, 3))


def still_rgb(path):
    with Image.open(path) as im:
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA')
            bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, im)
        return np.asarray(im.convert('RGB'))


def small(rgb, width):
    h = int(round(rgb.shape[0] * width / rgb.shape[1]))
    return np.asarray(Image.fromarray(rgb).resize((width, max(2, h)), Image.BILINEAR))


# ------------------------------------------------------------------ проверки (отказ с причиной)

def edge_bands(frames, cfg):
    """Ровные полосы по краям (чёрные или одного цвета), одинаковые на всех кадрах выборки → доли сторон."""
    thick = {'top': [], 'bottom': [], 'left': [], 'right': []}
    for f in frames:
        g = lum(f.astype(np.float64)) if f.ndim == 3 else f.astype(np.float64)
        h, w = g.shape

        def run(lines):
            k = 0
            for ln in lines:
                if ln.std() < 3.0 or (ln.mean() < 26 and ln.std() < 7):
                    k += 1
                else:
                    break
            return k
        thick['top'].append(run(g) / h)
        thick['bottom'].append(run(g[::-1]) / h)
        thick['left'].append(run(g.T) / w)
        thick['right'].append(run(g.T[::-1]) / w)
    t = {k: min(v) for k, v in thick.items()}
    lim = cfg['refuse']['band_frac']
    bad = []
    if t['top'] >= lim and t['bottom'] >= lim:
        bad.append('полосы сверху и снизу (%.1f %% и %.1f %% высоты)' % (100 * t['top'], 100 * t['bottom']))
    if t['left'] >= lim and t['right'] >= lim:
        bad.append('полосы слева и справа (%.1f %% и %.1f %% ширины)' % (100 * t['left'], 100 * t['right']))
    return t, bad


def _shift(a, b):
    """Сдвиг b относительно a фазовой корреляцией, с долей пикселя (параболой по пику)."""
    h, w = a.shape
    win = np.outer(np.hanning(h), np.hanning(w))
    fa, fb = np.fft.fft2((a - a.mean()) * win), np.fft.fft2((b - b.mean()) * win)
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-9
    c = np.fft.ifft2(r).real
    y, x = np.unravel_index(np.argmax(c), c.shape)

    def sub(cm, c0, cp):
        d = cm - 2 * c0 + cp
        return 0.0 if abs(d) < 1e-12 else 0.5 * (cm - cp) / d
    dy = y + sub(c[(y - 1) % h, x], c[y, x], c[(y + 1) % h, x])
    dx = x + sub(c[y, (x - 1) % w], c[y, x], c[y, (x + 1) % w])
    if dy > h / 2:
        dy -= h
    if dx > w / 2:
        dx -= w
    return -dx, -dy


def shake(gray, fps, cfg):
    """Дрожь камеры: путь кадра (сумма сдвигов) минус сглаженный путь (окно 0,5 с), RMS в ‰ ширины. Проводка не в счёт."""
    if len(gray) < 8:
        return 0.0, []
    g = gray.astype(np.float64)
    d = np.array([_shift(g[i], g[i + 1]) for i in range(len(g) - 1)])
    path = np.cumsum(d, axis=0)
    k = max(3, int(round(fps * 0.5)) | 1)
    pad = np.pad(path, ((k // 2, k // 2), (0, 0)), mode='edge')
    ker = np.ones(k) / k
    sm = np.stack([np.convolve(pad[:, j], ker, mode='valid') for j in range(2)], axis=1)
    jit = path - sm
    rms = float(np.sqrt((jit ** 2).sum(axis=1).mean()))
    pm = 1000.0 * rms / g.shape[2]
    bad = ['тряска камеры: дрожь %.1f ‰ ширины (можно ≤ %.1f ‰)' % (pm, cfg['refuse']['shake_permille'])] \
        if pm > cfg['refuse']['shake_permille'] else []
    return round(pm, 2), bad


def watermark(frames, cfg):
    """Водяной знак: в углу неподвижные чёткие края, когда фон под ними движется. Неподвижный кадр — не проверяется."""
    g = np.stack([lum(f.astype(np.float64)) for f in frames])
    sd = g.std(axis=0)
    mean = g.mean(axis=0)
    gy, gx = np.gradient(mean)
    grad = np.hypot(gx, gy)
    h, w = mean.shape
    cy0, cy1, cx0, cx1 = int(h * .3), int(h * .7), int(w * .3), int(w * .7)
    moving = float((sd[cy0:cy1, cx0:cx1] > 8).mean())
    if moving < 0.25:
        return None, []
    # полупрозрачный знак тоже «дышит» вместе с фоном, но слабее: неподвижнее фона рядом и с чёткими краями в среднем кадре
    cand = (sd < np.maximum(4.0, 0.6 * np.median(sd))) & (grad > 18)
    # плитки 12 % × 8 % по полосам у краёв (верх и низ по 22 %, бока по 18 %): знак стоков обычно у края
    tw, th = max(8, int(w * .12)), max(6, int(h * .08))
    best, where = 0.0, None
    for y0 in range(0, h - th + 1, th // 2):
        for x0 in range(0, w - tw + 1, tw // 2):
            cy, cx = y0 + th / 2, x0 + tw / 2
            if not (cy < h * .22 or cy > h * .78 or cx < w * .18 or cx > w * .82):
                continue
            ts, tc = sd[y0:y0 + th, x0:x0 + tw], cand[y0:y0 + th, x0:x0 + tw]
            rest = ts[~tc]
            if rest.size == 0 or (rest > 8).mean() < 0.5:
                continue                   # фон плитки сам стоит (небо, стена при неподвижной камере) — не знак
            dens = float(cand[y0:y0 + th, x0:x0 + tw].mean())
            if dens > best:
                best = dens
                where = ('сверху' if cy < h * .22 else 'снизу' if cy > h * .78 else 'по центру') + \
                        (' слева' if cx < w * .33 else ' справа' if cx > w * .67 else ' посередине')
    lim = cfg['refuse']['watermark_density']
    bad = ['водяной знак %s (неподвижные чёткие края — %.0f %% участка у края, фон под ними движется)' % (where, 100 * best)] if best > lim else []
    return round(best, 3), bad


# ------------------------------------------------------------------ вертикаль вокруг точки интереса

def crop_rect(W, H, poi, cfg):
    O = cfg['out']
    win = cfg['window']
    tx, ty = (win['x0'] + win['x1']) / 2 / O['w'], (win['y0'] + win['y1']) / 2 / O['h']
    ar = O['w'] / O['h']
    if W / H > ar:
        ch0, cw0 = H, H * ar
    else:
        cw0, ch0 = W, W / ar
    px, py = poi[0] * W, poi[1] * H
    z = 1.0
    while True:
        cw, ch = cw0 / z, ch0 / z
        x = min(max(px - tx * cw, 0), W - cw)
        y = min(max(py - ty * ch, 0), H - ch)
        ox, oy = (px - x) / cw * O['w'], (py - y) / ch * O['h']
        inside = win['x0'] <= ox <= win['x1'] and win['y0'] <= oy <= win['y1']
        if inside or z * cfg['crop']['zoom_step'] > cfg['crop']['max_zoom'] + 1e-9:
            break
        z *= cfg['crop']['zoom_step']
    cw, ch, x, y = int(round(cw / 2) * 2), int(round(ch / 2) * 2), int(round(x)), int(round(y))
    x, y = min(x, W - cw), min(y, H - ch)
    return {'x': x, 'y': y, 'w': cw, 'h': ch, 'zoom': round(z, 3), 'poi_out': [round(ox), round(oy)], 'inside': inside,
            'upscale': round(O['h'] / ch, 3)}


# ------------------------------------------------------------------ вид (3D LUT)

def stats(rgb):
    x = rgb.reshape(-1, 3).astype(np.float64) / 255.0
    L = lum(x)
    mx, mn = x.max(axis=1), x.min(axis=1)
    sat = np.where(mx > 0.04, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    m = x.mean(axis=0)
    return {'p1': float(np.percentile(L, 1)), 'p50': float(np.percentile(L, 50)), 'p995': float(np.percentile(L, 99.5)),
            'mean': [round(float(v), 4) for v in m], 'lum': round(float(L.mean()), 4), 'sat': round(float(sat.mean()), 4),
            'tint': [round(float(v), 4) for v in (m / max(lum(m), 1e-6))]}


def look_fn(st, cfg, prev=None):
    """Функция RGB 0…1 → RGB 0…1: уровни, светлая середина, тёплый сдвиг к бумаге, ч/б → тонировка; подгонка к соседу."""
    lk = cfg['look']
    paper, shadow = hex_rgb(lk['paper']), hex_rgb(lk['shadow_tone'])
    black, white = lk['black'], min(lk['white'], float(lum(paper)) + 0.08)
    lo, hi = st['p1'], max(st['p995'], st['p1'] + 0.05)
    med = min(max((st['p50'] - lo) / (hi - lo), 0.05), 0.95)
    gam = math.log(lk['mid']) / math.log(med)
    gam = min(max(gam, 0.45), 1.8)
    bw = st['sat'] < lk['bw_sat']
    dark = shadow * (black / float(lum(shadow)))
    tint_paper = paper / float(lum(paper))
    cur_tint = np.array(st['tint'])
    gains = (tint_paper / np.maximum(cur_tint, 1e-3)) ** lk['warm']
    gains /= float(lum(gains))

    def f(x):
        x = np.clip((np.asarray(x, dtype=np.float64) - lo) / (hi - lo), 0, 1)
        if bw:
            # три опоры: тёмное (не чернее black) → тёплая тень → бумага, чтобы середина была заметно тёплой
            l = (lum(x) ** gam)[..., None]
            m = 0.45
            y = np.where(l < m, dark + (shadow - dark) * (l / m), shadow + (paper - shadow) * ((l - m) / (1 - m)))
        else:
            x = x ** gam
            x = x * gains
            L = lum(x)[..., None]
            x = L + lk['sat'] * (x - L)
            # светлое — к бумаге, тёмное — к тёплой тени (тот же цвет, что у ч/б тонировки)
            Lc = np.clip(L, 0, 1)
            w_hi = lk.get('tone_hi', 0) * np.clip((Lc - 0.55) / 0.45, 0, 1) ** 1.5
            w_lo = lk.get('tone_lo', 0) * np.clip(1 - Lc / 0.45, 0, 1) ** 1.5
            x = x * (1 - w_hi - w_lo) + (paper * (Lc / float(lum(paper)))) * w_hi + (shadow * (Lc / float(lum(shadow)))) * w_lo
            y = black + (white - black) * np.clip(x, 0, 1)
        return np.clip(y, 0, 1)

    if prev is None:
        return f, {'bw': bool(bw), 'gamma': round(gam, 3), 'gains': [round(float(v), 3) for v in gains], 'match': None}

    # подгонка к соседнему клипу: средняя яркость и средний оттенок — на долю match ближе к соседу
    base = f
    probe_px = np.asarray(st.get('_sample'), dtype=np.float64) if st.get('_sample') is not None else None

    def out_stats(fn):
        y = fn(probe_px)
        m = y.reshape(-1, 3).mean(axis=0)
        return float(lum(m)), m / max(float(lum(m)), 1e-6)
    L0, t0 = out_stats(base)
    Lp, tp = prev['lum'], np.array(prev['tint'])
    k = lk['match']
    Lt = L0 + k * (Lp - L0)
    g2 = math.log(max(Lt, 1e-3)) / math.log(max(L0, 1e-3))
    g2 = min(max(g2, 0.7), 1.4)
    if bw:
        c2 = np.ones(3)                    # тонировку ч/б снимка не гасим: подгоняем только яркость
    else:
        tg = (1 - k) * t0 + k * tp
        c2 = tg / np.maximum(t0, 1e-3)
        c2 /= float(lum(c2))

    def f2(x):
        y = base(x) ** g2
        return np.clip(y * c2, 0, 1)
    return f2, {'bw': bool(bw), 'gamma': round(gam, 3), 'gains': [round(float(v), 3) for v in gains],
                'match': {'to': prev.get('name'), 'gamma': round(g2, 3), 'gains': [round(float(v), 3) for v in c2]}}


def write_cube(fn, path, n=33):
    g = np.linspace(0, 1, n)
    b, gg, r = np.meshgrid(g, g, g, indexing='ij')          # R меняется быстрее всех (формат .cube)
    rgb = np.stack([r, gg, b], axis=-1).reshape(-1, 3)
    out = fn(rgb)
    with open(path, 'w') as f:
        f.write('TITLE "kadr"\nLUT_3D_SIZE %d\n' % n)
        for v in out:
            f.write('%.6f %.6f %.6f\n' % tuple(v))


# ------------------------------------------------------------------ 24/25/30 → 60

def _lapvar(g):
    return float((g[1:-1, 2:] + g[1:-1, :-2] + g[2:, 1:-1] + g[:-2, 1:-1] - 4 * g[1:-1, 1:-1]).var())


def fps_choice(path, start, length, src_fps, crop, cfg):
    """Плавно (minterpolate) или честный повтор: замер на секунде из середины отрезка, 270 px по ширине."""
    O = cfg['out']
    if src_fps >= O['fps'] - 1:
        return {'method': 'resample', 'why': 'исходник %.3g к/с — уже ≥ %d' % (src_fps, O['fps'] - 1)}
    seg = min(1.0, length)
    t0 = start + max(0.0, (length - seg) / 2)
    pre = 'crop=%d:%d:%d:%d' % (crop['w'], crop['h'], crop['x'], crop['y'])
    wh = (crop['w'], crop['h'])
    A = ff_frames(path, t0, seg, 270, gray=True, vf_pre=pre, src_wh=wh).astype(np.float64)
    interp = cfg['fps']['interp'].format(fps=O['fps'])
    I = ff_frames(path, t0, seg, 270, gray=True, vf_pre=pre + ',' + interp, src_wh=wh).astype(np.float64)
    if len(A) < 3 or len(I) < 4:
        return {'method': 'repeat', 'why': 'слишком короткий отрезок для замера'}
    ghosts, sharps, n_moving = [], [], 0
    for j in range(len(I)):
        t = j / O['fps'] * src_fps
        a = int(math.floor(t + 1e-6))
        frac = t - a
        if frac < 0.12 or frac > 0.88 or a + 1 >= len(A):
            continue                                       # почти исходный кадр — не промежуточный
        fa, fb, fi = A[a], A[a + 1], I[j]
        d = np.abs(fa - fb)
        ga, gb = np.hypot(*np.gradient(fa)), np.hypot(*np.gradient(fb))
        mv = (d > 12) & ((ga > 10) | (gb > 10))          # движущиеся края: на гладком наложение и сдвиг совпадают
        if mv.mean() < 0.005:
            continue
        n_moving += 1
        blend = fa * (1 - frac) + fb * frac
        ghosts.append(float((np.abs(fi - blend) < 0.25 * d)[mv].mean()))
        sharps.append(_lapvar(fi) / max(1e-6, 0.5 * (_lapvar(fa) + _lapvar(fb))))
    if not n_moving:
        return {'method': 'interp', 'why': 'движения почти нет — промежуточные кадры не портят', 'ghost': None, 'sharp': None}
    g, s = float(np.median(ghosts)), float(np.median(sharps))
    ok = s >= cfg['fps']['min_sharp'] and g <= cfg['fps']['max_ghost']
    why = 'промежуточные кадры: резкость %.2f от исходных (нужно ≥ %.2f), похожих на наложение %.0f %% (можно ≤ %.0f %%)' % (
        s, cfg['fps']['min_sharp'], 100 * g, 100 * cfg['fps']['max_ghost'])
    return {'method': 'interp' if ok else 'repeat', 'why': why, 'ghost': round(g, 3), 'sharp': round(s, 3)}


# ------------------------------------------------------------------ один клип

def make_clip(src, out, start=0.0, length=2.5, poi=(0.5, 0.5), prev=None, cfg=None, name=None, quiet=False):
    cfg = cfg or load_cfg()
    O = cfg['out']
    pr = probe(src)
    rep = {'name': name or os.path.splitext(os.path.basename(out))[0], 'src': os.path.relpath(src, ROOT) if src.startswith(ROOT) else src,
           'kind': pr['kind'], 'size': [pr['w'], pr['h']], 'fps_src': pr['fps'], 'start': start, 'len': length,
           'poi': list(poi), 'refused': [], 'checks': {}}
    short = min(pr['w'], pr['h'])
    need = cfg['refuse']['min_short_video' if pr['kind'] == 'video' else 'min_short_still']
    if short < need:
        rep['refused'].append('мало точек: короткая сторона %d (нужно ≥ %d для %s)' % (short, need, 'видео' if pr['kind'] == 'video' else 'снимка'))

    if pr['kind'] == 'video':
        if pr['dur'] and start + length > pr['dur'] + 0.05:
            rep['refused'].append('отрезок %.2f–%.2f с за концом видео (%.2f с)' % (start, start + length, pr['dur']))
        sample_n = 12
        sfps = max(sample_n / max(length, 0.1), 0.5)
        samp = ff_frames(src, start, length, 480, fps='%.4f' % sfps, src_wh=(pr['w'], pr['h']))
        mot = ff_frames(src, start, min(length, 3.0), 640, gray=True, src_wh=(pr['w'], pr['h']))
        rep['checks']['bands'], bad = edge_bands(samp, cfg)
        rep['refused'] += bad
        rep['checks']['shake_permille'], bad = shake(mot, pr['fps'], cfg)
        rep['refused'] += bad
        rep['checks']['watermark'], bad = watermark(samp, cfg)
        if rep['checks']['watermark'] is None:
            rep['checks']['watermark'] = 'не проверено: кадр почти неподвижен'
        rep['refused'] += bad
        sw = samp.shape[2]
    else:
        img = still_rgb(src)
        samp = small(img, 480)[None]
        rep['checks']['bands'], bad = edge_bands(samp, cfg)
        rep['refused'] += bad
        rep['checks']['watermark'] = 'у снимка не проверяется'
        sw = samp.shape[2]

    crop = crop_rect(pr['w'], pr['h'], poi, cfg)
    rep['crop'] = crop
    if not crop['inside']:
        rep['refused'].append('точка интереса не входит в окно смысла даже при кропе ×%.2f (вышла в %d, %d)' % (crop['zoom'], *crop['poi_out']))

    if rep['refused']:
        rep['out'] = None
        _write_json(out + '.json', rep)
        if not quiet:
            print('kadr: ОТКАЗ %s — %s' % (rep['name'], '; '.join(rep['refused'])))
        return rep

    # выборка для вида — та же вырезка
    k = sw / pr['w']
    cx, cy, cw, ch = [int(round(v * k)) for v in (crop['x'], crop['y'], crop['w'], crop['h'])]
    cs = samp[:, cy:cy + ch, cx:cx + cw].reshape(-1, 3)
    st = stats(cs)
    st['_sample'] = cs[:: max(1, len(cs) // 40000)].astype(np.float64) / 255.0
    fn, info = look_fn(st, cfg, prev)
    rep['look'] = info
    rep['stats_in'] = {k2: v for k2, v in st.items() if k2 != '_sample'}
    y = fn(st['_sample'])
    m = y.mean(axis=0)
    rep['stats_out'] = {'lum': round(float(lum(m)), 4), 'tint': [round(float(v), 4) for v in m / max(float(lum(m)), 1e-6)],
                        'min': round(float(lum(y).min()), 4), 'max': round(float(lum(y).max()), 4)}

    tmp = tempfile.mkdtemp(prefix='kadr-')
    try:
        cube = os.path.join(tmp, 'look.cube')
        write_cube(fn, cube)
        cropf = 'crop=%d:%d:%d:%d' % (crop['w'], crop['h'], crop['x'], crop['y'])
        tail = 'scale=%d:%d:flags=lanczos,setsar=1,noise=alls=%d:allf=t,format=yuv420p' % (O['w'], O['h'], cfg['look']['grain'])
        lut = "lut3d=file='%s'" % cube.replace("'", "\\'")
        if pr['kind'] == 'video':
            fc = fps_choice(src, start, length, pr['fps'], crop, cfg)
            rep['fps'] = fc
            mid = cfg['fps']['interp'].format(fps=O['fps']) if fc['method'] == 'interp' else 'fps=%d' % O['fps']
            vf = ','.join([cropf, lut, mid, tail])
            tin = length + 0.3 if not pr['dur'] else min(length + 0.3, max(length, pr['dur'] - start))   # запас: minterpolate съедает хвост
            cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % start, '-t', '%.3f' % tin, '-i', src]
        else:
            rep['fps'] = {'method': 'still', 'why': 'снимок стоит весь клип (движение только со смыслом)'}
            vf = ','.join([cropf, lut, tail])
            cmd = ['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', str(O['fps']), '-t', '%.3f' % length, '-i', src]
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        cmd += ['-an', '-vf', vf, '-r', str(O['fps']), '-frames:v', str(int(round(length * O['fps']))), '-c:v', 'libx264', '-preset', 'medium',
                '-crf', str(O['crf']), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit('kadr: ffmpeg упал на %s: %s' % (src, r.stderr[-400:]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    q = probe(out)
    rep['out'] = os.path.relpath(out, ROOT) if os.path.abspath(out).startswith(ROOT) else out
    rep['out_check'] = {'size': [q['w'], q['h']], 'fps': q['fps'], 'dur': round(q['dur'], 3)}
    _write_json(out + '.json', rep)
    if not quiet:
        print('kadr: %s → %s (%s, %s)' % (rep['name'], out, 'ч/б тонировка' if info['bw'] else 'цвет', rep['fps']['method']))
    return rep


# ------------------------------------------------------------------ целиком (для сборки роликов sbor: фото на весь экран нельзя)

def fit_box(w, h, box):
    k = min(box[0] / w, box[1] / h)
    return int(round(w * k / 2) * 2), int(round(h * k / 2) * 2), k


def make_whole(src, out, start=0.0, length=2.5, trim=(0, 0, 0, 0), prev=None, cfg=None, name=None, box=None, quiet=False):
    """Снимок или съёмка ЦЕЛИКОМ (без вертикального кропа) тем же видом: снимок → PNG в разрешении источника (≤ long_max),
    съёмка → mp4 60 к/с размером вписанного в box. trim — доли (слева, сверху, справа, снизу): срезать подпись архива
    (полоса pastvu) или поля скана, не сам снимок. Отказ: увеличение на экране > max_upscale, полосы, тряска, водяной знак."""
    cfg = cfg or load_cfg()
    O, WH = cfg['out'], cfg['whole']
    box = tuple(box or WH['box'])
    pr = probe(src)
    l, t, r, b = trim
    x0, y0 = int(round(l * pr['w'])), int(round(t * pr['h']))
    tw = int((pr['w'] - x0 - int(round(r * pr['w']))) // 2 * 2)
    th = int((pr['h'] - y0 - int(round(b * pr['h']))) // 2 * 2)
    dw, dh, k = fit_box(tw, th, box)
    rep = {'name': name or os.path.splitext(os.path.basename(out))[0], 'mode': 'whole',
           'src': os.path.relpath(src, ROOT) if os.path.abspath(src).startswith(ROOT) else src,
           'kind': pr['kind'], 'size': [pr['w'], pr['h']], 'trim': list(trim), 'trimmed': [tw, th], 'fps_src': pr['fps'],
           'start': start, 'len': length, 'display': [dw, dh], 'upscale': round(k, 3), 'refused': [], 'checks': {}}
    if k > WH['max_upscale']:
        rep['refused'].append('мало точек: на экране %d×%d из %d×%d — увеличение ×%.2f (можно ≤ ×%.2f)' % (dw, dh, tw, th, k, WH['max_upscale']))
    cropd = {'x': x0, 'y': y0, 'w': tw, 'h': th}
    if pr['kind'] == 'video':
        if pr['dur'] and start + length > pr['dur'] + 0.05:
            rep['refused'].append('отрезок %.2f–%.2f с за концом видео (%.2f с)' % (start, start + length, pr['dur']))
        pre = 'crop=%d:%d:%d:%d' % (tw, th, x0, y0)
        samp = ff_frames(src, start, length, 480, fps='%.4f' % max(12 / max(length, 0.1), 0.5), vf_pre=pre, src_wh=(tw, th))
        mot = ff_frames(src, start, min(length, 3.0), 640, gray=True, vf_pre=pre, src_wh=(tw, th))
        rep['checks']['bands'], bad = edge_bands(samp, cfg)
        rep['refused'] += bad
        rep['checks']['shake_permille'], bad = shake(mot, pr['fps'], cfg)
        rep['refused'] += bad
        rep['checks']['watermark'], bad = watermark(samp, cfg)
        rep['refused'] += bad
    else:
        img = still_rgb(src)[y0:y0 + th, x0:x0 + tw]
        samp = small(img, 480)[None]
        rep['checks']['bands'], bad = edge_bands(samp, cfg)
        rep['refused'] += bad
    if rep['refused']:
        rep['out'] = None
        _write_json(out + '.json', rep)
        if not quiet:
            print('kadr: ОТКАЗ %s — %s' % (rep['name'], '; '.join(rep['refused'])))
        return rep
    cs = samp.reshape(-1, 3)
    st = stats(cs)
    st['_sample'] = cs[:: max(1, len(cs) // 40000)].astype(np.float64) / 255.0
    fn, info = look_fn(st, cfg, prev)
    rep['look'] = info
    y = fn(st['_sample'])
    m = y.mean(axis=0)
    rep['stats_out'] = {'lum': round(float(lum(m)), 4), 'tint': [round(float(v), 4) for v in m / max(float(lum(m)), 1e-6)]}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if pr['kind'] == 'still':
        im = Image.fromarray(img)
        lm = WH['long_max']
        if max(im.size) > lm:
            s = lm / max(im.size)
            im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        a = np.asarray(im, dtype=np.float64) / 255.0
        # вид через ту же таблицу 33³, что у видео (одинаковый цвет снимка и съёмки), трилинейно
        n = 33
        g = np.clip(a, 0, 1) * (n - 1)
        i0 = np.minimum(np.floor(g).astype(int), n - 2)
        f = g - i0
        grid = np.linspace(0, 1, n)
        rr, gg, bb = np.meshgrid(grid, grid, grid, indexing='ij')
        L = fn(np.stack([rr, gg, bb], axis=-1).reshape(-1, 3)).reshape(n, n, n, 3)
        res = np.zeros_like(a)
        for dr in (0, 1):
            for dg in (0, 1):
                for db in (0, 1):
                    w = (f[..., 0] if dr else 1 - f[..., 0]) * (f[..., 1] if dg else 1 - f[..., 1]) * (f[..., 2] if db else 1 - f[..., 2])
                    res += w[..., None] * L[i0[..., 0] + dr, i0[..., 1] + dg, i0[..., 2] + db]
        Image.fromarray(np.clip(res * 255 + 0.5, 0, 255).astype(np.uint8)).save(out)
        rep['fps'] = {'method': 'still', 'why': 'снимок; движение — в сборке, только со смыслом'}
        rep['out_check'] = {'size': list(im.size)}
    else:
        tmp = tempfile.mkdtemp(prefix='kadr-')
        try:
            cube = os.path.join(tmp, 'look.cube')
            write_cube(fn, cube)
            fc = fps_choice(src, start, length, pr['fps'], cropd, cfg)
            rep['fps'] = fc
            mid = cfg['fps']['interp'].format(fps=O['fps']) if fc['method'] == 'interp' else 'fps=%d' % O['fps']
            vf = ','.join(['crop=%d:%d:%d:%d' % (tw, th, x0, y0), "lut3d=file='%s'" % cube.replace("'", "\\'"), mid,
                           'scale=%d:%d:flags=lanczos,setsar=1,noise=alls=%d:allf=t,format=yuv420p' % (dw, dh, cfg['look']['grain'])])
            tin = length + 0.3 if not pr['dur'] else min(length + 0.3, max(length, pr['dur'] - start))
            cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % start, '-t', '%.3f' % tin, '-i', src, '-an', '-vf', vf, '-r', str(O['fps']),
                   '-frames:v', str(int(round(length * O['fps']))), '-c:v', 'libx264', '-preset', 'medium', '-crf', str(O['crf']),
                   '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
            rr_ = subprocess.run(cmd, capture_output=True, text=True)
            if rr_.returncode:
                raise SystemExit('kadr: ffmpeg упал на %s: %s' % (src, rr_.stderr[-400:]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        q = probe(out)
        rep['out_check'] = {'size': [q['w'], q['h']], 'fps': q['fps'], 'dur': round(q['dur'], 3)}
    rep['out'] = os.path.relpath(out, ROOT) if os.path.abspath(out).startswith(ROOT) else out
    _write_json(out + '.json', rep)
    if not quiet:
        print('kadr: %s → %s целиком (%s, %s)' % (rep['name'], out, 'ч/б тонировка' if info['bw'] else 'цвет', rep['fps']['method']))
    return rep


# ------------------------------------------------------------------ только снежинки (поверх старого снимка, sbor)

def make_wall(src, out, at, photo, path, box=(732, 912), enlarge=1.6, amp=0.035):
    """Штукатурка из настоящей съёмки, НЕПОДВИЖНАЯ (sbor, move plaster): один кадр src в момент at → самое ровное место стены
    (меньше всего крупных пятен света и тени) → увеличить ×enlarge и оставить только мелкую фактуру (кадр минус размытый кадр:
    пятна уходят) → на ровный светлый тон снимка photo (светлые места вокруг контура path, тот же тёплый цвет) + зерно снимка
    (его самое ровное место, только мелкий шум, зеркальной плиткой). PNG размером box, как карточка (photo кладётся cover).
    Кадр не дорисовывается: фактура и зерно — пиксели съёмки и снимка."""
    from scipy import ndimage as ndi
    W, H = box
    rep = {'name': os.path.splitext(os.path.basename(out))[0], 'mode': 'wall', 'src': os.path.relpath(src, ROOT) if os.path.abspath(src).startswith(ROOT) else src,
           'at': at, 'box': list(box), 'enlarge': enlarge, 'refused': []}
    tmp = tempfile.mkdtemp(prefix='wall-')
    fr = os.path.join(tmp, 'f.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(at), '-i', src, '-frames:v', '1', fr], check=True)
    g = np.asarray(Image.open(fr).convert('L'), dtype=np.float32) / 255.0
    shutil.rmtree(tmp, ignore_errors=True)
    # самое ровное место стены: окно размера box/enlarge с наименьшим разбросом крупных пятен
    ww, wh = int(W / enlarge), int(H / enlarge)
    if ww > g.shape[1] or wh > g.shape[0]:
        rep['refused'].append('кадр меньше окна фактуры')
    low = ndi.gaussian_filter(g, 24)
    hp = g - ndi.gaussian_filter(g, 5 / enlarge)
    chips = ndi.gaussian_filter(hp * hp, 12)              # отбитые куски и трещины: мелкая фактура слишком сильная местами
    best = None
    for y0 in range(0, g.shape[0] - wh + 1, 40):
        for x0 in range(0, g.shape[1] - ww + 1, 40):
            c0 = chips[y0:y0 + wh, x0:x0 + ww]
            s = float(low[y0:y0 + wh, x0:x0 + ww].std()) + 1.5 * float(c0.max() ** 0.5)
            if best is None or s < best[0]:
                best = (s, x0, y0)
    _, x0, y0 = best
    rep['window'] = [x0, y0, ww, wh]
    rep['blotch_std'] = round(best[0], 4)
    crop = Image.fromarray((g[y0:y0 + wh, x0:x0 + ww] * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
    c = np.asarray(crop, dtype=np.float32) / 255.0
    # только мелкая фактура: пятна света и тени уходят (σ 5), квадраты сжатия видео — тоже (σ 1,6)
    fine = ndi.gaussian_filter(c, 1.6) - ndi.gaussian_filter(c, 5)
    fine = fine / (fine.std() + 1e-6)
    fine = np.clip(fine, -1.8, 1.8) * amp
    # снимок как в карточке (cover)
    ph = Image.open(photo).convert('RGB')
    k = max(W / ph.width, H / ph.height)
    ph = ph.resize((max(W, round(ph.width * k)), max(H, round(ph.height * k))), Image.LANCZOS)
    ox, oy = (ph.width - W) // 2, (ph.height - H) // 2
    P = np.asarray(ph.crop((ox, oy, ox + W, oy + H)), dtype=np.float32) / 255.0
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).polygon([(x * W, y * H) for x, y in path], fill=255)
    inside = np.asarray(m, dtype=np.float32) / 255.0
    ring = (ndi.binary_dilation(inside > 0.5, iterations=60) & (inside < 0.5))
    L = P.mean(axis=2)
    px = P[ring]
    lum = px.mean(axis=1)
    light = px[lum >= np.percentile(lum, 85)]
    base = light.mean(axis=0)                           # светлый тёплый тон снимка (известь), не тёмный камень
    rep['base_rgb'] = [round(float(v) * 255, 1) for v in base]
    # зерно снимка: самое ровное место снимка (обычно небо), только мелкий шум, зеркальной плиткой
    gs = 64
    lowP = ndi.gaussian_filter(L, 3)
    bestg = None
    for y1 in range(0, H - gs, 16):
        for x1 in range(0, W - gs, 16):
            s = float(lowP[y1:y1 + gs, x1:x1 + gs].std())
            if bestg is None or s < bestg[0]:
                bestg = (s, x1, y1)
    _, x1, y1 = bestg
    patch = L[y1:y1 + gs, x1:x1 + gs]
    patch = patch - ndi.gaussian_filter(patch, 1.2, mode='reflect')
    tile = np.block([[patch, patch[:, ::-1]], [patch[::-1, :], patch[::-1, ::-1]]])
    grain = np.tile(tile, (H // tile.shape[0] + 1, W // tile.shape[1] + 1))[:H, :W]
    rep['grain_from'] = [x1, y1, gs]
    out_a = np.clip(base[None, None, :] * (1 + fine[..., None]) + grain[..., None], 0, 1)
    rep['out_std'] = round(float(out_a.mean(axis=2).std()), 4)
    rep['blotch_out'] = round(float(ndi.gaussian_filter(out_a.mean(axis=2), 24).std()), 4)
    if rep['blotch_out'] > 0.02:
        rep['refused'].append('крупные пятна в фактуре: %.3f > 0.02' % rep['blotch_out'])
    if not rep['refused']:
        Image.fromarray((out_a * 255).round().astype(np.uint8)).save(out)
    json.dump(rep, open(out + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wall', os.path.basename(out), 'окно', rep['window'], 'тон', rep['base_rgb'], 'пятна', rep['blotch_out'], 'ОТКАЗ: ' + '; '.join(rep['refused']) if rep['refused'] else 'ok')
    return rep


def make_flakes(src, out, start=0.0, length=8.0, box=(732, 912), zoom=1.2, floor=0.13, top=0.45, quiet=False):
    """Снег из настоящей съёмки БЕЗ её фона: кадр минус медиана соседних кадров (неподвижная крыша/стена уходит, остаются
    только летящие снежинки) → серое mp4 60 к/с размером box (кроп той же пропорции из середины, ×zoom). Ложится на снимок
    режимом screen. Ничего не дорисовывается: снежинки — пиксели съёмки. floor — порог шума, top — уровень, который становится белым."""
    pr = probe(src)
    rep = {'name': os.path.splitext(os.path.basename(out))[0], 'mode': 'flakes',
           'src': os.path.relpath(src, ROOT) if os.path.abspath(src).startswith(ROOT) else src,
           'size': [pr['w'], pr['h']], 'fps_src': pr['fps'], 'start': start, 'len': length, 'box': list(box), 'refused': []}
    if pr['kind'] != 'video':
        rep['refused'].append('снег берётся только из съёмки')
    if pr['dur'] and start + length > pr['dur'] + 0.05:
        rep['refused'].append('отрезок %.2f–%.2f с за концом видео (%.2f с)' % (start, start + length, pr['dur']))
    a = box[0] / box[1]
    ch = min(pr['h'], pr['w'] / a) / zoom
    cw = ch * a
    cw, ch = int(cw // 2 * 2), int(ch // 2 * 2)
    if box[1] / ch > 2.0:
        rep['refused'].append('мало точек: снег увеличен ×%.2f (> ×2)' % (box[1] / ch))
    if rep['refused']:
        rep['out'] = None
        _write_json(out + '.json', rep)
        if not quiet:
            print('kadr: ОТКАЗ %s — %s' % (rep['name'], '; '.join(rep['refused'])))
        return rep
    x0, y0 = (pr['w'] - cw) // 2, (pr['h'] - ch) // 2
    rep['crop'] = [x0, y0, cw, ch]
    lo, hi = int(floor * 255), int(top * 255)
    vf = ('crop=%d:%d:%d:%d,format=gray,split[a][b];[b]tmedian=radius=6[bg];[a][bg]blend=all_mode=subtract,'
          "lut=y='clip((val-%d)*255/%d,0,255)',fps=%d,scale=%d:%d:flags=lanczos,format=yuv420p") % (cw, ch, x0, y0, lo, max(1, hi - lo), 60, box[0], box[1])
    cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % start, '-t', '%.3f' % length, '-i', src, '-an', '-filter_complex', vf, '-r', '60',
           '-frames:v', str(int(round(length * 60))), '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('kadr: ffmpeg упал на %s: %s' % (src, r.stderr[-400:]))
    q = probe(out)
    rep['out'] = os.path.relpath(out, ROOT) if os.path.abspath(out).startswith(ROOT) else out
    rep['out_check'] = {'size': [q['w'], q['h']], 'fps': q['fps'], 'dur': round(q['dur'], 3)}
    _write_json(out + '.json', rep)
    if not quiet:
        print('kadr: %s → %s снежинки без фона (кроп %dx%d)' % (rep['name'], out, cw, ch))
    return rep


def _write_json(p, d):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


# ------------------------------------------------------------------ лист «до / после» и 10 с подряд

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def _font(n):
    for p in (FONT, '/System/Library/Fonts/Supplemental/Arial Unicode.ttf', '/Library/Fonts/Arial Unicode.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, n)
    return ImageFont.load_default()


def _frame_of(path, t):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.3f' % t, '-i', path, '-frames:v', '1', '-f', 'image2pipe',
                        '-vcodec', 'png', '-'], capture_output=True)
    from io import BytesIO
    return Image.open(BytesIO(r.stdout)).convert('RGB')


def _wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def sheet(folder, out=None, cfg=None):
    cfg = cfg or load_cfg()
    reps = [json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(os.path.join(folder, '*.mp4.json')))]
    reps.sort(key=lambda r: r.get('order', 0))
    CW, CH, PAD, TXT = 300, 534, 18, 150
    cols = 2
    rows = math.ceil(len(reps) / cols)
    W = PAD + cols * (2 * CW + PAD * 2) + PAD
    H = 70 + rows * (CH + TXT + PAD)
    sh = Image.new('RGB', (W, H), (246, 240, 228))
    d = ImageDraw.Draw(sh)
    f1, f2, f3 = _font(30), _font(19), _font(16)
    d.text((PAD, 18), 'kadr.py — до / после (окно смысла — пунктир, точка интереса — круг)', fill=(40, 30, 22), font=f1)
    win = cfg['window']
    for i, r in enumerate(reps):
        gx = PAD + (i % cols) * (2 * CW + PAD * 2)
        gy = 70 + (i // cols) * (CH + TXT + PAD)
        src = r['src'] if os.path.isabs(r['src']) else os.path.join(ROOT, r['src'])
        if r['kind'] == 'still':
            im = Image.open(src).convert('RGB')
        else:
            im = _frame_of(src, r['start'] + r['len'] / 2)
        k = min(CW / im.width, CH / im.height)
        b = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.BILINEAR)
        cell = Image.new('RGB', (CW, CH), (60, 52, 44))
        ox, oy = (CW - b.width) // 2, (CH - b.height) // 2
        cell.paste(b, (ox, oy))
        cd = ImageDraw.Draw(cell)
        c = r.get('crop')
        if c:
            cd.rectangle([ox + c['x'] * k, oy + c['y'] * k, ox + (c['x'] + c['w']) * k, oy + (c['y'] + c['h']) * k], outline=(255, 214, 90), width=3)
        px, py = ox + r['poi'][0] * im.width * k, oy + r['poi'][1] * im.height * k
        cd.ellipse([px - 7, py - 7, px + 7, py + 7], outline=(200, 65, 43), width=3)
        sh.paste(cell, (gx, gy))
        if r.get('out'):
            op = r['out'] if os.path.isabs(r['out']) else os.path.join(ROOT, r['out'])
            a = _frame_of(op, r['len'] / 2).resize((CW, CH), Image.LANCZOS)
            ad = ImageDraw.Draw(a)
            s = CW / cfg['out']['w']
            for x0 in range(int(win['x0'] * s), int(win['x1'] * s), 10):
                ad.line([x0, win['y0'] * s, x0 + 5, win['y0'] * s], fill=(200, 65, 43), width=2)
                ad.line([x0, win['y1'] * s, x0 + 5, win['y1'] * s], fill=(200, 65, 43), width=2)
            for y0 in range(int(win['y0'] * s), int(win['y1'] * s), 10):
                ad.line([win['x0'] * s, y0, win['x0'] * s, y0 + 5], fill=(200, 65, 43), width=2)
                ad.line([win['x1'] * s, y0, win['x1'] * s, y0 + 5], fill=(200, 65, 43), width=2)
            q = r['crop']['poi_out']
            ad.ellipse([q[0] * s - 7, q[1] * s - 7, q[0] * s + 7, q[1] * s + 7], outline=(200, 65, 43), width=3)
            sh.paste(a, (gx + CW + PAD, gy))
        else:
            box = Image.new('RGB', (CW, CH), (238, 226, 210))
            bd = ImageDraw.Draw(box)
            bd.text((16, 20), 'ОТКАЗ', fill=(170, 40, 30), font=_font(34))
            yy = 76
            for reason in r['refused']:
                for ln in _wrap(bd, '• ' + reason, f2, CW - 30):
                    bd.text((16, yy), ln, fill=(60, 40, 30), font=f2)
                    yy += 26
            sh.paste(box, (gx + CW + PAD, gy))
        ty = gy + CH + 8
        d.text((gx, ty), '%s — %s %d×%d%s' % (r['name'], 'видео' if r['kind'] == 'video' else 'снимок', r['size'][0], r['size'][1],
                                            (', %.3g к/с' % r['fps_src']) if r.get('fps_src') else ''), fill=(40, 30, 22), font=f2)
        lines = []
        if r.get('out'):
            fp = r.get('fps', {})
            meth = {'interp': '60 к/с плавно', 'repeat': '60 к/с повтором кадров', 'resample': '60 к/с', 'still': 'стоит'}.get(fp.get('method'), '')
            lines.append('%s · %s · кроп ×%.2f, увеличение ×%.2f' % ('ч/б → тёплая тонировка' if r['look']['bw'] else 'цвет → к бумаге',
                                                                   meth, r['crop']['zoom'], r['crop']['upscale']))
            if r['look'].get('match'):
                lines.append('подогнан к соседу «%s»' % r['look']['match']['to'])
            if fp.get('why') and r['kind'] == 'video':
                lines += _wrap(d, fp['why'], f3, 2 * CW + PAD)
        if r.get('note'):
            lines += _wrap(d, r['note'], f3, 2 * CW + PAD)
        for j, ln in enumerate(lines[:5]):
            d.text((gx, ty + 28 + j * 21), ln, fill=(90, 70, 55), font=f3)
    out = out or os.path.join(folder, 'sheet.jpg')
    sh.save(out, quality=88)
    return out


def reel(folder, total=10.0, out=None, cfg=None):
    cfg = cfg or load_cfg()
    reps = [json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(os.path.join(folder, '*.mp4.json')))]
    reps = sorted([r for r in reps if r.get('out')], key=lambda r: r.get('order', 0))
    if not reps:
        raise SystemExit('kadr reel: в %s нет принятых клипов' % folder)
    seg = total / len(reps)
    out = out or os.path.join(folder, 'reel-%gs.mp4' % total)
    cmd = ['ffmpeg', '-v', 'error', '-y']
    for r in reps:
        op = r['out'] if os.path.isabs(r['out']) else os.path.join(ROOT, r['out'])
        cmd += ['-t', '%.4f' % min(seg, r['len']), '-i', op]
    fc = ''.join('[%d:v]setpts=PTS-STARTPTS[v%d];' % (i, i) for i in range(len(reps)))
    fc += ''.join('[v%d]' % i for i in range(len(reps))) + 'concat=n=%d:v=1:a=0[o]' % len(reps)
    cmd += ['-filter_complex', fc, '-map', '[o]', '-an', '-r', str(cfg['out']['fps']), '-c:v', 'libx264', '-crf', str(cfg['out']['crf']),
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('kadr reel: ffmpeg: ' + r.stderr[-400:])
    return out


def batch(listfile, outdir, cfg=None):
    """Список клипов по порядку ролика: [{"in", "start", "len", "poi", "name", "note"}]; соседние подгоняются друг к другу."""
    cfg = cfg or load_cfg()
    with open(listfile, encoding='utf-8') as f:
        items = json.load(f)
    items = items['clips'] if isinstance(items, dict) else items
    base = os.path.dirname(os.path.abspath(listfile))
    os.makedirs(outdir, exist_ok=True)
    prev, reps = None, []
    for i, it in enumerate(items):
        src = it['in'] if os.path.isabs(it['in']) else os.path.normpath(os.path.join(ROOT, it['in']))
        if not os.path.exists(src):
            src = os.path.normpath(os.path.join(base, it['in']))
        name = it.get('name') or '%02d' % (i + 1)
        out = os.path.join(outdir, '%02d-%s.mp4' % (i + 1, name))
        r = make_clip(src, out, it.get('start', 0.0), it.get('len', 2.5), tuple(it.get('poi', (0.5, 0.5))), prev, cfg, name)
        r['order'], r['note'] = i, it.get('note')
        _write_json(out + '.json', r)
        reps.append(r)
        if r.get('out'):
            prev = {'name': name, 'lum': r['stats_out']['lum'], 'tint': r['stats_out']['tint']}
    sh = sheet(outdir, cfg=cfg)
    rl = reel(outdir, cfg.get('reel_total', 10.0) if isinstance(cfg.get('reel_total'), (int, float)) else 10.0, cfg=cfg) \
        if any(r.get('out') for r in reps) else None
    report = {'clips': [{'name': r['name'], 'out': r.get('out'), 'refused': r['refused'], 'fps': (r.get('fps') or {}).get('method'),
                         'bw': (r.get('look') or {}).get('bw')} for r in reps], 'sheet': sh, 'reel': rl}
    _write_json(os.path.join(outdir, 'kadr-report.json'), report)
    print('kadr: принято %d из %d; лист %s; подряд %s' % (sum(1 for r in reps if r.get('out')), len(reps), sh, rl))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('one')
    a.add_argument('src')
    a.add_argument('--start', type=float, default=0.0)
    a.add_argument('--len', type=float, default=2.5, dest='length')
    a.add_argument('--poi', default='0.5,0.5')
    a.add_argument('--out', required=True)
    a.add_argument('--prev', help='отчёт <клип>.mp4.json соседнего клипа — подогнать яркость и цвет к нему')
    w = sub.add_parser('whole', help='целиком, без вертикального кропа (для сборки sbor): снимок → PNG, съёмка → mp4')
    w.add_argument('src')
    w.add_argument('--start', type=float, default=0.0)
    w.add_argument('--len', type=float, default=2.5, dest='length')
    w.add_argument('--trim', default='0,0,0,0', help='доли слева,сверху,справа,снизу (полоса архива, поля скана)')
    w.add_argument('--box', default=None, help='ширина,высота места на экране (по умолчанию whole.box)')
    w.add_argument('--out', required=True)
    w.add_argument('--prev')
    fl = sub.add_parser('flakes', help='только снежинки съёмки без её фона (screen поверх снимка, sbor)')
    fl.add_argument('src')
    fl.add_argument('--start', type=float, default=0.0)
    fl.add_argument('--len', type=float, default=8.0, dest='length')
    fl.add_argument('--box', default='732,912')
    fl.add_argument('--out', required=True)
    wl = sub.add_parser('wall', help='неподвижная штукатурка: мелкая фактура кадра съёмки на светлом тоне снимка + его зерно (sbor plaster)')
    wl.add_argument('src')
    wl.add_argument('--at', type=float, default=0.0)
    wl.add_argument('--photo', required=True, help='снимок карточки (как в ней, cover)')
    wl.add_argument('--path', required=True, help='json-файл: контур в долях карточки')
    wl.add_argument('--box', default='732,912')
    wl.add_argument('--out', required=True)
    b = sub.add_parser('batch')
    b.add_argument('list')
    b.add_argument('--out', required=True)
    s = sub.add_parser('sheet')
    s.add_argument('folder')
    r = sub.add_parser('reel')
    r.add_argument('folder')
    r.add_argument('--total', type=float, default=10.0)
    args = ap.parse_args(argv)
    if args.cmd == 'one':
        prev = None
        if args.prev:
            p = json.load(open(args.prev, encoding='utf-8'))
            prev = {'name': p['name'], 'lum': p['stats_out']['lum'], 'tint': p['stats_out']['tint']}
        poi = tuple(float(v) for v in args.poi.split(','))
        rep = make_clip(args.src, args.out, args.start, args.length, poi, prev)
        return REFUSED if rep['refused'] else 0
    if args.cmd == 'whole':
        prev = None
        if args.prev:
            p = json.load(open(args.prev, encoding='utf-8'))
            prev = {'name': p['name'], 'lum': p['stats_out']['lum'], 'tint': p['stats_out']['tint']}
        box = tuple(int(v) for v in args.box.split(',')) if args.box else None
        rep = make_whole(args.src, args.out, args.start, args.length, tuple(float(v) for v in args.trim.split(',')), prev, box=box)
        return REFUSED if rep['refused'] else 0
    if args.cmd == 'wall':
        rep = make_wall(args.src, args.out, args.at, args.photo, json.load(open(args.path, encoding='utf-8')), tuple(int(v) for v in args.box.split(',')))
        return REFUSED if rep['refused'] else 0
    if args.cmd == 'flakes':
        rep = make_flakes(args.src, args.out, args.start, args.length, tuple(int(v) for v in args.box.split(',')))
        return REFUSED if rep['refused'] else 0
    if args.cmd == 'batch':
        batch(args.list, args.out)
        return 0
    if args.cmd == 'sheet':
        print(sheet(args.folder))
        return 0
    if args.cmd == 'reel':
        print(reel(args.folder, args.total))
        return 0


if __name__ == '__main__':
    sys.exit(main())
