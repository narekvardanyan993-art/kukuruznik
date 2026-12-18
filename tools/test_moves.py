#!/usr/bin/env python3
"""Тесты библиотеки приёмов, гейта новизны (С33) и самообучения score: python3 tools/test_moves.py
Гейты и счёт — на синтетической библиотеке (без чужих данных); настоящую библиотеку проверяет t_real_library."""
import copy, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import moves as mv
import moves_score as ms
import studio_law as sl


def lib_():
    mk = lambda i, ref, eff='retention', rem='да': {'id': i, 'name': 'Приём ' + i, 'ref': ref, 'effect': eff, 'remotion': rem}
    return {'forms': ['через одного человека', 'через один предмет', 'письмо / дневник', 'обратный отсчёт'],
            'moves': [mk('a1', 'narek-1'), mk('a2', 'narek-1'), mk('a3', 'narek-1'), mk('b1', 't1'), mk('b2', 't1'), mk('c1', 't2'), mk('c2', 't2'),
                      mk('d1', 'e03'), mk('d2', 'e05'), mk('h1', 'chka', 'hook'), mk('h2', 'chka', 'hook'), mk('h3', 't3', 'hook'),
                      mk('f1', 'chka', 'finale'), mk('s1', 'studio', 'surprise'), mk('x1', 'e06', rem='нет'), mk('x2', 'e07')]}


def used_():
    E = lambda r, hook, form, mvs, rel=True: {'release': r, 'scene': 'g-' + r, 'date': '2026-12-%02d' % int(r[1:]) if len(r) < 4 else None, 'released': rel,
                                              'hook': hook, 'structure': form, 'moves': mvs}
    return {'releases': [E('r20', 'знаешь, что стояло?', 'через одного человека', ['a1', 'b1']),
                         E('r21', 'проходишь мимо?', 'письмо / дневник', ['a2', 'c1']),
                         E('r22', 'звук эпохи', 'обратный отсчёт', ['b2', 'd1']),
                         E('r23', 'от лица места', 'через один предмет', ['c2', 'h1']),
                         E('r24', 'кто?', 'загадка с разгадкой', ['d2', 'h2']),
                         E('r25', 'отклонён', 'через один предмет', ['x2'], rel=False)]}


def scene(**kw):
    m = {'release': 'r26', 'novelty': True, 'hook_type': 'угадаешь?', 'axes': {'form': 'разговор двух времён'}, 'moves': ['a3', 'h3', 'f1', 's1', 'b1']}
    m.update(kw)
    return {'meta': m}


def gate(S):
    return mv.law_novelty(S, used_(), lib_(), None)


def has(err, frag):
    assert any(frag in e for e in err), f'нет «{frag}» в {err}'


def t_green():
    """a3 h3 f1 s1 новые; b1 был — но новых ≥ 2; крючок и форма новые; эталонов narek-1: 1/5, t1: 1/5."""
    e = gate(scene())
    assert e == [], e


def t_before_r29_silent():
    S = scene(release='r12', novelty=False)
    S['meta']['moves'] = []
    assert mv.law_novelty(S, used_(), lib_()) == [] and sl.law_novelty(S) == []   # r12 < r29: закон молчит


def t_gate_active_from_r29_and_flag():
    S = {'meta': {'release': 'r29'}}
    assert mv.on(S) and not mv.on({'meta': {'release': 'r28'}}) and mv.on({'meta': {'release': 'r28', 'novelty': True}})
    has(mv.law_novelty(S, used_(), lib_()), 'meta.moves пусто')                      # новый ролик обязан объявить приёмы


def t_unknown_id_red():
    e = gate(scene(moves=['a3', 'ZZ']))
    has(e, 'нет в content/moves.json: ZZ')
    assert 'Приём' in ' '.join(e), 'красный должен предлагать существующие приёмы'


def t_a_two_new_required_with_replacement():
    """(а): последние 5 вышедших — r20…r24 (r25 отклонён и не считается). Из них b1 a1 a2 c1 b2 d1 c2 h1 d2 h2."""
    e = gate(scene(moves=['a1', 'b1', 'c1', 'f1', 'd1', 's1']))   # новых два (f1, s1)? f1 s1 — да → зелёный
    assert [x for x in e if 'С33(а)' in x] == [], e
    e = gate(scene(moves=['a1', 'b1', 'c1', 'f1', 'd1']))        # новый один (f1)
    has(e, 'С33(а) новых приёмов 1 из ≥2')
    has(e, 'Замени 1 из повторных')
    assert 'f1' not in e[0].split('Замени')[1].split('на:')[0] and 'h3' in e[0] or 's1' in e[0], e[0]   # предложены новые приёмы, не последние-5
    has(gate(scene(moves=['a1', 'b1'])), 'новых приёмов 0 из ≥2')


