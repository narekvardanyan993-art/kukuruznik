#!/usr/bin/env python3
"""Цифры к демо входной двери B (20.12): половина «без» против половины «с приёмом» по каждой карточке.

  python3 tools/b_door_measure.py DEMO.mp4 WORK_DIR > measure.json

1 земля и город — доля ровного светлого фона (П78, void_series) в половине кадра, растянутой на 1080×1920;
2 толчок на слове и 3 плёнка — линейка студии (всплески движения, «застывшее в движении»);
4 подъём звука — пик мгновенной громкости (M, ebur128) за 1 с до слова поворота и на нём, проход «без» против «с»;
5 финал — сходство с финалами finals.json и финалом цирка (П79).
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b_door_demo as D  # noqa: E402
import b_door_mix as M  # noqa: E402
import studio_gates as sg  # noqa: E402
import studio_ruler as R  # noqa: E402


def cut(src, out, t0, dur, half, stretch=False):
    vf = 'crop=1080:960:0:%d' % (0 if half == 'off' else 960)
    if stretch:
        vf += ',scale=1080:1920'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % t0, '-t', '%.3f' % dur, '-i', src, '-vf', vf, '-an',
                    '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', out], check=True)
    return out


def momentary(src, t0, t1):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-ss', '%.3f' % t0, '-t', '%.3f' % (t1 - t0), '-i', src, '-vn',
                        '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    vals = [float(x) for x in re.findall(r'M:\s*(-?[\d.]+)', r.stderr)]
    return max(vals) if vals else None


def main(demo, work):
    rep = {}
    s = M.seg_start
    # 1
    v = {}
    for h in ('off', 'on'):
        p = cut(demo, os.path.join(work, 'm1-%s.mp4' % h), s(0) + 0.5, 3.8, h, stretch=True)
        ser, fps, _ = sg.void_series(p)
        v[h] = dict(void_max=round(max(ser), 2), void_sec_over_gate=round(sum(1 for x in ser if x >= sg.VOID_BG) / fps, 1))
    rep['scene-ground-under-subject'] = v
    # 2, 3
    for i, cid in ((1, 'move-push-on-key-word'), (2, 'move-film-pulse-on-words')):
        r = {}
        for h in ('off', 'on'):
            p = cut(demo, os.path.join(work, 'm%d-%s.mp4' % (i + 1, h)), s(i) + 0.45, D.SEGS[i][3] - 0.5, h)
            m = R.measure(p)
            r[h] = dict(bursts=m['bursts']['n'], burst_t90=m['bursts']['t90_median'], motion_frames=m['smooth']['motion_frames'],
                        speed_p90=m['speed']['p90'])
        rep[cid] = r
    # 4
    W = json.load(open(D.ARGS_WORDS))['words']
    turn = next(w['start'] for w in W if w['w'].startswith('քանդեցին'))
    r = {}
    for h, ps in (('off', 0), ('on', 1)):
        t = M.demo_t(3, turn, ps)
        r[h] = dict(lead_in_peak_M=momentary(demo, t - 1.0, t - 0.05), on_word_peak_M=momentary(demo, t - 0.05, t + 0.6))
    rep['sound-riser-into-turn'] = r
    # 5
    fin = [f['text'] for f in json.load(open(os.path.join(sg.REPO, 'content', 'studio', 'finals.json')))['finals']]
    fin.append('Իսկ դո՞ւք հիշում եք ձեր առաջին կրկեսը…')   # финал цирка (ещё не вышел)
    r = {}
    for h, txt in (('off', 'Չկա, բայց կա։'), ('on', D.FINAL_Q)):
        sims = [sg.final_similar(txt, f) for f in fin]
        r[h] = dict(text=txt, max_similarity=round(max(x[0] for x in sims), 3), same_formula=any(x[1] for x in sims))
    rep['frame-question-to-memory'] = r
    rep['_whole'] = dict(gates_note='демо — сравнение половин, не ролик к выпуску; гейты выпуска к нему не применяются')
    return rep


if __name__ == '__main__':
    D.ARGS_WORDS = sys.argv[3] if len(sys.argv) > 3 else '/home/user/st3-in/kukuruznik-test-words.json'
    json.dump(main(sys.argv[1], sys.argv[2]), sys.stdout, ensure_ascii=False, indent=1)
    print()
