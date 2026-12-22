#!/usr/bin/env python3
"""Звук B-ПОВТОР: голос v3 + звуки lib_* (CC0, library/ready/sfx-wyzowl) на событиях кадра, J-cut перед тёмными склейками.
  python3 tools/b_povtor_geth_mix.py VOICE.mp3 VIDEO.mp4 OUT.mp4
Громкость итога: −14 LUFS, пик ≤ −1,5 dBTP (loudnorm в два прохода)."""
import json, os, re, subprocess, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SND = os.path.join(REPO, 'library', 'ready', 'sfx-wyzowl', 'sounds')
SFX = os.path.join(REPO, 'content', 'sfx')          # sfx:имя — ElevenLabs советника (content/sfx/SOURCES.md, 20.12)
BED = os.path.join(REPO, 'content', 'music', 'bed_archive-1.mp3')   # 22 с; хвост 14–22 с повторяется с перекрытием 1,5 с
Q = 6.0        # тёплый вопрос перед девизом: голос после 25,4 с сдвигается на Q (картинка: tools/b_povtor_geth.py)
VQ = 25.5      # голос вопроса g-gethsemane-q1 (советник, 20.12)
QVOICE = os.path.join(REPO, 'content', 'vo', 'g-gethsemane-q1.mp3')
CUT = 25.4
END = 28.6 + Q
BED_DB = -20   # подложка к голосу (LU), в финале +6, затухание 1,2 с
CUES = [  # (с, файл в sounds/, dB к голосу)
    (0.00, 'swish/whoosh-slow-soft', -15), (2.00, 'hit/impact-light-soft', -13), (2.26, 'sfx:crack_stone-1', -10),
    (4.08, 'swish/swish-soft', -15), (4.36, 'paper/foley-paper-touch', -14), (4.62, 'paper/props-tape', -17),
    (6.30, 'swish/whoosh-medium-soft', -16), (7.26, 'sfx:map_pin-1', -9), (8.58, 'hit/impact-heavy-soft', -14),
    (9.40, 'pen/writing-pen-draw', -14), (10.68, 'hit/boom-hit-soft', -15), (10.90, 'count/data-countup-medium', -17), (10.80, 'sfx:film_projector-1', -14),
    (12.60, 'swish/swish-medium', -15), (13.05, 'paper/foley-paper-slide', -14), (15.00, 'pen/writing-pencil-draw', -14),
    (16.60, 'swish/whoosh-fast-soft', -15), (17.45, 'hit/impact-medium-soft', -13), (18.38, 'hit/impact-heavy-soft', -14),
    (19.80, 'sfx:stones_scatter-1', -10), (20.30, 'swish/whoosh-medium-soft', -18), (21.30, 'rise/riser-1s-soft', -17),
    (24.30, 'pen/writing-pen-draw', -14), (25.28, 'hit/boom-hit-soft', -14), (25.40, 'rise/riser-2s-soft', -24), (CUT + Q - 0.12, 'hit/impact-heavy-soft', -15),
    (26.95 + Q, 'final/sting-warm-short', -11),
]
def lufs(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)[-1])

def main(voice, video, out):
    ins = ['-i', video, '-i', voice]
    parts, labels = [], []
    for k, (t, f, db) in enumerate(CUES):
        src = os.path.join(SFX, f[4:] + '.mp3') if f.startswith('sfx:') else os.path.join(SND, f + '.flac')
        ins += ['-i', src]
        parts.append(f'[{k + 2}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={db}dB,adelay={int(t * 1000)}|{int(t * 1000)}[c{k}]')
        labels.append(f'[c{k}]')
    # голос: до 25,4 с как есть, потом голос вопроса (с VQ), потом девиз через Q
    parts.append(f'[1:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[va][vb]')
    parts.append(f'[va]atrim=end={CUT},asetpts=PTS-STARTPTS[v1]')
    parts.append(f'[vb]atrim=start={CUT},asetpts=PTS-STARTPTS,adelay={int((CUT + Q) * 1000)}|{int((CUT + Q) * 1000)}[v2]')
    # голос вопроса: громкость по замеру к основному голосу
    qn = len(CUES) + 2
    ins += ['-i', QVOICE]
    qg = lufs(voice) - lufs(QVOICE)
    parts.append(f'[{qn}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={qg:.2f}dB,adelay={int(VQ * 1000)}|{int(VQ * 1000)}[vq]')
    parts.append(f'[v1][v2][vq]amix=inputs=3:normalize=0:duration=longest,apad=pad_dur=3[v]')
    # тихий «воздух» зала под всем роликом (без цифровой тишины, П44): розовый шум ≈ −42 dB, выше 2,5 кГц срезан
    ins += ['-f', 'lavfi', '-t', str(END), '-i', 'anoisesrc=color=pink:amplitude=0.008:seed=7,lowpass=f=2500,aformat=sample_rates=48000:channel_layouts=stereo']
    labels.append(f'[{len(CUES) + 3}:a]')
    if os.path.exists(BED):
        nb = len(CUES) + 4
        ins += ['-i', BED, '-i', BED, '-i', BED]
        parts.append(f'[{nb}:a]aformat=sample_rates=48000:channel_layouts=stereo[b1]')
        parts.append(f'[{nb + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start=14,asetpts=PTS-STARTPTS[b2]')
        parts.append(f'[{nb + 2}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start=14,asetpts=PTS-STARTPTS[b3]')
        # громкость: подложка на BED_DB LU ниже голоса (по замеру обоих файлов), в финале (с 25,4 с) громче на 6 dB
        gain = (lufs(voice) + BED_DB) - lufs(BED)
        parts.append(f"[b1][b2]acrossfade=d=1.5:c1=tri:c2=tri[b12];[b12][b3]acrossfade=d=1.5:c1=tri:c2=tri,volume={gain:.2f}dB,volume='if(gte(t,{CUT + Q - 0.4}),2,if(gte(t,25.4),1.3,1))':eval=frame,afade=t=out:st={END - 1.2}:d=1.2[bed]")
        labels.append('[bed]')
    graph = ';'.join(parts) + f";[v]{''.join(labels)}amix=inputs={len(labels) + 1}:normalize=0:duration=first[mix]"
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
    main(*sys.argv[1:4])
