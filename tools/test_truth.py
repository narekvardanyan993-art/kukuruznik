#!/usr/bin/env python3
"""Тесты правды (146): python3 tools/test_truth.py

Каждое доказанное враньё страницы «Музей сегодня» 22.12 19:35 воспроизводится на выдуманных данных,
и проверяется, что теперь техработник (status.json) и страница говорят правду:
  1) «C, вторая дорожка — работает», хотя заход закончился (END в логе захода);
  2) «всё работает · 15», хотя в тревогах две проблемы и у двух строк «нет данных»;
  3) публикация в Instagram/Facebook — «нет данных», хотя по журналу публикаций она сработала;
  4) Nemotron не отвечает (HTTP 400), Gemini и «G» стоят без дела двое суток — это показывалось как норма;
  5) исполнители зашиты в код — теперь только из agents.json: добавили — появился, state: off — исчез; поля busy/now не решают.
Плюс: START без END при убитом процессе — «сломано»; старый status.json — страница красная «данные устарели»;
«не знаю» — жёлтое и не «всё живо»; СОСТОЯНИЕ.txt для телефона — время сверху, не больше 20 строк; в коде нет имён исполнителей.
"""
import os, re, sys, json, shutil, subprocess, tempfile, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import tech_watch as W
import status_truth as S
import idle_tech as I

NOW = dt.datetime(2026, 12, 22, 19, 35)

AGENTS = {'note': 'тест', 'agents': [
    {'id': 'X1', 'name': 'Облачный один', 'where': 'облако', 'state': 'on', 'how': 'карточка на доске', 'aliases': ['Duet A'], 'busy': True, 'now': 'что-то важное'},
    {'id': 'MAC', 'name': 'Раннер на Маке', 'where': 'Мак', 'state': 'on', 'how': '_private/queue/*.task, первая строка — модель'},
    {'id': 'WEB', 'name': 'Веб-модель', 'where': 'Мак', 'state': 'on', 'how': '_private/gemini-in/NNN-имя.md'},
    {'id': 'GG', 'name': 'Гугл-агент', 'where': 'Мак', 'state': 'reserve', 'how': '_private/g-plan.md'},
    {'id': 'NV', 'name': 'Бесплатная модель', 'where': 'сервер', 'state': 'check', 'how': '_private/nemo-in/NNN-имя.md + команда'},
]}


def touch(p, t):
    ts = t.timestamp(); os.utime(p, (ts, ts))


def T(s):
    return dt.datetime.fromisoformat('2026-12-' + s)


def dead_pid():
    p = subprocess.Popen(['true']); p.wait(); return p.pid


