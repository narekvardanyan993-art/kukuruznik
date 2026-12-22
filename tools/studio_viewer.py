#!/usr/bin/env python3
"""Монтажёр, шаг 3 (Duet B, 19.12): GEMINI-ЗРИТЕЛЬ студии — 10 пунктов, видео не реже 5 кадров в секунду, ответ «N) балл | MM:SS | почему».

Проверка ролика студии идёт так: гейты (tools/studio_gates.py) → тестовый ролик не хуже → ЭТОТ зритель → Нарек.
Зритель НЕ заменяет гейты: он ставит баллы тому, что числом не меряется (понятно ли, интересно ли, живой ли голос).

  python3 tools/studio_viewer.py prompt ролик.mp4                         # текст запроса (для веб-Gemini руками)
  python3 tools/studio_viewer.py ask ролик.mp4 --out report/studio/ИМЯ   # на Маке: Gemini API, ключ — как у watch_video.py
  python3 tools/studio_viewer.py parse ответ.md --dur 23.9 --out report/studio/ИМЯ   # разобрать готовый ответ
  python3 tools/studio_viewer.py selftest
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


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    opt = lambda k, d=None: rest[rest.index(k) + 1] if k in rest and rest.index(k) + 1 < len(rest) else d
    if cmd == 'selftest':
        return selftest()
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
        raise SystemExit('команда: prompt | ask | parse | selftest')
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
