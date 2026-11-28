#!/usr/bin/env python3
"""Доли музыки и стыки планов «в такт» (28.11, r10).

  python3 content/remotion/beats.py <музыка.mp3>                 → <музыка.mp3>.beats.json (bpm, period, first, beats[])
  python3 content/remotion/beats.py --scene content/scenes/X.json  → стыки планов против долей музыки сцены (с её music.offset)

Темп — автокорреляция огибающей атак (onset) в окне 80–160 BPM; фаза — сдвиг сетки с наибольшей суммой атак.
Формат beats.json — как у content/music/lenin-pulse-116.mp3.beats.json. Стык «в такт» — ближе TOL с к доле.
Выход: 0 — все стыки в такт (или только файл долей), 1 — есть стыки мимо доли, 2 — ошибка.
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SR = 22050
HOP = 256
TOL = 0.08          # стык в такт: ±80 мс от доли (≈ 1/7 доли при 110 BPM)


def decode(f):
    ff = os.path.join(REPO, "_bin", "ffmpeg")
    ff = ff if os.path.exists(ff) else "ffmpeg"
    raw = subprocess.run([ff, "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def onset_env(x):
    n = (x.size - 1024) // HOP
    fr = np.lib.stride_tricks.as_strided(x, shape=(n, 1024), strides=(x.strides[0] * HOP, x.strides[0])) * np.hanning(1024)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)))
    d = np.maximum(0, np.diff(S, axis=0)).sum(axis=1)
    d = d - np.convolve(d, np.ones(16) / 16, mode="same")
    return np.maximum(0, d)


def beats_of(f):
    x = decode(f)
    env = onset_env(x)
    fps = SR / HOP
    ac = np.correlate(env, env, mode="full")[env.size - 1:]
    lags = np.arange(ac.size) / fps
    ok = (lags >= 60 / 160) & (lags <= 60 / 80)
    lag = int(np.argmax(np.where(ok, ac, -np.inf)))
    # уточнить период до долей кадра: парабола по соседям
    a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
    lagf = lag + 0.5 * (a - c) / (a - 2 * b + c + 1e-12)
    period = lagf / fps
    dur = x.size / SR
    best, phase = -1.0, 0.0
    for ph in np.arange(0, period, 0.005):
        idx = np.round((ph + np.arange(0, dur - ph, period)) * fps).astype(int)
        idx = idx[idx < env.size]
        s = env[idx].sum()
        if s > best:
            best, phase = s, ph
    beats = [round(float(t), 3) for t in np.arange(phase, dur, period)]
    idx = np.round(np.array(beats) * fps).astype(int)
    idx = idx[idx < env.size]
    # медианное отклонение атаки от доли (±40 мс вокруг каждой доли)
    devs = []
    for i in idx:
        lo, hi = max(0, i - int(0.04 * fps)), min(env.size, i + int(0.04 * fps) + 1)
        devs.append(abs(int(np.argmax(env[lo:hi])) + lo - i) / fps)
    return {"file": os.path.relpath(f, REPO), "bpm": round(60 / period, 2), "period": round(period, 4), "first": beats[0],
            "dur": round(dur, 2), "median_dev_ms": round(float(np.median(devs)) * 1000, 1), "beats": beats}


def load_beats(f):
    j = f + ".beats.json"
    if os.path.exists(j):
        return json.load(open(j, encoding="utf-8"))
    B = beats_of(f)
    json.dump(B, open(j, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return B


def check_scene(sp):
    S = json.load(open(sp, encoding="utf-8"))
    m = S.get("music") or {}
    f = str(m.get("file") or "")
    if not f:
        print("у сцены нет music.file")
        return 2
    f = os.path.join(REPO, f[5:] if f.startswith("repo:") else f)
    B = load_beats(f)
    off = float(m.get("offset") or 0)
    grid = np.array(B["beats"]) - off           # доли на шкале ролика
    t, bad = 0.0, 0
    print(f"музыка {B['file']}: {B['bpm']} BPM, доля {B['period']} с, offset {off} с")
    for i, p in enumerate(S.get("plans") or []):
        t += float(p.get("dur") or 0)
        if i == len(S["plans"]) - 1:
            break
        d = float(np.min(np.abs(grid - t)))
        ok = d <= TOL
        bad += not ok
        print(f"  стык {i + 1}→{i + 2} на {t:6.2f} с: до доли {d * 1000:4.0f} мс {'в такт' if ok else 'МИМО'}")
    print("все стыки в такт" if not bad else f"мимо доли: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(2)
    if a[0] == "--scene":
        sys.exit(check_scene(a[1]))
    B = load_beats(a[0])
    print(json.dumps({k: v for k, v in B.items() if k != "beats"}, ensure_ascii=False))
