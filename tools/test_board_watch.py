#!/usr/bin/env python3
"""Тесты сторожа доски: python3 tools/test_board_watch.py — на выдуманных папках (настоящей доски и Drive не трогают)."""
import datetime as dt, json, os, sys, tempfile, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import board_watch as B
import tech_watch as W

NOW = dt.datetime(2026, 12, 22, 20, 0)
FAILS = []


def check(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name + ((' — ' + str(extra)) if (extra and not cond) else ''))
    if not cond:
        FAILS.append(name)


def mk(tmp, board_files, runner='19:50 готово 100-x', queue=(), fast=(), gem=()):
    """Выдуманный Мак: <tmp>/repo/_private/..., <tmp>/board/<файлы доски> со своим временем изменения."""
    repo, board = Path(tmp) / 'repo', Path(tmp) / 'board'
    for d in ('runs', 'queue', 'queue-fast', 'gemini-in'):
        (repo / '_private' / d).mkdir(parents=True)
    board.mkdir()
    (repo / '_private' / 'runs' / '_runner.out').write_text('18:00 старт 99-a (sonnet)\n' + runner + '\n', encoding='utf-8')
    for n in queue: (repo / '_private' / 'queue' / (n + '.task')).write_text('x')
    for n in fast: (repo / '_private' / 'queue-fast' / (n + '.task')).write_text('x')
    for n in gem: (repo / '_private' / 'gemini-in' / (n + '.md')).write_text('x')
    for name, hm in board_files:
        p = board / name
        p.write_text('недоступно')
        t = dt.datetime.combine(NOW.date(), dt.time(int(hm[:2]), int(hm[3:5]))).timestamp()
        os.utime(p, (t, t))
    return repo, board


def go(repo, board, now=NOW):
    return B.run(repo, str(board), now, True)


def alerts(o, word):
    return [a for a in o['alerts'] if word in a]


with tempfile.TemporaryDirectory() as tmp:
    # 1. разбор названий
    P = B.parse_name
    check('parse СВОБОДНО', P('T5 СВОБОДНО сделать иконки.gdoc')['status'] == 'СВОБОДНО' and P('T5 СВОБОДНО сделать иконки.gdoc')['topic'] == 'сделать иконки')
    r = P('T12 [ВЗЯЛ C 14:30] тема про Погоса')
    check('parse ВЗЯЛ в скобках', r and r['who'] == 'C' and r['at'] == (14, 30) and r['topic'] == 'тема про Погоса', r)
    r = P('Т7 ВЗЯЛ Советник 9:05 — тема')
    check('parse русская Т, имя словом, время без нуля', r and r['num'] == 7 and r['who'] == 'Советник' and r['at'] == (9, 5) and r['topic'] == 'тема', r)
    r = P('T3 ДЛЯ G картинки')
    check('parse ДЛЯ X', r and r['status'] == 'ДЛЯ' and r['who'] == 'G' and r['topic'] == 'картинки', r)
    check('parse ПРЕДЛАГАЮ/СТОП/ЗАКРЫТО/ГОТОВО', all(P('T1 %s тема' % s) for s in ('ПРЕДЛАГАЮ', 'СТОП', 'ЗАКРЫТО', 'ГОТОВО')))
    check('parse мусор → None', P('просто файл.txt') is None and P('T x СВОБОДНО') is None and P('T9 НЕИЗВЕСТНО тема') is None and P('') is None)
    nfd = unicodedata.normalize('NFD', 'T4 ГОТОВО тема со словом «йод»')
    check('parse NFD (Drive на Маке)', P(nfd) and P(nfd)['status'] == 'ГОТОВО')

