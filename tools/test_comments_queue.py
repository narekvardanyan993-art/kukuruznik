#!/usr/bin/env python3
"""Тест очередей комментариев (без браузера, без сети): сделанное (DUP/ALREADY) уходит из очереди и не повторяется,
шапка-комментарий очереди не считается «делом» у техработника, dry-run файл не трогает.
Работает на КОПИИ сборщика во временной папке — настоящий seen.json не читается и не пишется."""
import json, shutil, subprocess, sys, tempfile, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))


def sandbox():
    tmp = Path(tempfile.mkdtemp(prefix='cq-test-'))
    (tmp / 'tools').mkdir(); (tmp / '_private/comments').mkdir(parents=True)
    for f in ('comments_collect.mjs', 'bg_chrome.mjs', 'cdp_connect.mjs'):
        shutil.copy(ROOT / 'tools' / f, tmp / 'tools' / f)
    item = lambda i, a: {'id': i, 'platform': 'tiktok', 'author': a, 'text': 'x', 'video': 'v', 'link': 'https://t/#c=' + i, 'replied': False}
    seen = {'items': {'aaa1': item('aaa1', 'u1'), 'bbb2': item('bbb2', 'u2'), 'ccc3': item('ccc3', 'u3')},
            'replies': {'ccc3': {'status': 'SENT'}}, 'likes': {'aaa1': {'status': 'LIKED'}, 'bbb2': {'status': 'ALREADY'}}}
    (tmp / '_private/comments/seen.json').write_text(json.dumps(seen))
    return tmp


def node(tmp, *args):
    return subprocess.run(['node', str(tmp / 'tools/comments_collect.mjs'), *args], capture_output=True, text=True, timeout=60, cwd=tmp)


def t_like_queue_pruned_once():
    tmp = sandbox(); q = tmp / 'likes-queue.txt'
    q.write_text('# шапка: «ссылка#c=ID → текст»\nhttps://t/#c=aaa1\nhttps://t/#c=bbb2\nhttps://t/#c=zzz9\n')
    r = node(tmp, 'like', str(q), '--dry-run')                      # dry-run ничего не трогает
    assert q.read_text().count('#c=') == 4, r.stdout
    r = node(tmp, 'like', str(q))
    assert 'DUP' in r.stdout and 'убрано сделанного — 2' in r.stdout, r.stdout + r.stderr
    left = q.read_text()
    assert 'aaa1' not in left and 'bbb2' not in left and left.startswith('#') and 'zzz9' in left, left   # шапка и неизвестный id остаются
    assert (tmp / 'likes-queue.done.md').read_text().count('#c=') == 2
    r = node(tmp, 'like', str(q))
    assert 'DUP' not in r.stdout, r.stdout                           # по кругу больше нет


def t_reply_queue_pruned():
    tmp = sandbox(); q = tmp / 'replies-queue.txt'
    q.write_text('# Формат: ссылка → текст\nhttps://t/#c=ccc3 → привет\n')
    r = node(tmp, 'reply', str(q))
    assert 'DUP' in r.stdout and 'убрано сделанного — 1' in r.stdout, r.stdout + r.stderr
    assert q.read_text().strip() == '# Формат: ссылка → текст'
    r = node(tmp, 'reply', str(q))
    assert 'DUP' not in r.stdout and 'нет ответов' in r.stdout, r.stdout


def t_watch_ignores_queue_header():
    import tech_watch as tw
    tmp = Path(tempfile.mkdtemp(prefix='cq-watch-'))
    (tmp / 'q.txt').write_text('# Формат: ссылка#c=ID → текст\n')
    c = type('C', (), {'path': lambda self, p: tmp / p})()
    assert tw.queue_age(c, 'q.txt') is None
    (tmp / 'q.txt').write_text('# Формат: ссылка#c=ID → текст\nhttps://t/#c=aaa1\n')
    assert tw.queue_age(c, 'q.txt')[0] == 1


def t_helper_dup_code3_is_not_error():
    import re
    reg = json.loads((ROOT / 'content/automations.json').read_text())
    w = next(i for i in reg['items'] if i['id'] == 'helper')['watch']
    er, ok = re.compile(w['error_re']), re.compile(w['ok_re'])
    dup = '  social-sched g-geth-studio код=3'
    assert er.search(dup) and ok.search(dup)                         # одна строка и «ошибка», и «норма» → не «последний заход с ошибкой»
    for bad in ('  social-sched g-geth-studio код=1', '  G g1 код=3', '  commons код=1'):
        assert er.search(bad) and not ok.search(bad), bad            # настоящие ошибки по-прежнему красные


if __name__ == '__main__':
    fails = 0
    for n, f in sorted(globals().items()):
        if n.startswith('t_'):
            try: f(); print('ок  ', n)
            except Exception as e: fails += 1; print('FAIL', n, '—', repr(e)[:400])
    print('итог:', 'всё зелёное' if not fails else '%d красных' % fails)
    sys.exit(1 if fails else 0)
