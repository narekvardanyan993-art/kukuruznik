#!/usr/bin/env python3
"""Монтажёр, шаг 3 (Duet B, 19.12): GEMINI-ЗРИТЕЛЬ студии — 10 пунктов, видео не реже 5 кадров в секунду, ответ «N) балл | MM:SS | почему».

Проверка ролика студии идёт так: гейты (tools/studio_gates.py) → тестовый ролик не хуже → ЭТОТ зритель → Нарек.
Зритель НЕ заменяет гейты: он ставит баллы тому, что числом не меряется (понятно ли, интересно ли, живой ли голос).

  python3 tools/studio_viewer.py prompt ролик.mp4                         # текст запроса (для веб-Gemini руками)
  python3 tools/studio_viewer.py ask ролик.mp4 --out report/studio/ИМЯ   # на Маке: Gemini API, ключ — как у watch_video.py
  python3 tools/studio_viewer.py parse ответ.md --dur 23.9 --out report/studio/ИМЯ   # разобрать готовый ответ
  python3 tools/studio_viewer.py selftest
  python3 tools/studio_viewer.py passport ролик.mp4 [--ref образец.mp4] [--final "фраза"]   # паспорт за минуту (бывший studio_viewer_a)
Один зритель студии (T12): Gemini-зритель Duet B (10 пунктов) и паспорт ролика Duet A (числа, лист, гейты книги П75/П76/П78/П79/П46).
Выход: report.json (баллы, среднее, худший, pass) и answer.md (ответ как есть). Код: 0 — pass, 1 — не прошёл или ответ битый.
Pass: среднее ≥ 7 и ни один пункт < 5 (советник 19.12). Порог здесь, не ослаблять.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS_MIN = 5            # советник 19.12: зритель видит видео не реже 5 кадров в секунду (по умолчанию Gemini берёт 1)
PASS_MEAN, PASS_MIN = 7.0, 5

POINTS = [
    ('крючок', 'Первые 3 секунды: понятно ли без звука, о чём ролик и почему смотреть дальше?'),
    ('удивление', 'Есть ли в ролике неожиданный факт, который хочется пересказать другу? Где он?'),
    ('без звука', 'Без звука: меняется ли что-то на экране не реже чем раз в 1,5 секунды? Где кадр стоит пустым?'),
    ('голос', 'Голос живой и понятный, не сонный и не монотонный? Где проседает?'),
    ('голос и картинка', 'На экране то, о чём говорит голос, в тот же момент? Где расходятся?'),
    ('ритм', 'Нет ли провисаний и затянутых мест? Где хочется пролистать?'),
    ('рисование', 'Рисованные линии, обводы и подписи читаются и помогают понять, а не мешают?'),
    ('текст', 'Текст на экране читается на телефоне (размер, контраст, время на чтение)?'),
    ('звук', 'Музыка и звуки не мешают голосу, нет резких звуков и «мёртвой» тишины?'),
    ('финал', 'Финал «Չկա, բայց կա» понятен и закрывает историю? Хочется пересмотреть или зайти на chka.am?'),
]
LINE_RE = re.compile(r'^\s*(?:\*\*)?(\d{1,2})\s*[).:]\s*(?:\*\*)?\s*(\d{1,2})(?:\s*/\s*10)?\s*\|\s*(\d{1,2}):(\d{2})\s*\|\s*(.+?)\s*$')


def prompt(dur=None):
    L = ['Ты — строгий зритель TikTok/Reels. Посмотри ролик ЦЕЛИКОМ СО ЗВУКОМ. Это ролик армянского музея «Չկա» (chka.am) '
         'о здании, которого больше нет.' + (' Длина ролика %.1f с.' % dur if dur else ''),
         'Оцени 10 пунктов по шкале от 1 до 10 (10 — лучше не бывает). Для каждого пункта дай ОДНУ строку строго в формате:',
         'N) балл | MM:SS | почему',
         'где MM:SS — момент ролика, который сильнее всего повлиял на балл (не позже конца ролика), «почему» — одно предложение по-русски.',
         'Никаких других строк до или после десяти строк. Пункты:']
    L += ['%d) %s — %s' % (i, n, q) for i, (n, q) in enumerate(POINTS, 1)]
    return '\n'.join(L)


def parse(text, dur=None):
    """Ответ зрителя → отчёт. Битые, лишние и пропущенные строки — в errors, такой отчёт не проходит."""
    got, errors = {}, []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        m = LINE_RE.match(raw.replace('—', '-'))
        if not m:
            if re.match(r'^\s*\d{1,2}\s*[).:]', raw):
                errors.append('строка не по формату «N) балл | MM:SS | почему»: %s' % raw.strip()[:120])
            continue
        n, score, mm, ss, why = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5)
        t = mm * 60 + ss
        if not 1 <= n <= len(POINTS):
            errors.append('пункта %d нет' % n)
            continue
        if n in got:
            errors.append('пункт %d дважды' % n)
            continue
        if not 1 <= score <= 10:
            errors.append('пункт %d: балл %d вне 1–10' % (n, score))
            continue
        if ss > 59:
            errors.append('пункт %d: время %02d:%02d' % (n, mm, ss))
        if dur is not None and t > dur + 1:
            errors.append('пункт %d: время %02d:%02d позже конца ролика (%.1f с)' % (n, mm, ss, dur))
        got[n] = dict(n=n, point=POINTS[n - 1][0], score=score, at='%02d:%02d' % (mm, ss), t=t, why=why)
    missing = [i for i in range(1, len(POINTS) + 1) if i not in got]
    if missing:
        errors.append('нет пунктов: %s' % ', '.join(map(str, missing)))
    pts = [got[i] for i in sorted(got)]
    scores = [p['score'] for p in pts]
    mean = round(sum(scores) / len(scores), 2) if scores else 0.0
    worst = min(pts, key=lambda p: p['score']) if pts else None
    ok = not errors and mean >= PASS_MEAN and min(scores) >= PASS_MIN
    return dict(points=pts, mean=mean, worst=worst, errors=errors, pass_=ok,
                rule='среднее ≥ %g и ни один < %d' % (PASS_MEAN, PASS_MIN))


def duration(mp4):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp4], capture_output=True, text=True)
    try:
        return float(p.stdout.strip())
    except ValueError:
        return None


def write(out, rep, answer):
    os.makedirs(out, exist_ok=True)
    rep = dict(rep, **{'pass': rep.pop('pass_')})
    with open(os.path.join(out, 'report.json'), 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(out, 'answer.md'), 'w', encoding='utf-8') as fh:
        fh.write(answer.rstrip() + '\n')
    return rep


def ask(mp4, fps, models):
    """Gemini API: видео целиком (Files API) с videoMetadata.fps ≥ 5 + запрос. Ключ читает watch_video.read_key (только файл _private)."""
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import watch_video as wv
    from google import genai
    from google.genai import types
    key = wv.read_key()
    if not key:
        raise SystemExit('нет ключа Gemini (см. tools/watch_video.py) — для веб-Gemini: python3 tools/studio_viewer.py prompt …')
    client = genai.Client(api_key=key)
    f = client.files.upload(file=mp4, config={'mime_type': 'video/mp4', 'display_name': os.path.basename(mp4)})
    try:
        import time
        t0 = time.time()
        while getattr(f.state, 'name', str(f.state)) == 'PROCESSING':
            if time.time() - t0 > 600:
                raise RuntimeError('Gemini обрабатывает ролик > 10 мин')
            time.sleep(4)
            f = client.files.get(name=f.name)
        part = types.Part(file_data=types.FileData(file_uri=f.uri, mime_type='video/mp4'), video_metadata=types.VideoMetadata(fps=fps))
        last = None
        for m in models:
            try:
                r = client.models.generate_content(model=m, contents=[part, prompt(duration(mp4))],
                                                   config=types.GenerateContentConfig(temperature=0.2, max_output_tokens=4096))
                return m, (r.text or '').strip()
            except Exception as e:      # следующая модель
                last = e
        raise RuntimeError('ни одна модель не ответила: %s' % wv.scrub(str(last), key))
    finally:
        try:
            client.files.delete(name=f.name)
        except Exception:
            pass


GOOD = '\n'.join('%d) %d | 00:%02d | ок' % (i, s, i * 2) for i, s in enumerate([8, 7, 9, 7, 8, 6, 7, 8, 7, 9], 1))


def selftest():
    fails = []
    chk = lambda c, m: c or fails.append(m)
    r = parse('Вот оценка:\n' + GOOD + '\nспасибо', dur=23.9)
    chk(r['pass_'] and r['mean'] == 7.6 and r['worst']['n'] == 6, 'хороший ответ должен пройти: %s' % r)
    r = parse(GOOD.replace('6) 6 |', '6) 4 |'), dur=23.9)
    chk(not r['pass_'] and not r['errors'], 'пункт 4 < 5 — не проходит, но ответ не битый')
    r = parse('\n'.join('%d) 6 | 00:01 | так себе' % i for i in range(1, 11)), dur=23.9)
    chk(not r['pass_'] and r['mean'] == 6.0, 'среднее 6 < 7 — не проходит')
    r = parse('\n'.join(GOOD.splitlines()[:9]), dur=23.9)
    chk(not r['pass_'] and any('нет пунктов: 10' in e for e in r['errors']), 'пропущенный пункт ловится')
    r = parse(GOOD.replace('3) 9 | 00:06 |', '3) 9 | 01:30 |'), dur=23.9)
    chk(not r['pass_'] and any('позже конца' in e for e in r['errors']), 'время после конца ролика ловится')
    r = parse(GOOD.replace('2) 7 | 00:04 | ок', '2) семь, 00:04, ок'), dur=23.9)
    chk(not r['pass_'] and any('не по формату' in e for e in r['errors']), 'строка не по формату ловится')
    r = parse(GOOD.replace('1) 8 |', '1) **8/10** |').replace('**8/10**', '8/10') + '\n4) 9 | 00:02 | снова', dur=23.9)
    chk(any('дважды' in e for e in r['errors']), 'пункт дважды ловится')
    r = parse('**1)** 8 | 00:02 | ок\n' + '\n'.join(GOOD.splitlines()[1:]), dur=23.9)
    chk(r['pass_'], 'жирный номер «**1)**» понимается: %s' % r['errors'])
    p = prompt(23.9)
    chk(p.count('\n') >= 13 and 'N) балл | MM:SS | почему' in p and all(n in p for n, _ in POINTS), 'в запросе 10 пунктов и формат')
    chk(FPS_MIN >= 5, 'fps ≥ 5')
    print('studio_viewer selftest: %s' % ('зелёный (9 проверок)' if not fails else 'КРАСНЫЙ\n  ' + '\n  '.join(fails)))
    return 1 if fails else 0


# ================================================================ ПАСПОРТ РОЛИКА (из studio_viewer_a Duet A, T12)
# «Посмотреть ролик за минуту»: длина, настоящий fps, громкость, склейки, лист с рамками по гейтам книги, образец рядом.
# Гейты здесь — те же, что в tools/studio_gates.py (П75, П76, П78, П79, П46): своих дублей R14 у паспорта больше нет.
import numpy as np                                     # noqa: E402
from PIL import Image, ImageDraw, ImageFont            # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio_rules14 as R                             # noqa: E402  только чтение кадров и поиск склеек (без scipy)
import studio_gates as SG                              # noqa: E402

COL = {'green': (46, 160, 67), 'yellow': (230, 180, 20), 'red': (210, 40, 40)}
_T = re.compile(r'(\d+(?:\.\d+)?)\s*[–-]\s*(\d+(?:\.\d+)?)\s*с')


def book_rows(gate, mp4, cuts):
    """Гейт книги по mp4 → (цвет, строки с временем и планом) для листа паспорта."""
    msgs = SG.GATES[gate](None, mp4=mp4) or []
    rows = []
    for m in msgs:
        t = _T.search(m)
        t0 = float(t.group(1)) if t else 0.0
        plan = next((i + 1 for i in range(len(cuts) - 1) if cuts[i] <= t0 < cuts[i + 1]), None)
        rows.append(dict(t=t0, plan=plan, col='red', why=m))
    return ('red' if rows else 'green'), rows


def final_col(text):
    """П79: финал не повторяет формулу пяти последних (реестр content/studio/finals.json)."""
    path = os.path.join(SG.REPO, 'content', 'studio', 'finals.json')
    prev = json.load(open(path, encoding='utf-8'))['finals'][-5:] if os.path.isfile(path) else []
    for p in prev:
        txt = p.get('final') or p.get('text') or ''
        if not txt:
            continue
        j, same = SG.final_similar(text, txt)
        if txt.strip() == text.strip() or j >= SG.FINAL_SIM or same:   # тот же финал — тоже повтор
            return 'red'
    return 'green'


def probe(mp4):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams',
                                   '-show_format', mp4], capture_output=True, text=True, check=True).stdout)
    v = next((s for s in j['streams'] if s['codec_type'] == 'video'), {})
    a = next((s for s in j['streams'] if s['codec_type'] == 'audio'), None)
    num, den = (v.get('avg_frame_rate', '0/1').split('/') + ['1'])[:2]
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return dict(dur=round(float(j['format'].get('duration', 0)), 2), w=v.get('width'), h=v.get('height'),
                fps=round(fps, 2), audio=a is not None)


def frames(mp4, fps, w=108, h=192):
    return R.read_gray(mp4, fps, w, h)


def real_fps(mp4, file_fps, eps=0.08):
    """Сколько РАЗНЫХ кадров в секунду там, где картинка движется
    (рендер «на двойках» или склейка concat дают меньше, чем написано в файле)."""
    fps = max(1, int(round(file_fps or 30)))
    fr = R.read_gray(mp4, fps, 96, 170)
    if len(fr) < 3:
        return 0.0
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    moving = np.convolve((d > 0.5).astype(float), np.ones(fps), mode='same') > 0   # есть движение в окне 1 с (без scipy)
    if moving.sum() < fps * 0.5:
        return float(fps)
    return round(fps * float((d[moving] > eps).mean()), 1)


def loudness(mp4):
    """Интегральная громкость LUFS и куски тишины (< -45 dB дольше 0,6 с)."""
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', mp4, '-map', '0:a:0?', '-af',
                        'ebur128=peak=true,silencedetect=n=-45dB:d=0.6', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', p)
    st = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', p)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', p)]
    sil = [(round(max(0, s), 2), round(e, 2)) for s, e in zip(st, en + [None] * (len(st) - len(en))) if e]
    return (float(m[-1]) if m else None), sil


# ---------------- склейки ----------------
def find_cuts(fr, fps, dur, min_gap=0.35):
    """Склейки = пики разницы кадров (тот же детектор, что у гейта свайпа) + начало/конец."""
    ev = R.swipe_events(fr, fps)
    cuts = [0.0]
    for t0, t1 in ev:
        t = round(float(t0), 2)              # склейка = начало рывка
        if t - cuts[-1] >= min_gap and dur - t >= min_gap:
            cuts.append(t)
    cuts.append(round(dur, 2))
    return cuts


def shot_stats(cuts):
    L = np.diff(cuts)
    if not len(L):
        return dict(plans=0)
    return dict(plans=int(len(L)), median=round(float(np.median(L)), 2), longest=round(float(L.max()), 2),
                longest_at=round(float(cuts[int(L.argmax())]), 2), shortest=round(float(L.min()), 2))


def motion(fr):
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2)) if len(fr) > 1 else np.zeros(1)
    return dict(motion_med=round(float(np.median(d)), 2), still_share=round(float((d < 0.15).mean()), 2))


# ---------------- лист ----------------
def _font(sz):
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
              '/System/Library/Fonts/Supplemental/Arial Bold.ttf']:
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def grab(mp4, t, w=216):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, t):.3f}', '-i', mp4, '-frames:v', '1',
                        '-vf', f'scale={w}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
    from io import BytesIO
    try:
        return Image.open(BytesIO(p.stdout)).convert('RGB')
    except Exception:
        return Image.new('RGB', (w, w * 16 // 9), (40, 40, 40))


def dir_gate(mp4):
    """Направление и яркость свайпа (было R14-6; своего номера в книге нет — сведения в паспорте) и яркость свайпа (tools/swipe_dir.py). Возвращает (цвет, строки)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import swipe_dir as SD
    except Exception as e:  # нет cv2 — гейт не считается, но и не врёт «зелёный»
        return 'yellow', [dict(t=0.0, col='yellow', why=f'направление свайпа не посчитано: {e}')]
    res, _ = SD.analyse(mp4)
    m = {'ok': 'green', 'yellow': 'yellow', 'red': 'red'}
    rows = []
    for c in res['cuts']:
        if c['kind'] == 'swipe':
            rows.append(dict(t=c['t'], col=m[c['level']], why='направление: ' + c['why'],
                             dx=(c['dx_before'], c['dx_after']), luma=c['luma_jump']))
        elif c['luma_jump'] > SD.LUMA_RED:
            rows.append(dict(t=c['t'], col='yellow', why=f'склейка со скачком яркости {c["luma_jump"]:.2f}', luma=c['luma_jump']))
    return m[res['gate']], rows


