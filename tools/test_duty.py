#!/usr/bin/env python3
"""Учения дежурного (tools/duty.py): python3 tools/test_duty.py

Всё на копиях во временной папке: реестр — копия content/automations.json, status.json — каким его пишет техработник,
plist-ы — по одному на каждую запись реестра с label, Chrome 9222 — подставная проверка порта, время — подставное.
Семь поломок (комментарий ждёт 5 ч; сбор упал; раннер молчит; Chrome 9222 не отвечает; насос завис; цифр за сегодня нет;
неизвестный plist) — для каждой: заметил → полечил → передал → закрыл по РЕЗУЛЬТАТУ. И обратное: всё здорово — дежурный
ничего не делает. Плюс: капча сразу к Нареку, цепочка «ДАЛЬШЕ» (зелёный и не зелёный конец), не больше 4 задач «C» в сутки,
белый список лечения, обязательные поля реестра, верхние строки страницы, «готово и не забрано», gotovo.py, строка продаж.
"""
import os, re, sys, json, shutil, tempfile, plistlib, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import duty as D
import status_truth as S

NOW = dt.datetime(2026, 12, 24, 18, 0)
REG_ITEMS = json.loads((ROOT / 'content' / 'automations.json').read_text(encoding='utf-8'))['items']


def at(t): return t.isoformat(sep=' ', timespec='seconds')


def touch(p, t):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists(): p.write_text('ок\n')
    os.utime(p, (t.timestamp(), t.timestamp()))


class Env:
    """Мак в миниатюре: repo/, home/ (chka-helper, LaunchAgents), t/ (файлы ошибок launchd)."""
    def __init__(self, tmp):
        self.r, self.h, self.t = Path(tmp) / 'repo', Path(tmp) / 'home', Path(tmp) / 't'
        for d in (self.r / 'content', self.r / '_private' / 'runs', self.r / '_private' / 'queue', self.r / '_private' / 'queue-hold',
                  self.h / 'chka-helper' / 'inbox', self.h / 'chka-helper' / 'gdrive-1', self.h / 'Library' / 'LaunchAgents', self.t):
            d.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / 'content' / 'automations.json', self.r / 'content' / 'automations.json')
        self.now = NOW; self.chrome = True
        self.rows = {}           # id → строка status.json
        self.healthy()

    # ---------- всё здорово
    def healthy(self):
        n = self.now
        for it in self.items():
            lb = it.get('label', '')
            if lb.startswith('am.chka.'): self.plist(lb, 'cd /x && ' + (it.get('script') or ''))
        for it in self.items():
            p = it.get('proof') or {}
            if p.get('file'):
                f = Path(str(p['file']).replace('*', 'x').replace('~/', str(self.h) + '/').replace('{tmp}/', str(self.t) + '/'))
                if not f.is_absolute(): f = self.r / f
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text('ВЕРДИКТ: тест\n' if p.get('contains') else 'ок\n'); touch(f, n - dt.timedelta(minutes=3))
            if p.get('row'): self.row(p['row'], 'works')
        touch(self.h / 'chka-helper' / 'helper.log', n - dt.timedelta(minutes=2))
        self.write_status()

    def items(self):
        return json.loads((self.r / 'content' / 'automations.json').read_text(encoding='utf-8'))['items']

    def plist(self, label, args):
        with open(self.h / 'Library' / 'LaunchAgents' / (label + '.plist'), 'wb') as f:
            plistlib.dump({'Label': label, 'ProgramArguments': ['/bin/zsh', '-lc', args]}, f)

    def row(self, rid, state, why='', last=None):
        g = 'results' if rid.startswith('r:') else 'executors' if rid.startswith(('a:', 'channel:')) else 'automations'
        r = {'id': 'a:C' if rid == 'channel:runner' else rid, 'name': {'channel:runner': '«C»'}.get(rid, rid), 'state': state, 'word': S.WORD[state],
             'why': why, 'last': at(last or self.now - dt.timedelta(minutes=5)), 'g': g}
        if rid == 'channel:runner': r['channel'] = 'runner'
        self.rows[r['id']] = r

    def drop(self, rid): self.rows.pop(rid, None)

    def write_status(self, checked=None):
        s = {'checked': at(checked or self.now), 'stale_min': 20, 'end': 'ok',
             'verdict': {'state': 'works', 'text': 'всё живо', 'broken': 0, 'unknown': 0, 'idle': 0, 'works': 1},
             'executors': [], 'results': [], 'automations': [], 'alerts': []}
        for r in self.rows.values():
            s[r['g']].append({k: v for k, v in r.items() if k != 'g'})
        (self.r / '_private' / 'status.json').write_text(json.dumps(s, ensure_ascii=False))
        touch(self.r / '_private' / 'status.json', checked or self.now)

    # ---------- обход
    def tick(self, minutes=0, checked=None):
        self.now += dt.timedelta(minutes=minutes)
        self.write_status(checked)
        touch(self.h / 'chka-helper' / 'helper.log', self.now - dt.timedelta(minutes=1))
        c = D.Ctx(self.r, self.h, self.t, self.now, port_check=lambda p: self.chrome)
        res = D.run(c); res['actions'] = c.actions
        return res

    def inbox(self): return sorted(p.name for p in (self.h / 'chka-helper' / 'inbox').iterdir())

    def clear_inbox(self):
        for p in (self.h / 'chka-helper' / 'inbox').iterdir(): p.unlink()

    def queue(self): return sorted(p.name for p in (self.r / '_private' / 'queue').glob('*.task'))

    def cases(self): return json.loads((self.r / '_private' / 'incidents.json').read_text())['cases']

    def case(self, key):
        cs = [v for v in self.cases().values() if v['key'] == key]
        assert cs, 'нет случая %s: %s' % (key, list(v['key'] for v in self.cases().values()))
        return cs[-1]

    def narek(self):
        p = self.r / '_private' / 'narek.md'
        return p.read_text() if p.exists() else ''

    def fresh(self, rel, minutes=1):
        touch(self.r / rel, self.now - dt.timedelta(minutes=minutes))


