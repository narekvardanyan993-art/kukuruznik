#!/usr/bin/env python3
"""Гейты шаблона «вид A + C» (tools/look_ac.py; docs/STUDIO.md §15–§19). Читают <mp4>.elements.json (рамки элементов на каждом кадре,
замеры по реальным пикселям) и сам mp4. Пустой список ошибок — зелёный.

  python3 tools/law_ac.py <mp4>            — все гейты (манифест рядом: <mp4>.elements.json)

С56 безопасное окно (дополнение 8, 17.12 22:22): текст, плашки, иконки, стрелки, девиз, chka.am — на ВСЕХ кадрах внутри
     x 130–950 (ниже y 960 — до 890), y 290–1250; главный снимок, печать, письмо — после посадки там же.
С57 виды (дополнение 5): один вид не идёт подряд; карточка — не больше 2 планов и только в начале (планы 1–2).
С58 один текст за раз (крючок / субтитры / девиз с chka.am — один блок).
С59 запас плашки: каждый пиксель буквы на плашке — внутри плашки с запасом ≥ 10 px, на всех кадрах (дополнение 6в).
С60 контраст к реальным пикселям под элементом: текст ≥ 7:1, иконка ≥ 4,5:1 (дополнение 1, 16:11).
С61 значки и стрелки: толщина линии ≥ 14 px; стрелка упирается в предмет (остриё в рамке цели ± 12 px).
С62 финал: девиз ≥ 7:1 и полностью виден ≥ 1,5 с (дополнение 4).
С63 первый кадр каждого плана не пустой (дополнение 4; мерка С41 по mp4).
С64 плашка по центру карточки: в виде «карточка» центр текста по x = центр карточки ± 15 px.
С65 дёрганье: на стоячей карточке скачок между соседними кадрами ≤ 0,3 px (фазовая корреляция по mp4, дополнение 6б).
С66 звук движения: движение кадра ≥ 2 дольше 0,3 с без звука — красный; каждый звук события — пик голоса −9…−18 dB (дополнение 6г, С43).
С67 частота кадров ≥ 60 (дополнение 6а).
С70 окно смысла (Нарек 18.12): у сцен frame=win главный объект плана (subject фото / главная карточка, схема, печать) и весь
     текст, иконки, стрелки, обводы, девиз — внутри x 120–880, y 300–1240 (кнопки справа, шапка сверху, подпись снизу).
С71 «Галерея 3D» (задание 18.12): у каждого появления и ухода элемента — звук; один звук подряд не идёт; громкость −18…−12 dB.
С69 плашка вместе со словом (советник 18.12): плашка без читаемого текста дольше 1 кадра — красный (пустые полоски v6-test).
Окно карточки (советник 18.12): карточка с фото после посадки — x 105–975, y 290–1380; текст, иконки, девиз — строго в SAFE.
Контраст крупного текста (≥ 80 px): 4,5:1 (ключ #C8412B под белым); мельче — 7:1.
"""
import json, math, subprocess, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
FFMPEG = str(ROOT / '_bin/ffmpeg') if (ROOT / '_bin/ffmpeg').exists() else 'ffmpeg'
FFPROBE = str(ROOT / '_bin/ffprobe') if (ROOT / '_bin/ffprobe').exists() else 'ffprobe'

SAFE = dict(x0=130, x1=950, y0=290, y1=1250, right_below_y=960, right_x1=890)
CARD_WIN = dict(x0=105, x1=975, y0=290, y1=1380, right_below_y=99999, right_x1=975)   # карточка с фото (советник 18.12)
STRICT = ('hook', 'subs', 'motto', 'site', 'icon', 'arrow', 'ring')        # всегда в окне, на всех кадрах
SETTLED = ('card', 'letter', 'stamp')                               # главный снимок, письмо, печать — после посадки
TEXT_KINDS = ('hook', 'subs', 'motto', 'site')
PLATE_MARGIN_MIN = 10.0
CONTRAST_TEXT, CONTRAST_ICON = 7.0, 4.5
LARGE_TEXT_PX, CONTRAST_LARGE = 80, 4.5
EMPTY_PLATE_FRAMES = 1
STROKE_MIN = 14.0
TIP_TOL = 12.0
MOTTO_MIN_S = 1.5
CENTER_TOL = 15.0
JITTER_MAX = 0.3
MOTION_MIN, MOTION_SILENT_S = 2.0, 0.3
SFX_REL = (-18.0, -9.0)
FPS_MIN = 60
CARD_PLANS_MAX = 2
DRIFT_PX = 6.0                       # С65: медленный дрейф рамки стоячей карточки за окно замера («дыхание» камеры)
G3D_SFX_REL = (-18.0, -12.0)         # С71: громкость звуков «Галереи 3D» (задание 18.12, STUDIO §23)
ANIM_KINDS = ('card', 'icon', 'ring', 'stamp', 'letter', 'label', 'arrow')


