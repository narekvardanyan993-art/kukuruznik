#!/usr/bin/env python3
"""БИБЛИОТЕКА ПРИЁМОВ и ГЕЙТ НОВИЗНЫ (С33, 16.12.2026; Нарек: «не копировать эталоны, не делать однотипные»).

Приём = одно движение/ход (не шаблон ролика): content/moves.json. Что было в каждом вышедшем ролике — content/moves-used.json.
Ролик объявляет свои приёмы в meta.moves (список id). Гейт (с r29, tools/studio_law.py → law_novelty):
  (а) ≥ 2 приёма, которых не было в последних 5 вышедших роликах;
  (б) крючок (meta.hook_type) и структура (meta.axes.form) не повторяют ни один из последних 3;
  (в) не больше 40 % приёмов из одного эталона (ref; наши собственные «chka» и «studio» — не эталоны, не считаются).
Красный всегда называет, какими приёмами заменить. score приёмов считает tools/moves_score.py (_private/moves-score.json);
выбор — ~70 % приёмов с лучшим score, ~30 % новые/непроверенные (pick).

  python3 tools/moves.py list [--effect hook|retention|surprise|finale]
  python3 tools/moves.py pick [k=6] [--seed N]         # набор приёмов под сценарий: 70/30 и сразу по гейту новизны
  python3 tools/moves.py check content/scenes/<имя>.json
  python3 tools/moves.py record content/scenes/<имя>.json   # после выхода: дописать ролик в moves-used.json
Тесты: python3 tools/test_moves.py"""
import json, os, random, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB_PATH = ROOT / 'content/moves.json'
USED_PATH = ROOT / 'content/moves-used.json'
SCORE_PATH = ROOT / '_private/moves-score.json'
ENV_DIR = 'CHKA_MOVES_DIR'   # тесты других гейтов подставляют свою папку с moves.json / moves-used.json / moves-score.json

NOVELTY_FROM = 29         # с какого ролика гейт (после Конда v5 = r28)
LAST_MOVES = 5            # (а) окно «последние 5 роликов»
NEW_MIN = 2               # (а) новых приёмов не меньше
LAST_STYLE = 3            # (б) окно «последние 3»: крючок и структура
SHARE_MAX = 0.40          # (в) доля приёмов одного эталона
EXEMPT_REFS = ('chka', 'studio')   # свои приёмы и законы студии — не «эталон», копией не считаются
EXPLOIT_SHARE = 0.70      # самообучение: доля приёмов с лучшим score
MIN_N = 3                 # меньше роликов — score «нет данных»
SIMILAR = 0.6             # схожесть формулировок крючка/структуры (Жаккар по основам слов) — «то же самое»
EFFECTS = ('hook', 'retention', 'surprise', 'finale')


