#!/usr/bin/env python3
"""Тесты «звука как системы» (tools/sound_system.py) и гейта С34 «тихо под движением» (tools/studio_law.py):
python3 tools/test_sound_system.py — без сети и ключей; mp4 для гейта собирается здесь же из testsrc (ffmpeg из _bin)."""
import shutil, subprocess, sys, tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import sound_system as ss
import studio_law as sl
import watch_video as wv
import vo_whole as VW

TMP = Path(tempfile.mkdtemp(prefix='chka-sound-'))
FF = str(ROOT / '_bin/ffmpeg') if (ROOT / '_bin/ffmpeg').exists() else 'ffmpeg'
SR = ss.SR


def sine(sec, amp, f=1000.0):
    t = np.arange(int(sec * SR)) / SR
    x = amp * np.sin(2 * np.pi * f * t)
    return np.stack([x, x], axis=1)


def noise(sec, amp, seed=1):
    r = np.random.default_rng(seed).standard_normal(int(sec * SR)) * amp
    return np.stack([r, r], axis=1)


def t_loudness_bs1770():
    """1 кГц, амплитуда 0,1 в обоих каналах ≈ −20 LUFS (K-фильтр на 1 кГц ≈ +0,7 dB, −0,691 — константа BS.1770)."""
    v = ss.integrated(sine(3, 0.1))
    assert abs(v - (-20.0)) < 0.6, v
    t, m = ss.momentary(np.vstack([sine(1, 0.1), sine(1, 0.01)]), 0.1)
    assert m[t <= 1.0].min() > -21 and m[t >= 1.45].max() < -39, (m[:5], m[-5:])


def t_envelope_up_in_pause():
    """Подложка: под голосом −duck, в паузе голоса (≥ 0,5 с) возвращается к 0 (sidechain наоборот)."""
    vo = np.vstack([noise(1, 0.1), np.zeros((SR, 2)), noise(1, 0.1)])
    act = ss.voice_activity(vo)
    env = ss.bed_envelope(act, 9)
    assert env[50] < -8.5, env[50]          # 0,5 с: голос
    assert env[175] > -1.0, env[175]        # 1,75 с: пауза
    assert env[250] < -8.5, env[250]        # 2,5 с: снова голос
    short = np.vstack([noise(1, 0.1), np.zeros((int(0.1 * SR), 2)), noise(1, 0.1)])   # 0,1 с между словами — не пауза
    assert ss.voice_activity(short)[100:110].all()


def t_floor_holds():
    """Пол −23 LUFS: голос с паузой 1,2 с над очень тихой подложкой — после сведения в паузе не тише пола."""
    n = 4 * SR
    vo = np.vstack([noise(1.4, 0.12), np.zeros((int(1.2 * SR), 2)), noise(1.4, 0.12)])[:n]
    bed = noise(4, 0.012, seed=3)                     # подложка на ~22 dB тише голоса
    sfx = np.zeros((n, 2))
    x, rep = ss.mix(bed, sfx, vo, -14.0, 9.0)
    t, m = ss.momentary(x, 0.05)
    mf = m + (-14.0 - ss.integrated(x))
    assert mf[(t > 1.9) & (t < 2.5)].min() >= ss.FLOOR_LUFS, (mf[(t > 1.9) & (t < 2.5)].min(), rep)
    assert not rep['floor_low'], rep['floor_low'][:3]
    x0, rep0 = ss.mix(np.zeros((n, 2)), sfx, vo, -14.0, 9.0)       # подложки нет — поднимать нечего, отчёт честно говорит «ниже пола»
    assert rep0['floor_low'], 'без подложки пол держаться не может — отчёт должен это сказать'


def t_phrase_gains():
    """Выравнивание фраз: тихая фраза поднимается (не больше PHRASE_MAX_DB), громкая опускается."""
    vo = np.vstack([noise(1, 0.2), np.zeros((SR, 2)), noise(1, 0.05), np.zeros((SR, 2)), noise(1, 0.1)])
    act = ss.voice_activity(vo)
    g = ss.phrase_gains(vo, act)
    assert g[50] < -2.5 and abs(g[250]) <= ss.PHRASE_MAX_DB + 0.01 and g[250] > 2.5, (g[50], g[250])


