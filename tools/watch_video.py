#!/usr/bin/env python3
"""watch_video.py — «глаза и уши» для сборщика роликов: смотрит mp4 со звуком и пишет отзыв зрителя.

Два слоя:
  1) ЗАМЕРЫ (всегда, без сети, ffmpeg из _bin/): склейки/смены кадра (scdet), движение по секундам
     (средняя разница кадров), громкость по 0,5 с (ebur128 momentary), тишина (silencedetect),
     «тихо под движением» = тишина/провал громкости там, где кадр движется.
  2) ВЗГЛЯД (Gemini API, нужен ключ): видео ЦЕЛИКОМ со звуком уходит в Gemini Files API →
     generateContent → текст «как зритель» с таймкодами. Замеры подставляются в запрос как факты.
     Файл удаляется из Gemini сразу после ответа.

Ключ: ТОЛЬКО файл _private/gemini-api.key (в .gitignore); переменная GEMINI_API_KEY из окружения НЕ берётся.
Ключ не печатается и не пишется в отчёт; нет ключа и нет --local-only → замеры пишутся, выход 2.

Примеры:
  python3 tools/watch_video.py content/out/g-kond.mp4 --out report/video-vision/kond.md
  python3 tools/watch_video.py content/out/g-kond.mp4 --ref report/refs/t1.mp4 --ref report/refs/t2.mp4
  python3 tools/watch_video.py content/out/g-kond.mp4 --local-only        # только замеры, без сети
  python3 tools/watch_video.py content/out/g-kond.mp4 --dry-run           # что уйдёт в Gemini
Выход: 0 — готово; 1 — ошибка; 2 — нет ключа (замеры всё равно записаны).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import warnings

warnings.filterwarnings("ignore")   # шум google-auth/urllib3 про Python 3.9

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(REPO, "_bin")
KEY_FILE = os.path.join(REPO, "_private", "gemini-api.key")
DEFAULT_MODELS = ["gemini-3.5-flash"]   # первая доступная; --model ставит свою первой (16.12: gemini-2.5-* для нового ключа — 404)
MAX_UPLOAD_MB = 1900                                       # Files API: до 2 ГБ на файл

REVIEW_PROMPT = """Ты — строгий зритель TikTok/Reels и монтажёр. Посмотри ролик ЦЕЛИКОМ СО ЗВУКОМ (голос, музыка, эффекты).
Пиши по-русски, коротко, каждое наблюдение с таймкодом м:сс.д (например 0:07.5). Не выдумывай: если не уверен — так и скажи.
Разделы:
1. ЗА 3 СЕКУНДЫ: что зритель понял к 0:03? Есть ли крючок? Пролистнул бы?
2. ГОЛОС: где голос сонный/монотонный/тихий, где обрывается, где не совпадает с картинкой. Таймкоды.
3. ЗВУК ПОД ДВИЖЕНИЕМ: где на экране движение/событие, а звука нет или он тише, чем нужно. Где звук есть, а события нет.
4. СМЕНЫ КАДРА: какие склейки не к месту (посреди фразы, слишком часто/редко, рывок), какие хороши.
5. ТЕКСТ НА ЭКРАНЕ: где текст закрывает главное в картинке, где его не успеть прочитать, где мелко.
6. ТЕМП: где провисает, где перегружено.
7. ТОП-5 ПРАВОК: по важности, каждая — таймкод + что сделать.
{refs}
Факты замеров ffmpeg (точные, опирайся на них, но суди глазами и ушами):
{facts}
"""
REFS_BLOCK = """8. СРАВНЕНИЕ С ЭТАЛОНАМИ: первые файлы — проверяемый ролик, следующие — эталоны ({names}).
   Чем эталоны сильнее по крючку, голосу, звуку под движением, сменам кадра, тексту? Что взять конкретно."""


def die(msg, code=1):
    print(f"watch_video: {msg}", file=sys.stderr)
    sys.exit(code)


def ff(name):
    p = os.path.join(BIN, name)
    return p if os.path.exists(p) else name


def run(cmd, timeout=900):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def tc(sec):
    m, s = divmod(max(0.0, sec), 60)
    return f"{int(m)}:{s:04.1f}"


# ---------- 1. замеры ----------
def probe(path):
    code, out, err = run([ff("ffprobe"), "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height,r_frame_rate",
                          "-of", "json", path], 60)
    if code:
        die(f"ffprobe не открыл файл: {err.strip()[:200]}")
    d = json.loads(out)
    info = {"duration": float(d["format"].get("duration", 0)), "audio": False}
    for s in d.get("streams", []):
        if s.get("codec_type") == "video":
            info.update(width=s.get("width"), height=s.get("height"), fps=s.get("r_frame_rate"))
        if s.get("codec_type") == "audio":
            info["audio"] = True
    return info


def measure_video(path, scd_threshold=10.0):
    """Движение по секундам (средняя абсолютная разница кадров, 0–100) и склейки (scdet)."""
    with tempfile.TemporaryDirectory(prefix="wv-") as td:
        meta = os.path.join(td, "scd.txt")
        vf = f"fps=10,scale=270:-2,scdet=threshold={scd_threshold},metadata=print:file={meta}"
        code, _, err = run([ff("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-vf", vf,
                            "-an", "-f", "null", "-"])
        if code:
            return {"error": err.strip()[-300:]}
        t, per_sec, cuts = None, {}, []
        with open(meta, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.search(r"pts_time:([\d.]+)", line)
                if m:
                    t = float(m.group(1))
                    continue
                m = re.search(r"lavfi\.scd\.mafd=([\d.]+)", line)
                if m and t is not None:
                    per_sec.setdefault(int(t), []).append(float(m.group(1)))
                m = re.search(r"lavfi\.scd\.score=([\d.]+)", line)
                if m and t is not None and float(m.group(1)) >= scd_threshold:
                    cuts.append((round(t, 2), round(float(m.group(1)), 1)))
        motion = {s: round(sum(v) / len(v), 2) for s, v in sorted(per_sec.items())}
        return {"motion": motion, "cuts": cuts}


def measure_audio(path, silence_db=-40, silence_min=0.3):
    code, _, err = run([ff("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-vn",
                        "-af", f"silencedetect=n={silence_db}dB:d={silence_min},ebur128=peak=true",
                        "-f", "null", "-"])
    if code:
        return {"error": err.strip()[-300:]}
    silences, start = [], None
    loud = {}
    for line in err.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            silences.append((round(start, 2), round(float(m.group(1)), 2)))
            start = None
        m = re.search(r"t:\s*([\d.]+)\s+TARGET.*?M:\s*(-?[\d.]+|-inf)", line)
        if m:
            tt, mv = float(m.group(1)), m.group(2)
            v = -70.0 if mv == "-inf" else max(-70.0, float(mv))
            if tt >= 0.4:                                    # первые 0,4 с окно momentary не заполнено → ложные -70
                loud.setdefault(round(tt * 2) / 2, v)      # шаг 0,5 с
    if start is not None:
        silences.append((round(start, 2), None))
    m = re.search(r"Integrated loudness:\s*I:\s*(-?[\d.]+)", err)
    integrated = float(m.group(1)) if m else None
    return {"silences": silences, "loud": loud, "integrated": integrated}


def quiet_under_motion(motion, loud, dur, motion_min=2.0, loud_gap=12.0, floor=None):
    """Секунды, где кадр движется заметно, а громкость на loud_gap LU ниже медианы ролика
    (floor — ещё и абсолютный пол, LUFS: тише него под движением тоже «тихо»; гейт studio_law берёт −23)."""
    if not motion or not loud:
        return []
    vals = sorted(loud.values())
    med = vals[len(vals) // 2]
    out = []
    for s in range(int(dur) + 1):
        mv = motion.get(s, 0)
        lv = [v for t, v in loud.items() if s <= t < s + 1]
        if not lv:
            continue
        lo = min(lv)
        if mv >= motion_min and (lo <= med - loud_gap or (floor is not None and lo < floor)):
            out.append((s, mv, round(lo, 1), round(med, 1)))
    return out


def measurements(path):
    info = probe(path)
    v = measure_video(path)
    a = measure_audio(path) if info["audio"] else {"silences": [], "loud": {}, "integrated": None}
    q = quiet_under_motion(v.get("motion", {}), a.get("loud", {}), info["duration"])
    return {"info": info, "video": v, "audio": a, "quiet_motion": q}


def facts_text(m):
    i, v, a = m["info"], m["video"], m["audio"]
    L = [f"- Длительность {i['duration']:.1f} с, {i.get('width')}x{i.get('height')}, {i.get('fps')} к/с, звук: {'есть' if i['audio'] else 'НЕТ'}."]
    if a.get("integrated") is not None:
        L.append(f"- Общая громкость {a['integrated']:.1f} LUFS (норма TikTok/Reels около -14).")
    if v.get("error"):
        L.append(f"- Видео-замер не удался: {v['error']}")
    else:
        cuts = v.get("cuts", [])
        L.append(f"- Смен кадра (scdet≥10): {len(cuts)}: " + (", ".join(tc(t) for t, _ in cuts) or "нет"))
        if cuts:
            gaps = [round(b[0] - a_[0], 2) for a_, b in zip([(0, 0)] + cuts, cuts + [(i['duration'], 0)])]
            L.append(f"- Длина планов, с: {gaps}")
        mo = v.get("motion", {})
        if mo:
            L.append("- Движение по секундам (0 = статика, >2 заметно, >8 резко): "
                     + ", ".join(f"{s}s:{x}" for s, x in mo.items()))
    sil = a.get("silences", [])
    L.append("- Тишина (< -40 дБ, ≥0,3 с): " + (", ".join(
        f"{tc(s)}–{tc(e) if e is not None else 'конец'}" for s, e in sil) or "нет"))
    if a.get("loud"):
        per_s = {}
        for t, x in a["loud"].items():
            per_s.setdefault(int(t), []).append(x)
        L.append("- Громкость momentary по секундам, LUFS (мин): "
                 + ", ".join(f"{s}s:{min(x):.0f}" for s, x in sorted(per_s.items())))
    q = m["quiet_motion"]
    L.append("- ТИХО ПОД ДВИЖЕНИЕМ (движение ≥2, громкость ≥12 LU ниже медианы): " + (", ".join(
        f"{s}s (движ {mv}, {lo} при медиане {md})" for s, mv, lo, md in q) or "нет"))
    return "\n".join(L)


# ---------- 2. Gemini ----------
def read_key():
    # только файл: в окружении Мака может жить чужой/старый GEMINI_API_KEY (так и было 16.12 — 400 API_KEY_INVALID)
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, encoding="utf-8") as fh:
            raw = fh.read()
        m = re.search(r"AIza[0-9A-Za-z_\-]{35}", raw)      # ключ Google API; лишний текст вокруг — игнор
        return m.group(0) if m else raw.strip()
    return ""


def scrub(text, key):
    return text.replace(key, "***") if key else text


def gemini_review(paths, prompt, models, key, max_tokens=8192):
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        die("нет пакета google-genai: python3 -m pip install --user google-genai", 1)
    client = genai.Client(api_key=key)
    uploaded = []
    try:
        for p in paths:
            f = client.files.upload(file=p, config={"mime_type": "video/mp4", "display_name": os.path.basename(p)})
            t0 = time.time()
            while getattr(f.state, "name", str(f.state)) == "PROCESSING":
                if time.time() - t0 > 600:
                    raise RuntimeError(f"Gemini обрабатывает {os.path.basename(p)} > 10 мин")
                time.sleep(4)
                f = client.files.get(name=f.name)
            if getattr(f.state, "name", str(f.state)) != "ACTIVE":
                raise RuntimeError(f"файл {os.path.basename(p)} не принят: {f.state}")
            uploaded.append(f)
        last = None
        for model in models:
            for wait in (30, 90, 180, None):    # 16.12: 503 «high demand» — повтор с паузой, потом следующая модель
                try:
                    r = client.models.generate_content(
                        model=model,
                        contents=uploaded + [prompt],
                        config=types.GenerateContentConfig(temperature=0.3, max_output_tokens=max_tokens),
                    )
                    return model, (r.text or "").strip()
                except Exception as e:          # модель недоступна → следующая
                    last = e
                    msg = str(e)
                    if re.search(r"503|UNAVAILABLE|429|RESOURCE_EXHAUSTED|overloaded", msg, re.I):
                        if wait is None:
                            break
                        print(f"watch_video: {model} занят ({msg[:60]}…) — повтор через {wait} с", file=sys.stderr)
                        time.sleep(wait)
                        continue
                    if not re.search(r"404|not found|not supported|PERMISSION|403", msg, re.I):
                        raise
                    break
        raise RuntimeError(f"ни одна модель не ответила: {last}")
    finally:
        for f in uploaded:
            try:
                client.files.delete(name=f.name)
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("--out", help="куда писать .md (по умолчанию report/video-vision/<имя>-watch.md)")
    ap.add_argument("--ref", action="append", default=[], help="эталон для сравнения (до 3)")
    ap.add_argument("--prompt-file", help="свой запрос вместо отзыва зрителя ({facts} и {refs} подставятся)")
    ap.add_argument("--model", help="модель Gemini (иначе " + ", ".join(DEFAULT_MODELS) + ")")
    ap.add_argument("--local-only", action="store_true", help="только замеры ffmpeg, без сети")
    ap.add_argument("--dry-run", action="store_true", help="показать, что уйдёт в Gemini, и выйти")
    ap.add_argument("--sheet", action="store_true",
                    help="ещё лист кадров <out>-sheet.jpg (2 к/с, таймкод на каждом) — глазами Claude через Read")
    a = ap.parse_args()

    vid = os.path.abspath(a.video)
    if not os.path.exists(vid):
        die(f"нет файла {a.video}")
    refs = [os.path.abspath(r) for r in a.ref[:3] if os.path.exists(r)]
    for r in a.ref:
        if not os.path.exists(r):
            print(f"watch_video: эталон не найден, пропускаю: {r}", file=sys.stderr)
    base = os.path.splitext(os.path.basename(vid))[0]
    out = a.out or os.path.join(REPO, "report", "video-vision", f"{base}-watch.md")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)

    m = measurements(vid)
    facts = facts_text(m)
    if a.sheet:
        sheet = os.path.splitext(out)[0] + "-sheet.jpg"
        n = max(1, int(m["info"]["duration"] * 2) + 1)
        cols = 10
        rows = (n + cols - 1) // cols
        # без drawtext (в _bin/ffmpeg нет freetype): кадр №k (слева направо, сверху вниз, с 0) = k×0,5 с
        vf = f"fps=2,scale=216:-2,tile={cols}x{rows}:padding=4:color=white"
        code, _, err = run([ff("ffmpeg"), "-v", "error", "-y", "-i", vid, "-vf", vf, "-frames:v", "1", sheet])
        facts += (f"\n- Лист кадров: {os.path.relpath(sheet, REPO)} ({cols} в ряд, кадр №k = k×0,5 с)"
                  if not code else f"\n- Лист кадров не собран: {err.strip()[-200:]}")
    tpl = open(a.prompt_file, encoding="utf-8").read() if a.prompt_file else REVIEW_PROMPT
    refs_txt = REFS_BLOCK.format(names=", ".join(os.path.basename(r) for r in refs)) if refs else ""
    prompt = tpl.replace("{facts}", facts).replace("{refs}", refs_txt)
    models = ([a.model] if a.model else []) + [x for x in DEFAULT_MODELS if x != a.model]

    head = f"# watch_video: {os.path.relpath(vid, REPO)}\n\n## Замеры ffmpeg\n{facts}\n"
    if a.dry_run:
        sizes = ", ".join(f"{os.path.basename(p)} {os.path.getsize(p) / 1e6:.1f} МБ" for p in [vid] + refs)
        print(head)
        print(f"## В Gemini уйдёт\n- файлы: {sizes}\n- модели по порядку: {models}\n- запрос:\n{prompt}")
        return 0
    if a.local_only:
        open(out, "w", encoding="utf-8").write(head)
        print(out)
        return 0
    key = read_key()
    if not key:
        open(out, "w", encoding="utf-8").write(head + "\n## Взгляд Gemini\nнет ключа: _private/gemini-api.key\n")
        print(out)
        die("нет ключа: положи ключ Gemini API одной строкой в _private/gemini-api.key (файл в .gitignore)", 2)
    for p in [vid] + refs:
        if os.path.getsize(p) / 1e6 > MAX_UPLOAD_MB:
            die(f"{os.path.basename(p)} больше {MAX_UPLOAD_MB} МБ")
    try:
        model, text = gemini_review([vid] + refs, prompt, models, key)
    except SystemExit:
        raise
    except Exception as e:
        open(out, "w", encoding="utf-8").write(head + f"\n## Взгляд Gemini\nошибка: {scrub(str(e), key)[:500]}\n")
        die(f"Gemini: {scrub(str(e), key)[:300]}")
    open(out, "w", encoding="utf-8").write(
        head + f"\n## Взгляд Gemini ({model}, видео+звук{', эталоны: ' + ', '.join(os.path.basename(r) for r in refs) if refs else ''})\n\n{text}\n")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
