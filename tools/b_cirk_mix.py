#!/usr/bin/env python3
"""Звук B-ЦИРК: звуки библиотеки на событиях кадра (по словам голоса), подложка архива, «воздух» зала; голос — если есть.
  python3 tools/b_cirk_mix.py WORDS.json VIDEO.mp4 OUT.mp4 [VOICE.mp3]
Без голоса — черновик под тишину (подложка громче на 6 dB). Итог −14 LUFS, пик ≤ −1,5 dBTP (loudnorm в два прохода).
Звуки ElevenLabs под цирк (купол, манеж, кинопроектор) — в «ВОПРОС для советника — B-ЦИРК»; когда придут, лягут в content/sfx
и сюда строкой 'sfx:имя'."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_povtor_geth_mix import lufs, SND, SFX, BED

def cues(W):
    from b_cirk import build_shots
    import b_cirk
    b_cirk.WD = W
    shots, end = build_shots()
    s = lambda i: W[b_cirk.J[i]]['start']     # номера слов черновика → слова голоса (голос v3: 41 слово)
    c = [a for a, _, _ in shots]
    L = [
        (0.00, 'swish/whoosh-slow-soft', -16), (s(2) - 0.3, 'sfx:circus_laugh_far-1', -15),
        (max(0.0, c[1] - 1.75), 'sfx:drum_roll_short-1', -17),
        (s(29) - 0.2, 'sfx:circus_laugh_far-1', -21),   # финал-память «Ծիծաղը մնաց քաղաքում»: смех зала тише
        (c[1] - 0.12, 'hit/impact-light-soft', -13), (c[1] + 0.05, 'swish/whoosh-medium-soft', -17),
        (s(3) + 0.1, 'pen/writing-pencil-draw', -16),
        (c[2] - 0.12, 'swish/swish-soft', -15), (c[2] + 0.05, 'pen/writing-pencil-draw', -17),   # v2: план манежа чертится (s(7) - 0.05, 'count/data-countup-medium', -17),
        (c[3] - 0.12, 'hit/boom-hit-soft', -14), (s(11) - 0.2, 'sfx:film_projector-1', -14),
        (c[4] - 0.12, 'hit/impact-medium-soft', -13), (s(14) + 0.1, 'count/data-countup-short', -17),
        (s(17) - 0.15, 'sfx:dome_collapse-1', -10), (s(17), 'hit/impact-heavy-soft', -16),
        (s(19) - 0.1, 'sfx:stones_scatter-1', -10),
        (c[7] - 0.12, 'hit/boom-hit-soft', -15), (s(20), 'archive/time-clock', -22), (c[7] + 0.1, 'sfx:ring_echo-1', -16),
        (c[8] - 0.12, 'swish/whoosh-fast-soft', -15), (c[8] + 0.1, 'pen/writing-pen-draw', -15), (s(27) - 0.1, 'pen/writing-pen-draw', -14),
        (c[9] - 0.12, 'hit/boom-hit-soft', -14), (c[9], 'rise/riser-2s-soft', -24),
        (c[10] - 0.12, 'hit/impact-heavy-soft', -15), (W[-1]['start'] + 0.3, 'final/sting-warm-short', -11),
    ]
    return L, end

def main(words, video, out, voice=None):
    W = json.load(open(words))['words']
    CUES, END = cues(W)
    ref = voice if voice else os.path.join(SFX, 'lib_whoosh_slow_soft-1.mp3')
    ins = ['-i', video]
    parts, labels = [], []
    for k, (t, f, db) in enumerate(CUES):
        src = os.path.join(SFX, f[4:] + '.mp3') if f.startswith('sfx:') else os.path.join(SND, f + '.flac')
        ins += ['-i', src]
        parts.append(f'[{k + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={db}dB,adelay={int(t * 1000)}|{int(t * 1000)}[c{k}]')
        labels.append(f'[c{k}]')
    n = len(CUES) + 1
    ins += ['-f', 'lavfi', '-t', str(END), '-i', 'anoisesrc=color=pink:amplitude=0.008:seed=7,lowpass=f=2500,aformat=sample_rates=48000:channel_layouts=stereo']
    labels.append(f'[{n}:a]')
    n += 1
    ins += ['-i', BED, '-i', BED, '-i', BED]
    # подложка: громкая часть 0–14 с, дальше 2–16 с ещё дважды с перекрытием 1,5 с (хвост файла тихий — LRA, П43)
    parts.append(f'[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=end=14[b1]')
    parts.append(f'[{n + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start=2:end=16,asetpts=PTS-STARTPTS[b2]')
    parts.append(f'[{n + 2}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start=2:end=16,asetpts=PTS-STARTPTS[b3]')
    bed_db = (lufs(voice) - 20 - lufs(BED)) if voice else -3.0
    parts.append(f"[b1][b2]acrossfade=d=1.5:c1=tri:c2=tri[b12];[b12][b3]acrossfade=d=1.5:c1=tri:c2=tri,volume={bed_db:.2f}dB,afade=t=out:st={END - 1.2}:d=1.2[bed]")
    labels.append('[bed]')
    n += 3
    if voice:
        ins += ['-i', voice]
        parts.append(f'[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo[vo]')
        labels.insert(0, '[vo]')
    dyn = '' if voice else ',acompressor=threshold=-30dB:ratio=8:attack=5:release=250:makeup=6'   # без голоса: выровнять звуки и подложку (LRA ≤ 8, П43)
    graph = ';'.join(parts) + f";{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest{dyn}[mix]"
    tmp = out + '.premix.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', graph, '-map', '[mix]', '-t', str(END), tmp], check=True)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=7:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-i', tmp, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-af', ln + ',aresample=48000', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
    os.remove(tmp)
    print('ok', out)

if __name__ == '__main__':
    main(*sys.argv[1:5])
