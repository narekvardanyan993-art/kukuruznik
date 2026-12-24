#!/usr/bin/env python3
"""Правда о музее (задача 146): один источник — _private/status.json. Пишет техработник (tools/tech_watch.py), страница только показывает.

Четыре честных состояния у каждой строки: works — работает, idle — стоит без дела, broken — сломано, unknown — не знаю.
«Не знаю» — не «всё работает». Вывод сверху: «всё живо» только при нуле сломанных и нуле «не знаю».

Три группы строк:
  1) исполнители — только из _private/agents.json (state: off — строки нет; имён и количества в коде нет).
     Чем занят — по делу, а не по полям now/next/busy:
       · открытый заход раннера: в _private/runs/<дело>.log первая строка START, последней строки END нет, и процесс дорожки жив
         (.runner.pid / .fast.pid); START без END при мёртвом процессе — «сломано»;
       · карточка «ВЗЯЛ <id или имя>» на доске (_private/board.json от сторожа доски, не старше часа);
       · запрос в ожидании у насоса (очередь и задания Google в ожидании).
     Канал исполнителя — по полю how (путь очереди) или явному полю watch.
  2) результаты — работоспособность по РЕЗУЛЬТАТУ: ролик вышел, план площадок, просмотры видят последний вышедший ролик,
     ответы ушли, комментарии прочитаны со всех площадок, сводка вышла, задания Google доходят до конца.
     У каждой строки: proof — что считается доказательством, last — когда было в последний раз, every — как часто должно быть.
  3) автоматизации — строки реестра content/automations.json (проверки сторожа), переведённые в четыре состояния:
     ok → works, idle → idle, broken → broken, а late / warn / nodata → unknown («не знаю»: опоздал, есть ошибки в файле, нет журнала).

Без ИИ и без сети. Пути и коды в тексты строк не попадают.
"""
import os, re, json, datetime as dt
from pathlib import Path

STATES = ('broken', 'unknown', 'idle', 'works')
WORD = {'works': 'работает', 'idle': 'стоит без дела', 'broken': 'сломано', 'unknown': 'не знаю'}
RANK = {'broken': 0, 'unknown': 1, 'idle': 2, 'works': 3}
FROM_TW = {'ok': 'works', 'idle': 'idle', 'broken': 'broken', 'late': 'unknown', 'warn': 'unknown', 'nodata': 'unknown'}
STALE_MIN = 20            # status.json старше — страница сама краснеет «данные устарели»
BOARD_FRESH_H = 1         # board.json старше — доске не верим (то же, что tech_watch.BOARD_FRESH_H)
G_LIVE_MIN = 30           # «G старт» без исхода свежее стольки минут — работает, старше — не знаю (как G_LIVE_MIN прежней страницы)
NEMO_LIVE_MIN = 30        # очередь бесплатной модели и журнал её насоса свежее — работает
RUN_MAX_AGE_D = 3         # START без END старше — не наш (как в b-runner.sh: -mtime -3)
JOB_STUCK_MIN = 60        # задание Google в ожидании дольше готовности на столько — застряло
TXT_LINES = 20
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
MON3 = {'янв': 1, 'фев': 2, 'мар': 3, 'апр': 4, 'мая': 5, 'май': 5, 'июн': 6, 'июл': 7, 'авг': 8, 'сен': 9, 'окт': 10, 'ноя': 11, 'дек': 12}


# ---------------------------------------------------------------- мелочи
def rd(p):
    try: return Path(p).read_text(encoding='utf-8', errors='replace')
    except Exception: return ''


def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


def mtime(p):
    try: return dt.datetime.fromtimestamp(Path(p).stat().st_mtime).replace(microsecond=0)
    except Exception: return None


def tail(p, n=60000):
    try:
        with open(p, 'rb') as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - n))
            ls = f.read().decode('utf-8', 'replace').splitlines()
            return ls[1:] if size > n else ls
    except Exception:
        return []


def iso_local(s):
    """ISO с зоной (…Z / +04:00) → местное время без зоны; без зоны — как есть."""
    try:
        t = dt.datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
        return (t.astimezone().replace(tzinfo=None) if t.tzinfo else t).replace(microsecond=0)
    except Exception:
        return None


def at(t):
    return t.isoformat(sep=' ', timespec='seconds') if t else None


def hm(t, now):
    if not t: return 'нет данных'
    if t.date() == now.date(): return 'сегодня в ' + t.strftime('%H:%M')
    if t.date() == now.date() - dt.timedelta(days=1): return 'вчера в ' + t.strftime('%H:%M')
    return '%d %s в %s' % (t.day, MONTHS[t.month - 1], t.strftime('%H:%M'))


