#!/usr/bin/env python3
"""Голос в итоговом миксе — каким его записал генератор (26.11, r6: «голос местами ускоряется», «девиз звучит два раза»).

python3 content/remotion/voice_natural.py <ролик.mp4|микс.wav> <исходный голос.mp3> <at> <from> [words.json] [dur]
  at    — с какой секунды ролика стоит голос (vo.at), from — с какой секунды файла он взят (обрезка головы).
  words.json — content/vo/<имя>-words.json (слова с секундами файла; от vo_eleven.py), если есть.
Печатает JSON {"tempo", "drift_max", "chunks", "repeats", "cut", "outside", "errors": [...]}. errors пусто — зелёное.

Три проверки:
  1 ТЕМП = 1,0: куски исходного голоса (0,5 с) ищутся корреляцией в миксе рядом с ожидаемым местом
    (at + t − from). Наклон «место в миксе ↔ место в файле» = темп; разброс = вырезанные паузы. Темп ≠ 1,000 ± 0,004
    или сдвиг куска > 25 мс — голос ускорен или резан (atempo, вырезанные паузы).
  2 КАЖДАЯ ФРАЗА — ОДИН РАЗ: речь голоса делится на куски по паузам; каждый кусок сравнивается по звучанию
    (MFCC + DTW по звуку МИКСА) с каждым другим. Два куска одинаково звучат (расстояние < REPEAT) = одни и те же
    слова прозвучали дважды (дубль генератора, хвост файла). Если в сценарии эти слова и правда стоят дважды
    (words.json показывает одинаковые слова в обоих кусках на разных местах текста) — не ошибка.
  3 НЕ ОБРЕЗАНО: речь голоса кончается не позже чем за TAIL до конца ролика и начинается не раньше 0.
  + речь вне слов сценария (words.json): кусок речи > 0,35 с, на который не приходится ни одно слово, — лишняя речь.
Нужны numpy и ffmpeg в PATH.
"""
import json, os, subprocess, sys
import numpy as np

SR = 16000
TEMPO_TOL = 0.004      # 1,000 ± 0,4 %
DRIFT_MAX = 0.025      # с: сдвиг куска относительно прямой
REPEAT = 1.10          # расстояние DTW: повтор тех же слов 0,7–0,8; разные слова ≥ 1,5 (замер на дублях g-r6 25.11)
MIN_CHUNK = 0.45       # с: короче — не сравниваем (одно короткое слово похоже на многое)
TAIL = 0.25            # с: запас после последнего слова до конца ролика
FOUND_MIN = 0.85       # доля громких кусков голоса, найденных в миксе на своём месте
_BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '_bin', 'ffmpeg')
FFMPEG = os.environ.get('FFMPEG') or (_BIN if os.path.exists(_BIN) else 'ffmpeg')