def t_a_rejected_release_not_counted():
    """x2 был только в отклонённом r25 (released:false) — для гейта он «новый»."""
    e = gate(scene(moves=['x2', 's1', 'a1', 'b1']))
    assert [x for x in e if 'С33(а)' in x] == [], e


def t_a_window_is_last_five():
    """r20 (a1) выпадает из окна, когда за ним ≥ 5 выходов: a1 снова «новый»."""
    u = used_()
    u['releases'].append({'release': 'r26', 'scene': 'g-r26', 'date': '2026-12-26', 'released': True, 'hook': 'ещё', 'structure': 'ещё', 'moves': ['s1']})
    S = scene(release='r27', moves=['a1', 'b1', 's1', 'f1'])   # окно r22…r26: a1 нет → новый; b1 есть в r22 (b2?) нет: b1 был r20
    e = mv.law_novelty(S, u, lib_(), None)
    assert [x for x in e if 'С33(а)' in x] == [], e


def t_b_hook_not_as_last_three():
    e = gate(scene(hook_type='кто?'))                  # r24 «кто?» — один из последних 3
    has(e, 'С33(б) крючок «кто?» повторяет r24')
    has(e, 'Замени крючок на приём')
    e = gate(scene(hook_type='Знаешь, что стояло?'))   # r20 «знаешь, что стояло?» — вне последних 3 (r22–r24) → можно
    assert not [x for x in e if 'крючок' in x], e


def t_b_structure_not_as_last_three():
    e = gate(scene(axes={'form': 'Через один предмет'}))     # r23 — в последних 3
    has(e, 'С33(б) структура')
    has(e, 'Другая форма')
    assert 'через один предмет' not in e[0].split('Другая форма')[1], 'в предложенных формах — только свободные'
    e = gate(scene(axes={'form': 'через одного человека'}))  # r20 — вне окна
    assert not [x for x in e if 'структура' in x], e
    S = scene(); del S['meta']['axes']
    has(gate(S), 'нет структуры')


def t_c_share_of_one_reference_max_40():
    e = gate(scene(moves=['a1', 'a2', 'a3', 'f1', 's1']))     # narek-1: 3 из 5 = 60 %
    has(e, 'С33(в) 3 из 5 приёмов (60%) — из эталона «narek-1»')
    has(e, 'Замени 1')
    assert 'a1' not in e[-1].split('на приёмы другого происхождения:')[1] and 'narek-1' not in e[-1].split('происхождения:')[1], e[-1]
    ok = gate(scene(moves=['a3', 'a2', 'b2', 'c2', 'f1', 'h3', 's1']))   # 2 из 7 = 29 % — зелёное по (в)
    assert not [x for x in ok if 'С33(в)' in x], ok
    two = gate(scene(moves=['a3', 'h3', 'f1', 's1', 'd2']))
    assert not [x for x in two if 'С33(в)' in x]


def t_c_own_moves_not_a_copy():
    """chka и studio — не эталоны: хоть все приёмы свои — копией не считается."""
    e = gate(scene(moves=['h1', 'h2', 'f1', 's1']))
    assert not [x for x in e if 'С33(в)' in x], e


def t_rebuild_same_release_not_counted():
    u = used_()
    u['releases'].append({'release': 'r26', 'scene': 'g-r26', 'date': '2026-12-26', 'released': True, 'hook': 'угадаешь?', 'structure': 'разговор двух времён', 'moves': ['a3', 'h3', 'f1', 's1', 'b1']})
    e = mv.law_novelty(scene(), u, lib_(), None)    # пересборка r26: свой выход прошлым не считается
    assert e == [], e


def t_own_release_excluded_by_scene_name():
    """16.12: studio_law.py <сцена> примеряет закон под r29 — запись самого ролика (r24, сцена g-r24) не «прошлое»: ложный С33(б) «крючок повторяет r24»."""
    S = scene(release='r29', hook_type='кто?', axes={'form': 'загадка с разгадкой'})
    has(gate(S), 'С33(б) крючок «кто?» повторяет r24')                      # без имени сцены — красный (как у чужого ролика)
    S['name'] = 'g-r24'
    e = gate(S)
    assert not [x for x in e if 'С33(б)' in x], e                           # со своим именем — свой выпуск исключён
    S['name'] = 'g-other'
    has(gate(S), 'С33(б)')                                                  # чужое имя ничего не исключает


