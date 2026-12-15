#!/usr/bin/env python3
"""«Музей сегодня» v6 (B15): простая заставка в один экран, без прокрутки, без вкладок и графиков.

Что на странице и больше ничего:
  1. просмотры за сутки по площадкам (крупно «+N за сутки», мелко «всего N») — report/digest/<день>.md, «## Просмотры роликов»;
  2. гости сайта и продажи — тот же digest, «## Сайт и лавка»;
  3. агенты «C», «G», Duet 1, Duet 2 — только имя и кружок: зелёный мигающий = работает, красный = ждёт/стоит/нет данных.
     «C» — _private/runs/_runner.out (старт без «готово», свежий лог захода); «G» — ~/chka-helper/helper.log («G старт» без «код») и
     _private/google-jobs.json (активное задание); Duet 1/2 — свежий файл в _private/duet-in/ (префикс A… — Duet 1, B… — Duet 2);
  4. главные цели, 3–5 строк — _private/todo.json, ключ "goals_simple";
  5. мелко внизу «обновлено N мин назад».
Только файлы проекта: без сети и без ИИ. Вызывается из tools/idle_board.py build(); прежние idle_todo/V3 — запасной путь.

  python3 tools/idle_simple.py --sample out.html   # страница на примерных данных (для превью)
  python3 tools/idle_simple.py --data              # что собрано из файлов (JSON)
"""
import re, sys, json, html, argparse, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / '_private'
HELPER_LOG = Path.home() / 'chka-helper' / 'helper.log'
E = html.escape

PLAT_ORDER = ['tiktok', 'youtube', 'instagram', 'facebook']      # ровно по плитке на платформу, без сумм-миксов
PLAT_NAME = {'tiktok': 'TikTok', 'youtube': 'YouTube', 'instagram': 'Instagram', 'facebook': 'Facebook'}
PLAT_ALIAS = {'instagram+facebook': 'instagram'}                   # старые сводки: кросспост Meta — одно число, считаем как Instagram
LIVE_MIN = 20                                                      # «работает», если след. работы свежее стольки минут (G — LIVE_G_MIN)
LIVE_G_MIN = 90
CARD_ORDER = ['c', 'g', 'duet1', 'duet2']
CARD_NAME = {'c': 'C', 'g': 'G', 'duet1': 'Duet 1', 'duet2': 'Duet 2'}
GOAL_ICON = {'now': '●', 'next': '○', 'later': '–', 'done': '✓'}
GOAL_WORD = {'now': 'сейчас', 'next': 'дальше', 'later': 'потом', 'done': 'сделано'}
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
WEEKDAYS = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']


# ---------------------------------------------------------------- чтение
def rd(p):
    try: return Path(p).read_text(encoding='utf-8', errors='replace')
    except Exception: return ''


def jload(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return d


def mtime(p):
    try: return dt.datetime.fromtimestamp(Path(p).stat().st_mtime)
    except Exception: return None


def tail(p, n=20000):
    try:
        with open(p, 'rb') as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - n)); return f.read().decode('utf-8', 'replace').splitlines()
    except Exception: return []


def digits(s):
    d = re.sub(r'\D', '', s or '')
    return int(d) if d else None


def section(text, title):
    """Строки раздела «## title» до следующего «## »."""
    out, on = [], False
    for l in text.splitlines():
        if l.startswith('## '):
            on = l[3:].strip().lower().startswith(title.lower()); continue
        if on: out.append(l)
    return out


def digest_file(now, root=ROOT):
    """Сегодняшняя сводка (выходит утром), до неё — вчерашняя."""
    for dd in (now.date(), now.date() - dt.timedelta(days=1)):
        f = root / 'report' / 'digest' / (dd.isoformat() + '.md')
        if f.exists(): return f
    return None


