#!/usr/bin/env python3
"""Голос по фразам (M2, 11.12 — отзыв Нарека: «голос как робот: непонятно, вопрос или утверждение; паузы не там»).

Каждая фраза — отдельная генерация ElevenLabs (с previous_text / next_text — соседние фразы, чтобы интонация была связной),
между фразами — тишина ТОЧНОЙ длины из сценария: паузы ставим мы, а не генератор.

Разметка в content/vo/<имя>.txt — строки с «||» (обычные строки и # — комментарии, их не трогаем):
    Ձորաղբյուրում հին քարեր են փշրվում։ || 0.9 || утверждение
    Ո՞վ էր ապրում այստեղ։ || 1.2 || вопрос
    Իսկ քարերը… դեռ սպասում են։ || 0 || тихо
  1-е поле — фраза (армянская пунктуация — главный рычаг интонации: «՞» на слове вопроса, «…», «—», «։»);
  2-е — пауза ПОСЛЕ фразы, с (по смыслу: после крючка, перед поворотом, перед финалом — длиннее; 0.25–1.6);
  3-е — интонация: утверждение | вопрос | тихо | с нажимом | удивление (обязательна: сценарист решает её у каждой фразы).

Интонация → текст для генератора: «вопрос» требует «՞» или «?» во фразе (иначе ошибка разметки — голос прочитает утверждением);
для моделей с аудио-тегами (eleven_v4/v3) «тихо» → [softly], «с нажимом» → [emphasized], «удивление» → [surprised] —
тег ставится ПОСЛЕ первого слова: тег в самом начале генерации сбивает разметку и комкает первые слова (урок M2, дубль A 11.12).
<break time="0.8s"/> (SSML) у eleven_v4 не работает (только аудио-теги), у multilingual_v2 / flash / turbo — работает:
одним куском с break — режим one_shot_break() (для сравнения «до/после»), по умолчанию — склейка своей тишиной.
"""
import json
import os
import re
import subprocess
import sys

import vo_eleven as V

PHRASE_RE = re.compile(r"^\s*(?P<text>[^#|][^|]*?)\s*\|\|\s*(?P<pause>[\d.]+)\s*(?:\|\|\s*(?P<tone>[^|#]+?))?\s*$")
TONES = {"утверждение": None, "вопрос": None, "тихо": "softly", "с нажимом": "emphasized", "удивление": "surprised"}
BREAK_MODELS = ("eleven_multilingual_v2", "eleven_flash_v2_5", "eleven_turbo_v2_5")
PAUSE_MIN, PAUSE_MAX = 0.0, 2.0
SR = 44100
TRIM_DB = -45          # тишина по краям каждой фразы срезается по этому порогу (своя пауза — точная)
EDGE = 0.04            # оставить столько «воздуха» у каждого края фразы (не рубить согласные)


def parse(lines):
    """строки файла → [{text, pause, tone}], ошибки разметки"""
    out, err = [], []
    for n, l in enumerate(lines, 1):
        if "||" not in l or l.lstrip().startswith("#"):
            continue
        m = PHRASE_RE.match(l)
        if not m:
            err.append(f"строка {n}: не разобрать «{l.strip()[:60]}» — нужно «фраза || пауза || интонация»")
            continue
        text, pause, tone = m["text"].strip(), float(m["pause"]), (m["tone"] or "").strip()
        if not PAUSE_MIN <= pause <= PAUSE_MAX:
            err.append(f"строка {n}: пауза {pause} с — нужно {PAUSE_MIN}–{PAUSE_MAX} с")
        if tone not in TONES:
            err.append(f"строка {n}: интонация «{tone or 'нет'}» — одна из: {', '.join(TONES)}")
        if tone == "вопрос" and not re.search(r"[՞?]", text):
            err.append(f"строка {n}: интонация «вопрос», а во фразе нет «՞» — генератор прочитает утверждением")
        out.append({"text": text, "pause": pause, "tone": tone})
    return out, err


def load(name):
    p = os.path.join(V.REPO, "content", "vo", f"{name}.txt")
    if not os.path.exists(p):
        return [], []
    with open(p, encoding="utf-8") as f:
        return parse(f.read().splitlines())


def spoken_text(ph, model):
    """текст фразы для генератора: интонация → тег после первого слова (только модели с тегами)."""
    t = ph["text"]
    tag = TONES.get(ph["tone"])
    if tag and model in V.TAG_MODELS and not V.TAG_RE.search(t):
        first, _, rest = t.partition(" ")
        t = f"{first} [{tag}] {rest}".strip() if rest else t
    return t


def body(ph, prev, nxt, model, settings):
    b = V.tts_body(spoken_text(ph, model), model, settings)
    if prev:
        b["previous_text"] = V.strip_tags(prev["text"])
    if nxt:
        b["next_text"] = V.strip_tags(nxt["text"])
    return b


