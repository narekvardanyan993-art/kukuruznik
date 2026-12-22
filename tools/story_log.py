#!/usr/bin/env python3
"""Журнал историй студии (правило Нарека 20.12 19:46 «сценарии разные: не только финал, вся форма рассказа»).

Каждый вышедший ролик пишется в library/story-log.json: рамка рассказа, тип первой фразы, тип финала. Новая история
не проходит гейты П80–П82, если повторяет рамку из последних 5, тип финала из последних 3 (вопрос — не чаще 1 на 4)
или тип первой фразы прошлого ролика.

  python3 tools/story_log.py show
  python3 tools/story_log.py check ПАПКА [--words WORDS.json]      # то же, что гейты П80–П82
  python3 tools/story_log.py add ПАПКА --video "название" --date 2026-12-23 [--words WORDS.json]   # когда ролик ВЫШЕЛ

Объявления — в ПАПКА/story-meta.json: {"name": ..., "frame": ..., "final_type": ..., "first_type": ...};
у раскладок Duet A рамка берётся из story.json (поле frame). Вопрос в финале и в первой фразе узнаётся сам (знак «՞»).
"""
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(REPO, 'library', 'story-log.json')

FRAMES = {   # примеры рамок из правила + рамки, уже бывшие в роликах
    'загадка-разгадка', 'обратный-отсчёт', 'один-день-здания', 'от-первого-лица', 'миф-против-факта', 'одна-цифра',
    'было-стало', 'один-человек', 'три-вещи', 'детектив-по-уликам', 'хроника-возвращение', 'странная-деталь',
    'frame-loop', 'frame-but-therefore', 'frame-one-number', 'frame-was-is',   # карточки рамок Duet A (library/cards)
    'frame-countdown', 'frame-first-person', 'frame-one-day', 'frame-three-things',   # карточки рамок Duet B (дверь 21–22.12)
}
FINALS = {'вопрос', 'тёплая-мысль', 'неожиданный-факт', 'тишина-и-слово', 'посмотреть-вокруг', 'фраза-память'}
FIRSTS = {'вопрос', 'цифра', 'шок', 'представь', 'образ'}
N_FRAME, N_FINAL, N_FIRST = 5, 3, 1
MOTTO = 'Չկա'


def load_log():
    if not os.path.isfile(LOG):
        return []
    return json.load(open(LOG, encoding='utf-8'))['videos']


def phrases(words):
    if not words or not os.path.isfile(words):
        return []
    d = json.load(open(words, encoding='utf-8'))
    ph = [p.get('text', '') for p in d.get('phrases') or [] if p.get('text')]
    if not ph and d.get('words'):   # без фраз: режем по «։»
        cur, ph = [], []
        for w in d['words']:
            cur.append(w['w'])
            if w['w'].endswith(('։', '։»', '?', '…')):
                ph.append(' '.join(cur)); cur = []
        if cur:
            ph.append(' '.join(cur))
    return ph


def first_final(words):
    ph = phrases(words)
    if not ph:
        return None, None
    fin = ph[-1]
    if MOTTO in fin and len(ph) > 1:   # девиз — не финал
        fin = ph[-2]
    return ph[0], fin


def is_question(s):
    return '՞' in s or '?' in s


def auto_first(s):
    if is_question(s) or s.strip().startswith('Ինչո'):
        return 'вопрос'
    if re.match(r'^\s*Պատկերաց', s):
        return 'представь'
    if re.search(r'\d', s):
        return 'цифра'
    return None


def meta_of(d):
    m = {}
    sj = os.path.join(d, 'story.json')
    if os.path.isfile(sj):
        s = json.load(open(sj, encoding='utf-8'))
        m.update(name=s.get('name'), frame=s.get('frame'))
    mp = os.path.join(d, 'story-meta.json')
    if os.path.isfile(mp):
        m.update({k: v for k, v in json.load(open(mp, encoding='utf-8')).items() if v})
    m.setdefault('name', os.path.basename(os.path.normpath(d)))
    return m


