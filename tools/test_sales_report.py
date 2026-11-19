#!/usr/bin/env python3
"""Тесты С2: python3 tools/test_sales_report.py"""
import sys, os, subprocess, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import sales_report as sr

def t_demo_block():
    v, o, p, b = sr.demo_data()
    out = sr.render(sr.summarize(v, o, p, b), dt.date(2026, 11, 16))
    assert out.startswith('НЕДЕЛЯ 47 (16–22.11)'), out
    assert 'ВИЗИТОВ 198' in out and 'ПРОСМОТРОВ 956' in out, out
    assert '  пн 16.11    20 /  180 / 0' in out and '  пт 20.11    15 /  221 / 2' in out, out
    assert 'tiktok 60' in out and 'прямые 55' in out and 'instagram 38' in out, out
    assert '/pogos-petros' in out and '(здание)' in out and '/w ' in out, out
    assert 'Витрина (просмотры): /buy 190 -> /pay 31 -> /thanks 3' in out, out
    assert 'Надпись: 2 зак., $30' in out and 'Обои: 1 зак., $3,' in out, out
    assert 'Polar итого: 3 заказ(ов), $33, на руки ≈ $29,34; баланс $40,5 ' in out, out
    assert 'пост -> сайт (визиты) 0,05 %' in out and 'оплату надписи' not in out and 'оплата надписи 1,05 %' in out, out
    assert 'ВЕРДИКТ: Т1 = да' in out

def t_visits_not_views():
    s = sr.summarize([{'path': '/', 'referer': '', 'date': '2026-11-16', 'views': 10, 'visits': 2}], [])
    assert s['visits'] == 2 and s['views'] == 10
    s = sr.summarize([{'path': '/', 'referer': '', 'count': 7}], [])  # старый формат: count = просмотры
    assert s['views'] == 7 and s['visits'] == 0

def t_sources():
    for h, w in (('', 'прямые'), ('com.tiktok', 'прочее'), ('www.tiktok.com', 'tiktok'), ('l.instagram.com', 'instagram'),
                 ('l.facebook.com', 'facebook'), ('chka.am', 'внутренние'), ('www.google.com', 'поиск')):
        if w != 'прочее': assert sr.source_of(h) == w, (h, sr.source_of(h))

def t_classify():
    assert sr.classify_order({'product_id': 'W1'}, {'W1'}) == 'wallpapers'
    assert sr.classify_order({'product_name': 'Обои chka.am 01'}) == 'wallpapers'
    assert sr.classify_order({'product_name': 'Надпись в камне'}) == 'inscription'
    assert sr.classify_order({'product_name': 'X', 'custom': {'spot': 'A1'}}) == 'inscription'
    assert sr.classify_order({'product_name': 'X'}) == 'other'

def t_refund_and_zero_days():
    o = [{'amount': 300, 'net': 230, 'kind': 'wallpapers', 'status': 'refunded'}]
    s = sr.summarize([], o)
    assert s['orders'] == 0 and s['refunded'] == 1
    out = sr.render(s, dt.date(2026, 11, 16))
    assert '  вс 22.11' in out and 'возвратов 1' in out, out

def t_norm():
    assert sr.norm_path('/buy/?utm=1') == '/buy' and sr.norm_path('/t/index.html') == '/t' and sr.norm_path('') == '/'

def t_verdicts():
    def s(buy, orders): return {'funnel': {'/buy': buy, '/pay': 0, '/thanks': 0}, 'orders': orders}
    assert 'до сайта не доходят' in sr.verdict(s(10, 0))
    assert 'мало данных' in sr.verdict(s(50, 0))
    assert 'доходят, не покупают' in sr.verdict(s(150, 0))
    assert '$9' in sr.verdict(s(400, 0))

def t_no_keys():
    env = {k: v for k, v in os.environ.items() if not k.startswith('CHKA_')}
    r = subprocess.run([sys.executable, '-I', str(ROOT / 'tools/sales_report.py')], capture_output=True, text=True, env=env)
    if not (ROOT / '_private/sales-keys.json').exists():
        assert r.returncode == 2 and 'Нет ключей' in r.stderr, (r.returncode, r.stderr)

def t_week():
    assert sr.last_week_monday(dt.date(2026, 11, 23)) == dt.date(2026, 11, 16)
    a, b = sr.week_bounds(dt.date(2026, 11, 16)); assert (b - a).days == 7

def t_empty():
    out = sr.render(sr.summarize([], []), dt.date(2026, 11, 16))
    assert 'нет данных' in out and '—' in out

if __name__ == '__main__':
    n = 0
    for k, f in list(globals().items()):
        if k.startswith('t_'): f(); n += 1; print('ok', k)
    print('%d тестов зелёные' % n)
