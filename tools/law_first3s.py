#!/usr/bin/env python3
"""ПЕРВЫЕ 3 СЕКУНДЫ (гипотеза, 18.12) — автопроверка начала ролика по готовому mp4 + сцене.

ЧЕСТНО: это гипотеза, а не закон из источника. Выборка маленькая: r12 ≈ 70 тыс. просмотров, r17 ≈ 10 тыс.,
r14 ≈ 5,6 тыс. против 0,8–3,4 тыс. у r22–r28. Вместе с крючком в те же недели менялся и весь стиль роликов
(лист бумаги, рамка-фото, шрифт, монтаж), поэтому отделить вклад начала от остального по этим цифрам нельзя.
Сильные начала — r12/r14/r17, слабые — Конд (число «17» в буквах-фото) и рынок (фото на весь кадр);
сравнение — report/market/_hook/hooks.jpg.

Действует с r31 (studio_law.release_num(S) >= 31), раньше — только если сцена объявила "meta.first3s": true
или вызвано с force=True (CLI ниже всегда force: запуск руками = «проверь явно»).

Правило (кадры 0–3 с):
1) ЗДАНИЕ НА ФОНЕ. Настоящее фото/рисунок здания узнаваем и стоит НА спокойном фоне, а не на весь кадр.
   Замер (first3s_stats): кадр → серый 540×960 → медиана 3×3 (стирает сетку листа) → блоки 12 px (= 24 px при 1080)
   → разброс яркости в блоке; блок «картинка», если std ≥ BLOCK_STD. Связные области (4-связность), тонкие строки
   текста (высота ≤ 8 блоков и ширина ≥ 2 высоты) выкидываются, берётся самая большая область; её рамка (bbox) /
   площадь кадра = доля фото. Закрытия маски (closing) нет намеренно: у r14/r17 между второй строкой крючка и
   фото один спокойный ряд блоков, закрытие 3×3 склеивает крючок с фото. Дыры в фото (небо) не мешают — край
   фото на бумаге сам даёт сплошной контур. Фон: доля «спокойных» блоков в кольце из 2 крайних рядов блоков.
   Время: 0; 1; 2; 2,9 с. Окно доли PHOTO_SHARE и кольцо фона RING_CALM_MIN требуются в КАДРЕ 0 (он же обложка
   и первый взгляд в ленте). В 1; 2; 2,9 с требуется только, что здание ещё крупно в кадре (доля ≥ PHOTO_SHARE[0]),
   без верхнего предела: эталон r17 с 1 с переходит на фото во весь кадр (наезд на здание), и он зелёный по
   эталону — правило «на фоне все 3 с» его бы покраснило. Это осознанное ослабление, а не «большинство».
   Порог: в задании было 35–75 %, но эталоны в кадре 0 меряются r14 34 %, r17 33 % (фото с белыми полями на листе,
   сверху две строки крючка) — нижняя граница 30 % поставлена по эталонам (см. PHOTO_SHARE), верх 75 % оставлен.
   «Узнаваем» пикселями не проверить: меряется только, что крупная фактурная область (фото/рисунок) есть.
2) КРЮЧОК ТЕКСТОМ, КРУПНО, С КАДРА 0. Слова — из сцены (OCR армянского нет):
   новая сцена (shots) — тексты плана 1, стоящие в кадре 0 (studio_law.first_texts, at ≤ 0);
   старая (r14/r17: story.steps) — meta.hook_text (он и есть надпись обложки), иначе steps[0].caption, иначе "hook".
   Слово = токен с буквой (армянской/латинской/кириллицей); числа не считаются: «17» = 0 слов → красный. Нужно ≥ 3.
   Размер — по пикселям кадра 0: в полосах фона выше и ниже рамки фото ищутся строки «чернил»
   (|яркость − медиана полосы| ≥ INK_DELTA, в ряду ≥ 3 px); высота строки чернил (верх выносных — низ подстрочных)
   ≈ 1 кегль у Noto Serif Armenian (выносные ≈ 0,75 em, подстрочные ≈ 0,25 em), поэтому кегль ≈ высота строки.
   Слипшиеся строки делятся по числу «ядер» (рядов с плотностью ≥ 35 % от максимума строки = полоса x-высоты).
   Строка без подстрочных даёт ≈ 0,75 кегля — замер занижает, т. е. проверка строже, а не мягче.
   Нужна хотя бы одна строка ≥ TEXT_PX_MIN (64 px при ширине 1080). Если пиксели строк не нашли, а сцена
   объявляет кегль текста плана 1 ("size" у kit-текста) — он пишется в статистику, но порог всё равно по пикселям.
3) ВОПРОС/ЗАГАДКА О СОБЫТИИ. Вопрос: в надписи «՞» или она кончается на «?»; загадка: meta.hook_type содержит
   «загадк»/«вопрос» или кончается на «?» (r14 «кто?», r17 «угадаешь?»). «О конкретном событии» не меряется —
   это остаётся на сценарии.

ВИДИМАЯ ЧАСТЬ (советник 18.12): нижний порог доли фото (30 %) и С41 меряются от видимой части кадра — без срезанных площадкой боков
(97 px с каждой стороны, platform_preview.crop_side_px) и без закрытых верха (вкладки, до y 272) и низа (подпись, с y 1460);
порог 30 % тот же. VISIBLE — в координатах 1080×1920. Верхний предел 75 % («здание НА фоне, а не на весь кадр») — как был,
от всего кадра (share_frame): от видимой части фото на листе с полями занимает её почти целиком.
КАДР 0 — ФОТО ВО ВЕСЬ ЭКРАН (meta.first3s_full_photo = «кто решил и почему»; первый — g-afrikyan, советник 18.12 03:15, правка А:
настоящее фото стены с номерами — доказательство вопроса). Тогда пункт 1 меряется иначе: фото занимает ≥ 30 % видимой части
(верхний предел 75 % и «спокойный фон по краю» не требуются — фона нет по замыслу), а кегль крючка ищется в строках белых
букв на тёмной плашке (plate_text_lines): на фото «полос фона» нет. Остальное (≥ 3 слов, вопрос, ≥ 64 px) — как у всех.

API: law_first3s(S, mp4, ffmpeg=None, force=False) -> [ошибки]; first3s_stats(mp4, ffmpeg=None) -> dict.
CLI: python3 tools/law_first3s.py content/scenes/<имя>.json [mp4]  — статистика + ошибки, выход 1 если красный.
Тесты: python3 tools/test_law_first3s.py
"""
import json, re, subprocess, sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import studio_law as sl

