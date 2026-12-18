#!/usr/bin/env python3
"""Тесты задачи «эталоны Нарека 18.12»: тень слоями в look_ac, фоны bg_variants, выбор адреса в ref_fetch, разбор ref_sheet.
  python3 tools/test_n1812.py"""
import json, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import look_ac as L  # noqa: E402
import bg_variants as B  # noqa: E402


def _card_frame(mode):
    L.SHADOW_MODE = mode
    fr = Image.new('RGBA', (L.W, L.H), (240, 235, 225, 255))
    src = Image.new('RGBA', (400, 300), (250, 248, 240, 255))
    L.put_card(fr, src, 540, 900, 0.0, 1.0)
    return np.asarray(fr.convert('L'), np.float32)


def t_shadow_default_unchanged():
    """без ключа сцены — прежняя одна тень (старые сцены рисуются как раньше)"""
    S = json.loads((ROOT / 'content/scenes/g-afrikyan.json').read_text(encoding='utf-8'))
    assert 'shadow' not in S
    L.SHADOW_MODE = 'layered'
    L.Scene(S, 60)
    assert L.SHADOW_MODE == 'one'
    L.Scene(dict(S, shadow='layered'), 60)
    assert L.SHADOW_MODE == 'layered'


def t_shadow_layers_contact_and_wide():
    """слоями (профиль под нижним краем карточки, низ = y 1050): у самого края не светлее прежней (контакт),
    к 20 px спадает быстрее (узкий контактный слой), а хвост на 60–80 px длиннее (широкий общий слой)"""
    one, lay = _card_frame('one'), _card_frame('layered')
    bg = 0.299 * 240 + 0.587 * 235 + 0.114 * 225
    d = lambda a, dy: bg - a[1050 + dy, 540]
    assert d(lay, 1) >= d(one, 1), (d(lay, 1), d(one, 1))
    assert d(lay, 20) < d(one, 20), (d(lay, 20), d(one, 20))
    assert d(lay, 60) > d(one, 60) + 2 and d(lay, 80) > d(one, 80) + 2, (d(lay, 60), d(one, 60), d(lay, 80), d(one, 80))
    assert d(lay, 1) < 0.5 * bg, 'тень мягкая, не чёрная'


def t_bg_variants_calm_outside_window():
    """фоны: снаружи окна смысла — спокойно (без важного): перепад яркости в полосах слева/справа ≤ 12 % от среднего,
    а карточка и плашка проходят проверку окна в compose (assert)"""
    for name, label, fn in B.VARIANTS:
        f = fn(0.0)
        assert f.shape == (1920, 1080, 3)
        g = f.mean(2)
        for band in (g[:, :90], g[:, 990:], g[1300:, :]):
            assert band.std() / band.mean() <= 0.12, (name, band.std() / band.mean())
        im = B.compose(f, name)
        assert im.size == (1080, 1920)


def t_bg_variants_differ():
    """три варианта действительно разные (не один фон трижды)"""
    a, b, c = (fn(0.0).mean(2) for _, _, fn in B.VARIANTS)
    for x, y in ((a, b), (a, c), (b, c)):
        assert np.abs(x - y).mean() > 3


def t_bg_motion_slow():
    """движение фона (если будет выбран) медленное: за 1/60 с сдвиг ≤ 0,5 ед. яркости в среднем (R30: мотив ≤ 30 px/с)"""
    for name, _, fn in B.VARIANTS:
        d = np.abs(fn(0.0) - fn(1 / 60)).mean()
        assert d <= 0.5, (name, d)


def t_ref_fetch_pick():
    """ref_fetch: заставка-логотип TikTok (статика площадки) не выбирается; из mp4 — с большим разрешением; иначе HLS"""
    js = ("import('./tools/ref_fetch.mjs').then(m => { const r = [];"
          "r.push(m.pickVideo(['https://sf16-website-login.neutral.ttwstatic.com/obj/tiktok_web_login_static/x/playback1.mp4',"
          "'https://v16-webapp-prime.tiktok.com/video/tos/alisg/abc/?a=1988&mime_type=video_mp4']));"
          "r.push(m.pickVideo(['https://v1.pinimg.com/videos/mc/720p/aa.mp4','https://v1.pinimg.com/videos/mc/240p/aa.mp4']));"
          "r.push(m.pickVideo(['https://v1.pinimg.com/videos/mc/hls/aa.m3u8']));"
          "r.push(m.pickVideo(['https://x.com/logo.mp4']));"
          "r.push([m.site('https://www.pinterest.com/pin/1/'), m.site('https://www.tiktok.com/@a/video/1'), m.CAPTCHA.test('Подтвердите, что вы человек')]);"
          "console.log(JSON.stringify(r)); })")
    out = subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r[0]['url'].startswith('https://v16-webapp-prime'), r[0]
    assert '720p' in r[1]['url'], r[1]
    assert r[2]['kind'] == 'hls', r[2]
    assert r[3] is None, r[3]
    assert r[4] == ['pinterest', 'tiktok', True], r[4]


def t_ref_sheet_cuts_and_motion():
    """ref_sheet: на синтетике рез находится в нужную секунду, стоящие кадры — пауза движения"""
    import ref_sheet as RS
    fr = np.zeros((60, 16, 9, 3), np.float32)
    fr[:30] = 30
    fr[30:] = 220
    cuts, diff = RS.cuts_and_motion(fr, 30)
    assert cuts == [1.0], cuts
    assert diff[:29].max() < 0.4 and diff[29] > 100


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f(); print('ok  ', k)
            except Exception as e:  # noqa: BLE001
                bad += 1; print('FAIL', k, type(e).__name__, e)
    print('итог:', 'ЗЕЛЁНЫЙ' if not bad else f'КРАСНЫХ {bad}')
    sys.exit(1 if bad else 0)
