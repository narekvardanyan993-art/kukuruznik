#!/usr/bin/env python3
"""Тесты tools/kadr.py (T20) на своих синтетических входах, без сети: python3 tools/test_kadr.py
Размеры уменьшены (выход 270×480, окно смысла /4), чтобы тест шёл секунды; логика та же, что у 1080×1920."""
import copy
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kadr as K  # noqa: E402

ok = bad = 0


def check(name, cond, info=''):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
        print('ПРОВАЛ:', name, info)


def small_cfg():
    c = copy.deepcopy(K.load_cfg())
    c['out'].update(w=270, h=480)
    c['window'] = {k: (v / 4 if isinstance(v, (int, float)) else v) for k, v in c['window'].items()}
    c['refuse'].update(min_short_video=300, min_short_still=300)
    return c


T = tempfile.mkdtemp(prefix='kadr-test-')
rng = np.random.default_rng(7)
# «снимок» с крупными деталями и цветом: шум, сглаженный до пятен, + полосы
base = np.asarray(Image.fromarray((rng.random((45, 80, 3)) * 255).astype(np.uint8)).resize((1600, 900), Image.BICUBIC)) / 255.0
base = (base - base.min()) / (base.max() - base.min())
yy, xx = np.mgrid[0:900, 0:1600]
base[..., 0] = 0.6 * base[..., 0] + 0.4 * (np.sin(xx / 37.0) > 0)
img = (np.clip(base, 0, 1) * 255).astype(np.uint8)
PHOTO = os.path.join(T, 'photo.png')
Image.fromarray(img).save(PHOTO)
Image.fromarray(img).convert('L').save(os.path.join(T, 'bw.png'))
Image.fromarray(img[:250, :400]).save(os.path.join(T, 'tiny.png'))


def ffm(out, vf, fps, extra=None):
    cmd = ['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-r', str(fps), '-t', '2.2', '-i', PHOTO] + (extra or []) + \
          ['-vf', vf + ',format=yuv420p', '-c:v', 'libx264', '-crf', '18', os.path.join(T, out)]
    subprocess.run(cmd, check=True)
    return os.path.join(T, out)


pan = ffm('pan30.mp4', "crop=960:540:x='200*t/2.2':y=180", 30)
shaky = ffm('shaky30.mp4', "crop=960:540:x='300+16*sin(t*31)+10*sin(t*53)':y='180+14*sin(t*41)'", 30)
boxed = ffm('box30.mp4', "crop=960:420:x='200*t/2.2':y=200,pad=960:540:0:60:black", 30)
font = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
wm = ffm('wm30.mp4', "crop=960:540:x='200*t/2.2':y=180,drawtext=fontfile=%s:text='STOCK':fontsize=40:fontcolor=white@0.6:x=w-tw-30:y=h-th-24" % font, 30) \
    if os.path.exists(font) else None
cfg = small_cfg()

# 1. вертикаль вокруг точки
for poi in ((0.5, 0.5), (0.7, 0.3), (0.3, 0.75)):
    c = K.crop_rect(1920, 1080, poi, K.load_cfg())
    w = K.load_cfg()['window']
    check('точка %s в окне' % (poi,), c['inside'] and w['x0'] <= c['poi_out'][0] <= w['x1'] and w['y0'] <= c['poi_out'][1] <= w['y1'], c)
    check('кроп 9:16 внутри кадра %s' % (poi,), c['x'] >= 0 and c['y'] >= 0 and c['x'] + c['w'] <= 1920 and c['y'] + c['h'] <= 1080
          and abs(c['w'] / c['h'] - 9 / 16) < 0.01, c)
c = K.crop_rect(1920, 1080, (0.01, 0.5), K.load_cfg())
check('точка у самого края — не входит', not c['inside'], c)

# 2. вид: уровни без мрака, ч/б → тонировка, подгонка к соседу
st = K.stats(img[::4, ::4].reshape(-1, 3))
st['_sample'] = img[::8, ::8].reshape(-1, 3) / 255.0
fn, info = K.look_fn(st, cfg)
y = fn(st['_sample'])
L = K.lum(y)
check('самое тёмное не чернее black', L.min() >= cfg['look']['black'] - 0.01, L.min())
check('самое светлое не белее бумаги', L.max() <= cfg['look']['white'] + 0.01, L.max())
check('цветной снимок не считается ч/б', info['bw'] is False)
g = np.asarray(Image.open(os.path.join(T, 'bw.png')).convert('RGB'))
sg = K.stats(g[::4, ::4].reshape(-1, 3))
sg['_sample'] = g[::8, ::8].reshape(-1, 3) / 255.0
fb, ib = K.look_fn(sg, cfg)
yb = fb(sg['_sample']).mean(axis=0)
check('ч/б → тонировка тёплая (красного больше синего)', ib['bw'] and yb[0] > yb[2] + 0.03, (ib, yb))
prev = {'name': 'сосед', 'lum': 0.75, 'tint': [1.05, 1.0, 0.9]}
fm, im = K.look_fn(st, cfg, prev)
l0, l1 = float(K.lum(fn(st['_sample'])).mean()), float(K.lum(fm(st['_sample'])).mean())
check('подгонка к светлому соседу делает светлее', l1 > l0 + 0.02 and im['match']['to'] == 'сосед', (l0, l1))
cube = os.path.join(T, 'l.cube')
K.write_cube(fn, cube, 9)
check('LUT .cube на 9³ строк', sum(1 for ln in open(cube) if ln[:1].isdigit() or ln[:1] == '0') == 9 ** 3)