FIRST3S_FROM = 31
TIMES = (0.0, 1.0, 2.0, 2.9)
W, H = 540, 960              # кадр мерим в 540×960 (9:16); пиксели текста пересчитываем к ширине 1080
PX_SCALE = 1080 / W
BLOCK = 12                   # 12 px при 540 = 24 px при 1080
BLOCK_STD = 12.0             # блок «картинка»: разброс яркости ≥ 12 из 255 после медианы 3×3 (бумага ≈ 1–6, фото ≥ 20)
TEXT_LINE_MAX_H = 8          # компонента ≤ 8 блоков высотой и шириной ≥ 2 высоты — строка текста, не фото
RING = 2                     # кольцо фона — 2 крайних ряда блоков
PHOTO_SHARE = (0.30, 0.75)   # доля рамки фото в кадре 0 (задание: 35–75 %; эталоны r14 34 %, r17 33 % → низ 30 %)
RING_CALM_MIN = 0.80         # кадр 0: ≥ 80 % блоков кольца спокойные — фото стоит НА фоне, а не на весь кадр
INK_DELTA = 60               # «чернила» текста: отличие от медианы полосы фона ≥ 60 из 255
INK_ROW_MIN = 3              # строка: в ряду ≥ 3 px чернил (при 540)
TEXT_PX_MIN = 64             # кегль крючка ≥ 64 px при ширине 1080
WORDS_MIN = 3
VISIBLE = (97, 272, 983, 1460)   # видимая часть кадра 1080×1920: x0, y0, x1, y1
WORD_RX = re.compile(r'[Ա-Ֆա-ևA-Za-zА-Яа-яЁё]')


def _ffmpeg(ffmpeg=None):
    if ffmpeg:
        return str(ffmpeg)
    b = ROOT / '_bin/ffmpeg'
    return str(b) if b.exists() else 'ffmpeg'


