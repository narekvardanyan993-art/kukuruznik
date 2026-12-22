#!/usr/bin/env python3
"""A-СТ4 (Duet A, 20.12): «линейка» по mp4 — где наш ролик, где рилсы Нарека (narek-1, narek-2).
Нарек 20.12 01:20: «анимации как будто 5 к/с, ноль плавности», «слабые и медленные». Меряем то, что видит глаз:
  real_fps  — сколько кадров в секунду реально несут движение (на двойках при 60 к/с ≈ 12, плавно ≈ 60)
  freeze    — доля окон 0,25 с со ступеньками (движение сосредоточено в < половине кадров)
  speed     — скорость движения, px/с в масштабе ширины 1080 (оптический поток), медиана и p90 по движущимся кадрам
  fast      — средняя длина «быстрого» куска (p90 потока > 1500 px/с) — это входы и переходы, с
  shot      — средняя длина плана между склейками, с
Гейт (smooth): real_fps ≥ 40 при 60 к/с (≥ 24 при 30) и freeze ≤ 0,15 (окон со ступеньками) — иначе КРАСНЫЙ (код 1 с --gate).
  python3 -I ruler_a.py ours.mp4 [ref1.mp4 …] [--gate] [--json out.json]
"""
import sys, json
import numpy as np, cv2

def measure(path):
    cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    prev = None; diffs = []; fine = []; flows = []; hist_prev = None; cuts = []; n = 0; prevF = None
    while True:
        ok, fr = cap.read()
        if not ok: break
        h, w = fr.shape[:2]; sc = 270 / w
        g = cv2.cvtColor(cv2.resize(fr, (270, int(h * sc))), cv2.COLOR_BGR2GRAY)
        gF = cv2.cvtColor(cv2.resize(fr, (540, int(h * 540 / w)), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prevF is not None: fine.append(float(np.mean(np.abs(gF - prevF))))
        prevF = gF
        hist = cv2.calcHist([g], [0], None, [32], [0, 256]); hist = hist / hist.sum()
        if prev is not None:
            d = float(np.mean(np.abs(g.astype(np.int16) - prev.astype(np.int16))))
            diffs.append(d)
            fl = cv2.calcOpticalFlowFarneback(prev, g, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            mag = np.hypot(fl[..., 0], fl[..., 1]) * (1080 / 270) * fps   # px/с в масштабе 1080
            moving = mag[mag > 30]
            flows.append(float(np.percentile(moving, 90)) if moving.size > 50 else 0.0)
            if float(cv2.compareHist(hist_prev, hist, cv2.HISTCMP_BHATTACHARYYA)) > 0.35: cuts.append(n)
        prev = g; hist_prev = hist; n += 1
    diffs = np.array(diffs); flows = np.array(flows); dur = n / fps
    # «движение» — окно 0,25 с, где суммарно что-то меняется
    win = max(2, int(round(fps * 0.25)))
    act = np.convolve(diffs > 0.15, np.ones(win), 'same') >= win * 0.3
    # «ступеньки»: в каждом окне 0,25 с с движением — доля участия кадров PR = (Σd)² / (N·Σd²):
    # плавно (каждый кадр меняется) → 1; «на двойках» при 60 к/с (1 кадр из 5) → 0,2. real_fps = fps × медиана PR.
    fine = np.array(fine); prs = []
    for i in range(0, len(fine) - win, max(1, win // 2)):
        seg = fine[i:i + win]
        if seg.sum() < 0.6: continue   # почти ничего не движется — не меряем
        prs.append(float(seg.sum() ** 2 / (len(seg) * (seg ** 2).sum())))
    pr = float(np.median(prs)) if prs else 1.0
    frozen = float(np.mean(np.array(prs) < 0.5)) if prs else 0.0   # доля окон со ступеньками
    real_fps = fps * pr
    mv = flows[flows > 60]
    fast = flows > 1500; runs = []; r = 0
    for f in fast:
        if f: r += 1
        elif r: runs.append(r); r = 0
    if r: runs.append(r)
    runs = [x for x in runs if x >= 2]
    shots = np.diff([0] + cuts + [n]) / fps
    return {
        'file': path.split('/')[-1], 'fps': round(fps, 2), 'dur': round(dur, 2),
        'real_fps': round(real_fps, 1), 'freeze': round(frozen, 3),
        'speed_med': int(np.median(mv)) if mv.size else 0, 'speed_p90': int(np.percentile(mv, 90)) if mv.size else 0,
        'fast_len': round(float(np.mean(runs)) / fps, 2) if runs else 0.0, 'fast_per_10s': round(len(runs) / dur * 10, 1),
        'cuts': len(cuts), 'shot': round(float(np.mean(shots)), 2) if len(shots) else dur,
        'still_share': round(float(np.mean(flows < 60)), 3),
    }

def gate(m):
    need = 40 if m['fps'] >= 50 else 24
    red = []
    if m['real_fps'] < need: red.append(f"real_fps {m['real_fps']} < {need}")
    if m['freeze'] > 0.15: red.append(f"freeze {m['freeze']} > 0,15")
    return red

if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    out = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    if out in a: a.remove(out)
    rows = [measure(p) for p in a]
    keys = ['fps', 'dur', 'real_fps', 'freeze', 'speed_med', 'speed_p90', 'fast_len', 'fast_per_10s', 'cuts', 'shot', 'still_share']
    print('file'.ljust(34) + ''.join(k.rjust(13) for k in keys))
    for r in rows: print(r['file'][:33].ljust(34) + ''.join(str(r[k]).rjust(13) for k in keys))
    if out: json.dump(rows, open(out, 'w'), ensure_ascii=False, indent=1)
    if '--gate' in sys.argv:
        red = gate(rows[0])
        print('КРАСНЫЙ: ' + '; '.join(red) if red else 'гейт плавности: ЗЕЛЁНЫЙ')
        sys.exit(1 if red else 0)
