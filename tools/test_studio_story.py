#!/usr/bin/env python3
"""Тесты модуля СЦЕНАРИЙ (tools/studio_story.py) и кастинга голоса из файла (tools/vo_whole.py) — без сети и ключа.
  python3 tools/test_studio_story.py"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio_story as S  # noqa: E402


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jdump(o, p):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False)


def wtext(p, t):
    with open(p, "w", encoding="utf-8") as f:
        f.write(t)
import vo_whole as W  # noqa: E402

REAL = os.path.join(S.REPO, "content", "studio", "kukuruznik-test")
CAST = os.path.join(S.REPO, "content", "vo", "casting", "casting.json")


class Story(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for f in ("facts.json", "story.json"):
            shutil.copy(os.path.join(REAL, f), self.d)
        self.story = json.load(open(os.path.join(self.d, "story.json"), encoding="utf-8"))
        self.facts = json.load(open(os.path.join(self.d, "facts.json"), encoding="utf-8"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def put(self, story=None, facts=None):
        if story is not None:
            json.dump(story, open(os.path.join(self.d, "story.json"), "w", encoding="utf-8"), ensure_ascii=False)
        if facts is not None:
            json.dump(facts, open(os.path.join(self.d, "facts.json"), "w", encoding="utf-8"), ensure_ascii=False)

    def red(self, code):
        rep, red, _ = S.check(self.d)
        return [e for e in red if e.startswith(code)]

    def test_real_story_green(self):
        rep, red, yel = S.check(REAL)
        self.assertEqual(red, [], red)
        self.assertTrue(20 <= rep["voice_sec_est"] <= 25)
        self.assertTrue(0.55 <= rep["turn_at"] <= 0.65)

    def test_s1_too_many_words(self):
        s = copy.deepcopy(self.story)
        s["beats"][1]["ru"] = "раз два три четыре пять шесть семь восемь девять десять"
        self.put(s)
        self.assertTrue(self.red("S1"))

    def test_s2_question_first(self):
        s = copy.deepcopy(self.story)
        s["beats"][0]["hy"] = s["beats"][0]["hy"].replace("սկսվեց", "սկսվե՞ց")
        self.put(s)
        self.assertTrue(self.red("S2"))

    def test_s3_hook_needs_number(self):
        s = copy.deepcopy(self.story)
        s["beats"][0]["hy"] = s["beats"][0]["hy"].replace("58 ", "")
        self.put(s)
        self.assertTrue(self.red("S3"))

    def test_s4_beat_without_fact(self):
        s = copy.deepcopy(self.story)
        s["beats"][2]["facts"] = []
        self.put(s)
        self.assertTrue(self.red("S4"))

    def test_s5_number_not_from_facts(self):
        s = copy.deepcopy(self.story)
        s["beats"][4]["hy"] = s["beats"][4]["hy"].replace("2006", "2007")
        self.put(s)
        self.assertTrue(self.red("S5"))

    def test_s6_role_order(self):
        s = copy.deepcopy(self.story)
        s["beats"][4], s["beats"][6] = s["beats"][6], s["beats"][4]
        self.put(s)
        self.assertTrue(self.red("S6") or self.red("S9"))

    def test_s6_frame_rejected(self):
        s = copy.deepcopy(self.story)
        s["frame"] = "нет-такой"
        self.put(s)
        self.assertTrue(self.red("S6"))

    def test_s7_turn_too_early(self):
        s = copy.deepcopy(self.story)
        b = s["beats"]
        s["beats"] = [b[0], b[4], b[1], b[2], b[3], b[5], b[6], b[7]]
        s["beats"][1]["role"] = "turn"
        self.put(s)
        self.assertTrue(self.red("S7") or self.red("S6"))

    def test_s8_and_then(self):
        s = copy.deepcopy(self.story)
        s["beats"][3]["ru"] = "И потом верх вращался."
        self.put(s)
        self.assertTrue(self.red("S8"))

    def test_s9_reveal_must_close_hook(self):
        s = copy.deepcopy(self.story)
        s["beats"][6].pop("closes")
        self.put(s)
        self.assertTrue(self.red("S9"))

    def test_s10_too_long(self):
        s = copy.deepcopy(self.story)
        s["beats"][5]["hy"] = "Տեղը երկար մնաց դատարկ " * 6
        self.put(s)
        self.assertTrue(self.red("S10") or self.red("S7"))

    def test_s11_blame_word(self):
        s = copy.deepcopy(self.story)
        s["beats"][5]["ru"] = "Снесли незаконно."
        self.put(s)
        self.assertTrue(self.red("S11"))

    def test_s12_named_person(self):
        s = copy.deepcopy(self.story)
        s["beats"][2]["facts"] = ["f03", "f04"]
        self.put(s)
        self.assertTrue(self.red("S12"))

    def test_s13_weak_angle(self):
        s = copy.deepcopy(self.story)
        s["angle"]["fact"] = "f14"
        self.put(s)
        self.assertTrue(self.red("S13"))

    def test_facts_source_and_license(self):
        f = copy.deepcopy(self.facts)
        f["facts"][0]["source"]["url"] = ""
        f["photos"][0]["license"] = "CC BY-NC 4.0"
        self.put(facts=f)
        r = self.red("F")
        self.assertTrue(any("источник" in e for e in r) and any("не свободная" in e for e in r))

    def test_retell(self):
        ok = os.path.join(self.d, "a.txt")
        wtext(ok, "1) Башню утвердили по макету из консервных крышек.\n2) …\n3) нигде")
        self.assertEqual(S.retell_check(self.d, ok)["verdict"], "green")
        bad = os.path.join(self.d, "b.txt")
        wtext(bad, "1) Там была первая дискотека.\n2) …\n3) 4")
        self.assertEqual(S.retell_check(self.d, bad)["verdict"], "red")

    def test_retell_request_and_sheet(self):
        p = S.retell_request(self.d)
        with open(p, encoding="utf-8") as f:
            self.assertIn("ОДНА удивительная", f.read())
        self.assertTrue(os.path.getsize(S.sheet(self.d)) > 10000)


import testenv as E  # noqa: E402
NO_CAST = E.missing_file(CAST, "content/vo/casting/casting.json (он вне git)")
if NO_CAST:
    print("пропущено: Casting —", NO_CAST)


@unittest.skipIf(NO_CAST, "пропущено: " + str(NO_CAST))
class Casting(unittest.TestCase):
    def setUp(self):
        self.c = jload(CAST)
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def errs(self, c):
        p = os.path.join(self.tmp, "c.json")
        jdump(c, p)
        return W.load_casting(p)[1]

    def test_real_file_ok_and_12_jobs(self):
        c, err = W.load_casting(CAST)
        self.assertEqual(err, [])
        jobs = W.casting_jobs(c)
        self.assertEqual(len(jobs), 12)
        self.assertEqual([j["n"] for j in jobs][:3], ["01", "02", "03"])
        for j in jobs:
            self.assertTrue(j["body"]["text"].startswith("["))
            self.assertNotIn("style", j["body"]["voice_settings"])
            self.assertEqual(j["body"]["model_id"], "eleven_v3")
            self.assertEqual(j["body"].get("language_code"), "hy")
            self.assertNotRegex(j["body"]["text"], r"\d")      # числа словами
        self.assertIn("ULlyiBIVySRj9BO5Aiue", {j["id"] for j in jobs})   # профиль hamurabi → id

    def test_rules(self):
        c = copy.deepcopy(self.c); c["voices"] = c["voices"][:3]
        self.assertTrue(self.errs(c))
        c = copy.deepcopy(self.c); c["settings"][0]["speed"] = 1.2
        self.assertTrue(self.errs(c))
        c = copy.deepcopy(self.c); c["settings"][0]["delivery"] = "calm"
        self.assertTrue(self.errs(c))
        c = copy.deepcopy(self.c); c["settings"][0]["style"] = 0.4
        self.assertTrue(self.errs(c))
        c = copy.deepcopy(self.c); c["phrase"] = "Մեկ նախադասություն։"
        self.assertTrue(self.errs(c))
        c = copy.deepcopy(self.c); c["voices"][1]["id"] = c["voices"][0]["id"]
        self.assertTrue(self.errs(c))

    def test_dry_run_no_network(self):
        import vo_eleven as V
        old = V.api
        V.api = lambda *a, **k: (_ for _ in ()).throw(AssertionError("сеть в dry-run"))
        try:
            txt, err = W.casting_dry_run(CAST)
        finally:
            V.api = old
        self.assertEqual(err, [])
        self.assertIn("12:", txt)

    def test_run_writes_numbered_files_and_key(self):
        import base64
        import vo_eleven as V
        calls = []

        def fake(method, path, key, body=None):
            calls.append(path)
            if "voice_not_found_test" in path:
                raise RuntimeError("ElevenLabs HTTP 404: voice_not_found")
            return json.dumps({"audio_base64": base64.b64encode(b"ID3fake").decode()}).encode()
        old_api, old_repo = V.api, V.REPO
        V.api, V.REPO = fake, self.tmp
        try:
            out, rec = W.casting_run("k", CAST, log=lambda m: None)
        finally:
            V.api, V.REPO = old_api, old_repo
        self.assertEqual(len(calls), 12)
        self.assertTrue(os.path.exists(os.path.join(out, "01.mp3")) and os.path.exists(os.path.join(out, "12.mp3")))
        key = json.load(open(os.path.join(out, "key.json"), encoding="utf-8"))
        self.assertEqual(len(key["takes"]), 12)
        self.assertTrue(out.startswith(self.tmp))


if __name__ == "__main__":
    unittest.main(verbosity=1)