def grab_gray(mp4, t, ffmpeg=None):
    """Кадр в момент t → серый массив H×W (uint8) или None."""
    r = subprocess.run([_ffmpeg(ffmpeg), '-hide_banner', '-loglevel', 'error', '-ss', f'{t:.3f}', '-i', str(mp4), '-frames:v', '1',
                        '-vf', f'scale={W}:{H}:flags=area,format=gray', '-f', 'rawvideo', '-'], capture_output=True)
    if r.returncode or len(r.stdout) < W * H:
        return None
    return np.frombuffer(r.stdout[:W * H], np.uint8).reshape(H, W)


def block_mask(g):
    """Маска блоков «картинка» (std яркости ≥ BLOCK_STD) по кадру после медианы 3×3 — она стирает линии сетки листа
    (1 px при 540; без неё сетка 60 px даёт std 10–20 и склеивает весь лист в одну «картинку»)."""
    g = ndi.median_filter(g, 3).astype(np.float32)
    bh, bw = g.shape[0] // BLOCK, g.shape[1] // BLOCK
    b = g[:bh * BLOCK, :bw * BLOCK].reshape(bh, BLOCK, bw, BLOCK)
    return b.std(axis=(1, 3)) >= BLOCK_STD


def _vis_blocks(shape):
    """Видимая часть кадра в блоках маски: (by0, bx0, by1, bx1)."""
    k = W / 1080.0 / BLOCK
    bh, bw = shape
    return (min(bh, int(round(VISIBLE[1] * k))), min(bw, int(round(VISIBLE[0] * k))),
            min(bh, int(round(VISIBLE[3] * k))), min(bw, int(round(VISIBLE[2] * k))))


def photo_region(g):
    """{'share' (доля рамки фото в ВИДИМОЙ части), 'ring_calm', 'bbox': (y0, x0, y1, x1) в пикселях g или None}."""
    raw = block_mask(g)
    bh, bw = raw.shape
    ring = np.ones_like(raw)
    ring[RING:bh - RING, RING:bw - RING] = False
    ring_calm = float((~raw[ring]).mean())
    lab, n = ndi.label(raw)                            # 4-связность, без закрытия: см. docstring модуля

    best, best_n = None, 0
    for i, sl_ in enumerate(ndi.find_objects(lab), 1):
        if sl_ is None:
            continue
        h, w = sl_[0].stop - sl_[0].start, sl_[1].stop - sl_[1].start
        if h <= TEXT_LINE_MAX_H and w >= 2 * h:
            continue                                   # строка текста
        cnt = int((lab[sl_] == i).sum())
        if cnt > best_n:
            best, best_n = sl_, cnt
    if best is None:
        return {'share': 0.0, 'share_frame': 0.0, 'ring_calm': round(ring_calm, 3), 'bbox': None}
    y0, y1, x0, x1 = best[0].start, best[0].stop, best[1].start, best[1].stop
    vy0, vx0, vy1, vx1 = _vis_blocks(raw.shape)
    iy = max(0, min(y1, vy1) - max(y0, vy0))
    ix = max(0, min(x1, vx1) - max(x0, vx0))
    share = iy * ix / float((vy1 - vy0) * (vx1 - vx0))
    share_frame = (y1 - y0) * (x1 - x0) / float(bh * bw)      # от всего кадра — для верхнего предела «здание НА фоне»
    return {'share': round(share, 3), 'share_frame': round(share_frame, 3), 'ring_calm': round(ring_calm, 3),
            'bbox': (y0 * BLOCK, x0 * BLOCK, y1 * BLOCK, x1 * BLOCK)}


def _runs(flags, gap=1):
    """Отрезки True в 1-мерном массиве, дырки ≤ gap склеиваются: [(начало, конец)]."""
    out = []
    for i, f in enumerate(flags):
        if not f:
            continue
        if out and i - out[-1][1] <= gap + 1:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return [tuple(r) for r in out]


def text_lines(g, bbox):
    """Строки текста в полосах фона выше и ниже рамки фото: [{'y': ряд при 1080, 'h': высота строки чернил, 'font': оценка кегля}] (px при 1080)."""
    bands = []
    if bbox is None:
        bands.append((0, g.shape[0]))
    else:
        bands += [(0, max(0, bbox[0] - BLOCK)), (min(g.shape[0], bbox[2] + BLOCK), g.shape[0])]
    out = []
    for a, b in bands:
        if b - a < 8:
            continue
        band = g[a:b].astype(np.int16)
        ink = np.abs(band - int(np.median(band))) >= INK_DELTA
        rows = ink.sum(axis=1)
        for r0, r1 in _runs(rows >= INK_ROW_MIN, gap=1):
            h = r1 - r0
            if h < 4:
                continue
            prof = rows[r0:r1]
            cores = [c for c in _runs(prof >= 0.35 * prof.max(), gap=2) if c[1] - c[0] >= 2] or [(0, h)]
            out.append({'y': round((a + r0) * PX_SCALE), 'h': round(h * PX_SCALE),
                        'font': round(h / len(cores) * PX_SCALE), 'lines': len(cores)})
    return out


