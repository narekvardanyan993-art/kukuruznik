#!/usr/bin/env python3
"""Рекламный ролик кофейни из одного json.

    python3 content/clients/kafe/build.py content/clients/kafe/kafe-1.json          # полная сборка
    python3 content/clients/kafe/build.py content/clients/kafe/kafe-1.json --ref    # опорные кадры планов с сеткой
    python3 content/clients/kafe/build.py content/clients/kafe/kafe-1.json --stills 1,4,9   # отдельные кадры

Картинка — только живая съёмка из json; кодом — тонкие линии по предметам (держатся за предмет трекингом),
шкала часов, текст и печать-логотип. Всё сменное (съёмки, название, часы, адрес, цвет, логотип, @) — в json.
Рендер — один процесс Python + ffmpeg; подготовка съёмок — до 4 процессов ffmpeg.
"""
import hashlib, json, math, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
FF = os.path.join(ROOT, '_bin', 'ffmpeg')
FP = os.path.join(ROOT, '_bin', 'ffprobe')
W, H, FPS = 1080, 1920, 60
SAFE = (120, 300, 880, 1240)  # окно смысла x0 y0 x1 y1
CACHE = os.path.join(ROOT, 'work', 'kafe', 'cache')
MAXPROC = 4


def P(p):
    return p if os.path.isabs(p) else os.path.join(ROOT, p)


def hex2rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


# ---------- кривые ----------
def clamp01(x):
    return max(0.0, min(1.0, x))


def ease_out(x):  # быстрый старт, мягкая посадка
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = clamp01(x)
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


# ---------- конфиг ----------
def load(path):
    cfg = json.load(open(path, encoding='utf-8'))
    beats = json.load(open(P(cfg['music']['beats'])))
    period = beats['period']
    t = 0.0
    for s in cfg['shots']:
        s['t0'] = t
        s['dur'] = s['beats'] * period
        t += s['dur']
    cfg['T'] = t
    cfg['period'] = period
    cfg['_path'] = path
    return cfg


def fill(cfg, s):
    """Подстановка {name} {address} … из верхних полей json."""
    if not isinstance(s, str):
        return s
    vals = {k: v for k, v in cfg.items() if isinstance(v, str)}
    vals.update({k: v for k, v in cfg.get('text', {}).items()})
    vals['close'] = cfg['hours']['close']
    try:
        for _ in range(3):  # тексты могут ссылаться на {address} {close}
            s2 = s.format(**vals)
            if s2 == s:
                break
            s = s2
        return s
    except KeyError as e:
        sys.exit(f'нет поля {e} для строки {s!r}')


# ---------- подготовка съёмок ----------
def src_info(src):
    o = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate', '-of', 'json', src], capture_output=True, text=True, check=True)
    s = json.loads(o.stdout)['streams'][0]
    a, b = s['r_frame_rate'].split('/')
    return s['width'], s['height'], float(a) / float(b)


