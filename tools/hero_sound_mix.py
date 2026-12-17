#!/usr/bin/env python3
"""hero_sound_mix.py — превью «иконка + звук»: подмешивает звуки иконок (layouts.ICON_SOUND, лучший вариант) в немое превью.

  node content/remotion/icons/hero_render.mjs --sound --out report/hero-icons     # немое видео
  python3 tools/hero_sound_mix.py [--silent report/hero-icons/sound-preview-silent.mp4] [--out report/hero-icons/sound-preview.mp4] [--variant 1|2]

Звук каждой иконки встаёт в at + lead (из ICON_SOUND) — на рисование линии; ходит через «дорогую» цепочку sound_system.SFX_CHAIN.
--variant 2 — взять второй вариант каждого смысла (для A/B-прослушки).
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import layouts as lay  # noqa: E402
import sound_system as ss  # noqa: E402

ORDER = ['family', 'house', 'build', 'question', 'time', 'loss']   # как в HeroSound.tsx
STEP = 2.0
GAIN_DB = -8.0   # превью без голоса: файлы выровнены по пику −6 dB, под телефон это тихо-«дорого», не громко


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--silent', default='report/hero-icons/sound-preview-silent.mp4')
    ap.add_argument('--out', default='report/hero-icons/sound-preview.mp4')
    ap.add_argument('--variant', type=int, default=1)
    a = ap.parse_args()
    ff = str(ROOT / '_bin' / 'ffmpeg')
    ins, fl, labs = [], [], []
    for n, m in enumerate(ORDER):
        files, _, lead = lay.ICON_SOUND[m]
        f = ss.soft_file(ROOT / lay.SFX / f'{files[(a.variant - 1) % len(files)]}.mp3')
        ms = int(round((n * STEP + 0.08 + lead) * 1000))   # иконка рисуется с at + 0,08 с
        ins += ['-i', str(f)]
        fl.append(f'[{n + 1}:a]{ss.SFX_CHAIN},volume={GAIN_DB}dB,adelay={ms}|{ms}[s{n}]')
        labs.append(f'[s{n}]')
    flt = ';'.join(fl) + ';' + ''.join(labs) + f'amix=inputs={len(ORDER)}:normalize=0,apad=whole_dur={STEP * len(ORDER)}[a]'
    subprocess.run([ff, '-v', 'error', '-y', '-i', a.silent, *ins, '-filter_complex', flt, '-map', '0:v', '-map', '[a]', '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '192k', '-shortest', a.out], check=True)
    print(a.out)


if __name__ == '__main__':
    main()
