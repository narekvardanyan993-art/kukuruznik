"""звук v5: голос v3 (content/vo/g-market.mp3, с 0,3 с) + подложка + гул рынка + SFX под события v5 (бумага, печать, иконки, стрелки). -> -14 LUFS"""
import subprocess, sys
END = 37.38
S = 'content/sfx/'
SFX = [  # (файл, время, dB)
    ('paper_slide-1', 3.06, -16), ('paper_slide-2', 5.0, -16), ('paper_card-1', 7.92, -15),
    ('soft/soft_swish-1', 9.44, -20),
    ('pencil_line-1', 13.55, -16), ('soft/soft_pop-1', 13.55, -19), ('whoosh_thin', 13.85, -20),
    ('paper_slide-1', 14.92, -16), ('paper_slide-2', 15.2, -16),
    ('stamp_1', 15.55, -11), ('impact_soft-1', 15.55, -15),
    ('key_turn-1', 15.75, -16), ('soft/soft_pop-1', 15.75, -20), ('soft/soft_swish-2', 18.35, -22),
    ('gal_card-2', 18.82, -15), ('pen_sign-1', 19.1, -19),
    ('soft/soft_swish-2', 22.64, -15), ('whoosh_simple', 22.62, -19),
    ('gal_accent-1', 26.0, -17), ('soft/soft_pop-1', 26.0, -19), ('soft/soft_swish-1', 27.15, -22),
    ('paper_slide-1', 27.63, -16), ('paper_slide-2', 29.25, -13), ('gal_card-1', 29.3, -16), ('whoosh_thin', 29.6, -20), ('paper_turn-1', 30.6, -19),
    ('soft/soft_swish-1', 31.5, -20), ('final_chord-1', 34.2, -14),
]
inp = ['-i', 'content/vo/g-market.mp3', '-i', 'content/music/winter-archive-80.mp3', '-i', 'content/sfx/amb_market-1.mp3', '-i', 'content/sfx/amb_still-1.mp3']
fl = ['[0]adelay=300|300,apad=whole_dur=%.2f,atrim=0:%.2f[v]' % (END, END),
      '[1]volume=-21dB,atrim=0:%.2f,afade=t=out:st=%.2f:d=1.2,apad=whole_dur=%.2f[m]' % (END, END - 1.3, END),
      '[2]volume=-27dB,atrim=0:8.8,afade=t=in:d=0.2,afade=t=out:st=8.3:d=0.5,apad=whole_dur=%.2f[a1]' % END,
      '[3]volume=-19dB,atrim=0:5.85,afade=t=in:d=0.5,afade=t=out:st=5.2:d=0.6,adelay=31530|31530,apad=whole_dur=%.2f,atrim=0:%.2f[a2]' % (END, END)]
labels = ['[v]', '[m]', '[a1]', '[a2]']
for j, (f, at, db) in enumerate(SFX):
    inp += ['-i', S + f + '.mp3']
    ms = int(at * 1000)
    fl.append('[%d]volume=%ddB,adelay=%d|%d,apad=whole_dur=%.2f,atrim=0:%.2f[s%d]' % (4 + j, db, ms, ms, END, END, j))
    labels.append('[s%d]' % j)
n = len(labels)
fl.append(''.join(labels) + 'amix=inputs=%d:duration=first:dropout_transition=0,volume=%d,loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.3dB,aresample=48000[out]' % (n, n))
dst = sys.argv[1]
cmd = [__import__('os').path.abspath('_bin/ffmpeg'), '-y', '-loglevel', 'error'] + inp + ['-filter_complex', ';'.join(fl), '-map', '[out]', '-ac', '2', '-c:a', 'aac', '-b:a', '192k', dst]
subprocess.run(cmd, check=True)
print('ok', dst)
