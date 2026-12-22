"""Быстрый режим проверки станка (B31, 19.12; Нарек: «проверки жрут время»). Тот же `stanok.py check`, те же гейты и пороги — меняется
только порядок работы:
  python3 tools/stanok_fast.py tests/pogos-petros tests/surb-nikolay      # оба здания
  python3 tools/stanok_fast.py tests/<slug> --jobs 3                       # сколько Chrome одновременно (по умолчанию: ядра / 2, не меньше 1)
  python3 tools/stanok_fast.py tests/<slug> --no-cache                     # не брать прошлые зелёные результаты
  python3 tools/stanok_fast.py tests/<slug> --gate G16,G18 --frames 3,5    # как у check

Почему полный check долгий (замер в облаке 19.12): гейты идут строго по очереди, и почти каждый — свой запуск Chrome с программным
WebGL (swiftshader): одно ядро на запуск, остальные простаивают. G16 и G17 запускают Chrome на каждый кадр отдельно, WebKit повторяет
G16/G17/G19 ещё раз. Что делает быстрый режим:
  1. Параллельно — гейты, которым чужая нагрузка не мешает (их числа не про время): каждый гейт — свой `stanok.py check --gate …`.
     Самые долгие ещё и по кадрам: G1 (кадры с ветром), G7 и G18 (все кадры), G10 (кадры с изюминками), G16 (кадры с героями) —
     ровно те кадры, что гейт берёт сам, каждый кадр — свой заход (в облаке G7 всего Погоса одним запуском Chrome не влезал в 15 мин).
  2. Отдельно и по одному, когда остальное кончилось, — гейты, которые мерят время: G12 (панель ≤ 300 мс) и G19 (ступень качества,
     цена шоу). Их числа при нагрузке неверны, поэтому они никогда не идут рядом с другими.
  3. Кэш зелёного: результат гейта хранится с ключом — sha собранного движка (viewer.js, prep.js, page.html, build.lock.json), всех
     tools/stanok*, файлов здания (tests/<slug>, кроме report/), Chrome, списка кадров. Ключ тот же — гейт не гоняется, в итоге
     «зелёный (кэш)». Красное и пропущенное не кэшируется никогда: оно всегда гоняется заново.
  4. Потолки времени одного запуска G16/G17 (STANOK_G16_CAP, STANOK_G17_CAP, 180 с) при параллельной работе подняты до 900 с: это
     защита от зависшего Chrome, а не порог качества — под нагрузкой кадр честно считается дольше, а не «краснеет».
Итог — как у check: «ИТОГ: всё зелёное» или «ИТОГ: красных: N»; код 0 или 1. Кэш: report/stanok-fast/<здание>/.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALL = 'G1,G2,G3,G5,G6,G7,G8,G9,G10,G12,G13,G14,G15,G16,G17,G18,G19,G20,G21,G22,G23,G24'.split(',')
FILES = ['G2', 'G3', 'G5', 'G8', 'G9', 'G13', 'G14', 'G15', 'G21', 'G22', 'G24', 'G20']   # по файлам (+ короткие куски в Chrome) — одним заходом
TIMED = ['G12', 'G19']                                                                      # мерят время — только поодиночке, без чужой нагрузки
ENGINE = ['e2/viewer.js', 'e2/prep.js', 'e2/page.html', 'e2/build.lock.json']


def sha_files(paths):
    h = hashlib.sha256()
    for p in sorted(paths, key=str):
        p = Path(p)
        if p.is_file():
            h.update(str(p.relative_to(ROOT)).encode())
            h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def building_files(bdir):
    b = (ROOT / bdir).resolve()
    return [p for p in b.rglob('*') if p.is_file() and 'report' not in p.relative_to(b).parts]


def chrome_id():
    c = os.environ.get('CHKA_CHROME') or ''
    try:
        v = subprocess.run([c, '--version'], capture_output=True, text=True, timeout=30).stdout.strip() if c else ''
    except (OSError, subprocess.TimeoutExpired):
        v = ''
    return c + '|' + v


def job_key(bdir, gates, frames, base):
    h = hashlib.sha256((base + '|' + ','.join(gates) + '|' + (frames or '') + '|' + sha_files(building_files(bdir))).encode())
    return h.hexdigest()


def run_job(bdir, gates, frames, env):
    args = [sys.executable, str(ROOT / 'tools' / 'stanok.py'), 'check', bdir, '--gate', ','.join(gates)]
    if frames:
        args += ['--frames', frames]
    t0 = time.monotonic()
    r = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True, env=env)
    out = r.stdout + r.stderr
    lines = [l for l in out.splitlines() if not l.startswith('   · ') and not l.startswith('     готово за ') and not l.startswith('ВНИМАНИЕ: висят')]
    green = r.returncode == 0 and 'ИТОГ: всё зелёное' in out and 'ПРОПУЩЕН' not in out
    return {'gates': gates, 'rc': r.returncode, 'green': green, 'seconds': round(time.monotonic() - t0, 1),
            'lines': [l for l in lines if not l.startswith('ИТОГ:')], 'red': sum(1 for l in lines if ' КРАСНЫЙ' in l.split('(')[0])}


def split_frames(bdir, g):
    """Кадры, на которые гейт g делится в быстром режиме (те же, что гейт берёт без --frames), или None — гейт целиком."""
    b = json.loads(((ROOT / bdir) / 'building.e2.json').read_text(encoding='utf-8'))
    fr = b['frames']
    acts = lambda f: (f.get('effects', {}).get('actors') or {}).get('list') or []
    if g in ('G7', 'G18'):
        return list(range(len(fr)))
    if g == 'G1':
        return [i for i, f in enumerate(fr) if (f.get('effects', {}).get('wind') or {}).get('on')]
    if g == 'G10':
        return [i for i, f in enumerate(fr) if any(a.get('emotion') for a in acts(f))]
    if g == 'G16':
        return [i for i, f in enumerate(fr) if acts(f)]
    return None


def plan(gates):
    par = [[g] for g in gates if g not in FILES and g not in TIMED]
    files = [g for g in gates if g in FILES]
    if files:
        par.insert(0, files)
    return par, [[g] for g in gates if g in TIMED]


def fast(bdirs, gates, frames=None, jobs=None, cache=True):
    jobs = jobs or max(1, (os.cpu_count() or 2) // 2)
    env = dict(os.environ, STANOK_G16_CAP=os.environ.get('STANOK_G16_CAP', '900'), STANOK_G17_CAP=os.environ.get('STANOK_G17_CAP', '900'))
    base = sha_files([ROOT / p for p in ENGINE] + sorted((ROOT / 'tools').glob('stanok*'))) + '|' + chrome_id()
    t0 = time.monotonic()
    todo, timed, done = [], [], {}
    for b in bdirs:
        par, tm = plan(gates)
        jobs_b = []
        for g in par:
            sf = split_frames(b, g[0]) if len(g) == 1 and not frames else None
            if sf and len(sf) > 1:
                jobs_b += [('par', g, str(i)) for i in sf]
            else:
                jobs_b.append(('par', g, frames))
        jobs_b += [('timed', g, frames) for g in tm]
        for kind, g, fr in jobs_b:
                key = job_key(b, g, fr, base)
                cp = ROOT / 'report' / 'stanok-fast' / Path(b).name / ('%s%s.json' % ('-'.join(g), ('-f' + fr) if fr and fr != frames else ''))
                if cache and cp.is_file():
                    try:
                        old = json.loads(cp.read_text(encoding='utf-8'))
                    except ValueError:
                        old = {}
                    if old.get('key') == key and old.get('green'):
                        old['cached'] = True
                        done[(b, tuple(g), fr)] = old
                        continue
                (todo if kind == 'par' else timed).append((b, g, fr, key, cp))
    def one(item):
        b, g, fr, key, cp = item
        res = run_job(b, g, fr, env)
        res['key'] = key
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
        print('  %s %s%s — %s за %d с' % (Path(b).name, ','.join(g), (' кадр %d' % (int(fr) + 1)) if fr and fr != frames else '', 'зелёный' if res['green'] else ('красных %d' % res['red'] if res['red'] else 'не зелёный'), res['seconds']), flush=True)
        return item, res
    # долгие гейты — первыми, чтобы хвост не ждал одного G16
    order = {'G16': 0, 'G17': 1, 'G10': 2, 'G1': 3, 'G7': 4, 'G6': 5, 'G18': 6, 'G23': 7, 'G20': 8}
    todo.sort(key=lambda it: order.get(it[1][0], 9))
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for (b, g, fr, _, _), res in ex.map(one, todo):
            done[(b, tuple(g), fr)] = res
    for item in timed:
        (b, g, fr, _, _), res = one(item)
        done[(b, tuple(g), fr)] = res
    bad = 0
    for b in bdirs:
        print('== %s' % b)
        for (bb, g, fr), res in sorted(done.items(), key=lambda kv: (ALL.index(kv[0][1][0]) if kv[0][1][0] in ALL else 99, int(kv[0][2]) if (kv[0][2] or '').isdigit() else -1)):
            if bb != b:
                continue
            tag = (' [кадр %d]' % (int(fr) + 1)) if fr and fr != frames else ''
            for l in res['lines']:
                head = l.split(' ')[0]
                if head in g and (' зелёный' in l or ' КРАСНЫЙ' in l):
                    l = l.replace(head, head + tag, 1)
                    if res.get('cached'):
                        l = l.replace(' зелёный', ' зелёный (кэш)', 1)
                print(l)
            bad += res['red'] or (0 if res['green'] or res['rc'] == 0 else 1)
    print('ВРЕМЯ: %d с (параллельно: %d Chrome; из кэша: %d гейт-заходов)' % (time.monotonic() - t0, jobs, sum(1 for r in done.values() if r.get('cached'))))
    print('ИТОГ: %s' % ('всё зелёное' if not bad else 'красных: %d' % bad))
    return 1 if bad else 0


def main(argv):
    opt, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a.startswith('--'):
            if a in ('--no-cache',):
                opt[a[2:]] = True
            else:
                opt[a[2:]] = argv[i + 1]
                i += 1
        else:
            pos.append(a)
        i += 1
    if not pos:
        raise SystemExit(__doc__)
    gates = opt['gate'].split(',') if opt.get('gate') else ALL
    return fast(pos, gates, opt.get('frames'), int(opt['jobs']) if opt.get('jobs') else None, not opt.get('no-cache'))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
