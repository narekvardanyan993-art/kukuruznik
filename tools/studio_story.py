#!/usr/bin/env python3
"""Монтажёр, модуль СЦЕНАРИЙ (план советника 19.12, шаг 1): facts.json → story.json, проверка рассказа, тест пересказа.

Папка истории: content/studio/<имя>/ — facts.json (модуль ИССЛЕДОВАНИЕ) и story.json (этот модуль).
Рамки рассказа — карточки library/cards/frame-*.json (раздел «рамка сценария»); доступны только «принят» и «на пробе».

  python3 tools/studio_story.py check   content/studio/<имя>        # гейты рассказа; код 3 — красный
  python3 tools/studio_story.py vo-txt  content/studio/<имя>        # → content/vo/<имя>.txt (разметка «фраза || 0 || интонация»
                                                                      #   для vo_whole: голос одним куском, пауз НЕ вставляем)
  python3 tools/studio_story.py retell-request content/studio/<имя> # → retell-request.txt (запрос веб-Gemini «что удивило»)
  python3 tools/studio_story.py retell-check   content/studio/<имя> ОТВЕТ.txt  # ответ Gemini → retell.json; код 3 — не то
  python3 tools/studio_story.py sheet   content/studio/<имя>        # → story-sheet.png: фразы по времени, роли, поворот

Правила (АРХИТЕКТУРА Монтажёра §3.2 + правила сценариев 10.12 и 17.12):
  S1  каждая фраза ≤ 9 слов (hy и ru)                          S2  первая и последняя фраза — не вопрос (10.12)
  S3  крючок: число и место из facts.json                      S4  каждая фраза (кроме девиза) ссылается на факты с источником
  S5  числа в армянском тексте — только из facts.json          S6  роли идут в порядке рамки, девиз последний
  S7  поворот на 55–65 % текста (жёлтый 50–70 %)               S8  связки «но / поэтому» ≥ min рамки; «и потом» — красный
  S9  раскрытие после поворота и закрывает крючок (closes)     S10 длина голоса по оценке 20–25 с (11 букв/с одним куском)
  S11 словарь обвинений (17.12) — красный                      S12 факт «человек» с named=True в истории — красный
  S13 угол: факт угла с неожиданностью ≥ 2 есть в крючке и в раскрытии
Оценка длины: 11,0 армянских букв в секунду после записи чисел словами — среднее дублей одним куском (George/Hamurabi, Конд,
content/vo/*-words.json, 19.12). Это оценка до голоса; точная длина — по words.json после записи.
"""
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(REPO, "library", "cards")
sys.path.insert(0, os.path.join(REPO, "tools"))

MAX_WORDS = 9
TURN = (0.55, 0.65)
TURN_SOFT = (0.50, 0.70)
LETTERS_PER_SEC = 11.0
TARGET = (20.0, 25.0)
FACT_TYPES = {"дата", "число", "место", "человек", "решение", "предмет", "сегодня"}
OK_STATUS = {"принят", "на пробе"}
HY = re.compile(r"[\u0531-\u0587]")
QUESTION = re.compile(r"[?՞]")
CONNECT_GOOD = re.compile(r"\b(но|поэтому|потому|из-за|зато|а)\b|(^|\s)(բայց|դրա համար|ուստի|սակայն|իսկ|որովհետև)(\s|$)", re.I)
CONNECT_BAD = re.compile(r"\bи потом\b|(^|\s)հետո էլ(\s|$)", re.I)
BLAME = re.compile(r"виноват|незаконн|ради денег|коррупц|украл|обман|преступ|"
                   r"մեղավոր|ապօրինի|կոռուպց|գողաց|խաբեց|հանցագործ", re.I)


def words(t):
    return [w for w in re.split(r"\s+", str(t).strip()) if re.search(r"\w", w)]


def load_dir(d):
    with open(os.path.join(d, "facts.json"), encoding="utf-8") as f:
        facts = json.load(f)
    with open(os.path.join(d, "story.json"), encoding="utf-8") as f:
        story = json.load(f)
    return facts, story