def load(f, sr=SR):
    raw = subprocess.run([FFMPEG, '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def speech_chunks(x, sr=SR, thr_db=-35.0, min_sil=0.12):
    """Куски речи [(a, b)] с: тишина — 20-мс окна ниже thr_db от пика дольше min_sil."""
    hop = int(0.01 * sr)
    n = len(x) // hop
    if n == 0:
        return []
    e = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(e / (e.max() + 1e-12))
    on = db > thr_db
    out, i = [], 0
    while i < n:
        if on[i]:
            j = i
            while j < n:
                if not on[j]:
                    k = j
                    while k < n and not on[k]:
                        k += 1
                    if (k - j) * 0.01 >= min_sil or k >= n:
                        break
                    j = k
                else:
                    j += 1
            out.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    return [(a, b) for a, b in out if b - a >= 0.06]


def mfcc(x, sr=SR, n=13):
    from numpy.fft import rfft
    hop, win, nfft = int(0.01 * sr), int(0.025 * sr), 512
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    fr = np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win)
    spec = np.abs(rfft(fr, nfft)) ** 2
    hz2m = lambda h: 2595 * np.log10(1 + h / 700)
    m2hz = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = m2hz(np.linspace(hz2m(80), hz2m(min(7600, sr / 2 - 1)), 28))
    bins = np.floor((nfft + 1) * pts / sr).astype(int)
    fb = np.zeros((26, nfft // 2 + 1))
    for i in range(26):
        a, b, c = bins[i], bins[i + 1], bins[i + 2]
        fb[i, a:b] = (np.arange(a, b) - a) / max(1, b - a)
        fb[i, b:c] = (c - np.arange(b, c)) / max(1, c - b)
    e = np.log(spec @ fb.T + 1e-10)
    k = np.arange(26)
    dct = np.cos(np.pi / 26 * (k[None, :] + 0.5) * np.arange(n)[:, None])     # DCT-II без нормировки — для сравнения хватает
    m = (e @ dct.T)[:, 1:n]
    return (m - m.mean(0)) / (m.std(0) + 1e-6)


def dtw(a, b):
    """Средняя цена пути DTW (евклид MFCC) — 0 у одинаковых, ~2,3 у разных слов."""
    C = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    n, m = C.shape
    D = np.full((n + 1, m + 1), np.inf)
    D[0, 0] = 0.0
    for i in range(1, n + 1):
        prev, row, c = D[i - 1], D[i], C[i - 1]
        best = np.minimum(prev[1:], prev[:-1]) + c          # сверху и по диагонали
        for j in range(1, m + 1):                            # слева — по порядку
            v = best[j - 1]
            w = row[j - 1] + c[j - 1]
            row[j] = v if v < w else w
    return D[n, m] / (n + m)


def tempo_check(mix, voice, at, frm, dur_voice):
    """Куски исходного голоса 0,5 с → место в миксе (±0,35 с от ожидаемого). → (tempo, drift_max, точки)."""
    W = SR // 2
    pts, voiced = [], 0
    rms_all = np.sqrt(np.mean(voice ** 2) + 1e-12)
    t = frm
    while t + 0.5 <= frm + dur_voice:
        i = int(t * SR)
        seg = voice[i:i + W]
        if np.sqrt(np.mean(seg ** 2)) > 0.5 * rms_all:
            seg = seg - seg.mean()
            exp = at + (t - frm)
            lo = max(0, int((exp - 0.35) * SR))
            hi = int((exp + 0.35) * SR) + W
            if exp + 0.5 <= len(mix) / SR:
                voiced += 1
            if hi <= len(mix):
                ref = mix[lo:hi]
                c = np.correlate(ref, seg, mode='valid')
                c2 = np.concatenate([[0.0], np.cumsum(ref * ref)])
                en = np.sqrt(np.maximum(c2[W:] - c2[:-W], 1e-12))[:len(c)]
                r = c / (en * (np.linalg.norm(seg) + 1e-12))
                k = int(np.argmax(r))
                if r[k] > 0.5:
                    pts.append((t, (lo + k) / SR, float(r[k])))
        t += 0.25
    if len(pts) < 4:
        return None, None, pts, voiced
    x = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    A = np.vstack([x, np.ones_like(x)]).T
    slope, icpt = np.linalg.lstsq(A, y, rcond=None)[0]
    # темп = 1 / наклон (наклон 0,9 — голос сжат, т. е. ускорен на 11 %)
    drift = np.abs(y - (x - frm + at))                        # сдвиг от места при темпе 1,000
    return 1.0 / slope, float(drift.max()), pts, voiced


def words_of(path, frm, at):
    """words.json → [(слово, начало в ролике, конец в ролике, номер слова в тексте)]."""
    if not path or not os.path.exists(path):
        return None
    J = json.load(open(path, encoding='utf-8'))
    out = []
    if J.get('words'):
        for k, w in enumerate(J['words']):
            s = float(w['start'])
            e = float(w.get('end', s + 0.3))
            out.append((w['w'], at + s - frm, at + e - frm, k))
    else:
        al = J.get('alignment') or J.get('normalized_alignment')
        if al:
            ch, st, en = al['characters'], al['character_start_times_seconds'], al['character_end_times_seconds']
            cur, a, k = '', None, 0
            for c, s, e in zip(ch, st, en):
                if c.isspace():
                    if cur:
                        out.append((cur, at + a - frm, at + b - frm, k)); k += 1
                    cur, a = '', None
                else:
                    if a is None:
                        a = s
                    cur += c
                    b = e
            if cur:
                out.append((cur, at + a - frm, at + b - frm, k))
    return out


def norm(w):
    import re
    return re.sub(r"[\*«»\"“”՝,։.!?՞՛:;()\-–—…]", '', w.lower())


def main(argv):
    mixf, vf, at, frm = argv[0], argv[1], float(argv[2]), float(argv[3])
    wf = argv[4] if len(argv) > 4 and argv[4] not in ('', '-') else None
    mix, voice = load(mixf), load(vf)
    dur = float(argv[5]) if len(argv) > 5 else len(mix) / SR
    res = {'errors': []}
    E = res['errors']
    # речь голоса — по исходному файлу (на шкале ролика)
    ch = [(a - frm + at, b - frm + at) for a, b in speech_chunks(voice) if b > frm]
    ch = [(max(a, at), b) for a, b in ch]
    res['speech'] = [[round(a, 3), round(b, 3)] for a, b in ch]
    # 1 темп
    vd = len(voice) / SR - frm
    tempo, drift, pts, res['_voiced'] = tempo_check(mix, voice, at, frm, vd)
    res['tempo'] = None if tempo is None else round(tempo, 4)
    res['drift_max'] = None if drift is None else round(drift, 3)
    res['tempo_points'] = len(pts)
    if tempo is None:
        E.append('темп голоса: исходный голос не найден в миксе (кусков с совпадением < 4) — в ролике не тот файл или он переделан (ускорен, резан)')
    else:
        if abs(tempo - 1.0) > TEMPO_TOL:
            E.append(f'темп голоса ×{tempo:.3f} ≠ 1,000 — голос ускорен/замедлен; голос всегда в своей скорости, планы подстраиваются под него')
        if drift > DRIFT_MAX:
            bad = max(pts, key=lambda p: abs(p[1] - (p[0] - frm + at)))
            E.append(f'голос резан или сдвинут: кусок файла {bad[0]:.2f} с стоит в ролике на {bad[1]:.2f} с, а должен на {bad[0] - frm + at:.2f} с '
                     f'(сдвиг {abs(bad[1] - (bad[0] - frm + at)) * 1000:.0f} мс > {DRIFT_MAX * 1000:.0f}) — паузы вырезаны; голос ставится целиком, как записан')
    # 3 не обрезано
    if ch:
        if ch[-1][1] > dur - TAIL + 1e-3:
            E.append(f'голос обрезан в конце: речь до {ch[-1][1]:.2f} с, ролик {dur:.2f} с (нужно ≥ {TAIL} с тишины после последнего слова) — удлинить последний план')
        if ch[0][0] < 0:
            E.append('голос начинается до 0 с — первое слово обрезано')
    # слова сценария
    W = words_of(wf, frm, at)
    res['words'] = None if W is None else len(W)
    # покрытие: в миксе звучит именно этот голос — большинство его кусков найдено на своих местах
    voiced = res.pop('_voiced', None)
    if tempo is not None and voiced:
        cov = len(pts) / voiced
        res['found_share'] = round(cov, 3)
        if cov < FOUND_MIN:
            E.append(f'голос в миксе найден только на {cov * 100:.0f} % кусков (< {FOUND_MIN * 100:.0f} %) — в ролике другой файл, голос переделан или утонул под музыкой')
    # 2 повторы — по чистому голосу (в миксе он тот же: темп, сдвиг и покрытие выше), на шкале ролика
    vt = lambda t: t - at + frm
    M = [(a, b, mfcc(voice[int(vt(a) * SR):int(vt(b) * SR)])) for a, b in ch if b - a >= MIN_CHUNK]
    reps = []
    for i in range(len(M)):
        for j in range(i + 1, len(M)):
            la, lb = M[i][1] - M[i][0], M[j][1] - M[j][0]
            if max(la, lb) / min(la, lb) > 1.6:
                continue
            d = dtw(M[i][2], M[j][2])
            if d < REPEAT:
                reps.append({'a': [round(M[i][0], 2), round(M[i][1], 2)], 'b': [round(M[j][0], 2), round(M[j][1], 2)], 'dist': round(float(d), 3)})
    res['chunks'] = len(M)
    ok_reps = []
    for r in reps:
        txt = None
        if W:
            wa = [w for w in W if w[1] < r['a'][1] - 0.02 and w[2] > r['a'][0] + 0.02]
            wb = [w for w in W if w[1] < r['b'][1] - 0.02 and w[2] > r['b'][0] + 0.02]
            na, nb = [norm(w[0]) for w in wa], [norm(w[0]) for w in wb]
            r['words_a'], r['words_b'] = ' '.join(na), ' '.join(nb)
            # слова сценария и правда повторяются (разные места текста, те же слова) — не ошибка
            if na and nb and set(na) & set(nb) and not ({w[3] for w in wa} & {w[3] for w in wb}):
                ok_reps.append(r)
                continue
        E.append(f'одни и те же слова звучат дважды: {r["a"][0]:.2f}–{r["a"][1]:.2f} с и {r["b"][0]:.2f}–{r["b"][1]:.2f} с '
                 f'(звучание совпадает, расстояние {r["dist"]:.2f} < {REPEAT})' + (f' — «{r.get("words_a")}» / «{r.get("words_b")}»' if W else '')
                 + ' — дубль голоса повторил фразу: переозвучить')
    res['repeats'] = reps
    res['repeats_in_script'] = ok_reps
    # речь вне слов сценария
    if W:
        out = []
        for a, b in ch:
            cov = sum(max(0.0, min(b, w[2]) - max(a, w[1])) for w in W)
            if b - a > 0.35 and cov < 0.25 * (b - a):
                out.append([round(a, 2), round(b, 2)])
                E.append(f'лишняя речь {a:.2f}–{b:.2f} с: на неё не приходится ни одно слово текста — генератор сказал лишнее (повтор, хвост); переозвучить')
        res['outside'] = out
        # каждое слово текста звучит (а не выпало)
        lost = [w for w in W if not any(a - 0.05 <= (w[1] + w[2]) / 2 <= b + 0.05 for a, b in ch)]
        if len(lost) > max(1, len(W) // 15):
            E.append(f'слова текста не слышны: {", ".join(w[0] for w in lost[:6])} — голос обрезан или проглочен')
    print(json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except Exception as ex:   # сборщик покажет это как красное, а не молча пропустит
        print(json.dumps({'errors': [f'проверка голоса не запустилась: {type(ex).__name__}: {ex}']}, ensure_ascii=False))
