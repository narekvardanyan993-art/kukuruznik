#!/usr/bin/env python3
"""studio_viewer_a — «посмотреть ролик за минуту» одной командой (Duet A, 20.12, ПЛАН до вторника п.3).

Даёт новому советнику/агенту то, что видно глазами на телефоне, но в цифрах и одной картинке:
  • паспорт: длина, размер, fps файла и НАСТОЯЩИЙ fps (сколько кадров реально разных), громкость LUFS, тишина;
  • склейки (сам находит) и длина планов: медиана, самый длинный, самый короткий;
  • лист: середина каждого плана с таймкодом и рамкой по гейтам (зелёный/жёлтый/красный);
  • гейты студии R14: свайп только при смене кадра (R14-1), вырез не в пустоте (R14-3),
    в плане есть предмет, не один заголовок (R14-5),
    по желанию финальная фраза (R14-4, --final "…");
  • по желанию образец (--ref образец.mp4): та же раскладка рядом — длина планов, движение, fps.

Запуск (из корня репо):
  python3 tools/studio_viewer_a.py ролик.mp4 [--out папка] [--ref образец.mp4] [--final "фраза"] [--cuts 0,2.6,...]
Выход: <out>/viewer.jpg, viewer.json, viewer.md (коротко, простыми словами). Код выхода 1, если есть красное.
Зависимости: numpy, scipy, Pillow, ffmpeg/ffprobe. Без браузера, без cv2. Ничего не публикует.
"""
import json, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import studio_rules14 as R  # noqa: E402

COL = {'green': (46, 160, 67), 'yellow': (230, 180, 20), 'red': (210, 40, 40)}


# ---------------- чтение ----------------
def probe(mp4):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams',
                                   '-show_format', mp4], capture_output=True, text=True, check=True).stdout)
    v = next((s for s in j['streams'] if s['codec_type'] == 'video'), {})
    a = next((s for s in j['streams'] if s['codec_type'] == 'audio'), None)
    num, den = (v.get('avg_frame_rate', '0/1').split('/') + ['1'])[:2]
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return dict(dur=round(float(j['format'].get('duration', 0)), 2), w=v.get('width'), h=v.get('height'),
                fps=round(fps, 2), audio=a is not None)


def frames(mp4, fps, w=108, h=192):
    return R.read_gray(mp4, fps, w, h)


def real_fps(mp4, file_fps, eps=0.08):
    """Сколько РАЗНЫХ кадров в секунду там, где картинка движется
    (рендер «на двойках» или склейка concat дают меньше, чем написано в файле)."""
    fps = max(1, int(round(file_fps or 30)))
    fr = R.read_gray(mp4, fps, 96, 170)
    if len(fr) < 3:
        return 0.0
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    from scipy.ndimage import maximum_filter1d
    moving = maximum_filter1d(d, size=fps) > 0.5          # есть движение в окне 1 с
    if moving.sum() < fps * 0.5:
        return float(fps)
    return round(fps * float((d[moving] > eps).mean()), 1)


def loudness(mp4):
    """Интегральная громкость LUFS и куски тишины (< -45 dB дольше 0,6 с)."""
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', mp4, '-map', '0:a:0?', '-af',
                        'ebur128=peak=true,silencedetect=n=-45dB:d=0.6', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', p)
    st = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', p)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', p)]
    sil = [(round(max(0, s), 2), round(e, 2)) for s, e in zip(st, en + [None] * (len(st) - len(en))) if e]
    return (float(m[-1]) if m else None), sil


# ---------------- склейки ----------------
def find_cuts(fr, fps, dur, min_gap=0.35):
    """Склейки = пики разницы кадров (тот же детектор, что у гейта свайпа) + начало/конец."""
    ev = R.swipe_events(fr, fps)
    cuts = [0.0]
    for t0, t1 in ev:
        t = round(float(t0), 2)              # склейка = начало рывка
        if t - cuts[-1] >= min_gap and dur - t >= min_gap:
            cuts.append(t)
    cuts.append(round(dur, 2))
    return cuts


def shot_stats(cuts):
    L = np.diff(cuts)
    if not len(L):
        return dict(plans=0)
    return dict(plans=int(len(L)), median=round(float(np.median(L)), 2), longest=round(float(L.max()), 2),
                longest_at=round(float(cuts[int(L.argmax())]), 2), shortest=round(float(L.min()), 2))


def motion(fr):
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2)) if len(fr) > 1 else np.zeros(1)
    return dict(motion_med=round(float(np.median(d)), 2), still_share=round(float((d < 0.15).mean()), 2))


