#!/usr/bin/env python3
"""«Музей сегодня» v6 (B15): простая заставка в один экран, без прокрутки, без вкладок и графиков.

Что на странице и больше ничего:
  1. просмотры за сутки по площадкам (крупно «+N за сутки», мелко «всего N») — report/digest/<день>.md, «## Просмотры роликов»;
  2. гости сайта и продажи — тот же digest, «## Сайт и лавка»;
  3. агенты «Claude 2 · сборка», «Google · Google-агент», «Агент 1 · исследования», «Агент 2 · продажи и звук» (+ «Gemini Web · черновики», если насос пишет себя в agents.json); роль — мелкой строкой под именем; значок (Claude / Google), имя и кнопка: зелёный мигающий = работает, красный = ждёт/стоит/нет данных.
     «C» — _private/runs/_runner.out (старт без «готово», свежий лог захода); «G» — ~/chka-helper/helper.log («G старт» без «код») и
     _private/google-jobs.json (активное задание); Duet 1/2 — свежий файл в _private/duet-in/ (префикс A… — Duet 1, B… — Duet 2);
  4. главные дела — _private/backlog.md, «## СЕЙЧАС», первые 5 строк «- [ ]», только «ЧТО»; отдельная колонка справа (≈ треть ширины) рядом с агентами (нет файла/раздела — блок скрыт);
  5. мелко внизу «обновлено N мин назад».
Только файлы проекта: без сети и без ИИ. Вызывается из tools/idle_board.py build(); прежние idle_todo/V3 — запасной путь.

  python3 tools/idle_simple.py --sample out.html   # страница на примерных данных (для превью)
  python3 tools/idle_simple.py --data              # что собрано из файлов (JSON)
"""
import re, sys, json, html, argparse, shutil, datetime as dt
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
LIVE_G_MIN = 30
C_MAIN_MAX_H = 6                                                    # основной заход без «готово» старше — считается зависшей записью
C_FAST_MAX_MIN = 90                                                 # fast-заход (готово не пишется) старше — уже закончился
CARD_ORDER = ['c', 'g', 'duet1', 'duet2']
CARD_ROLE = {'c': 'сборка · ролики и сайт', 'g': 'Google-агент · рисунки, разборы', 'duet1': 'исследования', 'duet2': 'продажи и звук', 'gemini': 'черновики'}   # мелкая строка под именем
GEMINI_IDS = ('GEM', 'GEMINI', 'Gemini', 'GM')   # карточка «Gemini · черновики» — только если насос (задача 107) пишет себя в _private/agents.json
CARD_NAME = {'c': 'Claude 2', 'g': 'Google', 'duet1': 'Агент 1', 'duet2': 'Агент 2', 'gemini': 'Gemini Web'}      # Агент 1/2 = Duet 1/2 (внутренние id остались)

# Логотип Claude — путь из npm-пакета simple-icons (siClaude, #D97757), прямо в странице
CLAUDE_PATH = 'm4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z'
ICON_CLAUDE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#D97757" d="%s"/></svg>' % CLAUDE_PATH)
ICON_PERSON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4.2" fill="#6f6358"/>'
               '<path fill="#6f6358" d="M3.6 21c.5-4.6 3.9-7.2 8.4-7.2s7.9 2.6 8.4 7.2z"/></svg>')
ICON_GOOGLE = ('<svg viewBox="0 0 48 48" aria-hidden="true">'
               '<path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>'
               '<path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>'
               '<path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>'
               '<path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>')
# Значок Gemini — четырёхлучевая искра с градиентом синий → сиреневый → розовый, прямо в странице
ICON_GEMINI = ('<svg viewBox="0 0 24 24" aria-hidden="true"><defs><linearGradient id="gmg" x1="3" y1="21" x2="21" y2="3" gradientUnits="userSpaceOnUse">'
               '<stop offset="0" stop-color="#4285F4"/><stop offset=".55" stop-color="#9B72CB"/><stop offset="1" stop-color="#D96570"/></linearGradient></defs>'
               '<path fill="url(#gmg)" d="M12 0C12.7 6.6 17.4 11.3 24 12 17.4 12.7 12.7 17.4 12 24 11.3 17.4 6.6 12.7 0 12 6.6 11.3 11.3 6.6 12 0z"/></svg>')
