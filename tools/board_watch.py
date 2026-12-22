#!/usr/bin/env python3
"""Сторож доски задач (без ИИ, в сеть не ходит, ничего не чинит и никому не пишет).

Доска — папка «00 ДОСКА — задачи всех агентов» внутри «chka — сценарии» на Google Drive (диск для компьютера).
Содержимое файлов НЕ читаем (оно недоступно) — статус карточки виден в НАЗВАНИИ файла:

    T<номер> [СВОБОДНО | ДЛЯ X | ВЗЯЛ X ЧЧ:ММ | ГОТОВО | СТОП | ЗАКРЫТО | ПРЕДЛАГАЮ] тема

Скобки вокруг статуса необязательны. Два файла с одним номером — главный тот, что новее по времени изменения.
Плюс очереди Мака: _private/queue/, _private/queue-fast/ (*.task), последняя строка _private/runs/_runner.out
(«ЧЧ:ММ старт дело» без «готово» после — раннер «C» занят), _private/gemini-in/*.md (задачи для «G»).

Пишет _private/board.md (до 25 строк, простыми словами) и _private/board.json; память «кто когда был занят» —
_private/board-state.json. Тревоги лежат в board.json → "alerts"; общий техработник (tools/tech_watch.py) читает их оттуда:
  1) исполнитель без дела больше 1 ч, пока есть свободные карточки (СВОБОДНО или «ДЛЯ него»);
  2) карточка висит больше 3 ч: «ВЗЯЛ» без «ГОТОВО», «ДЛЯ X», которую никто не взял, или «ГОТОВО/СТОП/ПРЕДЛАГАЮ», которую не забрал советник;
  3) свободных карточек меньше двух.
Папки доски нет / Drive не подключён / название файла не по формату — не падаем: папка нет → в board.md так и написано, тревог нет;
файл не по формату → строка «не по формату: N» и список имён в board.json.

  python3 tools/board_watch.py                  # проверить и записать board.md / board.json
  python3 tools/board_watch.py --print          # то же и показать board.md
  python3 tools/board_watch.py --board-dir DIR --root DIR --now "2026-12-22 19:30" --no-write   # на выдуманных папках (тесты)
Папка доски: --board-dir, иначе переменная CHKA_BOARD, иначе ~/Library/CloudStorage/GoogleDrive-*/{Мой диск,My Drive}/chka — сценарии/…
"""
import argparse, datetime as dt, glob, json, os, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARD_NAME = '00 ДОСКА — задачи всех агентов'
IDLE_H = 1            # исполнитель без дела дольше — тревога (если есть свободные карточки)
HANG_H = 3            # карточка висит дольше — тревога
MIN_FREE = 2          # свободных карточек меньше — тревога
MD_MAX = 25
WORDS = ('СВОБОДНО', 'ДЛЯ', 'ВЗЯЛ', 'ГОТОВО', 'СТОП', 'ЗАКРЫТО', 'ПРЕДЛАГАЮ')
# «T12 [ВЗЯЛ C 14:30] тема»; буква T — латинская или русская; после номера допускаются . : - — _
NAME_RE = re.compile(r'^\s*[TtТт]\s*(\d+)[\s._:\-–—]*\[?\s*(СВОБОДНО|ДЛЯ|ВЗЯЛ|ГОТОВО|СТОП|ЗАКРЫТО|ПРЕДЛАГАЮ)\b\s*(.*)$', re.I)
TIME_RE = re.compile(r'^(.*?)\s*\b(\d{1,2})[:.](\d{2})\b\s*\]?\s*[-–—:.]?\s*(.*)$')
MAN_RE = re.compile(r'^\s*\]?\s*[-–—:.]?\s*')


def nfc(s):
    return unicodedata.normalize('NFC', s)


def find_board(root_arg=None):
    """Папка доски или None. Drive на Маке кладёт кириллицу в NFD — сравниваем по NFC."""
    if root_arg:   # 146: папку назвали явно — только она; её нет → «доску не вижу», а не настоящая доска с Диска
        return Path(root_arg) if Path(root_arg).is_dir() else None
    cands = [os.environ.get('CHKA_BOARD')]
    for c in cands:
        if c and Path(c).is_dir():
            return Path(c)
    home = Path.home()
    for pat in ('Library/CloudStorage/GoogleDrive-*/Мой диск/chka — сценарии/%s', 'Library/CloudStorage/GoogleDrive-*/My Drive/chka — сценарии/%s',
                'Library/CloudStorage/GoogleDrive-*/*/chka — сценарии/%s'):
        for g in sorted(glob.glob(str(home / (pat % BOARD_NAME)))):
            if Path(g).is_dir():
                return Path(g)
    return None


