#!/usr/bin/env python3
"""Тесты техработника (B30): python3 tools/test_tech_watch.py

Главный тест — на копиях логов Мака за 18.12 (tools/test_fixtures/tech_watch, ник комментатора обезличен):
сторож должен сам найти поломки того дня — Instagram и Facebook не читаются, повтор в очереди лайков,
ответ не веткой (WRONGPLACE), — и не ругать то, что работает.
"""
import os, sys, json, shutil, tempfile, time, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import tech_watch as W

FIX = ROOT / 'tools' / 'test_fixtures' / 'tech_watch'
NOW = dt.datetime(2026, 12, 18, 21, 35)
# время изменения каждого лога на Маке в момент снимка (у логов со временем в строках — последняя строка)
MT = {'comments-collect.log': '19:43', 'replies.log': '21:30', 'hypolish.log': '21:30', 'gemini-pump.log': '10:41',
      'idle-board.log': '21:27', 'mac-optimize.log': '05:00', '_runner.out': '17:12', 'chrome-guard.log': '21:24'}


def touch(p, hm, day=NOW.date()):
    t = dt.datetime.combine(day, dt.time(int(hm[:2]), int(hm[3:5]))).timestamp()
    os.utime(p, (t, t))


def mac_tree(tmp):
    """Раскладка как на Маке: <tmp>/repo/_private/runs/*.log, <tmp>/home/chka-helper/helper.log, <tmp>/t для файлов ошибок launchd."""
    r, h, t = Path(tmp) / 'repo', Path(tmp) / 'home', Path(tmp) / 't'
    runs = r / '_private' / 'runs'; runs.mkdir(parents=True); (h / 'chka-helper').mkdir(parents=True); t.mkdir()
    (r / 'content').mkdir(); shutil.copy(ROOT / 'content' / 'automations.json', r / 'content' / 'automations.json')
    for f, hm in MT.items():
        shutil.copy(FIX / 'runs' / f, runs / f); touch(runs / f, hm)
    shutil.copy(FIX / 'runs' / 'helper.log', h / 'chka-helper' / 'helper.log'); touch(h / 'chka-helper' / 'helper.log', '16:43')
    for f in ('agents.json', 'duet-seen.json'): shutil.copy(FIX / f, r / '_private' / f)
    for d in ('done', 'failed'): (r / '_private' / 'gemini-in' / d).mkdir(parents=True)
    (r / '_private' / 'gemini-in' / 'failed' / '102-ui-sounds.md').write_text('x')
    # сводка и просмотры — свежие (их логов в архиве нет: отдельные проверки результата)
    (r / 'report' / 'digest').mkdir(parents=True); (r / 'report' / 'digest' / '2026-12-18.md').write_text('# сводка\n')
    touch(r / 'report' / 'digest' / '2026-12-18.md', '10:16')
    for n, hm in (('morning-digest.log', '10:16'), ('stats-collect.log', '09:33')):
        (runs / n).write_text('ок\n'); touch(runs / n, hm)
    (r / '_private' / 'content-stats.json').write_text('{}'); touch(r / '_private' / 'content-stats.json', '09:33')
    (r / 'report' / 'speed').mkdir(parents=True)
    for n in ('launchd.log', '2026-12-18.md'): (r / 'report' / 'speed' / n).write_text('ок\n'); touch(r / 'report' / 'speed' / n, '03:34')
    (runs / 'tech-watch.log').write_text('')
    return W.Ctx(r, h, t, NOW)


def by_id(st):
    return {i['id']: i for i in st['items']}


def t_today_breakages():
    with tempfile.TemporaryDirectory() as tmp:
        st = W.collect(mac_tree(tmp)); b = by_id(st)
        al = '\n'.join(st['alerts'])
        # Instagram и Facebook: последняя запись — ошибка, с 19:41 (17:40 читались)
        assert b['comments']['state'] == 'broken', b['comments']
        assert 'Instagram и Facebook не читаются с 19:41' in al, al
        assert '5 из 6' in al, al                                            # ошибка в 5 из 6 последних заходов
        assert 'TikTok' not in al and 'YouTube' not in al, al                # они читаются
        # ответы: WRONGPLACE и одни и те же лайки в каждом заходе
        assert b['replies']['state'] == 'broken', b['replies']
        assert 'ушёл не веткой' in al and 'одни и те же 2 отметки повторяются в каждом заходе (12 раз подряд)' in al, al
        # «C» по кругу на одном деле — предупреждение, не поломка
        assert b['runner_c']['state'] in ('warn', 'idle', 'ok'), b['runner_c']
        assert any('по кругу' in w['text'] for w in b['runner_c']['why']), b['runner_c']
        # то, что работает — зелёное
        for k in ('idleboard', 'chromeguard', 'hypolish', 'optimize', 'digest', 'stats', 'speedcheck'):
            assert b[k]['state'] == 'ok', (k, b[k])
        assert b['geminipump']['state'] == 'idle', b['geminipump']          # очередь пуста, лог молчит — это не поломка
        assert st['broken'] == 2, (st['broken'], al)
        for a in st['alerts']:                                              # без кодов и путей
            assert '/' not in a and '_private' not in a and '#c=' not in a and '.log' not in a, a


def t_wrongplace_repeat():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        p = c.root / '_private' / 'runs' / 'replies.log'
        p.write_text(''.join('\nИТОГ ОТВЕТЫ\n- https://www.tiktok.com/tiktokstudio/comment#c=ea01cca1f9 → WRONGPLACE\n' for _ in range(3)))
        touch(p, '21:30')
        st = W.collect(c); al = '\n'.join(st['alerts'])
        assert 'ответ не веткой повторяется (3 раза подряд)' in al, al


