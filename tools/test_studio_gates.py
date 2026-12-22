#!/usr/bin/env python3
"""Тесты единого модуля гейтов студии (tools/studio_gates.py). Каждый гейт должен ловить свою поломку, а книга — совпадать с гейтами.

  python3 tools/test_studio_gates.py        # ffmpeg нужен для гейтов mp4; без него эти тесты пропускаются
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio_gates as sg  # noqa: E402

HAVE_FF = shutil.which('ffmpeg') and shutil.which('ffprobe')
TEST = os.path.join(sg.REPO, 'content', 'studio', 'kukuruznik-test')


def mp4(path, w=1080, h=1920, dur=50.0, gap=None, gain_db=0.0):   # T12: длина ролика 45–60 с
    """Ролик: цветной кадр + розовый шум, выровненный к −14 LUFS; gap=(от, до) — вставить цифровую тишину; gain_db — сдвиг громкости."""
    af = 'loudnorm=I=-14:TP=-2:LRA=5,volume=%gdB' % gain_db
    if gap:
        af += ",volume=enable='between(t,%g,%g)':volume=0" % gap
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=%dx%d:r=60:d=%g' % (w, h, dur),
                    '-f', 'lavfi', '-i', 'anoisesrc=color=pink:amplitude=0.3:d=%g:r=48000' % dur, '-af', af, '-ar', '48000',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', '-b:a', '192k', '-shortest', path], check=True)
    return path


def words(path, W):
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump({'words': [dict(w=a, start=b, end=c) for a, b, c in W], 'source': 'test'}, fh, ensure_ascii=False)
    return path


class Book(unittest.TestCase):
    def test_book_matches_gates(self):
        self.assertEqual(sg.rules_check(), [])

    def test_every_old_rule_placed(self):
        placed = {o.split(' ')[0] for r in sg.RULES for o in r['old']} | set(sg.OLD_DROPPED) | set(sg.OLD_WAITING)
        self.assertEqual([o for o in sg.OLD_IDS if o not in placed], [])
        self.assertEqual(len([o for o in sg.OLD_IDS if o.startswith('С')]), 62)   # С1–С46 и С56–С71; С47–С55 нет

    def test_rules_catch_drift(self):
        keep = list(sg.RULES)
        try:
            sg.RULES.append(dict(keep[0], id='П1'))                       # номер дважды
            self.assertTrue(any('дважды' in p for p in sg.rules_check()))
            sg.RULES[:] = keep + [sg.R(99, 'x', 'y', 'B', 'mp4', [], 'нет_такого')]   # гейта нет
            self.assertTrue(any('гейта нет_такого нет' in p for p in sg.rules_check()))
            sg.RULES[:] = keep + [sg.R(98, 'x', 'y', 'A', 'board', [], 'G99')]       # у Duet A такого G нет
            self.assertTrue(any('G99' in p for p in sg.rules_check()))
            sg.RULES[:] = [r for r in keep if r['id'] != 'П21']           # С57 и G2 потерялись
            self.assertTrue(any('С57 никуда' in p for p in sg.rules_check()))
            sg.RULES[:] = keep + [sg.R(97, 'x', 'y', 'A', 'voice', ['С21'], 'voice_gaps')]   # снятое вернулось как действующее
            self.assertTrue(any('С21 снято, но держится' in p for p in sg.rules_check()))
        finally:
            sg.RULES[:] = keep
        self.assertEqual(sg.rules_check(), [])

    def test_map(self):
        hit = [r['id'] for r in sg.RULES if 'С1' in r['old']]
        self.assertEqual(hit, ['П24'])
        self.assertIn('С27', sg.OLD_DROPPED)   # снят советником 19.12


class StoryBoard(unittest.TestCase):
    def test_test_story_green(self):
        res = sg.check(TEST)
        # красное — только то, что ждёт шага 3 Duet A: свои цвета сцен (П64), доска 30 к/с (П41), средняя сцена 3,8 с (П39)
        red = [x for x in res if x[1] == 'red']
        self.assertEqual({a for a, _, _ in red} - {'П64', 'П39', 'П41', 'П70'}, set(), red)   # П70 — спор A/B Студии 2.0, см. Mp4.test_full_check_exit
        self.assertTrue(all('content/remotion/src/scenes/' in m for a, _, m in red if a == 'П64'))
        self.assertTrue(all(a.startswith('П') and a != 'П?' for a, _, _ in res), res)

    def test_story_red_gets_rule_number(self):
        d = tempfile.mkdtemp()
        try:
            for f in ('facts.json', 'story.json', 'board.json'):
                shutil.copy(os.path.join(TEST, f), d)
            st = json.load(open(os.path.join(d, 'story.json'), encoding='utf-8'))
            st['beats'][0]['hy'] = st['beats'][0]['hy'].rstrip('։.') + '՞'   # первая фраза — вопрос
            st['beats'][-1]['hy'] = 'Վերջ։'                                  # девиза в конце нет
            st['beats'][1]['facts'] = []                                      # фраза без факта (П4 действует)
            json.dump(st, open(os.path.join(d, 'story.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            red = {a for a, lvl, _ in sg.check(d) if lvl == 'red'}
            self.assertIn('П4', red)
            self.assertNotIn('П14', red)          # T12: девиз голосом не обязателен (П14 снято)
            self.assertNotIn('П2', red)           # T12: П2 снято, тип первой фразы — П82
        finally:
            shutil.rmtree(d)

    def test_board_red_gets_rule_number(self):
        d = tempfile.mkdtemp()
        try:
            for f in ('facts.json', 'story.json', 'board.json'):
                shutil.copy(os.path.join(TEST, f), d)
            b = json.load(open(os.path.join(d, 'board.json'), encoding='utf-8'))
            b['scenes'][1]['dur'] = 9.0                                       # сцена длиннее 6 с — П23 снято (T12), не красное
            b['scenes'][1]['type'] = 'collage'                                # тип сцены не из грамматики — П20 действует
            json.dump(b, open(os.path.join(d, 'board.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            red = {a for a, lvl, _ in sg.check(d) if lvl == 'red'}
            self.assertIn('П20', red)
            self.assertNotIn('П23', red)
        finally:
            shutil.rmtree(d)


class Voice(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_voice(self, W):
        f = words(os.path.join(self.d, 'w.json'), W)
        return {g: sg.GATES[g](TEST, words=f) for g in ('voice_gaps', 'voice_cps', 'voice_start')}

    def test_good_voice(self):
        r = self.run_voice([('Ամառ', 0.2, 0.6), ('էր։', 0.7, 1.0), ('Հետո', 1.4, 1.8), ('ձմեռ։', 1.9, 2.4)])
        self.assertEqual(r, {'voice_gaps': [], 'voice_cps': [], 'voice_start': []})

    def test_long_pause(self):
        r = self.run_voice([('Ամառ', 0.2, 0.6), ('էր։', 0.7, 1.0), ('Հետո', 2.6, 3.0)])
        self.assertEqual(len(r['voice_gaps']), 1)

    def test_too_fast(self):
        r = self.run_voice([('Երկրագնդաբանություն', 0.2, 0.6), ('ճարտարապետություն։', 0.6, 1.0)])
        self.assertTrue(r['voice_cps'])

    def test_late_start_and_late_second_phrase(self):
        r = self.run_voice([('Ամառ', 1.4, 1.8), ('էր', 1.9, 4.8), ('երկար։', 4.9, 5.2), ('Հետո', 5.6, 6.0)])
        self.assertEqual(len(r['voice_start']), 2)

    def test_no_words_is_skip_not_green(self):
        self.assertIsNone(sg.GATES['voice_gaps'](TEST))


@unittest.skipUnless(HAVE_FF, 'нет ffmpeg')
class Mp4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        cls.good = mp4(os.path.join(cls.d, 'good.mp4'))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)

    def gates(self, f):
        return {g: sg.GATES[g](TEST, mp4=f) for g in ('mp4_loud', 'mp4_lra', 'mp4_silence', 'mp4_size', 'mp4_len')}

    def test_good(self):
        self.assertEqual(self.gates(self.good), {g: [] for g in ('mp4_loud', 'mp4_lra', 'mp4_silence', 'mp4_size', 'mp4_len')})

    def test_too_quiet(self):
        self.assertTrue(self.gates(mp4(os.path.join(self.d, 'q.mp4'), gain_db=-6))['mp4_loud'])

    def test_digital_silence(self):
        self.assertTrue(self.gates(mp4(os.path.join(self.d, 's.mp4'), gap=(10, 10.5)))['mp4_silence'])

    def test_size_and_length(self):
        r = self.gates(mp4(os.path.join(self.d, 'x.mp4'), w=1920, h=1080, dur=12))
        self.assertTrue(r['mp4_size'])
        self.assertTrue(r['mp4_len'])

    def test_full_check_exit(self):
        p = subprocess.run([sys.executable, os.path.join(sg.REPO, 'tools', 'studio_gates.py'), 'check', TEST, '--mp4', self.good],
                           capture_output=True, text=True)
        # П70 — спор A/B Студии 2.0 (T04 РЕЗУЛЬТАТ): вышедший Кукурузник v3 собран без ahead, графика на 0,04 с раньше слова; доску не переделываем
        red = [ln for ln in p.stdout.splitlines() if ln.startswith('КРАСНЫЙ') and not any(' %s:' % k in ln for k in ('П64', 'П39', 'П41', 'П72', 'П70'))]   # П72 — линейка: тестовая сетка не ролик студии
        self.assertEqual(red, [], p.stdout + p.stderr)


class Library(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.keep = sg.CARDS
        sg.CARDS = self.d

    def tearDown(self):
        sg.CARDS = self.keep
        shutil.rmtree(self.d)

    def card(self, name, **kw):
        c = dict(id=name, title='t', section='frame', status='кандидат', what='w', source='s', owner='B', date='2026-12-19', version=1,
                 conflicts=[], demo='', measure='')
        c.update(kw)
        json.dump(c, open(os.path.join(self.d, name + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)

    def test_real_cards_green(self):
        sg.CARDS = self.keep
        self.assertEqual(sg.GATES['cards'](), [])

    def test_bad_cards(self):
        self.card('a', status='хороший')
        self.card('b', status='отклонён')
        self.card('c', conflicts=['нет-такой'])
        c = json.load(open(os.path.join(self.d, 'a.json'), encoding='utf-8'))
        del c['owner']
        json.dump(c, open(os.path.join(self.d, 'd.json'), 'w', encoding='utf-8'), ensure_ascii=False)   # и id повторяется
        out = '\n'.join(sg.GATES['cards']())
        for want in ('статус «хороший»', 'без причины', 'нет-такой', 'нет полей owner', 'уже есть'):
            self.assertIn(want, out)

    def test_door_limit(self):
        for i in range(sg.CARDS_PER_DAY + 1):
            self.card('k%d' % i)
        self.assertTrue(any('кандидатов' in x for x in sg.GATES['cards']()))

    def test_no_new_kits(self):
        self.assertEqual(sg.GATES['kits'](), [])


class Step2(unittest.TestCase):
    """Шаг 2: стиль-токены, переходы по парам, звуковой план."""

    def test_tokens_contrast(self):
        S = sg.style_json()
        for name, need in S['contrast'].items():
            self.assertGreaterEqual(sg.contrast(S['color'][name], S['color']['paper']), need, name)
        self.assertLess(sg.contrast('rgba(31,24,19,0.55)', S['color']['paper']), 4.5)   # старый ink2 сцен — 3,7:1

    def test_tokens_catch_new_colour(self):
        d = tempfile.mkdtemp()
        keep = sg.REMOTION
        try:
            os.makedirs(os.path.join(d, 'scenes'))
            os.makedirs(os.path.join(d, 'style'))
            shutil.copy(os.path.join(keep, 'style', 'tokens.ts'), os.path.join(d, 'style'))
            open(os.path.join(d, 'scenes', 'x.tsx'), 'w').write("const a = '#1f1813'; const b = '#ff0000';\n")
            sg.REMOTION = d
            out = sg.GATES['style_tokens']()
            self.assertEqual(len(out), 1)
            self.assertIn('#ff0000', out[0])
        finally:
            sg.REMOTION = keep
            shutil.rmtree(d)

    def node(self, script, *args):
        p = subprocess.run(['node', os.path.join(sg.REMOTION, script), *args, '--json'], capture_output=True, text=True, cwd=sg.REPO)
        return p.returncode, json.loads(p.stdout)

    def board(self, scenes, **kw):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        f = os.path.join(d, 'board.json')
        with open(f, 'w', encoding='utf-8') as fh:
            json.dump(dict(name='t', fps=30, scenes=scenes, **kw), fh, ensure_ascii=False)
        return f

    def test_transition_pairs(self):
        rc, j = self.node('transitions/pairs.mjs', os.path.join(TEST, 'board.json'))
        self.assertEqual(rc, 0, j)
        kinds = [x['kind'] for x in j['plan']]
        # Студия 2.0: доска kukuruznik-test после A-СТ3…СТ4 — 9 планов; план переходов пересобран по тем же парам (rc 0 — все пары по правилам)
        self.assertEqual(kinds, ['push', 'ink', 'push', 'push', 'ink', 'push', 'push', 'ink'])

    def test_transition_rules(self):
        S = [dict(id='a', type='map', dur=3), dict(id='b', type='timeline', dur=3, trans={'kind': 'wipe', 'dur': 1.2}),
             dict(id='c', type='photo', dur=3), dict(id='d', type='timeline', dur=3)]
        rc, j = self.node('transitions/pairs.mjs', self.board(S))
        self.assertEqual(rc, 1)
        bad = '\n'.join(j['bad'])
        for want in ('вида «wipe» нет', 'вне 0,3–0,5 с'):
            self.assertIn(want, bad)

    def test_sound_plan_green(self):
        rc, j = self.node('sound/plan.mjs', os.path.join(TEST, 'board.json'))
        self.assertEqual(rc, 0, j['bad'])
        self.assertGreaterEqual(sum(1 for q in j['cues'] if q.get('jcut')), 2)
        files = [q['file'] for q in j['cues']]
        self.assertFalse(any(a == b for a, b in zip(files, files[1:])))                 # С71
        self.assertTrue(all(-18 <= q['db'] <= -12 for q in j['cues']))                  # С71, С43
        self.assertEqual([m['role'] for m in j['music']][:1], ['hook'])

    def test_sound_catches_no_jcut_and_reuse(self):
        S = [dict(id='m%d' % i, type=('map', 'timeline')[i % 2], dur=3,
                  p=dict(marks=[dict(year=1900), dict(year=1950), dict(year=2000)], span=[1900, 1950], counter=dict(**{'from': 0, 'to': 50}), cross=1950))
             for i in range(6)]
        rc, j = self.node('sound/plan.mjs', self.board(S))
        self.assertEqual(rc, 1)
        bad = '\n'.join(j['bad'])
        self.assertIn('J-cut', bad)          # все склейки ink — J-cut нет (С14)
        from collections import Counter
        self.assertLessEqual(max(Counter((q['file'], q['rate']) for q in j['cues']).values()), 2)   # планировщик держит С16 высотой

    def test_gates_wired(self):
        res = {a for a, lvl, _ in sg.check(TEST)}
        for rid in ('П60', 'П61', 'П65'):
            self.assertNotIn(rid, {a for a, lvl, _ in sg.check(TEST) if lvl == 'red'})


class Step3(unittest.TestCase):
    """Шаг 3: решения советника 19.12 — темп, 60 к/с, иконки."""

    def board(self, **kw):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        b = dict(name='t', fps=60, scenes=[dict(id='a', type='map', dur=2.5), dict(id='b', type='timeline', dur=2.5)])
        b.update(kw)
        with open(os.path.join(d, 'board.json'), 'w', encoding='utf-8') as fh:
            json.dump(b, fh)
        return d

    def test_pace_and_fps(self):
        self.assertEqual(sg.GATES['pace'](self.board()), [])
        board_only = lambda out: [m for m in out if not m.startswith('content/')]   # шаги в коде сцен Duet A — отдельный тест
        self.assertEqual(board_only(sg.GATES['fps'](self.board())), [])
        self.assertTrue(sg.GATES['pace'](self.board(scenes=[dict(id='a', type='map', dur=4.0)])))
        self.assertTrue(board_only(sg.GATES['fps'](self.board(fps=30))))
        S = sg.style_json()['motion']
        self.assertEqual((S['fps'], S['twosFps']), (60, 60))   # Нарек 20.12: всё движение каждый кадр, «двойки» отменены

    def test_icons(self):
        self.assertEqual(sg.GATES['icons'](), [])
        d = tempfile.mkdtemp()
        keep = sg.REMOTION
        try:
            os.makedirs(os.path.join(d, 'scenes'))
            open(os.path.join(d, 'scenes', 'x.tsx'), 'w').write("import { IconHome } from '@tabler/icons';\nimport rough from 'roughjs';\n")
            sg.REMOTION = d
            out = sg.GATES['icons']()
            self.assertEqual(len(out), 1)
            self.assertIn('@tabler/icons', out[0])
        finally:
            sg.REMOTION = keep
            shutil.rmtree(d)

    def test_paper_token(self):
        self.assertEqual(sg.style_json()['color']['paper'].lower(), '#f3ead8')


class Door(unittest.TestCase):
    """Шаг 3 (в): входная дверь — карточка → демо → пачка → решение советника."""

    def setUp(self):
        import studio_door
        self.door = studio_door
        self.d = tempfile.mkdtemp()
        self.keep = (sg.CARDS, studio_door.BATCH_DIR)
        sg.CARDS = os.path.join(self.d, 'cards')
        studio_door.BATCH_DIR = os.path.join(self.d, 'door')
        os.makedirs(sg.CARDS)

    def tearDown(self):
        sg.CARDS, self.door.BATCH_DIR = self.keep
        shutil.rmtree(self.d)

    def src(self, cid, **kw):
        c = dict(id=cid, title='Рука пишет год', section='move', what='год пишется от руки', source='narek-refs, ролик 3', owner='A')
        c.update(kw)
        f = os.path.join(self.d, cid + '.src.json')
        with open(f, 'w', encoding='utf-8') as fh:
            json.dump(c, fh, ensure_ascii=False)
        return f

    def test_flow(self):
        D = self.door
        D.add(self.src('hand-year'), day='2026-12-19')
        with self.assertRaises(SystemExit):
            D.decide('hand-year', 'принят', 'советник')                 # без демо нельзя
        with self.assertRaises(SystemExit):
            D.demo('hand-year', TEST)                                    # без замера нельзя
        D.demo('hand-year', TEST, 'зритель 7,4 → 7,9')
        out, ready = D.batch('2026-12-19')
        self.assertEqual([c['id'] for c in ready], ['hand-year'])
        with self.assertRaises(SystemExit):
            D.batch('2026-12-19')                                        # пачка одна в день
        with self.assertRaises(SystemExit):
            D.decide('hand-year', 'отклонён', 'советник')               # без причины нельзя
        c = D.decide('hand-year', 'принят', 'советник')
        self.assertEqual((c['status'], c['decided_by']), ('принят', 'советник'))
        self.assertEqual(sg.GATES['cards'](), [])

    def test_limits(self):
        D = self.door
        for i in range(sg.CARDS_PER_DAY):
            D.add(self.src('c-%d' % i), day='2026-12-19')
        with self.assertRaises(SystemExit):
            D.add(self.src('c-extra'), day='2026-12-19')                 # шестой за день
        D.add(self.src('c-extra'), day='2026-12-20')
        with self.assertRaises(SystemExit):
            D.add(self.src('c-1'), day='2026-12-20')                     # такой id уже есть
        with self.assertRaises(SystemExit):
            D.add(self.src('bad id!'), day='2026-12-20')
        with self.assertRaises(SystemExit):
            D.add(self.src('c-conf', conflicts=['nope']), day='2026-12-20')


class Viewer(unittest.TestCase):
    def test_selftest(self):
        import studio_viewer
        self.assertEqual(studio_viewer.selftest(), 0)


class Fixes31(unittest.TestCase):
    """Правки по Gemini-зрителю 19.12 23:15: звук на каждое событие ±1 кадр, графика раньше слова, без застоя и чёрного."""

    def node(self, script, *args):
        p = subprocess.run(['node', os.path.join(sg.REMOTION, script), *args, '--json'], capture_output=True, text=True, cwd=sg.REPO)
        return p.returncode, json.loads(p.stdout)

    def test_all_types_have_events_and_pairs(self):
        ev = json.load(open(os.path.join(sg.REMOTION, 'sound', 'events.json'), encoding='utf-8'))
        pr = json.load(open(os.path.join(sg.REMOTION, 'transitions', 'pairs.json'), encoding='utf-8'))
        T = {'map', 'timeline', 'photo', 'document', 'final', 'number', 'wasis', 'detail', 'scheme', 'type', 'grid'}
        self.assertEqual(set(ev['schedule']), T)
        self.assertEqual(set(pr['entry']), T)
        self.assertTrue(any(r[2] == 'logo' for r in ev['schedule']['final']))

    def test_scene_at_and_sync(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        b = dict(name='t', fps=60, scenes=[dict(id='a', type='photo', dur=2.0, at={'ring': 0.3}),
                                           dict(id='b', type='document', dur=2.0, p={'lines': [{'mark': True}]}, at={'marker1': 0.5})])
        f = os.path.join(d, 'board.json')
        with open(f, 'w', encoding='utf-8') as fh:
            json.dump(b, fh)
        rc, j = self.node('sound/plan.mjs', f)
        ring = [q for q in j['cues'] if q['scene'] == 'a' and q['ev'] == 'ring'][0]
        mk = [q for q in j['cues'] if q['scene'] == 'b' and q['ev'] == 'marker1'][0]
        self.assertAlmostEqual(ring['t'], 0.3, places=3)
        self.assertAlmostEqual(mk['t'], 2.5, places=3)
        strip = [q for q in j['cues'] if q['scene'] == 'b' and q['ev'] == 'strip'][0]
        self.assertAlmostEqual(strip['t'], 2.0, places=3)                     # событие на своём кадре, J-cut — отдельный звук
        self.assertTrue(any(q.get('jcut') and abs(q['t'] - 1.8) < 1e-6 for q in j['cues']))
        self.assertFalse([m for m in j['bad'] if 'П60' in m])

    def test_lead_gate(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        sh = dict(fps=60, lead=0.1, shots=[dict(id='s1', at={'ring': {'word': 1, 'say': 'x', 'plus': -0.15},
                                                             'late': {'word': 2, 'say': 'y', 'plus': 0.1},
                                                             'deflt': {'word': 3, 'say': 'z'},
                                                             'under': {'word': 3, 'say': 'z', 'plus': 0.3, 'follow': True}})])
        with open(os.path.join(d, 'shots.json'), 'w', encoding='utf-8') as fh:
            json.dump(sh, fh)
        out = sg.GATES['lead'](d)
        self.assertEqual(len(out), 2, out)
        self.assertTrue(any('s1.late' in m and 'позже' in m for m in out))
        self.assertTrue(any('s1.deflt' in m for m in out))                  # по умолчанию −0,04 — мало
        sh['ahead'] = 0.15                                                   # Студия 2.0: опережение ahead движка A-СТ3.2 гейт тоже считает
        with open(os.path.join(d, 'shots.json'), 'w', encoding='utf-8') as fh:
            json.dump(sh, fh)
        out = sg.GATES['lead'](d)
        self.assertTrue(any('s1.late' in m for m in out), out)              # +0,10 при ahead 0,15 → опережение 0,05 — мало
        self.assertFalse(any('s1.deflt' in m for m in out), out)            # plus 0 при ahead 0,15 — в норме
        self.assertTrue(any('s1.ring' in m for m in out), out)              # −0,15 при ahead 0,15 → 0,30 — слишком рано
        empty = tempfile.mkdtemp()                                          # Студия 2.0: у kukuruznik-test теперь есть shots.json (A-СТ3)
        self.addCleanup(shutil.rmtree, empty)
        self.assertIsNone(sg.GATES['lead'](empty))                           # без shots.json — не проверялось

    @unittest.skipUnless(HAVE_FF, 'нет ffmpeg')
    def test_freeze_and_black(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        good = os.path.join(d, 'g.mp4')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=270x480:r=60:d=2', '-c:v', 'libx264', '-preset', 'ultrafast',
                        good], check=True)
        bad = os.path.join(d, 'b.mp4')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=270x480:r=60:d=1', '-f', 'lavfi', '-i',
                        'color=c=black:s=270x480:r=60:d=0.2', '-f', 'lavfi', '-i', 'color=c=0xF3EAD8:s=270x480:r=60:d=1',
                        '-filter_complex', '[0][1][2]concat=n=3:v=1', '-c:v', 'libx264', '-preset', 'ultrafast', bad], check=True)
        self.assertEqual(sg.GATES['mp4_freeze'](TEST, mp4=good), [])
        self.assertEqual(sg.GATES['mp4_black'](TEST, mp4=good), [])
        self.assertTrue(sg.GATES['mp4_freeze'](TEST, mp4=bad))                # 1 с ровной бумаги — стоит
        self.assertTrue(sg.GATES['mp4_black'](TEST, mp4=bad))


class Ruler(unittest.TestCase):
    """Правки Нарека 20.12: линейка движения и верхний слой субтитров."""

    @unittest.skipUnless(HAVE_FF, 'нет ffmpeg')
    def test_smooth_vs_steps(self):
        import studio_ruler
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        smooth, steps = os.path.join(d, 's.mp4'), os.path.join(d, 't.mp4')
        src = "color=c=0xF3EAD8:s=360x640:r=60:d=2[bg];color=c=0x8E3B2E:s=80x80:r=60:d=2[sq];[bg][sq]overlay=x='20+140*t':y='200+60*t'"
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-filter_complex', src, '-c:v', 'libx264', '-preset', 'ultrafast', smooth], check=True)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', smooth, '-vf', 'fps=12,fps=60', '-c:v', 'libx264', '-preset', 'ultrafast', steps],
                       check=True)
        a, b = studio_ruler.measure(smooth), studio_ruler.measure(steps)
        self.assertLess(a['smooth']['held_in_motion'], 0.1, a['smooth'])
        self.assertGreater(b['smooth']['held_in_motion'], 0.5, b['smooth'])   # «на двойках» по 5 кадров — как у A-ST3.2

    def test_ruler_built_from_refs(self):
        R = json.load(open(os.path.join(sg.REMOTION, 'style', 'ruler.json'), encoding='utf-8'))
        self.assertEqual(R['sources'], ['narek-1.mp4', 'narek-2.mp4'])
        self.assertLessEqual(R['limits']['held_in_motion_max'], 0.11)   # застывших у рилсов 1–6 %, порог +5 %

    def test_subs_top(self):
        ok = '<svg xmlns="http://www.w3.org/2000/svg"><defs/><rect/><g data-layer="subs"><text>x</text></g></svg>'
        bad = '<svg xmlns="http://www.w3.org/2000/svg"><rect/><g data-layer="subs"><text>x</text></g><rect opacity="0"/></svg>'
        nest = '<svg xmlns="http://www.w3.org/2000/svg"><g><g data-layer="subs"/></g></svg>'
        self.assertEqual(sg.subs_top_svg(ok), [])
        self.assertTrue(sg.subs_top_svg(bad))
        self.assertTrue(sg.subs_top_svg(nest))
        self.assertIsNone(sg.subs_top_svg('<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>'))



class Window(unittest.TestCase):
    """Оценка Нарека 20.12 04:03: окно смысла (П74) и нет пустых кадров (П75)."""

    def test_safe_window_svg(self):
        ok = '<svg viewBox="0 0 1080 1920"><text x="140" y="320">ok</text><rect data-important="1" x="200" y="400" width="300" height="300"/></svg>'
        bad = '<svg viewBox="0 0 540 960"><text x="30" y="100">край</text><rect data-important="1" x="200" y="500" width="300" height="200"/></svg>'
        self.assertEqual(sg.safe_window_svg(ok), [])
        self.assertEqual(len(sg.safe_window_svg(bad)), 2)   # viewBox 540×960 приводится к 1080×1920

    @unittest.skipUnless(HAVE_FF, 'нет ffmpeg')
    def test_empty_frames(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        empty, full = os.path.join(d, 'e.mp4'), os.path.join(d, 'f.mp4')
        # 6 с: пустая бумага с тонкой линией 0–3 с, потом картинка; хвост 2,5 с не считается
        src = ("color=c=0xF3EAD8:s=540x960:r=30:d=6[bg];color=c=0x1f1813:s=300x4:r=30:d=6[ln];"
               "testsrc2=s=380x480:r=30:d=6[pic];[bg][ln]overlay=120:400[a];[a][pic]overlay=80:220:enable='gte(t,3)'")
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-filter_complex', src, '-c:v', 'libx264', '-preset', 'ultrafast', empty], check=True)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=540x960:r=30:d=6', '-c:v', 'libx264', '-preset', 'ultrafast', full],
                       check=True)
        self.assertTrue(sg.GATES['mp4_empty']('/tmp/x', mp4=empty))
        self.assertEqual(sg.GATES['mp4_empty']('/tmp/x', mp4=full), [])

    def test_rules_registered(self):
        ids = {r['id'] for r in sg.RULES}
        self.assertTrue({'П74', 'П75'} <= ids)
        self.assertIn('safe_window', sg.GATES)
        self.assertIn('mp4_empty', sg.GATES)



class StudioFx(unittest.TestCase):
    """Приёмы студии (оценка Нарека 05:11): рисуют в кадр и не падают на краях."""

    def test_fx_draws(self):
        import numpy as np
        import studio_fx as fx
        cv = np.zeros((400, 300, 3), np.float32)
        fx.ink_ellipse(cv, 150, 200, 100, 80, 1.0, (1, 0, 0))
        fx.brush_path(cv, [(20, 20), (150, 100), (280, 380)], 1.0, (0, 1, 0))
        fx.orbit_back(cv, 150, 200, 140, 40, 0.5, (0, 0, 1))
        fx.orbit_front(cv, 150, 200, 140, 40, 0.5, (0, 0, 1))
        fx.year_ruler(cv, 1915.5, 150, 350, (1, 1, 1))
        self.assertGreater(cv.sum(), 100)
        cut = np.zeros((60, 40, 4), np.float32)
        cut[10:50, 8:32] = 1
        g, dust = fx.ghost(cut, 0.3, 1.0)
        self.assertEqual(g.shape, cut.shape)
        self.assertTrue(fx.crumble_tiles(cut, (40, 60), 4, 6))



class Eval1946(unittest.TestCase):
    """Правило Нарека 20.12 19:46: рамка, тип финала, тип первой фразы (П80–П82, library/story-log.json)."""

    def _dir(self, meta):
        import tempfile
        d = tempfile.mkdtemp()
        json.dump(meta, open(os.path.join(d, 'story-meta.json'), 'w'), ensure_ascii=False)
        return d

    def _words(self, texts):
        import tempfile
        f = tempfile.mktemp(suffix='.json')
        json.dump(dict(phrases=[dict(text=t) for t in texts], words=[]), open(f, 'w'), ensure_ascii=False)
        return f

    def test_question_final_red(self):
        d = self._dir(dict(name='x1', frame='хроника-возвращение'))
        w = self._words(['Գմբեթ… ու ծիծաղ։', 'Իսկ դո՞ւք հիշում եք ձեր առաջին կրկեսը…', 'Չկա, բայց կա։'])
        self.assertTrue(sg.GATES['final_type'](d, words=w))

    def test_memory_final_green(self):
        # Студия 2.0: в журнале теперь и вышедший Кукурузник v3 (финал «фраза-память») — зелёный случай берёт тип, которого нет в последних 3
        d = self._dir(dict(name='x2', frame='хроника-возвращение', final_type='неожиданный-факт', first_type='образ'))
        w = self._words(['Գմբեթ… ու ծիծաղ։', 'Ծիծաղը մնաց քաղաքում։', 'Չկա, բայց կա։'])
        self.assertEqual(sg.GATES['final_type'](d, words=w), [])
        self.assertEqual(sg.GATES['first_type'](d, words=w), [])
        self.assertEqual(sg.GATES['story_frame'](d, words=w), [])

    def test_frame_repeat_red(self):
        d = self._dir(dict(name='x3', frame='загадка-разгадка'))
        self.assertTrue(sg.GATES['story_frame'](d))

    def test_why_first_red(self):
        d = self._dir(dict(name='x4', frame='миф-против-факта', final_type='тёплая-мысль'))
        w = self._words(['Ինչո՞ւ է այս շենքը կլոր։', 'Ջերմ միտք։'])
        self.assertTrue(sg.GATES['first_type'](d, words=w))

    def test_undeclared_final_red(self):
        d = self._dir(dict(name='x5', frame='миф-против-факта'))
        w = self._words(['1939-ին կառուցեցին։', 'Ծիծաղը մնաց քաղաքում։'])
        self.assertTrue(sg.GATES['final_type'](d, words=w))

    def test_rules_registered(self):
        ids = {r['id'] for r in sg.RULES}
        self.assertTrue({'П80', 'П81', 'П82'} <= ids)

class Eval1416(unittest.TestCase):
    """Оценка Нарека 20.12 14:16: свайп на одном кадре (П76), кривая вырезка (П77), предмет в пустоте (П78), повтор финала (П79)."""

    @unittest.skipUnless(HAVE_FF, 'нет ffmpeg')
    def test_swipe_same(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        bad, ok = os.path.join(d, 'b.mp4'), os.path.join(d, 'o.mp4')
        # одна и та же картинка, поперёк проезжает тёмная шторка 0,3 с (свайп без смены кадра)
        src = ("testsrc2=s=540x960:r=30:d=4[a];color=c=black:s=540x960:r=30:d=4[k];"
               "[a][k]overlay=x='if(between(t,1.5,1.8),-540+(t-1.5)/0.3*1080,2000)':y=0")
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-filter_complex', src, '-c:v', 'libx264', '-preset', 'ultrafast', bad], check=True)
        # шторка открывает ДРУГУЮ картинку — настоящая смена кадра
        src2 = ("testsrc2=s=540x960:r=30:d=4[a];smptebars=s=540x960:r=30:d=4[b];color=c=black:s=540x960:r=30:d=4[k];"
                "[a][b]overlay=enable='gte(t,1.65)'[ab];[ab][k]overlay=x='if(between(t,1.5,1.8),-540+(t-1.5)/0.3*1080,2000)':y=0")
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-filter_complex', src2, '-c:v', 'libx264', '-preset', 'ultrafast', ok], check=True)
        self.assertTrue(sg.GATES['mp4_swipe_same']('/tmp/x', mp4=bad))
        self.assertEqual(sg.GATES['mp4_swipe_same']('/tmp/x', mp4=ok), [])

    def test_cut_edges(self):
        import numpy as np, cv2
        from PIL import Image
        import cutout
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        os.makedirs(os.path.join(d, 'cut'))
        a = np.zeros((400, 300), np.float32)
        cv2.rectangle(a, (50, 60), (250, 360), 1, -1)
        good = cv2.GaussianBlur(a, (0, 0), 1.5)
        rough = good.copy()
        rng = np.random.default_rng(1)
        for _ in range(300):
            cv2.circle(rough, (int(rng.integers(40, 260)), int(rng.integers(50, 370))), int(rng.integers(2, 9)), float(rng.random() > 0.5), -1)
        self.assertEqual(cutout.decide(good)[0], 'cut')
        self.assertEqual(cutout.decide(rough)[0], 'photo')
        for name, m in (('ok.png', good), ('bad.png', rough)):
            rgba = np.zeros((400, 300, 4), np.uint8)
            rgba[..., :3] = 128
            rgba[..., 3] = (np.clip(m, 0, 1) * 255).astype(np.uint8)
            Image.fromarray(rgba, 'RGBA').save(os.path.join(d, 'cut', name))
        res = sg.GATES['cut_edges'](d)
        self.assertEqual(len(res), 1)
        self.assertIn('bad.png', res[0])

    @unittest.skipUnless(HAVE_FF, 'нет ffmpeg')
    def test_void(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        bad, ok = os.path.join(d, 'v.mp4'), os.path.join(d, 'k.mp4')
        # светлая ровная бумага, в центре небольшой предмет — 4 с; хвост 2,5 с не считается
        src = "color=c=0xF3EAD8:s=540x960:r=30:d=5[bg];testsrc2=s=160x200:r=30:d=5[p];[bg][p]overlay=190:330"
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-filter_complex', src, '-c:v', 'libx264', '-preset', 'ultrafast', bad], check=True)
        src2 = "testsrc2=s=540x960:r=30:d=5[bg];testsrc2=s=160x200:r=30:d=5[p];[bg][p]overlay=190:330"
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-filter_complex', src2, '-c:v', 'libx264', '-preset', 'ultrafast', ok], check=True)
        self.assertTrue(sg.GATES['mp4_void']('/tmp/x', mp4=bad))
        self.assertEqual(sg.GATES['mp4_void']('/tmp/x', mp4=ok), [])

    def test_final_repeat(self):
        self.assertTrue(sg.final_similar('Ի՞նչ է կամուրջը՝ քարերը, թե՞ ճանապարհը։', 'Ի՞նչ է մատուռը՝ իր քարե՞րը… թե՞ տեղը։')[1])
        j, same = sg.final_similar('Իսկ դո՞ւք հիշում եք ձեր առաջին կրկեսը…', 'Ի՞նչ է մատուռը՝ իր քարե՞րը… թե՞ տեղը։')
        self.assertFalse(same)
        self.assertLess(j, sg.FINAL_SIM)
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        w = os.path.join(d, 'w.json')
        json.dump({'phrases': [{'text': 'Ի՞նչ է կամուրջը՝ քարերը, թե՞ ճանապարհը։'}, {'text': 'Չկա, բայց կա։'}]}, open(w, 'w'), ensure_ascii=False)
        self.assertTrue(sg.GATES['final_repeat']('/tmp/x', words=w))

    def test_rules_registered(self):
        ids = {r['id'] for r in sg.RULES}
        self.assertTrue({'П76', 'П77', 'П78', 'П79'} <= ids)
        for g in ('mp4_swipe_same', 'cut_edges', 'mp4_void', 'final_repeat'):
            self.assertIn(g, sg.GATES)

class T12(unittest.TestCase):
    """T12 (советник 22.12 23:10): 20 правил сняты, последний экран П92, длина П46 45–60 с."""

    def _d(self, board=None, words=None):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        if board is not None:
            with open(os.path.join(d, 'board.json'), 'w', encoding='utf-8') as fh:
                json.dump(board, fh, ensure_ascii=False)
        w = None
        if words is not None:
            w = os.path.join(d, 'w.json')
            with open(w, 'w', encoding='utf-8') as fh:
                json.dump(dict(phrases=[dict(text=t) for t in words], words=[]), fh, ensure_ascii=False)
        return d, w

    FIN = dict(type='final', p=dict(motto='Չկա, բայց կա', site='chka.am'))

    def test_final_screen_voice_with_motto(self):
        d, w = self._d(dict(scenes=[dict(type='map'), self.FIN]), ['Գմբեթ, ու ծիծաղ։', 'Ծիծաղը մնաց քաղաքում։', 'Չկա, բայց կա։'])
        self.assertEqual(sg.GATES['final_screen'](d, words=w), [])

    def test_final_screen_voice_without_motto(self):
        d, w = self._d(dict(scenes=[dict(type='map'), self.FIN]), ['Գմբեթ, ու ծիծաղ։', 'Ծիծաղը մնաց քաղաքում։'])
        self.assertEqual(sg.GATES['final_screen'](d, words=w), [])          # девиз голосом не обязателен

    def test_final_screen_missing(self):
        d, _ = self._d(dict(scenes=[dict(type='final', p=dict(motto='Չկա, բայց կա'))]))
        self.assertTrue(any('chka.am' in m for m in sg.GATES['final_screen'](d)))
        d, _ = self._d(dict(scenes=[dict(type='photo')]))
        self.assertTrue(sg.GATES['final_screen'](d))

    def test_dropped_twenty(self):
        st = {r['id']: r['status'] for r in sg.RULES}
        for k in sg.DROP_T12:
            self.assertEqual(st[k], 'снято', k)
        self.assertEqual(sum(v == 'снято' for v in st.values()), 20)   # 19 по T12 + П1 (снято раньше)
        self.assertEqual(st['П92'], 'действует')

    def test_dropped_not_red(self):
        res = sg.check(TEST)
        live = {r['id'] for r in sg.RULES if r['status'] == 'действует'}
        self.assertEqual([x for x in res if x[1] == 'red' and x[0] not in live], [])

    def test_length_45_60(self):
        self.assertEqual(sg.LEN, (45.0, 60.0))


if __name__ == '__main__':
    unittest.main(verbosity=1)