def t_similar_texts():
    assert mv.similar('Знаешь, что стояло?', 'знаешь, что стояло?')
    assert mv.similar('вопрос-ставка → линия по времени', 'вопрос-ставка: линия по времени')
    assert not mv.similar('письмо / дневник', 'через один предмет') and not mv.similar('', 'x')


def t_law_studio_includes_novelty():
    assert 'law_novelty' in sl.law_studio.__code__.co_names, 'С33 должен входить в law_studio'


# ---------- самообучение ----------
def stats_(avg=None, views=None):
    rows = []
    for r, a in (avg or {}).items():
        rows.append({'id': r, 'platform': 'instagram+facebook', 'views': 100, 'retention': f'3 с: 40 %, среднее {a} с.'})
        rows.append({'id': r, 'platform': 'tiktok', 'missing': True})
    for r, v in (views or {}).items():
        rows.append({'id': r, 'platform': 'tiktok', 'views': v, 'retention': None})
    return {'rows': rows}


def t_score_mean_and_no_data_below_three():
    u = {'releases': [{'release': f'r{i}', 'date': f'2026-12-{i:02d}', 'released': True, 'moves': m} for i, m in
                      ((10, ['a1', 'a2']), (11, ['a1', 'a2']), (12, ['a1']), (13, ['b1']), (14, ['b1']), (15, ['b1']))]}
    avg = {'r10': 10, 'r11': 20, 'r12': 30, 'r13': 10, 'r14': 20, 'r15': 40}             # медиана 20
    res = ms.compute(stats_(avg), u, {}, lib_())
    assert res['basis'] == 'avg_watch' and res['median'] == 20, res['basis']
    a1, a2 = res['moves']['a1'], res['moves']['a2']
    assert a1['n'] == 3 and a1['score'] == round((0.5 + 1.0 + 1.5) / 3, 3) and a1['status'] == 'ok', a1
    assert a2['n'] == 2 and a2['score'] is None and a2['status'] == 'нет данных', a2        # <3 роликов — не выдумываем
    assert res['moves']['b1']['score'] == round((0.5 + 1.0 + 2.0) / 3, 3)
    assert res['moves']['f1']['n'] == 0 and res['moves']['f1']['score'] is None


def t_score_ignores_unreleased_and_caps():
    u = {'releases': [{'release': f'r{i}', 'date': f'2026-12-{i:02d}', 'released': i != 15, 'moves': ['a1']} for i in range(10, 16)]}
    avg = {f'r{i}': 10 for i in range(10, 15)}
    avg['r14'] = 1000
    avg['r15'] = 10
    res = ms.compute(stats_(avg), u, {}, lib_())
    assert 'r15' not in res['releases'], 'ролик с released:false не считается'
    assert res['releases']['r14']['result'] == ms.RESULT_CAP, 'один вирусный ролик ограничен потолком'
    assert res['moves']['a1']['n'] == 5


def t_score_basis_fallback_views48_then_total():
    u = {'releases': [{'release': f'r{i}', 'date': f'2026-12-{i:02d}', 'released': True, 'moves': ['a1']} for i in range(10, 16)]}
    snaps = {f'2026-12-{i + 2:02d}': {f'r{i}|tiktok': i * 10, f'r{i}|youtube': 5} for i in range(10, 16)}
    res = ms.compute(stats_(views={f'r{i}': 999 for i in range(10, 16)}), u, snaps, lib_())      # удержания нет → просмотры за 48 ч
    assert res['basis'] == 'views48' and res['releases']['r10']['value'] == 105, res
    res = ms.compute(stats_(views={f'r{i}': 100 * i for i in range(10, 16)}), u, {}, lib_())      # снимков нет → за всё время
    assert res['basis'] == 'views_total'
    res = ms.compute(stats_(views={'r10': 5}), u, {}, lib_())                                       # меры нет (<5 роликов) — всё «нет данных»
    assert res['basis'] is None and all(v['score'] is None for v in res['moves'].values())


