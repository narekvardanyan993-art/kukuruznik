#!/usr/bin/env python3
"""«Музей сегодня» — черновик сборщика заставки агентского Chrome (этап 1: варианты дизайна).

Только чтение уже существующих файлов: без сети, без ИИ, без новых сборщиков цифр.
  python3 tools/idle_board.py --data               # что собрано (JSON в stdout)
  python3 tools/idle_board.py --build [--shot png]  # боевая страница ~/chka-helper/idle/index.html + data.js (launchd am.chka.idleboard, каждые 10 мин; с B30 — tools/idle_tech.py)
  python3 tools/idle_board.py --variants           # report/idle/variants/V1..V4.html + .png 1440×900 + compare.jpg

Источники: report/digest/<сегодня>.md, _private/content-stats.json, _private/digest-state.json,
_private/content-calendar.md, _private/runs/*.log|*.task|_runner.out, _private/queue/, _private/google-jobs.json,
_private/narek.md. Время — местное (Ереван). У каждого блока — «обновлено N назад» по времени источника.
Chrome 9222 не трогает: снимки — отдельный headless Chrome через puppeteer с временным профилем.
"""
import sys, os, re, json, html, argparse, subprocess, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / '_private'
RUNS = P / 'runs'
OUT = ROOT / 'report' / 'idle' / 'variants'
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
WEEKDAYS = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
PLAT = {'tiktok': 'TikTok', 'youtube': 'YouTube', 'instagram+facebook': 'Instagram + Facebook'}

# Простые слова для заходов «C» (черновик: на этапе 2 — правило в шаблоне задачи, а не словарь).
PLAIN = {
    '93-pogos-alive-everywhere': 'Погос: всё в кадре живёт — герои, вода, облака',
    's8-r25-video': 'Собран ролик дня — Никольский собор, с голосом',
    '94-nav-arrows': 'Стрелки листания кадров — четыре варианта',
    's9-likes-queue': 'Лайки под комментариями ставятся сами',
    's0a-publish-r25': 'Ролик дня поставлен на все четыре площадки',
    's10-idle-page': 'Заставка вместо пустой вкладки в Chrome',
    '95-threat-series': 'Новая серия «Что снесут следующим» — первый ролик',
    's11-nav-2d-default': 'Стеклянная стрелка — по умолчанию на всех зданиях',
    '96-r26-simple': 'Переделать ролик о «Звартноце» — понятнее и интереснее',
    '97-duet-scripts': 'Сценарии от сценариста — в работу, следующий ролик',
    's0b-check-r25-live': 'Проверено: ролик дня вышел везде',
    's12-idle-board': 'Варианты этой страницы',
    's0c-idle-board': 'Варианты этой страницы',
    'chrome-tabs': 'Вкладки в Chrome больше не копятся',
    'pin-cleanup': 'Закреплённый комментарий — один и аккуратный',
    'intro-kuk-lenin': 'Приветствие «назад во времени» — Кукурузник и Ленин',
    'nav-edges-loop': 'Кадры листаются по кругу, «Посмотреть оригинал»',
    'clarity': 'Подключена карта кликов на сайте',
    's7-clarity': 'Подключена карта кликов на сайте',
    '91-nav-edges-loop': 'Кадры листаются по кругу, «Посмотреть оригинал»',
    '90a-intro-kuk-lenin': 'Приветствие «назад во времени» — Кукурузник и Ленин',
    's0b-pin-cleanup': 'Закреплённый комментарий — один и аккуратный',
    's6-tabs-tidy': 'Вкладки в Chrome больше не копятся',
    's4-comments-fb-retry': 'Ответы на комментарии — живым армянским, веткой',
    's5-hy-polish': 'Ответы на комментарии — живым армянским, веткой',
    's0-reply-thread-fix': 'Ответы на комментарии — живым армянским, веткой',
    '92-nikolay-alive': 'Никольский: правки по твоему отзыву',
    's14-idle-board-build': 'Собираю эту страницу и ставлю её в Chrome',
    's0d-publish-r26': 'Ролик дня поставлен на выход в 20:00',
    's13-cafe-alive-demo': 'Пример «оживлённых фото» для кафе',
}
SKIP = {'stats-collect', 'morning-digest', 'comments-collect', 'replies', 'hypolish', 'chrome-guard', '_runner'}
GSERV = {'gemini': 'текст и вычитка армянского', 'flow': 'видео Veo', 'notebook': 'разбор в NotebookLM', 'task': 'задача Google'}


def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


def rd(p):
    try: return Path(p).read_text(encoding='utf-8', errors='replace')
    except Exception: return ''


def mtime(p):
    try: return dt.datetime.fromtimestamp(Path(p).stat().st_mtime)
    except Exception: return None


