#!/usr/bin/env python3
"""Техработник (B30): сторож всех автоматизаций chka.am без ИИ, быстрее 10 с.

Реестр — content/automations.json. Для каждой записи:
  1) последний запуск (по времени в строках лога или по времени файла) против расписания: опоздал на один заход — жёлтый, на два и больше — красный;
  2) ошибки в хвосте лога: последняя запись по площадке/делу — ошибка (а не успех) — красный;
  3) одна и та же строка-ошибка ≥ N раз (как WRONGPLACE) — красный; одно большое дело по кругу ≥ N раз — жёлтый;
  4) результат давно не обновлялся (out / out_max_h, out_after) — красный;
  5) непустой файл ошибок launchd ({tmp}/am.chka.*.err) — жёлтый (строку не показываем: там бывают пути и коды).
Плюс три проверки дел: комментарий без ответа, лайка или пометки «игнор» дольше 6 ч (_private/comments/seen.json);
очередь ответов/лайков не пустеет дольше 2 ч; раннер «C» молчит дольше 2 ч при непустой очереди.

Пишет _private/status.json — ЕДИНСТВЕННЫЙ источник правды для страницы «Музей сегодня» и телефона (tools/status_truth.py:
исполнители из _private/agents.json, результаты, автоматизации; четыре состояния работает / без дела / сломано / не знаю),
_private/tech-alerts.md — по одной простой фразе на поломку и «не знаю», ~/chka-helper/gdrive-1/СОСТОЯНИЕ.txt — то же коротко
для телефона, и _private/tech-status.json — сырые проверки реестра. Ничего не отправляет, ничего не чинит, в сеть не ходит.

  python3 tools/tech_watch.py                         # проверить и записать оба файла
  python3 tools/tech_watch.py --print                 # то же и показать фразы
  python3 tools/tech_watch.py --root DIR --home DIR --tmp DIR --now "2026-12-18 21:35" --no-write   # на копиях логов (тесты)
"""
import os, re, sys, json, glob, argparse, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_truth as S

ROOT = Path(__file__).resolve().parents[1]
REG = 'content/automations.json'
TAIL_BYTES = 60000
TAIL_LINES = 400
COMMENT_WAIT_H = 4   # 24.12: одна строка «комментарий без ответа дольше 4 часов» вместо тревог «не нашёл поле» (застрявшее уходит в stuck.txt)
QUEUE_WAIT_H = 2
COMMENT_LOOKBACK_D = 7
LEVEL = {'ok': 0, 'nodata': 0, 'idle': 0, 'late': 1, 'warn': 1, 'broken': 2}


# ---------------------------------------------------------------- чтение
def tail(p, n=TAIL_BYTES):
    try:
        with open(p, 'rb') as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - n))
            lines = f.read().decode('utf-8', 'replace').splitlines()
            return lines[1:] if size > n else lines      # первая строка обрезана посередине
    except Exception:
        return []


def mtime(p):
    try: return dt.datetime.fromtimestamp(Path(p).stat().st_mtime)
    except Exception: return None


def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


class Ctx:
    def __init__(self, root=ROOT, home=None, tmp='/tmp', now=None):
        self.root = Path(root); self.home = Path(home) if home else Path.home(); self.tmp = Path(tmp)
        self.now = now or dt.datetime.now().replace(microsecond=0)

    def path(self, s):
        if not s: return None
        s = s.replace('{today}', self.now.date().isoformat())
        if s.startswith('~/'): return self.home / s[2:]
        if s.startswith('{tmp}/'): return self.tmp / s[6:]
        if s.startswith('/'): return Path(s)
        return self.root / s


# ---------------------------------------------------------------- время строк
RX_TS = {
    'full': re.compile(r'(\d{4}-\d\d-\d\d[ T]\d\d:\d\d(?::\d\d)?)'),
    'hms': re.compile(r'^(\d\d:\d\d:\d\d)\b'),
    'line_hms': re.compile(r'(\d\d:\d\d:\d\d)\s*$'),
    'hm': re.compile(r'^(\d\d:\d\d)\b'),
}