def parse_views(text):
    """«- tiktok: всего 61 261, за сутки +1524» → [{'key','name','total','day'}] по PLAT_ORDER; старый ключ instagram+facebook сливается в instagram."""
    by = {}
    for l in section(text, 'Просмотры роликов'):
        m = re.match(r'\s*-\s*([\w+]+)\s*:\s*всего\s+([\d\s\u00a0\u202f]+?)(?:,\s*за сутки\s*([+\-−]?\s*[\d\s\u00a0\u202f]+))?\s*$', l)
        if not m: continue
        k = PLAT_ALIAS.get(m[1].lower(), m[1].lower())
        day = None
        if m[3] is not None:
            day = digits(m[3]); day = -day if re.match(r'\s*[\-−]', m[3]) else day
        tot = digits(m[2]) or 0
        if k in by:
            o = by[k]; o['total'] += tot
            o['day'] = None if o['day'] is None and day is None else (o['day'] or 0) + (day or 0)
        else:
            by[k] = {'key': k, 'name': PLAT_NAME.get(k, k.capitalize()), 'total': tot, 'day': day}
    return [by[k] for k in PLAT_ORDER if k in by] + [v for k, v in by.items() if k not in PLAT_ORDER]


def parse_site(text):
    """Гости вчера и продажи за сутки из «## Сайт и лавка»."""
    t = '\n'.join(section(text, 'Сайт и лавка'))
    r = {}
    m = re.search(r'Сайт за (\d{4}-\d\d-\d\d)[^:]*:\s*визитов ([\d\s\u00a0\u202f]+)', t)
    if m: r['day'] = dt.date.fromisoformat(m[1]); r['guests'] = digits(m[2])
    m = re.search(r'Заказы Polar за сутки:\s*(\d+).*?сумма ([^,\n]+(?:,\d+)?)', t)
    if m: r['orders'] = int(m[1]); r['sum'] = m[2].strip()
    return r


def runner_state(lines):
    """«C» по хвосту _private/runs/_runner.out: работает (есть заход со «старт» без «готово») / ждёт лимита / свободен.
    Обе дорожки (обычная и fast) считаются отдельно; «лимит» закрывает только обычную."""
    open_, last = {}, None
    for l in lines:
        m = re.match(r'(\d\d:\d\d) (fast )?(старт|готово)\s+(\S+)', l)
        if m:
            last = l
            if m[3] == 'старт': open_[m[4]] = (m[1], bool(m[2]))
            else: open_.pop(m[4], None)
        elif 'лимит' in l:
            last = l
            open_ = {k: v for k, v in open_.items() if v[1]}
    if last is None: return None
    if open_:
        name, (at, _) = list(open_.items())[-1]
        return {'state': 'busy', 'what': name, 'at': at, 'open': list(open_)}
    at = last[:5] if re.match(r'\d\d:\d\d', last) else ''
    return {'state': 'limit' if 'лимит' in last else 'free', 'what': None, 'at': at}


def helper_state(lines):
    """«G» по ~/chka-helper/helper.log: последняя строка «G старт …» (работает), «G … код=…»/«G готово» (свободен) или общий «лимит».
    'ts' — время ближайшей строки-заголовка «ГГГГ-ММ-ДД ЧЧ:ММ:СС» выше (у строк G своего времени нет)."""
    for i in range(len(lines) - 1, -1, -1):
        l = lines[i]
        if not re.search(r'\bG\b', l): continue
        tm = re.search(r'(\d\d:\d\d)', l); at = tm[1] if tm else ''
        ts = None
        for j in range(i, -1, -1):
            mm = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)', lines[j])
            if mm: ts = dt.datetime.fromisoformat(mm[1]); break
        if 'лимит' in l:
            if 'на основном аккаунте' in l or 'второй аккаунт' in l: continue
            return {'state': 'limit', 'what': None, 'at': at, 'ts': ts}
        if re.search(r'\bG\s+(код|готово)\b|\bкод=\d+', l): return {'state': 'free', 'what': None, 'at': at, 'ts': ts}
        m = re.search(r'\bG\s+старт\b[:\s]*(.*)$', l)
        if m: return {'state': 'busy', 'what': m[1].strip(' —-:') or None, 'at': at, 'ts': ts}
    return None


def fresh(t, now, minutes):
    return bool(t) and 0 <= (now - t).total_seconds() <= minutes * 60


