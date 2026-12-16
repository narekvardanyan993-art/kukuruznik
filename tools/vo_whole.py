#!/usr/bin/env python3
"""Голос ОДНИМ КУСКОМ (A16, 12.12 — решение Нарека 15:21–15:23): режим по умолчанию для роликов V2.

Почему: склейка фраз (tools/vo_phrases.py, M2) давала «как сонный человек»; генерации целиком интонация связная.
  голос   Hamurabi (ElevenLabs ULlyiBIVySRj9BO5Aiue), модель eleven_v3, language_code "hy"
  настройки stability 0,45 · similarity_boost 0,75 · speed 1,06 · style НЕ шлём («слишком активно — роботски»)
  допустимо: stability 0,40–0,55, speed 1,00–1,10 (Нарек: ~1,05–1,08) — вне диапазона ошибка, порог не ослабляем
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
import time

import vo_eleven as V
import vo_phrases as VP

VOICE_NAME = "Hamurabi"
VOICE_ID = "ULlyiBIVySRj9BO5Aiue"
MODEL = "eleven_v3"
SETTINGS = {"stability": 0.45, "similarity_boost": 0.75, "speed": 1.06}
STAB_RANGE = (0.40, 0.55)
SPEED_RANGE = (1.00, 1.10)
TAKES = 3
NARRATOR = {"stability": 0.30, "similarity_boost": 0.75, "speed": 1.08}
NARR_STAB_RANGE = (0.25, 0.40)
TONE_TAGS = {"вопрос": "curious", "тепло": "warmly", "удивление": "surprised", "поворот": "surprised"}
HOOK_TAG = "excited"
NO_SEND = ("style", "use_speaker_boost")   # «слишком активно — роботски»: стиль не гнём
V.KNOWN_VOICES.setdefault(VOICE_ID, VOICE_NAME)


def whole_settings(stability=None, speed=None, log=print, narrator=False):
    """Настройки режима целиком: умолчания Нарека + явные --stability/--speed в своих диапазонах (иначе RuntimeError).
    narrator=True — «живой рассказчик»: свои умолчания NARRATOR и свой диапазон stability NARR_STAB_RANGE."""
    s = dict(NARRATOR if narrator else SETTINGS)
    lo, hi = NARR_STAB_RANGE if narrator else STAB_RANGE
    if stability is not None:
        if not lo <= stability <= hi:
            raise RuntimeError(f"stability {stability:g} — для голоса целиком{' (живой рассказчик)' if narrator else ''} нужно {lo:g}–{hi:g}")
        s["stability"] = stability
    if speed is not None:
        if not SPEED_RANGE[0] <= speed <= SPEED_RANGE[1]:
            raise RuntimeError(f"speed {speed:g} — для голоса целиком нужно {SPEED_RANGE[0]:g}–{SPEED_RANGE[1]:g} (Нарек: ~1,05–1,08)")
        s["speed"] = speed
    for k in NO_SEND:
        s.pop(k, None)
    return s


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
    voice, model = voice or VOICE_ID, model or MODEL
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
    for n in notes:
        log(n)
    voice, model = voice or VOICE_ID, model or MODEL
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
        wj = f.replace(".mp3", "-words.json")
        with open(wj, "w", encoding="utf-8") as fh:
            json.dump({"words": words}, fh, ensure_ascii=False)
        bad = V.take_check(f, wj if al else None)
        spans = split_phrases(words, phr) if words else []
        if not spans:
            bad.append("слова дубля не делятся на фразы (число слов не сошлось) — мелодию не проверить")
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

