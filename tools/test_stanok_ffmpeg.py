#!/usr/bin/env python3
"""Тест поиска ffmpeg в станке: python3 tools/test_stanok_ffmpeg.py (код 0 — зелёный).
Без CHKA_FFMPEG берётся ROOT/_bin/ffmpeg, как в build_video.py; заданный CHKA_FFMPEG не перебивается; PATH не меняется."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stanok          # noqa: E402
import stanok_actor    # noqa: E402

ok = True


def check(name, cond):
    global ok
    print(('OK   ' if cond else 'FAIL ') + name)
    ok = ok and bool(cond)


path0 = os.environ.get('PATH')
saved = os.environ.pop('CHKA_FFMPEG', None)
try:
    found = stanok.ensure_ffmpeg()
    check('найден без CHKA_FFMPEG', found and Path(found).is_file())
    if (stanok.ROOT / '_bin' / 'ffmpeg').is_file():
        check('это _bin/ffmpeg (как build_video)', Path(found) == stanok.ROOT / '_bin' / 'ffmpeg')
    check('stanok_actor.ffmpeg() = найденный', stanok_actor.ffmpeg() == found)
    check('PATH не изменён', os.environ.get('PATH') == path0)
    os.environ['CHKA_FFMPEG'] = '/custom/ffmpeg'
    check('заданный CHKA_FFMPEG не перебит', stanok.ensure_ffmpeg() == '/custom/ffmpeg')
finally:
    os.environ.pop('CHKA_FFMPEG', None)
    if saved:
        os.environ['CHKA_FFMPEG'] = saved

pf = stanok_actor.passthrough_flag
check('ffmpeg 4.4 → -vsync', pf('ffmpeg version 4.4.1 Copyright') == '-vsync')
check('ffmpeg 4.4-static → -vsync', pf('ffmpeg version 4.4-static https://x') == '-vsync')
check('ffmpeg 5.0 → -vsync', pf('ffmpeg version 5.0.3') == '-vsync')
check('ffmpeg 5.1 → -fps_mode', pf('ffmpeg version 5.1.2') == '-fps_mode')
check('ffmpeg 6.1 → -fps_mode', pf('ffmpeg version 6.1') == '-fps_mode')
check('ffmpeg n7.0 → -fps_mode', pf('ffmpeg version n7.0-1') == '-fps_mode')
check('версия не опознана → -fps_mode', pf('ffmpeg version git-2024-01-01') == '-fps_mode')
sys.exit(0 if ok else 1)
