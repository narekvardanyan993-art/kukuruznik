#!/usr/bin/env python3
"""Тесты П6 «Скорость и интерфейс» (без браузера): панель и плашка в e2/src/core/ui.js сходятся с разметкой e2/page.html, предзагрузка первого кадра
берёт те же файлы, что движок, G12 и замер скорости подключены в станок, миниатюра дня не считается, часы — только в core/clock.js (G6а).
Зелёный путь и красные случаи (поломанная копия обязана покраснеть). Браузерные проверки — G12 и `stanok.py perf` на Маке.

  python3 tools/test_stanok_p6.py            # код выхода 0 — зелёные
"""
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stanok                          # noqa: E402
import build_engine                    # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
E2 = ROOT / 'e2'
UI = (E2 / 'src/core/ui.js').read_text(encoding='utf-8')
PAGE = (E2 / 'page.html').read_text(encoding='utf-8')
OK, BAD = [], []
# элементы, которые создают сами эффекты (postcard, hotspots …): id в JS, не в page.html (T16: cardCfg с открытки e2.0.104)
_JS = '\n'.join(p.read_text(encoding='utf-8') for p in sorted((E2 / 'src').rglob('*.js')))
JS_IDS = set(re.findall(r"\.id = '(\w+)'", _JS)) | set(re.findall(r"\bel\('\w+', '(\w+)'", _JS))   # el(tag, id) в hotspots.js


def t(name, fn):
    try:
        fn()
        OK.append(name)
    except AssertionError as e:
        BAD.append('%s: %s' % (name, e))


def ids_in_ui(src):
    return set(re.findall(r"\$\('(\w+)'\)", src))


def ids_in_page(html):
    return set(re.findall(r'id="(\w+)"', html))


def test_ids_match():
    missing = ids_in_ui(UI) - ids_in_page(PAGE) - JS_IDS   # cardBtn, hsPopup, cardCfg … создают эффекты (postcard, hotspots)
    assert not missing, 'ui.js ждёт элементы, которых нет в page.html: %s' % sorted(missing)


def test_ids_red():
    broken = PAGE.replace('id="panelScrim"', 'id="panelScrimX"')
    assert ids_in_ui(UI) - ids_in_page(broken) - JS_IDS, 'потеря #panelScrim не замечена'


def test_buttons_for_old_gates():
    for sel in ('data-tod="day"', 'data-tod="sunset"', 'data-tod="night"', 'data-wx="snow"', 'data-wx="rain"', 'data-show'):
        assert sel in PAGE, 'нет кнопки %s (G7 нажимает её по этому селектору)' % sel
    # стрелки кадров ‹ › с меню «Камера» (e2.0.66) рисует ui.js сам, data-go ставится там (T16: тест догнал код)
    assert "b.setAttribute('data-go', String(q[0]))" in UI or ('data-go="-1"' in PAGE and 'data-go="1"' in PAGE), 'нет стрелок кадров data-go'
    assert re.search(r'id="panel"[^>]*>(?:(?!id="bar").)*data-tod="day"', PAGE, re.S), 'кнопки времени суток должны лежать внутри #panel'


def test_translations():
    for k in ('day', 'sunset', 'night', 'snow', 'rain', 'show', 'menu', 'stop', 'prev', 'next'):
        m = re.search(r"\b%s: \{ hy: '([^']+)', ru: '([^']+)', en: '([^']+)' \}" % k, UI)
        assert m and all(m.groups()), 'нет перевода «%s» на hy/ru/en' % k


def test_plate_rules():
    # 2,4 с один раз за заход — решение после G12 (ui.js: «было 3 с и на каждой смене кадра»); старое — красный случай ?break=plate-old
    assert 'PLATE_MS = plateOld ? 3000 : 2400' in UI and 'plateUntil = E2.Clock.now() + PLATE_MS' in UI, 'плашка не 2,4 с'
    assert re.search(r'#plate \{[^}]*transition: opacity 300ms', PAGE), 'плашка гаснет не за 300 мс'
    assert 'place(tag' in UI and 'place(plate' in UI, 'плашка и бирка должны выбирать место по изюминкам'
    assert 'busy()' in UI and 'show0.run' in UI, 'плашка должна прятаться во время шоу'


