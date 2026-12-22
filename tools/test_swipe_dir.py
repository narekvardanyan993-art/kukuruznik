"""Tests for R14-6 swipe_dir (synthetic ffmpeg clips + optional real previews)."""
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import swipe_dir as sd  # noqa: E402

FPS = 30
CW, CH = 360, 640
rng = np.random.default_rng(7)


def texture(base, seed):
    r = np.random.default_rng(seed)
    img = r.random((CH // 8, CW // 8)) * 0.5
    img = np.kron(img, np.ones((8, 8)))
    yy, xx = np.mgrid[0:CH, 0:CW]
    img = img + 0.25 * np.sin(xx / 23.0 + seed) * np.cos(yy / 31.0)
    return np.clip(base + img - img.mean(), 0, 1)


def write(path, frames):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
                          "-s", f"{CW}x{CH}", "-r", str(FPS), "-i", "-", "-pix_fmt", "yuv420p",
                          "-c:v", "libx264", "-crf", "16", path], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write((np.clip(f, 0, 1) * 255).astype(np.uint8).tobytes())
    p.stdin.close()
    p.wait()


def shift(img, dx):
    return np.roll(img, int(round(dx)), axis=1)


def clip(dir_a, dir_b, la=0.5, lb=0.5, speed=12, cut_at=30, n=60, seeds=(1, 2)):
    A, B = texture(la, seeds[0]), texture(lb, seeds[1])
    fr = []
    for i in range(n):
        if i < cut_at:
            k = max(0, i - (cut_at - 8))
            fr.append(shift(A, dir_a * speed * k))
        else:
            k = i - cut_at
            fr.append(shift(B, -dir_b * max(0, speed * (8 - k))))  # velocity sign = dir_b
    return fr


def run(frames, **kw):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "c.mp4")
    write(p, frames)
    res, _ = sd.analyse(p, kw.get("swipes"))
    return res


def swipes(res):
    return [c for c in res["cuts"] if c["kind"] == "swipe"]


def test_matched_ok():
    r = run(clip(-1, -1))
    s = swipes(r)
    assert len(s) == 1 and s[0]["level"] == "ok", r


def test_opposite_red():
    r = run(clip(-1, +1))
    s = swipes(r)
    assert len(s) == 1 and s[0]["level"] == "red" and "направление" in s[0]["why"], r


def test_luma_red():
    r = run(clip(-1, -1, la=0.25, lb=0.75))
    s = swipes(r)
    assert s and s[0]["level"] == "red" and "яркость" in s[0]["why"], r


def test_luma_yellow():
    r = run(clip(+1, +1, la=0.40, lb=0.60))
    s = swipes(r)
    assert s and s[0]["level"] == "yellow", r


def test_plain_cut():
    r = run(clip(0, 0))
    assert r["cuts"] and r["cuts"][0]["kind"] == "cut" and r["gate"] == "ok", r


def test_half_swipe_yellow():
    r = run(clip(-1, 0))
    s = swipes(r)
    assert s and s[0]["level"] == "yellow" and "полсвайпа" in s[0]["why"], r


def test_spacing_yellow():
    fr = clip(-1, -1, n=60) + clip(-1, -1, n=60, seeds=(3, 4))[0:60]
    r = run(fr)
    s = swipes(r)
    assert len(s) >= 2 and "< 8" in s[-1]["why"], r


def test_forced_list():
    r = run(clip(0, 0), swipes=[1.0])
    assert r["cuts"][0]["kind"] == "swipe", r


def test_speed_mismatch_yellow():
    A = clip(-1, -1, speed=14)
    B = clip(-1, -1, speed=3)
    fr = A[:30] + B[30:]
    r = run(fr)
    s = swipes(r)
    assert s and s[0]["level"] in ("yellow", "red"), r


REAL = os.environ.get("R146_MEDIA", "/home/user/r146/media")


def test_real_afrikyan():
    p = os.path.join(REAL, "afr41.mp4")
    if not os.path.exists(p):
        return
    r, _ = sd.analyse(p)
    s = swipes(r)
    assert len(s) >= 10 and sum(c["level"] == "red" for c in s) >= 8


def test_real_zv_same_sign():
    p = os.path.join(REAL, "zv21.mp4")
    if not os.path.exists(p):
        return
    r, _ = sd.analyse(p)
    near = [c for c in r["cuts"] if abs(c["t"] - 9.6) < 0.2]
    assert near and np.sign(near[0]["dx_before"]) == np.sign(near[0]["dx_after"])


if __name__ == "__main__":
    ok = 0
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        try:
            t()
            ok += 1
            print("ok  ", t.__name__)
        except AssertionError as e:
            print("FAIL", t.__name__, str(e)[:300])
    print(f"{ok}/{len(tests)}")
    sys.exit(0 if ok == len(tests) else 1)