def prep_shot(cfg, i, s, pad):
    src = P(s['src'])
    sw, sh, sfps = src_info(src)
    crop = s.get('crop')
    if not crop:  # центр 9:16
        if sw / sh > W / H:
            cw = round(sh * W / H)
            crop = [(sw - cw) // 2, 0, cw, sh]
        else:
            ch = round(sw * H / W)
            crop = [0, (sh - ch) // 2, sw, ch]
    speed = s.get('speed', 1.0)
    g = cfg.get('grade', {})
    eq = s.get('eq', '')
    need = (s['dur'] + pad) * speed + 0.2
    vf = [f'crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}', f'scale={W}:{H}:flags=lanczos',
          f"eq=contrast={g.get('contrast', 1.04)}:saturation={g.get('saturation', 1.06)}" + (':' + eq if eq else ''),
          f"colorbalance=rs={g.get('warm', .04)}:bs={-g.get('warm', .04)}:rm={g.get('warm', .04) * .6}:bm={-g.get('warm', .04) * .6}"]
    if speed != 1.0:
        vf.append(f'setpts=PTS/{speed}')
    if abs(sfps * speed - FPS) > 0.5:
        vf.append(f'minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1')
    else:
        vf.append(f'fps={FPS}')
    key = hashlib.sha1(json.dumps([src, os.path.getmtime(src), s['in'], need, vf]).encode()).hexdigest()[:12]
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(CACHE, f'{key}.mp4')
    if not os.path.exists(out):
        tmp = out + '.part.mp4'
        t0 = time.time()
        subprocess.run([FF, '-v', 'error', '-y', '-ss', str(s['in']), '-t', f'{need:.3f}', '-i', src, '-an',
                        '-vf', ','.join(vf), '-frames:v', str(int((s['dur'] + pad) * FPS) + 2),
                        '-c:v', 'libx264', '-preset', 'fast', '-crf', '12', '-pix_fmt', 'yuv420p', tmp], check=True)
        os.replace(tmp, out)
        print(f'  план {i} ({os.path.basename(src)}) готов за {time.time() - t0:.0f} с', flush=True)
    s['_file'] = out
    return out


def prep_all(cfg):
    pad = 0.8
    with ThreadPoolExecutor(MAXPROC) as ex:
        list(ex.map(lambda a: prep_shot(cfg, a[0], a[1], pad), enumerate(cfg['shots'])))


class Reader:
    def __init__(self, path, w=W, h=H, gray=False):
        self.w, self.h, self.gray = w, h, gray
        vf = [] if (w, h) == (W, H) else ['-vf', f'scale={w}:{h}']
        self.p = subprocess.Popen([FF, '-v', 'error', '-i', path, *vf, '-f', 'rawvideo', '-pix_fmt',
                                   'gray' if gray else 'rgb24', '-'], stdout=subprocess.PIPE)
        self.n = 0
        self.last = None

    def next(self):
        sz = self.w * self.h * (1 if self.gray else 3)
        b = self.p.stdout.read(sz)
        if len(b) < sz:
            return self.last  # конец файла: держим последний кадр (пад 0,8 с, сюда не доходим)
        a = np.frombuffer(b, np.uint8).reshape(self.h, self.w, *(() if self.gray else (3,)))
        self.last = a
        self.n += 1
        return a

    def close(self):
        try:
            self.p.stdout.close()
            self.p.kill()
        except Exception:
            pass


# ---------- трекинг ----------
def track(s, nframes):
    """2×3 матрицы (кадр 0 плана → кадр k) по точкам в рамке s['track'] (координаты 1080×1920)."""
    box = s.get('track')
    eye = np.array([[1, 0, 0], [0, 1, 0]], np.float64)
    if not box:
        return [eye] * nframes
    sc = 0.5
    r = Reader(s['_file'], W // 2, H // 2, gray=True)
    f0 = r.next().copy()
    m = np.zeros_like(f0)
    x0, y0, x1, y1 = [int(v * sc) for v in box]
    m[max(0, y0):y1, max(0, x0):x1] = 255
    if s.get('track_hole'):  # жидкость, пар — точки там плывут, их не брать
        hx0, hy0, hx1, hy1 = [int(v * sc) for v in s['track_hole']]
        m[max(0, hy0):hy1, max(0, hx0):hx1] = 0
    p0 = cv2.goodFeaturesToTrack(f0, 300, 0.01, 6, mask=m)
    if p0 is None or len(p0) < 6:
        print('  ! трекинг: мало точек, линия стоит', box)
        r.close()
        return [eye] * nframes
    base = p0.reshape(-1, 2)
    cur = p0.copy()
    alive = np.ones(len(base), bool)
    prev = f0
    mats = [eye]
    model = s.get('track_model', 'similarity')
    for k in range(1, nframes):
        f = r.next()
        nxt, st, err = cv2.calcOpticalFlowPyrLK(prev, f, cur, None, winSize=(21, 21), maxLevel=3)
        st = st.reshape(-1).astype(bool)
        alive &= st
        cur = nxt
        prev = f.copy()
        a = base[alive]
        b = cur.reshape(-1, 2)[alive]
        M = None
        if len(a) >= 6:
            if model == 'translate':
                d = np.median(b - a, axis=0)
                M = np.array([[1, 0, d[0]], [0, 1, d[1]]], np.float64)
            else:
                M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=2.0)
        if M is None:
            M = mats[-1].copy()
        else:
            M = M.copy()
            M[:, 2] /= sc
        mats.append(M)
    r.close()
    # сглаживание по времени (без запаздывания: центрированное окно 7 кадров)
    A = np.array(mats)
    S = A.copy()
    k = 3
    for i in range(len(A)):
        S[i] = A[max(0, i - k):i + k + 1].mean(0)
    return list(S)


# ---------- кривые-линии ----------
def catmull(pts, closed, step=2.5):
    pts = np.array(pts, np.float64)
    if closed:
        pts = np.vstack([pts, pts[:3]])
        seq = range(1, len(pts) - 2)
    else:
        pts = np.vstack([pts[0] * 2 - pts[1], pts, pts[-1] * 2 - pts[-2]])
        seq = range(1, len(pts) - 2)
    out = []
    for i in seq:
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        n = max(4, int(np.linalg.norm(p2 - p1) / step))
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[seq[-1] + 1])
    return np.array(out)


def apply(M, pts):
    return pts @ M[:, :2].T + M[:, 2]


GRAIN = None


def grain():
    global GRAIN
    if GRAIN is None:
        rng = np.random.default_rng(7)
        g = rng.random((H, W)).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 0.8)
        g = (g - g.min()) / (g.max() - g.min())
        GRAIN = 0.55 + 0.45 * g
    return GRAIN


def stroke(mask, pts, upto, width, taper=True):
    """Рисует часть ломаной (доля upto 0..1) с нажимом пера: тоньше на концах."""
    n = len(pts)
    k = int(round(upto * (n - 1)))
    if k < 1:
        return
    chunk = 6
    for a in range(0, k, chunk):
        b = min(k, a + chunk)
        s = (a + b) / 2 / max(1, n - 1)
        w = width * (0.45 + 0.55 * math.sin(math.pi * clamp01(s)) ** 0.5) if taper else width
        seg = np.round(pts[a:b + 1] * 16).astype(np.int32)
        cv2.polylines(mask, [seg], False, 255, max(1, int(round(w))), cv2.LINE_AA, shift=4)


