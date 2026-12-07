#!/usr/bin/env python3
"""Формат 07 «живой музей» — ролик = запись экрана сайта (кадры от tools/record_site.mjs), не шаблон build_video.

  python3 tools/build_site_video.py <имя> <папка-кадров> [--music stone-memory] [--cover-sec 11.8] [--sheet]
Делает content/out/<имя>.mp4 (1080×1920, 60 к/с, музыка тихо, в конце 1,5 с «chka.am»), <имя>-cover.jpg (кадр движка),
<имя>-screen.json (отчёт проверок; его читает build_video.py --publish-check). Голоса нет, плашек нет, меню в кадре нет.
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'content/out'
FF = str(ROOT / '_bin/ffmpeg')
FONT = ROOT / 'engine/fonts/NotoSerif-latin.woff2'
HOLD, XF, OUTRO = 0.45, 0.15, 1.5      # обложка держится 0,30 с + растворение 0,15 с (как у шаблона), хвост 1,5 с
LUFS, TP_MAX = -20.0, -1.8             # ролик без голоса (chka-log 17.11)


def run(args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'ffmpeg: {r.stderr[-800:]}')
    return r.stderr


def outro_png(path):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1080, 1920
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = im.load()
    for y in range(H):                               # мягкая тень снизу: подпись читается на любом кадре
        a = int(150 * max(0, (y - H * 0.62) / (H * 0.38)) ** 1.6)
        for x in range(0, W):
            px[x, y] = (12, 10, 8, a)
    f = ImageFont.truetype(str(FONT), 64)
    try:
        f.set_variation_by_axes([400])
    except Exception:
        pass
    d = ImageDraw.Draw(im)
    text, sp = 'chka.am', 10
    w = sum(d.textlength(c, font=f) + sp for c in text) - sp
    x = (W - w) / 2
    for c in text:
        d.text((x, 1700), c, font=f, fill=(244, 236, 220, 235))
        x += d.textlength(c, font=f) + sp
    im.save(path)


def loud(f, extra=()):
    err = subprocess.run([FF, '-hide_banner', '-nostats', '-i', str(f), *extra, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    sm = err[err.rfind('Summary:'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', sm).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', sm).group(1))


def main(argv):
    name, frames = argv[0], Path(argv[1])
    music = argv[argv.index('--music') + 1] if '--music' in argv else 'stone-memory'
    cov_sec = float(argv[argv.index('--cover-sec') + 1]) if '--cover-sec' in argv else 11.8
    rec = json.loads((frames / 'record.json').read_text(encoding='utf-8'))
    fps, dur = rec['fps'], rec['dur']
    tmp = OUT / f'.{name}-tmp'
    tmp.mkdir(exist_ok=True)
    cover = OUT / f'{name}-cover.jpg'
    src = frames / f'f{int(cov_sec * fps):05d}.jpg'
    cover.write_bytes(src.read_bytes())                          # обложка — кадр самого движка (ночь/снег), не рисунок кодом
    total = HOLD - XF + dur
    png = tmp / 'outro.png'
    outro_png(png)
    mus = ROOT / f'content/music/{music}.mp3'
    # звук: тихая музыка, вход 1 с, выход 1,5 с; усиление — к −20 LUFS по замеру
    seg = tmp / 'mus.wav'
    fade = f'afade=t=in:d=1.0,afade=t=out:st={total - 1.5:.2f}:d=1.5'
    run([FF, '-y', '-i', str(mus), '-t', f'{total:.3f}', '-af', f'{fade},apad=whole_dur={total:.3f}', '-ar', '48000', '-ac', '2', str(seg)])
    i0, _ = loud(seg)
    g = LUFS - i0
    mix = tmp / 'mix.wav'
    run([FF, '-y', '-i', str(seg), '-af', f'volume={g:.2f}dB,alimiter=limit=0.8:level=disabled', str(mix)])
    i1, tp = loud(mix)
    t0 = total - OUTRO
    fc = (f'[0:v]scale=1080:1920,format=yuv420p,setsar=1[a];[1:v]format=yuv420p,setsar=1[b];'
          f'[a][b]xfade=transition=fade:duration={XF}:offset={HOLD - XF}[v0];'
          f'[2:v]format=rgba,fade=t=in:st={t0:.2f}:d=0.5:alpha=1[o];[v0][o]overlay=format=auto,format=yuv420p[v]')
    mp4 = OUT / f'{name}.mp4'
    run([FF, '-y', '-loop', '1', '-framerate', str(fps), '-t', f'{HOLD}', '-i', str(cover), '-framerate', str(fps), '-i', str(frames / 'f%05d.jpg'),
         '-loop', '1', '-framerate', str(fps), '-t', f'{total:.3f}', '-i', str(png), '-i', str(mix),
         '-filter_complex', fc, '-map', '[v]', '-map', '3:a', '-r', str(fps), '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
         '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-t', f'{total:.3f}', str(mp4)])
    pr = json.loads(subprocess.run([str(ROOT / '_bin/ffprobe'), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(mp4)],
                                   capture_output=True, text=True).stdout)
    v = next(s for s in pr['streams'] if s['codec_type'] == 'video')
    a = next((s for s in pr['streams'] if s['codec_type'] == 'audio'), None)
    n, d = map(int, v['r_frame_rate'].split('/'))
    R = {'format': '07', 'name': name, 'engine': rec['version'], 'size': [v['width'], v['height']], 'fps': n / d, 'duration': float(pr['format']['duration']),
         'audio': bool(a), 'music': music, 'lufs': i1, 'true_peak': tp, 'voice': 'none', 'outro_sec': OUTRO,
         'ui_visible': rec['ui_visible'], 'page_errors': rec['page_errors']}
    err = []
    if R['size'] != [1080, 1920]: err.append(f'размер {R["size"]} — нужно 1080×1920')
    if abs(R['fps'] - 60) > 0.01: err.append(f'{R["fps"]} к/с — нужно 60')
    if not 12 <= R['duration'] <= 15: err.append(f'длина {R["duration"]:.2f} с — нужно 12–15')
    if not R['audio']: err.append('нет звука')
    if abs(i1 - LUFS) > 1.5: err.append(f'громкость {i1} LUFS — цель {LUFS} ±1,5')
    if tp > TP_MAX: err.append(f'пик {tp} dBFS выше {TP_MAX}')
    if R['ui_visible']: err.append(f'меню/кнопки в кадре: {R["ui_visible"]}')
    if R['page_errors']: err.append(f'ошибок движка: {R["page_errors"]}')
    R['verdict'] = 'red' if err else 'green'
    R['errors'] = err
    (OUT / f'{name}-screen.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
    if '--sheet' in argv:
        run([FF, '-y', '-i', str(mp4), '-vf', 'fps=0.75,scale=216:384,tile=10x1', '-frames:v', '1', str(OUT / f'{name}-sheet.jpg')])
    print(json.dumps(R, ensure_ascii=False))
    return 1 if err else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
