#!/usr/bin/env python3
"""Монтажёр, шаг 3 (Duet B, 19.12): ВХОДНАЯ ДВЕРЬ студии — всё новое (приём, переход, звук, рамка рассказа) приходит только так:
карточка → демо на тестовом ролике → советник принимает или отклоняет ПАЧКОЙ. Правило П50 книги docs/STUDIO-RULES.md.

  python3 tools/studio_door.py add карточка.json            # новая карточка library/cards/ID.json, статус «кандидат»
  python3 tools/studio_door.py demo ID путь-к-демо [--measure "что изменилось"]   # демо на тестовом ролике → «на пробе»
  python3 tools/studio_door.py batch [--date 2026-12-19]    # пачка для советника: report/studio/door/batch-ДАТА.md (одна в день)
  python3 tools/studio_door.py decide ID принят|отклонён --by советник [--reason "почему"]   # записать решение советника из папки
  python3 tools/studio_door.py list [--status кандидат]

Порядок жёсткий: без демо карточку не принять; отклонённая — только с причиной; кандидатов ≤ 5 в день от одного владельца
(агента), пачка — одна в день. Решение пишет тот, кто переносит ответ советника из папки; дверь сама ничего не принимает.
Карточку не удаляем: отклонённая остаётся с причиной (чтобы не приносить то же второй раз).
"""
import datetime
import glob
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
import studio_gates as sg  # noqa: E402

BATCH_DIR = os.path.join(REPO, 'report', 'studio', 'door')
SECTIONS = ('frame', 'scene', 'move', 'transition', 'sound', 'style', 'voice', 'other')
ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{2,60}$')


def today():
    return datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc).astimezone(
        datetime.timezone(datetime.timedelta(hours=4))).date().isoformat()   # день по Еревану


def path_of(cid):
    return os.path.join(sg.CARDS, cid + '.json')


def load(cid):
    p = path_of(cid)
    if not os.path.isfile(p):
        raise SystemExit('карточки %s нет' % cid)
    with open(p, encoding='utf-8') as fh:
        return json.load(fh)


def save(c):
    os.makedirs(sg.CARDS, exist_ok=True)
    with open(path_of(c['id']), 'w', encoding='utf-8') as fh:
        json.dump(c, fh, ensure_ascii=False, indent=2)
        fh.write('\n')


def all_cards():
    out = []
    for f in sorted(glob.glob(os.path.join(sg.CARDS, '*.json'))):
        try:
            with open(f, encoding='utf-8') as fh:
                out.append(json.load(fh))
        except ValueError:
            pass
    return out


def add(src, day=None):
    with open(src, encoding='utf-8') as fh:
        c = json.load(fh)
    day = day or today()
    errs = []
    if not ID_RE.match(str(c.get('id', ''))):
        errs.append('id: латиница, цифры и дефис, 3–61 знак')
    if os.path.isfile(path_of(str(c.get('id')))):
        errs.append('карточка %s уже есть' % c.get('id'))
    for k in ('title', 'what', 'source', 'owner'):
        if not str(c.get(k, '')).strip():
            errs.append('пустое поле %s' % k)
    if c.get('section') not in SECTIONS:
        errs.append('section — одно из %s' % ', '.join(SECTIONS))
    ids = {x.get('id') for x in all_cards()}
    for x in c.get('conflicts', []) or []:
        if x not in ids:
            errs.append('конфликт с несуществующей карточкой %s' % x)
    n = sum(1 for x in all_cards() if x.get('owner') == c.get('owner') and x.get('date') == day and x.get('status') == 'кандидат')
    if n >= sg.CARDS_PER_DAY:
        errs.append('у %s уже %d кандидатов за %s — не больше %d в день (П50)' % (c.get('owner'), n, day, sg.CARDS_PER_DAY))
    if errs:
        raise SystemExit('не принято в дверь:\n  ' + '\n  '.join(errs))
    c.update(status='кандидат', date=day, version=c.get('version', 1), conflicts=c.get('conflicts', []) or [],
             demo=c.get('demo', ''), measure=c.get('measure', ''))
    save(c)
    return c


