#!/usr/bin/env python3
"""Самотест пункта 8 починки монтажа «разнообразие и начало» (29.11): закон стиля ролика tools/build_video.py
(law_style, law_first_second, style_of, write_style) — рычаги поломки, иначе зелёный g-r11 ничего не доказывает.

  python3 content/remotion/test_style.py

Прошлые ролики — свой журнал и свои сцены во временной папке (CHKA_STATS, CHKA_CALENDAR, CHKA_SCENES, CHKA_OUT): рабочая копия не трогается."""
import copy, json, os, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TMP = Path(tempfile.mkdtemp(prefix='chka-style-'))
os.environ['CHKA_OUT'] = str(TMP / 'out')            # до импорта: build_video читает OUT_DIR при загрузке
os.environ['CHKA_SCENES'] = str(TMP / 'scenes')
os.environ['CHKA_CALENDAR'] = str(TMP / 'calendar.md')
os.environ['CHKA_STATS'] = str(TMP / 'stats.md')
sys.path.insert(0, str(ROOT / 'tools'))
import build_video as bv  # noqa: E402
import video_log as vl  # noqa: E402

CAL = """# КАЛЕНДАРЬ (тест)
| Ролик | Выход | Здание | Формат | Тип вопроса | Пример |
|---|---|---|---|---|---|
| r10 | 30.11 | Погос | 05 надпись | хочешь? | — |
| r11 | 01.12 | Погос | 03 герой | помнишь? | — |
| r12 | 02.12 | Кукурузник | 02 история | знаешь, что стояло? | — |
| r13 | 03.12 | Ленин | 08 ты стоишь здесь | проходишь мимо? | — |
"""
G11 = json.loads((ROOT / 'content/scenes/g-r11.json').read_text(encoding='utf-8'))
(TMP / 'scenes').mkdir()
(TMP / 'out').mkdir()
Path(os.environ['CHKA_CALENDAR']).write_text(CAL, encoding='utf-8')

bad = n = 0


def say(ok, what, line=''):
    global bad, n
    n += 1
    bad += not ok
    print(f'{"да " if ok else "НЕТ"} | {what}' + (f'\n      {str(line)[:230]}' if line else ''))


def journal(*rows):
    out = []
    for d, rel, f in rows:
        r = {k: '—' for k in vl.FIELDS}
        r.update({'дата': d, 'ролик': rel, 'файл': f, 'формат': '05', 'тип вопроса': 'хочешь?'})
        out.append(r)
    vl.write_stats(out, os.environ['CHKA_STATS'])


def put_scene(S):
    (TMP / 'scenes' / f'{S["name"]}.json').write_text(json.dumps(S, ensure_ascii=False), encoding='utf-8')


def put_style(name, st):
    (TMP / 'out' / f'{name}-style.json').write_text(json.dumps({'name': name, 'style': st}, ensure_ascii=False), encoding='utf-8')


def r12(**style):
    S = copy.deepcopy(G11)
    S['name'], S['meta']['release'] = 'g-r12', 'r12'
    S['meta'].pop('style', None)
    S.get('brand', {}).pop('accent', None)
    if style:
        S['meta']['style'] = style
    return S


# прошлые: r10 (старая сцена без файла стиля — стиль из сцены), r11 (файл стиля)
old10 = copy.deepcopy(G11)
old10.update(name='g-r10')
old10['meta'].update(release='r10', opening='photo-full')
put_scene(old10)
# начало — из самой сцены g-r11 (29.11 её начало сменили hands → today; с зашитым hands «копия 5 из 5» давала 4 и тест краснел не по делу)
ST11 = {'opening': G11['meta']['opening'], 'backdrop': 'soft', 'palette': 'garnet', 'transitions': 'wipe', 'sfx': 'paper'}
put_style('g-r11', ST11)
journal(('2026-11-30', 'r10', 'g-r10'), ('2026-12-01', 'r11', 'g-r11'))
past = bv.past_of(r12())

say([r['файл'] for r in past] == ['g-r10', 'g-r11'], 'журнал | прошлые ролики r12 — r10, r11 по дате', [r['файл'] for r in past])
say(bv.past_style(past[0])['backdrop'] == 'sheet' and bv.past_style(past[0])['transitions'] == 'cut', 'старая сцена без файла стиля | стиль из сцены: один лист, рез, капли', bv.past_style(past[0]))
say(bv.past_style(past[1]) == ST11, 'прошлый ролик с файлом | стиль из content/out/<имя>-style.json', '')

# 1. авто: ничего не объявлено — сборка выбирает сама и не совпадает с прошлыми
st, src, err = bv.style_of(r12(), past)
same1 = [a for a in ST11 if ST11[a] == st[a]]
say(not err and all(src[a] == 'авто' for a in ('backdrop', 'palette', 'transitions', 'sfx')) and len(same1) <= 1,
    'зелёная | авто-стиль r12 мимо прошлых (совпадает только начало)', f'{st} совпало: {same1}')
