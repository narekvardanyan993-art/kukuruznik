#!/usr/bin/env python3
"""Тесты гейта G16 «ни один слой не пропадает» и починки e1.64 (баг 16.11: будка Погоса пропадала на «Закате» и «Ночью» в снег и дождь).
  python3 tools/test_stanok_g16.py            # код выхода 0 — зелёные
Chrome здесь не нужен: гейт в браузере и его красные случаи гоняет stanok.py check --gate G16 --selftest.
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import building_schema  # noqa: E402

STANOK = (ROOT / 'tools/stanok.py').read_text(encoding='utf-8')
ACTORS = (ROOT / 'e2/src/fx/actors.js').read_text(encoding='utf-8')
E1 = (ROOT / 'engine/viewer.js').read_text(encoding='utf-8')
POGOS = 'tests/pogos-petros'


def test_gate_registered():
    dflt = STANOK.split("gates = opt.get('gate', '")[1].split("'")[0].split(',')
    assert 'G16' in dflt, 'G16 не в списке гейтов check по умолчанию'
    assert 'G16_CASES' in STANOK and 'def selftest_g16' in STANOK and "if 'G16' in gates:" in STANOK
    assert STANOK.count("gate_clock('G16") == 2, 'G16 должен идти и в check, и в самопроверке'
    assert (ROOT / 'tools/stanok_g16.mjs').is_file()
    g = STANOK.split('def g16_run(')[1].split('\ndef ')[0]
    assert "STANOK_G16_CAP', '180'" in STANOK and 'cap=G16_RUN_CAP_S' in g, 'один запуск Chrome гейта G16 — не дольше 3 мин'
    assert 'for fr in fl:' in g, 'G16 — запуск Chrome на каждый кадр (весь дом в 3 мин не влезает)'


def test_red_cases_live_in_engine():
    """Каждый красный случай G16 — настоящая поломка в исходниках e2 и в собранном viewer.js (гейт не верит словам движка)."""
    built = (ROOT / 'e2/viewer.js').read_text(encoding='utf-8')
    for q in ("E2.brk('actors-version')", "E2.brk('actors-sunset')"):
        assert q in ACTORS, q + ' нет в e2/src/fx/actors.js'
        assert q in built, q + ' нет в собранном e2/viewer.js (пересобрать: python3 tools/build_engine.py)'
    for case in STANOK.split('G16_CASES = [')[1].split(']\n')[0].split("('break=")[1:]:
        name = case.split("'")[0]
        assert "E2.brk('%s')" % name in ACTORS, 'красный случай G16 break=%s не живёт в actors.js' % name


def test_gate_compares_combinations():
    """Гейт берёт кнопки со страницы и перебирает СОЧЕТАНИЯ (время × погода), а не состояния поодиночке, и сравнивает с героем и без в один миг."""
    g = (ROOT / 'tools/stanok_g16.mjs').read_text(encoding='utf-8')
    assert "querySelectorAll('[data-tod]')" in g and "querySelectorAll('[data-wx]')" in g
    assert 'for (const w of WXS)' in g and 'for (const t of TODS)' in g
    assert "__e2.off('actors', true)" in g
    assert 'KEEP * ref.vis' in g
    # с e2.0.27 Chrome/WebKit запускает stanok_gwk.launchBrowser, сторож ставится там под именем гейта (T16: тест догнал код)
    assert "launchBrowser(opt, 'G16'" in g and "from './stanok_gwk.mjs'" in g
    w = (ROOT / 'tools/stanok_gwk.mjs').read_text(encoding='utf-8')
    assert "from './stanok_guard.mjs'" in w and 'guard(b, name)' in w and 'guard(null, name)' in w


def test_e1_weather_pose_toned():
    """e1.64: погодная поза пишется тоном в закат и ночь, радуга — нет; «мокро» — доля от уровня дождя здания."""
    assert (ROOT / 'engine/VERSION').read_text().strip() >= 'e1.64'
    assert 'function poseWxTone(c)' in E1 and "c.wx !== 'after'" in E1.split('function poseWxTone(c)')[1].split('\n')[0]
    assert 'st.actors.filter(function (A) { return poseWxTone(A.cfg) && !A.vid; })' in E1, 'погодная картинка не пишется в версии'
    assert 'if (st.tone || st.wxTone) poseToneWrite(f, st);' in E1
    assert 'wx.cur[2] / wetL' in E1, 'вес дождя позы — от уровня дождя здания (иначе будка на 80 %)'


def _pogos():
    return json.loads((ROOT / POGOS / 'building.json').read_text(encoding='utf-8'))


def _pose(b, frame, src):
    for a in b['frames'][frame]['poses']['actors']:
        if src in (a.get('srcs') or []):
            return a
    raise AssertionError('нет позы ' + src)


def test_schema_tone():
    b = _pogos()
    assert not building_schema.validate(POGOS, b, ROOT), 'настоящий building.json Погоса должен проходить схему'
    assert _pose(b, 5, 'show_wx_f_fountain_snow.png').get('tone') is False, 'фонтан ночью — ночной рисунок (тон дал бы призрак струй)'
    bad = copy.deepcopy(b)
    _pose(bad, 5, 'show_wx_f_fountain_snow.png')['tone'] = 'нет'
    assert any('.tone' in e for e in building_schema.validate(POGOS, bad, ROOT)), 'tone не булево — схема обязана покраснеть'
    bad2 = copy.deepcopy(b)
    a = bad2['frames'][0]['poses']['actors'][0]
    assert not a.get('wx')
    a['tone'] = False
    assert any('.tone' in e for e in building_schema.validate(POGOS, bad2, ROOT)), 'tone у не погодной позы — схема обязана покраснеть'


if __name__ == '__main__':
    bad = 0
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ок     ', name)
            except AssertionError as e:
                bad += 1
                print('  КРАСНЫЙ %s: %s' % (name, e))
    print('ИТОГ: все тесты зелёные' if not bad else 'G16: %d красных' % bad)
    sys.exit(1 if bad else 0)
