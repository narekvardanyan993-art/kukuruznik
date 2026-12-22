#!/usr/bin/env python3
"""Звук демо входной двери B (20.12): подложка + звуки библиотеки по словам тестового ролика.

  python3 tools/b_door_mix.py WORDS.json VIDEO.mp4 OUT.mp4 [--levels levels.json]

Голоса тестового ролика в облаке нет — звучат только звуки и подложка; время слов — из words.json (Roger).
Карточка 4 звучит дважды: 13,0–17,4 с «без» (тишина в повороте), 17,4–21,8 с «с» (подъём 1 с к слову «քանդեցին»
и удар на нём). --levels пишет огибающую обоих проходов (полоса уровня в кадре карточки 4).
"""
import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_povtor_geth_mix import SND, BED  # noqa: E402
import b_door_demo as D  # noqa: E402


def seg_start(i):
    return sum(s[3] for s in D.SEGS[:i])


def demo_t(i, tv, pass_=0):
    """Время голоса tv в отрезке i → время демо."""
    return seg_start(i) + (tv - D.SEGS[i][1]) + 4.4 * pass_


def cues(W):
    L = []
    for i in range(1, len(D.SEGS)):
        L.append((seg_start(i) - 0.05, 'swish/whoosh-fast-soft', -20))
    L.append((0.0, 'swish/whoosh-slow-soft', -16))
    for w in W:                                     # 2: толчки камеры
        if (w['w'].startswith('կափարիչներից') and w['start'] > 6) or w['w'].startswith('հաստատեցին'):
            L.append((demo_t(1, w['start']), 'swish/swish-soft', -14))
    D.WD[:] = W
    for t in D.film_steps():                        # 3: шаг плёнки (не чаще 0,5 с)
        L.append((demo_t(2, t), 'archive/mechanical-shutter-light', -16))
    turn = next(w['start'] for w in W if w['w'].startswith('քանդեցին'))
    L.append((demo_t(3, turn, 1) - 1.0, 'rise/riser-1s-soft', -14))     # 4 «с»: подъём ровно в слово
    L.append((demo_t(3, turn, 1) - 0.02, 'hit/impact-heavy-soft', -12))
    L.append((demo_t(4, 23.5), 'final/sting-warm-short', -12))          # 5: вопрос к памяти
    return sorted(L)


def main(words, video, out, levels=None):
    W = json.load(open(words))['words']
    END = sum(s[3] for s in D.SEGS)
    C = cues(W)
    ins = ['-i', video]
    parts, labels = [], []
    for k, (t, f, db) in enumerate(C):
        ins += ['-i', os.path.join(SND, f + '.flac')]
        ms = int(max(0, t) * 1000)
        parts.append(f'[{k + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={db}dB,adelay={ms}|{ms}[c{k}]')
        labels.append(f'[c{k}]')
    n = len(C) + 1
    ins += ['-i', BED, '-i', BED]
    parts.append(f'[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=end=16[b1]')
    parts.append(f'[{n + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start=2:end=16,asetpts=PTS-STARTPTS[b2]')
    parts.append(f'[b1][b2]acrossfade=d=1.5:c1=tri:c2=tri,volume=-6dB,afade=t=out:st={END - 1.2}:d=1.2[bed]')
    labels.append('[bed]')
    graph = ';'.join(parts) + f";{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest," \
                              f"acompressor=threshold=-30dB:ratio=6:attack=5:release=250:makeup=4[mix]"
    tmp = out + '.premix.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', graph, '-map', '[mix]', '-t', str(END), tmp], check=True)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=7:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    fin = out + '.final.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-af', ln + ',aresample=48000', fin], check=True)
    if levels:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', fin, '-ac', '1', '-ar', '6000', '-f', 'f32le', '-'],
                             capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.float32)
        def env(t0):
            seg = a[int(t0 * 6000):int((t0 + 4.4) * 6000)]
            r_ = np.sqrt(np.convolve(seg ** 2, np.ones(300) / 300, 'same'))[::60]
            return [round(float(x), 3) for x in np.clip(r_ / 0.35, 0.02, 1.0)]
        s4 = seg_start(3)
        json.dump({'off': env(s4), 'on': env(s4 + 4.4)}, open(levels, 'w'))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-i', fin, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                    '-crf', '22', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', out], check=True)
    os.remove(tmp)
    os.remove(fin)


if __name__ == '__main__':
    a = sys.argv[1:]
    lv = a[a.index('--levels') + 1] if '--levels' in a else None
    main(a[0], a[1], a[2], lv)
