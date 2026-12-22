#!/usr/bin/env python3
"""Голос ОДНИМ КУСКОМ (A16, 12.12 — решение Нарека 15:21–15:23): режим по умолчанию для роликов V2.

Почему: склейка фраз (tools/vo_phrases.py, M2) давала «как сонный человек»; генерации целиком интонация связная.
  голос   с 16.12 (Конд v7, выбор Нарека 18:40) — George (ElevenLabs JBFqnCBsd6RMkjVDRZzb, «Warm, Captivating Storyteller»),
          модель eleven_v3, language_code "hy"; настройки stability 0,30 (0,25–0,40) · similarity_boost 0,75 · speed 1,06
          запасной — Hamurabi (ULlyiBIVySRj9BO5Aiue, `--voice hamurabi`): stability 0,45 (0,40–0,55), speed 1,06
  style НЕ шлём («слишком активно — роботски»); speed 1,00–1,10 (Нарек: ~1,05–1,08) — вне диапазона ошибка, порог не ослабляем
  дубли   2–3 (по умолчанию 3): каждый проверяется take_check (повторы, лишняя речь, робот-паузы), чистые — по мелодии
          (утверждение падает, вопрос поднимается — vo_phrases.melody по фразам внутри дубля), выбирается лучший

Текст — те же строки content/vo/<имя>.txt «фраза || пауза || интонация» (разметка vo_phrases), но паузы и интонации
генератору НЕ отдаются: фразы идут одним куском через пробел, мелодию задаёт пунктуация (՞ … — ։). Нет разметки —
обычный текст ролика (vo_eleven.load_text). Правила голоса и словарь произношения — как всегда (vo_eleven.voice_rules /
pron_rules); «Կոնդ» читается как написано (замену Կոնդ→Քոնդ убрали 12.12).

«ЖИВОЙ РАССКАЗЧИК» (16.12, `vo_eleven <имя> --narrator`; разбор Конда v5 Gemini: «голос монотонный, засыпает»). Ответа Агента 1 A20.4
в репозитории нет — настройки по документации ElevenLabs v3: stability ниже (v3: 0 Creative · 0,5 Natural · 1 Robust — ниже = шире
эмоции, но больше разброс; берём 0,30, диапазон 0,25–0,40), speed 1,08, теги эмоций v3 перед фразой по её интонации из разметки
(вопрос → [curious], тепло → [warmly], удивление → [surprised], первая фраза-крючок → [excited]); теги в словах дубля выкидываются.
Режим НЕ по умолчанию (С26 — решение Нарека 12.12: 0,40–0,55): пробы слушает Нарек. `--as <имя2>` — записать дубль под другим
именем (content/vo/<имя2>.mp3), не трогая голос ролика.

Результат: content/vo/<имя>.mp3 и <имя>-words.json {"words", "phrases": [{text, tone, start, end, pause}], "takes", "melody"} —
"phrases" со start/end нужны закону студии (studio_law С25) и сборщику субтитров. Все дубли — content/vo/_whole/<имя>-<время>/ (вне git).
"""
import json
import os
import re
import time

import vo_eleven as V
import vo_phrases as VP