def _read(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def _p(name, default):
    d = os.environ.get(ENV_DIR)
    return Path(d) / name if d else default


def load_library(path=None):
    return _read(path or _p('moves.json', LIB_PATH), {'moves': [], 'forms': []})


def load_used(path=None):
    return _read(path or _p('moves-used.json', USED_PATH), {'releases': []})


def load_score(path=None):
    return _read(path or _p('moves-score.json', SCORE_PATH), None)


def by_id(lib):
    return {m['id']: m for m in lib.get('moves', [])}


def rel_num(r):
    m = re.search(r'\d+', str(r or ''))
    return int(m.group()) if m else 0


def on(S):
    m = S.get('meta') or {}
    return rel_num(m.get('release')) >= NOVELTY_FROM or bool(m.get('novelty'))


def past_releases(used, cur_num, cur_rel=None, scene=None):
    """Вышедшие ролики до текущего (сам ролик и его пересборки не в счёт — ни по номеру выпуска, ни по имени сцены), старые → новые.
    Имя сцены нужно, когда закон «примеряют» к уже вышедшему ролику под другим номером (studio_law.py <сцена> ставит r29): запись самого ролика не прошлое."""
    return [e for e in used.get('releases', []) if e.get('released', True) and rel_num(e.get('release')) < cur_num and e.get('release') != cur_rel
            and not (scene and e.get('scene') == scene)]


# ---------- сходство формулировок ----------
def _stems(t):
    return {w[:5] for w in re.findall(r'[\wԱ-֏]+', str(t or '').lower()) if len(w) >= 3}


def similar(a, b):
    a, b = str(a or '').strip().lower(), str(b or '').strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    A, B = _stems(a), _stems(b)
    return bool(A and B) and len(A & B) / len(A | B) >= SIMILAR


# ---------- предложения замены ----------
def _score_of(score, mid):
    s = ((score or {}).get('moves') or {}).get(mid) or {}
    return s.get('score') if s.get('n', 0) >= MIN_N else None


def _tag(m, score):
    s = _score_of(score, m['id'])
    return f'«{m["name"]}» ({m["id"]}; ' + ('реализован' if m.get('remotion') != 'нет' else 'в Remotion нет') + (f'; score {s:.2f}' if s is not None else '; нет данных') + ')'


def suggest(lib, exclude, k=3, effect=None, score=None, refs_not=()):
    """Кандидаты на замену: не в exclude, реализуемые вперёд, лучший score вперёд, неизвестные — после лучших, но до худших."""
    c = [m for m in lib.get('moves', []) if m['id'] not in exclude and (effect is None or m['effect'] == effect) and m.get('ref') not in refs_not]
    def key(m):
        s = _score_of(score, m['id'])
        return (m.get('remotion') == 'нет', -(s if s is not None else 1.0), m['id'])
    return [_tag(m, score) for m in sorted(c, key=key)[:k]]


# ---------- ГЕЙТ НОВИЗНЫ ----------
def law_novelty(S, used=None, lib=None, score=None):
    """С33: новизна ролика относительно библиотеки и прошлых выходов; до r29 — молчит."""
    if not on(S):
        return []
    lib = lib if lib is not None else load_library()
    used = used if used is not None else load_used()
    score = score if score is not None else load_score()
    ids = by_id(lib)
    meta = S.get('meta') or {}
    mv = [x for x in dict.fromkeys(meta.get('moves') or []) if isinstance(x, str)]
    if not mv:
        return ['С33 meta.moves пусто: перед сценарием выбери приёмы из библиотеки (python3 tools/moves.py pick 6) и впиши их id — гейт новизны, docs/MOVES.md §3']
    unknown = [x for x in mv if x not in ids]
    if unknown:
        return [f'С33 meta.moves: нет в content/moves.json: {", ".join(unknown)} — заведи приём в библиотеке (id, ref, effect, does…) или возьми существующий: ' + '; '.join(suggest(lib, set(mv), 3, score=score))]
    past = past_releases(used, rel_num(meta.get('release')), meta.get('release'), S.get('name'))
    err = []
    # (а) ≥ 2 приёма не из последних 5
    win = past[-LAST_MOVES:]
    seen = {x for e in win for x in e.get('moves', [])}
    fresh = [x for x in mv if x not in seen]
    if len(fresh) < NEW_MIN:
        need = NEW_MIN - len(fresh)
        names = ', '.join(e['release'] for e in win)
        err.append(f'С33(а) новых приёмов {len(fresh)} из ≥{NEW_MIN}: остальные уже были в последних {LAST_MOVES} роликах ({names}). '
                   f'Замени {need} из повторных ({", ".join(x for x in mv if x in seen)}) на: ' + '; '.join(suggest(lib, seen | set(mv), 3, score=score)))
    # (б) крючок и структура — не как у последних 3
    last3 = past[-LAST_STYLE:]
    hook = meta.get('hook_type')
    form = (meta.get('axes') or {}).get('form') or meta.get('structure')
    for e in last3:
        if similar(hook, e.get('hook')):
            used_hooks = {x for q in last3 for x in q.get('moves', [])}
            err.append(f'С33(б) крючок «{hook}» повторяет {e["release"]} («{e.get("hook")}») — не как у последних {LAST_STYLE}. Замени крючок на приём: '
                       + '; '.join(suggest(lib, used_hooks | set(mv), 3, effect='hook', score=score)))
            break
    if not form:
        err.append('С33(б) нет структуры: впиши meta.axes.form (форма рассказа, docs/STUDIO.md §6)')
    else:
        for e in last3:
            if similar(form, e.get('structure')):
                free = [f for f in lib.get('forms', []) if not any(similar(f, q.get('structure')) for q in last3)]
                err.append(f'С33(б) структура «{form}» повторяет {e["release"]} («{e.get("structure")}») — не как у последних {LAST_STYLE}. Другая форма: '
                           + (', '.join(free[:4]) or 'добавь форму в content/moves.json → forms'))
                break
    # (в) не больше 40 % приёмов из одного эталона
    cnt = {}
    for x in mv:
        r = ids[x].get('ref')
        if r not in EXEMPT_REFS:
            cnt.setdefault(r, []).append(x)
    for r, xs in cnt.items():
        if len(xs) / len(mv) > SHARE_MAX:
            allow = int(SHARE_MAX * len(mv))
            drop = len(xs) - allow
            err.append(f'С33(в) {len(xs)} из {len(mv)} приёмов ({len(xs) / len(mv):.0%}) — из эталона «{r}» ({", ".join(xs)}); больше {SHARE_MAX:.0%} — копия. '
                       f'Замени {drop} на приёмы другого происхождения: ' + '; '.join(suggest(lib, seen | set(mv), 3, score=score, refs_not=(r,))))
    return err


# ---------- ВЫБОР (самообучение: 70 % лучшие по score, 30 % новые/непроверенные) ----------
def pick(k, lib=None, used=None, score=None, release=None, seed=0, implementable=True):
    """k приёмов: ~70 % — с лучшим score (n ≥ 3), ~30 % — без данных. Набор сразу проходит (а) и (в) гейта.
    Если приёмов с данными мало — недостающее добирается из непроверенных (метка «новый»). Возвращает [(id, 'лучший'|'новый')]."""
    lib = lib if lib is not None else load_library()
    used = used if used is not None else load_used()
    score = score if score is not None else load_score()
    ids = by_id(lib)
    cur = rel_num(release) or NOVELTY_FROM
    win = past_releases(used, cur, release)[-LAST_MOVES:]
    seen = {x for e in win for x in e.get('moves', [])}
    pool = [m for m in lib['moves'] if not implementable or m.get('remotion') != 'нет']
    good = sorted((m for m in pool if _score_of(score, m['id']) is not None), key=lambda m: -_score_of(score, m['id']))
    unk = [m for m in pool if _score_of(score, m['id']) is None]
    n_good = round(EXPLOIT_SHARE * k)
    for attempt in range(400):
        rng = random.Random(seed * 1000 + attempt)
        g = good[:max(n_good * 2, n_good)]
        rng.shuffle(g)
        chosen = [(m['id'], 'лучший') for m in g[:n_good]]
        rest = k - len(chosen)
        u = unk[:]
        rng.shuffle(u)
        chosen += [(m['id'], 'новый') for m in u[:rest]]
        if len(chosen) < k:
            return chosen   # библиотека меньше k
        mv = [c[0] for c in chosen]
        fresh = [x for x in mv if x not in seen]
        if len(fresh) < min(NEW_MIN, k):
            continue
        shares = {}
        for x in mv:
            r = ids[x]['ref']
            if r not in EXEMPT_REFS:
                shares[r] = shares.get(r, 0) + 1
        if any(v / k > SHARE_MAX for v in shares.values()):
            continue
        return chosen
    return chosen


# ---------- запись в журнал приёмов ----------
def record(scene_path, used_path=None, date=None):
    """После выхода ролика: строка в moves-used.json (по meta сцены). Ролик уже есть — строка обновляется."""
    import datetime as dt
    S = json.loads(Path(scene_path).read_text(encoding='utf-8'))
    m = S.get('meta') or {}
    if not m.get('moves'):
        raise SystemExit('в сцене нет meta.moves')
    p = Path(used_path or _p('moves-used.json', USED_PATH))
    used = load_used(p)
    row = {'release': m.get('release'), 'scene': Path(scene_path).stem, 'date': date or dt.date.today().isoformat(), 'released': True,
           'hook': m.get('hook_type'), 'structure': (m.get('axes') or {}).get('form') or m.get('structure'),
           'format': m.get('format'), 'moves': list(dict.fromkeys(m['moves'])), 'basis': 'сцена: meta.moves', 'confidence': 'высокая'}
    rs = used['releases']
    for i, e in enumerate(rs):
        if e.get('release') == row['release'] and e.get('scene') == row['scene']:
            rs[i] = row
            break
    else:
        rs.append(row)
    p.write_text(json.dumps(used, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return row


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    lib, used, score = load_library(), load_used(), load_score()
    if cmd == 'list':
        eff = rest[rest.index('--effect') + 1] if '--effect' in rest else None
        for m in lib['moves']:
            if eff and m['effect'] != eff:
                continue
            s = ((score or {}).get('moves') or {}).get(m['id']) or {}
            sc = f'{s["score"]:.2f}× n={s["n"]}' if s.get('score') is not None else f'нет данных (n={s.get("n", 0)})'
            print(f'{m["id"]:28} {m["effect"]:9} {m["ref"]:8} {m["remotion"]:4} {sc:20} {m["name"]}')
        return 0
    if cmd == 'pick':
        k = int(rest[0]) if rest and rest[0].isdigit() else 6
        seed = int(rest[rest.index('--seed') + 1]) if '--seed' in rest else 0
        ids = by_id(lib)
        for x, tag in pick(k, lib, used, score, seed=seed):
            print(f'{x:28} {tag:7} {ids[x]["name"]}')
        return 0
    if cmd == 'check':
        S = json.loads(Path(rest[0]).read_text(encoding='utf-8'))
        S.setdefault('meta', {})['novelty'] = True
        e = law_novelty(S, used, lib, score)
        print('ЗЕЛЁНЫЙ' if not e else f'КРАСНЫХ {len(e)}')
        for x in e:
            print('  -', x)
        return 1 if e else 0
    if cmd == 'record':
        print(json.dumps(record(rest[0]), ensure_ascii=False))
        return 0
    print('неизвестная команда:', cmd)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
