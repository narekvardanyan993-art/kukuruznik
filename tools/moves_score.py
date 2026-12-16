#!/usr/bin/env python3
"""САМООБУЧЕНИЕ библиотеки приёмов: score каждого приёма = средний результат роликов, где он был (16.12.2026, Нарек: «да, самоучащаяся библиотека»).

Без ИИ и без сети. Читает _private/content-stats.json (цифры собирает tools/stats_collect.mjs), _private/digest-state.json
(снимки просмотров по дням) и content/moves-used.json; пишет _private/moves-score.json (в git не идёт: цифры каналов).

Результат ролика — число относительно медианы канала (1,0 = медиана; не больше RESULT_CAP, один вирусный ролик не решает судьбу приёма).
Одна мера на все ролики, чтобы числа были сравнимы; берётся первая, по которой ≥ MIN_BASIS вышедших роликов:
  1. avg_watch   — среднее время просмотра, с (Instagram+Facebook: «среднее N с» в поле retention); досмотр/удержание, если собирается;
  2. views48     — просмотры за 48 ч (снимок digest-state на дату выхода + 2 дня, сумма по площадкам);
  3. views_total — просмотры за всё время (сумма по площадкам), если 48 ч не собираются — ролики разного возраста несопоставимы, это слабая мера.
score приёма = среднее результата по вышедшим роликам с ним; n — число таких роликов. n < MIN_N (3) → score «нет данных» (None), ничего не выдумываем.
Выбор приёмов (tools/moves.py pick): ~70 % — лучшие по score, ~30 % — без данных.

  python3 tools/moves_score.py            # пересчитать и показать сводку
  python3 tools/moves_score.py --json     # то же, в JSON
Подключено к ежедневной сводке: tools/morning_digest.py → «Приёмы». Тесты: python3 tools/test_moves.py"""
import datetime as dt, json, re, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import moves as mv

STATS = ROOT / '_private' / 'content-stats.json'
STATE = ROOT / '_private' / 'digest-state.json'
MIN_BASIS = 5       # меньше стольких роликов с мерой — берём следующую меру
RESULT_CAP = 3.0    # потолок результата ролика (в медианах канала)
MIN_N = mv.MIN_N


def avg_watch(text):
    m = re.search(r'среднее\s+(\d+(?:[.,]\d+)?)\s*с', str(text or ''))
    return float(m.group(1).replace(',', '.')) if m else None


def _ok(r):
    return not r.get('missing')


def measures(stats, snaps, rel_dates):
    """{мера: {ролик: значение}} по вышедшим роликам (rel_dates: ролик → дата выхода ГГГГ-ММ-ДД)."""
    rows = [r for r in (stats or {}).get('rows', []) if _ok(r) and r.get('id') in rel_dates]
    aw, vt, v48 = {}, {}, {}
    for r in rows:
        a = avg_watch(r.get('retention'))
        if a is not None:
            aw.setdefault(r['id'], []).append(a)
        if isinstance(r.get('views'), (int, float)):
            vt[r['id']] = vt.get(r['id'], 0) + r['views']
    for rel, d in rel_dates.items():
        try:
            day = (dt.date.fromisoformat(d) + dt.timedelta(days=2)).isoformat()
        except (TypeError, ValueError):
            continue
        sn = (snaps or {}).get(day)
        if sn:
            tot = sum(v for k, v in sn.items() if k.split('|')[0] == rel and isinstance(v, (int, float)))
            if tot:
                v48[rel] = tot
    return {'avg_watch': {k: sum(v) / len(v) for k, v in aw.items()}, 'views48': v48, 'views_total': vt}


def compute(stats=None, used=None, snaps=None, lib=None):
    """Весь пересчёт. Возвращает словарь для _private/moves-score.json."""
    stats = stats if stats is not None else mv._read(STATS, {'rows': []})
    used = used if used is not None else mv.load_used()
    snaps = snaps if snaps is not None else mv._read(STATE, {})
    lib = lib if lib is not None else mv.load_library()
    rel = [e for e in used.get('releases', []) if e.get('released', True) and e.get('date')]
    rel_dates = {e['release']: e['date'] for e in rel}
    ms = measures(stats, snaps, rel_dates)
    basis = next((b for b in ('avg_watch', 'views48', 'views_total') if len(ms[b]) >= MIN_BASIS), None)
    out = {'computed': dt.datetime.now().isoformat(timespec='seconds'), 'basis': basis, 'releases': {}, 'moves': {}, 'median': None,
           'note': 'результат = значение / медиана, потолок %.1f; n < %d роликов — «нет данных»' % (RESULT_CAP, MIN_N)}
    res = {}
    if basis:
        vals = ms[basis]
        med = statistics.median(vals.values())
        out['median'] = med
        for k, v in vals.items():
            res[k] = min(v / med, RESULT_CAP) if med else None
            out['releases'][k] = {'value': round(v, 2), 'result': round(res[k], 3) if res[k] is not None else None}
    for m in lib.get('moves', []):
        rs = [e['release'] for e in rel if m['id'] in e.get('moves', [])]
        sc = [res[r] for r in rs if res.get(r) is not None]
        n = len(sc)
        out['moves'][m['id']] = {'used': len(rs), 'n': n, 'score': round(sum(sc) / n, 3) if n >= MIN_N else None,
                                 'status': 'ok' if n >= MIN_N else 'нет данных'}
    return out


def write(res, path=None):
    p = Path(path or mv._p('moves-score.json', mv.SCORE_PATH))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return p


BASIS_RU = {'avg_watch': 'среднее время просмотра', 'views48': 'просмотры за 48 ч', 'views_total': 'просмотры за всё время (слабая мера)', None: 'нет меры'}


def summary_lines(res, lib=None, picks=None):
    """Строки для сводки (без ИИ): мера, лучшие, сколько без данных, набор на следующий ролик."""
    lib = lib if lib is not None else mv.load_library()
    names = {m['id']: m['name'] for m in lib.get('moves', [])}
    ms = res.get('moves', {})
    scored = sorted(((v['score'], k, v['n']) for k, v in ms.items() if v.get('score') is not None), reverse=True)
    nod = sum(1 for v in ms.values() if v.get('score') is None)
    lines = [f'Мера: {BASIS_RU.get(res.get("basis"))}; роликов с мерой: {len(res.get("releases", {}))}; приёмов в библиотеке: {len(ms)}']
    if scored:
        lines.append('Лучшие: ' + '; '.join(f'{names.get(k, k)} {s:.2f}× (n={n})' for s, k, n in scored[:3]))
        if len(scored) > 3:
            lines.append('Слабые: ' + '; '.join(f'{names.get(k, k)} {s:.2f}× (n={n})' for s, k, n in scored[-2:]))
    else:
        lines.append(f'Лучших нет: ни у одного приёма нет {MIN_N} роликов с мерой — «нет данных», выбор пока вслепую (70 % всё равно берём из лучших, когда они появятся)')
    lines.append(f'Нет данных (< {MIN_N} роликов): {nod} из {len(ms)}')
    if picks:
        lines.append('Набор на следующий ролик (70/30): ' + '; '.join(f'{names.get(x, x)} [{t}]' for x, t in picks))
    return lines


def main(argv):
    res = compute()
    p = write(res)
    if '--json' in argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print('\n'.join(summary_lines(res)))
        print('->', p.relative_to(ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