def c_working(root, now, st):
    """«C» работает: в раннере есть незакрытый заход, и след. жив — время «старт» в пределах LIVE_MIN минут
    либо свежий файл runs/<заход>.log|.part|.task."""
    if not st or st['state'] != 'busy': return False
    for name in st.get('open', []):
        for ext in ('.log', '.part'):
            if fresh(mtime(root / '_private' / 'runs' / (name + ext)), now, LIVE_MIN): return True
    m = re.match(r'(\d\d):(\d\d)', st.get('at') or '')
    if m:
        t = dt.datetime.combine(now.date(), dt.time(int(m[1]), int(m[2])))
        if t > now: t -= dt.timedelta(days=1)
        return fresh(t, now, LIVE_MIN)
    return False


def g_working(root, now, st):
    """«G» работает: в helper.log последняя запись G — «старт» не старше LIVE_G_MIN минут, либо в google-jobs.json есть
    незавершённое задание, поставленное не раньше LIVE_G_MIN минут назад."""
    if st and st['state'] == 'busy' and fresh(st.get('ts'), now, LIVE_G_MIN): return True
    jobs = (jload(root / '_private' / 'google-jobs.json', {}) or {}).get('jobs', [])
    for j in jobs:
        if j.get('status') in ('done', 'failed', 'collected', 'cancelled'): continue
        try: t = dt.datetime.fromisoformat(str(j.get('submittedAt', '')).replace('Z', '+00:00')).astimezone().replace(tzinfo=None)
        except Exception: continue
        if fresh(t, now, LIVE_G_MIN): return True
    return False


def duet_working(root, now, which):
    """Duet 1 / Duet 2: в _private/duet-in/ свежий файл (изменён не больше LIVE_MIN·2 минут назад); префикс имени A… → Duet 1, B… → Duet 2."""
    pref = {'duet1': 'A', 'duet2': 'B'}[which]
    try: files = [f for f in (root / '_private' / 'duet-in').iterdir() if f.is_file() and f.name[:1].upper() == pref]
    except Exception: return False
    return any(fresh(mtime(f), now, LIVE_MIN * 2) for f in files)


def agents(now, root=ROOT, helper_log=HELPER_LOG):
    """Четыре карточки: имя и working (True — зелёный мигающий кружок; False — красный). Нет данных = False."""
    work = {'c': False, 'g': False, 'duet1': False, 'duet2': False}
    try: work['c'] = c_working(root, now, runner_state(tail(root / '_private' / 'runs' / '_runner.out')))
    except Exception: pass
    try: work['g'] = g_working(root, now, helper_state(tail(helper_log, 60000)))
    except Exception: pass
    for k in ('duet1', 'duet2'):
        try: work[k] = duet_working(root, now, k)
        except Exception: pass
    return {'cards': [{'id': k, 'name': CARD_NAME[k], 'working': work[k]} for k in CARD_ORDER]}


def goals(root=ROOT):
    t = jload(root / '_private' / 'todo.json', {}) or {}
    g = [x for x in (t.get('goals_simple') or []) if isinstance(x, dict) and x.get('t')]
    return [{'t': x['t'], 's': x.get('s') if x.get('s') in GOAL_ICON else 'next'} for x in g][:5]


def collect(now=None, root=ROOT, helper_log=HELPER_LOG):
    now = now or dt.datetime.now()
    f = digest_file(now, root)
    text = rd(f) if f else ''
    return {'now': now, 'digest': f.name if f else None, 'views': parse_views(text), 'site': parse_site(text),
            'agents': agents(now, root, helper_log), 'goals': goals(root)}


def sample(now=None):
    """Примерные данные (для превью и тестов)."""
    now = now or dt.datetime(2026, 12, 12, 19, 40)
    return {
        'now': now, 'digest': '2026-12-12.md',
        'views': [{'key': 'tiktok', 'name': 'TikTok', 'total': 61261, 'day': 1524},
                  {'key': 'youtube', 'name': 'YouTube', 'total': 18930, 'day': 412},
                  {'key': 'instagram', 'name': 'Instagram', 'total': 9874, 'day': 236},
                  {'key': 'facebook', 'name': 'Facebook', 'total': 692, 'day': 0}],
        'site': {'day': now.date() - dt.timedelta(days=1), 'guests': 214, 'orders': 2, 'sum': '$18'},
        'agents': {'cards': [{'id': 'c', 'name': 'C', 'working': True}, {'id': 'g', 'name': 'G', 'working': False},
                             {'id': 'duet1', 'name': 'Duet 1', 'working': True}, {'id': 'duet2', 'name': 'Duet 2', 'working': False}]},
        'goals': [{'t': 'Ролик каждый день в 20:00 на всех площадках', 's': 'now'},
                  {'t': 'Первые деньги: ролики для кафе Еревана', 's': 'now'},
                  {'t': 'Лавка: три новых цифровых товара', 's': 'next'},
                  {'t': 'Заявка на грант Гюльбенкяна', 's': 'later'},
                  {'t': 'Заставка «Музей сегодня» без прокрутки', 's': 'done'}],
    }