# 2. хорошая доска: тревог нет
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('T1 СВОБОДНО тема раз', '19:00'), ('T2 СВОБОДНО тема два', '19:00'), ('T3 ВЗЯЛ C 19:30 в работе', '19:30'),
                           ('T4 ГОТОВО сделано', '19:40'), ('T5 ЗАКРЫТО старое', '10:00')], runner='19:30 старт 145-x (sonnet)')
    o, md = go(repo, board)
    check('здоровая доска: тревог нет', not o['alerts'], o['alerts'])
    check('счётчики', o['counts']['СВОБОДНО'] == 2 and o['counts']['ВЗЯЛ'] == 1 and o['counts']['ГОТОВО'] == 1 and o['counts']['ЗАКРЫТО'] == 1, o['counts'])
    check('C занят (карточка + раннер)', o['executors']['C']['taken'] == [3] and o['executors']['C']['busy_mac'])
    check('ждёт советника: T4', [w['num'] for w in o['waiting_advisor']] == [4])
    check('board.md до 25 строк и без пути', len(md.splitlines()) <= 25 and 'T3' in md and 'Свободных карточек' in md)
    check('файлы записаны', all((repo / '_private' / f).exists() for f in ('board.md', 'board.json', 'board-state.json')))
    check('board.json читается', json.loads((repo / '_private' / 'board.json').read_text())['counts']['ВЗЯЛ'] == 1)

# 3. карточка висит > 3 ч, ГОТОВО не забрана, мало свободных
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('T1 СВОБОДНО одна', '19:00'), ('T2 ВЗЯЛ G 15:30 долгая', '15:30'), ('T3 ГОТОВО давно', '14:00'),
                           ('T4 ДЛЯ C ждёт', '15:00'), ('T5 ПРЕДЛАГАЮ идея', '19:50')])
    o, md = go(repo, board)
    check('висит ВЗЯЛ >3 ч', alerts(o, 'T2'), o['alerts'])
    check('висит ГОТОВО >3 ч', alerts(o, 'T3'))
    check('висит ДЛЯ >3 ч', alerts(o, 'T4'))
    check('ПРЕДЛАГАЮ свежее — не висит', not alerts(o, 'T5'))
    check('свободных меньше двух', alerts(o, 'Свободных'), o['alerts'])
    check('в md есть «Висит» и «Тревоги»', 'Висит дольше 3' in md and 'Тревоги' in md)
    # время ВЗЯЛ позже «сейчас» = вчера
    repo2, board2 = mk(tmp + '/b', [('T1 СВОБОДНО а', '19:00'), ('T2 СВОБОДНО б', '19:00'), ('T3 ВЗЯЛ C 23:00 ночное', '19:00')])
    o2, _ = go(repo2, board2)
    check('ВЗЯЛ 23:00 при now 20:00 — вчера, висит', alerts(o2, 'T3'), o2['alerts'])

# 4. исполнитель без дела > 1 ч при свободных карточках (память состояния между проверками)
with tempfile.TemporaryDirectory() as tmp:
    files = [('T1 СВОБОДНО а', '19:00'), ('T2 СВОБОДНО б', '19:00'), ('T3 ВЗЯЛ G 19:50 дело', '19:50')]
    repo, board = mk(tmp, files)
    go(repo, board, NOW)                                              # G занят — запомнили
    (board / 'T3 ВЗЯЛ G 19:50 дело').rename(board / 'T3 ГОТОВО дело')
    o, _ = go(repo, board, NOW + dt.timedelta(minutes=30))
    check('G свободен 30 мин — тревоги нет', not alerts(o, 'без дела'), o['alerts'])
    o, md = go(repo, board, NOW + dt.timedelta(minutes=90))
    check('G свободен 90 мин при свободных — тревога', alerts(o, 'G без дела'), o['alerts'])
    check('в md: «Свободны: G»', 'Свободны:' in md and 'G' in md)
    # свободных карточек нет — простой не тревога
    for n in ('T1 СВОБОДНО а', 'T2 СВОБОДНО б'):
        (board / n).rename(board / n.replace('СВОБОДНО', 'ЗАКРЫТО'))
    o, _ = go(repo, board, NOW + dt.timedelta(minutes=95))
    check('нет свободных — простой G не тревога, но «свободных меньше двух»', not alerts(o, 'без дела') and alerts(o, 'Свободных'), o['alerts'])

