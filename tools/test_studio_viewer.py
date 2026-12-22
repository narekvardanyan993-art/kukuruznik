#!/usr/bin/env python3
"""Тесты паспорта studio_viewer (бывший studio_viewer_a, T12) на синтетических роликах (ffmpeg lavfi). Запуск: python3 tools/test_studio_viewer.py"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import studio_viewer as V  # noqa: E402

T = tempfile.mkdtemp(prefix='sv-')
ok = fail = 0


def check(name, cond, info=''):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print('FAIL', name, info)


def ff(args, out):
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + args + [out], check=True)
    return out


def seg(src, d, out, fps=60):
    return ff(['-f', 'lavfi', '-i', f'{src}{":" if "=" in src else "="}s=540x960:r={fps}', '-t', str(d), '-pix_fmt', 'yuv420p'], out)


# 4 плана по 2 с: движущаяся таблица, мандельброт, ровный цвет (пустота; последний план гейт пустоты не смотрит), «жизнь»
parts = [seg('testsrc2', 2, f'{T}/a.mp4'), seg('mandelbrot', 2, f'{T}/b.mp4'),
         seg('color=c=0xEEE8DD', 2, f'{T}/c.mp4'), seg('life=mold=10:ratio=0.5', 2, f'{T}/d.mp4')]
lst = f'{T}/l.txt'
open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
silent = ff(['-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy'], f'{T}/silent.mp4')
clip = ff(['-i', silent, '-f', 'lavfi', '-i', 'sine=f=440:d=8', '-shortest', '-c:v', 'copy', '-c:a', 'aac'],
          f'{T}/clip.mp4')
# тот же ролик «на двойках»: 30 разных кадров, записанных как 60
twos = ff(['-i', clip, '-vf', 'fps=30,fps=60', '-an', '-pix_fmt', 'yuv420p'], f'{T}/twos.mp4')

# --- паспорт ---
p = V.probe(clip)
check('probe dur', abs(p['dur'] - 8) < 0.15, p)
check('probe size', (p['w'], p['h']) == (540, 960), p)
check('probe fps', abs(p['fps'] - 60) < 0.5, p)
check('probe audio', p['audio'] is True)
check('probe no audio', V.probe(twos)['audio'] is False)

# --- настоящий fps ---
rf, rt = V.real_fps(clip, 60), V.real_fps(twos, 60)
check('real fps full ~60', rf >= 50, rf)
check('real fps twos ~30', 24 <= rt <= 36, rt)

# --- громкость и тишина ---
lufs, sil = V.loudness(clip)
check('lufs measured', lufs is not None and -30 < lufs < 0, lufs)
lufs2, sil2 = V.loudness(silent)
check('no audio → None', lufs2 is None, lufs2)

# --- склейки ---
fr = V.frames(clip, 30)
cuts = V.find_cuts(fr, 30, p['dur'])
inner = cuts[1:-1]
check('cuts start/end', cuts[0] == 0.0 and abs(cuts[-1] - 8) < 0.15, cuts)
for t in (2.0, 4.0, 6.0):
    check(f'cut near {t}', any(abs(c - t) < 0.2 for c in inner), cuts)
check('no extra cuts', len(inner) <= 4, cuts)
st = V.shot_stats(cuts)
check('shot stats', st['plans'] == len(cuts) - 1 and 1.5 <= st['median'] <= 2.5, st)
check('shot stats empty', V.shot_stats([0.0]) == dict(plans=0))

# --- цвета планов ---
cols = V.plan_colors([0, 2, 4, 6, 8], [dict(t=2.0, col='red')], [dict(plan=3, col='yellow')])
check('plan colors', cols == ['green', 'red', 'yellow', 'green'], cols)
cols0 = V.plan_colors([0, 2, 4], [dict(t=0.0, col='red')], [])
check('swipe at 0 ignored', cols0 == ['green', 'green'], cols0)

# --- целиком ---
out = f'{T}/view'
res = V.view(clip, out, ref=twos, final='Չկա, բայց կա')
for f in ('viewer.jpg', 'viewer-ref.jpg', 'viewer.json', 'viewer.md'):
    check(f'out {f}', os.path.exists(f'{out}/{f}'))
j = json.load(open(f'{out}/viewer.json'))
check('json gates', set(j['gates']) >= {'П76 свайп', 'П78 пустота', 'П79 финал', 'техника'}, j['gates'])
check('json ref', j['ref']['plans'] >= 3, j.get('ref'))
check('void flat plan not green', j['gates']['П78 пустота'] != 'green', j['void'])
check('length 8 s yellow tech', any('длина' in w for w in j['tech']), j['tech'])
check('motto final not green', j['gates']['П79 финал'] != 'green', j['gates'])
md = open(f'{out}/viewer.md').read()
check('md has summary', 'итог' in md and 'Рядом с образцом' in md, md[:200])
from PIL import Image
im = Image.open(f'{out}/viewer.jpg')
check('sheet size', im.width > 400 and im.height > 400, im.size)

# двойки → красная техника при fps файла 60
res2 = V.view(twos, f'{T}/view2', cuts=[0, 2, 4, 6, 8])
check('twos tech red', res2['gates']['техника'] == 'red', res2['tech'])
check('twos col red', res2['col'] == 'red')
check('given cuts kept', res2['cuts'] == [0, 2, 4, 6, 8])

# CLI
r = subprocess.run([sys.executable, os.path.join(HERE, 'studio_viewer.py'), 'passport', clip, '--out', f'{T}/cli'],
                   capture_output=True, text=True)
check('cli runs', r.returncode in (0, 1) and 'Гейты' in r.stdout, r.stderr[-300:])
r2 = subprocess.run([sys.executable, os.path.join(HERE, 'studio_viewer.py'), 'passport'], capture_output=True, text=True)
check('cli help', r2.returncode == 2 and 'passport' in r2.stdout)

print(f'test_studio_viewer: {ok}/{ok + fail}')
sys.exit(1 if fail else 0)
