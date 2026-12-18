#!/usr/bin/env python3
"""ЗАКОН СТУДИЙНОГО МОНТАЖА (A11, 12.12; «Цель №1» Нарека) — автопроверки того, что меряется числом.

Правила и источники — docs/STUDIO.md (собраны из B9.1–B9.9). Каждый порог ниже взят из источника, номер правила
STUDIO.md стоит рядом. Закон задаёт качество, а не форму: ни одна проверка не требует определённого приёма —
только «не ровно», «не одинаково», «успели прочитать», «не похоже на два прошлых».

Действует с ролика STUDIO_FROM (r29): r28 и раньше уже выпущены по старому закону.
Сцена — tools/build_video.py gate_v2 → law_studio(S, past); готовый mp4 — content/remotion/v2/build_v2.py check → studio_render_errors.
Тесты: python3 tools/test_studio_law.py
"""
import json, math, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO_FROM = 29
sys.path.insert(0, str(ROOT / 'tools'))
import layouts as lay   # A16 (12.12): раскладки кадра «Стол» / «Кинетика» / «Сплит» — события и звук планов-раскладок

# --- ритм и резы (STUDIO.md §2) ---
RHYTHM_MIN_SHOTS = 4
SHOT_RATIO_MIN = 3.0        # С4: длинный план / короткий ≥ 3 (B9.4 правило 12)
SHOT_CV_MIN = 0.30          # С4: стандартное отклонение длин ≥ 30 % средней (B9.1 правило 12, B9.4 правило 12)
EVENT_GAP_MAX = 4.0         # С3: без нового события на экране не дольше 4 с (B9.1 правило 8: «каждые 2–4 с»)
FIRST_EVENT_MAX = 0.3       # С1: движение/событие уже идёт к 0,3 с (B9.1 правило 1)
PACE_GAP_MAX = 1.5          # С32 (Нарек 16.12, главное правило): смена картинки/движения не реже 1,5 с — ролик интересен БЕЗ голоса (эталоны report/refs/t1–t3)
FINAL_SHOT_MIN = 1.0        # С6: последний план ≥ 1,0 с (B9.1 правило 14)
BARE_PHOTO_MAX = 2.0        # С7: архивное фото «голым» не дольше 2 с — свой слой раньше (B9.5 правило 8, Meta 03.2026)
# --- движение (§3) ---
ZOOM_PER_SEC_MAX = 0.08     # С9: зум ≤ 8 % масштаба в секунду (B9.6 правило 3)
ZOOM_PER_SHOT_MAX = 0.06    # С9: зум ≤ 6 % за план (B9.8 правило 4; look-C 1,0→1,06)
HOLD_MIN = 0.6              # С9: после движения камера стоит на детали голоса ≥ 0,6 с — поле плана "hold" (build_v2 cam_a)
HOLD_CAP = 0.6              #       стоп — не больше 60 % плана (build_v2 cam_a)
ZOOM_DEFAULT = (1.0, 1.05)  #       без "zoom" build_v2 всё равно ведёт камеру (1,0→1,04…1,05; full 1,03→1,08)
TRANS_DUR_MAX = 0.8        # С11: переход ≤ 0,8 с, кроме помеченного "breath" (B9.6 правило 8)
TRANS_KINDS_MAX = 1         # С11: ≤ 1 вида перехода кроме прямого реза (B9.4 правило 22; B9.6 правило 20 — ≤ 2 вместе с резом)
DARK_MAX = 1                # С12: затемнение — не больше одного на ролик (B9.8 правило 15)
DARK_KINDS = ('dark', 'darken', 'fade-black', 'dip')
# --- звук (§4) ---
IMPACT_RX = re.compile(r'impact|boom|thump|hit|slam|удар', re.I)
IMPACT_CUT_SHARE = 0.30     # С15: ударов на склейках ≤ 30 % склеек (B9.7 правило 8)
IMPACT_CUT_WIN = 0.1        # «на склейке» = звук в первые 0,1 с плана
SAME_SFX_MAX = 2            # С16: один и тот же файл ≤ 2 раз — дальше другие варианты -1/-2/-3 или "rate" 0,94–1,06 (B9.7 правило 16)
RATE_RANGE = (0.94, 1.06)   #       сдвиг высоты ±1 полутон (B9.7 правило 16, Apple HIG)
JCUT_MIN = 2                # С14: ≥ 2 склеек, где звук следующего плана входит раньше картинки (B9.7 правило 4)
JCUT_LEAD = (0.1, 1.0)      #       на 0,1–1,0 с раньше (B9.4 правило 6: 0,3–1,0; B9.7 правило 4: 0,2–0,4)
LRA_MAX = 8.0               # С19: диапазон громкости ≤ 8 LU (B9.7 правило 11, EBU R128)
SILENCE_DB = -60.0          # С18: нет цифровой тишины ниже −60 dBFS дольше 2 кадров (B9.7 правило 6)
SILENCE_FRAMES = 2
# --- голос (§5) ---
PAUSE_SPREAD_MIN = 0.5      # С21: разброс пауз (макс − мин) ≥ 0,5 с (B9.9 правило 9)
PAUSE_TURN_MIN = 1.0        # С21: пауза перед последней фразой ≥ 1,0 с (B9.9 правила 9, 19)
SHORT_PHRASE, LONG_PHRASE = 4, 7   # С22: есть фраза ≤ 4 слов и фраза ≥ 7 слов (B9.9 правило 11)
SIMILAR_RUN_MAX, SIMILAR_WORDS = 3, 2   # С22: не больше 3 фраз подряд с разницей длины ≤ 2 слов
ENDINGS_MIN = 2             # С23: у фраз ≥ 2 разных концов (։ … — ՞ !), не все «։» (B9.9 правило 5)
CPS_MAX = 17.0              # С25: субтитры/фраза ≤ 17 знаков в секунду (B9.8 правило 19, Netflix — детская норма)
SUB_MIN, SUB_MAX = 0.8, 7.0 # С25: фраза на экране 0,8–7 с
# --- не шаблон (§6) ---
AXES = ('open', 'form', 'look', 'tempo', 'sound', 'length', 'final')
AXES_DIFF_MIN = 4           # С27: от каждого из двух прошлых — отличие по ≥ 4 осям из 7, обязательно по началу (B9.5)
STUDIO_LEN = (10.0, 90.0)   # ось length (§6, B9.5): короткий 10–15 · средний 20–30 · длинный 45–90 — длина своя у каждого ролика;
                            # у сцены закона build_v2 берёт этот предел вместо формата (V2-A 12–25 — из безголосых лидеров, VIDEO-V2 §2–3; A13 12.12)

# --- правила из бесплатных уроков YouTube (17.12, docs/STUDIO.md §12, report/lessons-yt/merge.md); действуют с r30 или с "meta.lessons": true ---
LESSONS_FROM = 30
VOICE_START_MAX = 1.0       # С35: голос начинается к 1,0 с — без приветствия и раскачки (Alex Christian 00:00–00:03; Logan Smith 01:55)
STAKE_MAX = 5.0             # С35: ставка (вторая фраза голоса — «почему не всё равно») начинается до 5 с (Logan Smith 01:55–02:19; было «к ~6 с»)
PAYOFF_MIN_SHARE = 0.60     # С36: развязка («meta.payoff_at», с) не раньше 60 % ролика (Logan Smith 05:22–06:05; Imagine Forest 07:49)
PHRASE_GAP_MAX = 1.5        # С37: пауза между фразами голоса ≤ 1,5 с (Feast 01:19; Alex Christian 06:24); «пауза смысла» ≥ 1,0 (С21) остаётся
ENTER_DUR = (0.37, 0.60)    # С39: появление элемента kit (стрелка, рамка, выноска…) 0,37–0,60 с = 11–18 кадров при 30 fps (Мерзляков 09:25–09:48)
ENTER_EXEMPT = ('icon', 'flash', 'counter', 'text')   #       значок «рисуется штрихом» (дольше по замыслу), вспышка и счётчик — не появление
ACCENT_HUES_MAX = 1         # С38: один акцентный цвет поверх базовой палитры (Мерзляков 01:28–02:15); оттенки в пределах 30° — один цвет
HUE_SAME = 30.0

ARM_LETTER = r'Ա-Ֆա-և'


def release_num(S):
    m = re.search(r'\d+', str((S.get('meta') or {}).get('release') or ''))
    return int(m.group()) if m else 0


