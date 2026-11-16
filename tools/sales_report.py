#!/usr/bin/env python3
"""С2 «Сводка» (docs/SALES-MACHINE.md §6.1): недельный блок чисел — сайт (Cloudflare), витрина, заказы Polar, вердикт по §6.2.

  python3 tools/sales_report.py --demo              # пример на тестовых данных, сеть и ключи не нужны
  python3 tools/sales_report.py                     # прошлая неделя (пн–вс), данные из API
  python3 tools/sales_report.py --week 2026-11-16   # неделя, начинающаяся в этот понедельник
  python3 tools/sales_report.py --append            # дописать блок в конец chka-log.md (личный файл, вне git)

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
CHANNELS = ('/t', '/i', '/f')
FUNNEL = ('/buy', '/pay', '/thanks')
GOAL_WITHDRAW = 100  # вывод денег при $100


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
 rumPageloadEventsAdaptiveGroups(limit:5000,filter:$f){count dimensions{requestPath refererHost}}}}}"""


def fetch_cloudflare(k, a, b):
    """-> список {path, referer, count} (просмотры страниц за неделю)."""
    f = {'datetime_geq': a.strftime('%Y-%m-%dT%H:%M:%SZ'), 'datetime_lt': b.strftime('%Y-%m-%dT%H:%M:%SZ')}
    if k.get('cloudflare_site_tag'): f['siteTag'] = k['cloudflare_site_tag']
    r = http_json('https://api.cloudflare.com/client/v4/graphql', k['cloudflare_api_token'],
                  {'query': CF_Q, 'variables': {'acc': k['cloudflare_account_id'], 'f': f}})
    if r.get('errors'): raise RuntimeError('Cloudflare GraphQL: ' + str(r['errors'][0].get('message', '?'))[:120])
    rows = r['data']['viewer']['accounts'][0]['rumPageloadEventsAdaptiveGroups']
    return [{'path': x['dimensions'].get('requestPath') or '/', 'referer': x['dimensions'].get('refererHost') or '',
             'count': x['count']} for x in rows]


def fetch_polar(k, a, b):
    """-> список заказов {amount, net, created} в центах USD за неделю."""
    out, page = [], 1
    while page <= 20:
        r = http_json('https://api.polar.sh/v1/orders/?organization_id=%s&page=%d&limit=100' % (k['polar_org_id'], page),
                      k['polar_token'])
        for o in r.get('items', []):
            c = dt.datetime.fromisoformat(o['created_at'].replace('Z', '+00:00'))
            if a <= c < b:
                out.append({'amount': o.get('total_amount', o.get('amount', 0)) or 0,
                            'net': o.get('net_amount', o.get('amount', 0)) or 0, 'created': c})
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
def summarize(views, orders, posts=None, balance=None):
    """views: [{path, referer, count}], orders: [{amount, net}] в центах. -> dict чисел недели."""
    by = {}
    for v in views:
        p = norm_path(v['path']); by[p] = by.get(p, 0) + v['count']
    total = sum(by.values())
    ch = {c: by.get(c, 0) for c in CHANNELS}
    fun = {p: by.get(p, 0) for p in FUNNEL}
    return {'site_total': total, 'channels': ch, 'other': total - sum(ch.values()), 'funnel': fun,
            'orders': len(orders), 'gross': sum(o['amount'] for o in orders) / 100,
            'net': sum(o['net'] for o in orders) / 100, 'balance': None if balance is None else balance / 100,
            'posts': (posts or {}).get('posts'), 'post_views': (posts or {}).get('views')}


def pct(a, b): return (100.0 * a / b) if b else None


def fmt_pct(x): return '—' if x is None else ('%.2f' % x).replace('.', ',').rstrip('0').rstrip(',') + ' %'


def money(x): return ('$%.2f' % x).rstrip('0').rstrip('.').replace('.', ',')


def verdict(s):
    """Вердикт по §6.1 (Т1) и §6.2 — только то, что видно из недели."""
    buy, pay, thx = s['funnel']['/buy'], s['funnel']['/pay'], s['funnel']['/thanks']
    if s['orders'] >= 1: return 'Т1 = да (есть оплата). Дальше: С1/С4, посты про места раз в неделю.'
    if buy < 30: return 'Т1: до сайта не доходят (/buy < 30) — товар не виноват, чинить канал (Д1).'
    if buy < 100: return 'Т1: мало данных (/buy 30–99) — ещё неделя, те же правила.'
    if buy < 300: return 'Т1: люди доходят, не покупают (/buy ≥ 100, оплат 0) — менять объяснение или текст, ещё неделя.'
    return 'Т1: 0 оплат при /buy ≥ 300 — неделя по $9; снова 0 → надпись остаётся тихой кнопкой.'


def render(s, monday):
    sun = monday + dt.timedelta(days=6)
    wk = monday.isocalendar()[1]
    f = s['funnel']; c = s['channels']
    L = ['НЕДЕЛЯ %d (%d–%s)' % (wk, monday.day, sun.strftime('%d.%m'))]
    if s['posts'] is not None: L.append('Посты: %s, просмотров %s' % (s['posts'], '{:,}'.format(s['post_views'] or 0).replace(',', ' ')))
    else: L.append('Посты: нет данных (впиши в _private/sales-posts.json)')
    L.append('Сайт: %d заходов (/t %d, /i %d, /f %d, прочее %d)' % (s['site_total'], c['/t'], c['/i'], c['/f'], s['other']))
    L.append('Витрина /buy: %d -> /pay %d -> /thanks %d' % (f['/buy'], f['/pay'], f['/thanks']))
    bal = '' if s['balance'] is None else '; баланс %s (вывод при $%d)' % (money(s['balance']), GOAL_WITHDRAW)
    L.append('Polar: %d заказ(ов), %s, на руки ≈ %s%s' % (s['orders'], money(s['gross']), money(s['net']), bal))
    pv = pct(s['site_total'], s['post_views']) if s['post_views'] else None
    L.append('Доля: пост -> сайт %s; витрина -> оплата %s' % (fmt_pct(pv), fmt_pct(pct(f['/pay'], f['/buy']))))
    L.append('ВЕРДИКТ: ' + verdict(s))
    return '\n'.join(L)


# ---------- тестовые данные ----------
def demo_data():
    v = [('/', 'chka.am', 180), ('/', 'l.instagram.com', 40), ('/pogos-petros/', '', 165), ('/lenin/', '', 60),
         ('/t', '', 140), ('/i', '', 55), ('/f', '', 80), ('/buy', '', 190), ('/buy/', 'tiktok.com', 0),
         ('/pay', '', 31), ('/thanks', '', 3)]
    views = [{'path': p, 'referer': r, 'count': n} for p, r, n in v]
    orders = [{'amount': 1500, 'net': 1352}] * 3
    return views, orders, {'posts': 4, 'views': 410000}, 4050


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--demo', action='store_true'); ap.add_argument('--week', help='понедельник недели, ГГГГ-ММ-ДД')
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
        need = [n for n in ('cloudflare_api_token', 'cloudflare_account_id', 'polar_token', 'polar_org_id') if not k.get(n)]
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