def entry(d, words=None):
    """Рамка, тип первой фразы и тип финала новой истории (объявленные + узнанные по тексту)."""
    m = meta_of(d)
    first, fin = first_final(words)
    e = dict(name=m['name'], frame=m.get('frame'), first=first, final=fin)
    e['first_type'] = m.get('first_type') or (auto_first(first) if first else None)
    if fin and is_question(fin):
        e['final_type'] = 'вопрос'
    else:
        e['final_type'] = m.get('final_type')
    return e


def _prev(name):
    return [v for v in load_log() if v.get('name') != name]


def check_frame(e):
    if not e.get('frame'):
        return None
    out = []
    if e['frame'] not in FRAMES:
        out.append('рамка «%s» не из списка рамок (story_log.FRAMES): объявите одну из них или добавьте новую рамку в список' % e['frame'])
    prev = _prev(e['name'])[-N_FRAME:]
    hit = [v for v in prev if v.get('frame') == e['frame']]
    if hit:
        out.append('рамка «%s» уже была в последних %d роликах (%s) — не чаще 1 раза на %d' % (
            e['frame'], N_FRAME, ', '.join(v['video'] for v in hit), N_FRAME))
    return out


def check_final(e):
    if not e.get('final'):
        return None
    if not e.get('final_type'):
        return ['тип финала не объявлен (story-meta.json, final_type: %s)' % ', '.join(sorted(FINALS))]
    out = []
    if e['final_type'] not in FINALS:
        out.append('тип финала «%s» не из списка: %s' % (e['final_type'], ', '.join(sorted(FINALS))))
    prev = _prev(e['name'])[-N_FINAL:]
    hit = [v for v in prev if v.get('final_type') == e['final_type']]
    if hit:
        out.append('финал «%s» того же типа «%s», что у %s — тип финала не повторяет последние %d (вопрос — не чаще 1 на 4)' % (
            e['final'], e['final_type'], ', '.join(v['video'] for v in hit), N_FINAL))
    return out


def check_first(e):
    if not e.get('first'):
        return None
    t = e.get('first_type') or 'утверждение'
    prev = _prev(e['name'])[-N_FIRST:]
    out = []
    if e['first'].strip().startswith('Ինչո'):   # L5 Duet A (Студия 2.0): «Ինչո՞ւ» в начале — не чаще 1 на 4
        hit = [v for v in _prev(e['name'])[-3:] if (v.get('first') or '').strip().startswith('Ինչո')]
        if hit:
            out.append('первая фраза снова начинается с «Ինչո՞ւ», как у %s — не чаще 1 ролика на 4' % ', '.join(v['video'] for v in hit))
    for v in prev:
        if v.get('first_type') == t:
            out.append('первая фраза «%s» того же типа «%s», что у прошлого ролика (%s) — типы: %s' % (
                e['first'], t, v['video'], ', '.join(sorted(FIRSTS))))
    return out


def add(d, video, date, words=None):
    e = entry(d, words)
    log = load_log()
    log = [v for v in log if v.get('name') != e['name']]
    e.update(video=video, date=date)
    log.append(e)
    data = json.load(open(LOG, encoding='utf-8')) if os.path.isfile(LOG) else {}
    data['videos'] = log
    with open(LOG, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    return e


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    if argv[0] == 'show':
        for v in load_log():
            print('%-12s %-38s рамка %-20s первая %-10s финал %s' % (v.get('date'), v.get('video'), v.get('frame'), v.get('first_type'), v.get('final_type')))
        return 0
    if argv[0] == 'check':
        e = entry(argv[1], opt('--words'))
        print(json.dumps(e, ensure_ascii=False))
        red = 0
        for rid, f in (('П80', check_frame), ('П81', check_final), ('П82', check_first)):
            r = f(e)
            if r is None:
                print('пропуск %s' % rid)
            for x in r or []:
                print('КРАСНЫЙ %s: %s' % (rid, x)); red += 1
        return 1 if red else 0
    if argv[0] == 'add':
        e = add(argv[1], opt('--video'), opt('--date'), opt('--words'))
        print('в журнале: %s' % json.dumps(e, ensure_ascii=False))
        return 0
    raise SystemExit('команда: show | check | add')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
