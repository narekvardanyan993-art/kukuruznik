#!/usr/bin/env python3
"""Лист проверки ролика Veo: вырезка | кадр 0 | 25% | 50% | 75% | последний + средняя разница (серый, 0–255) первого/последнего с вырезкой.
python3 tools/veo_sheet.py <ролик.mp4> <вырезка.png> <папка-вывода>"""
import os
import subprocess
import sys

from PIL import Image, ImageChops, ImageStat

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF, FP = R + '/_bin/ffmpeg', R + '/_bin/ffprobe'


def main(video, crop, out):
    os.makedirs(out, exist_ok=True)
    dur = float(subprocess.check_output([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video]))
    ts = [0.05, dur * 0.25, dur * 0.5, dur * 0.75, dur - 0.08]
    names = ['crop']
    subprocess.run([FF, '-v', 'error', '-y', '-i', crop, '-vf', 'scale=480:270', out + '/crop.png'], check=True)
    for i, t in enumerate(ts):
        subprocess.run([FF, '-v', 'error', '-y', '-ss', str(t), '-i', video, '-frames:v', '1', '-vf', 'scale=480:270', out + '/f%d.png' % i], check=True)
        names.append('f%d' % i)
    ims = [Image.open(out + '/' + n + '.png').convert('RGB') for n in names]
    sheet = Image.new('RGB', (480 * 3, 270 * 2))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 3) * 480, (i // 3) * 270))
    sheet.save(out + '/sheet.jpg', quality=85)
    cr = ims[0].convert('L')

    def dif(a):
        return round(ImageStat.Stat(ImageChops.difference(cr, a.convert('L'))).mean[0], 1)
    print(os.path.basename(video), 'длина', round(dur, 2), 'первый≠вырезка', dif(ims[1]), 'последний≠вырезка', dif(ims[5]))


if __name__ == '__main__':
    main(*sys.argv[1:4])