def panel_open_ms(page):
    """Длительность открытия шторки меню (мс). С e2.0.17: появляется сразу, поднимается только transform-ом; закрытие — без перехода."""
    m = re.search(r'body\.panel-open #panel \{[^}]*transition: transform (\d+)ms', page)
    return int(m.group(1)) if m else None


def retired_test_panel_timings():   # СНЯТ T16, см. RETIRED
    o = panel_open_ms(PAGE)
    assert o is not None, 'не нашли переход открытия панели'
    assert o <= 450, 'панель открывается дольше бюджета (§5.4: вся анимация ≤ 450 мс)'
    c = re.search(r'\n  #panel \{[^}]*?transition: (none|transform (\d+)ms)', PAGE)
    assert c, 'не нашли переход закрытия панели'
    assert c.group(1) == 'none' or int(c.group(2)) <= 0.6 * o + 1, 'закрытие должно быть ≤ 60 % открытия'


def retired_test_panel_open_anim():   # СНЯТ T16, см. RETIRED
    """e2.0.20 (отзыв Нарека 19.11): шторка не «просто появляется» — заметный подъём ≤ 300 мс, только transform (opacity шторки стоила G12 ×4 до 491 мс)."""
    m = re.search(r'body\.panel-open #panel \{[^}]*transition: ([^;]+);', PAGE)
    assert m, 'не нашли переход открытия панели'
    parts = dict((p.split()[0], int(p.split()[1][:-2])) for p in m.group(1).split(','))
    assert set(parts) == {'transform'}, 'открытие шторки — только transform: %s' % parts
    assert 200 <= parts['transform'] <= 300, 'подъём должен быть заметным и ≤ 300 мс: %s' % parts
    rest = re.search(r'\n  #panel \{[^}]*\}', PAGE).group(0)
    d = re.search(r'translate\(-50%, (\d+)px\)', rest)
    assert d and int(d.group(1)) >= 18, 'в закрытом виде шторка должна стоять ниже (откуда выезжает) на ≥ 18 px'


def retired_test_timing_red():   # СНЯТ T16, см. RETIRED
    m = re.search(r'(body\.panel-open #panel \{[^}]*transition: transform )(\d+)ms', PAGE)
    assert m, 'в тесте не нашли, что замедлять'
    slow = PAGE[:m.start(2)] + '900' + PAGE[m.end(2):]
    assert panel_open_ms(slow) == 900 and panel_open_ms(slow) > 450, 'медленная панель не распознана'


def test_preload_matches_engine():
    m = re.search(r"var keys = \[([^\]]*)\]", PAGE)
    page_keys = set(re.findall(r"'(\w+)'", m.group(1)))
    # что грузит первый кадр: parallax.frameFiles (color, depth, bg, building, env, win) + lights; ветер (crown, windfield) — условно
    px = (E2 / 'src/fx/parallax.js').read_text(encoding='utf-8')
    for k in re.findall(r'f\.files\.(\w+)', re.search(r'frameFiles: function \(f\) \{ return \{[^\n]*', px).group(0)):
        assert k in page_keys, 'предзагрузка не знает файла «%s», который первый кадр грузит' % k
    assert 'lights' in page_keys and "'crown', 'windfield'" in PAGE
    assert re.search(r"/\[\?&\]n=/", PAGE), 'личная ссылка ?n= — другой первый кадр, предзагрузку надо пропускать'
    assert "l.crossOrigin = 'anonymous'" in PAGE and "l.as = 'fetch'" in PAGE, 'режим предзагрузки должен совпадать с fetch воркера'


