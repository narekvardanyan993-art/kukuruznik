#!/usr/bin/env python3
"""Вход Veo для снежных кадров Погоса: дневной кадр + снежная правка Gemini (show_wx_*.png) по rect героя → вырезка окна, 1280x720.
python3 tools/veo_snow_in.py a|b   (a: окно 200,850,400,225 + show_wx_a_snow; b: окно 220,900,416,234 + show_wx_b_kennel_snow)"""
import os
import sys

from PIL import Image

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = R + '/tests/pogos-petros/frames/'
OUT = R + '/work/pogos-petros/veo/in/'
CFG = {
    'a': ('pogos_a.webp', 'show_wx_a_snow.png', (0.26, 0.66), (200, 850, 400, 225), 'L1_a_snow_v2_1280.png'),
    'b': ('pogos_b.webp', 'show_wx_b_kennel_snow.png', None, (220, 900, 416, 234), 'L3_b_snow_v2_1280.png'),
}


def main(k):
    base, wx, uv, (x, y, w, h), out = CFG[k]
    full = Image.open(F + base).convert('RGB')
    s = Image.open(F + wx).convert('RGBA')
    if uv is None:  # b: rect будки из building.json (кадр 1)
        uv = (0.4, 0.66)
    full.paste(s, (round(uv[0] * full.width), round(uv[1] * full.height)), s)
    full.crop((x, y, x + w, y + h)).resize((1280, 720), Image.LANCZOS).save(OUT + out)
    print(OUT + out)


if __name__ == '__main__':
    main(sys.argv[1])
