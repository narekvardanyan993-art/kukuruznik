#!/usr/bin/env python3
"""Проверки ролика-образца (уровень шаблона музея, свои пороги для рекламы заведений):

  1. формат: 1080×1920, 60 к/с, H.264 yuv420p, AAC; длина по сцене; копия для телефона ≤ 15 МБ.
  2. громкость: −14 LUFS ±1 (как у роликов музея с голосом), истинный пик ≤ −1,0 dBTP;
     голос над музыкой ≥ 8 dB (RMS стемов на фразах), если голос есть.
  3. безопасный кадр и «ничего не обрезано»: тот же ролик, отрисованный только текстом (чёрным по белому,
     20 к/с, out/.tmp/<имя>-audit.mp4) — каждый тёмный пиксель в зоне Reels/TikTok:
     x 110–970, y 270–1440; на высоте кнопок (y 820–1440) не правее 840; у края кадра — ничего.
  4. плавность по готовому mp4 (каждый кадр 60 к/с, 270×480, средняя разница соседних кадров):
     повтор кадра посреди движения (рывок) — красное; скачок разницы > 5× соседей без стыка — красное;
     «мёртвый» кадр (ничего не движется) дольше 0,7 с — красное.

  python3 tools/check.py scenes/A.json   → out/<имя>-check.json, код 1 — есть красное
"""
import json, os, re, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))
sys.path.insert(0, HERE)
from compile import SAFE, compile_scene  # noqa: E402

FF = os.path.join(REPO, "_bin", "ffmpeg")
FP = os.path.join(REPO, "_bin", "ffprobe")
OUT = os.path.join(ROOT, "out")
TMP = os.path.join(OUT, ".tmp")


def probe(f):
    r = subprocess.run([FP, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,sample_rate",
                        "-show_entries", "format=duration,size", "-of", "json", f], capture_output=True, text=True)
    return json.loads(r.stdout)


