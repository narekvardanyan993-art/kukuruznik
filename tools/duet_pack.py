#!/usr/bin/env python3
"""Архив материалов ролика для Duet (облако), без ИИ (советник 18.12).
Собирает всё, чего нет в git, но нужно сборщику: пул фото сцены, голос, музыку подложек, все звуки content/sfx,
и кладёт <имя>.zip в ~/chka-helper/gdrive-1/duet-pack/ — папка сама уходит на Google Диск (основной аккаунт, Duet A видит).
  python3 tools/duet_pack.py content/scenes/<имя>.json [--to <папка>]
"""
import json, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def tracked(p):
    return subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT, capture_output=True).returncode == 0

def files_for(scene):
    d = json.loads((ROOT / scene).read_text())
    out = set()
    if d.get('pool'):
        pool = ROOT / d['pool']
        out |= {p for p in pool.rglob('*') if p.is_file() and '_doubt' not in p.parts}
        md = pool.parent / (pool.name.rstrip('/') + '.md')
        if md.exists(): out.add(md)
    v = d.get('voice') or {}
    for k in ('mp3', 'words'):
        if isinstance(v, dict) and v.get(k): out.add(ROOT / v[k])
    for b in d.get('beds', []):
        if b.get('file'): out.add(ROOT / b['file'])
    out |= {p for p in (ROOT / 'content/sfx').rglob('*') if p.is_file()}
    return sorted(p for p in out if p.exists() and not tracked(p.relative_to(ROOT)))

def main(a):
    scene = a[0]
    to = Path(a[a.index('--to') + 1]) if '--to' in a else Path.home() / 'chka-helper/gdrive-1/duet-pack'
    if not to.exists():
        alt = Path.home() / 'mnt/chka-helper/gdrive-1/duet-pack'   # из ВМ советника
        to = alt if alt.parent.exists() else to
    to.mkdir(parents=True, exist_ok=True)
    fs = files_for(scene)
    z = to / (Path(scene).stem + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for p in fs: zf.write(p, p.relative_to(ROOT))
    # коннектор Диска у Duet качает ≤ 10 МБ → режем на части ≤ 9 МБ: <имя>.part.00, .01 … (склеить: cat <имя>.part.* > <имя>.zip)
    data = z.read_bytes(); step = 9_000_000; n = 0
    for i in range(0, len(data), step):
        (to / f'{z.stem}.part.{n:02d}').write_bytes(data[i:i + step]); n += 1
    print(f'{z}  файлов {len(fs)}  {len(data)/1e6:.1f} МБ → частей {n} (≤ 9 МБ) — склеить cat {z.stem}.part.* > {z.name}, распаковать в корень репо')

if __name__ == '__main__':
    main(sys.argv[1:])
