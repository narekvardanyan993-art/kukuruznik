#!/usr/bin/env python3
"""Голос для роликов через ElevenLabs (Roger, eleven_v3).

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
VOICE_NAME = "Roger"
# Roger — премейд-голос из официальной документации ElevenLabs (раздел Default voices / quickstart).
VOICE_ID = "CwhRBWXzGAHq8TQ4Fs17"
MODEL = "eleven_v3"
FORMAT = "mp3_44100_128"
STEP = 0.3            # на сколько удлиняем шаг
MAX_STEP, MAX_STEP_INNER, MAX_STEPS = 4.0, 6.0, 8   # как STORY в content/remotion/zone.mjs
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


def find_voice_id(key):
    data = json.loads(api("GET", "/v1/voices", key))
    for v in data.get("voices", []):
        if v.get("name", "").lower() == VOICE_NAME.lower():
            return v["voice_id"]
    raise RuntimeError(f"голос «{VOICE_NAME}» не найден в GET /v1/voices")


def synth(text, key):
    body = {"text": text, "model_id": MODEL}
    vid = VOICE_ID
    for attempt in (1, 2):
        try:
            return api("POST", f"/v1/text-to-speech/{vid}?output_format={FORMAT}", key, body)
        except RuntimeError as e:
            if attempt == 1 and ("404" in str(e) or "voice_not_found" in str(e)):
                print(f"voice_id {vid} не принят — ищу «{VOICE_NAME}» по имени (GET /v1/voices)")
                vid = find_voice_id(key)
                continue
            raise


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


# ---------- подгонка шагов ----------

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
    scene["dur"] = round(scene["dur"] + d, 3)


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


def main():
    ap = argparse.ArgumentParser(description="голос ElevenLabs для ролика")
    ap.add_argument("name")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fit-only", action="store_true")
    ap.add_argument("--no-fit", action="store_true")
    ap.add_argument("--scene")
    a = ap.parse_args()

    scene_path = a.scene or os.path.join(REPO, "content", "scenes", f"{a.name}.json")
    scene = None
    if os.path.exists(scene_path):
        with open(scene_path, encoding="utf-8") as f:
            scene = json.load(f)
    mp3 = os.path.join(REPO, "content", "vo", f"{a.name}.mp3")

    if not a.fit_only:
        phrases, src = load_text(a.name, scene)
        text = " [pause] ".join(phrases)
        if scene and len(phrases) != len(vsteps_of(scene["story"]["steps"])):
            print(f"предупреждение: фраз {len(phrases)}, голосовых шагов в сценарии {len(vsteps_of(scene['story']['steps']))}", file=sys.stderr)
        if a.dry_run:
            print("DRY-RUN — в API ничего не уходит")
            print(f"текст из: {src}")
            print(f"POST {API}/v1/text-to-speech/{VOICE_ID}?output_format={FORMAT}")
            print(f"голос: {VOICE_NAME} ({VOICE_ID}) · модель: {MODEL} · символов: {len(text)} · фраз: {len(phrases)}")
            print("заголовки: xi-api-key: <из _private/elevenlabs.key, не показываю>, Content-Type: application/json")
            print("тело:", json.dumps({"text": text, "model_id": MODEL}, ensure_ascii=False))
            print(f"файл: {os.path.relpath(mp3, REPO)} (старый уйдёт в {a.name}.prev-<метка>.mp3)")
            print("ключ:", "файл есть" if os.path.exists(KEY_FILE) else "файла нет (без него настоящий запуск выйдет с кодом 2)")
            return
        key = read_key()
        if not key:
            no_key()
        try:
            audio = synth(text, key)
        except RuntimeError as e:
            die(str(e).replace(key, "***"))
        if len(audio) < 1000:
            die("ответ ElevenLabs слишком короткий — файл не записан")
        if os.path.exists(mp3):
            os.rename(mp3, os.path.join(os.path.dirname(mp3), f"{a.name}.prev-{time.strftime('%Y%m%d-%H%M%S')}.mp3"))
        with open(mp3, "wb") as f:
            f.write(audio)
        print(f"записано: {os.path.relpath(mp3, REPO)} ({len(audio) // 1024} КБ, {audio_dur(mp3):.1f} с)")

    if a.no_fit:
        return
    if not scene:
        print(f"сценария {os.path.relpath(scene_path, REPO)} нет — подгонка пропущена")
        return
    if not os.path.exists(mp3):
        die(f"нет {os.path.relpath(mp3, REPO)} — подгонять не под что")
    n = len(vsteps_of(scene["story"]["steps"]))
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