CARD_ICON = {'c': ICON_CLAUDE, 'g': ICON_GOOGLE, 'duet1': ICON_CLAUDE, 'duet2': ICON_CLAUDE, 'gemini': ICON_GEMINI}   # C и оба агента — Claude, G — Google
WHO = {'c': ('Claude 2', ICON_CLAUDE), 'g': ('Google', ICON_GOOGLE), 'агент1': ('Агент 1', ICON_CLAUDE), 'агент2': ('Агент 2', ICON_CLAUDE),
       'нарек': ('Нарек', ICON_PERSON), 'советник': ('советник', ICON_CLAUDE)}   # исполнитель в списке дел → имя и значок

GOAL_WORD = {'wip': 'в процессе', 'q': 'в очереди'}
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
    Обе дорожки (обычная и fast) считаются отдельно; «лимит» закрывает только обычную.
    У fast-захода «готово» не пишется: новый «fast старт» закрывает прежний fast, поэтому открыт только последний."""
    open_, last = {}, None
    for l in lines:
        m = re.match(r'(\d\d:\d\d) (fast )?(старт|готово)\s+(\S+)', l)
        if m:
            last = l
            if m[3] == 'старт':
                if m[2]: open_ = {k: v for k, v in open_.items() if not v[1]}
                open_[m[4]] = (m[1], bool(m[2]))
            else: open_.pop(m[4], None)
        elif 'лимит' in l:
            last = l
            open_ = {k: v for k, v in open_.items() if v[1]}
    if last is None: return None
    if open_:
        name, (at, _) = list(open_.items())[-1]
        return {'state': 'busy', 'what': name, 'at': at, 'open': list(open_), 'info': dict(open_)}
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


def at_to_dt(hm, now):
    m = re.match(r'(\d\d):(\d\d)', hm or '')
    if not m: return None
    t = dt.datetime.combine(now.date(), dt.time(int(m[1]), int(m[2])))
    return t - dt.timedelta(days=1) if t > now else t


def c_working(root, now, st):
    """«C» работает: в раннере есть незакрытый «старт» (основная или быстрая дорожка) — этого достаточно, свежий лог не нужен.
    Предохранитель от зависшей записи: основной заход старше C_MAIN_MAX_H часов, fast — старше C_FAST_MAX_MIN минут
    считаются мёртвыми, если у них нет свежего runs/<заход>.log|.part."""
    if not st or st['state'] != 'busy': return False
    for name in st.get('open', []):
        for ext in ('.log', '.part'):
            if fresh(mtime(root / '_private' / 'runs' / (name + ext)), now, LIVE_MIN): return True
        at, fast = (st.get('info') or {}).get(name, (st.get('at'), False))
        t = at_to_dt(at, now)
        if t and (now - t) <= (dt.timedelta(minutes=C_FAST_MAX_MIN) if fast else dt.timedelta(hours=C_MAIN_MAX_H)): return True
    return False


def g_working(root, now, st):
    """«G» работает только если g-run шёл за последние LIVE_G_MIN минут (последняя запись G в helper.log — «старт», заголовок не старше)
    и не упёрся в лимит. Задания Flow/Gemini из google-jobs.json и агентский лимит Google статус не делают «зелёным»."""
    return bool(st and st['state'] == 'busy' and fresh(st.get('ts'), now, LIVE_G_MIN))


def duet_working(root, now, which):
    """Duet 1 / Duet 2: в _private/duet-in/ свежий файл (изменён не больше LIVE_MIN·2 минут назад); префикс имени A… → Duet 1, B… → Duet 2."""
    pref = {'duet1': 'A', 'duet2': 'B'}[which]
    try: files = [f for f in (root / '_private' / 'duet-in').iterdir() if f.is_file() and f.name[:1].upper() == pref]
    except Exception: return False
    return any(fresh(mtime(f), now, LIVE_MIN * 2) for f in files)


GSERV = {'gemini': 'Текст и вычитка в Gemini', 'flow': 'Видео и картинки во Flow', 'notebook': 'Разбор в NotebookLM', 'task': 'Задача Google'}
AJ_ID = {'c': 'C', 'g': 'G', 'duet1': 'D1', 'duet2': 'D2'}        # id карточки → id в _private/agents.json
TASK_DIRS = ('runs', 'queue', 'queue-fast', 'g-queue')


def short_task(t, n=40):
    """Фраза для строки под именем: без скобок и хвоста после « — », с заглавной, ≤ n знаков (по слову, с «…»)."""
    t = re.sub(r'\s*\([^)]*\)', '', t or '')
    t = re.split(r'\s+[—–-]\s+|[:;]\s', t)[0].strip(' .,')
    t = t[:1].upper() + t[1:]
    if len(t) > n: t = t[:n].rsplit(' ', 1)[0].rstrip(' ,:;«') + '…'
    return t


def task_phrase(root, name, n=40):
    """Первая строка «ЗАДАЧА:» из <имя>.task (runs / queue / queue-fast / g-queue) → короткая фраза; нет файла — None."""
    for d in TASK_DIRS:
        m = re.search(r'ЗАДАЧА:\s*(.+)', rd(root / '_private' / d / (name + '.task')))
        if m: return short_task(m[1], n) or None
    return None


def active_google(root, now):
    for j in (jload(root / '_private' / 'google-jobs.json', {}) or {}).get('jobs', []):
        if j.get('status') in ('done', 'failed', 'collected', 'cancelled'): continue
        try: t = dt.datetime.fromisoformat(str(j.get('submittedAt', '')).replace('Z', '+00:00')).astimezone().replace(tzinfo=None)
        except Exception: continue
        if fresh(t, now, LIVE_G_MIN): return GSERV.get(j.get('service'), 'Задача Google')
    return None


def busy_until(a, now):
    try: return dt.date.fromisoformat(str((a or {}).get('busy_until', ''))[:10]) >= now.date()
    except Exception: return False


def pump_state(root, now):
    """Насос веб-Gemini (tools/gemini_pump.mjs), без ИИ — только по папкам: в очереди N (gemini-in/*.md), за сутки M (done/ за 24 ч).
    «Работает» = в очереди есть запросы, насос не выключен (_private/gemini-pump.off) и не на паузе после капчи (gemini-pump.stop-until)."""
    base = root / '_private' / 'gemini-in'
    if not base.is_dir(): return None
    def md(d):
        try: return [f for f in d.iterdir() if f.suffix == '.md' and f.is_file()]
        except Exception: return []
    queue = len(md(base))
    day = sum(1 for f in md(base / 'done') if (mtime(f) or dt.datetime.min) >= now - dt.timedelta(hours=24))
    off = (root / '_private' / 'gemini-pump.off').exists()
    try: paused = float(rd(root / '_private' / 'gemini-pump.stop-until').strip() or 0) / 1000 > now.timestamp()
    except Exception: paused = False
    return {'queue': queue, 'day': day, 'working': queue > 0 and not off and not paused}


def agents(now, root=ROOT, helper_log=HELPER_LOG):
    """Четыре карточки: имя, working (True — зелёная, «Работает»; False — «Ждёт»; нет данных = «Ждёт») и 'now' — одна строка, чем занят.
    «C»: имя открытого захода в _runner.out → «ЗАДАЧА:» из .task; «G»: helper.log (g-run/g-plan) → .task, иначе активное задание Google; иначе now из _private/agents.json.
    Агент 1/2: now из agents.json; «Работает», пока сегодня ≤ busy_until (или в duet-in свежий файл)."""
    work = {'c': False, 'g': False, 'duet1': False, 'duet2': False}
    aj = {a.get('id'): a for a in (jload(root / '_private' / 'agents.json', {}) or {}).get('agents', [])}
    jnow = lambda k: short_task((aj.get(AJ_ID[k]) or {}).get('now', ''))
    now_txt = {k: jnow(k) for k in work}
    rs = hs = None
    try: rs = runner_state(tail(root / '_private' / 'runs' / '_runner.out')); work['c'] = c_working(root, now, rs)
    except Exception: pass
    try: hs = helper_state(tail(helper_log, 60000)); work['g'] = g_working(root, now, hs)
    except Exception: pass
    for k in ('duet1', 'duet2'):
        try: work[k] = busy_until(aj.get(AJ_ID[k]), now) or duet_working(root, now, k)
        except Exception: pass
    for k in work:
        if (aj.get(AJ_ID[k]) or {}).get('busy') is False: work[k] = False      # советник сказал «не занят» — всегда «Ждёт»
    try:
        if work['c'] and rs and rs.get('open'): now_txt['c'] = task_phrase(root, rs['open'][-1]) or now_txt['c']
        if work['g']:
            ph = (task_phrase(root, hs['what']) if hs and hs.get('state') == 'busy' and hs.get('what') else None) or active_google(root, now)
            now_txt['g'] = ph or now_txt['g']
    except Exception: pass
    cards = [{'id': k, 'name': CARD_NAME[k], 'working': work[k], 'now': now_txt[k]} for k in CARD_ORDER]
    gem = next((aj[i] for i in GEMINI_IDS if i in aj), None)
    ps = pump_state(root, now)   # насос заведён (есть _private/gemini-in) — карточка всегда, данные из папок; иначе — только если пишет себя в agents.json
    if ps:
        cards.append({'id': 'gemini', 'name': CARD_NAME['gemini'], 'working': ps['working'], 'now': 'в очереди %d · за сутки %d' % (ps['queue'], ps['day'])})
    elif gem and (gem.get('now') or gem.get('busy_until')):
        cards.append({'id': 'gemini', 'name': CARD_NAME['gemini'], 'working': busy_until(gem, now) and gem.get('busy') is not False, 'now': short_task(gem.get('now', ''))})
    return {'cards': cards}


def short_what(t, n=64):
    """«ЧТО» коротко: без номеров в скобках «(104)», хвост после « — » отрезан, длинное — по слову с «…»."""
    t = re.sub(r'\s*\(\d+\)', '', t).split(' — ')[0].strip()
    if len(t) > n: t = t[:n].rsplit(' ', 1)[0].rstrip(' ,:;') + '…'
    return t


def who_key(s):
    """«C/советник», «Нарек+советник», «Агент1» → ключ из WHO (первый известный исполнитель)."""
    for tok in re.split(r'[/+,]', s or ''):
        k = re.sub(r'\s+', '', tok).lower()
        if k in WHO: return k
    return None


def backlog_all(text):
    """Все строки «- [ ]» / «- [~]» раздела «## СЕЙЧАС» _private/backlog.md → [{'t': ЧТО, 'who': ключ|None, 'st': 'wip'|'q'}] в порядке файла.
    Формат: ДАТА | КТО | ЧТО | откуда | вернуться к. «[~]» — в процессе, «[ ]» — в очереди."""
    out = []
    for ln in section(text, 'СЕЙЧАС'):
        m = re.match(r'\s*-\s*\[([ ~])\]\s*(.+)$', ln)
        if not m: continue
        parts = [x.strip() for x in m[2].split('|')]
        what = short_what(parts[2] if len(parts) >= 3 else parts[-1])
        if what: out.append({'t': what, 'who': who_key(parts[1]) if len(parts) >= 3 else None, 'st': 'wip' if m[1] == '~' else 'q'})
    return out


def parse_backlog(text, limit=None):
    """Дела для показа: сначала «в процессе», потом «в очереди» (порядок файла сохранён), не больше limit (по умолчанию GOALS_SHOWN)."""
    al = backlog_all(text)
    return (sorted(al, key=lambda g: g['st'] != 'wip'))[:limit or GOALS_SHOWN]


def done_week(text, now):
    """Сколько строк в backlog-done.md с датой за последние 7 дней («- ДД.ММ …»); «отказались» — не сделано, не считаем."""
    n = 0
    for ln in text.splitlines():
        m = re.match(r'\s*-\s*(\d\d)\.(\d\d)\b(.*)', ln)
        if not m or 'отказались' in m[3]: continue
        try: d = dt.date(now.year, int(m[2]), int(m[1]))
        except ValueError: continue
        if d > now.date(): d = d.replace(year=d.year - 1)
        if 0 <= (now.date() - d).days <= 7: n += 1
    return n


def goals(root=ROOT):
    return parse_backlog(rd(root / '_private' / 'backlog.md'))


def goal_stats(now, root=ROOT):
    al = backlog_all(rd(root / '_private' / 'backlog.md'))
    return {'total': len(al), 'wip': sum(1 for g in al if g['st'] == 'wip'), 'week': done_week(rd(root / '_private' / 'backlog-done.md'), now)}


MAC_LOW_GB = 15   # меньше — строка «Мак: свободно» красная


def mac_free_gb(path='/'):
    """Свободно на диске Мака, ГБ (целых, как `df`); нет данных — None."""
    try: return shutil.disk_usage(path).free // 2 ** 30
    except Exception: return None


def mac_html(gb):
    if gb is None: return ''
    return '<small class="mac%s">Мак: свободно %d ГБ</small>' % (' low' if gb < MAC_LOW_GB else '', gb)


def collect(now=None, root=ROOT, helper_log=HELPER_LOG):
    now = now or dt.datetime.now()
    f = digest_file(now, root)
    text = rd(f) if f else ''
    return {'now': now, 'mac_free_gb': mac_free_gb(), 'digest': f.name if f else None, 'views': parse_views(text), 'site': parse_site(text),
            'agents': agents(now, root, helper_log), 'goals': goals(root), 'stats': goal_stats(now, root)}


def sample(now=None):
    """Примерные данные (для превью и тестов)."""
    now = now or dt.datetime(2026, 12, 12, 19, 40)
    return {
        'now': now, 'digest': '2026-12-12.md', 'mac_free_gb': 42,
        'views': [{'key': 'tiktok', 'name': 'TikTok', 'total': 61261, 'day': 1524},
                  {'key': 'youtube', 'name': 'YouTube', 'total': 18930, 'day': 412},
                  {'key': META, 'name': 'Instagram + Facebook', 'total': 10566, 'day': 236}],
        'site': {'day': now.date() - dt.timedelta(days=1), 'guests': 214, 'orders': 2, 'sum': '$18'},
        'agents': {'cards': [{'id': 'c', 'name': 'Claude 2', 'working': True, 'now': 'Заставка «Музей сегодня»'}, {'id': 'g', 'name': 'Google', 'working': False, 'now': 'Ждёт недельного лимита Google'},
                             {'id': 'duet1', 'name': 'Агент 1', 'working': True, 'now': 'Крючки и сценарии роликов'}, {'id': 'duet2', 'name': 'Агент 2', 'working': False, 'now': 'Список кафе, тексты, звуки'},
                             {'id': 'gemini', 'name': 'Gemini Web', 'working': True, 'now': 'в очереди 3 · за сутки 12'}]},
        'goals': [{'t': 'День публикации: бета → live', 'who': 'c', 'st': 'wip'},
                  {'t': 'Крючки и сценарии «Что снесут следующим»', 'who': 'агент1', 'st': 'wip'},
                  {'t': 'Список кафе, тексты, звуки', 'who': 'агент2', 'st': 'wip'},
                  {'t': 'Вычитка армянского для ролика дня', 'who': 'g', 'st': 'q'},
                  {'t': 'Включить поля Polar для обоев', 'who': 'нарек', 'st': 'q'},
                  {'t': 'Разобрать отчёт про Patreon', 'who': 'советник', 'st': 'q'},
                  {'t': 'Библиотека приёмов и гейт новизны', 'who': 'c', 'st': 'q'}],
        'stats': {'total': 9, 'wip': 3, 'week': 14},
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
    return ('<div class="tile%s"><p class="lab">%s</p><p class="big"><span>%s</span></p><p class="per">%s</p><p class="sub">%s</p></div>'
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
    """Агент: значок (Claude / Google), имя, кнопка «Работает»/«Ждёт» и под ними одна строка — чем занят.
    «Работает» — зелёная кромка и свечение, точка пульсирует (1→1.6, 1,6 с); «Ждёт» — плитка бледнее, точка без пульса."""
    on = bool(c.get('working'))
    return ('<div class="agent %s"><span class="ic">%s</span><span class="nm">%s<small class="role">%s</small></span><p class="doing">%s</p><b class="state"><i class="dot"></i>%s</b></div>'
            % ('on' if on else 'off', CARD_ICON.get(c.get('id'), ICON_CLAUDE), E(c['name']), E(CARD_ROLE.get(c.get('id'), '')), E(c.get('now') or ''), 'Работает' if on else 'Ждёт'))


def who_html(k):
    n, ic = WHO.get(k, ('', ''))
    return '<span class="who"><span class="wi">%s</span>%s</span>' % (ic, E(n)) if n else '<span class="who"></span>'


def goals_html(gs):
    return ''.join('<li class="g-%s"><span class="gt">%s</span>%s<em class="stt"><i class="sd"></i>%s</em></li>'
                   % (g['st'], E(g['t']), who_html(g.get('who')), GOAL_WORD[g['st']]) for g in gs)


def stats_html(st):
    if not st: return ''
    return '<p class="cnt">в работе %d</p>' % st['wip']


def stagger_css():
    """Плитки, агенты и дела появляются по очереди: шаг 60 мс (fade + подъём)."""
    r = []
    for sel, base, n in ('.tile', 0, 4), ('.agent', 4, 5), ('.goals li', 9, GOALS_SHOWN):
        r += ['%s:nth-child(%d){--d:%dms}' % (sel, i + 1, (base + i) * 60) for i in range(n)]
    return '\n'.join(r)


def render(d, fonts=None):
    """HTML одной страницы. Вёрстка на 1920×1080: светлая тёплая стена с размытыми пятнами, за ними — стеклянные плитки;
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
    gs = d['goals'][:GOALS_SHOWN]
    block = ('<section class="goals"><div class="gh"><h2>Главные дела</h2>%s</div><ul>%s</ul></section>' % (stats_html(d.get('stats')), goals_html(gs))) if gs else ''
    return PAGE % {'face': face, 'css': CSS % PAL + stagger_css(), 'date': E(date), 'tiles': view_tiles(d['views']), 'site': site_tile(d['site'], now),
                   'cards': cards, 'goals': block, 'mac': mac_html(d.get('mac_free_gb')), 'built': built, 'hm': now.strftime('%H:%M'), 'W': STAGE[0], 'H': STAGE[1]}


# Светлая тёплая палитра (отзыв Нарека 16.12): фон #F1ECE3→#E7DFD3, текст #2A2420, за стеклом — мягкие размытые пятна (охра и приглушённый синий).
# Скругления — как в меню e2 (e2/page.html: 28 / 22 / 14). Цвета текста проверены на контраст (t_contrast).
STAGE = (1920, 1080)
GOALS_SHOWN = 5
PAL = {'page': '#F1ECE3', 'page_lo': '#E7DFD3', 'paper': '#F1ECE3', 'paper_lo': '#E7DFD3',
       'tile': '#F4EFE6',     # стекло .45 белого поверх бумаги и пятен — как непрозрачный цвет для проверки контраста
       'ink': '#2A2420',      # основной текст и цифры
       'ink2': '#5c554c',     # второстепенный (подписи, «всего»)
       'acc': '#6b5a48',      # «за сутки», «в очереди»
       'red': '#8a2c33',
       'sel_ink': '#f8f4ec',  # текст на зелёной / красной кнопке состояния
       'ok': '#3f6b52', 'stop': '#8a4f4f', 'okline': '46,160,90',
       'glass': '255,255,255'}
TEXT_ON = {'ink': 7, 'ink2': 4.5, 'acc': 4.5}   # цвет текста → минимальный контраст к стеклу и бумаге
TEXT_ON_DARK = {}                               # тёмных плашек больше нет; кнопки состояния проверяются отдельно (ok / stop)

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%%;height:100%%;overflow:hidden;background:%(page)s}
*,*::before,*::after{cursor:default!important;-webkit-user-select:none;user-select:none}
body{font-family:'Chka Serif','Noto Serif','DejaVu Serif',serif;color:%(ink)s;line-height:1.35;-webkit-font-smoothing:antialiased;
  --sh:0 8px 30px rgba(0,0,0,.08);--sh-up:0 18px 44px rgba(0,0,0,.15);--rim:rgba(255,255,255,.7);
  --glass:rgba(%(glass)s,.62);--glass-up:rgba(255,255,255,.72);--rim-up:rgba(255,255,255,.95);--glow-up:0 8px 30px rgba(0,0,0,.08),0 0 26px rgba(255,255,255,.55);
  background:linear-gradient(160deg,%(page)s 0,%(page_lo)s 100%%)}
.blobs{position:fixed;inset:0;overflow:hidden;z-index:0}
.blobs i{position:absolute;border-radius:50%%;-webkit-mask-image:radial-gradient(circle,#000 0,rgba(0,0,0,.55) 35%%,transparent 70%%);mask-image:radial-gradient(circle,#000 0,rgba(0,0,0,.55) 35%%,transparent 70%%)}
.blobs .b1{left:-6%%;top:-14%%;width:46vw;height:46vw;background:#C98E3A;opacity:.34}
.blobs .b2{right:-8%%;top:22%%;width:42vw;height:42vw;background:#5F82AE;opacity:.3}
.blobs .b3{left:26%%;bottom:-26%%;width:40vw;height:40vw;background:#D9A25A;opacity:.3}
.blobs .b4{right:20%%;top:-20%%;width:24vw;height:24vw;background:#5F82AE;opacity:.26}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;padding:36px 112px 40px;transform-origin:0 0;z-index:1}
header{display:flex;align-items:baseline;justify-content:space-between;height:60px;padding:0 8px}
h1{font-size:50px;font-weight:600;line-height:1.2;letter-spacing:.005em;color:%(ink)s}
h1 b{font-weight:600;color:%(red)s}
.date{font-size:28px;color:%(ink2)s;font-weight:500}
.date small{font-size:22px;margin-left:18px;color:%(ink2)s}
.date small.mac.low{color:%(red)s;font-weight:700}
.panel{margin-top:20px}
.tiles{display:grid;grid-template-columns:1fr 1fr 1.3fr 1fr;gap:16px;height:280px}
.tile,.agent,.goals li{background:var(--glass);
  /* backdrop-filter убран 16.12: в Chrome Нарека страница рисовалась белой */
  border:1px solid var(--rim);box-shadow:var(--sh);
  transition:background-color 250ms ease,border-color 250ms ease,box-shadow 250ms ease}