def drill(key, break_fn, fix_fn, heals, env_tmp):
    """Общая лестница: заметил → лечение (≤ 2) → задача «C» → через 2 ч Нареку → починили → закрыт по результату."""
    e = Env(env_tmp)
    assert not e.tick()['problems'], 'до поломки должно быть чисто'
    break_fn(e)
    r = e.tick(5)
    assert key in r['problems'], (key, r['problems'])
    c = e.case(key); assert c['stage'] == 'heal' and c['status'] == 'open', c
    if heals:
        assert e.inbox() == [heals[0]], e.inbox()
        e.clear_inbox(); e.tick(5)
        assert e.inbox() == [], 'вторая попытка раньше 10 минут: %s' % e.inbox()
        e.tick(5); assert e.inbox() == [heals[1 % len(heals)]], e.inbox()
        e.clear_inbox(); e.tick(10)
    c = e.case(key)
    assert c['stage'] == 'task' and c['task'], c
    assert e.queue() == [c['task'] + '.task'], e.queue()
    txt = (e.r / '_private' / 'queue' / (c['task'] + '.task')).read_text()
    assert txt.startswith('opus\n') and 'ПОЧИНЕНО = ' in txt and 'Хвост журнала' in txt, txt[:400]
    assert re.match(r'000-pochinka-[a-z0-9-]+$', c['task']), c['task']
    e.tick(60); assert not e.narek(), 'Нареку раньше 2 часов'
    e.tick(61)
    c = e.case(key); assert c['stage'] == 'narek' and 'ДЕЖУРНЫЙ' in e.narek(), (c, e.narek())
    st = json.loads((e.r / '_private' / 'status.json').read_text())
    assert st.get('top') and st['top'][0] == c['narek'], st.get('top')
    phone = (e.h / 'chka-helper' / 'gdrive-1' / 'СОСТОЯНИЕ.txt').read_text()
    assert 'ВАЖНО:' in phone and c['narek'][:30] in phone, phone
    tasks_before = e.queue()
    fix_fn(e)
    r = e.tick(5)
    c = e.case(key)
    assert c['status'] == 'closed' and c['closed_by'], c
    assert e.queue() == [], 'неначатая задача починки осталась в очереди: %s' % e.queue()
    assert (e.r / '_private' / 'queue-hold' / '_done' / (tasks_before[0] + '.not-needed')).exists(), 'задача не перенесена в _done'
    assert not r['duty']['top'], r['duty']['top']
    return e, c


