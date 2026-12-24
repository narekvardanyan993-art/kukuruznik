#!/usr/bin/env python3
"""Кто делает работу: очередь исполнителей по _private/agents.json (поле work) и _private/limits.json. Без ИИ, без сети.
Раннер «C» (_private/b-runner.sh) спрашивает только его — своих условий выбора у раннера нет.

Правила (Нарек 24.12): низший, кто справится; среди справляющихся сначала бесплатное; из аккаунтов Claude первым тот,
чей недельный лимит сгорит раньше; на аккаунте с reserve (a: 15 %) столько недельного всегда остаётся чату с Нареком.
Данные о лимите старше часа — «не знаю», такой аккаунт пробуем (кроме резерва: недельный расход до сброса только растёт).

  python3 tools/pick_worker.py order <вид>        # исполнители по порядку, по строке: C:b, C:a, GEM; пусто — код 3
  python3 tools/pick_worker.py explain <вид>      # то же с причинами (кто пропущен и почему)
  python3 tools/pick_worker.py wait [<вид>]       # секунд до ближайшего сброса, когда очередь пуста (60…21600)
  python3 tools/pick_worker.py limited <акк> [файл-вывода]   # отметить «лимит» (время сброса — из текста, если есть)
  python3 tools/pick_worker.py spare              # код 0, если у «C» есть свободный лимит (для запаса задач)
  python3 tools/pick_worker.py to-gemini <task> <имя>        # работу — насосу Gemini (_private/gemini-in, TYPE=gemini)
  python3 tools/pick_worker.py kind <task>        # вид работы задачи (профиль comments → комментарии, строка «ВИД: …», иначе код)
  python3 tools/pick_worker.py is-limit <вывод>   # код 0, если заход упал на лимите (метка RUNNER-LIMIT от run_stream.py)
  python3 tools/pick_worker.py signal set|clear <ключ> [«что»] [--no-task]   # случай дежурному (_private/duty-signals/)
Вид: код | текст | армянский | комментарии (и code, text, hy, comments).
Для тестов: CHKA_ROOT (корень с _private/), CHKA_NOW (unix-время).
"""
import json, os, re, sys, time
from pathlib import Path

ROOT = Path(os.environ.get('CHKA_ROOT') or Path(__file__).resolve().parents[1])
PRIV = ROOT / '_private'
STALE_S = 3600
UNKNOWN_WAIT_S = 1800        # лимит есть, а когда сброс — неизвестно
MIN_WAIT_S, MAX_WAIT_S = 60, 6 * 3600
KINDS = {'код': 'код', 'code': 'код', 'текст': 'текст', 'text': 'текст', 'text-ru': 'текст', 'армянский': 'армянский', 'hy': 'армянский',
         'вычитка': 'армянский', 'комментарии': 'комментарии', 'comments': 'комментарии'}
LIMIT_RE = re.compile(r'usage limit|rate limit|limit reached|resets at|resets [0-9]|hit your .*limit', re.I)


def now():
    return int(os.environ.get('CHKA_NOW') or time.time())


def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


def agents():
    return jload(PRIV / 'agents.json', {}) or {}


def limits():
    return jload(PRIV / 'limits.json', {}) or {}


def save_limits(d):
    p = PRIV / 'limits.json'; tmp = str(p) + '.tmp'
    with open(tmp, 'w') as f: json.dump(d, f, indent=1)
    os.replace(tmp, p)


def kind_of(k):
    k = (k or 'код').strip().lower()
    if k not in KINDS: raise SystemExit('pick_worker: вид «%s» не знаю — %s' % (k, ' | '.join(sorted(set(KINDS.values())))))
    return KINDS[k]


def account_state(acct, reserve, t):
    """(можно ли, до какого времени нельзя | None, почему)."""
    d = limits().get(acct) or {}
    seen = d.get('seen') or 0
    wk = d.get('seven_day') or {}
    # резерв: недельный расход до сброса только растёт, поэтому его видно и по старым данным
    if reserve and wk.get('used') is not None and (wk.get('resets') or 0) > t and wk['used'] >= 100 - reserve:
        return False, wk['resets'], 'недельный %d%% — %d%% оставлены чату с Нареком' % (wk['used'], reserve)
    if t - seen > STALE_S:
        return True, None, 'данные о лимите старше часа — не знаю, пробую'
    until = 0
    for w in ('five_hour', 'seven_day'):
        x = d.get(w) or {}
        if (x.get('used') or 0) >= 100 and (x.get('resets') or 0) > t: until = max(until, x['resets'])
    b = d.get('blocked') or {}
    if (b.get('until') or 0) > t: until = max(until, b['until'])
    if until: return False, until, 'лимит до %s' % time.strftime('%d.%m %H:%M', time.localtime(until))
    return True, None, 'лимит есть (5 ч %s%%, неделя %s%%)' % ((d.get('five_hour') or {}).get('used'), wk.get('used'))


