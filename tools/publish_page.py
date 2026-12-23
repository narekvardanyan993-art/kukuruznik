#!/usr/bin/env python3
"""Выложить на живой сайт ОДНУ самостоятельную папку-страницу (без движка): python3 tools/publish_page.py ny [--dry-run] [-m "live: …"]
Только советник после «да» Нарека. Временный worktree от origin/main → папка целиком из HEAD ветки → в коммите только она, без удалений → обычный пуш.
Список разрешённых папок — PAGES: здания, движок, витрина и главная сюда не входят (у них свои publish_*)."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_beta as pb   # noqa: E402
PAGES = ('ny',)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('page', choices=PAGES)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('-m', '--message')
    a = ap.parse_args()
    if pb.git(ROOT, 'status', '--porcelain', '--', a.page).strip():
        raise SystemExit('СТОП: в %s/ есть незакоммиченное — на сайт идёт только проверенный коммит' % a.page)
    pb.git(ROOT, 'fetch', pb.REMOTE, pb.BRANCH)
    tmp = Path(tempfile.mkdtemp(prefix='chka-publish-'))
    try:
        pb.git(ROOT, 'worktree', 'add', '--detach', str(tmp), '%s/%s' % (pb.REMOTE, pb.BRANCH))
        head = pb.git(ROOT, 'rev-parse', 'HEAD').strip()
        pb.git(tmp, 'checkout', head, '--', a.page)
        if not (tmp / a.page / 'index.html').is_file():
            raise SystemExit('СТОП: нет %s/index.html' % a.page)
        staged = pb.git(tmp, 'diff', '--cached', '--name-status', '--no-renames').splitlines()
        bad = [l for l in staged if l.startswith('D') or not l.split('\t')[1].startswith(a.page + '/')]
        if bad:
            raise SystemExit('СТОП: в коммит попало лишнее: %s' % bad[:5])
        if not staged:
            print('изменений нет')
            return 0
        print('файлов: %d (только %s/)' % (len(staged), a.page))
        if a.dry_run:
            print('[dry-run] ничего не отправлено')
            return 0
        pb.git(tmp, 'commit', '-m', a.message or 'live: страница %s/' % a.page)
        new = pb.git(tmp, 'rev-parse', 'HEAD').strip()
        pb.git(tmp, 'push', pb.REMOTE, 'HEAD:%s' % pb.BRANCH)
        print('запушено %s → https://chka.am/%s/ · откат: git revert %s' % (new[:7], a.page, new[:7]))
        return 0
    finally:
        pb.remove_worktree(tmp)


if __name__ == '__main__':
    sys.exit(main())