# ---------------------------------------------------------------- семь поломок
def t_1_comment_waits_5h():
    with tempfile.TemporaryDirectory() as tmp:
        e, c = drill('comments_wait',
                     lambda e: e.row('t:comments_wait', 'broken', '1 комментарий без ответа дольше 4 часов (самый старый — с 13:00)', NOW - dt.timedelta(hours=5)),
                     lambda e: e.drop('t:comments_wait'), ['run-comments'], tmp)
        assert 'решение' in c['closed_by'], c['closed_by']


def t_2_collect_failed():
    with tempfile.TemporaryDirectory() as tmp:
        def brk(e):
            e.row('r:comments', 'broken', 'не прочитаны: Facebook (заход сегодня в 17:40)'); e.row('t:comments', 'broken', 'Facebook не читается с 17:40')
        def fix(e):
            e.row('r:comments', 'works'); e.row('t:comments', 'works')
        e, c = drill('comments', brk, fix, ['run-comments'], tmp)
        assert 'прочитано' in c['closed_by'], c['closed_by']


def t_2b_heal_works_first_time_but_closes_only_by_result():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        e.row('r:comments', 'broken', 'не прочитаны: Facebook'); e.tick(5)
        assert e.inbox() == ['run-comments']
        e.row('r:comments', 'works', last=NOW - dt.timedelta(hours=12))     # «скрипт запустился», а свежего результата нет — не закрывать
        e.tick(5); assert e.case('comments')['status'] == 'open', e.case('comments')
        e.row('r:comments', 'works'); e.tick(5)
        c = e.case('comments'); assert c['status'] == 'closed' and len([t for t in c['tries'] if t['step'] == 'heal']) == 1, c


def t_signal_files_from_runner_and_g():
    """24.12: случаи файлом (tools/pick_worker.py signal): «нечего делать» — сразу строка (без задачи «C»), «G» упал — задача «C»;
    файл снят (mv в done/) — случай закрыт."""
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        sd = e.r / '_private' / 'duty-signals'; sd.mkdir(parents=True)
        (sd / 'nothing-to-do.json').write_text(json.dumps({'key': 'nothing-to-do', 'what': 'Нечего делать: у «C» есть лимит, очередь и запас пусты 25 мин',
                                                          'since': at(NOW), 'no_task': True}, ensure_ascii=False))
        (sd / 'g-run.json').write_text(json.dumps({'key': 'g-run', 'what': '«G» упал: gp-1 код=1', 'since': at(NOW)}, ensure_ascii=False))
        r = e.tick(5)
        assert 'sig:nothing-to-do' in r['problems'] and 'sig:g-run' in r['problems'], r['problems']
        n = e.case('sig:nothing-to-do'); g = e.case('sig:g-run')
        assert n['stage'] == 'narek' and not n.get('task') and 'Нечего делать' in e.narek(), (n, e.narek())
        assert g['stage'] == 'task' and e.queue() == [g['task'] + '.task'] and e.inbox() == [], (g, e.queue(), e.inbox())
        (sd / 'done').mkdir(); os.replace(sd / 'nothing-to-do.json', sd / 'done' / 'nothing-to-do-1.json')
        e.tick(5)
        assert e.case('sig:nothing-to-do')['status'] == 'closed' and e.case('sig:g-run')['status'] == 'open'
        (sd / 'broken.json').write_text('{не json')
        assert 'sig:broken' in e.tick(5)['problems']


