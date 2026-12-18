#!/usr/bin/env python3
"""Как вертикальный ролик 1080×1920 выглядит на iPhone 15 Pro в четырёх приложениях:
Facebook Reels, Instagram Reels, TikTok, YouTube Shorts.

Физика: экран 393×852 pt (уже, чем 9:16). Приложение заполняет высоту экрана, ролик масштабируется на
852/1920, бока обрезаются: из 1080 px видно ~886 по центру (≈97 px с каждой стороны). Поверх — интерфейс
приложения (верхняя полоса, правая колонка кнопок, подпись снизу, нижнее меню) — полупрозрачные зоны; реальная площадь
интерфейса (колонка кнопок x > 900 от y ≈ 700, шапка y < 290, подпись y > 1250 — Нарек 18.12) — красная штриховка;
окно смысла MEAN x 120–880, y 300–1240 — оранжевым; последняя колонка — лента FB/IG 4:5.

CLI:
  python3 tools/platform_preview.py <video.mp4> [--out <path>] [--times t1,t2,...] [--plans plans.json]
По умолчанию out = <папка mp4>/<имя>-phones.jpg. Кадры: --times; иначе середина каждого плана из --plans;
иначе склейки ищутся ffmpeg (scene > 0.3), берётся середина каждого отрезка, не больше 8 кадров.

API: visible_box(), crop_side_px(), app_zones(app), in_safe(box), render_sheet(mp4, out, times),
pick_times(mp4, times=None, plans=None), sheet_size(n_rows); константы SAFE, CENTER, APPS, APP_ORDER.
"""
import argparse, io, json, re, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FF = str(ROOT / '_bin/ffmpeg') if (ROOT / '_bin/ffmpeg').exists() else 'ffmpeg'
FP = str(ROOT / '_bin/ffprobe') if (ROOT / '_bin/ffprobe').exists() else 'ffprobe'

# ── Видео и экран ──────────────────────────────────────────────────────────────────────────────────
VW, VH = 1080, 1920                 # кадр ролика, px
SCREEN_PT = (393, 852)              # iPhone 15 Pro, pt
MAX_FRAMES = 8

# ── Безопасное окно наших гейтов (координаты кадра 1080×1920) ──────────────────────────────────────
SAFE = dict(x0=130, x1=950, y0=290, y1=1250, right_below_y=960, right_x1=890)
CENTER = (500, 770)                 # центр композиции (окно смысла, 18.12)
# окно смысла (Нарек 18.12: «справа кнопки — лайки и всё такое, сверху тоже кнопки, снизу текст подписи, и площадь там
# немаленькая»): всё, что зритель должен увидеть, — здесь; = срез боков ∩ лента 4:5 ∩ без колонки кнопок, шапки и подписи
MEAN = (120, 300, 880, 1240)
# реальные зоны интерфейса Reels/Shorts на iPhone (приближение, px кадра): колонка кнопок справа от y ≈ 700 до низа,
# шапка и кнопки сверху, блок подписи и музыки снизу (с раскрытой подписью — от y ≈ 1250)
UI_RIGHT_X, UI_RIGHT_Y = 900, 700
UI_TOP_Y = 290
UI_BOTTOM_Y = 1250

