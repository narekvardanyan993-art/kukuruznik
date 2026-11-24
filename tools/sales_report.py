#!/usr/bin/env python3
"""С2 «Сводка» (docs/SALES-MACHINE.md §6.1): недельный блок чисел — сайт (Cloudflare), витрина, заказы Polar, вердикт по §6.2.

  python3 tools/sales_report.py --demo              # пример на тестовых данных, сеть и ключи не нужны
  python3 tools/sales_report.py                     # прошлая неделя (пн–вс), данные из API
  python3 tools/sales_report.py --week 2026-11-16   # неделя, начинающаяся в этот понедельник
  python3 tools/sales_report.py --append            # дописать блок в конец chka-log.md (личный файл, вне git)
  (--by-day / --by-ref принимаются, но дни, источники и страницы печатаются всегда — docs/CHANNEL.md М0)

Что считаем (раздельно): ВИЗИТ = приход на сайт извне (Cloudflare sum.visits), ПРОСМОТР = любая открытая страница (count).
Воронка /buy -> /pay -> /thanks считается ПРОСМОТРАМИ (человек ходит внутри сайта), приход с канала — ВИЗИТАМИ.
Заходы хозяина: с ?me=1 счётчик Cloudflare не грузится вообще, отфильтровать их постфактум нельзя — в сводку они
не попадают, если метка стоит на живом сайте (до её выкладки цифры включают заходы Нарека и агентов). Сутки — по UTC.
Cloudflare RUM отдаёт выборку (числа кратны 10): малые числа — ориентир, не точный счёт.
Заказы Polar делятся на «надпись» и «обои»: касса WALLPAPER_LINK -> товар; запасной путь — имя товара и поля покупки.

Ключи — ТОЛЬКО из файла вне git `_private/sales-keys.json` (или переменные окружения CHKA_CF_TOKEN и т. д.), файл создаёт Нарек:
  {"cloudflare_api_token": "...", "cloudflare_account_id": "...", "cloudflare_site_tag": "",
   "polar_token": "...", "polar_org_id": "..."}
  cloudflare_site_tag — необязательно (если на аккаунте несколько сайтов Web Analytics).
Просмотры постов Нарек вписывает руками: `_private/sales-posts.json` {"posts": 4, "views": 410000} — необязательно.
Ключи нигде не печатаются; в сообщениях об ошибках их нет."""
import sys, os, json, re, argparse, datetime as dt
import urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ROOT / '_private' / 'sales-keys.json'
POSTS = ROOT / '_private' / 'sales-posts.json'
LOG = ROOT / 'chka-log.md'
ENV = {'cloudflare_api_token': 'CHKA_CF_TOKEN', 'cloudflare_account_id': 'CHKA_CF_ACCOUNT',
       'cloudflare_site_tag': 'CHKA_CF_SITE', 'polar_token': 'CHKA_POLAR_TOKEN', 'polar_org_id': 'CHKA_POLAR_ORG'}
CHANNELS = ('/t', '/i', '/f', '/y', '/p')   # страницы-входы из соцсетей: TikTok, Instagram, Facebook, YouTube, Pinterest
FUNNEL = ('/buy', '/pay', '/thanks')
HUB = ('/', '/w')  # главная и страница обоев (если есть)
GOAL_WITHDRAW = 100  # вывод денег при $100
WALLPAPER_LINK = 'polar_cl_MBl8f5Gi4RpMoHJj4ips7qDm17QZKXGdkYrWZ1ZjOir'  # публичная касса обоев ($3, с 19.11)
SERVICE_SEGMENTS = ('beta', 'assets', 'engine', 'engine-k', 'static')  # не здания
DAYS = ('пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс')
WALL_WORDS = ('обо', 'wallpaper', 'պաստառ')
INSC_WORDS = ('надпис', 'inscription', 'մակագր')


def load_keys():
    k = {}
    if KEYS.exists():
        try: k = json.loads(KEYS.read_text(encoding='utf-8'))
        except Exception: sys.exit('sales-keys.json не читается как JSON (ключи не показываю)')
    for name, env in ENV.items():
        if os.environ.get(env): k[name] = os.environ[env]
    return k


def norm_path(p):
    p = (p or '/').split('?')[0].split('#')[0]
    p = re.sub(r'/index\.html$', '/', p)
    return p.rstrip('/') or '/'


