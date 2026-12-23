#!/usr/bin/env python3
"""Тесты мини-оптимизатора Мака: python3 tools/test_mac_optimize.py
Главное: Chrome запущен → клоны code_sign_clone не трогаем; Chrome закрыт → старше 2 суток, кроме 2 новейших; в temp — только свои шаблоны старше суток."""
import os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SH = ROOT / 'tools' / 'mac_optimize.sh'
H = 3600


def mk(p, age_h):
    p.mkdir(parents=True); (p / 'f.bin').write_text('x')
    t = time.time() - age_h * H
    os.utime(p / 'f.bin', (t, t)); os.utime(p, (t, t))
    return p


def run(tmp, chrome, dry=False):
    env = dict(os.environ, MAC_OPT_CLONES=str(tmp / 'clones'), MAC_OPT_TMP=str(tmp / 'T'), MAC_OPT_OUT=str(tmp / 'out'), MAC_OPT_CHROME=chrome)
    r = subprocess.run(['/bin/bash', str(SH)] + (['--dry-run'] if dry else []), env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return (tmp / 'out' / 'mac-optimize.log').read_text(encoding='utf-8')


def clones(tmp, ages=(1, 10, 50, 60, 70, 80)):
    return [mk(tmp / 'clones' / ('c%d' % i), a) for i, a in enumerate(ages)]   # c0 новейший (1 ч), c1 10 ч — свежие; c2..c5 старше 2 суток


def t_chrome_running_keeps_clones():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); cs = clones(tmp)
        log = run(tmp, '1')
        assert all(c.exists() for c in cs), 'Chrome запущен — клоны трогать нельзя'
        assert 'Chrome запущен — пропуск' in log


def t_chrome_closed_cleans_old_keeps_two_newest():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); cs = clones(tmp, ages=(60, 70, 80, 90, 1, 10))   # новейшие по mtime — c4 (1 ч) и c5 (10 ч)
        run(tmp, '0')
        alive = [c.name for c in cs if c.exists()]
        assert alive == ['c4', 'c5'], alive
    with tempfile.TemporaryDirectory() as t:   # все свежие (< 2 суток) — ничего не удаляется
        tmp = Path(t); cs = clones(tmp, ages=(1, 2, 3, 4, 5))
        run(tmp, '0'); assert all(c.exists() for c in cs)
    with tempfile.TemporaryDirectory() as t:   # старые, но их всего 2 — это и есть «2 новейших»
        tmp = Path(t); cs = clones(tmp, ages=(100, 200))
        run(tmp, '0'); assert all(c.exists() for c in cs)


def t_dry_run_deletes_nothing():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); cs = clones(tmp); old = mk(tmp / 'T' / 'remotion-abc', 48)
        log = run(tmp, '0', dry=True)
        assert all(c.exists() for c in cs) and old.exists() and '[dry-run]' in log


def t_temp_only_own_patterns_older_than_day():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); T = tmp / 'T'
        gone = [mk(T / n, 30) for n in ('remotion-1', 'stanok-x', 'chka-gate-9', 'p5-site-z', 'playwright_chromiumdev_profile-1', 'puppeteer_dev_chrome_profile-1')]
        keep = [mk(T / 'remotion-new', 2), mk(T / 'other-old', 500), mk(T / 'com.apple.thing', 500)]
        target = mk(tmp / 'outside', 500); (T / 'stanok-link').symlink_to(target)
        os.utime(T / 'stanok-link', (time.time() - 99 * H,) * 2, follow_symlinks=False)
        run(tmp, '0')
        assert not any(p.exists() for p in gone), [p.name for p in gone if p.exists()]
        assert all(p.exists() for p in keep) and target.exists() and (target / 'f.bin').exists()


def t_puppeteer_profile_kept_while_chrome_runs():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); T = tmp / 'T'
        pp = mk(T / 'puppeteer_dev_chrome_profile-1', 30); rm = mk(T / 'remotion-1', 30)
        run(tmp, '1')
        assert pp.exists() and not rm.exists()


def t_report_and_free_line():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); log = run(tmp, '0')
        assert 'диск: свободно' in log and 'своп:' in log and 'топ-5 по памяти' in log, log
        line = (tmp / 'out' / 'mac-free.txt').read_text(encoding='utf-8').strip()
        import re
        assert re.fullmatch(r'Мак: свободно \d+ ГБ', line), line