# Kond v7 (выбор Нарека 16.12 18:40, report/voice-trial-1612 «2»): по умолчанию George — Warm, Captivating Storyteller,
# премейд ElevenLabs, eleven_v3, hy, stability 0,30, speed 1,06. Hamurabi (12.12–16.12) — запасной: `--voice hamurabi`.
# У каждого голоса свои умолчания и свой диапазон stability (С26 в docs/STUDIO.md); speed — общий 1,00–1,10.
PROFILES = {
    "george": {"name": "George", "id": "JBFqnCBsd6RMkjVDRZzb",
               "settings": {"stability": 0.30, "similarity_boost": 0.75, "speed": 1.06}, "stab_range": (0.25, 0.40),
               "trim_pauses": True},   # между предложениями держит 1,0–1,4 с тишины (все 3 дубля Конда v7) → trim_long_pauses
    "hamurabi": {"name": "Hamurabi", "id": "ULlyiBIVySRj9BO5Aiue",
                 "settings": {"stability": 0.45, "similarity_boost": 0.75, "speed": 1.06}, "stab_range": (0.40, 0.55)},
    # Голос СТУДИИ (Монтажёр): кастинг 20261219-200815, Нарек выбрал №09 (19.12 20:21) — Roger, eleven_v3, «natural»
    # + подача в скобках перед текстом; запись одним куском. Остальные 11 проб отклонены («фигня»).
    "roger": {"name": "Roger", "id": "CwhRBWXzGAHq8TQ4Fs17",
              "settings": {"stability": 0.50, "similarity_boost": 0.75, "speed": 1.00}, "stab_range": (0.45, 0.55),
              "delivery": "[calm storyteller, warm and quiet, like telling a friend]"},
}
DEFAULT_PROFILE, BACKUP_PROFILE = "george", "hamurabi"   # старые ролики (V1/V2) — как было; новые ролики студии — STUDIO_PROFILE
STUDIO_PROFILE = "roger"
VOICE_NAME = PROFILES[DEFAULT_PROFILE]["name"]
VOICE_ID = PROFILES[DEFAULT_PROFILE]["id"]
MODEL = "eleven_v3"
SETTINGS = PROFILES[DEFAULT_PROFILE]["settings"]
STAB_RANGE = PROFILES[DEFAULT_PROFILE]["stab_range"]
SPEED_RANGE = (1.00, 1.10)
TAKES = 3
NARRATOR = {"stability": 0.30, "similarity_boost": 0.75, "speed": 1.08}
NARR_STAB_RANGE = (0.25, 0.40)
TONE_TAGS = {"вопрос": "curious", "тепло": "warmly", "удивление": "surprised", "поворот": "surprised"}
HOOK_TAG = "excited"
NO_SEND = ("style", "use_speaker_boost")   # «слишком активно — роботски»: стиль не гнём
for _p in PROFILES.values():
    V.KNOWN_VOICES.setdefault(_p["id"], _p["name"])


def resolve_voice(voice):
    """--voice: имя профиля (george / hamurabi / roger, без регистра) → voice_id; voice_id — как есть; None → по умолчанию."""
    if not voice:
        return VOICE_ID
    p = PROFILES.get(str(voice).strip().lower())
    return p["id"] if p else voice


def profile_of(voice):
    """Профиль голоса по voice_id/имени; чужой голос (проба) — умолчания George."""
    vid = resolve_voice(voice)
    for p in PROFILES.values():
        if p["id"] == vid:
            return p
    return PROFILES[DEFAULT_PROFILE]


def whole_settings(stability=None, speed=None, log=print, narrator=False, voice=None):
    """Настройки режима целиком: умолчания голоса (PROFILES) + явные --stability/--speed в своих диапазонах (иначе RuntimeError).
    narrator=True — «живой рассказчик»: свои умолчания NARRATOR и свой диапазон stability NARR_STAB_RANGE."""
    prof = profile_of(voice)
    s = dict(NARRATOR if narrator else prof["settings"])
    lo, hi = NARR_STAB_RANGE if narrator else prof["stab_range"]
    if stability is not None:
        if not lo <= stability <= hi:
            raise RuntimeError(f"stability {stability:g} — для голоса целиком ({prof['name']}{', живой рассказчик' if narrator else ''}) нужно {lo:g}–{hi:g}")
        s["stability"] = stability
    if speed is not None:
        if not SPEED_RANGE[0] <= speed <= SPEED_RANGE[1]:
            raise RuntimeError(f"speed {speed:g} — для голоса целиком нужно {SPEED_RANGE[0]:g}–{SPEED_RANGE[1]:g} (Нарек: ~1,05–1,08)")
        s["speed"] = speed
    for k in NO_SEND:
        s.pop(k, None)
    return s