def ago(t, now):
    if not t: return 'нет данных'
    m = int((now - t).total_seconds() // 60)
    if m < 1: return 'только что'
    if m < 60: return '%d мин назад' % m
    h = m // 60
    if h < 24: return '%d ч %02d мин назад' % (h, m % 60) if h < 3 else '%d ч назад' % h
    return '%d дн назад' % (h // 24)


def num(x): return '{:,}'.format(int(x)).replace(',', '\u202f')


def topics():
    """rN -> тема словами из календаря роликов (первая часть ячейки темы)."""
    res = {}
    for l in rd(P / 'content-calendar.md').splitlines():
        m = re.match(r'\|\s*(r\d+)\s*\|\s*([\d.]+)\s*\|\s*([^|]+)', l)
        if not m: continue
        t = m.group(3).strip()
        mm = re.match(r'([^(]*?)\s*\(([^),]+)', t)
        if mm and re.search('[\u0530-\u058f]', mm.group(1)) and not re.search('[а-яА-Я]', mm.group(1)) and re.search('[а-яА-Я]', mm.group(2)):
            t = mm.group(2)
        t = re.split(r' — | \(|;', t)[0].strip(' .,')
        t = t.replace('Погос-Петрос / ', 'Погос-Петрос, ').replace(' / ', ', ')
        res[m.group(1)] = {'date': m.group(2), 'topic': t[:46]}
    return res


def platforms(now, tp):
    d = jload(P / 'content-stats.json', {}) or {}
    st = jload(P / 'digest-state.json', {}) or {}
    days = sorted(st)
    cur = {}
    for r in d.get('rows', []):
        if r.get('missing') or r.get('views') is None: continue
        cur[(r['id'], r['platform'])] = r['views']
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import morning_digest
    snaps = [st[k] for k in days[:-1]]   # последний снимок в digest-state — сегодняшний
    gain, tot, bad = morning_digest.view_gains({'%s|%s' % k: v for k, v in cur.items()}, snaps)
    if bad: print('idle_board: ошибка сбора просмотров, не учтено:', ', '.join(sorted(bad)))
    out = {}
    for (vid, pl), v in cur.items():
        key = morning_digest.TILE_OF.get(pl, pl)
        a = out.setdefault(key, {'name': PLAT.get(key, key), 'total': 0, 'day': 0, 'best': None})
        pk = '%s|%s' % (vid, pl)
        a['total'] += tot.get(pk, v)
        g = gain.get(pk, 0); a['day'] += g
        if g > 0 and (not a['best'] or g > a['best']['gain']):
            a['best'] = {'id': vid, 'gain': g, 'topic': tp.get(vid, {}).get('topic', vid)}
    per_video = {}
    for (vid, pl), v in cur.items():
        per_video.setdefault(vid, {}).setdefault(morning_digest.TILE_OF.get(pl, pl), 0)
        per_video[vid][morning_digest.TILE_OF.get(pl, pl)] += v
    week = {(now.date() - dt.timedelta(days=i)).strftime('%d.%m') for i in range(7)}
    vids = sorted((k for k in per_video if tp.get(k, {}).get('date') in week), key=lambda k: tp.get(k, {}).get('date', '').split('.')[::-1])
    chart = [{'id': k, 'topic': tp.get(k, {}).get('topic', k), 'date': tp.get(k, {}).get('date', ''),
              'total': sum(per_video[k].values()), 'by': per_video[k]} for k in vids]
    coll = d.get('collected')
    t = dt.datetime.fromisoformat(coll.replace('Z', '+00:00')).astimezone().replace(tzinfo=None) if coll else None
    order = ['tiktok', 'youtube', 'instagram+facebook']
    return {'updated': t, 'list': [out[k] for k in order if k in out],
            'day_total': sum(v['day'] for v in out.values()), 'total': sum(v['total'] for v in out.values()),
            'chart': chart}


def site(now):
    f = ROOT / 'report' / 'digest' / (now.date().isoformat() + '.md')
    if not f.exists():   # сегодняшняя сводка выходит в 10:15 — до неё берём вчерашнюю
        f = ROOT / 'report' / 'digest' / ((now.date() - dt.timedelta(days=1)).isoformat() + '.md')
    t = rd(f)
    r = {'updated': mtime(f) if t else None}
    m = re.search(r'визитов (\d+), просмотров (\d+); лавка /buy→/pay→/thanks: (\d+)→(\d+)→(\d+)', t)
    if m: r.update(visits=int(m[1]), views=int(m[2]), buy=int(m[3]), pay=int(m[4]), thanks=int(m[5]))
    m = re.search(r'Откуда: (.+)', t)
    if m:
        src = []
        for part in m[1].split(','):
            mm = re.match(r'\s*(.+?) (\d+)$', part)
            if mm: src.append({'name': {'прямые': 'напрямую'}.get(mm[1], mm[1].capitalize() if mm[1].islower() and mm[1] != 'прямые' else mm[1]), 'n': int(mm[2])})
        r['sources'] = src
    m = re.search(r'Заказы Polar за сутки: (\d+).*?сумма ([^,]+)', t)
    if m: r.update(orders=int(m[1]), sum=m[2].strip())
    m = re.search(r'Новых за сутки: (\d+).*?без ответа (\d+)', t)
    if m: r.update(comments=int(m[1]), unanswered=int(m[2]))
    r['buildings'] = None   # сводка пока не пишет здания по страницам — честно «нет данных»
    return r


def run_info(name):
    lg, tk = RUNS / (name + '.log'), RUNS / (name + '.task')
    t = rd(lg)
    ends = re.findall(r'^END (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) code=(\d+)', t, re.M)
    starts = re.findall(r'^START (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)', t, re.M)
    rep = re.findall(r'AGENT REPORT.*?TASK: (.+?)\n', t, re.S)
    lim = 'hit your' in t and 'limit' in t and not rep
    st = 'idle'
    if starts and (not ends or starts[-1] > ends[-1][0]): st = 'running'
    elif lim: st = 'limit'
    elif ends and ends[-1][1] == '0': st = 'done'
    when = ends[-1][0][11:16] if ends else (starts[-1][11:16] if starts else '')
    plain = PLAIN.get(name) or re.sub(r'\br\d+\b|e\d\.\d+\.\d+|\?[a-z]+=\S+', '', (rep or [''])[-1]).strip()[:70]
    if not plain or re.fullmatch(r'[\w\-.]+', plain): plain = 'Работает над задачей'   # без кодов и имён файлов
    return {'name': name, 'state': st, 'when': when, 'plain': plain,
            'mt': mtime(lg) or mtime(tk)}


def plan(now):
    day0 = dt.datetime.combine(now.date(), dt.time(0, 0))
    names = {p.stem for p in RUNS.glob('*.log') if (mtime(p) or day0) >= day0 and p.stem not in SKIP}
    queued = [p.stem for p in sorted((P / 'queue').glob('*.task'))] + [p.stem for p in sorted((P / 'queue-fast').glob('*.task'))]
    items, seen = [], set()
    for n in sorted(names, key=lambda n: (mtime(RUNS / (n + '.log')) or day0)):
        i = run_info(n)
        if i['plain'] in seen and i['state'] != 'running': continue
        seen.add(i['plain'])
        if i['state'] == 'limit' and n not in queued: i['state'] = 'done'   # лимит на повторе, само дело сделано раньше
        elif n in queued and i['state'] not in ('running', 'limit'): i['state'] = 'queued'
        if i['state'] == 'idle': continue
        items.append(i)
    for n in queued:
        if n not in names: items.append({'name': n, 'state': 'queued', 'when': '', 'plain': PLAIN.get(n) or 'Задача в очереди', 'mt': None})
    # одна строка на дело: «Варианты этой страницы» дважды — оставить идущий
    ded = {}
    for i in items:
        k = i['plain']
        if k not in ded or i['state'] == 'running': ded[k] = i
    items = list(ded.values())
    rank = {'running': 0, 'limit': 1, 'queued': 2, 'done': 3}
    items.sort(key=lambda i: i['when'] or '', reverse=True)
    return {'updated': max([i['mt'] for i in items if i['mt']] or [None]) if items else None,
            'items': sorted(items, key=lambda i: rank.get(i['state'], 9))}


def runner(now):
    ro = RUNS / '_runner.out'
    try:
        with open(ro, 'rb') as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 20000)); tl = f.read().decode('utf-8', 'replace').splitlines()
    except Exception: tl = []
    ev = [l for l in tl if re.match(r'\d\d:\d\d (fast )?(старт|готово)', l)]
    lim_after_last = False
    for l in reversed(tl):
        if 'лимит' in l: lim_after_last = True; break
        if re.match(r'\d\d:\d\d старт .*\(opus\)', l): break
    return {'updated': mtime(ro), 'events': ev[-6:], 'limit': lim_after_last}


def c_now(now, pl):
    run = [i for i in pl['items'] if i['state'] == 'running']
    r = runner(now)
    big = [i for i in pl['items'] if i['state'] in ('limit', 'queued')]
    nxt = None
    if r['limit']:
        last = [l for l in r['events'] if '(opus)' in l]
        if last:
            hh, mm = map(int, last[-1][:5].split(':'))
            t = dt.datetime.combine(now.date(), dt.time(hh, mm)) + dt.timedelta(minutes=30)
            nxt = t.strftime('%H:%M')
    return {'updated': r['updated'], 'doing': run[0]['plain'] if run else None,
            'waiting': big[0]['plain'] if big else None, 'next': nxt, 'limit': r['limit']}


def g_now(now):
    f = P / 'google-jobs.json'
    jobs = (jload(f, {}) or {}).get('jobs', [])
    active = [j for j in jobs if j.get('status') not in ('done', 'failed', 'collected', 'cancelled')]
    today = [j for j in jobs if j.get('submittedAt', '') >= now.date().isoformat()]
    last = jobs[-1] if jobs else None
    def loc(s):
        return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone().replace(tzinfo=None) if s else None
    lt = loc(last.get('finishedAt') or last.get('submittedAt')) if last else None
    return {'updated': mtime(f), 'active': [GSERV.get(j['service'], j['service']) for j in active],
            'last': GSERV.get(last['service'], last['service']) if last else None, 'last_at': lt.strftime('%H:%M') if lt else None,
            'today_done': sum(1 for j in today if j['status'] == 'done'), 'today_failed': sum(1 for j in today if j['status'] == 'failed'),
            'today_video': sum(1 for j in today if j['service'] == 'flow' and j['status'] == 'done')}