def gem_state(t):
    if (PRIV / 'gemini-pump.off').exists(): return False, None, 'насос выключен (gemini-pump.off)'
    try:
        s = (PRIV / 'gemini-pump.stop-until').read_text().strip()
        u = int(float(s)); u = u // 1000 if u > 1e11 else u          # насос пишет миллисекунды (gemini_pump.mjs)
        if u > t: return False, u, 'насос на паузе после капчи'
    except Exception: pass
    return True, None, 'бесплатно'


def plan(kind, t=None):
    """→ [(исполнитель, можно, до, почему)] в порядке правил."""
    t = t or now(); kind = kind_of(kind)
    A = agents(); by = {a['id']: a for a in A.get('agents') or [] if a.get('state', 'on') == 'on'}
    w = (A.get('work') or {}).get(kind) or {}
    good = [x for x in w.get('good') or [] if x in by]
    good.sort(key=lambda x: 0 if by[x].get('cost') == 'free' else 1)            # среди справляющихся — сначала бесплатное
    seq = good + [x for x in w.get('fallback') or [] if x in by and x not in good]
    out = []
    for aid in seq:
        a = by[aid]
        if a.get('accounts'):
            rs = a.get('reserve') or {}
            accs = []
            for i, acc in enumerate(a['accounts']):
                ok, until, why = account_state(acc, rs.get(acc), t)
                wk = (limits().get(acc) or {}).get('seven_day') or {}
                burn = wk.get('resets') if (wk.get('resets') or 0) > t else float('inf')   # чей недельный сгорит раньше
                accs.append((burn, i, acc, ok, until, why))
            for burn, i, acc, ok, until, why in sorted(accs):
                out.append(('%s:%s' % (aid, acc), ok, until, why))
        elif a.get('lane') == 'gemini':
            ok, until, why = gem_state(t)
            out.append((aid, ok, until, why))
        # остальные исполнители — карточкой на доске: раннер их не зовёт
    return out


def order(kind):
    return [w for w, ok, _, _ in plan(kind) if ok]


def wait_s(kind='код'):
    t = now(); p = plan(kind, t)
    if any(ok for _, ok, _, _ in p): return 0
    us = [u for _, ok, u, _ in p if u]
    s = (min(us) - t + 60) if us else UNKNOWN_WAIT_S
    return int(max(MIN_WAIT_S, min(MAX_WAIT_S, s)))


def reset_from_text(txt, t):
    m = re.search(r'RUNNER-LIMIT acct=\S+ resets=(\d{10})', txt)
    if m and int(m.group(1)) > t: return int(m.group(1))
    m = re.search(r'limit reached\|(\d{10})', txt)
    if m: return int(m.group(1))
    m = re.search(r'resets\s+(?:at\s+)?(\d{1,2})(?::(\d\d))?\s*(am|pm)?', txt, re.I)
    if m:
        h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or '').lower()
        if ap == 'pm' and h < 12: h += 12
        if ap == 'am' and h == 12: h = 0
        lt = time.localtime(t); base = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, mi, 0, 0, 0, -1)))
        return base if base > t else base + 86400
    return None


def mark_limited(acct, text=''):
    t = now(); d = limits(); a = d.setdefault(acct, {})
    u = reset_from_text(text, t)
    if not u:   # из последнего rate_limit_event (run_stream.py пишет resets), иначе — полчаса
        fut = [x.get('resets') for x in (a.get('five_hour') or {}, a.get('seven_day') or {}) if (x.get('resets') or 0) > t and (x.get('used') or 0) >= 100]
        u = min(fut) if fut else t + UNKNOWN_WAIT_S
    a['blocked'] = {'until': int(u), 'at': t}
    a['seen'] = t
    save_limits(d)
    return u


def task_kind(task_text):
    first = task_text.split('\n', 1)[0].strip()
    if '|' in first and first.split('|', 1)[1].strip() == 'comments': return 'комментарии'
    m = re.search(r'^ВИД:\s*(\S+)', task_text, re.M)
    return kind_of(m.group(1)) if m else 'код'


GEM_HEAD = ('Это задание обычно выполняет агент с доступом к файлам. У тебя файлов нет: всё нужное — ниже, в этом сообщении. '
            'Где сказано «запиши файл», «Write», «выведи строку в конце» — вместо этого выдай ТОЛЬКО содержимое того файла, '
            'без пояснений до и после, без markdown-рамок ```.\n\n')


