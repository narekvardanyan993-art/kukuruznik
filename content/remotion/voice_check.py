#!/usr/bin/env python3
"""R18 «голос не звучит сам с собой» (18.11, отзыв Нарека на lenin-story-02: «два голоса одновременно»).

python3 content/remotion/voice_check.py <звук ролика.wav> <дорожка голоса.wav> [echo_r] [echo_lag_s]
Дорожка голоса — голос, уже поставленный на шкалу ролика (сборщик пишет .props/<имя>-vostem.wav).
Каждый кусок голоса 0,5 с ищется корреляцией по всему звуку ролика:
  - главное место должно быть там же, где кусок стоит на шкале (иначе — «сдвинут»);
  - второе место дальше echo_lag от главного с r ≥ echo_r = тот же голос звучит ещё раз (дубль, эхо, повтор файла).
Соседние вершины ±40 мс — периоды основного тона того же звука, поэтому echo_lag по умолчанию 0,06 с.
Печатает JSON: {"chunks": N, "echo": [{t, at, r}], "shifted": [{t, at, r}], "max_second": r}.
Нужны numpy и ffmpeg в PATH (tools/build_video.py ставит _bin).
"""
import json, subprocess, sys
import numpy as np

SR = 16000
SHIFT_R = 0.5      # «сдвинут» — только если кусок уверенно найден в другом месте


def load(f):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def main():
    mix, stem = load(sys.argv[1]), load(sys.argv[2])
    echo_r = float(sys.argv[3]) if len(sys.argv) > 3 else 0.6
    echo_lag = float(sys.argv[4]) if len(sys.argv) > 4 else 0.06
    W = SR // 2
    L = len(mix)
    N = 1 << int(np.ceil(np.log2(L + W)))
    FM = np.fft.rfft(mix, N)
    c2 = np.concatenate([[0.0], np.cumsum(mix * mix)])
    energy = np.sqrt(np.maximum(c2[W:] - c2[:-W], 1e-12))          # энергия окна W с каждого сдвига
    rms = [np.sqrt((stem[i:i + W] ** 2).mean()) for i in range(0, len(stem) - W, W)]
    thr = 0.1 * max(rms) if rms else 0
    out = {'chunks': 0, 'echo': [], 'shifted': [], 'max_second': 0.0}
    for j, i in enumerate(range(0, len(stem) - W, W)):
        if rms[j] < thr or rms[j] < 1e-4:
            continue
        seg = stem[i:i + W] - stem[i:i + W].mean()
        n = np.linalg.norm(seg)
        if n < 1e-6:
            continue
        c = np.fft.irfft(FM * np.conj(np.fft.rfft(seg, N)), N)[:L - W + 1]
        r = c / (energy[:L - W + 1] * n)
        k = int(np.argmax(r))
        out['chunks'] += 1
        t = i / SR
        # 26.11 (r7): у голоса теперь живые паузы — кусок «хвост слова + пауза» под музыкой нигде уверенно не находится
        # (r 0,32 на случайном месте). Это «не найдено», а не «сдвинут»: сдвиг — только при уверенном совпадении в другом месте.
        # Место голоса целиком меряет voice_natural.py (сдвиг ≤ 25 мс, найдено ≥ 85 % кусков).
        if abs(k / SR - t) > 0.02 and r[k] >= SHIFT_R:
            out['shifted'].append({'t': round(t, 3), 'at': round(k / SR, 3), 'r': round(float(r[k]), 3)})
        r2 = r.copy()
        lo, hi = max(0, k - int(echo_lag * SR)), k + int(echo_lag * SR) + 1
        r2[lo:hi] = -1
        k2 = int(np.argmax(r2))
        out['max_second'] = max(out['max_second'], round(float(r2[k2]), 3))
        if r2[k2] >= echo_r:
            out['echo'].append({'t': round(t, 3), 'at': round(k2 / SR, 3), 'r': round(float(r2[k2]), 3)})
    print(json.dumps(out))


if __name__ == '__main__':
    try:
        main()
    except Exception as ex:   # сборщик покажет это как красный R18, а не молча пропустит
        print(json.dumps({'error': f'{type(ex).__name__}: {ex}'}))
