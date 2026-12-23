#!/usr/bin/env python3
"""Лист кадров по строкам субтитров ролика sbor: tools/subs_sheet.py <ролик.mp4> <report/sbor/<имя>/plan.json> <лист.jpg> [--at 13,14.5,...] [--cols 8]

Кадр на каждую строку субтитров (и на вопрос крупно) — в миг, когда видны все её слова (последнее слово + 0,12 с);
под кадром — номер, время и текст строки из плана. --at — ещё кадры на заданных секундах (отдельным листом <лист>-at.jpg).
Только ffmpeg из _bin и PIL; в сеть не ходит.
"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.path.join(ROOT, '_bin', 'ffmpeg')
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'   # армянский + кириллица + цифры (у Noto Armenian кириллицы нет)
TW, TH = 270, 480


def frame(mp4, t):
    r = subprocess.run([FF, '-v', 'error', '-ss', f'{t:.3f}', '-i', mp4, '-frames:v', '1', '-vf', f'scale={TW}:{TH}', '-f', 'image2pipe', '-vcodec', 'png', '-'],
                       capture_output=True)
    from io import BytesIO
    return Image.open(BytesIO(r.stdout)).convert('RGB')


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def sheet(mp4, items, out, cols):
    rows = (len(items) + cols - 1) // cols
    cap = 64
    img = Image.new('RGB', (cols * TW, rows * (TH + cap)), (24, 22, 20))
    d = ImageDraw.Draw(img)
    f1, f2 = font(15), font(17)
    for i, (t, head, text) in enumerate(items):
        x, y = (i % cols) * TW, (i // cols) * (TH + cap)
        img.paste(frame(mp4, t), (x, y))
        d.text((x + 6, y + TH + 4), head, fill=(240, 196, 109), font=f1)
        d.text((x + 6, y + TH + 26), text[:30], fill=(245, 240, 230), font=f2)
    img.save(out, quality=86)
    return out


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__); sys.exit(2)
    mp4, plan_f, out = a[:3]
    cols = int(a[a.index('--cols') + 1]) if '--cols' in a else 8
    P = json.load(open(plan_f, encoding='utf8'))
    items = []
    lines = [(s['words'], s['e']) for s in P['subs']]
    lines += [(q['askT']['words'], q['askT']['t1']) for q in P['plans'] if q.get('askT')]
    lines.sort(key=lambda x: x[0][0]['s'])
    for n, (ws, e) in enumerate(lines, 1):
        t = min(ws[-1]['s'] + 0.12, e - 0.02)
        items.append((t, f'{n} · {t:.2f} с', ' '.join(w['w'] for w in ws)))
    print(sheet(mp4, items, out, cols), len(items), 'строк')
    if '--at' in a:
        ts = [float(x) for x in a[a.index('--at') + 1].split(',')]
        o2 = out.replace('.jpg', '-at.jpg')
        print(sheet(mp4, [(t, f'{t:.2f} с', '') for t in ts], o2, cols))


if __name__ == '__main__':
    main()