def week_bounds(monday):
    a = dt.datetime.combine(monday, dt.time(0, 0), dt.timezone.utc)
    return a, a + dt.timedelta(days=7)


def last_week_monday(today=None):
    today = today or dt.date.today()
    return today - dt.timedelta(days=today.weekday() + 7)


# ---------- источники ----------
def http_json(url, token, body=None):
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
                                               'User-Agent': 'chka-sales-report'},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
    except urllib.error.HTTPError as e: raise RuntimeError('HTTP %d от %s' % (e.code, url.split('?')[0]))
    except Exception as e: raise RuntimeError('нет связи с %s (%s)' % (url.split('/')[2], type(e).__name__))


CF_Q = """query($acc:String!,$f:RUMPageloadEventsAdaptiveGroupsFilter_InputObject!){viewer{accounts(filter:{accountTag:$acc}){
 rumPageloadEventsAdaptiveGroups(limit:10000,filter:$f){count sum{visits} dimensions{requestPath refererHost date}}}}}"""


def fetch_cloudflare(k, a, b):
    """-> список {path, referer, date, views, visits} за неделю (UTC)."""
    f = {'datetime_geq': a.strftime('%Y-%m-%dT%H:%M:%SZ'), 'datetime_lt': b.strftime('%Y-%m-%dT%H:%M:%SZ')}
    if k.get('cloudflare_site_tag'): f['siteTag'] = k['cloudflare_site_tag']
    r = http_json('https://api.cloudflare.com/client/v4/graphql', k['cloudflare_api_token'],
                  {'query': CF_Q, 'variables': {'acc': k['cloudflare_account_id'], 'f': f}})
    if r.get('errors'): raise RuntimeError('Cloudflare GraphQL: ' + str(r['errors'][0].get('message', '?'))[:120])
    rows = r['data']['viewer']['accounts'][0]['rumPageloadEventsAdaptiveGroups']
    if len(rows) >= 10000: print('ВНИМАНИЕ: Cloudflare отдал 10000 строк — данные могли обрезаться', file=sys.stderr)
    return [{'path': x['dimensions'].get('requestPath') or '/', 'referer': x['dimensions'].get('refererHost') or '',
             'date': str(x['dimensions'].get('date') or '')[:10], 'views': x['count'],
             'visits': (x.get('sum') or {}).get('visits', 0) or 0} for x in rows]


def polar_wallpaper_products(k):
    """id товаров, на которые ведёт касса обоев (пусто, если API не ответил)."""
    ids = set()
    org = ('organization_id=%s&' % k['polar_org_id']) if k.get('polar_org_id') else ''
    try:
        for page in range(1, 6):
            r = http_json('https://api.polar.sh/v1/checkout-links/?%spage=%d&limit=100' % (org, page), k['polar_token'])
            for it in r.get('items', []):
                if it.get('id') == WALLPAPER_LINK:
                    if it.get('product_id'): ids.add(it['product_id'])
                    for pr in it.get('products') or []:
                        if isinstance(pr, dict) and pr.get('id'): ids.add(pr['id'])
            if page >= ((r.get('pagination') or {}).get('max_page') or 1): break
    except RuntimeError:
        pass
    return ids


def classify_order(o, wall_ids=()):
    """'wallpapers' | 'inscription' | 'other' — по товару кассы обоев, имени товара, полям покупки."""
    if o.get('product_id') and o['product_id'] in wall_ids: return 'wallpapers'
    name = (o.get('product_name') or '').lower()
    if any(w in name for w in WALL_WORDS): return 'wallpapers'
    if any(w in name for w in INSC_WORDS): return 'inscription'
    if o.get('custom') and any(x in o['custom'] for x in ('spot', 'inscription')): return 'inscription'
    return 'other'


