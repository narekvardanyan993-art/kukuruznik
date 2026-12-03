#!/usr/bin/env python3
"""Сцена (scenes/<имя>.json) → слои для Remotion (абсолютные секунды и пиксели) + звуковые события.

Одна правда: картинка и звук строятся из одного списка слоёв, поэтому у каждого появления есть свой звук.
Время — в долях такта музыки (`beats` у плана), стыки планов всегда на долю.
Раскладка — по безопасному кадру Reels/TikTok (SAFE ниже), текст сам не выходит за поля.

  python3 tools/compile.py scenes/A.json   → печатает план (секунды, кадры, фразы голоса)
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))

W, H = 1080, 1920
# Безопасный кадр (те же числа, что у шаблона музея content/remotion/zone.mjs, tiktok-2026):
# текст x 110–970, y 270–1440; на высоте кнопок справа (y 820–1440) — не правее 840.
SAFE = {"x0": 110, "x1": 970, "y0": 270, "y1": 1440, "band_y": 820, "band_x1": 840}
CARD_BOTTOM = 1660

SFX = {   # тип события → файл content/sfx/ и громкость (dB); всё мягкое, без свиста (как R23 шаблона: ≤ −22 dB…)
    "card": ("paper_card-1.mp3", -21),
    "pop": ("pop_soft-ui.mp3", -23),
    "drop": ("pop_drop-1.mp3", -22),
    "drop2": ("pop_drop-2.mp3", -22),
    "tick": ("tick_2.mp3", -25),
    "tap": ("click_tap.mp3", -19),
    "sheet": ("paper_slide-2.mp3", -23),
}


def lines_h(n, size, lh=1.12):
    return n * size * (lh + 0.20)


def compile_scene(sc):
    fps = sc.get("fps", 60)
    period = sc["beat"]
    B = sc["brand"]
    shots = sc["shots"]
    t = 0.0
    for s in shots:
        s["at"] = round(t, 4)
        s["dur"] = round(s["beats"] * period, 4)
        t += s["dur"]
    dur = round(t, 4)
    layers, events, notes = [], [], []

    def ev(time, kind, src):
        events.append({"t": round(time, 3), "type": kind, "src": src})

    def text(id_, x, y, w, lines, size, t0, font="serif", color=None, align="left", on="cream", weight=None, stagger=None, track=None, sound=True):
        L = {"type": "text", "id": id_, "t": t0, "x": x, "y": y, "w": w, "align": align, "size": size,
             "font": font, "color": color or B["ink"], "lines": lines, "on": on}
        if weight: L["weight"] = weight
        if stagger: L["stagger"] = stagger
        if track: L["track"] = track
        layers.append(L)
        if sound:
            ev(t0, "pop", id_)
        return y + lines_h(len(lines), size)

    def top_text(s, i, t0, on="cream"):
        """Кикер (фишка) + заголовок + подзаголовок сверху. Возвращает низ блока."""
        y = SAFE["y0"] + 20
        if s.get("kicker"):
            layers.append({"type": "chip", "id": f"s{i}-kick", "t": t0, "x": SAFE["x0"], "y": y, "text": s["kicker"],
                           "tone": "accent" if on == "photo" else "glass", "size": 28})
            ev(t0, "pop", f"s{i}-kick")
            y += 28 * 2.0 + 22
        size = s.get("size", 92)
        y = text(f"s{i}-title", SAFE["x0"], y, SAFE["x1"] - SAFE["x0"], s["title"], size, t0 + 0.1,
                 color=B["cream"] if on == "photo" else B["ink"], on=on, sound=not s.get("kicker"))
        if s.get("sub"):
            y = text(f"s{i}-sub", SAFE["x0"], y + 4, SAFE["x1"] - SAFE["x0"], s["sub"], s.get("sub_size", 42), t0 + 0.35,
                     font="sans", color=B["cream"] if on == "photo" else B.get("muted", B["ink"]), on=on, sound=False)
        return y

    def pic(id_, src, rect, t0, enter, s, r=46, rot=0, **kw):
        L = {"type": "pic", "id": id_, "t": t0, "src": "photos/" + src, "rect": rect, "r": r,
             "focus": s.get("focus", [0.5, 0.5]), "enter": enter, "exit": "sink", "rot": rot}
        L.update(kw)
        layers.append(L)
        if enter in ("rise", "pop", "morph"):
            ev(t0 + (0.12 if enter == "rise" else 0.05), "card" if enter != "pop" else "drop", id_)
        return L

    for i, s in enumerate(shots):
        at, end = s["at"], s["at"] + s["dur"]
        k = s["kind"]
        first = i == 0
        drift = lambda z0=1.0, z1=1.07: [[at, z0], [end + 0.5, z1]]
        if k == "hero":
            z = s.get("zoom", [1.25, 1.08, 1.0])
            zk = [[at, z[0]], [at + 0.9, z[1], "out"], [end, z[2]]]
            pic(f"s{i}-pic", s["src"], [0, 0, W, H], at, "none" if first else "fade", s, r=0, zk=zk, shade="top")
            if not first:
                ev(at, "card", f"s{i}-pic")
            top_text(s, i, at + (0.04 if first else 0.2), on="photo")
        elif k in ("card", "price"):
            y = top_text(s, i, at + 0.22)
            cy = max(int(y + 46), 520)
            rect = [90, cy, 900, CARD_BOTTOM - cy]
            if s.get("morph"):
                prev = next(L for L in reversed(layers) if L["type"] == "pic")
                prev["exit"] = "cut"
                prev["out"] = at
                z0 = prev["zk"][-1][1]
                pic(f"s{i}-pic", s["src"], rect, at, "morph", s, zk=[[at, z0], [at + 1.1, 1.04, "io"], [end + 0.5, 1.0]],
                    **{"from": prev["rect"] + [prev["r"]], "md": 0.95, "shade": prev.get("shade"), "shade_t": at})
            else:
                pic(f"s{i}-pic", s["src"], rect, at, "rise", s, zk=drift(*s.get("zoom", [1.0, 1.07])), float=2.5)
            if k == "price":
                b = s["badge"]
                layers.append({"type": "badge", "id": f"s{i}-badge", "t": at + 0.6, "cx": 790, "cy": cy + 40, "d": 250,
                               "big": b["big"], "small": b.get("small"), "rot": -7})
                ev(at + 0.62, "drop2", f"s{i}-badge")
        elif k == "duo":
            y = top_text(s, i, at + 0.22)
            cy = max(int(y + 50), 520)
            a, b = s["src"]
            pic(f"s{i}-a", a, [90, cy, 620, 720], at, "pop", s, rot=-3.2, rot0=-11, zk=drift(1.02, 1.08), float=3)
            pic(f"s{i}-b", b, [370, cy + 400, 620, 620], at + 0.55, "pop", s, rot=3.4, rot0=12, zk=drift(1.02, 1.1), float=3,
                focus=s.get("focus_b", [0.5, 0.5]))
        elif k == "trio":
            y = top_text(s, i, at + 0.22)
            cy = max(int(y + 46), 470)
            srcs, labels = s["src"], s.get("labels", [None, None, None])
            rects = [([80, cy, 560, 640], -3.5), ([440, cy + 190, 560, 600], 3.0), ([150, cy + 650, 620, 420], -1.5)]
            for j, ((rect, rot), src) in enumerate(zip(rects, srcs)):
                t0 = at + j * period
                pic(f"s{i}-c{j}", src, rect, t0, "pop", s, rot=rot, rot0=rot + (9 if j % 2 == 0 else -9),
                    zk=drift(1.03, 1.1), float=2.5, focus=(s.get("focus_list") or [[0.5, 0.5]] * 3)[j])
                if labels[j]:
                    layers.append({"type": "chip", "id": f"s{i}-l{j}", "t": t0 + 0.32, "x": rect[0] + 28, "y": rect[1] + 28,
                                   "text": labels[j], "size": 26})
                    ev(t0 + 0.32, "tick", f"s{i}-l{j}")
        elif k == "info":
            pic(f"s{i}-pic", s["src"], [90, 290, 900, 820], at, "rise", s, zk=drift(1.0, 1.07), float=2)
            y = 1150
            text(f"s{i}-date", SAFE["x0"], y, SAFE["band_x1"] - SAFE["x0"], [s["date"]], 84, at + 0.3)
            for j, (icon, txt) in enumerate(s.get("rows", [])):
                layers.append({"type": "row", "id": f"s{i}-r{j}", "t": at + 0.6 + 0.18 * j, "x": SAFE["x0"],
                               "y": 1286 + 74 * j, "icon": icon, "text": txt, "size": 36})
                ev(at + 0.6 + 0.18 * j, "tick", f"s{i}-r{j}")
        elif k == "end":
            layers.append({"type": "sheet", "id": f"s{i}-sheet", "t": at, "dur": 0.8})
            ev(at + 0.05, "sheet", f"s{i}-sheet")
            layers.append({"type": "logo", "id": f"s{i}-logo", "t": at + 0.35, "cx": 540, "cy": 610,
                           "hy": B["hy"], "lat": B["lat"], "kind": B["kind"]})
            ev(at + 0.38, "drop", f"s{i}-logo")
            text(f"s{i}-title", 240, 905, 600, s["title"], 60, at + 1.15, align="center")
            ct = at + 1.55
            layers.append({"type": "cta", "id": f"s{i}-cta", "t": ct, "cx": 540, "cy": 1105, "w": 560, "h": 120,
                           "text": s["cta"], "tap": ct + 1.05})
            ev(ct + 0.1, "card", f"s{i}-cta")
            ev(ct + 1.05, "tap", f"s{i}-cta-tap")
            for j, (icon, txt) in enumerate(s.get("rows", [])):
                layers.append({"type": "row", "id": f"s{i}-r{j}", "t": ct + 0.4 + 0.16 * j, "x": 540, "align": "center",
                               "y": 1206 + 72 * j, "icon": icon, "text": txt, "size": 34})
                ev(ct + 0.4 + 0.16 * j, "tick", f"s{i}-r{j}")
        else:
            raise SystemExit(f"план {i}: неизвестный вид {k}")

        # уход: всё, что пришло в этом плане, уходит на стыке со следующим
        if i + 1 < len(shots):
            nxt = shots[i + 1]
            nat = at + s["dur"]
            for L in layers:
                if L.get("_shot") is None:
                    L["_shot"] = i
            for L in layers:
                if L["_shot"] != i or L.get("out") is not None:
                    continue
                if nxt["kind"] == "end":        # лист поднимается снизу и накрывает: картинке уходить не надо
                    L["out"] = nat + 0.9 if L["type"] == "pic" else nat - 0.05
                    if L["type"] == "pic":
                        L["exit"] = "cut"
                elif nxt.get("morph") and L["type"] == "pic":
                    pass                         # перетекает в карточку следующего плана (out ставит morph)
                else:
                    L["out"] = nat - 0.1 if L["type"] != "pic" else nat + 0.02
    for L in layers:
        L.pop("_shot", None)
    events.sort(key=lambda e: e["t"])
    # события ближе 0,09 с друг к другу сливаются (два звука разом звучат как щелчок)
    merged = []
    for e in events:
        if merged and e["t"] - merged[-1]["t"] < 0.09:
            continue
        merged.append(e)
    props = {"fps": fps, "dur": dur, "brand": B, "layers": layers}
    last = shots[-1]
    if last["kind"] == "end":
        # медленный наезд на финальный лист: от момента, когда сел лист, до конца ролика (+5 %, к центру блока)
        props["push"] = {"t0": last["at"] + 0.8, "t1": dur, "s": 1.05, "cx": 540, "cy": 900}
    return props, merged, shots, notes


def main():
    sc = json.load(open(sys.argv[1]))
    props, events, shots, notes = compile_scene(sc)
    for s in shots:
        print(f"{s['at']:6.2f}–{s['at'] + s['dur']:6.2f}  {s['kind']:6} {s.get('title') or s.get('date') or ''}")
    print("длина", props["dur"], "с; слоёв", len(props["layers"]), "; звуков", len(events))


if __name__ == "__main__":
    main()