# ---------------- лист ----------------
def _font(sz):
    for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
              '/System/Library/Fonts/Supplemental/Arial Bold.ttf']:
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def grab(mp4, t, w=216):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, t):.3f}', '-i', mp4, '-frames:v', '1',
                        '-vf', f'scale={w}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
    from io import BytesIO
    try:
        return Image.open(BytesIO(p.stdout)).convert('RGB')
    except Exception:
        return Image.new('RGB', (w, w * 16 // 9), (40, 40, 40))


def dir_gate(mp4):
    """R14-6 направление и яркость свайпа (tools/swipe_dir.py). Возвращает (цвет, строки)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import swipe_dir as SD
    except Exception as e:  # нет cv2 — гейт не считается, но и не врёт «зелёный»
        return 'yellow', [dict(t=0.0, col='yellow', why=f'R14-6 не посчитан: {e}')]
    res, _ = SD.analyse(mp4)
    m = {'ok': 'green', 'yellow': 'yellow', 'red': 'red'}
    rows = []
    for c in res['cuts']:
        if c['kind'] == 'swipe':
            rows.append(dict(t=c['t'], col=m[c['level']], why='направление: ' + c['why'],
                             dx=(c['dx_before'], c['dx_after']), luma=c['luma_jump']))
        elif c['luma_jump'] > SD.LUMA_RED:
            rows.append(dict(t=c['t'], col='yellow', why=f'склейка со скачком яркости {c["luma_jump"]:.2f}', luma=c['luma_jump']))
    return m[res['gate']], rows


def plan_colors(cuts, swipe_rows, void_rows, content_rows=()):
    """Цвет каждого плана = худший из: свайп на его начале, пустота в его середине."""
    cols = []
    for i in range(len(cuts) - 1):
        c = ['green']
        for r in swipe_rows:
            if abs(r['t'] - cuts[i]) < 0.35 and i > 0:
                c.append(r['col'])
        for r in list(void_rows) + list(content_rows):
            if r.get('plan') == i + 1:
                c.append(r['col'])
        cols.append(R.worst(c))
    return cols


def sheet(mp4, cuts, cols, title, out, per_row=8, tw=216):
    tiles = []
    f = _font(18)
    for i in range(len(cuts) - 1):
        t = (cuts[i] + cuts[i + 1]) / 2
        im = grab(mp4, t, tw)
        bd = Image.new('RGB', (im.width + 12, im.height + 40), COL[cols[i]])
        bd.paste(im, (6, 6))
        d = ImageDraw.Draw(bd)
        d.text((8, im.height + 10), f'{i + 1}  {cuts[i]:.1f}–{cuts[i + 1]:.1f}', fill=(255, 255, 255), font=f)
        tiles.append(bd)
    if not tiles:
        tiles = [Image.new('RGB', (tw + 12, tw * 16 // 9 + 40), (60, 60, 60))]
    W, H = tiles[0].size
    rows = (len(tiles) + per_row - 1) // per_row
    S = Image.new('RGB', (min(len(tiles), per_row) * (W + 8) + 8, rows * (H + 8) + 56), (20, 20, 20))
    ImageDraw.Draw(S).text((10, 12), title, fill=(240, 240, 240), font=_font(24))
    for k, tl in enumerate(tiles):
        S.paste(tl, (8 + (k % per_row) * (W + 8), 48 + (k // per_row) * (H + 8)))
    S.save(out, quality=88)
    return out


# ---------------- главное ----------------
def view(mp4, out_dir, ref=None, final=None, cuts=None, analysis_fps=30):
    os.makedirs(out_dir, exist_ok=True)
    pp = probe(mp4)
    fr = frames(mp4, analysis_fps)
    cuts = cuts or find_cuts(fr, analysis_fps, pp['dur'])
    lufs, sil = loudness(mp4) if pp['audio'] else (None, [])
    sw_col, sw_rows = R.swipe_gate(frames=fr, fps=analysis_fps)
    vo_col, vo_rows = R.void_gate_mp4(mp4, cuts) if len(cuts) > 2 else ('green', [])
    co_col, co_rows = R.content_gate_mp4(mp4, cuts) if len(cuts) > 2 else ('green', [])
    dr_col, dr_rows = dir_gate(mp4) if '--no-dir' not in sys.argv else ('green', [])
    gates = {'R14-1 свайп': sw_col, 'R14-3 пустота': vo_col, 'R14-5 содержание': co_col,
             'R14-6 направление': dr_col}
    if final:
        fc, fwhy, _ = R.final_gate(final)
        gates['R14-4 финал'] = fc
    rf = real_fps(mp4, pp['fps'])
    tech = []
    if pp['dur'] and not (25 <= pp['dur'] <= 45):
        tech.append(('yellow', f'длина {pp["dur"]} с вне 25–45'))
    if pp['fps'] >= 50 and rf < 40:
        tech.append(('red', f'файл {pp["fps"]} fps, а разных кадров только {rf} — склейка/рендер теряет кадры'))
    if lufs is not None and not (-16.5 <= lufs <= -12.5):
        tech.append(('yellow', f'громкость {lufs} LUFS, норма около -14'))
    long_sil = [s for s in sil if s[1] - s[0] > 1.2 and s[1] < pp['dur'] - 0.5]
    if long_sil:
        tech.append(('yellow', f'тишина дольше 1,2 с: {long_sil}'))
    gates['техника'] = R.worst([c for c, _ in tech] or ['green'])
    st = shot_stats(cuts)
    res = dict(file=os.path.basename(mp4), **pp, real_fps=rf, lufs=lufs, silence=sil, cuts=cuts, **st,
               **motion(fr), gates=gates, tech=[w for _, w in tech], swipes=sw_rows, void=vo_rows, content=co_rows, direction=dr_rows,
               col=R.worst(list(gates.values())))
    if ref:
        rp = probe(ref)
        rfr = frames(ref, analysis_fps)
        rc = find_cuts(rfr, analysis_fps, rp['dur'])
        res['ref'] = dict(file=os.path.basename(ref), dur=rp['dur'], real_fps=real_fps(ref, rp['fps']),
                          **shot_stats(rc), **motion(rfr), cuts=rc)
    cols = plan_colors(cuts, list(sw_rows) + list(dr_rows), vo_rows, co_rows)
    title = f'{res["file"]}  {pp["dur"]} с  планов {st.get("plans")}  медиана {st.get("median")} с  ' \
            f'fps {pp["fps"]}/{rf}  LUFS {lufs}  итог {res["col"].upper()}'
    sheet(mp4, cuts, cols, title, os.path.join(out_dir, 'viewer.jpg'))
    if ref:
        sheet(ref, res['ref']['cuts'], ['green'] * (len(res['ref']['cuts']) - 1),
              f'ОБРАЗЕЦ {res["ref"]["file"]}  планов {res["ref"]["plans"]}  медиана {res["ref"]["median"]} с',
              os.path.join(out_dir, 'viewer-ref.jpg'))
    json.dump(res, open(os.path.join(out_dir, 'viewer.json'), 'w'), ensure_ascii=False, indent=1)
    open(os.path.join(out_dir, 'viewer.md'), 'w').write(report_md(res))
    return res


def report_md(r):
    ru = {'green': 'зелёный', 'yellow': 'жёлтый (глазами)', 'red': 'КРАСНЫЙ'}
    L = [f'# {r["file"]} — итог: {ru[r["col"]]}', '',
         f'- Длина {r["dur"]} с, {r["w"]}×{r["h"]}, файл {r["fps"]} fps, разных кадров {r["real_fps"]} в секунду.',
         f'- Планов {r.get("plans")}, медиана {r.get("median")} с, самый длинный {r.get("longest")} с '
         f'(с {r.get("longest_at")} с), самый короткий {r.get("shortest")} с.',
         f'- Движение (медиана разницы кадров) {r["motion_med"]}, стоит на месте {int(r["still_share"] * 100)} % времени.',
         f'- Громкость {r["lufs"]} LUFS. Тишина: {r["silence"] or "нет"}.', '', '## Гейты']
    L += [f'- {k}: {ru[v]}' for k, v in r['gates'].items()]
    L += [f'  - {w}' for w in r['tech']]
    bad = [s for s in r['swipes'] if s['col'] != 'green'] + [v for v in r['void'] if v['col'] != 'green'] + [c for c in r.get('content', []) if c['col'] != 'green'] \
        + [d for d in r.get('direction', []) if d['col'] != 'green']
    if bad:
        L += ['', '## Что посмотреть']
        for b in bad:
            where = f'{b["t"]} с' + (f' (план {b["plan"]})' if 'plan' in b else '')
            L.append(f'- {where}: {ru[b["col"]]} — {b.get("why") or ""}')
    if 'ref' in r:
        f = r['ref']
        L += ['', f'## Рядом с образцом {f["file"]}',
              f'- Планы: у нас медиана {r.get("median")} с, у образца {f.get("median")} с.',
              f'- Движение: у нас {r["motion_med"]}, у образца {f["motion_med"]}.',
              f'- Разных кадров/с: у нас {r["real_fps"]}, у образца {f["real_fps"]}.']
    L += ['', 'Лист: viewer.jpg (рамка плана = худший гейт этого плана).']
    return '\n'.join(L) + '\n'


def _arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else default


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
        print(__doc__); return 2
    mp4 = sys.argv[1]
    cuts = _arg('--cuts')
    res = view(mp4, _arg('--out', os.path.splitext(mp4)[0] + '-viewer'), _arg('--ref'), _arg('--final'),
               [float(x) for x in cuts.split(',')] if cuts else None)
    print(report_md(res))
    return 1 if res['col'] == 'red' else 0


if __name__ == '__main__':
    sys.exit(main())
