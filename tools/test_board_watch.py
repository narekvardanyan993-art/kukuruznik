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

# 9. (147) имена из двух слов, имя из agents.json, служебные файлы
AG = {'agents': [{'id': 'D1', 'name': 'Агент 1', 'state': 'on', 'aliases': ['Duet A', 'Duet 1']},
                 {'id': 'D2', 'name': 'Агент 2', 'state': 'on', 'aliases': ['Duet B', 'Duet 2']},
                 {'id': 'C', 'name': '«C»', 'state': 'on'}]}
KN = sorted(['DUET A', 'DUET B', 'DUET 1', 'DUET 2', 'D1', 'D2', 'C', 'АГЕНТ 1', 'АГЕНТ 2'], key=len, reverse=True)
r = P('T3 [ДЛЯ Duet B] Порядок в правилах', KN)
check('147 ДЛЯ Duet B целиком (по agents.json)', r and r['who'] == 'Duet B' and r['topic'] == 'Порядок в правилах', r)
r = P('T3 [ДЛЯ Duet B] Порядок в правилах')
check('147 ДЛЯ Duet B целиком и без agents.json (одиночная буква)', r and r['who'] == 'Duet B' and r['topic'] == 'Порядок в правилах', r)
r = P('T1 [ВЗЯЛ Duet A 19:40] СРОЧНО: Звартноц', KN)
check('147 ВЗЯЛ Duet A 19:40', r and r['who'] == 'Duet A' and r['at'] == (19, 40) and r['topic'] == 'СРОЧНО: Звартноц', r)
r = P('T9 ДЛЯ Duet 2 тема', KN)
check('147 ДЛЯ Duet 2 (цифра)', r and r['who'] == 'Duet 2' and r['topic'] == 'тема', r)
r = P('T4 ДЛЯ C иконки', KN)
check('147 ДЛЯ C — имя из одной буквы, тема не съедена', r and r['who'] == 'C' and r['topic'] == 'иконки', r)
r = P('T4 ДЛЯ Duet тема', [])
check('147 «ДЛЯ Duet тема» без второй буквы — имя одно слово', r and r['who'] == 'Duet' and r['topic'] == 'тема', r)
for nm in ('00 ПРАВИЛА ДОСКИ (с 22.12.2026) — читать первым.gdoc', '00 ДОПОЛНЕНИЕ к T01, T02 (22.12 20:00): девиз.gdoc', 'cirk-golos-v3.zip (голос Roger + 4 звука)',
           'архив.zip', 'РЕЗУЛЬТАТ T02 — чистовик.gdoc', 'Результат T02.gdoc', 'голос.mp3', 'ВЛОЖЕНИЕ к T05.pdf', 'кадр.PNG'):
    check('147 служебное, не «не по формату»: ' + nm[:30], B.is_service(nm), nm)
check('147 обычная заметка — не служебное', not B.is_service('просто заметка') and not B.is_service('T99 непонятно что') and not B.is_service('T01 [СВОБОДНО] тема.gdoc'))

with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('00 ПРАВИЛА ДОСКИ — читать первым.gdoc', '19:00'), ('00 ДОПОЛНЕНИЕ к T01 (22.12 20:00).gdoc', '19:00'),
                           ('cirk-golos-v3.zip (голос Roger + 4 звука)', '19:00'), ('РЕЗУЛЬТАТ T02 — чистовик.gdoc', '19:00'), ('голос.mp3', '19:00'),
                           ('T01 [ВЗЯЛ Duet A 19:40] Звартноц.gdoc', '19:40'), ('T02 [ВЗЯЛ Duet B 19:37] Цирк.gdoc', '19:37'),
                           ('T03 [ДЛЯ Duet B] Порядок.gdoc', '19:00'), ('T04 [СВОБОДНО] а', '19:00'), ('T07 [СВОБОДНО] б', '19:00'),
                           ('настоящий мусор.txt.bak', '19:00')])
    (repo / '_private' / 'agents.json').write_text(json.dumps(AG, ensure_ascii=False), encoding='utf-8')
    # старая память с обрезком «DUET» (так было на живой доске) не должна воскресить строку «Свободны: DUET»
    (repo / '_private' / 'board-state.json').write_text(json.dumps({'executors': {'DUET': '2026-12-22 18:00', 'DUET A': '2026-12-22 18:00'}}), encoding='utf-8')
    o, md = go(repo, board)
    check('147 служебные файлы не «не по формату»', o['unparsed'] == ['настоящий мусор.txt.bak'] and len(o['service_files']) == 5, (o['unparsed'], o['service_files']))
    check('147 в md «не по формату» только про настоящий мусор: 1 файл', 'не по формату: 1 файл' in md, md)
    check('147 исполнители D1 и D2, обрезка DUET нет', set(o['executors']) >= {'D1', 'D2'} and 'DUET' not in o['executors'] and 'DUET A' not in o['executors'], list(o['executors']))
    check('147 D1 занят T1, D2 занят T2', o['executors']['D1']['taken'] == [1] and o['executors']['D2']['taken'] == [2], o['executors'])
    check('147 в md имя из agents.json, нет «DUET»', 'Агент 1' in md and 'Агент 2' in md and 'DUET' not in md.upper().replace('DUET_', ''), md)
    check('147 строки «Свободны: DUET» нет', not any(l.startswith('Свободны:') and 'DUET' in l.upper() for l in md.splitlines()), md)
    # ДЛЯ Duet B: через 4 часа без ВЗЯЛ — тревога называет «Агент 2», а не «Duet»
    (board / 'T02 [ВЗЯЛ Duet B 19:37] Цирк.gdoc').unlink()
    (board / 'T01 [ВЗЯЛ Duet A 19:40] Звартноц.gdoc').unlink()
    o, md = go(repo, board, NOW + dt.timedelta(hours=4))
    check('147 тревога про ДЛЯ — по имени из agents.json', alerts(o, 'T3') and 'Агент 2' in alerts(o, 'T3')[0], o['alerts'])
    check('147 простой: Агент 1 без дела по имени', alerts(o, 'Агент 1 без дела'), o['alerts'])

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