# ── Интерфейс приложений ───────────────────────────────────────────────────────────────────────────
# ПРИБЛИЖЕНИЕ по раскладке приложений 2026 г. на iPhone 15 Pro, не замер. Все числа — px в координатах
# исходного кадра 1080×1920 (видимая часть после обрезки боков: x 97..983). 1 pt экрана ≈ 2,25 px кадра.
#   top      — верхняя полоса (вкладки/поиск) под статус-баром: (y0, y1), на всю ширину, с подписями
#   right_x  — центр правой колонки кнопок по x; right_y — центры кнопок-кругов; right_r — радиус круга
#   thumb    — квадратик звука/диск в низу колонки (x0, y0, x1, y1) или None
#   caption  — блок подписи: x (x0, x1), user — строка ника, lines — 2 строки текста, audio — строка звука
#   progress — y полоски прогресса или None;  nav — нижнее меню (y0, y1), на всю ширину
STATUS_BAR = (0, 122)               # часы, Dynamic Island, батарея — общий для всех
APPS = {
    'fb': dict(name='Facebook Reels', top=(122, 272), top_items=('Reels', 'Search  Me'),
               right_x=940, right_y=(790, 940, 1090, 1240, 1390, 1540), right_r=38, thumb=None,
               caption=dict(x=(115, 870), user=(1460, 1520), lines=((1535, 1580), (1590, 1635)), audio=(1650, 1695)),
               progress=None, nav=(1770, 1920), nav_items=5),
    'ig': dict(name='Instagram Reels', top=(122, 250), top_items=('Reels', 'Cam'),
               right_x=940, right_y=(800, 950, 1100, 1250, 1400, 1550), right_r=36, thumb=(912, 1690, 968, 1746),
               caption=dict(x=(115, 870), user=(1520, 1580), lines=((1595, 1640), (1650, 1695)), audio=(1705, 1745)),
               progress=None, nav=(1765, 1920), nav_items=5),
    'tt': dict(name='TikTok', top=(122, 262), top_items=('Following   For You', 'Search'),
               right_x=942, right_y=(780, 940, 1100, 1260, 1420, 1570), right_r=40, thumb=(904, 1650, 972, 1718),
               caption=dict(x=(115, 870), user=(1470, 1520), lines=((1535, 1580), (1590, 1635)), audio=(1650, 1695)),
               progress=None, nav=(1745, 1920), nav_items=5),
    'yt': dict(name='YouTube Shorts', top=(122, 265), top_items=('', 'Search  ...'),
               right_x=940, right_y=(800, 950, 1100, 1250, 1400, 1550), right_r=38, thumb=(910, 1650, 970, 1710),
               caption=dict(x=(115, 870), user=(1480, 1545), lines=((1560, 1605), (1615, 1660)), audio=(1675, 1715)),
               progress=1738, nav=(1745, 1920), nav_items=5),
}
APP_ORDER = ('fb', 'ig', 'tt', 'yt')

# ── Лист ───────────────────────────────────────────────────────────────────────────────────────────
SCR_W = 280                                      # экран телефона на листе, px
SCR_H = round(SCR_W * SCREEN_PT[1] / SCREEN_PT[0])   # 607
BEZEL = 10
PH_W, PH_H = SCR_W + 2 * BEZEL, SCR_H + 2 * BEZEL     # 300 × 627
FULL_W = round(SCR_H * VW / VH)                  # первая колонка — кадр целиком, той же высоты
PAD, HEAD_H, LABEL_H = 30, 70, 40
BG = (238, 236, 230)
FONT_PATHS = ('/System/Library/Fonts/Supplemental/Arial.ttf', '/Library/Fonts/Arial.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')


def font(size):
    for p in FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ── Геометрия ──────────────────────────────────────────────────────────────────────────────────────
def scale():
    """Во сколько раз приложение уменьшает кадр: высота экрана / высота кадра (pt на px)."""
    return SCREEN_PT[1] / VH


def visible_w():
    return SCREEN_PT[0] / scale()                # ≈ 885,6 px кадра


def crop_side_px(width=VW):
    """Сколько px кадра срезается с каждой стороны (≈97 для 1080)."""
    return round((width - visible_w()) / 2)


def visible_box():
    c = crop_side_px()
    return (c, 0, VW - c, VH)


def _zones(app):
    """Полный список зон с видом: (kind, box, alpha). kind: bar|icon|thumb|text|progress."""
    a = APPS[app]
    x0, _, x1, _ = visible_box()
    z = [('bar', (x0, STATUS_BAR[0], x1, STATUS_BAR[1]), 0.0),     # статус-бар прозрачный, только значки
         ('bar', (x0, a['top'][0], x1, a['top'][1]), 0.28)]
    z += [('block', box, 0.22) for box in ui_blocks(app).values()]
    r = a['right_r']
    for cy in a['right_y']:
        z.append(('icon', (a['right_x'] - r, cy - r, a['right_x'] + r, cy + r), 0.55))
    if a['thumb']:
        z.append(('thumb', tuple(a['thumb']), 0.7))
    c = a['caption']
    cx0, cx1 = c['x']
    z.append(('text', (cx0, c['user'][0], cx0 + int((cx1 - cx0) * 0.62), c['user'][1]), 0.75))
    for i, (ly0, ly1) in enumerate(c['lines']):
        z.append(('text', (cx0, ly0, cx1 - (0 if i == 0 else 160), ly1), 0.6))
    z.append(('text', (cx0, c['audio'][0], cx0 + int((cx1 - cx0) * 0.55), c['audio'][1]), 0.6))
    if a['progress']:
        z.append(('progress', (x0, a['progress'] - 3, x1, a['progress'] + 3), 0.8))
    z.append(('bar', (x0, a['nav'][0], x1, a['nav'][1]), 0.88))
    return z