def video(now, tp):
    today = now.strftime('%d.%m')
    tom = (now + dt.timedelta(days=1)).strftime('%d.%m')
    cur = next((dict(id=k, **v) for k, v in tp.items() if v['date'] == today), None)
    nxt = next((dict(id=k, **v) for k, v in tp.items() if v['date'] == tom), None)
    # последний отчёт о выходе ролика дня
    best, bt = None, None
    for lg in RUNS.glob('*.log'):
        t = rd(lg)
        if cur and cur['id'] in t and ('ВЫШЕЛ' in t or 'запланирован' in t) and 'AGENT REPORT' in t:
            m = mtime(lg)
            if not bt or m > bt: best, bt = t, m
    where, views = [], {}
    if best:
        for pl, rx in (('TikTok', r'TikTok: ВЫШЕЛ.*?(\d+) просмотр'), ('YouTube', r'YouTube: ВЫШЕЛ'), ('Instagram + Facebook', r'Instagram и Facebook: ВЫШЕЛ.*?(\d+) просмотр')):
            m = re.search(rx, best)
            if m:
                where.append(pl)
                if m.groups(): views[pl] = int(m[1])
        tm = re.search(r'(\d\d:\d\d)', re.search(r'(?:опубликован|ВЫШЕЛ).*', best).group(0)) if re.search(r'(?:опубликован|ВЫШЕЛ).*', best) else None
    sched, sched_at = [], None
    if best:
        for m in re.finditer(r'^- (YouTube|TikTok|Instagram|Facebook)[^\n]*?запланирован[^\n]*?(\d\d:\d\d)', best, re.M):
            nm = {'Instagram': 'Instagram', 'Facebook': 'Facebook'}.get(m[1], m[1])
            if nm not in where and nm not in sched: sched.append(nm)
            sched_at = m[2]
    q = [p.stem for p in (P / 'queue').glob('*.task')]
    redo = nxt and any(nxt['id'] in rd(P / 'queue' / (n + '.task'))[:400] for n in q)
    return {'updated': bt, 'today': cur, 'where': where, 'views': views, 'at': '20:00' if where else None,
            'next': nxt, 'next_redo': bool(redo), 'sched': sched, 'sched_at': sched_at}


def for_narek(now):
    f = P / 'narek.md'
    t, m = rd(f), mtime(f)
    since = now - dt.timedelta(days=3)
    lines = []
    if m and m >= since:
        for l in t.splitlines():
            d = re.match(r'-?\s*(\d\d)\.(\d\d)', l.strip())
            if d:
                try:
                    if dt.datetime(now.year, int(d[2]), int(d[1])) >= since.replace(hour=0, minute=0): lines.append(l.strip('- ')[:110])
                except ValueError: pass
    return {'updated': m, 'items': lines[:3]}


def collect(now=None):
    now = now or dt.datetime.now()
    tp = topics()
    pl = plan(now)
    return {'now': now, 'platforms': platforms(now, tp), 'site': site(now), 'video': video(now, tp), 'plan': pl,
            'c': c_now(now, pl), 'g': g_now(now), 'narek': for_narek(now)}


# ---------------------------------------------------------------- вёрстка
E = html.escape
FONTS = '../../../engine/fonts/'
FACE = """@font-face{font-family:'Chka Serif';src:url('%sNotoSerif-cyrillic.woff2') format('woff2');font-weight:100 900;unicode-range:U+0400-04FF}
@font-face{font-family:'Chka Serif';src:url('%sNotoSerif-latin.woff2') format('woff2');font-weight:100 900;unicode-range:U+0000-024F,U+2000-206F,U+20AC,U+2116,U+2212}
@font-face{font-family:'Chka Serif';src:url('%sNotoSerifArmenian-armenian.woff2') format('woff2');font-weight:100 900;unicode-range:U+0530-058F}
*{box-sizing:border-box;margin:0;padding:0}
ul.plan li{display:grid!important;grid-template-columns:24px minmax(0,1fr) auto!important;gap:10px;align-items:baseline}
ul.plan .tx{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}ul.plan .st{white-space:nowrap;grid-column:auto!important}.st-more .tx{font-style:italic;opacity:.75}html,body{width:1440px;height:900px;overflow:hidden}
body{font-family:'Chka Serif','Noto Serif',Georgia,serif;-webkit-font-smoothing:antialiased;font-feature-settings:'lnum','tnum'}
""" % (FONTS, FONTS, FONTS)
FACE_T = """@font-face{font-family:'Chka Serif';src:url('%sNotoSerif-cyrillic.woff2') format('woff2');font-weight:100 900;unicode-range:U+0400-04FF}
@font-face{font-family:'Chka Serif';src:url('%sNotoSerif-latin.woff2') format('woff2');font-weight:100 900;unicode-range:U+0000-024F,U+2000-206F,U+20AC,U+2116,U+2212}
@font-face{font-family:'Chka Serif';src:url('%sNotoSerifArmenian-armenian.woff2') format('woff2');font-weight:100 900;unicode-range:U+0530-058F}
*{box-sizing:border-box;margin:0;padding:0}html,body{width:100%%;height:100%%;overflow:hidden}
body{font-family:'Chka Serif','Noto Serif',Georgia,serif;-webkit-font-smoothing:antialiased;font-feature-settings:'lnum','tnum'}
"""
MARK = {'done': '✓', 'running': '●', 'limit': '◌', 'queued': '○'}
STATE = {'done': 'сделано', 'running': 'идёт сейчас', 'limit': 'ждёт лимита', 'queued': 'в очереди'}
STATE_SHORT = {'done': '', 'running': 'сейчас', 'limit': 'ждёт', 'queued': 'очередь'}


def dateline(now):
    return '%s, %d %s' % (WEEKDAYS[now.weekday()].capitalize(), now.day, MONTHS[now.month - 1])


def texts(d):
    """Общие готовые фразы для всех вариантов (одни и те же данные — разный вид)."""
    now = d['now']; s = d['site']; v = d['video']; c = d['c']; g = d['g']; p = d['platforms']
    T = {}
    T['upd'] = {k: ago(d[k]['updated'] if k != 'platforms' else p['updated'], now) for k in ('platforms', 'site', 'video', 'plan', 'c', 'g', 'narek')}
    if not d['narek']['items']: T['upd']['narek'] = 'новых строк нет ' + T['upd']['narek'].replace(' назад', '')
    tv = v['today']
    T['video_title'] = tv['topic'] if tv else 'ролика сегодня нет'
    if v['where']:
        T['video_state'] = 'Вышел в %s · %s' % (v['at'], ', '.join(v['where']))
        T['video_views'] = ' · '.join('%s %s' % (k, num(n)) for k, n in v['views'].items())
    else:
        T['video_state'] = 'ещё не вышел'; T['video_views'] = ''
    if v['next']:
        T['video_next'] = 'Завтра — %s%s' % (v['next']['topic'], ' (переделывается)' if v['next_redo'] else '')
    else: T['video_next'] = ''
    if c['doing']:
        T['c'] = c['doing']
    else: T['c'] = 'свободен'
    T['c2'] = ('Большая работа ждёт лимита до %s — «%s»' % (c['next'], c['waiting'])) if c['limit'] and c['next'] and c['waiting'] else (('Дальше: ' + c['waiting']) if c['waiting'] else '')
    if g['active']: T['g'] = 'делает: ' + ', '.join(g['active'])
    else: T['g'] = 'отдыхает с %s' % g['last_at'] if g['last_at'] else 'отдыхает'
    T['g2'] = 'последнее — %s · сегодня готово %d, сорвалось %d' % (g['last'], g['today_done'], g['today_failed']) if g['last'] else ''
    T['narek'] = d['narek']['items'] or []
    T['src'] = ' · '.join('%s %d' % (x['name'], x['n']) for x in s.get('sources', []))
    return T


