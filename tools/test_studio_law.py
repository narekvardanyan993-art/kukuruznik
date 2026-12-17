#!/usr/bin/env python3
"""Тесты закона студийного монтажа (A11, docs/STUDIO.md): python3 tools/test_studio_law.py
Зелёная сцена — зелёная; каждое правило краснеет своим случаем; до r29 закон молчит; по mp4 — тишина и диапазон громкости.
Не нужны ни звуки, ни фото, ни календарь: сцена собирается здесь же."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import studio_law as sl

TMP = Path(tempfile.mkdtemp(prefix='chka-studio-'))
AX = {'open': 'тишина и слово', 'form': 'через один предмет', 'look': 'C', 'tempo': 'смешанный', 'sound': 'атмосфера', 'length': 'средний', 'final': 'факт'}
PH = [{'text': 'Կոնդում մի պատուհան կա՝ հին կամարի մեջ։', 'pause': 0.9, 'tone': 'утверждение'},
      {'text': 'Ջարդից փախած տասնյոթ ընտանիք այստեղ ապաստան գտան։', 'pause': 0.4, 'tone': 'утверждение'},
      {'text': 'Ու մզկիթը տուն դարձավ…', 'pause': 0.7, 'tone': 'утверждение'},
      {'text': 'Հիմա Կոնդը վերակառուցելու են։', 'pause': 1.2, 'tone': 'утверждение'},
      {'text': 'Իսկ պատուհանը դեռ կա։', 'pause': 0, 'tone': 'утверждение'}]


def scene():
    return copy.deepcopy({
        'name': 'g-studio-t', 'fps': 60, 'meta': {'release': 'r29', 'axes': dict(AX)},
        'shots': [{'setpiece': 'x-light', 'dur': 3.9, 'props': {'lightAt': 0.3}, 'sfx': [{'file': 'content/sfx/soft_bloom-1.mp3', 'at': 0.3}]},
                  {'src': 'work/a.jpg', 'dur': 1.3, 'zoom': [1.0, 1.04], 'hold': 0.6, 'details': [{'kind': 'ring', 'at': 0.2}],
                   'sfx': [{'file': 'content/sfx/gal_card-1.mp3', 'at': -0.3}, {'file': 'content/sfx/gal_dot-2.mp3', 'at': 0.1}]},
                  {'setpiece': 'x-17', 'dur': 4.6, 'props': {'lightsFrom': 0.25, 'homeAt': 2.6},
                   'sfx': [{'file': 'content/sfx/soft_drop-1.mp3', 'at': -0.4}, {'file': 'content/sfx/gal_accent-1.mp3', 'at': 2.75}]},
                  {'src': 'work/b.jpg', 'dur': 2.4, 'zoom': [1.04, 1.0], 'hold': 0.8, 'details': [{'kind': 'label', 'at': 0.6}],
                   'sfx': [{'file': 'content/sfx/gal_pan-2.mp3', 'at': 0.0}]},
                  {'setpiece': 'x-sheets', 'dur': 6.2, 'props': {'sheetsAt': 0.45, 'finalAt': 3.5},
                   'sfx': [{'file': 'content/sfx/soft_paper-1.mp3', 'at': 0.45}, {'file': 'content/sfx/soft_paper-2.mp3', 'at': 0.9},
                           {'file': 'content/sfx/gal_accent-2.mp3', 'at': 3.5}]}]})


def has(err, frag):
    assert any(frag in e for e in err), f'нет «{frag}» в {err}'


def t_green():
    S = scene()
    e = sl.law_rhythm(S) + sl.law_motion(S) + sl.law_sound_studio(S) + sl.law_voice_studio(S, PH) + sl.law_axes(S, [])
    assert e == [], e


def t_before_r29_silent():
    S = scene(); S['meta']['release'] = 'r28'; S['shots'] = [dict(d, dur=3) for d in S['shots']]
    assert sl.law_studio(S) == [] and sl.studio_render_errors(S, TMP / 'нет.mp4') == []


def t_rhythm():
    S = scene()
    for d in S['shots']:
        d['dur'] = 3.0
    has(sl.law_rhythm(S), 'С4 ритм: длинный план')
    has(sl.law_rhythm(S), 'разброс длин')
    S = scene(); S['shots'][0]['props']['lightAt'] = 0.9; S['shots'][0]['sfx'][0]['at'] = 0.9; has(sl.law_rhythm(S), 'С1 первая секунда')
    S = scene(); S['shots'][4]['sfx'].pop(); S['shots'][4]['props'].pop('finalAt'); has(sl.law_rhythm(S), 'С3 план 5')
    S = scene(); S['shots'][4]['dur'] = 0.8; has(sl.law_rhythm(S), 'С6 финал')
    S = scene(); S['shots'][3]['details'][0]['at'] = 2.2; has(sl.law_rhythm(S), 'С7 план 4')


def t_beat_grid():
    """V2-A по сетке музыки: длины из "beats" × beat (как build_v2 timeline), времена плана «…_at» — события; не «план 0 с»."""
    S = scene()
    S['beat'] = {'first': 0.5, 'period': 0.5}
    for d, b in zip(S['shots'], (8, 2, 9, 5, 12)):
        d.pop('dur'); d['beats'] = b
    assert sl.durations(S) == [4.5, 1.0, 4.5, 2.5, 6.0], sl.durations(S)
    e = sl.law_rhythm(S); assert not [x for x in e if 'С6' in x or 'С4' in x], e
    S['shots'][4]['beats'] = 1; has(sl.law_rhythm(S), 'С6 финал: последний план 0.5')
    S = scene(); S['shots'][0] = {'src': 'work/a.jpg', 'dur': 2, 'reveal_at': 0.2, 'zoom': [1.0, 1.02]}
    assert not [x for x in sl.law_rhythm(S) if 'С1' in x], sl.law_rhythm(S)


def t_motion():
    S = scene(); S['shots'][1]['zoom'] = [1.0, 1.1]; has(sl.law_motion(S), 'больше 6% за план')
    S = scene(); S['shots'][1]['zoom'] = [1.0, 1.06]; S['shots'][1]['dur'] = 0.6; has(sl.law_motion(S), 'в секунду')
    S = scene(); S['shots'][2] = {'src': 'work/c.jpg', 'dur': 4.6, 'zoom': [1.0, 1.03], 'hold': 0.8, 'details': [{'kind': 'ring', 'at': 0.2}]}
    has(sl.law_motion(S), 'С10 планы 2–3')
    # стоп на детали (С9 hold): без hold камера едет до конца — красный; зум по умолчанию тоже движение; "zoom": [z, z] — можно без hold
    S = scene(); S['shots'][3].pop('hold'); has(sl.law_motion(S), 'С9 план 4: камера едет до конца плана')
    S = scene(); S['shots'][3].pop('hold'); S['shots'][3].pop('zoom'); has(sl.law_motion(S), 'зум по умолчанию')
    S = scene(); S['shots'][3].pop('hold'); S['shots'][3]['zoom'] = [1.02, 1.02]; assert not [e for e in sl.law_motion(S) if 'С9' in e]
    S = scene(); S['shots'][1]['hold'] = 0.5; has(sl.law_motion(S), 'стоп на детали')
    S = scene(); S['shots'][1]['dur'] = 0.9; has(sl.law_motion(S), 'С9 план 2: камера едет')   # стоп ≤ 60 % плана: 0,54 < 0,6
    S = scene(); S['shots'][1]['transition'] = {'kind': 'inkWipe', 'dur': 1.2}; has(sl.law_motion(S), 'дольше 0.8')
    S['shots'][1]['transition']['breath'] = True; assert not [e for e in sl.law_motion(S) if 'С11' in e]
    S['shots'][3]['transition'] = 'paperTurn'; has(sl.law_motion(S), 'кроме прямого реза')
    S = scene(); S['shots'][1]['transition'] = 'dark'; S['shots'][3]['darken'] = True; has(sl.law_motion(S), 'С12 затемнений 2')


def t_cam_hold():
    """build_v2 cam_a: без hold — прогресс t/dur (старые ролики не меняются); с hold — цель к dur − hold, дальше стоит, подход без рывка."""
    sys.path.insert(0, str(ROOT / 'content/remotion/v2'))
    import build_v2 as b2
    sh = type('Sh', (), {})(); sh.dur, sh.d = 3.0, {}
    assert all(abs(b2.cam_a(sh, t) - t / 3.0) < 1e-9 for t in (0, 0.7, 1.5, 2.9))
    sh.d = {'hold': 1.0}
    assert b2.cam_a(sh, 0) == 0 and b2.cam_a(sh, 2.0) == 1 and b2.cam_a(sh, 2.9) == 1
    v_end = (b2.cam_a(sh, 2.0) - b2.cam_a(sh, 1.98)) / 0.02
    assert v_end < 0.05, v_end                                  # у цели скорость почти 0 — мягкая остановка
    sh.d = {'hold': 5.0}; assert b2.cam_a(sh, 1.2) == 1          # стоп не длиннее 60 % плана: цель на 1,2 с


def t_sound():
    S = scene()
    for d in S['shots']:
        d['sfx'] = [x for x in d['sfx'] if x['at'] >= 0]
    has(sl.law_sound_studio(S), 'С14 J-cut: 0')
    S = scene(); S['shots'][0]['sfx'].append({'file': 'x.mp3', 'at': -0.2}); has(sl.law_sound_studio(S), 'раньше начала ролика')
    S = scene(); S['shots'][2]['sfx'][0]['at'] = -1.6; has(sl.law_sound_studio(S), 'J-cut 0.1–1')
    S = scene()
    for d in S['shots'][1:]:
        d['sfx'].append({'file': 'content/sfx/impact_soft-1.mp3', 'at': 0.0})
    e = sl.law_sound_studio(S); has(e, 'С15 удары на 4 из 4'); has(e, 'С16 звук «impact_soft-1.mp3» 4 раз')
    S = scene(); S['shots'][4]['sfx'] = [{'file': 'content/sfx/soft_drop-1.mp3', 'at': 0.3 * k, 'rate': r} for k, r in enumerate((1, 0.96, 1.04, 0.98, 1.02))]
    assert not [e for e in sl.law_sound_studio(S) if 'С16' in e], sl.law_sound_studio(S)   # тот же файл, но каждый раз своя высота
    S['shots'][4]['sfx'][1]['rate'] = 1.3; has(sl.law_sound_studio(S), '±1 полутон')
    S = scene(); S['shots'][4]['props'] = {}; S['shots'][4]['sfx'] = []; S['shots'][4]['events'] = [0.4, 2.5, 4.4]
    assert not [e for e in sl.law_rhythm(S) if 'С3' in e], sl.law_rhythm(S)          # номер объявил свои такты


def t_voice():
    ph = copy.deepcopy(PH)
    for p in ph[:-1]:
        p['pause'] = 0.7
    e = sl.law_voice_studio({}, ph); has(e, 'разброс 0.0'); has(e, 'перед последней фразой 0.7'); has(e, 'соседние паузы равны')
    ph = copy.deepcopy(PH); ph[2]['text'] = 'Ու մզկիթը տուն դարձավ։'; has(sl.law_voice_studio({}, ph), 'С23 все фразы кончаются «։»')
    ph = [dict(p, text='մեկ երկու երեք չորս հինգ։') for p in PH]; ph[1]['text'] = 'մեկ երկու երեք չորս հինգ վեց…'
    e = sl.law_voice_studio({}, ph); has(e, 'нужна фраза ≤ 4'); has(e, 'подряд почти одной длины')
    ph = copy.deepcopy(PH); ph[1]['text'] = 'Ապաստան գտան ՞'; has(sl.law_voice_studio({}, ph), 'С24 фраза 2')
    ph = copy.deepcopy(PH); ph[1]['text'] = 'Ապաստա՞ն գտան'; assert not [e for e in sl.law_voice_studio({}, ph) if 'С24' in e]


def t_reading():
    words, t = [], 0.0
    for p in PH:
        for w in sl._words(p['text']):
            words.append({'w': w, 'start': t, 'end': t + 0.45}); t += 0.5
        t += p['pause']
    assert sl.law_reading({}, words, PH) == [], sl.law_reading({}, words, PH)
    fast = [dict(w, start=w['start'] * 0.3, end=w['end'] * 0.3) for w in words]
    has(sl.law_reading({}, fast, PH), 'быстрее 17')


def t_cuts():
    """С5: резы (3,9 · 5,2 · 9,8 · 12,2 с) не посреди слова; на начале фразы — не больше половины."""
    S = scene(); S['vo'] = {'at': 0.5}
    w = lambda a, b: {'w': 'բառ', 'start': a, 'end': b}
    words = [w(0.0, 0.6), w(0.7, 1.4), w(2.0, 3.0), w(3.6, 4.4), w(5.0, 6.0), w(7.0, 8.6), w(10.0, 11.0)]   # резы — в паузах/в конце мысли
    assert sl.law_cuts(S, words, [0.0, 2.0, 7.0]) == [], sl.law_cuts(S, words, [0.0, 2.0, 7.0])
    bad = words[:3] + [w(3.2, 3.8)] + words[4:]                             # слово 3,7–4,3 с (голос с 0,5 с) идёт через рез 3,9
    has(sl.law_cuts(S, bad, [0.0]), 'С5 рез 1→2 на 3.90 с — посреди слова')
    st = [3.5, 4.8, 9.4]                                                     # три фразы начинаются ровно на резах 3,9 / 5,2 / 9,8
    has(sl.law_cuts(S, words, st), '3 из 4 ровно на начале фразы')
    assert sl.law_cuts(dict(S, vo=None), words, st) == []                    # без голоса — нечего сверять


def t_contrast():
    """§7: контраст текста вида к самому тёмному месту стены; настоящие виды репозитория — зелёные; бледный приглушённый — красный."""
    assert abs(sl.contrast((0, 0, 0), (255, 255, 255)) - 21) < 1e-6 and abs(sl.contrast((9, 9, 9), (9, 9, 9)) - 1) < 1e-6
    assert sl._rgb('rgba(0,0,0,0.5)', (255, 255, 255)) == (128, 128, 128)
    for L in 'ABCD':
        assert sl.law_contrast({'look': L}) == [], (L, sl.law_contrast({'look': L}))
    d = TMP / 'looks'; d.mkdir(exist_ok=True)
    t = (sl.LOOKS_DIR / 'look-C.tsx').read_text(encoding='utf-8')
    (d / 'look-C.tsx').write_text(re.sub(r'"muted": "#[0-9A-Fa-f]{6}"', '"muted": "#8A8279"', t), encoding='utf-8')
    has(sl.law_contrast({'look': 'C'}, d), '§7 контраст вида C: muted #8A8279')
    has(sl.law_contrast({'look': 'Z'}, d), 'не прочитан')


def t_axes():
    S = scene(); S['meta'].pop('axes'); has(sl.law_axes(S, []), 'С27 meta.axes: нет осей')
    P = {'meta': {'axes': dict(AX, form='письмо', look='A', tempo='быстрый')}}
    e = sl.law_axes(scene(), [('r28 g-x', P)]); has(e, 'начало меняется первым'); has(e, 'отличие по 3 осям')
    P = {'meta': {'axes': dict(AX, open='звук эпохи', form='письмо', look='A', length='длинный')}}
    assert sl.law_axes(scene(), [('r28 g-x', P)]) == []
    # прошлые сцены берутся из журнала (файл сцены по столбцу «файл»)
    d = TMP / 'scenes'; d.mkdir(exist_ok=True); (d / 'g-old.json').write_text(json.dumps({'meta': {'axes': AX}}), encoding='utf-8')
    has(sl.law_studio(scene(), [{'файл': 'g-old', 'ролик': 'r28'}], d), 'как у r28 g-old')


FF = str(ROOT / '_bin/ffmpeg') if (ROOT / '_bin/ffmpeg').exists() else shutil.which('ffmpeg')   # на Маке ffmpeg в _bin/ (CLAUDE.md §3)


def t_render():
    if not FF:
        print('  (нет ffmpeg — проверка по mp4 пропущена)'); return
    S = scene()
    ok, bad = TMP / 'ok.mp4', TMP / 'bad.mp4'
    base = [FF, '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=white:s=108x192:r=60:d=3']
    subprocess.run(base + ['-f', 'lavfi', '-i', 'anoisesrc=d=3:c=pink:a=0.05', '-shortest', '-c:a', 'aac', str(ok)], check=True)
    subprocess.run(base + ['-f', 'lavfi', '-i', 'anoisesrc=d=3:c=pink:a=0.05', '-af', "volume='if(between(t,1,1.5),0,1)':eval=frame",
                           '-shortest', '-c:a', 'aac', str(bad)], check=True)
    assert not [e for e in sl.studio_render_errors(S, ok, FF) if 'С18' in e], sl.studio_render_errors(S, ok, FF)
    has(sl.studio_render_errors(S, bad, FF), 'С18 цифровая тишина')
    S['audio'] = {'silence_ok': [[0.9, 1.6]]}; assert not [e for e in sl.studio_render_errors(S, bad, FF) if 'С18' in e]
    assert sl.lra(ok, FF) is not None, 'LRA не прочитан из ebur128'


def t_frame0():
    """С41 (Нарек 17.12): кадр 0 не пустой. Однотонный лист, лист с точкой посередине и бледный градиент — красные; кадр с крупным
    объектом во весь кадр — зелёный; до r29 молчит; С41 входит в studio_render_errors."""
    if not FF:
        print('  (нет ffmpeg — С41 по mp4 пропущен)'); return
    mk = lambda name, *src: (subprocess.run([FF, '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', ','.join(src), '-frames:v', '2', '-pix_fmt', 'yuv420p',
                                             str(TMP / name)], check=True), TMP / name)[1]
    flat = mk('flat.mp4', 'color=c=0xF1ECE2:s=1080x1920:r=30:d=1')
    dot = mk('dot.mp4', 'color=c=0xF1ECE2:s=1080x1920:r=30:d=1', 'drawbox=x=480:y=900:w=120:h=120:color=0x1E1B18:t=fill',
             'drawbox=x=460:y=1500:w=160:h=36:color=0x8A8279:t=fill')   # «подпись» мелко внизу
    pale = mk('pale.mp4', 'gradients=s=1080x1920:r=30:d=1:c0=0xEDE7DC:c1=0xE2DBCF:x0=0:y0=0:x1=1080:y1=1920')
    full = mk('full.mp4', 'testsrc2=s=1080x1920:r=30:d=1')
    big = mk('big.mp4', 'color=c=0xF1ECE2:s=1080x1920:r=30:d=1', 'drawbox=x=140:y=420:w=800:h=1000:color=0x8E3B2E:t=fill',
             'drawbox=x=300:y=600:w=480:h=300:color=0x1E1B18:t=fill')
    has(sl.law_frame0(flat, FF), 'С41 кадр 0 однотонный')
    e = sl.law_frame0(dot, FF); has(e, 'С41 кадр 0 однотонный'); has(e, 'С41 кадр 0 пустой')
    has(sl.law_frame0(pale, FF), 'без контраста')
    assert sl.law_frame0(full, FF) == [], (sl.frame0_stats(full, FF), sl.law_frame0(full, FF))
    assert sl.law_frame0(big, FF) == [], (sl.frame0_stats(big, FF), sl.law_frame0(big, FF))
    has(sl.law_frame0(TMP / 'нет.mp4', FF), 'не прочитан')
    has(sl.studio_render_errors(scene(), flat, FF), 'С41')
    S = scene(); S['meta']['release'] = 'r28'
    assert sl.studio_render_errors(S, flat, FF) == []


def t_hook_frame0():
    """С41б: крючок-текст в кадре 0. Сплит «Крытого рынка» (подпись с 0,1 с) — красный; слово кинетики с 0 — зелёный; нет hook_text — красный."""
    split = lambda at: {'layout': 'split', 'dur': 2.1, 'props': {'phases': [{'at': at, 'kind': 'one', 'a': {'src': 'a.jpg', 'label': 'ԽԱԲՈՒՄ Է'}}]}}
    S = L(hook_text='Այս շենքը քեզ խաբում է'); S['shots'][0] = split(0.0)
    assert sl.law_hook_frame0(S) == [], sl.law_hook_frame0(S)          # 17.12: cap_at 0 по умолчанию у первой фазы — подпись сразу
    S['shots'][0]['props']['phases'][0]['cap_at'] = 0.1; has(sl.law_hook_frame0(S), 'появляется на 0.10 с')   # явное проявление — красный
    S['shots'][0]['props']['phases'][0].pop('cap_at')
    S['shots'][0]['kit'] = [{'el': 'text', 'text': 'ԽԱԲՈՒՄ Է', 'at': 0}]
    assert sl.law_hook_frame0(S) == [], sl.law_hook_frame0(S)
    S['shots'][0] = {'layout': 'kinetic', 'dur': 2, 'props': {'words': [{'at': 0, 'text': 'ԽԱԲՈՒՄ'}, {'at': 0.8, 'text': 'Է'}]}}
    assert sl.law_hook_frame0(S) == [], sl.law_hook_frame0(S)
    S['shots'][0]['props']['words'][0]['at'] = 0.4; has(sl.law_hook_frame0(S), 'нужен в кадре 0')
    has(sl.law_hook_frame0(L()), 'нет meta.hook_text')
    T = L(hook_text='x'); T['shots'][0] = {'src': 'a.jpg', 'dur': 2}; has(sl.law_hook_frame0(T), 'нет текста')
    T['shots'][0]['cap'] = 'Այստեղ'; has(sl.law_hook_frame0(T), 'появляется на 0.10 с')      # build_v2: cap_at по умолчанию 0,1
    T['shots'][0]['cap_at'] = 0; assert sl.law_hook_frame0(T) == [], sl.law_hook_frame0(T)
    assert sl.law_hook_frame0(L(release='r29')) == []
    assert 'law_hook_frame0' in sl.law_lessons.__code__.co_names
    m = json.loads((ROOT / 'content/scenes/g-market.json').read_text(encoding='utf-8'))
    assert sl.law_hook_frame0(m) == [], sl.law_hook_frame0(m)   # g-market после cap_at 0 по умолчанию — зелёный (отзыв Нарека 17.12 02:28)


def t_reading_spoken_numbers():
    """A13: «1687-ին» в голосе — 4 слова; С25 берёт длину фразы из "phrases" words.json, а не режет слова по письменному тексту."""
    ph = [{'text': 'Սա մզկիթն է՝ կառուցված 1687-ին։', 'pause': 0.6}, {'text': 'Չկա, բայց կա։', 'pause': 0}]
    spoken = 'Սա մզկիթն է՝ կառուցված հազար վեց հարյուր ութսունյոթին։ Չկա, բայց կա։'.split()
    ws, t = [], 0.0
    for w in spoken:
        ws.append({'w': w, 'start': t, 'end': t + 0.4})
        t += 0.45
    sp = [{'start': 0.0, 'end': ws[7]['end']}, {'start': ws[8]['start'], 'end': ws[10]['end']}]
    assert sl.law_reading({}, ws, ph, sp) == [], sl.law_reading({}, ws, ph, sp)
    fast = [{'start': 0.0, 'end': 0.5}, sp[1]]
    has(sl.law_reading({}, ws, ph, fast), 'фраза 1')         # рычаг: короткая фраза голоса — красное


def t_pace():
    """С32 (Нарек 16.12): видимая смена не реже 1,5 с внутри плана; звук промежуток не закрывает; значок kit / слово раскладки — закрывают."""
    S = {'meta': {'release': 'r29'}, 'shots': [{'dur': 3.0, 'src': 'a.jpg', 'sfx': [{'file': 'x.mp3', 'at': 1.5}]}]}
    has(sl.law_pace(S), 'С32 план 1: 3.0 с без видимой смены')
    S['shots'][0]['kit'] = [{'el': 'icon', 'name': 'pin', 'at': 1.4}, {'el': 'arrow', 'from': [0, 0], 'to': [1, 1], 'at': 2.2}]
    assert sl.law_pace(S) == [], sl.law_pace(S)
    K = {'shots': [{'dur': 2.9, 'layout': 'kinetic', 'props': {'words': [{'at': 0, 'text': 'ԱԲ', 'fill': 'ink'}, {'at': 1.45, 'text': 'ԳԴ', 'fill': 'ink'}]}}]}
    assert sl.law_pace(K) == [], sl.law_pace(K)
    K['shots'][0]['dur'] = 3.2
    has(sl.law_pace(K), 'С32 план 1: 1.8 с')
    assert 'law_pace' in sl.law_studio.__code__.co_names, 'С32 должен входить в law_studio'


def t_studio_pilot_flag():
    """A13: "meta.studio": true включает закон и в слоте до r29 (пилот Конда в r28); без флага r28 — старый закон."""
    S = {'meta': {'release': 'r28'}, 'shots': [{'dur': 3}]}
    assert not sl.on(S) and sl.law_studio(S) == []
    S['meta']['studio'] = True
    assert sl.on(S) and sl.law_studio(S), 'с флагом studio закон должен проверять сцену'


def L(**meta):
    m = {'release': 'r30'}
    m.update(meta)
    return {'name': 'g-lessons-t', 'meta': m, 'shots': [{'dur': 10}, {'dur': 10}, {'dur': 10}]}


def t_lessons_silent_before_r30():
    """С35–С40 с r30 или с meta.lessons; r29 и Конд (r28) задним числом не краснеют."""
    S = L(release='r29')
    S['shots'][0]['kit'] = [{'el': 'arrow', 'dur': 2.0, 'color': '#ff0000'}, {'el': 'box', 'dur': 0.05, 'color': '#00ff00'}]
    assert sl.law_lessons(S) == [] and not sl.lessons_on(S)
    S['meta']['lessons'] = True
    assert sl.lessons_on(S) and sl.law_enter(S)


def t_hook5():
    ph = lambda a, b: [{'start': a, 'end': a + 2, 'text': 'x'}, {'start': b, 'end': b + 2, 'text': 'y'}]
    assert sl.law_hook5(L(), ph(0.0, 4.0)) == []
    assert any('голос входит' in e for e in sl.law_hook5(L(), ph(1.6, 4.0)))
    assert any('ставка' in e for e in sl.law_hook5(L(), ph(0.2, 5.6)))
    assert sl.law_hook5(L(), []) == []                                # нет голоса — молчит


def t_payoff_not_in_middle():
    assert sl.law_payoff(L(payoff_at=24)) == []                       # 24 из 30 = 80 %
    assert sl.law_payoff(L(payoff_at=18)) == []                       # ровно 60 %
    assert any('развязка' in e for e in sl.law_payoff(L(payoff_at=15)))   # середина
    assert any('payoff_at' in e for e in sl.law_payoff(L()))          # не объявлена — красный


def t_phrase_gap():
    ph = [{'start': 0, 'end': 2}, {'start': 2.9, 'end': 5}, {'start': 7.0, 'end': 9}]
    e = sl.law_phrase_gap(L(), ph)
    assert len(e) == 1 and 'фразами 2 и 3' in e[0], e                # 0,9 с можно, 2,0 с — нет
    assert sl.law_phrase_gap(L(release='r29'), ph) == []


def t_accent_one_color():
    d = TMP / 'looks'
    d.mkdir(exist_ok=True)
    (d / 'look-C.tsx').write_text('export const SPEC: any = {\n"bg": {"mode": "paper"}, "ink": "#3C2D1E", "muted": "#7A6A55", "accent": "#8E3B2E"\n};\n', encoding='utf-8')
    S = L()
    S['shots'][0]['kit'] = [{'el': 'arrow', 'color': '#3C2D1E'}, {'el': 'ring', 'color': '#A0452F'}, {'el': 'box', 'color': '#F4ECDC'}]   # тушь, бумага, красный оттенок
    assert sl.law_accent(S, d) == []
    S['shots'][1]['kit'] = [{'el': 'arrow', 'color': '#2E6F8E'}]       # второй цвет — синий
    e = sl.law_accent(S, d)
    assert e and 'акцентных цветов 2' in e[0], e
    assert len(sl.accent_hues(['#E00000', '#E0000F'])) == 1 and len(sl.accent_hues(['#E00000', '#00E000', '#808080'])) == 2


def t_enter_dur():
    S = L()
    S['shots'][0]['kit'] = [{'el': 'arrow', 'dur': 0.5}, {'el': 'box', 'dur': 0.37}, {'el': 'icon', 'dur': 1.2}, {'el': 'flash', 'dur': 0.2}, {'el': 'ring'}]
    assert sl.law_enter(S) == []
    S['shots'][0]['kit'] += [{'el': 'callout', 'dur': 0.2}, {'el': 'arrow', 'dur': 0.9}]
    e = sl.law_enter(S)
    assert len(e) == 2 and 'callout' in e[0] and 'arrow' in e[1], e


def t_music_without_vocals():
    cat = {'a': {'file': 'content/music/a.mp3', 'vocals': False}, 'b': {'file': 'content/music/b.mp3', 'vocals': True}, 'c': {'file': 'content/music/c.mp3'}}
    ok = lambda f: sl.law_music_vocals(dict(L(), audio={'music': f}), cat)
    assert ok('content/music/a.mp3') == [] and sl.law_music_vocals(L(), cat) == []
    assert any('вокал не исключён' in e for e in ok('content/music/b.mp3')) and any('вокал не исключён' in e for e in ok('content/music/c.mp3'))
    assert any('не в content/music/catalog.json' in e for e in ok('content/music/zzz.mp3'))


def t_lessons_in_law_studio():
    S = L()
    S['audio'] = {'music': 'content/music/zzz.mp3'}
    assert any('С40' in e for e in sl.law_studio(S)), 'law_studio должен включать правила из уроков'


def t_hero_contrast():
    """С42 (17.12 04:02): линия иконки-героя ≥ 4,5:1 к фону под ней. С подложкой читается на любом фото; без подложки — только на тёмном/ровном;
    числа подложки в studio_law совпадают с Overlay.tsx."""
    h = {'id': 'house', 'at': 0, 'out': 2, 'x': 540, 'y': 760, 'size': 340}
    flat = lambda c: (lambda t, x, y, s: [c] * 300)
    assert sl.law_hero_contrast([h], flat((255, 255, 255))) == [], 'белое фото + подложка — читается'
    assert sl.law_hero_contrast([h], flat((20, 20, 20))) == []
    has(sl.law_hero_contrast([dict(h, plate=False)], flat((230, 226, 215))), 'С42')
    assert sl.law_hero_contrast([dict(h, plate=False)], flat((30, 28, 40))) == [], 'без подложки на тёмном ровном — можно'
    half = lambda t, x, y, s: [(255, 255, 255)] * 20 + [(10, 10, 10)] * 280     # светлая «дырка» 6,7 % — худшие 5 % её видят
    has(sl.law_hero_contrast([dict(h, plate=False)], half), 'С42')
    has(sl.law_hero_contrast([h], lambda *a: None), 'не прочитан')
    ov = (ROOT / 'content/remotion/src/kit/Overlay.tsx').read_text(encoding='utf-8')
    r, g, b = sl.HERO_PLATE_RGB
    assert f'r: {r}, g: {g}, b: {b}, a: {sl.HERO_PLATE_A}, scale: {sl.HERO_PLATE_SCALE}' in ov, 'HERO_PLATE в Overlay.tsx разошёлся с studio_law'
    assert sl._rgb(sl.HERO_INK) == (244, 236, 220) and 'F4ECDC' in ov


if __name__ == '__main__':
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith('t_') and callable(f):
            try:
                f(); print('ok  ', k)
            except AssertionError as e:
                bad += 1; print('FAIL', k, e)
    shutil.rmtree(TMP, ignore_errors=True)
    print('итог:', 'ЗЕЛЁНЫЙ' if not bad else f'КРАСНЫХ {bad}')
    sys.exit(1 if bad else 0)
