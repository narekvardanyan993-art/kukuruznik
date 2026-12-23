#!/usr/bin/env python3
"""Тесты П5 «Переезд» (без браузера): migrate Погоса v1 → v2 полностью, продажа надписи v1 → v2 (sale_sync), гейт G15
(данные страницы e2 = CONFIG e1.62), схема точек / надписей / продажи / открытки, библиотека открытки e2/lib = e1.62 байт в байт,
модули e2 в собранном движке. Зелёный путь и красные случаи.

  python3 tools/test_stanok_p5.py            # все тесты; код выхода 0 — зелёные
Всё идёт во временных копиях здания (кадры — ссылками): настройки Погоса в репозитории не трогаются (в конце сверяется sha256)."""
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stanok                          # noqa: E402
import stanok_schema                   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
B = 'tests/pogos-petros'
SRC = ROOT / B
E2 = ROOT / 'e2'
SALE = {'id': 'p5-narek', 'frame': 'pogos_b', 'u': 0.26, 'v': 0.84, 'text': 'NAREK', 'year': '2026', 'layer': 'bg', 'note': 'место B1'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def copy_building():
    """Копия папки здания: building.json, building.e2.json, migration-allowed.json — файлами, кадры — ссылкой на папку."""
    tmp = Path(tempfile.mkdtemp(prefix='p5-')) / 'pogos-petros'
    tmp.mkdir()
    for n in ('building.json', stanok.CFG_NAME, 'migration-allowed.json'):
        if (SRC / n).is_file():
            (tmp / n).write_bytes((SRC / n).read_bytes())
    os.symlink(SRC / 'frames', tmp / 'frames')
    return tmp


def red(fn, *words):
    try:
        fn()
    except SystemExit as e:
        msg = str(e)
        assert all(w in msg for w in words), 'нет «%s» в сообщении: %s' % (' / '.join(words), msg[:300])
        return msg
    raise AssertionError('ожидалась остановка с «%s», а прошло' % ' / '.join(words))


def sell(tb, n=1):
    """Продажа, как её пишет доставка (stanok insert --inscription / deliver_inscription): в building.json v1 — inscriptions += …, sale.left −= 1."""
    p = tb / 'building.json'
    b = json.loads(p.read_text(encoding='utf-8'))
    for i in range(n):
        b.setdefault('inscriptions', []).append(dict(SALE, id='p5-narek-%d' % i, note='место %s' % ['B1', 'A1', 'C1'][i]))
        b['sale']['left'] -= 1
    p.write_text(json.dumps(b, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return b


def test_migrate_full():
    """Погос v1 → v2: перенесено всё верхнего уровня и точки кадров; notYet без hotspots; второй прогон — те же байты."""
    tb = copy_building()
    stanok.migrate(str(tb))
    v1 = json.loads((tb / 'building.json').read_text(encoding='utf-8'))
    out = json.loads((tb / stanok.CFG_NAME).read_text(encoding='utf-8'))
    for k in stanok.TOP_MOVED:
        if k in v1:
            assert out.get(k) == v1[k], 'ключ %s не перенесён как есть' % k
    for f1, f2 in zip(v1['frames'], out['frames']):
        assert f2['effects']['hotspots']['list'] == f1['hotspots'], 'точки кадра %s' % f1['name']
    assert 'frames[].hotspots' not in out['notYet'], out['notYet']
    # с e2.0.19 плашка (look.captions → подписи кадров) и «Во время праздника» (postcard.show) переносятся, в notYet их нет
    # (stanok.migrate; T16: тест догнал код — раньше требовал, чтобы они висели в notYet)
    assert 'look.captions' not in out['notYet'] and 'postcard.show' not in out['notYet'], out['notYet']
    for f1, f2 in zip(v1['frames'], out['frames']):
        assert bool(f2.get('caption')) == bool(f1.get('caption')), 'подпись кадра %s не перенесена' % f1['name']
    if (v1.get('postcard') or {}).get('show') is not None:
        assert out['postcard']['show'] == v1['postcard']['show'], 'postcard.show не перенесён'
    first = (tb / stanok.CFG_NAME).read_bytes()
    stanok.migrate(str(tb))
    assert (tb / stanok.CFG_NAME).read_bytes() == first, 'migrate не воспроизводим'
    # СНЯТО T16: «то же, что лежит в репозитории». tests/pogos-petros/building.e2.json с e2.0.2x правят руками
    # (герои пересняты, tilt/crop, sky.drift, intro) — это уже рабочий конфиг e2, а migrate — разовый перенос v1.
    # Перегнать migrate поверх стёрло бы эту работу; сравнение байтов осталось выше (второй прогон = те же байты).
    rep = json.loads((SRC / stanok.CFG_NAME).read_text(encoding='utf-8'))
    assert rep['id'] == out['id'] and len(rep['frames']) == len(out['frames']), 'building.e2.json и migrate — разные здания'


def test_sale_migrates():
    """Проданная надпись в v1 → migrate несёт её в e2; G15 зелёный; кадр надписи на e2 тот же, что у e1.62 (ссылка ?n=)."""
    tb = copy_building()
    sell(tb, 2)
    stanok.migrate(str(tb))
    out = json.loads((tb / stanok.CFG_NAME).read_text(encoding='utf-8'))
    assert [x['id'] for x in out['inscriptions']] == ['p5-narek-0', 'p5-narek-1'] and out['sale']['left'] == 6
    site = Path(tempfile.mkdtemp(prefix='p5-site-'))
    page = stanok.build(str(tb), site, quiet=True)
    probs, note = stanok.gate_g15(str(tb), site, page)
    assert not probs, probs
    cfg = stanok.page_config(site, page)[0]
    e1 = stanok.e1_page_data(json.loads((tb / 'building.json').read_text(encoding='utf-8')))
    assert e1['inscr'] == {'p5-narek-0': 'pogos_b', 'p5-narek-1': 'pogos_b'} == stanok.e2_page_data(cfg)['inscr']
    assert 'insc:p5-narek-0' in stanok.e2_page_data(cfg)['texts']
    assert cfg['inscriptions'][0]['spot'] == 'B1' and 'inscriptions' in cfg['effectsOn']


def test_sale_sync():
    """Доставка пишет в v1 → sale_sync переносит только inscriptions и sale; рассинхрон (left не уменьшен) — остановка, файл e2 не тронут."""
    tb = copy_building()
    before = json.loads((tb / stanok.CFG_NAME).read_text(encoding='utf-8'))
    sell(tb)
    assert stanok.sale_sync(str(tb))
    after = json.loads((tb / stanok.CFG_NAME).read_text(encoding='utf-8'))
    assert after['inscriptions'][0]['id'] == 'p5-narek-0' and after['sale']['left'] == before['sale']['left'] - 1
    assert list(after).index('inscriptions') < list(after).index('text'), 'надписи встали не на своё место'
    assert {k: v for k, v in after.items() if k not in stanok.SALE_FIELDS} == {k: v for k, v in before.items() if k not in stanok.SALE_FIELDS}, 'sale_sync тронул не только продажу'
    p = tb / 'building.json'
    b = json.loads(p.read_text(encoding='utf-8'))
    b['inscriptions'].append(dict(SALE, id='p5-two', note='место A2'))       # продажа без left −= 1
    p.write_text(json.dumps(b, ensure_ascii=False), encoding='utf-8')
    keep = (tb / stanok.CFG_NAME).read_bytes()
    red(lambda: stanok.sale_sync(str(tb)), 'ОШИБКА building.json', 'рассинхрон')
    assert (tb / stanok.CFG_NAME).read_bytes() == keep, 'красная запись дошла до диска'


def test_g15_red():
    """G15 краснеет: продажа в v1 не перенесена; надпись с id, который не откроется по ?n=."""
    tb = copy_building()
    sell(tb)
    site = Path(tempfile.mkdtemp(prefix='p5-site-'))
    page = stanok.build(str(tb), site, quiet=True)
    probs, _ = stanok.gate_g15(str(tb), site, page)
    assert any('≠ building.json v1' in q for q in probs), probs
    for name, case, ok in stanok.selftest_g15(B):
        assert ok, 'самопроверка G15 не покраснела: %s' % case


def test_schema_red():
    """Схема: точка без текста, надпись на чужом кадре, id не для ?n=, продано дважды, sale вне порядка, адрес открытки."""
    good = json.loads((SRC / stanok.CFG_NAME).read_text(encoding='utf-8'))
    fd = SRC / 'frames'
    stanok_schema.resolve(json.loads(json.dumps(good)), fd)
    cases = stanok.p5_bad_configs(good, lambda fn: (lambda b: (fn(b), b)[1])(json.loads(json.dumps(good))))
    assert len(cases) == 8, len(cases)
    for name, bad, expect in cases:
        red(lambda: stanok_schema.resolve(bad, fd), 'ОШИБКА building.json', expect)


def test_lib_copy():
    """Библиотека открытки e2/lib — копия e1.62 байт в байт; правка копии без оригинала — красный G5."""
    assert not stanok.lib_check(), stanok.lib_check()
    files = stanok.lib_files()
    assert {'postcard.js', 'paper/old-paper-1.webp', 'paper/old-paper-2.webp', 'fonts/NotoSerifArmenian-armenian.woff2'} <= set(files), sorted(files)
    e2 = stanok.copy_e2()
    (e2 / 'lib' / 'paper' / 'old-paper-1.webp').write_bytes(b'x')
    assert any('old-paper-1.webp' in q for q in stanok.lib_check(e2))


def test_engine_modules():
    """Собранный движок: модули точек, надписей и открытки внутри, порядок — как в схеме; время только из core/clock.js (G6а);
    ссылка ?n= в движке ловит ту же форму id, что требует схема; шрифты и бумага на странице — из папки версии движка."""
    v = (E2 / 'viewer.js').read_text(encoding='utf-8')
    pos = [v.find('// ===== fx/%s.js =====' % n) for n in ('show', 'hotspots', 'inscriptions', 'postcard')]
    assert all(p > 0 for p in pos) and pos == sorted(pos), pos
    assert not stanok.gate_g6a(), stanok.gate_g6a()
    js = (E2 / 'src' / 'fx' / 'inscriptions.js').read_text(encoding='utf-8')
    assert '/^' + stanok_schema.INSC_ID + '$/' in js, 'форма id в fx/inscriptions.js ≠ схеме'
    assert 'E2.Insc.first()' in (E2 / 'src' / 'core' / 'boot.js').read_text(encoding='utf-8'), 'ссылка ?n= не открывает сразу кадр надписи'
    site = Path(tempfile.mkdtemp(prefix='p5-site-'))
    page = stanok.build(B, site, quiet=True)
    html = (site / page / 'index.html').read_text(encoding='utf-8')
    base = stanok.page_config(site, page)[0]['engine']['base']
    for fn in re.findall(r'url\(([^)?]+)\?v=', html):
        assert fn.startswith(base), fn
        assert (site / page / fn).resolve().is_file(), 'шрифт не доехал: %s' % fn
    assert (site / page / base / 'postcard.js').resolve().read_bytes() == (ROOT / 'engine' / 'postcard.js').read_bytes()


def main():
    guard = {n: sha(SRC / n) for n in ('building.json', stanok.CFG_NAME)}
    names = [k for k in sorted(globals()) if k.startswith('test_') and callable(globals()[k])]
    only = sys.argv[1:]
    bad = 0
    for k in names:
        if only and k not in only:
            continue
        try:
            globals()[k]()
            print('ок      %s' % k)
        except Exception as e:          # noqa: BLE001 — тест обязан показать любую поломку
            bad += 1
            print('ПРОВАЛ  %s: %s: %s' % (k, type(e).__name__, str(e)[-600:]))
        except SystemExit as e:
            bad += 1
            print('ПРОВАЛ  %s: SystemExit: %s' % (k, str(e)[-600:]))
    after = {n: sha(SRC / n) for n in guard}
    if after != guard:
        bad += 1
        print('ПРОВАЛ  настройки Погоса в репозитории изменились: %s' % ', '.join(k for k in guard if guard[k] != after[k]))
    print('ИТОГ: %s' % ('все тесты зелёные' if not bad else 'красных: %d' % bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
