#!/usr/bin/env python3
"""«Звук как система» (16.12, по разбору Конда v5 глазами и ушами Gemini: «голос тихий и монотонный, засыпает»,
«движения в тишине», «конец обрывается в глухую тишину»; эталоны t1–t3 держат подложку не ниже −23 LUFS).

Одно место правды для звука ЛЮБОГО ролика V2 (content/remotion/v2/build_v2.py зовёт отсюда):
  1) АВТО-SFX — у каждого видимого события (влёт текста/цифры, счётчик, фото/полароид, шторка/сплит, рамка, круг, стрелка,
     значок, выноска, финальная плашка, шаг номера) есть звук из библиотеки content/sfx/ (ElevenLabs, sfx_eleven.py;
     numpy-синтеза нет). Чего не озвучили сцена, раскладка (tools/layouts.py SOUND) и kit (KIT_SOUND) — добавляет fill():
     варианты файла и высота чередуются (С16), не ближе MIN_GAP к другому звуку («вжух каждые полсекунды» — нет).
     Таблица событие → звук — TABLE ниже и docs/STUDIO.md §4а.
  2) ПОДЛОЖКА — музыка и/или атмосфера под всем роликом; под голосом опущена на duck_db, в паузах голоса поднимается
     (sidechain наоборот: огибающая по самому голосу, с упреждением, без «качелей»). Затем пол: где ролик тише FLOOR_LUFS
     (−23 LUFS momentary в шкале итоговой громкости), подложка поднимается ещё (до FLOOR_BOOST_MAX dB), три прохода.
  3) КОНЕЦ — финальный аккорд (final_chord-1/2) под «Չկա, բայց կա», хвост звучит до последнего кадра; подложка не падает в ноль.
  4) ГОЛОС — обработка в сборке: срез низа, минус «бубнение» 220 Гц, presence 3,2 кГц, воздух 9 кГц, компрессия,
     выравнивание фраз (каждая к медиане, ±PHRASE_MAX_DB).
Гейт «тихо под движением» — tools/studio_law.py law_quiet_motion (замер как в tools/watch_video.py + пол −23 LUFS).
"""
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SR = 48000
SFX = 'content/sfx/'

# ---- пороги (менять только здесь; не ослаблять без решения Нарека) ----
FLOOR_LUFS = -23.0        # нигде ролик не тише (momentary 400 мс) — как самый тихий кусок эталона t2
FLOOR_MARGIN = 1.5        # пол ставится с запасом: замер build ≈ ffmpeg ebur128 ±1 LU
FLOOR_BOOST_MAX = 16.0    # подложку в провале поднимать не больше, чем на столько dB (дыры между нотами музыки — до −34)
DUCK_DB = 9.0             # подложка (с музыкой) под голосом ниже, чем в паузе (sidechain наоборот: в паузе — полный уровень)
DUCK_DB_AMB = 5.0         # только атмосфера места (без музыки) — опускается меньше: место «живёт» и под голосом
DUCK_LEAD = 0.08          # с — подложка уходит вниз чуть раньше голоса
DUCK_ATTACK, DUCK_RELEASE = 0.06, 0.28   # с — вниз быстро, вверх мягко (без «качелей»)
VOICE_GAP = 0.22          # с — пауза внутри голоса короче — это не пауза (между словами)
MIN_GAP = 0.35            # с — авто-звук не ближе к любому другому звуку
SFX_DIP_DB = 5.0          # подложка на миг уступает звуку события (иначе в паузе она его маскирует)
SFX_DIP_RELEASE = 0.22    # с — и возвращается
COVER = 0.15              # с — событие «озвучено», если звук в пределах (как С31)
UNDER_VOICE_DB = -1.5     # авто-звук под голосом тише, в паузе громче (голос главный, С17)
IN_PAUSE_DB = 1.5
PHRASE_MAX_DB = 4.0       # выравнивание фраз голоса: не больше ±4 dB
# «db» звука события (сцена, layouts.SOUND/KIT_SOUND, TABLE) — относительно ГОЛОСА, а не файла: файлы ElevenLabs разной громкости
# (num_fly-1 −26 LUFS, final_chord −21), и «−17 dB от файла» давало звук на −40…−50 LUFS — его не слышно (Конд v5: «движения в тишине»).
# Громкость файла = его пик momentary; звук ставится так, чтобы пик был на VOICE_REF + db + SFX_LIFT (−17 → на 7 LU тише голоса).
VOICE_REF = -14.0         # LUFS голоса в итоговой смеси (цель громкости ролика с голосом)
SFX_LIFT = 10.0           # dB (проход 2, 16.12: при +6 Gemini не слышал звуков событий под поднятой подложкой)
SFX_GAIN_MAX = 18.0       # dB — тихий файл не тянуть больше (шум)
FINAL_DB = -13.0          # финальный аккорд относительно файла

