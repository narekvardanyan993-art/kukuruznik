#!/usr/bin/env python3
"""Линейка плавности сцены без просмотра + лист кадров.

    python3 tools/scene_ruler.py content/out/scena-karta.mp4 [--sheet 12] [--out report/studio/scena-karta]

Что меряет (по каждой паре соседних кадров, серое 270×480, родная частота):
  v[i]  — скорость изменения кадра: средняя абсолютная разность (0–255).
  залипание — v[i] < 15 % соседей, когда соседи двигаются (v > 0.6): повтор кадра / подвисание рендера.
  рывок   — v[i] выше среднего соседей в 1,8 раза (и > 0.8): скачок, «ступенька» скорости.
  резкое ускорение — |v[i+1] − v[i]| / max(v) > 0.18 за кадр: старт/стоп без разгона.
Итог: <имя>-ruler.json (кривая v, места по секундам, худшие 0,5-с окна) + <имя>-ruler.png (график).
--sheet N: лист из N кадров ровно по времени, уменьшенный (<имя>-sheet12.jpg), подпись — секунда.
Нужны numpy и Pillow; ffmpeg — из _bin/.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.path.join(ROOT, '_bin', 'ffmpeg')
FP = os.path.join(ROOT, '_bin', 'ffprobe')
W, H = 270, 480


def probe(mp4):
    r = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate,nb_frames,width,height',
                        '-show_entries', 'format=duration', '-of', 'json', mp4], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout); st = j['streams'][0]; a, b = st['r_frame_rate'].split('/')
    return {'fps': float(a) / float(b), 'w': st['width'], 'h': st['height'], 'dur': float(j['format']['duration'])}


def frames(mp4):
    p = subprocess.Popen([FF, '-v', 'error', '-i', mp4, '-vf', f'scale={W}:{H}:flags=area,format=gray', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    n = W * H
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).astype(np.float32)
    p.wait()


def ruler(mp4):
    info = probe(mp4)
    v, prev = [], None
    for f in frames(mp4):
        if prev is not None: v.append(float(np.mean(np.abs(f - prev))))
        prev = f
    v = np.array(v); fps = info['fps']
    issues = []
    vmax = float(v.max()) if len(v) else 1.0
    for i in range(1, len(v) - 1):
        nb = (v[i - 1] + v[i + 1]) / 2
        t = round((i + 1) / fps, 3)
        if nb > 0.6 and v[i] < 0.15 * nb: issues.append({'t': t, 'kind': 'залипание', 'v': round(v[i], 2), 'соседи': round(nb, 2)})
        elif v[i] > 0.8 and v[i] > 1.8 * nb: issues.append({'t': t, 'kind': 'рывок', 'v': round(v[i], 2), 'соседи': round(nb, 2)})
    acc = []
    for i in range(len(v) - 1):
        d = abs(v[i + 1] - v[i]) / max(vmax, 1e-6)
        if d > 0.18: issues.append({'t': round((i + 2) / fps, 3), 'kind': 'резкое ускорение', 'доля': round(d, 3)})
        acc.append(d)
    # худшие окна 0,5 с: сумма «неровности» = |v − сглаженная v|
    k = max(3, int(fps * 0.1)) | 1
    sm = np.convolve(v, np.ones(k) / k, mode='same')
    rough = np.abs(v - sm)
    win = int(fps * 0.5)
    wins = sorted(((float(rough[s:s + win].sum()), s / fps) for s in range(0, max(1, len(v) - win), max(1, win // 2))), reverse=True)[:5]
    res = {'file': os.path.relpath(mp4, ROOT), 'fps': info['fps'], 'size': [info['w'], info['h']], 'dur': info['dur'], 'pairs': len(v),
           'v_mean': round(float(v.mean()), 3), 'v_max': round(vmax, 3), 'roughness_total': round(float(rough.sum()), 2),
           'roughness_per_s': round(float(rough.sum()) / max(info['dur'], 1e-6), 3),
           'issues': issues, 'worst_windows_0_5s': [{'t': round(t, 2), 'rough': round(r, 2)} for r, t in wins], 'v': [round(x, 3) for x in v]}
    return res


def plot(res, png):
    v = np.array(res['v']); fps = res['fps']; Wp, Hp = 1400, 360
    im = Image.new('RGB', (Wp, Hp), 'white'); g = ImageDraw.Draw(im)
    mx = max(1e-6, v.max())
    pts = [(20 + i * (Wp - 40) / max(1, len(v) - 1), Hp - 30 - (x / mx) * (Hp - 60)) for i, x in enumerate(v)]
    for s in range(int(res['dur']) + 1):
        x = 20 + s * fps * (Wp - 40) / max(1, len(v) - 1); g.line([(x, 20), (x, Hp - 30)], fill='#ddd'); g.text((x + 2, Hp - 25), f'{s}s', fill='#555')
    g.line(pts, fill='#1d1714', width=2)
    for it in res['issues']:
        x = 20 + it['t'] * fps * (Wp - 40) / max(1, len(v) - 1); g.ellipse([x - 4, 12, x + 4, 20], fill='#c8412b')
    g.text((24, 2), f"скорость изменения кадра · {res['file']} · неровность {res['roughness_per_s']}/с · мест: {len(res['issues'])}", fill='#000')
    im.save(png)


def sheet(mp4, n, out_jpg, dur):
    tiles = []
    for i in range(n):
        t = (i + 0.5) * dur / n
        r = subprocess.run([FF, '-v', 'error', '-ss', f'{t:.3f}', '-i', mp4, '-frames:v', '1', '-vf', 'scale=216:384:flags=area', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                           capture_output=True, check=True)
        im = Image.frombytes('RGB', (216, 384), r.stdout[:216 * 384 * 3]); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 52, 18], fill='black'); d.text((4, 3), f'{t:.2f}s', fill='white'); tiles.append(im)
    cols = 6; rows = (n + cols - 1) // cols
    sh = Image.new('RGB', (cols * 216 + (cols - 1) * 6, rows * 384 + (rows - 1) * 6), 'white')
    for i, im in enumerate(tiles): sh.paste(im, ((i % cols) * 222, (i // cols) * 390))
    sh.save(out_jpg, quality=86)


def main():
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(2)
    mp4 = os.path.abspath(a[0])
    out = os.path.join(ROOT, a[a.index('--out') + 1]) if '--out' in a else os.path.dirname(mp4)
    os.makedirs(out, exist_ok=True)
    name = os.path.splitext(os.path.basename(mp4))[0]
    res = ruler(mp4)
    json.dump(res, open(os.path.join(out, f'{name}-ruler.json'), 'w'), ensure_ascii=False, indent=1)
    plot(res, os.path.join(out, f'{name}-ruler.png'))
    if '--sheet' in a: sheet(mp4, int(a[a.index('--sheet') + 1]), os.path.join(out, f'{name}-sheet12.jpg'), res['dur'])
    print(f"{res['file']}: {res['size'][0]}×{res['size'][1]} @{res['fps']:.2f} к/с, {res['dur']:.2f} с; неровность {res['roughness_per_s']}/с; мест {len(res['issues'])}")
    by = {}
    for it in res['issues']: by.setdefault(it['kind'], []).append(it['t'])
    for k, ts in by.items(): print(f'  {k}: {len(ts)} — {", ".join(str(t) for t in ts[:12])}{" …" if len(ts) > 12 else ""}')
    print('  худшие окна 0,5 с:', ', '.join(f"{w['t']}s ({w['rough']})" for w in res['worst_windows_0_5s']))


if __name__ == '__main__':
    main()