def in_safe(box, safe=SAFE):
    x0, y0, x1, y1 = box
    if x0 < safe['x0'] or x1 > safe['x1'] or y0 < safe['y0'] or y1 > safe['y1']:
        return False
    if y1 > safe['right_below_y'] and x1 > safe['right_x1']:
        return False
    return True


def _first(errs, key, msg):
    if key not in errs:
        errs[key] = msg


def law_safe_window(man):
    errs = {}
    for f in man['frames']:
        for e in f['el']:
            if e.get('alpha', 1) < 0.05:
                continue
            k = e['kind']
            check = k in STRICT or (k in SETTLED and e.get('important') and not e.get('moving'))
            if k == 'card' and not e.get('important'):
                check = False
            win = CARD_WIN if k == 'card' else SAFE
            if check and not in_safe(e['box'], win):
                b = [round(v) for v in e['box']]
                _first(errs, (k, e.get('id')), f'С56 безопасное окно: {k}{" " + e["id"] if e.get("id") else ""} на {f["t"]:.2f} с — рамка {b} '
                       f'выходит из окна x {win["x0"]}–{win["x1"]}' + (f' (ниже y {win["right_below_y"]} — до {win["right_x1"]})' if win is SAFE else '')
                       + f', y {win["y0"]}–{win["y1"]}: площадка срежет бока / закроет кнопками')
    return list(errs.values())


def law_mean_window(man):
    """С70 окно смысла (Нарек 18.12: справа кнопки, сверху кнопки, снизу подпись): у сцен frame=win (манифест несёт 'mean')
    главный объект плана — предмет фото во весь экран (subject), карточка вида «карточка» (всегда), главная карточка коллажа,
    схема, печать, письмо (после посадки), а также текст, иконки, стрелки, обводы, девиз — внутри x 120–880, y 300–1240."""
    mw = man.get('mean')
    if not mw:
        return []
    errs = {}
    for f in man['frames']:
        for e in f['el']:
            if e.get('alpha', 1) < 0.05:
                continue
            k = e['kind']
            check = k == 'subject' or k in STRICT or e.get('id') == 'hook-card' \
                or (k in SETTLED and e.get('important') and not e.get('moving'))
            if not check:
                continue
            x0, y0, x1, y1 = e['box']
            if x0 < mw['x0'] - 0.5 or x1 > mw['x1'] + 0.5 or y0 < mw['y0'] - 0.5 or y1 > mw['y1'] + 0.5:
                b = [round(v) for v in e['box']]
                name = k + (' ' + e['id'] if e.get('id') else '')
                _first(errs, ('mean', k, e.get('id')), f'С70 окно смысла: {name} на {f["t"]:.2f} с — рамка {b} выходит из '
                       f'x {mw["x0"]}–{mw["x1"]}, y {mw["y0"]}–{mw["y1"]}: под кнопками площадки / шапкой / подписью')
    return list(errs.values())


def law_views(man):
    v = [p['view'] for p in man['plans']]
    err = []
    for i in range(1, len(v)):
        if v[i] == v[i - 1]:
            err.append(f'С57 виды: планы {i} и {i + 1} — оба «{v[i]}»; чередовать «во весь экран» / «коллаж» / карточку')
    cards = [i for i, x in enumerate(v) if x == 'card']
    if len(cards) > CARD_PLANS_MAX:
        err.append(f'С57 виды: карточка в {len(cards)} планах — не больше {CARD_PLANS_MAX}')
    if any(i > 1 for i in cards):
        err.append('С57 виды: карточка только в начале (планы 1–2), а она в плане ' + ', '.join(str(i + 1) for i in cards if i > 1))
    return err


