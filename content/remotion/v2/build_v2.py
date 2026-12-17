#!/usr/bin/env python3
"""Сборщик роликов VIDEO-V2 (docs/VIDEO-V2.md): кадры PIL → ffmpeg, без Remotion.

  python3 content/remotion/v2/build_v2.py content/scenes/<имя>.json            — всё: планы (кэш), склейка, звук, проверки
  python3 content/remotion/v2/build_v2.py content/scenes/<имя>.json --shots 1-4 — только эти планы в кэш (долгий рендер по частям)
  python3 content/remotion/v2/build_v2.py content/scenes/<имя>.json --check    — только проверки готового mp4

Обычно запускается из tools/build_video.py (закон роликов проверяется там). Пишет content/out/<имя>.mp4, -cover.jpg (= первый кадр),
-sheet.jpg (середина каждого плана), -caption.txt (из сцены), -v2.json (проверки качества; verdict green/red).
Формат A «одна точка, сто лет»: план = архивное фото на весь экран (размытая копия фоном, само фото по ширине, наезд), над ним
год (крутится счётчиком к следующему году в конце плана) и строка; последний план — рисунок станка на весь экран.
Формат C «живой архив» (ShotC): фото/рисунок на весь экран, наезд + параллакс по карте глубины, снег-частицы, метка темы,
год под ней, финальная строка; склейка на долю (sync_check_c); длина 25–40 с (DUR_RANGE).
Видимое — только архив и рисунки станка; код двигает, режет, смешивает и пишет текст (CLAUDE.md §4, «Ролики»).
"""
import hashlib, json, math, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import build_video as bv   # шрифты и смешанный армянский/латинский текст обложки
import layouts as lay      # A16 (12.12): раскладки кадра table / kinetic / split (content/remotion/src/layouts/)
import sound_system as ss  # 16.12 «звук как система»: авто-SFX, подложка вверх в паузах, пол −23 LUFS, финальный аккорд, обработка голоса

from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
OUT = ROOT / 'content/out'
INK = (247, 240, 228)
# безопасная зона TikTok (CLAUDE скилл chka-motion §Б): текст x 110–970, y 270–1440; на высотах 820–1440 — не правее 840
ZONE = (110, 270, 970, 1440)
BTN_Y, BTN_X = 820, 840
YEAR_Y, CAP_Y, SUB_Y = 300, 520, 600       # верх строк года, подписи, второй строки
PHOTO_BOX = (0, 660, W, 1640)              # куда вписывается фото
ROLL = 0.34                                # счётчик года крутится столько секунд в конце плана
# пороги проверок (VIDEO-V2 §6) — не ослаблять
LUFS, LUFS_TOL, PEAK = -20.0, 1.0, -1.8
AAC_MARGIN = 1.2   # 17.12 (g-market А4): AAC в mp4 добавляет к пику wav до ~1,1 dB (wav −2,2 → mp4 −1,1) — запас под кодек, порог PEAK тот же
LUFS_VO = -14.0   # 09.12 (решение Нарека 08.12: без голоса роликов больше не делать): с голосом — −14 LUFS, как у шаблона


def vo_file(S):
    """Голос V2: блок "vo" {"file": "content/vo/<имя>.mp3", "at": 0.05, "db": 0}; файла нет в сцене — content/vo/<имя>.mp3, если лежит."""
    v = S.get('vo')
    if not v:
        return None
    f = P(v.get('file') or f'content/vo/{S["name"]}.mp3')
    return f if f.exists() else None


def lufs_target(S):
    return LUFS_VO if S.get('vo') else LUFS
UPSCALE_MAX = 2.0                          # во сколько раз фото растянуто от исходника
LAPLACE_MIN = 30.0                         # резкость фото в кадре (дисперсия лапласиана, 0–255)
DUR_MIN, DUR_MAX = 12.0, 25.0
DUR_RANGE = {'C': (25.0, 40.0)}            # V2-C «живой архив»: 6–9 планов по 3–5 с, 25–40 с (VIDEO-V2 §3)


def dur_range(S):
    # A13 (12.12): сцена закона студии (r29+ или "meta.studio") — длина по оси length закона (STUDIO.md §6: 10–90 с), а не по формату:
    # предел V2-A 12–25 с взят у безголосых лидеров (VIDEO-V2 §2–3), а голос по фразам с паузами С21 его перерастает (Конд v3: голос 33,7 с)
    if bv.sl.on(S):
        return bv.sl.STUDIO_LEN
    return DUR_RANGE.get(S.get('v2'), (DUR_MIN, DUR_MAX))


def _tool(name):
    """ffmpeg/ffprobe, который запускается на этой машине (_bin — сборка для Мака; в Linux-VM — системный)."""
    for c in (str(ROOT / '_bin' / name), shutil.which(name), f'/usr/bin/{name}', f'/opt/homebrew/bin/{name}'):
        try:
            if c and subprocess.run([c, '-version'], capture_output=True, timeout=20).returncode == 0:
                return c
        except (OSError, subprocess.TimeoutExpired):
            continue
    raise SystemExit(f'нет рабочего {name}')


FFMPEG, FFPROBE = _tool('ffmpeg'), _tool('ffprobe')


def P(p):
    p = str(p)
    return ROOT / (p[5:] if p.startswith('repo:') else p)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def cam_a(sh, t):
    """Прогресс камеры плана 0…1 в момент t. A11 С9 (docs/STUDIO.md): "hold" — стоп на детали голоса в конце плана, с:
    камера доходит до цели за dur − hold и стоит (зум и параллакс). Без hold — как раньше, ровно весь план."""
    hold = min(float(sh.d.get('hold', 0) or 0), sh.dur * 0.6)
    if hold <= 0:
        return t / max(sh.dur, 1e-6)
    x = min(1.0, max(0.0, t / max(sh.dur - hold, 1e-6)))
    return 1 - (1 - x) ** 2        # подход к стопу с замедлением: скорость у цели → 0, без рывка (С13)


def font_hy(size):
    return bv._font(bv.HY_FONT, size, 700)


def font_lat(size):
    return bv._font(bv.LAT_FONT, size, 700)


def text_img(text, size, lat=False, max_w=ZONE[2] - ZONE[0] - 20):
    """RGBA-картинка строки с мягкой тенью; армянский и латиница — каждым своим шрифтом (как обложка).
    Не влезает в ширину безопасной зоны — кегль уменьшается (не ниже 0,7 исходного), текст не режется.
    "\\n" в строке (10.12, r25: вопрос-крючок длиннее зоны) — строки по центру одна под другой, кегль общий."""
    if '\n' in text:
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        for sz in range(size, int(size * 0.7) - 1, -2):
            ims = [_text_img(l, sz, lat) for l in lines]
            if max(i.width for i in ims) <= max_w:
                break
        gap = int(sz * 0.12)
        out = Image.new('RGBA', (max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)), (0, 0, 0, 0))
        y = 0
        for i in ims:
            out.alpha_composite(i, ((out.width - i.width) // 2, y))
            y += i.height + gap
        return out
    for sz in range(size, int(size * 0.7) - 1, -2):
        im = _text_img(text, sz, lat)
        if im.width <= max_w:
            return im
    return im


def _text_img(text, size, lat=False):
    f = font_lat(size) if lat else font_hy(size)
    d0 = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    w = int(d0.textlength(text, font=f) if lat else bv._mixed(d0, (0, 0), text, f, measure=True)) + 8
    h = int(size * 1.45)
    im = Image.new('RGBA', (w + 40, h + 40), (0, 0, 0, 0))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
    for layer, col in ((sh, (20, 12, 6, 200)), (im, INK + (255,))):
        d = ImageDraw.Draw(layer)
        if lat:
            d.text((20, 20), text, font=f, fill=col)
        else:
            bv._mixed(d, (20, 20), text, f, fill=col)
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 4))
    out.alpha_composite(im)
    bb = out.getbbox() or (0, 0, 1, 1)
    return out.crop(bb)


def load_src(sh):
    im = Image.open(P(sh['src'])).convert('RGB')
    c = sh.get('crop')            # доли [x0, y0, x1, y1] — срезать полосу PastVu и т.п.
    if c:
        im = im.crop((int(c[0] * im.width), int(c[1] * im.height), int(c[2] * im.width), int(c[3] * im.height)))
    return im


def cover_resize(im, w, h, fx=0.5, fy=0.5):
    s = max(w / im.width, h / im.height)
    r = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
    x = int((r.width - w) * fx)
    y = int((r.height - h) * fy)
    return r.crop((x, y, x + w, y + h))


BG = (22, 16, 11)                         # фон под фото, где фото не достаёт до края (там видны часы)
BRASS = (205, 168, 104)
CLOCK_C, CLOCK_R = (540, 1090), 410       # часы: центр и радиус
FEATHER = 150                              # мягкий край фото, если оно ниже экрана
# M5 (решение Нарека 12.12 03:20): вид C «Галерея» (kit/looks/look-C.tsx) у фото V2-A — сцена "look": "C". Фото — отпечаток в паспарту
# на светлой стене музея (свет сверху, тени по углам), многослойная мягкая тень, медленный зум внутри рамки; год — музейная этикетка под отпечатком.
GAL_WALL = (239, 236, 230)
GAL_MAT_COL = (251, 250, 247)
GAL_INK = (30, 27, 24)
GAL_CARD = (110, 170, 860, 960)            # x, y, w, h отпечатка с паспарту (низ 1130: этикетка 1160–1272, субтитры с 1290)
GAL_MAT = 26
GAL_SHADOW = ((0, 1, 2, 0.28), (0, 12, 22, 0.20), (0, 54, 90, 0.26))   # = look-C SPEC.shadow (dx, dy, blur, alpha)


def beat_time(S, n):
    b = S['beat']
    return float(b['first']) + n * float(b['period'])


def timeline(S):
    """Начала и концы планов по сетке долей музыки: смена года (= склейка) всегда на доле."""
    if 'beat' not in S:
        t, out = 0.0, []
        for d in S['shots']:
            out.append((t, t + float(d['dur'])))
            t += float(d['dur'])
        return out
    out, n = [], 0
    for i, d in enumerate(S['shots']):
        t0 = 0.0 if i == 0 else beat_time(S, n)
        n += int(d['beats']) if i else int(d['beats'])
        out.append((t0, beat_time(S, n)))
    return out


def starts(S):
    tl = timeline(S)
    return [a for a, _ in tl], tl[-1][1]


def frames_of(S, i):
    fps = int(S.get('fps', 60))
    a, b = timeline(S)[i]
    return round(a * fps), round(b * fps)


# ---------- часы (моушн-графика кодом, CLAUDE.md §4 «Ролики»): стрелки назад, скорость растёт, щелчок на склейке ----------
_THETA = {}


def clock_angles(S):
    """Минутная стрелка (градусы, по часовой +) на каждый кадр ролика; часовая = минутная / 12 + сдвиг."""
    key = json.dumps([S.get('beat'), [d.get('beats') for d in S['shots']], S.get('clock')], sort_keys=True)
    if key in _THETA:
        return _THETA[key]
    fps = int(S.get('fps', 60))
    tl = timeline(S)
    total = tl[-1][1]
    c = S.get('clock') or {}
    v0, v1 = float(c.get('speed_from', 160)), float(c.get('speed_to', 1500))
    fz = c.get('freeze')                    # [от, до] в секундах — часы стоят
    cuts = [a for a, _ in tl[1:-1]]          # склейки до финала — щелчок механизма
    t_fin = tl[-1][0]
    th, out, acc = 0.0, [], 0.0
    n = round(total * fps) + 2
    for k in range(n):
        t = k / fps
        if t < t_fin:
            stop = fz and fz[0] <= t < fz[1]
            if not stop:
                ramp = 1.0
                if fz and fz[1] <= t < fz[1] + 0.5:
                    ramp = ease((t - fz[1]) / 0.5)
                v = (v0 + (v1 - v0) * (t / t_fin) ** 1.6) * ramp
                th -= v / fps
            for ct in cuts:                 # рывок назад на щелчке: 3 кадра, начинается ровно на склейке
                if 0 <= t - ct < 3 / fps and not (fz and fz[0] <= ct < fz[1] and abs(ct - fz[0]) > 1e-6):
                    th -= 14 / 3
            out.append(th)
            acc = th
        else:
            # финал: стрелки встают на 20:26 (= 2026) с лёгким перелётом
            tgt_m = float(c.get('final_min', 156.0))
            base = acc - ((acc - tgt_m) % 360)          # ближайшая позиция цели позади (стрелки идут назад до конца)
            x = (t - t_fin) / float(c.get('settle', 0.8))
            if x >= 1:
                out.append(base)
            else:
                e = 1 - (1 - x) ** 3
                over = math.sin(min(1, x) * math.pi) * 4 * (1 - x)
                out.append(acc + (base - acc) * e - over)
    _THETA[key] = out
    return out