def load_frame(fid):
    p = os.path.join(CARDS, f"{fid}.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def spoken(hy):
    """Армянский так, как его прочтёт голос: числа словами (словарь vo_eleven, если доступен)."""
    try:
        import vo_eleven as V
        return V.pron_rules([hy])[0][0]
    except Exception:          # без vo_eleven — цифра ≈ 9 букв
        return re.sub(r"\d+", "ааааааааа", hy)


def letters(t):
    return len(HY.findall(t))


def check_facts(facts):
    red = []
    ids = set()
    for f in facts.get("facts", []):
        i = f.get("id")
        if i in ids:
            red.append(f"F: факт {i} повторяется")
        ids.add(i)
        if f.get("type") not in FACT_TYPES:
            red.append(f"F: {i}: тип «{f.get('type')}» не из {sorted(FACT_TYPES)}")
        src = f.get("source") or {}
        if not str(src.get("url", "")).startswith("https://"):
            red.append(f"F: {i}: нет ссылки-источника (source.url https://…)")
        if not isinstance(f.get("surprise"), int) or not 0 <= f["surprise"] <= 3:
            red.append(f"F: {i}: surprise 0–3")
        if BLAME.search(f.get("ru", "")):
            red.append(f"F: {i}: слово-обвинение в факте (правило 17.12) — только цитатой с источником")
    for p in facts.get("photos", []):
        lic = str(p.get("license", ""))
        if re.search(r"\bNC\b|\bND\b|-NC|-ND", lic):
            red.append(f"F: фото {os.path.basename(p.get('file', ''))}: лицензия {lic} не свободная")
        if not p.get("author"):
            red.append(f"F: фото {os.path.basename(p.get('file', ''))}: нет автора")
    return red, {f["id"]: f for f in facts.get("facts", [])}


def check(d):
    """→ (отчёт dict, красные, жёлтые)."""
    facts, story = load_dir(d)
    red, yel = [], []
    fr, F = check_facts(facts)
    red += fr
    frame = load_frame(story.get("frame", ""))
    if not frame:
        red.append(f"S6: рамки «{story.get('frame')}» нет в library/cards")
        frame = {"beats": []}
    elif frame.get("status") not in OK_STATUS:
        red.append(f"S6: рамка {frame['id']} в статусе «{frame.get('status')}» — раскладке доступны только {sorted(OK_STATUS)}")
    B = story.get("beats", [])
    if not B:
        return {"red": ["пустая история"]}, ["пустая история"], []
    # длина и доли
    sp = [spoken(b["hy"]) for b in B]
    L = [letters(s) for s in sp]
    total = sum(L) or 1
    t0, acc = [], 0
    for n in L:
        t0.append(acc / total)
        acc += n
    sec = total / LETTERS_PER_SEC
    for i, b in enumerate(B):
        tag = f"{b['id']} ({b['role']})"
        for lang in ("hy", "ru"):
            n = len(words(b.get(lang, "")))
            if n > MAX_WORDS:
                red.append(f"S1: {tag}: {n} слов ({lang}) > {MAX_WORDS}")
        if b["role"] != "motto":
            if not b.get("facts"):
                red.append(f"S4: {tag}: нет ссылки на факт")
            for fid in b.get("facts", []):
                if fid not in F:
                    red.append(f"S4: {tag}: факта {fid} нет в facts.json")
                elif F[fid].get("type") == "человек" and F[fid].get("named"):
                    red.append(f"S12: {tag}: факт {fid} называет людей — в сценарий нельзя")
        nums = {int(x) for x in re.findall(r"\d+", b.get("hy", ""))}
        known = {int(n) for fid in b.get("facts", []) if fid in F for n in F[fid].get("numbers", []) if str(n).isdigit()}
        for n in nums - known:
            red.append(f"S5: {tag}: число {n} не из фактов фразы")
        if BLAME.search(b.get("hy", "") + " " + b.get("ru", "")):
            red.append(f"S11: {tag}: слово-обвинение (правило 17.12)")
        if CONNECT_BAD.search(b.get("ru", "") + " " + b.get("hy", "")):
            red.append(f"S8: {tag}: «и потом» — цепочка списком; нужна связка «но / поэтому»")
    for k, name in ((0, "первая"), (-1, "последняя")):
        if QUESTION.search(B[k]["hy"]) or QUESTION.search(B[k]["ru"]):
            red.append(f"S2: {name} фраза — вопрос (правило 10.12: без вопросов в начале и конце)")
    # порядок ролей по рамке
    roles = [b["role"] for b in B]
    want = [x["role"] for x in frame.get("beats", [])]
    pos = -1
    for r in roles:
        if r not in want:
            red.append(f"S6: роль «{r}» не из рамки {story.get('frame')}")
            continue
        j = want.index(r)
        if j < pos:
            red.append(f"S6: роль «{r}» не на своём месте (порядок рамки: {' → '.join(want)})")
        pos = max(pos, j)
    for x in frame.get("beats", []):
        if x["role"] not in roles:
            red.append(f"S6: в истории нет роли «{x['role']}» рамки")
    if roles and roles[-1] != "motto" and "motto" in want:
        red.append("S6: девиз «Չկա, բայց կա» должен быть последним")
    # крючок
    hook = next((b for b in B if b["role"] == "hook"), None)
    if hook:
        if not re.search(r"\d", hook["hy"]):
            red.append("S3: в крючке нет числа")
        places = [F[f] for f in hook.get("facts", []) if f in F and F[f].get("type") == "место"]
        if not places:
            red.append("S3: крючок не ссылается на факт-место")
        elif not any(p.get("place_hy", "\0")[:5] in hook["hy"] for p in places):
            yel.append("S3: место факта не найдено в армянском тексте крючка (проверь склонение)")
    # связки
    cmin = next((x.get("min", 0) for x in frame.get("beats", []) if x["role"] == "chain"), 0)
    conn = sum(1 for b in B[1:] if CONNECT_GOOD.search(b.get("ru", "")) or CONNECT_GOOD.search(b.get("hy", "")))
    if conn < cmin:
        red.append(f"S8: связок «но / поэтому» {conn} < {cmin}")
    # поворот
    turn_i = next((i for i, b in enumerate(B) if b["role"] == "turn"), None)
    turn_at = t0[turn_i] if turn_i is not None else None
    if turn_at is not None:
        if not TURN_SOFT[0] <= turn_at <= TURN_SOFT[1]:
            red.append(f"S7: поворот на {turn_at:.0%} текста — нужно {TURN[0]:.0%}–{TURN[1]:.0%}")
        elif not TURN[0] <= turn_at <= TURN[1]:
            yel.append(f"S7: поворот на {turn_at:.0%} — в мягких рамках, цель {TURN[0]:.0%}–{TURN[1]:.0%}")
    # раскрытие
    rev_i = next((i for i, b in enumerate(B) if b["role"] == "reveal"), None)
    if rev_i is not None:
        rv = B[rev_i]
        if hook and rv.get("closes") != hook["id"]:
            red.append("S9: раскрытие не закрывает крючок (closes ≠ id крючка)")
        if turn_i is not None and rev_i < turn_i:
            red.append("S9: раскрытие раньше поворота")
        if hook and not set(rv.get("facts", [])) & set(hook.get("facts", [])):
            yel.append("S9: у раскрытия и крючка нет общего факта — проверь, что загадка правда закрыта")
    # угол
    ang = (story.get("angle") or {}).get("fact")
    if ang not in F:
        red.append("S13: угол истории (angle.fact) не найден в фактах")
    else:
        if F[ang].get("surprise", 0) < 2:
            red.append(f"S13: угол {ang}: неожиданность {F[ang].get('surprise')} < 2 — не стоит целого ролика")
        if hook and ang not in hook.get("facts", []):
            red.append(f"S13: угол {ang} не в крючке")
        if rev_i is not None and ang not in B[rev_i].get("facts", []):
            yel.append(f"S13: угол {ang} не вернулся в раскрытии")
    # длина
    lo, hi = story.get("target_sec") or TARGET
    if not lo <= sec <= hi:
        (red if not lo - 2 <= sec <= hi + 2 else yel).append(f"S10: голос ≈ {sec:.1f} с, цель {lo:g}–{hi:g} с")
    t, timeline = 0.0, []
    for b, n, s in zip(B, L, sp):
        dur = n / LETTERS_PER_SEC
        timeline.append({"id": b["id"], "role": b["role"], "start": round(t, 2), "end": round(t + dur, 2),
                         "letters": n, "spoken": s, "ru": b["ru"]})
        t += dur
    rep = {"name": story.get("name"), "frame": story.get("frame"), "voice_sec_est": round(sec, 1),
           "turn_at": None if turn_at is None else round(turn_at, 3), "connectors": conn,
           "timeline": timeline, "red": red, "yellow": yel, "verdict": "red" if red else ("yellow" if yel else "green")}
    return rep, red, yel


def vo_txt(d):
    """story.json → content/vo/<имя>.txt в разметке vo_phrases (пауза 0: голос одним куском, тишину не вставляем)."""
    _f, story = load_dir(d)
    tone = {"hook": "утверждение", "turn": "с нажимом", "reveal": "тепло", "motto": "тихо"}
    lines = [f"# {story['name']} — из content/studio/{story['name']}/story.json (tools/studio_story.py vo-txt). Править story.json, не здесь.",
             f"# Армянский: {story.get('hy_status', '')}"]
    lines += [f"{b['hy']} || 0 || {tone.get(b['role'], 'утверждение')}" for b in story["beats"]]
    p = os.path.join(REPO, "content", "vo", f"{story['name']}.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return p


def retell_request(d):
    _f, story = load_dir(d)
    hy = " ".join(b["hy"] for b in story["beats"])
    txt = ("Ты обычный зритель TikTok из Еревана. Ниже — полный текст закадрового голоса короткого ролика (армянский).\n"
           "Прочитай один раз и ответь СТРОГО в формате трёх строк, по-русски:\n"
           "1) ОДНА удивительная вещь из ролика — одной фразой.\n"
           "2) Что ты расскажешь другу про этот ролик — одной фразой.\n"
           "3) Где стало скучно — номер фразы или «нигде».\n\n"
           + "\n".join(f"{i}. {b['hy']}" for i, b in enumerate(story["beats"], 1)) + f"\n\nЦеликом: {hy}\n")
    p = os.path.join(d, "retell-request.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(txt)
    return p


def retell_check(d, answer_path):
    """Ответ зрителя → retell.json. Зелёный: в строке 1 есть ≥ min_groups групп ключевых слов и нет слов «не о том»."""
    _f, story = load_dir(d)
    r = story.get("retell") or {}
    with open(answer_path, encoding="utf-8") as f:
        ans = f.read()
    first = next((l for l in ans.splitlines() if l.strip()), "")
    m = re.search(r"^\s*1\)?\s*(.*)$", ans, re.M)
    if m:
        first = m.group(1)
    low = first.lower()
    hits = [g for g in r.get("keywords", []) if any(k.lower() in low for k in g)]
    wrong = [w for w in r.get("wrong_if", []) if w.lower() in low and not hits]
    ok = len(hits) >= r.get("min_groups", 1) and not wrong
    rec = {"answer_first": first.strip(), "expect": r.get("expect_ru"), "groups_hit": len(hits), "wrong": wrong,
           "verdict": "green" if ok else "red",
           "note": "" if ok else "зритель запомнил не то — сценарий назад (АРХИТЕКТУРА §3.2)"}
    with open(os.path.join(d, "retell.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


def sheet(d, out=None):
    """Лист истории: полоса времени по фразам (цвет — роль), поворот, армянский и смысл. DejaVu Sans (армянский + кириллица)."""
    from PIL import Image, ImageDraw, ImageFont
    rep, _r, _y = check(d)
    _f, story = load_dir(d)
    fp = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial Unicode.ttf",
                           "/System/Library/Fonts/Supplemental/Arial Unicode.ttf") if os.path.exists(p)), None)
    font = (lambda s: ImageFont.truetype(fp, s)) if fp else (lambda s: ImageFont.load_default())
    col = {"hook": (214, 69, 65), "chain": (90, 110, 140), "turn": (230, 160, 30), "fallout": (150, 120, 90),
           "reveal": (60, 150, 90), "motto": (40, 40, 40)}
    W, row = 1800, 74
    H = 230 + row * len(rep["timeline"]) + 60
    im = Image.new("RGB", (W, H), (246, 241, 230))
    g = ImageDraw.Draw(im)
    g.text((40, 28), f"{story['name']} · рамка {story['frame']} · голос ≈ {rep['voice_sec_est']} с · поворот {rep['turn_at']:.0%} · "
                     f"{rep['verdict'].upper()}", font=font(30), fill=(20, 20, 20))
    g.text((40, 70), "угол: " + (story.get("angle") or {}).get("one_line_ru", ""), font=font(22), fill=(60, 60, 60))
    total = rep["timeline"][-1]["end"] or 1
    x0, x1, y = 40, W - 40, 120
    for t in rep["timeline"]:
        a = x0 + (x1 - x0) * t["start"] / total
        b = x0 + (x1 - x0) * t["end"] / total
        g.rectangle([a, y, b - 2, y + 50], fill=col.get(t["role"], (120, 120, 120)))
        g.text((a + 6, y + 14), t["id"], font=font(20), fill=(255, 255, 255))
    for frac in (0.55, 0.65):
        xx = x0 + (x1 - x0) * frac
        g.line([xx, y - 8, xx, y + 58], fill=(0, 0, 0), width=2)
    g.text((x0 + (x1 - x0) * 0.55, y + 58), "окно поворота 55–65 %", font=font(16), fill=(0, 0, 0))
    y = 220
    for t, b in zip(rep["timeline"], story["beats"]):
        g.rectangle([40, y + 6, 52, y + row - 12], fill=col.get(t["role"], (120, 120, 120)))
        g.text((66, y), f"{t['start']:5.1f}–{t['end']:4.1f} с  {t['role']:<8} {b['hy']}", font=font(24), fill=(20, 20, 20))
        g.text((66, y + 34), b["ru"], font=font(19), fill=(90, 90, 90))
        y += row
    g.text((40, H - 46), "красные: " + ("; ".join(rep["red"]) or "нет") + "   ·   жёлтые: " + ("; ".join(rep["yellow"]) or "нет"),
           font=font(18), fill=(150, 30, 30) if rep["red"] else (30, 110, 50))
    out = out or os.path.join(d, "story-sheet.png")
    im.save(out)
    return out


def main(argv):
    if len(argv) < 3 or argv[1] not in ("check", "vo-txt", "retell-request", "retell-check", "sheet"):
        print(__doc__)
        return 2
    cmd, d = argv[1], argv[2]
    if cmd == "check":
        rep, red, yel = check(d)
        with open(os.path.join(d, "story-check.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        for t in rep.get("timeline", []):
            print(f"{t['start']:5.1f}–{t['end']:5.1f} с  {t['role']:<8} {t['ru']}")
        for e in red:
            print("  ✗ " + e)
        for e in yel:
            print("  ~ " + e)
        print(f"история: {rep.get('verdict')} · голос ≈ {rep.get('voice_sec_est')} с · поворот {rep.get('turn_at')}")
        return 3 if red else 0
    if cmd == "vo-txt":
        print(vo_txt(d))
        return 0
    if cmd == "retell-request":
        print(retell_request(d))
        return 0
    if cmd == "retell-check":
        if len(argv) < 4:
            print("нужен файл ответа")
            return 2
        rec = retell_check(d, argv[3])
        print(json.dumps(rec, ensure_ascii=False))
        return 0 if rec["verdict"] == "green" else 3
    if cmd == "sheet":
        print(sheet(d))
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