def t_3_runner_silent():
    with tempfile.TemporaryDirectory() as tmp:
        e, c = drill('runner_c', lambda e: e.row('channel:runner', 'broken', 'молчит 3 ч, хотя в очереди 1 дело'),
                     lambda e: e.row('channel:runner', 'works'), ['restart-runner'], tmp)


def t_4_chrome_9222_dead():
    with tempfile.TemporaryDirectory() as tmp:
        def fix(e): e.chrome = True; e.fresh('_private/runs/chrome-guard.log')
        e, c = drill('chromeguard', lambda e: setattr(e, 'chrome', False), fix, ['run-chrome-guard', 'agent-chrome'], tmp)
        assert 'отвечает' in c['closed_by'], c['closed_by']


def t_5_pump_hung():
    with tempfile.TemporaryDirectory() as tmp:
        drill('geminipump', lambda e: e.row('t:geminipump', 'broken', 'молчит 1 ч, хотя в очереди 2 дела'),
              lambda e: e.row('t:geminipump', 'idle'), ['run-geminipump'], tmp)


def t_6_no_numbers_today():
    with tempfile.TemporaryDirectory() as tmp:
        def brk(e): touch(e.r / '_private' / 'content-stats.json', NOW - dt.timedelta(hours=30))
        def fix(e): e.fresh('_private/content-stats.json')
        e, c = drill('stats', brk, fix, ['run-stats'], tmp)
        assert 'цифры' in c['closed_by'], c['closed_by']


def t_7_unknown_plist():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        e.plist('am.chka.mystery', 'cd /Users/x/chka.am && python3 tools/mystery_job.py >> _private/runs/mystery.log')
        r = e.tick(5)
        assert 'reg:am.chka.mystery' in r['problems'] and 'script:tools/mystery_job.py' in r['problems'], list(r['problems'])
        assert e.inbox() == [], 'перезапуск не лечит «нет в реестре»: %s' % e.inbox()
        assert len(e.queue()) == 2, e.queue()               # по задаче «C» на случай, сразу (лечения нет)
        e.tick(5); assert len(e.queue()) == 2, 'вторая задача на тот же случай'
        e.tick(125); assert 'mystery' in e.narek(), e.narek()
        reg = json.loads((e.r / 'content' / 'automations.json').read_text())
        reg['items'].append({'id': 'mystery', 'name': 'Загадочная', 'label': 'am.chka.mystery', 'script': 'tools/mystery_job.py', 'heal': [],
                             'proof': {'what': 'журнал свежий', 'file': '_private/runs/mystery.log', 'max_age_h': 1}})
        (e.r / 'content' / 'automations.json').write_text(json.dumps(reg, ensure_ascii=False))
        e.fresh('_private/runs/mystery.log')
        e.tick(5)
        assert e.case('reg:am.chka.mystery')['status'] == 'closed' and e.case('script:tools/mystery_job.py')['status'] == 'closed'


def t_7b_registered_but_not_installed():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        (e.h / 'Library' / 'LaunchAgents' / 'am.chka.radar.plist').unlink()
        r = e.tick(5)
        assert 'reg:am.chka.radar' in r['problems'], r['problems']          # нет и в report/launchd → поломка
        e2 = Env(Path(tmp) / 'b')
        (e2.h / 'Library' / 'LaunchAgents' / 'am.chka.radar.plist').unlink()
        (e2.r / 'report' / 'launchd').mkdir(parents=True); (e2.r / 'report' / 'launchd' / 'am.chka.radar.plist').write_text('x')
        r = e2.tick(5)
        assert 'reg:am.chka.radar' not in r['problems'] and r['installs'], r['problems']
        g = json.loads((e2.r / '_private' / 'gotovo.json').read_text())
        assert any(k.startswith('install:') and v['who'].startswith('советник') for k, v in g['items'].items()), g