def _dial():
    if 'dial' in _THETA:
        return _THETA['dial']
    R = CLOCK_R
    im = Image.new('RGBA', (2 * R + 40, 2 * R + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = R + 20
    d.ellipse([c - R, c - R, c + R, c + R], fill=(30, 22, 14, 150), outline=BRASS + (255,), width=12)
    d.ellipse([c - R + 26, c - R + 26, c + R - 26, c + R - 26], outline=BRASS + (200,), width=3)
    for m in range(60):
        a = math.radians(m * 6)
        r0 = R - 34 if m % 5 else R - 60
        w = 3 if m % 5 else 7
        d.line([c + math.sin(a) * r0, c - math.cos(a) * r0, c + math.sin(a) * (R - 22), c - math.cos(a) * (R - 22)], fill=BRASS + (235,), width=w)
    f = font_lat(54)
    for h, rn in enumerate(['XII', 'I', 'II', 'III', 'IIII', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI']):
        a = math.radians(h * 30)
        x, y = c + math.sin(a) * (R - 105), c - math.cos(a) * (R - 105)
        tw = d.textlength(rn, font=f)
        d.text((x - tw / 2, y - 34), rn, font=f, fill=BRASS + (235,))
    _THETA['dial'] = im
    return im


def draw_clock(fr, theta, alpha):
    """Циферблат + две стрелки; alpha — общая прозрачность слоя часов (поверх фото — тише)."""
    if alpha <= 0:
        return
    lay = Image.new('RGBA', fr.size, (0, 0, 0, 0))
    dial = _dial()
    lay.alpha_composite(dial, (CLOCK_C[0] - dial.width // 2, CLOCK_C[1] - dial.height // 2))
    d = ImageDraw.Draw(lay)
    cx, cy = CLOCK_C
    for ang, ln, w, col in ((theta / 12 + 240, CLOCK_R * 0.52, 22, (226, 196, 140, 255)), (theta, CLOCK_R * 0.80, 13, (240, 214, 160, 255))):
        a = math.radians(ang)
        sx, sy = math.sin(a), -math.cos(a)
        px, py = -sy, sx
        tail = 60
        pts = [(cx - sx * tail + px * w / 2, cy - sy * tail + py * w / 2), (cx + sx * ln * 0.86 + px * w / 2, cy + sy * ln * 0.86 + py * w / 2),
               (cx + sx * ln, cy + sy * ln), (cx + sx * ln * 0.86 - px * w / 2, cy + sy * ln * 0.86 - py * w / 2), (cx - sx * tail - px * w / 2, cy - sy * tail - py * w / 2)]
        d.polygon([(x + 6, y + 8) for x, y in pts], fill=(0, 0, 0, 120))
        d.polygon(pts, fill=col)
    d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=BRASS + (255,))
    if alpha < 1:
        lay.putalpha(lay.getchannel('A').point(lambda v: int(v * alpha)))
    fr.alpha_composite(lay)


def gallery_wall():
    """Стена галереи (look-C): ровный тон, свет сверху, мягкие тени по углам + отпечаток в паспарту с многослойной тенью (статично)."""
    import numpy as np
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.ones((H, W, 3), np.float32) * np.array(GAL_WALL, np.float32)
    top = np.clip(1 - (((xx - W * 0.5) / (W * 0.8)) ** 2 + ((yy + H * 0.05) / (H * 0.55)) ** 2), 0, 1)   # свет сверху
    base += (255 - base) * (top[..., None] * 0.55)
    r = np.sqrt(((xx - W * 0.5) / (W * 1.2)) ** 2 + ((yy - H * 0.4) / (H * 0.9)) ** 2)
    vig = np.clip((r - 0.55) / 0.45, 0, 1) * 0.22                                                        # тени по углам
    base = base * (1 - vig[..., None]) + np.array((40, 30, 20), np.float32) * vig[..., None]
    fr = Image.fromarray(np.clip(base, 0, 255).astype('uint8')).convert('RGBA')
    x, y, w, h = GAL_CARD
    for dx, dy, b, a in GAL_SHADOW:
        pad = int(b * 2) + 4
        sh = Image.new('L', (w + 2 * pad, h + 2 * pad), 0)
        ImageDraw.Draw(sh).rectangle([pad, pad, pad + w, pad + h], fill=int(255 * a))
        sh = sh.filter(ImageFilter.GaussianBlur(max(1, b / 2)))
        layer = Image.new('RGBA', sh.size, (40, 30, 20, 0))
        layer.putalpha(sh)
        fr.alpha_composite(layer, (x - pad + dx, y - pad + dy))
    d = ImageDraw.Draw(fr)
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=GAL_MAT_COL + (255,))
    d.rectangle([x + GAL_MAT - 1, y + GAL_MAT - 1, x + w - GAL_MAT, y + h - GAL_MAT], outline=(200, 196, 188, 255))
    return fr


def gallery_label(year):
    """Музейная этикетка под отпечатком: белая карточка, засечный год тушью, волосяная линия, акцент — короткая черта (look-C)."""
    f = bv._font(bv.LAT_FONT, 46, 600)
    w, h, pad = 300, 112, 30
    im = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('L', im.size, 0)
    ImageDraw.Draw(sh).rectangle([pad, pad + 4, pad + w, pad + h + 4], fill=46)
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    shadow = Image.new('RGBA', im.size, (40, 30, 20, 0))
    shadow.putalpha(sh)
    im.alpha_composite(shadow)
    d = ImageDraw.Draw(im)
    d.rectangle([pad, pad, pad + w, pad + h], fill=(255, 255, 255, 255))
    d.text((pad + 28, pad + 16), year, font=f, fill=GAL_INK + (255,))
    d.line([pad + 28, pad + 84, pad + w - 28, pad + 84], fill=(222, 219, 213, 255), width=1)
    d.line([pad + 28, pad + 84, pad + 88, pad + 84], fill=(142, 59, 46, 255), width=3)
    return im


class Shot:
    def __init__(self, S, i, t0):
        self.S, self.i, self.d = S, i, S['shots'][i]
        self.fps = int(S.get('fps', 60))
        self.f0, self.f1 = frames_of(S, i)
        self.n = self.f1 - self.f0
        self.t0, self.dur = self.f0 / self.fps, self.n / self.fps
        self.full = bool(self.d.get('full'))
        src = load_src(self.d)
        self.src_w, self.src_h = src.size
        z = self.d.get('zoom', [1.0, 1.04])
        self.z0, self.z1 = float(z[0]), float(z[1])
        fx, fy = self.d.get('focus', [0.5, 0.5])
        self.gal = S.get('look') == 'C' and not self.full
        if self.gal:
            cx, cy, cw, ch = GAL_CARD
            self.gw, self.gh = cw - 2 * GAL_MAT, ch - 2 * GAL_MAT
            self.gs = max(self.gw / src.width, self.gh / src.height)
            s = self.gs * self.z1
            self.big = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
            self.fx, self.fy = fx, fy
            self.scale = self.gs
            self.fit = (round(src.width * self.gs), round(src.height * self.gs))
        elif self.full:
            self.base = cover_resize(src, W, H, fx, fy)
            self.alt = cover_resize(load_src({'src': self.d['then'], 'crop': self.d.get('crop')}), W, H, fx, fy) if self.d.get('then') else None
            sh_y = int(self.d.get('shift', 0))
            if sh_y:
                self.base, self.alt = (self._shift(im, sh_y) if im is not None else None for im in (self.base, self.alt))
            self.fit = (W, H)
            self.scale = W / src.width * (H / H)
            self.scale = max(W / src.width, H / src.height)
        else:
            # фото на весь экран: по высоте, если исходник позволяет (увеличение ≤ UPSCALE_MAX с наездом), иначе — по ширине
            # с мягким краем, а сверху и снизу — часы на тёмном фоне (не карточка, не размытая копия)
            s = max(W / src.width, H / src.height)
            s = min(s, UPSCALE_MAX / self.z1)
            s = max(s, W / src.width)
            self.scale = s
            sw, sh = round(src.width * s * self.z1), round(src.height * s * self.z1)
            self.big = src.resize((sw, sh), Image.LANCZOS)
            self.fx, self.fy = fx, fy
            self.fit = (round(src.width * s), round(src.height * s))
        self.cap = text_img(self.d['cap'], 72) if self.d.get('cap') else None
        self.sub = text_img(self.d['sub'], 52, lat=True) if self.d.get('sub') else None
        self.text_boxes = []
        self.theta = clock_angles(S)

    @staticmethod
    def _shift(im, dy):
        out = Image.new('RGB', (W, H))
        top = 14
        mir = im.crop((0, top, W, top + dy + 140)).transpose(Image.FLIP_TOP_BOTTOM).filter(ImageFilter.GaussianBlur(14))
        out.paste(mir, (0, 0))
        body = im.crop((0, top, W, H - dy + top))
        m = Image.linear_gradient('L').resize((W, 140))
        out.paste(body.crop((0, 0, W, 140)), (0, dy), m)
        out.paste(body.crop((0, 140, W, body.height)), (0, dy + 140))
        g = Image.linear_gradient('L').rotate(180).resize((W, dy + 380)).point(lambda v: int(v * 0.42))
        out.paste((14, 10, 6), (0, 0), g)
        return out

    def upscale(self):
        return round(self.scale * self.z1, 3)

    def photo(self, z):
        """Кадр фото при наезде z (z0…z1): вырезка из заранее увеличенного до z1 исходника."""
        k = z / self.z1
        vw, vh = self.big.width * k, self.big.height * k          # размер фото на экране
        ow, oh = min(W, vw), min(H, vh)                            # видимая часть на экране
        # окно в координатах big
        cw, ch = min(self.big.width, ow / k), min(self.big.height, oh / k)
        x0 = max(0.0, (self.big.width - cw) * self.fx)
        y0 = max(0.0, (self.big.height - ch) * self.fy)
        im = self.big.resize((round(ow), round(oh)), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
        return im

    def geom(self, t):
        """Окно фото (не full) в момент t: k (экран/big), x0, y0 (левый верх окна в big), ow, oh (видимый размер) — как в photo()."""
        a = cam_a(self, t)
        z = self.z0 + (self.z1 - self.z0) * (ease(a) * 0.5 + a * 0.5)
        k = z / self.z1
        ow, oh = min(W, self.big.width * k), min(H, self.big.height * k)
        cw, ch = min(self.big.width, ow / k), min(self.big.height, oh / k)
        return k, max(0.0, (self.big.width - cw) * self.fx), max(0.0, (self.big.height - ch) * self.fy), round(ow), round(oh)

    def to_screen(self, t, u, v):
        """Точка исходника (доли 0–1) → экран в момент t: слой деталей (§11) у V2-A стоит на своём месте фото (r28)."""
        if self.full:
            a = cam_a(self, t)
            z = self.z0 + (self.z1 - self.z0) * (ease(a) * 0.5 + a * 0.5)
            return W / 2 + (u * W - W / 2) * z, H / 2 + (v * H - H / 2) * z
        if self.gal:
            sz, x0, y0 = self.gal_geom(t)
            return GAL_CARD[0] + GAL_MAT + (u * self.src_w - x0) * sz, GAL_CARD[1] + GAL_MAT + (v * self.src_h - y0) * sz
        k, x0, y0, ow, oh = self.geom(t)
        return (u * self.big.width - x0) * k + (W - ow) // 2, (v * self.big.height - y0) * k + (H - oh) // 2

    def gal_geom(self, t):
        """Галерея: масштаб (экран/исходник) и левый верх окна в исходнике при зуме момента t (окно gw×gh внутри паспарту)."""
        a = cam_a(self, t)
        z = self.z0 + (self.z1 - self.z0) * (ease(a) * 0.5 + a * 0.5)
        sz = self.gs * z
        cw, ch = self.gw / sz, self.gh / sz
        return sz, max(0.0, (self.src_w - cw) * self.fx), max(0.0, (self.src_h - ch) * self.fy)

    def frame_gallery(self, t, cache):
        if 'gal_wall' not in cache:
            cache['gal_wall'] = gallery_wall()
        fr = cache['gal_wall'].copy()
        sz, x0, y0 = self.gal_geom(t)
        kb = self.gs * self.z1                                # исходник → big
        bw, bh = self.big.size                                # рамка вырезки не выходит за исходник (округление на краю)
        ph = self.big.resize((self.gw, self.gh), Image.BICUBIC,
                             box=(x0 * kb, y0 * kb, min(bw, (x0 + self.gw / sz) * kb), min(bh, (y0 + self.gh / sz) * kb)))
        fr.alpha_composite(ph.convert('RGBA'), (GAL_CARD[0] + GAL_MAT, GAL_CARD[1] + GAL_MAT))
        draw_details(self, fr, t, cache)
        if not any(x.get('el') == 'lowerthird' for x in self.d.get('kit') or []):   # есть этикетка kit — своя не нужна
            key = ('gal_label', self.d.get('year'))
            if key not in cache:
                cache[key] = gallery_label(str(self.d.get('year') or ''))
            lab = cache[key]
            a = ease((t - 0.25) / 0.5)
            if a > 0:
                im = lab.copy()
                im.putalpha(im.getchannel('A').point(lambda v: int(v * a)))
                x, y = GAL_CARD[0] - 30, GAL_CARD[1] + GAL_CARD[3] + round((1 - a) * 8)
                fr.alpha_composite(im, (x, y))
                self.text_boxes.append((x + 30, y + 30, x + lab.width - 30, y + lab.height - 30))
        return fr.convert('RGB')

    def frame(self, k, cache):
        t = k / self.fps
        if getattr(self, 'gal', False):
            return self.frame_gallery(t, cache)
        T = (self.f0 + k) / self.fps
        a = cam_a(self, t)
        z = self.z0 + (self.z1 - self.z0) * (ease(a) * 0.5 + a * 0.5)
        theta = self.theta[min(len(self.theta) - 1, self.f0 + k)]
        clock_bg, clock_over = 1.0, float(self.S.get('clock', {}).get('over', 0.42))
        if self.full:
            fr = Image.new('RGBA', (W, H), BG + (255,))
            draw_clock(fr, theta, 1.0)
            img = self.base
            if self.alt is not None:
                m = ease((t - float(self.d.get('then_at', self.dur * 0.42))) / 0.9)
                if m > 0:
                    img = Image.blend(self.base, self.alt, m)
            if z != 1.0:
                cw, ch = W / z, H / z
                x0, y0 = (W - cw) / 2, (H - ch) / 2
                img = img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
            reveal = ease((t - float(self.d.get('reveal_at', 0))) / float(self.d.get('reveal', 0.0001)))   # рисунок проявляется поверх часов
            ph = img.convert('RGBA')
            if reveal < 1:
                ph.putalpha(int(255 * reveal))
            fr.alpha_composite(ph)
            if reveal < 1:
                draw_clock(fr, theta, clock_over * (1 - reveal))
        else:
            fr = Image.new('RGBA', (W, H), BG + (255,))
            draw_clock(fr, theta, clock_bg)
            ph = self.photo(z).convert('RGBA')
            x, y = (W - ph.width) // 2, (H - ph.height) // 2
            if ph.height < H:                          # мягкий край сверху и снизу — фото растворяется в фоне с часами
                m = Image.new('L', ph.size, 255)
                g = Image.linear_gradient('L').resize((ph.width, FEATHER))
                m.paste(g, (0, 0))
                m.paste(g.rotate(180), (0, ph.height - FEATHER))
                ph.putalpha(m)
            fr.alpha_composite(ph, (x, y))
            draw_clock(fr, theta, clock_over)
        draw_details(self, fr, t, cache)          # с r28: слой деталей и у V2-A (решение Нарека 11.12 — ни одного плана «просто картинка»)
        yv = int(self.d['year'])
        key = ('y', yv)
        if key not in cache:
            cache[key] = text_img(str(yv), 200, lat=True)
        self.put(fr, cache[key], YEAR_Y)
        if self.cap is not None:
            ca = float(self.d.get('cap_at', 0.1))
            fade = 1.0 if ca <= 0 else ease((t - ca) / 0.25)
            if fade > 0:
                self.put(fr, self.cap, CAP_Y, fade)
        if self.sub is not None:
            fade = ease((t - self.d.get('sub_at', 0.6)) / 0.3)
            if fade > 0:
                self.put(fr, self.sub, CAP_Y + (self.cap.height + 18 if self.cap is not None else 0), fade)
        return fr.convert('RGB')

    def put(self, fr, im, y, alpha=1.0, x=None):
        x = (W - im.width) // 2 if x is None else x
        if alpha < 1:
            im = im.copy()
            im.putalpha(im.getchannel('A').point(lambda v: int(v * alpha)))
        fr.alpha_composite(im, (x, y))
        self.text_boxes.append((x, y, x + im.width, y + im.height))


# ---------- V2-C «Живой архив» (08.12, g-v2-02): параллакс по карте глубины + снег-частицы кодом ----------
# Видимое — архивное фото или готовый рисунок Gemini; код только сдвигает пиксели по глубине (Depth Anything V2, та же модель,
# что у станка), режет и кладёт поверх частицы снега, затемнение под текст и сам текст (CLAUDE.md §4, «Ролики»).
MODELS = Path(os.environ.get('CHKA_MODELS') or Path.home() / 'Documents' / 'chka-kitchen' / 'models')
_DEPTH = {}


def depth_of(S, d, src):
    """Глубина 0–1 (1 = ближе) по исходнику плана; кэш content/out/_v2/<имя>/depth_<ключ>.npy."""
    import numpy as np
    key = hashlib.sha1(json.dumps([d['src'], d.get('crop'), list(src.size), 'dav2s'], sort_keys=True).encode()).hexdigest()[:12]
    f = seg_dir(S['name']) / f'depth_{key}.npy'
    if f.exists():
        return np.load(f)
    if key not in _DEPTH:
        import cv2
        import onnxruntime as ort
        sess = ort.InferenceSession(str(MODELS / 'depth_anything_v2_vits.onnx'), providers=['CPUExecutionProvider'])
        rgb = np.asarray(src).astype(np.float32) / 255
        mean, std = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225])
        x = ((cv2.resize(rgb, (518, 518), interpolation=cv2.INTER_CUBIC) - mean) / std).transpose(2, 0, 1)[None].astype(np.float32)
        dm = np.squeeze(sess.run(None, {sess.get_inputs()[0].name: x})[0])
        dm = (dm - dm.min()) / (dm.max() - dm.min() + 1e-9)
        _DEPTH[key] = cv2.resize(dm.astype(np.float32), src.size, interpolation=cv2.INTER_LINEAR)
    np.save(f, _DEPTH[key])
    return _DEPTH[key]


_FLAKES = {}


def flakes(S):
    """Частицы снега: три слоя (дальний мелкий и медленный, ближний крупный и мягкий); положение — от времени всего ролика,
    поэтому на склейке снег не прыгает. Детерминированно (seed из сцены)."""
    import random
    c = S.get('snow') or {}
    key = json.dumps(c, sort_keys=True)
    if key in _FLAKES:
        return _FLAKES[key]
    rnd = random.Random(int(c.get('seed', 8)))
    out = []
    for layer, n, r0, r1, v0, v1, a0, a1 in ((0, int(c.get('far', 90)), 1.6, 2.6, 55, 85, 0.45, 0.7),
                                               (1, int(c.get('mid', 45)), 3.0, 4.6, 95, 140, 0.6, 0.85),
                                               (2, int(c.get('near', 12)), 6.5, 10.0, 170, 230, 0.35, 0.55)):
        for _ in range(n):
            out.append({'x': rnd.uniform(0, W), 'y': rnd.uniform(0, H + 60), 'r': rnd.uniform(r0, r1), 'v': rnd.uniform(v0, v1),
                        'sw': rnd.uniform(8, 26) * (1 + layer * 0.6), 'f': rnd.uniform(0.08, 0.22), 'ph': rnd.uniform(0, 6.3),
                        'a': rnd.uniform(a0, a1), 'drift': float(c.get('drift', 10)) * (0.6 + layer * 0.4), 'layer': layer})
    _FLAKES[key] = out
    return out


_SPRITE = {}


def flake_sprite(r, a, soft):
    k = (round(r * 2) / 2, round(a, 2), soft)
    if k not in _SPRITE:
        s = int(r * 4 + 6)
        im = Image.new('L', (s, s), 0)
        ImageDraw.Draw(im).ellipse([s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r], fill=int(255 * a))
        im = im.filter(ImageFilter.GaussianBlur(r * (0.55 if soft else 0.3)))
        sp = Image.new('RGBA', (s, s), (252, 250, 246, 0))
        sp.putalpha(im)
        _SPRITE[k] = sp
    return _SPRITE[k]


def draw_snow(fr, S, T, amount=1.0):
    if amount <= 0:
        return
    for p in flakes(S):
        if amount < 1 and (p['ph'] * 997) % 1 > amount:
            continue
        y = (p['y'] + p['v'] * T) % (H + 60) - 30
        x = (p['x'] + p['drift'] * T + p['sw'] * math.sin(2 * math.pi * p['f'] * T + p['ph'])) % (W + 40) - 20
        sp = flake_sprite(p['r'], p['a'], p['layer'] == 2)
        fr.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))


class ShotC:
    """План V2-C: фото/рисунок на весь экран (≤ ×2 от исходника), медленный наезд + параллакс слоёв по глубине,
    снег-частицы поверх; метка темы / год / финальная строка — в безопасной зоне."""

    def __init__(self, S, i, t0):
        import numpy as np
        import cv2
        self.S, self.i, self.d = S, i, S['shots'][i]
        d = self.d
        self.fps = int(S.get('fps', 60))
        self.f0, self.f1 = frames_of(S, i)
        self.n = self.f1 - self.f0
        self.t0, self.dur = self.f0 / self.fps, self.n / self.fps
        self.full = bool(d.get('full'))
        src = load_src(d)
        z = d.get('zoom', [1.03, 1.08] if self.full else [1.0, 1.05])
        self.z0, self.z1 = float(z[0]), float(z[1])
        self.fx, self.fy = (float(v) for v in d.get('focus', [0.5, 0.5]))
        self.par = [float(v) for v in d.get('parallax', [30, 0])]      # px на экране: сдвиг ближнего слоя от начала к концу плана
        self.dref = float(d.get('dref', 0.35))                          # глубина, которая стоит на месте
        margin = abs(self.par[0]) / 2 + 6
        s = max(W / src.width, H / src.height)
        s = min(s, UPSCALE_MAX / self.z1)
        s = max(s, (W + 2 * margin) / src.width)
        self.scale = s
        bw, bh = round(src.width * s * self.z1), round(src.height * s * self.z1)
        self.big = np.asarray(src.resize((bw, bh), Image.LANCZOS))
        dep = depth_of(S, d, src)
        dep = cv2.resize(dep, (bw, bh), interpolation=cv2.INTER_LINEAR)
        self.dep = cv2.GaussianBlur(dep, (0, 0), max(2.0, bw / 300))     # мягкая глубина — без рваных краёв на контурах
        self.vis_h = min(H, round(src.height * s * self.z0))
        self.cap = text_img(d['cap'], int(d.get('cap_size', 80))) if d.get('cap') else None
        self.sub = text_img(d['sub'], int(d.get('sub_size', 56)), lat=True) if d.get('sub') else None
        self.year = text_img(str(d['year']), 64, lat=True) if d.get('year') and d.get('show_year', True) else None
        self.text_boxes = []

    def upscale(self):
        return round(self.scale * self.z1, 3)

    def geom(self, t):
        """Окно фото в момент t: k (экран/big), x0, y0 (левый верх окна в big), ow, oh (видимый размер), bw, bh."""
        a = cam_a(self, t)
        e = ease(a) * 0.5 + a * 0.5
        z = self.z0 + (self.z1 - self.z0) * e
        k = z / self.z1
        bh, bw = self.big.shape[:2]
        ow, oh = min(W, round(bw * k)), min(H, round(bh * k))
        cw, ch = ow / k, oh / k
        return k, (bw - cw) * self.fx, (bh - ch) * self.fy, ow, oh, bw, bh

    def to_screen(self, t, u, v):
        """Точка исходника (доли 0–1) → экран 1080×1920 в момент t (без параллакса: у планов с деталями он мал)."""
        k, x0, y0, ow, oh, bw, bh = self.geom(t)
        return (u * bw - x0) * k + (W - ow) // 2, (v * bh - y0) * k + (H - oh) // 2

    def photo(self, t):
        import numpy as np
        import cv2
        a = cam_a(self, t)
        e = ease(a) * 0.5 + a * 0.5
        k, x0, y0, ow, oh, bw, bh = self.geom(t)
        bx = (x0 + (np.arange(ow, dtype=np.float32) + 0.5) / k - 0.5)[None, :].repeat(oh, 0)
        by = (y0 + (np.arange(oh, dtype=np.float32) + 0.5) / k - 0.5)[:, None].repeat(ow, 1)
        D = cv2.remap(self.dep, bx, by, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        px, py = self.par[0] * (e - 0.5), self.par[1] * (e - 0.5)
        mx = bx + (px / k) * (D - self.dref)
        my = by + (py / k) * (D - self.dref)
        img = cv2.remap(self.big, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return Image.fromarray(img)

    def frame(self, k, cache):
        t = k / self.fps
        T = (self.f0 + k) / self.fps
        fr = Image.new('RGBA', (W, H), BG + (255,))
        ph = self.photo(t).convert('RGBA')
        x, y = (W - ph.width) // 2, (H - ph.height) // 2
        if ph.height < H:                              # мягкий край сверху и снизу — фото растворяется в тёмном фоне со снегом
            m = Image.new('L', ph.size, 255)
            g = Image.linear_gradient('L').resize((ph.width, FEATHER_C))
            m.paste(g, (0, 0))
            m.paste(g.rotate(180), (0, ph.height - FEATHER_C))
            ph.putalpha(m)
        fr.alpha_composite(ph, (x, y))
        draw_snow(fr, self.S, T, float(self.d.get('snow', 1.0)))
        draw_details(self, fr, t, cache)
        # текст наверху безопасной зоны: метка темы / финальная строка, под ней год; затемнение под ним (моушн-графика)
        top_a, cap_a, yfade = 0.0, 0.0, 0.0
        if self.cap is not None:
            ca = float(self.d.get('cap_at', 0.1))
            cap_a = 1.0 if ca <= 0 else ease((t - ca) / 0.3)
        if self.year is not None:
            ya = float(self.d.get('year_at', 0.25))
            yfade = 1.0 if ya <= 0 else ease((t - ya) / 0.3)
        top_a = max(cap_a, yfade)
        if top_a > 0:
            key = ('gtop',)
            if key not in cache:
                g = Image.linear_gradient('L').rotate(180).resize((W, 820)).point(lambda v: int(v * 0.5))
                lay = Image.new('RGBA', (W, 820), (12, 9, 6, 0))
                lay.putalpha(g)
                cache[key] = lay
            lay = cache[key]
            if top_a < 1:
                lay = lay.copy()
                lay.putalpha(lay.getchannel('A').point(lambda v: int(v * top_a)))
            fr.alpha_composite(lay, (0, 0))
        yy = CAP_C_Y
        if self.cap is not None and cap_a > 0:
            self.put(fr, self.cap, yy, cap_a)
        if self.cap is not None:
            yy += self.cap.height + 22
        if self.sub is not None:
            fade = ease((t - float(self.d.get('sub_at', 0.6))) / 0.3)
            if fade > 0:
                self.put(fr, self.sub, yy, fade)
            yy += self.sub.height + 22
        if self.year is not None and yfade > 0:
            self.put(fr, self.year, yy, yfade)
        return fr.convert('RGB')

    def put(self, fr, im, y, alpha=1.0, x=None):
        x = (W - im.width) // 2 if x is None else x
        if alpha < 1:
            im = im.copy()
            im.putalpha(im.getchannel('A').point(lambda v: int(v * alpha)))
        fr.alpha_composite(im, (x, y))
        self.text_boxes.append((x, y, x + im.width, y + im.height))


# ---------- СЛОЙ ДЕТАЛЕЙ (решение Нарека 11.12, с r27): ни одного плана «просто картинка» — на каждом фото живёт своё ----------
# План-фото: "details": [{kind, at, …}] — моушн-графика кодом поверх фото (CLAUDE.md §4 «Ролики»): само здание не дорисовывается,
# только обвод, линия-выноска, затемнение окна, счётчик, печатная строка. Точки и рамки — в долях исходника (u, v), до crop — нет:
# доли считаются от уже обрезанного кадра (как focus). Список видов — DETAIL_KINDS (tools/build_video.py law_details их же проверяет).
DETAIL_INK = (255, 214, 140)


def _detail_text(cache, key, text, size, lat=False):
    k = ('dt', key, text, size, lat)
    if k not in cache:
        cache[k] = text_img(text, size, lat=lat)
    return cache[k]


def _fade_img(im, a):
    if a >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel('A').point(lambda v: int(v * a)))
    return im


def draw_details(sh, fr, t, cache):
    """Рисует слой деталей плана sh (ShotC или Shot V2-A) на кадре fr в момент t от начала плана; тексты — в sh.text_boxes (проверка зоны TikTok)."""
    dets = sh.d.get('details') or []
    if not dets:
        return
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(lay)
    texts = []                                     # (картинка, y, alpha, x|None) — кладутся после линий
    for i, dt in enumerate(dets):
        kind, at = dt['kind'], float(dt.get('at', 0.2))
        if t < at:
            continue
        if kind == 'ring':                         # обвод детали: рамка рисуется по периметру за `draw` с, потом мягко дышит
            u0, v0, u1, v1 = dt['box']
            (x0, y0), (x1, y1) = sh.to_screen(t, u0, v0), sh.to_screen(t, u1, v1)
            p = ease((t - at) / float(dt.get('draw', 0.6)))
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            per = [math.dist(pts[j], pts[j + 1]) for j in range(4)]
            left = p * sum(per)
            breathe = 0.75 + 0.25 * math.sin((t - at) * 4.2)
            col = DETAIL_INK + (int(235 * breathe),)
            for j in range(4):
                if left <= 0:
                    break
                f = min(1.0, left / per[j])
                (ax, ay), (bx, by) = pts[j], pts[j + 1]
                dr.line([(ax, ay), (ax + (bx - ax) * f, ay + (by - ay) * f)], fill=col, width=int(dt.get('width', 5)))
                left -= per[j]
        elif kind == 'label':                      # подпись по смыслу + тонкая линия-выноска к точке на фото, точка пульсирует
            px, py = sh.to_screen(t, *dt['point'])
            im = _detail_text(cache, i, dt['text'], int(dt.get('size', 46)), lat=bool(dt.get('lat')))
            ty = int(dt.get('y', 330))
            a = ease((t - at) / 0.3)
            texts.append((im, ty, a, None))
            sx, sy = W / 2, ty + im.height + 14
            p = ease((t - at - 0.15) / 0.55)
            if p > 0:
                dr.line([(sx, sy), (sx + (px - sx) * p, sy + (py - sy) * p)], fill=DETAIL_INK + (int(220 * a),), width=3)
            if p >= 1:
                r = 9 + 4 * math.sin((t - at) * 5)
                dr.ellipse([px - r, py - r, px + r, py + r], outline=DETAIL_INK + (240,), width=3)
                dr.ellipse([px - 4, py - 4, px + 4, py + 4], fill=DETAIL_INK + (255,))
        elif kind == 'dim':                        # окна гаснут по одному: тёмная заливка рамки окна, шаг `step` с
            step, alpha = float(dt.get('step', 0.3)), float(dt.get('alpha', 0.86))
            for j, (u0, v0, u1, v1) in enumerate(dt['boxes']):
                a = ease((t - at - j * step) / 0.18)
                if a <= 0:
                    break
                (x0, y0), (x1, y1) = sh.to_screen(t, u0, v0), sh.to_screen(t, u1, v1)
                flash = max(0.0, 1 - (t - at - j * step) / 0.12) if a < 1 else 0.0     # короткая вспышка перед тьмой — щелчок
                dr.rectangle([x0, y0, x1, y1], fill=(14, 11, 9, int(255 * alpha * a)))
                if flash > 0:
                    dr.rectangle([x0, y0, x1, y1], outline=DETAIL_INK + (int(200 * flash),), width=3)
        elif kind == 'counter':                    # годы/числа бегут от from к to за [at, until]; под числом — тонкая шкала
            until = float(dt.get('until', at + 1.5))
            q = ease((t - at) / max(0.05, until - at))
            n0, n1 = int(dt['from']), int(dt['to'])
            val = round(n0 + (n1 - n0) * q)
            im = _detail_text(cache, i, f"{dt.get('prefix', '')}{val}{dt.get('suffix', '')}", int(dt.get('size', 120)), lat=True)
            ty = int(dt.get('y', 330))
            texts.append((im, ty, ease((t - at) / 0.25), None))
            by = ty + im.height + 18
            dr.line([(300, by), (780, by)], fill=(255, 255, 255, 70), width=3)
            dr.line([(300, by), (300 + 480 * q, by)], fill=DETAIL_INK + (240,), width=5)
            if dt.get('note') and q >= 1:
                nm = _detail_text(cache, f'{i}n', dt['note'], int(dt.get('note_size', 42)))
                texts.append((nm, by + 22, ease((t - until) / 0.3), None))
        elif kind == 'type':                       # печатная строка: буквы появляются по одной (`cps` в секунду), мигает курсор
            s = dt['text']
            n = min(len(s), int((t - at) * float(dt.get('cps', 22))))
            if n <= 0:
                continue
            cur = '' if n >= len(s) else '|'
            im = _detail_text(cache, (i, n), s[:n] + cur, int(dt.get('size', 46)), lat=bool(dt.get('lat')))
            texts.append((im, int(dt.get('y', 330)), 1.0, None))
        else:
            raise SystemExit(f'план {sh.i + 1}: деталь «{kind}» неизвестна — виды: {", ".join(DETAIL_KINDS)}')
    if any(texts):
        key = ('gtop-d',)
        if key not in cache:
            g = Image.linear_gradient('L').rotate(180).resize((W, 760)).point(lambda v: int(v * 0.55))
            lg = Image.new('RGBA', (W, 760), (12, 9, 6, 0))
            lg.putalpha(g)
            cache[key] = lg
        g = _fade_img(cache[key], max(a for _, _, a, _ in texts))
        if getattr(sh, 'gal', False):   # галерея: тень под подписью — только на самом отпечатке, стена остаётся светлой
            x0, y0 = GAL_CARD[0] + GAL_MAT, GAL_CARD[1] + GAL_MAT
            fr.alpha_composite(g.crop((x0, y0, x0 + sh.gw, min(760, y0 + sh.gh))), (x0, y0))
        else:
            fr.alpha_composite(g, (0, 0))
    fr.alpha_composite(lay)
    for im, y, a, x in texts:
        if a > 0:
            sh.put(fr, _fade_img(im, a) if a < 1 else im, y, 1.0, x)


DETAIL_KINDS = bv.DETAIL_KINDS        # один список с гейтом law_details


CAP_C_Y = 330                   # метка темы / финальная строка (верх безопасной зоны); год архивного кадра — под ней
FEATHER_C = 90                  # мягкий край фото ниже экрана (у C — уже, чтобы снег на земле не уходил в тень)


def sync_check_c(S, mp4):
    """V2-C: склейка на доле музыки — кадр, где меняется вся картинка, ±1 кадр от доли."""
    import numpy as np
    fps = int(S.get('fps', 60))
    rows, errs = [], []
    for i, (a, _) in enumerate(timeline(S)[1:], 1):
        f = round(a * fps)
        ks = list(range(f - 3, f + 3))
        sel = '+'.join(f'eq(n\\,{k})' for k in ks)
        rr = subprocess.run([FFMPEG, '-v', 'error', '-i', str(mp4), '-vf', f"select='{sel}',scale=108:192", '-vsync', '0',
                             '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True)
        fr = np.frombuffer(rr.stdout, dtype=np.uint8).reshape(-1, 192, 108).astype(np.float32)
        dd = [float(np.abs(fr[j + 1] - fr[j]).mean()) for j in range(len(fr) - 1)]
        vf = ks[int(np.argmax(dd)) + 1] if dd else None
        rows.append({'cut': i, 'beat_s': round(a, 4), 'beat_frame': f, 'video_frame': vf, 'diff': round(max(dd), 1) if dd else None})
        if vf is None or abs(vf - f) > 1:
            errs.append(f'склейка {i}: картинка сменилась на кадре {vf}, а доля — кадр {f}')
    return rows, errs


def _sp_hash(d):
    """Номер пересобирается, если поменялся его код (файл номера, общий common.tsx, Root.tsx) или реестр.
    Раскладка (A16) — если поменялся её код или любая её картинка."""
    if lay.name_of(d):
        h = hashlib.sha1(lay.name_of(d).encode())
        for f in list(lay.FILES) + [REMOTION_DIR / 'src/setpieces/common.tsx', REMOTION_DIR / 'src/Root.tsx'] + \
                 [ROOT / str(x) for x in lay.images(d)]:
            if f.is_file():
                h.update(f.read_bytes())
        return h.hexdigest()[:16]
    if not d.get('setpiece'):
        return None
    e = bv.SETPIECES().get(d['setpiece']) or {}
    h = hashlib.sha1(json.dumps(e, sort_keys=True, ensure_ascii=False).encode())
    for f in (ROOT / str(e.get('file') or 'x'), REMOTION_DIR / 'src/setpieces/common.tsx', REMOTION_DIR / 'src/Root.tsx'):
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def shot_key(S, i):
    d = json.dumps({'shot': S['shots'][i], 'fps': S.get('fps', 60), 'frames': frames_of(S, i), 'clock': S.get('clock'), 'beat': S.get('beat'),
                    'v2': S.get('v2'), 'snow': S.get('snow'),
                    'beats': [x.get('beats') for x in S['shots']], 'durs': [x.get('dur') for x in S['shots']], 'v': 5,
                    'code': hashlib.sha1(Path(__file__).read_bytes()).hexdigest(), 'sp': _sp_hash(S['shots'][i])}, sort_keys=True)
    return hashlib.sha1(d.encode()).hexdigest()[:16]


def seg_dir(name):
    d = OUT / '_v2' / name
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------- НОМЕРА (set pieces, docs/VIDEO-V2.md §10): план {"setpiece": "<id реестра>", "dur"|"beats", "props": {…}, "sfx": [...]} ----------
REMOTION_DIR = ROOT / 'content/remotion'


def sp_entry(sid):
    e = bv.SETPIECES().get(sid)
    if not e:
        raise SystemExit(f'номер «{sid}» не в реестре content/remotion/setpieces.json')
    return e


def sp_props(S, d, n):
    return {'durationInFrames': n, 'fps': int(S.get('fps', 60)), 'width': W, 'height': H, **(d.get('props') or {})}


def remotion(args):
    exe = REMOTION_DIR / 'node_modules/.bin/remotion'
    if not exe.exists():
        raise SystemExit('нет Remotion: npm install в content/remotion')
    br = os.environ.get('REMOTION_CHROME')
    # 15.12 (Конд v4): на Маке рендер на GPU (angle/Metal) — размытия раскладок (фон, гобо, боке) в программном рендере шли ~3 с/кадр, на GPU в ~11 раз быстрее;
    # CHKA_GL=swangle|angle|… — вручную (VM/облако без GPU — swangle)
    gl = os.environ.get('CHKA_GL') or ('angle' if sys.platform == 'darwin' else None)
    r = subprocess.run([str(exe)] + args + (['--browser-executable', br] if br else []) + (['--gl', gl] if gl else []) + ['--log', 'error'], cwd=REMOTION_DIR)
    if r.returncode:
        raise SystemExit(f'Remotion упал: {" ".join(args[:3])}')


# ---------- M2 (11.12): покадровая проверка текста номеров и слоя kit по настоящему рендеру (v2/text_audit.mjs, src/kit/audit.tsx) ----------
TEXT_AUDIT_FROM = 28


def text_audit(comp, props_path, out):
    """Каждый кадр композиции: буква вне своей рамки / вне зоны TikTok / под кнопками / текст не уместился — нарушение. → dict отчёта."""
    r = subprocess.run(['node', str(REMOTION_DIR / 'v2/text_audit.mjs'), comp, str(props_path), '--out', str(out)], cwd=REMOTION_DIR,
                       capture_output=True, text=True)
    try:
        return json.loads(Path(out).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'verdict': 'red', 'composition': comp, 'groups': [{'what': f'проверка текста не запустилась (код {r.returncode})', 's': (r.stderr or '')[-160:],
                                                                    'from': 0, 'to': 0, 'over': 0}]}


def text_audit_errors(S):
    """Ошибки проверки текста для check(): с r28 — у каждого номера и у слоя kit отчёт обязателен и зелёный."""
    lys = [(f'ly_{i:02d}.audit.json', f'план {i + 1} (раскладка {lay.name_of(x)})') for i, x in enumerate(S['shots']) if lay.name_of(x)]
    if bv.release_num(S) < TEXT_AUDIT_FROM and not lys:
        return []
    d, errs = seg_dir(S['name']), []
    want = [(f'sp_{i:02d}.audit.json', f'план {i + 1} (номер {x["setpiece"]})') for i, x in enumerate(S['shots']) if x.get('setpiece')]
    want += lys
    if S.get('kit'):
        want.append(('kit.audit.json', 'слой kit'))
    for f, who in want:
        try:
            a = json.loads((d / f).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            errs.append(f'{who}: нет покадровой проверки текста ({f})')
            continue
        for g in a.get('groups') or []:
            errs.append(f'{who}: текст «{g.get("s")}» {g.get("what")} ({g.get("from")}–{g.get("to")} с, {g.get("over")} px)')
        if a.get('verdict') != 'green' and not a.get('groups'):
            errs.append(f'{who}: проверка текста красная')
    return errs


def render_setpiece(S, i, seg):
    """Номер рендерит Remotion (моушн-графика кодом) → тот же кодек, что у планов-фото (склейка concat без перекодирования)."""
    d = S['shots'][i]
    e = sp_entry(d['setpiece'])
    f0, f1 = frames_of(S, i)
    n = f1 - f0
    tmpd = seg_dir(S['name'])
    props = tmpd / f'sp_{i:02d}.props.json'
    props.write_text(json.dumps(sp_props(S, d, n)), encoding='utf-8')
    raw = tmpd / f'sp_{i:02d}.raw.mp4'
    remotion(['render', 'src/index.ts', e['composition'], str(raw), '--props', str(props), '--codec', 'h264', '--crf', '14',
              '--pixel-format', 'yuv420p', '--muted', '--concurrency', os.environ.get('SP_CONCURRENCY', '50%'), '--image-format', 'jpeg', '--jpeg-quality', '95'])
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(raw), '-frames:v', str(n), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17',
                    '-pix_fmt', 'yuv420p', '-r', str(int(S.get('fps', 60))), str(seg)], check=True)
    raw.unlink()
    if bv.release_num(S) >= TEXT_AUDIT_FROM:
        text_audit(e['composition'], props, tmpd / f'sp_{i:02d}.audit.json')
    if i == 0:
        frame0(seg).save(OUT / f'{S["name"]}-cover.jpg', quality=93)
    boxes = [list(b) for b in e.get('text_boxes') or []]
    return {'key': shot_key(S, i), 'frames': n, 'f0': f0, 'upscale': 1.0, 'full': True, 'src': f'setpiece:{d["setpiece"]}', 'year': d.get('year'),
            'setpiece': d['setpiece'], 'photo_box': None, 'text_boxes': boxes,
            'text_box': [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)] if boxes else None}


# ---------- РАСКЛАДКИ (A16, docs/STUDIO.md §10): план {"layout": "table|kinetic|split", "dur"|"beats", "props": {…}, "sfx"?: [...]} ----------
def layout_props(S, i, d, n):
    """props раскладки: картинки (work/…, content/…) копируются в public/layouts/<сцена>/ и в props идут путями staticFile."""
    pub = REMOTION_DIR / 'public/layouts' / S['name']
    pub.mkdir(parents=True, exist_ok=True)
    m = {}
    for src in lay.images(d):
        f = ROOT / str(src)
        if not f.is_file():
            raise SystemExit(f'план {i + 1}: картинки {src} нет (раскладка берёт только настоящие рисунки и фото)')
        dst = pub / f'{hashlib.sha1(str(src).encode()).hexdigest()[:10]}{f.suffix.lower()}'
        if not dst.exists() or dst.stat().st_size != f.stat().st_size:
            shutil.copyfile(f, dst)
        m[str(src)] = f'layouts/{S["name"]}/{dst.name}'

    def fix(x):
        if isinstance(x, dict):
            return {k: (m.get(v, v) if k == 'src' and isinstance(v, str) else fix(v)) for k, v in x.items()}
        if isinstance(x, list):
            return [fix(v) for v in x]
        return x
    return {**sp_props(S, {}, n), **fix(d.get('props') or {})}


def render_layout(S, i, seg):
    """Раскладка рендерится Remotion так же, как номер: композиция layout-<имя>, тот же кодек, та же покадровая проверка текста."""
    d = S['shots'][i]
    name = lay.name_of(d)
    bad = lay.validate(d)
    if bad:
        raise SystemExit(f'план {i + 1} (раскладка {name}): ' + '; '.join(bad))
    f0, f1 = frames_of(S, i)
    n = f1 - f0
    tmpd = seg_dir(S['name'])
    props = tmpd / f'ly_{i:02d}.props.json'
    props.write_text(json.dumps(layout_props(S, i, d, n), ensure_ascii=False), encoding='utf-8')
    raw = tmpd / f'ly_{i:02d}.raw.mp4'
    comp = lay.COMPOSITION[name]
    remotion(['render', 'src/index.ts', comp, str(raw), '--props', str(props), '--codec', 'h264', '--crf', '14',
              '--pixel-format', 'yuv420p', '--muted', '--concurrency', os.environ.get('SP_CONCURRENCY', '50%'), '--image-format', 'jpeg', '--jpeg-quality', '95'])
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(raw), '-frames:v', str(n), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17',
                    '-pix_fmt', 'yuv420p', '-r', str(int(S.get('fps', 60))), str(seg)], check=True)
    raw.unlink()
    text_audit(comp, props, tmpd / f'ly_{i:02d}.audit.json')   # раскладка новая — проверка текста всегда, без порога выпуска
    if i == 0:
        frame0(seg).save(OUT / f'{S["name"]}-cover.jpg', quality=93)
    return {'key': shot_key(S, i), 'frames': n, 'f0': f0, 'upscale': 1.0, 'full': True, 'src': f'layout:{name}', 'year': d.get('year'),
            'layout': name, 'photo_box': None, 'text_boxes': [], 'text_box': None}