def dur(a, b):
    m = max(0, int((b - a).total_seconds() // 60))
    if m < 60: return '%d мин' % m
    if m < 48 * 60: return '%d ч' % (m // 60)
    return '%d дн' % (m // 1440)


def pid_alive(pidfile):
    """True — процесс из pid-файла жив; False — файла нет, он пуст или процесса нет."""
    try: pid = int(rd(pidfile).split()[0])
    except Exception: return False
    if pid <= 1: return False
    try: os.kill(pid, 0); return True
    except PermissionError: return True
    except Exception: return False


def clean(t, n=60):
    """Фраза для экрана: без путей, кодов захода и скобок; ≤ n знаков по слову."""
    t = re.sub(r'\s*\([^)]*\)', '', t or '')
    t = re.sub(r'\S*[/\\]\S*|\S+\.(md|json|py|mjs|log|task|txt)\b|\b\d{2,4}-[a-z][\w-]*', '', t)
    t = re.split(r'\s+[—–]\s+|[;]\s|\.\s', t)[0]
    t = re.sub(r'\s+', ' ', t).strip(' .,:;-')
    t = t[:1].upper() + t[1:]
    if len(t) > n: t = t[:n].rsplit(' ', 1)[0].rstrip(' ,:;«') + '…'
    return t


def row(id_, name, state, why='', last=None, **kw):
    r = {'id': id_, 'name': name, 'state': state, 'word': WORD[state], 'why': why, 'last': at(last) if isinstance(last, dt.datetime) else last}
    r.update(kw)
    return r


# ---------------------------------------------------------------- канал runner: открытые заходы раннера
def run_logs(c):
    """Заходы раннера за последние дни: [{'name','start','lane','open','alive'}]. Открыт = первая строка START, последней END нет."""
    runs = c.root / '_private' / 'runs'
    out = []
    try: logs = [p for p in runs.glob('*.log') if p.is_file()]
    except Exception: logs = []
    for p in logs:
        mt = mtime(p)
        if not mt or c.now - mt > dt.timedelta(days=RUN_MAX_AGE_D): continue
        try:
            with open(p, 'rb') as f: head = f.readline().decode('utf-8', 'replace')
        except Exception: continue
        m = re.match(r'START (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)', head)
        if not m: continue
        last = next((l for l in reversed(tail(p, 4000)) if l.strip()), '')
        lane = 'fast' if 'lane=fast' in head else 'main'
        out.append({'name': p.stem, 'start': dt.datetime.fromisoformat(m[1]), 'lane': lane, 'open': not last.startswith('END '),
                    'end': iso_end(last), 'mtime': mt})
    for r in out:
        if r['open']:
            r['alive'] = pid_alive(runs / ('.fast.pid' if r['lane'] == 'fast' else '.runner.pid'))
    return sorted(out, key=lambda r: r['start'])


def iso_end(l):
    m = re.match(r'END (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)', l)
    return dt.datetime.fromisoformat(m[1]) if m else None


def task_phrase(c, name):
    for d in ('runs', 'queue', 'queue-fast', 'g-queue'):
        m = re.search(r'ЗАДАЧА:\s*(.+)', rd(c.root / '_private' / d / (name + '.task')))
        if m: return clean(m[1], 70)
    return ''


def ex_runner(c, a, tw):
    runs = run_logs(c)
    op = [r for r in runs if r['open']]
    dead = [r for r in op if not r['alive']]
    live = [r for r in op if r['alive']]
    done = [r for r in runs if not r['open'] and r['end']]
    last = max([r['end'] for r in done] + [r['start'] for r in live] or [None], key=lambda x: x or dt.datetime.min)
    lane = {'main': 'основная дорожка', 'fast': 'вторая дорожка'}
    if dead:
        r = dead[-1]
        return 'broken', 'заход %s оборван: начат %s, конца в журнале нет, процесс дорожки не жив' % (lane[r['lane']], hm(r['start'], c.now)), r['start'], ''
    bad = [i for i in tw if i['id'] in ('runner_c', 'runner_c_fast') and i['state'] == 'broken']
    if bad:
        return 'broken', first_why(bad[0]), last, ''
    if live:
        doing = '; '.join('%s: %s (с %s)' % (lane[r['lane']], task_phrase(c, r['name']) or 'заход', r['start'].strftime('%H:%M')) for r in live)
        return 'works', '', last, doing
    q = len(list((c.root / '_private' / 'queue').glob('*.task'))) + len(list((c.root / '_private' / 'queue-fast').glob('*.task')))
    if not runs:
        return 'unknown', 'нет журналов заходов за %d дня' % RUN_MAX_AGE_D, None, ''
    return 'idle', ('открытых заходов нет, в очереди %d' % q) if q else 'открытых заходов нет, очередь пуста', last, ''


# ---------------------------------------------------------------- канал helper_g: заходы в журнале помощника
def g_runs(lines):
    runs, ts = [], None
    for l in lines:
        m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ', l)
        if m: ts = dt.datetime.fromisoformat(m[1]); continue
        m = re.match(r'\s+G старт (\S+)', l)
        if m: runs.append({'name': m[1], 't': ts, 'out': None}); continue
        m = re.match(r'\s+G (\S+) (.*)$', l)
        if m and runs and runs[-1]['name'] == m[1]:
            s = m[2]; r = runs[-1]
            if 'ОТКАЗ' in s: r['out'] = 'err'
            elif re.search(r'код=[1-9]', s): r['out'] = 'err'
            elif 'код=0' in s and r['out'] != 'err': r['out'] = 'ok'
            elif re.search(r'лимит на (обоих|всех)', s): r['out'] = 'limit'
    return runs


def ex_helper_g(c, a, tw):
    runs = g_runs(tail(c.home / 'chka-helper' / 'helper.log', 300000))
    q = len(list((c.root / '_private' / 'g-queue').glob('*.task')))
    if not runs:
        return 'unknown', 'в журнале помощника нет его заходов', None, ''
    r = runs[-1]; t = r['t']
    if r['out'] == 'err':
        return 'broken', 'последний заход %s закончился ошибкой, после него заходов нет' % hm(t, c.now), t, ''
    if r['out'] is None:
        if t and c.now - t <= dt.timedelta(minutes=G_LIVE_MIN):
            return 'works', '', t, task_phrase(c, r['name']) or 'заход с %s' % t.strftime('%H:%M')
        return 'unknown', 'заход начат %s, конца в журнале нет' % hm(t, c.now), t, ''
    if r['out'] == 'limit':
        return 'idle', 'упёрся в лимит %s%s' % (hm(t, c.now), (', в очереди %d' % q) if q else ''), t, ''
    return 'idle', 'без дела %s, последний заход %s%s' % (dur(t, c.now), hm(t, c.now), (', в очереди %d' % q) if q else ''), t, ''


# ---------------------------------------------------------------- насос веб-Gemini
def ex_pump(c, a, tw):
    base = c.root / '_private' / 'gemini-in'
    sl = [(m and dt.datetime.fromisoformat(m[1]), l) for l in tail(c.root / '_private' / 'runs' / 'gemini-pump.log')
          for m in [re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ', l)]]
    ok = [t for t, l in sl if t and 'готово:' in l]
    err = [(t, l) for t, l in sl if t and re.search(r'сдались:|КАПЧА', l)]
    last_ok = ok[-1] if ok else None
    q = len([p for p in base.glob('*.md')]) if base.is_dir() else 0
    wait = google_waiting(c, 'gemini')
    if err and (not last_ok or err[-1][0] > last_ok):
        t, l = err[-1]
        return 'broken', ('Google попросил подтвердить, что это человек, %s' if 'КАПЧА' in l else 'запрос не прошёл %s') % hm(t, c.now), last_ok, ''
    bad = [i for i in tw if i['id'] == 'geminipump' and i['state'] == 'broken']
    if bad: return 'broken', first_why(bad[0]), last_ok, ''
    if (c.root / '_private' / 'gemini-pump.off').exists():
        return 'idle', 'насос выключен', last_ok, ''
    if q or wait:
        return 'works', '', last_ok, 'в очереди %d, ждёт ответа %d' % (q, wait)
    if not last_ok:
        return 'unknown', 'в журнале насоса нет ни одного ответа', None, ''
    return 'idle', 'очередь пуста %s, последний ответ %s' % (dur(last_ok, c.now), hm(last_ok, c.now)), last_ok, ''


def google_waiting(c, service=None):
    n = 0
    for j in (jload(c.root / '_private' / 'google-jobs.json', {}) or {}).get('jobs', []):
        if j.get('status') == 'waiting' and (service is None or j.get('service') == service): n += 1
    return n


# ---------------------------------------------------------------- канал nemo: бесплатная модель по папкам ответов и отказов
def ex_nemo(c, a, tw):
    p = c.root / '_private'
    outs = [mtime(x) for x in (p / 'nemo-out').glob('*.md')]
    fails = [mtime(x) for x in (p / 'nemo-in' / 'failed').glob('*')] if (p / 'nemo-in' / 'failed').is_dir() else []
    last_ok = max([x for x in outs if x] or [None], key=lambda x: x or dt.datetime.min)
    last_fail = max([x for x in fails if x] or [None], key=lambda x: x or dt.datetime.min)
    q = len(list((p / 'nemo-in').glob('*.md')))
    log = tail(p / 'runs' / 'nemo.log', 8000)
    code = next((m[1] for l in reversed(log) for m in [re.search(r'HTTP (\d{3})', l)] if m), None)
    if last_fail and (not last_ok or last_fail > last_ok):
        return 'broken', 'модель не отвечает с %s%s' % (hm(last_fail, c.now), (' (ошибка %s)' % code) if code else ''), last_ok, ''
    if q:
        lm = mtime(p / 'runs' / 'nemo.log')
        if lm and c.now - lm <= dt.timedelta(minutes=NEMO_LIVE_MIN):
            return 'works', '', last_ok, 'в очереди %d' % q
        return 'idle', 'в очереди %d, насос не запускали %s' % (q, ('с ' + hm(lm, c.now)) if lm else ''), last_ok, ''
    if not last_ok:
        return 'unknown', 'ответов модели нет ни одного', None, ''
    return 'idle', 'последний ответ модели %s' % hm(last_ok, c.now), last_ok, ''


# ---------------------------------------------------------------- доска
def board(c):
    """(видна ли доска, карточки). board.json старше часа — не видна."""
    b = jload(c.root / '_private' / 'board.json')
    if not isinstance(b, dict): return False, []
    try: t = dt.datetime.fromisoformat(str(b.get('checked')))
    except Exception: return False, []
    if not dt.timedelta(0) <= c.now - t <= dt.timedelta(hours=BOARD_FRESH_H): return False, []
    return bool(b.get('board_visible')), b.get('cards') or []


def norm_who(s):
    return re.sub(r'[\s«»"\'.]', '', str(s or '')).upper().replace('Ё', 'Е')


def taken_cards(a, cards):
    keys = {norm_who(a.get('id')), norm_who(a.get('name'))} | {norm_who(x) for x in (a.get('aliases') or [])}
    keys -= {''}
    return [x for x in cards if x.get('status') == 'ВЗЯЛ' and norm_who(x.get('who')) in keys]


def ex_board_only(c, a, tw):
    t = iso_local((jload(c.root / '_private' / 'duet-drive.json', {}) or {}).get(a.get('id'), '')) if a.get('id') else None
    return 'unknown', 'с Мака не видно, что он делает: доска задач не читается' + ((', последняя сдача ' + hm(t, c.now)) if t else ''), t, ''


CHANNEL = {'runner': ex_runner, 'helper_g': ex_helper_g, 'pump': ex_pump, 'nemo': ex_nemo, 'board': ex_board_only}


def channel_of(a):
    w = a.get('watch')
    if isinstance(w, str) and w in CHANNEL: return w
    how = str(a.get('how', ''))
    if re.search(r'_private/queue\b', how): return 'runner'
    if 'gemini-in' in how: return 'pump'
    if 'nemo-in' in how: return 'nemo'
    if 'g-plan' in how or 'g-queue' in how: return 'helper_g'
    if 'доск' in how.lower(): return 'board'
    return None


STATE_NOTE = {'reserve': 'в резерве', 'check': 'на проверке'}

# ---------------------------------------------------------------- лимиты исполнителей (только готовые данные, без запросов)
LIMIT_FRESH_H = 6          # данные лимита старше — «не знаю», а не старое число
BURN_LEFT_MIN = 30         # осталось больше этого % недельного лимита …
BURN_HOURS = 24            # … а до недельного сброса меньше стольких часов → «сгорит»
WD = ('пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс')


def _pct(v):
    """Занято в % → число 0..100 или None (битое: не число, вне диапазона, bool)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (0 <= v <= 100): return None
    return v


def _win(w, now):
    """Окно лимита {'used','resets'} → {'left','reset'} или None (нет, битое, уже сброшено — старое число не показываем)."""
    if not isinstance(w, dict): return None
    used = _pct(w.get('used'))
    r = w.get('resets')
    if used is None or isinstance(r, bool) or not isinstance(r, (int, float)) or r <= 0: return None
    try: rt = dt.datetime.fromtimestamp(r)
    except Exception: return None
    if rt <= now: return None
    return {'left': 100 - used, 'reset': rt.replace(microsecond=0)}


def limit_data(c, a):
    """Лимит исполнителя: {'seen','five','week'} или None, если источника нет.
    Источник 1 — поле limits у исполнителя = ключ в _private/limits.json (пишет tools/run_stream.py).
    Источник 2 — _private/limits-now.txt: раздел «--- <имя исполнителя> (…):», строка «… Weekly Limit Remaining NN% <ISO>»."""
    key = a.get('limits')
    if key:
        e = (jload(c.root / '_private' / 'limits.json', {}) or {})
        e = e.get(str(key)) if isinstance(e, dict) else None
        if not isinstance(e, dict): return {'seen': None, 'five': None, 'week': None}
        s = e.get('seen')
        seen = dt.datetime.fromtimestamp(s) if isinstance(s, (int, float)) and not isinstance(s, bool) and s > 0 else None
        return {'seen': seen, 'five': _win(e.get('five_hour'), c.now), 'week': _win(e.get('seven_day'), c.now)}
    name = str(a.get('name') or '').strip('«» ')
    if not name: return None
    sec, seen, d = False, None, None
    for ln in rd(c.root / '_private' / 'limits-now.txt').splitlines():
        m = re.match(r'===\s*(\d{4}-\d\d-\d\d \d\d:\d\d)\s*===', ln)
        if m: seen = iso_local(m.group(1).replace(' ', 'T') + ':00'); sec = False; continue
        m = re.match(r'---\s*«?([^»(]*?)»?\s*\(', ln)
        if m: sec = m.group(1).strip() == name; d = {'seen': seen, 'five': None, 'week': None} if sec and d is None else d; continue
        if not sec or d is None: continue
        m = re.search(r'(Weekly|5.?\s?Hour\w*|Hourly)\s+Limit\s+Remaining\s+(\d+(?:\.\d+)?)\s*%\s+(\S+)', ln, re.I)
        if m:
            rt = iso_local(m.group(3)); left = float(m.group(2))
            w = {'left': left, 'reset': rt} if rt and rt > c.now and 0 <= left <= 100 else None
            d['week' if m.group(1).lower().startswith('week') else 'five'] = w
    return d


def _day(t, now):
    if t.date() == now.date(): return 'сегодня'
    if t.date() == now.date() + dt.timedelta(days=1): return 'завтра'
    return '%s %02d.%02d' % (WD[t.weekday()], t.day, t.month)


def limit_view(c, a):
    """→ {'text','burn','wait'}: text — строка про лимит (всегда, если источник есть), wait — datetime «ждёт до», burn — «сгорит…»."""
    d = limit_data(c, a)
    if d is None: return None
    now = c.now
    seen = d['seen']
    if seen is None or seen > now + dt.timedelta(minutes=10): return {'text': 'лимит: не знаю (нет свежих данных)', 'burn': '', 'wait': None}
    if now - seen > dt.timedelta(hours=LIMIT_FRESH_H): return {'text': 'лимит: не знаю (данные старше %d ч)' % LIMIT_FRESH_H, 'burn': '', 'wait': None}
    f, w = d['five'], d['week']
    if not f and not w: return {'text': 'лимит: не знаю', 'burn': '', 'wait': None}
    wait = None
    for x in (f, w):
        if x and x['left'] <= 0: wait = max(wait or x['reset'], x['reset'])
    ps = []
    ps.append('осталось %g %% на 5 часов' % f['left'] if f else 'на 5 часов не знаю')
    ps.append(('%g %% на неделю' if f else 'осталось %g %% на неделю') % w['left'] if w else 'на неделю не знаю')
    rs = ([f['reset'].strftime('%H:%M')] if f else []) + ([_day(w['reset'], now)] if w else [])
    text = 'лимит: ' + ', '.join(ps) + (', сброс ' + ' / '.join(rs) if rs else '')
    burn = ''
    if w and w['left'] > BURN_LEFT_MIN and now < w['reset'] <= now + dt.timedelta(hours=BURN_HOURS):
        burn = 'сгорит %g %% — дать работу' % w['left']
    return {'text': text, 'burn': burn, 'wait': wait}


def apply_limit(c, a, r):
    """Дописывает в строку исполнителя лимит; упёрся → «ждёт лимит до …» (не «сломано», не «работает»)."""
    try: v = limit_view(c, a)
    except Exception: v = {'text': 'лимит: не знаю', 'burn': '', 'wait': None}
    if not v: return r
    r['limit'] = v['text'] + ('; ' + v['burn'] if v['burn'] else '')
    if v['wait'] and r['state'] != 'works':
        t = v['wait']
        r['state'], r['word'] = 'idle', 'ждёт лимит'
        r['why'] = 'ждёт лимит до %s%s' % (t.strftime('%H:%M'), '' if t.date() == c.now.date() else ' (%s)' % _day(t, c.now))
    return r


def executors(c, tw):
    aj = jload(c.root / '_private' / 'agents.json', {}) or {}
    vis, cards = board(c)
    res = []
    for a in aj.get('agents', []):
        if not isinstance(a, dict) or str(a.get('state', 'on')).lower() == 'off': continue
        ch = channel_of(a)
        try:
            if ch is None: st, why, last, doing = 'unknown', 'не сказано, где видна его работа', None, ''
            else: st, why, last, doing = CHANNEL[ch](c, a, tw)
        except Exception as e:
            st, why, last, doing = 'unknown', 'сторож не смог прочитать (%s)' % type(e).__name__, None, ''
        mine = taken_cards(a, cards) if vis else []
        if mine and st in ('idle', 'unknown'):
            st, why = 'works', ''
        if mine:
            ts = [x for x in (iso_local(y.get('since')) for y in mine) if x]
            if ts and (not last or max(ts) > last): last = max(ts)        # «последний раз» — свежайшее доказательство: карточка взята
            doing ='; '.join(filter(None, [doing] + ['карточка T%s «%s»' % (x.get('num'), clean(x.get('topic', ''), 40)) for x in mine]))
        if ch == 'board' and vis and not mine:
            st, why = 'idle', 'на доске нет его карточки «ВЗЯЛ»'
        res.append(apply_limit(c, a, row('a:' + str(a.get('id', '')), str(a.get('name') or a.get('id') or '?'), st, why, last, channel=ch,
                       where=str(a.get('where', '')), note=STATE_NOTE.get(str(a.get('state', '')).lower(), ''), doing=doing,
                       proof={'runner': 'открытый заход раннера: START без END и живой процесс дорожки',
                              'helper_g': 'заход в журнале помощника и его исход',
                              'pump': 'очередь насоса и ответы Gemini в его журнале',
                              'nemo': 'ответы модели в папке ответов, ошибки в папке отказов',
                              'board': 'карточка «ВЗЯЛ» на доске задач'}.get(ch, 'нет'),
                       every='по делу')))
    return res


def first_why(it):
    for w in it.get('why', []):
        if w.get('level') in ('broken', 'late', 'warn', 'nodata'):
            t = w['text']
            for pre in (it.get('name', ''), it.get('short', '')):
                if pre and t.startswith(pre): t = t[len(pre):].lstrip(' :')
            return t
    return ''


# ---------------------------------------------------------------- результаты
def tsv(p):
    out = []
    for l in rd(p).splitlines():
        f = l.split('\t')
        if len(f) >= 2 and re.match(r'\d{4}-\d\d-\d\d$', f[0].strip()):
            out.append((dt.date.fromisoformat(f[0].strip()), f[1].strip()))
    return out


def reg_time(reg, id_, default):
    for i in reg:
        if i.get('id') == id_ and i.get('times'): return i['times'][0]
    return default


def meta_done(c):
    """{ролик: время ГОТОВО} из журнала публикаций Meta."""
    done = {}
    for l in rd(c.root / '_private' / 'runs' / 'meta-due.log').splitlines():
        m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ГОТОВО (\S+)', l)
        if m: done[m[2]] = dt.datetime.fromisoformat(m[1])
    return done


def r_pub_meta(c, reg):
    due = tsv(c.root / '_private' / 'meta-due.tsv')
    done = meta_done(c)
    done_ids = set(done) | {v for _, v in tsv(c.root / '_private' / 'meta-done.tsv')}
    hh = reg_time(reg, 'metadue', '20:00')
    grace = dt.timedelta(minutes=30)
    last = max(done.values()) if done else None
    base = dict(proof='в журнале публикаций Meta строка «ГОТОВО <ролик>»', every='по плану выхода роликов, в %s' % hh)
    if not due and not done:
        return row('r:pub_meta', 'Ролик вышел в Instagram и Facebook', 'unknown', 'нет ни плана, ни журнала публикаций', None, **base)
    missed = [(d, v) for d, v in due if v not in done_ids and dt.datetime.combine(d, dt.time(int(hh[:2]), int(hh[3:]))) + grace <= c.now
              and c.now.date() - d <= dt.timedelta(days=7)]
    if missed:
        d, v = missed[-1]
        return row('r:pub_meta', 'Ролик вышел в Instagram и Facebook', 'broken', 'ролик на %d %s не вышел' % (d.day, MONTHS[d.month - 1]), last, **base)
    nxt = [d for d, v in due if v not in done_ids and d >= c.now.date()]
    if nxt:
        return row('r:pub_meta', 'Ролик вышел в Instagram и Facebook', 'works', 'следующий — %s в %s' % ('сегодня' if nxt[0] == c.now.date() else '%d %s' % (nxt[0].day, MONTHS[nxt[0].month - 1]), hh), last, **base)
    if last and c.now - last <= dt.timedelta(hours=26):
        return row('r:pub_meta', 'Ролик вышел в Instagram и Facebook', 'works', 'новых в плане нет', last, **base)
    return row('r:pub_meta', 'Ролик вышел в Instagram и Facebook', 'idle', 'в плане нет новых роликов', last, **base)


def social_plan(c):
    """{(площадка, дата выхода): 'ok'|'err'} и время последнего «запланирован» по журналу планировщика."""
    lines = rd(c.root / '_private' / 'runs' / 'social-sched.log').splitlines()
    res, last_ok = {}, None
    target = None
    for l in lines:
        m = re.search(r'GO · ([\w, ]+) · (\d{4}-\d\d-\d\d) (\d\d:\d\d)', l)
        if m: target = dt.date.fromisoformat(m[2]); continue
        m = re.match(r'- (tiktok|youtube): (.*)$', l)
        if not m: continue
        pl, s = m[1], m[2]
        d = target
        my = re.search(r'запланирован:?\s*(\d{4}-\d\d-\d\d)', s)
        mt = re.search(r'запланирован:?\s*(\d{1,2}) (\w{3})', s)
        if my: d = dt.date.fromisoformat(my[1])
        elif mt and mt[2].lower() in MON3:
            yr = target.year if target else c.now.year
            d = dt.date(yr, MON3[mt[2].lower()], int(mt[1]))
        if d is None: continue
        if s.startswith('запланирован') or 'уже есть на площадке' in s:
            res[(pl, d)] = 'ok'
            last_ok = d if not last_ok or d > last_ok else last_ok
        elif s.startswith('ОШИБКА') and res.get((pl, d)) != 'ok':
            res[(pl, d)] = 'err'
    return res, last_ok


def r_pub_social(c, reg):
    plan, last_ok = social_plan(c)
    due = [d for d, _ in tsv(c.root / '_private' / 'meta-due.tsv')]
    base = dict(proof='в журнале планировщика «запланирован» (или «уже есть на площадке») на день выхода', every='каждый ролик из плана — заранее')
    name = 'Ролик стоит в плане TikTok и YouTube'
    if not plan:
        return row('r:pub_social', name, 'unknown', 'журнала планировщика нет', None, **base)
    hh = reg_time(reg, 'metadue', '20:00')
    bad = []
    for d in due:
        if not (0 <= (c.now.date() - d).days <= 3): continue
        if d == c.now.date() and c.now.time() < dt.time(int(hh[:2]), int(hh[3:])): continue   # сегодняшний ещё можно поставить
        for pl in ('tiktok', 'youtube'):
            if plan.get((pl, d)) != 'ok': bad.append((pl, d))
    for (pl, d), v in plan.items():
        if v == 'err' and d >= c.now.date() and (pl, d) not in bad: bad.append((pl, d))
    lt = dt.datetime.combine(last_ok, dt.time(int(hh[:2]), int(hh[3:]))) if last_ok else None
    if bad:
        pl, d = sorted(bad, key=lambda x: x[1])[-1]
        return row('r:pub_social', name, 'broken', '%s: ролик на %d %s не поставлен' % ({'tiktok': 'TikTok', 'youtube': 'YouTube'}[pl], d.day, MONTHS[d.month - 1]), lt, **base)
    if last_ok and last_ok >= c.now.date():
        return row('r:pub_social', name, 'works', 'выход %s' % ('сегодня' if last_ok == c.now.date() else '%d %s' % (last_ok.day, MONTHS[last_ok.month - 1])), lt, **base)
    return row('r:pub_social', name, 'idle', 'в плане площадок нет нового ролика', lt, **base)


def last_released(c, before):
    """Последний вышедший до момента before ролик (по журналу Meta и списку выхода)."""
    done = meta_done(c)
    cand = [(t, v) for v, t in done.items() if t <= before]
    hh = '20:00'
    for d, v in tsv(c.root / '_private' / 'meta-done.tsv'):
        t = dt.datetime.combine(d, dt.time(int(hh[:2]), int(hh[3:])))
        if t <= before and v not in done: cand.append((t, v))
    return max(cand) if cand else None


def r_views(c, reg):
    p = c.root / '_private' / 'content-stats.json'
    d = jload(p, {}) or {}
    base = dict(proof='сбор цифр обновил список роликов, и в нём есть последний вышедший ролик с просмотрами', every='раз в день, в %s' % reg_time(reg, 'stats', '09:30'))
    name = 'Просмотры собраны и видят последний ролик'
    t = iso_local(d.get('collected')) if d.get('collected') else mtime(p)
    if not t or not isinstance(d.get('rows'), list):
        return row('r:views', name, 'unknown', 'файла цифр нет или он не читается', t, **base)
    max_h = next((i.get('watch', {}).get('out_max_h') for i in reg if i.get('id') == 'stats'), 26) or 26
    if c.now - t > dt.timedelta(hours=max_h):
        return row('r:views', name, 'broken', 'цифры не обновлялись с %s' % hm(t, c.now), t, **base)
    lr = last_released(c, t)
    if not lr:
        return row('r:views', name, 'unknown', 'не знаю, какой ролик вышел последним', t, **base)
    rows = [r for r in d['rows'] if r.get('id') == lr[1]]
    if not rows:
        return row('r:views', name, 'broken', 'в цифрах нет последнего вышедшего ролика (вышел %s)' % hm(lr[0], c.now), t, **base)
    if not any(isinstance(r.get('views'), (int, float)) for r in rows):
        return row('r:views', name, 'broken', 'у последнего ролика нет ни одной цифры просмотров', t, **base)
    miss = [r.get('platform') for r in rows if not isinstance(r.get('views'), (int, float))]
    return row('r:views', name, 'works', ('без цифры: %s' % ', '.join(PL.get(x, x) for x in miss)) if miss else '', t, **base)


PL = {'tiktok': 'TikTok', 'youtube': 'YouTube', 'instagram': 'Instagram', 'facebook': 'Facebook', 'instagram+facebook': 'Instagram и Facebook'}


def r_comments(c, reg, tw):
    it = next((i for i in reg if i.get('id') == 'comments'), {})
    plats = list((it.get('watch', {}).get('subject_names') or {}).keys()) or ['tiktok', 'youtube', 'instagram', 'facebook']
    p = c.root / '_private' / 'runs' / 'comments-collect.log'
    import tech_watch as TW
    sl = TW.stamp_lines(TW.tail(p), 'hms', mtime(p))
    base = dict(proof='в одном заходе сбора у каждой площадки «прочитано N»', every='по расписанию, %d раз в сутки' % len(it.get('times') or []) if it.get('times') else 'по расписанию')
    name = 'Комментарии прочитаны со всех площадок'
    runs, cur = [], None
    for t, l in sl:
        m = re.match(r'\S+ (\w+): (прочитано|ОШИБКА)', l)
        if m:
            if cur is None or m[1] in cur['seen']:
                cur = {'seen': {}, 't': t}; runs.append(cur)
            cur['seen'][m[1]] = m[2]; cur['t'] = t or cur['t']
        elif l.startswith('по площадкам:') and cur is not None:
            cur['closed'] = True; cur = None
    full = [r for r in runs if all(r['seen'].get(x) == 'прочитано' for x in plats)]
    last = full[-1]['t'] if full else None
    if not runs:
        return row('r:comments', name, 'unknown', 'в журнале сбора нет заходов', None, **base)
    closed = [r for r in runs if r.get('closed')]
    lr = closed[-1] if closed else runs[-1]
    notread = [PL.get(x, x) for x in plats if lr['seen'].get(x) != 'прочитано']
    if notread:
        return row('r:comments', name, 'broken', 'не прочитаны: %s (заход %s)' % (', '.join(notread), hm(lr['t'], c.now)), last, **base)
    tws = next((i for i in tw if i['id'] == 'comments'), None)
    if tws and tws['state'] == 'broken':
        return row('r:comments', name, 'broken', first_why(tws), last, **base)
    if tws and tws['state'] in ('late', 'nodata'):
        return row('r:comments', name, 'unknown', first_why(tws), last, **base)
    return row('r:comments', name, 'works', '', last, **base)


def r_replies(c, reg, tw):
    cd = c.root / '_private' / 'comments'
    stamps = []
    for f, ok in (('replies-log.md', None), ('likes-log.md', r'\|\s*(LIKED|SENT)\b')):
        for l in rd(cd / f).splitlines()[-400:]:
            m = re.match(r'- (\d{4}-\d\d-\d\dT[\d:.]+Z?)', l)
            if m and (ok is None or re.search(ok, l)):
                t = iso_local(m[1])
                if t: stamps.append(t)
    last = max(stamps) if stamps else None
    import tech_watch as TW
    q = 0; qt = None
    for it in reg:
        for qp in it.get('queues', []) if it.get('kind') != 'runner' else []:
            r = TW.queue_age(c, qp)
            if r: q += r[0]; qt = min(filter(None, [qt, r[1]])) if qt else r[1]
    base = dict(proof='запись об отправленном ответе или лайке в журналах ответов, очереди пустеют', every='каждые 30 минут, когда в очереди есть одобренное')
    name = 'Ответы и лайки уходят'
    bad = [i for i in tw if i['id'] in ('replies', 'queue_ответов', 'queue_лайков') and i['state'] == 'broken']
    if bad:
        return row('r:replies', name, 'broken', first_why(bad[0]), last, **base)
    if q:
        return row('r:replies', name, 'works', 'в очереди %d' % q, last, **base)
    if not last:
        return row('r:replies', name, 'unknown', 'в журналах ответов нет ни одной записи', None, **base)
    return row('r:replies', name, 'idle', 'очереди пусты — нечего отправлять', last, **base)


def r_digest(c, reg):
    hh = reg_time(reg, 'digest', '10:15')
    f = c.root / 'report' / 'digest' / (c.now.date().isoformat() + '.md')
    base = dict(proof='файл сводки за сегодня', every='каждый день в %s' % hh)
    name = 'Утренняя сводка вышла'
    if f.exists(): return row('r:digest', name, 'works', '', mtime(f), **base)
    files = sorted((c.root / 'report' / 'digest').glob('20*.md')) if (c.root / 'report' / 'digest').is_dir() else []
    last = mtime(files[-1]) if files else None
    due = dt.datetime.combine(c.now.date(), dt.time(int(hh[:2]), int(hh[3:]))) + dt.timedelta(minutes=40)
    if c.now < due:
        return row('r:digest', name, 'works' if last and c.now - last <= dt.timedelta(hours=26) else 'unknown', 'сегодняшняя ещё не должна была выйти', last, **base)
    return row('r:digest', name, 'broken', 'сегодняшней сводки нет', last, **base)


def r_google_jobs(c, reg):
    jobs = (jload(c.root / '_private' / 'google-jobs.json', {}) or {}).get('jobs', [])
    base = dict(proof='задания Google доходят до «готово», в ожидании не застревают', every='вместе с насосом и вычиткой')
    name = 'Задания Google доходят до конца'
    if not jobs: return row('r:google_jobs', name, 'unknown', 'журнала заданий нет', None, **base)
    fin = sorted([(iso_local(j.get('finishedAt')), j.get('status')) for j in jobs if j.get('finishedAt') and j.get('status') in ('done', 'failed', 'collected')],
                 key=lambda x: x[0] or dt.datetime.min)
    last_ok = max([t for t, s in fin if s in ('done', 'collected') and t] or [None], key=lambda x: x or dt.datetime.min)
    stuck = []
    for j in jobs:
        if j.get('status') != 'waiting': continue
        r = iso_local(j.get('readyAt')) or iso_local(j.get('submittedAt'))
        if r and c.now - r > dt.timedelta(minutes=JOB_STUCK_MIN): stuck.append(r)
    if stuck:
        return row('r:google_jobs', name, 'broken', 'задание ждёт ответа с %s' % hm(min(stuck), c.now), last_ok, **base)
    tail3 = [s for t, s in fin[-3:]]
    if len(tail3) == 3 and all(s == 'failed' for s in tail3):
        return row('r:google_jobs', name, 'broken', 'три последних задания не прошли (последнее %s)' % hm(fin[-1][0], c.now), last_ok, **base)
    waiting = google_waiting(c)
    if waiting: return row('r:google_jobs', name, 'works', 'в ожидании %d' % waiting, last_ok, **base)
    return row('r:google_jobs', name, 'idle', 'новых заданий нет', last_ok, **base)


def results(c, reg, tw):
    out = []
    for f in (lambda: r_pub_meta(c, reg), lambda: r_pub_social(c, reg), lambda: r_views(c, reg), lambda: r_comments(c, reg, tw),
              lambda: r_replies(c, reg, tw), lambda: r_digest(c, reg), lambda: r_google_jobs(c, reg)):
        try: out.append(f())
        except Exception as e: out.append(row('r:err%d' % len(out), 'Проверка результата', 'unknown', 'сторож не смог прочитать (%s)' % type(e).__name__))
    return out


# ---------------------------------------------------------------- автоматизации реестра
EXTRA_SHOWN = re.compile(r'^(comments_wait|board_\d+)$')   # тревоги дел сторожа; очереди ответов — внутри строки «Ответы и лайки уходят»


def automations(c, tw, res, exs):
    """Строки реестра на экране (board != false) и тревоги дел, в четырёх состояниях. «Нет данных» у строки, чью правду знает
    строка-результат (watch.result: "r:…") или канал исполнителя (watch.result: "channel:…"), заменяется их состоянием; иначе — «не знаю»."""
    by_res = {r['id']: r for r in res}
    by_ch = {}
    for r in exs: by_ch.setdefault('channel:%s' % r.get('channel'), r)
    out = []
    for it in tw:
        if not it.get('board', True) and not EXTRA_SHOWN.match(str(it.get('id'))): continue
        st = FROM_TW.get(it['state'], 'unknown')
        why = first_why(it) if st != 'works' else ''
        ref = it.get('result')
        r = by_res.get(ref) or by_ch.get(ref) if ref else None
        if r and it['state'] in ('nodata',):
            st, why = r['state'], ('по результату: ' + r['why']) if r['why'] else 'по результату'
            last = r['last']
        else:
            last = it.get('last') or it.get('since')        # у тревог дел своего «последнего раза» нет — показываем, с какого времени
        if st == 'unknown' and not why:
            why = 'нет журнала — проверить нечем' if it['state'] == 'nodata' else 'опаздывает'
        out.append(row('t:' + str(it['id']), it['name'], st, why, last))
    return out


# ---------------------------------------------------------------- целиком
def build(c, tw_status, reg, mac_free_gb=None):
    tw = tw_status.get('items', [])
    for it in tw:
        it.setdefault('result', next((i.get('watch', {}).get('result') for i in reg if i.get('id') == it.get('id')), None))
    exs = executors(c, tw)
    res = results(c, reg, tw)
    auto = automations(c, tw, res, exs)
    allr = exs + res + auto
    cnt = {s: sum(1 for r in allr if r['state'] == s) for s in STATES}
    if cnt['broken']: v = {'state': 'broken', 'text': 'сломано %d' % cnt['broken']}
    elif cnt['unknown']: v = {'state': 'unknown', 'text': 'не знаю %d' % cnt['unknown']}
    else: v = {'state': 'works', 'text': 'всё живо'}
    v.update(cnt)
    alerts = ['%s: %s' % (r['name'], r['why'] or r['word']) for s in ('broken', 'unknown') for r in allr if r['state'] == s]
    return {'checked': at(c.now), 'stale_min': STALE_MIN, 'verdict': v, 'mac_free_gb': mac_free_gb, 'top': duty_top(c),
            'executors': exs, 'results': res, 'automations': auto, 'alerts': alerts, 'end': 'ok'}


DUTY_FRESH_MIN = 30       # duty.json старше — его верхним строкам не верим (молчание дежурного видно строкой «Дежурный» реестра)


def duty_top(c):
    """Верхние строки страницы от дежурного (tools/duty.py → _private/duty.json): что Нареку нужно знать и что готово и не забрано."""
    d = jload(c.root / '_private' / 'duty.json', {}) or {}
    t = iso_local(d.get('checked')) if d.get('checked') else None
    if not t or not dt.timedelta(minutes=-5) <= c.now - t <= dt.timedelta(minutes=DUTY_FRESH_MIN): return []
    return [str(x) for x in (d.get('top') or []) if str(x).strip()][:4]


def alerts_md(s):
    head = '# Техработник — %s\n\n**%s**\n\n' % (s['checked'][:16], s['verdict']['text'])
    if not s['alerts']: return head + 'Сломанного и непонятного нет.\n'
    return head + ''.join('- %s\n' % a for a in s['alerts'])


def phone_text(s):
    """СОСТОЯНИЕ.txt для Google Диска: время сверху, простые слова, не больше 20 строк."""
    t = dt.datetime.fromisoformat(s['checked'])
    v = s['verdict']
    L = ['Музей — состояние на %s (%d %s)' % (t.strftime('%H:%M'), t.day, MONTHS[t.month - 1]),
         'Если время старше 20 минут — этим данным не верь.',
         'ИТОГ: %s%s · без дела %d · работает %d' % ('ВСЁ ЖИВО' if v['state'] == 'works' else 'сломано %d · не знаю %d' % (v['broken'], v['unknown']),
                                                     '', v['idle'], v['works'])]
    top = [str(x) for x in (s.get('top') or [])][:4]
    if top: L += ['ВАЖНО:'] + ['- ' + x for x in top]
    allr =s['executors'] + s['results'] + s['automations']
    groups = [('СЛОМАНО', 'broken'), ('НЕ ЗНАЮ', 'unknown'), ('БЕЗ ДЕЛА', 'idle'), ('РАБОТАЕТ', 'works')]
    body = []
    for title, st in groups:
        rs = [r for r in allr if r['state'] == st]
        if st == 'works': rs = [r for r in rs if r['id'].startswith('a:')]   # из «работает» — только исполнители: место дорогое
        if not rs: continue
        body.append(title + ':')
        for r in rs:
            extra = r.get('doing') if st == 'works' else r['why']
            body.append('- %s%s' % (r['name'], (' — ' + extra) if extra else ''))
    lim = ['- %s — %s%s' % (r['name'], (r['why'] + ' · ') if r['word'] == 'ждёт лимит' else '', r['limit']) for r in s['executors'] if r.get('limit')]    # одна строка на исполнителя
    if lim: lim = ['ЛИМИТЫ:'] + lim
    room = TXT_LINES - len(L) - len(lim)
    if len(body) > room:
        body = body[:room - 1] + ['… и ещё %d строк — на странице «Музей сегодня»' % (len(body) - room + 1)]
    return '\n'.join(L + body + lim) + '\n'