# 9. 149: задачи «C», которые застрянут, и счёт пользы заходов (выдуманные задачи по образцу 140–145)
ALLOW = 'Read\nBash(python3:*)\nBash(cp:*)\nBash(mv:*)\nBash(git add:*)\nBash(git commit:*)\nBash(git diff:*)\nBash(git status:*)\n'
DENY = 'Bash(rm:*)\nBash(python3 tools/publish_hub.py:*)\n'
T140 = ('sonnet\nЗАДАЧА: собрать.\nДано:\n- патч _private/in/B31.patch сделан от чистого HEAD.\nСДЕЛАТЬ:\n1. Копия: tar изменённых файлов в _private/backup/.\n'
        '2. Наложить оба патча.\n3. Временное (tools/_shot.mjs) не коммитить.\n4. python3 tools/build_engine.py --check\nНЕЛЬЗЯ: git push, publish_*, tar -x.\nГОТОВО, когда: коммит есть.\n')
T142 = ('sonnet\nЗАДАЧА: собрать.\nДано:\n- _private/in/B31.patch.\n1. Временное (tools/_shot.mjs) не коммитить.\n2. Коммит 1: всё накопленное как есть.\n'
        '3. Перенести из B31.patch то, чего в дереве нет.\nНЕЛЬЗЯ: git push.\nГОТОВО, когда: два коммита.\n')
T143 = ('sonnet\nЗАДАЧА: доделать заход 142; требования — _private/runs/142-b.task.\nКоммитить только названные пути: `git commit -m "…" -- <пути>`.\n'
        'НЕЛЬЗЯ: git push, git reset.\nГОТОВО, когда: два коммита.\n')
T144 = ('sonnet\nЗАДАЧА: проверить. Файлы B31 уже перенёс советник.\n1. python3 tools/build_engine.py --check.\n2. `git diff --cached --stat -- <пути>`.\n'
        '3. Коммит: git commit -m "e2.0.104" -- <пути>.\nНЕЛЬЗЯ: git push, launchctl, git reset, tar, publish_hub.py.\nГОТОВО, когда: зелёное, коммит есть.\n')
