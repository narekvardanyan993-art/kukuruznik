"""testenv — тест без нужной среды пишет «пропущено: нет …» и выходит с кодом 0, а не красным (T12, 22.12).

Пропуск — не зелёный: строка «пропущено» видна в итоге прогона, на Маке с нужной средой тест идёт как раньше.
  import testenv as E
  E.need_module('scipy')                       # нет модуля → пропущено
  E.need_file(path, 'casting.json')            # нет файла → пропущено
  E.need_git_ref('origin/main', cwd=ROOT)      # нет ветки → пропущено
  E.missing_file(path, 'casting.json')         # для unittest.skipIf: текст причины или None
"""
import importlib, os, subprocess, sys


def skip(what):
    print('пропущено: ' + what)
    sys.exit(0)


def need_module(*names):
    for n in names:
        try:
            importlib.import_module(n)
        except ImportError:
            skip('нет модуля ' + n)


def missing_file(path, what=None):
    return None if os.path.exists(path) else 'нет ' + (what or path)


def need_file(path, what=None):
    why = missing_file(path, what)
    if why:
        skip(why)


def need_git_ref(ref, cwd):
    r = subprocess.run(['git', 'rev-parse', '--verify', '--quiet', ref], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        skip('нет git-ветки ' + ref)