def ff(args, **kw):
    return subprocess.run([os.path.join(V.REPO, "_bin", "ffmpeg"), "-v", "error", "-y"] + args, check=True, **kw)


def pcm(path):
    import numpy as np
    r = subprocess.run([os.path.join(V.REPO, "_bin", "ffmpeg"), "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def speech_bounds(x):
    """(начало, конец) речи в секундах: окно 10 мс выше TRIM_DB."""
    import numpy as np
    w = SR // 100
    n = len(x) // w
    if not n:
        return 0.0, 0.0
    db = 20 * np.log10(np.sqrt((x[: n * w].reshape(n, w) ** 2).mean(1)) + 1e-9)
    on = np.where(db > TRIM_DB)[0]
    if not len(on):
        return 0.0, 0.0
    return max(0.0, on[0] * w / SR - EDGE), min(len(x) / SR, (on[-1] + 1) * w / SR + EDGE)


def assemble(parts, out_mp3, tmpdir):
    """parts: [(файл фразы, пауза после)] → mp3 с точными паузами; → [(сдвиг фразы в итоговом файле, срез начала фразы, длина речи)]."""
    import numpy as np
    chunks, marks, t = [], [], 0.0
    for f, pause in parts:
        x = pcm(f)
        a, b = speech_bounds(x)
        seg = x[int(a * SR):int(b * SR)]
        marks.append((t, a, len(seg) / SR))
        chunks += [seg, np.zeros(int(round(pause * SR)), np.float32)]
        t += len(seg) / SR + pause
    y = np.concatenate(chunks) if chunks else np.zeros(1, np.float32)
    raw = os.path.join(tmpdir, "joined.f32")      # сырой склеенный звук остаётся в папке дублей (_parts, вне git)
    y.astype(np.float32).tofile(raw)
    ff(["-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", raw, "-c:a", "libmp3lame", "-b:a", "128k", out_mp3])
    return marks


def run(name, key, model, voice, settings, takes=3, log=print):
    """Голос по фразам → content/vo/<имя>.mp3 и <имя>-words.json (слова с секундами итогового файла, фразы с паузами)."""
    phr, err = load(name)
    if err:
        raise RuntimeError("разметка фраз: " + "; ".join(err))
    if not phr:
        raise RuntimeError(f"в content/vo/{name}.txt нет строк «фраза || пауза || интонация»")
    # правила голоса и словарь произношения (цифры словами, адрес не вслух) — как в обычной озвучке
    texts, notes = V.voice_rules([p_["text"] for p_ in phr])
    texts, pn = V.pron_rules(texts)
    for n_ in dict.fromkeys(notes + pn + V.pron_lint(texts)):
        log(n_)
    if len(texts) != len(phr):
        raise RuntimeError("правила голоса выбросили фразу (адрес chka.am?) — проверь разметку")
    for p_, t_ in zip(phr, texts):
        p_["text"] = t_
    for ph in phr:
        te = V.tag_check(spoken_text(ph, model), model)
        if te:
            raise RuntimeError("теги: " + "; ".join(te))
    import base64
    import time
    vo = os.path.join(V.REPO, "content", "vo")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    pdir = os.path.join(vo, "_parts", f"{name}-{stamp}")
    os.makedirs(pdir, exist_ok=True)
    parts, aligns = [], []
    for i, ph in enumerate(phr):
        prev, nxt = (phr[i - 1] if i else None), (phr[i + 1] if i + 1 < len(phr) else None)
        b = body(ph, prev, nxt, model, settings)
        good = None
        for take in range(1, takes + 1):
            try:
                J = json.loads(V.api("POST", f"/v1/text-to-speech/{voice}/with-timestamps?output_format={V.FORMAT}", key, b))
            except RuntimeError as e:
                if "previous_text" in b and ("previous_text" in str(e) or "next_text" in str(e)):
                    log(f"фраза {i + 1}: модель не принимает previous_text/next_text — без них")
                    b.pop("previous_text", None), b.pop("next_text", None)
                    continue
                raise
            f = os.path.join(pdir, f"{i + 1:02d}-take{take}.mp3")
            with open(f, "wb") as fh:
                fh.write(base64.b64decode(J["audio_base64"]))
            al = J.get("alignment") or J.get("normalized_alignment")
            wj = f.replace(".mp3", "-words.json")
            with open(wj, "w", encoding="utf-8") as fh:
                json.dump({"words": V.align_words(al) if al else []}, fh, ensure_ascii=False)
            # у короткой фразы сверка «голос в миксе / темп» (для целого ролика) не набирает кусков — для фразы важны повторы,
            # лишняя речь, проглоченные слова и робот-паузы
            bad = [e for e in V.take_check(f, wj if al else None) if not re.search(r"голос в миксе|темп голоса", e)]
            log(f"фраза {i + 1} дубль {take}: {V.audio_dur(f):.2f} с" + (" — " + "; ".join(bad) if bad else " — чистая"))
            if not bad:
                good = (f, al)
                break
        if not good:
            raise RuntimeError(f"фраза {i + 1}: за {takes} дубля чистой нет — {os.path.relpath(pdir, V.REPO)}")
        parts.append((good[0], ph["pause"] if nxt else 0.0))
        aligns.append(good[1])
    return finish(name, phr, parts, [V.align_words(al) if al else [] for al in aligns], pdir, stamp, model)


def finish(name, phr, parts, wordlists, pdir, stamp, model):
    """Склейка дублей с точными паузами → content/vo/<имя>.mp3 и <имя>-words.json; старое — в prev."""
    vo = os.path.join(V.REPO, "content", "vo")
    mp3 = os.path.join(vo, f"{name}.mp3")
    wjson = os.path.join(vo, f"{name}-words.json")
    # старое не теряется: и голос, и его слова уходят в prev (урок M2: words.json v2 перезаписан без копии)
    if os.path.exists(mp3):
        os.rename(mp3, os.path.join(vo, f"{name}.prev-{stamp}.mp3"))
    if os.path.exists(wjson):
        os.rename(wjson, os.path.join(vo, f"{name}-words.prev-{stamp}.json"))
    marks = assemble(parts, mp3, pdir)
    words, phrases = [], []
    for ph, ws, (off, cut, ln) in zip(phr, wordlists, marks):
        for w in ws:
            s_, e_ = max(0.0, w["start"] - cut), max(0.0, w["end"] - cut)
            words.append({"w": w["w"], "start": round(off + min(s_, ln), 3), "end": round(off + min(e_, ln), 3)})
        phrases.append({"text": ph["text"], "tone": ph["tone"], "pause": ph["pause"], "start": round(off, 3), "end": round(off + ln, 3)})
    with open(wjson, "w", encoding="utf-8") as fh:
        json.dump({"words": words, "phrases": phrases, "source": "ElevenLabs with-timestamps, по фразам (tools/vo_phrases.py)",
                   "model": model, "file": os.path.basename(mp3), "parts": os.path.relpath(pdir, V.REPO)}, fh, ensure_ascii=False, indent=1)
    V.write_pron_record(name, [V.strip_tags(p_["text"]) for p_ in phr])
    return mp3, phrases


def _norm_words(s):
    return " ".join(re.sub(r"[^\w\s]", " ", V.strip_tags(s).lower()).split())


def reassemble(name, pdir, model, log=print):
    """M5: поменялись только паузы или часть фраз убрана — склеить заново из ЧИСТЫХ дублей прошлой озвучки (папка _parts), без новой
    генерации. Дубль фразы находится по её словам (words.json дубля); фразы без дубля — ошибка (их надо озвучить: --phrases)."""
    import glob
    import time
    phr, err = load(name)
    if err:
        raise RuntimeError("разметка фраз: " + "; ".join(err))
    texts, _ = V.voice_rules([p_["text"] for p_ in phr])
    texts, _ = V.pron_rules(texts)
    for p_, t_ in zip(phr, texts):
        p_["text"] = t_
    takes = {}
    for wj in sorted(glob.glob(os.path.join(pdir, "*-take*-words.json"))):
        with open(wj, encoding="utf-8") as fh:
            ws = json.load(fh).get("words") or []
        takes.setdefault(_norm_words(" ".join(w["w"] for w in ws)), (wj.replace("-words.json", ".mp3"), ws))
    parts, wordlists, miss = [], [], []
    for i, ph in enumerate(phr):
        hit = takes.get(_norm_words(ph["text"]))
        if not hit:
            miss.append(ph["text"])
            continue
        parts.append((hit[0], ph["pause"] if i + 1 < len(phr) else 0.0))
        wordlists.append(hit[1])
        log(f"фраза {i + 1}: дубль {os.path.basename(hit[0])}, пауза после {ph['pause']:g} с")
    if miss:
        raise RuntimeError("нет дубля для фраз (озвучить --phrases): " + " | ".join(miss))
    return finish(name, phr, parts, wordlists, pdir, time.strftime("%Y%m%d-%H%M%S"), model)


def one_shot_break(name, key, model, voice, settings, out):
    """Сравнение «до/после»: те же фразы одним куском, паузы — <break time="Xs"/> (только BREAK_MODELS) → out."""
    phr, err = load(name)
    if err:
        raise RuntimeError("; ".join(err))
    if model not in BREAK_MODELS:
        raise RuntimeError(f"<break> у {model} не работает (SSML только у {', '.join(BREAK_MODELS)})")
    text = " ".join(f'{p["text"]}' + (f' <break time="{p["pause"]:.1f}s" />' if p["pause"] and k + 1 < len(phr) else "") for k, p in enumerate(phr))
    audio = V.synth(text, key, voice, model, settings)
    with open(out, "wb") as fh:
        fh.write(audio)
    return out


if __name__ == "__main__":
    print(__doc__)
    sys.exit(0)