def demo(cid, path, measure=None):
    c = load(cid)
    if c['status'] not in ('кандидат', 'на пробе'):
        raise SystemExit('%s уже «%s» — демо не нужно' % (cid, c['status']))
    if not os.path.exists(os.path.join(REPO, path)) and not os.path.exists(path):
        raise SystemExit('демо %s не найдено' % path)
    c['demo'] = os.path.relpath(os.path.abspath(path), REPO) if os.path.exists(path) else path
    if measure:
        c['measure'] = measure
    if not str(c.get('measure', '')).strip():
        raise SystemExit('нужно --measure: что изменилось на тестовом ролике (баллы зрителя, гейты, длина)')
    c['status'] = 'на пробе'
    save(c)
    return c


def batch(day=None):
    day = day or today()
    out = os.path.join(BATCH_DIR, 'batch-%s.md' % day)
    if os.path.exists(out):
        raise SystemExit('пачка за %s уже есть (%s) — одна в день' % (day, os.path.relpath(out, REPO)))
    ready = [c for c in all_cards() if c.get('status') == 'на пробе']
    waiting = [c for c in all_cards() if c.get('status') == 'кандидат']
    if not ready:
        raise SystemExit('нет карточек «на пробе» — сначала демо')
    L = ['# Входная дверь студии — пачка %s' % day, '',
         'Карточки с демо на тестовом ролике. Советник: по каждой «принят» или «отклонён» с причиной '
         '(документ «ОТВЕТ советника — дверь %s»).' % day, '']
    for i, c in enumerate(ready, 1):
        L += ['%d. **%s** (%s, %s, владелец %s) — %s' % (i, c['title'], c['id'], c['section'], c['owner'], c['what']),
              '   - источник: %s' % c['source'], '   - демо: %s' % c['demo'], '   - что изменилось: %s' % c['measure']]
        if c.get('conflicts'):
            L.append('   - спорит с: %s' % ', '.join(c['conflicts']))
    if waiting:
        L += ['', 'Ещё без демо (в пачку не идут): ' + ', '.join('%s (%s)' % (c['id'], c['owner']) for c in waiting)]
    os.makedirs(BATCH_DIR, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(L) + '\n')
    return out, ready


def decide(cid, verdict, by, reason=None):
    if verdict not in ('принят', 'отклонён'):
        raise SystemExit('решение — «принят» или «отклонён»')
    if not by:
        raise SystemExit('нужно --by: чьё решение (советник)')
    c = load(cid)
    if c['status'] != 'на пробе':
        raise SystemExit('%s в статусе «%s» — решать можно только карточку «на пробе» (с демо)' % (cid, c['status']))
    if verdict == 'отклонён' and not (reason or '').strip():
        raise SystemExit('отклонённая карточка — только с причиной (--reason)')
    c.update(status=verdict, decided_by=by, decided=today())
    if reason:
        c['reason'] = reason
    save(c)
    return c


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    opt = lambda k: rest[rest.index(k) + 1] if k in rest and rest.index(k) + 1 < len(rest) else None
    if cmd == 'add':
        c = add(rest[0], opt('--date'))
        print('в двери: %s — «%s», кандидат от %s' % (c['id'], c['title'], c['owner']))
    elif cmd == 'demo':
        c = demo(rest[0], rest[1], opt('--measure'))
        print('%s на пробе, демо %s' % (c['id'], c['demo']))
    elif cmd == 'batch':
        out, ready = batch(opt('--date'))
        print('пачка: %s (%d карточек)' % (os.path.relpath(out, REPO), len(ready)))
    elif cmd == 'decide':
        c = decide(rest[0], rest[1], opt('--by'), opt('--reason'))
        print('%s: %s (%s)' % (c['id'], c['status'], c['decided_by']))
    elif cmd == 'list':
        st = opt('--status')
        for c in all_cards():
            if not st or c.get('status') == st:
                print('%-28s %-10s %-8s %s' % (c.get('id'), c.get('status'), c.get('owner'), c.get('title')))
    else:
        raise SystemExit('команда: add | demo | batch | decide | list')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
