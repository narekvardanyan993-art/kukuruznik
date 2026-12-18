#!/usr/bin/env python3
"""Разбор эталонного ролика по замерам: tools/ref_sheet.py <папка> <id> [<id> ...] [--step 0.25] [--sheet sheet.jpg]

Для каждого <папка>/<id>.mp4:
  - <id>-probe.json   — длительность, размер, к/с, есть ли звук; склейки (scene > 0.30); движение по кадрам
                        (средняя разница соседних кадров 0–255, шаг 1/fps); громкость по 0,1 с (RMS дБ) и всплески звука;
                        фон — средний цвет 4 углов (RGB, по секундам) и разброс яркости угла (фактура);
  - <id>-f/           — кадры каждые --step с (ширина 540) для покадрового просмотра;
  - <id>-sheet.jpg    — лист кадров 2 к/с с метками времени.
Общий лист: --sheet <файл> — по строке на ролик (8 кадров равномерно).
Только ffmpeg/ffprobe из _bin и PIL/numpy; в сеть не ходит.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.path.join(ROOT, '_bin', 'ffmpeg'); FP = os.path.join(ROOT, '_bin', 'ffprobe')


def probe(mp4):
    j = json.loads(subprocess.run([FP, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', mp4], capture_output=True, text=True).stdout)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    n, d = v['r_frame_rate'].split('/')
    return {'dur': round(float(j['format']['duration']), 3), 'w': v['width'], 'h': v['height'], 'fps': round(int(n) / int(d), 2),
            'audio': any(s['codec_type'] == 'audio' for s in j['streams'])}


def gray_frames(mp4, w=90, h=160, fps=None):
    args = [FF, '-v', 'error', '-i', mp4]
    if fps: args += ['-r', str(fps)]
    args += ['-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(args, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)


def cuts_and_motion(fr, fps, thr=0.30):
    g = fr.mean(axis=3)
    diff = np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))  # 0–255
    # склейка: разница кадра резко выше соседей и по гистограммам далеко
    cuts = []
    for i, dv in enumerate(diff):
        a, b = fr[i], fr[i + 1]
        ha = np.histogram(a, 32, (0, 255))[0] / a.size; hb = np.histogram(b, 32, (0, 255))[0] / b.size
        if np.abs(ha - hb).sum() / 2 > thr and dv > 18: cuts.append(round((i + 1) / fps, 2))
    return cuts, diff


def corners(fr, fps):
    """фон: средний цвет 4 углов (по 12 % стороны) раз в секунду + разброс яркости внутри угла (фактура)"""
    out = []
    n, h, w, _ = fr.shape; ch, cw = max(2, h // 8), max(2, w // 8)
    for k in range(0, n, max(1, int(round(fps)))):
        f = fr[k]
        cs = [f[:ch, :cw], f[:ch, -cw:], f[-ch:, :cw], f[-ch:, -cw:]]
        out.append({'t': round(k / fps, 1), 'rgb': [[int(x) for x in c.reshape(-1, 3).mean(0)] for c in cs],
                    'tex': round(float(np.mean([c.mean(2).std() for c in cs])), 1)})
    return out


def loudness(mp4):
    raw = subprocess.run([FF, '-v', 'error', '-i', mp4, '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if not a.size: return [], []
    blk = 800
    rms = [float(np.sqrt(np.mean(a[i:i + blk] ** 2)) + 1e-9) for i in range(0, len(a) - blk + 1, blk)]
    db = [round(20 * np.log10(r), 1) for r in rms]
    hits = [round(i * 0.1, 1) for i in range(1, len(db)) if db[i] - db[i - 1] >= 6 and db[i] > -40]
    return db, hits


def font(sz):
    for p in ['/System/Library/Fonts/Supplemental/Arial.ttf', '/Library/Fonts/Arial.ttf']:
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def frames_at(mp4, times, w):
    ims = []
    for t in times:
        r = subprocess.run([FF, '-v', 'error', '-ss', f'{t:.3f}', '-i', mp4, '-frames:v', '1', '-vf', f'scale={w}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
        try:
            from io import BytesIO
            ims.append(Image.open(BytesIO(r.stdout)).convert('RGB'))
        except Exception:
            ims.append(Image.new('RGB', (w, w * 16 // 9), (40, 40, 40)))
    return ims


def sheet(ims, labels, cols, path, title=None):
    w, h = ims[0].size; rows = (len(ims) + cols - 1) // cols; top = 40 if title else 0
    S = Image.new('RGB', (cols * w, rows * (h + 26) + top), (18, 18, 18)); d = ImageDraw.Draw(S); f = font(18)
    if title: d.text((8, 8), title, fill=(240, 240, 240), font=font(24))
    for i, (im, lb) in enumerate(zip(ims, labels)):
        x, y = (i % cols) * w, top + (i // cols) * (h + 26)
        S.paste(im, (x, y + 26)); d.text((x + 6, y + 3), lb, fill=(255, 220, 120), font=f)
    S.save(path, quality=86)


def run(folder, rid, step):
    mp4 = os.path.join(folder, rid + '.mp4'); p = probe(mp4)
    fps = min(p['fps'], 30)
    fr = gray_frames(mp4, fps=fps)
    cuts, diff = cuts_and_motion(fr, fps)
    db, hits = loudness(mp4) if p['audio'] else ([], [])
    p.update({'cuts': cuts, 'motion_per_s': [round(float(diff[int(i * fps):int((i + 1) * fps)].mean()), 2) for i in range(int(len(diff) / fps))],
              'still_spans': [], 'bg_corners': corners(fr, fps), 'loud_db_0.1s': db, 'sound_hits': hits})
    # паузы движения (кадр стоит ≥ 0,3 с: разница < 0,4)
    run_s = None
    for i, dv in enumerate(list(diff) + [99]):
        if dv < 0.4 and run_s is None: run_s = i
        elif dv >= 0.4 and run_s is not None:
            if (i - run_s) / fps >= 0.3: p['still_spans'].append([round(run_s / fps, 2), round(i / fps, 2)])
            run_s = None
    json.dump(p, open(os.path.join(folder, rid + '-probe.json'), 'w'), ensure_ascii=False, indent=1)
    fd = os.path.join(folder, rid + '-f'); os.makedirs(fd, exist_ok=True)
    subprocess.run([FF, '-v', 'error', '-y', '-i', mp4, '-vf', f'fps={1 / step},scale=540:-2', os.path.join(fd, '%04d.jpg')])
    ts = [i * 0.5 for i in range(int(p['dur'] / 0.5) + 1) if i * 0.5 < p['dur'] - 0.05]
    sheet(frames_at(mp4, ts, 180), [f'{t:.1f}s' for t in ts], 10, os.path.join(folder, rid + '-sheet.jpg'), f'{rid}  {p["dur"]} s  {p["w"]}x{p["h"]}  {p["fps"]} fps  cuts {cuts}')
    print(rid, json.dumps({k: p[k] for k in ('dur', 'w', 'h', 'fps', 'audio', 'cuts', 'sound_hits', 'still_spans')}, ensure_ascii=False))
    return p


def main(argv):
    step = 0.25; out_sheet = None; ids = []; it = iter(argv[1:])
    folder = argv[0]
    for a in it:
        if a == '--step': step = float(next(it))
        elif a == '--sheet': out_sheet = next(it)
        else: ids.append(a)
    ps = {rid: run(folder, rid, step) for rid in ids}
    if out_sheet:
        rows = []
        for rid in ids:
            d = ps[rid]['dur']; ts = [d * (k + 0.5) / 8 for k in range(8)]
            rows.append((rid, frames_at(os.path.join(folder, rid + '.mp4'), ts, 200), ts))
        w, h = rows[0][1][0].size
        S = Image.new('RGB', (60 + 8 * w, len(rows) * (h + 24)), (18, 18, 18)); dr = ImageDraw.Draw(S)
        for r, (rid, ims, ts) in enumerate(rows):
            y = r * (h + 24); dr.text((8, y + h // 2), rid, fill=(255, 255, 255), font=font(26))
            for k, (im, t) in enumerate(zip(ims, ts)):
                im = im.resize((w, h)); S.paste(im, (60 + k * w, y + 24)); dr.text((64 + k * w, y + 2), f'{t:.1f}s', fill=(255, 220, 120), font=font(16))
        S.save(out_sheet, quality=86)


def strip(mp4, t0, t1, fps, out, crop=None):
    """полоса кадров t0..t1 с шагом 1/fps (метка — номер кадра от t0) — считать длительность входа/ухода по кадрам"""
    n = int(round((t1 - t0) * fps)) + 1; ts = [t0 + i / fps for i in range(n)]
    ims = frames_at(mp4, ts, 360)
    if crop:  # crop = x,y,w,h в долях кадра
        x, y, w, h = crop
        ims = [im.crop((int(x * im.width), int(y * im.height), int((x + w) * im.width), int((y + h) * im.height))) for im in ims]
        ims = [im.resize((240, max(1, int(240 * im.height / im.width)))) for im in ims]
    sheet(ims, [f'{i} ({t:.2f}s)' for i, t in enumerate(ts)], min(10, n), out, f'{os.path.basename(mp4)} {t0}–{t1}s @ {fps} к/с')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'strip':  # tools/ref_sheet.py strip <mp4> <t0> <t1> <fps> <out.jpg> [x,y,w,h]
        a = sys.argv[2:]
        strip(a[0], float(a[1]), float(a[2]), float(a[3]), a[4], [float(v) for v in a[5].split(',')] if len(a) > 5 else None)
        sys.exit(0)
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    main(sys.argv[1:])