def t_late_and_dead():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        p = c.root / '_private' / 'runs' / 'idle-board.log'
        p.write_text('собрано /x/index.html 21:10:00\n'); touch(p, '21:10')   # 25 мин при шаге 10 + 10 запаса: опоздал на заход
        b = by_id(W.collect(c))
        assert b['idleboard']['state'] == 'late', b['idleboard']
        p.write_text('собрано /x/index.html 20:00:00\n'); touch(p, '20:00')
        b = by_id(W.collect(c))
        assert b['idleboard']['state'] == 'broken' and 'не запускается' in b['idleboard']['why'][0]['text'], b['idleboard']
        # сводка не вышла к 10:15 → красный
        (c.root / 'report' / 'digest' / '2026-12-18.md').unlink()
        b = by_id(W.collect(c))
        assert b['digest']['state'] == 'broken', b['digest']


def t_runner_silent_with_queue():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        q = c.root / '_private' / 'queue'; q.mkdir(); (q / '128-site-red-gates.task').write_text('ЗАДАЧА: x')
        st = W.collect(c); b = by_id(st)
        assert b['runner_c']['state'] == 'broken', b['runner_c']             # 17:12 → 21:35 молчит, а в очереди дело
        assert any(a.startswith('«C» молчит 4 ч') and '1 дело' in a for a in st['alerts']), st['alerts']


def t_comments_and_queues():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        cd = c.root / '_private' / 'comments'; cd.mkdir()
        iso = lambda h: (NOW - dt.timedelta(hours=h)).astimezone().isoformat()
        seen = {'items': {'a': {'firstSeen': iso(8)}, 'b': {'firstSeen': iso(9), 'replied': True}, 'c': {'firstSeen': iso(10)},
                          'd': {'firstSeen': iso(2)}, 'e': {'firstSeen': iso(12), 'own': True}, 'f': {'firstSeen': iso(30 * 24)},
                          'g': {'firstSeen': iso(7), 'ignored': True}},
                'replies': {}, 'likes': {'c': {'at': 'x'}}}
        (cd / 'seen.json').write_text(json.dumps(seen))
        (cd / 'likes-queue.txt').write_text('https://www.tiktok.com/x#c=fc755c24a3\n'); touch(cd / 'likes-queue.txt', '18:00')
        (cd / 'replies-queue.txt').write_text(''); touch(cd / 'replies-queue.txt', '10:00')
        al = '\n'.join(W.collect(c)['alerts'])
        assert '1 комментарий ждут' in al or '1 комментарий ждёт' in al or '1 комментарий' in al, al
        assert 'Очередь лайков не пустеет с 18:00' in al, al
        assert 'Очередь ответов' not in al, al                              # пустая очередь — не тревога


def t_pump():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        (c.root / '_private' / 'gemini-in' / '104-x.md').write_text('TYPE=gemini')   # есть что слать, а лог молчит с 10:41
        b = by_id(W.collect(c))
        assert b['geminipump']['state'] == 'broken', b['geminipump']
        (c.root / '_private' / 'gemini-pump.off').write_text('')
        b = by_id(W.collect(c))
        assert b['geminipump']['state'] == 'idle', b['geminipump']


def t_launchd_err_file():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        e = c.tmp / 'am.chka.hypolish.err'; e.write_text('node: something /Users/x/secret-path\n'); touch(e, '21:00')
        st = W.collect(c); b = by_id(st)
        assert b['hypolish']['state'] == 'warn', b['hypolish']
        assert not any('secret' in a or '/Users' in a for a in st['alerts']), st['alerts']


def t_midnight_dates():
    lines = ['23:58:00 a', '00:02:00 b']
    sl = W.stamp_lines(lines, 'hms', dt.datetime(2026, 12, 19, 0, 3))
    assert sl[0][0] == dt.datetime(2026, 12, 18, 23, 58) and sl[1][0] == dt.datetime(2026, 12, 19, 0, 2), sl


def t_files_written_atomic_and_fast():
    with tempfile.TemporaryDirectory() as tmp:
        c = mac_tree(tmp)
        t0 = time.time()
        rc = W.main(['--root', str(c.root), '--home', str(c.home), '--tmp', str(c.tmp), '--now', NOW.isoformat(sep=' ')])
        assert rc == 0 and time.time() - t0 < 10
        st = json.loads((c.root / '_private' / 'tech-status.json').read_text())
        md = (c.root / '_private' / 'tech-alerts.md').read_text()
        assert st['broken'] == 2 and 'Instagram' in md, md
        assert not list((c.root / '_private').glob('.*.tmp')), 'временный файл остался'


def t_registry_complete():
    items = json.loads((ROOT / 'content' / 'automations.json').read_text())['items']
    ids = {i['id'] for i in items}
    labels = {i.get('label') for i in items}
    for lb in ('backup', 'comments', 'digest', 'geminipump', 'hypolish', 'idleboard', 'metadue', 'optimize', 'replies', 'speedcheck', 'stats', 'techwatch'):
        assert 'am.chka.' + lb in labels, lb
    assert {'runner_c', 'runner_c_fast', 'helper', 'google_jobs', 'chromeguard'} <= ids
    for i in items:
        for k in ('id', 'name', 'what', 'schedule', 'log', 'ok_hint', 'outputs'):
            assert k in i, (i['id'], k)


if __name__ == '__main__':
    bad = 0
    for n, f in list(globals().items()):
        if n.startswith('t_') and callable(f):
            try: f(); print('ок  ', n)
            except AssertionError as e: bad += 1; print('FAIL', n, str(e)[:900])
    print('итог:', 'всё зелёное' if not bad else '%d упало' % bad)
    sys.exit(1 if bad else 0)
