#!/usr/bin/env python3
"""Монтажёр (Duet B, 20.12): ЛИНЕЙКА движения — цифры из рилсов, которые нравятся Нареку (narek-1, narek-2), и сравнение с ними нашего ролика.
Правки Нарека 20.12 01:20, п. 1, 2, 6: Gemini-зритель смотрит ~1 к/с и плавность не видит — её меряет эта линейка.

  python3 tools/studio_ruler.py measure видео.mp4 [--json]             # цифры одного ролика
  python3 tools/studio_ruler.py build narek-1.mp4 narek-2.mp4          # пересобрать эталон content/remotion/src/style/ruler.json
  python3 tools/studio_ruler.py compare наш.mp4 [--json]               # наш ролик против эталона; код 1 — красное

Что меряется (всё в пикселях кадра шириной 1080 и в секундах, поэтому 720×1280 30 к/с и 1080×1920 60 к/с сравнимы):
  smooth   — доля «застывших» кадров внутри движения: картинка движется, а соседний кадр не изменился. Рисованное «на двойках»,
             posterize, ступеньки дают 50–80 %; плавное движение — около 0 %. Это то, что Нарек увидел как «5 к/с».
  speed    — скорость того, что движется (оптический поток: 90-й процентиль модуля по движущимся пикселям) в px/с: медиана и p90 по кадрам.
  move     — доля кадра, которая движется (поток > 2 px/с·кадр), медиана по кадрам с движением: «смело» или «2–3 %».
  bursts   — всплески движения (вход элемента, наезд, сдвиг): длительность, t90 — за сколько пройдено 90 % пути (так глаз видит «вход»),
             и где пик скорости внутри всплеска
             (0 — быстрый старт и мягкая посадка, как пружина/экспонента; 0,5 — симметрично; 1 — медленный старт).
  cuts     — смены плана (scdet): средняя длина плана; transition — сколько длится смена (кадры подряд с большой разницей).
Слово на экране (сколько секунд) этой линейкой не меряется: нужно распознавание текста, его в облаке нет — цифра из разбора рилсов.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULER = os.path.join(REPO, 'content', 'remotion', 'src', 'style', 'ruler.json')
W = 270                      # ширина кадра для замеров (px); скорости пересчитываются в шкалу 1080
SCALE = 1080 / W
EPS_HELD = 0.05              # средняя разница кадров (0–255) ниже — кадр «не изменился» (и ниже 20 % средней разницы вокруг)
MOTION_FLOW = 0.6            # px/кадр в шкале W при 30 к/с (≈ 72 px/с в шкале 1080): медленнее — нет движения


def probe(path):
    p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration',
                        '-of', 'json', path], capture_output=True, text=True)
    j = json.loads(p.stdout)
    s = j['streams'][0]
    a, b = s['r_frame_rate'].split('/')
    return dict(w=s['width'], h=s['height'], fps=float(a) / float(b), dur=float(j['format']['duration']))


def frames(path, w=W):
    info = probe(path)
    h = int(round(info['h'] * w / info['w'] / 2)) * 2
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'scale=%d:%d:flags=area,format=gray' % (w, h), '-f', 'rawvideo', '-'],
                       capture_output=True)
    arr = np.frombuffer(p.stdout, np.uint8)
    n = arr.size // (w * h)
    return info, arr[:n * w * h].reshape(n, h, w)


def cuts(path):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vf', 'scale=270:-2,scdet=threshold=8', '-an', '-f', 'null', '-'],
                       capture_output=True, text=True)
    return [float(x) for x in re.findall(r'lavfi\.scd\.time:\s*([\d.]+)', p.stderr)]


def measure(path):
    import cv2
    info, F = frames(path)
    fps = info['fps']
    n = len(F)
    diff = np.array([np.abs(F[i].astype(np.int16) - F[i - 1]).mean() for i in range(1, n)])
    spd, share = np.zeros(n - 1), np.zeros(n - 1)
    thr = MOTION_FLOW * 30.0 / fps   # порог по скорости (px/с), а не по кадру: 60 к/с и 30 к/с сравнимы
    for i in range(1, n):
        fl = cv2.calcOpticalFlowFarneback(F[i - 1], F[i], None, 0.5, 3, 15, 3, 5, 1.2, 0)
        mag = np.hypot(fl[..., 0], fl[..., 1])
        mv = mag > thr
        share[i - 1] = mv.mean()
        spd[i - 1] = np.percentile(mag[mv], 90) if mv.sum() >= 20 else 0.0   # скорость того, что движется, а не всего кадра
    # кадры с движением по сглаженной скорости: держим окно 5 кадров (застывший кадр внутри движения тоже в окне)
    k = max(3, int(round(fps / 12)) * 2 + 1)
    smooth_spd = np.convolve(spd, np.ones(k) / k, mode='same')
    moving = smooth_spd > thr * 0.5
    ct = cuts(path)
    cut_idx = {int(round(t * fps)) - 1 for t in ct}
    near_cut = np.zeros(n - 1, bool)
    for c in cut_idx:
        near_cut[max(0, c - 1):c + 2] = True
    sel = moving & ~near_cut
    local = np.convolve(diff, np.ones(k) / k, mode='same')
    held = float(((diff < np.maximum(EPS_HELD, 0.2 * local)) & sel).sum() / max(1, sel.sum()))
    # всплески движения
    bursts, i = [], 0
    raw = spd > thr
    while i < n - 1:
        if raw[i] and not near_cut[i]:
            j = i
            while j + 1 < n - 1 and (raw[j + 1] or (j + 2 < n - 1 and raw[j + 2])) and not near_cut[j + 1]:
                j += 1
            L = j - i + 1
            if L >= 3:
                seg = smooth_spd[i:j + 1]
                cum = np.cumsum(spd[i:j + 1])
                t90 = (int(np.searchsorted(cum, 0.9 * cum[-1])) + 1) / fps if cum[-1] > 0 else L / fps
                bursts.append(dict(t=round(i / fps, 2), dur=round(L / fps, 3), t90=round(t90, 3), peak=round(float(np.argmax(seg)) / max(1, L - 1), 2),
                                   vmax=round(float(seg.max()) * SCALE * fps, 0)))
            i = j + 1
        else:
            i += 1
    # длительность смены плана: кадры подряд с разницей выше половины пика вокруг склейки
    trans = []
    for c in sorted(cut_idx):
        if 0 <= c < n - 1:
            pk = diff[c]
            a = c
            while a - 1 >= 0 and diff[a - 1] > pk * 0.35 and c - a < fps:
                a -= 1
            b = c
            while b + 1 < n - 1 and diff[b + 1] > pk * 0.35 and b - c < fps:
                b += 1
            trans.append(round((b - a + 1) / fps, 3))
    sp = spd[sel] * SCALE * fps
    q = lambda a, p: round(float(np.percentile(a, p)), 1) if len(a) else None
    shots = np.diff([0.0] + ct + [info['dur']])
    short = [b for b in bursts if b['dur'] <= 2.0]
    return dict(file=os.path.basename(path), w=info['w'], h=info['h'], fps=round(fps, 3), dur=round(info['dur'], 2),
                smooth=dict(held_in_motion=round(held, 3), motion_frames=int(sel.sum())),
                speed=dict(median=q(sp, 50), p90=q(sp, 90)),
                move=dict(median=round(float(np.median(share[sel])), 3) if sel.any() else None),
                bursts=dict(n=len(bursts), dur_median=round(float(np.median([b['dur'] for b in short])), 3) if short else None,
                            t90_median=round(float(np.median([b['t90'] for b in short])), 3) if short else None,
                            peak_median=round(float(np.median([b['peak'] for b in short])), 2) if short else None,
                            per_sec=round(len(bursts) / info['dur'], 2)),
                cuts=dict(n=len(ct), shot_mean=round(float(shots.mean()), 2), transition_median=round(float(np.median(trans)), 3) if trans else None,
                          transitions=trans))


def build(paths):
    ms = [measure(p) for p in paths]
    rng = lambda key, sub: [m[key][sub] for m in ms if m[key][sub] is not None]
    ref = dict(about='Линейка Монтажёра (Duet B, 20.12): цифры движения рилсов Нарека, studio_ruler.py build. Наш ролик сравнивается с ними (П72).',
               sources=[m['file'] for m in ms], measured=ms,
               limits=dict(held_in_motion_max=round(max(0.10, max(rng('smooth', 'held_in_motion')) + 0.05), 3),
                           speed_median_min=round(0.7 * min(rng('speed', 'median')), 0),
                           move_median_min=round(0.5 * min(rng('move', 'median')), 3),
                           burst_dur=[0.25, round(max(rng('bursts', 't90_median')) + 0.1, 2)], burst_peak_max=0.35,
                           transition=[0.3, 0.5], shot_mean_max=round(1.2 * max(rng('cuts', 'shot_mean')), 2)))
    with open(RULER, 'w', encoding='utf-8') as fh:
        json.dump(ref, fh, ensure_ascii=False, indent=1)
    return ref


def compare(path, ref=None):
    ref = ref or json.load(open(RULER, encoding='utf-8'))
    L = ref['limits']
    m = measure(path)
    rows = []

    def row(name, ours, refs, ok, need):
        rows.append(dict(name=name, ours=ours, refs=refs, ok=bool(ok), need=need))
    R = ref['measured']
    row('застывшие кадры в движении', m['smooth']['held_in_motion'], [x['smooth']['held_in_motion'] for x in R],
        m['smooth']['held_in_motion'] <= L['held_in_motion_max'], '≤ %g' % L['held_in_motion_max'])
    row('скорость движения, px/с (медиана)', m['speed']['median'], [x['speed']['median'] for x in R],
        (m['speed']['median'] or 0) >= L['speed_median_min'], '≥ %g' % L['speed_median_min'])
    row('доля кадра в движении (медиана)', m['move']['median'], [x['move']['median'] for x in R],
        (m['move']['median'] or 0) >= L['move_median_min'], '≥ %g' % L['move_median_min'])
    bd = m['bursts']['t90_median']
    row('вход элемента, с (90 % пути, медиана всплесков ≤ 2 с)', bd, [x['bursts']['t90_median'] for x in R],
        bd is not None and L['burst_dur'][0] <= bd <= L['burst_dur'][1], '%g–%g' % tuple(L['burst_dur']))
    bp = m['bursts']['peak_median']
    row('где пик скорости во всплеске (0 — быстрый старт)', bp, [x['bursts']['peak_median'] for x in R],
        bp is not None and bp <= L['burst_peak_max'], '≤ %g' % L['burst_peak_max'])
    tm = m['cuts']['transition_median']
    row('смена плана, с (медиана)', tm, [x['cuts']['transition_median'] for x in R],
        tm is None or tm <= L['transition'][1] + 1e-9, '≤ %g (переход 0,3–0,5 с)' % L['transition'][1])
    rows.append(dict(name='средний план, с (для сведения: склейку-перетекание детектор не видит)', ours=m['cuts']['shot_mean'],
                     refs=[x['cuts']['shot_mean'] for x in R], ok=True, need='—', info=True))
    return dict(ours=m, rows=rows, ok=all(r['ok'] for r in rows))


def table(rep):
    L = ['| Что | Наш ролик | Рилсы Нарека | Нужно | |', '|---|---|---|---|---|']
    for r in rep['rows']:
        L.append('| %s | %s | %s | %s | %s |' % (r['name'], r['ours'], ' / '.join(str(x) for x in r['refs']), r['need'],
                                              '—' if r.get('info') else ('да' if r['ok'] else 'НЕТ')))
    return '\n'.join(L)


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], [a for a in argv[1:] if a != '--json']
    js = '--json' in argv
    if cmd == 'measure':
        m = measure(rest[0])
        print(json.dumps(m, ensure_ascii=False, indent=1))
        return 0
    if cmd == 'build':
        ref = build(rest)
        print(json.dumps(ref['limits'], ensure_ascii=False, indent=1))
        return 0
    if cmd == 'compare':
        rep = compare(rest[0])
        print(json.dumps(rep, ensure_ascii=False, indent=1) if js else table(rep))
        return 0 if rep['ok'] else 1
    raise SystemExit('команда: measure | build | compare')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
