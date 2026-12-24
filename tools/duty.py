#!/usr/bin/env python3
"""Дежурный: один сторож, который сам замечает поломку, сам чинит и сам передаёт дальше, если не вышло. Без ИИ, каждые 5 минут
(launchd am.chka.duty, лог _private/runs/duty.log).

Состояние НЕ считает заново: правду о строках пишет техработник (tools/tech_watch.py → _private/status.json). Дежурный только
действует по ней и сверяет то, чего техработник не видит:
  · результат каждой записи реестра content/automations.json (поле proof: что считается результатом и его предельный возраст);
  · реестр против жизни: все ~/Library/LaunchAgents/am.chka.*.plist и скрипты, которые они зовут (и что зовут их .sh) —
    есть в жизни и нет в реестре, или наоборот, — случай;
  · сторож сторожа: свежесть status.json (техработник), процесс раннера, ответ помощника на «ping», рабочий Chrome 9222;
  · цепочка без людей: строка «ДАЛЬШЕ: <имя>.task» в задаче «C» → после зелёного конца заготовка из _private/queue-hold/ уходит
    в очередь; конец не зелёный — случай;
  · готовое и не забранное (_private/gotovo.json, список — из tools/gotovo.py; «забрано» = советник отметил его gotovo.py --ack).

На каждую поломку один случай в _private/incidents.json (что сломано, с какого времени, что пробовали, чем кончилось). Лестница:
  а) лечение из реестра (heal — команды помощника из белого списка SAFE_HEAL), не больше 2 попыток, между ними 10 минут;
  б) не помогло — одна задача «C» _private/queue/000-pochinka-<id>.task (opus) с хвостом лога и признаком «починено = …»;
     на случай одна задача, в сутки не больше 4;
  в) и это не помогло за 2 часа, или нужен человек (капча, вход, деньги) — строка простыми словами для Нарека: вверху страницы
     «Музей сегодня» (через status.json → top), в ~/chka-helper/gdrive-1/СОСТОЯНИЕ.txt и в начало _private/narek.md.
Случай закрывается, только когда виден РЕЗУЛЬТАТ из proof, а не «скрипт запустился».
heal никогда не публикует, не выкладывает сайт, не удаляет и не трогает деньги: только SAFE_HEAL (тест tools/test_duty.py).

  python3 tools/duty.py                 # один обход (так зовёт launchd)
  python3 tools/duty.py --dry-run       # показать все автоматизации, возраст результата против срока и что сделал бы; ничего не пишет
  python3 tools/duty.py --radar         # воскресенье: положить задачу «Радар новинок» (заготовка _private/queue-hold/radar-weekly.task)
  python3 tools/duty.py --root DIR --home DIR --tmp DIR --now "2026-12-24 18:00"   # на копиях (тесты)
"""
import os, re, sys, json, glob, socket, argparse, plistlib, datetime as dt
import urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_truth as S

ROOT = Path(__file__).resolve().parents[1]
REG = 'content/automations.json'

# Белый список лечения. Только команды помощника (~/chka-helper/helper.sh), которые перезапускают сбор, сторожей, раннер или Chrome.
# Ничего, что публикует (replies, metadue, social, publish, live, beta, git-push), удаляет (clean*, rm-*, optimize, cleanup),
# ставит службы (launchd-install), тратит деньги/лимиты голосов (vo, sfx) или трогает аккаунты (agy-*, login-*).
SAFE_HEAL = frozenset({
    'run-comments', 'run-stats', 'run-digest', 'run-geminipump', 'run-hypolish', 'run-idleboard', 'run-techwatch',
    'run-boardwatch', 'run-speedcheck', 'run-chrome-guard', 'run-duty', 'run-sales', 'run-radar',
    'restart-runner', 'fast-lane', 'agent-chrome', 'ping', 'board',
})
FORBIDDEN_RE = re.compile(r'publish|live|push|beta|social|meta|repl|like|clean|rm|delete|launchd|install|sfx|vo\b|^vo|agy|optimi[sz]e|'
                          r'backup|login|siri|tune|commons|drive|build|stanok|money|pay|polar|restart-chrome|caches', re.I)
HEAL_MAX = 2                 # попыток лечения на случай
HEAL_WAIT_MIN = 10           # между попытками — время на результат
TASK_WAIT_H = 2              # задача «C» не помогла за столько — к Нареку
TASKS_PER_DAY = 4
READY_WAIT_MIN = 15          # готовое лежит незабранным дольше — верхняя строка страницы
STATUS_STALE_MIN = S.STALE_MIN
PING_AFTER_MIN = 30          # журнал помощника молчит дольше — спросить «ping»
PING_WAIT_MIN = 10           # ответа нет столько — помощник не отвечает
CLOSED_KEEP_D = 7
TAIL_LINES = 40
HUMAN_RE = re.compile(r'капч|captcha|подтвердить, что это человек|google\.com/sorry|войти|вход в аккаунт|разлогин|логин|парол|'
                      r'оплат|деньг|подписк|карт[аыу] ', re.I)
