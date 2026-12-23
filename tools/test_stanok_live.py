#!/usr/bin/env python3
"""Самопроверка шага станка «e2 → live» (tools/stanok.py live, 19.11): без git push и без сети, на копии сайта во временной папке.

  python3 tools/test_stanok_live.py

Зелёный случай: живая страница Погоса с main (git show origin/main) + бета e2 собрана из тех же настроек → живая страница на e2 собирается,
шапка прежняя (canonical, og, title, язык), noindex нет, кадры e1 отложены в _prev-frames/<версия>/, G5 и G13 зелёные, e1-сборщик
её больше не трогает. Красные случаи: беты нет; бета собрана из других настроек; в коммите удаление или чужой путь; у живой страницы нет шапки.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_engine   # noqa: E402
import build_pages as bp   # noqa: E402
import stanok   # noqa: E402

ROOT = stanok.ROOT
BDIR = 'tests/pogos-petros'
SLUG = 'pogos-petros'
fails = []


def ok(cond, title):
    print(('ок   ' if cond else 'ПРОВАЛ ') + title)
    if not cond:
        fails.append(title)


def live_html():
    r = subprocess.run(['git', 'show', 'origin/main:%s/index.html' % SLUG], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        import testenv as E   # noqa: E402  (T12: в клоне без main — пропуск, а не красный)
        E.skip('нет origin/main:%s/index.html (клон без main)' % SLUG)
    return r.stdout


def site(beta=True, building=None):
    d = Path(tempfile.mkdtemp(prefix='stanok-live-test-'))
    (d / 'CNAME').write_text('chka.am\n')
    (d / SLUG / 'frames').mkdir(parents=True)
    (d / SLUG / 'index.html').write_text(OLD, encoding='utf-8')
    (d / SLUG / 'frames' / 'e1_only.webp').write_bytes(b'e1')
    if beta:
        stanok.build(BDIR, d, stanok.BETA_PAGE % SLUG, eng_root='beta/', building=building, quiet=True)
    return d


OLD = live_html()
ver = build_engine.version()

# 1. зелёный
d = site()
slug, probs = stanok.live_e2_build(BDIR, d)
ok(slug == SLUG and not probs, 'живая страница e2 собирается из проверенной беты без проблем%s' % (': ' + '; '.join(probs[:4]) if probs else ''))
html = (d / SLUG / 'index.html').read_text(encoding='utf-8')
ok('name="robots"' not in html, 'на живой странице нет noindex')
ok(stanok.live_head_tags(html) == stanok.live_head_tags(OLD), 'шапка (meta, link, title, язык) — та же, что на сайте')
ok('<meta name="engine-version" content="%s">' % ver in html, 'страница помечена версией e2 (%s)' % ver)
ok((d / SLUG / '_prev-frames' / 'e1.65' / 'e1_only.webp').is_file() or any((d / SLUG / '_prev-frames').glob('*/e1_only.webp')), 'кадры e1 не стёрты — отложены в _prev-frames/<версия>/')
ok(not (d / SLUG / 'frames' / 'e1_only.webp').exists(), 'в новой папке кадров нет файлов e1 (G13)')
ok(bp.e2_live(d, SLUG), 'build_pages видит, что страница на e2')
try:
    bp.place_live_files(d, SLUG)
    ok(False, 'place_live_files (publish_engine --with-building / publish_building) не перезаписывает e2-здание')
except SystemExit as e:
    ok('e2' in str(e), 'place_live_files (publish_engine --with-building / publish_building) не перезаписывает e2-здание')
cfg, _ = stanok.page_config(d, SLUG + '/')
ok(cfg['engine']['base'] == '../e/%s/' % ver, 'движок живой страницы — e/%s/ от корня сайта' % ver)
ok((cfg.get('links') or {}).get('home') == '../', 'ссылка «на главную» — из блока live (../), а не беты (../../)')

# 2. красные
d = site(beta=False)
_, probs = stanok.live_e2_build(BDIR, d)
ok(any('на бете нет движка' in p for p in probs), 'красный: беты e2 нет — стоп')

b, _, _ = stanok.read_building(BDIR)
b2 = json.loads(json.dumps(b))
k0 = sorted(b2['facts'])[0]
b2['facts'][k0]['ru'] = b2['facts'][k0]['ru'] + ' (другая бета)'
d = site(building=b2)
_, probs = stanok.live_e2_build(BDIR, d)
ok(any('не равны бете' in p for p in probs), 'красный: бета собрана из других настроек — стоп')

bad = stanok.live_e2_staged_problems(['M\t%s/index.html' % SLUG, 'A\t%s/frames/a.webp' % SLUG, 'R100\t%s/frames/x\t%s/_prev-frames/e1.65/x' % (SLUG, SLUG),
                                      'A\te/%s/viewer.js' % ver, 'D\t%s/about.html' % SLUG, 'M\tindex.html', 'M\tengine/viewer.js'], SLUG, ver)
ok(bad == ['D\t%s/about.html' % SLUG, 'M\tindex.html', 'M\tengine/viewer.js'], 'красный: удаление, главная и engine/ не проходят в коммит (%s)' % bad)

try:
    stanok.live_page_html('<html lang="hy"><head><meta charset="utf-8">\n</head>', '<html><head></head></html>')
    ok(False, 'красный: у живой страницы нет шапки — стоп')
except SystemExit:
    ok(True, 'красный: у живой страницы нет шапки — стоп')

# 3. первый выход здания сразу на e2 (live --new, 23.12, Никольский): живой страницы нет, шапка — из meta здания + live
NB, NS = 'tests/surb-nikolay', 'surb-nikolay'


def site_new(beta=True, existing=False):
    d = Path(tempfile.mkdtemp(prefix='stanok-live-new-test-'))
    (d / 'CNAME').write_text('chka.am\n')
    if existing:
        (d / NS).mkdir()
        (d / NS / 'index.html').write_text(OLD, encoding='utf-8')
    if beta:
        stanok.build(NB, d, stanok.BETA_PAGE % NS, eng_root='beta/', quiet=True)
    return d


nb = stanok.read_building(NB)[0]
d = site_new()
slug, probs = stanok.live_e2_build(NB, d, new=True)
ok(slug == NS and not probs, 'live --new: живая страница %s собирается из беты без проблем%s' % (NS, (': ' + '; '.join(probs[:4])) if probs else ''))
html = (d / NS / 'index.html').read_text(encoding='utf-8')
tags, lang = stanok.live_head_tags(html)
url = nb['live']['meta']['url']
ok('name="robots"' not in html and 'googlebot' not in html, 'live --new: на живой странице нет noindex')
ok(lang == 'hy' and '<title>%s</title>' % stanok.html_escape(nb['meta']['title']['hy']) in tags, 'live --new: язык hy, заголовок — meta.title.hy без «· e2»')
ok('<link rel="canonical" href="%s">' % url in tags and '<meta property="og:url" content="%s">' % url in tags, 'live --new: canonical и og:url — живой адрес %s' % url)
ok('<meta property="og:image" content="%sog.jpg">' % url in tags and any('twitter:card' in t for t in tags), 'live --new: превью og.jpg и twitter')
ok('<link rel="icon" type="image/png" sizes="32x32" href="../assets/favicon-32.png">' in tags and '<link rel="manifest" href="manifest.json">' in tags, 'live --new: иконки от корня сайта и manifest')
ok(sum(1 for t in tags if t.startswith('<meta name="viewport"')) == 1, 'live --new: viewport один (как у беты e2)')
ok(bp.analytics_snippet() == '' or bp.analytics_snippet() in html, 'live --new: счётчик посещений — тот же, что у Погоса')
for n in stanok.LIVE_NEW_PAGES:
    ok((d / NS / n).is_file(), 'live --new: едет %s/%s' % (NS, n))
ab = (d / NS / 'about.html').read_text(encoding='utf-8')
ok('../../' not in ab and 'noindex' not in ab and 'href="../assets/' in ab, 'live --new: about.html — адреса от корня сайта (../), без noindex')
ok(json.loads((d / NS / 'manifest.json').read_text(encoding='utf-8'))['icons'][0]['src'] == '../assets/icon-180.png', 'live --new: manifest — значки от корня сайта')
cfg, _ = stanok.page_config(d, NS + '/')
ok('show' not in cfg['effectsOn'], 'у здания без шоу эффекта show нет — в меню нет серой кнопки')
ok(stanok.live_e2_staged_problems(['A\t%s/about.html' % NS, 'A\t%s/og.jpg' % NS, 'A\t%s/manifest.json' % NS, 'A\t%s/index.html' % NS], NS, ver, new=True) == [],
   'live --new: about, og, manifest — разрешены в коммите')
bad = stanok.live_e2_staged_problems(['A\t%s/about.html' % NS, 'M\tindex.html', 'M\t404.html', 'D\t%s/old.html' % NS], NS, ver, new=True)
ok(bad == ['M\tindex.html', 'M\t404.html', 'D\t%s/old.html' % NS], 'live --new: главная, 404 и удаления не проходят (%s)' % bad)
ok(stanok.live_e2_staged_problems(['A\t%s/about.html' % NS], NS, ver) == ['A\t%s/about.html' % NS], 'live без --new: about.html в коммит не идёт (его несёт publish_hub)')

_, probs = stanok.live_e2_build(NB, site_new(existing=True), new=True)
ok(any('не первый выход' in p for p in probs), 'красный: --new, а на сайте уже есть папка здания — стоп')
_, probs = stanok.live_e2_build(NB, site_new())
ok(any('live --new' in p for p in probs), 'красный: без --new, а живой страницы нет — стоп с подсказкой')
_, probs = stanok.live_e2_build(NB, site_new(beta=False), new=True)
ok(any('на бете нет' in p for p in probs), 'красный: --new без беты e2 — стоп')
nb2 = json.loads(json.dumps(nb))
nb2['facts']['place']['ru'] += ' (другая бета)'
d = Path(tempfile.mkdtemp(prefix='stanok-live-new-test-'))
(d / 'CNAME').write_text('chka.am\n')
stanok.build(NB, d, stanok.BETA_PAGE % NS, eng_root='beta/', building=nb2, quiet=True)
_, probs = stanok.live_e2_build(NB, d, new=True)
ok(any('не равны бете' in p for p in probs), 'красный: --new, бета собрана из других настроек — стоп')

print('ИТОГ: %s' % ('всё зелёное' if not fails else 'провалов %d' % len(fails)))
sys.exit(1 if fails else 0)