def comp(frame, mask, color, alpha=1.0, shadow=0.45, grainy=True):
    """Меловая линия/печать на кадр: мягкая тень снизу + цвет по маске с зерном."""
    if alpha <= 0:
        return
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return
    y0, y1 = max(0, ys.min() - 24), min(H, ys.max() + 30)
    x0, x1 = max(0, xs.min() - 24), min(W, xs.max() + 30)
    m = mask[y0:y1, x0:x1].astype(np.float32) / 255
    sh = cv2.GaussianBlur(m, (0, 0), 5)
    sh = np.roll(np.roll(sh, 4, 0), 2, 1) * shadow * alpha
    a = m * (grain()[y0:y1, x0:x1] if grainy else 1) * alpha
    reg = frame[y0:y1, x0:x1]
    reg *= (1 - sh)[..., None]
    reg[:] = reg * (1 - a[..., None]) + color * a[..., None]


# ---------- текст ----------
class Fonts:
    def __init__(self, cfg):
        f = cfg['fonts']
        self.arm = P(f['arm'])
        self.lat = P(f['lat'])
        self.cache = {}

    def get(self, which, size, weight):
        key = (which, size, weight)
        if key not in self.cache:
            ft = ImageFont.truetype(self.arm if which == 'arm' else self.lat, size)
            try:
                ft.set_variation_by_axes([weight])
            except Exception:
                pass
            self.cache[key] = ft
        return self.cache[key]


def is_arm(ch):
    return 0x0530 <= ord(ch) <= 0x058F or 0xFB13 <= ord(ch) <= 0xFB17


def runs(text):
    out = []
    for ch in text:
        w = 'arm' if is_arm(ch) else 'lat'
        if out and out[-1][0] == w:
            out[-1][1] += ch
        else:
            out.append([w, ch])
    return out


def text_sprite(F, text, size, weight=500, color=(247, 239, 226), track=0, shadow=True):
    """RGBA-картинка строки (армянский + латиница/цифры), тень мягкая многослойная."""
    rs = runs(text)
    widths = []
    for w, s in rs:
        ft = F.get(w, size, weight)
        widths.append(ft.getlength(s) + track * len(s))
    tw = int(sum(widths)) + 2
    pad = int(size * 0.5)
    hh = int(size * 1.6)
    im = Image.new('L', (tw + 2 * pad, hh + 2 * pad), 0)
    d = ImageDraw.Draw(im)
    x = pad
    base = pad + int(size * 1.15)
    for (w, s), ww in zip(rs, widths):
        ft = F.get(w, size, weight)
        if track:
            for ch in s:
                d.text((x, base), ch, font=ft, fill=255, anchor='ls')
                x += ft.getlength(ch) + track
        else:
            d.text((x, base), s, font=ft, fill=255, anchor='ls')
            x += ww
    bb = im.getbbox()
    a = np.asarray(im, np.float32) / 255
    rgba = np.zeros(a.shape + (4,), np.float32)
    rgba[..., :3] = color
    rgba[..., 3] = a
    sh = None
    if shadow:
        s1 = cv2.GaussianBlur(a, (0, 0), size * 0.05 + 1)
        s2 = cv2.GaussianBlur(a, (0, 0), size * 0.18 + 2)
        sh = np.clip(np.roll(s1, int(size * .03) + 1, 0) * .45 + np.roll(s2, int(size * .07) + 2, 0) * .35, 0, 1)
    return {'rgba': rgba, 'shadow': sh, 'bbox': bb, 'w': tw, 'pad': pad, 'base': base}


