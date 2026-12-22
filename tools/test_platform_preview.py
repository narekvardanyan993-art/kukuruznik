#!/usr/bin/env python3
"""Тесты tools/platform_preview.py (ролик на iPhone 15 Pro в FB/IG/TikTok/YouTube Shorts):
python3 tools/test_platform_preview.py — без сети; mp4 собирается здесь же из testsrc2 (ffmpeg из _bin)."""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import platform_preview as pp

TMP = Path(tempfile.mkdtemp(prefix='chka-phones-'))
FF = str(ROOT / '_bin/ffmpeg') if (ROOT / '_bin/ffmpeg').exists() else 'ffmpeg'


def _mp4():
    p = TMP / 'src.mp4'
    if not p.exists():
        subprocess.run([FF, '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=1080x1920:d=2:r=30',
                        '-pix_fmt', 'yuv420p', str(p)], check=True)
    return p


def t_crop_math():
    """1080 px при высоте 852/1920 на экране 393 pt: срезается 97 ± 1 px с каждой стороны."""
    assert abs(pp.crop_side_px() - 97) <= 1, pp.crop_side_px()
    x0, y0, x1, y1 = pp.visible_box()
    assert (y0, y1) == (0, 1920)
    assert abs(x0 - 97) <= 1 and abs(x1 - 983) <= 1, (x0, x1)
    assert 884 <= x1 - x0 <= 888, x1 - x0


def t_in_safe():
    assert pp.in_safe((200, 400, 800, 900))               # внутри
    assert not pp.in_safe((200, 400, 960, 900))           # пересекает x = 950
    assert not pp.in_safe((200, 900, 900, 1100))          # ниже 960 и правее 890
    assert pp.in_safe((700, 400, 920, 950))               # выше 960, x = 920 — можно
    assert pp.in_safe((130, 290, 890, 1250))              # ровно по краям
    assert not pp.in_safe((120, 400, 500, 600))           # левее 130
    assert not pp.in_safe((200, 280, 500, 600))           # выше 290
    assert not pp.in_safe((200, 1000, 500, 1260))         # ниже 1250


def t_app_zones_sane():
    """Зоны всех приложений — в видимой части; кнопки и подпись не залезают в безопасное окно."""
    vx0, vy0, vx1, vy1 = pp.visible_box()
    for app in pp.APP_ORDER:
        zs = pp.app_zones(app)
        assert len(zs) >= 8, (app, len(zs))
        for x0, y0, x1, y1 in zs:
            assert vx0 <= x0 < x1 <= vx1 and vy0 <= y0 < y1 <= vy1, (app, (x0, y0, x1, y1))
        mx0, my0, mx1, my1 = pp.MEAN
        for kind, (x0, y0, x1, y1), a in pp._zones(app):
            if kind in ('icon', 'thumb'):           # кнопки справа (Нарек 18.12: от y ≈ 700) — правее окна смысла
                assert x0 > mx1 and y0 >= pp.UI_RIGHT_Y, (app, kind, x0, y0)
                assert x0 >= pp.UI_RIGHT_X and y1 <= pp.APPS[app]['nav'][0], (app, kind)
            if kind in ('text', 'progress'):
                assert y0 >= pp.SAFE['y1'] and y0 >= my1, (app, kind, y0)
            if kind == 'block':                     # реальная площадь интерфейса не заходит в окно смысла
                assert x1 <= mx0 or x0 >= mx1 or y1 <= my0 or y0 >= my1, (app, (x0, y0, x1, y1))
        top = pp.APPS[app]['top']
        assert top[1] <= pp.SAFE['y0'] and top[1] <= my0, (app, top)
        b = pp.ui_blocks(app)
        assert b['right'][:2] == (900, 700) and b['top'][3] == 290 and b['bottom'][1] == 1250, b
    assert pp.in_mean((120, 300, 880, 1240)) and not pp.in_mean((120, 300, 881, 1240)) and not pp.in_mean((119, 300, 880, 1000))
    assert pp.CENTER == (500, 770)