# вид события → (файлы по очереди, громкость dB, приоритет: выше — важнее при тесноте). Только ElevenLabs из content/sfx/.
TABLE = {
    'text':       (['num_fly-1', 'soft_drop-1', 'soft_drop-2'], -17, 3),       # влёт слова/цифры
    'count':      (['counter_roll-1', 'soft_tick-1'], -18, 3),                # счётчик лет
    'photo':      (['gal_card-1', 'paper_card-1', 'gal_card-2'], -17, 3),     # появление фото/полароида/отпечатка
    'wipe':       (['split_slide-1', 'paper_slide-2', 'gal_pan-2'], -19, 2),  # шторка/сплит/переезд
    'mark':       (['mark_snap-1', 'gal_dot-2'], -19, 2),                     # рамка-выделение
    'circle':     (['pen_circle-1', 'pencil_line-1'], -20, 2),                # обвод/круг
    'arrow':      (['pen_stroke-1', 'pencil_line-1'], -21, 1),                # стрелка
    'icon':       (['soft/soft_pop-1', 'pin_drop-1', 'soft_tap-1'], -19, 1),  # значок, булавка
    'callout':    (['gal_label-2', 'mark_snap-1'], -19, 1),                   # выноска, бирка
    'lowerthird': (['paper_slide-2', 'soft_paper-1'], -19, 2),                # плашка (и финальная)
    'flash':      (['soft/soft_glow-1', 'soft_bloom-1'], -20, 1),             # засвет
    'step':       (['soft_tick-1', 'soft_tap-1', 'gal_dot-1'], -20, 1),       # ключ номера (setpiece "events")
    'cut':        (['gal_pan-2', 'soft_paper-1'], -22, 0),                    # склейка без своего звука (тихо)
}
FINAL = ['final_chord-1', 'final_chord-2']
KIT_KIND = {'icon': 'icon', 'arrow': 'arrow', 'circle': 'circle', 'callout': 'callout', 'lowerthird': 'lowerthird', 'flash': 'flash'}
LAYOUT_KIND = {'print': 'photo', 'band': 'photo', 'tag': 'callout', 'note': 'callout', 'stamp': 'mark', 'ruler': 'wipe',
               'thread': 'step', 'cam': 'wipe', 'word': 'text', 'drop': 'text', 'count': 'count', 'dive': 'text',
               'open': 'flash', 'phase': 'wipe', 'mark': 'mark', 'callout': 'callout'}
RATES = (1.0, 0.97, 1.03, 0.95, 1.05)
SAME_MAX = 2              # С16: один (файл, высота) — не больше 2 раз на ролик

# обработка голоса (ffmpeg): низ, «бубнение», presence, воздух, компрессор
VOICE_CHAIN = ('highpass=f=75,equalizer=f=220:t=q:w=1.0:g=-2,equalizer=f=3200:t=q:w=1.1:g=3,'
               'highshelf=f=9000:g=2,acompressor=threshold=-22dB:ratio=3:attack=8:release=120:knee=4:makeup=2.5')
# «дорогой» звук события: без гула и звона сверху, маленькая комната вокруг
# 17.12 (отзыв Gemini «звук 5/10, местами резкий: кран, двери»; уроки report/lessons-yt/12.md, STUDIO §4б): мягкая атака (вход 20 мс —
# урок 10–30 мс), верх срезан с 9,5 до 6,5 кГц (+ второй срез 8,5 кГц) + лёгкий «де-эссер» (−3 dB на 6 кГц, −2 на 4,5 кГц), капля комнаты прежняя.
SFX_FADE_IN = 0.02        # с — вход каждого звука события (10–30 мс), клик на старте файла и «щелчок» атаки уходят
SFX_CHAIN = (f'afade=t=in:d={SFX_FADE_IN},highpass=f=70,lowpass=f=6500,lowpass=f=8500,equalizer=f=6000:t=q:w=1.0:g=-3,'
             'equalizer=f=4500:t=q:w=1.2:g=-2,aecho=0.85:0.5:32|67:0.10|0.06')