def tree(tmp, now=NOW):
    """Выдуманный Мак 22.12 19:35 — ровно та картина, на которой страница врала."""
    r, h, t = Path(tmp) / 'repo', Path(tmp) / 'home', Path(tmp) / 't'
    P = r / '_private'; runs = P / 'runs'
    for d in (runs, P / 'queue', P / 'queue-fast', P / 'g-queue', P / 'gemini-in' / 'done', P / 'nemo-in' / 'failed', P / 'nemo-in' / 'done',
              P / 'nemo-out', P / 'comments', h / 'chka-helper' / 'gdrive-1', t, r / 'content', r / 'report' / 'digest'):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / 'content' / 'automations.json', r / 'content' / 'automations.json')
    (P / 'agents.json').write_text(json.dumps(AGENTS, ensure_ascii=False))
    # раннер: основная дорожка закончила 145 в 19:30; вторая — 141, «fast старт» 18:32, END 18:37 (в _runner.out «готово» у fast не пишется)
    (runs / '_runner.out').write_text('18:32 fast старт 141-comments\n19:20 старт 145-stats (sonnet)\n19:30 готово 145-stats\n')
    touch(runs / '_runner.out', T('22 19:30'))
    (runs / '141-comments.log').write_text('START 2026-12-22 18:32:59 lane=fast\nотчёт\nEND 2026-12-22 18:37:38 code=0\n'); touch(runs / '141-comments.log', T('22 18:37:38'))
    (runs / '145-stats.log').write_text('START 2026-12-22 19:20:00\nотчёт\nEND 2026-12-22 19:30:00 code=0 acct=b\n'); touch(runs / '145-stats.log', T('22 19:30'))
    (runs / '.runner.pid').write_text(str(os.getpid())); (runs / '.fast.pid').write_text('')
    # Meta: журнал публикаций — вышло 20 и 21.12 (файла ошибок launchd нет — прежде это давало «нет данных»)
    (runs / 'meta-due.log').write_text(
        '2026-12-20 20:00:05 старт v-20\n20:01:04 meta: шаг Поделиться\n\nИТОГ GO\n- meta: опубликован сейчас\n2026-12-20 20:01:20 ГОТОВО v-20\n'
        '2026-12-21 20:00:04 старт v-21\n20:02:01 meta: шаг Поделиться\n\nИТОГ GO\n- meta: опубликован сейчас\n2026-12-21 20:02:19 ГОТОВО v-21\n')
    (P / 'meta-due.tsv').write_text('2026-12-20\tv-20\n2026-12-21\tv-21\n2026-12-22\tv-22\n')
    (P / 'meta-done.tsv').write_text('2026-12-20\tv-20\n2026-12-21\tv-21\n')
    (runs / 'social-sched.log').write_text(''.join(
        '1%d:00:00 GO · tiktok, youtube · 2026-12-%d 20:00 Asia/Yerevan · ключ\n\nИТОГ GO\n- tiktok: запланирован: %d дек, 20:00 (GMT+4)\n- youtube: запланирован 2026-12-%d 20:00 · ссылка\n'
        % (i, d, d, d) for i, d in ((1, 20), (2, 21), (3, 22))))
    # просмотры: собраны сегодня 13:31 и видят v-21 (последний вышедший до сбора)
    (P / 'content-stats.json').write_text(json.dumps({'collected': '2026-12-22T09:31:04Z', 'rows': [
        {'id': 'v-21', 'platform': p, 'views': 100} for p in ('tiktok', 'youtube', 'instagram+facebook')]}))
    (runs / 'stats-collect.log').write_text('ок\n'); touch(runs / 'stats-collect.log', T('22 13:37'))
    # комментарии: заход 17:40 — все четыре площадки
    (runs / 'comments-collect.log').write_text('17:40:42 tiktok: прочитано 14\n17:40:51 youtube: прочитано 4\n17:41:11 instagram: прочитано 1\n'
                                               '17:42:50 facebook: прочитано 10\n\nпо площадкам: tiktok 0, youtube 0, instagram 0, facebook 0\n')
    touch(runs / 'comments-collect.log', T('22 17:42:50'))
    (P / 'comments' / 'replies-log.md').write_text('- 2026-12-22T15:09:33.467Z facebook Имя ссылка\n')
    for q in ('replies-queue.txt', 'likes-queue.txt'): (P / 'comments' / q).write_text('# шапка\n')
    (r / 'report' / 'digest' / '2026-12-22.md').write_text('# сводка\n'); touch(r / 'report' / 'digest' / '2026-12-22.md', T('22 10:15'))
    # веб-модель: последний ответ 19.12 23:05, очередь пуста двое суток
    (runs / 'gemini-pump.log').write_text('2026-12-19 23:05:03 готово: 111-a.md → x; запрос в done/\n'); touch(runs / 'gemini-pump.log', T('19 23:05:03'))
    # «G»: последний заход 19.12 20:24 с ошибкой
    (h / 'chka-helper' / 'helper.log').write_text('2026-12-19 20:24:17 g-run\n  G старт gp-1\n  G gp-1 код=1\n2026-12-22 19:30:00 clean-tmp\n  код=0\n')
    # бесплатная модель: отвечала 19.12 00:56, с 19.12 20:24 — HTTP 400
    (P / 'nemo-out' / '03-a.md').write_text('ok'); touch(P / 'nemo-out' / '03-a.md', T('19 00:56'))
    (P / 'nemo-in' / 'failed' / '04-b.md').write_text('x'); touch(P / 'nemo-in' / 'failed' / '04-b.md', T('19 20:24'))
    (runs / 'nemo.log').write_text('nemo: 03-a.md готово за 30 с\nnemo: 04-b.md HTTP 400 {"status":400}\n'); touch(runs / 'nemo.log', T('19 20:24'))
    # доска не видна с Мака
    (P / 'board.json').write_text(json.dumps({'checked': '2026-12-22 19:30', 'board_visible': False, 'cards': [], 'alerts': []}))
    return W.Ctx(r, h, t, now)


