#!/usr/bin/env python3
"""Тесты закона роликов в сборке: python3 tools/test_build_video_gate.py
Старая сцена без meta — красная; сцена r6 с верной meta — зелёная; каждое правило календаря краснеет своим случаем."""
import copy, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_video as bv
import video_log as vl

CAL = """# КАЛЕНДАРЬ РОЛИКОВ (решение Нарека 25.11.2026) — закон для монтажа
| Ролик | Выход | Здание | Формат | Тип вопроса | Пример первой фразы |
|---|---|---|---|---|---|
| r6 | 26.11 | Ленин, пл. Республики | 01 было/стало | помнишь? | Լենինի արձանը հիշո՞ւմ ես |
| r7 | 27.11 | Погос-Петрос / «Москва» | 08 ты стоишь здесь | проходишь мимо? | Ամեն օր անցնո՞ւմ ես «Մոսկվա» կինոթատրոնի մոտով |
| r12 | 02.12 | Никольский | 04 как делается музей | знаешь, что стояло? | (G предлагает) |
"""
HOOK = 'Լենինի արձանը հիշո՞ւմ ես'
PAST = [('2026-11-24', 'r4', 'g-r4', '02', 'нет вопроса'), ('2026-11-25', 'r5', 'g-r5', '02', 'нет вопроса')]
TMP = Path(tempfile.mkdtemp(prefix='chka-gate-'))
# С33 (гейт новизны, с r29): тест не зависит от настоящей истории выходов — своя папка: настоящая библиотека + пустой журнал приёмов
(TMP / 'moves').mkdir()
shutil.copy(ROOT / 'content/moves.json', TMP / 'moves/moves.json')
(TMP / 'moves/moves-used.json').write_text('{"releases": []}', encoding='utf-8')
os.environ['CHKA_MOVES_DIR'] = str(TMP / 'moves')


def setup(past=PAST):
    cal, st = TMP / 'calendar.md', TMP / 'stats.md'
    cal.write_text(CAL, encoding='utf-8')
    rows = []
    for d, rel, f, fmt, kind in past:
        r = {k: '—' for k in vl.FIELDS}
        r.update({'дата': d, 'ролик': rel, 'файл': f, 'формат': fmt, 'тип вопроса': kind})
        rows.append(r)
    vl.write_stats(rows, st)
    os.environ['CHKA_CALENDAR'], os.environ['CHKA_STATS'] = str(cal), str(st)
    os.environ['CHKA_SCENES'] = str(TMP / 'scenes')   # прошлые сцены (для типа начала) — свои, не рабочая копия
    (TMP / 'scenes').mkdir(exist_ok=True)
    for f in (TMP / 'scenes').glob('*.json'):
        f.unlink()
    return cal, st