def plan_rows(d, limit=9, cls=''):
    rows, its = [], d['plan']['items']
    shown = its[:limit] if len(its) <= limit else its[:limit - 1]
    for i in shown:
        rows.append('<li class="%s st-%s"><span class="mk">%s</span><span class="tx">%s</span><span class="st">%s</span></li>' % (
            cls, i['state'], MARK.get(i['state'], '·'), E(i['plain']), (i['when'] if i['state'] == 'done' else STATE_SHORT.get(i['state'], ''))))
    rest = [i for i in its if i not in shown]
    if rest:
        nd = sum(1 for i in rest if i['state'] == 'done')
        rows.append('<li class="%s st-more"><span class="mk">…</span><span class="tx">и ещё %d сделано раньше</span><span class="st">с %s</span></li>' % (cls, nd, min(i['when'] for i in rest if i['when']) if any(i['when'] for i in rest) else ''))
    return '\n'.join(rows)


def plan_head(d):
    its = d['plan']['items']
    c = lambda st: sum(1 for i in its if i['state'] == st)
    return 'сделано %d · идёт %d · ждёт %d' % (c('done'), c('running'), c('limit') + c('queued'))


def narek_html(T):
    if not T['narek']: return '<p class="rest">Ничего. Отдыхай.</p>'
    return '<ul>' + ''.join('<li>%s</li>' % E(x) for x in T['narek']) + '</ul>'


def bars_html(d, h=150, w=520, dark=False):
    """Один ряд: просмотры каждого ролика за всё время (без оси; подпись у самого высокого и у последнего)."""
    ch = d['platforms']['chart']
    if not ch: return ''
    mx = max(x['total'] for x in ch) or 1
    bw = (w - 8 * (len(ch) - 1)) / len(ch)
    top = max(range(len(ch)), key=lambda i: ch[i]['total'])
    ink = '#f3ead8' if dark else '#2a2420'; mute = 'rgba(243,234,216,.55)' if dark else '#6f6358'
    bar = '#d9b77a' if dark else '#8a2c33'
    parts = ['<svg width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="Просмотры роликов, всего">' % (w, h + 46, w, h + 46)]
    for i, x in enumerate(ch):
        bh = max(3, (h - 22) * x['total'] / mx); X = i * (bw + 8); Y = h - bh
        parts.append('<path d="M%.1f %.1f v%.1f a4 4 0 0 1 4 -4 h%.1f a4 4 0 0 1 4 4 v%.1f z" fill="%s" opacity="%s"/>' % (X, h, -(bh - 4), bw - 8, bh - 4, bar, '1' if i in (top, len(ch) - 1) else '.55'))
        if i in (top, len(ch) - 1):
            parts.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="15" fill="%s">%s</text>' % (X + bw / 2, Y - 7, ink, num(x['total'])))
        parts.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="13" fill="%s">%s</text>' % (X + bw / 2, h + 20, mute, E(x['date'])))
        parts.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="12" fill="%s">%s</text>' % (X + bw / 2, h + 38, mute, E(short(x['topic']))))
    parts.append('<line x1="0" x2="%d" y1="%d" y2="%d" stroke="%s" stroke-width="1"/>' % (w, h, h, mute))
    parts.append('</svg>')
    return ''.join(parts)


def short(t):
    t = re.sub(r'^Погос-Петрос, ', '', t)
    for a, b in (('«Մոսկվա» կինոթատրոն', 'Кино «Москва»'), ('Մոսկվա', 'Москва')): t = t.replace(a, b)   # подпись столбика — по-русски
    t = re.sub(r'^Старый круглый терминал ', 'Терминал ', t)
    return (t[:30] + '…') if len(t) > 31 else t


def wrap2(t, n=13):
    """Подпись столбика в одну-две строки по словам."""
    a, b = '', ''
    for w in t.split():
        if not b and len((a + ' ' + w).strip()) <= n: a = (a + ' ' + w).strip()
        else: b = (b + ' ' + w).strip()
    return [a, (b[:n] + '…') if len(b) > n + 1 else b] if b else [a]


def plat_rows(d, cls=''):
    out = []
    for x in d['platforms']['list']:
        b = x['best']
        out.append('<div class="pl %s"><div class="pn">%s</div><div class="pd">+%s</div><div class="pt">всего %s</div><div class="pb">%s</div></div>' % (
            cls, E(x['name']), num(x['day']), num(x['total']), ('лучший: ' + E(b['topic']) + ' +' + num(b['gain'])) if b else 'без заметного роста'))
    return '\n'.join(out)


def site_line(s):
    if 'visits' not in s: return 'нет данных'
    return '%d гостей · %d просмотров страниц' % (s['visits'], s['views'])


def shop_line(s):
    if 'buy' not in s: return ''
    return 'лавка: зашли %d · оплатили %d · продаж %d' % (s['buy'], s['thanks'], s.get('orders', 0))