def law_one_text(man):
    errs = {}
    for f in man['frames']:
        groups = {('final' if e['kind'] in ('motto', 'site') else e['kind']) for e in f['el'] if e['kind'] in TEXT_KINDS and e.get('alpha', 1) >= 0.05}
        if len(groups) > 1:
            _first(errs, tuple(sorted(groups)), f'С58 один текст за раз: на {f["t"]:.2f} с вместе {" + ".join(sorted(groups))}')
    return list(errs.values())


def law_plate_margin(man):
    worst = None
    for f in man['frames']:
        for e in f['el']:
            m = e.get('plate_margin')
            if m is not None and (worst is None or m < worst[0]):
                worst = (m, f['t'], e['kind'])
    if worst and worst[0] < PLATE_MARGIN_MIN:
        return [f'С59 плашка: буквы {worst[2]} на {worst[1]:.2f} с ближе {worst[0]:g} px к краю плашки — нужно ≥ {PLATE_MARGIN_MIN:g} px со всех сторон']
    return []


def law_contrast_px(man):
    err, seen = [], {}
    for f in man['frames']:
        for e in f['el']:
            c = e.get('contrast')
            if c is None:
                continue
            k = e['kind']
            need = CONTRAST_ICON if k == 'icon' else (CONTRAST_LARGE if (e.get('size') or 0) >= LARGE_TEXT_PX else CONTRAST_TEXT)
            seen[k] = min(seen.get(k, 99), c)
            if c < need and (k, 'low') not in seen:
                seen[(k, 'low')] = 1
                err.append(f'С60 контраст: {k} на {f["t"]:.2f} с — {c:g}:1 к пикселям под ним, нужно ≥ {need:g}:1')
    for k in ('subs', 'icon'):
        has = any(e['kind'] == k for f in man['frames'] for e in f['el'])
        if has and k not in seen:
            err.append(f'С60 контраст: у {k} нет ни одного замера — гейт не может сказать «читается»')
    return err


def law_marks(man):
    errs = {}
    for f in man['frames']:
        for e in f['el']:
            if e['kind'] in ('icon', 'arrow', 'ring'):
                if e.get('stroke') is not None and e['stroke'] < STROKE_MIN:
                    _first(errs, (e['kind'], 'stroke'), f'С61 {e["kind"]}: толщина линии {e["stroke"]:g} px — нужно ≥ {STROKE_MIN:g} px (тонкое «Перо» не видно)')
            if e['kind'] == 'arrow' and e.get('tip'):
                x, y = e['tip']
                x0, y0, x1, y1 = e['target']
                if not (x0 - TIP_TOL <= x <= x1 + TIP_TOL and y0 - TIP_TOL <= y <= y1 + TIP_TOL):
                    _first(errs, ('arrow', 'tip', tuple(e['target'])), f'С61 стрелка на {f["t"]:.2f} с не упирается в предмет: остриё {[round(x), round(y)]}, '
                           f'цель {[round(v) for v in e["target"]]}')
    if not any(e['kind'] == 'arrow' and e.get('tip') for f in man['frames'] for e in f['el']) and \
            any(e['kind'] == 'arrow' for f in man['frames'] for e in f['el']):
        errs['notip'] = 'С61 стрелка ни на одном кадре не дорисована до острия'
    return list(errs.values())


def law_empty_plate(man):
    """С69: плашка без читаемого текста (элемент текста с empty_plate) дольше EMPTY_PLATE_FRAMES кадров подряд — красный."""
    err, run, start = [], 0, None
    worst = (0, None)
    for f in man['frames']:
        bad = any(e.get('empty_plate') for e in f['el'] if e['kind'] in TEXT_KINDS)
        if bad:
            run += 1
            start = f['t'] if run == 1 else start
            if run > worst[0]:
                worst = (run, start)
        else:
            run = 0
    if worst[0] > EMPTY_PLATE_FRAMES:
        err.append(f'С69 пустая плашка: с {worst[1]:.2f} с плашка без читаемого слова {worst[0]} кадров подряд — нужно ≤ {EMPTY_PLATE_FRAMES} '
                   '(плашка и слово появляются вместе)')
    if not any('empty_plate' in e for f in man['frames'] for e in f['el']):
        err.append('С69 пустая плашка: в манифесте нет замера empty_plate — гейт не может сказать «плашка не пустая»')
    return err


