#!/usr/bin/env python3
"""Тесты шага станка «оригинал» (e2.0.29, tools/stanok_original.py) — без браузера, во временной копии здания (кадры — ссылками).

  python3 tools/test_stanok_original.py      # код выхода 0 — зелёные
Зелёный путь: фото → frames/<кадр>_orig.webp, запись effects.original.photo через схему, лист report/original_<кадр>.jpg, файл в manifest сборки;
auto находит место фото, вырезанного из самого рисунка (известный ответ); --pins — масштаб и сдвиг по парам точек; --remove.
Красные случаи: --credit без армянского / не JSON, фото почти мимо кадра, одна пара точек, неизвестный ключ в photo (схема).
Настройки Погоса в репозитории не трогаются (в конце сверяется sha256)."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stanok                          # noqa: E402
import stanok_original as so           # noqa: E402
import stanok_schema                   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'tests/pogos-petros'
CRED = json.dumps({'hy': 'հեղինակն անհայտ է', 'ru': 'автор неизвестен', 'en': 'author unknown'}, ensure_ascii=False)
fails = []


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def copy_building():
    d = Path(tempfile.mkdtemp(prefix='test-orig-')) / 'pogos-petros'
    (d / 'frames').mkdir(parents=True)
    for f in (SRC / 'frames').iterdir():
        os.symlink(f, d / 'frames' / f.name)
    for n in ('building.e2.json', 'building.json'):
        shutil.copyfile(SRC / n, d / n)
    return d


def ok(name, cond, extra=''):
    print('%s %s%s' % ('ок  ' if cond else 'ПРОВАЛ', name, (' — ' + extra) if extra else ''))
    if not cond:
        fails.append(name)


def red(name, fn, expect):
    try:
        fn()
    except SystemExit as e:
        ok(name, expect in str(e), str(e)[:160])
        return
    ok(name, False, 'не остановился')


def main():
    before = sha(SRC / 'building.e2.json')
    d = copy_building()
    tmp = Path(tempfile.mkdtemp(prefix='test-orig-src-'))
    # известный ответ: «фото» = кусок самого рисунка a (сепия), место — где он вырезан
    day = Image.open(SRC / 'frames/pogos_a.webp').convert('RGB')
    W, H = day.size
    box = (0.12, 0.2, 0.92, 0.75)
    piece = day.crop((round(box[0] * W), round(box[1] * H), round(box[2] * W), round(box[3] * H))).convert('L').convert('RGB')
    piece.save(tmp / 'piece.png')
    rec = so.original(str(d), 'pogos_a', str(tmp / 'piece.png'), year='1927', credit=CRED, url='https://pastvu.com/p/1')
    err = max(abs(a - b) for a, b in zip(rec['fit'], box))
    ok('auto: место вырезанного куска найдено (±0,03)', err <= 0.03, 'fit %s, ошибка %.3f, совпадение %s' % (rec['fit'], err, rec.get('score')))
    ok('файл frames/pogos_a_orig.webp', (d / 'frames/pogos_a_orig.webp').is_file() and not (d / 'frames/pogos_a_orig.webp').is_symlink())
    ok('лист report/original_pogos_a.jpg', (d / 'report/original_pogos_a.jpg').is_file())
    cfg = json.loads((d / 'building.e2.json').read_text(encoding='utf-8'))
    ph = next(f for f in cfg['frames'] if f['name'] == 'pogos_a')['effects']['original']['photo']
    ok('запись в настройках (год, автор, источник, как найдено)', ph['year'] == '1927' and ph['how'] == 'auto' and ph['url'].endswith('/1') and ph['credit']['hy'])
    r, files = stanok_schema.resolve(cfg, d / 'frames')
    fa = next(f for f in r['frames'] if f['name'] == 'pogos_a')
    ok('схема: файл фото — в файлах кадра и в manifest', fa['files'].get('photo') == 'pogos_a_orig.webp' and 'pogos_a_orig.webp' in files)
    fc = next(f for f in r['frames'] if f['name'] == 'pogos_c')
    ok('кадр без фото: photo = false, файла нет', fc['effects']['original']['photo'] is False and 'photo' not in fc['files'])
    # --pins: две пары точек → масштаб и сдвиг; углы куска → его место
    rec = so.original(str(d), 'pogos_b', str(tmp / 'piece.png'), year='1930', approx=True, credit=CRED, pins='0,0:%s,%s; 1,1:%s,%s' % box)
    err = max(abs(a - b) for a, b in zip(rec['fit'], box))
    ok('--pins: углы → место (±0,005)', err <= 0.005 and rec['how'] == 'pins' and rec['approx'] is True, 'fit %s' % rec['fit'])
    so.original(str(d), 'pogos_b', remove=True)
    cfg = json.loads((d / 'building.e2.json').read_text(encoding='utf-8'))
    ok('--remove: photo = false, файл остаётся', next(f for f in cfg['frames'] if f['name'] == 'pogos_b')['effects']['original']['photo'] is False and (d / 'frames/pogos_b_orig.webp').is_file())
    # красные
    red('--credit не JSON', lambda: so.original(str(d), 'pogos_d', str(tmp / 'piece.png'), year='1915', credit='автор'), '--credit')
    red('--credit без армянского — схема', lambda: so.original(str(d), 'pogos_d', str(tmp / 'piece.png'), year='1915', credit='{"ru": "a", "en": "b", "xx": "c"}', fit='0,0,1,1'), 'трёх языках')
    red('фото мимо кадра', lambda: so.original(str(d), 'pogos_d', str(tmp / 'piece.png'), year='1915', credit=CRED, fit='0.9,0.9,1.5,1.5'), 'почти не лежит')
    red('одна пара точек', lambda: so.original(str(d), 'pogos_d', str(tmp / 'piece.png'), year='1915', credit=CRED, pins='0,0:0.1,0.1'), 'двух пар')
    bad = json.loads((d / 'building.e2.json').read_text(encoding='utf-8'))
    next(f for f in bad['frames'] if f['name'] == 'pogos_a')['effects']['original']['photo']['color'] = 'sepia'
    red('лишний ключ в photo — схема', lambda: stanok_schema.resolve(bad, d / 'frames'), 'color')
    # сборка страницы: фото уходит в frames/ страницы и в manifest с sha
    site = Path(tempfile.mkdtemp(prefix='test-orig-site-'))
    page = stanok.build(str(d), site, quiet=True)
    man = json.loads((site / page / 'frames/manifest.json').read_text(encoding='utf-8'))
    pc, _ = stanok.page_config(site, page)
    fa = next(f for f in pc['frames'] if f['name'] == 'pogos_a')
    ok('сборка: фото на странице и в manifest, адрес с ?v=<sha>', 'pogos_a_orig.webp' in man['files'] and (site / page / 'frames/pogos_a_orig.webp').is_file()
       and fa['files']['photo'].startswith('frames/pogos_a_orig.webp?v='))
    ok('настройки Погоса в репозитории не тронуты', sha(SRC / 'building.e2.json') == before)
    print('ИТОГ: %s' % ('всё зелёное' if not fails else 'провалов: %d (%s)' % (len(fails), ', '.join(fails))))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