# 5. два файла с одним номером — главный новее
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('T7 ВЗЯЛ C 10:00 старое', '10:00'), ('T7 ГОТОВО новое', '19:00'), ('T8 СВОБОДНО х', '19:00')])
    o, _ = go(repo, board)
    c7 = [c for c in o['cards'] if c['num'] == 7]
    check('дубль: одна карточка T7, главная — ГОТОВО (новее)', len(c7) == 1 and c7[0]['status'] == 'ГОТОВО' and c7[0]['dups'] == 1, c7)

# 6. мусор в названиях и нет папки — не падаем
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('просто заметка.txt', '19:00'), ('T99 непонятно что', '19:00'), ('.DS_Store', '19:00'), ('T1 СВОБОДНО а', '19:00')])
    o, md = go(repo, board)
    check('не по формату — в списке, не падаем', len(o['unparsed']) == 2 and len(o['cards']) == 1, o['unparsed'])
    check('не по формату — строка в md', 'не по формату' in md)
    o, md = B.run(repo, str(Path(tmp) / 'нет-такой'), NOW, True)
    check('папки нет: board_visible false, тревог нет, md говорит об этом', not o['board_visible'] and not o['alerts'] and 'Доску не вижу' in md)
    check('папки нет: очереди Мака всё равно описаны', 'Мак: очередь' in md)
    check('main() с пустой --root не падает', B.main(['--root', str(Path(tmp) / 'пусто'), '--board-dir', str(Path(tmp) / 'нет'), '--no-write']) == 0)

# 7. очереди Мака
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('T1 СВОБОДНО а', '19:00'), ('T2 СВОБОДНО б', '19:00')], runner='19:55 старт 150-дело (opus)',
                     queue=['151-a', '152-b'], fast=['153-c'], gem=['j1', 'j2', 'j3'])
    o, md = go(repo, board)
    m = o['mac']
    check('очереди: 2 / 1 / 3, раннер занят', (m['queue'], m['queue_fast'], m['gemini_in']) == (2, 1, 3) and m['runner_busy'] and m['runner_task'] == '150-дело', m)
    check('C и G заняты по очередям', o['executors']['C']['busy_mac'] and o['executors']['G']['busy_mac'])
    # длинная доска режется до 25 строк
    many = [('T%d ГОТОВО тема номер %d' % (i, i), '19:00') for i in range(1, 60)]
    repo, board = mk(tmp + '/m', many + [('T100 ВЗЯЛ C 10:00 долго', '10:00')])
    o, md = go(repo, board)
    check('до 25 строк при 60 карточках', len(md.splitlines()) <= 25, len(md.splitlines()))

# 8. техработник подхватывает тревоги доски
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('T1 СВОБОДНО одна', '19:00'), ('T2 ВЗЯЛ G 12:00 долгая', '12:00')])
    go(repo, board)
    c = W.Ctx(repo, Path(tmp) / 'home', Path(tmp) / 't', NOW)
    ex = W.extra_checks(c, [])
    texts = [w['text'] for r in ex for w in r['why']]
    check('tech_watch видит тревоги доски', any('T2' in t for t in texts) and any(r['id'].startswith('board') for r in ex), texts)
    old = NOW + dt.timedelta(hours=5)
    c2 = W.Ctx(repo, Path(tmp) / 'home', Path(tmp) / 't', old)
    check('tech_watch не верит старому board.json (>1 ч)', not [r for r in W.extra_checks(c2, []) if r['id'].startswith('board')])

print('\n%s' % ('ВСЁ ЗЕЛЁНОЕ' if not FAILS else 'КРАСНЫЕ: ' + ', '.join(FAILS)))
sys.exit(1 if FAILS else 0)
