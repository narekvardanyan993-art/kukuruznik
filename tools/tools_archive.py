#!/usr/bin/env python3
"""tools_archive — какие скрипты в tools/ живые, а какие — кандидаты «в архив». НИЧЕГО не двигает и не удаляет.

Как считает (для каждого файла tools/*.py|*.mjs|*.sh, кроме test_*):
  • code   — сколько других файлов кода (tools/, scripts/, src/, content/remotion/, .github/, package.json,
             launchd/*.plist, *.sh) упоминают его имя (import, путь, вызов);
  • tests  — есть ли тест, который его зовёт или носит его имя (test_<имя>);
  • docs   — сколько .md упоминают (docs/, CLAUDE.md, README) — живое описание, но не вызов;
  • age    — дней с последнего коммита, где файл менялся.
Решение:
  ЖИВОЙ        — есть вызов из кода или тест;
  ГЛАЗАМИ      — только в docs (ручной инструмент) или менялся за последние 7 дней;
  В АРХИВ      — ни кода, ни теста, ни docs, и старше 7 дней; или разовое имя (moves_add_*, *_once, veo_*,
                 night_from_*) без вызова из кода.
Запуск: python3 tools/tools_archive.py [--md docs/TOOLS-ARCHIVE.md]  → таблица в stdout и (по желанию) в .md
"""
import os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
CODE_EXT = ('.py', '.mjs', '.js', '.ts', '.tsx', '.sh', '.json', '.plist', '.yml', '.yaml', '.html', '.command')
SKIP_DIRS = {'.git', 'node_modules', '_old', '__pycache__', 'report', 'snapshots', 'screenshots', 'work',
             'dist', 'build', '.next', 'site-dist'}
ONE_OFF = re.compile(r'^(moves_add_|veo_|night_from_|make_prop|build_welcome_|.*_once$|.*_oneoff$)')


def tool_files():
    out = []
    for f in sorted(os.listdir(TOOLS)):
        p = os.path.join(TOOLS, f)
        if os.path.isfile(p) and f.endswith(('.py', '.mjs', '.sh')) and not f.startswith('test_'):
            out.append(f)
    return out


def corpus():
    """Все текстовые файлы репо: (путь, вид, текст). Вид: code / test / doc."""
    items = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, ROOT)
            if rel == os.path.join('docs', 'TOOLS-ARCHIVE.md'):   # свой же отчёт не считаем
                continue
            if f.endswith('.md'):
                kind = 'doc'
            elif f.endswith(CODE_EXT) or f in ('Makefile', 'package.json'):
                kind = 'test' if os.path.basename(f).startswith('test_') else 'code'
            else:
                continue
            try:
                if os.path.getsize(p) > 3_000_000:
                    continue
                items.append((rel, kind, open(p, encoding='utf-8', errors='ignore').read()))
            except OSError:
                pass
    return items


def last_change_days():
    """Дни с последнего коммита для каждого файла tools/ (один проход git log)."""
    try:
        log = subprocess.run(['git', '-C', ROOT, 'log', '--format=@%ct', '--name-only', '--', 'tools'],
                             capture_output=True, text=True, check=True).stdout
    except Exception:
        return {}
    seen, now, ts = {}, time.time(), None
    for line in log.splitlines():
        if line.startswith('@'):
            ts = int(line[1:])
        elif line.startswith('tools/') and ts:
            seen.setdefault(os.path.basename(line), int((now - ts) // 86400))
    return seen


def scan(files=None, items=None, ages=None):
    files = files if files is not None else tool_files()
    items = items if items is not None else corpus()
    ages = ages if ages is not None else last_change_days()
    rows = []
    for f in files:
        stem = os.path.splitext(f)[0]
        pat = re.compile(r'(?<![\w-])' + re.escape(stem) + r'(?![\w-])')
        code = tests = docs = 0
        for rel, kind, txt in items:
            if os.path.basename(rel) == f:
                continue
            if not pat.search(txt):
                continue
            if kind == 'code':
                code += 1
            elif kind == 'test':
                tests += 1
            else:
                docs += 1
        if any(os.path.basename(r) in (f'test_{stem}.py', f'test_{stem}.mjs') for r, _, _ in items):
            tests = max(tests, 1)
        age = ages.get(f)
        if code or tests:
            verdict = 'ЖИВОЙ'
        elif ONE_OFF.match(stem):
            verdict = 'В АРХИВ'
        elif docs or (age is not None and age <= 7):
            verdict = 'ГЛАЗАМИ'
        else:
            verdict = 'В АРХИВ'
        rows.append(dict(file=f, code=code, tests=tests, docs=docs, age=age, verdict=verdict))
    return rows


def to_md(rows):
    n = {v: sum(r['verdict'] == v for r in rows) for v in ('ЖИВОЙ', 'ГЛАЗАМИ', 'В АРХИВ')}
    L = ['# tools/ — что живое, что «в архив» (генерирует `python3 tools/tools_archive.py --md docs/TOOLS-ARCHIVE.md`)', '',
         'Ничего не перемещено и не удалено. «В АРХИВ» = кандидат: перенести в `tools/_old/` решает советник.', '',
         f'Итого: живых {n["ЖИВОЙ"]}, глазами {n["ГЛАЗАМИ"]}, в архив {n["В АРХИВ"]} (всего {len(rows)}; тесты не считаются).', '']
    for v in ('В АРХИВ', 'ГЛАЗАМИ', 'ЖИВОЙ'):
        L += [f'## {v}', '', '| файл | вызовов из кода | тестов | в docs | дней с правки |', '|---|---|---|---|---|']
        for r in rows:
            if r['verdict'] == v:
                L.append(f'| {r["file"]} | {r["code"]} | {r["tests"]} | {r["docs"]} | {"" if r["age"] is None else r["age"]} |')
        L.append('')
    return '\n'.join(L)


def main():
    rows = scan()
    md = to_md(rows)
    if '--md' in sys.argv:
        out = os.path.join(ROOT, sys.argv[sys.argv.index('--md') + 1])
        open(out, 'w').write(md + '\n')
    print(md)
    return 0


if __name__ == '__main__':
    sys.exit(main())
