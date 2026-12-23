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


# ======================================================================================================================
# РЕЦЕПТ «голос и тишина» (23.12, крючок 3 «Крепости», отзыв Нарека «ещё бы звуков появлений… но чтобы голосу не мешало;
# трюк — как будто тишина, и голос и звук работают друг с другом»). Озвучка готового ролика по файлу-рецепту, картинка
# не рендерится: дорожка меняется с -c:v copy. Так озвучивается любой ролик: события и звуки — в рецепте, правила — здесь.
#   python3 tools/sound_system.py recipe content/remotion/karta/hook/hook3-sound.json
# Правила: 1) постоянного гула нет — между событиями настоящая тишина; 2) звуки в паузах голоса и на краях слов,
# под словом звук уступает голосу ТОЛЬКО в полосе речи 1–4 кГц и только на время слова (sidechain по самому голосу);
# 3) перед ударом — короткая почти полная тишина (hush_before), перед главным событием — самая длинная тишина;
# 4) громкость события — от голоса (db к голосу), а не от файла; 5) без компрессии всей смеси: усиление + лимитер,
# поэтому громкость живая, а не сплющенная loudnorm. LRA только меряется и пишется в отчёт, порога нет: голос ровный
# (порог LRA ≥ 5 снят 23.12 — ошибка советника; ровный голос окном 3 с даёт LRA ≈ 1).
# Рецепт (JSON): name, video, out, dur, voice {file, keep [[от, до]…], gaps [[t, с]…], peak_db}, params {ключи RECIPE}, events [{t, what,
# sound, hush_before?, layers [{file, sync, from, len, db, rate, lp, hp, fade_in, fade_out}]}]; t — секунда события
# (удар/касание), sync — где удар внутри куска файла (кусок ставится на t − sync).
RECIPE = {
    'target_lufs': -14.0,     # итоговая громкость (docs/VIDEO.md)
    'tp_max': -1.0,           # dBTP после AAC — не выше
    'ceil_db': -2.2,          # потолок пика сэмпла лимитера (запас на AAC)
    'band': (1000.0, 4000.0), # полоса речи, где звук уступает голосу
    'under_db': 12.0,         # под словом звук в полосе ниже голоса на столько (окно проверки 10–14)
    'under_win': (10.0, 14.0),
    'under_up_max': 4.0,      # dB — тихий в полосе звук под словом можно чуть поднять (не больше)
    'duck_attack': 0.012, 'duck_release': 0.07,   # с — уступает быстро, возвращается мягко (только на время слова)
    'word_gap': 0.06,         # с — тишина короче этого внутри голоса — ещё слово
    'voice_floor_db': 30.0,   # голос «звучит», где RMS 20 мс выше (громкие − 30 dB)
    'hush_ramp': 0.025,       # с — вход/выход тишины (без щелчка)
    'pause_over_db': 20.0,    # звук в паузе громче тишины вокруг не меньше чем на столько
    'lufs_tol': 1.0,
    'ref_dbfs': -20.0,        # рецепт без голоса: db звука — к этому уровню вместо голоса
}


def _ffbin():
    b = ROOT / '_bin' / 'ffmpeg'
    return str(b) if b.is_file() else 'ffmpeg'