# ---- V1 «Музейный дневник»: газетная полоса на бумаге
def v1(d, T):
    s = d['site']; p = d['platforms']; now = d['now']
    return """<!doctype html><html lang="ru"><meta charset="utf-8"><title>Չկա — музей сегодня</title><style>%s
body{background:#f1e6cf;color:#2a2420;padding:46px 64px 40px;background-image:radial-gradient(1200px 700px at 70%% 0%%,rgba(255,255,255,.55),transparent 70%%)}
.mast{display:flex;align-items:baseline;justify-content:space-between;border-bottom:3px double #2a2420;padding-bottom:14px}
.mast h1{font-size:64px;font-weight:600;letter-spacing:-.02em}.mast h1 em{font-style:normal;color:#8a2c33}
.mast .r{text-align:right;font-size:20px;color:#55493f;line-height:1.35}.mast .r b{font-size:26px;color:#2a2420;font-weight:600}
.grid{display:grid;grid-template-columns:1fr 1.3fr .9fr;gap:0;margin-top:24px;height:610px}
.col{padding:0 30px;border-left:1px solid rgba(42,36,32,.25)}.col:first-child{padding-left:0;border:0}.col:last-child{padding-right:0}
h2{font-size:15px;letter-spacing:.18em;text-transform:uppercase;font-weight:600;color:#8a2c33;display:flex;justify-content:space-between;align-items:baseline;margin-bottom:12px}
h2 small{font-size:13px;letter-spacing:.02em;text-transform:none;color:#7a6c60;font-weight:400}
section{margin-bottom:20px}.big{font-size:76px;line-height:1;font-weight:500;letter-spacing:-.03em;white-space:nowrap}.big small{font-size:21px;color:#55493f;letter-spacing:0;margin-left:12px}
.pl{display:grid;grid-template-columns:1fr auto;column-gap:12px;padding:9px 0;border-bottom:1px solid rgba(42,36,32,.15)}
.pl{grid-template-columns:minmax(0,1fr) auto!important;padding:7px 0!important}.pn{font-size:21px;white-space:nowrap}.pd{font-size:23px;font-weight:600;text-align:right}.pt{font-size:14px;color:#6f6358;white-space:nowrap}.pb{font-size:14px;color:#6f6358;text-align:right;white-space:nowrap}
.lead{font-size:26px;line-height:1.15;font-weight:500;margin-bottom:6px}.kick{font-size:16px;color:#55493f;line-height:1.45}
ul{list-style:none}.plan li{font-size:18px;line-height:1.3;padding:9px 0;border-bottom:1px dotted rgba(42,36,32,.25)}
.plan .st{font-size:14px;color:#7a6c60}.ph{font-size:17px;color:#55493f;margin:-2px 0 6px}.mk{color:#8a2c33;font-weight:700}.st-done .tx{color:#3b332c}.st-running .mk,.st-running .st{color:#8a2c33}
.who{font-size:21px;line-height:1.35}.who b{font-weight:600}.who p{margin-bottom:10px}.who .m{font-size:15px;color:#7a6c60;display:block}
.rest{font-size:30px;font-style:italic;color:#8a2c33}
.foot{position:absolute;left:64px;right:64px;bottom:22px;display:flex;justify-content:space-between;font-size:15px;color:#7a6c60;border-top:1px solid rgba(42,36,32,.25);padding-top:10px}
</style><body>
<div class="mast"><h1>Музей <em>сегодня</em></h1><div class="r"><b>%s</b><br>Չկա, բայց կա · chka.am</div></div>
<div class="grid">
<div class="col">
<section><h2>Площадки<small>%s</small></h2><div class="big">+%s<small>за сутки</small></div><div style="margin-top:10px">%s</div></section>
<section><h2>Ролик дня<small>%s</small></h2><div class="lead">%s</div><div class="kick">%s<br>%s<br>%s</div></section>
</div>
<div class="col">
<section><h2>План на сегодня<small>%s</small></h2><div class="ph">%s</div><ul class="plan">%s</ul></section>
</div>
<div class="col">
<section><h2>Сайт<small>%s</small></h2><div class="lead">%s</div><div class="kick">откуда: %s<br>%s<br>здания по страницам — сводка пока не считает</div></section>
<section><h2>Кто работает<small>%s</small></h2><div class="who"><p><b>«C»</b> — %s<span class="m">%s</span></p><p><b>«G»</b> — %s<span class="m">%s</span></p></div></section>
<section><h2>Ждёт тебя<small>%s</small></h2>%s</section>
</div></div>
<div class="foot"><span>комментариев за сутки: %s, без ответа %s</span><span>собрано %s из файлов проекта, без ИИ</span></div>
</body></html>""" % (FACE, dateline(now), T['upd']['platforms'], num(p['day_total']), plat_rows(d), T['upd']['video'], E(T['video_title']), E(T['video_state']), E(T['video_views']), E(T['video_next']),
                      T['upd']['plan'], plan_head(d), plan_rows(d, 12), T['upd']['site'], site_line(s), E(T['src']), shop_line(s), T['upd']['c'], E(T['c']), E(T['c2']), E(T['g']), E(T['g2']),
                      T['upd']['narek'], narek_html(T), s.get('comments', '—'), s.get('unanswered', '—'), now.strftime('%H:%M'))


# ---- V2 «Стекло на ночном рисунке»
def v2(d, T):
    s = d['site']; p = d['platforms']; now = d['now']
    img = '../../../tests/pogos-petros/frames/pogos_a_night.webp'
    return """<!doctype html><html lang="ru"><meta charset="utf-8"><title>Չկա — музей сегодня</title><style>%s
body{color:#f6efe2;background:#14110f}
.bg{position:fixed;inset:-40px;background:url('%s') center/cover;filter:blur(3px) saturate(.9) brightness(.55)}
.veil{position:fixed;inset:0;background:linear-gradient(180deg,rgba(12,10,9,.35),rgba(12,10,9,.7))}
.wrap{position:relative;padding:44px 56px;height:900px;display:grid;grid-template-columns:repeat(12,1fr);grid-template-rows:auto 1fr 1fr;gap:20px}
header{grid-column:1/-1;display:flex;justify-content:space-between;align-items:flex-end}
header h1{font-size:54px;font-weight:500;letter-spacing:-.02em}header .d{font-size:22px;opacity:.75;text-align:right;line-height:1.4}
.g{background:linear-gradient(160deg,rgba(255,255,255,.16),rgba(255,255,255,.05));backdrop-filter:blur(22px) saturate(1.3);-webkit-backdrop-filter:blur(22px) saturate(1.3);
border:1px solid rgba(255,255,255,.22);border-radius:22px;padding:24px 28px;box-shadow:0 1px 0 rgba(255,255,255,.25) inset,0 30px 60px -30px rgba(0,0,0,.6);overflow:hidden}
.h{display:flex;justify-content:space-between;font-size:14px;letter-spacing:.16em;text-transform:uppercase;opacity:.7;margin-bottom:14px}.h i{font-style:normal;letter-spacing:.02em;text-transform:none}
.a{grid-column:1/6}.b{grid-column:6/9}.c{grid-column:9/13}.e{grid-column:1/6}.f{grid-column:6/10}.k{grid-column:10/13}
.big{font-size:76px;font-weight:500;letter-spacing:-.03em;line-height:1}.big small{font-size:20px;opacity:.7;letter-spacing:0;margin-left:8px}
.pl{display:grid;grid-template-columns:1fr auto;padding:9px 0;border-top:1px solid rgba(255,255,255,.14)}.pl:first-of-type{margin-top:14px}
.pn{font-size:20px}.pd{font-size:22px;font-weight:600}.pt,.pb{font-size:14px;opacity:.65}.pb{text-align:right}
.lead{font-size:30px;line-height:1.15;margin-bottom:10px}.kick{font-size:17px;opacity:.78;line-height:1.5}
.num2{font-size:60px;line-height:1;letter-spacing:-.02em}.num2 small{font-size:18px;opacity:.7;margin-left:6px}
ul{list-style:none}.plan li{display:grid;grid-template-columns:24px 1fr auto;gap:8px;font-size:17px;padding:6px 0;border-top:1px solid rgba(255,255,255,.1)}
.plan .st{font-size:13px;opacity:.6;white-space:nowrap}.st-running{color:#ffd79a}.st-running .st{opacity:1}.mk{opacity:.85}
.who p{font-size:20px;margin-bottom:12px;line-height:1.3}.who span{display:block;font-size:14px;opacity:.65}
.rest{font-size:34px;line-height:1.1;color:#ffd79a}.dot{display:inline-block;width:9px;height:9px;border-radius:50%%;background:#9fe0a8;margin-right:8px;box-shadow:0 0 12px #9fe0a8}
.dot.off{background:#c9c0b3;box-shadow:none}
</style><body><div class="bg"></div><div class="veil"></div><div class="wrap">
<header><h1>Музей сегодня</h1><div class="d">%s<br>Չկա, բայց կա</div></header>
<div class="g a"><div class="h">Площадки<i>%s</i></div><div class="big">+%s<small>за сутки</small></div>%s</div>
<div class="g b"><div class="h">Сайт<i>%s</i></div><div class="num2">%s<small>гостей</small></div><div class="kick" style="margin-top:12px">%s<br>%s<br>просмотров страниц %s</div></div>
<div class="g c"><div class="h">Ролик дня<i>%s</i></div><div class="lead">%s</div><div class="kick">%s<br>%s<br>%s</div></div>
<div class="g e"><div class="h">План на сегодня · <span style="text-transform:none;letter-spacing:.02em">%s</span><i>%s</i></div><ul class="plan">%s</ul></div>
<div class="g f"><div class="h">Сейчас<i>%s</i></div><div class="who"><p><span class="dot%s"></span>«C» — %s<span>%s</span></p><p><span class="dot%s"></span>«G» — %s<span>%s</span></p></div></div>
<div class="g k"><div class="h">Ждёт тебя<i>%s</i></div>%s</div>
</div></body></html>""" % (FACE, img, dateline(now), T['upd']['platforms'], num(p['day_total']), plat_rows(d), T['upd']['site'], s.get('visits', '—'), E(T['src']), shop_line(s), s.get('views', '—'),
                           T['upd']['video'], E(T['video_title']), E(T['video_state']), E(T['video_views']), E(T['video_next']), plan_head(d), T['upd']['plan'], plan_rows(d, 7),
                           T['upd']['c'], '' if d['c']['doing'] else ' off', E(T['c']), E(T['c2']), '' if d['g']['active'] else ' off', E(T['g']), E(T['g2']), T['upd']['narek'], narek_html(T))


