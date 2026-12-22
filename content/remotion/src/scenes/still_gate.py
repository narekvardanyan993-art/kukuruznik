#!/usr/bin/env python3
"""Монтажёр A-СТ3.2 (Duet A, 19.12): ГЕЙТ «НЕТ СЦЕНЫ БЕЗ ДВИЖЕНИЯ > 0,5 с» и «УДАР С КАДРА 0» — по готовому mp4.
Правки Gemini-зрителя 19.12 23:15, п. 1 и 2. Смотрит картинку, не доску: ловит и застывшую сцену, и застывший переход.

  python3 -I content/remotion/src/scenes/still_gate.py ролик.mp4 [--json]

Кадры 60 к/с → серый 135×240. Движение кадра = средний |разность| с кадром 2 назад (1/30 с: рисованное идёт на двойках),
делённый на долю «содержимого» кадра (пиксели, отличные от бумаги > 12; не меньше 1 %) — наезд на одно слово на пустом
листе тоже движение, а глазом его видно не меньше, чем наезд на фото.
  М1 (красный): окно 0,5 с, где ВСЕ кадры ниже порога still (по умолчанию 1,0) — сцена стоит.
  Сверка 19.12: A-ST3.1 (6,5 у Gemini, «статично 00:00–02», «зависает 00:08–10») — 11 окон, в т. ч. 0,17–2,03 и 10,20–10,83.
  М2 (красный): к 0,10 с картинка почти не сдвинулась (сумма движения кадров 1…6 < hit, по умолчанию 10; A-ST3.1 — 7,5) — нет удара.
  М3 (жёлтый): чёрный кадр (средняя яркость < 24) — провал в чёрное.
Код 1 — есть красное.
"""
import json
import subprocess
import sys

import numpy as np

W, H = 135, 240


def frames(mp4):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', f'fps=60,scale={W}:{H},format=gray', '-f', 'rawvideo', '-'],
                       capture_output=True, check=True)
    a = np.frombuffer(p.stdout, np.uint8)
    return a.reshape(-1, H, W).astype(np.float32)


def check(mp4, still=1.0, hit=10.0, win=0.5, fps=60):
    f = frames(mp4)
    d = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))        # d[i] — движение кадра i+1 (для удара с кадра 0)
    med = np.median(f, axis=(1, 2))
    cf = (np.abs(f - med[:, None, None]) > 12).mean(axis=(1, 2))
    m = np.abs(f[2:] - f[:-2]).mean(axis=(1, 2)) / np.maximum(0.01, cf[2:])   # m[i] — движение кадра i+2
    n = int(round(win * fps))
    red, yel, spans = [], [], []
    run = 0
    for i, v in enumerate(m):
        run = run + 1 if v < still else 0
        if run == n:
            spans.append([i + 2 - n, i + 2])
        elif run > n:
            spans[-1][1] = i + 2
    for a, b in spans:
        red.append(f'М1 стоит {(b - a) / fps:.2f} с: {a / fps:.2f}–{b / fps:.2f}')
    s0 = float(d[:6].sum())
    if s0 < hit:
        red.append(f'М2 нет удара с кадра 0: движение к 0,10 с = {s0:.2f} < {hit}')
    dark = np.where(f.mean(axis=(1, 2)) < 24)[0]
    if len(dark):
        yel.append(f'М3 чёрных кадров {len(dark)} (первый {dark[0] / fps:.2f} с)')
    return {'mp4': mp4, 'frames': int(len(f)), 'hit0': round(s0, 2), 'min_motion': round(float(m.min()), 3),
            'still_spans': [[round(a / fps, 2), round(b / fps, 2)] for a, b in spans], 'red': red, 'yellow': yel}


if __name__ == '__main__':
    r = check(sys.argv[1])
    if '--json' in sys.argv:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        for x in r['red']:
            print('КРАСНЫЙ', x)
        for x in r['yellow']:
            print('ЖЁЛТЫЙ', x)
        print(f"{r['mp4']}: кадров {r['frames']}, удар к 0,10 с {r['hit0']}, мин. движение {r['min_motion']}; красных {len(r['red'])}")
    sys.exit(1 if r['red'] else 0)