def studio_voice(path=None):
    """Голос студии по умолчанию: профиль STUDIO_PROFILE, сверенный с casting.json → studio_default (один источник выбора).
    → {name, id, model, settings, delivery}. Расхождение файла и профиля — RuntimeError (выбор Нарека не должен разъехаться)."""
    prof = PROFILES[STUDIO_PROFILE]
    c = {}
    try:
        with open(path or CASTING_FILE, encoding="utf-8") as f:
            c = json.load(f)
    except FileNotFoundError:
        pass
    d = c.get("studio_default") or {}
    if d:
        if resolve_voice(d.get("id")) != prof["id"]:
            raise RuntimeError(f"casting.json studio_default ({d.get('name')}) ≠ профиль студии {prof['name']}")
        for k in ("stability", "similarity_boost", "speed"):
            if k in d and abs(float(d[k]) - prof["settings"][k]) > 1e-9:
                raise RuntimeError(f"casting.json studio_default.{k} = {d[k]} ≠ профиль {prof['settings'][k]}")
        if d.get("delivery") and d["delivery"] != prof["delivery"]:
            raise RuntimeError("casting.json studio_default.delivery ≠ профиль студии")
    return {"name": prof["name"], "id": prof["id"], "model": d.get("model", MODEL), "settings": dict(prof["settings"]),
            "delivery": prof["delivery"], "whole": True}


def studio_text(text):
    """Текст для голоса студии: подача в скобках + текст (одним куском)."""
    return f"{PROFILES[STUDIO_PROFILE]['delivery']} {str(text).strip()}"


def phrases_of(name, scene=None):
    """[{text, tone, pause}] уже после правил голоса и словаря произношения; заметки словаря → (фразы, заметки)."""
    phr, err = VP.load(name)
    if err:
        raise RuntimeError("разметка фраз: " + "; ".join(err))
    if not phr:
        texts, _src = V.load_text(name, scene)
        phr = [{"text": t, "tone": "утверждение", "pause": 0.0} for t in texts]
    texts, notes = V.voice_rules([p["text"] for p in phr])
    if len(texts) != len(phr):
        raise RuntimeError("правила голоса выбросили фразу (адрес chka.am?) — проверь текст")
    texts, pn = V.pron_rules(texts)
    out = [dict(p, text=V.strip_tags(t).strip()) for p, t in zip(phr, texts)]
    return out, list(dict.fromkeys(notes + pn + V.pron_lint(texts)))


def text_of(phr, narrator=False):
    """Одним куском: фразы через пробел, без тегов-пауз (паузы и мелодию даёт пунктуация).
    narrator — перед фразой тег эмоции v3 по её интонации (TONE_TAGS), первая — HOOK_TAG."""
    if not narrator:
        return " ".join(p["text"] for p in phr)
    out = []
    for i, p in enumerate(phr):
        t = TONE_TAGS.get(str(p.get("tone") or "").strip()) or (HOOK_TAG if i == 0 else None)
        out.append(f"[{t}] {p['text']}" if t else p["text"])
    return " ".join(out)


def drop_tag_words(words):
    """Слова дубля без тегов «[curious]» (v3 может вернуть их в разметке времени)."""
    return [w for w in words if not V.TAG_RE.fullmatch(str(w.get("w", "")).strip())]


def body(text, model=MODEL, settings=None):
    b = V.tts_body(text, model, settings if settings is not None else whole_settings())
    b["language_code"] = "hy"
    return b


def _nwords(t):
    return len([w for w in t.split() if w])


def split_phrases(words, phr):
    """Слова дубля [{w, start, end}] → границы фраз по числу слов каждой фразы. Не сошлось число слов — []."""
    out, k = [], 0
    for p in phr:
        n = _nwords(p["text"])
        chunk = words[k:k + n]
        if len(chunk) < n or not chunk:
            return []
        out.append({"text": p["text"], "tone": p.get("tone"), "start": round(float(chunk[0]["start"]), 3), "end": round(float(chunk[-1]["end"]), 3),
                    "words": chunk})
        k += n
    if k != len(words):
        return []
    for a, b in zip(out, out[1:]):
        a["pause"] = round(max(0.0, b["start"] - a["end"]), 3)
    if out:
        out[-1]["pause"] = 0.0
    return out


TRIM_NOISE_DB = -35        # тишина — как у робот-паузы в take_check (longest_silence(mp3, -35))
TRIM_FADE = 0.012          # стык после выреза тишины — короткий наплыв, без щелчка


def pause_target(markup_pause):
    """Сколько тишины оставить между фразами: пауза разметки + 0,15 с воздуха, в пределах 0,45–0,80 с (ниже робот-паузы 0,9)."""
    return round(min(0.80, max(0.45, float(markup_pause or 0) + 0.15)), 3)