# ---- V3 «Журнал с графиком» — простая версия (Нарек 11.12: «чтобы миллион цифр не было»)
# крупно: просмотры за сутки (одно число) и график роликов недели; площадки — одна строка;
# сайт — гости и продажи; ролик дня — тема и статус; «C» — одна строка; ждёт тебя. У блоков только «обновлено N назад».
STAGE_JS = """<script>(function(){
function fit(){var s=Math.min(innerWidth/1440,innerHeight/900),st=document.getElementById('stage');
st.style.transform='scale('+s+')';st.style.left=(innerWidth-1440*s)/2+'px';st.style.top=(innerHeight-900*s)/2+'px'}
function ago(ms){var m=Math.floor((Date.now()-ms)/60000);if(m<1)return'только что';if(m<60)return m+' мин назад';
var h=Math.floor(m/60);if(h<24)return h+' ч назад';return Math.floor(h/24)+' дн назад'}
function upd(){var a=document.querySelectorAll('[data-t]');for(var i=0;i<a.length;i++){var t=+a[i].getAttribute('data-t');if(t)a[i].textContent='обновлено '+ago(t)}}
fit();upd();addEventListener('resize',fit);setInterval(upd,60000)})()</script>"""


def upd_tag(t, now):
    """«обновлено N назад»: текст готов при сборке, на странице его пересчитывает скрипт по метке времени."""
    stamp = int(t.timestamp() * 1000) if t else 0
    return '<span class="u" data-t="%d">%s</span>' % (stamp, 'обновлено ' + ago(t, now) if t else 'нет данных')


def week_chart(d, w=800, h=210):
    """Столбики роликов недели, подпись — дата и тема; без цифр."""
    ch = d['platforms']['chart']
    if not ch: return '<p class="empty">за неделю роликов нет</p>'
    mx = max(x['total'] for x in ch) or 1
    n = len(ch); gap = 22; bw = min(110, (w - gap * (n - 1)) / n)
    x0 = (w - (bw * n + gap * (n - 1))) / 2
    ink = '#2a2420'; mute = '#6f6358'
    parts = ['<svg width="%d" height="%d" viewBox="0 0 %d %d">' % (w, h + 70, w, h + 70)]
    for i, x in enumerate(ch):
        bh = max(6, (h - 8) * x['total'] / mx); X = x0 + i * (bw + gap)
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="5" fill="#8a2c33" opacity="%s"/>' % (X, h - bh, bw, bh, '1' if i == n - 1 else '.62'))
        parts.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="17" fill="%s">%s</text>' % (X + bw / 2, h + 26, ink, E(x['date'])))
        for j, ln in enumerate(wrap2(short(x['topic']))):
            parts.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="15" fill="%s">%s</text>' % (X + bw / 2, h + 48 + 18 * j, mute, E(ln)))
    parts.append('<line x1="0" x2="%d" y1="%d" y2="%d" stroke="%s" stroke-opacity=".5"/></svg>' % (w, h, h, mute))
    return ''.join(parts)


def v3(d, T, base=None):
    base = base or FONTS
    face = FACE_T % (base, base, base)
    s = d['site']; p = d['platforms']; now = d['now']; v = d['video']
    pls = ' · '.join('%s <b>+%s</b>' % (E(x['name']), num(x['day'])) for x in p['list']) or 'нет данных'
    if v['where']:
        vstate = 'Вышел<br>' + E(', '.join(v['where']))
    elif v['sched']:
        vstate = 'Выйдет сегодня в %s<br>%s' % (v['sched_at'], E(', '.join(v['sched'])))
    else:
        vstate = 'ещё не вышел'
    cnow = d['c']['doing'] or (('ждёт лимита до ' + d['c']['next']) if d['c']['limit'] and d['c']['next'] else 'свободен')
    nar = d['narek']['items']
    nar_html = ('<ul>' + ''.join('<li>%s</li>' % E(x) for x in nar[:2]) + '</ul>') if nar else '<p class="rest">Ничего. Отдыхай.</p>'
    guests = s.get('visits'); sales = s.get('orders', 0) if guests is not None else None
    return """<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta http-equiv="refresh" content="300"><title>Չկա — музей сегодня</title><style>%s
html,body{background:#fbf6ea;color:#2a2420}#stage{position:absolute;width:1440px;height:900px;transform-origin:0 0;padding:52px 72px}
.top{display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:34px}
.k{font-size:15px;letter-spacing:.2em;text-transform:uppercase;color:#8a2c33;margin-bottom:8px}h1{font-size:50px;font-weight:500;letter-spacing:-.02em}
.row{display:grid;grid-template-columns:1.5fr 1fr;gap:64px}
h2{font-size:15px;letter-spacing:.18em;text-transform:uppercase;font-weight:600;color:#55493f;display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid rgba(42,36,32,.2);padding-bottom:9px;margin-bottom:18px}
.u{font-size:14px;color:#8a7d70;font-weight:400;letter-spacing:.02em;text-transform:none}
.n{font-size:150px;line-height:.9;letter-spacing:-.045em;font-weight:500}.cap{font-size:24px;color:#55493f;margin:10px 0 18px}
.pl{font-size:21px;color:#55493f;margin-bottom:38px}.pl b{color:#2a2420;font-weight:600}
.card{background:#fff;border-radius:3px;box-shadow:0 1px 2px rgba(42,36,32,.12),0 18px 40px -22px rgba(42,36,32,.45);padding:22px 28px;margin-bottom:22px}
.card h2{margin-bottom:14px}.lead{font-size:30px;line-height:1.15;margin-bottom:8px}.st{font-size:20px;color:#55493f}
.duo h2{flex-direction:column;gap:5px}.duo{display:grid;grid-template-columns:1fr 1fr;gap:24px}.mid{font-size:58px;letter-spacing:-.03em;line-height:1}.mid small{display:block;font-size:19px;letter-spacing:0;color:#6f6358;margin-top:6px}
.one{font-size:22px;line-height:1.3}
.wait ul{list-style:none;font-size:21px;line-height:1.35}.wait li{margin-bottom:4px}.rest{font-size:28px;font-style:italic;color:#8a2c33}
.empty{font-size:20px;color:#6f6358}
</style></head><body><div id="stage">
<div class="top"><div><div class="k">Չկա, բայց կա · музей сегодня</div><h1>%s</h1></div></div>
<div class="row"><div>
<h2>Просмотры роликов %s</h2>
<div class="n">+%s</div><div class="cap">за сутки</div>
<div class="pl">%s</div>
<h2>Ролики недели</h2>%s
</div><div>
<div class="card"><h2>Ролик дня %s</h2><div class="lead">%s</div><div class="st">%s</div></div>
<div class="duo"><div class="card"><h2>Сайт %s</h2><div class="mid">%s<small>гостей</small></div><div class="mid" style="margin-top:14px">%s<small>продаж</small></div></div>
<div class="card"><h2>«C» сейчас %s</h2><div class="one">%s</div></div></div>
<div class="card wait"><h2>Ждёт тебя %s</h2>%s</div>
</div></div></div>%s</body></html>""" % (face, dateline(now), upd_tag(p['updated'], now), num(p['day_total']), pls, week_chart(d),
                                          upd_tag(v['updated'], now), E(d['video']['today']['topic'] if d['video']['today'] else 'ролика сегодня нет'), vstate,
                                          upd_tag(s['updated'], now), guests if guests is not None else '—', sales if sales is not None else '—',
                                          upd_tag(d['c']['updated'], now), E(cnow),
                                          upd_tag(d['narek']['updated'], now) if nar else '', nar_html, STAGE_JS)


