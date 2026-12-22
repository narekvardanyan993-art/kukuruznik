#!/usr/bin/env python3
"""паспорт studio_viewer + направление свайпа (бывший R14-6) (направление и яркость свайпа). Запуск: python3 tools/test_viewer_dir.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import studio_viewer as V  # noqa: E402
import test_swipe_dir as TS  # noqa: E402  (синтетика: texture/clip/write)

T = tempfile.mkdtemp(prefix='svd-')
ok = fail = 0


def check(name, cond, info=''):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print('FAIL', name, info)


def mk(name, frames):
    p = os.path.join(T, name + '.mp4')
    TS.write(p, frames)
    return p


good = mk('good', TS.clip(-1, -1))
bad = mk('bad', TS.clip(-1, +1))
dark = mk('dark', TS.clip(-1, -1, la=0.75, lb=0.2))
plain = mk('plain', TS.clip(0, 0, la=0.8, lb=0.15))

c, rows = V.dir_gate(good)
check('good green', c == 'green', rows)
check('good one swipe row', len(rows) == 1 and rows[0]['col'] == 'green', rows)
c, rows = V.dir_gate(bad)
check('bad red', c == 'red', rows)
check('bad why direction', rows and 'направление разное' in rows[0]['why'], rows)
c, rows = V.dir_gate(dark)
check('luma red', c == 'red' and 'яркость' in rows[0]['why'], rows)
c, rows = V.dir_gate(plain)
check('plain cut gate green', c == 'green', rows)
check('plain cut luma info yellow row', any('скачком яркости' in r['why'] and r['col'] == 'yellow' for r in rows), rows)

res = V.view(bad, f'{T}/v1', cuts=[0, 1.0, 2.0])
check('view has R14-6', res['gates'].get('направление свайпа') == 'red', res['gates'])
check('view total red', res['col'] == 'red')
check('view json direction', res['direction'] and res['direction'][0]['col'] == 'red')
md = open(f'{T}/v1/viewer.md').read()
check('md lists direction', 'направление свайпа: КРАСНЫЙ' in md and 'направление разное' in md, md[-400:])
check('plan 2 border red', V.plan_colors([0, 1.0, 2.0], res['direction'], [], [])[1] == 'red')

res = V.view(good, f'{T}/v2', cuts=[0, 1.0, 2.0])
check('good view R14-6 green', res['gates']['направление свайпа'] == 'green', res['gates'])

old = sys.argv[:]
sys.argv = sys.argv + ['--no-dir']
res = V.view(bad, f'{T}/v3', cuts=[0, 1.0, 2.0])
sys.argv = old
check('--no-dir skips', res['gates']['направление свайпа'] == 'green' and res['direction'] == [], res['gates'])

print(f'test_viewer_dir: {ok}/{ok + fail}')
sys.exit(1 if fail else 0)
