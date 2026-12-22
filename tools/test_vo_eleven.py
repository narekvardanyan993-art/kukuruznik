#!/usr/bin/env python3
"""Тесты tools/vo_eleven.py без сети и без ключа (26.11): --times только читает, --fit-only берёт границы из words.json.
  python3 tools/test_vo_eleven.py
Репозиторий подменён временной папкой; любой синтез / чтение ключа / запрос в API в тесте = падение."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vo_eleven as V  # noqa: E402

REAL_REPO = V.REPO
BIN_FF = os.path.join(REAL_REPO, "_bin", "ffmpeg")


def need_bin():
    # _bin/ffmpeg лежит только на Маке (вне git): без него тест «пропущен», а не красный (T12)
    if not os.path.exists(BIN_FF):
        print("пропущено: нет _bin/ffmpeg")
        raise unittest.SkipTest("пропущено: нет _bin/ffmpeg")


def make_mp3(path):
    need_bin()
    # тон 1 с · тишина 0,6 (ВНУТРИ фразы 1) · тон 1 с · тишина 0,2 (граница фраз) · тон 1 с
    fmt = "aformat=sample_rates=44100:channel_layouts=mono"
    af = (f"sine=f=440:r=44100:d=1,{fmt}[a];anullsrc=r=44100:cl=mono:d=0.6,{fmt}[s1];sine=f=440:r=44100:d=1,{fmt}[b];"
          f"anullsrc=r=44100:cl=mono:d=0.2,{fmt}[s2];sine=f=440:r=44100:d=1,{fmt}[c];[a][s1][b][s2][c]concat=n=5:v=0:a=1")
    subprocess.run([os.path.join(REAL_REPO, "_bin", "ffmpeg"), "-v", "error", "-y", "-filter_complex", af, "-ar", "44100", path], check=True)


WORDS = {"words": [
    {"w": "ա", "start": 0.0, "end": 1.0}, {"w": "բ։", "start": 1.6, "end": 2.6},
    {"w": "գ։", "start": 2.8, "end": 3.8}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for d in ("content/vo", "content/scenes"):
            os.makedirs(os.path.join(self.tmp, d))
        self.mp3 = os.path.join(self.tmp, "content/vo/x.mp3")
        make_mp3(self.mp3)
        self.words = os.path.join(self.tmp, "content/vo/x-words.json")
        json.dump(WORDS, open(self.words, "w"))
        self.scene = os.path.join(self.tmp, "content/scenes/x.json")
        self._saved = (V.REPO, V.KEY_FILE, V.synth_ts, V.synth, V.read_key, V.api)
        V.REPO = self.tmp
        V.KEY_FILE = os.path.join(self.tmp, "_private/elevenlabs.key")

        def boom(*a, **k):
            raise AssertionError("синтез / ключ / API вызваны — так быть не должно")
        V.synth_ts = V.synth = V.read_key = V.api = boom

    def tearDown(self):
        V.REPO, V.KEY_FILE, V.synth_ts, V.synth, V.read_key, V.api = self._saved

    def run_main(self, *args):
        old = sys.argv
        sys.argv = ["vo_eleven.py", *args]
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                V.main()
        finally:
            sys.argv = old
        return out.getvalue()


class Times(Base):
    def write_scene(self):
        json.dump({"dur": 4, "vo": {"at": 0.05}, "story": {"steps": [{"id": "a", "at": 0, "dur": 2, "vo": "ա բ։"}, {"id": "b", "at": 2, "dur": 2, "vo": "գ։"}]}}, open(self.scene, "w"))

    def test_times_reads_only(self):
        self.write_scene()
        before = sorted(os.listdir(os.path.join(self.tmp, "content/vo")))
        out = self.run_main("x", "--times")
        self.assertIn("фраза 1", out)
        self.assertIn("фраза 2", out)
        self.assertEqual(before, sorted(os.listdir(os.path.join(self.tmp, "content/vo"))), "--times ничего не пишет")

    def test_times_without_scene(self):
        self.assertIn("фраза 1", self.run_main("x", "--times"))

    def test_times_no_mp3_never_synthesizes(self):
        os.remove(self.mp3)
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                self.run_main("x", "--times")


class FitOnly(Base):
    def test_words_json_boundaries_and_missing_dur(self):
        # у шагов нет "dur" (раньше KeyError); пауза 0,6 с внутри фразы 1 длиннее границы фраз 0,2 с (раньше резало по ней — неверно)
        json.dump({"dur": 3.0, "story": {"steps": [{"id": "a", "at": 0, "vo": "ա բ։"}, {"id": "b", "at": 1.5, "vo": "գ։"}]}}, open(self.scene, "w"))
        self.assertEqual(V.measure_words(self.words, 2), [2.6, 1.0])
        self.assertNotEqual(V.measure(self.mp3, 2)[0], 2.6, "контроль: по паузам эта запись режется неверно")
        out = self.run_main("x", "--fit-only")
        self.assertIn("по x-words.json", out)
        S = json.load(open(self.scene))
        a, b = S["story"]["steps"]
        self.assertGreaterEqual(a["dur"], 2.6 + 0.25 + 0.1 - 1e-6)   # шаг 1 вырос под фразу 2,6 с
        self.assertAlmostEqual(b["at"], a["at"] + a["dur"], places=2)   # шаг 2 уехал следом
        self.assertGreater(S["dur"], 3.0)

    def test_fallback_to_silences_without_words(self):
        os.remove(self.words)
        self.assertIsNone(V.measure_words(self.words, 2))

    def test_words_count_mismatch_falls_back(self):
        self.assertIsNone(V.measure_words(self.words, 3))

    def test_step_dur_derived(self):
        S = {"dur": 5, "story": {"steps": [{"at": 0}, {"at": 2}]}}
        self.assertEqual(V.step_dur(S, 0), 2)
        self.assertEqual(V.step_dur(S, 1), 3)


class Pron(unittest.TestCase):
    """Словарь произношения (пункт 9): числа и слова — без сети и ключа."""

    def test_numbers_match_every_hand_written_vo_say(self):
        # все числа, которые раньше писались руками в vo_say сценариев, код обязан дать тем же словом
        import glob
        n = 0
        for f in glob.glob(os.path.join(REAL_REPO, "content", "scenes", "*.json")):
            try:
                S = json.load(open(f, encoding="utf-8"))
            except ValueError:
                continue
            for st in S.get("story", {}).get("steps", []):
                vo, say = st.get("vo", ""), st.get("vo_say")
                if not say or not re.search(r"\d", vo) or re.search(r"\d", say):   # vo_say с цифрами — не ручное слово
                    continue
                for m in re.finditer(r"\d[\d  ]*\d(?:-\S+)?|\d+(?:-\S+)?", vo):
                    word = V.spell_numbers(m.group(0))[0]
                    # во втором числе пары («1691 ու 1692») автор выпускал повтор «հազար վեց հարյուր» — сверяем по хвосту
                    tail = word.split(" ")[-1]
                    self.assertIn(tail.lower(), say.lower(),f"{os.path.basename(f)}: {m.group(0)} → {word}, а в vo_say: {say}")
                    n += 1
        self.assertGreater(n, 10)

    def test_number_edges(self):
        for src, want in [("2010-ին", "երկու հազար տասին"), ("1919-ի", "հազար ինը հարյուր տասնիննի"), ("91-ի", "իննսունմեկի"),
                          ("18 000", "տասնութ հազար"), ("1930-ին", "հազար ինը հարյուր երեսունին"), ("100", "հարյուր"),
                          ("2012-ին", "երկու հազար տասներկուսին"), ("2012-ի", "երկու հազար տասներկուսի"), ("2002", "երկու հազար երկու")]:
            self.assertEqual(V.spell_numbers(src)[0], want)
        self.assertEqual(V.spell_numbers("չկա")[0], "չկա")

    def test_ordinals(self):
        # 16.12 Конд v6: «19-րդ դարի» читалось «տասնինը-րդ»
        for src, want in [("19-րդ դարի", "տասնիններորդ դարի"), ("10-րդ", "տասներորդ"), ("2-րդ", "երկրորդ"),
                          ("20-րդ", "քսաներորդ"), ("5-րդ", "հինգերորդ")]:
            self.assertEqual(V.spell_numbers(src)[0], want)

    def test_dictionary_apply_and_watch(self):
        W = [{"written": "ԽՍՀՄ", "voice": "Խորհրդային Միություն", "status": "ok"},
             {"written": "ԽՍՀՄ-ում", "voice": "Խորհրդային Միությունում", "status": "ok"},
             {"written": "Պեպո", "voice": "Պեպո", "status": "watch", "stem": True}]
        t, log = V.apply_pron("ԽՍՀՄ-ում և ԽՍՀՄ։ «Պեպոն»", W)
        self.assertEqual(t, "Խորհրդային Միությունում և Խորհրդային Միություն։ «Պեպոն»")   # длинная запись раньше короткой
        self.assertTrue(any("наблюдения" in x for x in log))
        self.assertEqual(V.apply_pron("ԽՍՀՄի", W)[0], "ԽՍՀՄի", "без stem слово целиком, окончание не склеивается")

    def test_real_dictionary_loads_and_lint(self):
        W = V.load_pron()
        self.assertTrue(W and all(e.get("written") and e.get("voice") for e in W))
        self.assertTrue(V.pron_lint(["1931-ին"]) and V.pron_lint(["chka.am"]) and not V.pron_lint(["Չկա, բայց կա։"]))

    def test_pron_add_roundtrip(self):
        p = os.path.join(tempfile.mkdtemp(), "p.json")
        with contextlib.redirect_stdout(io.StringIO()):
            V.pron_add("Աբովյան=Աբովյան", "ударение", p)
            V.pron_add("Աբովյան=Աբովեան", None, p)
        J = json.load(open(p, encoding="utf-8"))
        self.assertEqual(len(J["words"]), 1)
        self.assertEqual(J["words"][0]["voice"], "Աբովեան")
        self.assertEqual(J["words"][0]["note"], "ударение")

    def test_audio_tags(self):
        # M2: теги-режиссура v4 — из списка, не на модели без тегов, не произносятся (нет в словах), не латиница для словаря
        self.assertEqual(V.tag_check("[thoughtful] Բարեւ [long pause] ու [pause]", "eleven_v4"), [])
        self.assertTrue(V.tag_check("[whsipers] Բարեւ", "eleven_v4"))
        self.assertTrue(V.tag_check("[calm] Բարեւ", "eleven_multilingual_v2"))
        self.assertTrue(V.tag_check("[calm Բարեւ", "eleven_v4"))
        al = {"characters": list("[calm] Ab [long pause] cd"), "character_start_times_seconds": [i * 0.1 for i in range(25)],
              "character_end_times_seconds": [i * 0.1 + 0.1 for i in range(25)]}
        self.assertEqual([w["w"] for w in V.align_words(al)], ["Ab", "cd"])
        self.assertEqual(V.pron_lint(["[slowly] Չկա, բայց կա։"]), [])
        self.assertEqual(V.strip_tags("[softly] Ա [long pause] Բ"), "Ա Բ")
        # знак препинания перед паузой не тянет конец слова в тишину
        al2 = {"characters": list("Ab։ [pause] c"), "character_start_times_seconds": [0, .1, .2, .9, 1, 1, 1, 1, 1, 1, 1, 1, 1.3],
               "character_end_times_seconds": [.1, .2, .9, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.4]}
        self.assertEqual(V.align_words(al2)[0], {"w": "Ab։", "start": 0, "end": 0.2})

    def test_phrases_markup_and_assembly(self):
        need_bin()
        # M2: голос по фразам — разметка «фраза || пауза || интонация», тег интонации после первого слова, паузы точные
        import vo_phrases as P
        ph, err = P.parse(["# комментарий", "Ա Բ։ || 0.8 || утверждение", "Ո՞վ էր։ || 1.2 || вопрос", "Գ Դ։ || 0 || тихо"])
        self.assertEqual(err, [])
        self.assertEqual([x["pause"] for x in ph], [0.8, 1.2, 0.0])
        self.assertEqual(P.spoken_text(ph[2], "eleven_v4"), "Գ [softly] Դ։")
        self.assertEqual(P.spoken_text(ph[2], "eleven_multilingual_v2"), "Գ Դ։")
        _, e2 = P.parse(["Ով էր։ || 0.5 || вопрос", "Ա։ || 3 || утверждение", "Ա։ || 0.5"])
        self.assertEqual(len(e2), 3, e2)
        b = P.body(ph[1], ph[0], ph[2], "eleven_v4", {"stability": 0.3})
        self.assertEqual((b["previous_text"], b["next_text"]), ("Ա Բ։", "Գ Դ։"))
        import numpy as np
        d = tempfile.mkdtemp()
        fs = []
        for k in range(2):     # «фраза»: 0,3 с тишины + 0,5 с тона + 0,4 с тишины
            x = np.concatenate([np.zeros(int(.3 * P.SR)), 0.3 * np.sin(np.arange(int(.5 * P.SR)) * 0.05), np.zeros(int(.4 * P.SR))]).astype(np.float32)
            raw = os.path.join(d, f"{k}.f32"); x.tofile(raw)
            f = os.path.join(d, f"{k}.mp3")
            P.ff(["-f", "f32le", "-ar", str(P.SR), "-ac", "1", "-i", raw, f])
            fs.append(f)
        out = os.path.join(d, "j.mp3")
        marks = P.assemble([(fs[0], 0.9), (fs[1], 0.0)], out, d)
        self.assertAlmostEqual(marks[1][0] - (marks[0][0] + marks[0][2]), 0.9, delta=0.02)    # пауза ровно 0,9
        self.assertAlmostEqual(marks[0][1], 0.3 - P.EDGE, delta=0.03)                           # срезана тишина генератора

    def test_melody_c26(self):
        # A11 С26: утверждение падает, вопрос поднимается на слове с «՞»; ровность фраз; выбор дубля кодом; настройки v4
        import numpy as np
        import vo_phrases as P

        def glide(f0, f1, dur=1.2, amp=0.3):    # «голос»: 0,2 с тишины + гармонический тон f0→f1 + 0,2 с тишины
            n = int(dur * P.SR)
            f = np.linspace(f0, f1, n)
            ph = 2 * np.pi * np.cumsum(f) / P.SR
            x = sum(amp / k * np.sin(k * ph) for k in range(1, 6))
            z = np.zeros(int(.2 * P.SR))
            return np.concatenate([z, x, z]).astype(np.float32)

        st = {"text": "Ա Բ Գ։", "tone": "утверждение"}
        fall, rise = P.melody(glide(160, 105), st), P.melody(glide(130, 190), st)
        self.assertEqual(fall["faults"], [], fall)
        self.assertTrue(130 <= fall["f0"] <= 140, fall)                      # медиана глиссандо ~ середина
        self.assertTrue(any("не падает" in e for e in rise["faults"]), rise)
        q = {"text": "Ով է՞ր։", "tone": "вопрос"}
        words = [{"w": "Ով", "start": 0.2, "end": 0.8}, {"w": "է՞ր։", "start": 0.9, "end": 1.4}]
        self.assertEqual(P.melody(glide(130, 190), q, words)["faults"], [])
        self.assertTrue(any("не поднимается" in e for e in P.melody(glide(170, 110), q, words)["faults"]))
        self.assertTrue(P.melody(np.zeros(P.SR, np.float32), st)["faults"])  # тишина — «не измерить», не «ок»
        ev = P.evenness([{"f0": 140, "db": -22}, {"f0": 145, "db": -21}, {"f0": 190, "db": -28}])
        self.assertEqual(len(ev), 2, ev)                                       # третья фраза: и тон, и громкость
        a, b = ("a", None, {"faults": ["x"]}), ("b", None, {"faults": []})
        self.assertEqual(P.pick_take([a, b])[0], "b")
        self.assertIsNone(P.pick_take([]))
        # настройки: v4 — без style/speed, stability 0,5 по умолчанию; явная вне 0,45–0,55 — ошибка; v2 не трогаем
        s = P.studio_settings({"stability": 0.3, "style": 0.4, "speed": 1.0, "similarity_boost": 0.75}, "eleven_v4", log=lambda m: None)
        self.assertEqual(s, {"stability": 0.5, "similarity_boost": 0.75})
        self.assertEqual(P.studio_settings({"stability": 0.52}, "eleven_v4", explicit=True, log=lambda m: None)["stability"], 0.52)
        with self.assertRaises(RuntimeError):
            P.studio_settings({"stability": 0.3}, "eleven_v4", explicit=True, log=lambda m: None)
        self.assertEqual(P.studio_settings({"stability": 0.3, "style": 0.4}, "eleven_multilingual_v2"), {"stability": 0.3, "style": 0.4})
        self.assertEqual(P.body(st, None, None, "eleven_v4", s)["language_code"], "hy")

    def test_phrases_reassemble_from_takes(self):
        need_bin()
        # M5: убрали фразу и поменяли паузы — склейка из чистых дублей прошлой озвучки, без API; дубль ищется по словам
        import json
        import numpy as np
        import vo_phrases as P
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "content", "vo", "_parts", "x"))
        pdir = os.path.join(d, "content", "vo", "_parts", "x")
        for k, ws in enumerate([["Ա", "Բ։"], ["Գ։"], ["Դ", "Ե։"]]):
            x = np.concatenate([np.zeros(int(.2 * P.SR)), 0.3 * np.sin(np.arange(int(.5 * P.SR)) * 0.05), np.zeros(int(.3 * P.SR))]).astype(np.float32)
            raw = os.path.join(pdir, f"{k}.f32"); x.tofile(raw)
            P.ff(["-f", "f32le", "-ar", str(P.SR), "-ac", "1", "-i", raw, os.path.join(pdir, f"{k + 1:02d}-take1.mp3")])
            with open(os.path.join(pdir, f"{k + 1:02d}-take1-words.json"), "w", encoding="utf-8") as fh:
                json.dump({"words": [{"w": w, "start": 0.25 + 0.2 * j, "end": 0.4 + 0.2 * j} for j, w in enumerate(ws)]}, fh, ensure_ascii=False)
        with open(os.path.join(d, "content", "vo", "t.txt"), "w", encoding="utf-8") as fh:
            fh.write("Ա Բ։ || 0.6 || утверждение\n# Գ։ — убрана\nԴ Ե։ || 0 || тихо\n")
        os.symlink(os.path.join(P.V.REPO, "_bin"), os.path.join(d, "_bin"))      # ffmpeg из репозитория
        old_repo, old_rec = P.V.REPO, P.V.write_pron_record
        P.V.REPO, P.V.write_pron_record = d, (lambda *a, **k: None)
        try:
            mp3, ph = P.reassemble("t", pdir, "eleven_v4", log=lambda m: None)
            self.assertEqual([x["text"] for x in ph], ["Ա Բ։", "Դ Ե։"])
            self.assertAlmostEqual(ph[1]["start"] - ph[0]["end"], 0.6, delta=0.02)      # новая пауза — точная
            with open(os.path.join(d, "content", "vo", "t.txt"), "a", encoding="utf-8") as fh:
                fh.write("Զ Է։ || 0 || тихо\n")                                        # фраза без дубля — ошибка, не тишина
            with self.assertRaises(RuntimeError):
                P.reassemble("t", pdir, "eleven_v4", log=lambda m: None)
        finally:
            P.V.REPO, P.V.write_pron_record = old_repo, old_rec


if __name__ == "__main__":
    unittest.main(verbosity=2)