def layout_still(name, sec, out, props=None):
    """Пробный кадр раскладки: build_v2.py --layout-still <table|kinetic|split> <сек> <out.png> [props.json]."""
    if name not in lay.NAMES:
        raise SystemExit(f'раскладки «{name}» нет: {", ".join(lay.NAMES)}')
    pf = Path(out).with_suffix('.props.json')
    pr = {'durationInFrames': 600, 'fps': 60, 'width': W, 'height': H}
    if props:
        pr.update(json.loads(Path(props).read_text(encoding='utf-8')))
    pf.write_text(json.dumps(pr), encoding='utf-8')
    remotion(['still', 'src/index.ts', lay.COMPOSITION[name], str(Path(out).resolve()), '--frame', str(round(float(sec) * pr['fps'])), '--props', str(pf.resolve())])
    pf.unlink()


def frame0(mp4):
    r = subprocess.run([FFMPEG, '-v', 'error', '-i', str(mp4), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
    return Image.frombytes('RGB', (W, H), r.stdout[:W * H * 3])


def sp_still(sid, sec, out, props=None):
    """Пробный кадр номера: build_v2.py --sp-still <id> <сек> <out.png> [props.json] (без сборки ролика)."""
    e = sp_entry(sid)
    pf = Path(out).with_suffix('.props.json')
    pr = {'durationInFrames': 600, 'fps': 60, 'width': W, 'height': H}
    if props:
        pr.update(json.loads(Path(props).read_text(encoding='utf-8')))
    pf.write_text(json.dumps(pr), encoding='utf-8')
    remotion(['still', 'src/index.ts', e['composition'], str(Path(out).resolve()), '--frame', str(round(float(sec) * pr['fps'])), '--props', str(pf.resolve())])
    pf.unlink()


def render_shot(S, i, t0):
    name = S['name']
    if S['shots'][i].get('setpiece') or lay.name_of(S['shots'][i]):
        seg = seg_dir(name) / f'seg_{i:02d}.mp4'
        info = render_layout(S, i, seg) if lay.name_of(S['shots'][i]) else render_setpiece(S, i, seg)
        (seg_dir(name) / f'seg_{i:02d}.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf-8')
        return info
    # V2-B (r27, 11.12): фото без часов перемотки (часы — приём V2-A), как у C: наезд + параллакс + слой деталей
    sh = (ShotC if S.get('v2') in ('B', 'C') else Shot)(S, i, t0)
    seg = seg_dir(name) / f'seg_{i:02d}.mp4'
    cmd = [FFMPEG, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(sh.fps), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', str(sh.fps), str(seg)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache = {}
    for k in range(sh.n):
        fr = sh.frame(k, cache)
        if i == 0 and k == 0:
            fr.save(OUT / f'{name}-cover.jpg', quality=93)
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f'ffmpeg упал на плане {i + 1}')
    info = {'key': shot_key(S, i), 'frames': sh.n, 'f0': sh.f0, 'upscale': sh.upscale(), 'full': sh.full, 'src': sh.d['src'], 'year': sh.d.get('year'),
            'photo_box': None,
            # каждая строка своим прямоугольником: общий охват строки сверху и года слева внизу задевал бы зону кнопок впустую
            'text_boxes': [list(b) for b in sorted(set(sh.text_boxes))],
            'text_box': [min(b[0] for b in sh.text_boxes), min(b[1] for b in sh.text_boxes), max(b[2] for b in sh.text_boxes), max(b[3] for b in sh.text_boxes)] if sh.text_boxes else None}
    if not sh.full:
        vh = sh.vis_h if isinstance(sh, ShotC) else min(H, sh.big.height)
        info['photo_box'] = [0, (H - vh) // 2, W, (H + vh) // 2]
    (seg_dir(name) / f'seg_{i:02d}.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf-8')
    return info


def ensure_shots(S, only=None):
    name, (t0s, _) = S['name'], starts(S)
    infos = []
    for i in range(len(S['shots'])):
        jf = seg_dir(name) / f'seg_{i:02d}.json'
        ok = jf.exists() and (seg_dir(name) / f'seg_{i:02d}.mp4').exists() and json.loads(jf.read_text())['key'] == shot_key(S, i)
        if (only is None or i in only) and not ok:
            print(f'[v2] план {i + 1}/{len(S["shots"])}: рендер', flush=True)
            infos.append(render_shot(S, i, t0s[i]))
        elif ok:
            infos.append(json.loads(jf.read_text()))
        else:
            infos.append(None)
    return infos


_ONSET = {}


def onset(f):
    """Момент удара в файле (самый резкий перепад сэмплов), с: на долю ставится удар, а не начало файла с его тишиной и нарастанием."""
    f = str(P(f))
    if f not in _ONSET:
        import numpy as np
        r = subprocess.run([FFMPEG, '-v', 'error', '-i', f, '-ac', '1', '-ar', '48000', '-f', 's16le', '-'], capture_output=True)
        x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768
        _ONSET[f] = float(np.argmax(np.abs(np.diff(x)))) / 48000 if len(x) > 1 else 0.0
    return _ONSET[f]


def sound_events(S):
    """[(время, вид)]: щелчок механизма на каждой склейке (= смена года), тихий ход часов на долях, тишина и глухой удар на замирании."""
    tl = timeline(S)
    ev = []
    fz = (S.get('clock') or {}).get('freeze')
    for i, (a, b) in enumerate(tl):
        if i:
            ev.append((a, 'tick'))
    if 'beat' in S:
        n = 0
        while beat_time(S, n) < tl[-1][0] - 0.01:
            t = beat_time(S, n)
            if all(abs(t - a) > 0.05 for a, _ in tl) and not (fz and fz[0] - 0.01 <= t < fz[1]):
                ev.append((t, 'tock'))
            n += 1
    if fz:
        ev.append((float(fz[2]), 'thud'))
    a = S.get('audio') or {}
    if a.get('final'):
        ev.append((tl[-1][0] + float(a.get('final_at', 1.1)), 'final'))
    # звуки номеров и планов: "sfx": [{"file", "at" (от начала плана), "db"}] — каждое событие номера озвучено (щелчок, бумага, рубильник)
    for i, (t0, _) in enumerate(tl):
        for k, x in enumerate(lay.sfx_of(S['shots'][i], i)):   # A16: раскладка без своих "sfx" — звук на каждом её событии
            ev.append((t0 + float(x.get('at', 0)), {'file': x['file'], 'db': x.get('db', -16), 'n': f'{i}_{k}', 'rate': x.get('rate')}))
    return sorted(ev, key=lambda e: e[0])


# фильтр «громкоговоритель зала»: узкая полоса, лёгкое насыщение, эхо круглого зала (голос диктора, синтез ElevenLabs)
FX = {'pa': 'highpass=f=320,lowpass=f=3400,acompressor=threshold=0.2:ratio=3,aecho=0.8:0.55:90|170:0.32|0.2'}


def layer_inputs(S, total, idx):
    """audio.layers: долгие слои (гул зала, объявление) с абсолютным временем: {"file", "at", "db", "fx", "fade_in", "fade_out", "until"}."""
    ins, flt, lab = [], [], []
    for j, L in enumerate((S.get('audio') or {}).get('layers') or []):
        f = P(L['file'])
        at = float(L.get('at', 0))
        until = float(L.get('until', total))
        ins += ['-i', str(f)]
        chain = [f'volume={L.get("db", -12)}dB']
        if L.get('fx'):
            chain.append(FX[L['fx']])
        chain.append(f'atrim=0:{max(0.05, until - at):.4f}')
        if L.get('fade_in'):
            chain.append(f'afade=t=in:st=0:d={L["fade_in"]}')
        if L.get('fade_out'):
            fo = float(L['fade_out'])
            if until >= total - 0.01:   # 16.12: слой до конца ролика затухает только до половины (−6 dB), а не в ноль — конец не в тишину
                chain.append(f'afade=t=out:st={max(0.0, until - at - fo):.4f}:d={2 * fo:.4f}')
            else:
                chain.append(f'afade=t=out:st={max(0.0, until - at - fo):.4f}:d={fo}')
        ms = at * 1000
        chain.append(f'adelay={ms:.2f}|{ms:.2f}')
        flt.append(f'[{idx}:a]aformat=channel_layouts=stereo,' + ','.join(chain) + f'[L{j}]')
        lab.append(f'[L{j}]')
        idx += 1
    return ins, flt, lab, idx


def audio(S, total, events):
    """Звук ролика — «звук как система» (tools/sound_system.py): три стема одной командой ffmpeg — подложка (музыка, атмосфера,
    слои), события (sfx сцены + авто-SFX + финальный аккорд), голос (обработка VOICE_CHAIN) → сведение в numpy (подложка вниз
    под голосом и вверх в паузах, пол −23 LUFS, фразы голоса ровно) → loudnorm и ровная поправка, как раньше."""
    name = S['name']
    a = S.get('audio') or {}
    events, added = ss.fill(S, events, starts(S)[0], total)
    (seg_dir(name) / 'sound.auto.json').write_text(json.dumps(added, ensure_ascii=False, indent=0), encoding='utf-8')
    ins, flt, lab = [], [], []
    bed_lab, sfx_lab = [], []
    idx = 0
    mus = a.get('music')
    fz = (S.get('clock') or {}).get('freeze')
    if mus:
        ins += ['-ss', str(a.get('music_from', 0)), '-t', f'{total + 0.5:.2f}', '-i', str(P(mus))]
        mute = f",volume=enable='between(t,{fz[0]:.4f},{fz[2]:.4f})':volume=0" if fz else ''
        mat = float(a.get('music_at', 0))     # музыка может войти позже (r26: сначала только зал и объявление)
        late = f',afade=t=in:st=0:d={a.get("music_fade_in", 1.2)},adelay={mat * 1000:.2f}|{mat * 1000:.2f}' if mat else ''
        # конец (16.12, «без провала в тишину»): музыка не уходит в ноль — к последнему кадру −6 dB от своего уровня (0,7/1,4), финальный аккорд поверх
        mdb = float(a.get('music_db', -6)) + ss.music_fix_db(P(mus), FFMPEG)   # 16.12: music_db — от дорожки −14 LUFS (тихая тонула)
        flt.append(f'[0:a]aformat=channel_layouts=stereo,volume={mdb:.2f}dB{mute}{late},'
                   f'afade=t=out:st={max(0.0, total - 0.7):.2f}:d=1.4[m]')
        lab.append('[m]')
        idx = 1
    amb = a.get('amb')
    if amb:   # M2 (11.12): слой атмосферы — тон зала по всему ролику, едва слышно (amb_db ≤ −24, law_sound), с мягким входом и выходом
        ins += ['-stream_loop', '-1', '-i', str(P(amb))]
        flt.append(f'[{idx}:a]aformat=channel_layouts=stereo,atrim=0:{total:.4f},volume={a.get("amb_db", -30)}dB,'
                   f'afade=t=in:d=0.8,afade=t=out:st={max(0.0, total - 0.7):.2f}:d=1.4[amb]')
        # 16.12: выход 1,4 с при 0,7 с до конца — к последнему кадру −6 dB от своего уровня («конец не в глухую тишину», Gemini о Конде v5).
        # A13 (12.12): выход 1,3 с при 1,0 с до конца — к последнему кадру тон зала ≈ −13 дБ от своего уровня (0,3/1,3 линейно), а не ноль:
        # затухание ровно в конец давало последние кадры ниже −60 dBFS (С18 «никогда не цифровая тишина», g-kond v3: 0,04 с)
        lab.append('[amb]')
        idx += 1
    for j, (t, kind) in enumerate(events):
        if isinstance(kind, dict):          # звук номера/плана: ставится началом файла на своё время
            ins += ['-i', str(ss.soft_file(P(kind['file'])))]   # 17.12: резкий файл (кран, двери) → мягкая копия content/sfx/soft/
            ms = max(0.0, (t - (onset(kind['file']) if kind.get('onset') else 0.0)) * 1000)   # финальный аккорд — ударом на время
            rt = float(kind.get('rate') or 1)   # A11 С16: тот же звук с другой высотой (0,94–1,06) — не «машина»
            pitch = f'aresample=48000,asetrate={48000 * rt:.0f},aresample=48000,' if abs(rt - 1) > 1e-3 else ''
            gdb = ss.sfx_gain_db(ss.soft_file(P(kind['file'])), kind['db'], FFMPEG)   # db звука — относительно голоса (sound_system.VOICE_REF)
            flt.append(f'[{idx}:a]aformat=channel_layouts=stereo,{pitch}{ss.SFX_CHAIN},volume={gdb:.2f}dB,adelay={ms:.2f}|{ms:.2f}[s{j}]')
            sfx_lab.append(f'[s{j}]')
            idx += 1
            continue
        f = a.get(kind)
        if not f:
            continue
        ins += ['-i', str(P(f))]
        db = a.get(kind + '_db', -16)
        ms = max(0.0, (t - onset(f)) * 1000)
        extra = ',lowpass=f=320' if kind == 'thud' else ''
        flt.append(f'[{idx}:a]aformat=channel_layouts=stereo,volume={db}dB{extra},adelay={ms:.2f}|{ms:.2f}[s{j}]')
        sfx_lab.append(f'[s{j}]')
        idx += 1
    li, lf, ll, idx = layer_inputs(S, total, idx)
    ins += li
    flt += lf
    bed_lab = lab + ll                     # подложка: музыка, атмосфера, слои эпох — их ведёт огибающая голоса
    vf = vo_file(S)
    if S.get('vo') and not vf:
        raise SystemExit(f'V2: в сцене блок "vo", а файла голоса нет (python3 tools/vo_eleven.py {name})')
    d = seg_dir(name)
    stems = {'bed': d / 'stem_bed.wav', 'sfx': d / 'stem_sfx.wav', 'vo': d / 'stem_vo.wav'}
    end = f'atrim=0:{total:.4f},apad=whole_dur={total:.4f},aresample=48000'
    if vf:   # голос: обработка в сборке (срез низа, presence, компрессия — ss.VOICE_CHAIN); выравнивание фраз и подложка — ss.mix
        v = S['vo']
        ins += ['-i', str(vf)]
        ms = max(0.0, float(v.get('at', 0.05)) * 1000)
        chain = '' if v.get('raw') else ss.VOICE_CHAIN + ','
        flt.append(f'[{idx}:a]aformat=channel_layouts=stereo,{chain}volume={v.get("db", 0)}dB,adelay={ms:.2f}|{ms:.2f},{end}[V]')
        idx += 1
    else:
        flt.append(f'anullsrc=r=48000:cl=stereo,{end}[V]')
    for labs, out in ((bed_lab, 'B'), (sfx_lab, 'X')):
        if labs:
            flt.append(f'{"".join(labs)}amix=inputs={len(labs)}:normalize=0:dropout_transition=0,{end}[{out}]')
        else:
            flt.append(f'anullsrc=r=48000:cl=stereo,{end}[{out}]')
    cmd = [FFMPEG, '-y', '-loglevel', 'error'] + ins + ['-filter_complex', ';'.join(flt)]
    for lb, k in (('B', 'bed'), ('X', 'sfx'), ('V', 'vo')):
        cmd += ['-map', f'[{lb}]', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', str(stems[k])]
    subprocess.run(cmd, check=True)
    n = int(round(total * ss.SR))
    duck = float(a.get('duck_db', ss.DUCK_DB if mus else ss.DUCK_DB_AMB))
    allow = [tuple(x) for x in a.get('silence_ok') or []]
    x, rep = ss.mix(ss.read_wav(stems['bed'], n), ss.read_wav(stems['sfx'], n), ss.read_wav(stems['vo'], n),
                    lufs_target(S), duck, allow, log=print)
    if rep.get('sfx_peak_vs_voice_db') is not None and rep['sfx_peak_vs_voice_db'] > -ss.SFX_UNDER_VOICE_DB + 0.5:   # гейт С43 (17.12)
        raise SystemExit(f'С43 пик звуков события на {rep["sfx_peak_vs_voice_db"]:g} dB от пика голоса — нужно не громче −{ss.SFX_UNDER_VOICE_DB:g} dB (tools/sound_system.py cap_under_voice)')
    if rep.get('sfx_peak_before_db') is not None and rep['sfx_peak_before_db'] > -ss.SFX_UNDER_VOICE_DB:
        print(f'[звук] С43: пик звуков события был {rep["sfx_peak_before_db"]:g} dB от голоса — срезан лимитером до −{ss.SFX_UNDER_VOICE_DB:g} dB')
    (d / 'sound.mix.json').write_text(json.dumps(rep, ensure_ascii=False, indent=0), encoding='utf-8')
    pre = d / 'mix_sum.wav'
    ss.write_wav(pre, x * min(0.5, 0.9 / max(1e-6, float(abs(x).max()))))   # запас по пику до loudnorm, громкость вернёт loudnorm
    wav = d / 'mix.wav'
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(pre), '-af',
                    f'loudnorm=I={lufs_target(S)}:TP={PEAK - AAC_MARGIN:g}:LRA=11,aresample=48000', '-ac', '2', str(wav)], check=True)
    # второй проход (r26, 10.12): однопроходный loudnorm в динамическом режиме недобирает до цели (−15,5 при −14) —
    # ровная поправка громкости по замеру, пик не выше PEAK − 0,4 dB (проверка в check() та же, порог не меняется)
    lu, pk = loudness(wav)
    if lu is not None and pk is not None and (abs(lu - lufs_target(S)) > 0.3 or pk > PEAK - AAC_MARGIN):
        g = min(lufs_target(S) - lu, (PEAK - AAC_MARGIN) - pk)
        if abs(g) > 0.05:
            tmp = wav.with_name('mix_pre.wav')
            wav.replace(tmp)
            subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', str(tmp), '-af', f'volume={g:.2f}dB', str(wav)], check=True)
    return wav



# ---------- СЛОЙ KIT (A6/M1, с r28): субтитры в такт голосу, обводы, стрелки, выноски, иконки, плашки поверх всего ролика ----------
# Сцена: "kit": {"keywords": [...], "subs": [{"from", "to", "y"}], "fps": 30}; у плана "kit": [{"el": circle|arrow|callout|icon|lowerthird|flash, "at" (от начала плана), …}].
# Координаты на фото (box, point, to) — доли исходника; build_v2 переводит их в экран по камере плана в момент "at". У номера — уже экран.
KIT_FPS = 30
HERO_IDS = {'family', 'house', 'build', 'question', 'time', 'loss'}      # content/remotion/icons/HeroIcon.tsx
HERO_SIZE = 340            # сторона сетки 24, px (≈ 31 % ширины кадра, как в превью Нарека 17.12): герой, не значок
HERO_MIN_DUR = 1.2         # герой живёт ≥ 1,2 с, по одному (Нарек 17.12 02:28, выбор «A Перо» 04:02)


def kit_hero_id(y):
    """el: icon с смыслом, у которого есть герой (семья, дом, стройка, вопрос, время) → id героя; иначе None (остаётся мелкий значок)."""
    m = lay.kit_icon_id(str(y.get('name')))
    return m if m in HERO_IDS else None


def kit_words(S):
    vf = vo_file(S)
    wj = Path(str(vf).replace('.mp3', '-words.json')) if vf else None
    if not wj or not wj.exists():
        return []
    J = json.loads(wj.read_text(encoding='utf-8'))
    ws = [{'w': w['w'], 'start': float(w['start']), 'end': float(w['end'])} for w in J.get('words') or []]
    return written_words(S, ws, J.get('phrases') or []) or ws


def written_words(S, ws, sp):
    """A13 (12.12): субтитры — ПИСЬМЕННЫЙ текст голоса (content/vo/<имя>.txt), а не текст для диктора: словарь произношения
    меняет «Կոնդ» → «Քոնդ», числа идут словами («1687-ին» → 4 слова). Каждое письменное слово получает время своих произнесённых слов
    (те же правила vo_eleven.pron_rules по одному слову). Не сошлось число слов фразы — [] (останутся слова голоса, как раньше)."""
    wr = bv.sl._phrases(S)
    if not wr or len(wr) != len(sp):
        return []
    import vo_eleven as V
    out, k = [], 0
    for p_w, p_s in zip(wr, sp):
        n_sp = len(str(p_s.get('text') or '').split())
        chunk = ws[k:k + n_sp]
        k += n_sp
        toks = V.strip_tags(p_w['text']).split()
        sizes = [len(V.pron_rules(V.voice_rules([t])[0] or [t])[0][0].split()) for t in toks]
        if len(chunk) != n_sp or sum(sizes) != n_sp:
            return []
        j = 0
        for t, n in zip(toks, sizes):
            out.append({'w': t, 'start': chunk[j]['start'], 'end': chunk[j + n - 1]['end']})
            j += n
    return out if k == len(ws) else []


AC_FROM = 32   # с r32 шаблон по умолчанию — вид A + C (tools/look_ac.py)


def kit_props(S):
    tl = timeline(S)
    K = S.get('kit') or {}
    fps = int(K.get('fps', KIT_FPS))
    items = []
    # «Перо» (HeroIcon A) по умолчанию — только r30–r31 (как вышли); с r32 тонкие иконки по умолчанию убраны (дополнение 5 к задаче 125, 17.12):
    # залитые значки и толстые стрелки — в шаблоне вида A + C (tools/look_ac.py, docs/STUDIO.md §16)
    hero_default = bv.sl.lessons_on(S) and bv.sl.release_num(S) < AC_FROM
    for i, d in enumerate(S['shots']):
        xs = d.get('kit') or []
        if not xs:
            continue
        t0 = tl[i][0]
        sh = None if d.get('setpiece') or lay.name_of(d) else (ShotC if S.get('v2') in ('B', 'C') else Shot)(S, i, t0)
        for x in xs:
            y = {k: v for k, v in x.items() if not k.startswith('_')}
            if y.get('el') == 'icon' and hero_default and kit_hero_id(y) and not y.get('small'):     # герой по умолчанию с r30 (Нарек 17.12): смысл с героем → HeroIcon
                y = dict(y, el='hero', id=kit_hero_id(y), size=max(float(y.get('size') or 0), HERO_SIZE))
                y.pop('name', None); y.pop('small', None)
            if y.get('el') == 'hero':
                if y.get('id') not in HERO_IDS:
                    raise SystemExit(f'план {i + 1}: герой «{y.get("id")}» — есть только {", ".join(sorted(HERO_IDS))}')
                y['size'] = max(float(y.get('size') or 0), HERO_SIZE)
                y['x'] = round(min(max(float(y.get('x', 540)), 60 + y['size'] / 2), 1020 - y['size'] / 2), 1)   # крупная иконка целиком в кадре
                y['y'] = round(min(max(float(y.get('y', 600)), 200 + y['size'] / 2), 1150 - y['size'] / 2), 1)  # и выше субтитров (y 1290)
            elif y.get('el') == 'icon' and not lay.kit_icon_id(str(y.get('name'))):
                raise SystemExit(f'план {i + 1}: значок «{y.get("name")}» — смысла нет в content/remotion/icons/dict.json '
                                 '(смыслы: place, year, family, house, build, question, time, photo, arch, arrow, shock)')
            at = float(x.get('at', 0))
            scr = (lambda u, v, tt=at: [round(c, 1) for c in sh.to_screen(tt, u, v)]) if sh else (lambda u, v: [u, v])
            if 'box' in y:
                a, b = scr(y['box'][0], y['box'][1]), scr(y['box'][2], y['box'][3])
                y['box'] = [a[0], a[1], b[0], b[1]]
            for k in ('point', 'to'):
                if k in y:
                    y[k] = scr(*y[k])
            for k in ('at', 'out'):
                if k in y:
                    y[k] = round(t0 + float(y[k]), 4)
            if 'out' not in y and y.get('el') != 'flash':     # элемент живёт до конца своего плана (уходит за 0,3 с до склейки)
                y['out'] = round(max(y['at'] + 0.3, tl[i][1] - 0.3), 4)
            items.append(y)
    heroes = sorted((h for h in items if h.get('el') == 'hero'), key=lambda h: h['at'])
    for h in heroes:
        if h['out'] - h['at'] < HERO_MIN_DUR - 1e-6:
            raise SystemExit(f'герой «{h["id"]}» на {h["at"]:.2f} с живёт {h["out"] - h["at"]:.2f} с — нужно ≥ {HERO_MIN_DUR} с '
                             '(продли out/план или поставь "small": true — мелкий значок)')
    for a, b in zip(heroes, heroes[1:]):
        if b['at'] < a['out'] - 1e-6:
            raise SystemExit(f'герои «{a["id"]}» и «{b["id"]}» на экране вместе ({b["at"]:.2f} < {a["out"]:.2f} с) — одна иконка-герой за раз')
    total = tl[-1][1]
    subs = K.get('subs') or [{'from': 0, 'to': total, 'y': 1180}]
    return {'durationInFrames': int(round(total * fps)), 'fps': fps, 'words': kit_words(S), 'voAt': float((S.get('vo') or {}).get('at', 0)),
            'keywords': K.get('keywords') or [], 'subs': subs, 'items': items, 'subStyle': K.get('subStyle', 'light')}


def kit_overlay(S):
    """Рендер слоя kit с альфой (ProRes 4444) → путь .mov; нет блока "kit" — None."""
    if not S.get('kit'):
        return None
    d = seg_dir(S['name'])
    pf = d / 'kit.props.json'
    pf.write_text(json.dumps(kit_props(S), ensure_ascii=False), encoding='utf-8')
    mov = d / 'kit.mov'
    remotion(['render', 'src/index.ts', 'kit-overlay', str(mov), '--props', str(pf), '--codec', 'prores', '--prores-profile', '4444',
              '--pixel-format', 'yuva444p10le', '--image-format', 'png', '--muted', '--concurrency', os.environ.get('SP_CONCURRENCY', '50%')])
    text_audit('kit-overlay', pf, d / 'kit.audit.json')
    return mov


# v3 «картинка в центре» (Нарек 17.12, g-market v3): сцена {"frame": {...}} — каждый план не на весь экран, а карточкой ≈78 % ширины
# на спокойной бумаге вида C с паспарту и мягкой тенью; сверху полоса для надписи (kit el:"head"), снизу — полоса субтитров (на бумаге).
# Из плана 1080×1920 берётся полоса по высоте (cy — центр полосы в px плана, по плану "frame_cy"), вписывается в карточку.
FRAME_DEF = {'x': 110, 'y': 500, 'w': 840, 'h': 750, 'mat': 12, 'cy': 855, 'paper': [239, 236, 230]}


def frame_geom(S):
    return dict(FRAME_DEF, **{k: v for k, v in (S.get('frame') or {}).items() if not k.startswith('_')})


def frame_bg(S):
    """Бумага вида C (свет сверху слева, лёгкое зерно) + паспарту и мягкая тень карточки → png 1080×1920."""
    import numpy as np
    g = frame_geom(S)
    out = seg_dir(S['name']) / 'frame_bg.png'
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.0 + 0.045 * np.exp(-(((xx - W * 0.35) / (W * 0.9)) ** 2 + ((yy - H * 0.25) / (H * 0.7)) ** 2)) - 0.05 * (yy / H) ** 2
    rng = np.random.default_rng(31)
    grain = rng.normal(0, 2.2, (H, W)).astype(np.float32)
    base = np.stack([np.clip(c * light + grain, 0, 255) for c in g['paper']], -1).astype(np.uint8)
    im = Image.fromarray(base, 'RGB').convert('RGBA')
    m = g['mat']
    x0, y0, x1, y1 = g['x'] - m, g['y'] - m, g['x'] + g['w'] + m, g['y'] + g['h'] + m
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 4, y0 + 22, x1 - 4, y1 + 26), 18, fill=(40, 30, 20, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(26))
    im = Image.alpha_composite(im, sh)
    ImageDraw.Draw(im).rounded_rectangle((x0, y0, x1, y1), 10, fill=(251, 249, 244, 255))
    im.convert('RGB').save(out)
    return out


def frame_segments(S, n):
    """Планы seg_XX.mp4 → segf_XX.mp4 (карточка на бумаге); возвращает путь списка склейки."""
    g = frame_geom(S)
    d = seg_dir(S['name'])
    bg = frame_bg(S)
    fps = int(S.get('fps', 60))
    ch = int(round(W * g['h'] / g['w'] / 2) * 2)          # высота полосы плана в px, чтобы ширина 1080 легла в карточку
    for i in range(n):
        sh = S['shots'][i]
        cy = float(sh.get('frame_cy', g['cy']))
        top = int(min(max(cy - ch / 2, 0), H - ch))
        card = f'[1:v]crop={W}:{ch}:0:{top},scale={g["w"]}:{g["h"]}:flags=lanczos,setsar=1[c];'
        fp = sh.get('frame_photo')
        if fp:   # фото целиком в карточку (узнаётся здание): вырез под форму карточки вокруг focus, медленный наезд zoom[0] → zoom[1]
            im = Image.open(P(fp['src'])).convert('RGB')
            fx, fy = fp.get('focus', [0.5, 0.5])
            asp = g['w'] / g['h']
            cw, chh = (im.width, im.width / asp) if im.width / im.height < asp else (im.height * asp, im.height)
            x0 = min(max(fx * im.width - cw / 2, 0), im.width - cw)
            y0 = min(max(fy * im.height - chh / 2, 0), im.height - chh)
            src = d / f'frame_photo_{i:02d}.png'
            im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + chh))).resize((g['w'] * 2, g['h'] * 2), Image.LANCZOS).save(src)
            z0, z1 = fp.get('zoom', [1.0, 1.05])
            nfr = frames_of(S, i)[1] - frames_of(S, i)[0]
            card = (f'[2:v]zoompan=z=\'{z0}+({z1}-{z0})*on/{max(1, nfr - 1)}\':x=\'iw/2-(iw/zoom/2)\':y=\'ih/2-(ih/zoom/2)\':d=1:'
                    f's={g["w"]}x{g["h"]}:fps={fps},setsar=1[c];')
        ins = ['-loop', '1', '-framerate', str(fps), '-i', str(bg), '-i', str(d / f'seg_{i:02d}.mp4')]
        if fp:
            ins += ['-loop', '1', '-framerate', str(fps), '-i', str(src)]
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error'] + ins + [
                        '-filter_complex', card + f'[0:v][c]overlay={g["x"]}:{g["y"]}:shortest=1,format=yuv420p[v]',
                        '-map', '[v]', '-map', '1:a?', '-frames:v', str(frames_of(S, i)[1] - frames_of(S, i)[0]),
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-r', str(fps), '-c:a', 'copy',
                        str(d / f'segf_{i:02d}.mp4')], check=True)
    lst = d / 'list_frame.txt'
    lst.write_text(''.join(f"file '{d / f'segf_{i:02d}.mp4'}'\n" for i in range(n)), encoding='utf-8')
    return lst


