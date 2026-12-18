"""Замер фона эталона по полному кадру: python3 tools/ref_bg.py <mp4> <t> [<t>...]
цвет фона (медиана, края), виньетка (центр vs угол), шаг сетки (автокорреляция профиля), контраст линий сетки, шум."""
import subprocess, sys, io, os
import numpy as np
from PIL import Image
FF = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_bin', 'ffmpeg')


def frame(mp4, t):
    r = subprocess.run([FF, '-v', 'error', '-ss', str(t), '-i', mp4, '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
    return np.asarray(Image.open(io.BytesIO(r.stdout)).convert('RGB')).astype(np.float32)


def grid_step(prof):
    p = prof - np.convolve(prof, np.ones(25) / 25, 'same')
    p = p[20:-20]; p -= p.mean()
    ac = np.correlate(p, p, 'full')[len(p) - 1:]; ac /= ac[0] + 1e-9
    lag = int(np.argmax(ac[8:200])) + 8
    return lag, round(float(ac[lag]), 2)


def hexc(c): return '#%02x%02x%02x' % tuple(int(x) for x in c)


mp4 = sys.argv[1]
for t in sys.argv[2:]:
    f = frame(mp4, float(t)); h, w, _ = f.shape
    g = f.mean(2)
    strip = g[int(h * .04):int(h * .2), int(w * .05):int(w * .95)]  # верхняя полоса фона
    col = g[int(h * .3):int(h * .9), int(w * .02):int(w * .08)]   # левая колонка фона
    sx = grid_step(strip.mean(0)); sy = grid_step(col.mean(1))
    p = strip.mean(0); hp = p - np.convolve(p, np.ones(25) / 25, 'same')
    c = f[h // 2 - 40:h // 2 + 40, w // 2 - 40:w // 2 + 40].reshape(-1, 3)
    corner = f[:int(h * .06), :int(w * .1)].reshape(-1, 3)
    bot = f[-int(h * .06):, int(w * .4):int(w * .6)].reshape(-1, 3)
    print(f't={t}s {w}x{h} | фон медиана {hexc(np.median(f.reshape(-1, 3), 0))} | центр {hexc(np.median(c, 0))} угол {hexc(np.median(corner, 0))} низ {hexc(np.median(bot, 0))}'
          f' | сетка шаг x {sx[0]} px (r {sx[1]}) y {sy[0]} px (r {sy[1]}) = {round(sx[0] / w * 1080)} px на 1080 | линия сетки контраст {round(float(np.percentile(np.abs(hp), 99)), 1)} ед. | шум {round(float(np.std(strip - np.convolve(strip.mean(0), np.ones(1), "same"))), 1)}')