def scene():
    return {'name': 'g-sound-t', 'fps': 60, 'vo': {}, 'audio': {},
            'shots': [{'setpiece': 'x-a', 'dur': 3.0, 'events': [0.2, 0.9, 1.6, 1.7], 'sfx': [{'file': 'content/sfx/light_click-1.mp3', 'at': 0.2}]},
                      {'layout': 'split', 'dur': 2.0, 'props': {'phases': [{'kind': 'one', 'at': 0.0, 'a': {'src': 'x.jpg'},
                                                                           'mark': {'at': 0.8, 'box': [0.1, 0.1, 0.5, 0.5]}}]},
                       'kit': [{'el': 'circle', 'at': 1.4}]},
                      {'setpiece': 'x-b', 'dur': 3.0, 'events': [0.3, 0.6, 0.9, 1.2, 1.5, 1.8, 2.1]}]}


class Skip(Exception):
    """Нет среды теста (T16): строка «пропущено», не красный."""


def t_fill_covers_events():
    """Авто-SFX: каждое видимое событие получает звук (кроме слишком тесных), не ближе MIN_GAP, (файл, высота) ≤ 2 раз; финальный аккорд есть."""
    import layouts as lay
    need = [f for files, _, _ in ss.TABLE.values() for f in files]
    miss = [f for f in need if not (ss.ROOT / f'{ss.SFX}{f}.mp3').is_file()]
    if miss:      # content/sfx/*.mp3 вне git (лежат на Маке): без них fill() честно ничего не подбирает
        raise Skip(f'нет {len(miss)} из {len(need)} звуков content/sfx/*.mp3 (они вне git)')
    S = scene()
    starts = [0.0, 3.0, 5.0]
    ev = []
    for i, d in enumerate(S['shots']):
        ev += [(starts[i] + float(x['at']), {'file': x['file'], 'db': x.get('db', -16), 'rate': x.get('rate')}) for x in lay.sfx_of(d, i)]
    out, added = ss.fill(S, ev, starts, 8.0)
    times = sorted(t for t, _ in out if not (isinstance(_, dict) and _.get('auto') == 'final'))
    for t, kind in ss.visual_events(S, starts):
        if 0 <= t <= 7.95:
            assert any(abs(t - s) <= ss.COVER for s in times) or any(abs(t - s) < ss.MIN_GAP for s in times), (t, kind, times)
    auto = [t for t, k in out if isinstance(k, dict) and k.get('auto') and k['auto'] != 'final']
    allt = sorted(t for t, _ in out)
    for t in auto:
        others = [s for s in allt if s != t]
        assert all(abs(t - s) >= ss.MIN_GAP - 1e-6 or abs(t - s) <= 1e-6 for s in others), (t, others)
    use = {}
    for _, k in out:
        if isinstance(k, dict):
            key = (Path(k['file']).name, round(float(k.get('rate') or 1), 3))
            use[key] = use.get(key, 0) + 1
    assert max(use.values()) <= ss.SAME_MAX, use
    assert any(a[1] == 'final' for a in added), added
    assert all(not ss.TABLE[a[1]][0][0].startswith('whoosh') for a in added if a[1] != 'final')
    for t, kind, f in added:
        assert (ROOT / f).is_file(), f                                  # только файлы библиотеки (ElevenLabs), не синтез


def t_quiet_under_motion_floor():
    """watch_video.quiet_under_motion: с полом −23 тихая (−26) секунда под движением — «тихо», без пола (медиана −15, разрыв 11) — нет."""
    motion = {0: 3.0, 1: 3.0, 2: 0.5}
    loud = {0.5: -15.0, 1.0: -15.0, 1.5: -26.0, 2.0: -15.0, 2.5: -40.0}
    assert wv.quiet_under_motion(motion, loud, 3) == []
    q = wv.quiet_under_motion(motion, loud, 3, floor=-23.0)
    assert [s for s, *_ in q] == [1], q                                 # секунда 2 тихая, но движения нет


