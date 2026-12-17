#!/usr/bin/env python3
"""Журнал роликов: _private/content-stats.md (вне git) + чтение календаря _private/content-calendar.md.

  python3 tools/video_log.py add content/scenes/<имя>.json   — дописать/обновить строку ролика (build_video.py зовёт сам после удачной сборки)
  python3 tools/video_log.py import-csv <videos.csv>          — строки прошлых роликов из выгрузки аналитики (TikTok, один ролик — одна строка)
  python3 tools/video_log.py show                             — строки журнала по порядку

Строка журнала (.claude/skills/chka-motion/rotation.md §3), поля через « · »:
дата · ролик · файл · формат · тип вопроса · длина · просмотры · удержание 3 с % · досмотры % · среднее время с · сохранения · пересылки · комментарии · новые подписчики · заходы /t за 48 ч
Пути можно подменить (тесты): CHKA_CALENDAR, CHKA_STATS.
"""
import csv, datetime as dt, json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEP = ' · '
FIELDS = ['дата', 'ролик', 'файл', 'формат', 'тип вопроса', 'длина', 'просмотры', 'удержание 3 с %', 'досмотры %',
          'среднее время с', 'сохранения', 'пересылки', 'комментарии', 'новые подписчики', 'заходы /t за 48 ч']
# типы вопроса — правило 3 календаря; ключи — армянские вопросительные формы, по которым тип узнаётся из текста
HOOK_TYPES = ['помнишь?', 'проходишь мимо?', 'угадаешь?', 'знаешь, что стояло?', 'хочешь?', 'кто?']
HOOK_WORDS = [('հիշո՞ւմ', 'помнишь?'), ('անցնո՞ւմ', 'проходишь мимо?'), ('գուշակե՞ս', 'угадаешь?'),
              ('գիտե՞ս', 'знаешь, что стояло?'), ('ի՞նչ կար', 'знаешь, что стояло?'), ('ի՞նչ էր կանգնած', 'знаешь, что стояло?'),
              ('ուզո՞ւմ', 'хочешь?'), ('ո՞վ', 'кто?')]
NO_Q = 'нет вопроса'
# ЗАКОН НАЧАЛА (Нарек 10.12 21:42–21:45, r26: «в начале и в конце детские вопросы», «наши видео одинаково начинаются»):
# с r26 первая секунда — КРЮЧОК одного из шести типов; «вопрос» — седьмой, редкий (не чаще 1 из 5 роликов).
# Колонка «Тип вопроса» календаря и журнала с r26 хранит тип крючка (имя колонки журнала не меняется — его читают старые строки).
HOOK_LAW_FROM = 26
HOOK_Q = 'вопрос'
HOOK_KINDS = ['звук эпохи',             # объявление, радио, документ голосом (настоящий звук или синтез, не чужая запись)
              'фраза посреди события',  # сильное утверждение, как будто зритель вошёл в середину истории
              'цитата документа',       # строка настоящего документа / газеты (meta.hook_source — откуда)
              'от лица места',          # здание говорит «я»
              'конец в начале',         # чем кончилось — в первой секунде, дальше — как
              'тишина и слово',         # тишина и одно-два слова
              HOOK_Q]


def hook_class(kind):
    """Тип крючка строки журнала/календаря: старые типы вопроса (до r26) → «вопрос»; «нет вопроса» и пусто → None (не знаем)."""
    k = str(kind or '').strip()
    if k in HOOK_KINDS:
        return k
    if k in HOOK_TYPES:
        return HOOK_Q
    return None


HEAD = ('# Журнал роликов (вне git; цифры в репозиторий не идут)\n'
        '> Формат строки — .claude/skills/chka-motion/rotation.md §3. Строки пишет tools/video_log.py (после сборки — сам build_video.py);\n'
        '> цифры дописывает советник через 48 ч и 7 дн. «Прошлые ролики» для проверки сборки берутся отсюда: по дате.\n\n'
        '`' + SEP.join(FIELDS) + '`\n\n')


def calendar_path():
    return Path(os.environ.get('CHKA_CALENDAR', ROOT / '_private/content-calendar.md'))


def stats_path():
    return Path(os.environ.get('CHKA_STATS', ROOT / '_private/content-stats.md'))