def plate_text_lines(g):
    """Строки белых букв на тёмных плашках (кадр-фото без полос фона): тёмные связные области (яркость < 45), в их рамке —
    ряды белых пикселей (> 200). → [{'y', 'h', 'font', 'lines'}] в px при 1080, как text_lines."""
    dark = g < 45
    lab, n = ndi.label(dark)
    out = []
    for i, sl_ in enumerate(ndi.find_objects(lab), 1):
        if sl_ is None:
            continue
        h, w = sl_[0].stop - sl_[0].start, sl_[1].stop - sl_[1].start
        if h < 20 or w < 60 or (lab[sl_] == i).mean() < 0.45:
            continue
        box = g[sl_]
        ink = box > 200
        rows = ink.sum(axis=1)
        for r0, r1 in _runs(rows >= INK_ROW_MIN, gap=1):
            hh = r1 - r0
            if hh < 4:
                continue
            prof = rows[r0:r1]
            cores = [c for c in _runs(prof >= 0.35 * prof.max(), gap=2) if c[1] - c[0] >= 2] or [(0, hh)]
            out.append({'y': round((sl_[0].start + r0) * PX_SCALE), 'h': round(hh * PX_SCALE),
                        'font': round(hh / len(cores) * PX_SCALE), 'lines': len(cores)})
    return out


def frame_stats(g):
    """Замер одного кадра (серый массив 960×540): доля фото, кольцо фона, строки текста на фоне."""
    p = photo_region(g)
    p['text'] = text_lines(g, p['bbox'])
    p['plate_text'] = plate_text_lines(g)
    return p


def first3s_stats(mp4, ffmpeg=None):
    """{'times': {t: {'share', 'ring_calm', 'bbox', 'text'}}, 'text_px_max': кегль самой крупной строки кадра 0} или {'error'}."""
    out = {'times': {}}
    for t in TIMES:
        g = grab_gray(mp4, t, ffmpeg)
        if g is None:
            return {'error': f'кадр {t:g} с не прочитан ({mp4})'}
        out['times'][t] = frame_stats(g)
    tx = out['times'][0.0]['text']
    out['text_px_max'] = max((x['font'] for x in tx), default=0)
    out['plate_px_max'] = max((x['font'] for x in out['times'][0.0].get('plate_text') or []), default=0)
    return out


def _clean(t):
    return re.sub(r'\s+', ' ', str(t).replace('*', '')).strip()


def hook_on_screen(S):
    """(текст крючка в кадре 0, откуда). Новая сцена — тексты плана 1 с at ≤ 0; старая (story.steps) — meta.hook_text."""
    meta = S.get('meta') or {}
    if S.get('shots'):
        tx = [t for at, t in sl.first_texts(S) if at <= 1e-6]
        return _clean(' '.join(tx)), 'план 1, кадр 0'
    if meta.get('hook_text'):
        return _clean(meta['hook_text']), 'meta.hook_text'
    st = (S.get('story') or {}).get('steps') or []
    if st and st[0].get('caption'):
        return _clean(st[0]['caption']), 'story.steps[0].caption'
    return _clean(S.get('hook') or ''), 'hook'


def words(t):
    return [w for w in re.split(r'[\s՝,.:։;—–-]+', t) if WORD_RX.search(w)]


def is_question(t, S):
    ht = str((S.get('meta') or {}).get('hook_type') or '').strip().lower()
    return '՞' in t or t.rstrip(' »"').endswith('?') or 'загадк' in ht or 'вопрос' in ht or ht.endswith('?')


def scene_font(S):
    """Кегль текста плана 1 из сцены ("size" у kit text/head), если объявлен — только справка."""
    sh = (S.get('shots') or [{}])[0]
    return max([sl._num(x.get('size')) for x in sh.get('kit') or [] if isinstance(x, dict) and x.get('el') in ('text', 'head')] or [0]) or None