def _mp4(path, audio):
    v = ['-f', 'lavfi', '-i', 'life=size=360x640:rate=30:mold=10:ratio=0.5']   # движение 8–16 по замеру watch_video
    a = {'silent': ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo'],
         'noise': ['-f', 'lavfi', '-i', 'anoisesrc=color=pink:amplitude=1.0:r=48000:d=4']}[audio]
    subprocess.run([FF, '-y', '-loglevel', 'error'] + v + a + ['-t', '4', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
                                                                '-c:a', 'aac', '-shortest', str(path)], check=True)


def t_gate_quiet_motion_red_green():
    """Гейт С34 по mp4: движение в тишине — красный; то же движение под ровным звуком — зелёный; помеченный провал — не считается."""
    S = {'meta': {'studio': True}, 'audio': {}}
    q, ok = TMP / 'quiet.mp4', TMP / 'ok.mp4'
    _mp4(q, 'silent')
    _mp4(ok, 'noise')
    e = sl.law_quiet_motion(S, q)
    assert e and all(x.startswith('С34') for x in e), e
    assert sl.law_quiet_motion(S, ok) == [], sl.law_quiet_motion(S, ok)
    S2 = {'meta': {'studio': True}, 'audio': {'silence_ok': [[0, 4.5]]}}
    assert sl.law_quiet_motion(S2, q) == []
    assert any('С34' in x for x in sl.studio_render_errors({'meta': {'release': 'r29'}, 'audio': {}}, q, FF))


def t_sfx_gain_relative_to_voice():
    """db звука события — от голоса: пик файла встаёт на VOICE_REF + db + SFX_LIFT (тихий файл тянется вверх, громкий — вниз)."""
    f = ROOT / 'content/sfx/num_fly-1.mp3'
    if not f.is_file():
        return
    g = ss.sfx_gain_db(f, -17, FF)
    assert abs(ss.file_peak_lufs(f, FF) + g - (ss.VOICE_REF - 17 + ss.SFX_LIFT)) < 0.01 or g == ss.SFX_GAIN_MAX


def t_narrator_mode():
    """«Живой рассказчик»: теги эмоций v3 по интонации, свой диапазон stability; обычный режим С26 не тронут."""
    phr = [{'text': 'Ա։', 'tone': 'утверждение'}, {'text': 'Բ՞։', 'tone': 'вопрос'}, {'text': 'Գ։', 'tone': 'тепло'}, {'text': 'Դ։', 'tone': 'утверждение'}]
    assert VW.text_of(phr) == 'Ա։ Բ՞։ Գ։ Դ։'
    assert VW.text_of(phr, narrator=True) == '[excited] Ա։ [curious] Բ՞։ [warmly] Գ։ Դ։'
    import vo_eleven as V
    assert all(t in V.AUDIO_TAGS for t in ('excited', 'curious', 'warmly'))
    assert VW.whole_settings(narrator=True)['stability'] == 0.30
    for bad in ((0.45, False), (0.45, True)):          # с 16.12 обычный режим — George 0,25–0,40; рассказчик 0,25–0,40
        try:
            VW.whole_settings(bad[0], narrator=bad[1])
            raise AssertionError(f'stability {bad} должен быть отказ')
        except RuntimeError:
            pass
    assert VW.drop_tag_words([{'w': '[curious]'}, {'w': 'Բ'}]) == [{'w': 'Բ'}]


def _through_chain(x, chain):
    src, dst = TMP / 'chain_in.wav', TMP / 'chain_out.wav'
    ss.write_wav(src, x)
    subprocess.run([FF, '-y', '-v', 'error', '-i', str(src), '-af', f'aformat=channel_layouts=stereo,{chain}', str(dst)], check=True)
    return ss.read_wav(dst, len(x))


def t_sfx_chain_soft_attack_and_highs():
    """17.12: SFX_CHAIN — вход 20 мс (первые 5 мс не громче 30 % своего пика) и верх срезан (8 кГц тише 1 кГц не менее чем на 10 dB)."""
    hard = sine(0.3, 0.5, 1000.0)                      # «щёлкающий» старт: полная амплитуда с первого сэмпла
    y = _through_chain(hard, ss.SFX_CHAIN)
    head = float(np.abs(y[:int(0.005 * SR)]).max())
    assert head < 0.3 * float(np.abs(y).max()), f'первые 5 мс {head:.3f} — атака не смягчена'
    lo = float(np.abs(_through_chain(sine(0.3, 0.5, 1000.0), ss.SFX_CHAIN)[int(0.1 * SR):]).max())
    hi = float(np.abs(_through_chain(sine(0.3, 0.5, 8000.0), ss.SFX_CHAIN)[int(0.1 * SR):]).max())
    assert 20 * np.log10(hi / lo) < -10, f'8 кГц только на {20 * np.log10(hi / lo):.1f} dB тише 1 кГц'


