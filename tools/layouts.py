#!/usr/bin/env python3
"""A16 (12.12): раскладки кадра на весь экран — «Стол» (table), «Кинетика» (kinetic), «Сплит» (split).

Одно место правды по props раскладок для Python: проверка props, времена событий (каждое появление и переход),
звук события по умолчанию, картинки и тексты плана. Композиции — content/remotion/src/layouts/ (Table/Kinetic/Split.tsx),
рендер — content/remotion/v2/build_v2.py render_layout, законы — tools/studio_law.py (С29–С31) и tools/build_video.py (law_layouts).

План сцены:  {"layout": "kinetic", "dur": 4.2, "props": {...}, "sfx": [...]}   — "sfx" можно не писать: звук на каждом событии
поставит auto_sfx (касания «Галереи» gal_* и мягкая палитра soft_*, docs/SOUND.md §13–14, варианты и rate чередуются — С16).
Свои "sfx" — тогда каждое событие раскладки должно иметь звук рядом (С31).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('table', 'kinetic', 'split')
COMPOSITION = {n: f'layout-{n}' for n in NAMES}
FILES = [ROOT / 'content/remotion/src/layouts' / f for f in ('common.tsx', 'Table.tsx', 'Kinetic.tsx', 'Split.tsx', 'index.ts')]

ITEM_KINDS = ('print', 'tag', 'stamp', 'ruler', 'note')
PHASE_KINDS = ('v', 'h', 'bands', 'one')        # one (v4 Конд, 15.12): одна картинка на весь кадр, подход к focus и стоп
SFX = 'content/sfx/'
# вид события → (файлы по очереди, громкость dB относительно голоса); файлы — из docs/SOUND.md §13–14 (они лежат на Маке)
SOUND = {
    'print': (['gal_card-1', 'gal_card-2'], -16),     # отпечаток ложится на стол
    'tag': (['gal_label-2', 'soft_paper-1'], -18),    # бирка, записка
    'note': (['soft_paper-1', 'gal_label-2'], -18),
    'stamp': (['soft_plate-1'], -12),                 # печать — один акцент
    'ruler': (['soft_paper-1'], -18),
    'thread': (['gal_dot-1', 'gal_dot-2'], -20),      # нить натянулась
    'cam': (['gal_pan-2', 'gal_pan-1'], -20),         # камера переезжает к следующей вещи
    'word': (['num_fly-1', 'soft_drop-1', 'soft_drop-2'], -16),   # удар нового слова (v5 16.12: влёт — num_fly-1, ElevenLabs)
    'drop': (['soft_settle-1'], -16),                 # буквы падают
    'count': (['counter_roll-1', 'soft_tick-1'], -18),   # счётчик (v5: колёсико счётчика, ElevenLabs)
    'dive': (['gal_accent-1'], -16),                  # влёт в букву
    'open': (['soft/soft_glow-1', 'soft_bloom-1'], -18),   # буква раскрылась в кадр
    'phase': (['split_slide-1', 'gal_pan-2'], -18),   # сплит: разделитель въехал (v5: линейка по сукну, ElevenLabs)
    'band': (['gal_card-1', 'gal_card-2'], -18),      # сплит: полоса въехала
    'mark': (['mark_snap-1', 'gal_dot-2'], -20),      # рамка выделения встала (приём 7 эталонов Нарека; v5: щелчок фокуса)
    'callout': (['gal_label-2'], -20),                # подпись Г-выноски легла
}
# v5 Конд (16.12, отзыв Нарека «звуков мало, иконок мало»): элементы слоя kit плана (значок, стрелка, обвод, выноска, плашка, засвет)
# получают свой звук сами, если рядом (±0,15 с) нет звука плана — звук на каждом появлении, без ручной расстановки
KIT_SOUND = {
    'icon': (['soft/soft_pop-1', 'pin_drop-1'], -20),
    'arrow': (['pen_stroke-1'], -22),
    'circle': (['pen_circle-1'], -22),
    'callout': (['mark_snap-1', 'gal_label-2'], -20),
    'lowerthird': (['paper_slide-2'], -20),
    'flash': (['soft/soft_glow-1'], -20),
}
# Звук иконки по СМЫСЛУ (Нарек 17.12 04:01: «чем звук похожее на иконку — тем лучше»): ElevenLabs, content/sfx/hero_<смысл>-1|2.mp3 (sfx_eleven.py),
# ставится на рисование линии (иконка рисуется с at + 0,08 с), варианты чередуются (С16). Таблица для людей — docs/STUDIO.md «Звук иконок-героев».
# смысл → (файлы по очереди, db от голоса, сдвиг от at, с). Первый файл — лучший по замерам/прослушке (docs/STUDIO.md).
ICON_SOUND = {
    'family':   (['hero_family-2', 'hero_family-1'], -20, 0.05),       # далёкие голоса, детский смех
    'house':    (['hero_house-2', 'hero_house-1'], -20, 0.05),         # шаги, дверь
    'build':    (['hero_build-1', 'hero_build-2'], -20, 0.05),         # удар молота, цепь крана
    'question': (['hero_question-1', 'hero_question-2'], -20, 0.05),   # короткий вопросительный тон
    'time':     (['hero_time-2', 'hero_time-1'], -20, 0.05),           # тиканье
    'loss':     (['hero_loss-1', 'hero_loss-2'], -20, 0.05),           # тихий низкий удар
    'photo':    (['hero_photo-2', 'hero_photo-1'], -20, 0.0),          # щелчок затвора
    'place':    (['hero_place-1', 'hero_place-2'], -20, 0.0),          # щелчок «пина»
    'year':     (['hero_year-2', 'hero_year-1'], -20, 0.05),           # перелистывание календаря
    'shock':    (['hero_attention-1', 'hero_attention-2'], -20, 0.0),  # внимание — короткий акцент
}
SMALL_ICON_DB = -4         # мелкий значок ("small": true) — на 4 dB тише героя
ICON_DICT = ROOT / 'content/remotion/icons/dict.json'


def icon_meaning(x):
    """Смысл элемента kit: el 'hero' — его id; el 'icon' — смысл по словарю (kit_icon_id); иначе None."""
    if not isinstance(x, dict):
        return None
    if x.get('el') == 'hero':
        return x.get('id')
    if x.get('el') == 'icon':
        return kit_icon_id(str(x.get('name')))
    return None


def kit_icon_id(name):
    """Конд v7 (стиль A, выбор Нарека 16.12): имя значка kit → смысл словаря content/remotion/icons/dict.json
    (смысл или старое имя из kit_alias, как iconId() в icons/ChkaIcon.tsx); смысла нет — None (сборка краснеет)."""
    import json
    D = json.loads(ICON_DICT.read_text(encoding='utf-8'))
    ids = {m['id'] for m in D['meanings']} | {m['id'] for m in D.get('extra') or []}
    if name in ids:
        return name
    a = (D.get('kit_alias') or {}).get(name)
    return a if a in ids else None


RATES = (1.0, 0.97, 1.03, 0.95, 1.05)                # ±1 полутон (studio_law RATE_RANGE 0,94–1,06): один щелчок подряд не слышен машиной
COVER_WIN = 0.15                                      # С31: звук «на событии» — в пределах 0,15 с


def _n(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def name_of(d):
    return str(d.get('layout') or '').strip().lower() or None


def validate(d):
    """Ошибки props плана-раскладки (пусто — можно рендерить)."""
    n = name_of(d)
    if n not in NAMES:
        return [f'раскладка «{d.get("layout")}» — одна из {", ".join(NAMES)} (content/remotion/src/layouts/)']
    p = d.get('props') or {}
    err = []
    if n == 'table':
        items = p.get('items') or []
        if not items:
            err.append('стол: нет "items" (предметы на столе)')
        for j, it in enumerate(items, 1):
            k = it.get('kind')
            if k not in ITEM_KINDS:
                err.append(f'стол: предмет {j} «{k}» — вид один из {", ".join(ITEM_KINDS)}')
            miss = [f for f in ('x', 'y', 'w', 'at') if it.get(f) is None]
            if k == 'print' and not it.get('src'):
                miss.append('src')
            if k in ('tag', 'stamp') and not (it.get('title') or it.get('text')):
                miss.append('title/text')
            if miss:
                err.append(f'стол: предмет {j} ({k}) без {", ".join(miss)}')
        if not p.get('cam'):
            err.append('стол: нет "cam" (ключи камеры {at, x, y, w})')
    elif n == 'kinetic':
        ws = p.get('words') or []
        if not ws and not p.get('final'):
            err.append('кинетика: нет "words"')
        for j, w in enumerate(ws, 1):
            if not str(w.get('text') or '').strip() and not w.get('count'):
                err.append(f'кинетика: слово {j} без "text"')
            if w.get('at') is None:
                err.append(f'кинетика: слово {j} без "at"')
            c = w.get('count')
            if c is not None and not (isinstance(c, list) and len(c) == 2 and all(isinstance(v, (int, float)) for v in c)):
                err.append(f'кинетика: слово {j} — "count" это [от, до] (числа)')
            if not w.get('src') and w.get('fill') not in ('accent', 'ink'):
                err.append(f'кинетика: слово {j} — нужна картинка внутри букв "src" или "fill": accent|ink')
        fin = p.get('final')
        if fin and not (fin.get('word') and fin.get('src') and fin.get('at') is not None):
            err.append('кинетика: "final" без word/src/at')
    else:
        ph = p.get('phases') or []
        if not ph:
            err.append('сплит: нет "phases"')
        sb = p.get('subBand')     # v5 (16.12): true падал в Remotion «boolean is not iterable» после 7 минут рендера
        if sb is not None and sb is not False and not (isinstance(sb, list) and len(sb) == 2 and all(isinstance(v, (int, float)) for v in sb)):
            err.append('сплит: "subBand" — [y0, y1] (px кадра) или false; по умолчанию полоса 1150–1420')
        for j, x in enumerate(ph, 1):
            k = x.get('kind')
            if k not in PHASE_KINDS:
                err.append(f'сплит: фаза {j} «{k}» — одна из {", ".join(PHASE_KINDS)}')
            elif k in ('v', 'h') and not ((x.get('a') or {}).get('src') and (x.get('b') or {}).get('src')):
                err.append(f'сплит: фаза {j} ({k}) — нужны две картинки a.src и b.src')
            elif k == 'one' and not (x.get('a') or {}).get('src'):
                err.append(f'сплит: фаза {j} (one) — нужна картинка a.src')
            elif k == 'bands' and not 2 <= len(x.get('bands') or []) <= 4:
                err.append(f'сплит: фаза {j} (bands) — 2–4 полосы')
            if x.get('at') is None:
                err.append(f'сплит: фаза {j} без "at"')
            m = x.get('mark')
            if m is not None and not (m.get('at') is not None and isinstance(m.get('box'), list) and len(m['box']) == 4):
                err.append(f'сплит: фаза {j} — "mark" это {{at, box: [x0, y0, x1, y1], label?}}')
    return err


def events(d):
    """[(время от начала плана, вид)] — каждое появление и переход раскладки (вид — ключ SOUND)."""
    n = name_of(d)
    p = d.get('props') or {}
    ev = []
    if n == 'table':
        for it in p.get('items') or []:
            ev.append((_n(it.get('at')), it.get('kind') if it.get('kind') in SOUND else 'print'))
        for th in p.get('threads') or []:
            ev.append((_n(th.get('at')), 'thread'))
        cam = p.get('cam') or []
        for a, b in zip(cam, cam[1:]):        # проезд камеры: звук в начале движения (если камера стояла)
            if (a.get('x'), a.get('y'), a.get('w')) != (b.get('x'), b.get('y'), b.get('w')) and _n(a.get('at')) > 0:
                ev.append((_n(a.get('at')), 'cam'))
    elif n == 'kinetic':
        for w in p.get('words') or []:
            at = _n(w.get('at'))
            ev.append((at, 'count' if w.get('count') else 'word'))
            if w.get('drop') is not None:
                ev.append((at + _n(w.get('drop')), 'drop'))
        fin = p.get('final')
        if fin:
            at = _n(fin.get('at'))
            ev += [(at, 'word'), (at + 0.45, 'dive'), (at + 0.8, 'open')]
    elif n == 'split':
        for x in p.get('phases') or []:
            at = _n(x.get('at'))
            if x.get('kind') == 'bands':
                ev += [(at + i * 0.28, 'band') for i in range(len(x.get('bands') or []))]
            else:
                ev.append((at, 'phase'))
                if x.get('kind') == 'h' and x.get('ruler'):
                    ev.append((at + 0.1, 'count'))
            m = x.get('mark')
            if m:
                ev.append((_n(m.get('at')), 'mark'))
                if m.get('label'):
                    ev.append((_n(m.get('at')) + 0.62, 'callout'))
    return sorted(ev)


def auto_sfx(d, plan=0):
    """Звук на каждом событии раскладки: варианты файла и rate чередуются (от номера плана — чтобы не совпадать с соседями)."""
    out, used = [], {}
    for at, kind in events(d):
        files, db = SOUND[kind]
        k = used.get(kind, 0) + plan * 2
        used[kind] = used.get(kind, 0) + 1
        f = files[k % len(files)]
        r = RATES[(k // len(files)) % len(RATES)]
        x = {'file': f'{SFX}{f}.mp3', 'at': round(at, 3), 'db': db}
        if r != 1.0:
            x['rate'] = r
        out.append(x)
    return out


def kit_sfx(d, base, plan=0):
    """v5 (16.12): звук каждому элементу kit плана, у которого рядом (±COVER_WIN) нет звука из base; варианты и rate чередуются (С16)."""
    out, used = [], {}
    ts = [_n(x.get('at')) for x in base]
    for x in d.get('kit') or []:
        el = x.get('el') if isinstance(x, dict) else None
        if el == 'hero':
            el = 'icon'                                    # иконка-герой — тот же вид события, что значок
        if el not in KIT_SOUND or x.get('sfx') is False:
            continue
        at = _n(x.get('at'))
        if any(abs(at - t) <= COVER_WIN for t in ts):
            continue
        files, db = KIT_SOUND[el]
        m = icon_meaning(x)
        if m in ICON_SOUND:                                # звук по смыслу иконки, в такт рисованию линии
            files, db, lead = ICON_SOUND[m]
            db += SMALL_ICON_DB if x.get('small') else 0
            at += lead
        k = used.get(el, 0) + plan
        used[el] = used.get(el, 0) + 1
        y = {'file': f'{SFX}{files[k % len(files)]}.mp3', 'at': round(at, 3), 'db': db}
        r = RATES[(k // len(files)) % len(RATES)]
        if r != 1.0:
            y['rate'] = r
        out.append(y)
        ts.append(at)
    return out


def sfx_of(d, plan=0):
    """Звуки плана: свои "sfx" — как есть; у раскладки без своих — auto_sfx; плюс (v5) звук каждому элементу kit без своего звука."""
    base = list(d['sfx']) if d.get('sfx') else (auto_sfx(d, plan) if name_of(d) else [])
    return base + kit_sfx(d, base, plan)


def uncovered(d, plan=0):
    """С31: события раскладки без звука рядом (±0,15 с) — [(время, вид)]."""
    if not name_of(d):
        return []
    ts = [_n(x.get('at')) for x in sfx_of(d, plan)]
    return [(at, k) for at, k in events(d) if not any(abs(at - s) <= COVER_WIN for s in ts)]


def images(d):
    """Пути всех картинок плана-раскладки (как в сцене: от корня репозитория)."""
    p = d.get('props') or {}
    out = []
    for it in p.get('items') or []:
        if it.get('src'):
            out.append(it['src'])
    for w in (p.get('words') or []) + ([p['final']] if p.get('final') else []):
        if w.get('src'):
            out.append(w['src'])
    for x in p.get('phases') or []:
        for k in ('a', 'b'):
            if (x.get(k) or {}).get('src'):
                out.append(x[k]['src'])
        out += [b['src'] for b in x.get('bands') or [] if b.get('src')]
    return list(dict.fromkeys(out))


def texts(d):
    """[(время от начала плана, текст)] — что раскладка пишет на экране (для законов крючка и финала)."""
    p = d.get('props') or {}
    out = []
    for it in p.get('items') or []:
        for k in ('cap', 'title', 'text'):
            if it.get(k):
                out.append((_n(it.get('at')), str(it[k])))
        if it.get('years'):
            out.append((_n(it.get('at')), ' '.join(map(str, it['years']))))
    for w in p.get('words') or []:
        at = _n(w.get('at'))
        if w.get('text'):
            out.append((at, str(w['text'])))
        if w.get('over'):
            out.append((at, str(w['over'])))
        if w.get('note'):
            out.append((at + 0.32, str(w['note'])))
        if w.get('count'):
            out.append((at, str(w['count'][-1])))
    fin = p.get('final')
    if fin:
        out.append((_n(fin.get('at')), str(fin.get('word') or '')))
        if fin.get('text'):
            out.append((_n(fin.get('at')) + 1.0, str(fin['text'])))
    for x in p.get('phases') or []:
        at = _n(x.get('at'))
        for pic in [x.get('a') or {}, x.get('b') or {}] + list(x.get('bands') or []):
            for k in ('label', 'sub'):
                if pic.get(k):
                    out.append((at, str(pic[k])))
        if (x.get('mark') or {}).get('label'):
            out.append((_n(x['mark'].get('at')) + 0.62, str(x['mark']['label'])))
    return [(a, t) for a, t in out if t.strip()]


def main_layout(S):
    """Раскладка ролика (ось закона С30): meta.axes.layout, иначе раскладка большинства планов (при равенстве — первая)."""
    a = ((S.get('meta') or {}).get('axes') or {}).get('layout')
    if a:
        return str(a).strip().lower()
    ns = [name_of(d) for d in S.get('shots') or [] if name_of(d)]
    return max(ns, key=lambda x: (ns.count(x), -ns.index(x))) if ns else None