def assemble(S, infos):
    name = S['name']
    _, total = starts(S)
    total = frames_of(S, len(S['shots']) - 1)[1] / int(S.get('fps', 60))
    lst = seg_dir(name) / 'list.txt'
    lst.write_text(''.join(f"file '{seg_dir(name) / f'seg_{i:02d}.mp4'}'\n" for i in range(len(infos))), encoding='utf-8')
    if S.get('frame'):
        lst = frame_segments(S, len(infos))
    wav = audio(S, total, sound_events(S))
    mp4 = OUT / f'{name}.mp4'
    kit = kit_overlay(S)
    if kit:    # С42: контраст линии иконки-героя к фону под ней — по кадрам склейки БЕЗ слоя kit (после наложения фон от линии не отделить)
        hs = [h for h in kit_props(S)['items'] if h.get('el') == 'hero']
        grab = lambda t, cx, cy, size: bv.sl.hero_bg_pixels(['-f', 'concat', '-safe', '0', '-i', str(lst)], t, cx, cy, size, FFMPEG)
        he = bv.sl.law_hero_contrast(hs, grab) if hs else []
        (seg_dir(name) / 'hero_contrast.json').write_text(json.dumps(he, ensure_ascii=False), encoding='utf-8')
    if kit:   # слой kit поверх склейки: перекодирование видео тем же x264, что у планов (crf 17)
        fps = int(S.get('fps', 60))
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(kit), '-i', str(wav),
                        '-filter_complex', f'[1:v]fps={fps},format=yuva420p[k];[0:v][k]overlay=0:0:eof_action=pass:format=auto,format=yuv420p[v]',
                        '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-r', str(fps),
                        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(mp4)], check=True)
    else:
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(wav), '-map', '0:v', '-map', '1:a',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(mp4)], check=True)
    if S.get('caption'):
        (OUT / f'{name}-caption.txt').write_text(S['caption'].rstrip() + '\n', encoding='utf-8')
    if S.get('frame') or kit:   # обложка = первый кадр ГОТОВОГО ролика (карточка на бумаге и надпись kit — только после склейки)
        frame0(mp4).save(OUT / f'{name}-cover.jpg', quality=93)
    return mp4


