#!/usr/bin/env python3
"""Тесты шаблона вида A + C: гейты tools/law_ac.py (С56–С67) и движение tools/look_ac.py.
  python3 tools/test_law_ac.py
Вышедший рынок v5 (content/out/g-market.mp4) — красный по безопасному окну (С56) и дёрганью (С65); нет файла — SKIP."""
import math, sys, traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import law_ac as L  # noqa: E402
import look_ac as A  # noqa: E402

V5 = ROOT / 'content/out/g-market.mp4'


def has(errs, word):
    assert any(word in e for e in errs), (word, errs)


def man(frames, plans=None, fps=60, events=()):
    return dict(fps=fps, plans=plans or [dict(a=0, b=10, view='collage')], frames=[dict(i=i, t=i / fps, el=el) for i, el in enumerate(frames)],
                events=list(events))


def t_in_safe():
    assert L.in_safe([130, 290, 950, 900])
    assert not L.in_safe([129, 300, 500, 500])
    assert not L.in_safe([200, 300, 951, 500])
    assert not L.in_safe([200, 900, 900, 1100])     # ниже 960 правый край 890
    assert L.in_safe([200, 900, 890, 1100])
    assert not L.in_safe([200, 1000, 800, 1251])


def v5_frames():
    """Рамки v5 по его исходнику content/remotion/v5/render_v5.py (рендер вне шаблона, рамок не пишет):
    субтитры вида A с x0 = 70 (draw_words(..., 70, y0, 'A')), иконка-ключ в (895, 345) размером 230 + тень 40,
    девиз с плашкой от x = 36 (final: rectangle(70 - 34, …)), вопрос P1 с x = 70."""
    return [
        [dict(kind='hook', box=[70, 160, 1010, 520], important=True, text=True)],
        [dict(kind='subs', box=[40, 1150, 700, 1420], important=True, text=True)],
        [dict(kind='icon', box=[740, 190, 1050, 500], important=True, stroke=16)],
        [dict(kind='motto', box=[36, 1020, 450, 1213], important=True, text=True)],
    ]


def t_safe_v5_red():
    e = L.law_safe_window(man(v5_frames()))
    for k in ('hook', 'subs', 'icon', 'motto'):
        has(e, f'С56 безопасное окно: {k}')


def t_safe_rules():
    fr = [[dict(kind='card', id='a', box=[-200, 100, 700, 800], important=False, moving=False)],          # задний отпечаток — можно за край
          [dict(kind='card', id='b', box=[-200, 100, 700, 800], important=True, moving=True)],            # главный в полёте — можно
          [dict(kind='letter', box=[140, 300, 880, 950], important=True, moving=False)]]
    assert L.law_safe_window(man(fr)) == []
    fr.append([dict(kind='card', id='c', box=[100, 300, 880, 950], important=True, moving=False)])
    has(L.law_safe_window(man(fr)), 'card c')


def t_views():
    P = lambda *v: [dict(a=i, b=i + 1, view=x) for i, x in enumerate(v)]
    assert L.law_views(dict(plans=P('card', 'collage', 'full', 'collage', 'full'))) == []
    has(L.law_views(dict(plans=P('card', 'full', 'full'))), 'оба «full»')
    has(L.law_views(dict(plans=P('full', 'collage', 'card'))), 'только в начале')
    has(L.law_views(dict(plans=P('card', 'full', 'card', 'collage', 'card'))), 'не больше 2')


def t_one_text():
    assert L.law_one_text(man([[dict(kind='motto', box=[0, 0, 1, 1]), dict(kind='site', box=[0, 0, 1, 1])]])) == []
    has(L.law_one_text(man([[dict(kind='subs', box=[0, 0, 1, 1]), dict(kind='hook', box=[0, 0, 1, 1])]])), 'один текст')


def t_margin_contrast_marks():
    has(L.law_plate_margin(man([[dict(kind='subs', box=[0, 0, 1, 1], plate_margin=6.0)]])), 'ближе 6')
    assert L.law_plate_margin(man([[dict(kind='subs', box=[0, 0, 1, 1], plate_margin=12.0)]])) == []
    has(L.law_contrast_px(man([[dict(kind='subs', box=[0, 0, 1, 1], contrast=5.0)]])), '5:1')
    has(L.law_contrast_px(man([[dict(kind='icon', box=[0, 0, 1, 1], contrast=3.0)]])), 'icon')
    assert L.law_contrast_px(man([[dict(kind='icon', box=[0, 0, 1, 1], contrast=5.0), dict(kind='subs', box=[0, 0, 1, 1], contrast=9)]])) == []
    has(L.law_contrast_px(man([[dict(kind='subs', box=[0, 0, 1, 1])]])), 'нет ни одного замера')
    has(L.law_marks(man([[dict(kind='arrow', box=[0, 0, 1, 1], stroke=8, tip=[10, 10], target=[0, 0, 20, 20])]])), 'толщина')
    has(L.law_marks(man([[dict(kind='arrow', box=[0, 0, 1, 1], stroke=28, tip=[100, 100], target=[0, 0, 20, 20])]])), 'не упирается')
    assert L.law_marks(man([[dict(kind='arrow', box=[0, 0, 1, 1], stroke=28, tip=[28, 10], target=[0, 0, 20, 20])]])) == []