def plan_colors(cuts, swipe_rows, void_rows, content_rows=()):
    """Цвет каждого плана = худший из: свайп на его начале, пустота в его середине."""
    cols = []
    for i in range(len(cuts) - 1):
        c = ['green']
        for r in swipe_rows:
            if abs(r['t'] - cuts[i]) < 0.35 and i > 0:
                c.append(r['col'])
        for r in list(void_rows) + list(content_rows):
            if r.get('plan') == i + 1:
                c.append(r['col'])
        cols.append(R.worst(c))
    return cols


def sheet(mp4, cuts, cols, title, out, per_row=8, tw=216):
    tiles = []
    f = _font(18)
    for i in range(len(cuts) - 1):
        t = (cuts[i] + cuts[i + 1]) / 2
        im = grab(mp4, t, tw)
        bd = Image.new('RGB', (im.width + 12, im.height + 40), COL[cols[i]])
        bd.paste(im, (6, 6))
        d = ImageDraw.Draw(bd)
        d.text((8, im.height + 10), f'{i + 1}  {cuts[i]:.1f}–{cuts[i + 1]:.1f}', fill=(255, 255, 255), font=f)
        tiles.append(bd)
    if not tiles:
        tiles = [Image.new('RGB', (tw + 12, tw * 16 // 9 + 40), (60, 60, 60))]
    W, H = tiles[0].size
    rows = (len(tiles) + per_row - 1) // per_row
    S = Image.new('RGB', (min(len(tiles), per_row) * (W + 8) + 8, rows * (H + 8) + 56), (20, 20, 20))
    ImageDraw.Draw(S).text((10, 12), title, fill=(240, 240, 240), font=_font(24))
    for k, tl in enumerate(tiles):
        S.paste(tl, (8 + (k % per_row) * (W + 8), 48 + (k // per_row) * (H + 8)))
    S.save(out, quality=88)
    return out


# ---------------- главное ----------------
def view(mp4, out_dir, ref=None, final=None, cuts=None, analysis_fps=30):
    os.makedirs(out_dir, exist_ok=True)
    pp = probe(mp4)
    fr = frames(mp4, analysis_fps)
    cuts = cuts or find_cuts(fr, analysis_fps, pp['dur'])
    lufs, sil = loudness(mp4) if pp['audio'] else (None, [])
    sw_col, sw_rows = book_rows('mp4_swipe_same', mp4, cuts)       # П76 (было R14-1)
    vo_col, vo_rows = book_rows('mp4_void', mp4, cuts)             # П78 (было R14-3)
    co_col, co_rows = book_rows('mp4_empty', mp4, cuts)            # П75 (было R14-5)
    dr_col, dr_rows = dir_gate(mp4) if '--no-dir' not in sys.argv else ('green', [])
    gates = {'П76 свайп': sw_col, 'П78 пустота': vo_col, 'П75 пустой кадр': co_col, 'направление свайпа': dr_col}
    if final:
        gates['П79 финал'] = final_col(final)
    rf = real_fps(mp4, pp['fps'])
    tech = []
    if pp['dur'] and not (SG.LEN[0] <= pp['dur'] <= SG.LEN[1]):
        tech.append(('red', f'длина {pp["dur"]} с вне {SG.LEN[0]:g}–{SG.LEN[1]:g} (П46)'))
    if pp['fps'] >= 50 and rf < 40:
        tech.append(('red', f'файл {pp["fps"]} fps, а разных кадров только {rf} — склейка/рендер теряет кадры'))
    if lufs is not None and not (-16.5 <= lufs <= -12.5):
        tech.append(('yellow', f'громкость {lufs} LUFS, норма около -14'))
    long_sil = [s for s in sil if s[1] - s[0] > 1.2 and s[1] < pp['dur'] - 0.5]
    if long_sil:
        tech.append(('yellow', f'тишина дольше 1,2 с: {long_sil}'))
    gates['техника'] = R.worst([c for c, _ in tech] or ['green'])
    st = shot_stats(cuts)
    res = dict(file=os.path.basename(mp4), **pp, real_fps=rf, lufs=lufs, silence=sil, cuts=cuts, **st,
               **motion(fr), gates=gates, tech=[w for _, w in tech], swipes=sw_rows, void=vo_rows, content=co_rows, direction=dr_rows,
               col=R.worst(list(gates.values())))
    if ref:
        rp = probe(ref)
        rfr = frames(ref, analysis_fps)
        rc = find_cuts(rfr, analysis_fps, rp['dur'])
        res['ref'] = dict(file=os.path.basename(ref), dur=rp['dur'], real_fps=real_fps(ref, rp['fps']),
                          **shot_stats(rc), **motion(rfr), cuts=rc)
    cols = plan_colors(cuts, list(sw_rows) + list(dr_rows), vo_rows, co_rows)
    title = f'{res["file"]}  {pp["dur"]} с  планов {st.get("plans")}  медиана {st.get("median")} с  ' \
            f'fps {pp["fps"]}/{rf}  LUFS {lufs}  итог {res["col"].upper()}'
    sheet(mp4, cuts, cols, title, os.path.join(out_dir, 'viewer.jpg'))
    if ref:
        sheet(ref, res['ref']['cuts'], ['green'] * (len(res['ref']['cuts']) - 1),
              f'ОБРАЗЕЦ {res["ref"]["file"]}  планов {res["ref"]["plans"]}  медиана {res["ref"]["median"]} с',
              os.path.join(out_dir, 'viewer-ref.jpg'))
    json.dump(res, open(os.path.join(out_dir, 'viewer.json'), 'w'), ensure_ascii=False, indent=1)
    open(os.path.join(out_dir, 'viewer.md'), 'w').write(report_md(res))
    return res


def report_md(r):
    ru = {'green': 'зелёный', 'yellow': 'жёлтый (глазами)', 'red': 'КРАСНЫЙ'}
    L = [f'# {r["file"]} — итог: {ru[r["col"]]}', '',
         f'- Длина {r["dur"]} с, {r["w"]}×{r["h"]}, файл {r["fps"]} fps, разных кадров {r["real_fps"]} в секунду.',
         f'- Планов {r.get("plans")}, медиана {r.get("median")} с, самый длинный {r.get("longest")} с '
         f'(с {r.get("longest_at")} с), самый короткий {r.get("shortest")} с.',
         f'- Движение (медиана разницы кадров) {r["motion_med"]}, стоит на месте {int(r["still_share"] * 100)} % времени.',
         f'- Громкость {r["lufs"]} LUFS. Тишина: {r["silence"] or "нет"}.', '', '## Гейты']
    L += [f'- {k}: {ru[v]}' for k, v in r['gates'].items()]
    L += [f'  - {w}' for w in r['tech']]
    bad = [s for s in r['swipes'] if s['col'] != 'green'] + [v for v in r['void'] if v['col'] != 'green'] + [c for c in r.get('content', []) if c['col'] != 'green'] \
        + [d for d in r.get('direction', []) if d['col'] != 'green']
    if bad:
        L += ['', '## Что посмотреть']
        for b in bad:
            where = f'{b["t"]} с' + (f' (план {b["plan"]})' if 'plan' in b else '')
            L.append(f'- {where}: {ru[b["col"]]} — {b.get("why") or ""}')
    if 'ref' in r:
        f = r['ref']
        L += ['', f'## Рядом с образцом {f["file"]}',
              f'- Планы: у нас медиана {r.get("median")} с, у образца {f.get("median")} с.',
              f'- Движение: у нас {r["motion_med"]}, у образца {f["motion_med"]}.',
              f'- Разных кадров/с: у нас {r["real_fps"]}, у образца {f["real_fps"]}.']
    L += ['', 'Лист: viewer.jpg (рамка плана = худший гейт этого плана).']
    return '\n'.join(L) + '\n'




def passport_main(rest):
    """python3 tools/studio_viewer.py passport ролик.mp4 [--out папка] [--ref образец.mp4] [--final "фраза"] [--cuts 0,2.6,...]"""
    if not rest or rest[0].startswith('-'):
        print(passport_main.__doc__)
        return 2
    opt = lambda k: rest[rest.index(k) + 1] if k in rest and rest.index(k) + 1 < len(rest) else None
    mp4, cuts = rest[0], opt('--cuts')
    res = view(mp4, opt('--out') or os.path.splitext(mp4)[0] + '-viewer', opt('--ref'), opt('--final'),
               [float(x) for x in cuts.split(',')] if cuts else None)
    print(report_md(res))
    return 1 if res['col'] == 'red' else 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    opt = lambda k, d=None: rest[rest.index(k) + 1] if k in rest and rest.index(k) + 1 < len(rest) else d
    if cmd == 'selftest':
        return selftest()
    if cmd == 'passport':
        return passport_main(rest)
    if cmd == 'prompt':
        print(prompt(duration(rest[0]) if rest and os.path.isfile(rest[0]) else None))
        return 0
    if cmd == 'parse':
        text = open(rest[0], encoding='utf-8').read()
        dur = float(opt('--dur')) if opt('--dur') else None
        rep = parse(text, dur)
    elif cmd == 'ask':
        fps = float(opt('--fps', FPS_MIN))
        if fps < FPS_MIN:
            raise SystemExit('fps %g < %d — зритель пропустит рисованное (12 поз в секунду)' % (fps, FPS_MIN))
        model, text = ask(rest[0], fps, (opt('--model') or 'gemini-3.5-flash').split(','))
        rep = parse(text, duration(rest[0]))
        rep['model'], rep['fps'] = model, fps
    else:
        raise SystemExit('команда: passport | prompt | ask | parse | selftest')
    out = opt('--out') or tempfile.mkdtemp(prefix='viewer-')
    rep = write(out, rep, text)
    for p in rep['points']:
        print('%2d) %-17s %2d | %s | %s' % (p['n'], p['point'], p['score'], p['at'], p['why']))
    for e in rep['errors']:
        print('ОШИБКА ' + e)
    print('среднее %.2f, худший %s → %s (%s); отчёт: %s' % (rep['mean'], rep['worst'] and '%d) %d' % (rep['worst']['n'], rep['worst']['score']),
                                                           'ПРОШЁЛ' if rep['pass'] else 'НЕ ПРОШЁЛ', rep['rule'], os.path.join(out, 'report.json')))
    return 0 if rep['pass'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