def stamp_lines(lines, mode, anchor):
    """[(datetime|None, line)]. Для «ЧЧ:ММ(:СС)» дата берётся от anchor (время файла) с конца: время растёт назад — значит, прошли полночь."""
    rx = RX_TS.get(mode)
    if not rx: return [(None, l) for l in lines]
    out = [None] * len(lines)
    if mode == 'full':
        for i, l in enumerate(lines):
            m = rx.search(l)
            if m:
                try: out[i] = dt.datetime.fromisoformat(m[1].replace('T', ' ') + (':00' if len(m[1]) == 16 else ''))
                except ValueError: pass
        return list(zip(out, lines))
    day = anchor.date() if anchor else None
    nxt = None
    for i in range(len(lines) - 1, -1, -1):
        m = rx.search(lines[i])
        if not m or day is None: continue
        hh, mm = int(m[1][:2]), int(m[1][3:5]); ss = int(m[1][6:8]) if len(m[1]) == 8 else 0
        try: t = dt.datetime.combine(day, dt.time(hh, mm, ss))
        except ValueError: continue
        if nxt is None and anchor and t > anchor + dt.timedelta(minutes=2): t -= dt.timedelta(days=1); day = t.date()
        if nxt is not None and t > nxt + dt.timedelta(minutes=2): t -= dt.timedelta(days=1); day = t.date()
        out[i] = t; nxt = t
    return list(zip(out, lines))


def hm(t, now):
    if not t: return ''
    if t.date() == now.date(): return t.strftime('%H:%M')
    if t.date() == now.date() - dt.timedelta(days=1): return 'вчера в ' + t.strftime('%H:%M')
    return t.strftime('%d.%m в %H:%M')