def status(c):
    items = W.load_registry(c.root)
    return W.truth(c, W.collect(c, items), items, 40)


def by(s):
    return {r['id']: r for k in ('executors', 'results', 'automations') for r in s[k]}


def page(c, s, now=None):
    (c.root / '_private' / 'status.json').write_text(json.dumps(s, ensure_ascii=False))
    ctx = W.Ctx(c.root, c.home, c.tmp, now or c.now)
    return I.body(I.collect(ctx))


# ---------------------------------------------------------------- враньё 1
def t_lie1_fast_lane_finished():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); s = status(c); b = by(s)
        mac = b['a:MAC']
        assert mac['state'] == 'idle', mac                                        # заход 141 закрыт END 18:37 — не «работает»
        assert mac['last'] == '2026-12-22 19:30:00', mac
        assert 'вторая дорожка' not in (mac.get('doing') or ''), mac
        assert 'без дела' in page(c, s) and 'Раннер на Маке' in page(c, s)


# ---------------------------------------------------------------- враньё 2
def t_lie2_problems_and_nodata_not_all_ok():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); s = status(c)
        v = s['verdict']
        assert v['state'] != 'works' and v['text'] != 'всё живо', v
        assert v['broken'] >= 2 and v['unknown'] >= 2, v                         # проблемы и «нет данных» посчитаны
        unk = [r for k in ('executors', 'results', 'automations') for r in s[k] if r['state'] == 'unknown']
        assert all(r['word'] == 'не знаю' for r in unk) and len(unk) == v['unknown']
        md = S.alerts_md(s)
        for r in unk: assert r['name'] in md, (r['name'], md)                    # тревоги и страница говорят одно и то же
        assert v['text'] in md and v['text'] in page(c, s)
        # «не знаю» без единой поломки — жёлтое «не знаю N», не «всё живо»
        s2 = json.loads(json.dumps(s))
        for k in ('executors', 'results', 'automations'):
            s2[k] = [dict(r, state='works') for r in s2[k]]
        s2[k][0]['state'] = 'unknown'
        s2['verdict'] = {'state': 'unknown', 'text': 'не знаю 1', 'broken': 0, 'unknown': 1, 'idle': 0, 'works': 1}
        p = page(c, s2)
        assert 'v-unknown' in p and 'не знаю 1' in p and 'всё живо' not in p, p[:400]


# ---------------------------------------------------------------- враньё 3
def t_lie3_meta_published():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); b = by(status(c))
        m = b['r:pub_meta']
        assert m['state'] == 'works' and m['last'] == '2026-12-21 20:02:19', m
        assert 'ГОТОВО' in m['proof'] and m['every'], m                          # что доказательство и как часто
        assert b['t:metadue']['state'] == 'works', b['t:metadue']                # строка реестра больше не «нет данных»
        # ролик на 22.12 к 20:30 не вышел — сломано
        c.now = dt.datetime(2026, 12, 22, 20, 45)
        m = by(status(c))['r:pub_meta']
        assert m['state'] == 'broken' and '22 декабря' in m['why'], m


# ---------------------------------------------------------------- враньё 4
def t_lie4_models_and_idle():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); s = status(c); b = by(s)
        assert b['a:NV']['state'] == 'broken' and '400' in b['a:NV']['why'], b['a:NV']
        assert b['a:GG']['state'] == 'broken' and '19 декабря' in b['a:GG']['why'], b['a:GG']
        web = b['a:WEB']
        assert web['state'] == 'idle' and '2 дн' in web['why'] and web['last'].startswith('2026-12-19 23:05'), web
        p = page(c, s)
        assert 'без дела' in p and 'всё живо' not in p
        # модель снова ответила — уже не «сломано»
        f = c.root / '_private' / 'nemo-out' / '05-ping.md'; f.write_text('ok'); touch(f, T('22 19:30'))
        assert by(status(c))['a:NV']['state'] == 'idle'
        # «G» удачно — без дела, не сломан; запущен только что — работает
        hl = c.home / 'chka-helper' / 'helper.log'
        hl.write_text(hl.read_text() + '2026-12-22 19:20:00 g-run\n  G старт gp-2\n  G gp-2 код=0\n')
        assert by(status(c))['a:GG']['state'] == 'idle'
        hl.write_text(hl.read_text() + '2026-12-22 19:30:00 g-run\n  G старт gp-3\n')
        assert by(status(c))['a:GG']['state'] == 'works'


