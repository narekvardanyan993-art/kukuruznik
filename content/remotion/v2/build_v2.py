#!/usr/bin/env python3
"""Сборщик роликов VIDEO-V2 (docs/VIDEO-V2.md): кадры PIL → ffmpeg, без Remotion.

  python3 content/remotion/v2/build_v2.py content/scenes/<имя>.json            — всё: планы (кэш), склейка, звук, проверки
  python3 content/remotion/v2/build_v2.py content/scenes/<имя>.json --shots 1-4 — только эти планы в кэш (долгий рендер по частям)
  python3 content/remotion/v2/build_v2.py content/scenes/<имя>.json --check    — только проверки готового mp4

Обычно запускается из tools/build_video.py (закон роликов проверяется там). Пишет content/out/<имя>.mp4, -cover.jpg (= первый кадр),
-sheet.jpg (середина каждого плана), -caption.txt (из сцены), -v2.json (проверки качества; verdict green/red).
Формат A «одна точка, сто лет»: план = архивное фото на весь экран (размытая копия фоном, само фото по ширине, наезд), над ним
год (крутится счётчиком к следующему году в конце плана) и строка; последний план — рисунок станка на весь экран.
Видимое — только архив и рисунки станка; код двигает, режет, смешивает и пишет текст (CLAUDE.md §4, «Ролики»).
"""
import hashlib, json, math, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import build_video as bv   # шрифты и смешанный армянский/латинский текст обложки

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
UPSCALE_MAX = 2.0                          # во сколько раз фото растянуто от исходника
LAPLACE_MIN = 30.0                         # резкость фото в кадре (дисперсия лапласиана, 0–255)
DUR_MIN, DUR_MAX = 12.0, 25.0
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


def font_hy(size):
    return bv._font(bv.HY_FONT, size, 700)


def font_lat(size):
    return bv._font(bv.LAT_FONT, size, 700)


def text_img(text, size, lat=False, max_w=ZONE[2] - ZONE[0] - 20):
    """RGBA-картинка строки с мягкой тенью; армянский и латиница — каждым своим шрифтом (как обложка).
    Не влезает в ширину безопасной зоны — кегль уменьшается (не ниже 0,7 исходного), текст не режется."""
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
        if self.full:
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

    def frame(self, k, cache):
        t = k / self.fps
        T = (self.f0 + k) / self.fps
        a = t / max(self.dur, 1e-6)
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

    def put(self, fr, im, y, alpha=1.0):
        x = (W - im.width) // 2
        if alpha < 1:
            im = im.copy()
            im.putalpha(im.getchannel('A').point(lambda v: int(v * alpha)))
        fr.alpha_composite(im, (x, y))
        self.text_boxes.append((x, y, x + im.width, y + im.height))


def shot_key(S, i):
    d = json.dumps({'shot': S['shots'][i], 'fps': S.get('fps', 60), 'frames': frames_of(S, i), 'clock': S.get('clock'), 'beat': S.get('beat'),
                    'beats': [x.get('beats') for x in S['shots']], 'v': 4, 'code': hashlib.sha1(Path(__file__).read_bytes()).hexdigest()}, sort_keys=True)
    return hashlib.sha1(d.encode()).hexdigest()[:16]


def seg_dir(name):
    d = OUT / '_v2' / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def render_shot(S, i, t0):
    name = S['name']
    sh = Shot(S, i, t0)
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
            'text_box': [min(b[0] for b in sh.text_boxes), min(b[1] for b in sh.text_boxes), max(b[2] for b in sh.text_boxes), max(b[3] for b in sh.text_boxes)] if sh.text_boxes else None}
    if not sh.full:
        vh = min(H, sh.big.height)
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
    return sorted(ev)


def audio(S, total, events):
    name = S['name']
    a = S.get('audio') or {}
    ins, flt, lab = [], [], []
    idx = 0
    mus = a.get('music')
    fz = (S.get('clock') or {}).get('freeze')
    if mus:
        ins += ['-ss', str(a.get('music_from', 0)), '-t', f'{total + 0.5:.2f}', '-i', str(P(mus))]
        mute = f",volume=enable='between(t,{fz[0]:.4f},{fz[2]:.4f})':volume=0" if fz else ''
        flt.append(f'[0:a]volume={a.get("music_db", -6)}dB{mute},afade=t=out:st={total - 1.4:.2f}:d=1.4[m]')
        lab.append('[m]')
        idx = 1
    for j, (t, kind) in enumerate(events):
        f = a.get(kind)
        if not f:
            continue
        ins += ['-i', str(P(f))]
        db = a.get(kind + '_db', -16)
        ms = max(0.0, (t - onset(f)) * 1000)
        extra = ',lowpass=f=320' if kind == 'thud' else ''
        flt.append(f'[{idx}:a]volume={db}dB{extra},adelay={ms:.2f}|{ms:.2f}[s{j}]')
        lab.append(f'[s{j}]')
        idx += 1
    flt.append(f'{"".join(lab)}amix=inputs={len(lab)}:normalize=0:dropout_transition=0,atrim=0:{total:.4f},'
               f'loudnorm=I={LUFS}:TP=-2.2:LRA=11,aresample=48000[a]')
    wav = seg_dir(name) / 'mix.wav'
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error'] + ins + ['-filter_complex', ';'.join(flt), '-map', '[a]', '-ac', '2', str(wav)], check=True)
    return wav


def assemble(S, infos):
    name = S['name']
    _, total = starts(S)
    total = frames_of(S, len(S['shots']) - 1)[1] / int(S.get('fps', 60))
    lst = seg_dir(name) / 'list.txt'
    lst.write_text(''.join(f"file '{seg_dir(name) / f'seg_{i:02d}.mp4'}'\n" for i in range(len(infos))), encoding='utf-8')
    wav = audio(S, total, sound_events(S))
    mp4 = OUT / f'{name}.mp4'
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(wav), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(mp4)], check=True)
    if S.get('caption'):
        (OUT / f'{name}-caption.txt').write_text(S['caption'].rstrip() + '\n', encoding='utf-8')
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
    if not DUR_MIN <= dur <= DUR_MAX:
        errs.append(f'длина {dur:.1f} с — нужно {DUR_MIN:g}–{DUR_MAX:g} с')
    if not any(s['codec_type'] == 'audio' for s in pr['streams']):
        errs.append('нет звука')
    lu, pk = loudness(mp4)
    R.update({'lufs': lu, 'peak_dbfs': pk})
    if lu is None or abs(lu - LUFS) > LUFS_TOL:
        errs.append(f'громкость {lu} LUFS — нужно {LUFS:g} ± {LUFS_TOL:g} (без голоса)')
    if pk is None or pk > PEAK:
        errs.append(f'пик {pk} dBFS — нужно ≤ {PEAK:g}')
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
        if inf['text_box']:
            errs += [f'план {i + 1}: {e}' for e in in_zone(inf['text_box'])]
    R['shots'] = shots
    if 'beat' in S:
        R['sync'], e = sync_check(S, mp4)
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
    scene = next(a for a in argv if a.endswith('.json'))
    S = json.loads(Path(scene).read_text(encoding='utf-8'))
    S.setdefault('name', Path(scene).stem)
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