def on(S):
    """Закон студии действует с r29 — или раньше, если сцена объявила "meta.studio": true (пилот закона в чужом слоте, A13: Конд v3 в слоте r28)."""
    return release_num(S) >= STUDIO_FROM or bool((S.get('meta') or {}).get('studio'))


def _num(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def is_ac(S):
    """Сцена вида A + C (tools/look_ac.py, с r32): "look": "ac" и "plans" с абсолютными a/b вместо "shots"."""
    return str(S.get('look') or '') == 'ac' and bool(S.get('plans'))


def ac_visual_events(S, p):
    """С32 для вида A + C: видимые события плана (от его начала) — рез, влёты и сдвиги карточек, посерение, иконки (вход/уход), стрелки,
    печать, письмо и подписи, номера на камнях (каждый + стирание), схема улицы (её такты), финал, смена порции субтитров."""
    import look_ac as LA
    a, b = float(p['a']), float(p['b'])
    ev = [a]
    for c in p.get('cards') or []:
        ev.append(_num(c.get('at')))
        ev += [_num(m.get('at')) for m in c.get('moves') or []]
        if c.get('grey_at') is not None:
            ev.append(_num(c['grey_at']))
    for ic in p.get('icons') or []:
        ev += [_num(ic.get('at')), _num(ic.get('out'))]
    for ar in p.get('arrows') or []:
        ev.append(_num(ar.get('at')))
        if ar.get('out') is not None:
            ev.append(_num(ar['out']))
    st = p.get('stamp')
    if st:
        ev.append(_num(st.get('at')))
        if st.get('out') is not None:
            ev.append(_num(st['out']))
    lt = p.get('letter')
    if lt:
        n = int(lt.get('lines', 8))
        ev += [_num(lt.get('at'))] + [_num(lt['sign_from']) + _num(lt['sign_dur']) * k / n for k in range(n)]
    tg = p.get('tags')
    if tg:
        for k, x, y, txt, at, rot in LA.tag_items(tg):
            ev.append(at)
            ea = LA.tag_erase_at(tg, k)
            if ea is not None:
                ev.append(ea)
    sm = p.get('scheme')
    if sm:
        ev += [_num(sm.get(k)) for k in ('at', 'road_at', 'house_at', 'dim_at', 'widen_at', 'hit_at') if sm.get(k) is not None]
    for rg in p.get('rings') or []:                  # обвод настоящего номера на фото
        ev.append(_num(rg.get('at')))
        if rg.get('out') is not None:
            ev.append(_num(rg['out']))
    if p.get('wall'):                                # стена с настоящими номерами: темнеет, группы светятся, номера гаснут
        LA.POOL = S.get('pool', '')
        if p['wall'].get('dark'):
            ev.append(_num(p['wall']['dark'].get('at')))
        ev += LA.wall_group_times(p)
        ev += [et for k, et in LA.wall_erase_times(p)]
    f = p.get('final')
    if f:
        ev += [_num(f.get('at')), _num(f.get('at2')), _num(f.get('site_at'))]
    try:
        for c in LA.Scene(S).chunks:
            ev.append(_num(c.get('from')))
    except (OSError, ValueError, KeyError):
        pass
    return sorted(set(round(e - a, 3) for e in ev if a - 1e-6 <= e < b))


def durations(S):
    """Длины планов: "dur" или (сцены по сетке музыки, V2-A) "beats" × S.beat — как build_v2 timeline(); нет ни того ни другого — 0.
    Вид A + C ("plans" с a/b) — b − a."""
    if is_ac(S):
        return [round(_num(p.get('b')) - _num(p.get('a')), 4) for p in S['plans']]
    shots = S.get('shots') or []
    b = S.get('beat') or {}
    if b and all('beats' in d for d in shots):
        bt = lambda n: _num(b.get('first')) + n * _num(b.get('period'))
        out, n = [], 0
        for i, d in enumerate(shots):
            t0 = 0.0 if i == 0 else bt(n)
            n += int(_num(d['beats']))
            out.append(round(bt(n) - t0, 4))
        return out
    return [_num(d.get('dur')) for d in shots]


def shot_events(d):
    """Время событий внутри плана (от его начала): рез (0), детали, слой kit, звуки, ключевые времена номера (props *At / *From),
    свои времена плана V2-A (then_at, reveal_at, cap_at, sub_at — любой ключ «…_at» с числом)."""
    ev = [0.0]
    for key in ('details', 'kit'):
        for x in d.get(key) or []:
            if isinstance(x, dict) and 'at' in x:
                ev.append(_num(x['at']))
    for x in lay.sfx_of(d):
        if _num(x.get('at')) >= 0:
            ev.append(_num(x.get('at')))
    ev += [a for a, _ in lay.events(d)]  # A16: каждое появление и переход раскладки — событие на экране
    for k, v in (d.get('props') or {}).items():
        if re.search(r'(At|From)$', k) and isinstance(v, (int, float)):
            ev.append(float(v))
    for v in d.get('events') or []:      # номер объявляет свои внутренние такты (огни, листы), которых нет в props
        ev.append(_num(v))
    for k, v in d.items():
        if k.endswith('_at') and isinstance(v, (int, float)) and not isinstance(v, bool):
            ev.append(float(v))
    return sorted(set(e for e in ev if e >= 0))


def law_rhythm(S):
    """С1, С3, С4, С6, С7: первая секунда живая, события не реже 4 с, длины планов неровные, финал держится, фото не голое."""
    shots = S.get('shots') or []
    if not shots:
        return []
    err = []
    durs = durations(S)
    ev0 = [e for e in shot_events(shots[0]) if e > 0]
    if not ev0 or min(ev0) > FIRST_EVENT_MAX:
        err.append(f'С1 первая секунда: первое событие плана 1 на {min(ev0) if ev0 else "—"} с — нужно ≤ {FIRST_EVENT_MAX:g} с (кадр 0 — уже событие, не заставка)')
    for i, (d, dur) in enumerate(zip(shots, durs), 1):
        ev = [e for e in shot_events(d) if e < dur] + [dur]
        gaps = [(b - a, a) for a, b in zip(ev, ev[1:])]
        g, at = max(gaps) if gaps else (0, 0)
        if g > EVENT_GAP_MAX + 1e-6:
            err.append(f'С3 план {i}: {g:.1f} с без нового события (с {at:.1f} с) — нужно ≤ {EVENT_GAP_MAX:g} с: деталь, звук, слой или рез')
        if d.get('src') and not d.get('setpiece') and dur > BARE_PHOTO_MAX:
            lay = [_num(x.get('at')) for k in ('details', 'kit') for x in d.get(k) or [] if isinstance(x, dict)]
            if not lay or min(lay) > BARE_PHOTO_MAX:
                err.append(f'С7 план {i}: архивное фото {dur:g} с без нашего слоя до {BARE_PHOTO_MAX:g} с — «голое» фото = слайд-шоу (YouTube, Meta)')
    if len(durs) >= RHYTHM_MIN_SHOTS and min(durs) > 0:
        ratio = max(durs) / min(durs)
        mean = sum(durs) / len(durs)
        cv = math.sqrt(sum((x - mean) ** 2 for x in durs) / len(durs)) / mean
        if ratio < SHOT_RATIO_MIN:
            err.append(f'С4 ритм: длинный план / короткий = {ratio:.1f} — нужно ≥ {SHOT_RATIO_MIN:g} (ровный темп = метроном)')
        if cv < SHOT_CV_MIN:
            err.append(f'С4 ритм: разброс длин планов {cv:.0%} средней — нужно ≥ {SHOT_CV_MIN:.0%} («быстро — медленно — быстро»)')
    if durs[-1] < FINAL_SHOT_MIN:
        err.append(f'С6 финал: последний план {durs[-1]:g} с — нужно ≥ {FINAL_SHOT_MIN:g} с (дать дочитать и выдохнуть)')
    return err


def visual_events(d):
    """С32: время ВИДИМЫХ событий плана (от его начала): рез, детали, слой kit, появления/переходы раскладки, ключи номера (props *At/*From,
    "events", «…_at»). Звуки сюда не входят: правило — про картинку без звука."""
    ev = [0.0]
    for key in ('details', 'kit'):
        for x in d.get(key) or []:
            if isinstance(x, dict) and 'at' in x:
                ev.append(_num(x['at']))
    ev += [a for a, _ in lay.events(d)]
    for k, v in (d.get('props') or {}).items():
        if re.search(r'(At|From)$', k) and isinstance(v, (int, float)):
            ev.append(float(v))
    for v in d.get('events') or []:
        ev.append(_num(v))
    for k, v in d.items():
        if k.endswith('_at') and isinstance(v, (int, float)) and not isinstance(v, bool):
            ev.append(float(v))
    return sorted(set(e for e in ev if e >= 0))


def law_pace(S):
    """С32 (Нарек 16.12): ролик интересен без голоса — внутри каждого плана новое видимое событие (смена картинки, влёт, значок, стрелка,
    счётчик, рамка) не реже PACE_GAP_MAX; звук промежуток не закрывает."""
    err = []
    if is_ac(S):
        items = [(ac_visual_events(S, p), dur) for p, dur in zip(S['plans'], durations(S))]
    else:
        items = [(visual_events(d), dur) for d, dur in zip(S.get('shots') or [], durations(S))]
    for i, (vev, dur) in enumerate(items, 1):
        ev = [e for e in vev if e < dur] + [dur]
        g, at = max(((b - a, a) for a, b in zip(ev, ev[1:])), default=(0, 0))
        if g > PACE_GAP_MAX + 1e-6:
            err.append(f'С32 план {i}: {g:.1f} с без видимой смены (с {at:.1f} с) — нужно ≤ {PACE_GAP_MAX:g} с: значок, стрелка, слово, '
                       f'счётчик, рамка или рез (смотреть без звука — досмотрел бы?)')
    return err


def _move(d):
    z = d.get('zoom')
    if not d.get('src') or d.get('setpiece') or not isinstance(z, (list, tuple)) or len(z) != 2:
        return None
    k = 'in' if z[1] > z[0] + 1e-6 else 'out' if z[1] < z[0] - 1e-6 else 'still'
    f = d.get('focus') or [0.5, 0.5]
    pan = d.get('pan') or d.get('focus_to')
    return (k, tuple(round(_num(x), 2) for x in f), bool(pan))


def law_motion(S):
    """С9 зум медленный, С10 соседние фото не одним движением, С11 переходы короткие и одного семейства, С12 одно затемнение."""
    shots = S.get('shots') or []
    err = []
    for i, (d, dur) in enumerate(zip(shots, durations(S)), 1):
        z = d.get('zoom')
        hold = min(_num(d.get('hold')), dur * HOLD_CAP)       # как build_v2 cam_a: стоп не длиннее 60 % плана
        if d.get('src') and isinstance(z, (list, tuple)) and len(z) == 2 and min(z) > 0 and dur > 0:
            tot = abs(math.log(z[1] / z[0]))
            if tot > math.log(1 + ZOOM_PER_SHOT_MAX) + 1e-9:
                err.append(f'С9 план {i}: зум {z[0]:g}→{z[1]:g} — больше {ZOOM_PER_SHOT_MAX:.0%} за план (камера к детали, не «наплыв»)')
            if tot / max(dur - hold, 1e-6) > math.log(1 + ZOOM_PER_SEC_MAX) + 1e-9:
                err.append(f'С9 план {i}: зум {tot / max(dur - hold, 1e-6):.1%}/с — быстрее {ZOOM_PER_SEC_MAX:.0%} в секунду')
        zz = z if isinstance(z, (list, tuple)) and len(z) == 2 else ZOOM_DEFAULT
        if d.get('src') and not d.get('setpiece') and dur > 0 and abs(_num(zz[1]) - _num(zz[0])) > 1e-6 and hold < HOLD_MIN - 1e-9:
            err.append(f'С9 план {i}: камера едет до конца плана — стоп на детали "hold" ≥ {HOLD_MIN:g} с (план ≥ {HOLD_MIN / HOLD_CAP:.1f} с) '
                       f'или "zoom": [z, z] без движения' + ('' if z else f' (зум по умолчанию {ZOOM_DEFAULT[0]:g}→{ZOOM_DEFAULT[1]:g} тоже движение)'))
    for i in range(1, len(shots)):
        a, b = _move(shots[i - 1]), _move(shots[i])
        if a and b and a == b and a[0] != 'still':
            err.append(f'С10 планы {i}–{i + 1}: одно и то же движение ({a[0]}, к той же точке) подряд — «Кен Бёрнс из iMovie»')
    kinds, dark = set(), 0
    for i, d in enumerate(shots, 1):
        t = d.get('transition')
        if not t:
            continue
        t = t if isinstance(t, dict) else {'kind': str(t)}
        k = str(t.get('kind') or 'cut')
        if k != 'cut':
            kinds.add(k)
            if _num(t.get('dur'), 0.6) > TRANS_DUR_MAX and not t.get('breath'):
                err.append(f'С11 план {i}: переход «{k}» {t.get("dur")} с — дольше {TRANS_DUR_MAX:g} с (или пометить "breath": пауза-дыхание)')
        if k in DARK_KINDS or d.get('darken'):
            dark += 1
    dark += sum(1 for d in shots if d.get('darken') and not d.get('transition'))
    if len(kinds) > TRANS_KINDS_MAX:
        err.append(f'С11 переходы: {len(kinds)} вида ({", ".join(sorted(kinds))}) — кроме прямого реза не больше {TRANS_KINDS_MAX}')
    if dark > DARK_MAX:
        err.append(f'С12 затемнений {dark} — не больше {DARK_MAX} на ролик (приём на «снесли», не переход по умолчанию)')
    return err


def law_sound_studio(S):
    """С14 J-cut ≥ 2, С15 удары не на каждой склейке, С16 один файл не больше 2 раз без вариаций."""
    shots = S.get('shots') or []
    err, uses = [], {}
    jcut, impact_cuts = 0, 0
    for i, d in enumerate(shots, 1):
        lead = False
        for x in lay.sfx_of(d, i - 1):
            f, at = str(x.get('file') or ''), _num(x.get('at'))
            if at < 0:
                if i == 1:
                    err.append(f'С14 план 1: звук «{Path(f).name}» на {at:g} с — раньше начала ролика')
                elif JCUT_LEAD[0] <= -at <= JCUT_LEAD[1]:
                    lead = True
                else:
                    err.append(f'С14 план {i}: звук «{Path(f).name}» раньше картинки на {-at:g} с — J-cut {JCUT_LEAD[0]:g}–{JCUT_LEAD[1]:g} с')
            r = x.get('rate')
            if r is not None and not RATE_RANGE[0] <= _num(r, 1) <= RATE_RANGE[1]:
                err.append(f'С16 план {i}: «{Path(f).name}» rate {r} — нужно {RATE_RANGE[0]:g}–{RATE_RANGE[1]:g} (±1 полутон)')
            uses.setdefault((f, round(_num(r, 1), 3)), []).append(i)
        jcut += lead
        if i > 1 and any(IMPACT_RX.search(str(x.get('file') or '')) and abs(_num(x.get('at'))) <= IMPACT_CUT_WIN for x in lay.sfx_of(d, i - 1)):
            impact_cuts += 1
    cuts = max(0, len(shots) - 1)
    if cuts >= 3 and jcut < JCUT_MIN:
        err.append(f'С14 J-cut: {jcut} — нужно ≥ {JCUT_MIN}: звук следующего плана "at" от −{JCUT_LEAD[1]:g} до −{JCUT_LEAD[0]:g} с (ухо готовит глаз)')
    if cuts and impact_cuts / cuts > IMPACT_CUT_SHARE:
        err.append(f'С15 удары на {impact_cuts} из {cuts} склеек — нужно ≤ {IMPACT_CUT_SHARE:.0%} (удар на каждой склейке = дешёвый трейлер)')
    for (f, r), ps in sorted(uses.items()):
        if len(ps) > SAME_SFX_MAX:
            err.append(f'С16 звук «{Path(f).name}»' + (f' (rate {r:g})' if r != 1 else '') + f' {len(ps)} раз (планы {", ".join(map(str, sorted(set(ps))))}) — больше {SAME_SFX_MAX}: другие варианты -1/-2/-3 или "rate" 0,94–1,06 (один щелчок подряд слышен как машина)')
    return err


def _phrases(S):
    """Фразы голоса [{text, pause, tone}] из content/vo/<имя>.txt (разметка vo_phrases); нет файла или разметки — []."""
    vo = S.get('vo') or {}
    p = vo.get('text') or f'content/vo/{S.get("name")}.txt'
    p = Path(p[5:] if str(p).startswith('repo:') else p)
    p = p if p.is_absolute() else ROOT / p
    if not p.exists():
        return []
    sys.path.insert(0, str(ROOT / 'tools'))
    try:
        import vo_phrases as vp
        out, _ = vp.parse(p.read_text(encoding='utf-8').splitlines())
        return out
    except Exception:
        return []


def _words(t):
    return [w for w in re.split(r'\s+', re.sub(r'[։՝,.…—\-՞?!«»"]', ' ', t)) if w]


def _ending(t):
    t = t.strip()
    if '՞' in t or t.endswith('?'):
        return '?'
    for e in ('…', '—', '!', '։', '.'):
        if t.endswith(e):
            return e
    return t[-1:] or ''


def law_voice_studio(S, phrases=None):
    """С21 паузы с разбросом и длинная перед последней мыслью, С22 длины фраз чередуются, С23 не все концы «։», С24 «՞» на слове."""
    ph = _phrases(S) if phrases is None else phrases
    if len(ph) < 3:
        return []
    err = []
    pauses = [_num(p['pause']) for p in ph[:-1]]
    if max(pauses) - min(pauses) < PAUSE_SPREAD_MIN - 1e-9:
        err.append(f'С21 паузы {", ".join(f"{x:g}" for x in pauses)} — разброс {max(pauses) - min(pauses):.1f} с, нужно ≥ {PAUSE_SPREAD_MIN:g} (ровные паузы = робот)')
    if pauses[-1] < PAUSE_TURN_MIN:
        err.append(f'С21 пауза перед последней фразой {pauses[-1]:g} с — нужно ≥ {PAUSE_TURN_MIN:g} с (дать повороту/выводу сесть)')
    eq = [i + 1 for i in range(len(pauses) - 1) if abs(pauses[i] - pauses[i + 1]) < 1e-6]
    if eq:
        err.append(f'С21 соседние паузы равны (после фраз {", ".join(f"{i}–{i + 1}" for i in eq)}) — метроном')
    n = [len(_words(p['text'])) for p in ph]
    if min(n) > SHORT_PHRASE or max(n) < LONG_PHRASE:
        err.append(f'С22 длины фраз {n} слов — нужна фраза ≤ {SHORT_PHRASE} и фраза ≥ {LONG_PHRASE} слов (короткая «точка» после длинной)')
    run = 1
    for a, b in zip(n, n[1:]):
        run = run + 1 if abs(a - b) <= SIMILAR_WORDS else 1
        if run > SIMILAR_RUN_MAX:
            err.append(f'С22 больше {SIMILAR_RUN_MAX} фраз подряд почти одной длины ({n}) — одинаковая мелодия')
            break
    ends = {_ending(p['text']) for p in ph}
    if len(ends) < ENDINGS_MIN:
        err.append(f'С23 все фразы кончаются «{next(iter(ends))}» — нужно ≥ {ENDINGS_MIN} разных концов (։ … — ՞): шесть одинаковых мелодий = робот')
    for i, p in enumerate(ph, 1):
        for m in re.finditer('՞', p['text']):
            if not (m.start() and re.match(f'[{ARM_LETTER}]', p['text'][m.start() - 1])):
                err.append(f'С24 фраза {i}: «՞» не после буквы — ставится над ударной гласной спрашиваемого слова')
    return err


def _words_json(S):
    vo = S.get('vo') or {}
    f = vo.get('file') or f'content/vo/{S.get("name")}.mp3'
    f = Path(str(f)[5:] if str(f).startswith('repo:') else f)
    f = f if f.is_absolute() else ROOT / f
    w = f.with_name(f.stem + '-words.json')
    try:
        return json.loads(w.read_text(encoding='utf-8')).get('words') or []
    except (OSError, ValueError):
        return []


def _spoken_phrases(S):
    """Фразы ГОЛОСА из <голос>-words.json "phrases" (start/end итогового mp3, их пишет vo_eleven --phrases); нет — []."""
    vo = S.get('vo') or {}
    f = vo.get('file') or f'content/vo/{S.get("name")}.mp3'
    f = Path(str(f)[5:] if str(f).startswith('repo:') else f)
    f = f if f.is_absolute() else ROOT / f
    try:
        ph = json.loads(f.with_name(f.stem + '-words.json').read_text(encoding='utf-8')).get('phrases')
    except (OSError, ValueError):
        return []
    return ph if isinstance(ph, list) and ph and all('start' in p and 'end' in p for p in ph) else []


def law_reading(S, words=None, phrases=None, spoken=None):
    """С25: скорость чтения каждой фразы ≤ 17 знаков/с, на экране 0,8–7 с (по разметке слов голоса).
    Длина фразы — из "phrases" words.json, если их столько же, сколько фраз .txt (A13, 12.12): в голосе «1687-ին» — четыре слова
    («հազար վեց հարյուր ութսունյոթին»), и нарезка слов голоса по письменному тексту съезжала к концу ролика на чужие слова.
    Знаки — письменного текста (его показывает субтитр)."""
    ws = _words_json(S) if words is None else words
    ph = _phrases(S) if phrases is None else phrases
    sp = (_spoken_phrases(S) if words is None else []) if spoken is None else spoken
    if not ph or (not ws and not sp):
        return []
    use_sp = len(sp) == len(ph)
    err, k = [], 0
    for i, p in enumerate(ph, 1):
        if use_sp:
            dur = _num(sp[i - 1].get('end')) - _num(sp[i - 1].get('start'))
        else:
            n = len(_words(p['text']))
            chunk = ws[k:k + n]
            k += n
            if len(chunk) < n or not n:
                break
            dur = _num(chunk[-1].get('end')) - _num(chunk[0].get('start'))
        chars = len(p['text'].strip())
        if dur <= 0:
            continue
        if chars / dur > CPS_MAX:
            err.append(f'С25 фраза {i}: {chars} знаков за {dur:.1f} с = {chars / dur:.0f} зн/с — быстрее {CPS_MAX:g}: не успеют прочитать субтитр')
        if dur < SUB_MIN or dur > SUB_MAX:
            err.append(f'С25 фраза {i}: {dur:.1f} с на экране — нужно {SUB_MIN:g}–{SUB_MAX:g} с')
    return err


CUT_WORD_TOL = 0.04          # С5: рез «внутри слова» — дальше 40 мс от его краёв (B9.4 правило 2: рез на конце мысли, не посреди слова)
CUT_PHRASE_WIN = (0.25, 0.05)  # С5: рез «на начале фразы» — за 0,25 с до первого слова фразы … 0,05 с после
CUT_PHRASE_SHARE = 0.5       # С5: таких резов ≤ половины (B9.4 правило 8: каждая фраза = рез → слайд-шоу)
PHRASE_GAP = 0.25            # без разметки фраз — новая фраза после тишины ≥ 0,25 с


def _phrase_starts(S, ws):
    """Начала фраз голоса (с его начала): из words.json "phrases", иначе по паузам между словами ≥ PHRASE_GAP."""
    vo = S.get('vo') or {}
    f = str(vo.get('file') or f'content/vo/{S.get("name")}.mp3')
    f = Path(f[5:] if f.startswith('repo:') else f)
    f = f if f.is_absolute() else ROOT / f
    try:
        ph = json.loads(f.with_name(f.stem + '-words.json').read_text(encoding='utf-8')).get('phrases')
        if isinstance(ph, list) and ph and all('start' in p for p in ph):
            return [_num(p['start']) for p in ph]
    except (OSError, ValueError):
        pass
    out = [_num(ws[0].get('start'))] if ws else []
    out += [_num(b.get('start')) for a, b in zip(ws, ws[1:]) if _num(b.get('start')) - _num(a.get('end')) >= PHRASE_GAP]
    return out


def law_cuts(S, words=None, starts=None):
    """С5: резы не посреди слова голоса; на начале фразы — не больше половины резов (по words.json и длинам планов)."""
    ws = _words_json(S) if words is None else words
    if not ws or not S.get('vo'):
        return []
    at = _num((S.get('vo') or {}).get('at'))
    t, cuts = 0.0, []
    for d in durations(S)[:-1]:
        t += d
        cuts.append(t)
    if not cuts:
        return []
    err = []
    for i, c in enumerate(cuts, 1):
        w = next((w for w in ws if at + _num(w.get('start')) + CUT_WORD_TOL < c < at + _num(w.get('end')) - CUT_WORD_TOL), None)
        if w:
            err.append(f'С5 рез {i}→{i + 1} на {c:.2f} с — посреди слова «{w.get("w")}» ({at + _num(w.get("start")):.2f}–{at + _num(w.get("end")):.2f} с): резать на конце мысли или в паузе')
    st = [at + s for s in (_phrase_starts(S, ws) if starts is None else starts)]
    on_start = [c for c in cuts if any(s - CUT_PHRASE_WIN[0] <= c <= s + CUT_PHRASE_WIN[1] for s in st)]
    if len(cuts) >= 3 and len(on_start) / len(cuts) > CUT_PHRASE_SHARE:
        err.append(f'С5 резы: {len(on_start)} из {len(cuts)} ровно на начале фразы голоса — больше половины = слайд-шоу; пусть часть фраз перетекает через рез (J/L)')
    return err


CONTRAST_SUB = 7.0           # §7: субтитры/основной текст — цель 7:1 (B9.8 пр. 22–23)
CONTRAST_MIN = 4.5           # §7: остальной текст (приглушённый, акцент) ≥ 4,5:1 (WCAG AA)
LOOKS_DIR = ROOT / 'content/remotion/src/kit/looks'


def _rgb(c, under=(255, 255, 255)):
    """'#RRGGBB' | 'rgba(r,g,b,a)' | [r,g,b] → (r,g,b) поверх under."""
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    c = str(c).strip()
    if c.startswith('#') and len(c) == 7:
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    m = re.match(r'rgba?\(([^)]+)\)', c)
    if m:
        v = [float(x) for x in m.group(1).split(',')]
        a = v[3] if len(v) > 3 else 1.0
        return tuple(round(v[k] * a + under[k] * (1 - a)) for k in range(3))
    raise ValueError(f'цвет «{c}» не разобрать')


def contrast(a, b):
    """Контраст WCAG 2.x двух цветов (r,g,b)."""
    def lum(c):
        ch = [x / 255 for x in c]
        ch = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def look_palette(look, d=None):
    """Палитра вида из kit/looks/look-<X>.tsx (SPEC): bg, ink, muted, accent + все цвета стены из LOOK.night (градиент)."""
    t = (Path(d or LOOKS_DIR) / f'look-{look}.tsx').read_text(encoding='utf-8')
    m = re.search(r'^export const SPEC[^=]*=\s*(\{.*?^\});', t, re.S | re.M)   # с начала строки: в комментарии файла те же слова
    js = json.loads(m.group(1))
    walls = [tuple(js['bg']['color'])] if js['bg'].get('mode') == 'wall' and js['bg'].get('color') else []
    m = re.search(r"night:\s*'([^']+)'", t)
    if walls and m:
        walls += [_rgb(h) for h in re.findall(r'#[0-9a-fA-F]{6}', m.group(1))]
    return {'mode': js['bg'].get('mode'), 'walls': walls, 'ink': js['ink'], 'muted': js['muted'], 'accent': js['accent']}


def law_contrast(S, d=None):
    """§7: текст на стене читается — у вида со светлой стеной (C «Галерея») тушь ≥ 7:1, приглушённый и акцент ≥ 4,5:1
    к самому тёмному месту стены (градиент LOOK.night). Виды «по фото» (A/B/D) — по кадрам, этого гейт пока не умеет (§9)."""
    look = str(S.get('look') or 'C')
    if look == 'ac':      # вид A + C: контраст меряет law_ac С60 по реальным пикселям каждого кадра (текст ≥ 7:1, иконка ≥ 4,5:1) — строже палитры
        return []
    try:
        p = look_palette(look, d)
    except (OSError, ValueError, KeyError) as e:
        return [f'§7 контраст: вид «{look}» не прочитан ({e})']
    err = []
    for wall in p['walls']:
        for k, need in (('ink', CONTRAST_SUB), ('muted', CONTRAST_MIN), ('accent', CONTRAST_MIN)):
            c = contrast(_rgb(p[k], wall), wall)
            if c < need - 1e-9:
                err.append(f'§7 контраст вида {look}: {k} {p[k]} на стене rgb{wall} = {c:.1f}:1 — нужно ≥ {need:g}:1')
    return list(dict.fromkeys(err))


def axes_of(S):
    a = (S.get('meta') or {}).get('axes')
    return a if isinstance(a, dict) else None


def law_axes(S, past_scenes):
    """С27: meta.axes — 7 осей ролика; от каждого из двух прошлых отличие по ≥ 4 осям и обязательно по началу (open)."""
    a = axes_of(S)
    if not a or any(not str(a.get(k) or '').strip() for k in AXES):
        miss = [k for k in AXES if not a or not str(a.get(k) or '').strip()]
        return [f'С27 meta.axes: нет осей {", ".join(miss)} — бриф ролика (docs/STUDIO.md §6): {", ".join(AXES)}']
    err = []
    for name, P in past_scenes[-2:]:
        b = axes_of(P)
        if not b:
            continue
        same = [k for k in AXES if str(a.get(k)).strip().lower() == str(b.get(k) or '').strip().lower()]
        if 'open' in same:
            err.append(f'С27 начало «{a["open"]}» — как у {name}: начало меняется первым (оно устаёт быстрее всего)')
        if len(AXES) - len(same) < AXES_DIFF_MIN:
            err.append(f'С27 от {name} отличие по {len(AXES) - len(same)} осям из 7 (одинаковы: {", ".join(same)}) — нужно ≥ {AXES_DIFF_MIN}')
    return err


def past_scenes(past, scenes_dir):
    out = []
    for r in past[-2:]:
        sp = Path(scenes_dir) / f'{r["файл"]}.json'
        try:
            out.append((f'{r.get("ролик", "")} {r["файл"]}'.strip(), json.loads(sp.read_text(encoding='utf-8'))))
        except (OSError, ValueError, KeyError):
            continue
    return out


# --- раскладка кадра (§10, A16: решение Нарека 12.12 15:21) ---
LAYOUT_FROM = 29            # С29–С31 — с r29, или раньше, если план сцены уже объявил "layout" (пилот раскладок в чужом слоте)
SETPIECES_JSON = ROOT / 'content/remotion/setpieces.json'


def _gallery_setpieces():
    """Номера реестра, которые сами стоят в старой раскладке «отпечаток сверху + стена снизу» ("frame": "gallery")."""
    try:
        reg = json.loads(SETPIECES_JSON.read_text(encoding='utf-8')).get('setpieces') or {}
    except (OSError, ValueError):
        return set()
    return {k for k, v in reg.items() if isinstance(v, dict) and v.get('frame') == 'gallery'}


def layouts_on(S):
    return on(S) and (release_num(S) >= LAYOUT_FROM or any(lay.name_of(d) for d in S.get('shots') or []))


def law_layout(S, past_scenes_=()):
    """С29: старая раскладка «рамка сверху + пустота снизу» запрещена — план-фото без "layout" и номер в рамке «Галереи» красные;
    С30: раскладка — новая ось: раскладка ролика не как у двух прошлых; С31: звук на каждом появлении/переходе раскладки."""
    if not layouts_on(S):
        return []
    if is_ac(S):          # вид A + C (с r32): раскладка = порядок видов планов (card / full / collage); С30 — не как у двух прошлых роликов того же вида
        cur = 'ac:' + '-'.join(str(p.get('view')) for p in S['plans'])
        return [f'С30 раскладка «{cur}» — как у {name}: порядок видов планов не повторяет два прошлых ролика'
                for name, P in list(past_scenes_)[-2:] if is_ac(P) and 'ac:' + '-'.join(str(q.get('view')) for q in P['plans']) == cur]
    err, frames = [], _gallery_setpieces()
    for i, d in enumerate(S.get('shots') or [], 1):
        n = lay.name_of(d)
        if n:
            err += [f'С29 план {i}: {e}' for e in lay.validate(d)]
            miss = lay.uncovered(d, i - 1)
            if miss:
                err.append(f'С31 план {i} ({n}): без звука события на ' + ', '.join(f'{a:g} с ({k})' for a, k in miss)
                           + f' — звук на каждом появлении/переходе (свои "sfx" рядом ±{lay.COVER_WIN:g} с или без "sfx" — поставит auto_sfx)')
        elif d.get('src'):
            err.append(f'С29 план {i}: фото «{Path(str(d["src"])).name}» в старой раскладке «рамка сверху + пустота снизу» — больше не используется '
                       f'(Нарек 12.12): план — раскладка "layout": {"|".join(lay.NAMES)} (content/remotion/src/layouts/)')
        elif d.get('setpiece') in frames:
            err.append(f'С29 план {i}: номер «{d["setpiece"]}» стоит в рамке «Галереи» (отпечаток + пустая стена) — больше не используется: раскладка "layout"')
    cur = lay.main_layout(S)
    if not cur:
        return err + ['С30 раскладка ролика не задана: планы "layout" или meta.axes.layout (ось закона, docs/STUDIO.md §10)']
    if cur not in lay.NAMES:
        return err + [f'С30 meta.axes.layout «{cur}» — одна из {", ".join(lay.NAMES)}']
    for name, P in list(past_scenes_)[-2:]:
        if lay.main_layout(P) == cur:
            err.append(f'С30 раскладка «{cur}» — как у {name}: раскладка не повторяет два прошлых ролика (ось, как вид; B10/B9.5)')
    return err


def law_novelty(S):
    """С33 (16.12, «библиотека приёмов вместо шаблонов»): ≥ 2 новых приёма против последних 5 роликов, крючок и структура не как у последних 3,
    ≤ 40 % приёмов из одного эталона; красный называет приёмы-замены. Всё — tools/moves.py, библиотека content/moves.json, docs/MOVES.md."""
    import moves
    return moves.law_novelty(S)


# ---------- правила из уроков YouTube (С35–С40, STUDIO.md §12) ----------
def lessons_on(S):
    """С35–С40 действуют с r30 или с "meta.lessons": true; вышедшие r12–r28 задним числом не краснеют."""
    return release_num(S) >= LESSONS_FROM or bool((S.get('meta') or {}).get('lessons'))


def law_hook5(S, phrases=None):
    """С35: голос начинается к 1,0 с, ставка (вторая фраза) — до 5 с. Нет разметки голоса — молчит (ролик без голоса держит С32)."""
    if not lessons_on(S):
        return []
    ph = phrases if phrases is not None else _spoken_phrases(S)
    if not ph:
        return []
    err = []
    if _num(ph[0].get('start')) > VOICE_START_MAX + 1e-6:
        err.append(f'С35 голос входит на {_num(ph[0]["start"]):.2f} с — нужно ≤ {VOICE_START_MAX:g} с: без приветствия и раскачки (смахивают за 1–2 с)')
    if len(ph) > 1 and _num(ph[1].get('start')) > STAKE_MAX + 1e-6:
        err.append(f'С35 ставка (вторая фраза голоса) на {_num(ph[1]["start"]):.2f} с — нужно ≤ {STAKE_MAX:g} с: интрига «почему не всё равно» до 5 с, закрыть в финале')
    return err


def law_payoff(S):
    """С36: развязка не в середине — сцена объявляет "meta.payoff_at" (с), и он не раньше 60 % длины ролика."""
    if not lessons_on(S):
        return []
    total = sum(durations(S))
    at = (S.get('meta') or {}).get('payoff_at')
    if at is None:
        return ['С36 нет meta.payoff_at: впиши секунду развязки (главный поворот судьбы здания) — она в последней трети, не в середине']
    if total and _num(at) < PAYOFF_MIN_SHARE * total - 1e-6:
        return [f'С36 развязка на {_num(at):.1f} с из {total:.1f} ({_num(at) / total:.0%}) — нужно ≥ {PAYOFF_MIN_SHARE:.0%} ({PAYOFF_MIN_SHARE * total:.1f} с): '
                f'главный поворот не раскрывать в середине — вести к финалу и кончать сразу после развязки']
    return []


def law_phrase_gap(S, phrases=None):
    """С37: пауза между фразами голоса ≤ 1,5 с (длинные паузы и вдохи режем)."""
    if not lessons_on(S):
        return []
    ph = phrases if phrases is not None else _spoken_phrases(S)
    err = []
    for i in range(len(ph) - 1):
        g = _num(ph[i + 1].get('start')) - _num(ph[i].get('end'))
        if g > PHRASE_GAP_MAX + 1e-6:
            err.append(f'С37 пауза {g:.2f} с между фразами {i + 1} и {i + 2} голоса — нужно ≤ {PHRASE_GAP_MAX:g} с: режем тишину (vo_eleven --fit-only / паузы в .txt)')
    return err


def _hsl(hexc):
    r, g, b = [c / 255 for c in _rgb(hexc)]
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    if mx == mn:
        return 0.0, 0.0, l
    d = mx - mn
    sat = d / (1 - abs(2 * l - 1))
    h = (((g - b) / d) % 6 if mx == r else (b - r) / d + 2 if mx == g else (r - g) / d + 4) * 60
    return h, sat, l


def accent_hues(colors):
    """Цветовые семьи цветных (насыщенность ≥ 0,35, светлота 0,25–0,90) цветов: оттенки в пределах HUE_SAME° — одна семья. Серое, тушь и бумага не в счёт."""
    hs = []
    for c in colors:
        try:
            h, sat, l = _hsl(c)
        except (ValueError, TypeError):
            continue
        if sat >= 0.35 and 0.25 <= l <= 0.90:
            hs.append(h)
    fam = []
    for h in sorted(hs):
        if not any(min(abs(h - f), 360 - abs(h - f)) <= HUE_SAME for f in fam):
            fam.append(h)
    return fam


def law_accent(S, d=None):
    """С38: один акцентный цвет — цветные элементы kit (`color`) вместе с акцентом вида укладываются в одну цветовую семью."""
    if not lessons_on(S):
        return []
    cols = []
    try:
        cols.append(look_palette(str(S.get('look') or 'C'), d)['accent'])
    except (OSError, ValueError, KeyError):
        pass
    for sh in S.get('shots') or []:
        cols += [k.get('color') for k in (sh.get('kit') or []) if isinstance(k, dict) and isinstance(k.get('color'), str) and k['color'].startswith('#')]
    n = len(accent_hues(cols))
    return [f'С38 акцентных цветов {n} — нужно ≤ {ACCENT_HUES_MAX}: цветные элементы kit и акцент вида — один оттенок (серый, тушь, бумага не в счёт); остальное — тушью'] if n > ACCENT_HUES_MAX else []


def law_enter(S):
    """С39: появление элемента kit (стрелка, рамка, выноска…) с явным "dur" — 0,37–0,60 с (11–18 кадров при 30 fps); значок/вспышка/счётчик не в счёт."""
    if not lessons_on(S):
        return []
    err = []
    for i, sh in enumerate(S.get('shots') or [], 1):
        for k in sh.get('kit') or []:
            if not isinstance(k, dict) or k.get('el') in ENTER_EXEMPT or k.get('dur') is None:
                continue
            du = _num(k.get('dur'))
            if not ENTER_DUR[0] - 1e-6 <= du <= ENTER_DUR[1] + 1e-6:
                err.append(f'С39 план {i}: «{k.get("el")}» появляется за {du:g} с — нужно {ENTER_DUR[0]:g}–{ENTER_DUR[1]:g} с (11–18 кадров при 30 fps): короче — дёрганье, длиннее — вялый вход')
    return err


def law_music_vocals(S, catalog=None):
    """С40: музыка без вокала — трек из content/music/catalog.json с vocals: false; трека нет в каталоге — вокал не проверен, красный."""
    if not lessons_on(S):
        return []
    f = (S.get('audio') or {}).get('music')
    if not f:
        return []
    try:
        cat = catalog if catalog is not None else json.loads((ROOT / 'content/music/catalog.json').read_text(encoding='utf-8')).get('tracks') or {}
    except (OSError, ValueError):
        cat = {}
    t = next((v for v in cat.values() if str(v.get('file')) == str(f)), None)
    if t is None:
        return [f'С40 музыка «{f}» не в content/music/catalog.json — вокал не проверен: внести трек с vocals: false (только инструментал)']
    return [] if t.get('vocals') is False else [f'С40 в треке «{f}» вокал не исключён (vocals ≠ false) — музыка только без голоса']


SPLIT_LABEL_LAG = 0.1   # Split.tsx Label: подпись фазы проявляется ramp(tl, at + 0,1, 0,3); у первой фазы (at 0) подпись a — сразу (cap_at 0 по умолчанию, 17.12)


def first_texts(S):
    """С41б: [(с какой секунды текст плана 1 на экране, текст)] — подписи сплита, слова кинетики, текст kit.
    Вид A + C: план 1 «card» — вопрос над карточкой стоит целиком с кадра 0 (look_ac.draw_hook_card, all_on)."""
    if is_ac(S):
        p = S['plans'][0]
        if p.get('view') != 'card' and not p.get('hook'):     # «full» с "hook" — вопрос на плашке с кадра 0 (draw_full_hook, all_on)
            return []
        hook = str((S.get('meta') or {}).get('hook_text') or '').strip()
        return [(0.0, hook)] if hook else []
    if not S.get('shots'):
        return []
    d = S['shots'][0]
    p = d.get('props') or {}
    out = []
    if d.get('cap'):                     # build_v2: подпись плана — cap_at по умолчанию 0,1 с; ≤ 0 — сразу полностью
        out.append((max(0.0, _num(d.get('cap_at'), 0.1)), str(d['cap'])))
    if lay.name_of(d) == 'split':
        for ph in p.get('phases') or []:
            for side in ('a', 'b'):
                pic = ph.get(side) or {}
                for k in ('label', 'sub'):
                    if pic.get(k):
                        c = ph.get('cap_at')   # Split.tsx capA: у первой фазы (at 0) подпись a сразу, cap_at задаёт явно
                        lag = (0.0 if _num(ph.get('at')) <= 0 else SPLIT_LABEL_LAG) if (side == 'a' and c is None) else (SPLIT_LABEL_LAG if c is None else _num(c))
                        out.append((_num(ph.get('at')) + lag, str(pic[k])))
    if lay.name_of(d) == 'kinetic':
        out += [(_num(w.get('at')), str(w.get('text', ''))) for w in p.get('words') or [] if w.get('text')]
    out += [(_num(x.get('at')), str(x.get('text', ''))) for x in d.get('kit') or [] if isinstance(x, dict) and x.get('el') in ('text', 'head') and x.get('text')]
    return sorted(out)


def law_hook_frame0(S):
    """С41б (Нарек 17.12, «Крытый рынок»: «первый кадр — пустая картинка»): крючок-текст (meta.hook_text) уже в кадре 0 —
    не проявляется после. g-market: фасад есть, а «ԽԱԲՈՒՄ Է» сплита проявлялся 0,1–0,4 с — обложка вышла голым фото."""
    if not lessons_on(S):
        return []
    if not str((S.get('meta') or {}).get('hook_text') or '').strip():
        return ['С41 нет meta.hook_text: крючок-текст первого кадра (он же обложка) — впиши его и покажи с кадра 0']
    tx = first_texts(S)
    if not tx:
        return ['С41 в плане 1 нет текста на экране: крючок-текст должен стоять в кадре 0 вместе с главным объектом']
    if tx[0][0] > 1e-6:
        return [f'С41 крючок-текст «{tx[0][1][:30]}» появляется на {tx[0][0]:.2f} с — нужен в кадре 0 (обложка = кадр 0; '
                'проявление текста — со второго плана или `"at": 0` у слова/текста kit)']
    return []


def law_lessons(S):
    """Все правила из уроков: С35 крючок/ставка, С36 развязка, С37 паузы, С38 акцент, С39 разгон, С40 музыка, С41б крючок в кадре 0."""
    return law_hook5(S) + law_payoff(S) + law_phrase_gap(S) + law_accent(S) + law_enter(S) + law_music_vocals(S) + law_hook_frame0(S)


def law_studio(S, past=(), scenes_dir=None):
    """Все проверки сцены по закону студии; до r29 — пусто."""
    if not on(S):
        return []
    sd = scenes_dir or os.environ.get('CHKA_SCENES') or ROOT / 'content/scenes'
    ps = past_scenes(list(past), sd)
    return (law_rhythm(S) + law_pace(S) + law_motion(S) + law_sound_studio(S) + law_voice_studio(S) + law_reading(S) + law_cuts(S)
            + law_contrast(S) + law_axes(S, ps) + law_layout(S, ps) + law_novelty(S) + law_lessons(S))


# ---------- по готовому mp4 ----------
def lra(mp4, ffmpeg='ffmpeg'):
    r = subprocess.run([ffmpeg, '-hide_banner', '-nostats', '-i', str(mp4), '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind('Summary:'):]
    m = re.search(r'LRA:\s+(-?[\d.]+) LU', tail)
    return float(m.group(1)) if m else None


def silences(mp4, fps=60, ffmpeg='ffmpeg'):
    """Куски цифровой тишины ниже −60 dBFS дольше 2 кадров: [(начало, длина)]."""
    d = SILENCE_FRAMES / fps
    r = subprocess.run([ffmpeg, '-hide_banner', '-nostats', '-i', str(mp4), '-af', f'silencedetect=noise={SILENCE_DB:g}dB:d={d:.4f}', '-f', 'null', '-'],
                       capture_output=True, text=True)
    st = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', r.stderr)]
    du = [float(x) for x in re.findall(r'silence_duration: ([\d.]+)', r.stderr)]
    return list(zip(st, du + [None] * (len(st) - len(du))))


QUIET_MOTION_MIN = 2.0      # С34 (16.12, «звук как система»): движение кадра ≥ 2 (замер watch_video: средняя разница кадров) …
QUIET_GAP = 12.0            # … а громкость на 12 LU ниже медианы ролика …
QUIET_FLOOR = -23.0         # … или ниже −23 LUFS momentary (самый тихий кусок эталона t2) = «тихо под движением», красный


def law_quiet_motion(S, mp4):
    """С34: «тихо под движением» по готовому mp4 — тот же замер, что tools/watch_video.py (движение по секундам, momentary по 0,5 с)
    + пол −23 LUFS. Помеченный «провал» audio.silence_ok [[от, до]] (С18) не считается."""
    import watch_video as wv
    info = wv.probe(str(mp4))
    if not info.get('audio'):
        return ['С34 нет звука — тихо под всем движением']
    v, a = wv.measure_video(str(mp4)), wv.measure_audio(str(mp4))
    if v.get('error') or a.get('error'):
        return [f'С34 замер не удался: {(v.get("error") or a.get("error"))[:160]}']
    allow = [tuple(x) for x in (S.get('audio') or {}).get('silence_ok') or []]
    err = []
    for s, mv, lo, med in wv.quiet_under_motion(v['motion'], a['loud'], info['duration'], QUIET_MOTION_MIN, QUIET_GAP, QUIET_FLOOR):
        if any(x - 0.05 <= s and s + 1 <= y + 0.05 for x, y in allow):
            continue
        err.append(f'С34 тихо под движением {s}–{s + 1} с: движение {mv:g}, громкость {lo:g} LUFS (медиана {med:g}, пол {QUIET_FLOOR:g}) — '
                   'звук события или подложка (tools/sound_system.py)')
    return err


FRAME0_W, FRAME0_H = 72, 128   # С41: кадр 0 уменьшается до 72×128 (9:16) — мерим «что видно с ленты», не детали
FRAME0_STD_MIN = 30.0          # С41: разброс яркости кадра 0 ≥ 30 из 255 (лист/градиент с мелкой подписью ≈ 5–20, фото и крупный объект ≥ 40)
FRAME0_FLAT_MAX = 0.62         # С41: один цвет (корзина 32 на канал) — не больше 62 % кадра: «однотонный фон с точкой посередине» — красный
FRAME0_FILL_MIN = 0.30         # С41: «заполнено» (≥ 40 по RGB от цвета фона) — не меньше 30 % кадра: главный объект уже в кадре
VISIBLE = (97, 272, 983, 1460)   # С41 (советник 18.12): мерить видимую часть кадра 1080×1920 — без срезанных боков и закрытых верха/низа


def frame0_stats(mp4, ffmpeg='ffmpeg', at=0.0):
    """С41: заполненность кадра 0 (Нарек 17.12: «первый кадр — пустая картинка»). Возвращает
    {'std': разброс яркости, 'flat': доля самого частого цвета, 'fill': доля пикселей, далёких от этого цвета} или {'error'}."""
    x0, y0, x1, y1 = VISIBLE
    crop = f'crop=iw*{x1 - x0}/1080:ih*{y1 - y0}/1920:iw*{x0}/1080:ih*{y0}/1920,'
    r = subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-ss', f'{at:.3f}', '-i', str(mp4), '-frames:v', '1',
                        '-vf', f'{crop}scale={FRAME0_W}:{FRAME0_H}:flags=area,format=rgb24', '-f', 'rawvideo', '-'], capture_output=True)
    px = r.stdout
    n = FRAME0_W * FRAME0_H
    if r.returncode or len(px) < n * 3:
        return {'error': (r.stderr.decode('utf-8', 'replace').strip() or 'кадр 0 не прочитан')[:200]}
    rgb = [(px[i], px[i + 1], px[i + 2]) for i in range(0, n * 3, 3)]
    lum = [0.299 * a + 0.587 * b + 0.114 * c for a, b, c in rgb]
    mu = sum(lum) / n
    std = math.sqrt(sum((v - mu) ** 2 for v in lum) / n)
    bins = {}
    for c in rgb:
        k = (c[0] >> 5, c[1] >> 5, c[2] >> 5)
        bins[k] = bins.get(k, 0) + 1
    top, cnt = max(bins.items(), key=lambda kv: kv[1])
    ref = [sum(c[j] for c in rgb if (c[0] >> 5, c[1] >> 5, c[2] >> 5) == top) / cnt for j in range(3)]
    fill = sum(1 for c in rgb if math.dist(c, ref) >= 40) / n
    return {'std': round(std, 1), 'flat': round(cnt / n, 3), 'fill': round(fill, 3)}


def law_frame0(mp4, ffmpeg='ffmpeg'):
    """С41 (Нарек 17.12, «Крытый рынок»): первый кадр ролика никогда не пустой — главный объект и крючок уже в кадре 0
    (он же обложка и превью в ленте). Красный: однотонный фон, мало заполнено или нет контраста."""
    s = frame0_stats(mp4, ffmpeg)
    if s.get('error'):
        return [f'С41 кадр 0 не прочитан: {s["error"]}']
    err = []
    if s['flat'] > FRAME0_FLAT_MAX:
        err.append(f'С41 кадр 0 однотонный: один цвет на {s["flat"]:.0%} кадра — нужно ≤ {FRAME0_FLAT_MAX:.0%}')
    if s['fill'] < FRAME0_FILL_MIN:
        err.append(f'С41 кадр 0 пустой: главного объекта {s["fill"]:.0%} кадра — нужно ≥ {FRAME0_FILL_MIN:.0%}')
    if s['std'] < FRAME0_STD_MIN:
        err.append(f'С41 кадр 0 без контраста: разброс яркости {s["std"]:g} — нужно ≥ {FRAME0_STD_MIN:g}')
    if err:
        err[-1] += ' (кадр 0 = обложка в ленте: сразу главный объект крупно + крючок-текст, без проявления из фона)'
    return err


# С42 (Нарек 17.12 04:02, «иконки на картинках иногда не видны»): линия иконки-героя читается как текст — контраст к фону под ней ≥ 4,5:1.
# Фон = подложка (круг-стекло, HERO_PLATE_* — те же числа, что в Overlay.tsx HERO_PLATE) поверх кадра БЕЗ слоя kit; "plate": false — голый кадр.
# Мерим «худшие» 5 % пикселей круга (самые светлые под светлой линией), а не среднее: один яркий кусок фото — уже нечитаемая линия.
HERO_PLATE_RGB, HERO_PLATE_A, HERO_PLATE_SCALE = (30, 27, 24), 0.72, 1.2
HERO_INK = '#F4ECDC'
HERO_CONTRAST_MIN = 4.5
HERO_GRID = 40
HERO_WORST = 0.05


def hero_bg_pixels(inp, t, cx, cy, size, ffmpeg='ffmpeg'):
    """Пиксели кадра без kit в круге радиуса 0,55·size вокруг иконки: [(r,g,b)]. inp — аргументы входа ffmpeg (файл или concat-список)."""
    box = int(round(size * 1.1))
    x0, y0 = int(round(cx - box / 2)), int(round(cy - box / 2))
    r = subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', *inp, '-ss', f'{t:.3f}', '-frames:v', '1',
                        '-vf', f'crop={box}:{box}:{max(0, x0)}:{max(0, y0)},scale={HERO_GRID}:{HERO_GRID}:flags=area,format=rgb24', '-f', 'rawvideo', '-'], capture_output=True)
    n = HERO_GRID * HERO_GRID
    if r.returncode or len(r.stdout) < n * 3:
        return None
    px, c = r.stdout, (HERO_GRID - 1) / 2
    return [(px[(j * HERO_GRID + i) * 3], px[(j * HERO_GRID + i) * 3 + 1], px[(j * HERO_GRID + i) * 3 + 2])
            for j in range(HERO_GRID) for i in range(HERO_GRID) if math.hypot(i - c, j - c) <= c]