def t_avg_watch_parse():
    assert ms.avg_watch('3 с: 51 %, среднее 14 с.') == 14 and ms.avg_watch('среднее 4,5 с') == 4.5 and ms.avg_watch(None) is None


# ---------- выбор 70/30 ----------
def scored_(best):
    return {'moves': {m['id']: ({'score': best[m['id']], 'n': 3} if m['id'] in best else {'score': None, 'n': 0}) for m in lib_()['moves']}}


def t_pick_70_30_and_gate():
    sc = scored_({'a1': 1.6, 'b1': 1.5, 'c1': 1.4, 'd1': 1.3, 'h1': 1.2, 'f1': 1.1, 's1': 1.0, 'a2': 0.9, 'b2': 0.8, 'd2': 0.3})
    for seed in range(8):
        p = mv.pick(10, lib_(), used_(), sc, release='r26', seed=seed)
        tags = [t for _, t in p]
        assert len(p) == 10 and tags.count('лучший') == 7 and tags.count('новый') == 3, tags     # 70 % / 30 %
        ids = [x for x, _ in p]
        assert len(set(ids)) == 10 and 'x1' not in ids, 'без повторов и без нереализуемых'
        assert all(sc['moves'][x]['score'] is not None for x, t in p if t == 'лучший')
        S = scene(moves=ids)
        e = mv.law_novelty(S, used_(), lib_(), sc)
        assert not [x for x in e if 'С33(а)' in x or 'С33(в)' in x], (seed, e)                    # набор сразу проходит (а) и (в)
    assert mv.pick(8, lib_(), used_(), sc, release='r26', seed=3) == mv.pick(8, lib_(), used_(), sc, release='r26', seed=3), 'по seed — детерминированно'


def t_pick_without_data_fills_with_new():
    """Данных нет вообще: «лучших» нет — берём непроверенные (метка «новый»), ничего не выдумываем про score."""
    p = mv.pick(6, lib_(), used_(), {'moves': {}}, release='r26', seed=1)
    assert len(p) == 6 and all(t == 'новый' for _, t in p), p


# ---------- сводка ----------
def t_summary_lines_no_data_and_best():
    L = lib_()
    none = ms.summary_lines({'basis': None, 'releases': {}, 'moves': {m['id']: {'score': None, 'n': 0} for m in L['moves']}}, L)
    assert any('нет данных' in x.lower() or 'Лучших нет' in x for x in none) and not any('×' in x for x in none), none
    res = {'basis': 'avg_watch', 'releases': {'r1': {}}, 'moves': {'a1': {'score': 1.5, 'n': 3}, 'b1': {'score': 0.7, 'n': 4}, 'c1': {'score': 1.1, 'n': 3}, 'd1': {'score': 0.9, 'n': 3},
                                                                'a2': {'score': None, 'n': 1}}}
    ls = ms.summary_lines(res, L, picks=[('a1', 'лучший'), ('h3', 'новый')])
    assert 'Приём a1 1.50× (n=3)' in ls[1] and 'Нет данных (< 3 роликов): 1 из 5' in ' '.join(ls) and 'Приём h3 [новый]' in ls[-1], ls


def t_digest_block_pure():
    import morning_digest as M
    import datetime as dt
    notes = []
    res = {'basis': 'avg_watch', 'releases': {'r1': {}}, 'moves': {'a1': {'score': 1.5, 'n': 3}}}
    lines = M.moves_block(dt.date(2026, 12, 16), notes, res=res, picks=[('a1', 'лучший')])
    assert lines[0].startswith('Мера: среднее время просмотра') and notes == [], (lines, notes)


# ---------- настоящая библиотека ----------
def t_real_library():
    lib, used = mv.load_library(), mv.load_used()
    ids = [m['id'] for m in lib['moves']]
    assert len(ids) == len(set(ids)) and len(ids) >= 40, 'id уникальны, приёмов ≥ 40'
    need = ('id', 'name', 'ref', 'from', 'effect', 'does', 'dur', 'sound', 'remotion', 'impl')
    for m in lib['moves']:
        assert all(k in m and m[k] not in (None, '') for k in need), m['id']
        assert m['effect'] in mv.EFFECTS and m['remotion'] in ('да', 'нет', '—') and len(m['dur']) == 2 and m['dur'][0] <= m['dur'][1], m['id']
    for e in used['releases']:
        assert set(e['moves']) <= set(ids), (e['release'], set(e['moves']) - set(ids))
        assert e.get('hook') and e.get('structure') and e.get('moves'), e['release']
    refs = {m['ref'] for m in lib['moves']}
    assert {'narek-1', 'narek-2', 't1', 't2', 't3', 'chka'} <= refs, refs
    assert 'duet_a20_3' in lib['pending'], 'раздел под Duet A20.3 должен остаться'
    assert len(lib['forms']) >= 10