def load_agents(root):
    """Исполнители из _private/agents.json: {'names': все подписи (id, name, aliases) по убыванию длины, 'canon': ключ подписи → id, 'title': id → name}.
    Нет файла — пусто (тогда имя после ДЛЯ/ВЗЯЛ разбираем по форме)."""
    aj = jload(Path(root) / '_private' / 'agents.json', {})
    canon, title = {}, {}
    for a in (aj.get('agents') or []) if isinstance(aj, dict) else []:
        if not isinstance(a, dict) or not a.get('id'):
            continue
        aid = who_key(str(a['id']))
        title[aid] = str(a.get('name') or a['id'])
        for lab in [a['id'], a.get('name')] + list(a.get('aliases') or []):
            if lab:
                canon[who_key(str(lab))] = aid
    return {'names': sorted(canon, key=len, reverse=True), 'canon': canon, 'title': title}


def canon_who(w, agents):
    k = who_key(w)
    return (agents or {}).get('canon', {}).get(k, k)


def split_who(rest, known):
    """Имя в начале «Duet B картинки» → («Duet B», «картинки»). Сначала самая длинная подпись из agents.json (по границе слова);
    иначе первое слово, а если за ним одиночная буква или цифра («Duet B», «Duet 2») — оно тоже часть имени."""
    r = rest.lstrip()
    low = who_key(r)
    for n in known or ():
        if low.startswith(n) and (len(low) == len(n) or not low[len(n)].isalnum()):
            return r[:len(n)].strip(' «»"\'[]'), r[len(n):]
    parts = r.split(None, 2)
    if not parts:
        return '', ''
    if len(parts) > 1 and re.fullmatch(r'[A-Za-zА-Яа-я0-9]', parts[1].strip(' «»"\'[]')):
        return (parts[0] + ' ' + parts[1]).strip(' «»"\'[]'), parts[2] if len(parts) > 2 else ''
    return parts[0].strip(' «»"\'[]'), ' '.join(parts[1:])


# служебное на доске — не карточки: «00 …» (правила, дополнения), архивы, «РЕЗУЛЬТАТ …», вложения
ATTACH_EXT = r'zip|rar|7z|tar|gz|pdf|mp3|wav|m4a|mp4|mov|png|jpe?g|webp|gif|heic|csv|xlsx?|docx?'
ATTACH_RE = re.compile(r'\.(%s)(?![A-Za-z0-9])' % ATTACH_EXT, re.I)


def is_service(name):
    """Название не карточка задачи, и «не по формату» про него говорить нельзя."""
    n = nfc(name).strip()
    if re.match(r'^0{2}\b', n) or re.match(r'^(РЕЗУЛЬТАТ|ВЛОЖЕНИ)', n, re.I):
        return True
    return bool(ATTACH_RE.search(n))        # «cirk-golos-v3.zip (голос Roger + 4 звука)» — расширение не в конце названия


def parse_name(fname, known=None):
    """→ dict(num, status, who, at (ЧЧ,ММ) или None, topic) либо None, если название не по формату. known — подписи исполнителей (load_agents()['names'])."""
    stem = nfc(fname)
    stem = re.sub(r'\.[A-Za-z0-9]{1,5}$', '', stem) if re.search(r'\.[A-Za-z0-9]{1,5}$', stem) else stem
    m = NAME_RE.match(stem)
    if not m:
        return None
    num, status, rest = int(m.group(1)), m.group(2).upper(), m.group(3)
    who, at, topic = None, None, rest
    if status in ('ДЛЯ', 'ВЗЯЛ'):
        t = TIME_RE.match(rest) if status == 'ВЗЯЛ' else None
        if t and 0 <= int(t.group(2)) < 24 and int(t.group(3)) < 60:
            who, at, topic = t.group(1).strip(' «»"\'[]'), (int(t.group(2)), int(t.group(3))), t.group(4)
        else:
            who, topic = split_who(rest, known)
        if not who:
            return None
    else:
        topic = MAN_RE.sub('', rest, 1)
    topic = topic.strip(' ]-–—:.') or '(без темы)'
    return {'num': num, 'status': status, 'who': who, 'at': at, 'topic': topic}