def sync_check(S, mp4):
    """Смена года = склейка = щелчок: по кадрам mp4 — где меняется полоса года; по звуку mp4 — где удар щелчка. Допуск ±1 кадр."""
    import numpy as np
    fps = int(S.get('fps', 60))
    tl = timeline(S)
    rows, errs = [], []
    r = subprocess.run([FFMPEG, '-v', 'error', '-i', str(mp4), '-ac', '1', '-ar', '48000', '-f', 's16le', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768
    hp = np.abs(np.diff(x, prepend=0))                       # грубый фильтр верхов: щелчок — резкий перепад
    for i, (a, _) in enumerate(tl[1:], 1):
        f = round(a * fps)
        ks = list(range(f - 3, f + 3))
        sel = '+'.join(f'eq(n\\,{k})' for k in ks)
        rr = subprocess.run([FFMPEG, '-v', 'error', '-i', str(mp4), '-vf', f"select='{sel}',crop=860:190:110:290,scale=172:38", '-vsync', '0',
                             '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True)
        fr = np.frombuffer(rr.stdout, dtype=np.uint8).reshape(-1, 38, 172).astype(np.float32)
        d = [float(np.abs(fr[j + 1] - fr[j]).mean()) for j in range(len(fr) - 1)]
        vf = ks[int(np.argmax(d)) + 1] if d else None
        w0, w1 = int((a - 0.06) * 48000), int((a + 0.06) * 48000)
        seg = hp[w0:w1]
        at = (w0 + int(np.argmax(seg))) / 48000 if len(seg) else None     # удар щелчка = самый резкий перепад около доли
        dv = (vf / fps - a) * 1000 if vf is not None else None
        da = (at - vf / fps) * 1000 if (at is not None and vf is not None) else None
        rows.append({'cut': i, 'year': S['shots'][i].get('year'), 'beat_s': round(a, 4), 'video_frame': vf, 'video_ms': round(dv, 1) if dv is not None else None,
                     'click_s': round(at, 4) if at is not None else None, 'click_vs_frame_ms': round(da, 1) if da is not None else None})
        if vf is None or abs(vf - f) > 1:
            errs.append(f'склейка {i} ({S["shots"][i].get("year")}): год сменился на кадре {vf}, а доля — кадр {f}')
        if da is None or abs(da) > 1000 / fps + 1e-6:
            errs.append(f'склейка {i} ({S["shots"][i].get("year")}): щелчок {da} мс от смены года (допуск ±{1000 / fps:.1f})')
    return rows, errs


def probe(mp4):
    r = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate:format=duration', '-of', 'json', str(mp4)],
                       capture_output=True, text=True)
    return json.loads(r.stdout)


def loudness(mp4):
    r = subprocess.run([FFMPEG, '-hide_banner', '-nostats', '-i', str(mp4), '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind('Summary:'):]
    i = re.search(r'I:\s+(-?[\d.]+) LUFS', tail)
    p = re.search(r'Peak:\s+(-?[\d.]+) dBFS', tail)
    return (float(i.group(1)) if i else None), (float(p.group(1)) if p else None)


def frame_at(mp4, t):
    r = subprocess.run([FFMPEG, '-v', 'error', '-ss', f'{t:.3f}', '-i', str(mp4), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True)
    return Image.frombytes('RGB', (W, H), r.stdout[:W * H * 3])


def laplace_var(im):
    import numpy as np
    g = np.asarray(im.convert('L'), dtype=np.float32)
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def in_zone(b):
    errs = []
    x0, y0, x1, y1 = b
    if x0 < ZONE[0] or x1 > ZONE[2] or y0 < ZONE[1] or y1 > ZONE[3]:
        errs.append(f'текст {b} вне безопасной зоны x {ZONE[0]}–{ZONE[2]}, y {ZONE[1]}–{ZONE[3]}')
    if y1 > BTN_Y and x1 > BTN_X:
        errs.append(f'текст {b} под кнопками TikTok (на высоте {BTN_Y}–{ZONE[3]} правее {BTN_X})')
    return errs


def check(S, infos):
    name = S['name']
    mp4 = OUT / f'{name}.mp4'
    errs, R = [], {'format': 'v2', 'v2': S.get('v2'), 'name': name}
    pr = probe(mp4)
    v = next(s for s in pr['streams'] if s['codec_type'] == 'video')
    num, den = (int(x) for x in v['r_frame_rate'].split('/'))
    fps, dur = num / den, float(pr['format']['duration'])
    R.update({'size': f'{v["width"]}×{v["height"]}', 'fps': round(fps, 2), 'dur': round(dur, 2)})
    if (v['width'], v['height']) != (W, H):
        errs.append(f'размер {v["width"]}×{v["height"]} — нужен {W}×{H}')
    if abs(fps - 60) > 0.01:
        errs.append(f'{fps:.2f} к/с — нужно 60')
    d0, d1 = dur_range(S)
    if not d0 <= dur <= d1:
        errs.append(f'длина {dur:.1f} с — нужно {d0:g}–{d1:g} с (V2-{S.get("v2")})')
    if not any(s['codec_type'] == 'audio' for s in pr['streams']):
        errs.append('нет звука')
    lu, pk = loudness(mp4)
    R.update({'lufs': lu, 'peak_dbfs': pk})
    tg = lufs_target(S)
    if lu is None or abs(lu - tg) > LUFS_TOL:
        errs.append(f'громкость {lu} LUFS — нужно {tg:g} ± {LUFS_TOL:g} ({"с голосом" if S.get("vo") else "без голоса"})')
    if pk is None or pk > PEAK:
        errs.append(f'пик {pk} dBFS — нужно ≤ {PEAK:g}')
    errs += text_audit_errors(S)
    hc = seg_dir(S['name']) / 'hero_contrast.json'
    errs += json.loads(hc.read_text(encoding='utf-8')) if hc.is_file() else []   # С42 (пишет assemble)
    errs += bv.sl.studio_render_errors(S, mp4, FFMPEG)  # A11 (с r29): нет цифровой тишины, диапазон громкости ≤ 8 LU
    tl = timeline(S)
    shots, mids = [], []
    for i, inf in enumerate(infos):
        mid = (tl[i][0] + tl[i][1]) / 2
        fr = frame_at(mp4, mid)
        mids.append((fr, S['shots'][i].get('year'), mid))
        box = inf['photo_box'] or [0, 0, W, H]
        b = [max(0, box[0] + 8), max(0, box[1] + 8), min(W, box[2] - 8), min(H, box[3] - 8)]
        if inf['full'] or not inf['photo_box']:
            b = [60, 700, W - 60, H - 120]
        lv = laplace_var(fr.crop(b))
        row = {'plan': i + 1, 'year': inf.get('year'), 'src': inf['src'], 'upscale': inf['upscale'], 'sharp': round(lv, 1), 'text_box': inf['text_box']}
        shots.append(row)
        if inf['upscale'] > UPSCALE_MAX:
            errs.append(f'план {i + 1}: фото растянуто ×{inf["upscale"]} > ×{UPSCALE_MAX:g} от исходника ({inf["src"]}) — мыло')
        if lv < LAPLACE_MIN:
            errs.append(f'план {i + 1}: резкость {lv:.1f} < {LAPLACE_MIN:g} — мыло')
        for tb in (inf.get('text_boxes') or ([inf['text_box']] if inf['text_box'] else [])):
            errs += [f'план {i + 1}: {e}' for e in in_zone(tb)]
    R['shots'] = shots
    if 'beat' in S:
        R['sync'], e = (sync_check_c if S.get('v2') == 'C' else sync_check)(S, mp4)
        errs += e
    # первый кадр = обложка (проверка build_video.publish_check), лист кадров
    sw = 216
    sheet = Image.new('RGB', (sw * min(6, len(mids)), (384 + 30) * math.ceil(len(mids) / 6)), (17, 17, 17))
    d = ImageDraw.Draw(sheet)
    for j, (fr, yr, t) in enumerate(mids):
        x, y = (j % 6) * sw, (j // 6) * (384 + 30)
        sheet.paste(fr.resize((sw, 384)), (x, y))
        d.text((x + 6, y + 388), f'{j + 1} · {yr} · {t:.1f} с', fill=(255, 220, 0))
    sheet.save(OUT / f'{name}-sheet.jpg', quality=85)
    R['sha1'] = bv._sha1(mp4)
    R['errors'], R['verdict'] = errs, ('red' if errs else 'green')
    (OUT / f'{name}-v2.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
    return R


def main(argv):
    if '--kit-props' in argv:   # отладка слоя kit: --kit-props <сцена.json> → props в stdout (координаты уже экранные)
        S = json.loads(Path(next(a for a in argv if a.endswith('.json'))).read_text(encoding='utf-8'))
        S.setdefault('name', Path(next(a for a in argv if a.endswith('.json'))).stem)
        print(json.dumps(kit_props(S), ensure_ascii=False, indent=1))
        return 0
    if '--sp-still' in argv:      # пробный кадр номера: --sp-still <id> <сек> <out.png> [props.json]
        k = argv.index('--sp-still')
        sid, sec, out = argv[k + 1:k + 4]
        sp_still(sid, sec, out, argv[k + 4] if len(argv) > k + 4 else None)
        print(f'[v2] номер {sid} @ {sec} с → {out}')
        return 0
    if '--layout-still' in argv:  # A16: пробный кадр раскладки: --layout-still <table|kinetic|split> <сек> <out.png> [props.json]
        k = argv.index('--layout-still')
        nm, sec, out = argv[k + 1:k + 4]
        layout_still(nm, sec, out, argv[k + 4] if len(argv) > k + 4 else None)
        print(f'[v2] раскладка {nm} @ {sec} с → {out}')
        return 0
    scene = next(a for a in argv if a.endswith('.json'))
    S = json.loads(Path(scene).read_text(encoding='utf-8'))
    S.setdefault('name', Path(scene).stem)
    if bv.sl.release_num(S) >= AC_FROM and not (S.get('meta') or {}).get('legacy_look'):
        print(f'[v2] {S["name"]}: с r{AC_FROM} ролики собирает шаблон вида A + C — python3 tools/look_ac.py {scene} '
              '(docs/STUDIO.md §16–§20; гейты безопасного окна, плавности и звука). Старый вид — только с meta.legacy_look: true и причиной.')
        return 4
    for d in S['shots']:
        if 'beats' in d and 'beat' in S:
            pass
    if '--shots' in argv:
        a, _, b = argv[argv.index('--shots') + 1].partition('-')
        only = set(range(int(a) - 1, int(b or a)))
        ensure_shots(S, only)
        return 0
    infos = ensure_shots(S) if '--check' not in argv else [json.loads((seg_dir(S['name']) / f'seg_{i:02d}.json').read_text()) for i in range(len(S['shots']))]
    if '--check' not in argv:
        assemble(S, infos)
    R = check(S, infos)
    print(f'[v2] {S["name"]}.mp4 {R["size"]} {R["fps"]} к/с {R["dur"]} с · {R["lufs"]} LUFS, пик {R["peak_dbfs"]} dBFS · '
          f'увеличение ≤ ×{max(s["upscale"] for s in R["shots"])} · резкость ≥ {min(s["sharp"] for s in R["shots"])} → {R["verdict"]}')
    for e in R['errors']:
        print(f'  ✗ {e}', file=sys.stderr)
    return 0 if R['verdict'] == 'green' else 9


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