def scene(name, rev='HEAD'):
    """Сцена из git (не из рабочей копии: g-r* правит «G», тест от его работы не зависит); rev — версия сцены."""
    r = subprocess.run(['git', 'show', f'{rev}:content/scenes/{name}.json'], cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def r6_scene():
    """Сцена r6 в форме v3d (как у g-r6 по календарю): первый план 2,2 с — вопрос крупно, первая фраза голоса — вопрос; верная meta."""
    return copy.deepcopy({
        'name': 'g-r6', 'engine': 'remotion', 'template': 'v3d', 'vo': {'at': 0.05},
        'story': {'steps': [
            {'id': 'ask', 'at': 0, 'dur': 2.2, 'caption': 'Լենինի արձանը *հիշո՞ւմ* ես', 'vo': HOOK + '։', 'vo_say': HOOK + '։'},
            {'id': 'then', 'at': 2.2, 'dur': 3.4, 'caption': '1940՝ *Մերկուրովի* արձանը', 'vo': 'Այն կանգնած էր հրապարակում 1940-ից։'},
            {'id': 'now', 'at': 5.6, 'dur': 3.0, 'caption': 'Այսօր՝ *դատարկ* տեղ', 'vo': 'Այսօր այստեղ արձան չկա։'},
            {'id': 'motto', 'at': 8.6, 'dur': 1.6, 'caption': '*Չկա*, բայց կա', 'vo': 'Չկա, բայց կա։'},
            {'id': 'here', 'at': 10.2, 'dur': 1.6, 'caption': '*chka.am*'}]},
        'plans': [{'key': 'open', 'open': 'photo-full', 'dur': 2.2, 'src': 'repo:work/lenin/ref/a1.jpg', 'text': 'Լենինի արձանը *հիշո՞ւմ* ես'},
                  {'key': 'compare', 'dur': 3.4, 'tpos': 'high', 'src': 'repo:work/lenin/ref/a2.jpg', 'src2': 'repo:work/lenin/ref/a3.jpg', 'text': '1940՝ *Մերկուրովի* արձանը'},
                  {'key': 'push', 'dur': 1.5, 'tpos': 'high', 'src': 'repo:work/lenin/ref/a4.jpg', 'text': 'Այսօր՝ *դատարկ* տեղ'},
                  {'key': 'push', 'dur': 1.5, 'tpos': 'high', 'src': 'repo:work/lenin/ref/a5.jpg', 'text': 'Այսօր՝ *դատարկ* տեղ'},
                  {'key': 'slam', 'dur': 1.6, 'text': '*Չկա*, բայց կա'},
                  {'key': 'slam', 'dur': 1.6, 'text': '*chka.am*'}],
        'meta': {'release': 'r6', 'format': '01', 'hook_type': 'помнишь?', 'hook_text': HOOK, 'opening': 'photo-full'}})


def has(errs, word):
    assert any(word in e for e in errs), f'нет «{word}» в {errs}'


def t_old_scene_fails():
    setup()
    for name in ('pogos-story-07', 'lenin-story-01', 'pogos-03', 'wallpapers-01'):
        has(bv.gate(scene(name)), 'нет "meta"')


def t_old_scene_fails_cli():
    setup()
    p = TMP / 'pogos-story-07.json'
    p.write_text(json.dumps(scene('pogos-story-07'), ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([sys.executable, str(ROOT / 'tools/build_video.py'), str(p), '--gate-only'],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 3 and 'СТОП' in r.stderr and 'meta' in r.stderr, (r.returncode, r.stderr)


def t_r6_passes():
    setup()
    errs = bv.gate(r6_scene())
    assert errs == [], errs


def t_r6_passes_cli():
    setup()
    p = TMP / 'g-r6-ok.json'
    p.write_text(json.dumps(r6_scene(), ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([sys.executable, str(ROOT / 'tools/build_video.py'), str(p), '--gate-only'], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and 'зелёный' in r.stdout, (r.returncode, r.stdout, r.stderr)


def t_copy_of_past_fails():
    """Копия прошлого ролика (pogos-story-07: факт «Թամանյանը դեմ էր…», формат 02) с meta r6 — красная по каждому пункту."""
    setup()
    S = scene('pogos-story-07')
    S['meta'] = {'release': 'r6', 'format': '02', 'hook_type': 'помнишь?', 'hook_text': HOOK}
    e = bv.gate(S)
    has(e, 'формат 02 ≠ строке r6')
    has(e, 'уже был в одном из двух прошлых')
    has(e, 'не виден в первые 1,5 с')
    has(e, 'не звучит в первые 1,5 с')


def t_meta_fields():
    setup()
    S = r6_scene()
    S['meta'] = {'release': 'r6', 'format': '01'}
    has(bv.gate(S), 'meta.hook_type пусто')
    S = r6_scene(); S['meta']['format'] = '1'
    has(bv.gate(S), 'две цифры')
    S = r6_scene(); S['meta']['hook_type'] = 'узнаёшь?'
    has(bv.gate(S), 'не тип из календаря')


def t_calendar_row():
    setup()
    S = r6_scene(); S['meta']['release'] = 'r99'
    has(bv.gate(S), 'строки r99 в календаре нет')
    S = r6_scene(); S['meta']['format'] = '03'
    has(bv.gate(S), 'формат 03 ≠ строке r6')
    S = r6_scene(); S['meta']['hook_type'] = 'угадаешь?'
    has(bv.gate(S), 'тип вопроса «угадаешь?» ≠ строке r6')
    os.environ['CHKA_CALENDAR'] = str(TMP / 'нет.md')
    has(bv.gate(r6_scene()), 'нет календаря')


def t_repeat_format_of_two_past():
    setup(PAST[:1] + [('2026-11-25', 'r5', 'g-r5', '01', 'нет вопроса')])
    has(bv.gate(r6_scene()), 'формат 01 уже был')
    setup([('2026-11-24', 'r4', 'g-r4', '01', 'нет вопроса'), ('2026-11-25', 'r5', 'g-r5', '02', 'нет вопроса')])
    has(bv.gate(r6_scene()), 'формат 01 уже был')
    # три ролика назад — можно; пересборка самого r6 и ролики после даты выхода — не «прошлые»
    setup([('2026-11-23', 'r3', 'g-r3', '01', 'нет вопроса')] + PAST + [('2026-11-26', 'r6', 'g-r6', '01', 'помнишь?'),
                                                                     ('2026-11-27', 'r7', 'g-r7', '01', 'помнишь?')])
    assert bv.gate(r6_scene()) == []


def t_repeat_hook_type():
    setup(PAST[:1] + [('2026-11-25', 'r5', 'g-r5', '02', 'помнишь?')])
    has(bv.gate(r6_scene()), 'как у прошлого ролика')


def t_hook_not_question():
    setup()
    S = r6_scene()
    fact = 'Լենինի արձանը իջեցրին 1991-ին'
    S['meta']['hook_text'] = fact
    S['story']['steps'][0]['vo'] = S['story']['steps'][0]['vo_say'] = fact
    S['plans'][0]['text'] = fact
    has(bv.gate(S), 'не вопрос')
    S = r6_scene(); S['meta']['hook_text'] = 'Գիտե՞ս՝ ինչ կար այստեղ'
    has(bv.gate(S), 'по словам — вопрос «знаешь, что стояло?»')


def t_hook_not_seen():
    setup()
    S = r6_scene()
    S['plans'][0]['text'] = '1940՝ *Մերկուրովի* արձանը'
    S['plans'][1]['text'] = HOOK  # второй план начинается на 2,2 с
    has(bv.gate(S), 'не виден в первые 1,5 с')


def t_hook_not_heard():
    setup()
    S = r6_scene()
    S['story']['steps'][0]['vo'] = S['story']['steps'][0]['vo_say'] = 'Հազարավոր երևանցիներ հավաքվեցին։'
    has(bv.gate(S), 'не звучит в первые 1,5 с')
    S = r6_scene(); S['vo']['at'] = 1.6
    has(bv.gate(S), 'голос начинается на 1.6 с')
    S = r6_scene(); S['story']['steps'] = []
    has(bv.gate(S), 'нет story.steps')


def t_old_template_captions():
    """Сцена без plans (подписи шагов): вопрос в подписи и голосе первого шага — зелёная, во втором шаге (3 с) — красная."""
    setup()
    S = scene('lenin-story-01')
    assert not S.get('plans')
    st = S['story']['steps']
    st[0]['caption'], st[0]['vo'] = 'Լենինի արձանը *հիշո՞ւմ* ես', HOOK
    st[0].pop('vo_say', None)
    t_end = st[-1]['at'] + st[-1]['dur']
    for s in st:   # 26.11: девиз в голосе ровно один раз — у lenin-story-01 он уже в последнем шаге, ниже ставим свой шаг девиза
        for k in ('vo', 'vo_say'):
            if s.get(k) and 'Չկա, բայց կա' in s[k]:
                s[k] = s[k].replace('Չկա, բայց կա', '').strip(' ։,՝') or 'Այսօր այստեղ արձան չկա'
    st += [{'id': 'motto', 'at': t_end, 'dur': 1.6, 'caption': '*Չկա*, բայց կա', 'vo': 'Չկա, բայց կա։'},
           {'id': 'here', 'at': t_end + 1.6, 'dur': 1.6, 'caption': '*chka.am*'}]
    S['meta'] = {'release': 'r6', 'format': '01', 'hook_type': 'помнишь?', 'hook_text': HOOK}
    assert bv.gate(S) == [], bv.gate(S)
    st[0]['caption'], st[0]['vo'], st[1]['caption'], st[1]['vo'] = 'другое', 'другое', HOOK, HOOK
    e = bv.gate(S)
    has(e, 'не виден'); has(e, 'не звучит')


FIX = ROOT / 'tools/test_fixtures'


def t_law_old_r6_fails_all_three():
    """Старая g-r6 (снимок tools/test_fixtures/g-r6-old*): красная по финалу, читаемости и пустоте — в сообщениях номера планов и секунда."""
    setup()
    S = json.loads((FIX / 'g-r6-old.json').read_text(encoding='utf-8'))
    has(bv.law_final(S), 'девиза «Չկա, բայց կա» нет в тексте на экране')
    rd = bv.law_readable(S)
    has(rd, 'план 2'); has(rd, 'план 4'); has(rd, 'план 6'); has(rd, 'поверх картинки')
    e = bv.law_empty(FIX / 'g-r6-old-low.mp4', S)
    assert e and 'секунда' in e[0] and 'пустой бумаги' in e[0], e
    has(bv.gate(S), 'финал'); has(bv.gate(S), 'читаемость')
    p = TMP / 'g-r6-old.json'
    p.write_text(json.dumps(S, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([sys.executable, str(ROOT / 'tools/build_video.py'), '--empty-check', str(FIX / 'g-r6-old-low.mp4'), str(p)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 6 and 'секунда' in r.stderr, (r.returncode, r.stderr)


def t_law_final():
    setup()
    assert bv.law_final(r6_scene()) == []
    S = r6_scene(); S['plans'][-2]['text'] = 'Այսօր՝ *դատարկ* տեղ'
    has(bv.law_final(S), 'нет в тексте на экране')
    S = r6_scene(); S['plans'][-1]['text'] = '*Չկա*, բայց կա'          # девиз и chka.am — не отдельным экраном
    e = bv.law_final(S); has(e, 'без chka.am')
    S = r6_scene(); S['story']['steps'][3]['vo'] = 'Այսօր այստեղ դատարկ է։'
    has(bv.law_final(S), 'не звучит')
    S = r6_scene(); S['plans'][-1]['dur'] = 0.5
    has(bv.law_final(S), 'меньше 1 с')


def t_law_final_early_motto():
    """Девиз в середине ролика, а не в последних ~3 с — красная."""
    setup()
    S = r6_scene()
    S['plans'].insert(0, S['plans'].pop(-2))
    has(bv.law_final(S), 'девиз должен стоять в последних')


def t_law_readable():
    setup()
    S = r6_scene()
    S['plans'][1].update(key='iris', src='repo:a.webp', tpos='low')          # рамка TALL y 560–1500, текст low y 1110–1425
    has(bv.law_readable(S), 'поверх картинки')
    S['plans'][1]['tpos'] = 'high'                                          # выше рамки — зелёная
    assert bv.law_readable(S) == [], bv.law_readable(S)
    S['plans'][1].update(box=[190, 700, 890, 1000], tpos=[123, 1110, 827, 1425])   # свой box, текст ниже — зелёная
    assert bv.law_readable(S) == []
    S['plans'][1]['box'] = 'bleed'
    has(bv.law_readable(S), 'поверх картинки')


def t_law_sheet_2511_split_text_over_photo():
    """Лист r6 25.11, шаг 6: рамка разреза стоит ниже плашки (статика зелёная), но части разъезжаются — верхнее фото
    наезжает на плашку «Մարմինը՝ բակ…» (снимок сцены tools/test_fixtures/g-r6-sheet-2511.json). Проверка по времени ловит."""
    setup()
    S = json.loads((FIX / 'g-r6-sheet-2511.json').read_text(encoding='utf-8'))
    rd = bv.law_readable(S)
    has(rd, 'план 6 «split»'); has(rd, 'наезжает на картинку')
    assert not any('план 6' in e and 'лежит поверх' in e for e in rd), rd   # статикой не видно — ловит именно движение
    # подписи частей — фишки в щели; щель меньше фишки (gap 5) — фишка на фото, красная
    S['plans'][5].update(box=[190, 700, 890, 1640], gap=5)
    has(bv.law_readable(S), 'фишка-подпись')
    S['plans'][5].update(gap=60)
    assert not [e for e in bv.law_readable(S) if 'план 6' in e], bv.law_readable(S)


def _rects_mp4(S, d, pale_sky):
    """mp4 108×192 4 к/с по геометрии шаблона: бумага, картинки — прямоугольники (верх — бледное «небо» цвета бумаги, как акварель)."""
    from PIL import Image, ImageDraw
    d.mkdir(exist_ok=True)
    for f in bv.frame_rects(S)['frames']:
        im = Image.new('RGB', (1080, 1920), (239, 226, 198))
        g = ImageDraw.Draw(im)
        for r in f['pics']:
            mid = (r[1] + r[3]) / 2 if pale_sky else r[1]
            g.rectangle([r[0], r[1], r[2], mid], fill=(236, 228, 205))
            g.rectangle([r[0], mid, r[2], r[3]], fill=(90, 110, 80))
        im.resize((108, 192)).save(d / f'{round(f["t"] * 4):04d}.png')
    mp4 = d / 'v.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '4', '-i', str(d / '%04d.png'), '-pix_fmt', 'yuv420p', '-c:v', 'libx264', str(mp4)], check=True, env=bv._env())
    return mp4


def t_law_sheet_2511_stack_empty():
    """Лист r6 25.11, шаг 7: стопка мелких карточек, пол-кадра бумаги. Старая проверка мерила весь кадр по цвету —
    красное сплошь 0–22,8 с (светлое небо рисунка = «бумага»), плохой кадр от хорошего не отличался. Теперь: поле контента
    минус картинки и место текста этого момента."""
    setup()
    S = json.loads((FIX / 'g-r6-sheet-2511.json').read_text(encoding='utf-8'))
    e = bv.law_empty(_rects_mp4(S, TMP / 'stack-old', True), S)
    # красное — стопка, не весь ролик. 28.11 (пункт 3, порог 1/4 вместо 1/3): краснеет и щель разреза split (план 6, 25 % ~1 с) — разрез
    # в новых роликах запрещён (R24), щель между частями — и правда пустая бумага; остальные планы зелёные
    assert any('план 7 «stack»' in x for x in e) and all('план 7 «stack»' in x or 'план 6 «split»' in x for x in e), e
    S['plans'][6].update(boxes=[[145, 555, 865, 1455], [180, 695, 900, 1595], [215, 835, 935, 1735]], times=[0, 2.15, 3.5])
    e = bv.law_empty(_rects_mp4(S, TMP / 'stack-new', True), S)    # лесенка крупных карточек (как в новой g-r6) — стопка зелёная
    assert not [x for x in e if 'план 7' in x] and all('план 6 «split»' in x for x in e), e


def _color_mp4(parts, out):
    """parts: [(цвет, с)] → mp4 108×192 4 к/с."""
    ins, fc = [], ''
    for i, (c, d) in enumerate(parts):
        ins += ['-f', 'lavfi', '-i', f'color=c={c}:s=108x192:r=4:d={d}']
        fc += f'[{i}:v]'
    subprocess.run(['ffmpeg', '-y', '-v', 'error'] + ins + ['-filter_complex', fc + f'concat=n={len(parts)}:v=1[v]', '-map', '[v]',
                                                            '-pix_fmt', 'yuv420p', '-c:v', 'libx264', str(out)], check=True, env=bv._env())


def t_law_empty():
    setup()
    d = TMP / 'empty'; d.mkdir(exist_ok=True)
    ok = d / 'full.mp4'
    _color_mp4([('0x335577', 5)], ok)
    assert bv.law_empty(ok, r6_scene()) == []
    bad = d / 'gap.mp4'
    _color_mp4([('0x335577', 2), ('0xefe2c6', 1.5), ('0x335577', 2)], bad)
    e = bv.law_empty(bad)
    assert len(e) == 1 and 'секунда 2' in e[0], e
    short = d / 'short.mp4'
    _color_mp4([('0x335577', 2), ('0xefe2c6', 0.5), ('0x335577', 2)], short)    # ≤ 0,7 с — можно (28.11, пункт 3: было ≤ 1 с)
    assert bv.law_empty(short) == []
    mid = d / 'mid.mp4'
    _color_mp4([('0x335577', 2), ('0xefe2c6', 0.75), ('0x335577', 2)], mid)     # 0,75 с — по старому порогу (1 с) зелёная, теперь красная
    e = bv.law_empty(mid)
    assert len(e) == 1 and 'секунда 2' in e[0], e
    # экран chka.am в конце — исключение
    fin = d / 'fin.mp4'
    _color_mp4([('0x335577', 4), ('0xefe2c6', 1.6)], fin)
    S = r6_scene(); S['plans'] = [{'key': 'a', 'dur': 4.0}, {'key': 'slam', 'dur': 1.6, 'text': '*chka.am*'}]
    assert bv.law_empty(fin, S) == [] and bv.law_empty(fin) != []


def _share_mp4(share, sec, out):
    """mp4 108×192 4 к/с: в поле контента (EMPTY_ZONE) доля share — ровная бумага сверху, остальное — «картинка»."""
    from PIL import Image, ImageDraw
    d = out.with_suffix(''); d.mkdir(exist_ok=True)
    x0, y0, x1, y1 = bv.EMPTY_ZONE
    im = Image.new('RGB', (1080, 1920), (51, 85, 119))
    ImageDraw.Draw(im).rectangle([x0, y0, x1, y0 + (y1 - y0) * share], fill=(239, 226, 198))
    for k in range(int(sec * 4)):
        im.resize((108, 192)).save(d / f'{k:04d}.png')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '4', '-i', str(d / '%04d.png'), '-pix_fmt', 'yuv420p', '-c:v', 'libx264', str(out)], check=True, env=bv._env())
    return out


def t_law_empty_quarter():
    """28.11, пункт 3 «пустота»: порог строже — бумаги > 1/4 поля дольше 0,7 с красное (было 1/3 и 1 с). 30 % поля 2 с — по старому
    порогу зелёное, теперь красное; 20 % — зелёное."""
    setup()
    d = TMP / 'quarter'; d.mkdir(exist_ok=True)
    e = bv.law_empty(_share_mp4(0.30, 2, d / 'q30.mp4'))
    assert len(e) == 1 and 'порог 25%' in e[0], e
    assert bv.law_empty(_share_mp4(0.20, 2, d / 'q20.mp4')) == []


def t_build_mjs_direct_fails():
    """Прямой запуск build.mjs без проверки закона падает (код 3); со сценой без meta — тоже."""
    p = TMP / 'pogos-story-07.json'
    p.write_text(json.dumps(scene('pogos-story-07'), ensure_ascii=False), encoding='utf-8')
    env = dict(os.environ); env.pop('CHKA_LAW_OK', None)
    for extra in ([], ['--check']):
        r = subprocess.run(['node', str(ROOT / 'content/remotion/build.mjs'), str(p)] + extra, cwd=ROOT, capture_output=True, text=True, env=env)
        assert r.returncode == 3 and 'закон роликов' in r.stderr, (r.returncode, r.stderr[-300:])
    r = subprocess.run(['node', str(ROOT / 'content/remotion/build.mjs'), '--stdin'], cwd=ROOT, input='{}', capture_output=True, text=True, env=env)
    assert r.returncode == 3, r.returncode


def t_log_after_build():
    """video_log.add: строка r6 по дате календаря; пересборка обновляет ту же строку; r7 после r6 видит его прошлым."""
    _, st = setup()
    p = TMP / 'g-r6.json'
    p.write_text(json.dumps(r6_scene(), ensure_ascii=False), encoding='utf-8')
    vl.add(p, TMP / 'нет.mp4'); vl.add(p, TMP / 'нет.mp4')
    rows = vl.read_stats(st)
    r6 = [r for r in rows if r['ролик'] == 'r6']
    assert len(r6) == 1 and r6[0]['дата'] == '2026-11-26' and r6[0]['формат'] == '01' and r6[0]['тип вопроса'] == 'помнишь?', rows
    assert rows[-1]['ролик'] == 'r6' and len(rows) == 3, rows
    S7 = r6_scene()
    S7['meta'] = {'release': 'r7', 'format': '01', 'hook_type': 'помнишь?', 'hook_text': HOOK}
    e = bv.gate(S7)
    has(e, 'формат 01 уже был'); has(e, 'как у прошлого ролика')


def t_hook_kind():
    assert vl.hook_kind('Կուկուռուզնիկը հիշո՞ւմ ես') == 'помнишь?'
    assert vl.hook_kind('Ամեն օր անցնո՞ւմ ես «Մոսկվա» կինոթատրոնի մոտով') == 'проходишь мимо?'
    assert vl.hook_kind('Կգուշակե՞ս՝ ինչ էր կանգնած այստեղ') == 'угадаешь?'
    assert vl.hook_kind('Գիտե՞ս՝ ինչ կար Շահումյանի հրապարակում') == 'знаешь, что стояло?'
    assert vl.hook_kind('Ուզո՞ւմ ես քո անունը մնա հին Երևանում') == 'хочешь?'
    assert vl.hook_kind('Այս երկաթե դուռը բերդից էր։') == vl.NO_Q
    assert vl.fmt_code('01 было/стало') == '01' and vl.fmt_code('06-zagadka') == '06' and vl.fmt_code('tour') == '?'


def t_real_calendar_rows():
    """Настоящий календарь (если есть на этой машине): у каждой строки формат 01–10 и тип из списка или «нет вопроса» (07.12: r21, V2)."""
    os.environ.pop('CHKA_CALENDAR', None)
    p = vl.calendar_path()
    if not p.exists():
        print('  (нет _private/content-calendar.md — пропуск)')
        return
    cal = vl.read_calendar(p)
    assert 'r6' in cal and cal['r6']['format'] == '01' and cal['r6']['hook_type'] == 'помнишь?', cal.get('r6')
    for r in cal.values():
        assert r['format'] != '?' and r['hook_type'] in vl.HOOK_TYPES + [vl.NO_Q] + vl.HOOK_KINDS and r['date'], r   # с r26 — тип крючка (закон 10.12)   # «нет вопроса» — r21 (07) и V2


# ---------- обложка (25.11: лист кадров ушёл обложкой на Pinterest) ----------
def _cover_scene():
    S = r6_scene()
    S['plans'][0].update(src='repo:tests/lenin/frames/lenin_1_bg.webp', src2='repo:tests/lenin/frames/lenin_1.webp')
    return S


def t_cover_make():
    """Обложка 1080×1920 JPEG; рисунок — не подложка *_bg."""
    from PIL import Image
    S = _cover_scene()
    assert bv.cover_src(S, S['meta']).name == 'lenin_1.webp', bv.cover_src(S, S['meta'])
    p = bv.make_cover(S, out=TMP / 'g-r6-cover.jpg')
    with Image.open(p) as im:
        assert im.size == (1080, 1920) and im.format == 'JPEG', (im.size, im.format)


def t_cover_meta_from_calendar():
    """Сцена без meta (как g-r6 у «G» в работе) — вопрос обложки из строки календаря по имени g-rN."""
    setup()
    S = _cover_scene(); S.pop('meta')
    m = bv.cover_meta(S, 'content/scenes/g-r6.json')
    assert m['release'] == 'r6' and m['hook_text'] == HOOK, m
    S['name'] = 'g-r12'   # «(G предлагает)» — готовой фразы нет → стоп, а не обложка без вопроса
    try:
        bv.cover_meta(S); assert False, 'r12 без фразы должен остановить'
    except SystemExit:
        pass


def _mp4(img, out):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-loop', '1', '-i', str(img), '-t', '0.5', '-r', '30', '-pix_fmt', 'yuv420p',
                    '-c:v', 'libx264', '-crf', '18', str(out)], check=True, env=bv._env())


def t_publish_check():
    """Без -cover.jpg — красный; sheet / check / tiktok в имени — красный; первый кадр не обложка — красный; иначе зелёный."""
    from PIL import Image
    d = TMP / 'pub'; d.mkdir(exist_ok=True)
    S = _cover_scene(); S['name'] = 'g-r9'
    cov = bv.make_cover(S, out=d / 'g-r9-cover.jpg')
    mp4 = d / 'g-r9.mp4'
    _mp4(cov, mp4)
    assert bv.publish_check(mp4, cov) == [], bv.publish_check(mp4, cov)
    has(bv.publish_check(d / 'g-r8.mp4'), 'нет обложки')
    for bad in ('g-r9-sheet.jpg', 'g-r9-tiktok.jpg', 'g-r9-check.jpg'):
        Image.open(cov).save(d / bad)
        has(bv.publish_check(mp4, d / bad), 'служебный файл')
    Image.open(cov).resize((1080, 1350)).save(d / 'g-r9-cover-small.jpg')
    has(bv.publish_check(mp4, d / 'g-r9-cover-small.jpg'), 'нужна ровно g-r9-cover.jpg')
    gray = d / 'gray.png'; Image.new('RGB', (1080, 1920), (90, 90, 90)).save(gray)
    mp4b = d / 'g-r7.mp4'; _mp4(gray, mp4b)
    Image.open(cov).save(d / 'g-r7-cover.jpg')
    has(bv.publish_check(mp4b), '≠ обложке')
    r = subprocess.run([sys.executable, str(ROOT / 'tools/build_video.py'), '--publish-check', str(mp4b)], capture_output=True, text=True)
    assert r.returncode == 4 and 'не публикуется' in r.stderr, (r.returncode, r.stderr)
    # имя сцены вместо mp4 (и в любом порядке с флагом) — не теряется
    for args in (['--publish-check', str(TMP / 'g-r99.json')], [str(TMP / 'g-r99.json'), '--publish-check']):
        r = subprocess.run([sys.executable, str(ROOT / 'tools/build_video.py')] + args, capture_output=True, text=True)
        assert 'content/scenes/.json' not in r.stderr and 'g-r99.mp4' in r.stderr, (args, r.stderr)
    r = subprocess.run([sys.executable, str(ROOT / 'tools/build_video.py'), '--publish-check'], capture_output=True, text=True)
    assert r.returncode == 4 and 'нужен' in r.stderr, (r.returncode, r.stderr)


# ---------- 26.11: голос в своей скорости, каждая фраза — один раз ----------
SR = 16000


def _wav(path, x):
    import numpy as np, wave
    y = (np.clip(x, -1, 1) * 32000).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())


def _word(k, dur=0.7):
    """Синтетическое «слово» k: своя траектория двух формант + шум согласной — у разных k звучание разное."""
    import numpy as np
    rng = np.random.default_rng(100 + k)
    t = np.arange(int(dur * SR)) / SR
    f1 = 300 + 500 * rng.random() + 300 * rng.random() * np.sin(2 * np.pi * (0.6 + rng.random()) * t)
    f2 = 1200 + 1500 * rng.random() + 600 * rng.random() * t / dur
    x = 0.4 * np.sin(2 * np.pi * np.cumsum(f1) / SR) + 0.25 * np.sin(2 * np.pi * np.cumsum(f2) / SR)
    x[: int(0.08 * SR)] += 0.3 * rng.standard_normal(int(0.08 * SR))
    env = np.minimum(1, np.minimum(t / 0.03, (dur - t) / 0.05))
    return x * env


def _speech(order, gap=0.35):
    import numpy as np
    parts = [np.zeros(int(0.2 * SR))]
    for k in order:
        parts += [_word(k), np.zeros(int(gap * SR))]
    parts.append(np.zeros(int(0.6 * SR)))
    return np.concatenate(parts)


def _vn(mix, voice, at=0.0, frm=0.0, dur=None):
    args = [sys.executable, str(ROOT / 'content/remotion/voice_natural.py'), str(mix), str(voice), str(at), str(frm), '-']
    if dur:
        args.append(str(dur))
    r = subprocess.run(args, capture_output=True, text=True, env=bv._env())
    return json.loads(r.stdout.strip().split('\n')[-1])


def t_voice_repeat():
    """Генератор повторил фразу (r6, дубль 20:01: девиз дважды) — красное; те же слова без повтора — зелёное."""
    d = TMP / 'vn'; d.mkdir(exist_ok=True)
    ok, bad = d / 'ok.wav', d / 'rep.wav'
    _wav(ok, _speech([1, 2, 3, 4, 5, 6]))
    _wav(bad, _speech([1, 2, 3, 4, 5, 6, 6]))
    a = _vn(ok, ok)
    assert a['errors'] == [], a['errors']
    b = _vn(bad, bad)
    has(b['errors'], 'звучат дважды')


def t_voice_tempo_and_cuts():
    """Голос ускорен (atempo 1,1) или из него вырезана пауза — красное; тот же голос со сдвигом vo.at — зелёное."""
    import numpy as np
    d = TMP / 'vn'; d.mkdir(exist_ok=True)
    v = _speech([1, 2, 3, 4, 7, 9, 13])     # синтетические слова с попарным расстоянием ≥ 1,5 (не «похожие»)
    vf = d / 'voice.wav'; _wav(vf, v)
    good = d / 'good.wav'; _wav(good, np.concatenate([np.zeros(int(0.05 * SR)), v]))
    r = _vn(good, vf, at=0.05)
    assert r['errors'] == [] and abs(r['tempo'] - 1) < 0.004, r
    fast = d / 'fast.wav'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(good), '-af', 'atempo=1.1', str(fast)], check=True, env=bv._env())
    has(_vn(fast, vf, at=0.05)['errors'], 'темп голоса')
    i = int((0.2 + 3 * 0.7 + 3 * 0.35 + 0.05) * SR)      # середина паузы после 3-го слова
    cut = d / 'cut.wav'; _wav(cut, np.concatenate([np.zeros(int(0.05 * SR)), v[:i], v[i + int(0.25 * SR):]]))
    has(_vn(cut, vf, at=0.05)['errors'], 'резан')


def t_voice_cut_at_end():
    """Ролик кончается раньше последнего слова (r6: девиз до 24,86 с при ролике 24,95) — красное."""
    d = TMP / 'vn'; d.mkdir(exist_ok=True)
    v = _speech([1, 2, 3])
    vf = d / 'end.wav'; _wav(vf, v)
    end_word = 0.2 + 3 * 0.7 + 2 * 0.35
    has(_vn(vf, vf, dur=end_word + 0.1)['errors'], 'обрезан в конце')
    assert not any('обрезан' in e for e in _vn(vf, vf, dur=end_word + 0.5)['errors'])


def t_motto_once_in_voice():
    """Девиз в тексте голоса дважды — красное (закон финала)."""
    S = r6_scene()
    S['story']['steps'][2]['vo'] = 'Չկա, բայց կա։'
    has(bv.law_final(S), 'в тексте голоса 2 раза')


def t_voice_publish():
    """--publish-check без зелёного -voice.json того же mp4 — красное."""
    d = TMP / 'pubv'; d.mkdir(exist_ok=True)
    mp4 = d / 'g-r98.mp4'; mp4.write_bytes(b'mp4-1')
    old_out = bv.OUT
    bv.OUT = d
    try:
        has(bv.voice_publish_errors(mp4), 'голос не проверен')
        (d / 'g-r98-voice.json').write_text(json.dumps({'verdict': 'green', 'sha1': bv._sha1(mp4), 'errors': []}), encoding='utf-8')
        assert bv.voice_publish_errors(mp4) == []
        mp4.write_bytes(b'mp4-2')
        has(bv.voice_publish_errors(mp4), 'от другой сборки')
        (d / 'g-r98-voice.json').write_text(json.dumps({'verdict': 'red', 'sha1': bv._sha1(mp4), 'errors': ['темп голоса ×1.027']}), encoding='utf-8')
        has(bv.voice_publish_errors(mp4), 'темп голоса')
    finally:
        bv.OUT = old_out


def t_pron_publish():
    """Пункт 9 починки монтажа (29.11): у r11+ цифры в голосе пишутся словами, озвучка совпадает со словарём — иначе --publish-check красный."""
    import vo_eleven as VE
    d = TMP / 'pron'; (d / 'content/vo').mkdir(parents=True, exist_ok=True); (d / 'content/scenes').mkdir(parents=True, exist_ok=True)
    (d / 'content/vo/g-r96.txt').write_text('Սա 1931-ին էր։ [pause] ԽՍՀՄ-ում։ [pause] Չկա, բայց կա։\n', encoding='utf-8')
    mp4 = d / 'g-r96.mp4'; mp4.write_bytes(b'x')
    old = bv.ROOT, VE.REPO
    bv.ROOT, VE.REPO = d, str(d)
    try:
        err, watch = bv.pron_errors('g-r96')
        assert err == [], err                                    # цифры и ԽՍՀՄ код переводит сам
        ph = VE.spoken_phrases('g-r96')[0]
        assert 'հազար ինը հարյուր երեսունմեկ' in ph[0] and 'Խորհրդային Միությունում' in ph[1], ph
        rec = d / 'content/vo/g-r96-pron.json'
        rec.write_text(json.dumps({'spoken_sha1': VE.spoken_sha1(ph)}), encoding='utf-8')
        assert bv.pron_errors('g-r96')[0] == []
        rec.write_text(json.dumps({'spoken_sha1': 'старый'}), encoding='utf-8')   # словарь/текст менялись после озвучки
        has(bv.pron_errors('g-r96')[0], 'переозвучить')
        has(bv.pron_publish_errors(mp4), 'переозвучить')
        assert bv.pron_publish_errors(d / 'g-r10.mp4') == []     # r10 и старше — без проверки
        rec.unlink()
        (d / 'content/vo/g-r96.txt').write_text('Սա 12345678-ը և ABC։ [pause] Չկա, բայց կա։\n', encoding='utf-8')
        has(bv.pron_errors('g-r96')[0], 'цифры в тексте голоса')    # число > 999 999 код не переводит — красное
        has(bv.pron_errors('g-r96')[0], 'латиница')
    finally:
        bv.ROOT, VE.REPO = old


def t_motion_publish():
    """Пункт 4 починки монтажа (29.11): --publish-check у r11+ — отчёт текста без motion_checked ≥ 4 или с красным движением — стоп."""
    d = TMP / 'pubm'; d.mkdir(exist_ok=True)
    mp4 = d / 'g-r97.mp4'; mp4.write_bytes(b'mp4')
    f = d / 'g-r97-textaudit.json'
    f.write_text(json.dumps({'verdict': 'green', 'frame_checked': 2, 'groups': []}), encoding='utf-8')
    has(bv.text_publish_errors(mp4), 'движение фото не проверено')
    # с пункта 7 (29.11) зелёный r11+ — ещё и с проверкой живого фона (метка + зелёный bgcheck)
    f.write_text(json.dumps({'verdict': 'green', 'frame_checked': 2, 'motion_checked': 4, 'backdrop_checked': 7, 'groups': []}), encoding='utf-8')
    (d / 'g-r97-bgcheck.json').write_text(json.dumps({'verdict': 'green', 'stills': [], 'errors': []}), encoding='utf-8')
    assert bv.text_publish_errors(mp4) == []
    f.write_text(json.dumps({'verdict': 'red', 'frame_checked': 2, 'motion_checked': 4, 'groups': [
        {'k': 'motion-pan-x', 'what': 'движение: проезд вбок внутри рамки', 's': 'plan3 · c_now_2012.jpg', 'from': 7.6, 'to': 9.2, 'over': 132}]}), encoding='utf-8')
    has(bv.text_publish_errors(mp4), 'движение фото: движение: проезд вбок')
    # старые ролики (до r11) без метки — как раньше
    old = d / 'g-r10.mp4'; old.write_bytes(b'mp4')
    (d / 'g-r10-textaudit.json').write_text(json.dumps({'verdict': 'green', 'groups': []}), encoding='utf-8')
    assert bv.text_publish_errors(old) == []


def t_backdrop_publish():
    """Пункт 7 починки монтажа (29.11): --publish-check у r11+ — без backdrop_checked ≥ 7, без bgcheck или с красным «фон как бумага» — стоп."""
    d = TMP / 'pubb'; d.mkdir(exist_ok=True)
    mp4 = d / 'g-r96.mp4'; mp4.write_bytes(b'mp4')
    f = d / 'g-r96-textaudit.json'
    ok = {'verdict': 'green', 'frame_checked': 2, 'motion_checked': 4, 'groups': []}
    f.write_text(json.dumps(ok), encoding='utf-8')
    has(bv.text_publish_errors(mp4), 'живой фон не проверен')
    f.write_text(json.dumps(dict(ok, backdrop_checked=7)), encoding='utf-8')
    has(bv.text_publish_errors(mp4), 'bgcheck')
    bg = d / 'g-r96-bgcheck.json'
    bg.write_text(json.dumps({'verdict': 'red', 'errors': ['фон как бумага: fill/marks на 19.4 с — 41 %']}), encoding='utf-8')
    has(bv.text_publish_errors(mp4), 'фон как бумага')
    bg.write_text(json.dumps({'verdict': 'green', 'errors': []}), encoding='utf-8')
    assert bv.text_publish_errors(mp4) == []
    # классификатор «бумага» — тот же, что у пустоты: ровная бумага ≈ 1, тёмная заливка ≈ 0
    from PIL import Image
    for col, want in (((239, 226, 198), lambda v: v > 0.95), ((120, 90, 60), lambda v: v < 0.05)):
        p = d / f'bg-{col[0]}.png'; Image.new('RGB', (1080, 1920), col).save(p)
        v = bv.paper_share(p)
        assert want(v), (col, v)
    # старые ролики (до r11) без метки — как раньше
    old = d / 'g-r10.mp4'; old.write_bytes(b'mp4')
    (d / 'g-r10-textaudit.json').write_text(json.dumps({'verdict': 'green', 'groups': []}), encoding='utf-8')
    assert bv.text_publish_errors(old) == []


def t_build_no_squeeze():
    """Сборка больше не режет паузы и не ускоряет голос: vo.max_gap / vo.max_tempo — красный R12 (build.mjs --check)."""
    src = (ROOT / 'content/remotion/build.mjs').read_text(encoding='utf-8')
    assert 'vo-squeezed' not in src and 'max_tempo ?? 1.12' not in src, 'в build.mjs снова режут/ускоряют голос'
    S = json.loads((ROOT / 'content/scenes/g-r7.json').read_text(encoding='utf-8'))
    S['vo']['max_gap'] = 0.25
    f = TMP / 'g-r7.json'; f.write_text(json.dumps(S, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run(['node', str(ROOT / 'content/remotion/build.mjs'), str(f), '--check'], capture_output=True, text=True, cwd=ROOT,
                       env=dict(bv._env(), CHKA_LAW_OK='1'))
    assert r.returncode != 0 and 'vo.max_gap запрещён' in (r.stdout + r.stderr), (r.returncode, r.stdout[-600:])


# ---------- 27.11: правила 7–9 — начало, повторы картинок, доля рисунков, архив ----------
def _past_scene(name, opening=None, plans=None):
    S = {'name': name, 'plans': plans or [{'key': 'iris', 'dur': 2, 'src': 'repo:tests/x/frames/a.webp'}]}
    if opening:
        S['meta'] = {'opening': opening}
    (TMP / 'scenes' / f'{name}.json').write_text(json.dumps(S, ensure_ascii=False), encoding='utf-8')


def t_r9_now_fails():
    """Нынешний r9 (плашка + рисунок в рамке, один дед в 4 планах, 63 % рисунков, архива нет) — красный по каждому из правил 7–9."""
    setup()
    S = scene('g-r9', '8463fd8')   # r9 до переделки 01.12 (eda709f: r9 пересобран по правилам 7–9 — в HEAD он уже зелёный)
    e = bv.law_opening(S, []) + bv.law_pictures(S)
    has(e, 'meta.opening')
    has(e, 'один файл tests/surb-nikolay/frames/nikolay_d.webp в 4 планах')
    has(e, 'рисованных кадров')
    has(e, 'разных архивных фото')


def t_opening_six_types():
    """Каждый из шести типов с верным первым планом — зелёный; не тот приём / рисунок в первом плане / неизвестный тип — красный."""
    setup()
    first = {'photo-full': ({'key': 'open', 'open': 'photo-full'}, 'work/x/ref/a.jpg'),
             'clipping': ({'key': 'open', 'open': 'clipping'}, 'work/x/ref/newspaper-1.jpg'),
             'phone': ({'key': 'screen'}, 'content/raw/site-tour-01.mp4'),
             'map': ({'key': 'open', 'open': 'map'}, 'work/x/ref/map-yerevan.jpg'),
             'hands': ({'key': 'open', 'open': 'hands'}, 'work/x/ref/a.jpg'),
             'split': ({'key': 'split'}, 'work/x/ref/a.jpg')}
    assert len(first) >= 6
    for op, (p, f) in first.items():
        S = {'meta': {'opening': op}, 'plans': [dict(p, dur=2, src='repo:' + f)]}
        assert bv.law_opening(S, []) == [], (op, bv.law_opening(S, []))
        other = {'meta': {'opening': op}, 'plans': [{'key': 'iris', 'dur': 2, 'src': 'repo:' + f}]}
        has(bv.law_opening(other, []), 'первый план')
        drawn = {'meta': {'opening': op}, 'plans': [dict(p, dur=2, src='repo:tests/x/frames/a.webp')]}
        has(bv.law_opening(drawn, []), 'рисованный кадр в первом плане')
    has(bv.law_opening({'meta': {'opening': 'рамка'}, 'plans': [{'key': 'iris', 'dur': 2}]}, []), 'meta.opening')


def t_opening_repeat_two_past():
    """Тип начала как у одного из двух прошлых (объявленный или по первому плану старой сцены) — красный; у третьего назад — можно."""
    setup()
    r = [{'дата': '2026-11-24', 'ролик': 'r4', 'файл': 'g-r4'}, {'дата': '2026-11-25', 'ролик': 'r5', 'файл': 'g-r5'}]
    _past_scene('g-r4', 'photo-full')
    _past_scene('g-r5', 'clipping')
    S = r6_scene()
    has(bv.law_opening(S, r), 'тип начала «photo-full» — как у ролика 2026-11-24 g-r4')
    _past_scene('g-r4', None, [{'key': 'open', 'open': 'photo-full', 'dur': 2, 'src': 'repo:work/x/ref/a.jpg'}])   # без meta — по первому плану
    has(bv.law_opening(S, r), 'как у ролика 2026-11-24 g-r4')
    _past_scene('g-r4', 'map')
    _past_scene('g-r3', 'photo-full')
    assert bv.law_opening(S, [{'дата': '2026-11-23', 'ролик': 'r3', 'файл': 'g-r3'}] + r) == []
    _past_scene('g-r5', 'photo-full')
    has(bv.gate(S), 'как у ролика 2026-11-25 g-r5')


def t_pictures_rules():
    setup()
    assert bv.law_pictures(r6_scene()) == []
    S = r6_scene()
    for p in S['plans'][2:4]:
        p['src'] = 'repo:work/lenin/ref/a1.jpg'
    has(bv.law_pictures(S), 'один файл work/lenin/ref/a1.jpg в 3 планах')
    S = r6_scene(); S['plans'][2]['src'] = 'repo:tests/lenin/frames/l.webp'; S['plans'][3]['src'] = 'repo:tests/lenin/frames/m.webp'
    S['plans'][1]['dur'] = 6   # рисунки 3 из 14,4 с — зелёное; ниже — 40 %+
    has(bv.law_pictures(S), 'разных архивных фото')
    S = r6_scene(); S['plans'][1]['src'] = 'repo:tests/lenin/frames/l.webp'; S['plans'][1]['src2'] = 'repo:tests/lenin/frames/m.webp'
    S['plans'][2]['src'] = 'repo:tests/lenin/frames/n.webp'
    has(bv.law_pictures(S), 'рисованных кадров 4')
    S = r6_scene(); S['plans'][2]['src'] = 'repo:content/out/x.jpg'
    has(bv.law_pictures(S), 'вид картинки content/out/x.jpg не определён')
    S['meta']['kinds'] = {'content/out/x.jpg': 'archive'}
    assert bv.law_pictures(S) == []


def t_cleanup_build():
    """28.11: после сборки убираются ТОЛЬКО промежуточные .props/<имя>-*, <имя>-tmp-* и старый кэш _vid; готовое и чужое — нет;
    мало места → понятный СТОП."""
    import tempfile, time
    d = Path(tempfile.mkdtemp(prefix='chka-test-cleanup-'))
    old = (bv.PROPS, bv.OUT, bv.VID_CACHE, bv.MIN_FREE_GB)
    try:
        bv.PROPS, bv.OUT, bv.VID_CACHE = d / 'props', d / 'out', d / 'vid'
        for q in (bv.PROPS, bv.OUT, bv.VID_CACHE / 'old', bv.VID_CACHE / 'new'):
            q.mkdir(parents=True)
        mk = lambda p, n=1000: p.write_bytes(b'x' * n)
        for suf in bv.PROPS_TEMP:
            mk(bv.PROPS / f'a{suf}'); mk(bv.PROPS / f'a-2{suf}')    # a и «a-2» — разные ролики: имя a не должно задеть a-2
        mk(bv.PROPS / 'a.json'); mk(bv.OUT / 'a.mp4'); mk(bv.OUT / 'a-cover.jpg'); mk(bv.OUT / 'a-tmp-x.jpg'); mk(bv.OUT / 'a-2-tmp-x.jpg')
        mk(bv.VID_CACHE / 'old' / '0001.jpg'); mk(bv.VID_CACHE / 'new' / '0001.jpg')
        t = time.time() - 9 * 86400
        os.utime(bv.VID_CACHE / 'old', (t, t))
        mb = bv.cleanup_build('a')
        assert not any((bv.PROPS / f'a{suf}').exists() for suf in bv.PROPS_TEMP), 'промежуточные .props/a-* остались'
        assert all((bv.PROPS / f'a-2{suf}').exists() for suf in bv.PROPS_TEMP), 'задет чужой ролик a-2 (моложе суток)'
        assert (bv.PROPS / 'a.json').exists() and (bv.OUT / 'a.mp4').exists() and (bv.OUT / 'a-cover.jpg').exists(), 'тронуто готовое'
        assert not (bv.OUT / 'a-tmp-x.jpg').exists() and (bv.OUT / 'a-2-tmp-x.jpg').exists(), 'a-tmp-* / чужое tmp'
        assert not (bv.VID_CACHE / 'old').exists() and (bv.VID_CACHE / 'new').exists(), 'кэш _vid: старый убрать, свежий оставить'
        bv.MIN_FREE_GB = 10 ** 9
        assert 'мало места' in bv.need_space('тест'), 'нет СТОП при нехватке места'
    finally:
        bv.PROPS, bv.OUT, bv.VID_CACHE, bv.MIN_FREE_GB = old
        shutil.rmtree(d, ignore_errors=True)


RIDDLE = 'Գիտե՞ս՝ ինչ էր կանգնած այստեղ'


def _silent_setup(mark='ЗАГАДКА без голоса'):
    cal, st = setup()
    cal.write_text(CAL + f'| r19 | 10.12 | Никольский — {mark} | 06 загадка | знаешь, что стояло? | {RIDDLE} |\n', encoding='utf-8')


def _silent_scene():
    """Загадка без голоса (07.12, r18): r6 в форме загадки — "voice": "none", без блока vo, финал — знак Չկա + chka.am."""
    S = r6_scene()
    S.update(name='g-r30', voice='none')
    S.pop('vo')
    S['meta'].update(release='r19', format='06', hook_type='знаешь, что стояло?', hook_text=RIDDLE)
    for s in S['story']['steps']:
        s.pop('vo_say', None); s['vo'] = ''
    S['plans'][0]['text'] = '*Գիտե՞ս*՝ ինչ էր կանգնած այստեղ'
    S['plans'][-2] = {'key': 'slam', 'dur': 1.6, 'text': 'Հուշում՝ *1931*'}
    S['plans'][-1] = {'key': 'gather', 'dur': 2.0, 'text': 'Պատասխանը՝ վաղը *chka.am*', 'logo': 'repo:content/brand/avatar-1080.png'}
    return S


def t_silent_riddle():
    """07.12: "voice": "none" — законно только у загадки 06 со словами «без голоса» в строке календаря; финал — знак + chka.am."""
    _silent_setup()
    assert bv.gate(_silent_scene()) == [], bv.gate(_silent_scene())
    S = _silent_scene(); S.pop('voice')                       # без режима — прежний закон: девиз голосом и экран chka.am
    has(bv.gate(S), 'девиза «Չկա, բայց կա» нет'); has(bv.gate(S), 'не звучит в первые')
    S = _silent_scene(); S['plans'][-1]['text'] = 'Պատասխանը՝ *վաղը*'
    has(bv.gate(S), 'без chka.am')
    S = _silent_scene(); S['plans'][-1].pop('logo')
    has(bv.gate(S), 'нет знака «Չկա»')
    S = _silent_scene(); S['plans'][-1]['logo'] = 'repo:work/lenin/ref/a1.jpg'
    has(bv.gate(S), 'нет знака «Չկա»')
    S = _silent_scene(); S['plans'][-1]['text'] = '*Չկա* · chka.am'; S['plans'][-1].pop('logo')
    assert bv.gate(S) == [], bv.gate(S)
    S = _silent_scene(); S['plans'][-1]['dur'] = 0.8
    has(bv.gate(S), 'меньше 1 с')
    S = _silent_scene(); S['plans'].append({'key': 'push', 'dur': 5.0, 'src': 'repo:work/lenin/ref/a2.jpg', 'text': 'Այսօր'})
    S['plans'][-1], S['plans'][-2] = S['plans'][-2], S['plans'][-1]
    S['plans'].append({'key': 'slam', 'dur': 1.2, 'text': 'Այսօր'})
    has(bv.gate(S), 'без chka.am')
    S = _silent_scene(); S['vo'] = {'at': 0.05}
    has(bv.gate(S), 'блок "vo"')
    S = _silent_scene(); S['meta']['format'] = '02'
    has(bv.gate(S), 'только загадку')
    _silent_setup('загадка')                                  # строка календаря не разрешила «без голоса»
    has(bv.gate(_silent_scene()), 'нет слов «без голоса»')
    _silent_setup()
    S = _silent_scene(); S['plans'][0]['text'] = 'Այսօր'
    has(bv.gate(S), 'не виден в первые')                       # «виден» — как у всех


def t_silent_voice_and_publish():
    """Без голоса: -voice.json "none" зелёный только без голоса в сборке; publish-check требует «Չկա» и chka.am в подписи поста."""
    d = TMP / 'silent'; d.mkdir(exist_ok=True)
    mp4 = d / 'g-r30.mp4'; mp4.write_bytes(b'mp4-1')
    old_out = bv.OUT
    bv.OUT = d
    try:
        S = _silent_scene()
        has(bv.voice_check(S, 'g-r30', mp4)[0], 'не записала')
        (d / 'g-r30-vo.json').write_text(json.dumps({'voice': ['content/vo/x.mp3']}), encoding='utf-8')
        has(bv.voice_check(S, 'g-r30', mp4)[0], 'стоял голос')
        (d / 'g-r30-vo.json').write_text(json.dumps({'voice': None}), encoding='utf-8')
        err, rep = bv.voice_check(S, 'g-r30', mp4)
        assert err == [] and rep['voice'] == 'none', err
        assert bv.voice_publish_errors(mp4) == [] and bv.silent_mp4(mp4)
        assert bv.pron_publish_errors(mp4) == []
        has(bv.caption_publish_errors(mp4), 'нет подписи поста')
        (d / 'g-r30-caption.txt').write_text('Գիտե՞ս՝ ինչ էր կանգնած այստեղ', encoding='utf-8')
        e = bv.caption_publish_errors(mp4); has(e, 'нет «Չկա»'); has(e, 'нет «chka.am»')
        (d / 'g-r30-caption.txt').write_text('Գիտե՞ս… Պատասխանը՝ վաղը։ Չկա, բայց կա՝ chka.am', encoding='utf-8')
        assert bv.caption_publish_errors(mp4) == []
        mp4.write_bytes(b'mp4-2')
        has(bv.voice_publish_errors(mp4), 'от другой сборки')
        (d / 'g-r98-voice.json').write_text(json.dumps({'verdict': 'green', 'sha1': 'x', 'errors': []}), encoding='utf-8')
        assert bv.caption_publish_errors(d / 'g-r98.mp4') == []   # ролик с голосом — подпись не проверяется этим правилом
    finally:
        bv.OUT = old_out


# ---------- V2 (07.12, docs/VIDEO-V2.md) ----------
# r40 ≥ r26: закон начала (крючок «тишина и слово») и 2–3 своих номера (реестр — свой файл теста, CHKA_SETPIECES)
V2ROW = '| r40 | 10.12 | Погос — V2-A «одна точка, сто лет» (без голоса) | 01 было/стало | тишина и слово | «Մոսկվա» կինոթատրոն |\n'
SPFILE = 'content/remotion/src/setpieces/zvartnots.tsx'
SPREG = {'t-a': {'scene': 'g-v2-t', 'composition': 'sp-t-a', 'component': 'ZvartnotsPlan', 'file': SPFILE, 'what': 'план зала рисуется линией и гаснет по секторам'},
         't-b': {'scene': 'g-v2-t', 'composition': 'sp-t-b', 'component': 'ZvartnotsBoardingPass', 'file': SPFILE, 'what': 'талон печатается рывками и рвётся пополам'},
         'other': {'scene': 'g-r99', 'composition': 'sp-o', 'component': 'ZvartnotsFlapboard', 'file': SPFILE, 'what': 'табло чужого ролика перещёлкивает буквы'}}


def _spreg(reg=SPREG):
    f = TMP / 'setpieces.json'
    f.write_text(json.dumps({'setpieces': reg}, ensure_ascii=False), encoding='utf-8')
    os.environ['CHKA_SETPIECES'] = str(f)
V2HOOK = '«Մոսկվա» կինոթատրոն'


def _v2_scene():
    return copy.deepcopy({
        'name': 'g-v2-t', 'v2': 'A', 'fps': 60,
        'meta': {'release': 'r40', 'format': '01', 'hook_type': 'тишина и слово', 'hook_text': V2HOOK,
                 'rule16': 'живых людей нет, только годы и здание', 'payoff_at': 10.0,   # С36 (уроки YouTube, с r30)
                 'moves': ['r-slot-icon', 'r-dots-erase', 'r-section-arrows', 'r-metaphor-lid', 'c-gallery-photo'],   # С33: приёмы из библиотеки
                 'axes': {'open': 'тишина и слово', 'form': 'одна точка', 'look': 'C', 'tempo': 'смешанный', 'sound': 'атмосфера',
                          'length': 'средний', 'final': 'факт'}},   # A11: бриф по 7 осям (docs/STUDIO.md §6)
        # A11 (закон студии, с r29): длины планов неровные (1,2 … 4 с), два J-cut (звук плана на 0,3 с раньше картинки)
        # A11 С9: фото-планы со стопом камеры на детали (hold ≥ 0,6 с)
        'shots': [{'year': 2014, 'dur': 1.2, 'hold': 0.6, 'src': 'work/archive-pool/pogos-petros/pogos_20_today_moscow_cinema_facade.jpg', 'cap': V2HOOK, 'cap_at': 0,
                   'details': [{'kind': 'ring', 'at': 0.3, 'box': [0.4, 0.4, 0.6, 0.6]}], 'sfx': [{'file': 'content/sfx/paper_turn-1.mp3', 'at': 0.3, 'db': -14}]},
                  {'year': 1927, 'dur': 2, 'hold': 0.7, 'src': 'work/archive-pool/pogos-petros/pogos_01_west_facade_belltower_1927.jpg',
                   'details': [{'kind': 'counter', 'at': 0.2, 'from': 1927, 'to': 1931}], 'events': [1.1],   # С32 (16.12): видимая смена ≤ 1,5 с
                   'sfx': [{'file': 'content/sfx/key_turn-1.mp3', 'at': -0.3, 'db': -18}, {'file': 'content/sfx/key_turn-1.mp3', 'at': 0.2, 'db': -14}]},
                  {'year': 1931, 'dur': 4, 'setpiece': 't-a', 'events': [1.0, 2.2, 3.3], 'sfx': [{'file': 'content/sfx/impact_soft-1.mp3', 'at': 1, 'db': -10}]},
                  {'year': 1930, 'dur': 2.5, 'setpiece': 't-b', 'events': [1.0, 1.8],
                   'sfx': [{'file': 'content/sfx/heart_thump-1.mp3', 'at': -0.3, 'db': -18}, {'file': 'content/sfx/heart_thump-1.mp3', 'at': 1, 'db': -12}]},
                  {'year': 2026, 'dur': 3, 'hold': 1.0, 'full': True, 'src': 'tests/pogos-petros/frames/pogos_a.webp', 'cap': 'Չկա, բայց կա', 'sub': 'chka.am', 'events': [1.6],
                   'details': [{'kind': 'label', 'at': 0.4, 'text': 'այստեղ', 'point': [0.5, 0.6]}], 'sfx': [{'file': 'content/sfx/ink_bleed-1.mp3', 'at': 0.4, 'db': -16}]}],
        'caption': 'Չկա, բայց կա՝ chka.am',
        # A11 (с r29): девиз голосом в каждом ролике — последняя фраза голоса (law_final_v2)
        'vo': _v2_vo()})


def _v2_vo(text='Այստեղ կինո կար։ [pause] Չկա, բայց կա։'):
    vo, txt = TMP / 'v2-base-vo.mp3', TMP / 'v2-base-vo.txt'
    vo.write_bytes(b'mp3'); txt.write_text(f'# тест\n{text}\n', encoding='utf-8')
    return {'at': 0.8, 'file': str(vo), 'text': str(txt)}


def _v2_setup(past=PAST, row=V2ROW):
    # A16: фикстура — ролик V2-A с планами-фото (проверяет другие законы); закон раскладок С29–С30 (рамка запрещена,
    # раскладка — ось) проверяет tools/test_layouts.py, здесь он выключен порогом выпуска только в этом процессе тестов
    bv.sl.LAYOUT_FROM = 10 ** 6
    _spreg()
    cal, st = setup(past)
    cal.write_text(CAL + row, encoding='utf-8')
    return cal, st


def t_v2_green():
    _v2_setup()
    assert bv.gate(_v2_scene()) == [], bv.gate(_v2_scene())


def t_v2_bans():
    """Решение Нарека 07.12: «Семейный архив», просьбы прислать фото, подсказки — красные.
    Голос (решение Нарека 08.12, запрет 07.12 снят): блок vo с настоящим файлом — зелёный, без файла — красный."""
    _v2_setup()
    S = _v2_scene(); S['meta']['family_ask'] = 'B'; has(bv.gate(S), 'Семейный архив')
    S = _v2_scene(); S['caption'] = 'Ուղարկիր ընտանեկան լուսանկար Չկա, բայց կա՝ chka.am'; has(bv.gate(S), 'ընտանեկան')
    S = _v2_scene(); S['shots'][1]['cap'] = 'Հուշում՝ գմբեթ'; has(bv.gate(S), 'Հուշում')
    S = _v2_scene(); S['vo'] = {'at': 0.05, 'file': 'content/vo/нет-такого-голоса.mp3'}; has(bv.gate(S), 'файла голоса')
    vo = TMP / 'v2-vo.mp3'; vo.write_bytes(b'mp3')
    S = _v2_scene(); S['vo'] = dict(_v2_vo(), file=str(vo)); assert bv.gate(S) == [], bv.gate(S)   # крючок «тишина и слово» — голос не раньше 0,6 с
    S = _v2_scene(); S.pop('vo'); S['voice'] = 'roger'; has(bv.gate(S), 'блоком "vo"')


def t_final_v2():
    """A11 (с r29): в КАЖДОМ ролике — девиз «Չկա, բայց կա» голосом (один раз, последней фразой, в последние ~3 с) и текстом,
    затем chka.am на экране ≥ 1 с. V2 — law_final_v2; V1 без голоса с r29 — красный; до r29 молчит."""
    _v2_setup()
    S = _v2_scene(); assert bv.law_final_v2(S) == [], bv.law_final_v2(S)
    S = _v2_scene(); S['shots'][-1]['cap'] = 'Դեռ կա'; has(bv.gate(S), 'девиза «Չկա, բայց կա» нет на экране')
    S = _v2_scene(); S['shots'][-1]['sub'] = ''; has(bv.gate(S), 'нет chka.am')
    S = _v2_scene(); S['shots'][-1]['sub_at'] = 2.5; has(bv.law_final_v2(S), 'меньше 1 с')
    S = _v2_scene(); S['shots'][-1]['cap_at'] = 1.0; S['shots'][-1]['sub_at'] = 0.2; has(bv.law_final_v2(S), 'chka.am появляется раньше девиза')
    S = _v2_scene(); S['shots'][1]['cap'] = 'Չկա, բայց կա'; S['shots'][-1]['cap'] = 'Դեռ կա'; has(bv.law_final_v2(S), 'девиз в последних')
    S = _v2_scene(); S.pop('vo'); has(bv.law_final_v2(S), 'голоса нет')
    S = _v2_scene(); S['vo'] = _v2_vo('Այստեղ կինո կար։ [pause] Դեռ կա։'); has(bv.law_final_v2(S), 'не звучит')
    S = _v2_scene(); S['vo'] = _v2_vo('Չկա, բայց կա։ [pause] Այստեղ կինո կար։'); has(bv.law_final_v2(S), 'не в последней фразе')
    S = _v2_scene(); S['vo'] = _v2_vo('Չկա, բայց կա։ [pause] Չկա, բայց կա։'); has(bv.law_final_v2(S), '2 раза')
    # разметка по фразам (vo_phrases «текст || пауза || тон») и время девиза по words.json
    S = _v2_scene(); S['vo'] = _v2_vo('Այստեղ կինո կար։ || 1.2 || утверждение\nՉկա, բայց կա։ || 0 || утверждение')
    assert bv.law_final_v2(S) == [], bv.law_final_v2(S)
    w = Path(S['vo']['file']); w = w.with_name(w.stem + '-words.json')
    w.write_text(json.dumps({'words': [{'w': 'Այստեղ', 'start': 0.0, 'end': 0.4}, {'w': 'Չկա,', 'start': 1.0, 'end': 1.3},
                                       {'w': 'բայց', 'start': 1.3, 'end': 1.5}, {'w': 'կա։', 'start': 1.5, 'end': 1.8}]}), encoding='utf-8')
    has(bv.law_final_v2(S), 'девиз звучит с 1.8 с')
    w.unlink()
    # номер сам пишет девиз и chka.am: final_words в реестре + finalAt плана
    S = _v2_scene(); S['shots'][-1] = {'year': 2026, 'dur': 3, 'setpiece': 't-b', 'props': {'finalAt': 0.5}}
    has(bv.law_final_v2(S), 'нет на экране')
    _spreg(dict(SPREG, **{'t-b': dict(SPREG['t-b'], final_words=['Չկա, բայց կա', 'chka.am'])}))
    assert bv.law_final_v2(S) == [], bv.law_final_v2(S)
    _spreg()
    # до r29 — молчит; V1 без голоса с r29 — красный (девиз голосом в каждом ролике)
    S = _v2_scene(); S['meta']['release'] = 'r28'; S['shots'][-1]['cap'] = 'Դեռ կա'; assert bv.law_final_v2(S) == []
    V = _silent_scene(); V['meta']['release'] = 'r29'; has(bv.law_final(V), 'с r29 девиз')
    V['meta']['release'] = 'r28'; assert not [e for e in bv.law_final(V) if 'с r29' in e]


def t_comment_q_visible():
    """09.12 (r24): у наклейки-комментария вопрос музея — comment.q, своя плашка; виден в первом плане (комментарий — дословно)."""
    p = {'key': 'open', 'open': 'comment', 'dur': 2.6, 'text': 'կուկոռուզնիկ չի կրծած կուկուռուզ ա', 'comment': {'user': 'x', 'source': 'https://t', 'q': 'Կուկուռուզնի՞կ, թե՞ կրծած կուկուռուզ'}}
    S = {'plans': [p, {'key': 'push', 'dur': 3, 'text': 'այլ'}]}
    assert 'Կուկուռուզնի՞կ' in bv._plans_text(S, 1.5) and 'Կուկուռուզնի՞կ' in bv.plan_text(p)
    assert 'Կուկուռուզնի՞կ' not in bv.plan_text({**p, 'key': 'push'})   # q — только у наклейки-комментария


def t_v2_rule16_sources_hook():
    _v2_setup()
    S = _v2_scene(); S['meta']['rule16'] = ''; has(bv.gate(S), 'meta.rule16')
    S = _v2_scene(); S['shots'][1]['cap'] = 'Փակ շուկա'; has(bv.gate(S), 'правило 16')
    S = _v2_scene(); S['shots'][1]['src'] = 'content/out/x.jpg'; has(bv.gate(S), 'нет')
    S = _v2_scene(); S['shots'][0]['cap'] = 'այլ'; has(bv.gate(S), 'не виден')
    S = _v2_scene(); del S['shots'][1]['year']; has(bv.gate(S), 'год')


def t_v2_calendar():
    _v2_setup(row=V2ROW.replace('V2-A', 'старый'))
    has(bv.gate(_v2_scene()), 'не объявляет V2')
    _v2_setup(past=PAST + [('2026-12-09', 'r39', 'g-r39', '01', 'нет вопроса')])
    has(bv.gate(_v2_scene()), 'формат 01 уже был')
    _v2_setup(past=PAST + [('2026-12-09', 'r39', 'g-r39', '07', 'нет вопроса')])
    assert bv.gate(_v2_scene()) == []          # «нет вопроса» подряд — не повтор типа вопроса (правило 3 — только для вопросов)


def t_hook_law():
    """Закон начала (Нарек 10.12, с r26): тип крючка из списка, ≠ двум прошлым, форма вопроса не повторяется в 3 подряд, признак типа, без вопроса и зова в конце."""
    _v2_setup()
    S = _v2_scene(); S['meta']['hook_type'] = 'помнишь?'; has(bv.gate(S), 'тип крючка один из')
    _v2_setup(past=PAST + [('2026-12-08', 'r38', 'g-r38', '07', 'тишина и слово')])
    has(bv.gate(_v2_scene()), 'как у ролика')                                  # тип = позапрошлого/прошлого — красный
    _v2_setup(past=PAST + [('2026-12-07', 'r37', 'g-r37', '07', 'тишина и слово'), ('2026-12-08', 'r38', 'g-r38', '02', 'звук эпохи'),
                           ('2026-12-09', 'r39', 'g-r39', '06', 'конец в начале')])
    assert bv.gate(_v2_scene()) == [], bv.gate(_v2_scene())                    # три ролика назад — уже можно
    # форма вопроса не повторяется в 3 роликах подряд (17.12, вместо «1 из 5»): старый тип «помнишь?» = форма «հիշո՞ւմ»
    row = V2ROW.replace('тишина и слово', 'вопрос')
    _v2_setup(past=PAST + [('2026-12-08', 'r38', 'g-r38', '02', 'звук эпохи'), ('2026-12-09', 'r39', 'g-r39', '07', 'помнишь?')], row=row)
    S = _v2_scene(); S['meta']['hook_type'] = 'вопрос'; S['meta']['hook_text'] = S['shots'][0]['cap'] = 'Հիշո՞ւմ ես'
    has(bv.gate(S), 'форма вопроса')
    S2 = _v2_scene(); S2['meta']['hook_type'] = 'вопрос'; S2['meta']['hook_text'] = S2['shots'][0]['cap'] = 'Ո՞վ էր դեմ'
    assert bv.gate(S2) == [], bv.gate(S2)                                      # вопрос подряд, но другая форма — можно
    _v2_setup(past=PAST + [('2026-12-07', 'r37', 'g-r37', '07', 'помнишь?'), ('2026-12-08', 'r38', 'g-r38', '02', 'звук эпохи'),
                           ('2026-12-09', 'r39', 'g-r39', '06', 'конец в начале')], row=row)
    assert bv.gate(S) == [], bv.gate(S)                                        # та же форма три ролика назад — уже можно
    _v2_setup(row=row)
    assert bv.gate(S) == [], bv.gate(S)
    _v2_setup()
    S = _v2_scene(); S['meta']['hook_text'] = S['shots'][0]['cap'] = 'Մոսկվա՞'; has(bv.gate(S), 'не маскировать')
    S = _v2_scene(); S['meta']['hook_text'] = S['shots'][0]['cap'] = 'Մի օր այստեղ կինո կար'; has(bv.gate(S), 'одно-два слова')
    S = _v2_scene(); S['shots'][0]['cap'] = 'այլ'; has(bv.gate(S), 'не виден')
    # звук эпохи: файл звука, в слоях, до 1,5 с, откуда звук
    _v2_setup(row=V2ROW.replace('тишина и слово', 'звук эпохи'))
    S = _v2_scene(); S['meta']['hook_type'] = 'звук эпохи'
    has(bv.gate(S), 'hook_audio.file')
    snd = TMP / 'ann.mp3'; snd.write_bytes(b'mp3')
    S['meta']['hook_audio'] = {'file': str(snd.relative_to(ROOT)) if snd.is_relative_to(ROOT) else 'content/vo/g-r26-ann.mp3', 'at': 2.0, 'what': 'синтез голоса диктора'}
    e = bv.gate(S); has(e, 'не в audio.layers'); has(e, 'нужно ≤')
    S['audio'] = {'layers': [{'file': S['meta']['hook_audio']['file'], 'at': 0.5}]}; S['meta']['hook_audio']['at'] = 0.5
    assert bv.gate(S) == [], bv.gate(S)
    S['meta']['hook_audio']['what'] = ''; has(bv.gate(S), 'чужих записей')
    # конец: последняя фраза голоса — вопрос / зов в комментарии — красный (голос и экран)
    _v2_setup()
    vo, txt = TMP / 'v2-vo.mp3', TMP / 'v2-vo.txt'; vo.write_bytes(b'mp3')
    txt.write_text('# тест\nԱյստեղ կինո կար։ [pause] Պահե՞լ, թե՞ քանդել։\n', encoding='utf-8')
    S = _v2_scene(); S['vo'] = {'at': 0.8, 'file': str(vo), 'text': str(txt)}; has(bv.gate(S), 'последняя фраза голоса — вопрос')
    txt.write_text('Այստեղ կինո կար։ [pause] Գրիր քոմենթներում։\n', encoding='utf-8'); has(bv.gate(S), 'в голосе')
    txt.write_text('Այստեղ կինո կար։ [pause] Չկա, բայց կա։\n', encoding='utf-8'); assert bv.gate(S) == [], bv.gate(S)
    S['vo']['at'] = 0.1; has(bv.gate(S), 'тишины нет')
    S = _v2_scene(); S['shots'][-1]['sub'] = 'Գրեք քոմենթներում · chka.am'; has(bv.gate(S), 'на экране')
    # до r26 закон старый (вопрос) — прошлые ролики не краснеют задним числом
    assert not bv.hook_law_on({'meta': {'release': 'r25'}}) and bv.hook_law_on({'meta': {'release': 'r26'}})


def t_setpieces():
    """Номера (Нарек 10.12 21:46): 2–3 своих у ролика с r26; чужой, повтор, копия кода под новым именем — красные."""
    _v2_setup()
    S = _v2_scene(); S['shots'] = [d for d in S['shots'] if d.get('setpiece') != 't-b']; has(bv.gate(S), 'нужно 2–3')
    S = _v2_scene(); S['shots'][3]['setpiece'] = 't-a'; has(bv.gate(S), 'повтор номера')
    S = _v2_scene(); S['shots'][3]['setpiece'] = 'other'; has(bv.gate(S), 'чужого номера')
    S = _v2_scene(); S['shots'][3]['setpiece'] = 'нет-такого'; has(bv.gate(S), 'нет в реестре')
    reg = dict(SPREG); reg['other'] = {**SPREG['other'], 'component': 'ZvartnotsPlan'}   # чужой номер с тем же кодом, что t-a
    _spreg(reg); has(bv.gate(_v2_scene()), 'копия чужого номера')
    _spreg()
    # настоящий реестр: у r26 три номера, все свои
    real = bv.SETPIECES(bv.SETPIECES_JSON)
    assert sum(1 for e in real.values() if e['scene'] == 'g-r26') == 3, real.keys()
    S26 = json.loads((ROOT / 'content/scenes/g-r26.json').read_text(encoding='utf-8'))
    assert bv.law_setpieces(S26, real) == [], bv.law_setpieces(S26, real)


def t_photo_details():
    """Нарек 11.12 (с r27): ни одного плана «просто картинка» — план-фото без слоя деталей, с неизвестной/пустой деталью
    или с деталью позже половины плана — красный; номерам слой не нужен; до r27 правило не действует (r26 не краснеет)."""
    _v2_setup()
    S = _v2_scene(); S['shots'][1].pop('details'); has(bv.gate(S), 'просто картинка')
    S = _v2_scene(); S['shots'][0]['details'] = [{'kind': 'sparkle', 'at': 0.1}]; has(bv.gate(S), 'вид один из')
    S = _v2_scene(); S['shots'][0]['details'] = [{'kind': 'label', 'at': 0.1, 'text': 'x'}]; has(bv.gate(S), 'без point')
    S = _v2_scene(); S['shots'][4]['details'][0]['at'] = 2.5; has(bv.gate(S), 'позже половины')
    S = _v2_scene(); S['shots'][2].pop('setpiece', None); S['shots'][2]['src'] = S['shots'][1]['src']   # номер стал фото — нужен слой
    has(bv.law_details(S), 'план 3: фото без слоя')
    S = _v2_scene(); S['meta']['release'] = 'r26'
    for d in S['shots']:
        d.pop('details', None)
    assert bv.law_details(S) == [], bv.law_details(S)
    assert set(bv.DETAIL_NEED) == set(bv.DETAIL_KINDS)
    # слой kit (A6) на фото — тоже деталь; без полей / поздно / только засвет — красный
    S = _v2_scene(); S['shots'][1].pop('details'); S['shots'][1]['kit'] = [{'el': 'circle', 'at': 0.2, 'box': [0.3, 0.3, 0.6, 0.6]}]
    assert bv.law_details(S) == [], bv.law_details(S)
    S['shots'][1]['kit'] = [{'el': 'circle', 'at': 0.2}]; has(bv.law_details(S), 'без box')
    S['shots'][1]['kit'] = [{'el': 'circle', 'at': 1.5, 'box': [0.3, 0.3, 0.6, 0.6]}]; has(bv.law_details(S), 'позже половины')
    S['shots'][1]['kit'] = [{'el': 'flash', 'at': 0.2}]; has(bv.law_details(S), 'просто картинка')
    S['shots'][1]['kit'] = [{'el': 'sparkle', 'at': 0.2}]; has(bv.law_details(S), 'вид один из')


def t_sound():
    """A7 (11.12, с r28): у каждого плана свой звук события; шипение, свист/whoosh, звук громче −6 dB, один файл на всё,
    громкая музыка под голосом — красные; до r28 правило не действует."""
    _v2_setup()
    S = _v2_scene(); S['shots'][1].pop('sfx'); has(bv.gate(S), 'без звука события')
    S = _v2_scene(); S['shots'][0]['sfx'][0]['file'] = 'content/sfx/whoosh_thin.mp3'; has(bv.gate(S), 'свист/whoosh')
    S = _v2_scene(); S['shots'][0]['sfx'][0]['db'] = -2; has(bv.gate(S), 'спорит с голосом')
    S = _v2_scene(); S['shots'][0]['sfx'][0]['file'] = 'content/sfx/_old/pen_circle-1_hiss.mp3'; has(bv.gate(S), 'шипит')
    S = _v2_scene(); S['shots'][0]['sfx'][0]['file'] = 'content/sfx/нет.mp3'; has(bv.gate(S), 'нет в content/sfx')
    S = _v2_scene()
    for d in S['shots']:
        d['sfx'] = [{'file': 'content/sfx/key_turn-1.mp3', 'at': 0.2, 'db': -14}]
    has(bv.gate(S), 'один звук на всё')
    vo = TMP / 'v2-vo-s.mp3'; vo.write_bytes(b'mp3')
    S = _v2_scene(); S['vo'] = {'at': 0.8, 'file': str(vo)}; S['audio'] = {'music': 'content/music/arami-stones-72.mp3', 'music_db': -4}
    has(bv.gate(S), 'при голосе')
    # M2: атмосфера — файл есть и не громче −24 dB
    S = _v2_scene(); S['audio'] = {'amb': 'content/sfx/amb_room-1.mp3', 'amb_db': -30}; assert not [e for e in bv.law_sound(S) if 'атмосфер' in e], bv.law_sound(S)
    S = _v2_scene(); S['audio'] = {'amb': 'content/sfx/amb_room-1.mp3', 'amb_db': -12}; has(bv.gate(S), 'едва слышна')
    S = _v2_scene(); S['audio'] = {'amb': 'content/sfx/нет-amb.mp3'}; has(bv.gate(S), 'файла нет')
    S = _v2_scene(); S['meta']['release'] = 'r27'
    for d in S['shots']:
        d.pop('sfx', None)
    assert bv.law_sound(S) == [], bv.law_sound(S)


def t_text_audit():
    """M2 (11.12, с r28): покадровая проверка текста по рендеру — у каждого номера и слоя kit отчёт обязателен и зелёный;
    вылет за рамку / зону / под кнопки / «не уместился» — красный; до r28 правило не действует."""
    sys.path.insert(0, str(ROOT / 'content/remotion/v2'))
    import build_v2 as b2
    S = _v2_scene(); S['name'] = 'g-t-audit'; S['meta']['release'] = 'r40'; S['kit'] = {'subs': []}
    d = b2.seg_dir(S['name'])
    for f in d.glob('*.audit.json'):
        f.rename(d / (f.name + '.old'))
    has(b2.text_audit_errors(S), 'нет покадровой проверки')
    ok = {'verdict': 'green', 'groups': [], 'measured': 10, 'frames': 10}
    for f in ('sp_02.audit.json', 'sp_03.audit.json', 'kit.audit.json'):
        (d / f).write_text(json.dumps(ok), encoding='utf-8')
    assert b2.text_audit_errors(S) == [], b2.text_audit_errors(S)
    bad = {'verdict': 'red', 'groups': [{'k': 'plate', 'what': 'вылезает за свою рамку', 's': 'Արամի', 'from': 1.0, 'to': 1.2, 'over': 7}]}
    (d / 'kit.audit.json').write_text(json.dumps(bad), encoding='utf-8')
    has(b2.text_audit_errors(S), 'вылезает за свою рамку')
    S['meta']['release'] = 'r27'
    assert b2.text_audit_errors(S) == []


def t_v2_gemini_art_src():
    """A13 (12.12): рисунок Gemini для ролика — только work/<тема>-art/ с запросом и с «Gemini» в подписи; любой другой work/ — красный."""
    _v2_setup()
    S = _v2_scene(); S['shots'][0]['src'] = 'work/kond-art/e_domes.jpg'
    has(bv.gate(S), 'не говорит, что рисунки — Gemini')
    S['caption'] = 'Նկարները՝ Gemini։ Չկա, բայց կա՝ chka.am'
    assert not [e for e in bv.gate(S) if 'план 1' in e], bv.gate(S)
    S['shots'][0]['src'] = 'work/kond-art/prep.py'
    has(bv.gate(S), 'не из пула архива')


def t_v2_subs_written():
    """A13 (12.12): субтитры kit — письменный текст (.txt), время — от слов голоса; «Քոնդ» и числа словами на экран не идут."""
    sys.path.insert(0, str(ROOT / 'content/remotion/v2'))
    import build_v2 as b2
    txt = TMP / 'subs-w.txt'
    txt.write_text('Սա Կոնդի մզկիթն է՝ կառուցված 1687-ին։ || 0.6 || утверждение\nՉկա, բայց կա։ || 0 || утверждение\n', encoding='utf-8')
    S = {'name': 'subs-w', 'vo': {'text': str(txt)}}
    spoken = 'Սա Քոնդի մզկիթն է՝ կառուցված հազար վեց հարյուր ութսունյոթին։ Չկա, բայց կա։'.split()
    ws = [{'w': w, 'start': i * 0.5, 'end': i * 0.5 + 0.4} for i, w in enumerate(spoken)]
    sp = [{'text': ' '.join(spoken[:9]), 'start': 0, 'end': 4.4}, {'text': ' '.join(spoken[9:]), 'start': 4.5, 'end': 5.9}]
    out = b2.written_words(S, ws, sp)
    assert [w['w'] for w in out] == 'Սա Կոնդի մզկիթն է՝ կառուցված 1687-ին։ Չկա, բայց կա։'.split(), out
    assert out[5]['start'] == 2.5 and out[5]['end'] == 4.4, out[5]       # «1687-ին» — от «հազար» до «ութսունյոթին»
    assert b2.written_words(S, ws[:-1], sp) == []                        # не сошлось — слова голоса как раньше


def t_v2_studio_length():
    """A13 (12.12): длина сцены закона студии — по оси length (STUDIO §6, 10–90 с), у прочих V2 — по формату (A 12–25, C 25–40)."""
    sys.path.insert(0, str(ROOT / 'content/remotion/v2'))
    import build_v2 as b2
    S = _v2_scene(); S['v2'] = 'A'; S['meta']['release'] = 'r27'
    assert b2.dur_range(S) == (12.0, 25.0), b2.dur_range(S)
    S['v2'] = 'C'
    assert b2.dur_range(S) == (25.0, 40.0)
    S['v2'] = 'A'; S['meta']['studio'] = True
    assert b2.dur_range(S) == (10.0, 90.0), b2.dur_range(S)
    S['meta'].pop('studio'); S['meta']['release'] = 'r29'
    assert b2.dur_range(S) == (10.0, 90.0)


def t_v2_publish():
    d = TMP / 'v2'; d.mkdir(exist_ok=True)
    mp4 = d / 'g-v2-t.mp4'; mp4.write_bytes(b'v2-1')
    (d / 'g-v2-t-v2.json').write_text(json.dumps({'format': 'v2', 'verdict': 'green', 'errors': [], 'sha1': bv._sha1(mp4)}), encoding='utf-8')
    assert bv.v2_mp4(mp4) and bv.v2_publish_errors(mp4) == []
    has(bv.caption_publish_errors(mp4), 'нет подписи поста')
    (d / 'g-v2-t-caption.txt').write_text('Չկա, բայց կա՝ chka.am', encoding='utf-8')
    assert bv.caption_publish_errors(mp4) == []
    mp4.write_bytes(b'v2-2'); has(bv.v2_publish_errors(mp4), 'от другой сборки')
    (d / 'g-v2-t-v2.json').write_text(json.dumps({'format': 'v2', 'verdict': 'red', 'errors': ['план 1: мыло'], 'sha1': bv._sha1(mp4)}), encoding='utf-8')
    has(bv.v2_publish_errors(mp4), 'мыло')


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f(); print('ok  ', k)
            except AssertionError as e:
                bad += 1; print('FAIL', k, e)
    os.environ.pop('CHKA_CALENDAR', None); os.environ.pop('CHKA_STATS', None); os.environ.pop('CHKA_SETPIECES', None)
    print('итог:', 'ЗЕЛЁНЫЙ' if not bad else f'КРАСНЫХ {bad}')
    sys.exit(1 if bad else 0)
