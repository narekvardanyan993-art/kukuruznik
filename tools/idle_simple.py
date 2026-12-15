#!/usr/bin/env python3
"""«Музей сегодня» v6 (B15): простая заставка в один экран, без прокрутки, без вкладок и графиков.

Что на странице и больше ничего:
  1. просмотры за сутки по площадкам (крупно «+N за сутки», мелко «всего N») — report/digest/<день>.md, «## Просмотры роликов»;
  2. гости сайта и продажи — тот же digest, «## Сайт и лавка»;
  3. агенты «C», «G», «Агент 1», «Агент 2» — значок (Claude / Google), имя и кнопка: зелёный мигающий = работает, красный = ждёт/стоит/нет данных.
     «C» — _private/runs/_runner.out (старт без «готово», свежий лог захода); «G» — ~/chka-helper/helper.log («G старт» без «код») и
     _private/google-jobs.json (активное задание); Duet 1/2 — свежий файл в _private/duet-in/ (префикс A… — Duet 1, B… — Duet 2);
  4. главные дела — _private/backlog.md, «## СЕЙЧАС», первые 5 строк «- [ ]», только «ЧТО» (нет файла/раздела — блок скрыт);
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

META = 'instagram+facebook'
PLAT_ORDER = ['tiktok', 'youtube', META]                           # три плитки: Meta в сборе статистики — одна строка «instagram+facebook»
PLAT_NAME = {'tiktok': 'TikTok', 'youtube': 'YouTube', META: 'Instagram + Facebook'}
PLAT_ALIAS = {'instagram': META, 'facebook': META}                 # любые ключи Meta сливаются в одну плитку
LIVE_MIN = 20                                                      # «работает», если след. работы свежее стольки минут (G — LIVE_G_MIN)
LIVE_G_MIN = 90
CARD_ORDER = ['c', 'g', 'duet1', 'duet2']
CARD_NAME = {'c': 'C', 'g': 'G', 'duet1': 'Агент 1', 'duet2': 'Агент 2'}      # Агент 1/2 = Duet 1/2 (внутренние id остались)

def _claude_icon():
    """Значок Claude: 12 лучей-«искр» разной длины из центра, цвет #d97757 (простой SVG, без загрузки)."""
    import math
    ln = [19, 13, 17, 12, 19, 13, 17, 12, 18, 13, 17, 12]
    r = ''.join('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (24 + 4 * math.cos(a), 24 + 4 * math.sin(a), 24 + L * math.cos(a), 24 + L * math.sin(a))
                for a, L in ((i * math.pi / 6 - math.pi / 2, ln[i]) for i in range(12)))
    return '<svg viewBox="0 0 48 48" aria-hidden="true"><g stroke="#d97757" stroke-width="5.2" stroke-linecap="round">%s</g></svg>' % r


ICON_CLAUDE = _claude_icon()
ICON_GOOGLE = ('<svg viewBox="0 0 48 48" aria-hidden="true">'
               '<path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>'
               '<path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>'
               '<path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>'
               '<path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>')
CARD_ICON = {'c': ICON_CLAUDE, 'g': ICON_GOOGLE, 'duet1': ICON_CLAUDE, 'duet2': ICON_CLAUDE}   # C и оба агента — Claude, G — Google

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


def short_what(t, n=64):
    """«ЧТО» коротко: без номеров в скобках «(104)», хвост после « — » отрезан, длинное — по слову с «…»."""
    t = re.sub(r'\s*\(\d+\)', '', t).split(' — ')[0].strip()
    if len(t) > n: t = t[:n].rsplit(' ', 1)[0].rstrip(' ,:;') + '…'
    return t


def parse_backlog(text, limit=5):
    """Первые строки «- [ ]» раздела «## СЕЙЧАС» из _private/backlog.md → [{'t': ЧТО, 's': …}]. Формат: ДАТА | КТО | ЧТО | откуда | вернуться к.
    Нет раздела или строк — пустой список (блок на заставке скрыт). Первое дело — «сейчас», остальные — «дальше»."""
    sec = section(text, 'СЕЙЧАС')
    out = []
    for ln in sec:
        m = re.match(r'\s*-\s*\[ \]\s*(.+)$', ln)
        if not m: continue
        parts = [x.strip() for x in m[1].split('|')]
        what = short_what(parts[2] if len(parts) >= 3 else parts[-1])
        if what: out.append({'t': what, 's': 'now' if not out else 'next'})
        if len(out) >= limit: break
    return out