def frames(f, w, h, fps=None):
    vf = f"scale={w}:{h}:flags=area,format=gray" + (f",fps={fps}" if fps else "")
    raw = subprocess.run([FF, "-v", "error", "-i", f, "-vf", vf, "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w)


def pcm(f):
    raw = subprocess.run([FF, "-v", "error", "-i", f, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def loud(f):
    err = subprocess.run([FF, "-hide_banner", "-nostats", "-i", f, "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    s = err[err.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s).group(1))
    return I, tp


def main():
    sc = json.load(open(sys.argv[1]))
    name = sc["name"]
    props, events, shots, _ = compile_scene(sc)
    dur = props["dur"]
    red, info = [], {}
    mp4 = os.path.join(OUT, f"{name}.mp4")
    ph = os.path.join(OUT, f"{name}-phone.mp4")

    # 1. формат
    for f, tag in ((mp4, "мастер"), (ph, "телефон")):
        P = probe(f)
        v = next(s for s in P["streams"] if s["codec_type"] == "video")
        au = [s for s in P["streams"] if s["codec_type"] == "audio"]
        num, den = map(int, v["r_frame_rate"].split("/"))
        d = float(P["format"]["duration"])
        mb = int(P["format"]["size"]) / 1024 / 1024
        info[tag] = {"size": [v["width"], v["height"]], "fps": num / den, "codec": v["codec_name"], "pix": v["pix_fmt"],
                     "audio": au[0]["codec_name"] if au else None, "dur": round(d, 2), "mb": round(mb, 2)}
        if (v["width"], v["height"]) != (1080, 1920): red.append(f"{tag}: размер {v['width']}×{v['height']}")
        if abs(num / den - 60) > 0.01: red.append(f"{tag}: {num / den:.2f} к/с, нужно 60")
        if v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p": red.append(f"{tag}: {v['codec_name']} {v['pix_fmt']}")
        if not au or au[0]["codec_name"] != "aac": red.append(f"{tag}: нет звука AAC")
        if abs(d - dur) > 0.15: red.append(f"{tag}: длина {d:.2f} с, по сцене {dur:.2f}")
    if info["телефон"]["mb"] > 15.0: red.append(f"телефон: {info['телефон']['mb']} МБ > 15")
    lo, hi = sc.get("len_range", [15, 20] if sc.get("voice") else [12, 15])
    if not lo <= dur <= hi: red.append(f"длина {dur:.2f} с вне {lo}–{hi} с")

    # 2. громкость
    I, tp = loud(mp4)
    info["loudness"] = {"I_LUFS": I, "true_peak_dBFS": tp}
    if abs(I + 14) > 1.0: red.append(f"громкость {I} LUFS, цель −14 ±1")
    if tp > -1.0: red.append(f"пик {tp} dBTP > −1,0")
    aj = os.path.join(TMP, f"{name}-audio.json")
    A = json.load(open(aj)) if os.path.exists(aj) else {}
    if A.get("voice"):
        mus, vo = pcm(A["stems"][0]), pcm(A["stems"][1])
        gaps = []
        for p in A["voice"]:
            a, b = int((p["at"] + 0.05) * 48000), int((p["at"] + p["to"] - p["from"] - 0.05) * 48000)
            rv = np.sqrt(np.mean(vo[a:b] ** 2) + 1e-12)
            rm = np.sqrt(np.mean(mus[a:b] ** 2) + 1e-12)
            gaps.append(round(float(20 * np.log10(rv / rm)), 1))
        info["voice_over_music_dB"] = gaps
        if min(gaps) < 8: red.append(f"голос над музыкой {min(gaps)} dB < 8 (фраза {gaps.index(min(gaps))})")

    # 3. безопасный кадр по ролику «только текст»
    au = os.path.join(TMP, f"{name}-audit.mp4")
    F = frames(au, 540, 960)
    k = 0.5
    zone_bad = []
    ys, xs = np.mgrid[0:960, 0:540]
    allowed = (xs >= SAFE["x0"] * k) & (xs <= SAFE["x1"] * k) & (ys >= SAFE["y0"] * k) & (ys <= SAFE["y1"] * k)
    allowed &= ~((ys >= SAFE["band_y"] * k) & (xs > SAFE["band_x1"] * k))
    for i, fr in enumerate(F):
        dark = fr < 140
        out = dark & ~allowed
        n = int(out.sum())
        if n > 6:
            yy, xx = np.nonzero(out)
            zone_bad.append({"t": round(i / 20, 2), "px": n, "box": [int(xx.min() / k), int(yy.min() / k), int(xx.max() / k), int(yy.max() / k)]})
    ink = [int((fr < 140).sum()) for fr in F]
    info["zone"] = {"frames": len(F), "bad_frames": len(zone_bad), "first": zone_bad[:5], "text_frames": int(sum(1 for x in ink if x > 50))}
    if zone_bad: red.append(f"текст вне безопасного кадра: {len(zone_bad)} кадров, первый {zone_bad[0]}")
    if len(F) < dur * 20 - 3: red.append("проверка зоны: ролик «только текст» короче сцены")

    # 4. плавность
    G = frames(mp4, 270, 480).astype(np.int16)
    d = np.abs(np.diff(G, axis=0)).mean(axis=(1, 2))   # d[i] = кадр i+1 против i
    fps = 60
    stut, jumps = [], []
    for i in range(2, len(d) - 2):
        if d[i] < 0.02 and d[i - 1] > 0.25 and d[i + 1] > 0.25:
            stut.append(round((i + 1) / fps, 3))
        nb = np.median(np.r_[d[max(0, i - 4):i], d[i + 1:i + 5]])
        if d[i] > 3.0 and d[i] > 5 * max(nb, 0.2):
            jumps.append({"t": round((i + 1) / fps, 3), "d": round(float(d[i]), 2), "around": round(float(nb), 2)})
    still, run_, longest = [], 0, (0, 0)
    for i, x in enumerate(d):
        run_ = run_ + 1 if x < 0.03 else 0
        if run_ > longest[0]:
            longest = (run_, i)
    info["smooth"] = {"frames": len(G), "median_diff": round(float(np.median(d)), 3), "repeat_in_motion": stut[:10],
                      "jumps": jumps[:10], "longest_still_s": round(longest[0] / fps, 2), "longest_still_at": round(longest[1] / fps, 2)}
    if stut: red.append(f"рывок: повтор кадра в движении на {stut[:5]} с")
    if jumps: red.append(f"скачок кадра: {jumps[:3]}")
    if longest[0] / fps > 0.7: red.append(f"мёртвый кадр {longest[0] / fps:.2f} с (до {longest[1] / fps:.2f} с)")

    # 5. звук на каждое появление (из той же разметки)
    info["sounds"] = len(events)
    gaps = [round(b["t"] - a["t"], 2) for a, b in zip(events, events[1:])]
    info["max_sound_gap"] = max(gaps) if gaps else None

    verdict = "green" if not red else "red"
    rep = {"name": name, "verdict": verdict, "red": red, **info}
    json.dump(rep, open(os.path.join(OUT, f"{name}-check.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4000])
    print("ПРОВЕРКИ:", "ЗЕЛЁНЫЕ" if verdict == "green" else "КРАСНЫЕ — " + "; ".join(red))
    sys.exit(0 if verdict == "green" else 1)


if __name__ == "__main__":
    main()
