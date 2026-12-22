#!/usr/bin/env python3
"""R14-6 «свайп: направление и яркость» (Duet A, 22.12.2026).

Whip-pan rule (No Film School «How to Do a Whip Pan»): both halves of a swipe move
the same way at a close speed, and brightness at the join matches.

For every hard change of picture (cut) in an mp4:
  * dx before / after = median horizontal motion (phase correlation) over WIN s
    on each side, in % of frame width per frame;
  * swipe = |dx| >= SWIPE_MIN on at least one side (else plain cut: only info);
  * direction: both sides moving and same sign -> ok; opposite sign -> red;
    one side static -> yellow («полсвайпа»);
  * speed match: ratio of |dx| (both moving) < 0.5 -> yellow;
  * luma: |mean luma (0..1) of WIN before - WIN after| <= 0.15 ok, <= 0.25 yellow, else red;
  * spacing: two swipes closer than 8 s -> yellow.
Plain cuts with luma jump > 0.25 are reported as info «скачок яркости на склейке».

Usage: swipe_dir.py video.mp4 [--swipes 7.0,9.03] [--json out.json] [--sheet out.jpg]
"""
import argparse
import json
import subprocess
import sys

import cv2
import numpy as np

W, H = 180, 320
WIN = 0.10          # s each side
SWIPE_MIN = 1.5     # % width per frame
LUMA_OK, LUMA_RED = 0.15, 0.25
SPACING = 8.0
CUT_Z = 6.0         # diff peak: z-score over local median


def read_frames(path):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", path],
                           capture_output=True, text=True, check=True).stdout.strip()
    num, den = probe.split("/")
    fps = float(num) / float(den)
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H}", "-f", "rawvideo",
           "-pix_fmt", "gray", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32) / 255.0
    return fr, fps


def motion_dx(frames):
    """Horizontal shift t-1 -> t in % width/frame (positive = picture moves right)."""
    win = cv2.createHanningWindow((W, H), cv2.CV_32F)
    out = np.zeros(len(frames), np.float32)
    resp = np.zeros(len(frames), np.float32)
    for t in range(1, len(frames)):
        a = cv2.GaussianBlur(frames[t - 1], (0, 0), 1.5)
        b = cv2.GaussianBlur(frames[t], (0, 0), 1.5)
        (dx, dy), r = cv2.phaseCorrelate(a, b, win)
        out[t] = dx / W * 100.0
        resp[t] = r
    return out, resp


def frame_diff(frames, dx=None):
    """Mean abs diff t-1 -> t after compensating the measured horizontal shift,
    so a fast slide inside one plan is not taken for a change of picture."""
    d = np.zeros(len(frames), np.float32)
    for t in range(1, len(frames)):
        a, b = frames[t - 1], frames[t]
        raw = float(np.abs(b - a).mean())
        if dx is not None and abs(dx[t]) > 0.2:
            px = dx[t] * W / 100.0
            m = np.float32([[1, 0, px], [0, 1, 0]])
            a2 = cv2.warpAffine(a, m, (W, H), borderMode=cv2.BORDER_REFLECT)
            lo, hi = int(abs(px)) + 1, W - int(abs(px)) - 1
            comp = float(np.abs(b[:, lo:hi] - a2[:, lo:hi]).mean()) if hi > lo + 10 else raw
            raw = min(raw, comp)
        d[t] = raw
    return d


def find_cuts(diff, fps):
    cuts = []
    n = len(diff)
    half = int(fps * 0.5)
    for t in range(1, n):
        lo, hi = max(1, t - half), min(n, t + half + 1)
        loc = np.delete(diff[lo:hi], t - lo)
        med = float(np.median(loc)) if len(loc) else 0.0
        mad = float(np.median(np.abs(loc - med))) + 1e-3 if len(loc) else 1e-3
        if diff[t] > 0.04 and (diff[t] - med) / mad > CUT_Z and diff[t] == diff[lo:hi].max():
            if not cuts or t - cuts[-1] > fps * 0.25:
                cuts.append(t)
    return cuts


def side(dx, resp, idx):
    idx = [i for i in idx if 0 < i < len(dx)]
    if not idx:
        return 0.0
    v = np.array([dx[i] for i in idx if resp[i] > 0.03])
    return float(np.median(v)) if len(v) else 0.0


