#!/usr/bin/env python3
"""Тесты правила «первые 3 секунды» (гипотеза, tools/law_first3s.py): python3 tools/test_law_first3s.py
Эталоны по готовым mp4: r14 и r17 — зелёные, Конд — красный (force: они старше r31). Нет mp4 — SKIP.
Плюс синтетика: лист бумаги с фото на 60 % и крупной строкой — зелёный; фото во весь кадр — красный."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import json
import law_first3s as lf

OUT = ROOT / 'content/out'
SC = ROOT / 'content/scenes'
GREEN_S = {'name': 't', 'meta': {'release': 'r31', 'hook_text': 'Ո՞վ էր դեմ քանդմանը'}}


def has(err, frag):
    assert any(frag in e for e in err), f'нет «{frag}» в {err}'


def paper(seed=1):
    rng = np.random.default_rng(seed)
    g = np.clip(225 + rng.normal(0, 2, (lf.H, lf.W)), 0, 255)
    g[::30, :] = 205                      # сетка листа (60 px при 1080)
    g[:, ::30] = 205
    return g


def textured(g, y0, y1, x0, x1, seed=2):
    g[y0:y1, x0:x1] = np.random.default_rng(seed).integers(0, 256, (y1 - y0, x1 - x0))
    return g


def hook_line(g, y0, h=50):
    """Строка «букв» высотой h px при 540 (= 2h при 1080): тёмные столбики через промежутки."""
    for x in range(60, 480, 40):
        g[y0:y0 + h, x:x + 28] = 40
    return g


def stats_of(g):
    f = lf.frame_stats(g.astype(np.uint8))
    return {'times': {t: f for t in lf.TIMES}, 'text_px_max': max((x['font'] for x in f['text']), default=0),
            'plate_px_max': max((x['font'] for x in f.get('plate_text') or []), default=0)}


def t_synthetic_on_paper_green():
    g = hook_line(textured(paper(), 130, 850, 54, 486), 40)     # 720×432 из 960×540 = 60 %
    f = lf.frame_stats(g.astype(np.uint8))
    assert 0.55 <= f['share_frame'] <= 0.65, f                 # от всего кадра (верхний предел)
    assert f['share'] >= lf.PHOTO_SHARE[0], f                   # от видимой части (нижний порог, советник 18.12)
    assert f['ring_calm'] >= lf.RING_CALM_MIN, f
    s = stats_of(g)
    assert 90 <= s['text_px_max'] <= 110, s['text_px_max']
    assert lf.law_first3s(GREEN_S, None, stats=s) == [], lf.law_first3s(GREEN_S, None, stats=s)


def t_synthetic_full_bleed_red():
    g = hook_line(textured(paper(), 0, lf.H, 0, lf.W), 40)
    s = stats_of(g)
    assert s['times'][0.0]['share'] > 0.9, s['times'][0.0]
    err = lf.law_first3s(GREEN_S, None, stats=s)
    has(err, 'на весь кадр'); has(err, 'нет спокойного фона')


def t_synthetic_small_text_red():
    g = hook_line(textured(paper(), 130, 850, 54, 486), 40, h=20)   # 40 px при 1080
    has(lf.law_first3s(GREEN_S, None, stats=stats_of(g)), 'текст на фоне мелкий')


def t_visible_share():
    """Нижний порог — от видимой части: фото только в срезаемой полосе слева (x < 97 при 1080) — мелко, хотя по кадру его 9 %."""
    g = hook_line(textured(paper(), 130, 850, 0, 44), 40)
    s = stats_of(g)
    assert s['times'][0.0]['share'] < 0.05, s['times'][0.0]
    has(lf.law_first3s(GREEN_S, None, stats=s), 'здание мелко')


def t_full_photo_by_decision():
    """meta.first3s_full_photo: фото во весь экран не красное по «на весь кадр»/«фон», но кегль ищется на тёмной плашке."""
    g = textured(paper(), 0, lf.H, 0, lf.W).astype(np.float32)
    g[520:620, 80:460] = 20                                       # тёмная плашка
    g[540:600, 100:440] = np.where((np.arange(340) // 9) % 2 == 0, 250, 20)[None, :]   # белые «буквы» 60 строк = 120 px при 1080
    s = stats_of(g)
    S = dict(GREEN_S, meta=dict(GREEN_S['meta'], first3s_full_photo='советник 18.12'))
    err = lf.law_first3s(S, None, stats=s)
    assert not any('на весь кадр' in e or 'фона' in e for e in err), err
    assert s['plate_px_max'] >= lf.TEXT_PX_MIN, s['plate_px_max']
    assert err == [], err
    has(lf.law_first3s(GREEN_S, None, stats=s), 'на весь кадр')


def t_words_and_question():
    g = hook_line(textured(paper(), 130, 850, 54, 486), 40)
    s = stats_of(g)
    num = {'meta': {'release': 'r31', 'hook_text': '17'}}
    err = lf.law_first3s(num, None, stats=s)
    has(err, '0 слов'); has(err, 'не вопрос')
    flat = {'meta': {'release': 'r31', 'hook_text': 'Տասնյոթ ընտանիք ապրել են մի շենքում'}}
    err = lf.law_first3s(flat, None, stats=s)
    has(err, 'не вопрос'); assert not any('слов' in e for e in err), err
    riddle = {'meta': {'release': 'r31', 'hook_type': 'загадка', 'hook_text': 'Սա ինչ շենք էր'}}
    assert lf.law_first3s(riddle, None, stats=s) == []


def t_gate_before_r31():
    old = {'meta': {'release': 'r30', 'hook_text': '17'}}
    assert lf.law_first3s(old, None, stats={'error': 'не нужен'}) == []
    assert lf.law_first3s(old, None, stats={'error': 'x'}, force=True)


def _mp4(name, want_green):
    mp4, sc = OUT / f'{name}.mp4', SC / f'{name}.json'
    if not mp4.exists() or not sc.exists():
        print('SKIP', name, '(нет mp4 или сцены)')
        return
    S = json.loads(sc.read_text(encoding='utf-8'))
    err = lf.law_first3s(S, mp4, force=True)
    if want_green:
        assert err == [], f'{name}: {err}'
    else:
        assert err, f'{name}: ожидался красный'
    return err


def t_r14_green():
    _mp4('g-r14', True)


def t_r17_green():
    _mp4('g-r17', True)


def t_kond_red():
    err = _mp4('g-kond', False)
    if err is not None:
        has(err, 'крючок «17»')


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f(); print('ok  ', k)
            except AssertionError as e:
                bad += 1; print('FAIL', k, e)
    print('итог:', 'ЗЕЛЁНЫЙ' if not bad else f'КРАСНЫХ {bad}')
    sys.exit(1 if bad else 0)