# ---------------------------------------------------------------- вёрстка
def num(x): return '{:,}'.format(int(x)).replace(',', ' ')


def plural(n, one, few, many):
    n = abs(int(n)) % 100
    if 11 <= n <= 19: return many
    return one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many


def day_word(d, now):
    if d == now.date(): return 'сегодня'
    if d == now.date() - dt.timedelta(days=1): return 'вчера'
    return '%d %s' % (d.day, MONTHS[d.month - 1])


def view_tile(v):
    """Одна плитка на платформу: «за сутки» крупно, «всего» мелко. Отрицательный прирост — ошибка сбора, не показываем."""
    if v.get('day') is None:
        big, per, small = '—', 'прирост — со второго дня', 'всего ' + num(v['total'])
    elif v['day'] < 0:
        big, per, small = '—', 'сбор цифр не сошёлся', 'всего ' + num(v['total'])
    else:
        big, per, small = '+' + num(v['day']), 'за сутки', 'всего ' + num(v['total'])
    return tile(v['name'], big, per, small)


def tile(name, big, per, small, cls=''):
    """Плитка: четыре строки одной сетки (название, цифра, подпись, «всего»), одинаковые во всех плитках; цифры по левому краю одной линией."""
    if len(big) > 6: cls += ' long'      # «+11 559» и длиннее — кегль меньше, чтобы цифра не обрезалась
    return ('<div class="tile%s"><p class="lab">%s</p><p class="big">%s</p><p class="per">%s</p><p class="sub">%s</p></div>'
            % (cls, E(name) or '&nbsp;', E(big), E(per), E(small) if small else '&nbsp;'))


def view_tiles(views):
    """Ровно четыре плитки — TikTok, YouTube, Instagram, Facebook; нет платформы в сводке — плитка «нет в сводке»."""
    by = {v['key']: v for v in views}
    return ''.join(view_tile(by[k]) if k in by else tile(PLAT_NAME[k], '—', 'нет в сводке', '') for k in PLAT_ORDER)


def site_tile(s, now):
    if s.get('guests') is None:
        return tile('Сайт', '—', 'гостей нет в сводке', '', ' site')
    g = s['guests']
    when = day_word(s['day'], now) if s.get('day') else ''
    sold = ('заказов %d · %s' % (s['orders'], s.get('sum', ''))) if s.get('orders') is not None else 'продажи: нет данных'
    return tile('Сайт', num(g), ('%s %s' % (plural(g, 'гость', 'гостя', 'гостей'), when)).strip(), sold, ' site')


def card(c):
    """Агент: только имя и кружок. Зелёный мигающий — работает; красный — ждёт/стоит/нет данных."""
    on = bool(c.get('working'))
    return ('<div class="agent %s" role="img" aria-label="%s: %s"><b class="dot"></b><span>%s</span></div>'
            % ('on' if on else 'off', E(c['name']), 'работает' if on else 'ждёт', E(c['name'])))


def goals_html(gs):
    if not gs: return '<li class="g-next"><i>○</i><span>целей нет в todo.json</span></li>'
    return ''.join('<li class="g-%s"><i>%s</i><span>%s</span><em>%s</em></li>'
                   % (g['s'], GOAL_ICON[g['s']], E(g['t']), GOAL_WORD[g['s']]) for g in gs)