def on(S):
    return sl.release_num(S) >= FIRST3S_FROM or bool((S.get('meta') or {}).get('first3s'))


def law_first3s(S, mp4, ffmpeg=None, force=False, stats=None):
    """Ошибки правила «первые 3 секунды»; пусто = зелёный. До r31 молчит без force."""
    if not (force or on(S)):
        return []
    err = []
    s = stats or first3s_stats(mp4, ffmpeg)
    if s.get('error'):
        return [f'3С mp4 не прочитан: {s["error"]}']
    f0 = s['times'][0.0]
    lo, hi = PHOTO_SHARE
    full = bool(str((S.get('meta') or {}).get('first3s_full_photo') or '').strip())
    # 1) здание на фоне (или — решением советника — фото-доказательство во весь экран)
    if f0['share'] < lo:
        err.append(f'3С кадр 0: здание мелко — {f0["share"]:.0%} видимой части кадра, нужно {lo:.0%}–{hi:.0%}')
    elif f0.get('share_frame', f0['share']) > hi and not full:
        err.append(f'3С кадр 0: фото на весь кадр — {f0.get("share_frame", f0["share"]):.0%}, нужно ≤ {hi:.0%} (здание НА фоне)')
    if f0['ring_calm'] < RING_CALM_MIN and not full:
        err.append(f'3С кадр 0: нет спокойного фона вокруг — {f0["ring_calm"]:.0%} края, нужно ≥ {RING_CALM_MIN:.0%}')
    for t in TIMES[1:]:
        if s['times'][t]['share'] < lo:
            err.append(f'3С {t:g} с: здания в кадре {s["times"][t]["share"]:.0%}, нужно ≥ {lo:.0%}')
    # 2) крючок текстом, крупно, с кадра 0
    txt, src = hook_on_screen(S)
    if not txt:
        err.append(f'3С нет текста крючка в кадре 0 ({src})')
    else:
        n = len(words(txt))
        if n < WORDS_MIN:
            err.append(f'3С крючок «{txt[:30]}» — {n} слов, нужно ≥ {WORDS_MIN} (не одно слово и не число)')
        # 3) вопрос / загадка
        if not is_question(txt, S):
            err.append(f'3С крючок «{txt[:30]}» — не вопрос и не загадка (нужен «՞»/«?» или meta.hook_type «загадка»/«вопрос»)')
    # «Галерея 3D» (look_ac по умолчанию с 18.12): крючок всегда белыми буквами на тёмной плашке — кегль меряется по плашке
    plate = full or (S.get('look') == 'ac' and S.get('style', 'gallery3d') == 'gallery3d')
    px = max(s['text_px_max'], s.get('plate_px_max', 0)) if plate else s['text_px_max']
    if px < TEXT_PX_MIN:
        err.append(f'3С кадр 0: текст {"на плашке" if plate else "на фоне"} мелкий — {px} px, нужно ≥ {TEXT_PX_MIN} px (при 1080)')
    return err


def _default_mp4(scene_path, S):
    return ROOT / 'content/out' / f'{S.get("name") or Path(scene_path).stem}.mp4'


def main(argv):
    if not argv:
        print(__doc__.split('\n\n')[0]); print('usage: law_first3s.py <scene.json> [mp4]'); return 2
    S = json.loads(Path(argv[0]).read_text(encoding='utf-8'))
    mp4 = Path(argv[1]) if len(argv) > 1 else _default_mp4(argv[0], S)
    st = first3s_stats(mp4)
    if not st.get('error'):
        for t, f in st['times'].items():
            big = [x['font'] for x in f['text'] if x['font'] >= 30]
            pl = [x['font'] for x in f.get('plate_text') or [] if x['font'] >= 30]
            print(f'{t:>4g} с  фото {f["share"]:.0%} видимой части  фон по краю {f["ring_calm"]:.0%}  строки текста px {big}  на плашке {pl}')
        txt, src = hook_on_screen(S)
        print(f'крючок ({src}): «{txt}» — слов {len(words(txt))}; кегль кадра 0 ≈ {st["text_px_max"]} px; кегль в сцене {scene_font(S)}')
    err = law_first3s(S, mp4, force=True, stats=st)
    for e in err:
        print('КРАСНЫЙ', e)
    print('итог:', 'ЗЕЛЁНЫЙ' if not err else f'КРАСНЫХ {len(err)}')
    return 1 if err else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
