#!/usr/bin/env python3
"""Аудит «резкости» звуков события (17.12, отзыв Gemini «звук 5/10, местами резкий: кран, двери»; уроки report/lessons-yt/12.md).
Меряет каждый файл content/sfx/*.mp3 и soft/*.mp3: атака (10→90 % пика), центроид, доля энергии выше 4 и 6 кГц.
Резкий = (атака < 20 мс И (выше 4 кГц > 20 % ИЛИ центроид > 2200 Гц)) ИЛИ (атака < 8 мс И центроид > 1400 Гц) — металл/дерево/стекло/цепь,
плюс удары «кран/двери» из sound_system.HARD_HITS (низкий центроид, но мгновенная атака 0–6 мс — это и есть «щелчок», его снимает вход 20–30 мс).
  python3 tools/sfx_audit.py                 — таблица, резкие помечены *
  python3 tools/sfx_audit.py --soften        — для резких без мягкой версии собрать content/sfx/soft/<имя>.mp3 (ffmpeg, без API)
Мягкая версия = sound_system.SOFT_CHAIN (low-pass 4,2 кГц, срез 2,5–6 кГц, вход 20 мс); sound_system.soft_file() подменяет резкий файл ею."""
import subprocess, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sound_system as ss  # noqa: E402

ROOT = ss.ROOT
SR = 48000


def _ff():
    b = ROOT / '_bin' / 'ffmpeg'
    return str(b) if b.is_file() else 'ffmpeg'


def read_mono(path):
    r = subprocess.run([_ff(), '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32)


def measure(path):
    x = read_mono(path)
    if len(x) < 200 or float(np.abs(x).max()) < 1e-5:
        return None
    e = np.abs(x)
    pk = float(e.max())
    att = (int(np.argmax(e >= 0.9 * pk)) - int(np.argmax(e >= 0.1 * pk))) / SR * 1000
    n = min(len(x), SR * 2)
    X = np.abs(np.fft.rfft(x[:n] * np.hanning(n))) ** 2
    fr = np.fft.rfftfreq(n, 1 / SR)
    tot = float(X.sum()) or 1.0
    return {'peak_db': round(20 * np.log10(pk), 1), 'attack_ms': round(att, 1), 'centroid': int((X * fr).sum() / tot),
            'hf4': round(float(X[fr > 4000].sum() / tot), 3), 'hf6': round(float(X[fr > 6000].sum() / tot), 3)}


def harsh(m, name=''):
    if not m:
        return False
    if Path(name).stem in ss.HARD_HITS:
        return True
    return (m['attack_ms'] < 20 and (m['hf4'] > 0.20 or m['centroid'] > 2200)) or (m['attack_ms'] < 8 and m['centroid'] > 1400)


def main():
    soften = '--soften' in sys.argv
    files = sorted((ROOT / 'content/sfx').glob('*.mp3')) + sorted((ROOT / 'content/sfx/soft').glob('*.mp3'))
    rows = []
    for f in files:
        m = measure(f)
        if m:
            rows.append((f, m))
    print(f'{"файл":28} {"пик":>6} {"атака мс":>9} {"центроид":>9} {">4к":>6} {">6к":>6}')
    bad = []
    for f, m in sorted(rows, key=lambda r: -r[1]['hf4']):
        h = harsh(m, f.name) and f.parent.name != 'soft'
        if h:
            bad.append(f)
        print(f'{f.name:28} {m["peak_db"]:6} {m["attack_ms"]:9} {m["centroid"]:9} {m["hf4"]:6} {m["hf6"]:6} {"*" if h else ""}')
    print(f'резких: {len(bad)}')
    if soften:
        out = ROOT / 'content/sfx/soft'
        out.mkdir(exist_ok=True)
        for f in bad:
            dst = out / f.name
            if dst.exists():
                print(f'уже есть: soft/{f.name}')
                continue
            subprocess.run([_ff(), '-y', '-v', 'error', '-i', str(f), '-af', ss.SOFT_CHAIN, '-c:a', 'libmp3lame', '-b:a', '128k', str(dst)], check=True)
            print(f'soft/{f.name}: {measure(dst)}')


if __name__ == '__main__':
    main()