def law_motto(man):
    fps = man['fps']
    full = 0
    worst = 99.0
    for f in man['frames']:
        ms = [e for e in f['el'] if e['kind'] == 'motto']
        if len(ms) >= 2 and all(e.get('alpha', 1) >= 0.99 for e in ms):
            full += 1
            for e in ms:
                if e.get('contrast') is not None:
                    worst = min(worst, e['contrast'])
    err = []
    if full / fps < MOTTO_MIN_S:
        err.append(f'С62 финал: девиз виден целиком {full / fps:.2f} с — нужно ≥ {MOTTO_MIN_S:g} с')
    if worst < CONTRAST_TEXT:
        err.append(f'С62 финал: контраст девиза {worst:g}:1 — нужно ≥ {CONTRAST_TEXT:g}:1')
    return err


def law_plan_first_frame(man, mp4):
    import studio_law as sl
    err = []
    for i, p in enumerate(man['plans']):
        s = window_fill(mp4, p['a'] + 0.5 / man['fps'])
        if s.get('error'):
            err.append(f'С63 план {i + 1}: первый кадр не прочитан ({s["error"]})')
        elif s['fill'] < sl.FRAME0_FILL_MIN:
            err.append(f'С63 пустой первый кадр плана {i + 1} ({p["a"]:.2f} с): безопасное окно заполнено на {s["fill"]:.0%} — нужно ≥ {sl.FRAME0_FILL_MIN:.0%}; '
                       'карточка уже в кадре с первого кадра плана')
    return err