CHAIN_RE = re.compile(r'^ДАЛЬШЕ:\s*([\w.-]+\.task)\s*$', re.M)
LIVE_PLIST_GLOB = 'am.chka.*.plist'
SCRIPT_RE = re.compile(r'(?:~/|/Users/[^/\s]+/)?(?:chka\.am/)?((?:tools|_private)/[\w./-]+?\.(?:py|mjs|sh|js)|chka-helper/[\w./-]+?\.(?:py|mjs|sh|js))\b')
COMMAND_DRIVEN = {'chka-helper/helper.sh'}   # помощник зовёт скрипты по поручению, не по расписанию — его case не разбираем
WHO = {'run': 'советник', 'gemini': 'советник', 'mp4': 'советник (показ Нареку)', 'result': 'советник', 'nemo': 'советник',
       'board': 'советник', 'install': 'советник (поставить: inbox/launchd-install)'}
CH_ITEM = {'runner': 'runner_c', 'pump': 'geminipump', 'nemo': 'nemo'}
SELF_ID = 'duty'
NO_HEAL_KEY = re.compile(r'^(reg|script|chain|sig):')
SIG_DIR = 'duty-signals'      # 24.12: случаи файлом от раннера и «G» (tools/pick_worker.py signal set|clear): живёт файл — живёт поломка   # «нет в реестре», «не установлено», цепочка: перезапуск не поможет — сразу дальше по лестнице


# ---------------------------------------------------------------- мелочи
def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


def mtime(p):
    try: return dt.datetime.fromtimestamp(Path(p).stat().st_mtime).replace(microsecond=0)
    except Exception: return None


def at(t): return t.isoformat(sep=' ', timespec='seconds') if t else None


def parse(s):
    try: return dt.datetime.fromisoformat(str(s)[:19]) if s else None
    except Exception: return None


def hm(t, now): return S.hm(t, now) if t else 'нет данных'


def write_atomic(p, text):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name('.' + p.name + '.%d.tmp' % os.getpid())
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def slug(s):
    t = re.sub(r'[^a-z0-9]+', '-', str(s).lower().replace('am.chka.', '')).strip('-')
    return t[:40] or 'x'


def sanitize(line):
    """Хвост лога для задачи: без почт, длинных ключей и токенов."""
    line = re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+', '<почта>', line)
    line = re.sub(r'\b(?:sk|pk|ghp|gho|xox[abp]|AIza)[\w-]{10,}', '<ключ>', line)
    line = re.sub(r'[A-Za-z0-9_\-]{40,}', '<…>', line)
    return line[:300]


class Ctx:
    def __init__(self, root=ROOT, home=None, tmp='/tmp', now=None, dry=False, port_check=None, la_dir=None):
        self.root = Path(root); self.home = Path(home) if home else Path.home(); self.tmp = Path(tmp)
        self.now = now or dt.datetime.now().replace(microsecond=0)
        self.dry = dry
        self.port_check = port_check or chrome_answers
        self.la_dir = Path(la_dir) if la_dir else self.home / 'Library' / 'LaunchAgents'
        self.actions = []          # что сделано (или сделал бы) за обход — для лога и --dry-run

    def path(self, s):
        if not s: return None
        s = s.replace('{today}', self.now.date().isoformat())
        if s.startswith('~/'): return self.home / s[2:]
        if s.startswith('{tmp}/'): return self.tmp / s[6:]
        if s.startswith('/'): return Path(s)
        return self.root / s

    @property
    def priv(self): return self.root / '_private'

    @property
    def inbox(self): return self.home / 'chka-helper' / 'inbox'


