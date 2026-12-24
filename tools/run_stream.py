#!/usr/bin/env python3
"""Фильтр раннера «C»: stream-json от `claude -p` → обычный текст ответа + свежие лимиты в _private/limits.json.
Лимиты приходят сами в событии rate_limit_event каждого захода: отдельных запросов нет, лимит не тратится.
Строки не-JSON пропускает как есть. Запуск: claude -p … --output-format stream-json --verbose | python3 tools/run_stream.py b"""
import json, os, re, sys, time
OUT = os.environ.get('LIMITS_JSON') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '_private', 'limits.json')


def save(acct, info):
    w = info.get('unifiedWindows') or {}
    if not w and info.get('rateLimitType'):
        u = 1.0 if info.get('status') == 'rejected' else info.get('utilization')
        w = {info['rateLimitType']: {'utilization': u, 'resetsAt': info.get('resetsAt')}}
    if not w: return
    try: d = json.load(open(OUT))
    except Exception: d = {}
    a = d.setdefault(acct, {})
    for k, v in w.items():
        r = v.get('resetsAt') or 0
        a[k] = {'used': None if v.get('utilization') is None else round(100 * v['utilization']), 'resets': int(r / 1000 if r > 1e11 else r)}
    a['seen'] = int(time.time())
    tmp = OUT + '.tmp'
    with open(tmp, 'w') as f: json.dump(d, f, indent=1)
    os.replace(tmp, OUT)


LIMIT_RE = re.compile(r'usage limit|rate limit|limit reached|resets at|resets [0-9]|hit your .*limit', re.I)


def main(acct, src=sys.stdin, dst=sys.stdout):
    last, done, rejected = '', False, None
    for line in src:
        try: e = json.loads(line)
        except Exception: e = None
        if not isinstance(e, dict): dst.write(line); dst.flush(); continue
        t = e.get('type')
        if t == 'rate_limit_event':
            info = e.get('rate_limit_info') or {}
            if info.get('status') == 'rejected':
                r = info.get('resetsAt') or 0; rejected = int(r / 1000 if r > 1e11 else r)
            try: save(acct, info)
            except Exception as x: dst.write('лимиты не записаны: %s\n' % x)
        elif t == 'assistant':
            c = ''.join(p.get('text', '') for p in (e.get('message') or {}).get('content', []) if isinstance(p, dict) and p.get('type') == 'text')
            last = c or last
        elif t == 'result':
            txt = e.get('result') or '\n'.join(map(str, e.get('errors') or [])) or last or 'пустой ответ'
            dst.write(txt + '\n')
            # 24.12: явная метка для раннера — заход упал именно на лимите (а не «в отчёте встретились слова rate limit»)
            if e.get('is_error') and (rejected is not None or LIMIT_RE.search(txt)):
                dst.write('RUNNER-LIMIT acct=%s resets=%s\n' % (acct, rejected or 0))
            dst.flush(); done = True
    if not done and last: dst.write(last + '\n')


if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else 'b')
