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
    assert 'Сайт: 944 заходов (/t 140, /i 55, /f 80, прочее 669)' in out, out
    assert 'Витрина /buy: 190 -> /pay 31 -> /thanks 3' in out, out
    assert 'Polar: 3 заказ(ов), $45, на руки ≈ $40,56; баланс $40,5 ' in out, out
    assert 'витрина -> оплата 16,32 %' in out, out
    assert 'ВЕРДИКТ: Т1 = да' in out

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