def render(d, fonts=None):
    """HTML одной страницы. Вёрстка на 1920×1080 (вид C «Галерея»: тёплая стена, паспарту, засечный шрифт, тёмно-красный акцент);
    на любом экране страница целиком масштабируется от размера окна — по ширине, но не выше высоты, — так что прокрутки нет никогда."""
    now = d['now']
    built = now.strftime('%Y-%m-%dT%H:%M:%S')
    face = ''
    if fonts:
        face = ''.join("@font-face{font-family:'Chka Serif';src:url('%s%s') format('woff2');unicode-range:%s;font-weight:400 700}" % (fonts, f, r)
                       for f, r in (('NotoSerif-cyrillic.woff2', 'U+0400-045F,U+0490-0491,U+2116'),
                                    ('NotoSerif-latin.woff2', 'U+0000-00FF,U+2000-206F,U+20AC,U+2212'),
                                    ('NotoSerifArmenian-armenian.woff2', 'U+0530-058F')))
    cards = ''.join(card(c) for c in d['agents']['cards'])
    date = '%s, %d %s' % (WEEKDAYS[now.weekday()], now.day, MONTHS[now.month - 1])
    goals = [g for g in d['goals'] if g['s'] != 'done'][:GOALS_SHOWN] or d['goals'][:1]
    return PAGE % {'face': face, 'css': CSS % PAL, 'date': E(date), 'tiles': view_tiles(d['views']), 'site': site_tile(d['site'], now),
                   'cards': cards, 'goals': goals_html(goals), 'built': built, 'hm': now.strftime('%H:%M'),
                   'W': STAGE[0], 'H': STAGE[1]}


# Вид C «Галерея» (content/remotion/src/kit/looks/look-C.tsx): стена #EFECE6 со светом сверху, тушь #1E1B18, приглушённый #655E56,
# акцент #8E3B2E, плашка почти белая, волосяная линия rgba(0,0,0,.12), тени стены. Цвета текста проверены на контраст (t_contrast).
STAGE = (1920, 1080)
GOALS_SHOWN = 4          # сделанные цели не показываем: «убрать лишнее, а не уменьшать шрифт»
PAL = {'page': '#efece6', 'wall_hi': '#f7f5f0', 'wall_lo': '#e1ddd4', 'tile': '#fffdf9', 'site': '#fbf6ee',
       'ink': '#1e1b18',      # основной текст и цифры
       'ink2': '#5a534b',     # второстепенный (подписи, «всего»)
       'acc': '#8e3b2e',      # «за сутки», значки целей
       'ok': '#1f8a4c', 'stop': '#c0392b', 'line': 'rgba(0,0,0,.12)'}
TEXT_ON = {'ink': 7, 'ink2': 4.5, 'acc': 4.5}   # цвет текста → минимальный контраст к фону плиток и стены

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%%;height:100%%;overflow:hidden;background:%(page)s}
body{font-family:'Chka Serif','Noto Serif','DejaVu Serif',serif;color:%(ink)s;line-height:1.35;-webkit-font-smoothing:antialiased;
  background:radial-gradient(ellipse at 50%% 12%%,%(wall_hi)s 0%%,%(page)s 48%%,%(wall_lo)s 100%%)}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;padding:72px 112px 0;transform-origin:0 0}
header{display:flex;align-items:baseline;justify-content:space-between;height:72px}
h1{font-size:52px;font-weight:600;line-height:1.3;letter-spacing:.005em}
h1 b{font-weight:600;color:%(acc)s}
.date{font-size:30px;color:%(ink2)s}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:36px;margin-top:44px;height:300px}
.tile{display:grid;grid-template-rows:40px 118px 38px 36px;align-content:center;justify-items:start;row-gap:6px;
  background:%(tile)s;border:1px solid %(line)s;border-radius:6px;padding:0 32px;box-shadow:0 1px 2px rgba(40,30,20,.22),0 12px 22px rgba(40,30,20,.12),0 40px 70px rgba(40,30,20,.12);min-width:0}