def judge(t, frames, dx, resp, fps):
    k = max(2, int(round(WIN * fps)))
    before = side(dx, resp, range(t - k, t))        # moves inside plan A (t-k..t-1)
    after = side(dx, resp, range(t + 1, t + 1 + k))  # moves inside plan B
    la = float(frames[max(0, t - k):t].mean())
    lb = float(frames[t:t + k].mean())
    dl = abs(la - lb)
    mov_a, mov_b = abs(before) >= SWIPE_MIN, abs(after) >= SWIPE_MIN
    rec = {"t": round(t / fps, 2), "frame": t, "dx_before": round(before, 2),
           "dx_after": round(after, 2), "luma_before": round(la, 3),
           "luma_after": round(lb, 3), "luma_jump": round(dl, 3)}
    if not (mov_a or mov_b):
        rec["kind"] = "cut"
        rec["level"] = "ok"
        rec["why"] = "склейка" + (" (скачок яркости %.2f)" % dl if dl > LUMA_RED else "")
        return rec
    rec["kind"] = "swipe"
    why, level = [], "ok"

    def up(lv):
        order = {"ok": 0, "yellow": 1, "red": 2}
        return lv if order[lv] > order[level] else level

    if mov_a and mov_b:
        if np.sign(before) != np.sign(after):
            level = up("red"); why.append("направление разное")
        else:
            r = min(abs(before), abs(after)) / max(abs(before), abs(after))
            if r < 0.5:
                level = up("yellow"); why.append("скорость разная ×%.1f" % (1 / r))
    else:
        level = up("yellow"); why.append("полсвайпа (движется только %s)" % ("A" if mov_a else "B"))
    if dl > LUMA_RED:
        level = up("red"); why.append("яркость %.2f > %.2f" % (dl, LUMA_RED))
    elif dl > LUMA_OK:
        level = up("yellow"); why.append("яркость %.2f > %.2f" % (dl, LUMA_OK))
    rec["level"] = level
    rec["why"] = "; ".join(why) or "ок"
    return rec


def analyse(path, swipes=None):
    frames, fps = read_frames(path)
    dx, resp = motion_dx(frames)
    diff = frame_diff(frames, dx)
    if swipes:
        cuts = []
        for s in swipes:   # nearest diff peak within ±0.15 s
            c = int(round(s * fps))
            lo, hi = max(1, c - int(0.15 * fps)), min(len(diff), c + int(0.15 * fps) + 1)
            cuts.append(lo + int(np.argmax(diff[lo:hi])))
    else:
        cuts = find_cuts(diff, fps)
    recs = [judge(t, frames, dx, resp, fps) for t in cuts]
    if swipes:
        for r in recs:
            r["kind"] = "swipe"
    last = None
    for r in recs:
        if r["kind"] != "swipe":
            continue
        if last is not None and r["t"] - last < SPACING:
            if r["level"] == "ok":
                r["level"] = "yellow"
            r["why"] = (r["why"] + "; " if r["why"] != "ок" else "") + "свайп через %.1f с < 8" % (r["t"] - last)
        last = r["t"]
    worst = "ok"
    for r in recs:
        if r["kind"] == "swipe" and r["level"] == "red":
            worst = "red"
        elif r["kind"] == "swipe" and r["level"] == "yellow" and worst == "ok":
            worst = "yellow"
    return {"file": path, "fps": fps, "frames": len(frames), "cuts": recs,
            "swipes": sum(r["kind"] == "swipe" for r in recs), "gate": worst}, frames


def sheet(res, frames, out):
    rows = []
    fps = res["fps"]
    col = {"ok": (90, 170, 90), "yellow": (40, 200, 230), "red": (50, 50, 220)}
    for r in res["cuts"]:
        if r["kind"] != "swipe":
            continue
        t = r["frame"]
        k = max(2, int(round(WIN * fps)))
        idx = [max(0, t - k), t - 1, t, min(len(frames) - 1, t + k)]
        tiles = [cv2.cvtColor((frames[i] * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR) for i in idx]
        row = np.hstack(tiles)
        row = cv2.copyMakeBorder(row, 46, 4, 4, 4, cv2.BORDER_CONSTANT, value=col[r["level"]])
        txt = "%.2fs dx %+.1f/%+.1f L %.2f %s" % (r["t"], r["dx_before"], r["dx_after"], r["luma_jump"], r["level"])
        cv2.putText(row, txt, (6, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)
        rows.append(row)
    if not rows:
        rows = [np.full((100, 4 * W + 8, 3), 240, np.uint8)]
    cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--swipes", default="")
    ap.add_argument("--json")
    ap.add_argument("--sheet")
    a = ap.parse_args(argv)
    sw = [float(x) for x in a.swipes.split(",") if x.strip()] or None
    res, frames = analyse(a.video, sw)
    for r in res["cuts"]:
        print("%7.2f %-5s %-6s dx %+5.1f/%+5.1f  L %.2f  %s" % (
            r["t"], r["kind"], r["level"], r["dx_before"], r["dx_after"], r["luma_jump"], r["why"]))
    print("R14-6:", res["gate"], "| swipes", res["swipes"], "| cuts", len(res["cuts"]))
    if a.json:
        json.dump(res, open(a.json, "w"), ensure_ascii=False, indent=1)
    if a.sheet:
        sheet(res, frames, a.sheet)
    return 0 if res["gate"] != "red" else 1


if __name__ == "__main__":
    sys.exit(main())

