#!/usr/bin/env python3
"""«Замёрзшая витрина» — ролик chka.am одной идеей: зритель — ребёнок у стекла витрины (образец — «Детский мир», 24.12).

  python3 tools/vitrina.py prep    content/vitrina/detskiy.json            # съёмки → 60 к/с, иней из p12, слои глубины, совмещение
  python3 tools/vitrina.py stills  content/vitrina/detskiy.json 1.5,12.8  # опорные кадры PNG в report/…/stills
  python3 tools/vitrina.py render  content/vitrina/detskiy.json [--to 6] [--procs 4]
  python3 tools/vitrina.py cover   content/vitrina/detskiy.json
  python3 tools/vitrina.py check   content/vitrina/detskiy.json            # размер, к/с, LUFS, субтитры = голос, дыры > 2,5 с

Фон всего ролика — настоящая съёмка инея на стекле (кадр p12). Код только режет, смешивает и прячет / открывает
(маски: дыхание, ладонь, палец, капля, тает, нарастает) — предметов, людей и игрушек не рисует; текст — субтитры и надписи пальцем.
Время каждого события — по словам голоса (words.json того же дубля). Голос не меняется.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FF = str(ROOT / '_bin/ffmpeg')
FP = str(ROOT / '_bin/ffprobe')
W, H, FPS = 1080, 1920, 60
RECT = (120, 330, 880, 1130)          # окно сцены внутри окна смысла (x 120–880, y 300–1240)
RW, RH = RECT[2] - RECT[0], RECT[3] - RECT[1]
SUB_Y = 1188                          # середина строки субтитров (внутри окна смысла)
GOLD = (242, 193, 78)
F_SUB = '/System/Library/Fonts/SFArmenian.ttf'            # Black; цифр и латиницы в нём нет —
F_LAT = '/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf'   # они — этим (смешанная строка)
F_FINGER = '/System/Library/Fonts/SFArmenianRounded.ttf'  # круглый — как след пальца


def is_arm(ch):
    return '\u0530' <= ch <= '\u058f' or ch in '«»'


class Mixed:
    """Шрифт строки: армянские буквы и «» — армянским, цифры и латиница — круглым латинским того же кегля."""
    def __init__(self, arm, size, weight=b'Black', lat_scale=0.96):
        self.a = ImageFont.truetype(arm, size)
        try:
            self.a.set_variation_by_name(weight)
        except Exception:
            pass
        self.l = ImageFont.truetype(F_LAT, int(size * lat_scale))
        self.size = size

    def runs(self, text):
        out = []
        for ch in text:
            f = self.a if (is_arm(ch) or ch in ' ') else self.l
            if out and out[-1][1] is f:
                out[-1][0] += ch
            else:
                out.append([ch, f])
        return out

    def getlength(self, text):
        return sum(f.getlength(t) for t, f in self.runs(text))

    def getbbox(self, text):
        x, y0, y1 = 0, 1e9, -1e9
        for t, f in self.runs(text):
            b = f.getbbox(t)
            y0, y1 = min(y0, b[1]), max(y1, b[3])
            x += f.getlength(t)
        return (0, y0, x, y1)

    def draw(self, dr, xy, text, fill):
        x, y = xy
        base = self.a.getmetrics()[0]
        for t, f in self.runs(text):
            dy = base - f.getmetrics()[0]
            dr.text((x, y + dy), t, font=f, fill=fill)
            x += f.getlength(t)


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'СТОП: {" ".join(map(str, cmd))[:200]}\n{r.stderr[-800:]}')
    return r.stdout


def ease(q):                       # быстрый старт, мягкая посадка
    q = min(max(q, 0.0), 1.0)
    return 1 - (1 - q) ** 3


def ease_io(q):
    q = min(max(q, 0.0), 1.0)
    return q * q * (3 - 2 * q)


def ramp(t, t0, d):
    return min(max((t - t0) / d, 0.0), 1.0) if d > 0 else float(t >= t0)


def sstep(e0, e1, x):
    k = np.clip((x - e0) / (e1 - e0), 0, 1)
    return k * k * (3 - 2 * k)


# ---------------------------------------------------------------- описание и слова
class Desc:
    def __init__(self, path):
        self.path = Path(path)
        self.d = json.loads(self.path.read_text())
        self.words = json.loads((ROOT / self.d['voice']['words']).read_text())['words']
        self.text = (ROOT / self.d['voice']['text']).read_text().strip()
        self.rep = ROOT / self.d['report']
        self.prep = ROOT / self.d['prep']
        self.voice_end = self.words[-1]['end']
        self.dur = round(self.voice_end + self.d['tail'], 3)

    def w(self, i):
        return self.words[i]['start']

    def we(self, i):
        return self.words[i]['end']


def sub_tokens(D):
    """Слова голоса → токены субтитров: годы и числа цифрами (слова голоса подряд → одно число)."""
    dmap = {}
    for idx, val in D.d['digits']:
        dmap[idx[0]] = (idx, val)
    toks, i = [], 0
    ws = D.words
    while i < len(ws):
        if i in dmap:
            idx, val = dmap[i]
            last = ws[idx[-1]]['w']
            tail = ''.join(ch for ch in last if ch in '։,՝՞«»')
            toks.append({'t': val + tail, 's': ws[idx[0]]['start'], 'e': ws[idx[-1]]['end'], 'src': idx})
            i = idx[-1] + 1
            continue
        toks.append({'t': ws[i]['w'], 's': ws[i]['start'], 'e': ws[i]['end'], 'src': [i]})
        i += 1
    return toks


def sub_chunks(D):
    """Куски ≤ 3 слов, рвём на знаках препинания; встаёт ≤ 0,1 с до голоса, уходит ≤ 0,35 с после конца."""
    toks = sub_tokens(D)
    clauses, cur = [], []
    for k, tk in enumerate(toks):
        cur.append(tk)
        end_p = tk['t'].rstrip('»')[-1:] in ('։', ',', '՝')
        nxt_gap = toks[k + 1]['s'] - tk['e'] if k + 1 < len(toks) else 9
        if end_p or nxt_gap > 0.45:
            clauses.append(cur)
            cur = []
    if cur:
        clauses.append(cur)
    chunks = []
    for c in clauses:                      # фраза → поровну кусков ≤ 3 слов (без одиноких «է,»)
        n = math.ceil(len(c) / 3)
        sizes = [len(c) // n + (1 if j < len(c) % n else 0) for j in range(n)]
        i = 0
        for sz in sizes:
            chunks.append(c[i:i + sz])
            i += sz
    out = []
    for n, c in enumerate(chunks):
        s = c[0]['s'] - 0.08
        e = c[-1]['e'] + 0.32
        if n + 1 < len(chunks):
            e = min(e, chunks[n + 1][0]['s'] - 0.08)
        out.append({'s': s, 'e': max(e, c[-1]['e'] + 0.05), 'toks': c})
    return out


def subs_vs_voice(D):
    """Субтитры = голос слово в слово (числа — цифрами по списку digits)."""
    toks = sub_tokens(D)
    back = []
    for tk in toks:
        back.extend(tk['src'])
    if back != list(range(len(D.words))):
        return 'порядок или пропуск слов'
    plain = [w['w'] for w in D.words]
    if ' '.join(plain).split() != D.text.split():
        return 'words.json ≠ текст голоса'
    return None


# ---------------------------------------------------------------- материал
def prep(D):
    P = D.prep
    P.mkdir(parents=True, exist_ok=True)
    S = D.d['src']
    # иней: один кадр настоящей съёмки, портретный обрез → 1080×1920
    fr = S['frost']
    x, y, w, h = fr['crop']
    sh([FF, '-y', '-v', 'error', '-ss', str(fr['t']), '-i', str(ROOT / fr['file']), '-frames:v', '1',
        '-vf', f'crop={w}:{h}:{x}:{y},scale={W}:{H}:flags=lanczos', str(P / 'frost.png')])

    def vid(key, vf, out, interp=False, t0=None, dur=None):
        src = S[key]
        if (P / out).exists():
            return
        cmd = [FF, '-y', '-v', 'error']
        if t0 is not None:
            cmd += ['-ss', str(t0)]
        cmd += ['-i', str(ROOT / src['file'])]
        if dur:
            cmd += ['-t', str(dur)]
        rate = 'minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:vsbmc=1' if interp else 'fps=60'
        cmd += ['-vf', f'{vf},{rate}', '-an', '-c:v', 'libx264', '-crf', '12', '-preset', 'fast', '-pix_fmt', 'yuv420p', str(P / out)]
        sh(cmd)
        print('prep', out)

    vid('walk', f'scale={W}:{H}', 'walk.mp4', interp=True, t0=0, dur=7.5)
    cx, cy, cw, ch = S['carousel']['crop']
    vid('carousel', f'crop={cw}:{ch}:{cx}:{cy},scale={RW}:{RH}', 'carousel.mp4', t0=0, dur=9.9)
    vid('top', f'scale={RW}:-2', 'top.mp4', interp=True)
    vid('snowbw', f'scale={W}:{H},format=gray,format=yuv420p', 'snowbw.mp4', t0=0, dur=10.7)
    for key, t0 in (('glass', 3.0), ('facet', 1.0), ('fabric', 8.6)):
        vid(key, f'scale={RW}:{RH}:force_original_aspect_ratio=increase,crop={RW}:{RH}', f'{key}.mp4', interp=True, t0=t0, dur=1.2)
    bk = S['bokeh']
    x, y, w, h = bk['crop']
    sh([FF, '-y', '-v', 'error', '-ss', str(bk['t']), '-i', str(ROOT / bk['file']), '-frames:v', '1',
        '-vf', f'crop={w}:{h}:{x}:{y},scale={RW}:{RH},gblur=sigma=5', str(P / 'bokeh.png')])

    # 1939: обрез окна сцены, слои глубины (priemy.py depth — Depth Anything V2 Small)
    d1 = Image.open(ROOT / S['d01']['file']).convert('L')
    x, y, w, h = S['d01']['crop']
    d1.crop((x, y, x + w, y + h)).convert('RGB').save(P / 'd01_crop.png')
    if not (P / 'd01_depth-near.png').exists():
      sh([sys.executable, str(ROOT / 'tools/priemy.py'), 'depth', str(P / 'd01_crop.png'), '--out', str(P / 'd01_depth'),
        '--box', f'{RW * 3 // 2},{RH * 3 // 2}'])
    # 2013 в кадре 1939: подобие по двум ориентирам (угол башни, угол балкона над входом) — только сдвиг/масштаб/поворот
    pts = np.array(S['d10']['pts'], np.float64)
    b, a = pts[:, :2], pts[:, 2:]
    vb, va = b[1] - b[0], a[1] - a[0]
    s = np.linalg.norm(va) / np.linalg.norm(vb)
    ang = math.atan2(va[1], va[0]) - math.atan2(vb[1], vb[0])
    R = s * np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
    t = a[0] - R @ b[0]
    M = np.hstack([R, t[:, None]])
    d10 = cv2.imread(str(ROOT / S['d10']['file']))
    warped = cv2.warpAffine(d10, M, (d1.size[0], d1.size[1]), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT)
    cover = cv2.warpAffine(np.full(d10.shape[:2], 255, np.uint8), M, (d1.size[0], d1.size[1]))
    vx, vy, vw, vh = S['d10']['view']
    share = float((cover[vy:vy + vh, vx:vx + vw] > 250).mean())
    cv2.imwrite(str(P / 'd10_in_d01.png'), warped)
    (P / 'd10_align.json').write_text(json.dumps({'scale': s, 'rot_deg': math.degrees(ang), 'cover_in_view': share}, indent=1))
    print('align d10→d01: масштаб %.3f, поворот %.2f°, покрытие окна %.3f' % (s, math.degrees(ang), share))
    if share < 0.995:
        sys.exit('СТОП: 2013 не закрывает окно сцены 8 — поменять view')


# ---------------------------------------------------------------- чтение съёмок
class Clip:
    def __init__(self, path, gray=False):
        self.path = str(path)
        self.cap = None
        self.i = -1
        self.last = None
        self.gray = gray
        self.n = int(cv2.VideoCapture(self.path).get(cv2.CAP_PROP_FRAME_COUNT))

    def get(self, i):
        i = int(min(max(i, 0), self.n - 1))
        if self.last is not None and i == self.i:
            return self.last
        if self.cap is None or i < self.i or i > self.i + 90:
            self.cap = cv2.VideoCapture(self.path)
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            self.i = i - 1
        fr = None
        while self.i < i:
            ok, f = self.cap.read()
            if not ok:
                break
            fr = f
            self.i += 1
        if fr is None:
            fr = self.last
        self.last = fr
        return fr

    def at(self, sec):
        return to_f(self.get(round(sec * FPS)))


def to_f(bgr):
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255


def load_f(path):
    return to_f(cv2.imread(str(path), cv2.IMREAD_COLOR))


def load_rgba(path):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    rgb = cv2.cvtColor(im[:, :, :3], cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    return rgb, im[:, :, 3].astype(np.float32) / 255


def gray3(img):
    g = img @ np.array([0.299, 0.587, 0.114], np.float32)
    return np.repeat(g[:, :, None], 3, 2)


def blur(img, sig):
    if sig < 0.3:
        return img
    return cv2.GaussianBlur(img, (0, 0), sig)


def view_warp(img, box, scale=1.0, at=None, out=(RW, RH)):
    """Обрез box (x, y, w, h) снимка → окно out; scale > 1 — ближе к точке at (пиксели снимка), края не уходят внутрь."""
    x, y, w, h = box
    vw, vh = w / scale, h / scale
    cx, cy = (x + w / 2, y + h / 2) if at is None else at
    cx = min(max(cx, x + vw / 2), x + w - vw / 2)
    cy = min(max(cy, y + vh / 2), y + h - vh / 2)
    sx = out[0] / vw
    M = np.array([[sx, 0, -(cx - vw / 2) * sx], [0, sx, -(cy - vh / 2) * sx]], np.float32)
    return cv2.warpAffine(img, M, out, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ---------------------------------------------------------------- витрина
class Vitrina:
    def __init__(self, D):
        self.D = D
        P = D.prep
        self.frost = load_f(P / 'frost.png')
        L = cv2.cvtColor(self.frost, cv2.COLOR_RGB2GRAY)
        hp = L - cv2.GaussianBlur(L, (0, 0), 14)
        lo, hi = np.percentile(hp, [3, 97])
        C = np.clip((hp - lo) / (hi - lo), 0, 1)
        self.C = cv2.GaussianBlur(C, (0, 0), 1.2)                 # кристаллы инея (0…1), по ним идут все края
        self.Cs = cv2.GaussianBlur(C, (0, 0), 6)
        self.Cs = (self.Cs - self.Cs.min()) / (self.Cs.max() - self.Cs.min())
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.xx, self.yy = xx, yy
        e = np.minimum.reduce([xx, W - xx, yy, H - yy]) / (W / 2)
        self.E = np.clip(e, 0, 1)                                 # 0 у края кадра, 1 в середине
        self.frost_dim = self.frost * 0.32 + 0.02                # тёмное мокрое стекло под пальцем
        self.frost_bw = gray3(self.frost)
        # прямоугольник окна сцены с неровным краем по кристаллам
        rx = np.minimum(xx - RECT[0], RECT[2] - xx)
        ry = np.minimum(yy - RECT[1], RECT[3] - yy)
        dr = np.minimum(rx, ry) + 26 * (self.Cs - 0.5)
        self.rect_soft = sstep(-6, 10, dr)
        self.walk = Clip(P / 'walk.mp4')
        self.car = Clip(P / 'carousel.mp4')
        self.top = Clip(P / 'top.mp4')
        self.snow = Clip(P / 'snowbw.mp4')
        self.flash = {k: Clip(P / f'{k}.mp4') for k in ('glass', 'facet', 'fabric')}
        self.bokeh = load_f(P / 'bokeh.png')
        d01 = load_f(ROOT / D.d['src']['d01']['file'])
        self.d01 = d01 * np.array([1.02, 0.99, 0.93], np.float32)       # чуть тёплая бумага, без мрака
        self.d10 = load_f(P / 'd10_in_d01.png')
        self.layers = {}
        for n in ('far', 'mid', 'mid2', 'near'):
            p = P / f'd01_depth-{n}.png'
            if n == 'far':
                self.layers[n] = (load_f(p) * np.array([1.02, 0.99, 0.93], np.float32), None)
            else:
                rgb, a = load_rgba(p)
                self.layers[n] = (rgb * np.array([1.02, 0.99, 0.93], np.float32), a)
        self.top_n = self.top.n
        self.chunks = sub_chunks(D)
        self.sub_cache = {}
        self.font_sub = Mixed(F_SUB, 58)
        self.T = self.timeline()
        self.writes = {}

    # --- время событий: всё по словам голоса
    def timeline(self):
        D = self.D
        w = D.w
        T = {}
        T['frost1'] = w(9)                 # ձեռքդ ամուր — снег становится инеем
        T['breath1'] = w(15) - 0.05        # «Մանկական աշխարհ» — дыхание на стекло
        T['wipe2'] = w(17) - 0.62          # Մուտքի մոտ — ладонь протирает круг
        T['coin'] = w(21)                  # Հինգ կոպեկ
        T['ride'] = w(27)                  # ձիու վրա — лошадка пошла по кругу
        T['melt3'] = w(29) - 0.12          # Ներսում — иней тает от тепла
        T['depth'] = w(30)                 # ասեղ գցելու — камера входит в толпу
        T['creak'] = w(34)
        T['mirror'] = w(37)                # աստիճանների մոտ մի հսկա հայելի — тёмное стекло
        T['garland'] = w(40)
        T['glare'] = w(46)                 # դու ես — блик
        T['regrow'] = w(48)                # գլխարկով — иней нарастает и закрывает
        T['hush'] = w(51) - 0.05           # Բայց գիտե՞ս ինչ — всё замерло
        T['write'] = D.we(53) + 0.12       # палец пишет 1937
        T['write_end'] = T['write'] + 4 * 0.42   # (для проверки дыр) последняя цифра дописана
        T['peep_end'] = w(104) - 0.2 + 1.5     # (для проверки дыр) глазок продышан, юла видна целиком
        T['year'] = w(61)                  # голос говорит год — по буквам «1937» пробегает свет
        T['drip'] = D.we(64) + 0.06        # капля тянет новый кадр
        T['sign'] = w(68)                  # գլխավոր հանրախանութն — к буквам УНИВЕРМАГ
        T['f1'], T['f2'], T['f3'] = w(72), w(73), w(74)
        T['back5'] = D.we(74) + 0.05
        T['fog6'] = w(75) - 0.42
        T['band'] = w(75)                  # «Մանկական աշխարհ» դարձել — рукав
        T['spin'] = w(80)                  # ութսունականներին — юла раскручивается, теплеет
        T['bw'] = w(81) - 0.1              # Իննսունհինգ — холод, ч/б
        T['night'] = w(83)                 # ձմռան մի գիշեր
        T['out'] = w(88)                   # այրվեց — свет в витрине гаснет
        T['frost7'] = w(89)                # Խաղալիքներն … — иней нарастает
        T['rack'] = w(93) - 0.08           # Բայց շենքը չքանդեցին — фокус через стекло на 1939
        T['today'] = w(96)                 # Էսօր — граница тающего инея: 1939 → 2013
        T['fog9'] = w(102) - 0.12          # Իսկ էն տուփը
        T['peep'] = w(104) - 0.2           # продышанный глазок, юла докручивается
        T['fall'] = D.voice_end + 0.05     # юла падает (конец съёмки), тишина
        T['fogF'] = D.voice_end + 0.75
        T['motto'] = D.voice_end + 1.15
        T['end'] = D.dur
        return T

    # --- маски
    def grow(self, p, D_field, w=0.2):
        """Иней нарастает: 0 — нет, 1 — весь; фронт идёт по полю D (0 — первым)."""
        return np.clip((p * (1 + w) - D_field) / w, 0, 1)

    def melt_hole(self, cx, cy, R, p, rough=0.22, w=0.05):
        d = np.hypot(self.xx - cx, self.yy - cy) / R + rough * (self.Cs - 0.5) + 0.06 * (self.C - 0.5)
        return np.clip((p * (1 + w) - d) / w, 0, 1)

    def palm_hole(self, cx, cy, R, q):
        """Ладонь (варежка) протирает круг одним движением по кругу: сектор растёт от 12 часов по часовой."""
        dx, dy = self.xx - cx, self.yy - cy
        r = np.hypot(dx, dy)
        ang = (np.arctan2(dx, -dy)) % (2 * math.pi)          # 0 — вверх, по часовой
        sweep = q * 2 * math.pi * 1.08
        sec = sstep(0.0, 0.35, sweep - ang)
        rr = r / (R * (1 + 0.06 * (self.Cs - 0.5) * 2))
        inner = sstep(0.12, 0.0, q - 0.1) * 0 + sstep(0.0, 0.3, q) * sstep(0.62, 0.5, rr)
        ring = sec * sstep(1.0, 0.95, rr)
        return np.clip(np.maximum(inner, ring), 0, 1)

    def band_hole(self, yc, hb, q):
        """Рукав: полоса слева направо, край неровный по кристаллам."""
        dy = np.abs(self.yy - yc) / hb + 0.18 * (self.Cs - 0.5)
        front = RECT[0] - 60 + q * (RW + 140)
        dx = (front - self.xx) / 60 + 0.6 * (self.Cs - 0.5)
        return sstep(1.0, 0.93, dy) * np.clip(dx, 0, 1) * self.rect_soft

    def fog_mask(self, cx, cy, R, t, t0, life=1.6, cover=1.0):
        """Дыхание: пятно запотевания встаёт за 0,25 с и сохнет от краёв к середине за life."""
        if t < t0:
            return None
        k_in = ease(ramp(t, t0, 0.25))
        k_out = ramp(t, t0 + 0.35, life)
        lvl = (1.15 - k_out * 1.25) * k_in
        if lvl <= 0:
            return None
        d = np.hypot((self.xx - cx) / R, (self.yy - cy) / (R * 1.1)) + 0.25 * (self.Cs - 0.5)
        return np.clip((lvl - d) / 0.25, 0, 1) * cover * 0.92

    def fogged(self, img):
        small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), 6)
        b = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
        return b * 0.5 + np.array([0.80, 0.81, 0.83], np.float32) * 0.5

    def write_mask(self, key, text, size, cy, t, t0, per, weight=b'Heavy', cx=None):
        """След пальца: буквы открываются по одной, внутри буквы — сверху вниз и слева направо."""
        if key not in self.writes:
            f = Mixed(F_FINGER, size, weight)
            bb = f.getbbox(text)
            tw = bb[2] - bb[0]
            x0 = (RECT[0] + RECT[2]) / 2 - tw / 2 - bb[0] if cx is None else cx - tw / 2 - bb[0]
            y0 = cy - (bb[1] + bb[3]) / 2
            im = Image.new('L', (W, H), 0)
            f.draw(ImageDraw.Draw(im), (x0, y0), text, 255)
            m = np.asarray(im).astype(np.float32) / 255
            m = cv2.GaussianBlur(m, (0, 0), 1.6)
            glyphs = []
            pre = ''
            for ch in text:
                a = f.getlength(pre)
                b2 = f.getlength(pre + ch)
                pre += ch
                if ch.strip():
                    glyphs.append((x0 + a, x0 + b2))
            ys = np.nonzero(m.max(1) > 0.1)[0]
            self.writes[key] = (m, glyphs, (ys.min(), ys.max()))
        m, glyphs, (gy0, gy1) = self.writes[key]
        rev = np.zeros((H, W), np.float32)
        for k, (a, b2) in enumerate(glyphs):
            q = ramp(t, t0 + k * per, per * 0.95)
            if q <= 0:
                break
            if q >= 1:
                rev[:, int(a) - 4:int(b2) + 6] = 1
                continue
            v = (self.yy[:, int(a) - 4:int(b2) + 6] - gy0) / max(gy1 - gy0, 1) * 0.7 + \
                (self.xx[:, int(a) - 4:int(b2) + 6] - a) / max(b2 - a, 1) * 0.3
            rev[:, int(a) - 4:int(b2) + 6] = np.clip((q * 1.15 - v) / 0.08, 0, 1)
        return m * rev

    # --- субтитры
    def sub_img(self, ci, wi):
        key = (ci, wi)
        if key in self.sub_cache:
            return self.sub_cache[key]
        c = self.chunks[ci]
        f = self.font_sub
        words = [tk['t'] for tk in c['toks']]
        sp = f.getlength(' ')
        lens = [f.getlength(x) for x in words]
        tw = sum(lens) + sp * (len(words) - 1)
        if tw > RW - 10:
            f = Mixed(F_SUB, int(58 * (RW - 10) / tw))
            sp = f.getlength(' ')
            lens = [f.getlength(x) for x in words]
            tw = sum(lens) + sp * (len(words) - 1)
        pad = 40
        im = Image.new('RGBA', (int(tw) + pad * 2, 130), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        x = pad
        for k, word in enumerate(words):
            f.draw(dr, (x, 22), word, GOLD + (255,) if k == wi else (255, 255, 255, 255))
            x += lens[k] + sp
        a = np.asarray(im).astype(np.float32) / 255
        sha = cv2.GaussianBlur(a[:, :, 3], (0, 0), 16) * 1.6
        sha2 = cv2.GaussianBlur(a[:, :, 3], (0, 0), 3) * 1.0
        self.sub_cache[key] = (a, np.clip(sha + sha2, 0, 1))
        return self.sub_cache[key]

    def draw_subs(self, img, t):
        for ci, c in enumerate(self.chunks):
            if c['s'] <= t < c['e']:
                wi = -1
                for k, tk in enumerate(c['toks']):
                    if tk['s'] - 0.05 <= t:
                        wi = k
                a, shadow = self.sub_img(ci, wi)
                k_in = ease(ramp(t, c['s'], 0.12))
                k_out = 1 - ramp(t, c['e'] - 0.1, 0.1)
                op = k_in * k_out
                h, w = a.shape[:2]
                x0 = int((RECT[0] + RECT[2]) / 2 - w / 2)
                y0 = int(SUB_Y - h / 2 + 6 * (1 - k_in))
                reg = img[y0:y0 + h, x0:x0 + w]
                reg *= (1 - shadow[:, :, None] * 0.85 * op)
                al = a[:, :, 3:4] * op
                reg[:] = reg * (1 - al) + a[:, :, :3] * al
                break
        return img

    def put(self, base, win, x0=RECT[0], y0=RECT[1]):
        h, w = win.shape[:2]
        base[y0:y0 + h, x0:x0 + w] = win
        return base

    # ---------------------------------------------------------------- кадр
    def frame(self, t):
        T = self.T
        fr = self.frost
        if t < T['wipe2'] + 0.05:
            img = self.s1(t)
        elif t < T['melt3']:
            img = self.s2(t)
        elif t < T['hush']:
            img = self.s3(t)
        elif t < T['drip'] + 1.0:
            img = self.s4(t)
        elif t < T['band']:
            img = self.s5(t)
        elif t < T['bw']:
            img = self.s6(t)
        elif t < T['rack']:
            img = self.s7(t)
        elif t < T['fog9']:
            img = self.s8(t)
        else:
            img = self.s9(t)
        img = np.clip(img, 0, 1)
        return self.draw_subs(img, t)

    def compose(self, content, F, rim=True, frost=None):
        fr = self.frost if frost is None else frost
        out = content * (1 - F[:, :, None]) + fr * F[:, :, None]
        if rim:
            edge = 4 * F * (1 - F)
            out = out + edge[:, :, None] * 0.10
        return out

    def full_content(self, win, fill=None):
        base = (self.frost_dim.copy() if fill is None else fill.copy())
        return self.put(base, win)

    # 1 — малыш по снегу во весь экран; на «ձեռքդ ամուր» снег становится инеем; дыхание на «Մանկական աշխարհ»
    def s1(self, t):
        T = self.T
        p = ease_io(ramp(t, T['frost1'], 1.25))
        tc = min(t, T['frost1'] + 1.35)
        vid = self.walk.at(tc)
        if p <= 0:
            return vid
        snow = cv2.GaussianBlur(cv2.cvtColor(vid, cv2.COLOR_RGB2GRAY), (0, 0), 3)
        Df = 0.45 * self.E + 0.3 * (1 - self.C) + 0.25 * (1 - snow)
        F = self.grow(p, Df, 0.22)
        img = self.compose(vid, F)
        fm = self.fog_mask(500, 730, 400, t, T['breath1'], life=2.2)
        if fm is not None:
            img = img * (1 - fm[:, :, None]) + self.fogged(img) * fm[:, :, None]
        return img

    # 2 — ладонь протирает круг: тень карусели; «5» — монета; на «ձիու վրա» лошадка пошла по кругу
    def s2(self, t):
        T = self.T
        tv = max(0.0, t - T['ride']) if t >= T['ride'] else 0.0
        win = self.car.at(tv)
        content = self.full_content(win)
        q = ease_io(ramp(t, T['wipe2'], 0.72))
        hole = self.palm_hole(500, 735, 365, q)
        F = 1 - hole
        F = np.maximum(F, 1 - self.rect_soft)
        img = self.compose(content, F)
        fm = self.fog_mask(500, 730, 400, t, T['breath1'], life=2.2)
        if fm is not None:
            fm = fm * (1 - hole)
            img = img * (1 - fm[:, :, None]) + self.fogged(img) * fm[:, :, None]
        if t >= T['coin'] - 0.02:
            img = self.five(img, t)
        return img

    def five(self, img, t):
        T = self.T
        k = ease(ramp(t, T['coin'] - 0.02, 0.22)) * (1 - ramp(t, T['ride'] - 0.35, 0.3))
        if k <= 0:
            return img
        key = 'five'
        if key not in self.writes:
            f = ImageFont.truetype(F_LAT, 240)
            im = Image.new('L', (W, H), 0)
            ImageDraw.Draw(im).text((720, 330), '5', font=f, fill=255)
            m = np.asarray(im).astype(np.float32) / 255
            self.writes[key] = (m, cv2.GaussianBlur(m, (0, 0), 14))
        m, glow = self.writes[key]
        s = 0.85 + 0.15 * k
        if s < 0.999:
            M = cv2.getRotationMatrix2D((800, 440), 0, s)
            m = cv2.warpAffine(m, M, (W, H))
            glow = cv2.warpAffine(glow, M, (W, H))
        img = img * (1 - glow[:, :, None] * 0.55 * k)
        col = np.array(GOLD, np.float32) / 255
        return img * (1 - m[:, :, None] * k) + col * m[:, :, None] * k

    # 3 — иней тает от тепла: 1939, толпа; камера входит с глубиной; хсказ-зеркало: тёмное стекло, гирлянда, блик; иней нарастает
    def depth_win(self, t):
        T = self.T
        q = ease(ramp(t, T['depth'], 3.1))
        out = None
        for n, z in (('far', 0.035), ('mid', 0.06), ('mid2', 0.085), ('near', 0.13)):
            rgb, a = self.layers[n]
            h, w = rgb.shape[:2]
            s = (RW / w) * (1 + z * q)
            M = np.array([[s, 0, RW / 2 - s * w / 2], [0, s, RH - s * h]], np.float32)     # от низа кадра
            lay = cv2.warpAffine(rgb, M, (RW, RH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            if a is None:
                out = lay
            else:
                al = cv2.warpAffine(a, M, (RW, RH), flags=cv2.INTER_LINEAR)
                out = out * (1 - al[:, :, None]) + lay * al[:, :, None]
        return out

    def s3(self, t):
        T = self.T
        win = self.depth_win(t)
        k_m = ease_io(ramp(t, T['mirror'], 0.6))
        if k_m > 0:
            dark = win * (1 - 0.72 * k_m)
            kg = ease_io(ramp(t, T['garland'] - 0.1, 0.8))
            dark = 1 - (1 - dark) * (1 - self.bokeh * 0.62 * kg)
            kgl = ramp(t, T['glare'] - 0.05, 0.6)
            if 0 < kgl < 1:
                yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
                pos = -300 + kgl * (RW + RH + 300)
                g = np.exp(-(((xx + yy * 0.75) - pos) / 90) ** 2) * math.sin(kgl * math.pi)
                dark = 1 - (1 - dark) * (1 - g[:, :, None] * np.array([0.55, 0.5, 0.42], np.float32))
            win = dark
        content = self.full_content(win)
        p = ease(ramp(t, T['melt3'], 0.95))
        hole = self.melt_hole(500, 720, 520, p)
        pr = ease_io(ramp(t, T['regrow'], T['hush'] - T['regrow'] - 0.2))
        F = 1 - hole
        if pr > 0:
            d = np.hypot((self.xx - 500) / 560, (self.yy - 730) / 560)
            Dg = 0.65 * (1 - d) + 0.35 * (1 - self.C)
            F = np.maximum(F, self.grow(pr, Dg, 0.2))
        F = np.maximum(F, 1 - self.rect_soft)
        return self.compose(content, F)

    # 4 — всё замерло: тишина, палец пишет по инею «1937» (в буквах — 1939); капля тянет за собой новый кадр
    def d01_win(self, scale=1.0, at=None, box=None):
        box = box or self.D.d['src']['d01']['crop']
        return view_warp(self.d01, box, scale, at)

    def s4(self, t):
        T = self.T
        win = self.d01_win()
        content = self.full_content(win)
        F = np.ones((H, W), np.float32)
        wm = self.write_mask('1937', '1937', 300, 700, t, T['write'], 0.42)
        clear = wm
        # капля: с низа «7» вниз, след за ней; потом след раскрывается в окно
        dx = self.writes['1937'][1][-1]
        xd = (dx[0] + dx[1]) / 2 + 10
        y_start = self.writes['1937'][2][1] - 10
        qd = ramp(t, T['drip'], 0.75)
        if qd > 0:
            yh = y_start + (RECT[3] - 40 - y_start) * (qd ** 1.7)
            wdt = 11 + 4 * (self.Cs - 0.5)
            trail = sstep(wdt, wdt - 5, np.abs(self.xx - xd)) * sstep(y_start - 5, y_start + 10, self.yy) * sstep(yh + 2, yh - 8, self.yy)
            head = sstep(19, 13, np.hypot(self.xx - xd, (self.yy - yh) * 0.8))
            clear = np.maximum(clear, np.maximum(trail, head))
        qo = ease_io(ramp(t, T['drip'] + 0.7, 0.55))
        if qo > 0:
            half = 18 + qo * (RW / 2 + 120)
            dxn = np.abs(self.xx - xd) / half + 0.22 * (self.Cs - 0.5)
            op = sstep(1.0, 0.9, dxn) * self.rect_soft
            clear = np.maximum(clear, op)
        F = F * (1 - clear)
        kg = ramp(t, T['year'], 0.7)
        if 0 < kg < 1:
            m = self.writes['1937'][0]
            g = np.exp(-((self.xx - (260 + kg * 520)) / 70) ** 2) * m * math.sin(kg * math.pi)
            content = content + g[:, :, None] * np.array([0.5, 0.42, 0.25], np.float32)
        content = content * (1 - 0.5 * wm[:, :, None])          # мокрый след пальца темнее
        img = self.compose(content, F, rim=True)
        return img

    # 5 — 1939 в окне; взгляд к буквам УНИВЕРМАГ; три вспышки отражений: стекло, грань, ткань
    def s5(self, t):
        T = self.T
        S = self.D.d['src']['d01']
        z = ease(ramp(t, T['sign'] - 0.1, 0.5)) * (1 - ease_io(ramp(t, T['back5'], 0.5)))
        win = self.d01_win(1 + 0.9 * z, at=S['sign'])
        for key, k in (('glass', 'f1'), ('facet', 'f2'), ('fabric', 'f3')):
            t0 = T[k] - 0.04
            if t0 <= t < t0 + 0.7:
                op = ease(ramp(t, t0, 0.08)) * (1 - ramp(t, t0 + 0.58, 0.12))
                fl = self.flash[key].at(t - t0)
                gl = math.exp(-((t - t0 - 0.05) / 0.06) ** 2) * 0.35
                win = win * (1 - op) + np.clip(fl + gl, 0, 1) * op
        content = self.full_content(win)
        F = 1 - self.rect_soft
        img = self.compose(content, F)
        return img

    # 6 — дыхание, рукав протирает полосу: юла; на «ութսունականներին» раскручивается, цвет теплеет
    def top_t(self, t):
        T = self.T
        if t < T['spin']:
            return 0.0
        u = t - T['spin']
        ru = 0.7
        return (u * u / (2 * ru)) if u < ru else (ru / 2 + (u - ru))

    def warm(self, img, k):
        if k <= 0:
            return img
        g = gray3(img)
        cool = g * 0.55 + img * 0.45
        cool = cool * np.array([0.93, 0.98, 1.06], np.float32)
        warm = np.clip(img * np.array([1.08, 1.0, 0.86], np.float32) * 1.05, 0, 1)
        return cool * (1 - k) + warm * k

    def top_win(self, t, tt, warmk):
        fr = self.top.at(tt)
        fr = self.warm(fr, warmk)
        return fr

    def s6(self, t):
        T = self.T
        yc = 730
        tw = self.top_win(t, self.top_t(t), ease_io(ramp(t, T['spin'], 0.9)))
        h = tw.shape[0]
        base = self.frost_dim.copy()
        base[yc - h // 2:yc - h // 2 + h, RECT[0]:RECT[0] + RW] = tw
        q = ease_io(ramp(t, T['band'] + 0.02, 0.5))
        hole = self.band_hole(yc, h / 2 - 8, q)
        F = 1 - hole
        img = self.compose(base, F)
        fm = self.fog_mask(500, 730, 470, t, T['fog6'], life=1.8)
        if fm is not None:
            fm = fm * (1 - hole)
            img = img * (1 - fm[:, :, None]) + self.fogged(img) * fm[:, :, None]
        # пока дыхание не встало, под ним ещё 1939 в окне — уходит под туман
        if t < T['band']:
            k = 1 - ease(ramp(t, T['fog6'], 0.25))
            if k > 0:
                prev = self.s5(T['band'] - 1 / FPS)
                img = img * (1 - k) + prev * k
        return img

    # 7 — 1995: всё стынет в ч/б, иней становится снегом на стекле (p13 во весь экран); ночь; свет в витрине гаснет
    def s7(self, t):
        T = self.T
        tv = t - T['bw']
        snow = self.snow.at(min(tv, 10.5))
        # тёплый свет витрины снизу, гаснет на «այրվեց»
        k_out = ramp(t, T['out'], 0.42)
        flick = 1.0
        if 0 < k_out < 1:
            flick = 1 - 0.5 * (math.sin(k_out * 23) > 0.3)
        light = (1 - k_out) * flick
        night = 1 - 0.38 * ease_io(ramp(t, T['night'], 0.6))
        gy = np.exp(-(((self.yy - 1500) / 700) ** 2 + ((self.xx - 540) / 900) ** 2))
        lit = snow * night * (1 + gy[:, :, None] * np.array([0.36, 0.26, 0.12], np.float32) * light)
        lit = lit * (0.55 + 0.45 * (1 - k_out) + 0.0) if k_out > 0 else lit
        # вход: прошлый кадр (юла) стынет в ч/б и иней переходит в снег
        p_in = ease_io(ramp(t, T['bw'], 0.6))
        if p_in < 1:
            prev = self.s6(T['bw'] - 1 / FPS)
            prev = gray3(prev) * ease(ramp(t, T['bw'], 0.25)) + prev * (1 - ease(ramp(t, T['bw'], 0.25)))
            Dm = 0.6 * (1 - self.E) * 0 + 0.55 * np.hypot((self.xx - 540) / 900, (self.yy - 900) / 1100) + 0.45 * (1 - self.C)
            A = self.grow(p_in, Dm, 0.25)
            lit = prev * (1 - A[:, :, None]) + lit * A[:, :, None]
        pf = ease_io(ramp(t, T['frost7'], 1.7)) * 0.62
        if pf > 0:
            Fr = self.grow(pf, 0.7 * self.E + 0.3 * (1 - self.C), 0.2)
            lit = self.compose(lit, Fr, rim=False, frost=self.frost_bw * 0.55)
        return lit

    # 8 — фокус через стекло: 1939 проступает; «Էսօր» — граница тающего инея: 2013, тот же угол
    def s8(self, t):
        T = self.T
        S = self.D.d['src']['d10']
        box = S['view']
        a = self.d01_win(box=box)
        k = ease_io(ramp(t, T['rack'], 0.7))
        win = blur(a, 16 * (1 - k))
        qb = ramp(t, T['today'] - 0.05, 1.0)
        F_extra = None
        if qb > 0:
            b = view_warp(self.d10, box)
            xn = np.linspace(0, 1, RW, dtype=np.float32)[None, :].repeat(RH, 0)
            Cs = self.Cs[RECT[1]:RECT[3], RECT[0]:RECT[2]]
            Dd = xn * 0.9 + 0.1 * (np.linspace(0, 1, RH, dtype=np.float32)[:, None]) + 0.12 * (Cs - 0.5)
            p = ease_io(qb) * 1.25 - 0.1
            sel = sstep(p + 0.03, p - 0.03, Dd)
            win = a * (1 - sel[:, :, None]) + b * sel[:, :, None]
            band = np.exp(-((Dd - p - 0.02) / 0.045) ** 2) * (qb < 1)
            F_extra = np.zeros((H, W), np.float32)
            F_extra[RECT[1]:RECT[3], RECT[0]:RECT[2]] = band * (0.55 + 0.45 * self.C[RECT[1]:RECT[3], RECT[0]:RECT[2]])
        color = ease_io(ramp(t, T['today'], 1.0))
        fr = self.frost_bw * (1 - color) + self.frost * color
        content = self.full_content(win, fill=self.frost_dim)
        F = 1 - self.rect_soft
        if F_extra is not None:
            F = np.maximum(F, F_extra)
        img = self.compose(content, F, frost=fr)
        if k < 1:
            prev = self.s7(T['rack'] - 1 / FPS)
            prev = blur(prev, 18 * k)
            img = prev * (1 - k) + img * k
        return img

    # 9 — дыхание закрывает 2013, в инее продышан глазок: юла докручивается и падает; тишина; девиз пальцем
    def s9(self, t):
        T = self.T
        tt = (self.top_n - 1) / FPS - max(0.0, T['fall'] - t)          # конец съёмки — на конце голоса
        tt = max(tt, 3.0)
        if t >= T['fall']:
            tt = (self.top_n - 1) / FPS
        yc = 730
        tw = self.top_win(t, tt, 1.0)
        h = tw.shape[0]
        base = self.frost_dim.copy()
        base[yc - h // 2:yc - h // 2 + h, RECT[0]:RECT[0] + RW] = tw
        pp = ease_io(ramp(t, T['peep'], 1.5))
        hole = self.melt_hole(500, yc, 205, pp, rough=0.28, w=0.08) if pp > 0 else np.zeros((H, W), np.float32)
        hole = hole * (1 - ramp(t, T['fogF'] + 0.15, 0.3))        # под последним туманом глазок замерзает — девиз на чистом
        F = 1 - hole
        img = self.compose(base, F)
        if t < T['peep'] + 0.1:
            k = 1 - ease(ramp(t, T['fog9'], 0.3))
            if k > 0:
                prev = self.s8(T['fog9'] - 1 / FPS)
                img = img * (1 - k) + prev * k
        fm = self.fog_mask(500, 730, 520, t, T['fog9'], life=1.6)
        if fm is not None:
            img = img * (1 - fm[:, :, None]) + self.fogged(img) * fm[:, :, None]
        if t >= T['fogF']:
            # последний экран: стекло запотело, палец пишет «Չկա, բայց կա» и chka.am
            kf = ease(ramp(t, T['fogF'], 0.3))
            d = np.hypot((self.xx - 500) / 470, (self.yy - 760) / 560) + 0.22 * (self.Cs - 0.5)
            fmF = np.clip((1.05 - d) / 0.2, 0, 1) * kf * 0.98
            fogged = self.fogged(img) * 0.5 + np.array([0.80, 0.81, 0.83], np.float32) * 0.5
            img = img * (1 - fmF[:, :, None]) + fogged * fmF[:, :, None]
            m1 = self.write_mask('m1', 'Չկա,', 190, 640, t, T['motto'], 0.2)
            m2 = self.write_mask('m2', 'բայց կա', 150, 840, t, T['motto'] + 0.95, 0.17)
            m3 = self.write_mask('m3', 'chka.am', 92, 1010, t, T['motto'] + 2.35, 0.09, weight=b'Bold')
            m = np.maximum.reduce([m1, m2, m3])
            wet = self.frost_dim * 0.75
            img = img * (1 - m[:, :, None]) + wet * m[:, :, None]
        return img

    # ---------------------------------------------------------------- обложка
    def cover(self, path):
        win = self.d01_win(1.0)
        content = self.full_content(win)
        hole = self.palm_hole(500, 800, 300, 1.0)
        F = 1 - hole
        img = self.compose(content, F)
        img = (np.clip(img, 0, 1) * 255).astype(np.uint8)
        im = Image.fromarray(img).convert('RGBA')
        lay = Image.new('RGBA', im.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(lay)
        f = Mixed(F_SUB, 100)
        for txt, y in (('Մանկական', 300), ('աշխարհ', 1120)):
            tw = f.getlength(txt)
            f.draw(dr, ((RECT[0] + RECT[2]) / 2 - tw / 2, y), txt, (255, 255, 255, 255))
        al = np.asarray(lay)[:, :, 3].astype(np.float32) / 255
        shd = np.clip(cv2.GaussianBlur(al, (0, 0), 14) * 1.1 + cv2.GaussianBlur(al, (0, 0), 3), 0, 1)
        base = np.asarray(im.convert('RGB')).astype(np.float32) / 255
        base = base * (1 - shd[:, :, None] * 0.7)
        Image.fromarray((base * 255).astype(np.uint8)).paste(lay, (0, 0), lay)
        out = Image.fromarray((base * 255).astype(np.uint8))
        out.paste(lay, (0, 0), lay)
        f2 = ImageFont.truetype(F_LAT, 64)
        d2 = ImageDraw.Draw(out)
        tw = f2.getlength('1939')
        d2.text(((RECT[0] + RECT[2]) / 2 - tw / 2, 430), '1939', font=f2, fill=GOLD)
        out.save(path, quality=92)


# ---------------------------------------------------------------- звук
def sound_events(D, T):
    """(файл, время, dB): мягкий звук у каждого появления и события; тишина на «Բայց գիտե՞ս» и в конце."""
    E = [
        ('snow_steps-1', 0.0, -24, 'root'),
        ('frost_grow-1', T['frost1'], -16, 'el'),
        ('breath_glass-1', T['breath1'] - 0.1, -12, 'el'),
        ('glass_wipe-1', T['wipe2'], -14, 'el'),
        ('coin_drop-1', T['coin'] - 0.04, -12, 'el'),
        ('carousel_far-1', T['ride'] - 0.1, -22, 'el'),
        ('ice_melt_drip-1', T['melt3'], -18, 'el'),
        ('crowd_shop_far-1', T['depth'] - 0.2, -26, 'el'),
        ('parquet_creak-1', T['creak'] - 0.05, -14, 'el'),
        ('mirror_shimmer-1', T['garland'] - 0.1, -20, 'el'),
        ('glass_ting-1', T['glare'], -18, 'el'),
        ('frost_grow-1', T['regrow'], -18, 'el'),
        ('finger_squeak-1', T['write'], -14, 'el'),
        ('ice_melt_drip-1', T['drip'], -16, 'el'),
        ('glass_ting-1', T['f1'] - 0.03, -17, 'el'),
        ('glass_ting-1', T['f2'] - 0.03, -15, 'el'),
        ('fabric_swish-1', T['f3'] - 0.05, -14, 'el'),
        ('breath_glass-1', T['fog6'] - 0.1, -15, 'el'),
        ('glass_wipe-1', T['band'], -15, 'el'),
        ('top_spin-1', T['spin'], -17, 'el'),
        ('frost_grow-1', T['bw'], -17, 'el'),
        ('light_off_buzz-1', T['out'] - 0.2, -15, 'el'),
        ('frost_grow-1', T['frost7'], -19, 'el'),
        ('ice_melt_drip-1', T['today'], -17, 'el'),
        ('breath_glass-1', T['fog9'] - 0.1, -15, 'el'),
        ('top_spin-1', T['peep'], -20, 'el'),
        ('top_fall-1', T['fall'] - 0.55, -13, 'el'),
        ('breath_glass-1', T['fogF'] - 0.1, -14, 'el'),
        ('finger_squeak-1', T['motto'], -14, 'el'),
        ('finger_squeak-1', T['motto'] + 1.5, -16, 'el'),
    ]
    return E


def build_audio(D, V, out_wav):
    T = V.T
    ev = sound_events(D, T)
    # тишина на «Բայց գիտե՞ս ինչ» (ничего, кроме голоса) — ни одно событие не звучит в окне
    hush0, hush1 = T['hush'], T['write']
    inputs = ['-i', str(ROOT / D.d['voice']['file'])]
    filt = []
    labels = ['[v0]']
    filt.append('[0:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.0[v0]')
    for k, (name, at, db, where) in enumerate(ev):
        f = ROOT / ('content/sfx/eleven' if where == 'el' else 'content/sfx') / f'{name}.mp3'
        if not f.exists():
            sys.exit(f'СТОП: нет звука {f}')
        inputs += ['-i', str(f)]
        ms = max(0, int(at * 1000))
        fade = ''
        # звук, заходящий в тишину, гаснет до неё
        if at < hush0 < at + 4:
            fade = f',afade=t=out:st={max(0.01, hush0 - at - 0.25):.3f}:d=0.25'
        filt.append(f'[{k + 1}:a]aresample=48000,aformat=channel_layouts=stereo,volume={db}dB,afade=t=in:d=0.04{fade},adelay={ms}|{ms}[s{k}]')
        labels.append(f'[s{k}]')
    filt.append(''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=longest,apad,atrim=0:{D.dur}[mix]')
    raw = out_wav.with_suffix('.raw.wav')
    sh([FF, '-y', '-v', 'error'] + inputs + ['-filter_complex', ';'.join(filt), '-map', '[mix]', '-ar', '48000', str(raw)])
    lufs = measure_lufs(raw)
    gain = D.d['target_lufs'] - lufs
    sh([FF, '-y', '-v', 'error', '-i', str(raw), '-af', f'volume={gain:.2f}dB,alimiter=limit=0.89:attack=5:release=50', '-ar', '48000', str(out_wav)])
    fix = D.d['target_lufs'] - measure_lufs(out_wav)          # второй заход: ограничитель и замер расходятся
    if abs(fix) > 0.2:
        gain += fix
        sh([FF, '-y', '-v', 'error', '-i', str(raw), '-af', f'volume={gain:.2f}dB,alimiter=limit=0.89:attack=5:release=50', '-ar', '48000', str(out_wav)])
    return {'raw_lufs': lufs, 'gain': gain, 'final_lufs': measure_lufs(out_wav), 'events': [[n, round(a, 2), d] for n, a, d, _ in ev]}


def measure_lufs(path):
    r = subprocess.run([FF, '-hide_banner', '-nostats', '-i', str(path), '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True)
    lines = [ln for ln in r.stderr.splitlines() if ln.strip().startswith('I:')]
    return float(lines[-1].split()[1])


# ---------------------------------------------------------------- рендер
def render_part(args):
    desc, f0, f1, out = args
    D = Desc(desc)
    V = Vitrina(D)
    p = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '-r', str(FPS), str(out)],
                         stdin=subprocess.PIPE)
    for i in range(f0, f1):
        img = V.frame(i / FPS)
        p.stdin.write((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    p.stdin.close()
    p.wait()
    return out


def render(D, to=None, procs=4, out=None):
    from multiprocessing import Pool
    rep = D.rep
    parts_dir = rep / 'parts'
    parts_dir.mkdir(parents=True, exist_ok=True)
    dur = D.dur if to is None else min(to, D.dur)
    n = int(round(dur * FPS))
    k = max(1, min(procs, 4))
    bounds = [round(n * j / (k * 2)) for j in range(k * 2 + 1)]
    jobs = [(str(D.path), bounds[j], bounds[j + 1], str(parts_dir / f'part{j:02d}.mp4')) for j in range(k * 2)]
    with Pool(k) as pool:
        pool.map(render_part, jobs)
    lst = parts_dir / 'list.txt'
    lst.write_text(''.join(f"file '{j[3]}'\n" for j in jobs))
    silent = rep / 'video.mp4'
    sh([FF, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(silent)])
    V = Vitrina(D)
    wav = rep / 'mix.wav'
    snd = build_audio(D, V, wav)
    (rep / 'sound.json').write_text(json.dumps(snd, ensure_ascii=False, indent=1))
    out = Path(out) if out else ROOT / D.d['out']
    out.parent.mkdir(parents=True, exist_ok=True)
    sh([FF, '-y', '-v', 'error', '-i', str(silent), '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
        '-t', f'{dur:.3f}', '-movflags', '+faststart', str(out)])
    print('готово', out, snd['final_lufs'], 'LUFS')
    return out


def sheet(video, out, every=1.0, cols=9):
    dur = float(sh([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)]).strip())
    ts = [round(x * every, 2) for x in range(int(dur / every) + 1)]
    tw, th = 216, 384
    rows = math.ceil(len(ts) / cols)
    S = Image.new('RGB', (cols * tw, rows * (th + 26)), (20, 20, 20))
    d = ImageDraw.Draw(S)
    tmp = Path(out).parent / '_sheet'
    tmp.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(ts):
        p = tmp / f'{i:03d}.jpg'
        sh([FF, '-y', '-v', 'error', '-ss', str(min(t, dur - 0.05)), '-i', str(video), '-frames:v', '1', '-vf', f'scale={tw}:{th}', str(p)])
        S.paste(Image.open(p), ((i % cols) * tw, (i // cols) * (th + 26)))
        d.text(((i % cols) * tw + 6, (i // cols) * (th + 26) + th + 5), f'{t:.1f} s', fill=(255, 255, 255))
    S.save(out, quality=85)
    return out


def check(D, V):
    red = []
    out = ROOT / D.d['out']
    info = json.loads(sh([FP, '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate:format=duration,size', '-of', 'json', str(out)]))
    vs = [s for s in info['streams'] if s['codec_type'] == 'video'][0]
    if (vs['width'], vs['height']) != (W, H):
        red.append('размер')
    if vs['r_frame_rate'] != '60/1':
        red.append('к/с ' + vs['r_frame_rate'])
    mb = int(info['format']['size']) / 1e6
    if mb > 48:
        red.append(f'файл {mb:.1f} МБ > 48')
    lufs = measure_lufs(out)
    if abs(lufs - D.d['target_lufs']) > 1:
        red.append(f'громкость {lufs:.1f} LUFS')
    e = subs_vs_voice(D)
    if e:
        red.append('субтитры ≠ голос: ' + e)
    T = V.T
    ev = sorted(set([0.0] + [v for k, v in T.items() if k != 'end'] + [c['s'] for c in V.chunks if False]))
    holes = [(round(a, 2), round(b, 2)) for a, b in zip(ev, ev[1:]) if b - a > 2.5]
    for c in V.chunks:
        if c['s'] < c['toks'][0]['s'] - 0.15:
            red.append(f'субтитр раньше голоса: {c["toks"][0]["t"]}')
    rep = {'size_mb': round(mb, 2), 'fps': vs['r_frame_rate'], 'lufs': lufs, 'dur': float(info['format']['duration']),
           'event_holes_gt_2_5': holes, 'red': red}
    (D.rep / 'check.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return red


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['prep', 'stills', 'render', 'cover', 'check', 'subs'])
    ap.add_argument('desc')
    ap.add_argument('times', nargs='?')
    ap.add_argument('--to', type=float)
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--out')
    a = ap.parse_args()
    D = Desc(a.desc)
    D.rep.mkdir(parents=True, exist_ok=True)
    if a.cmd == 'prep':
        prep(D)
    elif a.cmd == 'subs':
        V = Vitrina(D)
        for c in V.chunks:
            print(f"{c['s']:6.2f}–{c['e']:6.2f}  " + ' '.join(tk['t'] for tk in c['toks']))
        print('subsVsVoice:', subs_vs_voice(D) or 'ok')
        print(json.dumps({k: round(v, 2) for k, v in V.T.items()}, ensure_ascii=False))
    elif a.cmd == 'stills':
        V = Vitrina(D)
        od = D.rep / 'stills'
        od.mkdir(parents=True, exist_ok=True)
        for t in [float(x) for x in a.times.split(',')]:
            img = V.frame(t)
            Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(od / f't{t:05.2f}.png')
            print(od / f't{t:05.2f}.png')
    elif a.cmd == 'render':
        out = render(D, a.to, a.procs, a.out)
        sheet(out, str(out).replace('.mp4', '-sheet.jpg'))
    elif a.cmd == 'cover':
        V = Vitrina(D)
        V.cover(ROOT / D.d['cover'])
        print(ROOT / D.d['cover'])
    elif a.cmd == 'check':
        V = Vitrina(D)
        red = check(D, V)
        sys.exit(1 if red else 0)


if __name__ == '__main__':
    main()