def trim_long_pauses(mp3, words, phr, log=print):
    """Конд v7 (George): генератор держит между предложениями 1,0–1,4 с тишины — take_check краснеет «робот-пауза» на всех дублях.
    Причина — в дубле, а не в пороге: тишина МЕЖДУ ФРАЗАМИ длиннее V.LONG_PAUSE − 0,1 укорачивается до pause_target(пауза разметки)
    вырезом из середины тихого участка (речь и вдох по краям не трогаются), слова после выреза сдвигаются. Только укорачивание.
    mp3 перезаписывается (исходник — рядом, -raw.mp3). → (слова, [(где, сколько вырезано)])."""
    import shutil
    import subprocess
    import numpy as np
    spans = split_phrases(words, phr)
    if not spans:
        return words, []
    x = VP.pcm(mp3).astype(np.float64)
    sr, win = VP.SR, int(VP.SR * 0.01)
    n = len(x) // win
    rms = np.sqrt(np.mean(x[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    quiet = 20 * np.log10(rms) < TRIM_NOISE_DB
    # тихие участки по самому звуку (метки слов «прихватывают» тишину после «…» и чисел — по ним искать нельзя)
    lo, hi = int(spans[0]["start"] * 100) + 1, min(n, int(spans[-1]["end"] * 100))
    runs, run0 = [], None
    for k in range(lo, hi + 1):
        q = k < hi and quiet[k]
        if q and run0 is None:
            run0 = k
        if not q and run0 is not None:
            runs.append((run0 / 100, k / 100))
            run0 = None
    cuts = []
    for r0, r1 in runs:
        run = r1 - r0
        if run <= V.LONG_PAUSE - 0.1:
            continue
        mid = (r0 + r1) / 2
        # между фразами (граница фраз дубля внутри участка или рядом) — пауза разметки; внутри фразы — 0,6 с
        j = next((j for j, (a, b) in enumerate(zip(spans, spans[1:])) if r0 - 0.3 <= a["end"] <= r1 + 0.3 or r0 - 0.3 <= b["start"] <= r1 + 0.3), None)
        tgt = pause_target(phr[j].get("pause")) if j is not None else 0.6
        if run <= tgt:
            continue
        cut = run - tgt
        cuts.append((round(mid - cut / 2, 3), round(cut, 3)))
    if not cuts:
        return words, []
    y, prev, f = [], 0, int(TRIM_FADE * sr)
    for at, cut in cuts:
        s, e = int(at * sr), int((at + cut) * sr)
        seg = x[prev:s].copy()
        if y and f:
            seg[:f] *= np.linspace(0, 1, f)
        if f:
            seg[-f:] *= np.linspace(1, 0, f)
        y.append(seg)
        prev = e
    tail = x[prev:].copy()
    if f:
        tail[:f] *= np.linspace(0, 1, f)
    y.append(tail)
    out = np.concatenate(y).astype(np.float32)
    raw = mp3.replace(".mp3", "-raw.mp3")
    shutil.copyfile(mp3, raw)
    ff = os.path.join(V.REPO, "_bin", "ffmpeg")
    subprocess.run([ff, "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-b:a", "128k", mp3],
                   input=out.tobytes(), check=True)
    def shift(t):          # время внутри выреза прижимается к его началу
        return round(t - sum(min(c, max(0.0, t - at)) for at, c in cuts), 3)
    w2 = [dict(w, start=shift(float(w["start"])), end=shift(float(w["end"]))) for w in words]
    log("паузы между фразами укорочены: " + ", ".join(f"{at:.2f} с −{c:.2f}" for at, c in cuts) + f" (исходник {os.path.basename(raw)})")
    return w2, cuts


def read_faults(spans, written):
    """С25 уже на дубле (Конд v7): письменная фраза (её показывает субтитр) ≤ 17 зн/с и 0,8–7 с — по границам фраз дубля.
    Пороги — studio_law.CPS_MAX / SUB_MIN / SUB_MAX (один источник). → [ошибки]."""
    import studio_law as L
    out = []
    if len(written) != len(spans):
        return out
    for i, (t, s) in enumerate(zip(written, spans), 1):
        dur, n = s["end"] - s["start"], len(str(t).strip())
        if dur > 0 and n / dur > L.CPS_MAX:
            out.append(f"С25 фраза {i}: {n / dur:.1f} зн/с > {L.CPS_MAX:g}")
        if dur > 0 and not L.SUB_MIN <= dur <= L.SUB_MAX:
            out.append(f"С25 фраза {i}: {dur:.2f} с вне {L.SUB_MIN:g}–{L.SUB_MAX:g}")
    return out


def written_of(name):
    """Письменный текст фраз (до правил голоса): разметка content/vo/<имя>.txt; нет — []."""
    phr, err = VP.load(name)
    return [] if err or not phr else [V.strip_tags(p["text"]).strip() for p in phr]


def take_melody(mp3, spans):
    """Мелодия каждой фразы внутри дубля (VP.melody по куску звука) → ([мелодии], число ошибок)."""
    x = VP.pcm(mp3)
    mels = []
    for p in spans:
        a, b = max(0.0, p["start"] - 0.05), p["end"] + 0.12
        seg = x[int(a * VP.SR):int(b * VP.SR)]
        ws = [{"w": w["w"], "start": w["start"] - a, "end": w["end"] - a} for w in p["words"]]
        mels.append(VP.melody(seg, p, ws))
    faults = sum(len(m["faults"]) for m in mels) + len(VP.evenness(mels))
    return mels, faults


def pick(cands):
    """cands [{file, faults, …}] чистых дублей → меньше ошибок мелодии; при равенстве — первый."""
    return min(cands, key=lambda c: c["faults"]) if cands else None


def dry_run(name, scene=None, voice=None, model=None, settings=None, narrator=False):
    phr, notes = phrases_of(name, scene)
    voice, model = resolve_voice(voice), model or MODEL
    lines = ["DRY-RUN — голос одним куском (A16), в API ничего не уходит"]
    lines += [f"заметка: {n}" for n in notes]
    lines.append(f"POST {V.API}/v1/text-to-speech/{voice}/with-timestamps?output_format={V.FORMAT}")
    lines.append(f"голос: {V.KNOWN_VOICES.get(voice, '?')} ({voice}) · модель: {model} · фраз: {len(phr)} · дублей до {TAKES}, выбор по мелодии")
    if narrator:
        lines.append("режим: живой рассказчик (stability ниже, теги эмоций v3 по интонации фраз)")
    lines.append("тело: " + json.dumps(body(text_of(phr, narrator), model, settings), ensure_ascii=False))
    lines.append("ключ: " + ("файл есть" if os.path.exists(V.KEY_FILE) else "файла нет (без него настоящий запуск выйдет с кодом 2)"))
    return "\n".join(lines)


def run(name, key, scene=None, voice=None, model=None, settings=None, takes=TAKES, log=print, narrator=False, out_name=None):
    """Голос целиком → content/vo/<имя>.mp3 и <имя>-words.json (out_name — под другим именем); → (mp3, фразы со start/end)."""
    import base64
    phr, notes = phrases_of(name, scene)
    written = written_of(name)
    for n in notes:
        log(n)
    voice, model = resolve_voice(voice), model or MODEL
    b = body(text_of(phr, narrator), model, settings)
    vo = os.path.join(V.REPO, "content", "vo")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    tdir = os.path.join(vo, "_whole", f"{out_name or name}-{stamp}")
    os.makedirs(tdir, exist_ok=True)
    cands, take = [], 0
    while take < takes:
        try:
            J = json.loads(V.api("POST", f"/v1/text-to-speech/{voice}/with-timestamps?output_format={V.FORMAT}", key, b))
        except RuntimeError as e:
            if "language_code" in b and "language" in str(e):
                log(f"модель {model} не принимает language_code — без него")
                b.pop("language_code")
                continue
            raise
        take += 1
        f = os.path.join(tdir, f"take{take}.mp3")
        with open(f, "wb") as fh:
            fh.write(base64.b64decode(J["audio_base64"]))
        al = J.get("alignment") or J.get("normalized_alignment")
        words = drop_tag_words(V.align_words(al)) if al else []
        if words and profile_of(voice).get("trim_pauses"):
            words, _cuts = trim_long_pauses(f, words, phr, log=lambda m, t=take: log(f"дубль {t}: {m}"))
        wj = f.replace(".mp3", "-words.json")
        with open(wj, "w", encoding="utf-8") as fh:
            json.dump({"words": words}, fh, ensure_ascii=False)
        bad = V.take_check(f, wj if al else None)
        spans = split_phrases(words, phr) if words else []
        if not spans:
            bad.append("слова дубля не делятся на фразы (число слов не сошлось) — мелодию не проверить")
        else:
            bad += read_faults(spans, written)
        if bad:
            log(f"дубль {take}: {V.audio_dur(f):.2f} с — " + "; ".join(bad))
            continue
        mels, faults = take_melody(f, spans)
        log(f"дубль {take}: {V.audio_dur(f):.2f} с — чистый; мелодия: " + ("; ".join(e for m in mels for e in m["faults"]) or "ок"))
        cands.append({"file": f, "words": words, "spans": spans, "mels": mels, "faults": faults, "take": take})
        if len(cands) >= 2 and not faults:
            break                       # два чистых, последний без ошибок мелодии — дальше генерации не тратим
    best = pick(cands)
    if not best:
        raise RuntimeError(f"за {takes} дубля(ей) чистого голоса нет — {os.path.relpath(tdir, V.REPO)}")
    log(f"выбран дубль {best['take']} из {len(cands)} чистых (ошибок мелодии {best['faults']})")
    return finish(out_name or name, best, cands, model, voice, b, tdir, stamp)


def retake(name, take_mp3, scene=None, voice=None, model=None, settings=None, log=print, narrator=False):
    """Без API (17.12, g-market А4): готовый дубль _whole/<…>/takeN.mp3 + takeN-words.json → content/vo/<имя>.mp3 и -words.json по ТЕКУЩЕЙ
    разметке content/vo/<имя>.txt. Для случая, когда поменялась только разбивка на фразы (слова те же — запрос голосу тот же), а новая
    партия дублей грязная. Те же проверки, что у свежего дубля: слова сходятся с текстом, take_check, read_faults, мелодия."""
    phr, notes = phrases_of(name, scene)
    for n in notes:
        log(n)
    wj = take_mp3[:-4] + "-words.json"
    if not (os.path.exists(take_mp3) and os.path.exists(wj)):
        raise RuntimeError(f"нет дубля {take_mp3} или его {os.path.basename(wj)}")
    with open(wj, encoding="utf-8") as fh:
        words = json.load(fh).get("words") or []
    spans = split_phrases(words, phr) if words else []
    if not spans:
        raise RuntimeError("слова дубля не делятся на фразы текущей разметки (число слов не сошлось) — это другой текст, нужен новый голос")
    bad = V.take_check(take_mp3, wj) + read_faults(spans, written_of(name))
    if bad:
        raise RuntimeError(f"дубль {os.path.relpath(take_mp3, V.REPO)} не чистый по текущей разметке: " + "; ".join(bad))
    mels, faults = take_melody(take_mp3, spans)
    log(f"дубль {os.path.relpath(take_mp3, V.REPO)}: {V.audio_dur(take_mp3):.2f} с — чистый по текущей разметке; мелодия: "
        + ("; ".join(e for m in mels for e in m["faults"]) or "ок"))
    m = re.search(r"take(\d+)\.mp3$", take_mp3)
    best = {"file": take_mp3, "words": words, "spans": spans, "mels": mels, "faults": faults, "take": int(m.group(1)) if m else 0}
    voice, model = resolve_voice(voice), model or MODEL
    b = body(text_of(phr, narrator), model, settings)
    return finish(name, best, [best], model, voice, b, os.path.dirname(take_mp3), time.strftime("%Y%m%d-%H%M%S"))


def finish(name, best, cands, model, voice, b, tdir, stamp):
    import shutil
    vo = os.path.join(V.REPO, "content", "vo")
    mp3 = os.path.join(vo, f"{name}.mp3")
    wjson = os.path.join(vo, f"{name}-words.json")
    if os.path.exists(mp3):
        os.rename(mp3, os.path.join(vo, f"{name}.prev-{stamp}.mp3"))
    if os.path.exists(wjson):
        os.rename(wjson, os.path.join(vo, f"{name}-words.prev-{stamp}.json"))
    shutil.copyfile(best["file"], mp3)
    phrases = [{k: v for k, v in p.items() if k != "words"} for p in best["spans"]]
    rec = {"words": best["words"], "phrases": phrases, "source": "ElevenLabs with-timestamps, одним куском (tools/vo_whole.py)",
           "voice": f"{V.KNOWN_VOICES.get(voice, '?')} ({voice})", "model": model,
           "settings": b.get("voice_settings"), "language_code": b.get("language_code"), "file": os.path.basename(mp3),
           "takes": {"dir": os.path.relpath(tdir, V.REPO), "clean": [c["take"] for c in cands], "chosen": best["take"]},
           "melody": {"phrases": best["mels"], "even": VP.evenness(best["mels"])}}
    with open(wjson, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
    V.write_pron_record(name, [p["text"] for p in phrases])
    return mp3, phrases


def is_v2(scene, name):
    """Ролик V2: в сцене планы ("shots"/"plans") или в content/vo/<имя>.txt разметка фраз «||»."""
    if scene and (scene.get("shots") or scene.get("plans")):
        return True
    p = os.path.join(V.REPO, "content", "vo", f"{name}.txt")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return any("||" in l and not l.lstrip().startswith("#") for l in f)
    return False



# ---------- КАСТИНГ ГОЛОСА ИЗ ФАЙЛА (план Монтажёра 19.12, шаг 1) ----------
# content/vo/casting/casting.json: одна фраза-эталон (2 предложения с поворотом, армянский) × 4–6 голосов × 2 настройки eleven_v3
# с описанием подачи в скобках. Голос в этом файле только описан; генерация — `vo_eleven.py --cast` на Маке, где есть ключ.
# Выход: content/vo/casting/<метка>/01.mp3 … NN.mp3 без имён (Нарек выбирает на слух номер) + key.json «номер → голос, настройка».
CASTING_FILE = os.path.join(V.REPO, "content", "vo", "casting", "casting.json")
CAST_VOICES = (4, 6)
CAST_SETTINGS = 2
CAST_SPEED = (0.95, 1.10)          # правило голоса Монтажёра (АРХИТЕКТУРА §6.3)
CAST_ID_RE = re.compile(r"^[A-Za-z0-9]{20}$")
DELIVERY_RE = re.compile(r"^\[[^\[\]]{3,80}\]$")


def _sentences(text):
    return [s for s in re.split(r"(?<=[։.!?])\s+", str(text).strip()) if s.strip()]


def load_casting(path=None):
    """casting.json → (данные, [ошибки]). Голос задаётся id или именем профиля (george / hamurabi)."""
    path = path or CASTING_FILE
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    err = []
    phrase = str(c.get("phrase") or "").strip()
    if len(_sentences(phrase)) != 2:
        err.append(f"фраза-эталон: нужно 2 предложения, сейчас {len(_sentences(phrase))}")
    if not re.search(r"[\u0531-\u0587]", phrase):
        err.append("фраза-эталон не армянская")
    if V.TAG_RE.search(phrase) or "[" in phrase:
        err.append("в фразе-эталоне не должно быть скобок — подача задаётся в settings[].delivery")
    if (c.get("model") or MODEL) != "eleven_v3":
        err.append("кастинг — только eleven_v3 (описание подачи в скобках работает в v3)")
    vs = c.get("voices") or []
    if not CAST_VOICES[0] <= len(vs) <= CAST_VOICES[1]:
        err.append(f"голосов {len(vs)}, нужно {CAST_VOICES[0]}–{CAST_VOICES[1]}")
    seen = set()
    for i, v in enumerate(vs, 1):
        vid = resolve_voice(v.get("id"))
        if not CAST_ID_RE.match(str(vid)):
            err.append(f"голос {i} ({v.get('name')}): id «{v.get('id')}» не похож на voice_id ElevenLabs")
        if vid in seen:
            err.append(f"голос {i} ({v.get('name')}) повторяется")
        seen.add(vid)
        if not v.get("name") or not v.get("role"):
            err.append(f"голос {i}: нужны name и role")
    ss = c.get("settings") or []
    if len(ss) != CAST_SETTINGS:
        err.append(f"настроек {len(ss)}, нужно {CAST_SETTINGS}")
    for s in ss:
        k = s.get("key") or "?"
        st, sp = s.get("stability"), s.get("speed")
        if not isinstance(st, (int, float)) or not 0 <= st <= 1:
            err.append(f"настройка {k}: stability 0–1")
        if not isinstance(sp, (int, float)) or not CAST_SPEED[0] <= sp <= CAST_SPEED[1]:
            err.append(f"настройка {k}: speed {CAST_SPEED[0]:g}–{CAST_SPEED[1]:g}")
        if not DELIVERY_RE.match(str(s.get("delivery") or "")):
            err.append(f"настройка {k}: delivery — описание подачи в квадратных скобках, например [calm storyteller, softly]")
        if "style" in s:
            err.append(f"настройка {k}: style не шлём (решение Нарека 12.12)")
    return c, err


def casting_jobs(c):
    """Список прогонов: номер (голос по порядку × настройка), тело запроса. Текст идёт через словарь произношения (цифры словами)."""
    texts, _notes = V.pron_rules([c["phrase"]])
    jobs, n = [], 0
    for v in c["voices"]:
        for s in c["settings"]:
            n += 1
            st = {"stability": float(s["stability"]), "similarity_boost": float(s.get("similarity_boost", 0.75)),
                  "speed": float(s["speed"])}
            jobs.append({"n": f"{n:02d}", "voice": v["name"], "id": resolve_voice(v["id"]), "role": v["role"],
                         "setting": s["key"], "body": body(f"{s['delivery']} {texts[0]}", c.get("model") or MODEL, st)})
    return jobs


def casting_dry_run(path=None):
    c, err = load_casting(path)
    lines = ["DRY-RUN — кастинг голоса из casting.json, в API ничего не уходит"]
    lines += [f"ОШИБКА: {e}" for e in err]
    if not err:
        for j in casting_jobs(c):
            lines.append(f"{j['n']}: {j['voice']} ({j['id']}, {j['role']}) · {j['setting']} · " + json.dumps(j["body"], ensure_ascii=False))
    lines.append("ключ: " + ("файл есть" if os.path.exists(V.KEY_FILE) else "файла нет (без него настоящий запуск выйдет с кодом 2)"))
    return "\n".join(lines), err


def casting_run(key, path=None, log=print):
    """Все прогоны кастинга → content/vo/casting/<метка>/NN.mp3 + key.json. Один дубль на прогон (выбор — на слух)."""
    import base64
    c, err = load_casting(path)
    if err:
        raise RuntimeError("casting.json: " + "; ".join(err))
    out = os.path.join(V.REPO, "content", "vo", "casting", time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out, exist_ok=True)
    rec = []
    for j in casting_jobs(c):
        b = dict(j["body"])
        try:
            J = json.loads(V.api("POST", f"/v1/text-to-speech/{j['id']}/with-timestamps?output_format={V.FORMAT}", key, b))
        except RuntimeError as e:
            if "language" in str(e) and "language_code" in b:
                b.pop("language_code")
                J = json.loads(V.api("POST", f"/v1/text-to-speech/{j['id']}/with-timestamps?output_format={V.FORMAT}", key, b))
            else:
                log(f"{j['n']} {j['voice']}: не вышло — {e}")
                rec.append({**{k: j[k] for k in ("n", "voice", "id", "role", "setting")}, "error": str(e)[:200]})
                continue
        f = os.path.join(out, f"{j['n']}.mp3")
        with open(f, "wb") as fh:
            fh.write(base64.b64decode(J["audio_base64"]))
        rec.append({**{k: j[k] for k in ("n", "voice", "id", "role", "setting")}, "file": os.path.basename(f),
                    "settings": b.get("voice_settings"), "text": b["text"]})
        log(f"{j['n']}.mp3 готов")
    with open(os.path.join(out, "key.json"), "w", encoding="utf-8") as fh:
        json.dump({"phrase": c["phrase"], "model": c.get("model") or MODEL, "takes": rec}, fh, ensure_ascii=False, indent=1)
    return out, rec