# ---- V4 «Луч»: тёмный зал, один луч на рисунок, текст в свете
def v4(d, T):
    s = d['site']; p = d['platforms']; now = d['now']
    img = '../../../tests/pogos-petros/frames/pogos_a.webp'
    done = sum(1 for i in d['plan']['items'] if i['state'] == 'done'); tot = len(d['plan']['items'])
    return """<!doctype html><html lang="ru"><meta charset="utf-8"><title>Չկա — музей сегодня</title><style>%s
body{background:#0f0d0c;color:#efe6d6}
.pic{position:fixed;right:-60px;top:0;width:820px;height:900px;background:url('%s') 40%% 50%%/cover;filter:grayscale(.35) contrast(1.05) brightness(.95);
-webkit-mask:radial-gradient(520px 640px at 58%% 44%%,#000 18%%,rgba(0,0,0,.5) 48%%,rgba(0,0,0,.12) 72%%,transparent 92%%);mask:radial-gradient(520px 640px at 58%% 44%%,#000 18%%,rgba(0,0,0,.5) 48%%,rgba(0,0,0,.12) 72%%,transparent 92%%)}
.beam{position:fixed;inset:0;background:radial-gradient(900px 620px at 16%% 30%%,rgba(255,226,170,.10),transparent 70%%),conic-gradient(from 200deg at 0 0,transparent 0 6deg,rgba(255,231,190,.05) 9deg,transparent 16deg)}
.wrap{position:relative;padding:48px 0 0 72px;width:820px}
.k{font-size:15px;letter-spacing:.32em;text-transform:uppercase;color:#c8a46a}
h1{font-size:30px;font-weight:400;margin:8px 0 24px;color:#cfc3b0}
.hero{font-size:132px;line-height:.86;letter-spacing:-.045em;font-weight:400;color:#fbf3e4}.hero small{display:block;font-size:22px;letter-spacing:.01em;color:#a99c88;margin-top:16px}
.pls{display:flex;gap:34px;margin:22px 0 24px}.pls div{font-size:15px;color:#a99c88;line-height:1.45}.pls b{display:block;font-size:26px;color:#efe6d6;font-weight:400}
.u{font-size:12px;color:#7d7262;margin-left:8px;letter-spacing:.04em;text-transform:none}
.line{display:grid;grid-template-columns:150px 1fr;gap:18px;padding:11px 0;border-top:1px solid rgba(239,230,214,.12);font-size:20px;line-height:1.35}
.line .t{font-size:13px;letter-spacing:.2em;text-transform:uppercase;color:#c8a46a;padding-top:5px}.line .s{display:block;font-size:15px;color:#a99c88}
.bar{height:3px;background:rgba(239,230,214,.12);margin-top:10px;width:360px;border-radius:2px}.bar i{display:block;height:3px;background:#c8a46a;border-radius:2px}
.side{position:fixed;right:64px;bottom:52px;width:400px;font-size:16px;color:#cfc3b0;line-height:1.5;text-align:right}
.side b{color:#fbf3e4;font-weight:400;font-size:24px;display:block;line-height:1.2;margin-bottom:6px}
.motto{position:fixed;right:64px;top:56px;font-size:20px;color:#a99c88;text-align:right;line-height:1.5}
.rest{font-size:20px;color:#c8a46a;font-style:italic}
</style><body><div class="pic"></div><div class="beam"></div>
<div class="motto">Չկա, բայց կա<br>chka.am</div>
<div class="wrap"><div class="k">Музей сегодня</div><h1>%s</h1>
<div class="hero">+%s<small>просмотров роликов за сутки · всего %s <span class="u">%s</span></small></div>
<div class="pls">%s</div>
<div class="line"><div class="t">Ролик дня</div><div>%s<span class="s">%s · %s</span><span class="s">%s</span></div></div>
<div class="line"><div class="t">Сайт</div><div>%s<span class="s">%s · %s</span><span class="s">%s</span></div></div>
<div class="line"><div class="t">День</div><div>Сделано %d из %d<div class="bar"><i style="width:%d%%"></i></div><span class="s" style="margin-top:8px">сейчас: %s<br>%s</span></div></div>
<div class="line"><div class="t">«G»</div><div>%s<span class="s">%s</span></div></div>
<div class="line"><div class="t">Ждёт тебя</div><div>%s<span class="s">%s</span></div></div>
</div>
<div class="side"><b>%s</b>%s</div>
</body></html>""" % (FACE, img, dateline(now), num(p['day_total']), num(p['total']), T['upd']['platforms'],
                     ''.join('<div><b>+%s</b>%s</div>' % (num(x['day']), E(x['name'])) for x in p['list']),
                     E(T['video_title']), E(T['video_state']), T['upd']['video'], E(T['video_views']),
                     site_line(s), E(T['src']), T['upd']['site'], shop_line(s),
                     done, tot, 100 * done // max(1, tot), E(T['c']), E(T['c2']),
                     E(T['g']), E(T['g2']), narek_html(T) if T['narek'] else '<span class="rest">ничего — отдыхай</span>', T['upd']['narek'],
                     E(T['video_next']), 'календарь роликов и очередь — ' + T['upd']['video'])


NOTES = {'V1': 'Музейный дневник — газетная полоса на бумаге сайта, три колонки',
         'V2': 'Стекло на ночном рисунке Погоса — шесть стеклянных карточек',
         'V3': 'Журнал с графиком — ролики по дням выхода, карточки справа',
         'V4': '«Луч» — тёмный зал, одно большое число, рисунок в луче света'}