.tile:hover,.agent:hover,.goals li:hover{background-color:var(--glass-up);border-color:var(--rim-up);box-shadow:var(--glow-up)}
.tile{display:grid;grid-template-rows:36px 104px 34px 32px;align-content:center;justify-items:start;row-gap:4px;
  border-radius:28px;padding:28px 32px;min-width:0}
.tile.long .big{font-size:80px}
.tile.xlong .big{font-size:64px}
.tile p{width:100%%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile p.big{overflow:visible}
.big span{display:inline-block;white-space:nowrap}
.lab{font-size:30px;font-weight:600;line-height:36px;letter-spacing:.02em}
.big{font-size:96px;font-weight:700;line-height:104px;letter-spacing:-.01em;font-variant-numeric:lining-nums tabular-nums}
.per{font-size:28px;line-height:34px;color:%(acc)s;font-weight:600}
.sub{font-size:28px;line-height:32px;color:%(ink2)s;font-weight:500;font-variant-numeric:lining-nums tabular-nums}
.bottom{display:grid;grid-template-columns:2fr 1fr;gap:16px;height:624px}
.agents{display:grid;grid-auto-rows:1fr;gap:16px;min-height:0}
.agent{display:grid;grid-template-columns:56px minmax(0,370px) minmax(0,1fr) auto;align-items:center;column-gap:20px;
  padding:0 28px;border-radius:28px;min-width:0;opacity:var(--o,1)}
.agent.off{--o:.6}
.agent.on{border-color:rgba(%(okline)s,.9);box-shadow:var(--sh),0 0 0 1px rgba(%(okline)s,.45),0 0 30px 2px rgba(%(okline)s,.35)}
.agent .ic{width:56px;height:56px;display:flex;align-items:center;justify-content:center;border-radius:16px;
  background:rgba(255,255,255,.8);box-shadow:0 2px 6px -2px rgba(40,26,10,.3),inset 0 1px 0 #fff}
.agent .ic svg{width:42px;height:42px;display:block}
.agent .nm{font-size:32px;font-weight:600;line-height:38px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.agent .role{display:block;font-size:20px;line-height:26px;font-weight:500;color:%(ink2)s;overflow:hidden;text-overflow:ellipsis}
.state{display:flex;align-items:center;gap:9px;height:52px;padding:0 16px 0 14px;border-radius:14px;color:%(sel_ink)s;
  font-size:28px;font-weight:600;line-height:1;white-space:nowrap;box-shadow:0 4px 12px -4px rgba(8,4,0,.4)}
.state .dot{width:12px;height:12px;border-radius:50%%;background:%(sel_ink)s}
.agent.on .state{background:%(ok)s}
.agent.on .dot{animation:beat 1.6s ease-in-out infinite}
.agent.off .state{background:%(stop)s}
.agent.off .dot{background:#e4c3c0}
.doing{font-size:22px;line-height:28px;color:%(ink2)s;font-weight:500;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
@keyframes beat{0%%,100%%{transform:scale(1);opacity:1}50%%{transform:scale(1.6);opacity:.75}}
.goals{display:flex;flex-direction:column;min-height:0}
.gh{display:flex;align-items:baseline;justify-content:space-between;padding:0 8px 8px;height:40px}
.goals h2{white-space:nowrap;font-size:30px;font-weight:600;line-height:1.3;letter-spacing:.02em;color:%(ink)s}
.cnt{white-space:nowrap;font-size:20px;color:%(ink2)s;font-weight:500;font-variant-numeric:lining-nums tabular-nums}
.goals ul{list-style:none;display:grid;grid-auto-rows:1fr;row-gap:10px;flex:1 1 auto;min-height:0}
.goals li{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:1fr auto;align-items:center;column-gap:12px;row-gap:4px;font-size:22px;line-height:27px;padding:10px 22px;border-radius:22px;min-height:0}
.goals .gt{grid-column:1/-1;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.who{display:flex;align-items:center;gap:8px;font-size:20px;font-weight:600;color:%(ink)s;white-space:nowrap}
.who .wi{width:28px;height:28px;display:flex;align-items:center;justify-content:center;border-radius:8px;background:rgba(255,255,255,.8);box-shadow:0 2px 5px -2px rgba(40,26,10,.3)}
.who svg{width:20px;height:20px;display:block}
.stt{font-style:normal;display:flex;align-items:center;gap:8px;font-size:20px;font-weight:600;color:%(ink2)s;white-space:nowrap}
.stt .sd{width:12px;height:12px;border-radius:50%%;border:2px solid %(acc)s}
.g-wip .stt{color:%(ink)s}
.g-wip .sd{background:%(ok)s;border-color:%(ok)s;animation:soft 2.6s ease-in-out infinite}
@keyframes soft{0%%,100%%{transform:scale(1);opacity:1}50%%{transform:scale(1.25);opacity:.55}}
/* появление по очереди убрано 16.12: в фоновой вкладке Chrome анимация замирала на opacity:0 — белый экран */
@keyframes row{0%%{opacity:0;transform:translateY(16px)}100%%{opacity:var(--o,1);transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

PAGE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="300">
<meta name="viewport" content="width=device-width">
<title>Музей сегодня</title>
<style>%(face)s%(css)s</style></head>
<body><div class="blobs"><i class="b1"></i><i class="b2"></i><i class="b3"></i><i class="b4"></i></div><div id="stage">
<header><h1>Музей <b>сегодня</b></h1><p class="date">%(date)s%(mac)s<small id="upd" data-built="%(built)s">обновлено в %(hm)s</small></p></header>
<section class="panel tiles">%(tiles)s%(site)s</section>
<div class="panel bottom"><section class="agents">%(cards)s</section>
%(goals)s</div>
</div>
<script>
(function(){
  var s=document.getElementById('stage'),W=%(W)d,H=%(H)d;
  function fit(){var k=Math.min(innerWidth/W,innerHeight/H);
    s.style.transform='translate('+Math.max(0,(innerWidth-W*k)/2)+'px,'+Math.max(0,(innerHeight-H*k)/2)+'px) scale('+k+')';}
  addEventListener('resize',fit);fit();
  /* цифра плитки не вылезает за край: кегль по ширине (до «+99 999» и дальше) */
  var bs=document.querySelectorAll('.tile .big');
  for(var i=0;i<bs.length;i++){var p=bs[i],sp=p.firstChild,z=parseFloat(getComputedStyle(p).fontSize);
    while(sp.offsetWidth>p.clientWidth&&z>24){z-=2;p.style.fontSize=z+'px';}}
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