def chrome_answers(port=9222, timeout=3):
    """Рабочий Chrome отвечает: порт открыт и /json/version отдаёт ответ (зависший Chrome держит порт, но молчит)."""
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=timeout): pass
        with urllib.request.urlopen('http://127.0.0.1:%d/json/version' % port, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


# ---------------------------------------------------------------- реестр
def load_registry(c):
    p = c.root / REG
    return (jload(p if p.exists() else ROOT / REG, {}) or {}).get('items', [])


def validate_registry(items):
    """Ошибки реестра: у каждой записи имя простыми словами, доказательство результата с предельным возрастом, heal из белого списка."""
    errs = []
    for it in items:
        i = it.get('id', '?')
        if not str(it.get('name', '')).strip(): errs.append('%s: нет имени' % i)
        p = it.get('proof')
        if not isinstance(p, dict) or not str(p.get('what', '')).strip(): errs.append('%s: нет proof.what (что считается результатом)' % i)
        elif not p.get('on_demand') and not isinstance(p.get('max_age_h'), (int, float)): errs.append('%s: нет proof.max_age_h (предельный возраст)' % i)
        elif not (p.get('row') or p.get('file') or p.get('port') or p.get('on_demand')): errs.append('%s: proof не говорит, где смотреть' % i)
        h = it.get('heal')
        if not isinstance(h, list): errs.append('%s: нет heal (список, можно пустой)' % i)
        else:
            for cmd in h:
                if cmd not in SAFE_HEAL: errs.append('%s: heal «%s» не из белого списка' % (i, cmd))
    return errs


# ---------------------------------------------------------------- доказательство результата
def status_rows(status):
    rows = {}
    for g in ('executors', 'results', 'automations'):
        for r in (status or {}).get(g) or []:
            rows[r.get('id')] = r
            if r.get('channel'): rows.setdefault('channel:%s' % r['channel'], r)
    return rows


def newest(c, pat):
    p = c.path(pat)
    if not p: return None
    fs = [Path(x) for x in glob.glob(str(p))] if any(ch in str(p) for ch in '*?[') else ([p] if p.exists() else [])
    fs = [f for f in fs if f.is_file()]
    return max(fs, key=lambda f: f.stat().st_mtime) if fs else None


def proof_eval(c, it, rows):
    """→ (ok: True/False/None, last: datetime|None, evidence: str). None — «не знаю» (данных нет), False — результата нет или он старше срока."""
    p = it.get('proof') or {}
    oks, last, ev = [], None, []
    if p.get('row'):
        r = rows.get(p['row'])
        if not r: oks.append(None); ev.append('строки «%s» в status.json нет' % p['row'])
        else:
            st = r.get('state'); rl = parse(r.get('last'))
            oks.append(False if st == 'broken' else (None if st == 'unknown' else True))
            ev.append('%s: %s%s' % (r.get('name'), S.WORD.get(st, st), (' — ' + r['why']) if r.get('why') else ''))
            if rl: last = rl
    if p.get('file'):
        f = newest(c, p['file'])
        if not f: oks.append(False); ev.append('файла результата нет')
        else:
            ft = mtime(f); last = ft                    # есть файл-результат — возраст по нему (строка может быть свежей, а цифры старыми)
            if p.get('contains') and p['contains'] not in f.read_text(encoding='utf-8', errors='replace'):
                oks.append(False); ev.append('в %s нет «%s»' % (f.name, p['contains']))
            else: oks.append(True); ev.append('файл %s' % hm(ft, c.now))
    if p.get('port'):
        a = c.port_check(int(p['port']))
        oks.append(bool(a)); ev.append('порт %s %s' % (p['port'], 'отвечает' if a else 'не отвечает'))
    if not p.get('on_demand') and isinstance(p.get('max_age_h'), (int, float)):
        if last and c.now - last > dt.timedelta(hours=p['max_age_h']):
            oks.append(False); ev.append('результат старше срока %g ч' % p['max_age_h'])
        elif not last and not p.get('file'):
            oks.append(None)
    ok = False if False in oks else (None if None in oks or not oks else True)
    return ok, last, '; '.join(ev)


# ---------------------------------------------------------------- реестр против жизни
def plist_info(p):
    try: d = plistlib.load(open(p, 'rb'))
    except Exception: return None
    return {'label': d.get('Label') or Path(p).stem, 'args': ' '.join(map(str, d.get('ProgramArguments') or []))}


def scripts_in(text):
    return {m.group(1) for m in SCRIPT_RE.finditer(text or '')}


def script_path(c, s):
    return c.home / s if s.startswith('chka-helper/') else c.root / s


def covered_scripts(items):
    cov = set()
    for it in items:
        cov |= scripts_in(it.get('script', '')) | scripts_in(' '.join(it.get('calls') or []))
        for s in it.get('calls') or []:
            if s.startswith('~/'): cov.add(s[2:])
        if str(it.get('script', '')).startswith('~/'): cov.add(it['script'][2:].split()[0])
    return cov


def life_check(c, items):
    """[(key, item_id|None, what, kind)]: plist без записи, запись без plist, скрипт по расписанию без записи. kind: 'problem' | 'install'."""
    out = []
    life = {}
    for p in sorted(c.la_dir.glob(LIVE_PLIST_GLOB)) if c.la_dir.is_dir() else []:
        i = plist_info(p)
        if i: life[i['label']] = i
    reg = {it['label']: it for it in items if str(it.get('label', '')).startswith('am.chka.')}
    for lb in sorted(set(life) - set(reg)):
        out.append(('reg:' + lb, None, 'на Маке есть задание по расписанию %s, а в реестре его нет — никто не знает, что оно делает и работает ли' % lb, 'problem'))
    for lb in sorted(set(reg) - set(life)):
        it = reg[lb]
        if not c.la_dir.is_dir(): break
        pend = c.root / 'report' / 'launchd' / (lb + '.plist')
        if pend.exists():
            out.append(('install:' + lb, it['id'], '«%s» готово, но не поставлено на Мак: report/launchd/%s.plist' % (it['name'], lb), 'install'))
        else:
            out.append(('reg:' + lb, it['id'], '«%s» есть в реестре, а на Маке задания %s нет — оно не запускается' % (it['name'], lb), 'problem'))
    cov = covered_scripts(items)
    seen = set()
    for lb, i in life.items():
        direct = scripts_in(i['args'])
        todo = list(direct)
        for s in direct:
            if s.endswith('.sh') and s not in COMMAND_DRIVEN:
                try: todo += sorted(scripts_in(script_path(c, s).read_text(encoding='utf-8', errors='replace')))
                except Exception: pass
        for s in todo:
            if s in seen or s in COMMAND_DRIVEN: continue
            seen.add(s)
            if s not in cov:
                out.append(('script:' + s, None, 'скрипт %s запускается по расписанию (%s), а в реестре его нет' % (s, lb), 'problem'))
    return out


# ---------------------------------------------------------------- цепочка «ДАЛЬШЕ»
def run_end(log_text):
    e = re.findall(r'^END (\S+ \S+) code=(\S+)', log_text, re.M)
    return e[-1] if e else None


def green(log_text):
    """Зелёный конец захода: последний END с code=0, без лимита, и «ИТОГ: ЗЕЛЁНЫЙ» или в AGENT REPORT «BROKEN / ERRORS» = none."""
    e = run_end(log_text)
    if not e or e[1] != '0': return False
    if re.search(r'hit your .*limit|usage limit|rate limit|limit reached', log_text, re.I): return False
    if 'ИТОГ: ЗЕЛЁНЫЙ' in log_text: return True
    i = log_text.rfind('AGENT REPORT')
    if i < 0: return False
    m = re.search(r'^BROKEN[^\n]*\n(.*?)(?=^[A-Z][A-Z /\'’]+[:|]|^END|^```|\Z)', log_text[i:], re.S | re.M)
    if not m: return False
    body = ' '.join(m.group(1).split()).strip('- ').lower()
    return body in ('', 'none', 'нет')


def chain_check(c, state):
    """Задачи с «ДАЛЬШЕ: x.task» в _private/runs: [(key, what, problem?)], и переносит заготовки (если не dry)."""
    out = []
    done = state.setdefault('chain_done', {})
    for t in sorted((c.priv / 'runs').glob('*.task')):
        if c.now - (mtime(t) or c.now) > dt.timedelta(days=3): continue
        m = CHAIN_RE.search(t.read_text(encoding='utf-8', errors='replace'))
        if not m: continue
        nxt = m.group(1); n = t.stem
        lt = (c.priv / 'runs' / (n + '.log'))
        txt = lt.read_text(encoding='utf-8', errors='replace') if lt.exists() else ''
        e = run_end(txt)
        if not e: continue                      # заход ещё идёт
        tag = '%s|%s' % (n, e[0])
        hold, q = c.priv / 'queue-hold' / nxt, c.priv / 'queue' / nxt
        if done.get(n) == e[0]: continue
        if green(txt):
            if q.exists(): done[n] = e[0]; continue
            if not hold.exists():
                out.append(('chain:' + n, 'заход «%s» кончился зелёным, но заготовки %s в queue-hold нет — цепочка встала' % (n, nxt), True)); continue
            c.actions.append('цепочка: %s зелёный → %s в очередь' % (n, nxt))
            if not c.dry:
                os.replace(hold, q); done[n] = e[0]
        else:
            if q.exists() or not hold.exists(): continue      # следующий уже положили руками — цепочку не держим
            out.append(('chain:' + n, 'заход «%s» кончился не зелёным (код %s) — следующий шаг %s не положен' % (n, e[1], nxt), True))
    return out


# ---------------------------------------------------------------- сторож сторожа
def watchers(c, status, state):
    """[(key, item_id, what)]: техработник молчит, раннер не жив, помощник не отвечает, Chrome 9222 не отвечает."""
    out = []
    chk = parse((status or {}).get('checked'))
    if not chk or c.now - chk > dt.timedelta(minutes=STATUS_STALE_MIN):
        out.append(('techwatch', 'techwatch', 'Техработник молчит: его данные %s' % ('от ' + hm(chk, c.now) if chk else 'не читаются')))
    rp = c.priv / 'runs' / '.runner.pid'
    if rp.exists() and not S.pid_alive(rp) and not (c.priv / 'runs' / 'live.lock').exists():
        out.append(('runner_c', 'runner_c', 'Раннер «C» не запущен: процесса основной дорожки нет'))
    hl = c.home / 'chka-helper' / 'helper.log'
    if hl.exists():
        lm = mtime(hl); ping = state.get('ping')
        if ping:
            pt = parse(ping)
            if lm and pt and lm >= pt - dt.timedelta(seconds=5): state.pop('ping', None)
            elif pt and c.now - pt > dt.timedelta(minutes=PING_WAIT_MIN):
                out.append(('helper', 'helper', 'Помощник на Маке не отвечает: на «ping» в %s ответа нет' % pt.strftime('%H:%M')))
        elif lm and c.now - lm > dt.timedelta(minutes=PING_AFTER_MIN):
            c.actions.append('помощник молчит с %s — ping' % lm.strftime('%H:%M'))
            if not c.dry:
                c.inbox.mkdir(parents=True, exist_ok=True); (c.inbox / 'ping').touch(); state['ping'] = at(c.now)
    if not c.port_check(9222):
        out.append(('chromeguard', 'chromeguard', 'Рабочий Chrome (порт 9222) не отвечает — сбор комментариев, цифры и Gemini без него стоят'))
    return out


def helper_runs(c):
    """Поручения помощника по журналу: [(время, команда, код|None)] — код из строки «  …код=N» под строкой поручения."""
    out = []
    import tech_watch as TW
    for l in TW.tail(c.home / 'chka-helper' / 'helper.log', 200000):
        m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (\S+)\s*$', l)
        if m: out.append([dt.datetime.fromisoformat(m[1]), m[2], None]); continue
        if re.match(r'\s+G ', l): continue      # 24.12: «G» идёт в фоне (_private/g-run.sh) — его «код=» не про строку выше; его падение — сигнал g-run
        m = re.search(r'код=(\d+)', l)
        if m and out and out[-1][2] is None: out[-1][2] = int(m[1])
    return out


def helper_failed(c):
    """Последнее упавшее поручение помощника: (команда, время) или None."""
    bad = [(cmd, t) for t, cmd, code in helper_runs(c) if code not in (None, 0)]
    return bad[-1] if bad else None


def helper_cmd_ok_after(c, cmd, since):
    return any(t >= since and k == cmd and code == 0 for t, k, code in helper_runs(c))


# ---------------------------------------------------------------- готовое
def gotovo_update(c, installs):
    import gotovo as G
    p = c.priv / 'gotovo.json'
    g = jload(p, {}) or {}
    items = g.get('items') or {}
    seen = G.state(c.root)
    ts = c.now.timestamp()
    cur = [x for x in G.scan(c.root, ts) if x['kind'] != 'error']
    cur += [{'key': k, 'stamp': 1, 'line': w, 'kind': 'install', 'where': 'report/launchd/', 't': None} for k, w in installs]
    for x in cur:
        e = items.get(x['key'])
        if e and e.get('stamp') == x['stamp']: rec = e
        else:
            first = dt.datetime.fromtimestamp(x['t']).replace(microsecond=0) if x.get('t') else c.now
            rec = {'what': x['line'].split('\n')[0], 'at': at(min(first, c.now)), 'where': x['where'], 'who': WHO.get(x['kind'], 'советник'),
                   'kind': x['kind'], 'stamp': x['stamp'], 'taken': False, 'taken_at': None}
        taken = seen is None or (seen or {}).get(x['key']) == x['stamp']
        if x['kind'] == 'install': taken = False
        if taken and not rec['taken']: rec['taken'], rec['taken_at'] = True, at(c.now)
        items[x['key']] = rec
    keys = {x['key'] for x in cur}
    for k in list(items):
        if k not in keys:
            if k.startswith('install:') or c.now - (parse(items[k].get('at')) or c.now) > dt.timedelta(days=3): items.pop(k)
    wait = sorted([v for v in items.values() if not v['taken'] and c.now - (parse(v['at']) or c.now) > dt.timedelta(minutes=READY_WAIT_MIN)],
                  key=lambda v: v['at'])
    g = {'checked': at(c.now), 'items': items, 'waiting': len(wait)}
    if not c.dry: write_atomic(p, json.dumps(g, ensure_ascii=False, indent=1))
    line = None
    if wait:
        o = wait[0]
        what = re.sub(r'\s+', ' ', o['what']).strip()
        line = 'Готово и не забрано: %d — самое старое «%s» с %s (забирает %s)' % (
            len(wait), what if len(what) <= 80 else what[:79] + '…', hm(parse(o['at']), c.now), o['who'])
    return g, line


# ---------------------------------------------------------------- случаи
# Тревоги дел техработника, у которых нет своей записи реестра: как лечить и что считается результатом.
PSEUDO = [
    {'id': 'comments_wait', 'name': 'Комментарии ждут ответа', 'heal': ['run-comments'], 'log': '_private/runs/comments-collect.log',
     'proof': {'what': 'у каждого комментария есть решение — ответ, лайк или «игнор» (строка «Комментарии ждут» на странице пропала)', 'on_demand': True}},
]
EXTRA_ITEM = {'comments_wait': 'comments_wait', 'queue_ответов': 'replies', 'queue_лайков': 'replies'}


def item_by(items):
    return {it['id']: it for it in list(items) + PSEUDO}


def problems(c, items, status):
    """Все поломки этого обхода: {key: {'item','what','since','human','kind'}} + список ожидающих установки."""
    rows = status_rows(status)
    byid = item_by(items)
    res, installs = {}, []
    def add(key, item_id, what, since=None, kind='problem'):
        r = res.setdefault(key, {'item': item_id, 'what': [], 'since': since, 'kind': kind})
        if what not in r['what']: r['what'].append(what)
        if since and (not r['since'] or since < r['since']): r['since'] = since
    pending = set()
    for key, iid, what, kind in life_check(c, items):
        if kind == 'install': installs.append((key, what)); pending.add(iid)
        else: add(key, iid, what)
    # строки техработника «сломано»
    for r in (status or {}).get('automations') or []:
        if r.get('state') != 'broken': continue
        rid = str(r['id'])[2:]
        if rid.startswith('board_'): continue            # тревоги доски — дело советника (карточки), не поломка автоматизации
        iid = EXTRA_ITEM.get(rid, rid if rid in byid else None)
        if iid in pending: continue
        add(iid or r['id'], iid, '%s: %s' % (r['name'], r.get('why') or 'сломано'), r.get('last'))
    for r in (status or {}).get('results') or []:
        if r.get('state') != 'broken': continue
        iid = next((it['id'] for it in items if (it.get('proof') or {}).get('row') == r['id']), None)
        if iid in pending: continue
        add(iid or r['id'], iid, '%s: %s' % (r['name'], r.get('why') or 'сломано'), r.get('last'))
    for r in (status or {}).get('executors') or []:
        if r.get('state') != 'broken': continue
        iid = CH_ITEM.get(r.get('channel'))
        add(iid or r['id'], iid, '%s: %s' % (r['name'], r.get('why') or 'сломано'), r.get('last'))
    # результат каждой записи против срока
    for it in items:
        if it['id'] in pending or it['id'] == SELF_ID or not it.get('proof'): continue   # свою свежесть дежурный не судит — её смотрит техработник
        w = it.get('watch') or {}
        if w.get('off_file') and c.path(w['off_file']).exists(): continue
        ok, last, ev = proof_eval(c, it, rows)
        if ok is False:
            add(it['id'], it['id'], '%s: результата нет или он старше срока (%s)' % (it['name'], ev), at(last) if last else None)
    return res, installs


def signals(c):
    """[(key, {'what','since','no_task'})] из _private/duty-signals/*.json; битый файл — тоже случай (а не тишина)."""
    out = []
    d = c.priv / SIG_DIR
    for p in sorted(d.glob('*.json')) if d.is_dir() else []:
        s = jload(p)
        if not isinstance(s, dict) or not s.get('what'):
            s = {'what': 'сигнал %s не читается' % p.name, 'since': at(mtime(p))}
        out.append(('sig:' + p.stem, s))
    return out


def human_needed(texts):
    return bool(HUMAN_RE.search(' '.join(texts)))


def tasks_today(inc, day):
    return sum(1 for i in inc['cases'].values() if (i.get('task_at') or '')[:10] == day)


def heal_cmd(c, cmd):
    if cmd not in SAFE_HEAL:
        raise ValueError('heal «%s» не из белого списка' % cmd)
    c.actions.append('лечение: %s' % cmd)
    if not c.dry:
        c.inbox.mkdir(parents=True, exist_ok=True); (c.inbox / cmd).touch()


def log_tail(c, it):
    p = c.path((it or {}).get('log'))
    if not p or not p.exists() or p.suffix == '.json': return '', None
    import tech_watch as TW
    return '\n'.join(sanitize(l) for l in TW.tail(p)[-TAIL_LINES:]), (it or {}).get('log')


def task_text(c, case, it):
    p = (it or {}).get('proof') or {}
    tries = '; '.join('%s в %s' % (t.get('cmd') or t.get('step'), t['at'][11:16]) for t in case['tries'] if t.get('step') == 'heal') or 'ничего (лечения в реестре нет)'
    tail, lp = log_tail(c, it)
    name = (it or {}).get('name') or case['what'][0].split(':')[0]
    return '\n'.join([
        'opus',
        'ЗАДАЧА: починка «%s» (дежурный, случай %s). Сломано: %s' % (name, case['id'], ' / '.join(case['what'])),
        'ПОЧЕМУ C: найти причину поломки, которую не вылечил перезапуск, — это трудное (agents.json, rules).',
        'С какого времени: %s. Что уже пробовал дежурный: %s — не помогло.' % (case.get('since') or case['opened'], tries),
        'ПОЧИНЕНО = %s. Дежурный (tools/duty.py) закроет случай сам, когда увидит этот результат; «скрипт запустился» — не починено.'
        % (case.get('fix') or p.get('what') or 'строка «%s» на странице «Музей сегодня» больше не «сломано»' % name),
        'Запись реестра: content/automations.json, id «%s»; журнал: %s.' % ((it or {}).get('id', '—'), lp or 'нет'),
        'Правила: CLAUDE.md. Не публиковать, не выкладывать сайт, не удалять (только mv), проверки не ослаблять, ключи и токены не читать. '
        'Нужен человек (капча, вход в аккаунт, деньги) — не обходить, написать в NEEDS NAREK\'S DECISION. helper.sh не править: нужна новая команда — текст в отчёт.',
        'Хвост журнала (последние %d строк):' % TAIL_LINES, '```', tail or '(журнала нет)', '```',
        'В конце — только AGENT REPORT по CLAUDE.md §7.', ''])


def narek_line(c, case, it):
    name = (it or {}).get('name') or case['what'][0].split(':')[0]
    why = S.clean(re.sub(r'^[^:]+:\s*', '', case['what'][0]), 90)
    since = parse(case.get('since')) or parse(case['opened'])
    heals = sum(1 for t in case['tries'] if t.get('step') == 'heal')
    task = any(t.get('step') == 'task' and t.get('task') for t in case['tries'])
    if case.get('human'):
        return 'Нужен ты: «%s» — %s (с %s). Это может сделать только человек (капча, вход в аккаунт или деньги).' % (name, why, hm(since, c.now))
    did = ', '.join(filter(None, ['перезапускал %d раз' % heals if heals else '', 'задача «C»' if task else '']))
    return 'Сломано и само не чинится: «%s» — %s (с %s). Дежурный: %s — не помогло. Скажи советнику.' % (name, why, hm(since, c.now), did or 'лечить нечем')


def narek_md(c, line):
    p = c.priv / 'narek.md'
    old = p.read_text(encoding='utf-8') if p.exists() else ''
    write_atomic(p, 'ДЕЖУРНЫЙ %s: %s\n' % (c.now.strftime('%d.%m %H:%M'), line) + old)


def step(c, case, it, inc):
    """Одна ступень лестницы для открытого случая."""
    heal = [] if NO_HEAL_KEY.match(case['key']) else [h for h in ((it or {}).get('heal') or []) if h in SAFE_HEAL]
    if case.get('human') and case['stage'] != 'narek':
        case['stage'] = 'narek'
    if case['stage'] == 'heal':
        hs = [t for t in case['tries'] if t.get('step') == 'heal']
        last = parse(hs[-1]['at']) if hs else None
        wait_ok = not last or c.now - last >= dt.timedelta(minutes=HEAL_WAIT_MIN)
        if heal and len(hs) < HEAL_MAX and wait_ok:
            cmd = heal[len(hs) % len(heal)]
            heal_cmd(c, cmd); case['tries'].append({'at': at(c.now), 'step': 'heal', 'cmd': cmd})
            return
        if not heal or (len(hs) >= HEAL_MAX and wait_ok):
            case['stage'] = 'task'
    if case['stage'] == 'task' and not case.get('task'):
        day = c.now.date().isoformat()
        if tasks_today(inc, day) >= TASKS_PER_DAY:
            case['tries'].append({'at': at(c.now), 'step': 'task', 'task': None, 'note': 'лимит %d задач «C» в сутки' % TASKS_PER_DAY})
            case['stage'] = 'narek'
        else:
            name = '000-pochinka-%s' % case['id']
            case['task'], case['task_at'] = name, at(c.now)
            case['tries'].append({'at': at(c.now), 'step': 'task', 'task': name})
            c.actions.append('задача «C»: %s' % name)
            if not c.dry:
                q = c.priv / 'queue'; q.mkdir(parents=True, exist_ok=True)
                write_atomic(q / (name + '.task'), task_text(c, case, it))
    if case['stage'] == 'task' and case.get('task_at') and c.now - parse(case['task_at']) >= dt.timedelta(hours=TASK_WAIT_H):
        case['stage'] = 'narek'
    if case['stage'] == 'narek' and not case.get('narek_at'):
        case['narek'] = narek_line(c, case, it); case['narek_at'] = at(c.now)
        case['tries'].append({'at': at(c.now), 'step': 'narek'})
        c.actions.append('Нареку: %s' % case['narek'])
        if not c.dry: narek_md(c, case['narek'])


def close(c, case, it, rows):
    case['status'] = 'closed'; case['closed_at'] = at(c.now)
    ok, last, ev = proof_eval(c, it, rows) if it and it.get('proof') else (True, None, 'поломки больше не видно')
    case['closed_by'] = ((it or {}).get('proof') or {}).get('what', 'поломки больше не видно') + ' — ' + ev
    c.actions.append('закрыт %s: %s' % (case['id'], case['closed_by']))
    t = case.get('task')
    if t and not c.dry:
        q = c.priv / 'queue' / (t + '.task')
        if q.exists():                                    # задача ещё не начата, а результат уже есть — убрать из очереди (mv, не удалять)
            d = c.priv / 'queue-hold' / '_done'; d.mkdir(parents=True, exist_ok=True)
            os.replace(q, d / (t + '.task.not-needed'))


def run(c):
    items = load_registry(c)
    status = jload(c.priv / 'status.json')
    rows = status_rows(status)
    byid = item_by(items)
    st = jload(c.priv / 'duty-state.json', {}) or {}
    inc = jload(c.priv / 'incidents.json', {}) or {}
    inc.setdefault('cases', {})
    probs, installs = problems(c, items, status)
    for key, what in [(k, w) for k, _, w in watchers(c, status, st)] + [(k, w) for k, w, _ in chain_check(c, st)]:
        iid = key if key in byid else None
        probs.setdefault(key, {'item': iid, 'what': [], 'since': None, 'kind': 'problem'})
        if what not in probs[key]['what']: probs[key]['what'].append(what)
    for key, s in signals(c):
        probs.setdefault(key, {'item': None, 'what': [], 'since': s.get('since'), 'kind': 'problem', 'no_task': bool(s.get('no_task'))})
        if s['what'] not in probs[key]['what']: probs[key]['what'].append(s['what'])
    # упавшее поручение помощника: случай держится, пока именно оно не пройдёт с код=0 (другая удачная команда — не результат)
    open_by_key = {v['key']: v for v in inc['cases'].values() if v.get('status') == 'open'}
    hc = open_by_key.get('helper')
    if hc and hc.get('cmd') and not helper_cmd_ok_after(c, hc['cmd'], parse(hc['cmd_at'])):
        probs.setdefault('helper', {'item': 'helper', 'what': [], 'since': hc['cmd_at'], 'kind': 'problem'})
        w = 'поручение помощнику «%s» упало %s и с тех пор не прошло' % (hc['cmd'], hm(parse(hc['cmd_at']), c.now))
        if w not in probs['helper']['what']: probs['helper']['what'].append(w)
    # открыть новые, двинуть открытые
    for key, p in sorted(probs.items()):
        it = byid.get(p['item']) if p['item'] else None
        case = open_by_key.get(key)
        if not case:
            cid = '%s-%s' % (slug(key), c.now.strftime('%m%d-%H%M'))
            case = {'id': cid, 'key': key, 'item': p['item'], 'what': p['what'], 'since': p['since'] or at(c.now), 'opened': at(c.now),
                    'tries': [], 'stage': 'narek' if p.get('no_task') else 'heal', 'status': 'open', 'human': human_needed(p['what'])}
            if key == 'helper' and helper_failed(c):
                case['cmd'], t = helper_failed(c); case['cmd_at'] = at(t)
                case['what'] = p['what'] = ['поручение помощнику «%s» упало %s' % (case['cmd'], hm(t, c.now))] + p['what']
                case['fix'] = 'поручение «%s» снова запущено и в журнале помощника под ним «код=0»' % case['cmd']
            inc['cases'][cid] = case
            c.actions.append('новый случай %s: %s' % (cid, ' / '.join(p['what'])))
        else:
            case['what'] = p['what']; case['human'] = case.get('human') or human_needed(p['what'])
        step(c, case, it, inc)
    for key, case in open_by_key.items():
        if key in probs: continue
        it = byid.get(case.get('item'))
        if it and it.get('proof'):
            ok, _, _ = proof_eval(c, it, rows)
            if ok is False or (ok is None and not (it['proof'].get('on_demand'))):
                continue                               # поломки в списке нет, но результата ещё не видно — не закрываем
        close(c, case, it, rows)
    for cid in list(inc['cases']):
        v = inc['cases'][cid]
        if v.get('status') == 'closed' and c.now - (parse(v.get('closed_at')) or c.now) > dt.timedelta(days=CLOSED_KEEP_D): inc['cases'].pop(cid)
    g, gline = gotovo_update(c, installs)
    opened = [v for v in inc['cases'].values() if v.get('status') == 'open']
    top = [v['narek'] for v in sorted(opened, key=lambda v: v['opened']) if v.get('narek')]
    if gline: top.append(gline)
    duty = {'checked': at(c.now), 'top': top, 'open': len(opened), 'closed_today': sum(1 for v in inc['cases'].values() if (v.get('closed_at') or '')[:10] == c.now.date().isoformat()),
            'stages': {s: sum(1 for v in opened if v['stage'] == s) for s in ('heal', 'task', 'narek')}, 'installs': [w for _, w in installs],
            'errors': validate_registry(items)}
    if not c.dry:
        write_atomic(c.priv / 'incidents.json', json.dumps(inc, ensure_ascii=False, indent=1))
        write_atomic(c.priv / 'duty-state.json', json.dumps(st, ensure_ascii=False, indent=1))
        write_atomic(c.priv / 'duty.json', json.dumps(duty, ensure_ascii=False, indent=1))
        push_top(c, status, top)
    return {'items': items, 'rows': rows, 'problems': probs, 'installs': installs, 'incidents': inc, 'duty': duty, 'gotovo': g}


def push_top(c, status, top):
    """Верхние строки — в status.json (страница его и показывает) и в СОСТОЯНИЕ.txt; status.json не старее 20 мин."""
    if not isinstance(status, dict) or status.get('end') != 'ok' or status.get('top') == top: return
    chk = parse(status.get('checked'))
    if not chk or c.now - chk > dt.timedelta(minutes=STATUS_STALE_MIN): return
    status['top'] = top
    write_atomic(c.priv / 'status.json', json.dumps(status, ensure_ascii=False, indent=1))
    phone = c.home / 'chka-helper' / 'gdrive-1'
    if phone.is_dir():
        try: write_atomic(phone / 'СОСТОЯНИЕ.txt', S.phone_text(status))
        except Exception: pass


# ---------------------------------------------------------------- радар новинок (воскресенье)
def radar(c):
    tpl = c.priv / 'queue-hold' / 'radar-weekly.task'
    day = c.now.date().isoformat()
    name = 'radar-%s' % day
    if not tpl.exists(): print('нет заготовки', tpl.relative_to(c.root)); return 2
    if (c.priv / 'g-out' / ('radar-%s.md' % day)).exists() or any((c.priv / d / (name + '.task')).exists() for d in ('queue', 'runs')):
        print(at(c.now), 'радар %s уже есть' % day); return 0
    write_atomic(c.priv / 'queue' / (name + '.task'), tpl.read_text(encoding='utf-8').replace('{DATE}', day))
    print(at(c.now), 'радар: задача %s в очереди' % name); return 0


# ---------------------------------------------------------------- вывод
def dry_report(c, r):
    L = ['Дежурный — %s (dry-run: ничего не записано и не запущено)' % at(c.now), '']
    err = r['duty']['errors']
    if err: L += ['РЕЕСТР НЕПОЛНЫЙ:'] + ['  - ' + e for e in err] + ['']
    L.append('АВТОМАТИЗАЦИИ (результат против срока):')
    for it in r['items']:
        ok, last, ev = proof_eval(c, it, r['rows']) if it.get('proof') else (None, None, 'нет proof')
        p = it.get('proof') or {}
        lim = 'по делу' if p.get('on_demand') else ('срок %g ч' % p['max_age_h'] if isinstance(p.get('max_age_h'), (int, float)) else 'срока нет')
        mark = {True: 'ок     ', False: 'СТАРШЕ ' if last else 'НЕТ    ', None: 'не знаю'}[ok]
        if any(k.startswith('install:') and w.find(it['name']) >= 0 for k, w in r['installs']): mark = 'ставить'
        ev = re.sub(r'\s+', ' ', ev); ev = ev if len(ev) <= 90 else ev[:89] + '…'
        L.append('  %s %-34s %-12s последний %-22s %s' % (mark, it['name'][:34], lim, hm(last, c.now), ev))
    L += ['', 'ПОЛОМКИ ЭТОГО ОБХОДА:']
    L += ['  - %s: %s' % (k, ' / '.join(v['what'])) for k, v in sorted(r['problems'].items())] or ['  нет']
    if r['installs']: L += ['', 'ЖДУТ УСТАНОВКИ (советник, inbox/launchd-install):'] + ['  - ' + w for _, w in r['installs']]
    L += ['', 'ЧТО СДЕЛАЛ БЫ:'] + (['  - ' + a for a in c.actions] or ['  ничего'])
    if r['duty']['top']: L += ['', 'ВВЕРХУ СТРАНИЦЫ:'] + ['  ' + t for t in r['duty']['top']]
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=str(ROOT)); ap.add_argument('--home'); ap.add_argument('--tmp', default='/tmp')
    ap.add_argument('--now'); ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--radar', action='store_true')
    a = ap.parse_args(argv)
    c = Ctx(a.root, a.home, a.tmp, dt.datetime.fromisoformat(a.now) if a.now else None, dry=a.dry_run)
    if a.radar: return radar(c)
    r = run(c)
    if a.dry_run:
        print(dry_report(c, r)); return 0
    d = r['duty']
    print('%s открыто %d (лечу %d, у «C» %d, у Нарека %d), закрыто сегодня %d%s' % (
        at(c.now), d['open'], d['stages']['heal'], d['stages']['task'], d['stages']['narek'], d['closed_today'],
        ''.join('\n  ' + x for x in c.actions)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