say(bv.law_style(r12(), past) == [], 'зелёная law_style | авто-стиль', bv.law_style(r12(), past))

# 2. рычаг: G скопировал стиль прошлого ролика явно
cp = r12(backdrop='soft', palette='garnet', transitions='wipe', sfx='paper')
e = bv.law_style(cp, past)
say(any('как у прошлого' in x and 'совпадают 5' in x for x in e), 'краснеет | стиль-копия прошлого ролика (5 осей из 5)', e[:1])
e = bv.law_style(r12(backdrop='soft', transitions='wipe'), past)
say(any('совпадают 3' in x for x in e), 'краснеет | 3 оси как у прошлого (начало + фоны + переходы) > 2', e[:1])
e = bv.law_style(r12(backdrop='soft'), past)
say(e == [], 'зелёная | 2 оси как у прошлого (начало + фоны) — можно', e)

# 3. позапрошлый: ≤ 3 совпадений
put_style('g-r10', {'opening': 'photo-full', 'backdrop': 'city', 'palette': 'teal', 'transitions': 'iris', 'sfx': 'clicks'})
S = r12(backdrop='city', palette='teal', transitions='iris', sfx='clicks')
S['meta']['opening'] = 'photo-full'
e = bv.law_style(S, past)
say(any('позапрошлого' in x for x in e), 'краснеет | стиль как у позапрошлого (5 осей) > 3', e[:1])
st, _, _ = bv.style_of(r12(), past)
say(all(st[a] not in (ST11[a], 'city', 'teal', 'iris', 'clicks') for a in ('palette', 'transitions', 'sfx')),
    'авто | мимо значений ОБОИХ прошлых, пока есть из чего выбрать', st)
(TMP / 'out' / 'g-r10-style.json').unlink()

# 4. неверные значения
e = bv.law_style(r12(palette='pink'), past)
say(any('palette «pink»' in x for x in e), 'краснеет | палитры нет в styles.json', e[:1])
e = bv.law_style(r12(font='big'), past)
say(any('нет такой оси' in x for x in e), 'краснеет | ось стиля не из пяти', e[:1])
S = r12()
S['brand'] = {'accent': '#2D6360'}
st, src, _ = bv.style_of(S, past)
say(st['palette'] == 'teal' and src['palette'] == 'brand.accent', 'brand.accent сцены = явный выбор ближайшей палитры', (st['palette'], src['palette']))

# 5. до r11 правило не действует (пересборка старых)
S = copy.deepcopy(old10)
S['meta']['style'] = ST11
say(bv.law_style(S, past) == [] and bv.law_first_second(S) == [], 'зелёная | до r11 стиль и первая секунда не краснят старые ролики', '')

# 6. первая секунда — сильный кадр с вопросом
say(bv.law_first_second(r12()) == [], 'зелёная первая секунда | g-r11: руки кладут фото + вопрос в первом плане', bv.law_first_second(r12()))
S = r12()
S['plans'][0]['text'] = 'Մոսկվա կինոթատրոն'
S['plans'][1]['text'] = S['meta']['hook_text']
e = bv.law_first_second(S)
say(any('не в первом плане' in x for x in e), 'краснеет | вопрос только во втором плане', e[:1])
S = r12()
for k in ('src', 'src2', 'cut', 'isrc', 'srcs'):
    S['plans'][0].pop(k, None)
e = bv.law_first_second(S)
say(any('нет картинки' in x for x in e), 'краснеет | первый план — голый текст без картинки', e[:1])

# 7. файл стиля для шаблона: оси + таблицы из styles.json
p = bv.write_style(r12(), past)
J = json.loads(p.read_text(encoding='utf-8'))
ST = bv._styles()
say(p.parent == TMP / 'out' and set(J['tables']) == {'backdrop', 'palette', 'transitions', 'sfx'}
    and J['tables']['palette'] == ST['palette'][J['style']['palette']] and len(J['past']) == 2,
    'write_style | content/out/<имя>-style.json: оси, откуда, прошлые, таблицы для build.mjs', J['style'])
say(bv.write_style(r12(palette='pink'), past) is None, 'write_style | при ошибке стиля файла нет', '')
say(bv.cover_accent(r12(), 'g-r12') == bv._hex(J['tables']['palette']['accent']), 'обложка | слово-вопрос цветом палитры стиля (обложки разные)', '')

# 8. sfx набора стиля мягкие (R23: нарастание ≤ 0,15 с; шипение)
files = sorted({f for s in ST['sfx'].values() if isinstance(s, dict) for L in s.values() if isinstance(L, list) for t in L
                for f in (ROOT / 'content/sfx').iterdir() if f.is_file() and f.suffix in ('.mp3', '.wav') and f.name.lower().startswith(t.lower())})
say(len(files) >= 6, f'наборы звуков | у каждого типа есть файл в content/sfx ({len(files)})', [f.name for f in files])

print(f'\nПРОВАЛ: {bad} из {n}' if bad else f'\nвсе {n} случаев как ожидалось')
sys.exit(1 if bad else 0)
