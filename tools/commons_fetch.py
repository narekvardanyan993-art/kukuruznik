#!/usr/bin/env python3
"""Пул архива из Wikimedia Commons: список файлов категории с автором и лицензией (API extmetadata) и скачивание выбранных.

  python3 tools/commons_fetch.py list "Category:Republic Square of Yerevan" [--limit 200]   — файлы категории: размер, год, автор, лицензия
  python3 tools/commons_fetch.py info "File:Имя.jpg" […]                                    — то же для названных файлов
  python3 tools/commons_fetch.py get <slug> <prefix> "File:Имя.jpg" […]                     — скачать в work/archive-pool/<slug>/<prefix>_NN_*.jpg
                                                                                             (ширина ≤ 3000 px — миниатюрой Commons) и
                                                                                             напечатать строки таблицы work/archive-pool/<slug>.md

Только свободные лицензии (CC0, PD, CC BY, CC BY-SA) — несвободные `get` пропускает. Пауза 1,5 с между запросами (Commons отвечает 429).
Таблицу пула агент дописывает сам: что на снимке видно глазами, не по названию.
"""
import json, re, sys, time, html, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = 'ChkaMuseumArchivalPool/1.1 (https://chka.am; museum of demolished buildings)'
API = 'https://commons.wikimedia.org/w/api.php'
FREE = re.compile(r'^(cc0|pd|public domain|cc[- ]by(-sa)?[- ][\d.]+|cc[- ]by(-sa)?$)', re.I)


def call(params, tries=4):
    url = API + '?' + urllib.parse.urlencode({**params, 'format': 'json'})
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30) as r:
                time.sleep(1.5)
                return json.loads(r.read().decode())
        except Exception as e:      # 429 — подождать и повторить
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))


def clean(s):
    return html.unescape(re.sub(r'<[^>]+>', '', str(s or ''))).strip()


def infos(titles, width=None):
    out = []
    for i in range(0, len(titles), 40):
        p = {'action': 'query', 'titles': '|'.join(titles[i:i + 40]), 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata'}
        if width:
            p['iiurlwidth'] = width
        d = call(p)
        for pg in (d.get('query') or {}).get('pages', {}).values():
            ii = (pg.get('imageinfo') or [{}])[0]
            m = ii.get('extmetadata') or {}
            out.append({'title': pg.get('title'), 'w': ii.get('width'), 'h': ii.get('height'), 'url': ii.get('url'), 'thumb': ii.get('thumburl'),
                        'page': ii.get('descriptionurl'), 'license': clean((m.get('LicenseShortName') or {}).get('value')),
                        'author': clean((m.get('Artist') or {}).get('value'))[:80], 'date': clean((m.get('DateTimeOriginal') or {}).get('value'))[:40],
                        'desc': clean((m.get('ImageDescription') or {}).get('value'))[:160]})
    return out


def cat_files(cat, limit):
    titles, cont = [], {}
    while len(titles) < limit:
        d = call({'action': 'query', 'list': 'categorymembers', 'cmtitle': cat, 'cmtype': 'file', 'cmlimit': 100, **cont})
        titles += [m['title'] for m in d['query']['categorymembers']]
        if 'continue' not in d:
            break
        cont = {'cmcontinue': d['continue']['cmcontinue']}
    return titles[:limit]


def show(rows):
    for r in rows:
        print(f"{r['title']} | {r['w']}×{r['h']} | {r['date']} | {r['author']} | {r['license']} | {r['desc']}")


def main(a):
    if not a or a[0] not in ('list', 'info', 'get', 'search'):
        print(__doc__)
        return 1
    if a[0] == 'search':   # search "<текст>" [--limit N] — файлы и категории Commons по тексту (советник 19.12)
        lim = int(a[a.index('--limit') + 1]) if '--limit' in a else 30
        d = call({'action': 'query', 'list': 'search', 'srsearch': a[1], 'srnamespace': '6|14', 'srlimit': lim, 'format': 'json'})
        hits = [h['title'] for h in d.get('query', {}).get('search', [])]
        for t in hits:
            if t.startswith('Category:'): print(t)
        files = [t for t in hits if t.startswith('File:')]
        if files: show(infos(files))
        return
    if a[0] == 'list':
        lim = int(a[a.index('--limit') + 1]) if '--limit' in a else 200
        show(infos(cat_files(a[1], lim)))
        return 0
    if a[0] == 'info':
        show(infos(a[1:]))
        return 0
    slug, prefix, titles = a[1], a[2], a[3:]
    d = ROOT / 'work/archive-pool' / slug
    d.mkdir(parents=True, exist_ok=True)
    n0 = len(list(d.glob(f'{prefix}_*')))
    for k, r in enumerate(infos(titles, width=3000), n0 + 1):
        if not FREE.match(r['license'] or ''):
            print(f"ПРОПУЩЕН (лицензия «{r['license']}»): {r['title']}", file=sys.stderr)
            continue
        url = r['thumb'] if (r['w'] or 0) > 3000 and r['thumb'] else r['url']
        # армянское/кириллическое имя даёт пустую основу → «commons»; расширение — из пути адреса без ?utm_… (11.12: «.org&utm_campaign…»)
        stem = re.sub(r'[^a-z0-9]+', '_', Path(r['title'].split(':', 1)[1]).stem.lower())[:40].strip('_') or 'commons'
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        f = d / f'{prefix}_{k:02d}_{stem}{ext if ext in (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff") else ".jpg"}'
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as resp:
            f.write_bytes(resp.read())
        time.sleep(1.5)
        from PIL import Image
        with Image.open(f) as im:
            sz = im.size
        rel = f.relative_to(ROOT)
        print(f"| `{rel}` ({sz[0]}×{sz[1]}) | ? | {r['date'][:4] or '?'} | [Commons {r['title']}]({r['page']}) / {r['author']} | {r['license']} | ? |")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