# ---------------------------------------------------------------- враньё 5: исполнители только из agents.json
def t_lie5_agents_from_file():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp)
        ids = [r['id'] for r in status(c)['executors']]
        assert ids == ['a:X1', 'a:MAC', 'a:WEB', 'a:GG', 'a:NV'], ids
        aj = c.root / '_private' / 'agents.json'
        d = json.loads(aj.read_text())
        d['agents'].append({'id': 'NEW', 'name': 'Новенький', 'state': 'on', 'how': 'карточка на доске'})
        d['agents'][2]['state'] = 'off'
        aj.write_text(json.dumps(d, ensure_ascii=False))
        s = status(c); ids = [r['id'] for r in s['executors']]
        assert 'a:NEW' in ids and 'a:WEB' not in ids, ids                         # добавили — появился, off — исчез
        p = page(c, s)
        assert 'Новенький' in p and 'Веб-модель' not in p
        # busy:true и now в agents.json больше ничего не решают: доски не видно — «не знаю»
        x1 = by(s)['a:X1']
        assert x1['state'] == 'unknown' and 'что-то важное' not in json.dumps(s, ensure_ascii=False), x1


def t_board_card_alias():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp)
        (c.root / '_private' / 'board.json').write_text(json.dumps({'checked': '2026-12-22 19:30', 'board_visible': True, 'alerts': [],
            'cards': [{'num': 1, 'status': 'ВЗЯЛ', 'who': 'Duet A', 'topic': 'Звартноц — чистовик'}]}))
        x = by(status(c))['a:X1']
        assert x['state'] == 'works' and 'T1' in x['doing'], x
        (c.root / '_private' / 'board.json').write_text(json.dumps({'checked': '2026-12-22 19:30', 'board_visible': True, 'alerts': [], 'cards': []}))
        assert by(status(c))['a:X1']['state'] == 'idle'
        (c.root / '_private' / 'board.json').write_text(json.dumps({'checked': '2026-12-22 17:00', 'board_visible': True, 'alerts': [],
            'cards': [{'num': 1, 'status': 'ВЗЯЛ', 'who': 'Duet A', 'topic': 'x'}]}))
        assert by(status(c))['a:X1']['state'] == 'unknown'                       # доске старше часа не верим


# ---------------------------------------------------------------- процессы и возраст
def t_killed_process_with_open_start():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); runs = c.root / '_private' / 'runs'
        (runs / '146-x.log').write_text('START 2026-12-22 19:31:00\n'); touch(runs / '146-x.log', T('22 19:31'))
        (runs / '146-x.task').write_text('opus\nЗАДАЧА: страница должна говорить правду\n')
        m = by(status(c))['a:MAC']
        assert m['state'] == 'works' and 'Страница должна говорить правду' in m['doing'], m   # процесс жив — работает
        (runs / '.runner.pid').write_text(str(dead_pid()))
        m = by(status(c))['a:MAC']
        assert m['state'] == 'broken' and 'оборван' in m['why'], m
        # то же на второй дорожке
        (runs / '.runner.pid').write_text(str(os.getpid()))
        (runs / '146-x.log').write_text('START 2026-12-22 19:31:00\nEND 2026-12-22 19:33:00 code=0\n')
        (runs / '147-y.log').write_text('START 2026-12-22 19:32:00 lane=fast\n'); touch(runs / '147-y.log', T('22 19:32'))
        (runs / '.fast.pid').write_text('')
        m = by(status(c))['a:MAC']
        assert m['state'] == 'broken' and 'вторая дорожка' in m['why'], m