def t_motto():
    m = [dict(kind='motto', box=[0, 0, 1, 1], alpha=1.0, contrast=12), dict(kind='motto', box=[0, 0, 1, 1], alpha=1.0, contrast=11)]
    assert L.law_motto(man([m] * 100)) == []
    has(L.law_motto(man([m] * 60)), 'виден целиком 1.00 с')
    low = [dict(m[0], contrast=4.0), m[1]]
    has(L.law_motto(man([low] * 100)), 'контраст девиза')


def t_phase_shift():
    rng = np.random.default_rng(1)
    from scipy import ndimage
    im = ndimage.gaussian_filter(rng.random((400, 400)).astype(np.float32) * 255, 2)
    for s in (0.2, 0.5, 1.3):
        b = ndimage.shift(im, (0, s), order=3)
        dx, dy = L.phase_shift(im[100:356, 100:356], b[100:356, 100:356])
        assert abs(abs(dx) - s) < 0.08 and abs(dy) < 0.08, (s, dx, dy)


def t_jitter_v5_red():
    if not V5.exists():
        print('SKIP t_jitter_v5_red: нет', V5)
        return
    j, n = L.jitter(V5, 5.6, 7.8, [502, 712, 758, 968])     # вторая карточка плана 2 (арка) после посадки, «дрейф 6 px» + int()
    assert n > 30 and j > L.JITTER_MAX, (j, n)


def t_spring():
    v = [A.spring(t / 100, 0.6) for t in range(0, 61)]
    assert v[0] == 0 and v[-1] == 1.0
    assert all(b >= a for a, b in zip(v, v[1:])), 'пружина с критическим затуханием — без перелёта и отката'
    assert max(v) <= 1.0
    assert A.spring(0.3, 0.6) > 0.85                 # к половине длительности почти на месте


def t_affine_subpixel():
    """Сдвиг на 0,25 px меняет картинку (доли пикселя, не int), одинаковая поза — одинаковые пиксели."""
    from PIL import Image
    src = Image.new('RGBA', (60, 40), (200, 50, 50, 255)).convert('RGBa')
    p1, x1, y1 = A.affine_patch(src, 100.0, 100.0, 7.0, 1.0, box=(40, 60, 160, 140))
    p2, _, _ = A.affine_patch(src, 100.25, 100.0, 7.0, 1.0, box=(40, 60, 160, 140))
    p3, _, _ = A.affine_patch(src, 100.0, 100.0, 7.0, 1.0, box=(40, 60, 160, 140))
    a1, a2, a3 = (np.asarray(p, np.float32) for p in (p1, p2, p3))
    assert np.abs(a1 - a3).max() == 0
    d = np.abs(a1 - a2).max()
    assert 0 < d < 120, d
    # центр масс альфы сдвинулся на ≈ 0,25 px
    def cx(a):
        w = a[..., 3]
        return (w * np.arange(w.shape[1])[None]).sum() / w.sum()
    assert abs((cx(a2) - cx(a1)) - 0.25) < 0.05, cx(a2) - cx(a1)


def t_stroke_px():
    m = np.zeros((100, 100), bool)
    m[20:80, 40:56] = True                                       # полоса 16 px
    assert 14 <= A.stroke_px(m) <= 18, A.stroke_px(m)
    m2 = np.zeros((100, 100), bool)
    m2[20:80, 40:46] = True                                      # 6 px
    assert A.stroke_px(m2) < 14


def t_icons_thick():
    for k in ('pencil', 'key', 'basket'):
        _, s = A.icon_src(k, 200)
        assert s >= L.STROKE_MIN, (k, s)
        c = A.icon_line_contrast(k, 200)
        assert c is not None and c >= L.CONTRAST_ICON, (k, c)


def t_text_block_margin():
    """Плашка субтитров по реальным границам букв: запас ≥ 10 px у всех слов, включая хвосты գ ց ը ղ պ."""
    from PIL import Image

    class Sc:
        keys = {'գները'}
    words = [dict(w=w, s=0.0, e=0.5) for w in ('Ձեռագիր', 'գները', 'պղըց')]
    fr = Image.new('RGBA', (1080, 1920), (240, 230, 210, 255))
    rec = []
    A.text_block(fr, [words[:2], words[2:]], 5.0, 510, 900, 80, Sc, 'plate', rec=rec)
    e = rec[0]
    assert e['plate_margin'] >= L.PLATE_MARGIN_MIN, e
    # 80 px — крупный текст: ключ #C8412B под белым 4,9:1 ≥ 4,5:1 (советник 18.12); мельче 80 — 7:1
    assert e['size'] >= L.LARGE_TEXT_PX and e['contrast'] >= L.CONTRAST_LARGE, e
    assert L.in_safe(e['box']), e
    rec = []
    A.text_block(fr, [words[:2], words[2:]], 5.0, 510, 900, 72, Sc, 'plate', rec=rec)
    assert rec[0]['contrast'] >= L.CONTRAST_TEXT, rec[0]           # мельче 80 px — тёмная терракота ≥ 7:1


