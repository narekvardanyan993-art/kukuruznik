"""Свои фактуры для «бумажного» стиля (наша работа, CC0). python3 make_overlays.py OUTDIR
Делает: paper-1..3.png (1080x1920), grain-loop.mp4 (1 с, 60 к/с, серое зерно для режима overlay/soft-light),
dust-loop.webm (2 с, 60 к/с, VP9 с прозрачностью: пылинки и царапины старой плёнки)."""
import sys, os, subprocess
import numpy as np
from PIL import Image
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(20261219)
W, H = 1080, 1920
PAPER = np.array([0xF3, 0xEA, 0xD8], float)

def blur(a, k):
    from PIL import ImageFilter
    im = Image.fromarray(np.clip(a * 127 + 128, 0, 255).astype(np.uint8))
    return (np.asarray(im.filter(ImageFilter.GaussianBlur(k)), float) - 128) / 127

def paper(seed, blotch, fiber, vign):
    r = np.random.default_rng(seed)
    low = blur(r.normal(0, 1, (H // 8, W // 8)), 6)
    low = np.asarray(Image.fromarray(((low - low.min()) / (np.ptp(low) + 1e-9) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), float) / 255 - 0.5
    fib = blur(r.normal(0, 1, (H, W)), 0.7)
    fib_h = blur(r.normal(0, 1, (H, W // 6)), 1.2)
    fib_h = np.asarray(Image.fromarray(np.clip(fib_h * 127 + 128, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), float) / 127 - 1
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    shade = 1 + blotch * low + fiber * (0.6 * fib + 0.4 * fib_h) - vign * np.clip(d - 0.6, 0, 1) ** 2
    img = PAPER[None, None, :] * shade[..., None]
    img[..., 2] -= 6 * vign * np.clip(d - 0.5, 0, 1)  # края чуть желтее
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

for i, (b, f, v) in enumerate([(0.05, 0.025, 0.25), (0.09, 0.035, 0.45), (0.14, 0.05, 0.7)], 1):
    paper(100 + i, b, f, v).save(f"{OUT}/paper-{i}.png", optimize=True)

def run(args):
    subprocess.run(args, check=True)

# зерно: 60 кадров 540x960, серое вокруг 128
gw, gh, fps = 540, 960, 60
tmp = f"{OUT}/.tmp"; os.makedirs(tmp, exist_ok=True)
for k in range(fps):
    g = blur(rng.normal(0, 1, (gh, gw)), 0.6) * 0.35
    Image.fromarray(np.clip(128 + g * 127, 0, 255).astype(np.uint8)).save(f"{tmp}/g{k:03d}.png")
run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(fps), '-i', f"{tmp}/g%03d.png", '-c:v', 'libx264', '-crf', '30', '-pix_fmt', 'yuv420p', '-preset', 'slow', f"{OUT}/grain-loop.mp4"])

# пыль и царапины: 120 кадров RGBA
for k in range(120):
    a = np.zeros((gh, gw, 4), np.uint8)
    im = Image.fromarray(a, 'RGBA'); px = np.asarray(im).copy()
    for _ in range(rng.integers(3, 12)):
        x, y, r = rng.integers(0, gw), rng.integers(0, gh), rng.integers(1, 4)
        px[max(0, y - r):y + r, max(0, x - r):x + r] = (31, 24, 19, int(rng.integers(60, 160)))
    if rng.random() < 0.25:
        x = rng.integers(20, gw - 20); y0 = rng.integers(0, gh // 2); y1 = y0 + rng.integers(gh // 4, gh // 2)
        px[y0:y1, x:x + 1] = (31, 24, 19, 70)
    Image.fromarray(px, 'RGBA').save(f"{tmp}/d{k:03d}.png")
run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(fps), '-i', f"{tmp}/d%03d.png", '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '0', '-crf', '40', '-auto-alt-ref', '0', f"{OUT}/dust-loop.webm"])
for f in os.listdir(tmp): os.remove(os.path.join(tmp, f))
os.rmdir(tmp)
print('ok')