def ui_blocks(app):
    """Сплошные зоны интерфейса (px кадра), куда нельзя ставить важное: колонка кнопок справа, шапка, блок подписи."""
    x0, _, x1, _ = visible_box()
    ny = APPS[app]['nav'][0]
    return dict(right=(UI_RIGHT_X, UI_RIGHT_Y, x1, ny), top=(x0, 0, x1, UI_TOP_Y), bottom=(x0, UI_BOTTOM_Y, UI_RIGHT_X, ny))


def in_mean(box):
    """box (x0, y0, x1, y1) целиком в окне смысла MEAN."""
    return MEAN[0] <= box[0] and MEAN[1] <= box[1] and box[2] <= MEAN[2] and box[3] <= MEAN[3]


def app_zones(app):
    """Прямоугольники (x0, y0, x1, y1) в px кадра, которые закрывает интерфейс приложения."""
    return [box for kind, box, alpha in _zones(app) if alpha > 0]


def in_safe(box):
    """box (x0, y0, x1, y1) целиком в SAFE; часть ниже y=960 не правее x=890 (колонка кнопок)."""
    x0, y0, x1, y1 = box
    s = SAFE
    if x0 < s['x0'] or x1 > s['x1'] or y0 < s['y0'] or y1 > s['y1']:
        return False
    if y1 > s['right_below_y'] and x1 > s['right_x1']:
        return False
    return True


def safe_polygon():
    s = SAFE
    return [(s['x0'], s['y0']), (s['x1'], s['y0']), (s['x1'], s['right_below_y']),
            (s['right_x1'], s['right_below_y']), (s['right_x1'], s['y1']), (s['x0'], s['y1'])]


# ── ffmpeg ─────────────────────────────────────────────────────────────────────────────────────────
def duration(mp4):
    r = subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(mp4)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def scene_cuts(mp4, thr=0.3):
    r = subprocess.run([FF, '-hide_banner', '-nostats', '-i', str(mp4), '-an',
                        '-vf', f"select='gt(scene,{thr})',showinfo", '-f', 'null', '-'],
                       capture_output=True, text=True)
    return sorted({float(m) for m in re.findall(r'pts_time:\s*([\d.]+)', r.stderr)})


