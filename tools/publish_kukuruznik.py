#!/usr/bin/env python3
"""Публикует страницу Кукурузника (chka.am/kukuruznik/) из kukuruznik/building.json на ЗАМОРОЖЕННОМ движке engine-k/ (копия e1.62; docs/STANOK.md §2.2; до заморозки — engine/).

  python3 tools/publish_kukuruznik.py --dry-run          # собрать во временной копии main, проверить, показать изменения (без коммита и пуша)
  python3 tools/publish_kukuruznik.py                    # опубликовать: коммит в main + пуш (обычный, без --force)
  python3 tools/publish_kukuruznik.py --frames           # ещё и перекодировать кадры из test-assets/frames/ (PNG -> WebP, как раньше)
  python3 tools/publish_kukuruznik.py -m "сообщение"

Для правок САМОГО здания (тексты, факты, точки-подсказки, фонари, кадры) — движок не меняется:
  • kukuruznik/index.html и kukuruznik/manifest.json собираются tools/build_pages.build_live (шаблон engine/page.html +
    engine/config.json + kukuruznik/building.json; адреса движка ../engine/…?v=<версия>). Руками страницу не править.
  • Кукурузник смотрит на engine-k/ (заморожен, не правится): на сайте нет — ставится из исходника, есть и отличается — стоп.
    Живой engine/ этой публикацией не трогается; новый движок идёт только через бету и tools/publish_engine.py.
  • Защитная проверка tools/check_site.mjs перед пушем: всё строго против origin/main. Здание, которое меняется намеренно,
    указывается --expect-change (тогда его различия — в отчёт, не провал; ошибки, 404, fps и шапка/превью проверяются всегда).
    Красная — не пушит; обход только --skip-check.
Коммитит только kukuruznik/index.html, kukuruznik/manifest.json (и kukuruznik/frames/ с --frames). Временный worktree удаляется всегда.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages as bp   # noqa: E402
import publish_beta as pb  # noqa: E402  git(), remove_worktree(), run_check(), SRC (test-assets — исходные PNG кадров)

ROOT, SRC = pb.ROOT, pb.SRC
BID = 'kukuruznik'


# Единственное разрешённое обновление замороженного engine-k/ (решение Нарека 27.11: «Оригинал», коммиты 5aea471, 4577402).
# Сверка по версии И по хешу содержимого обеих сторон; любое другое отличие engine-k на сайте — по-прежнему стоп внутри build_live.
KUK_OLD = ('e1.62',)
KUK_NEW = 'e1.62-k2'
K_OLD_HASH = '51f28afb78fa18d107a5d871170c0a0fac290293d9bd45162a8817ab88a37207'   # engine-k e1.62, как он лежит на origin/main
K_NEW_HASH = '3b4633ef422862523d8fc2264f5f3480662e3a0de31608221da03f4eec0ced73'   # engine-k e1.62-k2, коммит 4577402


def engine_hash(d):
    """sha256 по содержимому файлов движка (пути + байты), как их видит build_pages.engine_files."""
    import hashlib
    m = hashlib.sha256()
    for rp, data in sorted(bp.engine_files(d).items()):
        m.update(rp.encode('utf-8') + b'\0' + hashlib.sha256(data).digest())
    return m.hexdigest()


def upgrade_engine_k(site, tag=''):
    """Если engine-k/ на сайте — ровно e1.62 (версия и хеш), а исходник — ровно e1.62-k2 (версия и хеш): заменить его в временной копии
    сайта исходником. Совпадает уже с исходником — ничего. Любое иное — не трогаем (build_live остановит сборку). True — обновили."""
    cur, src = Path(site) / 'engine-k', bp.ENGINE_K
    if not cur.is_dir():
        return False
    v_cur = bp.engine_version(cur) if (cur / 'VERSION').is_file() else ''
    v_src = bp.engine_version(src)
    if v_cur == v_src or v_cur != KUK_OLD[0] or v_src != KUK_NEW:
        return False
    if engine_hash(cur) != K_OLD_HASH:
        raise SystemExit('engine-k на сайте помечен %s, но его хеш не равен эталону e1.62 — обновление не разрешено, стоп' % v_cur)
    if engine_hash(src) != K_NEW_HASH:
        raise SystemExit('исходник engine-k/ помечен %s, но его хеш не равен эталону e1.62-k2 (коммит 4577402) — стоп' % v_src)
    shutil.rmtree(cur)
    for rp, data in bp.engine_files(src).items():
        dst = cur / rp
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    print('%sengine-k на сайте: %s -> %s (единственное разрешённое обновление, хеши сошлись)' % (tag, v_cur, v_src))
    return True


def encode_frames(site):
    """Кадры из test-assets/frames/*.png -> kukuruznik/frames/*.webp (только те, что есть в building.json): цвет и здание — WebP с потерями q90,
    маски и глубина — без потерь (как раньше). Возвращает (файлов, байт)."""
    from PIL import Image
    b = bp.load_building(BID)
    out = site / bp.site_path(BID, b['framesDir'])
    out.mkdir(parents=True, exist_ok=True)
    cfg = bp.make_config(b, '')
    used = sorted(set(re.findall(r'(v_angle_\d(?:_[a-z0-9]+)*)\.webp', repr(cfg['FRAMES']))))
    total = 0
    for name in used:
        if name.endswith('_bg_depth'):
            continue
        im = Image.open(SRC / 'frames' / (name + '.png'))
        dst = out / (name + '.webp')
        if name.endswith('_building'):
            im.convert('RGBA').save(dst, 'WEBP', quality=90, alpha_quality=100, method=6)
        elif name.endswith(('_depth', '_env', '_win2')):
            im.save(dst, 'WEBP', lossless=True, method=6)
        else:
            im.convert('RGB').save(dst, 'WEBP', quality=90, method=6)
        total += dst.stat().st_size
    return len(used), total


def main():
    ap = argparse.ArgumentParser(description='Кукурузник из building.json на живом движке -> chka.am/kukuruznik/ через временный worktree.')
    ap.add_argument('--dry-run', action='store_true', help='собрать, проверить и показать изменения; без коммита и пуша')
    ap.add_argument('--frames', action='store_true', help='перекодировать кадры из test-assets/frames/ в kukuruznik/frames/')
    ap.add_argument('--expect-change', action='store_true', help='Кукурузник намеренно меняется: различия картинок — в отчёт, не провал')
    ap.add_argument('--with-lenin', action='store_true', help='выложить и страницу Ленина (lenin/index.html, manifest.json) — он тоже на engine-k; нужен при обновлении engine-k')
    ap.add_argument('--skip-check', action='store_true', help='ОБХОД защитной проверки — только осознанно')
    ap.add_argument('-m', '--message', help='сообщение коммита')
    args = ap.parse_args()
    tag = '[dry-run] ' if args.dry_run else ''
    message = args.message or 'kukuruznik: страница из building.json (движок %s) — %s' % (bp.engine_version(), time.strftime('%Y-%m-%d %H:%M'))

    pb.git(ROOT, 'fetch', pb.REMOTE, pb.BRANCH)
    base = pb.git(ROOT, 'rev-parse', '%s/%s' % (pb.REMOTE, pb.BRANCH))
    tmp = Path(tempfile.mkdtemp(prefix='chka-publish-kuk-'))
    print('%sвременный worktree: %s (от %s/%s = %s)' % (tag, tmp, pb.REMOTE, pb.BRANCH, base[:7]))
    try:
        pb.git(ROOT, 'worktree', 'add', '--detach', str(tmp), base)
        bids = [BID] + (['lenin'] if args.with_lenin else [])
        paths = [p for b in bids for p in ('%s/index.html' % b, '%s/manifest.json' % b)] + [bp.engine_name(BID)]   # + замороженный движок engine-k/ (ставится build_live, если его ещё нет на сайте)
        if args.frames:
            n, size = encode_frames(tmp)
            print('%sкадры: %d файлов, %.1f МБ' % (tag, n, size / 1e6))
            paths.append('%s/frames' % BID)
        upgraded = upgrade_engine_k(tmp, tag)
        if upgraded and not args.with_lenin:
            raise SystemExit('%sобновление engine-k затрагивает и Ленина — запускать с --with-lenin (иначе страница Ленина останется на старом шаблоне)' % tag)
        if args.with_lenin and (tmp / 'lenin' / 'index.html').exists() and bp.e2_live(tmp, 'lenin'):
            raise SystemExit('%slenin/ на сайте уже на e2 — --with-lenin не применим, стоп' % tag)
        bp.build_live(tmp, bids)   # Кукурузник на замороженном engine-k/: нет на сайте — ставится, есть и не совпал — стоп внутри
        pb.git(tmp, 'add', '-A', *paths)
        staged = pb.git(tmp, 'diff', '--cached', '--name-only').splitlines()
        outside = [p for p in staged if not (p in paths or p.startswith(bp.engine_name(BID) + '/') or (args.frames and p.startswith('%s/frames/' % BID)))]
        if outside:
            raise SystemExit('в коммит попало лишнее: %s — стоп' % outside)
        if not staged:
            print('%sизменений нет — публиковать нечего' % tag)
            return
        print(pb.git(tmp, 'diff', '--cached', '--stat', '--stat-width=110'))
        if args.skip_check:
            print('%s!!! ЗАЩИТНАЯ ПРОВЕРКА ПРОПУЩЕНА (--skip-check) !!!' % tag)
        elif not pb.run_check(tmp, strict=True, allow_extra=[b for x in bids for b in (x, 'beta/' + x)] + (['beta/tests/lenin'] if args.with_lenin else []) if args.expect_change else []):
            raise SystemExit('%sпубликация остановлена: защитная проверка не зелёная; обход — только явным --skip-check.' % tag)
        if args.dry_run:
            print('[dry-run] СДЕЛАЛ БЫ: git commit + git push %s HEAD:%s (без --force); ничего не отправлено' % (pb.REMOTE, pb.BRANCH))
            return
        pb.git(tmp, 'commit', '-m', message)
        head = pb.git(tmp, 'rev-parse', 'HEAD')
        pb.git(tmp, 'push', pb.REMOTE, 'HEAD:%s' % pb.BRANCH)
        print('запушено в %s/%s: %s (откат: git revert %s)' % (pb.REMOTE, pb.BRANCH, head[:7], head[:7]))
    finally:
        pb.remove_worktree(tmp)
        print('%sвременный worktree удалён' % tag)


if __name__ == '__main__':
    main()
