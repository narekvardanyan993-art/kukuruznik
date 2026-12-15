#!/usr/bin/env python3
"""Тесты прироста просмотров в утренней сводке (заставка «Музей сегодня», отзыв Нарека 15.12): python3 tools/test_morning_digest.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import morning_digest as M


def t_normal_gain_only_common_pairs():
    """Прирост — только по парам «видео|платформа», которые есть в обоих снимках; новая пара прироста не даёт."""
    prev = {'r1|tiktok': 100, 'r1|youtube': 50, 'r2|youtube': 10}
    cur = {'r1|tiktok': 130, 'r1|youtube': 50, 'r3|tiktok': 900}          # r2 пропал, r3 новый
    g, t, bad = M.view_gains(cur, [prev])
    assert g == {'r1|tiktok': 30, 'r1|youtube': 0} and bad == [], (g, bad)
    assert t['r3|tiktok'] == 900 and 'r2|youtube' not in t


def t_drop_is_collection_error():
    """Просмотры не уменьшаются: число ниже прежнего — ошибка сбора, прирост 0, «всего» не падает, пара названа в bad."""
    g, t, bad = M.view_gains({'r1|instagram+facebook': 0, 'r2|tiktok': 15}, [{'r1|instagram+facebook': 7228, 'r2|tiktok': 10}])
    assert g['r1|instagram+facebook'] == 0 and bad == ['r1|instagram+facebook'], (g, bad)
    assert t['r1|instagram+facebook'] == 7228 and g['r2|tiktok'] == 5


def t_zero_snapshot_does_not_become_baseline():
    """Случай 14–15.12: вчерашний снимок с нулями (сбой), сегодня нормальные числа → прирост от настоящего максимума, не +11 559."""
    day13 = {'r17|instagram+facebook': 7228, 'r23|instagram+facebook': 502, 'r17|youtube': 2637}
    day14 = {'r17|instagram+facebook': 0, 'r23|instagram+facebook': 0, 'r17|youtube': 2684}      # сбор Meta вернул нули
    day15 = {'r17|instagram+facebook': 7251, 'r23|instagram+facebook': 523, 'r17|youtube': 2715}
    g14, t14, bad14 = M.view_gains(day14, [day13])
    assert sum(g14.values()) == 47 and set(bad14) == {'r17|instagram+facebook', 'r23|instagram+facebook'}, (g14, bad14)   # не −7730
    assert t14['r17|instagram+facebook'] == 7228
    g15, t15, bad15 = M.view_gains(day15, [day13, day14])
    assert g15 == {'r17|instagram+facebook': 23, 'r23|instagram+facebook': 21, 'r17|youtube': 31} and bad15 == [], g15   # не +7251


def t_first_snapshot_and_tiles():
    assert M.view_gains({'r1|tiktok': 5}, []) == ({}, {'r1|tiktok': 5}, [])
    assert [M.TILE_OF[k] for k in ('tiktok', 'youtube', 'instagram', 'instagram+facebook', 'facebook')] == ['tiktok', 'youtube', 'instagram', 'instagram', 'facebook']


if __name__ == '__main__':
    n = 0
    for k, f in list(globals().items()):
        if k.startswith('t_'): f(); n += 1; print('ok', k)
    print('%d тестов зелёные' % n)