T145 = ('sonnet\nЗАДАЧА: сторож. Сбор (tools/stats*, _private/runs/stats-collect.log).\nНЕЛЬЗЯ: git push, ставить launchd, трогать e2/.\nГОТОВО, когда: тест зелёный; один коммит по путям.\n')
with tempfile.TemporaryDirectory() as tmp:
    repo, board = mk(tmp, [('T1 СВОБОДНО раз', '19:00'), ('T2 СВОБОДНО два', '19:00')])
    pv = repo / '_private'
    (pv / 'b-allow.txt').write_text(ALLOW); (pv / 'b-deny.txt').write_text(DENY)
    (pv / 'in').mkdir(); (pv / 'in' / 'B31.patch').write_text('x')
    for n, t in (('140-a', T140), ('142-b', T142), ('143-c', T143), ('144-d', T144), ('145-e', T145)):
        (pv / 'runs' / (n + '.task')).write_text(t)
    allow, deny = B.load_rules(repo)
    L = lambda n: B.lint_text((pv / 'runs' / (n + '.task')).read_text(), repo, allow, deny, n)
    check('149 140 поймана (tar, патч)', any(i[0] == 'tar' for i in L('140-a')) and any('патч' in i[0] for i in L('140-a')), L('140-a'))
    check('149 142 поймана (патч, коммит «всё»)', any('патч' in i[0] for i in L('142-b')) and any('всё накопленное' in i[0] for i in L('142-b')), L('142-b'))
    check('149 143 поймана через 142', any('из 142-b' in i[0] for i in L('143-c')), L('143-c'))
    check('149 144 проходит (слова под НЕЛЬЗЯ не ошибка)', L('144-d') == [], L('144-d'))
    check('149 145 проходит', L('145-e') == [], L('145-e'))
    bad = lambda t: B.lint_text(t, repo, allow, deny, 'x')
    check('149 нет первой строки-модели', any(i[0] == 'первая строка' for i in bad('ЗАДАЧА: сделать то-то в проекте\nГОТОВО, когда: ок\n')))
    check('149 модель, которой нет', any('модель' in i[0] for i in bad('gpt9\nЗАДАЧА\nГОТОВО, когда: ок\n')))
    check('149 нет «ГОТОВО, когда»', any('ГОТОВО' in i[0] for i in bad('sonnet\nЗАДАЧА: сделать\n')))
    check('149 файла из «Дано» нет', any(i[0] == 'tools/net_takogo.py' for i in bad('sonnet\nДано:\n- tools/net_takogo.py\nСДЕЛАТЬ: 1. прочитать\nГОТОВО, когда: ок\n')))
    check('149 запрещённый скрипт из b-deny', any('publish_hub' in i[0] for i in bad('sonnet\nпрогнать publish_hub.py --dry-run\nГОТОВО, когда: ок\n')))
    check('149 модель с @a и haiku — нормально', not bad('haiku@a\nЗАДАЧА\nГОТОВО, когда: ок\n'))
    why = lambda t: B.lint_text(t, repo, allow, deny, 'x', why_c=True)
    check('24.12 --lint: без «ПОЧЕМУ C:» задача не проходит', any('ПОЧЕМУ C' in i[0] for i in why('sonnet\nЗАДАЧА: опись\nГОТОВО, когда: ок\n')))
    check('24.12 --lint: со строкой «ПОЧЕМУ C: …» проходит', not why('sonnet\nЗАДАЧА: движок\nПОЧЕМУ C: правка e2/src, ошибка останавливает сайт\nГОТОВО, когда: ок\n'))
    tf = Path(repo) / 'lint-why.task'; tf.write_text('sonnet\nЗАДАЧА: опись\nГОТОВО, когда: ок\n')
    check('24.12 --lint: код 1, если не проходит', B.main(['--root', str(repo), '--lint', str(tf)]) == 1)
    # сторож сам: очереди → тревоги и строки в board.md
    (pv / 'queue' / '140-a.task').write_text(T140); (pv / 'queue-fast' / '144-d.task').write_text(T144)
    o, md = go(repo, board)
    check('149 в тревогах «задача 140-a застрянет», 144-d нет', alerts(o, 'задача 140-a застрянет') and not alerts(o, '144-d'), o['alerts'])
    check('149 строка про застрявшую задачу в board.md', 'задача 140-a застрянет' in md, md)
    # счёт пользы
    def lg(n, start, end, body, task='sonnet\nГОТОВО, когда: коммит есть.\n'):
        (pv / 'runs' / (n + '.log')).write_text('START %s\n%s\nEND %s code=0 acct=b\n' % (start, body, end)); (pv / 'runs' / (n + '.task')).write_text(task)
    good = 'AGENT REPORT\nDONE:\n- сделал\nNOT DONE / SKIPPED:\n- none\nGIT: branch x | commits abc1234 | pushed: no\n'
    lg('r-ok', '2026-12-22 18:00:00', '2026-12-22 18:10:00', '```\n' + good + '```')
    lg('r-empty', '2026-12-22 18:10:00', '2026-12-22 18:20:00', 'AGENT REPORT\nDONE:\n- none\nGIT: commits none | pushed: no')
    lg('r-nocommit', '2026-12-22 18:20:00', '2026-12-22 18:50:00', 'AGENT REPORT\nDONE:\n- правка\nGIT: commits none | pushed: no')
    lg('r-blocked', '2026-12-22 18:50:00', '2026-12-22 19:00:00', 'Команда tar требует одобрения, остановился.')
    lg('r-old', '2026-12-01 10:00:00', '2026-12-01 11:00:00', 'нет отчёта')
    S = B.runs_stats(repo, NOW)
    check('149 счёт: заходов 4 (старый не считаем), впустую 3, 50 мин', S['total'] == 4 and S['wasted'] == 3 and S['wasted_min'] == 50, S)
    check('149 худшая причина — по минутам (нет коммита 30)', S['worst'][0]['why'] == 'нет коммита' and S['worst'][0]['min'] == 30, S['worst'])
    check('149 «команда не разрешена» названа причиной', any('не разрешена' in w['why'] for w in S['worst']), S['worst'])
    o, md = go(repo, board)
    check('149 в board.md «заходов 4, впустую 3»', 'заходов 4, впустую 3' in md, md)
    check('149 board.md ≤ 25 строк', len(md.splitlines()) <= B.MD_MAX, len(md.splitlines()))

print('\n%s' % ('ВСЁ ЗЕЛЁНОЕ' if not FAILS else 'КРАСНЫЕ: ' + ', '.join(FAILS)))
sys.exit(1 if FAILS else 0)