# ---------------------------------------------------------------- обратное и особые случаи
def t_healthy_does_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        narek0 = e.narek()
        for _ in range(4):
            r = e.tick(5)
            assert not r['problems'], r['problems']
            assert r['actions'] == [], r['actions']
        assert e.inbox() == [] and e.queue() == [] and e.narek() == narek0
        assert not [v for v in e.cases().values() if v['status'] == 'open']
        assert json.loads((e.r / '_private' / 'duty.json').read_text())['top'] == []


def t_captcha_goes_to_narek_at_once():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        e.row('r:comments', 'broken', 'Google попросил подтвердить, что это человек, сегодня в 17:50')
        e.tick(5)
        c = e.case('comments')
        assert c['human'] and c['stage'] == 'narek' and e.inbox() == [] and e.queue() == [], c
        assert e.narek().startswith('ДЕЖУРНЫЙ') and 'Нужен ты' in e.narek(), e.narek()


def t_status_stale_watch_the_watcher():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        r = e.tick(5, checked=NOW - dt.timedelta(minutes=40))
        assert 'techwatch' in r['problems'] and e.inbox() == ['run-techwatch'], (r['problems'], e.inbox())
        reg = {i['id']: i for i in REG_ITEMS}
        assert reg['duty']['label'] == 'am.chka.duty' and reg['duty']['every_min'] == 5, 'техработник должен сторожить дежурного'


def t_helper_ping():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        c = D.Ctx(e.r, e.h, e.t, e.now, port_check=lambda p: True)
        touch(e.h / 'chka-helper' / 'helper.log', e.now - dt.timedelta(minutes=45)); e.write_status()
        st = {}
        D.watchers(c, json.loads((e.r / '_private' / 'status.json').read_text()), st)
        assert e.inbox() == ['ping'] and st.get('ping'), (e.inbox(), st)
        c.now += dt.timedelta(minutes=12)
        out = D.watchers(c, json.loads((e.r / '_private' / 'status.json').read_text()), st)
        assert any(k == 'helper' for k, _, _ in out), out
        touch(e.h / 'chka-helper' / 'helper.log', c.now)
        out = D.watchers(c, json.loads((e.r / '_private' / 'status.json').read_text()), st)
        assert not any(k == 'helper' for k, _, _ in out) and 'ping' not in st, (out, st)


def t_helper_failed_command_closes_only_when_it_passes():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        hl = e.h / 'chka-helper' / 'helper.log'
        hl.write_text('2026-12-24 17:52:30 stanok-beta-nikolay\nпубликация остановлена: файл не в manifest.json\n  код=1\n')
        e.row('t:helper', 'broken', 'последний заход с ошибкой')
        e.tick(5)
        c = e.case('helper')
        assert c['cmd'] == 'stanok-beta-nikolay' and 'stanok-beta-nikolay' in c['fix'] and e.queue(), c
        assert 'stanok-beta-nikolay' in (e.r / '_private' / 'queue' / (c['task'] + '.task')).read_text()
        with open(hl, 'a') as f: f.write('2026-12-24 18:10:00 board\n  код=0\n')
        e.row('t:helper', 'works'); e.tick(5)
        assert e.case('helper')['status'] == 'open', 'закрылся по чужой удачной команде'
        with open(hl, 'a') as f: f.write('2026-12-24 18:20:00 stanok-beta-nikolay\nсобрано\n  код=0\n')
        e.tick(5)
        assert e.case('helper')['status'] == 'closed', e.case('helper')


def t_four_tasks_a_day():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        for i in range(5): e.plist('am.chka.x%d' % i, 'true')
        e.tick(5)
        cs = [v for v in e.cases().values() if v['status'] == 'open']
        assert len(cs) == 5 and len(e.queue()) == 4, (len(cs), e.queue())
        assert sum(1 for v in cs if v['stage'] == 'narek') == 1, [v['stage'] for v in cs]


