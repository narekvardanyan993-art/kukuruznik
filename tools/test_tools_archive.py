#!/usr/bin/env python3
"""Тесты tools_archive (на подставных данных + один прогон по репо). Запуск: python3 tools/test_tools_archive.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tools_archive as A  # noqa: E402

ok = fail = 0


def check(name, cond, info=''):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print('FAIL', name, info)


files = ['alive.py', 'tested.py', 'doc_only.py', 'dead.py', 'fresh.py', 'moves_add_x.py', 'alive_two.mjs']
items = [
    ('tools/user.py', 'code', 'import alive\nsubprocess.run(["node", "tools/alive_two.mjs"])'),
    ('tools/test_tested.py', 'test', 'x = 1'),
    ('docs/HOW.md', 'doc', 'Запусти `python3 tools/doc_only.py` и moves_add_x.py'),
    ('tools/dead.py', 'code', 'print("dead mentions dead itself")'),
    ('tools/other.py', 'code', 'deadline = 3; deadlock = 1'),
]
ages = {'dead.py': 40, 'fresh.py': 2, 'doc_only.py': 30, 'moves_add_x.py': 3}
rows = {r['file']: r for r in A.scan(files, items, ages)}
check('alive by import', rows['alive.py']['verdict'] == 'ЖИВОЙ', rows['alive.py'])
check('alive by path', rows['alive_two.mjs']['verdict'] == 'ЖИВОЙ', rows['alive_two.mjs'])
check('alive by test name', rows['tested.py']['verdict'] == 'ЖИВОЙ' and rows['tested.py']['tests'] == 1)
check('doc only → eyes', rows['doc_only.py']['verdict'] == 'ГЛАЗАМИ', rows['doc_only.py'])
check('self mention not counted', rows['dead.py']['code'] == 0, rows['dead.py'])
check('word boundary (deadline)', rows['dead.py']['verdict'] == 'В АРХИВ', rows['dead.py'])
check('fresh → eyes', rows['fresh.py']['verdict'] == 'ГЛАЗАМИ', rows['fresh.py'])
check('one-off name → archive even with docs', rows['moves_add_x.py']['verdict'] == 'В АРХИВ')
md = A.to_md(list(rows.values()))
check('md sections', all(s in md for s in ('## В АРХИВ', '## ГЛАЗАМИ', '## ЖИВОЙ')))
check('md nothing moved', 'Ничего не перемещено' in md)

# реальный репо: файлы есть, тесты не в списке, ключевые живые
real = A.tool_files()
check('real files', len(real) > 50 and not any(f.startswith('test_') for f in real), len(real))
check('real has viewer', 'studio_viewer_a.py' in real)
ages_real = A.last_change_days()
check('git ages', isinstance(ages_real, dict))

print(f'test_tools_archive: {ok}/{ok + fail}')
sys.exit(1 if fail else 0)