def blit(frame, spr, cx, cy, alpha=1.0, reveal=None, dy=0.0, used=None, label=''):
    """Кладёт спрайт центром по видимой рамке в (cx, cy). reveal: ('x', доля) — проявление слева направо мягким краем;
    ('y', доля) — снизу вверх."""
    if alpha <= 0.001:
        return
    rgba, sh = spr['rgba'], spr['shadow']
    bx0, by0, bx1, by1 = spr['bbox']
    h, w = rgba.shape[:2]
    ox = int(round(cx - (bx0 + bx1) / 2))
    oy = int(round(cy - (by0 + by1) / 2 + dy))
    a = rgba[..., 3].copy()
    s = sh.copy() if sh is not None else None
    if reveal:
        ax, p = reveal
        if ax == 'x':
            edge = bx0 + (bx1 - bx0 + 60) * p - 30
            ramp = np.clip((edge - np.arange(w)) / 30 + 0.5, 0, 1)[None, :]
        else:
            edge = by1 - (by1 - by0 + 40) * p + 20
            ramp = np.clip((np.arange(h) - edge) / 16 + 0.5, 0, 1)[:, None]
        a *= ramp
        if s is not None:
            s *= ramp
    fx0, fy0 = max(0, ox), max(0, oy)
    fx1, fy1 = min(W, ox + w), min(H, oy + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    sl = (slice(fy0 - oy, fy1 - oy), slice(fx0 - ox, fx1 - ox))
    reg = frame[fy0:fy1, fx0:fx1]
    if s is not None:
        reg *= (1 - s[sl] * alpha)[..., None]
    aa = (a[sl] * alpha)[..., None]
    reg[:] = reg * (1 - aa) + rgba[sl][..., :3] * aa
    if used is not None:
        used.append((label, ox + bx0, oy + by0, ox + bx1, oy + by1))


# ---------- печать-логотип ----------
def seal_sprite(F, cfg, r):
    """Круглая печать: двойное кольцо, название в центре, строки по дуге. Возвращает 2 маски: кольцо и надписи."""
    S = int(r * 2 + 40)
    c = S / 2
    ring = np.zeros((S, S), np.uint8)
    cv2.circle(ring, (int(c * 16), int(c * 16)), int(r * 16), 255, 5, cv2.LINE_AA, shift=4)
    cv2.circle(ring, (int(c * 16), int(c * 16)), int((r - 16) * 16), 255, 2, cv2.LINE_AA, shift=4)
    im = Image.new('L', (S, S), 0)
    d = ImageDraw.Draw(im)
    name = fill(cfg, '{name}')
    size = 84
    while True:
        ft = F.get('arm', size, 700)
        if ft.getlength(name) < r * 1.5 or size < 30:
            break
        size -= 2
    d.text((c, c + 6), name, font=ft, fill=255, anchor='mm')
    # тонкие линии над и под названием
    d.line([(c - r * .42, c - size * .78), (c + r * .42, c - size * .78)], fill=255, width=2)
    d.line([(c - r * .42, c + size * .9), (c + r * .42, c + size * .9)], fill=255, width=2)

    def arc_text(txt, top):
        ftx = F.get('arm', 30, 600)
        rr = r - 46
        L = sum(ftx.getlength(ch) + 7 for ch in txt)
        ang = L / rr
        a = -ang / 2
        for ch in txt:
            cw = ftx.getlength(ch) + 7
            mid = a + (cw / 2) / rr
            g = Image.new('L', (60, 60), 0)
            ImageDraw.Draw(g).text((30, 30), ch, font=ftx, fill=255, anchor='mm')
            deg = -math.degrees(mid) if top else math.degrees(mid)
            g = g.rotate(deg, resample=Image.BICUBIC)
            if top:
                x, y = c + rr * math.sin(mid), c - rr * math.cos(mid)
            else:
                x, y = c + rr * math.sin(mid), c + rr * math.cos(mid)
            im.paste(255, (int(x - 30), int(y - 30)), g)
            a += cw / rr
    arc_text(fill(cfg, cfg['seal']['top']), True)
    arc_text(fill(cfg, cfg['seal']['bottom']), False)
    for sgn in (-1, 1):  # точки-разделители по бокам
        x = c + sgn * (r - 46)
        d.ellipse([x - 4, c - 4, x + 4, c + 4], fill=255)
    words = np.asarray(im, np.uint8)
    return ring, words


# ---------- сборка кадра ----------
class Builder:
    def __init__(self, cfg):
        self.cfg = cfg
        self.F = Fonts(cfg)
        self.chalk = hex2rgb(cfg['color']['chalk'])
        self.accent = hex2rgb(cfg['color']['accent'])
        self.sprites = {}
        self.used = []
        self.events = []  # звук: (t, file, db)

    def spr(self, text, size, weight=500, color=None, track=0):
        key = (text, size, weight, tuple(color) if color is not None else None, track)
        if key not in self.sprites:
            col = tuple(int(v) for v in (color if color is not None else self.chalk))
            self.sprites[key] = text_sprite(self.F, text, size, weight, col, track)
        return self.sprites[key]

    # --- элементы ---
    def el_line(self, frame, el, t, M):
        if '_pts' not in el:
            if 'ellipse' in el:  # обвод от руки: эллипс с заходом за начало и лёгкой неровностью
                cx, cy, rx, ry = el['ellipse']
                a0 = math.radians(el.get('from', -100))
                sw = math.radians(el.get('sweep', 375))
                wob = el.get('wobble', 0.03)
                th = np.linspace(a0, a0 + sw, 400)
                k = 1 + wob * np.sin(th * 2.0 + 0.7) + (th - a0) / sw * wob * 1.5
                el['_pts'] = np.stack([cx + rx * k * np.cos(th), cy + ry * k * np.sin(th)], 1)
            else:
                el['_pts'] = catmull(el['pts'], el.get('closed', False))
        t0, t1 = el['draw']
        p = ease_io((t - t0) / max(1e-3, t1 - t0))
        if p <= 0:
            return
        out = el.get('out')
        alpha = 1.0 if out is None else 1 - clamp01((t - out) / 0.25)
        mask = np.zeros((H, W), np.uint8)
        pts = apply(M, el['_pts']) if el.get('track', True) else el['_pts']
        stroke(mask, pts, p, el.get('width', 4.5))
        col = self.accent if el.get('color') == 'accent' else self.chalk
        comp(frame, mask, col, alpha)

    def el_word(self, frame, el, t, M):
        """Крупное слово: буквы встают снизу из-под линии по очереди."""
        text = fill(self.cfg, el['text'])
        size = el['size']
        wt = el.get('weight', 600)
        tr = el.get('track', 0)
        maxw = SAFE[2] - SAFE[0] - 60

        def total(sz):
            f = self.F.get('arm', sz, wt)
            return sum(f.getlength(ch) + tr for ch in text) - tr
        while total(size) > maxw:
            size -= 6
        el['size'] = size
        full = self.spr(text, size, wt, track=tr)
        bx0, by0, bx1, by1 = full['bbox']
        cx, cy = el['pos']
        left = cx - total(size) / 2
        x = left
        ft = self.F.get('arm', size, wt)
        st = el.get('stagger', 0.06)
        out = el.get('out')
        alpha = 1.0 if out is None else 1 - clamp01((t - out) / 0.3)
        for i, ch in enumerate(text):
            sp = self.spr(ch, size, wt)
            cw = ft.getlength(ch) + tr
            p = ease_out((t - el['t'] - i * st) / 0.45)
            if p > 0:
                gb = sp['bbox']
                # ставим по базовой линии: смещение из общей строки
                ox = x - (sp['pad']) + 0
                dy = (1 - p) * size * 0.35
                ccx = ox + (gb[0] + gb[2]) / 2
                ccy = cy - (by0 + by1) / 2 + (gb[1] + gb[3]) / 2 + full['base'] - sp['base']
                blit(frame, sp, ccx, ccy, alpha, reveal=('y', p), dy=dy, used=self.used if p >= 1 else None, label=text)
            x += cw
        # тонкая линия под словом рисуется следом
        if el.get('underline'):
            p = ease_io((t - el['t'] - len(text) * st - 0.05) / 0.5)
            if p > 0:
                mask = np.zeros((H, W), np.uint8)
                y = cy + (by1 - by0) / 2 + 26
                pts = catmull([[left + 10, y + 3], [cx, y - 3], [left + (bx1 - bx0) - 10, y + 1]], False)
                stroke(mask, pts, p, 4)
                comp(frame, mask, self.accent, alpha)

    def el_text(self, frame, el, t, M):
        text = fill(self.cfg, el['text'])
        col = self.accent if el.get('color') == 'accent' else None
        sp = self.spr(text, el['size'], el.get('weight', 500), col, el.get('track', 0))
        while sp['bbox'][2] - sp['bbox'][0] > SAFE[2] - SAFE[0] - 60 and el['size'] > 20:  # длинное имя клиента — ужать
            el['size'] -= 2
            sp = self.spr(text, el['size'], el.get('weight', 500), col, el.get('track', 0))
        p = ease_out((t - el['t']) / el.get('in', 0.55))
        if p <= 0:
            return
        out = el.get('out')
        alpha = 1.0 if out is None else 1 - clamp01((t - out) / 0.3)
        blit(frame, sp, el['pos'][0], el['pos'][1], alpha, reveal=('x', p), dy=(1 - p) * 10,
             used=self.used if p >= 1 else None, label=text)

    def el_clock(self, frame, el, t, M):
        """Шкала часов вокруг чашки: стрелка идёт от 12 к часу закрытия, деления встают за ней."""
        c = apply(M, np.array([el['c']], np.float64))[0]
        sc = math.sqrt(abs(np.linalg.det(M[:, :2])))
        R = el['r'] * sc
        hour = int(self.cfg['hours']['close'].split(':')[0]) % 12 or 12
        end = hour / 12 * 360
        t0 = el['t']
        sw = el.get('sweep', 1.3)
        p = ease_io((t - t0) / sw)
        if t < t0 - 0.4:
            return
        ang = end * p
        mask = np.zeros((H, W), np.uint8)
        amask = np.zeros((H, W), np.uint8)
        # внешняя дуга рисуется чуть впереди стрелки
        arc_p = ease_io((t - t0 + 0.4) / (sw + 0.2))
        n = 240
        th = np.linspace(0, 2 * math.pi * arc_p, max(2, int(n * arc_p)))
        arc = np.stack([c[0] + (R + 26) * np.sin(th), c[1] - (R + 26) * np.cos(th)], 1)
        if arc_p > 0:
            stroke(mask, arc, 1.0, 2.2, taper=False)
        for k in range(60):
            a = k * 6
            if a > ang + 0.01 and not (p >= 1):
                continue
            # деление «встаёт» за 0,12 с после прохода стрелки
            ta = t0 + sw * (a / max(end, 1)) if a <= end else t0 + sw
            q = ease_out((t - ta) / 0.15) if a <= end else ease_out((t - t0 - sw) / 0.3)
            if q <= 0:
                continue
            big = k % 5 == 0
            L = (22 if big else 9) * q
            r0 = R + 26 - L
            rad = math.radians(a)
            p1 = (c[0] + r0 * math.sin(rad), c[1] - r0 * math.cos(rad))
            p2 = (c[0] + (R + 26) * math.sin(rad), c[1] - (R + 26) * math.cos(rad))
            cv2.line(mask, tuple(int(v * 16) for v in p1), tuple(int(v * 16) for v in p2), 255, 4 if big else 2, cv2.LINE_AA, shift=4)
        comp(frame, mask, self.chalk, 1.0)
        # стрелка: от центра чашки к шкале, кончик — цвет бренда
        if p > 0 or t >= t0:
            rad = math.radians(ang)
            tip = (c[0] + (R + 8) * math.sin(rad), c[1] - (R + 8) * math.cos(rad))
            tail = (c[0] - 34 * math.sin(rad), c[1] + 34 * math.cos(rad))
            appear = ease_out((t - t0 + 0.15) / 0.25)
            cv2.line(amask, tuple(int(v * 16) for v in tail), tuple(int(v * 16) for v in tip), 255, 5, cv2.LINE_AA, shift=4)
            cv2.circle(amask, (int(c[0] * 16), int(c[1] * 16)), 9 * 16, 255, -1, cv2.LINE_AA, shift=4)
            comp(frame, amask, self.accent, appear, grainy=False)

    def el_seal(self, frame, el, t, M):
        if '_seal' not in el:
            el['_seal'] = seal_sprite(self.F, self.cfg, el['r'])
            logo = self.cfg.get('logo')
            if logo:
                im = Image.open(P(logo)).convert('L')
                S = el['_seal'][0].shape[0]
                im = im.resize((S - 40, S - 40), Image.LANCZOS)
                words = np.zeros((S, S), np.uint8)
                words[20:-20, 20:-20] = 255 - np.asarray(im)  # тёмный логотип на светлом → маска
                el['_seal'] = (np.zeros_like(words), words)
        ring, words = el['_seal']
        S = ring.shape[0]
        cx, cy = el['pos']
        x0, y0 = int(cx - S / 2), int(cy - S / 2)
        t0 = el['t']
        # кольцо рисуется пером по кругу
        p = ease_io((t - t0) / 0.6)
        if p <= 0:
            return
        ang = np.arctan2(np.arange(S)[None, :] - S / 2, -(np.arange(S)[:, None] - S / 2))  # 0 сверху, по часовой
        ang = (ang + 2 * np.pi) % (2 * np.pi)
        rm = (ring.astype(np.float32) * (ang <= 2 * np.pi * p + 0.02)).astype(np.uint8)
        mask = np.zeros((H, W), np.uint8)
        mask[y0:y0 + S, x0:x0 + S] = rm
        comp(frame, mask, self.accent, 1.0)
        # надписи: оттиск — короткое проявление с лёгким «прижатием» (масштаб 1.04 → 1)
        q = ease_out((t - t0 - 0.55) / 0.28)
        if q > 0:
            sc = 1.04 - 0.04 * q
            wm = cv2.resize(words, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
            s2 = wm.shape[0]
            mask = np.zeros((H, W), np.uint8)
            xx, yy = int(cx - s2 / 2), int(cy - s2 / 2)
            mask[yy:yy + s2, xx:xx + s2] = wm
            comp(frame, mask, self.chalk if self.cfg['seal'].get('words', 'chalk') == 'chalk' else self.accent, q)
            if q >= 1:
                self.used.append(('печать', x0 + 20, y0 + 20, x0 + S - 20, y0 + S - 20))

    def el_scrim(self, frame, el, t, M):
        """Спокойное затемнение зоны текста (не плашка): мягкий вертикальный градиент."""
        p = ease_out((t - el['t']) / el.get('in', 0.6))
        if p <= 0:
            return
        y0, y1 = el['y']
        k = el.get('k', 0.45) * p
        ys = np.arange(H, dtype=np.float32)
        mid, half = (y0 + y1) / 2, (y1 - y0) / 2
        g = np.clip(1 - np.abs(ys - mid) / half, 0, 1)
        g = g * g * (3 - 2 * g)
        frame *= (1 - k * g)[:, None, None]

    def render_shot(self, frame, s, lt, M):
        for el in s.get('marks', []):
            getattr(self, 'el_' + el['type'])(frame, el, lt, M)


def plan_sound(cfg):
    ev = []
    for s in cfg['shots']:
        for e in s.get('sfx', []):
            ev.append((s['t0'] + e['t'], P(e['file']), e.get('db', -12), e.get('len')))
    return ev


def render(cfg, out_mp4, stills=None):
    shots = cfg['shots']
    T = cfg['T']
    N = int(round(T * FPS))
    starts = [int(round(s['t0'] * FPS)) for s in shots]
    B = Builder(cfg)
    print('трекинг…', flush=True)
    for s in shots:
        s['_M'] = track(s, int((s['dur'] + 0.8) * FPS))
    want = None if stills is None else {int(round(x * FPS)) for x in stills}
    enc = None
    if want is None:
        enc = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                                '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p',
                                '-profile:v', 'high', '-movflags', '+faststart', out_mp4 + '.video.mp4'], stdin=subprocess.PIPE)
    readers = {}
    outs = []
    prev_small = None
    dups = 0
    t_start = time.time()
    for f in range(N):
        t = f / FPS
        # активные планы: текущий + предыдущий на время перехода
        i = max(k for k in range(len(shots)) if starts[k] <= f)
        layers = [(i, 1.0)]
        xf = shots[i].get('xfade', 0.1)
        lf = f - starts[i]
        if i > 0 and lf < xf * FPS:
            a = ease_io((lf + 1) / (xf * FPS + 1))
            layers = [(i - 1, 1.0), (i, a)]
        acc = None
        for k, a in layers:
            if k not in readers:
                readers[k] = Reader(shots[k]['_file'])
            for kk in list(readers):
                if kk < k - 1:
                    readers.pop(kk).close()
            img = readers[k].next().astype(np.float32)
            lk = f - starts[k]
            M = shots[k]['_M'][min(lk, len(shots[k]['_M']) - 1)]
            B.render_shot(img, shots[k], lk / FPS, M)
            acc = img if acc is None else acc * (1 - a) + img * a
        for el in cfg.get('overlay', []):  # поверх всех планов (подпись «օրինակ»)
            getattr(B, 'el_' + el['type'])(acc, el, t, None)
        # общий мягкий виньетка-край (глубина, тепло)
        acc *= vignette()
        frame = np.clip(acc, 0, 255).astype(np.uint8)
        small = frame[::8, ::8]
        if prev_small is not None and np.array_equal(small, prev_small):
            dups += 1
        prev_small = small
        if want is not None:
            if f in want:
                outs.append((t, frame.copy()))
            if f > max(want):
                break
        else:
            enc.stdin.write(frame.tobytes())
        if f % 120 == 0:
            print(f'  кадр {f}/{N}  {time.time() - t_start:.0f} с', flush=True)
    for r in readers.values():
        r.close()
    if enc:
        enc.stdin.close()
        enc.wait()
    B.events = plan_sound(cfg)
    return B, outs, dups