def chain_env(tmp, report):
    e = Env(tmp)
    runs = e.r / '_private' / 'runs'
    (runs / '190-a.task').write_text('opus\nЗАДАЧА: шаг 1\nДАЛЬШЕ: 191-b.task\n'); touch(runs / '190-a.task', NOW)
    (e.r / '_private' / 'queue-hold' / '191-b.task').write_text('opus\nЗАДАЧА: шаг 2\n')
    (runs / '190-a.log').write_text('START 2026-12-24 17:00:00\n' + report + '\nEND 2026-12-24 17:50:00 code=0 acct=b\n')
    return e


GREEN = '```\nAGENT REPORT | chka.am | 24.12\nTASK: x\nDONE:\n- y\nNOT DONE / SKIPPED:\n- none\nBROKEN / ERRORS:\n- none\nNEEDS NAREK\'S DECISION:\n- none\nGIT: x\n```'


def t_chain_green_moves_next():
    with tempfile.TemporaryDirectory() as tmp:
        e = chain_env(tmp, GREEN)
        r = e.tick(5)
        assert e.queue() == ['191-b.task'] and not (e.r / '_private' / 'queue-hold' / '191-b.task').exists(), e.queue()
        assert not r['problems'], r['problems']
        (e.r / '_private' / 'queue' / '191-b.task').unlink(); e.tick(5)
        assert e.queue() == [], 'цепочка положила заготовку дважды'


def t_chain_red_opens_case():
    with tempfile.TemporaryDirectory() as tmp:
        e = chain_env(tmp, GREEN.replace('BROKEN / ERRORS:\n- none', 'BROKEN / ERRORS:\n- G12 красный'))
        r = e.tick(5)
        assert 'chain:190-a' in r['problems'], r['problems']
        assert (e.r / '_private' / 'queue-hold' / '191-b.task').exists() and '191-b.task' not in e.queue(), e.queue()
        assert e.case('chain:190-a')['stage'] == 'task', e.case('chain:190-a')


def t_green_rule():
    assert D.green('START x\n' + GREEN + '\nEND 2026-12-24 17:50:00 code=0\n')
    assert not D.green('START x\n' + GREEN + '\nEND 2026-12-24 17:50:00 code=1\n')
    assert not D.green('START x\nnothing\nEND 2026-12-24 17:50:00 code=0\n')
    assert D.green('START x\nИТОГ: ЗЕЛЁНЫЙ\nEND 2026-12-24 17:50:00 code=0\n')
    assert not D.green('START x\nYou hit your usage limit\nИТОГ: ЗЕЛЁНЫЙ\nEND 2026-12-24 17:50:00 code=0\n')


# ---------------------------------------------------------------- белый список и реестр
def t_heal_whitelist_is_safe():
    for cmd in D.SAFE_HEAL:
        assert not D.FORBIDDEN_RE.search(cmd), 'опасная команда в белом списке: ' + cmd
    for bad in ('publish-beta', 'publish-beta-skipcheck', 'live-pogos', 'live-hub', 'git-push-branch', 'social-sched', 'meta-due-now',
                'run-replies', 'run-metadue', 'run-optimize', 'run-backup', 'clean-tmp', 'cleanup-approved', 'rm-old-full', 'launchd-install',
                'vo', 'sfx', 'agy-update', 'stanok-beta', 'restart-chrome', 'clean-caches'):
        assert bad not in D.SAFE_HEAL and D.FORBIDDEN_RE.search(bad), bad
        c = D.Ctx(ROOT, '/nonexistent', '/tmp', NOW, dry=True)
        try: D.heal_cmd(c, bad); raise AssertionError('heal_cmd пропустил ' + bad)
        except ValueError: pass
    helper = (Path.home() / 'chka-helper' / 'helper.sh')
    if helper.exists():                           # каждая команда списка помощнику известна (run-* — общий случай)
        h = helper.read_text(errors='replace')
        for cmd in D.SAFE_HEAL:
            assert cmd.startswith('run-') or re.search(r'^\s+%s\)' % re.escape(cmd), h, re.M), 'помощник не знает ' + cmd


