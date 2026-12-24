#!/usr/bin/env python3
"""Размах движения ролика Veo + лист кадров перед приёмом в станок (заход nik-flow-2412; лист «вход | 5 кадров» — tools/veo_sheet.py).

  python3 tools/veo_motion.py <ролик.mp4> [<вход.png>] [--out report/.../sheet_<имя>.jpg] [--n 10]

Лист: вход | n кадров ролика равномерно по времени. Печатает строку JSON:
  in0  — средняя разница кадр 0 ↔ вход (0–255; у принятых роликов Veo 4–11 — сжатие и дрожь штриха; десятки — не тот кадр);
  inL  — то же для последнего кадра (петля);
  move — доля точек, где за ролик что-то двигалось (max |кадр − кадр 0| > 24);
  amp  — средний размах движения в этих точках (0–255) — «движение видно или едва видно»;
  edge — доля движения в полосе 4 % у каждого края (top/bottom/left/right) — подсказка до stanok actor;
  loop — best_t: кадр после 4 с, ближе всех к кадру 0 → `stanok actor … --mode loop --seg 0,<best_t>`, если станок пишет
         «герой ушёл и не вернулся» (у Veo последний кадр часто в другой позе: кошка ночь 24.12 — last 1,3 % точек, 7,67 с — 0,26 %).
Ничего не рисует и не меняет: только читает ролик и пишет картинку листа.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
FF = str(ROOT / '_bin' / 'ffmpeg') if (ROOT / '_bin' / 'ffmpeg').is_file() else 'ffmpeg'


def frames(mp4, w=384):
    """Все кадры ролика, уменьшенные до ширины w (RGB uint8)."""
    p = subprocess.run([FF, '-v', 'error', '-i', str(mp4), '-vf', 'scale=%d:-2,format=rgb24' % w, '-f', 'rawvideo', '-'],
                       capture_output=True, check=True)
    probe = subprocess.run([FF, '-v', 'error', '-i', str(mp4), '-vf', 'scale=%d:-2' % w, '-frames:v', '1', '-f', 'image2pipe',
                            '-vcodec', 'png', '-'], capture_output=True, check=True)
    import io
    h = Image.open(io.BytesIO(probe.stdout)).size[1]
    a = np.frombuffer(p.stdout, np.uint8)
    return a.reshape(-1, h, w, 3)


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    mp4 = Path(argv[0])
    inp = Path(argv[1]) if len(argv) > 1 and not argv[1].startswith('--') else None
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
    n = int(opt.get('n', 10))
    out = Path(opt.get('out', ROOT / 'report' / 'veo-sheets' / ('sheet_%s.jpg' % mp4.stem)))
    F = frames(mp4)
    T, H, W, _ = F.shape
    f = F.astype(np.int16)
    res = {'file': str(mp4), 'frames': int(T)}
    tiles = []
    if inp and inp.is_file():
        im = np.asarray(Image.open(inp).convert('RGB').resize((W, H), Image.LANCZOS)).astype(np.int16)
        res['in0'] = round(float(np.abs(f[0] - im).mean()), 2)
        res['inL'] = round(float(np.abs(f[-1] - im).mean()), 2)
        tiles.append(('вход', im.astype(np.uint8)))
    d = np.abs(f - f[0]).max(axis=3)                     # T×H×W, отличие от кадра 0
    mx = d.max(axis=0)
    mv = mx > 24
    res['move'] = round(float(mv.mean()), 3)
    res['amp'] = round(float(mx[mv].mean()), 1) if mv.any() else 0.0
    b = max(2, int(round(0.04 * min(H, W))))
    tot = max(1, int(mv.sum()))
    res['edge'] = {k: round(float(s.sum()) / tot, 3) for k, s in
                   (('top', mv[:b]), ('bottom', mv[-b:]), ('left', mv[:, :b]), ('right', mv[:, -b:]))}
    # где петля закрывается лучше всего: кадр после 4 с, ближе всех к кадру 0 (для stanok actor --seg 0,<время>)
    g = f.mean(axis=3)
    dd = np.array([float((np.abs(g[k] - g[0]) > 22).mean()) for k in range(T)])   # доля точек, отличных от кадра 0
    k0 = min(T - 1, 96)
    kb = k0 + int(np.argmin(dd[k0:]))
    res['loop'] = {'best_t': round(kb / 24.0, 2), 'best_off': round(float(dd[kb]), 4), 'last_off': round(float(dd[-1]), 4)}
    for i in np.linspace(0, T - 1, n).round().astype(int):
        tiles.append(('%.1f с' % (i / 24.0), F[i]))
    cols = 4 if len(tiles) > 8 else len(tiles)
    rows = (len(tiles) + cols - 1) // cols
    S = Image.new('RGB', (cols * W, rows * (H + 16)), 'white')
    dr = ImageDraw.Draw(S)
    for k, (lab, a) in enumerate(tiles):
        x, y = (k % cols) * W, (k // cols) * (H + 16)
        S.paste(Image.fromarray(a), (x, y))
        dr.text((x + 4, y + H + 2), lab, fill='black')
    out.parent.mkdir(parents=True, exist_ok=True)
    S.save(out, quality=85)
    res['sheet'] = str(out)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
