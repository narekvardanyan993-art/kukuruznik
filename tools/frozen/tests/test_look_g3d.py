#!/usr/bin/env python3
"""Тесты «Галереи 3D» (tools/look_g3d.py) и гейта С71 (tools/law_ac.py).  python3 tools/test_look_g3d.py"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import look_ac  # noqa: E402
import law_ac  # noqa: E402

G = look_ac._g3d()


def t_homography_corners():
    src = [(0, 0), (400, 0), (400, 300), (0, 300)]
    dst = [(110.3, 205.7), (498.1, 220.2), (480.6, 530.9), (95.2, 512.4)]
    Hm = G.homography(src, dst)
    for s, d in zip(src, dst):
        x, y = G.apply_h(Hm, *s)
        assert abs(x - d[0]) < 1e-6 and abs(y - d[1]) < 1e-6


def t_quad_flat_is_rect():
    pose = dict(cx=540, cy=960, s=1.0, rz=0, ry=0, rx=0, z=0)
    b = G.bbox(G.quad(pose, 400, 300))
    assert b == [340, 810, 740, 1110], b


def t_quad_tilt_perspective():
    """rotateY: одна сторона дальше — короче (перспектива), не просто поворот в плоскости."""
    pose = dict(cx=540, cy=960, s=1.0, rz=0, ry=-8, rx=0, z=0)
    q = G.quad(pose, 400, 300)
    left, right = q[3][1] - q[0][1], q[2][1] - q[1][1]
    assert abs(left - right) > 3, (left, right)


def t_back_card_smaller_by_depth():
    a = G.bbox(G.quad(dict(cx=540, cy=960, s=1, rz=0, ry=0, rx=0, z=0), 300, 200))
    b = G.bbox(G.quad(dict(cx=540, cy=960, s=1, rz=0, ry=0, rx=0, z=G.BACK_Z), 300, 200))
    assert (b[2] - b[0]) < (a[2] - a[0])


def t_bg_light_top_left():
    im = np.asarray(G.bg().convert('L'), np.float32)
    tl, br = im[300:400, 300:400].mean(), im[1700:1800, 900:1000].mean()
    assert tl > br + 15, (tl, br)
    assert im[100:1800:50, 100:1000:50].std() < 40         # спокойный фон, без картинок по краям


def t_scene_fits_mean():
    import json
    S = json.loads((ROOT / 'content/scenes/g-afrikyan.json').read_text(encoding='utf-8'))
    sc = look_ac.Scene(S, 60)
    for p in sc.plans:
        for e in p['_g']['entries']:
            if e.get('back'):
                b = G.bbox(G.quad(e['B'], e['w'], e['h']))
                assert b[0] >= G.BACK_BOX[0] - 1 and b[2] <= G.BACK_BOX[2] + 1, (e['id'], b)
            else:
                b = G.bbox(G.quad(e['F'], e['w'], e['h']))
                m = look_ac.MEAN
                assert m['x0'] <= b[0] and b[2] <= m['x1'] and m['y0'] <= b[1] and b[3] <= m['y1'], (e['id'], b)


def _man(frames, events):
    return dict(style='gallery3d', fps=60, end=10.0, frames=frames, events=events)


def t_c71_silent_appear_red():
    fr = [dict(i=i, t=i / 60, el=[dict(kind='card', id='x', alpha=1.0, box=[0, 0, 1, 1])] if i >= 120 else []) for i in range(600)]
    assert any('появление без звука' in e for e in law_ac.law_anim_sound(_man(fr, [])))
    ev = [dict(t=2.0, file='a', layer=0, peak_rel_db=-14, kind='card_in')]
    assert not law_ac.law_anim_sound(_man(fr, ev))


def t_c71_same_sound_red():
    ev = [dict(t=1.0, file='a', layer=0, peak_rel_db=-14, kind='x'), dict(t=2.0, file='a', layer=0, peak_rel_db=-14, kind='y')]
    assert any('один звук подряд' in e for e in law_ac.law_anim_sound(_man([], ev)))


def t_c71_loud_red():
    ev = [dict(t=1.0, file='a', layer=0, peak_rel_db=-10, kind='x')]
    assert any('громкость' in e for e in law_ac.law_anim_sound(_man([], ev)))


def t_c71_only_gallery():
    assert law_ac.law_anim_sound(dict(style='flat', frames=[], events=[])) == []


if __name__ == '__main__':
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith('t_')]
    bad = 0
    for k, f in tests:
        try:
            f()
            print('ok  ', k)
        except Exception as e:
            bad += 1
            print('FAIL', k, repr(e))
    print(f'{len(tests) - bad}/{len(tests)} зелёных')
    sys.exit(1 if bad else 0)