# 3. клипы: принятые и отказы
r = K.make_clip(pan, os.path.join(T, 'o-pan.mp4'), 0.2, 1.5, (0.5, 0.5), None, cfg, quiet=True)
check('проводка 30 к/с принята', not r['refused'], r['refused'])
if not r['refused']:
    q = K.probe(os.path.join(T, 'o-pan.mp4'))
    n = int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames',
                            '-of', 'csv=p=0', os.path.join(T, 'o-pan.mp4')], capture_output=True, text=True).stdout.strip())
    check('выход 270×480, 60 к/с, 90 кадров', (q['w'], q['h'], q['fps'], n) == (270, 480, 60.0, 90), (q, n))
    check('выбрано плавно, причина записана', r['fps']['method'] == 'interp' and r['fps']['why'], r['fps'])
    check('звука нет', 'audio' not in subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0',
                                                         os.path.join(T, 'o-pan.mp4')], capture_output=True, text=True).stdout)
blend = copy.deepcopy(cfg)
blend['fps']['interp'] = 'minterpolate=fps={fps}:mi_mode=blend'
fc = K.fps_choice(pan, 0.2, 1.5, 30.0, r['crop'], blend)
check('наложение кадров вместо плавности → честный повтор', fc['method'] == 'repeat', fc)
r = K.make_clip(shaky, os.path.join(T, 'o-shake.mp4'), 0.2, 1.5, (0.5, 0.5), None, cfg, quiet=True)
check('тряска → отказ', any('тряска' in x for x in r['refused']) and not os.path.exists(os.path.join(T, 'o-shake.mp4')), r['refused'])
r = K.make_clip(boxed, os.path.join(T, 'o-box.mp4'), 0.2, 1.5, (0.5, 0.5), None, cfg, quiet=True)
check('полосы сверху и снизу → отказ', any('полосы' in x for x in r['refused']), r['refused'])
if wm:
    r = K.make_clip(wm, os.path.join(T, 'o-wm.mp4'), 0.2, 1.5, (0.5, 0.5), None, cfg, quiet=True)
    check('водяной знак → отказ', any('водяной знак' in x for x in r['refused']), r['refused'])
r = K.make_clip(os.path.join(T, 'tiny.png'), os.path.join(T, 'o-tiny.mp4'), 0, 1.0, (0.5, 0.5), None, cfg, quiet=True)
check('мелкий снимок → отказ «мало точек»', any('мало точек' in x for x in r['refused']), r['refused'])
r = K.make_clip(os.path.join(T, 'bw.png'), os.path.join(T, 'o-bw.mp4'), 0, 1.0, (0.5, 0.5), None, cfg, quiet=True)
check('ч/б снимок принят, стоит, тонировка', not r['refused'] and r['fps']['method'] == 'still' and r['look']['bw'], r.get('refused'))
rep = json.load(open(os.path.join(T, 'o-bw.mp4.json'), encoding='utf-8'))
check('отчёт рядом с клипом', rep['out'] and rep['crop']['inside'])

# 4. целиком (whole, для сборки sbor): без вертикального кропа, срез полосы архива, тот же вид; съёмка — 60 к/с размером места
r = K.make_whole(PHOTO, os.path.join(T, 'w.png'), trim=(0, 0, 0, 0.1), cfg=cfg, quiet=True, box=(600, 600))
wi = Image.open(os.path.join(T, 'w.png'))
check('снимок целиком: пропорция источника без полосы снизу', not r['refused'] and wi.size == (1600, 810) and r['display'] == [600, 304], (r.get('refused'), wi.size, r.get('display')))
check('снимок целиком: вид без мрака', np.asarray(wi.convert('L')).min() >= 255 * (cfg['look']['black'] - 0.02))
r = K.make_whole(os.path.join(T, 'tiny.png'), os.path.join(T, 'w-tiny.png'), cfg=cfg, quiet=True, box=(760, 760))
check('мелкий снимок целиком → отказ (увеличение > max_upscale)', any('мало точек' in x for x in r['refused']), r['refused'])
r = K.make_whole(pan, os.path.join(T, 'w-pan.mp4'), 0.2, 1.5, cfg=cfg, quiet=True, box=(480, 480))
q = K.probe(os.path.join(T, 'w-pan.mp4')) if not r['refused'] else {}
check('съёмка целиком: 480×270, 60 к/с', (q.get('w'), q.get('h'), q.get('fps')) == (480, 270, 60.0), (r['refused'], q))

print('test_kadr: %d/%d' % (ok, ok + bad))
sys.exit(1 if bad else 0)