def to_gemini(task_path, name):
    """Работа из задачи раннера → запрос насосу веб-Gemini. Комментарии: правила + входной файл + справка фактов, ответ — в head/gem-*.txt."""
    raw = Path(task_path).read_text(encoding='utf-8')
    k = task_kind(raw)
    body = raw.split('\n', 1)[1] if '\n' in raw else ''
    gin = PRIV / 'gemini-in'; gin.mkdir(parents=True, exist_ok=True)
    if k == 'комментарии':
        m = re.match(r'ПАПКА:\s*(\S+)\n', body)
        if not m: raise SystemExit('to-gemini: в задаче комментариев нет строки «ПАПКА:»')
        d = Path(m.group(1)); d = d if d.is_absolute() else ROOT / d
        body = body[m.end():]
        mi = re.search(r'head/in-([\w-]+)\.md', body)
        if not mi: raise SystemExit('to-gemini: в задаче нет входного файла head/in-*.md')
        stamp = mi.group(1)
        inf = (d / 'head' / ('in-%s.md' % stamp)).read_text(encoding='utf-8')
        facts = (d / 'head' / 'facts.md').read_text(encoding='utf-8') if (d / 'head' / 'facts.md').exists() else '(справки нет — на вопросы о фактах только check)'
        out = d / 'head' / ('gem-%s.txt' % stamp)
        out_s = os.path.relpath(out, ROOT) if str(out).startswith(str(ROOT) + os.sep) else str(out)
        text = (GEM_HEAD + body.strip() + '\n\n=== head/in-%s.md ===\n%s\n\n=== head/facts.md ===\n%s\n' % (stamp, inf.strip(), facts.strip()))
        req = gin / ('000-comments-%s.md' % stamp)
    else:
        out_s = '_private/gemini-out/%s.txt' % name
        text = GEM_HEAD + re.sub(r'^ВИД:.*\n', '', body, flags=re.M).strip() + '\n'
        req = gin / ('010-%s.md' % name)
    tmp = Path(str(req) + '.tmp')
    tmp.write_text('TYPE=gemini; OUT=%s\n%s' % (out_s, text), encoding='utf-8')
    os.replace(tmp, req)
    return req, out_s


def is_limit(part_path):
    """Заход упал на лимите: метка run_stream.py, либо короткий вывод со словами лимита (CLI ответил не stream-json)."""
    try: txt = Path(part_path).read_text(encoding='utf-8', errors='replace')
    except Exception: return False
    return bool(re.search(r'^RUNNER-LIMIT ', txt, re.M)) or (len(txt) < 1500 and bool(LIMIT_RE.search(txt)))


SIG = PRIV / 'duty-signals'


def signal(op, key, what='', no_task=False):
    """Случай дежурному файлом: _private/duty-signals/<key>.json живёт, пока поломка есть; снят — mv в done/ (tools/duty.py)."""
    if not re.match(r'^[\w-]+$', key): raise SystemExit('signal: ключ только буквы, цифры, «-»')
    p = SIG / (key + '.json')
    if op == 'set':
        if p.exists(): return 'уже есть'
        SIG.mkdir(parents=True, exist_ok=True)
        tmp = Path(str(p) + '.tmp')
        tmp.write_text(json.dumps({'key': key, 'what': what, 'since': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now())),
                                   'no_task': bool(no_task)}, ensure_ascii=False), encoding='utf-8')
        os.replace(tmp, p); return 'случай: ' + what
    if op == 'clear':
        if not p.exists(): return 'нет'
        (SIG / 'done').mkdir(parents=True, exist_ok=True)
        os.replace(p, SIG / 'done' / ('%s-%s.json' % (key, time.strftime('%m%d-%H%M%S', time.localtime(now())))))
        return 'снят'
    raise SystemExit('signal: set | clear')


def main(argv):
    if not argv: print(__doc__); return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == 'is-limit':
        return 0 if is_limit(rest[0]) else 1
    if cmd == 'signal':
        print(signal(rest[0], rest[1], rest[2] if len(rest) > 2 else '', '--no-task' in rest)); return 0
    if cmd == 'order':
        o = order(rest[0] if rest else 'код'); print('\n'.join(o)); return 0 if o else 3
    if cmd == 'explain':
        for w, ok, until, why in plan(rest[0] if rest else 'код'): print('%-6s %s  %s' % (w, 'да ' if ok else 'нет', why))
        return 0
    if cmd == 'wait':
        print(wait_s(rest[0] if rest else 'код')); return 0
    if cmd == 'limited':
        txt = Path(rest[1]).read_text(encoding='utf-8', errors='replace') if len(rest) > 1 and Path(rest[1]).exists() else ''
        u = mark_limited(rest[0], txt); print('лимит %s до %s' % (rest[0], time.strftime('%d.%m %H:%M', time.localtime(u)))); return 0
    if cmd == 'spare':
        return 0 if order('код') else 3
    if cmd == 'kind':
        print(task_kind(Path(rest[0]).read_text(encoding='utf-8'))); return 0
    if cmd == 'to-gemini':
        req, out = to_gemini(rest[0], rest[1]); print('Gemini: %s → %s' % (os.path.relpath(req, ROOT), out)); return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
