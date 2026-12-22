#!/usr/bin/env python3
"""Самопроверка закона «обложка не дубль» (09.12): python3 tools/test_cover_dup.py
Старая обложка r24 против r12 (то же здание) — красная; новая g-r24-cover2.jpg — зелёная; r12 против более ранних — не красит чужие здания."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_video as bv

OUT = ROOT / 'content/out'
if not (OUT / 'g-r24-cover.jpg').exists():   # content/out вне git: на клоне без роликов — пропуск (T12)
    print('пропущено: нет content/out/g-r24-cover.jpg (обложки вне git)')
    sys.exit(0)
bad = bv.cover_dup_errors('g-r24', OUT / 'g-r24-cover.jpg')
assert bad and 'g-r12-cover.jpg' in ' '.join(bad), f'старая обложка r24 должна быть красной: {bad}'
print('красное (ожидалось):', bad[0])
ok = bv.cover_dup_errors('g-r24', OUT / 'g-r24-cover2.jpg')
assert not ok, f'новая обложка r24 должна быть зелёной: {ok}'
print('зелёное: g-r24-cover2.jpg')
assert not bv.cover_dup_errors('g-r11', OUT / 'g-r11-cover.jpg'), 'r11 (другое здание) краснеть не должна'
print('OK')
