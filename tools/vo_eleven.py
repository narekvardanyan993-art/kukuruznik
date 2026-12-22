#!/usr/bin/env python3
"""Голос для роликов через ElevenLabs.

РОЛИКИ V2 (A16, 12.12, решение Нарека): по умолчанию голос ОДНИМ КУСКОМ — с 16.12 (Конд v7) George (JBFqnCBsd6RMkjVDRZzb),
eleven_v3, language_code hy, stability 0,30, speed 1,06, без style; запасной Hamurabi — `--voice hamurabi` (stability 0,45); 2–3 дубля, выбор по мелодии (tools/vo_whole.py). Ролик V2 = в сцене "shots"/"plans"
или в content/vo/<имя>.txt разметка «фраза || пауза || интонация». Старый режим по фразам — только явно: --phrases.
  python3 tools/vo_eleven.py <имя>                 V2: голос целиком -> content/vo/<имя>.mp3 + <имя>-words.json (фразы со start/end)
  python3 tools/vo_eleven.py <имя> --whole         то же явно (и для старых роликов)
  python3 tools/vo_eleven.py <имя> --phrases       M2: по фразам со своими паузами (не по умолчанию)

СТАРЫЕ РОЛИКИ (сценарий со story.steps, Roger eleven_v4):
  python3 tools/vo_eleven.py <имя>                 текст -> content/vo/<имя>.mp3, потом подгонка шагов сценария
  python3 tools/vo_eleven.py <имя> --dry-run       показать, что уйдёт в API (ключ не читается и не печатается)
  python3 tools/vo_eleven.py <имя> --fit-only      без API: подогнать шаги под уже лежащий content/vo/<имя>.mp3
  python3 tools/vo_eleven.py <имя> --no-fit        только озвучить, сценарий не трогать
  --scene PATH  другой файл сценария (проверки на копии)

Текст: в content/vo/<имя>.txt строка «одним куском с [pause]» (последняя не-# строка с [pause]);
нет её — собирается из сценария content/scenes/<имя>.json (story.steps[].vo_say / vo).
Ключ: ТОЛЬКО файл _private/elevenlabs.key (в .gitignore). Нет файла — «нет ключа», выход 2.
Ключ не печатается и не пишется никуда.

Подгонка: фраза (после озвучки режется по паузам, как это делает сборщик) длиннее места в шаге
(dur − lead − 0,1 с) → шаг удлиняется на +0,3 с (столько раз, сколько надо), всё, что идёт после, едет
на ту же величину (карточки, элементы, dur ролика). Если шаг упёрся в гейт 4 с (6 с с inner) —
шаг делится на два с той же картинкой, второй с vo_cont (как razed + razed2 в pogos-story-04).
Выходные коды: 0 ок · 2 нет ключа · 3 ошибка (API / файл / гейт).
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["PATH"] = os.path.join(REPO, "_bin") + os.pathsep + os.environ.get("PATH", "")   # ffmpeg/ffprobe лежат в _bin/
KEY_FILE =os.path.join(REPO, "_private", "elevenlabs.key")
API = "https://api.elevenlabs.io"
# ---- ЗНАЧЕНИЯ ПО УМОЛЧАНИЮ (меняются только здесь) ----
VOICE_NAME = "Roger"
# Roger — премейд-голос из официальной документации ElevenLabs (раздел Default voices / quickstart).
VOICE_ID = "CwhRBWXzGAHq8TQ4Fs17"
MODEL = "eleven_v4"    # было eleven_v3 (роботно: [pause] давал тишину до 2,3 с); кастинг 18.11 — content/vo/casting/
SETTINGS = {"stability": 0.3, "similarity_boost": 0.75, "style": 0.4, "speed": 1.0}  # выбор Нарека 18.11: casting/Roger-eleven_v4-stab0.3-style0.4.mp3 («живее»); speed 1.0 — своя скорость (26.11)
# M2 (11.12): аудио-теги ElevenLabs (v4, v4 Turbo, v3) — режиссура прямо в тексте: «[thoughtful] … [long pause] …».
# Теги не произносятся, если модель их понимает и скобки целы; неизвестный тег прочитается вслух — поэтому только из списка.
# Скорости у v4 нет (ползунок Speed недоступен): медленнее — тегами [slowly]/[thoughtful], паузами по смыслу и «…», «—».
AUDIO_TAGS = {"pause", "short pause", "long pause", "calm", "softly", "quietly", "thoughtful", "serious", "sad", "slowly", "warmly",
              "whispers", "sighs", "hesitant", "reflective", "emphasized", "surprised",
              "curious", "excited"}   # 16.12: эмоции v3 для «живого рассказчика» (vo_whole --narrator)
TAG_MODELS = ("eleven_v4", "eleven_v4_turbo", "eleven_v3")
SPEED_MODELS = ("eleven_v3", "eleven_multilingual_v2", "eleven_turbo_v2_5", "eleven_flash_v2_5")
TAG_RE = re.compile(r"\[([a-z][a-z ]*)\]")
TAG_PAUSE = False      # True: фразы склеены тегом [pause] (как раньше); False: одним куском через пробел (как на сайте)
MAX_GAP = 0.3          # (26.11: больше НЕ режется — только для старой функции squeeze(), её никто не зовёт)
LONG_PAUSE = 0.9       # пауза внутри дубля длиннее — робот-пауза: дубль плохой (как R12 в content/remotion/rhythm.mjs)
# --------------------------------------------------------
FORMAT = "mp3_44100_128"
KNOWN_VOICES = {VOICE_ID: VOICE_NAME}
STEP = 0.3            # на сколько удлиняем шаг
MAX_STEP, MAX_STEP_INNER, MAX_STEPS = 5.0, 6.0, 8   # как STORY в content/remotion/zone.mjs (26.11: шаг ≤ 5 с)
SHIFT_CARD_BACK = 0.5   # карточка, начавшаяся не раньше чем за 0,5 с до конца шага, — картинка следующего шага
SHIFT_ITEM_BACK = 0.3


def die(msg, code=3):
    print(msg, file=sys.stderr)
    sys.exit(code)


def read_key():
    try:
        with open(KEY_FILE, encoding="utf-8") as f:
            k = f.read().strip()
    except FileNotFoundError:
        return None
    return k or None


def no_key():
    die("нет ключа: положи ключ ElevenLabs одной строкой в _private/elevenlabs.key (файл в .gitignore)", 2)


# ---------- сценарий ----------

def vsteps_of(steps):
    """Группы шагов под одну фразу: шаг с vo_cont продолжает фразу предыдущего (как в build.mjs)."""
    g = []
    for i, s in enumerate(steps):
        if s.get("vo_cont") and g:
            g[-1].append(i)
        else:
            g.append([i])
    return g


def phrase_text_from_scene(scene):
    out = []
    for grp in vsteps_of(scene["story"]["steps"]):
        parts = []
        for k, i in enumerate(grp):
            s = scene["story"]["steps"][i]
            parts.append(s.get("vo_say") or s["vo"])
        t = " ".join(parts).strip()
        if not re.search(r"[.!?։…]$", t):
            t += "։"
        out.append(t)
    return out


ADDR = re.compile(r"(?:չկա\s+ամ|chka\.am)", re.I)
ENDING = "Չկա, բայց կա։"


def voice_rules(phrases):
    """Правила голоса: адрес вслух не говорим (только на экране); последняя фраза — «Չկա, բայց կա»."""
    out, notes = [], []
    for p in phrases:
        q = re.sub(r"(Չկա,\s*բայց\s*կա)\s*[՝:,—-]?\s*" + ADDR.pattern + r"\s*[։.]?", r"\1։", p, flags=re.I)
        q = ADDR.sub("", q).strip()
        if q != p:
            q = re.sub(r"[\s՝:,—-]+[։.]?$", "", q)     # не оставлять висящее «՝» после выреза адреса
            if q and not q.endswith(("։", ".", "!", "?", "…")):
                q += "։"
        if q != p:
            notes.append("адрес chka.am убран из голоса (он только на экране)")
        out.append(q)
    out = [q for q in out if q.strip(" ։.")]
    if out and not re.search(r"Չկա,\s*բայց\s*կա\s*[։.]?$", out[-1]):
        notes.append("предупреждение: последняя фраза голоса не «Չկա, բայց կա։» — правило: голос ролика кончается ею")
    return out, notes


# ---------- словарь произношения (пункт 9 починки монтажа, 28.11) ----------
# content/remotion/assets/pronunciation.json: как ПИСАТЬ слово для голоса, чтобы ElevenLabs читал его верно.
# Применяется само при каждой озвучке (vo_say писать руками для чисел и адреса больше не нужно).
PRON_FILE = os.path.join(REPO, "content", "remotion", "assets", "pronunciation.json")
_U = {1: "մեկ", 2: "երկու", 3: "երեք", 4: "չորս", 5: "հինգ", 6: "վեց", 7: "յոթ", 8: "ութ", 9: "ինը"}
_T = {2: "քսան", 3: "երեսուն", 4: "քառասուն", 5: "հիսուն", 6: "վաթսուն", 7: "յոթանասուն", 8: "ութսուն", 9: "իննսուն"}
_AL = r"[Ա-Ֆա-ֆև]"


def num_words(n):
    """0 < n < 1 000 000 → слова восточноармянского: 1931 → «հազար ինը հարյուր երեսունմեկ». Десятки и единицы слитно."""
    if n <= 0 or n >= 1000000:
        raise ValueError(n)

    def below100(k):
        if k < 10:
            return _U[k]
        if k == 10:
            return "տասը"
        if k < 20:
            return "տասն" + _U[k - 10]
        t, u = divmod(k, 10)
        return _T[t] + (_U[u] if u else "")

    def below1000(k):
        h, r = divmod(k, 100)
        out = []
        if h:
            out.append(("" if h == 1 else _U[h] + " ") + "հարյուր")
        if r:
            out.append(below100(r))
        return " ".join(out)

    th, r = divmod(n, 1000)
    out = []
    if th:
        out.append("հազար" if th == 1 else below1000(th) + " հազար")
    if r:
        out.append(below1000(r))
    return " ".join(out)


def with_suffix(words, suf):
    """Слова числа + падежное окончание слитно: ...երեսուն+ին → երեսունին, ...ինը+ի → իննի, ...տասը+ին → տասին."""
    if words.endswith("ինը"):
        words = words[:-1] + "ն"           # ինը → ինն: իննի
    elif words.endswith("տասը"):
        words = words[:-1]                 # տասը → տաս(ն): с «ին» — տասին (как в r11 «2010-ին»), с «ի» — տասնի
        words += "" if suf == "ին" else "ն"
    elif words.endswith("երկու"):
        words += "ս"                       # երկու → երկուս: 2012-ին → …տասներկուսին, 2012-ի → …տասներկուսի (04.12, r16)
    return words + suf


_ORD = {1: "առաջին", 2: "երկրորդ", 3: "երրորդ", 4: "չորրորդ"}


def ordinal_words(n):
    """Порядковое: 19-րդ → «տասնիններորդ», 10-րդ → «տասներորդ», 2-րդ → «երկրորդ» (16.12, Конд v6: было «տասնինը-րդ»)."""
    if n in _ORD:
        return _ORD[n]
    w = num_words(n)
    if w.endswith("ը"):
        w = w[:-1] + "ն"                   # ինը → իններորդ, տասը → տասներորդ
    return w + "երորդ"


_NUM = re.compile(r"(?<![\d.])(\d{1,3}(?:[  ]\d{3})+|\d{1,6})(?:[-–](րդ|ին|ի|ը|ն|ից|ում|ով))?(?![\d])")


def spell_numbers(text):
    """Цифры в тексте голоса → слова (с окончанием, если оно после дефиса). -> (текст, [(было, стало)])."""
    seen = []

    def rep(m):
        raw = m.group(1)
        n = int(re.sub(r"\D", "", raw))
        if n <= 0 or n >= 1000000:
            return m.group(0)
        suf = m.group(2)
        w = ordinal_words(n) if suf == "րդ" else num_words(n)
        if suf in ("ին", "ի"):
            w = with_suffix(w, suf)
        elif suf and suf != "րդ":
            w = w + suf
        seen.append((m.group(0), w))
        return w
    return _NUM.sub(rep, text), seen


def load_pron(path=None):
    """Словарь: {"words": [{"written", "voice", "status": "ok|watch", "note"}]}. Нет файла — пустой."""
    p = path or PRON_FILE
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        J = json.load(f)
    return J.get("words", [])


def _word_re(written, stem):
    # слово целиком по границам армянских букв; stem — ещё и с окончаниями («Էջմիածին» → «Էջմիածնին» не ловит: окончания пишут отдельной записью)
    return re.compile(r"(?<!" + _AL + r")" + re.escape(written) + (r"" if stem else r"(?!" + _AL + r")"), re.I)


def apply_pron(text, words=None):
    """Подмена слов по словарю (status ok) + пометки «слово из списка наблюдения» (status watch, текст не меняется).
    -> (текст, [строки для лога])."""
    log = []
    for e in sorted(load_pron() if words is None else words, key=lambda e: -len(e.get("written") or "")):   # длинные записи первыми
        w, v = e.get("written"), e.get("voice")
        if not w:
            continue
        rx = _word_re(w, e.get("stem"))
        if not rx.search(text):
            continue
        if e.get("status", "ok") == "watch" or not v or v == w:
            log.append(f"слово «{w}» в списке наблюдения (голос мог ошибаться): {e.get('note', '')}".strip())
            continue
        text = rx.sub(v, text)
        log.append(f"словарь: «{w}» → «{v}»")
    return text, log


def pron_rules(phrases, words=None):
    """Цифры → слова, словарь. -> (фразы, заметки). Вызывается из main() после voice_rules."""
    out, notes = [], []
    for p in phrases:
        q, sp = spell_numbers(p)
        for a, b in sp:
            notes.append(f"число: «{a}» → «{b}»")
        q, lg = apply_pron(q, words)
        notes += lg
        out.append(q)
    return out, notes


def pron_lint(phrases):
    """Что в тексте голоса ещё не годится для диктора: цифры, латиница. -> список строк."""
    bad = []
    for p in map(strip_tags, phrases):
        if re.search(r"\d", p):
            bad.append(f"цифры в тексте голоса: «{p}»")
        if re.search(r"[A-Za-z]{2,}", p):
            bad.append(f"латиница в тексте голоса: «{p}» — записать армянскими буквами в словаре")
    return bad


def spoken_phrases(name, scene=None):
    """Что реально уходит голосу: текст ролика → правила голоса → цифры/словарь. -> (фразы, заметки, lint). Без ключа и сети."""
    phrases, _src = load_text(name, scene)
    phrases, notes = voice_rules(phrases)
    phrases, pn = pron_rules(phrases)
    return phrases, notes + pn, pron_lint(phrases)


def spoken_sha1(phrases):
    import hashlib
    return hashlib.sha1("\n".join(phrases).encode("utf-8")).hexdigest()


def write_pron_record(name, phrases):
    """content/vo/<имя>-pron.json: с какого текста (после словаря) озвучен mp3. Его читает build_video --publish-check."""
    import hashlib
    mp3 = os.path.join(REPO, "content", "vo", f"{name}.mp3")
    rec = {"spoken_sha1": spoken_sha1(phrases), "mp3_sha1": hashlib.sha1(open(mp3, "rb").read()).hexdigest(),
           "phrases": phrases, "date": time.strftime("%Y-%m-%d")}
    with open(os.path.join(REPO, "content", "vo", f"{name}-pron.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)


def pron_add(spec, note=None, path=None):
    """«слово=как писать для голоса» → запись в словаре (status ok; то же слово — обновляется). Ключ и сеть не нужны."""
    if "=" not in spec:
        die("формат: --pron-add 'слово=как писать для голоса'")
    w, v = [x.strip() for x in spec.split("=", 1)]
    if not w or not v:
        die("и слово, и написание для голоса должны быть непустыми")
    p = path or PRON_FILE
    J = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"words": []}
    J.setdefault("words", [])
    e = next((x for x in J["words"] if x.get("written") == w), None)
    if e is None:
        e = {"written": w}
        J["words"].append(e)
    e.update({"voice": v, "status": "ok"})
    if note:
        e["note"] = note
    with open(p, "w", encoding="utf-8") as f:
        json.dump(J, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"словарь: «{w}» → «{v}» ({os.path.relpath(p, REPO)})")


def strip_tags(s):
    """текст без аудио-тегов — для сверки слов, словаря и записей (голос их не произносит)."""
    return re.sub(r"\s{2,}", " ", TAG_RE.sub(" ", s)).strip()


def tag_check(text, model):
    """-> [ошибки]: тег не из AUDIO_TAGS (прочитается вслух) или модель без тегов."""
    tags = TAG_RE.findall(text)
    err = [f"тег [{t}] не из списка AUDIO_TAGS — голос прочитает его вслух" for t in tags if t not in AUDIO_TAGS]
    if [t for t in tags if t != "pause"] and model not in TAG_MODELS:
        err.append(f"модель {model} не понимает аудио-теги (нужна одна из {', '.join(TAG_MODELS)})")
    if re.search(r"\[[^\]]*$|^[^\[]*\]", text):
        err.append("скобка тега не закрыта — тег прочитается вслух")
    return err


def load_text(name, scene):
    """-> (phrases, откуда)"""
    txt = os.path.join(REPO, "content", "vo", f"{name}.txt")
    if os.path.exists(txt):
        with open(txt, encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
        one = [l for l in lines if "[pause]" in l]
        if one:
            phrases = [p.strip() for p in one[-1].split("[pause]") if p.strip()]
            return phrases, f"content/vo/{name}.txt (строка с [pause])"
    if scene:
        return phrase_text_from_scene(scene), f"content/scenes/{name}.json (story.steps)"
    die(f"нет текста: ни строки с [pause] в content/vo/{name}.txt, ни сценария content/scenes/{name}.json")


# ---------- API ----------

def api(method, path, key, body=None):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"ElevenLabs HTTP {e.code}: {detail}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"нет связи с ElevenLabs: {e.reason}")


def api_multipart(path, key, fields, file_field, file_path):
    """POST multipart/form-data (для speech-to-text): fields — {имя: значение}, файл — одним полем."""
    import uuid
    b = "----chka" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    with open(file_path, "rb") as f:
        data = f.read()
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{os.path.basename(file_path)}"\r\n'
                 f'Content-Type: application/octet-stream\r\n\r\n'.encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request(API + path, method="POST", data=b"".join(parts),
                                 headers={"xi-api-key": key, "Content-Type": f"multipart/form-data; boundary={b}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"ElevenLabs HTTP {e.code}: {detail}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"нет связи с ElevenLabs: {e.reason}")


# ---------- уши: что на самом деле звучит (26.11, r6: девиз прозвучал дважды) ----------
STT_MODELS = ("scribe_v2", "scribe_v1")


def transcribe(audio, key=None):
    """Распознать звук (mp3/wav/mp4) ElevenLabs speech-to-text, армянский, слова с временем.
    -> {"text", "words": [{"w", "start", "end"}], "model"}. Ключ — только из файла, не печатается."""
    key = key or read_key()
    if not key:
        no_key()
    src = audio
    tmp = None
    if not re.search(r"\.(mp3|wav|m4a)$", audio, re.I):      # mp4 → wav 16 кГц моно (меньше и без видео)
        tmp = os.path.join("/tmp", f"chka-stt-{os.getpid()}.wav")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", audio, "-vn", "-ac", "1", "-ar", "16000", tmp], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("ffmpeg: звук из ролика не извлечён: " + r.stderr[-300:])
        src = tmp
    last = None
    try:
        for model in STT_MODELS:
            try:
                raw = api_multipart("/v1/speech-to-text", key, {"model_id": model, "language_code": "hye", "timestamps_granularity": "word",
                                                                "tag_audio_events": "false", "diarize": "false"}, "file", src)
                J = json.loads(raw)
                words = [{"w": w["text"], "start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3)}
                         for w in J.get("words", []) if w.get("type", "word") == "word" and str(w.get("text", "")).strip()]
                return {"text": J.get("text", ""), "words": words, "model": model, "language": J.get("language_code")}
            except RuntimeError as e:
                last = e
                if "HTTP 4" in str(e) and ("model" in str(e).lower() or "422" in str(e) or "400" in str(e)):
                    continue
                raise
        raise last
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)


_HY_PUNCT = re.compile(r"[\*«»\"“”՝,։.!?՞՛:;()\[\]\-–—…]")


def norm_hy(s):
    return re.sub(r"\s+", " ", _HY_PUNCT.sub(" ", str(s).lower().replace("և", "եւ"))).strip()


def _sim(a, b):
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio()


HEARD_MIN = 0.62      # фраза «прозвучала», если кусок распознанного текста похож на неё не меньше (числа словами/цифрами, огрехи распознавания)
HEARD_EXTRA = 2       # подряд нераспознанных как фраза слов больше этого — лишняя речь (второй дубль, голос в музыке)


def heard_check(tr, phrases):
    """Каждая фраза сценария звучит ровно один раз, лишней речи нет.
    phrases — [{"text": как произносится (vo_say), "alt": как пишется (vo)}]. -> (ошибки, таблица)."""
    W = [norm_hy(w["w"]) for w in tr["words"]]
    W = [w for w in W if w]
    times = [w for w in tr["words"] if norm_hy(w["w"])]
    used = [False] * len(W)
    rows, err = [], []
    cands = []
    for k, p in enumerate(phrases):
        forms = [norm_hy(x) for x in (p.get("text"), p.get("alt")) if x]
        n = max(len(f.split()) for f in forms)
        best = []
        for L in range(max(1, n - 3), n + 4):
            for i in range(0, max(0, len(W) - L) + 1):
                seg = " ".join(W[i:i + L])
                s = max(_sim(seg, f) for f in forms)
                best.append((s, i, L))
        best.sort(reverse=True)
        cands.append(best)
    # жадно: самые уверенные совпадения первыми, без наложения
    hits = {k: [] for k in range(len(phrases))}
    allc = sorted(((s, k, i, L) for k, b in enumerate(cands) for s, i, L in b if s >= HEARD_MIN), reverse=True)
    for s, k, i, L in allc:
        if any(used[i:i + L]):
            continue
        # второе попадание той же фразы засчитываем только если оно тоже уверенное
        hits[k].append((s, i, L))
        for j in range(i, i + L):
            used[j] = True
    for k, p in enumerate(phrases):
        h = sorted(hits[k], key=lambda x: x[1])
        at = [round(times[i]["start"], 2) for _, i, _ in h]
        rows.append({"phrase": k + 1, "text": p.get("alt") or p.get("text"), "count": len(h), "at": at, "sim": [round(s, 2) for s, _, _ in h]})
        if not h:
            sc = cands[k][0][0] if cands[k] else 0
            err.append(f"фраза {k + 1} «{p.get('alt') or p.get('text')}» не слышна в звуке (лучшее совпадение {sc:.2f} < {HEARD_MIN})")
        elif len(h) > 1:
            err.append(f"фраза {k + 1} «{p.get('alt') or p.get('text')}» звучит {len(h)} раза: на " + ", ".join(f"{x:.2f}" for x in at) + " с")
    extra, groups, cur = [], [], []
    for j in range(len(W)):
        if not used[j]:
            cur.append(j)
        elif cur:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    for g in groups:
        if len(g) > HEARD_EXTRA:
            extra.append({"at": times[g[0]]["start"], "text": " ".join(times[x]["w"] for x in g)})
    for x in extra:
        err.append(f"лишняя речь на {x['at']:.2f} с: «{x['text']}» — её нет в сценарии (второй дубль, хвост файла, голос в музыке)")
    return err, {"phrases": rows, "extra": extra}


def scene_phrases(scene):
    """Фразы голоса сценария: как произносятся (vo_say) и как пишутся (vo)."""
    out = []
    for grp in vsteps_of(scene["story"]["steps"]):
        st = [scene["story"]["steps"][i] for i in grp]
        out.append({"text": " ".join(s.get("vo_say") or s["vo"] for s in st), "alt": " ".join(s["vo"] for s in st)})
    return out


def find_voice_id(key):
    data = json.loads(api("GET", "/v1/voices", key))
    for v in data.get("voices", []):
        if v.get("name", "").lower() == VOICE_NAME.lower():
            return v["voice_id"]
    raise RuntimeError(f"голос «{VOICE_NAME}» не найден в GET /v1/voices")


def tts_body(text, model, settings):
    body = {"text": text, "model_id": model}
    if os.environ.get("VO_LANG"):
        body["language_code"] = os.environ["VO_LANG"]
    if settings:
        body["voice_settings"] = settings
    return body


def synth(text, key, voice=None, model=None, settings=None):
    voice, model = voice or VOICE_ID, model or MODEL
    body = tts_body(text, model, settings if settings is not None else SETTINGS)
    vid = voice
    for attempt in (1, 2):
        try:
            return api("POST", f"/v1/text-to-speech/{vid}?output_format={FORMAT}", key, body)
        except RuntimeError as e:
            if attempt == 1 and voice == VOICE_ID and ("404" in str(e) or "voice_not_found" in str(e)):
                print(f"voice_id {vid} не принят — ищу «{VOICE_NAME}» по имени (GET /v1/voices)")
                vid = find_voice_id(key)
                continue
            raise


def list_models(key):
    for m in json.loads(api("GET", "/v1/models", key)):
        langs = [l.get("language_id") for l in m.get("languages", [])]
        print(f'{m["model_id"]:32} {m.get("name", "")!s:28} hy: {"ДА" if "hy" in langs else "нет"} · языков {len(langs)} · TTS: {m.get("can_do_text_to_speech")}')


def find_voices(key, lang):
    q = urllib.parse.urlencode({"language": lang, "page_size": 30, "sort": "usage_character_count_1y"})
    data = json.loads(api("GET", f"/v1/shared-voices?{q}", key))
    vs = data.get("voices", [])
    if not vs:
        print(f"в общей библиотеке голосов с языком «{lang}» нет")
    for v in vs:
        print(f'{v.get("name")} · {v.get("gender")} · {v.get("age")} · акцент {v.get("accent")} · {v.get("voice_id")} · '
              f'использование 1г {v.get("usage_character_count_1y")} · пример {v.get("preview_url")}')


# ---------- тишина ----------

def squeeze(mp3, max_gap=None):
    """Режет тишину длиннее max_gap до max_gap (внутри) и срезает хвост/голову до 0,05 с; перекодирует mp3."""
    g = MAX_GAP if max_gap is None else max_gap
    tmp = mp3 + ".tmp.mp3"
    D = audio_dur(mp3)
    err = ffrun(["-i", mp3, "-af", f"silencedetect=noise=-40dB:d={g + 0.02}"])
    st = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    cuts = []                                   # что вырезаем: (от, до)
    for k, a0 in enumerate(st):
        b0 = en[k] if k < len(en) else D
        keep = 0.05 if (a0 < 0.05 or b0 > D - 0.05) else g     # голова и хвост — 0,05 с, внутри — g
        if b0 - a0 > keep + 0.01:
            cuts.append((round(a0 + keep, 3), round(b0, 3)))
    segs, pos = [], 0.0
    for a0, b0 in cuts:
        segs.append((pos, a0))
        pos = b0
    segs.append((pos, D))
    segs = [s for s in segs if s[1] - s[0] > 0.01]
    fc = "".join(f"[0:a]atrim={a0}:{b0},asetpts=PTS-STARTPTS[s{i}];" for i, (a0, b0) in enumerate(segs))
    fc += "".join(f"[s{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1[o]"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", mp3, "-filter_complex", fc, "-map", "[o]",
                        "-c:a", "libmp3lame", "-b:a", "128k", tmp], capture_output=True, text=True)
    if r.returncode or not os.path.exists(tmp):
        die("ffmpeg: не удалось подрезать тишину: " + r.stderr[-300:])
    os.replace(tmp, mp3)


def longest_silence(mp3, noise=-40):
    err = ffrun(["-i", mp3, "-af", f"silencedetect=noise={noise}dB:d=0.05"])
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    D = audio_dur(mp3)
    inner = [(en[k] if k < len(en) else D) - max(a, 0) for k, a in enumerate(st) if a > 0.05 and (en[k] if k < len(en) else D) < D - 0.05]
    return max(inner) if inner else 0.0


def slug(s):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)


# ---------- замер фраз ----------

def ffrun(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-f", "null", "-"], capture_output=True, text=True).stderr


def audio_dur(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
    return float(r.stdout.strip())


def measure(mp3, n, noise=-35):
    """Длины n фраз в файле: режем по n−1 самым длинным внутренним паузам (как build.mjs)."""
    D = audio_dur(mp3)
    err = ffrun(["-i", mp3, "-af", f"silencedetect=noise={noise}dB:d=0.18"])
    st = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    sil = [(a, en[k] if k < len(en) else D) for k, a in enumerate(st)]
    head = next((b for a, b in sil if a < 0.05), 0.0)
    tail = next((a for a, b in sil if b > D - 0.05), D)
    inner = sorted([s for s in sil if s[0] >= 0.05 and s[1] <= D - 0.05], key=lambda s: s[0] - s[1])
    if len(inner) < n - 1:
        return None
    cut = sorted(inner[: n - 1])
    return [round((cut[k][0] if k < len(cut) else tail) - (cut[k - 1][1] if k else head), 3) for k in range(n)]


def phrases_from_words(wj):
    """Фразы по словам ElevenLabs (words.json): конец фразы там, где слово кончается на ։ . ! ? …"""
    W = json.load(open(wj, encoding="utf-8")).get("words") or []
    ph, cur = [], []
    for w in W:
        cur.append(w)
        if re.search(r"[։.!?…]$", w["w"]):
            ph.append(cur)
            cur = []
    if cur:
        ph.append(cur)
    return ph


def measure_words(wj, n):
    """Длины n фраз по границам из words.json (конец последнего слова − начало первого). Нет файла или фраз не n — None."""
    if not os.path.exists(wj):
        return None
    ph = phrases_from_words(wj)
    if len(ph) != n:
        return None
    return [round(p[-1]["end"] - p[0]["start"], 3) for p in ph]


# ---------- подгонка шагов ----------

def step_dur(scene, i):
    """Длина шага i: свой "dur", иначе — до начала следующего шага (последний — до конца ролика)."""
    steps = scene["story"]["steps"]
    if steps[i].get("dur") is not None:
        return steps[i]["dur"]
    end = steps[i + 1]["at"] if i + 1 < len(steps) else scene.get("dur", steps[i]["at"])
    return round(end - steps[i]["at"], 3)


def shift_after(scene, T, d, skip_steps):
    """Всё, что начинается около/после T, едет на d; то, что накрывает T, — растягивается на d."""
    for c in scene.get("cards", []):
        at, dur = c.get("at", 0), c.get("dur", 0)
        if at >= T - SHIFT_CARD_BACK:
            c["at"] = round(at + d, 3)
        elif at + dur >= T - 0.01:
            c["dur"] = round(dur + d, 3)
    for it in scene.get("items", []):
        if "at" not in it:
            continue
        at, dur = it["at"], it.get("dur", 0) or 0
        if at >= T - SHIFT_ITEM_BACK:
            it["at"] = round(at + d, 3)
        elif dur and at + dur >= T - 0.12:
            it["dur"] = round(dur + d, 3)
    for s in scene["story"]["steps"]:
        if id(s) not in skip_steps and s["at"] >= T - 0.011:
            s["at"] = round(s["at"] + d, 3)
    scene["dur"] = round(scene.get("dur", T) + d, 3)


def split_words(text, parts=2):
    w = text.split()
    if len(w) < 2:
        return [text, text]
    h = math.ceil(len(w) / 2)
    a, b = " ".join(w[:h]), " ".join(w[h:])
    if a.count("*") % 2:       # не рвать *выделение*
        a += "*"
        b = "*" + b
    return [a, b]


def split_step(steps, i, total):
    s = steps[i]
    a = round(total / 2, 2)
    s2 = json.loads(json.dumps(s))
    for key in ("vo", "vo_say", "vo_ru", "caption", "caption_ru"):
        if key in s:
            s[key], s2[key] = split_words(s[key])
    s["dur"] = a
    s2["id"] = f'{s["id"]}2'
    s2["at"] = round(s["at"] + a, 3)
    s2["dur"] = round(total - a, 3)
    s2["vo_cont"] = True
    s2["thought"] = f'{s.get("thought", "")} (продолжение, та же картинка)'
    s2.pop("inner", None)
    steps.insert(i + 1, s2)


def fit(scene, lens, lead):
    steps = scene["story"]["steps"]
    for i, st_ in enumerate(steps):     # шаги без "dur" (длина — до следующего) получают её явно, иначе не на чем считать сдвиги
        if st_.get("dur") is None:
            st_["dur"] = step_dur(scene, i)
    log = []
    groups = vsteps_of(steps)
    k = 0
    while k < len(groups):
        grp = vsteps_of(steps)[k]
        first, last = steps[grp[0]], steps[grp[-1]]
        gdur = last["at"] + last["dur"] - first["at"]
        ld = first.get("vo_lead", lead)
        room = gdur - ld - 0.1
        need = lens[k] - room
        if need > 1e-6:
            d = round(STEP * math.ceil(need / STEP - 1e-9), 3)
            T = round(last["at"] + last["dur"], 3)
            new = round(last["dur"] + d, 3)
            cap = MAX_STEP_INNER if last.get("inner") else MAX_STEP
            if new <= cap + 1e-6:
                last["dur"] = new
                shift_after(scene, T, d, {id(last)})
                log.append(f'шаг «{last["id"]}»: фраза {lens[k]:.2f} с > места {room:.2f} с → шаг {new - d:.2f} → {new:.2f} с (+{d:.1f})')
            else:
                if len(steps) + 1 > MAX_STEPS:
                    die(f'шаг «{last["id"]}»: нужно {new:.2f} с (> {cap:g}), делить нельзя — шагов уже {len(steps)} (максимум {MAX_STEPS}). Сценарий не тронут.')
                idx = steps.index(last)
                shift_after(scene, T, d, {id(last)})
                split_step(steps, idx, new)
                log.append(f'шаг «{last["id"]}»: фраза {lens[k]:.2f} с > места {room:.2f} с, шаг упёрся в {cap:g} с → поделён на «{last["id"]}» и «{last["id"]}2» по {new / 2:.2f} с, картинка та же, vo_cont')
        k += 1
    return log


def synth_ts(text, key, voice=None, model=None, settings=None):
    """TTS со словами: /with-timestamps → (mp3, alignment). Не вышло со словами — обычный TTS, alignment None."""
    import base64
    voice, model = voice or VOICE_ID, model or MODEL
    body = tts_body(text, model, settings if settings is not None else SETTINGS)
    try:
        J = json.loads(api("POST", f"/v1/text-to-speech/{voice}/with-timestamps?output_format={FORMAT}", key, body))
        return base64.b64decode(J["audio_base64"]), J.get("alignment") or J.get("normalized_alignment")
    except (RuntimeError, KeyError, ValueError) as e:
        print(f"слова с секундами не получены ({str(e).replace(key, '***')[:160]}) — обычный TTS", file=sys.stderr)
        return synth(text, key, voice, model, settings), None


def align_words(al):
    """alignment (символы) → [{w, start, end}] — секунды файла."""
    out, cur, a, b, depth = [], "", None, None, 0
    for c, st, en in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        # M2: аудио-теги «[thoughtful]» в alignment — не слова: пропускаются целиком
        if c == "[":
            depth += 1
            continue
        if c == "]":
            depth = max(0, depth - 1)
            continue
        if depth:
            continue
        if c.isspace():
            if cur:
                out.append({"w": cur, "start": round(a, 3), "end": round(b, 3)})
            cur, a = "", None
        else:
            a = st if a is None else a
            cur += c
            # конец слова — по последней букве: знак «։» перед тегом-паузой несёт время паузы (M2: 0,7 с тишины на «էին։» —
            # середина слова падала в тишину, проверка дубля считала его «проглоченным»)
            if c.isalnum() or b is None:
                b = en
    if cur:
        out.append({"w": cur, "start": round(a, 3), "end": round(b, 3)})
    return out


def take_check(mp3, words_json=None):
    """Дубль сам по себе: одни и те же слова не звучат дважды, лишней речи нет, робот-пауз нет. -> [ошибки]."""
    vn = os.path.join(REPO, "content", "remotion", "voice_natural.py")
    D = audio_dur(mp3)
    r = subprocess.run([sys.executable, vn, mp3, mp3, "0", "0", words_json or "-", f"{D + 1:.3f}"], capture_output=True, text=True)
    try:
        res = json.loads(r.stdout.strip().split("\n")[-1])
    except ValueError:
        return [f"проверка дубля не запустилась: {r.stderr[-300:]}"]
    err = [e for e in res.get("errors", []) if not e.startswith("голос обрезан в конце")]
    if longest_silence(mp3, -35) > LONG_PAUSE:
        err.append(f"пауза внутри {longest_silence(mp3, -35):.2f} с > {LONG_PAUSE} с — робот-пауза")
    return err


def print_phrase_times(scene, mp3):
    """Где звучит каждая фраза (по словам with-timestamps или по паузам) на шкале ролика — планы ставить по этим секундам."""
    at = float((scene.get("vo") or {}).get("at", 0.05))
    wj = mp3.replace(".mp3", "-words.json")
    D = audio_dur(mp3)
    err = ffrun(["-i", mp3, "-af", "silencedetect=noise=-35dB:d=0.05"])
    st = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    head = next((b for a_, b in zip(st, en) if a_ < 0.05), 0.0)
    frm = max(0.0, head - 0.03)
    print(f"голос: {os.path.relpath(mp3, REPO)} {D:.2f} с; в ролике с {at} с, из файла с {frm:.3f} с (шкала ролика = {at} + t − {frm:.3f})")
    if os.path.exists(wj):
        W = json.load(open(wj, encoding="utf-8"))["words"]
        ph, cur = [], []
        for w in W:
            cur.append(w)
            if re.search(r"[։.!?…]$", w["w"]):
                ph.append(cur)
                cur = []
        if cur:
            ph.append(cur)
        T = lambda x: at + x - frm
        for k, p in enumerate(ph):
            nxt = ph[k + 1][0]["start"] if k + 1 < len(ph) else None
            gap = f", пауза до следующей {nxt - p[-1]['end']:.2f} с" if nxt is not None else ""
            print(f"  фраза {k + 1}: {T(p[0]['start']):6.2f}–{T(p[-1]['end']):6.2f} с ({p[-1]['end'] - p[0]['start']:.2f} с{gap}) · " + " ".join(w["w"] for w in p))
            for w in p:
                print(f"      {T(w['start']):6.2f} {w['w']}")
        print(f"  конец речи {T(ph[-1][-1]['end']):.2f} с → ролик не короче {T(ph[-1][-1]['end']) + 0.6:.2f} с (+ экран chka.am)")


def whole_mode(a, scene=None):
    """A16: голос целиком — явно --whole или ролик V2 без явного старого режима (--phrases / --break-test / --reassemble / --times / --fit-only)."""
    if a.whole:
        return True
    if not a.name or a.phrases or a.break_test or a.reassemble or a.times or a.fit_only:
        return False
    import vo_whole as VW
    if scene is None:
        sp = a.scene or os.path.join(REPO, "content", "scenes", f"{a.name}.json")
        if os.path.exists(sp):
            with open(sp, encoding="utf-8") as f:
                scene = json.load(f)
    return VW.is_v2(scene, a.name)


def main():
    ap = argparse.ArgumentParser(description="голос ElevenLabs для ролика")
    ap.add_argument("name", nargs="?")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fit-only", action="store_true")
    ap.add_argument("--no-fit", action="store_true")
    ap.add_argument("--scene")
    ap.add_argument("--voice", help=f"voice_id или профиль голоса целиком george|hamurabi (V2 по умолчанию George; старые ролики — {VOICE_NAME})")
    ap.add_argument("--model", help=f"model_id (по умолчанию {MODEL})")
    ap.add_argument("--stability", type=float, help="voice_settings.stability 0–1 (нет флага — настройки по умолчанию)")
    ap.add_argument("--style", type=float, help="voice_settings.style 0–1")
    ap.add_argument("--speed", type=float, help="voice_settings.speed 0,7–1,2 (только модели без тегов-режиссуры, напр. v3; у v4 скорости нет — теги [slowly])")
    ap.add_argument("--joiner", choices=["tag", "plain"], help="склейка фраз: tag = [pause], plain = одним куском через пробел")
    ap.add_argument("--no-squeeze", action="store_true", help="(26.11: паузы и так не режутся — флаг оставлен для старых команд)")
    ap.add_argument("--takes", type=int, default=3, help="сколько дублей пробовать, пока не будет чистого (по умолчанию 3)")
    ap.add_argument("--times", action="store_true", help="v3: только напечатать, где звучит каждая фраза лежащего mp3 (по ней ставить планы)")
    ap.add_argument("--list-models", action="store_true", help="модели ElevenLabs и язык hy")
    ap.add_argument("--find-voices", metavar="LANG", help="общая библиотека: голоса языка (hy)")
    ap.add_argument("--casting", metavar="ТЕКСТ", help="озвучить ТЕКСТ → content/vo/casting/<голос>-<модель>.mp3")
    ap.add_argument("--voices", help="для --casting: voice_id через запятую")
    ap.add_argument("--models", help="для --casting: model_id через запятую")
    ap.add_argument("--transcribe", metavar="ЗВУК", help="распознать звук (mp3/wav/mp4): слова с секундами")
    ap.add_argument("--heard", metavar="ЗВУК", help="каждая фраза сценария <имя> звучит в ЗВУКЕ ровно один раз (код 3 — нет)")
    ap.add_argument("--pron-add", metavar="СЛОВО=КАК", help="внести слово в словарь произношения (content/remotion/assets/pronunciation.json); без ключа и сети")
    ap.add_argument("--pron-note", help="для --pron-add: что было не так (какую ошибку слышали)")
    ap.add_argument("--out", help="для --transcribe/--heard: куда записать JSON")
    ap.add_argument("--whole", action="store_true", help="A16: голос одним куском (George v3, запасной --voice hamurabi) — для роликов V2 и так по умолчанию")
    ap.add_argument("--phrases", action="store_true", help="M2 (не по умолчанию): голос по фразам (строки «фраза || пауза || интонация» в content/vo/<имя>.txt) — tools/vo_phrases.py")
    ap.add_argument("--reassemble", metavar="ПАПКА", help="M5: с --phrases — склеить заново из чистых дублей content/vo/_parts/<имя>-<время> (поменялись паузы / убрана фраза), без API")
    ap.add_argument("--break-test", metavar="OUT.mp3", help="M2: те же фразы одним куском с <break time> (модель с SSML, --model) — для сравнения «до/после»")
    ap.add_argument("--narrator", action="store_true", help="16.12: голос целиком «живой рассказчик» — stability 0,30 (0,25–0,40), speed 1,08, теги эмоций v3 по интонации фраз (vo_whole.NARRATOR); не по умолчанию")
    ap.add_argument("--as", dest="as_name", metavar="ИМЯ2", help="голос целиком: записать под другим именем content/vo/<ИМЯ2>.mp3 (проба, голос ролика не трогается)")
    ap.add_argument("--retake", metavar="ДУБЛЬ.mp3", help="голос целиком без API: готовый дубль content/vo/_whole/<…>/takeN.mp3 (+ takeN-words.json) "
                    "→ content/vo/<имя>.mp3 по текущей разметке .txt (поменялась только разбивка на фразы); те же проверки чистоты")
    ap.add_argument("--lang",help="language_code для TTS (hy), только флаг: ставит VO_LANG")
    ap.add_argument("--cast", nargs="?", const="", metavar="CASTING.json",
                    help="19.12: кастинг голоса из файла (по умолчанию content/vo/casting/casting.json) → casting/<метка>/NN.mp3 + key.json; с --dry-run — только план")
    a = ap.parse_args()
    if a.lang:
        os.environ["VO_LANG"] = a.lang

    if a.pron_add:
        pron_add(a.pron_add, a.pron_note)
        return

    if a.cast is not None:
        import vo_whole as VW
        path = a.cast or VW.CASTING_FILE
        if a.dry_run:
            txt, err = VW.casting_dry_run(path)
            print(txt)
            sys.exit(3 if err else 0)
        key = read_key()
        if not key:
            no_key()
        try:
            out, rec = VW.casting_run(key, path)
        except RuntimeError as e:
            die(str(e).replace(key, "***"))
        print(f"кастинг: {os.path.relpath(out, REPO)} — файлов {sum(1 for r in rec if r.get('file'))} из {len(rec)}; ключ номеров — key.json (Нареку не показывать до выбора)")
        return

    if a.transcribe or a.heard:
        try:
            tr = transcribe(a.transcribe or a.heard)
        except RuntimeError as e:
            die(str(e))
        res = {"audio": os.path.relpath(a.transcribe or a.heard, REPO), "stt": tr}
        code = 0
        if a.transcribe:
            for w in tr["words"]:
                print(f'{w["start"]:6.2f}–{w["end"]:6.2f}  {w["w"]}')
        else:
            if not a.name:
                die("--heard: нужно имя ролика (сценарий content/scenes/<имя>.json)")
            sp = a.scene or os.path.join(REPO, "content", "scenes", f"{a.name}.json")
            with open(sp, encoding="utf-8") as f:
                scene = json.load(f)
            err, tab = heard_check(tr, scene_phrases(scene))
            res.update(heard=tab, errors=err, verdict="red" if err else "green")
            for r in tab["phrases"]:
                print(f'фраза {r["phrase"]}: звучит {r["count"]} раз(а) на {", ".join(f"{x:.2f}" for x in r["at"]) or "—"} с · «{r["text"]}»')
            for e in err:
                print("  ✗ " + e, file=sys.stderr)
            print("слух: " + ("красный" if err else "зелёный — каждая фраза ровно один раз, лишней речи нет"))
            code = 3 if err else 0
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(res, f, ensure_ascii=False, indent=1)
        sys.exit(code)

    settings = None
    if a.stability is not None or a.style is not None or a.speed is not None:
        settings = {k: v for k, v in (("stability", a.stability), ("style", a.style)) if v is not None} or {k: SETTINGS[k] for k in ("stability", "style")}
        settings["similarity_boost"] = 0.75
        if a.speed is not None:
            if not 0.7 <= a.speed <= 1.2:
                die("--speed: от 0,7 до 1,2")
            if (a.model or MODEL) not in SPEED_MODELS and not whole_mode(a):
                die(f"--speed: у модели {a.model or MODEL} скорости нет — замедлять тегами [slowly] / [thoughtful] и паузами по смыслу")
            settings["speed"] = a.speed
    tag = TAG_PAUSE if not a.joiner else a.joiner == "tag"

    if a.list_models or a.find_voices or a.casting:
        key = read_key()
        if not key:
            no_key()
        try:
            if a.list_models:
                list_models(key)
            if a.find_voices:
                find_voices(key, a.find_voices)
            if a.casting:
                outdir = os.path.join(REPO, "content", "vo", "casting")
                os.makedirs(outdir, exist_ok=True)
                text = a.casting if not tag else " [pause] ".join(s.strip() for s in re.split(r"(?<=[։.!?])\s+", a.casting) if s.strip())
                for vid in (a.voices or VOICE_ID).split(","):
                    for model in (a.models or MODEL).split(","):
                        suffix = "".join(f"-{'stab' if k == 'stability' else 'style'}{v:g}" for k, v in (settings or {}).items() if k != "similarity_boost") + ("-pause" if tag else "")
                        f = os.path.join(outdir, f"{slug(KNOWN_VOICES.get(vid.strip(), vid.strip()))}-{slug(model.strip())}{suffix}.mp3")
                        audio = synth(text, key, vid.strip(), model.strip(), settings)
                        with open(f, "wb") as fh:
                            fh.write(audio)
                        raw = audio_dur(f)
                        if not a.no_squeeze:
                            squeeze(f)
                        print(f"{os.path.relpath(f, REPO)}: {raw:.2f} с → {audio_dur(f):.2f} с, самая длинная пауза {longest_silence(f):.2f} с")
        except RuntimeError as e:
            die(str(e).replace(key, "***"))
        return
    if not a.name:
        ap.error("нужно имя ролика (или --list-models / --find-voices / --casting)")

    scene_path = a.scene or os.path.join(REPO, "content", "scenes", f"{a.name}.json")
    scene = None
    if os.path.exists(scene_path):
        with open(scene_path, encoding="utf-8") as f:
            scene = json.load(f)
    mp3 = os.path.join(REPO, "content", "vo", f"{a.name}.mp3")

    import vo_whole as VW
    if whole_mode(a, scene):
        # A16: V2 — голос целиком (George v3 с 16.12, запасной Hamurabi); настройки — профиль голоса (VW.PROFILES), --style не шлём
        if a.style is not None:
            print("голос целиком: style не шлём (решение Нарека 12.12: «слишком активно — роботски»)", file=sys.stderr)
        try:
            ws = VW.whole_settings(a.stability, a.speed, narrator=a.narrator, voice=a.voice)
            if a.dry_run:
                print(VW.dry_run(a.name, scene, a.voice, a.model, ws, narrator=a.narrator))
                return
        except RuntimeError as e:
            die(str(e))
        if a.retake:
            try:
                mp3_, ph_ = VW.retake(a.name, os.path.abspath(a.retake), scene, a.voice, a.model, ws,
                                      log=lambda m: print(m, file=sys.stderr), narrator=a.narrator)
            except RuntimeError as e:
                die(str(e))
            print(f"{os.path.relpath(mp3_, REPO)}: {audio_dur(mp3_):.2f} с, фраз {len(ph_)}, готовый дубль без API; паузы между фразами: "
                  + ", ".join(f"{p_['pause']:g}" for p_ in ph_[:-1]))
            return
        key = read_key()
        if not key:
            no_key()
        try:
            mp3_, ph_ = VW.run(a.name, key, scene, a.voice, a.model, ws, a.takes, log=lambda m: print(m, file=sys.stderr),
                               narrator=a.narrator, out_name=a.as_name)
        except RuntimeError as e:
            die(str(e).replace(key, "***"))
        print(f"{os.path.relpath(mp3_, REPO)}: {audio_dur(mp3_):.2f} с, фраз {len(ph_)}, одним куском; паузы между фразами: "
              + ", ".join(f"{p_['pause']:g}" for p_ in ph_[:-1]))
        return

    if a.phrases or a.break_test:
        import vo_phrases as VP
        phr, perr = VP.load(a.name)
        if perr:
            die("разметка фраз: " + "; ".join(perr))
        model, voice = a.model or MODEL, a.voice or VOICE_ID
        eff = settings if settings is not None else SETTINGS
        try:   # A11 С26: v4 — без style/speed, stability 0,45–0,55 (по умолчанию 0,5); docs/STUDIO.md §5
            eff = VP.studio_settings(eff, model, explicit=a.stability is not None, log=lambda m: print(m, file=sys.stderr))
        except RuntimeError as e:
            die(str(e))
        if a.dry_run:
            print("DRY-RUN — голос по фразам, в API ничего не уходит")
            for k, p_ in enumerate(phr):
                b = VP.body(p_, phr[k - 1] if k else None, phr[k + 1] if k + 1 < len(phr) else None, model, eff)
                print(f"{k + 1}. [{p_['tone']}] пауза после {p_['pause']} с · тело: {json.dumps(b, ensure_ascii=False)}")
            return
        if a.reassemble:   # без ключа и без API: только склейка готовых дублей
            try:
                mp3_, ph_ = VP.reassemble(a.name, a.reassemble, model, log=lambda m: print(m, file=sys.stderr))
            except RuntimeError as e:
                die(str(e))
            print(f"{os.path.relpath(mp3_, REPO)}: {audio_dur(mp3_):.2f} с, фраз {len(ph_)} (из дублей {a.reassemble}), паузы: " + ", ".join(f"{p_['pause']:g}" for p_ in ph_))
            return
        key = read_key()
        if not key:
            no_key()
        try:
            if a.break_test:
                print(VP.one_shot_break(a.name, key, model, voice, eff, a.break_test))
            else:
                mp3_, ph_ = VP.run(a.name, key, model, voice, eff, a.takes, log=lambda m: print(m, file=sys.stderr))
                print(f"{os.path.relpath(mp3_, REPO)}: {audio_dur(mp3_):.2f} с, фраз {len(ph_)}, паузы — свои: " + ", ".join(f"{p_['pause']:g}" for p_ in ph_))
        except RuntimeError as e:
            die(str(e).replace(key, "***"))
        return

    if a.times:
        # --times только читает лежащий mp3 и words.json: ни ключ, ни API, ни запись файлов (26.11: раньше уходил в синтез и жёг дубли)
        if not os.path.exists(mp3):
            die(f"нет {os.path.relpath(mp3, REPO)} — --times читает готовый голос, синтезировать не умеет")
        print_phrase_times(scene or {}, mp3)
        return

    if not a.fit_only:
        phrases, src = load_text(a.name, scene)
        phrases, notes = voice_rules(phrases)
        phrases, pn = pron_rules(phrases)
        notes += pn + pron_lint(phrases)
        for n_ in dict.fromkeys(notes):
            print(n_, file=sys.stderr)
        text = (" [pause] " if tag else " ").join(phrases)
        voice, model = a.voice or VOICE_ID, a.model or MODEL
        te = tag_check(text, model)
        if te:
            die("теги: " + "; ".join(te))
        if TAG_RE.search(text):
            print(f"аудио-теги: {', '.join(dict.fromkeys('[' + t + ']' for t in TAG_RE.findall(text)))} (модель {model} — не произносятся)", file=sys.stderr)
        eff = settings if settings is not None else SETTINGS
        # сцена V2 (shots, без story) — шагов нет, сверять нечего (r26 v2, 10.12: падало KeyError 'story')
        if scene and scene.get("story") and len(phrases) != len(vsteps_of(scene["story"]["steps"])):
            print(f"предупреждение: фраз {len(phrases)}, голосовых шагов в сценарии {len(vsteps_of(scene['story']['steps']))}", file=sys.stderr)
        if a.dry_run:
            print("DRY-RUN — в API ничего не уходит")
            print(f"текст из: {src}")
            print(f"POST {API}/v1/text-to-speech/{voice}/with-timestamps?output_format={FORMAT}")
            print(f"голос: {KNOWN_VOICES.get(voice, '?')} ({voice}) · модель: {model} · символов: {len(text)} · фраз: {len(phrases)} · склейка: {'[pause]' if tag else 'одним куском'} · паузы и скорость — как у генератора (speed 1.0, не режутся)")
            print("заголовки: xi-api-key: <из _private/elevenlabs.key, не показываю>, Content-Type: application/json")
            print("тело:", json.dumps(tts_body(text, model, eff), ensure_ascii=False))
            print(f"файл: {os.path.relpath(mp3, REPO)} (старый уйдёт в {a.name}.prev-<метка>.mp3)")
            print("ключ:", "файл есть" if os.path.exists(KEY_FILE) else "файла нет (без него настоящий запуск выйдет с кодом 2)")
            return
        key = read_key()
        if not key:
            no_key()
        # 26.11: голос — как записан (паузы не режутся, скорость 1,0); дубль проверяется на повторы и лишнюю речь,
        # плохой уходит в <имя>.bad-<метка>.mp3 и делается новый (до --takes раз)
        good = False
        for take in range(1, a.takes + 1):
            try:
                audio, align = synth_ts(text, key, voice, model, settings)
            except RuntimeError as e:
                die(str(e).replace(key, "***"))
            if len(audio) < 1000:
                die("ответ ElevenLabs слишком короткий — файл не записан")
            if os.path.exists(mp3):
                os.rename(mp3, os.path.join(os.path.dirname(mp3), f"{a.name}.prev-{time.strftime('%Y%m%d-%H%M%S')}.mp3"))
            with open(mp3, "wb") as f:
                f.write(audio)
            wj = os.path.join(REPO, "content", "vo", f"{a.name}-words.json")
            if align and os.path.exists(wj):   # M2: старые слова не перезаписываются без копии (words.json v2 Арами потерян 11.12)
                os.rename(wj, wj.replace("-words.json", f"-words.prev-{time.strftime('%Y%m%d-%H%M%S')}.json"))
            if align:
                with open(wj, "w", encoding="utf-8") as f:
                    json.dump({"alignment": align, "words": align_words(align), "source": "ElevenLabs with-timestamps", "file": os.path.basename(mp3)}, f, ensure_ascii=False)
            elif os.path.exists(wj):
                os.rename(wj, wj.replace("-words.json", f"-words.prev-{time.strftime('%Y%m%d-%H%M%S')}.json"))
            print(f"дубль {take}: {os.path.relpath(mp3, REPO)} ({len(audio) // 1024} КБ, {audio_dur(mp3):.1f} с, самая длинная пауза {longest_silence(mp3):.2f} с — паузы не тронуты)")
            bad = take_check(mp3, wj if align else None)
            if not bad:
                good = True
                write_pron_record(a.name, phrases)
                print(f"дубль {take}: зелёный — повторов и лишней речи нет")
                break
            for b in bad:
                print(f"  ✗ дубль {take}: {b}", file=sys.stderr)
            badf = os.path.join(os.path.dirname(mp3), f"{a.name}.bad-{time.strftime('%Y%m%d-%H%M%S')}.mp3")
            os.rename(mp3, badf)
            print(f"дубль {take} отложен в {os.path.relpath(badf, REPO)}", file=sys.stderr)
        if not good:
            die(f"за {a.takes} дубля(ей) чистого голоса нет — повторить запуск или сократить текст; плохие дубли — content/vo/{a.name}.bad-*.mp3")
        if scene and scene.get("plans"):
            print_phrase_times(scene, mp3)
            return

    if a.no_fit:
        return
    if not scene:
        print(f"сценария {os.path.relpath(scene_path, REPO)} нет — подгонка пропущена")
        return
    if not os.path.exists(mp3):
        die(f"нет {os.path.relpath(mp3, REPO)} — подгонять не под что")
    n = len(vsteps_of(scene["story"]["steps"]))
    lens = measure_words(mp3.replace(".mp3", "-words.json"), n)     # границы фраз — из words.json; нет их — по паузам mp3
    if lens:
        print(f"длины фраз: по {a.name}-words.json")
    else:
        lens = measure(mp3, n)
    if not lens:
        die(f"в {os.path.relpath(mp3, REPO)} пауз меньше, чем нужно для {n} фраз — подгонка невозможна (нужна пауза ≥ 0,5 с между фразами)")
    lead = (scene.get("vo") or {}).get("lead", 0.25)
    log = fit(scene, lens, lead)
    if not log:
        print("все фразы влезают в свои шаги — сценарий не менялся")
        return
    with open(scene_path, "w", encoding="utf-8") as f:
        json.dump(scene, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("\n".join(log))
    print(f"сценарий обновлён: {os.path.relpath(scene_path, REPO)}, длина ролика {scene['dur']} с. Дальше: пересобрать ролик и посмотреть (python3 tools/build_video.py content/scenes/{a.name}.json)")


if __name__ == "__main__":
    main()