def t_registry_fields_required():
    assert D.validate_registry(REG_ITEMS) == [], D.validate_registry(REG_ITEMS)
    ids = {i['id'] for i in REG_ITEMS}
    assert {'duty', 'watchdog', 'sales', 'radar'} <= ids, ids
    labels = {i.get('label') for i in REG_ITEMS}
    for lb in ('am.chka.watchdog', 'am.chka.brunner', 'am.chka.chrome-guard', 'am.chka.helper', 'am.chka.duty', 'am.chka.sales', 'am.chka.radar'):
        assert lb in labels, lb
    broken = json.loads(json.dumps(REG_ITEMS))
    del broken[0]['proof']; broken[1]['heal'] = ['publish-beta']; broken[2]['proof'].pop('max_age_h', None); broken[2]['proof'].pop('on_demand', None)
    broken[3]['name'] = ''
    errs = D.validate_registry(broken)
    assert len(errs) == 4, errs
    for lb in ('am.chka.duty', 'am.chka.sales', 'am.chka.radar'):
        p = ROOT / 'report' / 'launchd' / (lb + '.plist')
        assert p.exists() and plistlib.load(open(p, 'rb'))['Label'] == lb, p


def t_live_scripts_covered():
    """Скрипты, которые зовут plist-ы и их .sh (сторож раннера, раннер, Chrome), есть в реестре."""
    cov = D.covered_scripts(REG_ITEMS)
    for s in ('_private/b-runner.sh', 'tools/run_stream.py', 'tools/chrome_tabs_blank.mjs', 'chka-helper/watchdog.sh', 'tools/publish_social.mjs',
              'tools/duty.py', 'tools/sales_report.py'):
        assert s in cov, s


# ---------------------------------------------------------------- страница, готовое, сводка
def t_top_on_page_and_truth():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        (e.r / '_private' / 'duty.json').write_text(json.dumps({'checked': at(NOW), 'top': ['Нужен ты: «Сбор» — капча']}, ensure_ascii=False))
        c = S.__dict__  # noqa
        class C: root = e.r; now = NOW + dt.timedelta(minutes=3)
        assert S.duty_top(C) == ['Нужен ты: «Сбор» — капча']
        C.now = NOW + dt.timedelta(minutes=45)
        assert S.duty_top(C) == [], 'старым строкам дежурного верить нельзя'
        import idle_tech as I
        s = json.loads((e.r / '_private' / 'status.json').read_text()); s['top'] = ['Нужен ты: «Сбор» — капча']
        html = I.body({'now': at(NOW), 'status': s, 'mac_free_gb': 40})
        assert 'class="top"' in html and 'капча' in html and html.index('class="top"') < html.index('id="verdict"'), html[:600]
        assert 'ВАЖНО:' in S.phone_text(s)


def t_ready_not_taken_15min():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        (e.r / '_private' / 'gotovo-state.json').write_text('{}')
        mp4 = e.r / 'content' / 'out' / 'demo-1.mp4'; mp4.parent.mkdir(parents=True); mp4.write_bytes(b'x'); touch(mp4, NOW)
        r = e.tick(5)
        assert not r['duty']['top'], 'раньше 15 минут'
        r = e.tick(15)
        assert r['duty']['top'] and r['duty']['top'][-1].startswith('Готово и не забрано: 1') and 'demo-1.mp4' in r['duty']['top'][-1], r['duty']['top']
        g = json.loads((e.r / '_private' / 'gotovo.json').read_text())['items']['f:content/out/demo-1.mp4']
        assert g['who'].startswith('советник') and g['where'] == 'content/out/demo-1.mp4' and not g['taken'], g
        (e.r / '_private' / 'gotovo-state.json').write_text(json.dumps({'f:content/out/demo-1.mp4': int(mp4.stat().st_mtime)}))   # советник: gotovo.py --ack
        r = e.tick(5)
        assert not r['duty']['top'], r['duty']['top']
        g = json.loads((e.r / '_private' / 'gotovo.json').read_text())['items']['f:content/out/demo-1.mp4']
        assert g['taken'] and g['taken_at'], g