def law_hero_contrast(heroes, grab):
    """С42: heroes — [{id, at, out, x, y, size, color?, plate?}] (экран, абс. секунды); grab(t, cx, cy, size) → пиксели фона или None.
    Красный — контраст линии к фону под ней < 4,5:1 (у «худших» 5 % пикселей)."""
    err = []
    for h in heroes:
        size = _num(h.get('size'), 340)
        t = _num(h.get('at')) + min(1.1, 0.9 * (_num(h.get('out')) - _num(h.get('at'))))   # иконка уже дорисована
        px = grab(t, _num(h.get('x')), _num(h.get('y')), size)
        if not px:
            err.append(f'С42 иконка «{h.get("id")}» на {t:.2f} с: фон под ней не прочитан')
            continue
        ink = _rgb(h.get('color') or HERO_INK)
        plate = h.get('plate') is not False
        bgs = [tuple(round(HERO_PLATE_RGB[k] * HERO_PLATE_A + p[k] * (1 - HERO_PLATE_A)) for k in range(3)) if plate else p for p in px]
        cs = sorted(contrast(ink, b) for b in bgs)
        worst = cs[min(len(cs) - 1, int(len(cs) * HERO_WORST))]
        if worst < HERO_CONTRAST_MIN:
            err.append(f'С42 иконка «{h.get("id")}» на {t:.2f} с не читается: контраст линии к фону под ней {worst:.1f}:1 — нужно ≥ {HERO_CONTRAST_MIN:g}:1 '
                       + ('(подложка уже есть — поставь иконку на тёмную/спокойную зону кадра)' if plate else '(верни подложку: убери "plate": false или сдвинь иконку на ровный тёмный фон)'))
    return err