def read_cards(board, now, known=None):
    """Карточки доски. Недоступные файлы пропускаем; на один номер — главная карточка (новее по времени)."""
    best, bad, files, svc = {}, [], 0, []
    try:
        entries = sorted(board.iterdir())
    except Exception:
        return [], [], 0, False, []
    for p in entries:
        n = nfc(p.name)
        if n.startswith('.') or n.lower() in ('desktop.ini', 'thumbs.db'):
            continue
        if is_service(n) and not parse_name(n, known):
            svc.append(n)
            continue
        files += 1
        info = parse_name(n, known)
        try:
            mt = dt.datetime.fromtimestamp(p.stat().st_mtime)
        except Exception:
            mt = now
        if not info:
            bad.append(n)
            continue
        info['mtime'] = mt
        info['file'] = n
        cur = best.get(info['num'])
        if cur is None:
            info['dups'] = 0
            best[info['num']] = info
        else:
            keep, drop = (info, cur) if mt >= cur['mtime'] else (cur, info)
            keep['dups'] = cur.get('dups', 0) + 1
            best[info['num']] = keep
    cards = [best[k] for k in sorted(best)]
    for c in cards:
        c['since'] = since_of(c, now)
    return cards, bad, files, True, svc


def since_of(c, now):
    """С какого момента карточка в этом статусе: ВЗЯЛ — время из названия (будущее = вчера), иначе время файла."""
    if c['status'] == 'ВЗЯЛ' and c['at']:
        t = now.replace(hour=c['at'][0], minute=c['at'][1], second=0, microsecond=0)
        return t - dt.timedelta(days=1) if t > now else t
    return min(c['mtime'], now)


def who_key(w):
    return nfc(w or '').strip().upper().replace('Ё', 'Е')


def mac_state(root, now):
    """Очереди Мака: сколько дел и чем занят раннер «C»."""
    r = Path(root) / '_private'
    def cnt(d, pat):
        try:
            return len([p for p in (r / d).glob(pat) if p.is_file() and not p.name.startswith('.')])
        except Exception:
            return 0
    last = ''
    try:
        with open(r / 'runs' / '_runner.out', 'rb') as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 4000))
            lines = [l for l in f.read().decode('utf-8', 'replace').splitlines() if l.strip()]
            last = lines[-1].strip() if lines else ''
    except Exception:
        pass
    m = re.match(r'^(\d{1,2}):(\d\d)\s+старт\s+(\S+)', last)
    busy = bool(m)
    return {'queue': cnt('queue', '*.task'), 'queue_fast': cnt('queue-fast', '*.task'), 'gemini_in': cnt('gemini-in', '*.md'),
            'runner_last': last[:120], 'runner_busy': busy, 'runner_task': m.group(3) if m else None}


def jload(p, d):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:
        return d


def write_atomic(p, text):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name('.' + p.name + '.%d.tmp' % os.getpid())
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def hm(t, now):
    return t.strftime('%H:%M') if t.date() == now.date() else t.strftime('%d.%m %H:%M')


def hours(a, b):
    return (b - a).total_seconds() / 3600


def plural(n, one, few, many):
    n10, n100 = n % 10, n % 100
    return one if n10 == 1 and n100 != 11 else few if 2 <= n10 <= 4 and not 12 <= n100 <= 14 else many