def ago(t, now):
    if not t: return 'нет данных'
    m = int((now - t).total_seconds() // 60)
    if m < 1: return 'только что'
    if m < 60: return '%d мин назад' % m
    if m < 24 * 60: return '%d ч %02d мин назад' % (m // 60, m % 60) if m < 180 else '%d ч назад' % (m // 60)
    return '%d дн назад' % (m // 1440)


# ---------------------------------------------------------------- расписание
def prev_slots(item, now, n=3):
    """Последние n плановых запусков не позже now (новые первыми)."""
    if item.get('every_min'):
        step = dt.timedelta(minutes=item['every_min'])
        return [now - step * k for k in range(n)]      # интервальные: «должен был быть хотя бы раз за последний шаг»
    times = item.get('times') or []
    if not times: return []
    res, day = [], now.date()
    for _ in range(15):
        if item.get('weekday') is None or day.weekday() == item['weekday']:
            for s in sorted(times, reverse=True):
                t = dt.datetime.combine(day, dt.time(int(s[:2]), int(s[3:5])))
                if t <= now: res.append(t)
                if len(res) >= n: return res
        day -= dt.timedelta(days=1)
    return res


def lateness(item, last, now):
    """0 — вовремя, 1 — пропущен один заход, 2 — два и больше."""
    w = item.get('watch', {})
    grace = dt.timedelta(minutes=w.get('late_grace_min', 15))
    if item.get('every_min'):
        if not last: return 2
        gap = now - last - grace
        step = dt.timedelta(minutes=item['every_min'])
        return 0 if gap <= step else (1 if gap <= 2 * step else 2)
    slots = [s for s in prev_slots(item, now, 3) if s + grace <= now]
    if not slots: return 0
    k = 0   # пропуски подряд, начиная с самого свежего планового запуска
    for s in slots:
        if not last or last < s - dt.timedelta(minutes=2): k += 1
        else: break
    return min(k, 2)


# ---------------------------------------------------------------- одна запись реестра
def norm(l):
    return re.sub(r'\s+', ' ', re.sub(r'^\s*(\d{4}-\d\d-\d\d )?\d\d:\d\d(:\d\d)?\s*', '', l)).strip()


def check_item(item, c):
    """{'id','name','state','last','why':[фразы], 'since'}"""
    w = item.get('watch', {})
    st = {'id': item['id'], 'name': item['name'], 'state': 'ok', 'last': None, 'why': [], 'since': None, 'board': w.get('board', True)}
    if w.get('self'):
        st['last'] = c.now; return st
    def bad(level, phrase, since=None):
        if LEVEL[level] > LEVEL[st['state']]: st['state'] = level
        st['why'].append({'level': level, 'text': phrase, 'since': since.isoformat(sep=' ') if since else None})
        if since and (not st['since'] or since.isoformat(sep=' ') < st['since']): st['since'] = since.isoformat(sep=' ')

    # 5) файл ошибок launchd
    errf = c.path(item.get('err'))
    if errf and errf.exists() and errf.stat().st_size > 0:
        et = mtime(errf)
        if w.get('err_only') or (et and c.now - et <= dt.timedelta(hours=24)):
            bad('warn', '%s: в файле ошибок есть свежие записи' % item['name'], et)
    if w.get('err_only'):
        st['last'] = mtime(errf) if errf else None
        if st['state'] == 'ok': st['state'] = 'nodata' if not errf or not errf.exists() else 'ok'
        return st

    logp = c.path(item.get('log'))
    if w.get('ts') == 'none' or not logp:
        st['state'] = 'nodata' if st['state'] == 'ok' else st['state']; return st
    if not logp.exists():
        st['state'] = 'nodata' if st['state'] == 'ok' else st['state']
        st['why'].append({'level': 'nodata', 'text': '%s: нет лога' % item['name'], 'since': None}); return st
    if w.get('off_file') and c.path(w['off_file']).exists():
        st['state'] = 'idle'; st['why'].append({'level': 'idle', 'text': '%s выключен' % item['name'], 'since': None})
        st['last'] = mtime(logp); return st

    lm = mtime(logp)
    lines = tail(logp)[-w.get('tail_lines', TAIL_LINES):]
    sl = stamp_lines(lines, w.get('ts', 'mtime'), lm)
    stamped = [t for t, _ in sl if t]
    last = max(stamped) if stamped else None
    if w.get('ts') == 'mtime' or (last is None and w.get('ts') not in ('full',)): last = lm if last is None else max(last, lm)
    if item.get('kind') == 'runner':
        last = lane_last(item, sl) or (lm if item['id'] == 'runner_c' else None)
    st['last'] = last

    # 1) расписание
    busy = None
    if w.get('busy_glob'):
        busy = len(glob.glob(str(c.root / w['busy_glob'])))
    if w.get('heartbeat', True) is not False:
        k = lateness(item, last, c.now)
        if k == 1: bad('late', '%s опаздывает: последний раз %s' % (item['name'], hm(last, c.now)), last)
        elif k >= 2: bad('broken', '%s не запускается по расписанию: последний раз %s' % (item['name'], hm(last, c.now) or '— нет данных'), last)
    elif busy:
        lim = dt.timedelta(minutes=w.get('silent_max_min') or (item.get('every_min', 10) * 3 + w.get('late_grace_min', 15)))
        if not last or c.now - last > lim:
            bad('broken', '%s молчит %s, хотя в очереди %d %s' % (item.get('short', item['name']), ago(last, c.now).replace(' назад', ''), busy, plural(busy, 'дело', 'дела', 'дел')), last)

    # 2) ошибки: последняя запись по площадке — ошибка
    if w.get('error_re'):
        er = re.compile(w['error_re']); ok = re.compile(w['ok_re']) if w.get('ok_re') else None
        if w.get('subject') and ok:
            subj = {}
            for t, l in sl:
                m = er.search(l) or ok.search(l)
                if not m: continue
                subj.setdefault(m[1], []).append((t, bool(er.search(l))))
            down = []
            for s, ev in subj.items():
                if ev and ev[-1][1]:
                    k = 0
                    for t, e in reversed(ev):
                        if e: k += 1
                        else: break
                    down.append((ev[-k][0], w.get('subject_names', {}).get(s, s), sum(1 for _, e in ev[-6:] if e), len(ev[-6:])))
            if down:
                down.sort(key=lambda x: (x[0] is None, x[0] or c.now))
                first = down[0][0]; names = [x[1] for x in down]
                who = names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' и ' + names[-1]
                phrase = '%s: %s %s' % (item['name'], who, 'не читается' if len(names) == 1 else 'не читаются')
                if first: phrase += ' с ' + hm(first, c.now)
                nerr, tot = max(x[2] for x in down), max(x[3] for x in down)
                if tot > 1: phrase += ' (ошибка в %d из %d последних заходов)' % (nerr, tot)
                bad('broken', phrase, first)
        else:
            li = max([i for i, (_, l) in enumerate(sl) if er.search(l)] or [-1])
            lo = max([i for i, (_, l) in enumerate(sl) if ok and ok.search(l)] or [-1])
            recent = li >= 0 and (li > lo if ok else li >= len(sl) - w.get('recent_lines', 5))
            if recent:
                t = sl[li][0]
                if not (w.get('heartbeat', True) is False and not busy and t and c.now - t > dt.timedelta(hours=24)):
                    bad('broken', '%s: последний заход с ошибкой%s' % (item['name'], (' в ' + hm(t, c.now)) if t else ''), t)

    # 2б) тревожные строки (WRONGPLACE, КАПЧА) в хвосте
    if w.get('alarm_re'):
        ar = re.compile(w['alarm_re'])
        hits = [(t, l) for t, l in sl if ar.search(l)]
        if hits:
            what = alarm_phrase(item, hits[-1][1])
            bad('broken', what + (' (%s)' % hm(hits[-1][0], c.now) if hits[-1][0] else ''), hits[-1][0])

    # 3) повтор одной строки
    if w.get('repeat_re'):
        rr = re.compile(w['repeat_re']); cnt = {}
        rs = re.compile(w['repeat_reset_re']) if w.get('repeat_reset_re') else None
        for t, l in sl:
            if rs and rs.search(l): cnt = {}   # «подряд»: заход с пустой очередью обрывает серию (22.12: старые DUP держали тревогу после починки)
            elif rr.search(l): cnt.setdefault(norm(l), []).append(t)
        reps = {k: v for k, v in cnt.items() if len(v) >= w.get('repeat_min', 3)}
        if reps:
            kinds = sorted({rr.search(k)[1] for k in reps})
            n = max(len(v) for v in reps.values())
            bad('broken', '%s: %s (%d %s подряд) — очередь не очищается' % (item['name'], repeat_phrase(kinds, len(reps)), n, plural(n, 'раз', 'раза', 'раз')), None)
    if w.get('loop_re'):
        lr = re.compile(w['loop_re']); runs = []
        for t, l in sl:
            m = lr.search(l)
            if m: runs.append((t, m[1]))
        if runs:
            last_name = runs[-1][1]; k = 0
            for t, nme in reversed(runs):
                if nme == last_name: k += 1
                else: break
            if k >= w.get('loop_min', 4):
                first = [t for t, nme in runs][-k]
                bad('warn', '%s по кругу перезапускает одно и то же большое дело: %d %s с %s, упирается в лимит' % (item.get('short', item['name']), k, plural(k, 'раз', 'раза', 'раз'), hm(first, c.now)), first)

    # 4) результат
    if w.get('out'):
        op = c.path(w['out']); om = mtime(op)
        due = True
        if w.get('out_after'):
            due = c.now.time() >= dt.time(int(w['out_after'][:2]), int(w['out_after'][3:5])) and \
                  c.now - dt.datetime.combine(c.now.date(), dt.time(int(w['out_after'][:2]), int(w['out_after'][3:5]))) > dt.timedelta(minutes=w.get('late_grace_min', 30))
        if due and (not om or (w.get('out_max_h') and c.now - om > dt.timedelta(hours=w['out_max_h']))):
            bad('broken', '%s: результат не обновлялся%s' % (item['name'], (' с ' + hm(om, c.now)) if om else ' сегодня'), om)
    if st['state'] == 'ok' and busy == 0 and w.get('heartbeat', True) is False:
        st['state'] = 'idle'
    return st


def lane_last(item, sl):
    fast = item['id'] == 'runner_c_fast'
    for t, l in reversed(sl):
        if not t: continue
        if fast and re.match(r'\d\d:\d\d fast ', l): return t
        if not fast and not re.match(r'\d\d:\d\d fast ', l): return t
    return None


def alarm_phrase(item, line):
    if 'WRONGPLACE' in line: return 'Ответ на комментарий ушёл не веткой, а отдельным комментарием — его надо найти и проверить'
    if 'КАПЧА' in line and item.get('id') == 'replies': return '%s: площадка показала капчу — остановлена на 6 ч, капчу не решаем' % item['name']
    if 'КАПЧА' in line: return '%s остановлен: Google попросил подтвердить, что это человек' % item['name']
    return '%s: заход закончился ошибкой' % item['name']


def repeat_phrase(kinds, n):
    if kinds == ['DUP']: return 'одни и те же %d %s повторяются в каждом заходе' % (n, plural(n, 'отметка', 'отметки', 'отметок'))
    if 'WRONGPLACE' in kinds: return 'ответ не веткой повторяется'
    return 'одна и та же ошибка повторяется'


def plural(n, one, few, many):
    n = abs(int(n)) % 100
    if 11 <= n <= 19: return many
    return one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many


# ---------------------------------------------------------------- проверки дел
def comments_waiting(c):
    """Комментарии без ответа, лайка и пометки «игнор» дольше 6 ч (за последние 7 дней)."""
    s = jload(c.root / '_private' / 'comments' / 'seen.json')
    if not isinstance(s, dict): return None
    reps, likes = s.get('replies') or {}, s.get('likes') or {}
    ign = set(s.get('ignored') or s.get('ignore') or [])
    old = []
    for cid, it in (s.get('items') or {}).items():
        if not isinstance(it, dict) or it.get('own') or it.get('replied') or it.get('ignored') or it.get('ignore'): continue
        if cid in reps or cid in likes or cid in ign: continue
        try: t = dt.datetime.fromisoformat(str(it.get('firstSeen', '')).replace('Z', '+00:00')).astimezone().replace(tzinfo=None)
        except Exception: continue
        if dt.timedelta(hours=COMMENT_WAIT_H) < c.now - t <= dt.timedelta(days=COMMENT_LOOKBACK_D): old.append(t)
    return sorted(old)


def queue_age(c, pth):
    p = c.path(pth)
    try: txt = p.read_text(encoding='utf-8', errors='replace')
    except Exception: return None
    n = sum(1 for l in txt.splitlines() if l.strip() and not l.lstrip().startswith('#') and ('#c=' in l or '→' in l or '->' in l))   # шапка-комментарий не в счёт
    if not n: return None
    return n, mtime(p)


BOARD_FRESH_H = 1


def board_alerts(c):
    """Тревоги сторожа доски (tools/board_watch.py пишет их в _private/board.json). Старше часа не верим — сам сторож проверяется записью автоматизации."""
    b = jload(c.root / '_private' / 'board.json')
    if not isinstance(b, dict) or not b.get('alerts'): return []
    try: t = dt.datetime.fromisoformat(str(b.get('checked')))
    except Exception: return []
    if not dt.timedelta(0) <= c.now - t <= dt.timedelta(hours=BOARD_FRESH_H): return []
    return [{'id': 'board_%d' % i, 'name': 'Доска задач', 'state': 'broken', 'last': None, 'board': False, 'since': t.isoformat(sep=' '),
             'why': [{'level': 'broken', 'text': str(a), 'since': t.isoformat(sep=' ')}]} for i, a in enumerate(b['alerts'])]


def extra_checks(c, items):
    out = []
    old = comments_waiting(c)
    if old:
        out.append({'id': 'comments_wait', 'name': 'Комментарии ждут', 'state': 'broken', 'last': None, 'board': False, 'since': old[0].isoformat(sep=' '),
                    'why': [{'level': 'broken', 'text': '%d %s без ответа дольше %d часов (самый старый — с %s)'
                             % (len(old), plural(len(old), 'комментарий', 'комментария', 'комментариев'), COMMENT_WAIT_H, hm(old[0], c.now)), 'since': old[0].isoformat(sep=' ')}]})
    out += board_alerts(c)
    for it in items:
        for q in it.get('queues', []) if it.get('kind') != 'runner' else []:
            r = queue_age(c, q)
            if r and r[1] and c.now - r[1] > dt.timedelta(hours=QUEUE_WAIT_H):
                what = 'лайков' if 'like' in q else 'ответов'
                out.append({'id': 'queue_' + what, 'name': 'Очередь ' + what, 'state': 'broken', 'last': None, 'board': False, 'since': r[1].isoformat(sep=' '),
                            'why': [{'level': 'broken', 'text': 'Очередь %s не пустеет с %s (%d в очереди)' % (what, hm(r[1], c.now), r[0]), 'since': r[1].isoformat(sep=' ')}]})
    return out


# ---------------------------------------------------------------- целиком
def load_registry(root):
    return jload(Path(root) / REG, {}).get('items', [])


def collect(c, items=None):
    items = items if items is not None else load_registry(c.root)
    res = []
    for it in items:
        try: res.append(check_item(it, c))
        except Exception as e:
            res.append({'id': it.get('id'), 'name': it.get('name'), 'state': 'nodata', 'last': None, 'since': None, 'board': True,
                        'why': [{'level': 'nodata', 'text': '%s: сторож не смог прочитать (%s)' % (it.get('name'), type(e).__name__), 'since': None}]})
    try: res += extra_checks(c, items)
    except Exception: pass
    broken = [r for r in res if r['state'] == 'broken']
    warn = [r for r in res if r['state'] in ('late', 'warn')]
    board = [r for r in res if r.get('board', True)]
    return {'checked': c.now.isoformat(sep=' '), 'total': len(board), 'broken': len(broken), 'warn': len(warn),
            'ok': sum(1 for r in board if r['state'] in ('ok', 'idle')),
            'items': [dict(r, last=r['last'].isoformat(sep=' ') if r['last'] else None) for r in res],
            'alerts': [w['text'] for r in res for w in r['why'] if w['level'] == 'broken'] +
                      [w['text'] for r in res for w in r['why'] if w['level'] in ('late', 'warn')]}


def write_atomic(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name('.' + p.name + '.%d.tmp' % os.getpid())
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def alerts_md(st):
    head = '# Техработник — %s\n\n' % st['checked'][:16]
    if not st['alerts']: return head + 'Всё работает: %d из %d.\n' % (st['ok'], st['total'])
    return head + ''.join('- %s\n' % a for a in st['alerts'])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=str(ROOT)); ap.add_argument('--home'); ap.add_argument('--tmp', default='/tmp')
    ap.add_argument('--now', help='«ГГГГ-ММ-ДД ЧЧ:ММ» — для проверки на копиях логов')
    ap.add_argument('--registry', help='другой реестр (по умолчанию content/automations.json в --root, иначе в репозитории)')
    ap.add_argument('--no-write', action='store_true'); ap.add_argument('--print', action='store_true')
    ap.add_argument('--mac-free', type=int, help='свободно на Маке, ГБ (для проверки на копиях)')
    a = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now) if a.now else None
    c = Ctx(a.root, a.home, a.tmp, now)
    reg = Path(a.registry) if a.registry else (c.root / REG if (c.root / REG).exists() else ROOT / REG)
    items = jload(reg, {}).get('items', [])
    st = collect(c, items)
    s = truth(c, st, items, a.mac_free)
    if not a.no_write:
        write_atomic(c.root / '_private' / 'tech-status.json', json.dumps(st, ensure_ascii=False, indent=1))
        write_atomic(c.root / '_private' / 'status.json', json.dumps(s, ensure_ascii=False, indent=1))
        write_atomic(c.root / '_private' / 'tech-alerts.md', S.alerts_md(s))
        phone = c.home / 'chka-helper' / 'gdrive-1'
        if phone.is_dir():
            try: write_atomic(phone / 'СОСТОЯНИЕ.txt', S.phone_text(s))
            except Exception as e: print('СОСТОЯНИЕ.txt не записан:', type(e).__name__)
        v = s['verdict']
        print('%s %s: сломано %d, не знаю %d, без дела %d, работает %d' % (c.now.strftime('%Y-%m-%d %H:%M:%S'), v['text'], v['broken'], v['unknown'], v['idle'], v['works']))
    if a.print or a.no_write:
        print(S.alerts_md(s))
    return 0


def mac_free_gb(paths=('/System/Volumes/Data', '/')):
    """Свободно на Маке в десятичных ГБ (как показывает macOS); честный минимум без «очищаемого»."""
    import shutil
    for p in paths:
        try:
            if os.path.isdir(p): return shutil.disk_usage(p).free // 10 ** 9
        except Exception: pass
    return None


def truth(c, st, items, mac_free=None):
    """_private/status.json — единственный источник правды для страницы и телефона (tools/status_truth.py)."""
    return S.build(c, json.loads(json.dumps(st, default=str)), items, mac_free if mac_free is not None else mac_free_gb())


if __name__ == '__main__':
    sys.exit(main())