def window_fill(mp4, at):
    """Мерка С41 (доля пикселей дальше 40 по RGB от самого частого цвета), но внутри безопасного окна: по дополнению 8 вся композиция
    собрана в окне 820 × 960 (38 % кадра), снаружи — только фон; доля от всего кадра у такого ролика не может быть ≥ 30 %."""
    import studio_law as sl
    w, h = SAFE['x1'] - SAFE['x0'], SAFE['y1'] - SAFE['y0']
    r = subprocess.run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-ss', f'{at:.3f}', '-i', str(mp4), '-frames:v', '1',
                        '-vf', f'crop={w}:{h}:{SAFE["x0"]}:{SAFE["y0"]},scale={w // 8}:{h // 8}:flags=area,format=rgb24', '-f', 'rawvideo', '-'],
                       capture_output=True)
    n = (w // 8) * (h // 8)
    if r.returncode or len(r.stdout) < n * 3:
        return {'error': r.stderr.decode('utf-8', 'replace')[:200] or 'кадр не прочитан'}
    a = np.frombuffer(r.stdout[:n * 3], np.uint8).reshape(-1, 3).astype(np.int32)
    k = (a[:, 0] >> 5) * 64 + (a[:, 1] >> 5) * 8 + (a[:, 2] >> 5)
    top = np.bincount(k).argmax()
    ref = a[k == top].mean(0)
    fill = float((np.sqrt(((a - ref) ** 2).sum(1)) >= 40).mean())
    return {'fill': round(fill, 3)}


def law_center_on_card(man):
    errs = {}
    for f in man['frames']:
        card = next((e for e in f['el'] if e['kind'] == 'card' and e.get('id') == 'hook-card'), None)
        if not card:
            continue
        cc = (card['box'][0] + card['box'][2]) / 2
        for e in f['el']:
            if e['kind'] in ('hook', 'subs') and e.get('alpha', 1) >= 0.05:      # невидимое не мерим (как С56, С58)
                # центр раскладки блока (при проявлении видна только часть строки — её центр не центр блока)
                c = e['center_x'] if e.get('center_x') is not None else (e['box'][0] + e['box'][2]) / 2
                if abs(c - cc) > CENTER_TOL:
                    _first(errs, e['kind'], f'С64 {e["kind"]} на {f["t"]:.2f} с не по центру карточки: {c:.0f} против {cc:.0f} px')
    return list(errs.values())


# ---------- дёрганье ----------
def _gray_clip(mp4, t0, dur, box):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    r = subprocess.run([FFMPEG, '-v', 'error', '-ss', f'{t0:.3f}', '-i', str(mp4), '-t', f'{dur:.3f}',
                        '-vf', f'crop={w}:{h}:{x0}:{y0},format=gray', '-f', 'rawvideo', '-'], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    n = len(a) // (w * h)
    return a[:n * w * h].reshape(n, h, w).astype(np.float32)


def phase_shift(a, b, up=50):
    """Сдвиг b относительно a с долями пикселя: фазовая корреляция, затем уточнение матричным ДПФ вокруг пика
    (шаг 1/up px, Guizar-Sicairos 2008) — парабола по пику занижает малые сдвиги вдвое."""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    A, B = np.fft.fft2((a - a.mean()) * win), np.fft.fft2((b - b.mean()) * win)
    R = A * np.conj(B)          # обычная взаимная корреляция (без «отбеливания»: оно тянет пик к целому пикселю)
    c = np.fft.ifft2(R).real
    hy, wx = c.shape
    py, px = np.unravel_index(np.argmax(c), c.shape)
    py = py - hy if py > hy / 2 else py
    px = px - wx if px > wx / 2 else px
    n = int(1.5 * up) + 1
    oy = py + (np.arange(n) - n // 2) / up
    ox = px + (np.arange(n) - n // 2) / up
    ky, kx = np.fft.fftfreq(hy), np.fft.fftfreq(wx)
    Ey = np.exp(2j * np.pi * np.outer(oy, ky))
    Ex = np.exp(2j * np.pi * np.outer(kx, ox))
    C = (Ey @ R @ Ex).real
    iy, ix = np.unravel_index(np.argmax(C), C.shape)
    return float(ox[ix]), float(oy[iy])


def jitter(mp4, t0, t1, box, tile=128):
    """Наибольший скачок между соседними кадрами (px) в рамке box за [t0, t1]."""
    x0, y0, x1, y1 = [int(v) for v in box]
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    b = (cx - tile, cy - tile, cx + tile, cy + tile)
    fr = _gray_clip(mp4, t0, t1 - t0, b)
    worst = 0.0
    for i in range(1, len(fr)):
        dx, dy = phase_shift(fr[i - 1], fr[i])
        worst = max(worst, math.hypot(dx, dy))
    return round(worst, 3), len(fr)


def static_windows(man, min_s=0.4, max_s=1.2):
    """Карточки, которые стоят (moving false) ≥ min_s, и ничего другого не пересекает центр их рамки (256×256) в это время."""
    fps = man['fps']
    runs = {}
    out = []
    frames = man['frames']
    for f in frames:
        for e in f['el']:
            if e['kind'] != 'card' or e.get('moving'):
                continue
            # «Галерея 3D»: камера медленно «дышит» (1,00 → 1,04 за план) — рамка стоячей карточки плывёт на доли пикселя за кадр;
            # окно продолжается, пока рамка ушла от начальной ≤ DRIFT_PX (порог скачка JITTER_MAX тот же — мерит mp4)
            key = e.get('id')
            r = runs.get(key)
            if r and r['last'] == f['i'] - 1 and max(abs(a - b) for a, b in zip(r['box'], e['box'])) <= DRIFT_PX:
                r['last'] = f['i']
            else:
                runs[key] = dict(first=f['i'], last=f['i'], box=e['box'], id=e.get('id'))
                out.append(runs[key])
    res = []
    for r in out:
        x0, y0, x1, y1 = r['box']
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        core = (cx - 128, cy - 128, cx + 128, cy + 128)
        if core[0] < 0 or core[1] < 0 or core[2] > 1080 or core[3] > 1920:
            continue
        # кадры, где центр карточки ничем не накрыт (другие элементы, текст)
        good = []
        for f in frames[r['first']:r['last'] + 1]:
            clear = True
            seen_self = False
            for e in f['el']:
                if e.get('id') == r['id'] and e['kind'] == 'card':
                    seen_self = True
                    continue
                if not seen_self and e['kind'] in ('card', 'photo'):
                    continue          # то, что под карточкой, не мешает
                bx = e['box']
                if not (bx[2] < core[0] or bx[0] > core[2] or bx[3] < core[1] or bx[1] > core[3]):
                    clear = False
                    break
            good.append(clear)
        i = 0
        while i < len(good):
            if good[i]:
                j = i
                while j < len(good) and good[j]:
                    j += 1
                if (j - i) / fps >= min_s:
                    a = (r['first'] + i) / fps + 0.05
                    res.append(dict(id=r['id'], t0=a, t1=min(a + max_s, (r['first'] + j) / fps - 0.05), box=core))
                i = j
            else:
                i += 1
    return res


def law_jitter(man, mp4):
    err = []
    wins = static_windows(man)
    if not wins:
        return ['С65 дёрганье: нет ни одного окна «стоячей» карточки для замера (ничего не проверено)'] if any(
            p['view'] == 'collage' for p in man['plans']) else []
    for w in wins:
        j, n = jitter(mp4, w['t0'], w['t1'], [int(v) for v in w['box']])
        w['jump'] = j
        if j > JITTER_MAX:
            err.append(f'С65 дёрганье: стоячая карточка {w["id"]} на {w["t0"]:.2f}–{w["t1"]:.2f} с скачет до {j:g} px между кадрами — нужно ≤ {JITTER_MAX:g}')
    man['_jitter'] = wins
    return err


# ---------- звук движения ----------
def motion_curve(mp4, fps=30):
    r = subprocess.run([FFMPEG, '-v', 'error', '-i', str(mp4), '-vf', f'fps={fps},scale=270:480:flags=area,format=gray', '-f', 'rawvideo', '-'],
                       capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    n = len(a) // (270 * 480)
    v = a[:n * 270 * 480].reshape(n, 480, 270).astype(np.float32)
    d = np.abs(np.diff(v, axis=0)).mean(axis=(1, 2))
    return np.concatenate([[0.0], d]), fps


def law_motion_sound(man, mp4):
    err = []
    lo, hi = SFX_REL
    for e in man['events']:
        if not (lo - 0.05 <= e['peak_rel_db'] <= hi + 0.05):
            err.append(f'С66 звук {e["file"]} ({e["kind"]}, {e["t"]:.2f} с): пик {e["peak_rel_db"]:g} dB к голосу — нужно {lo:g}…{hi:g}')
    m, fps = motion_curve(mp4)
    mv = m >= MOTION_MIN
    segs, i = [], 0
    while i < len(mv):
        if mv[i]:
            j = i
            while j < len(mv) and (mv[j] or (j + 2 < len(mv) and mv[j + 1:j + 3].any())):
                j += 1
            segs.append((i / fps, j / fps))
            i = j
        else:
            i += 1
    ev = man['events']
    for a, b in segs:
        if b - a < MOTION_SILENT_S:
            continue
        heard = any(e['t'] - 0.15 <= b and e['t'] + max(e.get('dur', 0.3), 0.3) >= a for e in ev)
        if not heard:
            err.append(f'С66 движение без звука: {a:.2f}–{b:.2f} с (движение кадра ≥ {MOTION_MIN:g}) — нужен звук по смыслу')
    man['_motion_segments'] = segs
    return err


def law_anim_sound(man):
    """С71 (задание 18.12 «Галерея 3D», п. 6): у каждого появления и ухода карточки, плашки, иконки, обвода, печати — свой звук.
    По манифесту: элемент (вид + id) впервые виден (alpha ≥ 0,05) → звук события в [t − 0,15; t + 0,3]; перестал быть виден до
    конца ролика → звук в [t − 0,7; t + 0,15] (уход начинается со звуком и длится ≤ 0,7 с). Один и тот же звук (основной слой)
    два события подряд — красный; громкость −18…−12 dB к голосу. Только для манифестов style = gallery3d."""
    if man.get('style') != 'gallery3d':
        return []
    fps, end = man['fps'], man['end']
    first, last = {}, {}
    for f in man['frames']:
        for e in f['el']:
            if e['kind'] not in ANIM_KINDS or e.get('alpha', 1) < 0.05:
                continue
            k = (e['kind'], e.get('id') or '?')
            first.setdefault(k, f['t'])
            last[k] = f['t']
    ts = sorted(e['t'] for e in man['events'])
    err = []

    def heard(a, b):
        return any(a <= x <= b for x in ts)
    for k, t0 in first.items():
        if t0 > 1.5 / fps and not heard(t0 - 0.15, t0 + 0.3):
            err.append(f'С71 появление без звука: {k[0]} {k[1]} на {t0:.2f} с')
    for k, t1 in last.items():
        if t1 < end - 2.0 / fps and not heard(t1 - 0.7, t1 + 0.15):
            err.append(f'С71 уход без звука: {k[0]} {k[1]} на {t1:.2f} с')
    main = sorted((e for e in man['events'] if e.get('layer', 0) == 0), key=lambda e: e['t'])
    for a, b in zip(main, main[1:]):
        if a['file'] == b['file']:
            err.append(f'С71 один звук подряд: {a["file"]} на {a["t"]:.2f} и {b["t"]:.2f} с ({a["kind"]} → {b["kind"]})')
    lo, hi = G3D_SFX_REL
    for e in man['events']:
        if not (lo - 0.05 <= e['peak_rel_db'] <= hi + 0.05):
            err.append(f'С71 громкость {e["file"]} ({e["kind"]}, {e["t"]:.2f} с): {e["peak_rel_db"]:g} dB к голосу — нужно {lo:g}…{hi:g}')
    return err


def law_fps(mp4):
    r = subprocess.run([FFPROBE, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', str(mp4)],
                       capture_output=True, text=True)
    try:
        a, b = r.stdout.strip().split('/')
        fps = float(a) / float(b)
    except Exception:
        return [f'С67 частота кадров не прочитана: {r.stdout.strip() or r.stderr.strip()}']
    return [] if fps >= FPS_MIN - 0.01 else [f'С67 частота кадров {fps:g} — нужно {FPS_MIN} (плавность «как на айфоне»)']


def law_first3s(man, mp4):
    try:
        import law_first3s as lf
    except ImportError:
        return []
    S = json.loads(Path(ROOT / man['scene']).read_text(encoding='utf-8')) if not Path(man['scene']).is_absolute() else json.loads(Path(man['scene']).read_text(encoding='utf-8'))
    return lf.law_first3s(S, mp4, FFMPEG, force=True)


def check(man, mp4, skip=()):
    err = []
    for name, fn in (('safe', lambda: law_safe_window(man)), ('mean', lambda: law_mean_window(man)), ('views', lambda: law_views(man)), ('text', lambda: law_one_text(man)),
                     ('margin', lambda: law_plate_margin(man)), ('contrast', lambda: law_contrast_px(man)), ('marks', lambda: law_marks(man)),
                     ('motto', lambda: law_motto(man)), ('empty', lambda: law_empty_plate(man)), ('first', lambda: law_plan_first_frame(man, mp4)), ('center', lambda: law_center_on_card(man)),
                     ('jitter', lambda: law_jitter(man, mp4)), ('sound', lambda: law_motion_sound(man, mp4)),
                     ('anim', lambda: law_anim_sound(man)), ('fps', lambda: law_fps(mp4)),
                     ('first3s', lambda: law_first3s(man, mp4))):
        if name in skip:
            continue
        err += fn()
    return err


if __name__ == '__main__':
    mp4 = sys.argv[1]
    man = json.loads(Path(mp4 + '.elements.json').read_text(encoding='utf-8'))
    e = check(man, mp4)
    print('ЗЕЛЁНЫЙ' if not e else f'КРАСНЫХ {len(e)}')
    for x in e:
        print('  -', x)
    print('дёрганье:', [(w['id'], round(w['t0'], 2), w.get('jump')) for w in man.get('_jitter', [])])
    sys.exit(1 if e else 0)