def t_gotovo_scan_and_cli():
    import gotovo as G
    with tempfile.TemporaryDirectory() as tmp:
        r = Path(tmp); runs = r / '_private' / 'runs'; runs.mkdir(parents=True)
        (runs / '190-a.log').write_text('START 2026-12-24 17:00:00\n' + GREEN.replace('- y', '- сделал дело') + '\nEND 2026-12-24 17:50:00 code=0\n')
        (r / '_private' / 'board.json').write_text(json.dumps({'cards': [{'t': 'T42 РЕЗУЛЬТАТ ролик'}]}, ensure_ascii=False))
        res = {x['key']: x for x in G.scan(r)}
        assert res['run:190-a']['kind'] == 'run' and 'сделано: - сделал дело' in res['run:190-a']['line'], res
        assert any(k.startswith('b:T42') for k in res), res
        assert G.state(r) is None


def t_sales_line_monday_only():
    import morning_digest as M
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        mon = dt.date(2026, 12, 28)
        (d / 'week-2026-12-28.md').write_text('НЕДЕЛЯ 52 (21–27.12)\nСайт: ВИЗИТОВ 40 (приходов извне), ПРОСМОТРОВ 90.\nPolar итого: 0 заказ(ов), $0, на руки ≈ $0\n'
                                              'ВЕРДИКТ: Т1: до сайта не доходят (/buy < 30)\n')
        line = M.sales_week_line(mon, d)
        assert line.startswith('Продажи за неделю 52') and 'визитов 40' in line and 'до сайта не доходят' in line, line
        assert M.sales_week_line(mon + dt.timedelta(days=1), d) is None
        assert 'сводки нет' in M.sales_week_line(mon + dt.timedelta(days=7), d)


def t_radar_enqueues_once():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp)
        (e.r / '_private' / 'queue-hold' / 'radar-weekly.task').write_text('sonnet\nЗАДАЧА: радар {DATE}\nИтог — _private/g-out/radar-{DATE}.md\n')
        c = D.Ctx(e.r, e.h, e.t, dt.datetime(2026, 12, 27, 8, 0))
        assert D.radar(c) == 0 and D.radar(c) == 0
        q = e.queue(); assert q == ['radar-2026-12-27.task'], q
        t = (e.r / '_private' / 'queue' / q[0]).read_text()
        assert t.startswith('sonnet\n') and 'radar-2026-12-27.md' in t and '{DATE}' not in t, t


def t_dry_run_writes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        e = Env(tmp); e.chrome = False
        c = D.Ctx(e.r, e.h, e.t, NOW, dry=True, port_check=lambda p: False)
        r = D.run(c)
        assert 'chromeguard' in r['problems'] and c.actions
        assert e.inbox() == [] and e.queue() == [] and not (e.r / '_private' / 'incidents.json').exists()
        txt = D.dry_report(c, r)
        assert 'АВТОМАТИЗАЦИИ' in txt and 'Дежурный' in txt and 'лечение: run-chrome-guard' in txt, txt


if __name__ == '__main__':
    bad = 0
    for n, f in list(globals().items()):
        if n.startswith('t_') and callable(f):
            try: f(); print('ок  ', n)
            except Exception as e:
                bad += 1; print('FAIL', n, type(e).__name__, str(e)[:900])
    print('итог:', 'всё зелёное' if not bad else '%d упало' % bad)
    sys.exit(1 if bad else 0)