def t_empty_plate():
    """С69: плашка и слово вместе. На каждом кадре проявления слова плашка не опережает слово; пустая плашка 2+ кадра — красный."""
    from PIL import Image

    class Sc:
        keys = {'գները'}
    words = [dict(w='Ձեռագիր', s=1.0, e=1.4), dict(w='գները', s=1.5, e=1.9)]
    for i in range(50, 130):
        fr = Image.new('RGBA', (1080, 1920), (240, 230, 210, 255))
        rec = []
        A.text_block(fr, [words], i / 60, 510, 900, 80, Sc, 'plate', rec=rec)
        assert not any(e.get('empty_plate') for e in rec), (i / 60, rec)
    bad = dict(fps=60, frames=[dict(i=i, t=i / 60, el=[dict(kind='subs', box=[200, 900, 800, 1000], empty_plate=i in (3, 4))]) for i in range(8)])
    assert L.law_empty_plate(bad) and 'С69' in L.law_empty_plate(bad)[0]
    one = dict(fps=60, frames=[dict(i=i, t=i / 60, el=[dict(kind='subs', box=[200, 900, 800, 1000], empty_plate=i == 3)]) for i in range(8)])
    assert not L.law_empty_plate(one)


def t_card_window():
    """Карточка с фото — окно x 105–975, y до 1380 (советник 18.12); текст — строго SAFE."""
    man = dict(frames=[dict(t=0, el=[dict(kind='card', box=[110, 505, 910, 1370], important=True, moving=False)])])
    assert not L.law_safe_window(man)
    man = dict(frames=[dict(t=0, el=[dict(kind='card', box=[100, 505, 910, 1370], important=True, moving=False)])])
    assert L.law_safe_window(man)
    man = dict(frames=[dict(t=0, el=[dict(kind='subs', box=[110, 505, 910, 1370])])])
    assert L.law_safe_window(man)


def t_mean_window():
    """С70 окно смысла x 120–880, y 300–1240 (Нарек 18.12): subject фото, карточка вида «карточка», главная после посадки,
    текст; подложки и главная в полёте — можно за окном; без 'mean' в манифесте (старые сцены) гейт молчит."""
    M = dict(x0=120, y0=300, x1=880, y1=1240)

    def m(el):
        return dict(mean=M, frames=[dict(t=0, el=[el])])
    assert not L.law_mean_window(m(dict(kind='subject', box=[130, 320, 870, 1230], important=True, moving=True)))
    has(L.law_mean_window(m(dict(kind='subject', box=[130, 320, 905, 1230], important=True, moving=True))), 'С70 окно смысла: subject')
    has(L.law_mean_window(m(dict(kind='card', id='hook-card', box=[130, 320, 870, 1250], important=True, moving=True))), 'hook-card')
    has(L.law_mean_window(m(dict(kind='card', id='x', box=[100, 400, 870, 900], important=True, moving=False))), 'card x')
    has(L.law_mean_window(m(dict(kind='subs', box=[200, 956, 860, 1252]))), 'subs')
    assert not L.law_mean_window(m(dict(kind='card', id='u', box=[-100, 1000, 700, 1700], important=False, moving=False)))
    assert not L.law_mean_window(m(dict(kind='card', id='f', box=[100, 400, 990, 900], important=True, moving=True)))
    assert not L.law_mean_window(dict(frames=[dict(t=0, el=[dict(kind='subject', box=[0, 0, 1080, 1920])])]))


def t_mean_fit():
    """look_ac: _into_mean кладёт рамку в окно смысла с запасом, главное на бумаге — над субтитром."""
    cx, cy = A._into_mean(900, 200, 300, 200, bottom=A.PAPER_MAIN_BOTTOM)
    assert cx + 300 <= A.MEAN['x1'] and cy - 200 >= A.MEAN['y0'] and cy + 200 <= A.PAPER_MAIN_BOTTOM
    cx, cy = A._into_mean(500, 770, 100, 100)
    assert (cx, cy) == (500, 770)


def main():
    ok = bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f()
                ok += 1
                print('ok  ', k)
            except Exception:
                bad += 1
                print('FAIL', k)
                traceback.print_exc()
    print(f'{ok}/{ok + bad} зелёных')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