def goals(root=ROOT):
    return parse_backlog(rd(root / '_private' / 'backlog.md'))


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
                  {'key': META, 'name': 'Instagram + Facebook', 'total': 10566, 'day': 236}],
        'site': {'day': now.date() - dt.timedelta(days=1), 'guests': 214, 'orders': 2, 'sum': '$18'},
        'agents': {'cards': [{'id': 'c', 'name': 'C', 'working': True}, {'id': 'g', 'name': 'G', 'working': False},
                             {'id': 'duet1', 'name': 'Агент 1', 'working': True}, {'id': 'duet2', 'name': 'Агент 2', 'working': False}]},
        'goals': [{'t': 'Ролик каждый день в 20:00 на всех площадках', 's': 'now'},
                  {'t': 'Первые деньги: ролики для кафе Еревана', 's': 'now'},
                  {'t': 'Лавка: три новых цифровых товара', 's': 'next'},
                  {'t': 'Заявка на грант Гюльбенкяна', 's': 'later'},
                  {'t': 'Новое здание в бету', 's': 'later'},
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
    if len(big) > 7: cls += ' xlong'      # «+111 559» — кегль меньше, чтобы цифра не обрезалась
    elif len(big) > 6: cls += ' long'     # «+11 559»
    return ('<div class="tile%s"><p class="lab">%s</p><p class="big">%s</p><p class="per">%s</p><p class="sub">%s</p></div>'
            % (cls, E(name) or '&nbsp;', E(big), E(per), E(small) if small else '&nbsp;'))


def view_tiles(views):
    """Ровно три плитки — TikTok, YouTube, Instagram + Facebook; нет платформы в сводке — плитка «нет в сводке»."""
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
    """Агент: значок (Claude / Google), имя и кнопка-индикатор с текстом. «Работает» — зелёная, мягко пульсирует; «Ждёт» — красная, без пульса (нет данных = «Ждёт»)."""
    on = bool(c.get('working'))
    return ('<div class="agent %s"><span class="ic">%s</span><span class="nm">%s</span><b class="state"><i class="dot"></i>%s</b></div>'
            % ('on' if on else 'off', CARD_ICON.get(c.get('id'), ICON_CLAUDE), E(c['name']), 'Работает' if on else 'Ждёт'))


def goals_html(gs):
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
    goals = [g for g in d['goals'] if g['s'] != 'done'][:GOALS_SHOWN]
    return PAGE % {'face': face, 'css': CSS % PAL, 'date': E(date), 'tiles': view_tiles(d['views']), 'site': site_tile(d['site'], now),
                   'cards': cards, 'goals': ('<section class="panel goals"><h2>Главные цели</h2><ul>%s</ul></section>' % goals_html(goals)) if goals else '', 'built': built, 'hm': now.strftime('%H:%M'),
                   'W': STAGE[0], 'H': STAGE[1]}


# Стиль меню движка e2 (e2/page.html, блок --mf-*): бумага #fffcf6→#f8f2e6→#f2e8d6 под углом 170°, «лотки» rgba(70,52,28,.065) радиуса 16,
# выбранное — тёмная плашка #2b2620 с тёплым светом #f2d39a, красный #8a2c33, тени --mf-sh / --mf-sh-sel / --mf-sh-btn,
# шрифт Chka Serif (Noto Serif) 500–700, пружина --mf-kick, ряды проявляются со сдвигом 20 мс (mfRow). Цвета текста проверены на контраст (t_contrast).
STAGE = (1920, 1080)
GOALS_SHOWN = 5          # сделанные цели не показываем: «убрать лишнее, а не уменьшать шрифт»
PAL = {'page': '#efe3c8', 'page_lo': '#e3d3af', 'paper_hi': '#fffcf6', 'paper': '#e9e1d4', 'paper_lo': '#f2e8d6',
       'tile': '#e3dacb',     # самое тёмное место стеклянной плитки (стекло .8 поверх тёмного фона) — как непрозрачный цвет для проверки контраста
       'site': '#2b2620',     # тёмная плашка «выбрано»
       'ink': '#2b2620',      # основной текст и цифры
       'ink2': '#5c554c',     # второстепенный (подписи, «всего») — --mf-ink-2 в непрозрачном виде
       'acc': '#8a2c33',      # --mf-red: «за сутки», значки целей, «ждёт»
       'sel_ink': '#f8eedb', 'glow': '#f2d39a',
       'ok': '#27683f', 'stop': '#8a2c33',
       'hd': '#f8eedb', 'hd2': '#d9cdb6',   # текст прямо на тёмном фоне: заголовок, «Главные цели», «обновлено»
       'glass': '255,252,246'}
TEXT_ON = {'ink': 7, 'ink2': 4.5, 'acc': 4.5}   # цвет текста → минимальный контраст к лотку и бумаге
TEXT_ON_DARK = {'sel_ink': 7, 'glow': 7}        # цвета на тёмной плашке «Сайт» и на кнопках состояния

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%%;height:100%%;overflow:hidden;background:#241a14}
body{font-family:'Chka Serif','Noto Serif','DejaVu Serif',serif;color:%(ink)s;line-height:1.35;-webkit-font-smoothing:antialiased;
  --kick:cubic-bezier(0.2,1.35,0.4,1);--back:cubic-bezier(0.3,0.1,0.2,1);
  --sh:0 22px 44px -18px rgba(8,4,0,.62),0 6px 16px -6px rgba(8,4,0,.34);--sh-sel:0 8px 18px -8px rgba(8,4,0,.7),0 1px 3px rgba(8,4,0,.3);
  --sh-btn:0 6px 16px -6px rgba(8,4,0,.5),0 1px 3px rgba(8,4,0,.2);
  --glass:rgba(%(glass)s,.8);--rim:rgba(255,255,255,.72);
  background:radial-gradient(1100px 760px at 8%% 62%%,rgba(222,150,66,.92),transparent 70%%),
    radial-gradient(900px 700px at 94%% 14%%,rgba(150,46,56,.95),transparent 72%%),
    radial-gradient(1000px 760px at 58%% 108%%,rgba(66,112,140,.95),transparent 72%%),
    radial-gradient(700px 520px at 46%% 40%%,rgba(120,70,96,.55),transparent 74%%),
    linear-gradient(170deg,#3a2a21 0,#1d1511 100%%)}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;padding:64px 112px 0;transform-origin:0 0}
header{display:flex;align-items:baseline;justify-content:space-between;height:72px;padding:0 8px}
h1{font-size:52px;font-weight:600;line-height:1.3;letter-spacing:.005em;color:%(hd)s}
h1 b{font-weight:600;color:%(glow)s}
.date{font-size:30px;color:%(hd2)s;font-weight:500}
.panel{border-radius:28px;padding:20px 0;margin-top:24px}
.tiles{display:grid;grid-template-columns:1fr 1fr 1.3fr 1fr;gap:16px;height:308px}
.tile,.agent,.goals li{background:linear-gradient(170deg,rgba(%(glass)s,.84),rgba(246,240,230,.74));
  -webkit-backdrop-filter:blur(26px) saturate(1.5) brightness(1.08);backdrop-filter:blur(26px) saturate(1.5) brightness(1.08);
  border:1px solid var(--rim);box-shadow:var(--sh),inset 0 1px 0 rgba(255,255,255,.85)}
.tile{display:grid;grid-template-rows:40px 118px 38px 36px;align-content:center;justify-items:start;row-gap:6px;
  border-radius:22px;padding:0 28px;min-width:0}
.tile.long .big{font-size:80px}
.tile.xlong .big{font-size:64px}
.tile.site,.goals .g-now{background:linear-gradient(170deg,rgba(52,44,36,.84),rgba(34,28,22,.8));border-color:rgba(255,255,255,.26);
  box-shadow:var(--sh-sel),inset 0 1px 0 rgba(255,255,255,.22)}
.tile.site{color:%(sel_ink)s}
.tile.site .big{color:%(glow)s}
.tile.site .per,.tile.site .sub{color:%(sel_ink)s}
.tile p{width:100%%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lab{font-size:30px;font-weight:600;line-height:40px;letter-spacing:.02em}
.big{font-size:104px;font-weight:700;line-height:118px;letter-spacing:-.01em;font-variant-numeric:lining-nums tabular-nums}
.per{font-size:28px;line-height:38px;color:%(acc)s;font-weight:600}
.sub{font-size:28px;line-height:36px;color:%(ink2)s;font-weight:500;font-variant-numeric:lining-nums tabular-nums}
.agents{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;height:128px}
.agent{display:flex;align-items:center;gap:12px;padding:0 16px 0 18px;border-radius:22px;min-width:0}
.agent .ic{flex:0 0 52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:14px;
  background:rgba(255,255,255,.7);box-shadow:0 2px 6px -2px rgba(40,26,10,.4),inset 0 1px 0 #fff}
.agent .ic svg{width:42px;height:42px;display:block}
.agent .nm{flex:1 1 auto;font-size:32px;font-weight:600;white-space:nowrap}
.state{position:relative;display:flex;align-items:center;gap:10px;height:60px;padding:0 20px 0 16px;border-radius:14px;color:%(sel_ink)s;
  font-size:28px;font-weight:600;line-height:1;box-shadow:var(--sh-btn);white-space:nowrap}
.state .dot{width:14px;height:14px;border-radius:50%%;background:%(sel_ink)s}
.agent.on .state{background:%(ok)s;animation:pulse 2.6s ease-in-out infinite}
.agent.off .state{background:%(stop)s}
.agent.on .dot{animation:soft 2.6s ease-in-out infinite}
@keyframes pulse{0%%,100%%{box-shadow:var(--sh-btn),0 0 0 0 rgba(39,104,63,.5)}55%%{box-shadow:var(--sh-btn),0 0 0 12px rgba(39,104,63,0)}}
@keyframes soft{0%%,100%%{opacity:1}50%%{opacity:.45}}
.goals h2{font-size:30px;font-weight:600;line-height:1.3;letter-spacing:.02em;padding:2px 12px 12px;color:%(hd)s}
.goals ul{list-style:none;display:grid;row-gap:8px}
.goals li{display:flex;align-items:center;font-size:28px;line-height:1.35;height:52px;padding:0 20px;border-radius:18px;box-shadow:var(--sh-sel),inset 0 1px 0 rgba(255,255,255,.85)}
.goals i{font-style:normal;flex:0 0 44px;color:%(acc)s}
.goals span{flex:1 1 auto;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.goals em{font-style:normal;font-size:22px;font-weight:500;color:%(ink2)s;margin-left:16px;white-space:nowrap}
.goals .g-next i,.goals .g-later i{color:%(ink2)s}
.goals .g-now{color:%(sel_ink)s}
.goals .g-now i{color:%(glow)s}.goals .g-now em{color:%(sel_ink)s}
footer{position:absolute;left:112px;right:112px;bottom:24px;font-size:22px;line-height:1.3;color:%(hd2)s;text-align:right}
.panel,header,.tile,.agent,.goals li{animation:row 300ms var(--kick) backwards}
.panel:nth-of-type(1){animation-delay:20ms}.panel:nth-of-type(2){animation-delay:60ms}.panel:nth-of-type(3){animation-delay:100ms}
@keyframes row{0%%{opacity:0;transform:translate(14px,10px)}30%%{opacity:0}100%%{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

PAGE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="300">
<meta name="viewport" content="width=device-width">
<title>Музей сегодня</title>
<style>%(face)s%(css)s</style></head>
<body><div id="stage">
<header><h1>Музей <b>сегодня</b></h1><p class="date">%(date)s</p></header>
<section class="panel tiles">%(tiles)s%(site)s</section>
<section class="panel agents">%(cards)s</section>
%(goals)s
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