def test_thumb_off():
    prep = (E2 / 'src/core/prep.js').read_text(encoding='utf-8')
    assert 'var thumb = makeThumbBlob' not in prep, 'миниатюра дня снова считается (в e2 её никто не читает)'
    for p in (E2 / 'src').rglob('*.js'):
        if p.name != 'prep.js':
            assert '.thumb' not in p.read_text(encoding='utf-8'), '%s читает thumb' % p.name


def test_clock_only():
    probs = stanok.gate_g6a(E2)
    assert not probs, 'часы и случайность вне core/clock.js: %s' % probs[:3]


def test_gate_registered():
    s = (ROOT / 'tools/stanok.py').read_text(encoding='utf-8')
    dflt = s.split("gates = opt.get('gate', '")[1].split("'")[0].split(',')   # список гейтов check по умолчанию (новый гейт не ломает тест)
    assert 'G12' in dflt, 'G12 не в списке гейтов по умолчанию'
    assert 'G12_CASES' in s and 'def selftest_g12' in s and "if 'G12' in gates:" in s
    assert "E2.brk('panel-slow')" in UI and "E2.brk('plate-cover')" in UI, 'красные случаи G12 должны жить в ui.js'
    assert ' perf,' in s.split('COMMANDS = ')[1].split('\n')[0], 'perf нет в списке команд'
    for f in ('stanok_g12.mjs', 'stanok_perf.mjs'):
        assert (ROOT / 'tools' / f).is_file()


def test_g7_taps_through_panel():
    g7 = (ROOT / 'tools/stanok_g7.mjs').read_text(encoding='utf-8')
    assert "closest('#panel')" in g7 and "tapAt('#menuBtn')" in g7, 'G7 должен открывать панель настоящим тапом по меню'
    assert '#plate.on' in g7 and '#plateTag.on' in g7, 'G7 должен проверять плашку и бирку на пересечение с изюминками'


def test_engine_built():
    probs = build_engine.check()
    assert not probs, 'движок не собран: %s' % probs


def test_page_builds():
    tmp = Path(tempfile.mkdtemp(prefix='p6-'))
    page = stanok.build('tests/pogos-petros', tmp, quiet=True)
    h = (tmp / page / 'index.html').read_text(encoding='utf-8')
    assert 'id="menuBtn"' in h and 'id="plate"' in h and 'E2_BUILDING' in h
    c = json.loads(re.search(r'window.E2_BUILDING = (\{.*?\});\n?</script>', h, re.S).group(1))
    f = c['frames'][0]['files']
    for k in ('color', 'depth', 'bg', 'building', 'env', 'win'):
        assert f.get(k) and '?v=' in f[k], 'в собранной странице у первого кадра нет «%s» с ?v=' % k
    assert c['frames'][0].get('caption', {}).get('hy'), 'у первого кадра нет подписи hy (плашка)'
    assert c['meta']['title']['hy'], 'нет названия здания для плашки'


RETIRED = {   # T16: снято с причиной (не удалено). Шторку #panel меню e2.0.66 «Камера» (решение Нарека 07.12) заменило окно:
    # движение даёт #menuShade (transform var(--mf-in)), #panel только проявляется opacity 160 мс. Время открытия меряет G12 в живом Chrome.
    'test_panel_timings': 'старая шторка #panel с transform — заменена меню «Камера» e2.0.66; время открытия меряет G12',
    'test_panel_open_anim': 'то же: подъём #panel ≤ 300 мс transform-ом больше не устройство меню',
    'test_timing_red': 'красный случай для снятого test_panel_timings',
}
for n in RETIRED:
    print('  снят  %s: %s' % (n, RETIRED[n]))
for n, fn in list(globals().items()):
    if n.startswith('test_') and callable(fn):
        t(n, fn)
for n in OK:
    print('  ок   ' + n)
for b in BAD:
    print('  КРАСНЫЙ ' + b)
print('П6: %d зелёных, %d красных' % (len(OK), len(BAD)))
sys.exit(1 if BAD else 0)
