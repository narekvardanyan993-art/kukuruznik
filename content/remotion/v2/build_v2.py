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


class Shot:
    def __init__(self, S, i, t0):
        self.S, self.i, self.d = S, i, S['shots'][i]
        self.t0, self.dur = t0, float(self.d['dur'])
        self.fps = int(S.get('fps', 60))
        self.n = round(self.dur * self.fps)
        self.full = bool(self.d.get('full'))
        src = load_src(self.d)
        self.src_w, self.src_h = src.size
        z = self.d.get('zoom', [1.0, 1.05])
        self.z0, self.z1 = float(z[0]), float(z[1])
        if self.full:
            self.base = cover_resize(src, W, H, *self.d.get('focus', [0.5, 0.5]))
            self.alt = cover_resize(load_src({'src': self.d['then'], 'crop': self.d.get('crop')}), W, H, *self.d.get('focus', [0.5, 0.5])) if self.d.get('then') else None
            sh_y = int(self.d.get('shift', 0))      # рисунок ниже на sh_y px: верх — растянутое небо самого рисунка, текст не на здании
            if sh_y:
                self.base, self.alt = (self._shift(im, sh_y) if im is not None else None for im in (self.base, self.alt))
            self.fit = (W, H)
        else:
            bg = cover_resize(src, W, H).filter(ImageFilter.GaussianBlur(38))
            self.bg = Image.blend(bg, Image.new('RGB', (W, H), (18, 12, 8)), 0.55)
            bw, bh = PHOTO_BOX[2] - PHOTO_BOX[0], PHOTO_BOX[3] - PHOTO_BOX[1]
            s = min(bw / src.width, bh / src.height)
            self.fit = (round(src.width * s), round(src.height * s))
            self.src = src
            pad = 60
            m = Image.new('L', (self.fit[0] + 2 * pad, self.fit[1] + 2 * pad), 0)
            ImageDraw.Draw(m).rectangle([pad, pad + 18, pad + self.fit[0], pad + self.fit[1] + 18], fill=170)
            self.shadow = m.filter(ImageFilter.GaussianBlur(26))
        self.cap = text_img(self.d['cap'], 72) if self.d.get('cap') else None
        self.sub = text_img(self.d['sub'], 52, lat=True) if self.d.get('sub') else None
        self.text_boxes = []

    @staticmethod
    def _shift(im, dy):
        out = Image.new('RGB', (W, H))
        top = 14                                                   # край листа рисунка не берём — на стыке была полоса
        mir = im.crop((0, top, W, top + dy + 140)).transpose(Image.FLIP_TOP_BOTTOM).filter(ImageFilter.GaussianBlur(14))
        out.paste(mir, (0, 0))                                     # небо продолжено зеркалом самого рисунка
        body = im.crop((0, top, W, H - dy + top))
        m = Image.linear_gradient('L').resize((W, 140))
        out.paste(body.crop((0, 0, W, 140)), (0, dy), m)           # мягкий стык
        out.paste(body.crop((0, 140, W, body.height)), (0, dy + 140))
        g = Image.linear_gradient('L').rotate(180).resize((W, dy + 380)).point(lambda v: int(v * 0.42))
        out.paste((14, 10, 6), (0, 0), g)                          # затемнение под текстом
        return out

    def upscale(self):
        return round(self.fit[0] * self.z1 / self.src_w, 3)

    def year_at(self, t, nxt):
        """Год на экране в момент t плана: в конце плана крутится к году следующего (перемотка)."""
        y0 = int(self.d['year'])
        spin = self.d.get('spin_from')          # финал: счётчик крутится от прошлого года к своему в начале плана
        if spin is not None and t < ROLL * 1.6:
            return round(int(spin) + (y0 - int(spin)) * ease(t / (ROLL * 1.6)))
        if nxt is not None and t > self.dur - ROLL:
            return round(y0 + (int(nxt) - y0) * ease((t - (self.dur - ROLL)) / ROLL))
        return y0

    def frame(self, k, nxt_year, cache):
        t = k / self.fps
        a = ease(t / self.dur) * 0.6 + (t / self.dur) * 0.4
        z = self.z0 + (self.z1 - self.z0) * a
        if self.full:
            img = self.base
            if self.alt is not None:              # смена слоя рисунка (день → ночь) в середине плана
                m = ease((t - self.dur * 0.42) / 0.9)
                if m > 0:
                    img = Image.blend(self.base, self.alt, m)
            if z != 1.0:
                cw, ch = W / z, H / z
                x0, y0 = (W - cw) / 2, (H - ch) / 2
                img = img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
            fr = img.copy()
        else:
            fr = self.bg.copy()
            fw, fh = round(self.fit[0] * z), round(self.fit[1] * z)
            cx = (PHOTO_BOX[0] + PHOTO_BOX[2]) / 2
            cy = (PHOTO_BOX[1] + PHOTO_BOX[3]) / 2
            shw = self.shadow.resize((round(self.shadow.width * z), round(self.shadow.height * z)), Image.BILINEAR)
            fr.paste((8, 5, 2), (round(cx - shw.width / 2), round(cy - shw.height / 2)), shw)
            ph = self.src.resize((fw, fh), Image.LANCZOS)
            fr.paste(ph, (round(cx - fw / 2), round(cy - fh / 2)))
        fr = fr.convert('RGBA')
        yv = self.year_at(t, nxt_year)
        key = ('y', yv)
        if key not in cache:
            cache[key] = text_img(str(yv), 200, lat=True)
        self.put(fr, cache[key], YEAR_Y)
        if self.cap is not None:
            ca = float(self.d.get('cap_at', 0.1))
            fade = 1.0 if ca <= 0 else ease((t - ca) / 0.3)   # cap_at 0 — строка видна с первого кадра (крючок и обложка)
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
    d = json.dumps({'shot': S['shots'][i], 'fps': S.get('fps', 60), 'next': S['shots'][i + 1].get('year') if i + 1 < len(S['shots']) else None,
                    'v': 3, 'code': hashlib.sha1(Path(__file__).read_bytes()).hexdigest()}, sort_keys=True)
    return hashlib.sha1(d.encode()).hexdigest()[:16]