def t_old_status_page_red():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); s = status(c)
        p = page(c, s, NOW + dt.timedelta(minutes=10))
        assert 'данные устарели' not in p and 'данные от 19:35' in p
        p = page(c, s, NOW + dt.timedelta(minutes=21))
        assert 'данные устарели' in p and 'v-broken' in p, p[:600]
        # status.json нет — красное «нет данных», а не «всё работает»
        (c.root / '_private' / 'status.json').unlink()
        p = I.body(I.collect(W.Ctx(c.root, c.home, c.tmp, NOW)))
        assert 'нет данных техработника' in p and 'v-broken' in p and 'работает' not in p
        # битый — так же
        (c.root / '_private' / 'status.json').write_text('{"checked": "2026-12-22 19:35:00", "verdi')
        assert 'нет данных техработника' in I.body(I.collect(W.Ctx(c.root, c.home, c.tmp, NOW)))


def t_page_turns_red_without_builder():
    """Скрипт страницы в node: сборщик встал (data.js больше не приходит) — через 21 минуту страница сама краснеет."""
    node = shutil.which('node'); assert node, 'нужен node'
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp); s = status(c)
        (c.root / '_private' / 'status.json').write_text(json.dumps(s, ensure_ascii=False))
        h = I.shell(I.collect(W.Ctx(c.root, c.home, c.tmp, NOW)))
        js = r"""
const vm=require('vm'),fs=require('fs');const page=fs.readFileSync(process.argv[2],'utf8');
const script=page.match(/<script>([\s\S]*?)<\/script>/)[1];
const checked=page.match(/data-checked="([^"]+)"/)[1];
const vt={textContent:''};
const el=(id)=>({id,innerHTML:'',textContent:'',className:'',style:{},dataset:{},getAttribute:(k)=>k==='data-checked'?checked:null,querySelector:()=>vt});
const E={stage:el('stage'),board:el('board'),upd:el('upd'),age:el('age'),verdict:el('verdict')};
const timers=[];let clock=Date.parse(checked.replace(' ','T'));
const ctx={document:{getElementById:(i)=>E[i],createElement:()=>({}),head:{appendChild(){}}},location:{reload(){}},addEventListener(){},
 innerWidth:1920,innerHeight:1080,setInterval(f){timers.push(f);},Date:class extends Date{static now(){return clock;}}};
ctx.window=ctx;vm.createContext(ctx);vm.runInContext(script,ctx);
const r={};clock+=19*60000;timers[0]();r.at19=E.stage.className;clock+=2*60000;timers[0]();r.at21=E.stage.className;r.vt=vt.textContent;r.upd=E.upd.textContent;
console.log(JSON.stringify(r));"""
        pf = Path(tmp) / 'p.html'; pf.write_text(h); jf = Path(tmp) / 'h.js'; jf.write_text(js)
        r = subprocess.run([node, str(jf), str(pf)], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr[-600:]
        res = json.loads(r.stdout.strip().splitlines()[-1])
        assert res['at19'] == '' and res['at21'] == 'stale' and res['vt'] == 'данные устарели' and 'устарели' in res['upd'], res


# ---------------------------------------------------------------- телефон, файлы, код
def t_phone_text_and_files():
    with tempfile.TemporaryDirectory() as tmp:
        c = tree(tmp)
        rc = W.main(['--root', str(c.root), '--home', str(c.home), '--tmp', str(c.tmp), '--now', NOW.isoformat(sep=' '), '--mac-free', '40'])
        assert rc == 0
        s = json.loads((c.root / '_private' / 'status.json').read_text())
        txt = (c.home / 'chka-helper' / 'gdrive-1' / 'СОСТОЯНИЕ.txt').read_text()
        lines = txt.rstrip('\n').split('\n')
        assert len(lines) <= 20 and lines[0].startswith('Музей — состояние на 19:35'), lines
        assert 'сломано %d' % s['verdict']['broken'] in txt and 'СЛОМАНО:' in txt and 'НЕ ЗНАЮ:' in txt, txt
        assert not re.search(r'_private|/Users|\.log|\.json', txt), txt
        md = (c.root / '_private' / 'tech-alerts.md').read_text()
        assert s['verdict']['text'] in md
        assert not list((c.root / '_private').glob('.*.tmp'))


def t_rows_have_proof_last_every():
    with tempfile.TemporaryDirectory() as tmp:
        s = status(tree(tmp))
        for r in s['results'] + s['executors']:
            assert r.get('proof') and r.get('every') and 'last' in r and r['state'] in S.STATES, r
        for r in s['results'] + s['executors'] + s['automations']:
            t = r['why'] + (r.get('doing') or '')
            assert not re.search(r'_private|/Users|\.log\b|#c=|\b\d{3}-[a-z]', t), t


def t_no_agent_names_in_code():
    names = set()
    aj = json.loads((ROOT / '_private' / 'agents.json').read_text()) if (ROOT / '_private' / 'agents.json').exists() else {'agents': []}
    for a in aj.get('agents', []) + AGENTS['agents']:
        names |= {a.get('name', ''), a.get('id', '')} | set(a.get('aliases') or [])
    names = {n for n in names if len(n) >= 2}
    for f in ('status_truth.py', 'idle_tech.py'):
        src = (ROOT / 'tools' / f).read_text()
        code = re.sub(r'"""[\s\S]*?"""', '', src)
        for n in names:
            hit = re.search(r'(?<![\w«])' + re.escape(n) + r'(?![\w»])', code) if n.isalnum() and len(n) <= 3 else (n in code)
            assert not hit, (f, n)


# ---------------------------------------------------------------- лимиты исполнителей
def _limits_case(tmp, limits=None, now_txt=None, agents=None, raw=None):
    """Дерево + выдуманные limits.json / limits-now.txt; ключ раннера и имя G — из agents.json, не из кода."""
    c = tree(tmp)
    P = c.root / '_private'
    ag = json.loads((P / 'agents.json').read_text())
    ag['agents'][1]['limits'] = 'k'                 # MAC → ключ k в limits.json
    ag['agents'][3]['state'] = 'on'                 # GG («Гугл-агент») берёт лимит из limits-now.txt по имени раздела
    (P / 'agents.json').write_text(json.dumps(ag, ensure_ascii=False))
    if raw is not None: (P / 'limits.json').write_text(raw)
    elif limits is not None: (P / 'limits.json').write_text(json.dumps({'k': limits}))
    if now_txt is not None: (P / 'limits-now.txt').write_text(now_txt)
    return c


def _lim(c):
    r = by(status(c))
    return r['a:MAC'], r['a:GG']


def _ep(d, **kw):
    return int((NOW + dt.timedelta(**kw)).timestamp())


def t_limits_fresh_numbers():
    with tempfile.TemporaryDirectory() as tmp:
        c = _limits_case(tmp, {'five_hour': {'used': 17, 'resets': _ep(0, hours=3)}, 'seven_day': {'used': 7, 'resets': _ep(0, days=5)},
                               'seen': _ep(0, minutes=-10)})
        m, _ = _lim(c)
        assert m['limit'] == 'лимит: осталось 83 % на 5 часов, 93 % на неделю, сброс 22:35 / вс 27.12', m['limit']
        assert 'сгорит' not in m['limit']


def t_limits_stale_is_unknown_not_old_number():
    with tempfile.TemporaryDirectory() as tmp:
        c = _limits_case(tmp, {'five_hour': {'used': 17, 'resets': _ep(0, hours=3)}, 'seven_day': {'used': 7, 'resets': _ep(0, days=5)},
                               'seen': _ep(0, hours=-6, minutes=-1)})
        m, _ = _lim(c)
        assert 'не знаю' in m['limit'] and '83' not in m['limit'] and '93' not in m['limit'], m['limit']


def t_limits_broken_data():
    for bad in ('это не json', '[]', '{"k": 5}', '{"k": {"seen": "вчера"}}'):
        with tempfile.TemporaryDirectory() as tmp:
            m, _ = _lim(_limits_case(tmp, raw=bad))
            assert 'не знаю' in m['limit'] and m['state'] in S.STATES, (bad, m)
    for w in ({'used': 'много', 'resets': _ep(0, hours=1)}, {'used': 150, 'resets': _ep(0, hours=1)}, {'used': -5, 'resets': _ep(0, hours=1)},
              {'used': 10, 'resets': 'завтра'}, {'used': 10, 'resets': _ep(0, hours=-1)}, None, 7):
        with tempfile.TemporaryDirectory() as tmp:
            m, _ = _lim(_limits_case(tmp, {'five_hour': w, 'seven_day': {'used': 7, 'resets': _ep(0, days=5)}, 'seen': _ep(0, minutes=-5)}))
            assert 'на 5 часов не знаю' in m['limit'] and '93 % на неделю' in m['limit'], (w, m['limit'])
    with tempfile.TemporaryDirectory() as tmp:    # время из будущего — не доверяем
        m, _ = _lim(_limits_case(tmp, {'five_hour': {'used': 1, 'resets': _ep(0, hours=3)}, 'seen': _ep(0, hours=2)}))
        assert 'не знаю' in m['limit'], m['limit']


def t_limits_hit_waits_not_broken_not_works():
    with tempfile.TemporaryDirectory() as tmp:
        c = _limits_case(tmp, {'five_hour': {'used': 100, 'resets': _ep(0, hours=2)}, 'seven_day': {'used': 6, 'resets': _ep(0, days=5)},
                               'seen': _ep(0, minutes=-3)})
        (c.root / '_private' / 'runs' / '.runner.pid').write_text('')
        (c.root / '_private' / 'runs' / 'zz-dead.log').write_text('START 2026-12-22 19:30:00\n')   # заход оборвался на лимите: раньше = «сломано»
        touch(c.root / '_private' / 'runs' / 'zz-dead.log', T('22 19:30'))
        m, _ = _lim(c)
        assert m['state'] == 'idle' and m['word'] == 'ждёт лимит' and m['why'] == 'ждёт лимит до 21:35', m
        assert '0 % на 5 часов' in m['limit'], m['limit']
        txt = S.phone_text(status(c))
        assert 'ждёт лимит до 21:35' in txt and 'ЛИМИТЫ:' in txt and len(txt.rstrip('\n').split('\n')) <= 20, txt


def t_limits_burn_hint():
    with tempfile.TemporaryDirectory() as tmp:
        for used, hrs, burn in ((20, 23, 'сгорит 80 % — дать работу'), (20, 25, ''), (75, 10, ''), (70, 10, '')):
            c = _limits_case(tmp, {'five_hour': {'used': 5, 'resets': _ep(0, hours=3)}, 'seven_day': {'used': used, 'resets': _ep(0, hours=hrs)},
                                   'seen': _ep(0, minutes=-3)})
            m, _ = _lim(c)
            assert (burn in m['limit']) if burn else ('сгорит' not in m['limit']), (used, hrs, m['limit'])
        assert 'сгорит 80 %' in S.phone_text(status(_limits_case(tmp, {'five_hour': {'used': 5, 'resets': _ep(0, hours=3)},
                                                                     'seven_day': {'used': 20, 'resets': _ep(0, hours=5)}, 'seen': _ep(0, minutes=-3)})))


def t_limits_text_file_source():
    hdr = lambda t: '=== %s ===\n--- «Гугл-агент» (agy, второй):\nGemini Models\tWeekly Limit Remaining\t98%%\t%s\n' % (t, (NOW + dt.timedelta(days=7)).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
    with tempfile.TemporaryDirectory() as tmp:
        _, g = _lim(_limits_case(tmp, now_txt=hdr('2026-12-22 19:30')))
        assert '98 % на неделю' in g['limit'] and 'на 5 часов не знаю' in g['limit'], g['limit']
    with tempfile.TemporaryDirectory() as tmp:
        _, g = _lim(_limits_case(tmp, now_txt=hdr('2026-12-22 12:00')))
        assert 'не знаю' in g['limit'] and '98' not in g['limit'], g['limit']
    with tempfile.TemporaryDirectory() as tmp:
        _, g = _lim(_limits_case(tmp, now_txt='мусор\n--- «Гугл-агент» (x):\nWeekly Limit Remaining ??\n'))
        assert 'не знаю' in g['limit'], g['limit']
    with tempfile.TemporaryDirectory() as tmp:     # источников нет вовсе — строки про лимит нет, ничего не выдумано
        c = _limits_case(tmp)
        m, g = _lim(c)
        assert 'не знаю' in m['limit'] and 'limit' not in g, (m, g)


if __name__ == '__main__':
    bad = 0
    for n, f in list(globals().items()):
        if n.startswith('t_') and callable(f):
            try: f(); print('ок  ', n)
            except AssertionError as e: bad += 1; print('FAIL', n, str(e)[:900])
            except Exception as e: bad += 1; print('FAIL', n, type(e).__name__, str(e)[:900])
    print('итог:', 'всё зелёное' if not bad else '%d упало' % bad)
    sys.exit(1 if bad else 0)