SHOT_JS = r"""
import puppeteer from 'puppeteer';
const [,, ...files] = process.argv;
const opts = { headless: 'new', args: ['--hide-scrollbars', '--allow-file-access-from-files', '--force-device-scale-factor=1'] };
if (process.env.CHKA_CHROME) opts.executablePath = process.env.CHKA_CHROME;
const b = await puppeteer.launch(opts);
const pg = await b.newPage(); await pg.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
for (const f of files) { await pg.goto('file://' + f, { waitUntil: 'load' }); await pg.evaluate(() => document.fonts.ready); await new Promise(r => setTimeout(r, 400));
  const o = await pg.evaluate(() => ({ w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight }));
  if (o.h > 900 || o.w > 1440) console.log('OVERFLOW', f, JSON.stringify(o));
  await pg.screenshot({ path: f.replace(/\.html$/, '.png') }); }
await b.close();
"""


def render(d):
    OUT.mkdir(parents=True, exist_ok=True)
    T = texts(d)
    files = []
    for k, fn in (('V1', v1), ('V2', v2), ('V3', v3), ('V4', v4)):
        f = OUT / (k + '.html'); f.write_text(fn(d, T), encoding='utf-8'); files.append(str(f))
    js = OUT / '_shot.mjs'; js.write_text(SHOT_JS, encoding='utf-8')
    env = dict(os.environ, NODE_PATH=str(ROOT / 'node_modules'))
    r = subprocess.run(['node', str(js)] + files, cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=180)
    if r.returncode: print(r.stderr[-2000:]); return 1
    if r.stdout.strip(): print(r.stdout.strip())
    compare()
    return 0


def compare():
    from PIL import Image, ImageDraw, ImageFont
    W, H, pad, cap = 1440, 900, 28, 64
    sc = 0.5
    cw, chh = int(W * sc), int(H * sc)
    im = Image.new('RGB', (pad * 3 + cw * 2, pad * 3 + (chh + cap) * 2), '#f1e6cf')
    dr = ImageDraw.Draw(im)
    fp = '/System/Library/Fonts/Supplemental/Georgia.ttf'
    try: fb, fs = ImageFont.truetype(fp, 26), ImageFont.truetype(fp, 18)
    except Exception: fb = fs = ImageFont.load_default()
    for i, k in enumerate(('V1', 'V2', 'V3', 'V4')):
        x = pad + (i % 2) * (cw + pad); y = pad + (i // 2) * (chh + cap + pad)
        t = Image.open(OUT / (k + '.png')).convert('RGB').resize((cw, chh), Image.LANCZOS)
        im.paste(t, (x, y + cap))
        dr.text((x, y + 4), k, fill='#8a2c33', font=fb)
        dr.text((x + 52, y + 10), NOTES[k], fill='#2a2420', font=fs)
    im.save(OUT / 'compare.jpg', quality=90)


IDLE_DIR = Path.home() / 'chka-helper' / 'idle'
SHOT_ONE = r"""
import puppeteer from 'puppeteer';
const [,, f, out, w, h] = process.argv;
const opts = { headless: 'new', args: ['--hide-scrollbars', '--allow-file-access-from-files', '--force-device-scale-factor=1'] };
if (process.env.CHKA_CHROME) opts.executablePath = process.env.CHKA_CHROME;
const b = await puppeteer.launch(opts);
const pg = await b.newPage(); await pg.setViewport({ width: +w, height: +h, deviceScaleFactor: 1 });
await pg.goto('file://' + f, { waitUntil: 'load' }); await pg.evaluate(() => document.fonts.ready); await new Promise(r => setTimeout(r, 2000));
await pg.screenshot({ path: out }); await b.close();
"""


def build(shot=None, size=(1440, 900)):
    """Боевая страница: ~/chka-helper/idle/index.html. Только файлы проекта: без сети и ИИ.
    С B30 — tools/idle_tech.py: постоянная оболочка index.html (без meta refresh) + data.js, который она подгружает раз в минуту
    и меняет содержимое на месте (против белого экрана). Если idle_tech упал или CHKA_IDLE_OLD=1 — прежний путь:
    idle_simple (B15) → idle_todo → V3, страница с meta refresh."""
    IDLE_DIR.mkdir(parents=True, exist_ok=True)
    try:   # попросить помощника обновить время сдач Агентов 1/2 с Диска (к следующей сборке)
        (Path.home() / 'chka-helper' / 'inbox' / 'duet-scan').touch()
    except Exception:
        pass
    f = IDLE_DIR / 'index.html'
    old = IDLE_DIR / 'index-s10-image.html'
    if f.exists() and not old.exists() and 'meta http-equiv="refresh"' not in f.read_text(encoding='utf-8', errors='replace') \
            and 'window.__board' not in f.read_text(encoding='utf-8', errors='replace'):
        f.rename(old)   # картинка-заставка s10 — не удаляем, откладываем рядом
    fonts = (ROOT / 'engine' / 'fonts').as_uri() + '/'
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    done = False
    if os.environ.get('CHKA_IDLE_OLD') != '1':
        try:
            import idle_tech
            idle_tech.publish(IDLE_DIR, idle_tech.collect(), fonts)
            done = True
        except Exception as e:
            print('idle_tech:', e)
            # 146: прежние виды (idle_simple, idle_todo, V3) сами делают выводы и держат имена агентов в коде — подменять ими правду нельзя.
            # Оставляем прежнюю страницу: она сама покраснеет «данные устарели», и сторож увидит ошибку в журнале заставки.
            print('НЕ собрано (idle_tech упал) — страница прежняя', dt.datetime.now().strftime('%H:%M:%S'))
            return 1
    if not done:
        d = collect()
        html_ = None
        if os.environ.get('CHKA_IDLE_OLD') != '1':   # B15: простой вид в один экран
            try:
                import idle_simple
                html_ = idle_simple.render(idle_simple.collect(d['now']), fonts)
            except Exception as e:
                print('idle_simple:', e)
        if html_ is None:
            try:
                import idle_todo
                html_ = idle_todo.render(d, fonts)
            except Exception as e:   # запасной вид — прежний V3
                print('idle_todo:', e); html_ = v3(d, None, base=fonts)
        tmp = IDLE_DIR / ('.index.html.%d.tmp' % os.getpid())
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(html_); fh.flush(); os.fsync(fh.fileno())
        os.replace(tmp, f)
    print('собрано', f, dt.datetime.now().strftime('%H:%M:%S'))
    if shot:
        out = Path(shot); out.parent.mkdir(parents=True, exist_ok=True)
        js = out.parent / '_shot_one.mjs'; js.write_text(SHOT_ONE, encoding='utf-8')
        r = subprocess.run(['node', str(js), str(f), str(out), str(size[0]), str(size[1])], cwd=str(ROOT),
                           env=dict(os.environ, NODE_PATH=str(ROOT / 'node_modules')), capture_output=True, text=True, timeout=120)
        if r.returncode: print(r.stderr[-1500:]); return 1
        print('снимок', out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--data', action='store_true'); ap.add_argument('--variants', action='store_true')
    ap.add_argument('--build', action='store_true', help='собрать ~/chka-helper/idle/index.html')
    ap.add_argument('--shot', help='с --build: снимок страницы в этот png')
    ap.add_argument('--size', default='1440x900', help='размер окна снимка, ШxВ')
    a = ap.parse_args(argv)
    if a.build:
        return build(a.shot, tuple(int(x) for x in a.size.split('x')))
    d = collect()
    if a.data or not a.variants:
        print(json.dumps(d, ensure_ascii=False, indent=1, default=lambda o: o.strftime('%Y-%m-%d %H:%M') if isinstance(o, dt.datetime) else str(o)))
    if a.variants: return render(d)
    return 0


if __name__ == '__main__':
    sys.exit(main())