def analyse(board, root, now):
    """Всё, что видим: карточки, исполнители, очереди, тревоги. Ничего не пишет."""
    mac = mac_state(root, now)
    st_path = Path(root) / '_private' / 'board-state.json'
    state = jload(st_path, {})
    seen = state.get('executors') if isinstance(state.get('executors'), dict) else {}
    out = {'checked': now.isoformat(sep=' ', timespec='minutes'), 'board_dir': str(board) if board else None, 'board_visible': False,
           'cards': [], 'unparsed': [], 'files': 0, 'counts': {}, 'executors': {}, 'mac': mac, 'free': [], 'waiting_advisor': [],
           'hanging': [], 'alerts': []}
    cards = []
    agents = load_agents(root)
    out['service_files'] = []
    if board is not None:
        cards, bad, files, ok, svc = read_cards(board, now, agents['names'])
        out['board_visible'] = ok
        out['unparsed'], out['files'], out['service_files'] = bad, files, svc
    for c in cards:
        out['cards'].append({'num': c['num'], 'status': c['status'], 'who': c['who'], 'topic': c['topic'], 'since': c['since'].isoformat(sep=' ', timespec='minutes'),
                             'file': c['file'], 'dups': c.get('dups', 0)})
    counts = {s: 0 for s in WORDS}
    for c in cards:
        counts[c['status']] += 1
    out['counts'] = counts
    # исполнители: кто взял карточку + кого помним по прошлым проверкам + «C» (раннер) и «G» (gemini-in)
    ex = {}
    def E(name):
        k = canon_who(name, agents)       # «Duet B», «DUET B», «Агент 2» и «D2» — один исполнитель
        return ex.setdefault(k, {'name': k, 'taken': [], 'busy_mac': False, 'last_busy': None})
    for k, v in seen.items():
        if agents['canon'] and canon_who(k, agents) not in agents['title'] and who_key(k) not in ('C', 'G'):
            continue                      # старая запись про имя, которого нет в agents.json (обрезок «DUET» и т.п.)
        e = E(k)
        try: e['last_busy'] = dt.datetime.fromisoformat(v)
        except Exception: pass
    for c in cards:
        if c['status'] in ('ВЗЯЛ', 'ДЛЯ') and c['who']:
            E(c['who'])
    for c in cards:
        if c['status'] == 'ВЗЯЛ' and c['who']:
            E(c['who'])['taken'].append(c['num'])
    if mac['runner_busy'] or mac['queue'] or mac['queue_fast']:
        E('C')['busy_mac'] = True
    if mac['gemini_in']:
        E('G')['busy_mac'] = True
    for e in ex.values():
        if e['taken'] or e['busy_mac']:
            e['last_busy'] = now                      # занят сейчас
        elif e['last_busy'] is None:
            e['last_busy'] = now                      # впервые видим — отсчёт простоя с этого момента
    free_all = [c for c in cards if c['status'] == 'СВОБОДНО']
    out['free'] = [c['num'] for c in free_all]
    for k, e in ex.items():
        mine = [c for c in cards if c['status'] == 'ДЛЯ' and canon_who(c['who'], agents) == k]
        e['free_for_him'] = len(free_all) + len(mine)
        e['idle_h'] = 0.0 if (e['taken'] or e['busy_mac']) else round(hours(e['last_busy'], now), 2)
        out['executors'][k] = {'title': agents['title'].get(k, k), 'taken': e['taken'], 'busy_mac': e['busy_mac'], 'idle_h': e['idle_h'], 'free_cards': e['free_for_him'],
                               'last_busy': e['last_busy'].isoformat(sep=' ', timespec='minutes')}
    # ждёт советника и висит дольше 3 ч
    for c in cards:
        age = hours(c['since'], now)
        if c['status'] in ('ГОТОВО', 'СТОП', 'ПРЕДЛАГАЮ'):
            out['waiting_advisor'].append({'num': c['num'], 'status': c['status'], 'topic': c['topic'], 'hours': round(age, 1)})
        if c['status'] in ('ВЗЯЛ', 'ДЛЯ', 'ГОТОВО', 'СТОП', 'ПРЕДЛАГАЮ') and age > HANG_H:
            out['hanging'].append({'num': c['num'], 'status': c['status'], 'who': c['who'], 'topic': c['topic'], 'hours': round(age, 1)})
    # тревоги (только если доску видим — иначе молчим, чтобы не шуметь, пока Drive не подключён)
    if out['board_visible']:
        for k, e in sorted(ex.items()):
            if not (e['taken'] or e['busy_mac']) and e['idle_h'] > IDLE_H and e['free_for_him'] > 0 and e['name']:
                out['alerts'].append('%s без дела уже %s, а свободных карточек %d' % (agents['title'].get(k, e['name']), dur(e['idle_h']), e['free_for_him']))
        for h in out['hanging']:
            who = agents['title'].get(canon_who(h['who'], agents), h['who'])
            what = {'ВЗЯЛ': 'в работе у %s' % who, 'ДЛЯ': 'ждёт, пока %s её возьмёт' % who,
                    'ГОТОВО': 'готова, советник не забрал', 'СТОП': 'остановлена, советник не ответил', 'ПРЕДЛАГАЮ': 'с предложением, советник не ответил'}[h['status']]
            out['alerts'].append('Карточка T%d «%s» висит %s: %s' % (h['num'], h['topic'][:50], dur(h['hours']), what))
        if len(free_all) < MIN_FREE:
            out['alerts'].append('Свободных карточек на доске %s — надо добавить (нужно хотя бы %d)' % ('нет' if not free_all else 'только %d' % len(free_all), MIN_FREE))
    out['_state'] = {k: e['last_busy'].isoformat(sep=' ', timespec='minutes') for k, e in ex.items()}
    return out