def _decode(path, af='', ffmpeg=None):
    cmd = [ffmpeg or _ffbin(), '-v', 'error', '-i', str(path)]
    if af:
        cmd += ['-af', af]
    cmd += ['-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    r = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).astype(np.float64).reshape(-1, 2)


def _place(dst, x, start):
    a = int(round(start * SR))
    if a < 0:
        x, a = x[-a:], 0
    b = min(len(dst), a + len(x))
    if b > a:
        dst[a:b] += x[:b - a]


def frame_db(x, win=0.05, hop=0.01):
    """RMS dBFS окнами win с шагом hop (моно-сумма): → (время начала окна, dB)."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    c = np.concatenate([[0.0], np.cumsum(m ** 2)])
    w, h = int(win * SR), int(hop * SR)
    st = np.arange(0, max(1, len(m) - w + 1), h)
    e = (c[np.minimum(st + w, len(m))] - c[st]) / w
    return st / SR, 10 * np.log10(np.maximum(e, 1e-14))


def band_split(x, lo, hi):
    """(полоса lo–hi, остальное): фильтр без сдвига фазы, остальное = x − полоса, сумма точно равна x."""
    from scipy.signal import butter, sosfiltfilt
    sos = butter(4, [lo, hi], btype='bandpass', fs=SR, output='sos')
    mid = sosfiltfilt(sos, x, axis=0)
    return mid, x - mid


def recipe_voice(V, n):
    """Голос: куски keep исходника подряд (стык 15 мс), пик к peak_db."""
    x = _decode(ROOT / V['file'])
    parts = []
    for a, b in V.get('keep') or [[0, len(x) / SR]]:
        p = x[int(a * SR):int(b * SR)].copy()
        f = min(len(p) // 2, int(0.015 * SR))
        if f:
            r = np.linspace(0, 1, f)[:, None]
            p[:f] *= r
            p[-f:] *= r[::-1]
        parts.append(p)
    y = np.vstack(parts)
    # gaps [[t, с]…] — тишина, вставленная в голос в секунду t (время уже собранного голоса); стык мягкий 15 мс
    for t, d in sorted(V.get('gaps') or [], reverse=True):
        i = int(float(t) * SR)
        if 0 < i < len(y):
            f = min(int(0.015 * SR), i, len(y) - i)
            y = y.copy()
            y[i - f:i] *= np.linspace(1, 0, f)[:, None]
            y[i:i + f] *= np.linspace(0, 1, f)[:, None]
            y = np.vstack([y[:i], np.zeros((int(round(float(d) * SR)), y.shape[1])), y[i:]])
    vo = np.zeros((n, 2))
    y = y[:n]
    vo[:len(y)] = y
    pk = float(np.abs(vo).max()) or 1.0
    vo = vo * 10 ** (_n(V.get('peak_db'), -3.0) / 20) / pk
    # дуга громкости голоса по фразам: [[от, до, dB]…], границы — в паузах, переход ramp с (LRA: окно 3 с, ровный голос = LRA ≈ 1)
    gl = V.get('gain') or []
    if gl:
        rate = 1000
        g = np.zeros(n * rate // SR + 1)
        for a, b, d in gl:
            g[int(a * rate):int(b * rate)] = float(d)
        w = max(1, int(_n(V.get('gain_ramp'), 0.08) * rate))
        g = np.convolve(np.pad(g, (w, w), mode='edge'), np.ones(w) / w, mode='same')[w:-w]
        vo = vo * (10 ** (np.interp(np.arange(n) / SR, np.arange(len(g)) / rate, g) / 20))[:, None]
    return vo


def recipe_layer(L):
    """Кусок файла звука: from/len, высота rate, срезы lp/hp, вход/выход. → массив (n, 2) без выравнивания громкости."""
    f = str(L['file'])
    p = ROOT / (f if f.endswith(('.mp3', '.wav')) else f'{SFX}{f}.mp3')
    af = [f'aresample={SR}']                              # сначала к 48 кГц: rate — от неё (у stamp_1 исходник 22 кГц)
    if L.get('rate'):
        af.append(f'asetrate={int(round(SR * float(L["rate"])))},aresample={SR}')
    if L.get('lp'):
        af.append(f'lowpass=f={L["lp"]},lowpass=f={L["lp"]}')
    if L.get('hp'):
        af.append(f'highpass=f={L["hp"]}')
    x = _decode(p, ','.join(af))
    a = int(_n(L.get('from')) * SR)
    x = x[a:a + int(_n(L.get('len'), 99) * SR)].copy()
    fi, fo = int(_n(L.get('fade_in'), 0.004) * SR), int(_n(L.get('fade_out'), 0.06) * SR)
    if fi and len(x) > fi:
        x[:fi] *= np.linspace(0, 1, fi)[:, None]
    if fo and len(x) > fo:
        x[-fo:] *= (np.cos(np.linspace(0, math.pi, fo)) * 0.5 + 0.5)[:, None]
    return x, p


def voice_words(vo, P, rate=100):
    """bool на шаг 1/rate: звучит слово (RMS 20 мс выше громких − voice_floor_db); щели < word_gap — слово."""
    t, d = frame_db(vo, 0.02, 1 / rate)
    loud = d[d > -70]
    if not len(loud):
        return np.zeros(len(d), bool)
    act = d > np.percentile(loud, 90) - P['voice_floor_db']
    gap = int(P['word_gap'] * rate)
    i = 0
    while i < len(act):
        if not act[i]:
            j = i
            while j < len(act) and not act[j]:
                j += 1
            if 0 < i and j < len(act) and j - i <= gap:
                act[i:j] = True
            i = j
        else:
            i += 1
    return act


def band_duck(sfx, vo, act, P, rate=100):
    """Под словом полоса речи звуков (band, мягкие края ±20 %) → голос в полосе − under_db; только где звучит слово (act).
    Динамический эквалайзер по STFT (окно 1024, шаг 256 ≈ 5 мс): остальные частоты и паузы не трогаются.
    (Полосовой фильтр «полоса + остальное» не годится: на краях полосы остаток несёт до −6 dB полосы, и удар проходил мимо.)"""
    from scipy.signal import stft, istft
    lo, hi = P['band']
    nper, hop = 1024, 256
    f, tt, Z = stft(sfx.T, fs=SR, nperseg=nper, noverlap=nper - hop, boundary='even', padded=True)
    _, _, V = stft(vo.T, fs=SR, nperseg=nper, noverlap=nper - hop, boundary='even', padded=True)
    w = np.clip(np.minimum((f - lo * 0.8) / (lo * 0.2), (hi * 1.2 - f) / (hi * 0.2)), 0, 1)   # вес полосы по частоте
    inb = (f >= lo) & (f <= hi)
    pw = lambda M: 10 * np.log10(np.maximum((np.abs(M[:, inb, :]) ** 2).sum(axis=(0, 1)), 1e-20))
    sd, vd = pw(Z), pw(V)
    fr = len(tt) / max(tt[-1], 1e-9)                      # кадров в секунду
    a = np.interp(tt, np.arange(len(act)) / rate, act.astype(float)) > 0.5
    on = a & (sd > sd.max() - 90)
    tgt = np.zeros(len(tt))
    tgt[on] = np.clip(vd[on] - P['under_db'] - sd[on], -40.0, P['under_up_max'])
    lead = max(1, int(0.02 * fr))                         # упреждение 20 мс: согласная не успевает утонуть
    tl = tgt.copy()
    for k in range(1, lead + 1):
        tl[:-k] = np.minimum(tl[:-k], tgt[k:])
    env = _smooth(np.minimum(tl, 0), fr, P['duck_attack'], P['duck_release']) + _smooth(np.maximum(tl, 0), fr, 0.03, 0.05)
    G = 1 + w[:, None] * (10 ** (env[None, :] / 20) - 1)
    _, y = istft(Z * G[None, :, :], fs=SR, nperseg=nper, noverlap=nper - hop, boundary=True)
    out = np.zeros_like(sfx)
    m = min(len(sfx), y.shape[1])
    out[:m] = y[:, :m].T
    return out


def recipe_mix(R, log=print):
    """Сведение по рецепту → (смесь, голос, звуки, слово по шагам, события, параметры). Голос: только пик и дуга фраз."""
    P = dict(RECIPE, **(R.get('params') or {}))
    dur = float(R['dur'])
    n = int(round(dur * SR))
    rate = 100
    V = R.get('voice') or {}
    vo = recipe_voice(V, n) if V.get('file') else np.zeros((n, 2))   # без голоса (демо): db — к опорному уровню ref_dbfs
    act = voice_words(vo, P, rate)
    _, vdb = frame_db(vo, 0.05, 1 / rate)
    vref = float(np.percentile(vdb[:len(act)][act[:len(vdb)]], 90)) if act.any() else float(P['ref_dbfs'])
    bufs, cuts = [], []                                  # слои (начало, звук) и окна тишины [от, до)
    rows = []
    for ev in R['events']:
        t = float(ev['t'])
        lay = []
        for L in ev['layers']:
            x, p = recipe_layer(L)
            _, d = frame_db(x, 0.05, 0.01)
            g = vref + float(L['db']) - float(d.max())    # db — пик 50 мс звука к голосу (90-й процентиль)
            st = t - _n(L.get('sync'))
            buf = np.zeros((n, 2))
            _place(buf, x * 10 ** (g / 20), st)
            bufs.append((st, buf))
            lay.append({'file': str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p), 'start': round(st, 3), 'end': round(st + len(x) / SR, 3), 'gain_db': round(g, 1),
                        'rate': L.get('rate'), 'from': L.get('from'), 'len': round(len(x) / SR, 3)})
        hb = _n(ev.get('hush_before'))
        if hb:
            a = min(l['start'] for l in lay)
            cuts.append((a - hb, a - 0.004))
        rows.append({'t': t, 'what': ev.get('what', ''), 'sound': ev.get('sound', ''), 'layers': lay, 'hush_before': hb or None})
    cuts += [(float(a), float(b)) for a, b in (R.get('hush') or [])]   # отдельные окна тишины (перед главным событием)
    # тишина: хвосты звуков, начатых раньше окна, обрываются в его начале НАСОВСЕМ (мягко, hush_ramp); начатые внутри — молчат
    # до конца окна; начатые после — не трогаются
    r = max(1, int(P['hush_ramp'] * SR))
    sfx = np.zeros((n, 2))
    for st, buf in bufs:
        for a, b in cuts:
            ia, ib = max(0, int(a * SR)), min(n, int(b * SR))
            if st < a:
                k0 = max(0, ia - r)
                buf[k0:ia] *= np.linspace(1, 0, ia - k0)[:, None]
                buf[ia:] = 0
            elif st < b:
                buf[ia:ib] = 0
        sfx += buf
    sfx = band_duck(sfx, vo, act, P, rate)
    x = vo + sfx
    return x, vo, sfx, act, rows, P


def recipe_checks(x, vo, sfx, act, rows, P, rate=100):
    """Числа: каждое событие — в паузе (над тишиной вокруг, dB) или под словом (звук к голосу в полосе 1–4 кГц, dB);
    тишины (> 0,12 с, ниже −60 dBFS) и самая длинная. Уровни — в шкале итоговой смеси x."""
    lo, hi = P['band']
    smid, _ = band_split(sfx, lo, hi)
    vmid, _ = band_split(vo, lo, hi)
    tt, xd = frame_db(x, 0.05, 0.01)
    _, sdd = frame_db(sfx, 0.05, 0.01)
    out = []
    for r in rows:
        a = min(l['start'] for l in r['layers'])
        b = max(l['end'] for l in r['layers'])
        t = r['t']
        k = int(round(t * rate))
        in_word = bool(act[min(max(k, 0), len(act) - 1)])
        sel = (tt >= max(a, t - 0.05)) & (tt <= min(b, t + 0.3))
        lvl = float(sdd[sel].max()) if sel.any() else -99.0
        row = {'t': round(t, 2), 'what': r['what'], 'sound': r['sound'], 'files': [Path(l['file']).stem + (f' ×{l["rate"]}' if l.get('rate') else '') for l in r['layers']],
               'level_dbfs': round(lvl, 1), 'where': 'слово' if in_word else 'пауза'}
        if in_word:
            i0, i1 = int(max(a, 0) * SR), int(min(b, len(x) / SR) * SR)
            full = np.zeros(len(x), bool)
            rep_ = np.repeat(act, SR // rate)[:len(x)]
            full[:len(rep_)] = rep_
            # только там, где слово в полосе звучит в полную силу (не хвост слова): голос в полосе выше своего P90 − 20 dB
            _, vb = frame_db(vmid, 0.02, 1 / rate)
            loud = vb > np.percentile(vb[vb > -70], 90) - 20 if (vb > -70).any() else np.zeros(len(vb), bool)
            lf = np.zeros(len(x), bool)
            rl = np.repeat(loud, SR // rate)[:len(x)]
            lf[:len(rl)] = rl
            full &= lf
            _, sb = frame_db(smid, 0.02, 1 / rate)                # и сам звук в полосе звучит (не его тишина/хвост)
            sl = np.zeros(len(x), bool)
            seg = sb[int(a * rate):int(b * rate) + 1]
            if len(seg):
                rs = np.repeat(sb > float(seg.max()) - 20, SR // rate)[:len(x)]
                sl[:len(rs)] = rs
            full &= sl
            wm = full[i0:i1]
            s2, v2 = smid[i0:i1][wm], vmid[i0:i1][wm]
            if len(s2) and float((v2 ** 2).sum()) > 0:
                row['band_vs_voice_db'] = round(10 * math.log10(max(float((s2 ** 2).sum()), 1e-14) / float((v2 ** 2).sum())), 1)
                sh = float((s2 ** 2).sum()) / max(float((sfx[i0:i1][wm] ** 2).sum()), 1e-14)
                row['band_share'] = round(sh, 3)
        win = (tt >= t - 0.6) & (tt <= t + 0.8)
        fl = float(xd[win].min()) if win.any() else -99.0
        row['floor_dbfs'] = round(max(fl, -90.0), 1)
        row['over_floor_db'] = round(lvl - max(fl, -90.0), 1)
        out.append(row)
    # тишины смеси: подряд окна ниже −60 dBFS
    q = xd < -60
    sil, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            s0, s1 = tt[i], tt[j - 1] + 0.05
            if s1 - s0 >= 0.12:
                sil.append((round(float(s0), 2), round(float(s1), 2)))
            i = j
        else:
            i += 1
    return out, sil


def ebur(path):
    """ffmpeg ebur128 по готовому файлу → (I LUFS, LRA LU, true peak dBTP)."""
    r = subprocess.run([_ffbin(), '-hide_banner', '-nostats', '-i', str(path), '-map', '0:a', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind('Summary'):]
    f = lambda pat: float(re.search(pat, s).group(1))
    return f(r'I:\s+(-?[\d.]+) LUFS'), f(r'LRA:\s+(-?[\d.]+) LU'), f(r'Peak:\s+(-?[\d.]+) dBFS')


def recipe_run(path, log=print):
    """Рецепт → mp4 (картинка -c:v copy) + <out>-events.json (события, звуки, секунды, уровни, проверки). Код выхода 0/1."""
    import tempfile
    R = json.loads(Path(path).read_text(encoding='utf-8'))
    x, vo, sfx, act, rows, P = recipe_mix(R, log)
    ceil = P['ceil_db']
    vid, out = ROOT / R['video'], ROOT / R['out']
    if vid.resolve() == out.resolve():
        raise SystemExit('out = video: исходник не перезаписывается')
    with tempfile.TemporaryDirectory(prefix='chka-recipe-') as td:
        for _ in range(4):
            g0 = 10 ** ((P['target_lufs'] - integrated(x)) / 20)
            y = normalize_limit(x, P['target_lufs'], ceil)
            wav = Path(td) / 'mix.wav'
            write_wav(wav, y)
            run([_ffbin(), '-v', 'error', '-y', '-i', str(vid), '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                 '-c:a', 'aac', '-b:a', '256k', '-ar', str(SR), '-movflags', '+faststart', str(out)])
            I, LRA, TP = ebur(out)
            if TP <= P['tp_max']:
                break
            ceil -= TP - P['tp_max'] + 0.2
    # стемы в шкале смеси (лимитер почти не работает: потолок выше пиков после усиления) — для проверок
    ev, sil = recipe_checks(y, vo * g0, sfx * g0, act, rows, P)
    lw, hw = P['under_win']
    bad = []
    for e in ev:
        if e['where'] == 'пауза' and e['over_floor_db'] < P['pause_over_db']:
            bad.append(f'{e["t"]} с {e["what"]}: над тишиной {e["over_floor_db"]} < {P["pause_over_db"]} dB')
        # под словом: громче (голос − lw) — мешает словам, красное всегда; тише (голос − hw) — красное, если у звука в полосе
        # есть что слышать (доля ≥ 5 %); удары и картон почти без 1–4 кГц слышны низом — их «тише» не красное
        bv = e.get('band_vs_voice_db')
        if e['where'] == 'слово' and bv is not None and (bv > -lw or (bv < -hw and e.get('band_share', 0) >= 0.05)):
            bad.append(f'{e["t"]} с {e["what"]}: в полосе 1–4 кГц {bv} dB к голосу (нужно −{hw:g}…−{lw:g})')
    if abs(I - P['target_lufs']) > P['lufs_tol']:
        bad.append(f'громкость {I} LUFS (нужно {P["target_lufs"]} ±{P["lufs_tol"]})')
    if TP > P['tp_max']:
        bad.append(f'пик {TP} dBTP > {P["tp_max"]}')
    longest = max(sil, key=lambda s: s[1] - s[0]) if sil else None
    rep = {'recipe': str(Path(path)), 'out': R['out'], 'lufs': I, 'lra': LRA, 'true_peak': TP, 'events': ev, 'silences': sil,
           'longest_silence': longest, 'sounds': sum(len(r['layers']) for r in rows), 'layers': rows, 'red': bad, 'params': {k: v for k, v in P.items()}}
    (ROOT / R['out']).with_name(Path(R['out']).stem + '-events.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    log(f'{R["out"]}: {I} LUFS · LRA {LRA} · пик {TP} dBTP · событий {len(ev)}, файлов звука {rep["sounds"]} · самая длинная тишина {longest}')
    for e in ev:
        m = f'над тишиной {e["over_floor_db"]:+.1f}' if e['where'] == 'пауза' else (f'полоса 1–4 кГц {e.get("band_vs_voice_db", "—")} к голосу (доля {e.get("band_share", 0):.2f})')
        log(f'  {e["t"]:5.2f} {e["what"]:<28} {"+".join(e["files"]):<40} {e["level_dbfs"]:6.1f} dBFS  {e["where"]:<6} {m}')
    log('тишины: ' + ', '.join(f'{a}–{b}' for a, b in sil))
    log('КРАСНОЕ: ' + '; '.join(bad) if bad else 'всё зелёное')
    return 1 if bad else 0


if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == 'recipe':
        raise SystemExit(recipe_run(sys.argv[2]))
    print('python3 tools/sound_system.py recipe <рецепт.json>')
    raise SystemExit(2)