def studio_render_errors(S, mp4, ffmpeg='ffmpeg'):
    """С18 нет цифровой тишины, С19 диапазон громкости ≤ 8 LU, С34 не тихо под движением, С41 кадр 0 не пустой
    (громкость −14 LUFS и пик уже проверяет build_v2)."""
    if not on(S):
        return []
    err = law_frame0(mp4, ffmpeg) + law_quiet_motion(S, mp4)
    allow = [tuple(x) for x in (S.get('audio') or {}).get('silence_ok') or []]   # помеченный «провал» [от, до] (B9.7 правило 7)
    for t, du in silences(mp4, _num(S.get('fps'), 60) or 60, ffmpeg):
        if any(a - 0.05 <= t <= b for a, b in allow):
            continue
        err.append(f'С18 цифровая тишина ниже {SILENCE_DB:g} dBFS на {t:.2f} с' + (f' ({du:.2f} с)' if du else '') + ' — под всем роликом тон зала, не ноль')
    v = lra(mp4, ffmpeg)
    if v is not None and v > LRA_MAX:
        err.append(f'С19 диапазон громкости {v:g} LU — нужно ≤ {LRA_MAX:g} (тихие куски пропадают на телефоне)')
    return err


if __name__ == '__main__':
    for f in sys.argv[1:]:
        S = json.loads(Path(f).read_text(encoding='utf-8'))
        S.setdefault('meta', {})['release'] = f'r{max(release_num(S), STUDIO_FROM)}'   # примерить закон к любой сцене
        e = (law_rhythm(S) + law_pace(S) + law_motion(S) + law_sound_studio(S) + law_voice_studio(S) + law_reading(S) + law_cuts(S)
             + law_contrast(S) + law_axes(S, []) + law_layout(S, []) + (law_novelty(S) if (S.get('meta') or {}).get('moves') else []) + law_lessons(S))
        print(f'{Path(f).stem}: ' + ('ЗЕЛЁНЫЙ' if not e else f'КРАСНЫХ {len(e)}'))
        for x in e:
            print('  -', x)