def t_hard_hits_have_soft_copies():
    """«Кран/двери»: у каждого HARD_HITS есть мягкая копия content/sfx/soft/, soft_file() её отдаёт, у копии мягкая атака и нет верхов."""
    import sfx_audit as sa
    for name in ss.HARD_HITS:
        src = ROOT / 'content/sfx' / f'{name}.mp3'
        if not src.is_file():
            continue
        soft = ss.soft_file(src)
        assert soft != src and soft.parent.name == 'soft', f'{name}: нет мягкой копии (python3 tools/sfx_audit.py --soften)'
        a, b = sa.measure(src), sa.measure(soft)
        assert b['attack_ms'] >= 10 or a['attack_ms'] >= 10, f'{name}: атака копии {b["attack_ms"]} мс'
        assert b['hf4'] <= 0.1 and b['centroid'] < 2200, f'{name}: копия всё ещё резкая {b}'
    assert ss.soft_file(ROOT / 'content/sfx/soft/soft_pop-1.mp3').name == 'soft_pop-1.mp3'      # уже мягкий — не подменяется


def t_gate_sfx_under_voice():
    """Гейт С43: пик звуков события ≤ пика голоса − SFX_UNDER_VOICE_DB; громкий звук срезается, тихий не трогается."""
    n = 4 * SR
    vo = np.zeros((n, 2))
    vo[SR // 2:3 * SR] = sine(2.5, 0.3, 300.0)
    bed = np.zeros((n, 2))
    loud = np.zeros((n, 2))
    loud[int(1.0 * SR):int(1.3 * SR)] = sine(0.3, 0.3, 500.0)      # такой же пик, как у голоса — на 0 dB
    _, rep = ss.mix(bed, loud, vo, -14.0)
    assert rep['sfx_peak_before_db'] > -1, rep
    assert rep['sfx_peak_vs_voice_db'] <= -ss.SFX_UNDER_VOICE_DB + 0.5, rep
    quiet = loud * 0.05                                           # −26 dB от голоса — уже в норме, не меняется
    q = ss.cap_under_voice(quiet, 0.3)
    assert np.allclose(q, quiet)
    assert ss.SFX_UNDER_VOICE_DB == 9.0


def t_recipe_voice_and_silence():
    """Рецепт «голос и тишина»: под словом звук уступает голосу только в полосе 1–4 кГц (≈ under_db), в паузе — нет;
    перед ударом (hush_before) хвост прошлого звука гаснет; дуга голоса меняет громкость фразы."""
    rng = np.random.default_rng(3)
    from scipy.signal import butter, sosfilt
    sos = butter(4, [1200, 3500], btype='bandpass', fs=SR, output='sos')
    vo = np.zeros((int(2.0 * SR), 2))
    for a, b in ((0.0, 0.8), (1.4, 2.0)):                       # два «слова», пауза 0,8–1,4
        w = sosfilt(sos, rng.standard_normal(int((b - a) * SR))) * 0.3
        vo[int(a * SR):int(b * SR)] = np.stack([w, w], axis=1)
    vf, sf = TMP / 'vo.wav', TMP / 'hit.wav'
    ss.write_wav(vf, vo)
    hit = rng.standard_normal(int(0.3 * SR)) * 0.2 * np.exp(-np.arange(int(0.3 * SR)) / (0.08 * SR))
    ss.write_wav(sf, np.stack([hit, hit], axis=1))
    rf = TMP / 'rustle.wav'                                       # ровный шорох во всю полосу — громче голоса в 1–4 кГц
    ru = rng.standard_normal(int(0.3 * SR)) * 0.3
    ss.write_wav(rf, np.stack([ru, ru], axis=1))
    R = {'dur': 2.0, 'voice': {'file': str(vf), 'peak_db': -3, 'gain': [[1.3, 2.0, 4]]}, 'params': {},
         'events': [{'t': 0.40, 'what': 'под словом', 'layers': [{'file': str(rf), 'db': 6, 'len': 0.3}]},
                    {'t': 0.90, 'what': 'в паузе', 'layers': [{'file': str(rf), 'db': 6, 'len': 0.3}]},
                    {'t': 1.10, 'what': 'удар', 'hush_before': 0.12, 'layers': [{'file': str(sf), 'db': -2, 'len': 0.3, 'fade_in': 0.002}]}]}
    x, v, s, act, rows, P = ss.recipe_mix(R, log=None)
    sm, srest = ss.band_split(s, *P['band'])
    vm, _ = ss.band_split(v, *P['band'])
    e = lambda y, a, b: 10 * np.log10(float((y[int(a * SR):int(b * SR)] ** 2).sum()) + 1e-14)
    under = e(sm, 0.45, 0.62) - e(vm, 0.45, 0.62)
    assert -P['under_win'][1] - 1 <= under <= -P['under_win'][0] + 1, under      # под словом ≈ −12 в полосе
    _, d = ss.frame_db(s, 0.02, 0.01)
    assert e(sm, 0.92, 1.0) > e(sm, 0.47, 0.55) + 6, (e(sm, 0.92, 1.0), e(sm, 0.47, 0.55))   # в паузе полоса не приглушена
    assert abs(e(srest, 0.91, 0.96) - e(srest, 0.41, 0.46)) < 1.5, (e(srest, 0.91, 0.96), e(srest, 0.41, 0.46))  # вне полосы не тронут
    assert d[int(1.08 * 100)] < d[int(0.93 * 100)] - 30, (d[108], d[93])          # хвост прошлого погашен перед ударом
    assert e(v, 1.5, 1.9) - e(v, 0.2, 0.6) > 3                                   # дуга голоса: +4 dB на второй фразе
    assert float(np.abs(srest + sm - s).max()) < 1e-9                            # полоса + остальное = звук без потерь


def t_recipe_no_voice_no_lra():
    """Рецепт без голоса (демо sbor): звук ставится к ref_dbfs, слов нет; порога LRA в рецепте нет (снят 23.12)."""
    assert 'lra_min' not in ss.RECIPE
    rng = np.random.default_rng(5)
    sf = TMP / 'hit2.wav'
    hit = rng.standard_normal(int(0.3 * SR)) * 0.2 * np.exp(-np.arange(int(0.3 * SR)) / (0.08 * SR))
    ss.write_wav(sf, np.stack([hit, hit], axis=1))
    R = {'dur': 1.0, 'voice': None, 'params': {'ref_dbfs': -20},
         'events': [{'t': 0.3, 'what': 'удар', 'layers': [{'file': str(sf), 'db': -6, 'len': 0.3}]}]}
    x, v, s, act, rows, P = ss.recipe_mix(R, log=None)
    assert not act.any() and float(np.abs(v).max()) == 0.0
    _, d = ss.frame_db(s, 0.05, 0.01)
    assert abs(float(d.max()) - (-26)) < 0.6, float(d.max())                  # пик 50 мс = ref −20 + db −6


if __name__ == '__main__':
    tests =[v for k, v in sorted(globals().items()) if k.startswith('t_') and callable(v)]
    bad = skipped = 0
    for t in tests:
        try:
            t()
            print(f'ok   {t.__name__}')
        except Skip as e:
            skipped += 1
            print(f'пропущено {t.__name__}: {e}')
        except ModuleNotFoundError as e:    # T12: нет пакета среды (scipy) — пропуск, а не красный
            if e.name not in ('scipy',):
                bad += 1
                print(f'FAIL {t.__name__}: {type(e).__name__}: {e}')
                continue
            skipped += 1
            print(f'пропущено {t.__name__}: нет модуля {e.name}')
        except Exception as e:      # noqa: BLE001
            bad += 1
            print(f'FAIL {t.__name__}: {type(e).__name__}: {e}')
    shutil.rmtree(TMP, ignore_errors=True)
    print(f'{len(tests) - bad - skipped}/{len(tests)} зелёных' + (f', пропущено {skipped}' if skipped else ''))
    sys.exit(1 if bad else 0)