def grab_frame(mp4, t):
    def one(tt):
        r = subprocess.run([FF, '-v', 'error', '-ss', f'{max(0.0, tt):.3f}', '-i', str(mp4), '-frames:v', '1',
                            '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
        return r.stdout
    data = one(t) or one(t - 0.5) or one(0)
    if not data:
        raise RuntimeError(f'ffmpeg не отдал кадр {t} из {mp4}')
    im = Image.open(io.BytesIO(data)).convert('RGB')
    if im.size != (VW, VH):
        im = im.resize((VW, VH), Image.LANCZOS)
    return im


# ── Выбор кадров ───────────────────────────────────────────────────────────────────────────────────
def _plans_from_json(path):
    d = json.loads(Path(path).read_text())
    if isinstance(d, dict):
        d = d.get('plans') or d.get('shots') or []
    out = []
    for p in d:
        if isinstance(p, dict):
            a = p.get('start', p.get('a'))
            b = p.get('end', p.get('b'))
        else:
            a, b = p[0], p[1]
        out.append((float(a), float(b)))
    return out


def _cap(ts, n=MAX_FRAMES):
    if len(ts) <= n:
        return ts
    return [ts[round(i * (len(ts) - 1) / (n - 1))] for i in range(n)]


def pick_times(mp4, times=None, plans=None):
    if times:
        return [float(t) for t in times]
    if plans:
        segs = _plans_from_json(plans) if isinstance(plans, (str, Path)) else [tuple(map(float, p)) for p in plans]
        return [round((a + b) / 2, 3) for a, b in segs]
    dur = duration(mp4)
    bounds = [0.0] + [c for c in scene_cuts(mp4) if 0.05 < c < dur - 0.05] + [dur]
    mids = [round((a + b) / 2, 3) for a, b in zip(bounds, bounds[1:]) if b - a >= 0.2]
    return _cap(mids or [round(dur / 2, 3)])


# ── Рисование ──────────────────────────────────────────────────────────────────────────────────────
def _dashed(draw, p0, p1, fill, width, dash=26, gap=16):
    (x0, y0), (x1, y1) = p0, p1
    L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    if L == 0:
        return
    dx, dy = (x1 - x0) / L, (y1 - y0) / L
    s = 0.0
    while s < L:
        e = min(s + dash, L)
        draw.line([(x0 + dx * s, y0 + dy * s), (x0 + dx * e, y0 + dy * e)], fill=fill, width=width)
        s = e + gap


def _draw_safe(draw, ox, k=1.0, width=5, oy=0):
    """Окно смысла MEAN (оранжевое) + безопасное окно текста пунктиром (зелёное) + крестик центра. ox, oy — сдвиг, k — масштаб."""
    pts = [((x - ox) * k, (y - oy) * k) for x, y in safe_polygon()]
    for i in range(len(pts)):
        _dashed(draw, pts[i], pts[(i + 1) % len(pts)], (40, 220, 90, 255), max(1, width - 2),
                dash=max(4, 26 * k), gap=max(3, 16 * k))
    draw.rectangle([(MEAN[0] - ox) * k, (MEAN[1] - oy) * k, (MEAN[2] - ox) * k, (MEAN[3] - oy) * k], outline=(255, 140, 0, 255),
                   width=width)
    cx, cy = (CENTER[0] - ox) * k, (CENTER[1] - oy) * k
    m = 22 * k
    draw.line([(cx - m, cy), (cx + m, cy)], fill=(255, 140, 0, 255), width=width)
    draw.line([(cx, cy - m), (cx, cy + m)], fill=(255, 140, 0, 255), width=width)


def phone_screen(frame, app):
    """Экран телефона в px кадра (886×1920): обрезанный кадр + интерфейс + безопасное окно."""
    x0, y0, x1, y1 = visible_box()
    im = frame.crop((x0, y0, x1, y1)).convert('RGBA')
    W = x1 - x0
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    a = APPS[app]
    f_s, f_m, f_l = font(34), font(40), font(50)
    white = (255, 255, 255, 235)

    # мягкие затемнения сверху и снизу (так приложения делают текст читаемым)
    for y in range(0, 300, 6):
        d.rectangle([0, y, W, y + 6], fill=(0, 0, 0, int(70 * (1 - y / 300))))
    for y in range(1250, VH, 6):
        d.rectangle([0, y, W, y + 6], fill=(0, 0, 0, int(110 * (y - 1250) / (VH - 1250))))

    for kind, (bx0, by0, bx1, by1), alpha in _zones(app):
        bx0, bx1 = bx0 - x0, bx1 - x0
        A = int(255 * alpha)
        if kind == 'bar' and alpha:
            d.rectangle([bx0, by0, bx1, by1], fill=(0, 0, 0, A))
        elif kind == 'block':                  # реальная площадь интерфейса: красная штриховка
            d.rectangle([bx0, by0, bx1, by1], fill=(220, 30, 30, A), outline=(255, 60, 60, 200), width=4)
            for xx in range(int(bx0) - int(by1 - by0), int(bx1), 60):
                d.line([(max(bx0, xx), by0 + max(0, bx0 - xx)), (min(bx1, xx + (by1 - by0)), by0 + min(by1 - by0, bx1 - xx))],
                       fill=(255, 80, 80, 90), width=3)
        elif kind == 'icon':
            d.ellipse([bx0, by0, bx1, by1], fill=(30, 30, 30, A), outline=white, width=5)
        elif kind == 'thumb':
            d.rounded_rectangle([bx0, by0, bx1, by1], radius=12, fill=(60, 60, 60, A), outline=white, width=5)
        elif kind == 'text':
            d.rounded_rectangle([bx0, by0 + 8, bx1, by1 - 8], radius=12, fill=(255, 255, 255, int(A * 0.75)))
        elif kind == 'progress':
            d.rectangle([bx0, by0, bx1, by1], fill=(255, 255, 255, 120))
            d.rectangle([bx0, by0, bx0 + int((bx1 - bx0) * 0.4), by1], fill=(255, 0, 0, 230))

    # верхняя полоса: подписи
    ty = (a['top'][0] + a['top'][1]) // 2
    left, right = a['top_items']
    if left:
        d.text((W // 2 if app == 'tt' else 40, ty), left, font=f_l, fill=white,
               anchor='mm' if app == 'tt' else 'lm')
    if right:
        d.text((W - 40, ty), right, font=f_m, fill=white, anchor='rm')
    # нижнее меню: значки-точки
    ny0, ny1 = a['nav']
    n = a['nav_items']
    for i in range(n):
        cx = int(W * (i + 0.5) / n)
        cy = ny0 + 60
        r = 26
        if app == 'tt' and i == n // 2:
            d.rounded_rectangle([cx - 46, cy - 30, cx + 46, cy + 30], radius=12, fill=(255, 255, 255, 230))
        else:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=white, width=5)
    # статус-бар и Dynamic Island
    d.text((70, 62), '9:41', font=f_m, fill=white, anchor='lm')
    d.rounded_rectangle([W - 150, 48, W - 70, 78], radius=8, outline=white, width=4)
    iw, ih = 284, 83
    d.rounded_rectangle([(W - iw) // 2, 25, (W + iw) // 2, 25 + ih], radius=ih // 2, fill=(0, 0, 0, 255))
    # home indicator
    d.rounded_rectangle([W // 2 - 150, VH - 30, W // 2 + 150, VH - 18], radius=6, fill=(255, 255, 255, 220))
    # подпись: ник
    c = a['caption']
    d.text((c['x'][0] + 10, (c['user'][0] + c['user'][1]) // 2), '@chka.am', font=f_s,
           fill=(20, 20, 20, 255), anchor='lm')

    _draw_safe(d, x0)
    return Image.alpha_composite(im, ov).convert('RGB')


def phone(frame, app):
    """Телефон целиком (PH_W × PH_H): корпус со скруглёнными углами и экраном внутри."""
    scr = phone_screen(frame, app).resize((SCR_W, SCR_H), Image.LANCZOS)
    body = Image.new('RGBA', (PH_W, PH_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(body)
    d.rounded_rectangle([0, 0, PH_W - 1, PH_H - 1], radius=46, fill=(28, 28, 30, 255), outline=(120, 120, 125, 255), width=2)
    mask = Image.new('L', (SCR_W, SCR_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SCR_W - 1, SCR_H - 1], radius=38, fill=255)
    body.paste(scr, (BEZEL, BEZEL), mask)
    return body


FEED_Y = (285, 1635)                # лента Facebook/Instagram: 9:16 показывается как 4:5 — средние 1080×1350 (советник 18.12)
WIN = (crop_side_px(), FEED_Y[0], VW - crop_side_px(), FEED_Y[1])   # окно смысла 886×1350: Reels во весь экран ∩ лента 4:5


def feed_screen(frame):
    """Экран телефона (886×1920 px, как phone_screen) с постом в ленте FB/IG: кадр срезан до 4:5 (y 285–1635) и вписан
    в ширину экрана; сверху шапка приложения и строка автора, снизу кнопки и подпись (серые плашки, приближение)."""
    sw = round(visible_w())
    scr = Image.new('RGB', (sw, VH), (255, 255, 255))
    d = ImageDraw.Draw(scr)
    post = frame.crop((0, FEED_Y[0], VW, FEED_Y[1])).resize((sw, round((FEED_Y[1] - FEED_Y[0]) * sw / VW)), Image.LANCZOS)
    y0 = 122 + 130 + 140                                  # статус-бар + шапка ленты + строка автора
    d.text((40, 122 + 65), 'Instagram', font=font(54), fill=(20, 20, 20), anchor='lm')
    d.ellipse([30, 122 + 150, 130, 122 + 250], fill=(200, 190, 175))
    d.text((150, 122 + 200), 'chka.am', font=font(38), fill=(20, 20, 20), anchor='lm')
    scr.paste(post, (0, y0))
    kf = post.width / VW
    od = ImageDraw.Draw(scr)
    od.rectangle([MEAN[0] * kf, y0 + (MEAN[1] - FEED_Y[0]) * kf, MEAN[2] * kf, y0 + (MEAN[3] - FEED_Y[0]) * kf],
                 outline=(255, 140, 0), width=5)
    yb = y0 + post.height + 30
    for i in range(4):
        d.ellipse([40 + i * 110, yb, 110 + i * 110, yb + 70], outline=(30, 30, 30), width=6)
    for j, wdt in enumerate((0.85, 0.6)):
        d.rounded_rectangle([40, yb + 110 + j * 60, 40 + int((sw - 80) * wdt), yb + 150 + j * 60], 10, fill=(225, 225, 225))
    d.text((70, 62), '9:41', font=font(40), fill=(20, 20, 20), anchor='lm')
    return scr


def feed_phone(frame):
    scr = feed_screen(frame).resize((SCR_W, SCR_H), Image.LANCZOS)
    body = Image.new('RGBA', (PH_W, PH_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(body)
    d.rounded_rectangle([0, 0, PH_W - 1, PH_H - 1], radius=46, fill=(28, 28, 30, 255), outline=(120, 120, 125, 255), width=2)
    mask = Image.new('L', (SCR_W, SCR_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SCR_W - 1, SCR_H - 1], radius=38, fill=255)
    body.paste(scr, (BEZEL, BEZEL), mask)
    return body


def render_sheet_feed(frames, out, title):
    """Лист «как на телефоне» для пар (подпись, кадр 1080×1920): кадр целиком с окном смысла 886×1350, Instagram Reels,
    Facebook Reels (полный экран, бока срезаны) и лента 4:5. Кадры — из mp4 (grab_frame) или готовые картинки (--images)."""
    cols = ('ig', 'fb')
    Wd = PAD + FULL_W + PAD + (len(cols) + 1) * (PH_W + PAD)
    Hd = HEAD_H + len(frames) * (LABEL_H + PH_H + PAD) + PAD
    sheet = Image.new('RGB', (Wd, Hd), BG)
    d = ImageDraw.Draw(sheet)
    d.text((PAD, HEAD_H // 2), f'{title}  —  iPhone 15 Pro: Reels full screen (x {WIN[0]}..{WIN[2]}) + feed 4:5 (y {WIN[1]}..{WIN[3]}); '
           f'orange = window 886x1350', font=font(24), fill=(30, 30, 30), anchor='lm')
    f_lab = font(22)
    k = FULL_W / VW
    for i, (lab, fr) in enumerate(frames):
        y = HEAD_H + i * (LABEL_H + PH_H + PAD)
        d.text((PAD, y + LABEL_H // 2), f'{lab}  full 9:16', font=f_lab, fill=(30, 30, 30), anchor='lm')
        ff = full_frame(fr)
        dd = ImageDraw.Draw(ff)
        dd.rectangle([WIN[0] * k, WIN[1] * k, WIN[2] * k, WIN[3] * k], outline=(255, 140, 0), width=2)
        sheet.paste(ff, (PAD, y + LABEL_H + BEZEL))
        x = PAD + FULL_W + PAD
        for app in cols:
            d.text((x + 6, y + LABEL_H // 2), f'{APPS[app]["name"]}  {lab}', font=f_lab, fill=(30, 30, 30), anchor='lm')
            p = phone(fr, app)
            sheet.paste(p, (x, y + LABEL_H), p)
            x += PH_W + PAD
        d.text((x + 6, y + LABEL_H // 2), f'Feed 4:5 (FB/IG)  {lab}', font=f_lab, fill=(30, 30, 30), anchor='lm')
        p = feed_phone(fr)
        sheet.paste(p, (x, y + LABEL_H), p)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, 'JPEG', quality=88)
    return out


def full_frame(frame):
    """Первая колонка: кадр целиком, бока за обрезкой затемнены, красные линии обрезки, безопасное окно."""
    im = frame.resize((FULL_W, SCR_H), Image.LANCZOS).convert('RGBA')
    k = FULL_W / VW
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    x0, _, x1, _ = visible_box()
    d.rectangle([0, 0, x0 * k, SCR_H], fill=(0, 0, 0, 110))
    d.rectangle([x1 * k, 0, FULL_W, SCR_H], fill=(0, 0, 0, 110))
    d.line([(x0 * k, 0), (x0 * k, SCR_H)], fill=(230, 30, 30, 255), width=2)
    d.line([(x1 * k, 0), (x1 * k, SCR_H)], fill=(230, 30, 30, 255), width=2)
    _draw_safe(d, 0, k, width=2)
    return Image.alpha_composite(im, ov).convert('RGB')


def sheet_size(n_rows):
    w = PAD + FULL_W + PAD + (len(APP_ORDER) + 1) * (PH_W + PAD)
    h = HEAD_H + n_rows * (LABEL_H + PH_H + PAD) + PAD
    return w, h


def render_sheet(mp4, out, times, frames=None):
    """Лист: кадр целиком + 4 приложения (реальные зоны интерфейса красным, окно смысла оранжевым) + лента 4:5.
    frames — готовые кадры [(подпись, Image 1080×1920)] вместо mp4."""
    mp4, out = Path(mp4), Path(out)
    frames = list(frames) if frames is not None else [(f'{t:.2f} s', grab_frame(mp4, t)) for t in times]
    W, H = sheet_size(len(frames))
    sheet = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((PAD, HEAD_H // 2), f'{mp4.name}  —  iPhone 15 Pro (393×852 pt): crop {crop_side_px()} px each side, '
           f'visible x {visible_box()[0]}..{visible_box()[2]}  |  orange = meaning window x {MEAN[0]}-{MEAN[2]} y {MEAN[1]}-{MEAN[3]}, '
           f'red hatch = app UI (buttons / top / caption), green dashed = text SAFE',
           font=font(24), fill=(30, 30, 30), anchor='lm')
    f_lab = font(22)
    for i, (lab, fr) in enumerate(frames):
        y = HEAD_H + i * (LABEL_H + PH_H + PAD)
        d.text((PAD, y + LABEL_H // 2), f'{lab}  full', font=f_lab, fill=(30, 30, 30), anchor='lm')
        sheet.paste(full_frame(fr), (PAD, y + LABEL_H + BEZEL))
        x = PAD + FULL_W + PAD
        for app in APP_ORDER:
            d.text((x + 6, y + LABEL_H // 2), f'{APPS[app]["name"]}  {lab}', font=f_lab, fill=(30, 30, 30), anchor='lm')
            p = phone(fr, app)
            sheet.paste(p, (x, y + LABEL_H), p)
            x += PH_W + PAD
        d.text((x + 6, y + LABEL_H // 2), f'Feed 4:5 (FB/IG)  {lab}', font=f_lab, fill=(30, 30, 30), anchor='lm')
        p = feed_phone(fr)
        sheet.paste(p, (x, y + LABEL_H), p)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, 'JPEG', quality=88)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='Ролик 1080×1920 на iPhone 15 Pro в FB/IG/TikTok/YouTube Shorts')
    ap.add_argument('mp4')
    ap.add_argument('--out')
    ap.add_argument('--times', help='t1,t2,... секунды')
    ap.add_argument('--plans', help='JSON: [[start,end],...] или [{start,end}|{a,b},...]')
    ap.add_argument('--feed', action='store_true', help='лист «Reels во весь экран + лента 4:5» (окно смысла 886×1350)')
    ap.add_argument('--images', nargs='*', help='вместо mp4 — готовые кадры 1080×1920 (mp4 тогда — подпись листа)')
    a = ap.parse_args(argv)
    mp4 = Path(a.mp4)
    if a.feed:
        out = Path(a.out) if a.out else mp4.parent / f'{mp4.stem}-feed.jpg'
        if a.images:
            frames = [(Path(f).stem, Image.open(f).convert('RGB').resize((VW, VH))) for f in a.images]
        else:
            ts = pick_times(mp4, times=[float(x) for x in a.times.split(',')] if a.times else None, plans=a.plans)
            frames = [(f'{t:.2f} s', grab_frame(mp4, t)) for t in ts]
        render_sheet_feed(frames, out, mp4.name)
        print(f'{out}  ({len(frames)} кадров)')
        return 0
    out = Path(a.out) if a.out else mp4.parent / f'{mp4.stem}-phones.jpg'
    if a.images:
        frames = [(Path(f).stem, Image.open(f).convert('RGB').resize((VW, VH))) for f in a.images]
        render_sheet(mp4, out, None, frames=frames)
        print(f'{out}  ({len(frames)} кадров)')
        return 0
    times = [float(x) for x in a.times.split(',') if x.strip()] if a.times else None
    ts = pick_times(mp4, times=times, plans=a.plans)
    render_sheet(mp4, out, ts)
    print(f'{out}  ({len(ts)} кадров: {", ".join(f"{t:.2f}" for t in ts)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