def fetch_polar(k, a, b):
    """-> список заказов {amount, net, created, kind, status} в центах USD за неделю."""
    out, page = [], 1
    wall = polar_wallpaper_products(k)
    org = ('organization_id=%s&' % k['polar_org_id']) if k.get('polar_org_id') else ''
    while page <= 20:
        r = http_json('https://api.polar.sh/v1/orders/?%spage=%d&limit=100' % (org, page), k['polar_token'])
        for o in r.get('items', []):
            c = dt.datetime.fromisoformat(o['created_at'].replace('Z', '+00:00'))
            if a <= c < b:
                pr = o.get('product') or {}
                d = {'amount': o.get('total_amount', o.get('amount', 0)) or 0,
                     'net': o.get('net_amount', o.get('amount', 0)) or 0, 'created': c,
                     'status': o.get('status') or '', 'product_id': o.get('product_id') or pr.get('id'),
                     'product_name': pr.get('name') or '', 'custom': o.get('custom_field_data') or {}}
                d['kind'] = classify_order(d, wall)
                out.append(d)
        pg = r.get('pagination', {})
        if page >= (pg.get('max_page') or 1): break
        page += 1
    return out


def fetch_balance(k):
    """Баланс к выводу, центы (None, если API не отдал)."""
    try:
        r = http_json('https://api.polar.sh/v1/metrics/?organization_id=%s&interval=month&start_date=2026-01-01&end_date=%s'
                      % (k['polar_org_id'], dt.date.today().isoformat()), k['polar_token'])
        return int(sum(x.get('net_revenue', x.get('revenue', 0)) or 0 for x in r.get('periods', [])))
    except Exception:
        return None


# ---------- расчёт ----------
def source_of(host):
    h = (host or '').lower()
    if not h: return 'прямые'
    if 'tiktok' in h: return 'tiktok'
    if 'instagram' in h: return 'instagram'
    if 'facebook' in h or h.endswith('fb.com') or h.startswith('l.fb'): return 'facebook'
    if 'youtube' in h or h.endswith('youtu.be'): return 'youtube'
    if 'pinterest' in h or h.endswith('pin.it'): return 'pinterest'
    if h.endswith('chka.am'): return 'внутренние'
    if any(x in h for x in ('google', 'bing', 'yandex', 'duckduckgo')): return 'поиск'
    return 'другие'


def summarize(views, orders, posts=None, balance=None):
    """views: [{path, referer, date, views, visits}] (старый ключ count = просмотры); orders: [{amount, net, kind, created}], центы."""
    pg, vis, day, src = {}, {}, {}, {}
    for v in views:
        p = norm_path(v['path'])
        n_views = v.get('views', v.get('count', 0)) or 0
        n_vis = v.get('visits', 0) or 0
        pg[p] = pg.get(p, 0) + n_views; vis[p] = vis.get(p, 0) + n_vis
        a = day.setdefault(v.get('date') or '', [0, 0]); a[0] += n_vis; a[1] += n_views
        if n_vis:
            s = source_of(v.get('referer')); src[s] = src.get(s, 0) + n_vis
    tv, tp = sum(vis.values()), sum(pg.values())
    named = set(HUB) | set(FUNNEL) | set(CHANNELS)
    bld, other = {}, [0, 0]
    for p in pg:
        if p in named: continue
        seg = p.strip('/').split('/')[0]
        if seg and seg not in SERVICE_SEGMENTS and '.' not in seg and not seg.startswith('_'):
            b = bld.setdefault('/' + seg, [0, 0]); b[0] += vis.get(p, 0); b[1] += pg[p]
        else:
            other[0] += vis.get(p, 0); other[1] += pg[p]
    prod = {k: {'n': 0, 'gross': 0, 'net': 0} for k in ('inscription', 'wallpapers', 'other')}
    ord_day, refunded, live = {}, 0, []
    for o in orders:
        if o.get('status') in ('refunded', 'partially_refunded'): refunded += 1; continue
        live.append(o)
        x = prod[o.get('kind') or 'other']; x['n'] += 1; x['gross'] += o['amount']; x['net'] += o['net']
        if o.get('created'):
            d = o['created'].date().isoformat(); ord_day[d] = ord_day.get(d, 0) + 1
    return {'visits': tv, 'views': tp, 'days': day, 'order_days': ord_day, 'sources': src,
            'pages': {p: [vis.get(p, 0), pg.get(p, 0)] for p in HUB + FUNNEL + CHANNELS},
            'buildings': dict(sorted(bld.items(), key=lambda kv: -kv[1][1])), 'other_page': other,
            'funnel': {p: pg.get(p, 0) for p in FUNNEL},
            'products': prod, 'refunded': refunded, 'orders': len(live),
            'gross': sum(o['amount'] for o in live) / 100, 'net': sum(o['net'] for o in live) / 100,
            'balance': None if balance is None else balance / 100,
            'posts': (posts or {}).get('posts'), 'post_views': (posts or {}).get('views')}


