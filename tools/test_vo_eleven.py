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


def make_mp3(path):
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
