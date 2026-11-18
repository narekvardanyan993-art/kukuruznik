#!/usr/bin/env python3
"""Замер звуков для R23 «мягкий звук, без свиста» (rhythm.mjs checkSoftSounds).

  python3 content/remotion/sfx_check.py <файл> [<файл> …]  → одна строка JSON {файл: {attack, hiss, loud, peak_db}}

attack — секунд от начала всплеска (последняя точка ниже −20 dB перед пиком) до пика огибающей: свист/whoosh нарастает 0,2–0,5 с, капля и щелчок — < 0,05 с;
hiss   — доля энергии выше 4 кГц (шипение, свист);
loud   — секунд, пока огибающая выше −20 dB от пика (сколько звук «звучит»).
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SR = 44100


def decode(f):
    ff = os.path.join(REPO, "_bin", "ffmpeg")
    ff = ff if os.path.exists(ff) else "ffmpeg"
    raw = subprocess.run([ff, "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def probe(f):
    x = decode(f)
    if x.size < 64:
        return {"attack": 0.0, "hiss": 0.0, "loud": 0.0, "peak_db": -120.0}
    win = int(SR * 0.01)
    n = x.size // win
    env = np.sqrt(np.mean(x[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(env)
    pk = int(np.argmax(db))
    lo = np.where(db[:pk] < db[pk] - 20)[0]          # начало СВОЕГО всплеска у пика (файл может держать несколько щелчков)
    start = int(lo[-1]) + 1 if lo.size else 0
    spec = np.abs(np.fft.rfft(x * np.hanning(x.size))) ** 2
    fr = np.fft.rfftfreq(x.size, 1 / SR)
    hiss = float(spec[fr > 4000].sum() / max(1e-12, spec.sum()))
    return {"attack": round((pk - start) * 0.01, 3), "hiss": round(hiss, 3), "loud": round(float((db >= db[pk] - 20).sum()) * 0.01, 3), "peak_db": round(float(db[pk]), 1)}


def main():
    out = {}
    for f in sys.argv[1:]:
        ab = f if os.path.isabs(f) else os.path.join(REPO, f)
        try:
            out[f] = probe(ab)
        except Exception as e:  # noqa: BLE001
            out[f] = {"error": str(e)[:200]}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