def pct(a, b): return (100.0 * a / b) if b else None


def fmt_pct(x): return '—' if x is None else ('%.2f' % x).replace('.', ',').rstrip('0').rstrip(',') + ' %'


def money(x): return ('$%.2f' % x).rstrip('0').rstrip('.').replace('.', ',')


def verdict(s):
    """Вердикт по §6.1 (Т1) и §6.2. Воронка — просмотры /buy (шаг внутри сайта)."""
    buy = s['funnel']['/buy']
    if s['orders'] >= 1: return 'Т1 = да (есть оплата). Дальше: С1/С4, посты про места раз в неделю.'
    if buy < 30: return 'Т1: до сайта не доходят (/buy < 30) — товар не виноват, чинить канал (Д1).'
    if buy < 100: return 'Т1: мало данных (/buy 30–99) — ещё неделя, те же правила.'
    if buy < 300: return 'Т1: люди доходят, не покупают (/buy ≥ 100, оплат 0) — менять объяснение или текст, ещё неделя.'
    return 'Т1: 0 оплат при /buy ≥ 300 — неделя по $9; снова 0 → надпись остаётся тихой кнопкой.'


def render(s, monday):
    sun = monday + dt.timedelta(days=6)
    f, pr = s['funnel'], s['products']
    L = ['НЕДЕЛЯ %d (%d–%s)' % (monday.isocalendar()[1], monday.day, sun.strftime('%d.%m'))]
    if s['posts'] is not None: L.append('Посты: %s, просмотров %s' % (s['posts'], '{:,}'.format(s['post_views'] or 0).replace(',', ' ')))
    else: L.append('Посты: нет данных (впиши в _private/sales-posts.json)')
    per = ('%.1f' % (s['views'] / s['visits'])).replace('.', ',') if s['visits'] else '—'
    L.append('Сайт: ВИЗИТОВ %d (приходов извне), ПРОСМОТРОВ %d (страниц, %s на визит). Заходы хозяина с ?me=1 в счётчик не попадают; сутки по UTC.'
             % (s['visits'], s['views'], per))
    L.append('По дням (визиты / просмотры / заказы):')
    for i in range(7):
        d = (monday + dt.timedelta(days=i)).isoformat()
        v = s['days'].get(d, [0, 0])
        L.append('  %s %s.%s  %4d / %4d / %d' % (DAYS[i], d[8:10], d[5:7], v[0], v[1], s['order_days'].get(d, 0)))
    if s['sources']:
        L.append('Источники визитов: ' + ', '.join('%s %d' % (k, v) for k, v in sorted(s['sources'].items(), key=lambda kv: -kv[1])))
    else:
        L.append('Источники визитов: нет данных')
    L.append('Живые из соцсетей (визиты по входным страницам): ' + ' · '.join('%s %d' % (c, s['pages'][c][0]) for c in CHANNELS)
             + '  [счётчик не считает ботов, webdriver и наши устройства с меткой ?me]')
    L.append('По страницам (визиты / просмотры):')
    for p, (vv, pp) in s['pages'].items():
        if p == '/w' and not pp: continue
        L.append('  %-14s %4d / %4d' % (p, vv, pp))
    for p, (vv, pp) in s['buildings'].items():
        L.append('  %-14s %4d / %4d  (здание)' % (p, vv, pp))
    if s['other_page'][1]: L.append('  %-14s %4d / %4d' % ('прочее', s['other_page'][0], s['other_page'][1]))
    L.append('Витрина (просмотры): /buy %d -> /pay %d -> /thanks %d' % (f['/buy'], f['/pay'], f['/thanks']))
    names = (('inscription', 'Надпись'), ('wallpapers', 'Обои'), ('other', 'Прочее'))
    parts = ['%s: %d зак., %s, на руки ≈ %s' % (n, pr[k]['n'], money(pr[k]['gross'] / 100), money(pr[k]['net'] / 100))
             for k, n in names if pr[k]['n'] or k != 'other']
    L.append('Polar по товарам: ' + '; '.join(parts))
    bal = '' if s['balance'] is None else '; баланс %s (вывод при $%d)' % (money(s['balance']), GOAL_WITHDRAW)
    ref = ('; возвратов %d (не считаны)' % s['refunded']) if s['refunded'] else ''
    L.append('Polar итого: %d заказ(ов), %s, на руки ≈ %s%s%s' % (s['orders'], money(s['gross']), money(s['net']), bal, ref))
    pv = pct(s['visits'], s['post_views']) if s['post_views'] else None
    L.append('Доля: пост -> сайт (визиты) %s; витрина -> оплата надписи %s' % (fmt_pct(pv), fmt_pct(pct(pr['inscription']['n'], f['/buy']))))
    L.append('ВЕРДИКТ: ' + verdict(s))
    return '\n'.join(L)