def seg_dir(name):
    d = OUT / '_v2' / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def render_shot(S, i, t0):
    name = S['name']
    sh = Shot(S, i, t0)
    nxt = S['shots'][i + 1].get('year') if i + 1 < len(S['shots']) else None
    seg = seg_dir(name) / f'seg_{i:02d}.mp4'
    cmd = [FFMPEG, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(sh.fps), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', str(sh.fps), str(seg)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache = {}
    for k in range(sh.n):
        fr = sh.frame(k, nxt, cache)
        if i == 0 and k == 0:
            fr.save(OUT / f'{name}-cover.jpg', quality=93)
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f'ffmpeg упал на плане {i + 1}')
    xs = [b[0] for b in sh.text_boxes] + [ZONE[0]]
    info = {'key': shot_key(S, i), 'frames': sh.n, 'upscale': sh.upscale(), 'full': sh.full, 'src': sh.d['src'], 'year': sh.d.get('year'),
            'photo_box': None if sh.full else [round((W - sh.fit[0] * sh.z1) / 2), round((PHOTO_BOX[1] + PHOTO_BOX[3] - sh.fit[1] * sh.z1) / 2),
                                               round((W + sh.fit[0] * sh.z1) / 2), round((PHOTO_BOX[1] + PHOTO_BOX[3] + sh.fit[1] * sh.z1) / 2)],
            'text_box': [min(b[0] for b in sh.text_boxes), min(b[1] for b in sh.text_boxes), max(b[2] for b in sh.text_boxes), max(b[3] for b in sh.text_boxes)] if sh.text_boxes else None}
    (seg_dir(name) / f'seg_{i:02d}.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf-8')
    return info


def starts(S):
    t, out = 0.0, []
    for d in S['shots']:
        out.append(t)
        t += float(d['dur'])
    return out, t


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


def audio(S, total, cut_times):
    """Музыка из каталога + щелчок на каждой склейке + завод часов под счётчиком; громкость — loudnorm к −20 LUFS."""
    name = S['name']
    a = S.get('audio') or {}
    ins, flt, lab = [], [], []
    mus = a.get('music')
    if mus:
        ins += ['-ss', str(a.get('music_from', 0)), '-t', f'{total + 0.5:.2f}', '-i', str(P(mus))]
        flt.append(f'[0:a]volume={a.get("music_db", -6)}dB,afade=t=in:d=0.25,afade=t=out:st={total - 1.2:.2f}:d=1.2[m]')
        lab.append('[m]')
    idx = 1 if mus else 0
    for j, (t, kind) in enumerate(cut_times):
        f = a.get(kind)
        if not f:
            continue
        ins += ['-i', str(P(f))]
        db = a.get(kind + '_db', -16)
        ms = max(0, int(t * 1000))
        flt.append(f'[{idx}:a]volume={db}dB,adelay={ms}|{ms}[s{j}]')
        lab.append(f'[s{j}]')
        idx += 1
    flt.append(f'{"".join(lab)}amix=inputs={len(lab)}:normalize=0:dropout_transition=0,atrim=0:{total:.3f},'
               f'loudnorm=I={LUFS}:TP=-2.2:LRA=11,aresample=48000[a]')
    wav = seg_dir(name) / 'mix.wav'
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error'] + ins + ['-filter_complex', ';'.join(flt), '-map', '[a]', '-ac', '2', str(wav)], check=True)
    return wav


def assemble(S, infos):
    name = S['name']
    t0s, total = starts(S)
    lst = seg_dir(name) / 'list.txt'
    lst.write_text(''.join(f"file '{seg_dir(name) / f'seg_{i:02d}.mp4'}'\n" for i in range(len(infos))), encoding='utf-8')
    cuts = []
    for i, t in enumerate(t0s):
        if i:
            cuts.append((t, 'tick'))
        if i + 1 < len(t0s) or S['shots'][i].get('spin_from') is not None:
            cuts.append((t + float(S['shots'][i]['dur']) - ROLL - 0.05 if i + 1 < len(t0s) else t, 'wind'))
    cuts.append((t0s[-1] + 0.55, 'final'))
    wav = audio(S, total, cuts)
    mp4 = OUT / f'{name}.mp4'
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(wav), '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(mp4)], check=True)
    if S.get('caption'):
        (OUT / f'{name}-caption.txt').write_text(S['caption'].rstrip() + '\n', encoding='utf-8')
    return mp4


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
    t0s, _ = starts(S)
    shots, mids = [], []
    for i, inf in enumerate(infos):
        mid = t0s[i] + float(S['shots'][i]['dur']) * 0.5
        fr = frame_at(mp4, mid)
        mids.append((fr, S['shots'][i].get('year'), mid))
        box = inf['photo_box'] or [0, 0, W, H]
        b = [max(0, box[0] + 8), max(0, box[1] + 8), min(W, box[2] - 8), min(H, box[3] - 8)]
        if inf['full']:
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
