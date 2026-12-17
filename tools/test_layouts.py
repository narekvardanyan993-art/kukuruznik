#!/usr/bin/env python3
"""Тесты A16 (12.12): раскладки «Стол» / «Кинетика» / «Сплит» и голос одним куском.  python3 tools/test_layouts.py

Что проверяется: props раскладок (tools/layouts.py), звук на каждом событии (auto_sfx, С31), закон раскладки (С29 рамка запрещена,
С30 раскладка — ось, не повтор двух прошлых), подключение к сборщику и гейту (build_v2 / build_video), композиции в Root.tsx,
голос целиком (tools/vo_whole.py: George v3 по умолчанию, запасной Hamurabi, hy, настройки и их диапазоны, деление слов на фразы, выбор дубля),
словарь без «Կոնդ→Քոնդ». Ни Remotion, ни ключ ElevenLabs, ни звуки не нужны."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import layouts as lay
import studio_law as sl

TMP = Path(tempfile.mkdtemp(prefix='chka-layouts-'))

TABLE = {'layout': 'table', 'dur': 5.0, 'props': {
    'items': [{'kind': 'print', 'x': 400, 'y': 600, 'w': 1300, 'at': 0.1, 'src': 'work/kond/a.jpg', 'cap': 'Կոնդ, 1687'},
              {'kind': 'tag', 'x': 1500, 'y': 1500, 'w': 520, 'at': 1.2, 'title': '17 ընտանիք'},
              {'kind': 'stamp', 'x': 900, 'y': 2100, 'w': 420, 'at': 2.4, 'text': 'Վերակառուցում'}],
    'threads': [{'from': [1000, 1200], 'to': [1700, 1600], 'at': 1.6}],
    'cam': [{'at': 0, 'x': 1100, 'y': 1300, 'w': 1800}, {'at': 1.1, 'x': 1100, 'y': 1300, 'w': 1800}, {'at': 2.0, 'x': 1500, 'y': 1800, 'w': 1300}]}}
KINETIC = {'layout': 'kinetic', 'dur': 4.0, 'props': {
    'words': [{'text': 'ՏՈՒՆ', 'at': 0.1, 'src': 'work/kond/b.jpg'}, {'text': '17', 'at': 1.0, 'fill': 'accent', 'count': [1, 17]},
              {'text': 'ՉԿԱ', 'at': 1.8, 'fill': 'ink', 'drop': 0.9}],
    'final': {'at': 2.8, 'word': 'ԿԱ', 'src': 'work/kond/b.jpg', 'text': 'Չկա, բայց կա։'}}}
SPLIT = {'layout': 'split', 'dur': 5.5, 'props': {
    'phases': [{'at': 0, 'kind': 'v', 'a': {'src': 'work/kond/a.jpg', 'label': '1687'}, 'b': {'src': 'work/kond/c.jpg', 'label': 'Այսօր'}},
               {'at': 2.0, 'kind': 'h', 'a': {'src': 'work/kond/a.jpg'}, 'b': {'src': 'work/kond/c.jpg'}, 'ruler': [1687, 2026]},
               {'at': 3.6, 'kind': 'bands', 'bands': [{'src': 'work/kond/a.jpg'}, {'src': 'work/kond/b.jpg'}, {'src': 'work/kond/c.jpg'}]}]}}


def has(err, frag):
    assert any(frag in e for e in err), f'нет «{frag}» в {err}'


def scene(*plans, release='r29', layout_axis=None):
    S = {'name': 'g-lay-t', 'fps': 60, 'meta': {'release': release, 'axes': {}}, 'shots': [copy.deepcopy(p) for p in plans]}
    if layout_axis:
        S['meta']['axes']['layout'] = layout_axis
    return S


def t_names_match_duet_b():
    """Duet B зовёт раскладки "layout": "kinetic|split|table" — имена ровно эти, композиции layout-<имя> в Root.tsx."""
    assert set(lay.NAMES) == {'table', 'kinetic', 'split'}
    root = (ROOT / 'content/remotion/src/Root.tsx').read_text(encoding='utf-8')
    for n in lay.NAMES:
        assert f"'layout-{n}'" in root, n
    for f in lay.FILES:
        assert f.is_file(), f


def t_validate():
    for d in (TABLE, KINETIC, SPLIT):
        assert lay.validate(d) == [], (d['layout'], lay.validate(d))
    has(lay.validate({'layout': 'depth'}), 'одна из')                       # «Глубина» — нет (решение Нарека)
    d = copy.deepcopy(TABLE); d['props']['items'][0].pop('src'); has(lay.validate(d), 'src')
    d = copy.deepcopy(TABLE); d['props'].pop('cam'); has(lay.validate(d), 'cam')
    d = copy.deepcopy(KINETIC); d['props']['words'][0].pop('src'); has(lay.validate(d), 'картинка внутри букв')
    d = copy.deepcopy(KINETIC); d['props']['words'][1]['count'] = True; has(lay.validate(d), 'count')
    d = copy.deepcopy(SPLIT); d['props']['phases'][0]['b'].pop('src'); has(lay.validate(d), 'две картинки')
    d = copy.deepcopy(SPLIT); d['props']['phases'][2]['bands'] = d['props']['phases'][2]['bands'][:1]; has(lay.validate(d), '2–4 полосы')


def t_events_and_auto_sfx():
    """Звук на КАЖДОМ появлении/переходе: события есть, auto_sfx покрывает все, файлы и rate чередуются (С16)."""
    for d in (TABLE, KINETIC, SPLIT):
        ev = lay.events(d)
        assert len(ev) >= 3, (d['layout'], ev)
        assert lay.uncovered(d) == [], (d['layout'], lay.uncovered(d))
        xs = lay.auto_sfx(d)
        assert len(xs) == len(ev) and all(x['file'].startswith('content/sfx/') for x in xs)
        assert all(0.94 <= x.get('rate', 1) <= 1.06 for x in xs)
    k = lay.events(KINETIC)
    assert (2.8 + 0.45, 'dive') in k and (2.8 + 0.8, 'open') in k and (1.0, 'count') in k
    assert [x['file'] for x in lay.auto_sfx(SPLIT) if 'gal_card' in x['file']] == ['content/sfx/gal_card-1.mp3', 'content/sfx/gal_card-2.mp3', 'content/sfx/gal_card-1.mp3']
    d = copy.deepcopy(TABLE); d['sfx'] = [{'file': 'content/sfx/gal_card-1.mp3', 'at': 0.1}]
    assert lay.sfx_of(d) == d['sfx'] and len(lay.uncovered(d)) == len(lay.events(d)) - 1


def t_images_and_texts():
    assert lay.images(SPLIT) == ['work/kond/a.jpg', 'work/kond/c.jpg', 'work/kond/b.jpg']
    tx = [t for _, t in lay.texts(KINETIC)]
    assert 'ՏՈՒՆ' in tx and 'Չկա, բայց կա։' in tx, tx
    assert any(t == '17 ընտանիք' for _, t in lay.texts(TABLE))


def t_law_green():
    S = scene(KINETIC, TABLE, SPLIT)
    assert sl.law_layout(S, []) == [], sl.law_layout(S, [])


def t_law_frame_banned():
    """С29: «рамка сверху + пустота снизу» больше не используется — план-фото и номер в рамке «Галереи» красные."""
    S = scene(KINETIC, {'src': 'work/a.jpg', 'dur': 2.0}); has(sl.law_layout(S, []), 'С29 план 2')
    S = scene(KINETIC, {'setpiece': 'kond-light', 'dur': 3.0}); has(sl.law_layout(S, []), 'рамке «Галереи»')
    S = scene(KINETIC, {'setpiece': 'kond-sheets', 'dur': 3.0}); assert sl.law_layout(S, []) == [], sl.law_layout(S, [])
    S = scene(dict(KINETIC, layout='depth')); has(sl.law_layout(S, []), 'С29 план 1')


def t_law_axis_no_repeat():
    """С30: раскладка ролика — ось; как у одного из двух прошлых — красное; третий назад — можно."""
    S = scene(KINETIC, TABLE)          # главная — по большинству/первой: kinetic
    p_k = ('r27', scene(KINETIC)); p_t = ('r28', scene(TABLE)); p_s = ('r26', scene(SPLIT))
    has(sl.law_layout(S, [p_t, p_k]), 'С30 раскладка «kinetic»')
    assert not [e for e in sl.law_layout(S, [p_k, p_t, p_s]) if 'С30' in e]
    S = scene({'setpiece': 'kond-sheets', 'dur': 3.0}); has(sl.law_layout(S, []), 'С30 раскладка ролика не задана')
    S['meta']['axes']['layout'] = 'split'; assert sl.law_layout(S, []) == []


def t_law_sound_cover():
    """С31: свои "sfx" не на всех событиях — красное (звук на каждом появлении)."""
    d = copy.deepcopy(SPLIT); d['sfx'] = [{'file': 'content/sfx/gal_pan-2.mp3', 'at': 0}]
    has(sl.law_layout(scene(d), []), 'С31 план 1')


def t_law_off_before_r29():
    """До r29 без раскладок закон молчит (g-kond r28 с meta.studio не краснеет); раскладка в плане включает его и раньше."""
    S = scene({'src': 'work/a.jpg', 'dur': 2.0}, release='r28'); S['meta']['studio'] = True
    assert sl.law_layout(S, []) == []
    S = scene(KINETIC, {'src': 'work/a.jpg', 'dur': 2.0}, release='r28'); S['meta']['studio'] = True
    has(sl.law_layout(S, []), 'С29 план 2')
    kond = json.loads((ROOT / 'content/scenes/g-kond.json').read_text(encoding='utf-8'))
    assert sl.law_layout(kond, []) == []


def t_studio_sound_uses_auto_sfx():
    """Закон звука студии видит звуки раскладки (auto_sfx), а не пустой план."""
    ev = sl.shot_events(KINETIC)
    assert all(any(abs(e - a) < 1e-6 for e in ev) for a, _ in lay.events(KINETIC)), ev   # события раскладки видны закону ритма
    assert not [e for e in sl.law_sound_studio(scene(KINETIC)) if 'без звука' in e], sl.law_sound_studio(scene(KINETIC))


def t_gate_layouts():
    import build_video as bv
    S = scene(KINETIC)
    has(bv.law_layouts(S), 'файла work/kond/b.jpg нет')
    img = ROOT / 'work/_test_a16.jpg'
    img.parent.mkdir(exist_ok=True)
    try:
        img.write_bytes(b'\xff\xd8\xff')
        d = copy.deepcopy(KINETIC)
        d['props']['words'][0]['src'] = d['props']['final']['src'] = 'work/_test_a16.jpg'
        assert bv.law_layouts(scene(d)) == [], bv.law_layouts(scene(d))
        d['props']['words'][0]['src'] = 'https://example.com/x.jpg'
        has(bv.law_layouts(scene(d)), 'не файл репозитория')
    finally:
        img.unlink(missing_ok=True)
    assert bv.law_details(scene(KINETIC)) == []                              # детали раскладки — её props, не слой деталей
    items = bv._v2_screen_items(scene(KINETIC), 0, KINETIC, 0.0)
    assert any('ՏՈՒՆ' in str(x) for x in items), items


def t_build_v2_props_staging():
    """build_v2: картинки раскладки копируются в public/layouts/<сцена>/ и в props идут путями staticFile; сфх — auto_sfx."""
    sys.path.insert(0, str(ROOT / 'content/remotion/v2'))
    import build_v2 as b2
    img = ROOT / 'work/_test_a16.jpg'
    img.parent.mkdir(exist_ok=True)
    S = {'name': '_test_a16', 'fps': 60, 'shots': []}
    pub = b2.REMOTION_DIR / 'public/layouts/_test_a16'
    try:
        img.write_bytes(b'\xff\xd8\xff')
        d = copy.deepcopy(KINETIC)
        d['props']['words'][0]['src'] = d['props']['final']['src'] = 'work/_test_a16.jpg'
        pr = b2.layout_props(S, 0, d, 240)
        assert pr['durationInFrames'] == 240 and pr['words'][0]['src'].startswith('layouts/_test_a16/'), pr
        assert pr['final']['src'] == pr['words'][0]['src'] and (b2.REMOTION_DIR / 'public' / pr['final']['src']).is_file()
        S['shots'] = [dict(d, dur=4.0)]
        ev = [e for e in b2.sound_events(S) if isinstance(e[1], dict)]
        assert len(ev) == len(lay.events(d)), ev
        assert b2._sp_hash(S['shots'][0])
    finally:
        img.unlink(missing_ok=True)
        shutil.rmtree(pub, ignore_errors=True)


# ---------- голос одним куском ----------
def t_vo_whole_defaults():
    import vo_whole as VW
    # Конд v7 (выбор Нарека 16.12 18:40): по умолчанию George, stab 0,30 (0,25–0,40); Hamurabi — запасной со старыми 0,45 (0,40–0,55)
    assert (VW.VOICE_NAME, VW.VOICE_ID, VW.MODEL) == ('George', 'JBFqnCBsd6RMkjVDRZzb', 'eleven_v3')
    s = VW.whole_settings()
    assert s == {'stability': 0.30, 'similarity_boost': 0.75, 'speed': 1.06}, s
    assert 'style' not in s
    assert VW.whole_settings(0.35, 1.08)['speed'] == 1.08
    h = VW.whole_settings(voice='hamurabi')
    assert h == {'stability': 0.45, 'similarity_boost': 0.75, 'speed': 1.06}, h
    assert VW.whole_settings(voice='ULlyiBIVySRj9BO5Aiue') == h and VW.resolve_voice('Hamurabi') == 'ULlyiBIVySRj9BO5Aiue'
    assert VW.resolve_voice(None) == 'JBFqnCBsd6RMkjVDRZzb'
    for st, sp, v in ((0.2, None, None), (0.45, None, None), (None, 1.2, None), (None, 0.95, None), (0.3, None, 'hamurabi'), (0.6, None, 'hamurabi')):
        try:
            VW.whole_settings(st, sp, voice=v)
        except RuntimeError:
            continue
        raise AssertionError(f'вне диапазона пропущено: {st} {sp} {v}')
    b = VW.body('Չկա, բայց կա։')
    assert b['language_code'] == 'hy' and b['model_id'] == 'eleven_v3' and 'style' not in b['voice_settings']


def t_vo_whole_split():
    import vo_whole as VW
    phr = [{'text': 'Ա Բ։', 'tone': 'утверждение'}, {'text': 'Գ՞', 'tone': 'вопрос'}, {'text': 'Դ Ե Զ։', 'tone': 'утверждение'}]
    ws = [{'w': w, 'start': i * 0.5, 'end': i * 0.5 + 0.4} for i, w in enumerate('Ա Բ։ Գ՞ Դ Ե Զ։'.split())]
    sp = VW.split_phrases(ws, phr)
    assert [(p['start'], p['end']) for p in sp] == [(0.0, 0.9), (1.0, 1.4), (1.5, 2.9)], sp
    assert abs(sp[0]['pause'] - 0.1) < 1e-6 and sp[-1]['pause'] == 0.0
    assert VW.split_phrases(ws[:-1], phr) == []                              # слово потерялось — делить нельзя
    assert VW.pick([{'faults': 2, 'take': 1}, {'faults': 0, 'take': 2}, {'faults': 0, 'take': 3}])['take'] == 2


def t_vo_trim_pauses():
    """Конд v7 (George): тишина > 0,8 с между фразами укорачивается до паузы разметки + 0,15 (по звуку), слова сдвигаются; С25 на дубле."""
    import tempfile
    import numpy as np
    import vo_whole as VW
    import vo_phrases as VP
    sr = VP.SR
    tone = lambda s: (0.3 * np.sin(2 * np.pi * 220 * np.arange(int(s * sr)) / sr)).astype(np.float32)
    quiet = lambda s: np.zeros(int(s * sr), np.float32)
    x = np.concatenate([tone(1.0), quiet(1.4), tone(1.0), quiet(0.3)])
    d = tempfile.mkdtemp()
    f = os.path.join(d, 't.mp3')
    subprocess.run([str(ROOT / '_bin/ffmpeg'), '-v', 'error', '-y', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-', '-b:a', '128k', f],
                   input=x.tobytes(), check=True)
    phr = [{'text': 'Ա Բ։', 'pause': 0.4}, {'text': 'Գ Դ։', 'pause': 0.0}]
    ws = [{'w': 'Ա', 'start': 0.0, 'end': 0.5}, {'w': 'Բ։', 'start': 0.5, 'end': 1.0},
          {'w': 'Գ', 'start': 2.4, 'end': 2.9}, {'w': 'Դ։', 'start': 2.9, 'end': 3.4}]
    w2, cuts = VW.trim_long_pauses(f, ws, phr, log=lambda m: None)
    assert len(cuts) == 1 and abs(cuts[0][1] - (1.4 - VW.pause_target(0.4))) < 0.06, cuts
    assert abs(w2[2]['start'] - (2.4 - cuts[0][1])) < 0.01 and w2[1]['end'] == 1.0, w2
    assert os.path.exists(os.path.join(d, 't-raw.mp3'))
    import vo_eleven as V
    assert V.longest_silence(f, -35) <= V.LONG_PAUSE, V.longest_silence(f, -35)
    # пауза короче порога — не трогается
    assert VW.trim_long_pauses(f, w2, phr, log=lambda m: None)[1] == []
    assert VW.pause_target(0.4) == 0.55 and VW.pause_target(1.1) == 0.8 and VW.pause_target(0) == 0.45
    sp = [{'start': 0.0, 'end': 1.0}, {'start': 1.5, 'end': 3.0}]
    assert VW.read_faults(sp, ['x' * 18, 'y' * 10]) == ['С25 фраза 1: 18.0 зн/с > 17'], VW.read_faults(sp, ['x' * 18, 'y' * 10])
    shutil.rmtree(d, ignore_errors=True)


def t_vo_default_mode_v2():
    """vo_eleven: ролик V2 (разметка «||» / планы) — по умолчанию голос целиком; --phrases — старый режим."""
    r = subprocess.run([sys.executable, str(ROOT / 'tools/vo_eleven.py'), 'g-kond', '--dry-run'], capture_output=True, text=True)
    assert r.returncode == 0 and 'одним куском' in r.stdout and 'JBFqnCBsd6RMkjVDRZzb' in r.stdout and '"stability": 0.3' in r.stdout, r.stdout + r.stderr
    assert '"language_code": "hy"' in r.stdout and '"speed": 1.06' in r.stdout and '"style"' not in r.stdout
    assert 'Կոնդը' in r.stdout and 'Քոնդ' not in r.stdout                  # «Կոնդ» — как написано (v4: «Հիմա Կոնդը…»)
    r = subprocess.run([sys.executable, str(ROOT / 'tools/vo_eleven.py'), 'g-kond', '--dry-run', '--phrases'], capture_output=True, text=True)
    assert r.returncode == 0 and 'по фразам' in r.stdout, r.stdout + r.stderr
    r = subprocess.run([sys.executable, str(ROOT / 'tools/vo_eleven.py'), 'g-kond', '--dry-run', '--speed', '1.07'], capture_output=True, text=True)
    assert r.returncode == 0 and '"speed": 1.07' in r.stdout, r.stdout + r.stderr


def t_pron_no_kond():
    P = json.loads((ROOT / 'content/remotion/assets/pronunciation.json').read_text(encoding='utf-8'))
    assert not [w for w in P['words'] if w['written'] == 'Կոնդ'], 'замена Կոնդ→Քոնդ убрана (A16)'
    import vo_eleven as V
    t, _ = V.pron_rules(['Կոնդում մի պատուհան կա։'])
    assert t == ['Կոնդում մի պատուհան կա։'], t


def t_kit_sfx():
    """v5 Конд (16.12, «звуков мало»): каждый элемент kit плана получает звук ElevenLabs, если рядом (±0,15 с) нет своего."""
    d = {'setpiece': 'x', 'kit': [{'el': 'icon', 'name': 'pin', 'at': 1.0}, {'el': 'arrow', 'from': [0, 0], 'to': [1, 1], 'at': 2.0}],
         'sfx': [{'file': 'content/sfx/soft_tap-1.mp3', 'at': 2.05}]}
    xs = lay.sfx_of(d)
    assert [round(x['at'], 2) for x in xs] == [2.05, 1.0], xs          # стрелку закрывает свой звук, значку — авто
    assert 'hero_place-1' in xs[1]['file'], xs                          # 17.12: значок «pin» = смысл place → щелчок булавки
    k = {'layout': 'kinetic', 'props': {'words': [{'text': 'ԱԲ', 'at': 0, 'fill': 'ink'}]}, 'kit': [{'el': 'circle', 'box': [0, 0, 1, 1], 'at': 0.7}]}
    assert {round(x['at'], 2) for x in lay.sfx_of(k)} == {0.0, 0.7}, lay.sfx_of(k)
    assert lay.sfx_of({'kit': [{'el': 'icon', 'name': 'pin', 'at': 1.0, 'sfx': False}]}) == []


def t_icon_sound_by_meaning():
    """hero-sound (17.12): звук иконки — по смыслу (ICON_SOUND), в такт рисованию линии (at + lead); герой и значок одного смысла звучат одинаково;
    мелкий значок тише на 4 dB; все файлы таблицы лежат в content/sfx/; вариант чередуется между планами (С16)."""
    for m, (files, db, lead) in lay.ICON_SOUND.items():
        assert len(files) == 2 and all((ROOT / lay.SFX / f'{f}.mp3').is_file() for f in files), m
        assert db <= -18 and 0 <= lead <= 0.1, m
    h = lay.sfx_of({'setpiece': 'x', 'kit': [{'el': 'hero', 'id': 'time', 'x': 540, 'y': 600, 'at': 1.0}]})
    i = lay.sfx_of({'setpiece': 'x', 'kit': [{'el': 'icon', 'name': 'clock', 'x': 540, 'y': 600, 'at': 1.0}]})
    assert len(h) == len(i) == 1 and h[0]['file'] == i[0]['file'] and 'hero_time' in h[0]['file'] and abs(h[0]['at'] - 1.05) < 1e-6, (h, i)
    s = lay.sfx_of({'setpiece': 'x', 'kit': [{'el': 'icon', 'name': 'family', 'x': 1, 'y': 1, 'at': 1.0, 'small': True}]})
    assert s[0]['db'] == lay.ICON_SOUND['family'][1] + lay.SMALL_ICON_DB, s
    a = lay.sfx_of({'setpiece': 'x', 'kit': [{'el': 'hero', 'id': 'loss', 'at': 0.5}]}, 0)[0]['file']
    b = lay.sfx_of({'setpiece': 'x', 'kit': [{'el': 'hero', 'id': 'loss', 'at': 0.5}]}, 1)[0]['file']
    assert a != b, 'варианты звука чередуются между планами'
    assert lay.sfx_of({'kit': [{'el': 'icon', 'name': 'arch', 'at': 1.0}]})[0]['file'].endswith(('soft_pop-1.mp3', 'pin_drop-1.mp3')), 'без своего звука — прежний'


def t_kit_icon_dict():
    """Конд v7 (стиль A, 16.12): значок kit — смысл словаря icons/dict.json или старое имя (kit_alias); без смысла — None (сборка краснеет)."""
    assert lay.kit_icon_id('place') == 'place' and lay.kit_icon_id('arch') == 'arch'
    assert lay.kit_icon_id('pin') == 'place' and lay.kit_icon_id('crane') == 'build' and lay.kit_icon_id('eye') == 'shock'
    assert lay.kit_icon_id('money') is None and lay.kit_icon_id('stone') is None and lay.kit_icon_id('xyz') is None
    src = (ROOT / 'content/remotion/src/kit/Overlay.tsx').read_text(encoding='utf-8')
    assert '<LineIcon' in src and '<InkIcon' not in src, 'слой kit должен рисовать значки стилем A (LineIcon), не InkIcon'
    it = (ROOT / 'content/remotion/src/parts/Items.tsx').read_text(encoding='utf-8')
    assert 'DrawnIcon' in it and "iconId(it.name ?? 'moon', 'items')" in it


def t_split_one_mark():
    """v4 Конд (15.12): фаза «one» и рамка выделения mark — проверка props, события со звуком (С31), подпись выноски — текст плана."""
    d = {'layout': 'split', 'dur': 2.0, 'props': {'phases': [{'at': 0, 'kind': 'one', 'a': {'src': 'work/kond/a.jpg', 'label': '2019'},
                                                              'mark': {'at': 0.2, 'box': [100, 700, 500, 1200], 'label': 'կամարի հետքը'}}]}}
    assert lay.validate(d) == [], lay.validate(d)
    kinds = [k for _, k in lay.events(d)]
    assert kinds == ['phase', 'mark', 'callout'], kinds
    assert lay.uncovered(d) == []                                   # auto_sfx ставит звук на рамку и подпись
    assert (0.82, 'կամարի հետքը') in [(round(a, 2), t) for a, t in lay.texts(d)]
    bad = copy.deepcopy(d); bad['props']['phases'][0].pop('a'); has(lay.validate(bad), 'one')
    bad = copy.deepcopy(d); bad['props']['phases'][0]['mark'] = {'at': 0.2}; has(lay.validate(bad), 'mark')
    for sb, ok in ((True, False), ('да', False), ([1150, 1420], True), (False, True)):   # v5 (16.12): subBand — [y0, y1] или false
        x = copy.deepcopy(d); x['props']['subBand'] = sb
        assert (lay.validate(x) == []) == ok, (sb, lay.validate(x))
    k = {'layout': 'kinetic', 'props': {'words': [{'text': 'ԱՊԱՍՏԱՆ', 'at': 0, 'fill': 'ink', 'note': '17 ընտանիք'}]}}
    assert (0.32, '17 ընտանիք') in [(round(a, 2), t) for a, t in lay.texts(k)]


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f(); print('ok  ', k)
            except AssertionError as e:
                bad += 1; print('FAIL', k, e)
            except Exception as e:
                bad += 1; print('ERR ', k, type(e).__name__, e)
    shutil.rmtree(TMP, ignore_errors=True)
    print('итог:', 'ЗЕЛЁНЫЙ' if not bad else f'КРАСНЫХ {bad}')
    sys.exit(1 if bad else 0)