# резкий по природе звук (металл, дерево, стекло, цепь — «кран», «двери») → мягкая копия content/sfx/soft/<имя> (tools/sfx_audit.py --soften)
SOFT_CHAIN = 'lowpass=f=4200,lowpass=f=4200,equalizer=f=3000:t=q:w=1.0:g=-3,afade=t=in:d=0.03'
# удары «кран / двери» (цепь крана, щиток, стеклянная дверь, ключ, молоток, табличка, выключатель, камень) — мягкая копия всегда
HARD_HITS = ('crane_chain-1', 'breaker_clunk-1', 'glass_dock-1', 'key_turn-1', 'hammer_hit-1', 'sign_clang-1', 'switch_off-1', 'stone_lift-1')
# SFX не громче голоса: пик стема событий ≤ пика голоса − N dB (урок 12: голос 0…−3 dB, SFX −12…−15 → разница ≥ 9 dB)
SFX_UNDER_VOICE_DB = 9.0


def _n(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


# ---------------- события ----------------
def visual_events(S, starts):
    """[(абс. время, вид)] всех видимых событий ролика: раскладки, kit, ключи номеров, склейки."""
    import layouts as lay
    out = []
    for i, d in enumerate(S.get('shots') or []):
        t0 = starts[i]
        if i:
            out.append((t0, 'cut'))
        if lay.name_of(d):
            out += [(t0 + at, LAYOUT_KIND.get(k, 'step')) for at, k in lay.events(d)]
        for at in d.get('events') or []:              # номер: ключи props (setpiece "events")
            out.append((t0 + _n(at), 'step'))
        for x in d.get('kit') or []:
            if isinstance(x, dict) and x.get('el') in KIT_KIND and x.get('sfx') is not False:
                out.append((t0 + _n(x.get('at')), KIT_KIND[x['el']]))
    return sorted(out)


def voice_spans(S):
    """[(от, до)] абс. времени, где звучит голос: фразы <голос>-words.json + vo.at; нет файла — []."""
    v = S.get('vo') or {}
    f = v.get('file')
    if not f:
        return []
    wj = ROOT / str(f).replace('.mp3', '-words.json')
    if not wj.exists():
        return []
    J = json.loads(wj.read_text(encoding='utf-8'))
    at = _n(v.get('at'), 0.05)
    ph = J.get('phrases') or []
    if ph and all(p.get('start') is not None for p in ph):
        return [(at + _n(p['start']), at + _n(p['end'])) for p in ph]
    ws = J.get('words') or []
    return [(at + _n(w['start']), at + _n(w['end'])) for w in ws]


def final_time(S, total):
    """Начало «Չկա, բայց կա» (последняя фраза с «Չկա», иначе последняя фраза, иначе начало последнего плана + 0,3)."""
    v = S.get('vo') or {}
    wj = ROOT / str(v.get('file') or 'x').replace('.mp3', '-words.json')
    at = _n(v.get('at'), 0.05)
    if wj.exists():
        ph = json.loads(wj.read_text(encoding='utf-8')).get('phrases') or []
        hit = [p for p in ph if re.search(r'Չկա', str(p.get('text') or ''), re.I) and p.get('start') is not None]
        p = (hit or [q for q in ph if q.get('start') is not None] or [None])[-1]
        if p:
            return at + _n(p['start'])
    return max(0.0, total - 2.5)


def _in(t, spans, pad=0.0):
    return any(a - pad <= t <= b + pad for a, b in spans)


def fill(S, events, starts, total):
    """Авто-SFX: к звукам сцены (events — [(t, kind)] как в build_v2.sound_events) добавить звук каждому
    неозвученному видимому событию + финальный аккорд; громкость звуков — по голосу (под ним тише, в паузе громче).
    → новый отсортированный список и отчёт [(t, вид, файл)] добавленного."""
    vs = voice_spans(S)
    have = [t for t, _ in events]
    uses = {}
    for _, k in events:
        if isinstance(k, dict):
            key = (Path(k['file']).name, round(_n(k.get('rate'), 1) or 1, 3))
            uses[key] = uses.get(key, 0) + 1
    salt = int(hashlib.sha1(str(S.get('name', '')).encode()).hexdigest()[:4], 16)
    cnt, added = {}, []
    a = S.get('audio') or {}
    fin = None
    if a.get('final_chord', True) is not False and not a.get('final'):
        f = f'{SFX}{FINAL[salt % len(FINAL)]}.mp3'
        if (ROOT / f).is_file():
            fin = (final_time(S, total), f)
            have.append(fin[0])                                        # авто-звуки не лезут на финальный аккорд
    cand = sorted(visual_events(S, starts), key=lambda e: (-TABLE[e[1]][2], e[0]))   # важные — первыми
    for t, kind in cand:
        if t < 0 or t > total - 0.05:
            continue
        if any(abs(t - h) <= COVER for h in have):
            continue                                                   # уже озвучено
        if any(abs(t - h) < MIN_GAP for h in have):
            continue                                                   # тесно: не «вжух» подряд
        if kind == 'cut' and _in(t, vs):
            continue                                                   # склейка под голосом — голос и так ведёт
        files, db, _ = TABLE[kind]
        pick = None
        for j in range(len(files) * len(RATES)):
            k = cnt.get(kind, 0) + j + salt
            f, r = files[k % len(files)], RATES[(k // len(files)) % len(RATES)]
            if uses.get((f'{Path(f).name}.mp3', r), 0) < SAME_MAX and (ROOT / f'{SFX}{f}.mp3').is_file():
                pick = (f, r)
                break
        if not pick:
            continue
        cnt[kind] = cnt.get(kind, 0) + 1
        f, r = pick
        uses[(f'{Path(f).name}.mp3', r)] = uses.get((f'{Path(f).name}.mp3', r), 0) + 1
        x = {'file': f'{SFX}{f}.mp3', 'db': db + (UNDER_VOICE_DB if _in(t, vs) else IN_PAUSE_DB), 'n': f'auto{len(added)}', 'auto': kind}
        if r != 1.0:
            x['rate'] = r
        events = events + [(t, x)]
        have.append(t)
        added.append((round(t, 2), kind, x['file']))
    if fin:
        ft, f = fin
        events = events + [(ft, {'file': f, 'db': _n(a.get('final_chord_db'), FINAL_DB), 'n': 'final', 'auto': 'final', 'onset': True})]
        added.append((round(ft, 2), 'final', f))
    return sorted(events, key=lambda e: e[0]), added


# ---------------- громкость (ITU BS.1770, как ebur128) ----------------
def _kweight(x):
    from scipy.signal import lfilter
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)


def momentary(x, hop=0.1):
    """Momentary LUFS (окно 400 мс) с шагом hop: → (времена конца окна, значения)."""
    y = _kweight(x)
    p = (y ** 2).sum(axis=1) if y.ndim == 2 else y ** 2
    c = np.concatenate([[0.0], np.cumsum(p)])
    w, h = int(0.4 * SR), int(hop * SR)
    ends = np.arange(w, len(p) + 1, h)
    ms = (c[ends] - c[ends - w]) / w
    return ends / SR, -0.691 + 10 * np.log10(np.maximum(ms, 1e-12))


def integrated(x):
    t, m = momentary(x, 0.1)
    m = m[m > -70]
    if not len(m):
        return -70.0
    g = -0.691 + 10 * np.log10(np.mean(10 ** ((m + 0.691) / 10))) - 10
    m = m[m > g]
    return float(-0.691 + 10 * np.log10(np.mean(10 ** ((m + 0.691) / 10)))) if len(m) else -70.0


_PEAK = {}


def file_peak_lufs(path, ffmpeg='ffmpeg'):
    """Пик momentary (400 мс) файла звука, LUFS; кеш. Короткий файл дополняется тишиной до 0,5 с."""
    p = str(path)
    if p not in _PEAK:
        r = subprocess.run([ffmpeg, '-v', 'error', '-i', p, '-ac', '2', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
        x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64).reshape(-1, 2) / 32768
        if len(x) < SR // 2:
            x = np.vstack([x, np.zeros((SR // 2 - len(x), 2))])
        _PEAK[p] = float(momentary(x, 0.02)[1].max()) if len(x) else -70.0
    return _PEAK[p]


MUSIC_REF = -14.0         # LUFS: music_db сцены — от дорожки этой громкости (обычная Eleven Music); тише/громче — выровнять
MUSIC_FIX_MAX = 8.0       # dB — не больше


def file_lufs(path, ffmpeg='ffmpeg'):
    """Интегральная громкость файла (BS.1770), LUFS; кеш."""
    p = 'I:' + str(path)
    if p not in _PEAK:
        r = subprocess.run([ffmpeg, '-v', 'error', '-i', str(path), '-ac', '2', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
        x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64).reshape(-1, 2) / 32768
        _PEAK[p] = integrated(x) if len(x) > SR else -70.0
    return _PEAK[p]


def music_fix_db(path, ffmpeg='ffmpeg'):
    """Поправка уровня музыки к MUSIC_REF: тихая дорожка (kond-bed-88 −20 LUFS) иначе тонет — подложки нет."""
    v = file_lufs(path, ffmpeg)
    return 0.0 if v <= -69 else max(-MUSIC_FIX_MAX, min(MUSIC_FIX_MAX, MUSIC_REF - v))


def sfx_gain_db(path, db, ffmpeg='ffmpeg'):
    """dB для volume= у звука события: пик файла → VOICE_REF + db + SFX_LIFT (не больше +SFX_GAIN_MAX)."""
    return min(SFX_GAIN_MAX, VOICE_REF + float(db) + SFX_LIFT - file_peak_lufs(path, ffmpeg))


def soft_file(path):
    """Резкий файл (кран, двери, цепь, стекло) → его мягкая копия content/sfx/soft/<имя>, если она есть; иначе сам файл."""
    p = Path(path)
    q = p.parent / 'soft' / p.name
    return q if p.parent.name != 'soft' and q.is_file() else p


# ---------------- огибающие ----------------
def _smooth(target, rate, attack, release):
    """Однополюсное сглаживание огибающей в dB: вниз за attack, вверх за release."""
    a_dn, a_up = math.exp(-1 / (attack * rate)), math.exp(-1 / (release * rate))
    out = np.empty_like(target)
    v = target[0]
    for i, x in enumerate(target):
        a = a_dn if x < v else a_up
        v = a * v + (1 - a) * x
        out[i] = v
    return out


def voice_activity(vo, rate=100):
    """Голос звучит (bool на шаг 1/rate): RMS 30 мс выше (медиана громких − 20 dB), паузы короче VOICE_GAP — заполнены."""
    m = vo.mean(axis=1) if vo.ndim == 2 else vo
    h = SR // rate
    n = len(m) // h
    if n == 0:
        return np.zeros(0, bool)
    fr = m[:n * h].reshape(n, h)
    db = 10 * np.log10(np.maximum((fr ** 2).mean(axis=1), 1e-12))
    loud = db[db > -60]
    if not len(loud):
        return np.zeros(n, bool)
    act = db > np.median(loud[loud > np.percentile(loud, 50)]) - 20
    gap = int(VOICE_GAP * rate)
    i = 0
    while i < n:                      # заполнить короткие паузы между словами
        if not act[i]:
            j = i
            while j < n and not act[j]:
                j += 1
            if 0 < i and j < n and j - i <= gap:
                act[i:j] = True
            i = j
        else:
            i += 1
    return act


def bed_envelope(act, duck_db=DUCK_DB, rate=100):
    """dB подложки на шаг: 0 в паузе, −duck_db под голосом (с упреждением DUCK_LEAD)."""
    lead = int(DUCK_LEAD * rate)
    a = act.copy()
    if lead:
        a[:-lead] |= act[lead:]
    return _smooth(np.where(a, -duck_db, 0.0), rate, DUCK_ATTACK, DUCK_RELEASE)


def sfx_dip(sfx, rate=100):
    """dB подложки на шаг: −SFX_DIP_DB там, где звучит звук события (упреждение 20 мс, возврат SFX_DIP_RELEASE)."""
    m = sfx.mean(axis=1) if sfx.ndim == 2 else sfx
    h = SR // rate
    n = len(m) // h
    if n == 0:
        return np.zeros(0)
    db = 10 * np.log10(np.maximum((m[:n * h].reshape(n, h) ** 2).mean(axis=1), 1e-12))
    on = db > -45
    on[:-2] |= on[2:]
    return _smooth(np.where(on, -SFX_DIP_DB, 0.0), rate, 0.01, SFX_DIP_RELEASE)


def phrase_gains(vo, act, rate=100):
    """Выравнивание фраз: каждая непрерывная часть голоса к медиане по RMS, ±PHRASE_MAX_DB → dB на шаг."""
    m = vo.mean(axis=1) if vo.ndim == 2 else vo
    h = SR // rate
    g = np.zeros(len(act))
    segs, i = [], 0
    while i < len(act):
        if act[i]:
            j = i
            while j < len(act) and act[j]:
                j += 1
            segs.append((i, j))
            i = j
        else:
            i += 1
    lv = [10 * np.log10(max(float((m[a * h:b * h] ** 2).mean()), 1e-12)) for a, b in segs]
    if not lv:
        return g
    med = float(np.median(lv))
    for (a, b), l in zip(segs, lv):
        g[a:b] = max(-PHRASE_MAX_DB, min(PHRASE_MAX_DB, med - l))
    for k in range(1, len(g)):        # между фразами держать прошлое значение — без ступеньки в тишине
        if not act[k]:
            g[k] = g[k - 1]
    return _smooth(g, rate, 0.03, 0.03)


def _up(env_db, n, rate=100):
    t = np.arange(len(env_db)) / rate
    return 10 ** (np.interp(np.arange(n) / SR, t, env_db) / 20)


# ---------------- сведение ----------------
def read_wav(p, n):
    import wave
    with wave.open(str(p)) as w:
        ch, sw = w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype={2: np.int16, 4: np.int32}[sw]).astype(np.float64) / (2 ** (8 * sw - 1))
    x = x.reshape(-1, ch)
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    out = np.zeros((n, 2))
    out[:min(n, len(x))] = x[:n]
    return out


def write_wav(p, x):
    import wave
    y = np.clip(x, -1, 1)
    with wave.open(str(p), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype('<i2').tobytes())


def cap_under_voice(sfx, voice_peak, under_db=SFX_UNDER_VOICE_DB):
    """Гейт «SFX не громче голоса на under_db»: пик стема событий выше пика голоса − under_db режется лимитером с упреждением
    (только пики; тихие звуки не трогаются)."""
    ceil_db = 20 * math.log10(max(voice_peak, 1e-9)) - under_db
    if float(np.abs(sfx).max()) <= 10 ** (ceil_db / 20):
        return sfx
    return limit(sfx, ceil_db, release=0.05)


def mix(bed, sfx, vo, target, duck_db=DUCK_DB, allow=(), floor=FLOOR_LUFS, log=None):
    """bed/sfx/vo — массивы (n, 2) одинаковой длины. Голос: выравнивание фраз; подложка: вниз под голосом, вверх в паузах,
    подъём в провалах до пола floor (в шкале итоговой громкости target). → (смесь, отчёт)."""
    n = len(vo)
    rate = 100
    has_vo = float(np.abs(vo).max()) > 1e-4
    act = voice_activity(vo, rate) if has_vo else np.zeros(n // (SR // rate), bool)
    if has_vo:
        vo = vo * _up(phrase_gains(vo, act, rate), n, rate)[:, None]
    env = bed_envelope(act, duck_db, rate) if has_vo else np.zeros(len(act))
    boost = np.zeros(len(env))
    rep = {'voice_share': round(float(act.mean()) if len(act) else 0.0, 3), 'boost_max_db': 0.0, 'floor_low': []}
    has_bed = float(np.abs(bed).max()) > 1e-5
    env = env + sfx_dip(sfx, rate)
    vp = float(np.abs(vo).max())
    sp = float(np.abs(sfx).max())
    rep['sfx_peak_before_db'] = round(20 * math.log10(max(sp, 1e-9) / max(vp, 1e-9)), 1) if has_vo and sp > 1e-6 else None
    if has_vo and sp > 1e-6:
        sfx = cap_under_voice(sfx, vp)
        rep['sfx_peak_vs_voice_db'] = round(20 * math.log10(max(float(np.abs(sfx).max()), 1e-9) / max(vp, 1e-9)), 1)
    for _ in range(8):
        x = bed * _up(env + boost, n, rate)[:, None] + sfx + vo
        gain = target - integrated(x)
        t, m = momentary(x, 1 / rate)
        mf = m + gain
        low = [(tt, v) for tt, v in zip(t, mf) if v < floor + FLOOR_MARGIN and not any(a <= tt <= b for a, b in allow)]
        rep['floor_low'] = [(round(float(tt), 2), round(float(v), 1)) for tt, v in low[:40]]
        if not low or not has_bed:
            break
        need = np.zeros(len(boost))
        for tt, v in low:                              # окно 400 мс, кончающееся в tt → поднять этот кусок подложки
            a, b = int((tt - 0.4) * rate), int(tt * rate) + 1
            need[max(0, a):min(len(need), b)] = np.maximum(need[max(0, a):min(len(need), b)], floor + FLOOR_MARGIN + 0.5 - v)
        soft = _smooth(_smooth(need[::-1], rate, 0.25, 0.05)[::-1], rate, 0.25, 0.05)   # подъём заранее и мягко
        boost = np.minimum(FLOOR_BOOST_MAX, boost + np.maximum(need, soft))
    rep['boost_max_db'] = round(float(boost.max()) if len(boost) else 0.0, 1)
    x = bed * _up(env + boost, n, rate)[:, None] + sfx + vo
    x = normalize_limit(x, target)
    rep['out_lufs'] = round(integrated(x), 2)
    t, m = momentary(x, 1 / rate)
    mf = m + target - integrated(x)
    rep['floor_low'] = [(round(float(tt), 2), round(float(v), 1)) for tt, v in zip(t, mf)
                        if v < floor and not any(a <= tt <= b for a, b in allow)][:40]
    if log:
        log(f'[звук] голос {rep["voice_share"]:.0%} времени · подложка −{duck_db:g} dB под голосом, подъём в провалах до +{rep["boost_max_db"]:g} dB'
            + (f' · ниже пола {floor:g} LUFS осталось {len(rep["floor_low"])} точек (с {rep["floor_low"][0][0]} с)' if rep['floor_low'] else ' · пол −23 LUFS держится'))
    return x, rep


CEIL_DB = -3.0            # потолок пика сэмпла после лимитера (до true-peak −2,2 у loudnorm — запас 0,8 dB)


def limit(x, ceil_db=CEIL_DB, block=48, look=3, release=0.08):
    """Пиковый лимитер с упреждением: блоки по 1 мс, снижение — заранее на look блоков, возврат — за release с."""
    ceil = 10 ** (ceil_db / 20)
    pk = np.abs(x).max(axis=1)
    nb = int(math.ceil(len(pk) / block))
    pb = np.zeros(nb * block)
    pb[:len(pk)] = pk
    need = np.minimum(1.0, ceil / np.maximum(pb.reshape(nb, block).max(axis=1), 1e-9))
    from scipy.ndimage import minimum_filter1d
    need = minimum_filter1d(need, size=2 * look + 1)                  # упреждение: снижение начинается раньше пика
    a = math.exp(-1 / (release * SR / block))
    g = np.empty(nb)
    v = 1.0
    for i, w in enumerate(need):
        v = w if w < v else a * v + (1 - a) * w
        g[i] = v
    gs = np.interp(np.arange(len(pk)), np.arange(nb) * block + block / 2, g)
    return x * gs[:, None]


def normalize_limit(x, target, ceil_db=CEIL_DB):
    """Смесь к целевой громкости (LUFS) с потолком пика: усиление → лимитер → добор, 3 прохода (лимитер съедает часть громкости)."""
    y = x
    for _ in range(3):
        y = limit(y * 10 ** ((target - integrated(y)) / 20), ceil_db)
        if abs(integrated(y) - target) < 0.15:
            break
    return y


def run(cmd):
    subprocess.run(cmd, check=True)