def t_pick_times():
    assert pp.pick_times('x.mp4', times=[1, 2.5]) == [1.0, 2.5]
    pj = TMP / 'plans.json'
    pj.write_text(json.dumps([[0, 2], {'start': 2, 'end': 4}, {'a': 4, 'b': 5}]))
    assert pp.pick_times('x.mp4', plans=pj) == [1.0, 3.0, 4.5]
    assert pp._cap(list(range(20)), 8) == [0, 3, 5, 8, 11, 14, 16, 19]


def t_end_to_end():
    """testsrc2 1080×1920 2 с → лист: файл есть, размер как sheet_size, ≤ 3000 px шириной; CLI тоже."""
    mp4 = _mp4()
    out = TMP / 'phones.jpg'
    pp.render_sheet(mp4, out, [0.5, 1.5])
    im = Image.open(out)
    assert im.size == pp.sheet_size(2), (im.size, pp.sheet_size(2))
    assert im.size[0] <= 3000
    ts = pp.pick_times(mp4)                               # автопоиск склеек: хотя бы один кадр, не больше 8
    assert 1 <= len(ts) <= pp.MAX_FRAMES and all(0 <= t <= 2 for t in ts), ts
    assert pp.main([str(mp4), '--times', '1.0']) == 0
    cli = TMP / 'src-phones.jpg'
    assert cli.is_file() and Image.open(cli).size == pp.sheet_size(1)


def t_feed_window():
    """Окно смысла 126e: 886×1350 по центру; лента — 4:5; лист по готовым кадрам собирается."""
    from PIL import Image
    x0, y0, x1, y1 = pp.WIN
    assert (x1 - x0, y1 - y0) == (886, 1350) and (x0 + x1) / 2 == 540 and (y0 + y1) / 2 == 960, pp.WIN
    assert abs((pp.VW / (pp.FEED_Y[1] - pp.FEED_Y[0])) - 0.8) < 1e-9
    scr = pp.feed_screen(Image.new('RGB', (pp.VW, pp.VH), (200, 100, 50)))
    assert scr.size == (round(pp.visible_w()), pp.VH)
    out = pp.render_sheet_feed([('a', Image.new('RGB', (pp.VW, pp.VH), (10, 20, 30)))], Path(TMP) / 'feed.jpg', 't')
    assert Path(out).exists()


def t_look_ac_win_math():
    """look_ac frame=win: прежний кадр 1080×1920 целиком в окне; продление края — шов без скачка, сам снимок не тронут."""
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import look_ac as la
    a, b = la._map_full(0, 0), la._map_full(la.W, la.H)
    assert a[0] >= la.WIN['x0'] - 0.5 and a[1] >= la.WIN['y0'] - 0.5 and b[0] <= la.WIN['x1'] + 0.5 and b[1] <= la.WIN['y1'] + 0.5, (a, b)
    arr = np.zeros((la.H, la.W, 3), np.uint8)
    arr[300:1600, :] = np.linspace(0, 255, la.W, dtype=np.uint8)[None, :, None]
    ex = la.extend_edges(arr, 0, 300, la.W, 1600)
    assert (ex[300:1600] == arr[300:1600]).all()                         # главное не тронуто
    assert np.abs(ex[299].astype(int) - arr[300].astype(int)).max() <= 3   # шов: соседняя строка — отражение края


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('t_') and callable(v)]
    bad = skipped = 0
    for t in tests:
        try:
            t()
            print(f'ok   {t.__name__}')
        except ModuleNotFoundError as e:    # T12: нет пакета среды (scipy) — пропуск, а не красный
            if e.name not in ('scipy',):
                bad += 1
                print(f'FAIL {t.__name__}: {type(e).__name__}: {e}')
                continue
            skipped += 1
            print(f'пропущено {t.__name__}: нет модуля {e.name}')
        except Exception as e:      # noqa: BLE001
            bad += 1
            print(f'FAIL {t.__name__}: {type(e).__name__}: {e}')
    shutil.rmtree(TMP, ignore_errors=True)
    print(f'{len(tests) - bad - skipped}/{len(tests)} зелёных' + (f', пропущено {skipped}' if skipped else ''))
    sys.exit(1 if bad else 0)