def dur(h):
    m = int(round(h * 60))
    return '%d ч %02d мин' % (m // 60, m % 60) if m >= 60 else '%d мин' % m


def board_md(o, now):
    L = ['# Доска задач — %s' % o['checked'][:16], '']
    if not o['board_visible']:
        L.append('Доску не вижу: папка «%s» не найдена (Google Drive не подключён или её переименовали).' % BOARD_NAME)
    else:
        c = o['counts']
        L.append('Карточек: %d. Свободно %d, в работе %d, готово %d, закрыто %d, стоп %d, предложений %d.'
                 % (len(o['cards']), c['СВОБОДНО'], c['ВЗЯЛ'], c['ГОТОВО'], c['ЗАКРЫТО'], c['СТОП'], c['ПРЕДЛАГАЮ']))
        by = {c['num']: c for c in o['cards']}
        L.append('')
        L.append('Кто что делает:')
        busy = [(k, e) for k, e in sorted(o['executors'].items()) if e['taken'] or e['busy_mac']]
        T = lambda k: o['executors'][k].get('title', k)
        for k, e in busy:
            bits = ['T%d «%s»' % (n, by[n]['topic'][:40]) for n in e['taken']]
            if e['busy_mac'] and k == 'C':
                bits.append('Мак: ' + (o['mac']['runner_task'] or 'очередь'))
            if e['busy_mac'] and k == 'G':
                bits.append('Мак: %d в gemini-in' % o['mac']['gemini_in'])
            L.append('- %s: %s' % (T(k), '; '.join(bits)))
        if not busy:
            L.append('- никто ничего не делает')
        idle = [(k, e) for k, e in sorted(o['executors'].items()) if not (e['taken'] or e['busy_mac'])]
        if idle:
            L.append('Свободны: ' + ', '.join('%s (%s)' % (T(k), dur(e['idle_h']) if e['idle_h'] else 'только что') for k, e in idle))
        L.append('Свободных карточек: %s' % (', '.join('T%d' % n for n in o['free'][:8]) or 'нет'))
        if o['waiting_advisor']:
            L.append('Ждёт советника:')
            for w in o['waiting_advisor'][:5]:
                L.append('- T%d %s «%s»' % (w['num'], w['status'].lower(), w['topic'][:40]))
            if len(o['waiting_advisor']) > 5:
                L.append('- …и ещё %d' % (len(o['waiting_advisor']) - 5))
        if o['hanging']:
            L.append('Висит дольше %d ч: %s' % (HANG_H, ', '.join('T%d (%s)' % (h['num'], dur(h['hours'])) for h in o['hanging'][:6])))
        if o['unparsed']:
            L.append('Названия не по формату: %d %s' % (len(o['unparsed']), plural(len(o['unparsed']), 'файл', 'файла', 'файлов')))
    m = o['mac']
    L.append('')
    L.append('Мак: очередь «C» %d, быстрая %d, для «G» %d; раннер %s.' % (m['queue'], m['queue_fast'], m['gemini_in'],
             ('занят: ' + (m['runner_task'] or '?')) if m['runner_busy'] else 'свободен'))
    if o['alerts']:
        L.append('')
        L.append('Тревоги:')
        L += ['- ' + a for a in o['alerts'][:4]]
        if len(o['alerts']) > 4:
            L.append('- …и ещё %d' % (len(o['alerts']) - 4))
    if len(L) > MD_MAX:
        L = L[:MD_MAX - 1] + ['…(обрезано)']
    return '\n'.join(L) + '\n'


def run(root=ROOT, board_dir=None, now=None, write=True):
    now = now or dt.datetime.now().replace(second=0, microsecond=0)
    board = find_board(board_dir)
    o = analyse(board, root, now)
    state = o.pop('_state')
    md = board_md(o, now)
    if write:
        priv = Path(root) / '_private'
        write_atomic(priv / 'board.json', json.dumps(o, ensure_ascii=False, indent=1))
        write_atomic(priv / 'board.md', md)
        write_atomic(priv / 'board-state.json', json.dumps({'executors': state, 'checked': o['checked']}, ensure_ascii=False, indent=1))
    return o, md


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=str(ROOT)); ap.add_argument('--board-dir'); ap.add_argument('--now', help='«ГГГГ-ММ-ДД ЧЧ:ММ»')
    ap.add_argument('--no-write', action='store_true'); ap.add_argument('--print', action='store_true')
    a = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now) if a.now else None
    try:
        o, md = run(a.root, a.board_dir, now, not a.no_write)
    except Exception as e:                      # сторож не падает: пишем причину и выходим с 0
        print('board_watch: не смог проверить (%s: %s)' % (type(e).__name__, e)); return 0
    if a.print or a.no_write:
        print(md)
    else:
        print('%s карточек %d, тревог %d' % (dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), len(o['cards']), len(o['alerts'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