def daily_env(tmp):
    """Мини-репозиторий для правил (г)(д)(е)."""
    import datetime
    R = tmp / 'repo'; out = R / 'content' / 'out'; out.mkdir(parents=True); (R / '_private').mkdir()
    day = lambda n: (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
    for n in ('old', 'fresh', 'unlisted'):
        (out / (n + '.mp4')).write_text('v'); (out / (n + '.json')).write_text('{}'); (out / (n + '-cover.jpg')).write_text('c')
    (R / '_private' / 'meta-done.tsv').write_text('%s\told\n%s\tfresh\n../evil\t../x\n' % (day(5), day(1)))
    mk(out / '_v2' / 'a-old', 80); mk(out / '_v2' / 'b-new', 5); mk(out / '_prev' / 'p-old', 80); mk(out / '_prev' / 'p-new', 5)
    for n, a in (('r-old', 24 * 9), ('r-new', 24 * 2), ('refs', 24 * 30), ('voice-x', 24 * 30), ('icons-1', 24 * 30), ('optimize-first-run', 24 * 30),
                 ('moves-library', 24 * 30), ('lessons-yt', 24 * 30), ('video-vision', 24 * 30), ('launchd', 24 * 30), ('script-train', 24 * 30)):
        mk(R / 'report' / n, a)
    # папка со старой «шапкой», но свежим файлом внутри — не трогать
    d = mk(R / 'report' / 'r-mixed', 24 * 9); (d / 'new.txt').write_text('n')
    return R


def run_daily(tmp, R, *extra):
    env = dict(os.environ, MAC_OPT_ROOT=str(R), MAC_OPT_CLONES=str(tmp / 'clones'), MAC_OPT_TMP=str(tmp / 'T'), MAC_OPT_OUT=str(tmp / 'out'), MAC_OPT_CHROME='0')
    r = subprocess.run(['/bin/bash', str(SH), *extra], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return (tmp / 'out' / 'mac-optimize.log').read_text(encoding='utf-8')


def t_daily_rules():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); R = daily_env(tmp); out = R / 'content' / 'out'
        log = run_daily(tmp, R)
        assert not (out / 'old.mp4').exists() and (out / 'old.json').exists() and (out / 'old-cover.jpg').exists()   # только mp4, сцена/обложка остаются
        assert (out / 'fresh.mp4').exists() and (out / 'unlisted.mp4').exists()                                      # < 3 дней и не из списка — живы
        assert not (out / '_v2' / 'a-old').exists() and (out / '_v2' / 'b-new').exists()
        assert not (out / '_prev' / 'p-old').exists() and (out / '_prev' / 'p-new').exists() and (out / '_prev').is_dir()
        rp = R / 'report'
        assert not (rp / 'r-old').exists()
        assert all((rp / n).exists() for n in ('r-new', 'r-mixed', 'refs', 'voice-x', 'icons-1', 'optimize-first-run', 'moves-library', 'lessons-yt', 'video-vision', 'launchd', 'script-train'))
        assert 'удалено:' in log and 'МБ' in log


def t_list_mode_writes_list_deletes_nothing():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t); R = daily_env(tmp); lst = R / 'report' / 'optimize-first-run.md'
        run_daily(tmp, R, '--list', str(lst))
        txt = lst.read_text(encoding='utf-8')
        assert 'old.mp4' in txt and 'a-old' in txt and 'r-old' in txt and 'r-new' not in txt and 'refs' not in txt, txt
        assert (R / 'content' / 'out' / 'old.mp4').exists() and (R / 'report' / 'r-old').exists()


def t_plist():
    p = ROOT / 'report' / 'launchd' / 'am.chka.optimize.plist'
    import shutil
    if shutil.which('plutil'):      # plutil есть только на Маке; без него строку проверяет plistlib ниже (T16)
        r = subprocess.run(['plutil', '-lint', str(p)], capture_output=True, text=True)
        if r.returncode != 0: assert False, r.stdout + r.stderr
    else:
        print('пропущено: нет plutil (только на Маке), plist проверен plistlib')
    import plistlib
    d = plistlib.loads(p.read_bytes())
    assert d['Label'] == 'am.chka.optimize' and d['RunAtLoad'] is True
    assert d['StartCalendarInterval'] == {'Hour': 5, 'Minute': 0}
    assert d['ProgramArguments'][-1].endswith('tools/mac_optimize.sh')


if __name__ == '__main__':
    n = 0
    for k, f in list(globals().items()):
        if k.startswith('t_'): f(); n += 1; print('ok', k)
    print('%d тестов зелёные' % n)