VIG = None


def vignette():
    global VIG
    if VIG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W * .62)) ** 2 + ((yy - H * .46) / (H * .62)) ** 2)
        VIG = (1 - 0.22 * np.clip(d - 0.55, 0, 1) ** 1.4)[..., None]
    return VIG


# ---------- звук ----------
def build_audio(cfg, events, out_wav):
    T = cfg['T']
    m = cfg['music']
    inputs = ['-ss', str(m.get('offset', 0)), '-t', f'{T + 0.1:.3f}', '-i', P(m['file'])]
    def duck(d):
        # провал громкости (начало, конец, остаток): вход 40 мс, выход 60 мс
        if not d:
            return ''
        a, b_, k = d
        return f",volume='1-{1 - k:.3f}*max(0,min(1,min((t-{a:.3f})/0.04,({b_:.3f}-t)/0.06)))':eval=frame"
    fl = [f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={m.get('db', -6)}dB{duck(m.get('duck'))},afade=t=in:d=0.12,afade=t=out:st={T - 1.2:.3f}:d=1.2[mus]"]
    labels = ['[mus]']
    idx = 1
    amb = cfg.get('ambience')
    if amb:
        inputs += ['-stream_loop', '-1', '-t', f'{T + 0.1:.3f}', '-i', P(amb['file'])]
        fl.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={amb.get('db', -24)}dB{duck(amb.get('duck'))},afade=t=in:d=0.3,afade=t=out:st={T - 1:.3f}:d=1[amb]")
        labels.append('[amb]')
        idx += 1
    for t, f, db, ln in events:
        inputs += ['-i', f]
        d = int(round(t * 1000))
        cut = f',atrim=0:{ln},afade=t=out:st={max(0, ln - 0.12):.3f}:d=0.12' if ln else ''
        # вход 20 мс — мягко, без щелчка
        fl.append(f'[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo{cut},afade=t=in:d=0.02,volume={db}dB,adelay={d}|{d}[e{idx}]')
        labels.append(f'[e{idx}]')
        idx += 1
    fl.append(''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=first,atrim=0:{T:.3f}[mix]')
    pre = out_wav + '.pre.wav'
    subprocess.run([FF, '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(fl), '-map', '[mix]', '-c:a', 'pcm_s24le', pre], check=True)
    # громкость: два прохода loudnorm до −14 LUFS, пик ≤ −1,5 dBTP
    o = subprocess.run([FF, '-hide_banner', '-i', pre, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    js = json.loads(o[o.rindex('{'):o.rindex('}') + 1])
    subprocess.run([FF, '-v', 'error', '-y', '-i', pre, '-af',
                    f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo",
                    '-c:a', 'pcm_s24le', out_wav], check=True)
    os.remove(pre)


def measure(path):
    o = subprocess.run([FF, '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = o[o.rfind('Summary:'):]
    I = float(tail.split('I:')[1].split('LUFS')[0])
    pk = float(tail.split('Peak:')[1].split('dBFS')[0])
    return I, pk


# ---------- лист кадров ----------
def sheet(path, out_jpg, step=0.5, cols=10):
    o = subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True)
    dur = float(o.stdout)
    ts = [round(k * step, 2) for k in range(int(dur / step) + 1) if k * step < dur - 0.02]
    tw, th = 216, 384
    rows = (len(ts) + cols - 1) // cols
    S = Image.new('RGB', (tw * cols, (th + 26) * rows), (24, 20, 18))
    d = ImageDraw.Draw(S)
    for n, t in enumerate(ts):
        b = subprocess.run([FF, '-v', 'error', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1', '-vf', f'scale={tw}:{th}',
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        if len(b) < tw * th * 3:
            continue
        im = Image.frombytes('RGB', (tw, th), b[:tw * th * 3])
        x, y = (n % cols) * tw, (n // cols) * (th + 26)
        S.paste(im, (x, y + 26))
        d.text((x + 6, y + 6), f'{t:.1f} s', fill=(240, 220, 190))
    S.save(out_jpg, quality=86)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    cfg = load(P(a[0]))
    T = cfg['T']
    print(f"{cfg['name']}: {len(cfg['shots'])} планов, {T:.2f} с, доля {cfg['period']:.4f} с")
    if not (13.0 <= T <= 15.0):
        sys.exit(f'длина {T:.2f} с вне 13–15 с — поправить beats в json')
    prep_all(cfg)
    out = P(cfg['out'])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    stem = out[:-4]
    if '--ref' in a:
        os.makedirs(os.path.join(CACHE, 'ref'), exist_ok=True)
        for i, s in enumerate(cfg['shots']):
            r = Reader(s['_file'])
            n = int(s['dur'] * FPS)
            fr = {}
            for k in range(n):
                f = r.next()
                if k in (0, n // 2, n - 1):
                    fr[k] = f.copy()
            r.close()
            row = []
            for k, f in fr.items():
                im = Image.fromarray(f)
                d = ImageDraw.Draw(im)
                for x in range(0, W, 100):
                    d.line([(x, 0), (x, H)], fill=(255, 255, 0) if x % 500 == 0 else (90, 90, 90), width=1)
                for y in range(0, H, 100):
                    d.line([(0, y), (W, y)], fill=(255, 255, 0) if y % 500 == 0 else (90, 90, 90), width=1)
                d.rectangle(SAFE, outline=(255, 60, 60), width=3)
                row.append(im.resize((540, 960)))
            S = Image.new('RGB', (540 * len(row), 960))
            for j, im in enumerate(row):
                S.paste(im, (540 * j, 0))
            p = os.path.join(CACHE, 'ref', f"{os.path.basename(stem)}-{i}.jpg")
            S.save(p, quality=85)
            print(p)
        return
    if '--stills' in a:
        ts = [float(x) for x in a[a.index('--stills') + 1].split(',')]
        B, outs, _ = render(cfg, out, stills=ts)
        row = [Image.fromarray(fr).resize((540, 960)) for _, fr in outs]
        S = Image.new('RGB', (540 * len(row), 960))
        for j, im in enumerate(row):
            S.paste(im, (540 * j, 0))
            ImageDraw.Draw(S).text((540 * j + 8, 8), f'{outs[j][0]:.2f}', fill='yellow')
        S.save(stem + '-stills.jpg', quality=88)
        print(stem + '-stills.jpg')
        return
    t0 = time.time()
    B, _, dups = render(cfg, out)
    print(f'видео за {time.time() - t0:.0f} с; повторов кадра: {dups}')
    wav = stem + '.wav'
    build_audio(cfg, B.events, wav)
    subprocess.run([FF, '-v', 'error', '-y', '-i', out + '.video.mp4', '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
    os.remove(out + '.video.mp4')
    os.remove(wav)
    # обложка — отдельный файл
    subprocess.run([FF, '-v', 'error', '-y', '-ss', str(cfg.get('cover_t', 1.6)), '-i', out, '-frames:v', '1', '-q:v', '2', stem + '-cover.jpg'], check=True)
    sheet(out, stem + '-sheet.jpg')
    check(cfg, out, B, dups)


def check(cfg, out, B, dups):
    res = {}
    o = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,codec_name,pix_fmt:format=duration,size',
                        '-of', 'json', out], capture_output=True, text=True)
    j = json.loads(o.stdout)
    s = j['streams'][0]
    dur = float(j['format']['duration'])
    size = int(j['format']['size']) / 1e6
    I, pk = measure(out)
    bad = []
    if (s['width'], s['height']) != (W, H):
        bad.append('размер')
    if s['r_frame_rate'] != '60/1':
        bad.append('не 60 к/с')
    if not 13 <= dur <= 15.05:
        bad.append(f'длина {dur:.2f}')
    if size > 48:
        bad.append(f'{size:.1f} МБ > 48')
    if abs(I + 14) > 1:
        bad.append(f'громкость {I} LUFS')
    if dups > 3:
        bad.append(f'повторов кадра {dups}')
    seen = {}
    for lab, x0, y0, x1, y1 in B.used:
        seen[lab] = (min(seen.get(lab, (9e9,))[0], x0), min(seen.get(lab, (0, 9e9))[1], y0),
                     max(seen.get(lab, (0, 0, -1))[2], x1), max(seen.get(lab, (0, 0, 0, -1))[3], y1))
    for lab, (x0, y0, x1, y1) in seen.items():
        if x0 < SAFE[0] or y0 < SAFE[1] or x1 > SAFE[2] or y1 > SAFE[3]:
            bad.append(f'вне окна смысла: {lab} {x0},{y0}–{x1},{y1}')
    res = {'file': os.path.relpath(out, ROOT), 'size_mb': round(size, 2), 'dur': round(dur, 3), 'w': s['width'], 'h': s['height'],
           'fps': s['r_frame_rate'], 'lufs': I, 'peak_dbfs': pk, 'dup_frames': dups, 'text_boxes': seen, 'bad': bad}
    json.dump(res, open(out[:-4] + '-check.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
