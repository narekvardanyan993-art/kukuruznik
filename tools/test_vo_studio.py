"""A-РЕФ 19.12: голос студии по умолчанию — Roger (выбор Нарека №09), сверка casting.json ↔ профиль vo_whole.
   python3 tools/test_vo_studio.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import vo_whole as W

ok = bad = 0
def T(name, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("ПРОВАЛ:", name)

v = W.studio_voice()
T("голос студии — Roger", v["name"] == "Roger" and v["id"] == "CwhRBWXzGAHq8TQ4Fs17")
T("eleven_v3, natural 0,5 / 0,75 / 1,0", v["model"] == "eleven_v3" and v["settings"] == {"stability": 0.5, "similarity_boost": 0.75, "speed": 1.0})
T("одним куском", v["whole"] is True)
T("подача в скобках перед текстом", W.studio_text("Բարև").startswith("[calm storyteller, warm and quiet, like telling a friend] Բարև"))
T("старые ролики не тронуты: по умолчанию George", W.DEFAULT_PROFILE == "george" and W.VOICE_NAME == "George")
T("--voice roger работает", W.resolve_voice("Roger") == "CwhRBWXzGAHq8TQ4Fs17")
s = W.whole_settings(voice="roger")
T("whole_settings(roger) = natural без style", s == {"stability": 0.5, "similarity_boost": 0.75, "speed": 1.0})
try:
    W.whole_settings(voice="roger", stability=0.3); T("stability 0,3 у Roger — ошибка", False)
except RuntimeError:
    T("stability 0,3 у Roger — ошибка", True)
import testenv as E
why = E.missing_file(W.CASTING_FILE, 'content/vo/casting/casting.json (он вне git)')
if why:
    print("пропущено: сверка с casting.json —", why)
    print(f"test_vo_studio: {ok}/{ok + bad}")
    sys.exit(1 if bad else 0)
c, err = W.load_casting()
T("casting.json валиден", not err)
T("в casting.json отклонены George/Bill/Brian/Lily/Hamurabi и creative",
  set(c["rejected"]["voices"]) == {"George", "Bill", "Brian", "Lily", "Hamurabi"} and c["rejected"]["settings"] == ["creative"])
d = dict(c); d["studio_default"] = dict(c["studio_default"], name="George", id="george")
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
    json.dump(d, f)
try:
    W.studio_voice(f.name); T("расхождение файла и профиля ловится", False)
except RuntimeError:
    T("расхождение файла и профиля ловится", True)
os.unlink(f.name)
print(f"test_vo_studio: {ok}/{ok + bad}")
sys.exit(1 if bad else 0)