def t_real_history_and_next_release_can_pass():
    """С гейтом на настоящих данных можно собрать ролик r29: pick даёт набор, который проходит (а) и (в)."""
    lib, used = mv.load_library(), mv.load_used()
    for seed in range(5):
        p = mv.pick(6, lib, used, {'moves': {}}, release='r29', seed=seed)
        S = {'meta': {'release': 'r29', 'hook_type': 'новый тип крючка', 'axes': {'form': 'обратный отсчёт'}, 'moves': [x for x, _ in p]}}
        e = mv.law_novelty(S, used, lib, None)
        assert e == [], (seed, e)


def t_a23_18_added():
    """Задача «приёмы → библиотека» 18.12: 4 приёма Duet A23.18.12 + 3 из уроков 17–18, без дублей, линия от руки ≥ 14 px."""
    lib = mv.load_library()
    by = {m['id']: m for m in lib['moves']}
    ids = ['a23-scribble-circle', 'a23-photo-inside-title', 'a23-music-ducking', 'a23-typewriter-date',
           'l17-final-window-no-facts', 'l17-memory-question-finale', 'l18-paper-card-offset-print']
    assert all(i in by for i in ids), [i for i in ids if i not in by]
    assert 'a23-photo-drop-stack' not in by and 'photo-drop-stack' not in by, 'дубль c-table-prints / c-v1-stack'
    names = [m['name'] for m in lib['moves']]
    assert len(names) == len(set(names)), 'имена приёмов не повторяются'
    assert '≥ 14 px' in by['a23-scribble-circle']['does'] and 'strokeWidth 8' not in json.dumps(by['a23-scribble-circle'], ensure_ascii=False)
    import re
    for m in lib['moves']:
        if m['id'].startswith(('a23-', 'l17-', 'l18-')):
            for w in re.findall(r'(?:линия|линии|толщин\w*)[^;.,]{0,30}?(\d+)\s*px', m['does']):
                assert int(w) >= 14, (m['id'], w)


def t_n1812_added():
    """Эталоны Нарека 18.12 (report/refs/narek-1812): 14 приёмов n18-*, ref по ролику, без дублей уже существующих приёмов."""
    lib = mv.load_library()
    by = {m['id']: m for m in lib['moves']}
    new = [m for m in lib['moves'] if m['id'].startswith('n18-')]
    assert len(new) == 14, len(new)
    assert {m['ref'] for m in new} <= {'n1812-p1', 'n1812-p2', 'n1812-p3', 'n1812-p4', 'n1812-t1', 'n1812-t2'}
    # ни один ролик не даёт больше 4 приёмов — пачка не «копия одного эталона» (С33 ≤ 40 %)
    from collections import Counter
    assert max(Counter(m['ref'] for m in new).values()) <= 4
    # дубли не внесены: кольцо вокруг детали = r-detail-ring, полярность = r-polarity-flip, пиксели = r-pixel-scramble
    for dup in ('n18-ring-draws-around', 'n18-polarity', 'n18-pixel-dissolve', 'n18-year-counter'):
        assert dup not in by, dup
    assert all(x in by for x in ('r-detail-ring', 'r-polarity-flip', 'r-pixel-scramble', 'a23-year-counter'))
    import re
    for m in new:
        for w in re.findall(r'(?:линия|линии|толщин\w*|кольцо)[^;.]{0,30}?(\d+)\s*px', m['does']):
            assert int(w) >= 14, (m['id'], w)
        # §17 и С9: без отскока/перелёта у карточек, наезд ≤ 6 %
        assert 'отскок' not in m['does'] or 'без отскока' in m['does'], m['id']
    assert '1,06' in by['n18-iris-through-color']['does'] and 'С9' in by['n18-iris-through-color']['does']


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f(); print('ok  ', k)
            except AssertionError as e:
                bad += 1; print('FAIL', k, e)
    print('итог:', 'ЗЕЛЁНЫЙ' if not bad else f'КРАСНЫХ {bad}')
    sys.exit(1 if bad else 0)