.tile.long .big{font-size:80px}
.tile.site{background:%(site)s}
.tile p{width:100%%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lab{font-size:30px;font-weight:600;line-height:40px;letter-spacing:.02em}
.big{font-size:104px;font-weight:700;line-height:118px;letter-spacing:-.01em;font-variant-numeric:lining-nums tabular-nums}
.per{font-size:28px;line-height:38px;color:%(acc)s;font-weight:600}
.sub{font-size:28px;line-height:36px;color:%(ink2)s;font-variant-numeric:lining-nums tabular-nums}
.agents{display:grid;grid-template-columns:repeat(4,1fr);gap:36px;margin-top:36px;height:96px}
.agent{display:flex;align-items:center;gap:22px;padding:0 32px;background:%(tile)s;border:1px solid %(line)s;border-radius:6px;
  box-shadow:0 1px 2px rgba(40,30,20,.22),0 8px 16px rgba(40,30,20,.10);font-size:34px;font-weight:600;min-width:0}
.dot{flex:0 0 26px;width:26px;height:26px;border-radius:50%%;background:%(stop)s;box-shadow:0 0 0 6px rgba(192,57,43,.16)}
.agent.on .dot{background:%(ok)s;box-shadow:0 0 0 6px rgba(31,138,76,.18);animation:blink 1.4s ease-in-out infinite}
@keyframes blink{0%%,100%%{opacity:1}50%%{opacity:.25}}
.lower{display:grid;grid-template-columns:repeat(4,1fr);gap:36px;margin-top:36px;height:348px}
.lower .tile{height:348px}
.goals{grid-column:2 / span 3;background:%(tile)s;border:1px solid %(line)s;border-radius:6px;padding:32px 40px;box-shadow:0 1px 2px rgba(40,30,20,.22),0 12px 22px rgba(40,30,20,.12),0 40px 70px rgba(40,30,20,.12);overflow:hidden;min-width:0}
.goals h2{font-size:30px;font-weight:600;line-height:1.3;letter-spacing:.02em}
.goals ul{list-style:none;margin-top:6px}
.goals li{display:flex;align-items:baseline;font-size:28px;line-height:1.35;padding:12px 0;border-bottom:1px solid %(line)s}
.goals li:last-child{border-bottom:0}
.goals i{font-style:normal;flex:0 0 40px;color:%(acc)s}
.goals span{flex:1 1 auto;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.goals em{font-style:normal;font-size:22px;color:%(ink2)s;margin-left:16px;white-space:nowrap}
.goals .g-next i,.goals .g-later i{color:%(ink2)s}
footer{position:absolute;left:112px;right:112px;bottom:28px;font-size:22px;line-height:1.3;color:%(ink2)s;text-align:right}
"""

PAGE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="300">
<meta name="viewport" content="width=device-width">
<title>Музей сегодня</title>
<style>%(face)s%(css)s</style></head>
<body><div id="stage">
<header><h1>Музей <b>сегодня</b></h1><p class="date">%(date)s</p></header>
<section class="tiles">%(tiles)s</section>
<section class="agents">%(cards)s</section>
<section class="lower">
%(site)s
<div class="goals"><h2>Главные цели</h2><ul>%(goals)s</ul></div>
</section>
<footer id="upd" data-built="%(built)s">обновлено в %(hm)s</footer>
</div>
<script>
(function(){
  var s=document.getElementById('stage'),W=%(W)d,H=%(H)d;
  function fit(){var k=Math.min(innerWidth/W,innerHeight/H);
    s.style.transform='translate('+Math.max(0,(innerWidth-W*k)/2)+'px,'+Math.max(0,(innerHeight-H*k)/2)+'px) scale('+k+')';}
  addEventListener('resize',fit);fit();
  var u=document.getElementById('upd'),b=new Date(u.dataset.built);
  function tick(){var m=Math.floor((Date.now()-b)/60000);
    u.textContent=m<1?'обновлено только что':'обновлено '+m+' мин назад';}
  tick();setInterval(tick,30000);
})();
</script>
</body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--sample', help='записать страницу на примерных данных в этот файл')
    ap.add_argument('--data', action='store_true')
    a = ap.parse_args(argv)
    fonts = (ROOT / 'engine' / 'fonts').as_uri() + '/'
    if a.sample:
        Path(a.sample).write_text(render(sample(), fonts), encoding='utf-8'); print('записано', a.sample); return 0
    d = collect()
    print(json.dumps(d, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