# ---------- тестовые данные ----------
def demo_data():
    v = [('/', 'chka.am', '2026-11-16', 180, 20), ('/', 'l.instagram.com', '2026-11-17', 40, 30),
         ('/pogos-petros/', '', '2026-11-17', 165, 20), ('/lenin/', '', '2026-11-18', 60, 10),
         ('/t', 'tiktok.com', '2026-11-18', 140, 60), ('/i', '', '2026-11-19', 55, 10),
         ('/f', 'l.facebook.com', '2026-11-19', 80, 25), ('/buy', '', '2026-11-20', 190, 15),
         ('/buy/', 'tiktok.com', '2026-11-20', 0, 0), ('/pay', '', '2026-11-20', 31, 0),
         ('/thanks', '', '2026-11-21', 3, 0), ('/w', 'l.instagram.com', '2026-11-22', 12, 8)]
    views = [{'path': p, 'referer': r, 'date': d, 'views': n, 'visits': x} for p, r, d, n, x in v]
    c = lambda d: dt.datetime(2026, 11, d, 12, tzinfo=dt.timezone.utc)
    orders = ([{'amount': 1500, 'net': 1352, 'kind': 'inscription', 'created': c(20), 'status': 'paid'}] * 2
              + [{'amount': 300, 'net': 230, 'kind': 'wallpapers', 'created': c(21), 'status': 'paid'}])
    return views, orders, {'posts': 4, 'views': 410000}, 4050


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--demo', action='store_true'); ap.add_argument('--week', help='понедельник недели, ГГГГ-ММ-ДД')
    ap.add_argument('--by-day', action='store_true', help='принимается; дни печатаются всегда')
    ap.add_argument('--by-ref', action='store_true', help='принимается; источники печатаются всегда')
    ap.add_argument('--append', action='store_true', help='дописать блок в конец chka-log.md')
    a = ap.parse_args(argv)
    monday = dt.date.fromisoformat(a.week) if a.week else last_week_monday()
    if monday.weekday() != 0: sys.exit('--week должен быть понедельником')
    if a.demo:
        views, orders, posts, bal = demo_data()
        print('# ПРИМЕР НА ТЕСТОВЫХ ДАННЫХ — не настоящие числа')
        monday = dt.date(2026, 11, 16)
    else:
        k = load_keys()
        need = [n for n in ('cloudflare_api_token', 'cloudflare_account_id', 'polar_token') if not k.get(n)]  # polar_org_id не нужен: токен организации (OAT) сам знает свою орг.
        if need:
            print('Нет ключей: %s.\nПоложи их в _private/sales-keys.json (формат — в шапке tools/sales_report.py) '
                  'или в переменные окружения. Пример без ключей: --demo.' % ', '.join(need), file=sys.stderr)
            return 2
        t0, t1 = week_bounds(monday)
        try:
            views, orders, bal = fetch_cloudflare(k, t0, t1), fetch_polar(k, t0, t1), fetch_balance(k)
        except RuntimeError as e:
            print('Не получилось: %s' % e, file=sys.stderr); return 1
        posts = json.loads(POSTS.read_text(encoding='utf-8')) if POSTS.exists() else None
    block = render(summarize(views, orders, posts, bal), monday)
    print(block)
    if a.append and not a.demo:
        with open(LOG, 'a', encoding='utf-8') as fh: fh.write('\n```\n' + block + '\n```\n')
        print('\n(дописано в chka-log.md)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
