#!/usr/bin/env python3
"""Нарек сам кладёт новый ключ: python3 tools/key_set.py polar|cloudflare|claude-a  — вставить (на экране ничего не видно), Enter.
claude-a — запасной ключ раннера (этот аккаунт) → _private/.claude-a-token. Остальные → _private/sales-keys.json. Ключ никуда не печатается."""
import getpass
import json
import os
import sys
from pathlib import Path

F = Path(__file__).resolve().parent.parent / '_private' / 'sales-keys.json'
NAMES = {'polar': 'polar_token', 'cloudflare': 'cloudflare_api_token'}
A = F.parent / '.claude-a-token'
if sys.argv[1:] == ['claude-a']:
    v = ''.join(getpass.getpass('Вставь ключ Claude и нажми Enter — на экране ничего не появится: ').split())
    if not v.startswith('sk-ant-oat') or len(v) < 100:
        sys.exit('Это не похоже на ключ Claude (начинается с sk-ant-oat), ничего не менял.')
    B = F.parent / '.claude-b-token'
    if (A.is_file() and A.read_text().strip() == v) or (B.is_file() and B.read_text().strip() == v):
        sys.exit('Такой ключ уже стоит, ничего не менял.')
    t = A.with_suffix('.tmp')
    t.write_text(v + '\n')
    os.chmod(t, 0o600)
    os.replace(t, A)
    sys.exit('готово: ключ записан')
if len(sys.argv) != 2 or sys.argv[1] not in NAMES:
    sys.exit('Так: python3 tools/key_set.py polar   или   cloudflare')
d = json.loads(F.read_text(encoding='utf-8')) if F.is_file() else {}
v = getpass.getpass('Вставь новый ключ (%s) и нажми Enter — на экране ничего не появится: ' % sys.argv[1]).strip()
if len(v) < 20 or ' ' in v:
    sys.exit('Это не похоже на ключ, ничего не менял.')
if v == d.get(NAMES[sys.argv[1]]):
    sys.exit('Это старый ключ, ничего не менял. Нужен новый.')
d[NAMES[sys.argv[1]]] = v
t = F.with_suffix('.tmp')
t.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
os.chmod(t, 0o600)
os.replace(t, F)
print('готово: новый ключ записан')