def norm(s):
    """Текст для сравнения: без *акцентов*, кавычек и знаков препинания, нижний регистр; ՞ остаётся (он внутри слова)."""
    s = str(s or '').lower().replace('*', '')
    s = re.sub(r'[«»"\'“”„.,:;!?՝։՜…—–\-()\[\]]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def is_question(s):
    s = str(s or '')
    return '՞' in s or s.rstrip(' «»"\'').endswith('?')


# ФОРМА ВОПРОСА (решение советника 17.12 20:08, вместо «вопрос не чаще 1 из 5»: r12/r14/r17 — все с вопросом и лучшие):
# одна и та же форма (первое вопросительное слово: Գիտե՞ս / Ո՞վ / Ինչո՞ւ / Կգուշակե՞ս …) не повторяется в 3 роликах подряд.
FORM_OF_TYPE = {'помнишь?': 'հիշո՞ւմ', 'проходишь мимо?': 'անցնո՞ւմ', 'угадаешь?': 'կգուշակե՞ս', 'знаешь, что стояло?': 'գիտե՞ս',
                'хочешь?': 'ուզո՞ւմ', 'кто?': 'ո՞վ'}


def hook_form(text):
    """Форма вопроса: первое слово со знаком «՞» (или с «?»), без знаков; «գուշակե՞ս» и «կգուշակե՞ս» — одна форма. Не вопрос → None."""
    if not is_question(text):
        return None
    words = [w for w in re.split(r'\s+', str(text or '').lower().replace('*', '')) if w]
    for w in words:
        if '՞' in w or w.endswith('?'):
            w = re.sub(r'[«»"\'“”„.,:;!?՝։՜…—–\-()\[\]]', '', w)
            return 'կգուշակե՞ս' if w == 'գուշակե՞ս' else w
    return norm(words[0]) if words else None


def hook_kind(text):
    """Тип вопроса по армянскому тексту: один из HOOK_TYPES, NO_Q (нет вопроса) или '?' (вопрос, но тип не узнан)."""
    if not is_question(text):
        return NO_Q
    t = norm(text)
    for w, k in HOOK_WORDS:
        if w in t:
            return k
    return '?'


def fmt_code(s):
    """'01 было/стало', '06-zagadka', '02 история …' → '01'/'06'/'02'; иначе '?'."""
    m = re.match(r'\s*(\d{2})(?!\d)', str(s or ''))
    return m.group(1) if m and 1 <= int(m.group(1)) <= 10 else '?'


def read_calendar(path=None):
    """{'r6': {'release': 'r6', 'date': date, 'building': …, 'format': '01', 'format_text': …, 'hook_type': 'помнишь?', 'example': …}}"""
    p = Path(path or calendar_path())
    if not p.exists():
        raise FileNotFoundError(f'нет календаря роликов {p}')
    text = p.read_text(encoding='utf-8')
    m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', text)
    base_year, base_month = (int(m.group(3)), int(m.group(2))) if m else (dt.date.today().year, 1)
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 5 or not re.fullmatch(r'r\d+', cells[0]):
            continue
        d = re.match(r'(\d{1,2})\.(\d{1,2})', cells[1])
        date = None
        if d:
            day, mon = int(d.group(1)), int(d.group(2))
            date = dt.date(base_year + (1 if mon < base_month else 0), mon, day)
        rows[cells[0]] = {'release': cells[0], 'date': date, 'building': cells[2], 'format': fmt_code(cells[3]),
                          'format_text': cells[3], 'hook_type': cells[4].strip(), 'example': cells[5] if len(cells) > 5 else ''}
    return rows


def read_stats(path=None):
    p = Path(path or stats_path())
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not re.match(r'\d{4}-\d{2}-\d{2}' + re.escape(SEP), line):
            continue
        cells = line.split(SEP)
        cells += ['—'] * (len(FIELDS) - len(cells))
        out.append(dict(zip(FIELDS, cells)))
    return out


def write_stats(rows, path=None):
    p = Path(path or stats_path())
    rows = sorted(rows, key=lambda r: r['дата'])  # sorted() устойчив: в один день — в порядке добавления
    keep = ''  # блок цифр площадок пишет tools/stats_collect.mjs — не стирать
    if p.exists():
        m = re.search(r'<!-- STATS:BEGIN -->.*?<!-- STATS:END -->\n?', p.read_text(encoding='utf-8'), re.S)
        keep = '\n' + m.group(0) if m else ''
    p.write_text(HEAD + '\n'.join(SEP.join(str(r.get(f, '—') or '—') for f in FIELDS) for r in rows) + '\n' + keep, encoding='utf-8')


def previous(rows, date, release):
    """Ролики до даты выхода `date` (сам ролик и его пересборки не в счёт), старые → новые."""
    return [r for r in sorted(rows, key=lambda r: r['дата']) if r['дата'] < date.isoformat() and r['ролик'] != release]


def probe_len(mp4):
    ff = ROOT / '_bin' / 'ffprobe'
    try:
        r = subprocess.run([str(ff) if ff.exists() else 'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                            '-of', 'default=nw=1:nk=1', str(mp4)], capture_output=True, text=True, timeout=60)
        return f'{float(r.stdout.strip()):.1f}'
    except Exception:
        return '—'


def add(scene_path, mp4=None):
    """Строка ролика после удачной сборки. Ролик (meta.release) уже есть — строка обновляется, цифры не трогаются."""
    S = json.loads(Path(scene_path).read_text(encoding='utf-8'))
    meta = S['meta']
    cal = read_calendar()[meta['release']]
    mp4 = Path(mp4 or ROOT / 'content/out' / f"{S['name']}.mp4")
    rows = read_stats()
    new = {f: '—' for f in FIELDS}
    new.update({'дата': cal['date'].isoformat(), 'ролик': meta['release'], 'файл': S['name'], 'формат': meta['format'],
                'тип вопроса': meta['hook_type'], 'длина': probe_len(mp4) if mp4.exists() else '—'})
    for r in rows:
        if r['ролик'] == meta['release']:
            r.update({k: new[k] for k in ('дата', 'файл', 'формат', 'тип вопроса', 'длина')})
            break
    else:
        rows.append(new)
    write_stats(rows)
    return new


# прошлые ролики TikTok → файл сцены (id роликов публичные); формат — из поля format сцены, тип вопроса — по названию
KNOWN = {'7697584133442260232': '?', '7707354387445828882': 'tour-01', '7707631125107150098': 'pogos-03',
         '7707761602216414472': 'story-pogos-03', '7708298892596612360': 'kuk-story-01', '7708895131268582663': 'lenin-story-01',
         '7709061362311286034': 'pogos-story-04', '7709461263088241928': 'lenin-story-02', '7709599312354839826': 'pogos-story-07',
         '7709812063056547080': 'wallpapers-01', '7710158092297669896': 'nikolay-story-03', '7710412116909378837': 'g-r1',
         '7710639180203691285': 'g-r2', '7710639841632865556': 'g-r3', '7711494217889008917': 'g-r4'}


def _secs(s):
    m = re.fullmatch(r'(\d+):(\d{2})', str(s or '').strip())
    return str(int(m.group(1)) * 60 + int(m.group(2))) if m else '—'


def import_csv(csv_path):
    rows = read_stats()
    have = {r['файл'] for r in rows if r['файл'] not in ('?', '—')} | {r['дата'] + r['файл'] for r in rows}
    added = []
    tik = [v for v in csv.DictReader(open(csv_path, encoding='utf-8')) if v['platform'] == 'TikTok']
    for v in sorted(tik, key=lambda v: v['published_at']):  # в один день — по времени выхода
        m = re.match(r'(\d+)\s*\((.*)\)\s*$', v['id_or_title'])
        vid, title = (m.group(1), m.group(2)) if m else ('', v['id_or_title'])
        name = KNOWN.get(vid, '?')
        date = v['published_at'][:10]
        if name in have or date + name in have:
            continue
        sc = ROOT / 'content/scenes' / f'{name}.json'
        fmt = fmt_code(json.loads(sc.read_text(encoding='utf-8')).get('format')) if sc.exists() else '?'
        rel = re.fullmatch(r'g-(r\d+)', name)
        kind = hook_kind(title) if re.search(r'[԰-֏]', title) else '?'
        r = {f: '—' for f in FIELDS}
        r.update({'дата': date, 'ролик': rel.group(1) if rel else '—', 'файл': name, 'формат': fmt, 'тип вопроса': kind,
                  'длина': _secs(v['duration']), 'просмотры': v['views'] or '—',
                  'удержание 3 с %': v['retention_3s'] if v['retention_3s'].endswith('%') else '—',
                  'досмотры %': v['completion_rate'] or '—', 'среднее время с': _secs(v['avg_watch_time']),
                  'сохранения': v['saves'] or '—', 'пересылки': v['shares'] or '—', 'комментарии': v['comments'] or '—',
                  'новые подписчики': v['new_subscribers'] or '—'})
        rows.append(r)
        added.append(r)
    write_stats(rows)
    return added


def main(argv):
    if len(argv) >= 2 and argv[0] == 'add':
        print(SEP.join(add(argv[1], argv[2] if len(argv) > 2 else None).values()))
    elif len(argv) == 2 and argv[0] == 'import-csv':
        print(f'добавлено строк: {len(import_csv(argv[1]))} → {stats_path()}')
    elif argv[:1] == ['show']:
        for r in read_stats():
            print(SEP.join(r.values()))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
