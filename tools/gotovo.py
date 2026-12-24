#!/usr/bin/env python3
"""Одна короткая сводка «что нового готово» для советника. Без ИИ, без сети: показывает только то, чего он ещё не видел.
  python3 tools/gotovo.py          # показать новое (не отмечая)
  python3 tools/gotovo.py --ack    # показать и отметить увиденным
Источники: журналы заходов «C», ответы насоса Gemini, новые mp4 и RESULT.md, карточки доски, тревоги техработника.
Список готового (scan) берёт и дежурный (tools/duty.py → _private/gotovo.json): «забрано» = советник отметил его здесь (--ack)."""
import json, re, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]
FRESH_S = 3 * 86400


def cut(s, n=230): s = ' '.join(s.split()); return s[:n] + ('…' if len(s) > n else '')


def sect(t, name):
    m = re.search(r'^' + re.escape(name) + r'.*?\n(.*?)(?=^[A-Z][A-Z /\'’]+[:|]|^END|\Z)', t, re.S | re.M); return cut(m.group(1)) if m else ''


def titles(x):
    if isinstance(x, dict):
        for v in x.values(): yield from titles(v)
    elif isinstance(x, list):
        for v in x: yield from titles(v)
    elif isinstance(x, str) and re.match(r'T\d+[ .]', x): yield cut(x, 110)


def scan(root=R, now=None):
    """Всё готовое за 3 дня: [{'key','stamp','line','kind','where','t'}] (t — время файла или None). Ошибки чтения доски — kind 'error'."""
    root = Path(root); P = root / '_private'; now = now or time.time(); res = []
    def add(key, stamp, line, kind, where, t=None): res.append({'key': key, 'stamp': stamp, 'line': line, 'kind': kind, 'where': where, 't': t})
    for f in sorted((P / 'runs').glob('*.log'), key=lambda f: f.stat().st_mtime):
        if now - f.stat().st_mtime > FRESH_S or not re.match(r'\d', f.name): continue
        t = f.read_text(errors='replace'); e = re.findall(r'^END (\S+ \S+) code=(\S+)', t, re.M)
        if not e: continue
        if 'comments-head' in f.name and e[-1][1] == '0': continue
        line = f"«C» {f.stem}: конец {e[-1][0][5:16]}, код {e[-1][1]}"
        i = t.rfind('AGENT REPORT'); t = t[i:] if i >= 0 else ''
        for n, h in (('DONE', 'сделано'), ('NOT DONE', 'не сделано'), ('BROKEN', 'сломалось'), ('NEEDS', 'решить'), ('REPORT FILES', 'файлы')):
            s = sect(t, n)
            if s and s.strip('- ').lower() not in ('none', 'нет'): line += f"\n   {h}: {s}"
        add('run:' + f.stem, e[-1][0], line, 'run', str(f.relative_to(root)), f.stat().st_mtime)
    for pat, word, kind in (('_private/gemini-out/*.md', 'Gemini ответил', 'gemini'), ('report/studio/*.md', 'Gemini ответил', 'gemini'),
                            ('content/out/*.mp4', 'ролик', 'mp4'), ('report/**/RESULT.md', 'отчёт', 'result'), ('_private/nemo-out/*', 'Nemotron ответил', 'nemo')):
        for f in root.glob(pat):
            if f.is_file() and now - f.stat().st_mtime < FRESH_S:
                add('f:' + str(f.relative_to(root)), int(f.stat().st_mtime), f"{word}: {f.relative_to(root)}", kind, str(f.relative_to(root)), f.stat().st_mtime)
    try:
        for t in sorted(set(titles(json.loads((P / 'board.json').read_text())))):
            if re.search(r'РЕЗУЛЬТАТ|ГОТОВО|ВОПРОС|ВЗЯЛ|СТОП', t): add('b:' + t, 1, 'доска: ' + t, 'board', 'доска «00 ДОСКА»')
    except Exception as x:
        add('err:board', 0, f'доска не читается: {x}', 'error', '')
    return res


def state(root=R):
    p = Path(root) / '_private' / 'gotovo-state.json'
    if not p.exists(): return None
    try: return json.loads(p.read_text())
    except Exception: return {}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    P = R / '_private'; ST = P / 'gotovo-state.json'
    seen = state(R); first = seen is None; seen = seen or {}
    now = time.time(); new, out = {}, []
    for it in scan(R, now):
        if it['kind'] == 'error': out.append(it['line']); continue
        new[it['key']] = it['stamp']
        if not first and seen.get(it['key']) != it['stamp']: out.append(it['line'])
    print('\n'.join(out) if out else ('первый запуск: всё старое отмечено' if first else 'нового нет'))
    try: run = [l for l in (P / 'runs/_runner.out').read_text(errors='replace').splitlines() if re.search(r' (старт|готово) |лимит', l)][-1:]
    except Exception: run = []
    q = [f.stem for d in ('queue', 'queue-fast') for f in sorted((P / d).glob('*.task'))]
    print('— сейчас:', *run, '| в очереди:', ', '.join(q) or 'пусто')
    try:
        L = json.loads((P / 'limits.json').read_text())
        print('— лимит:', '; '.join(f"{k}: 5ч {v['five_hour']['used']}%, неделя {v['seven_day']['used']}% ({int((now - v['seen']) / 60)} мин назад)" for k, v in L.items()))
        S = json.loads((P / 'status.json').read_text())
        if S['alerts']: print('— сломано:', '; '.join(cut(a, 120) for a in S['alerts'][:4]))
        for t in S.get('top') or []: print('— ВАЖНО:', cut(t, 160))
    except Exception as x: print('— сторож/лимиты не читаются:', x)
    if first or '--ack' in argv: ST.write_text(json.dumps({**seen, **new}, ensure_ascii=False, indent=0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
