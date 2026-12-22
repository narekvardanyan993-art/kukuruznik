#!/usr/bin/env python3
"""Насос Nemotron (NVIDIA build.nvidia.com, бесплатно, ≤ 40 запросов/мин) — без Claude (советник 19.12).
Задания: _private/nemo-in/<имя>.md. Первая строка может быть заголовком:
  MODEL=<id>; MAX=<токенов>; TEMP=<0..1>
остальное — текст задания. Ответ → _private/nemo-out/<имя>.md, задание → _private/nemo-in/done/.
Ключ — _private/nvidia.key (кладёт Нарек; не печатать, не логировать).
Запуск: python3 tools/nemo_pump.py [--max-jobs N]
"""
import json, re, sys, time, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
IN, OUT = ROOT / '_private/nemo-in', ROOT / '_private/nemo-out'
DONE, FAIL = IN / 'done', IN / 'failed'
URL = 'https://integrate.api.nvidia.com/v1/chat/completions'
DEFAULT_MODEL = 'nvidia/nemotron-3-ultra-550b-a55b'

def call(key, model, text, max_tokens, temp):
    body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': text}],
                       'max_tokens': max_tokens, 'temperature': temp}).encode()
    req = urllib.request.Request(URL, data=body, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read())
    m = d['choices'][0]['message']
    return (m.get('content') or '').strip(), d.get('usage', {})

def main(a):
    max_jobs = int(a[a.index('--max-jobs') + 1]) if '--max-jobs' in a else 20
    key = (ROOT / '_private/nvidia.key').read_text().strip()
    for p in (OUT, DONE, FAIL): p.mkdir(parents=True, exist_ok=True)
    jobs = sorted(IN.glob('*.md'))[:max_jobs]
    if not jobs: print('nemo: заданий нет'); return
    for j in jobs:
        lines = j.read_text().splitlines()
        model, mx, temp = DEFAULT_MODEL, 16000, 0.3
        if lines and re.match(r'^\s*(MODEL|MAX|TEMP)=', lines[0]):
            hdr = dict(x.strip().split('=', 1) for x in lines[0].split(';') if '=' in x)
            model, mx, temp = hdr.get('MODEL', model), int(hdr.get('MAX', mx)), float(hdr.get('TEMP', temp))
            lines = lines[1:]
        t0 = time.time()
        try:
            ans, usage = call(key, model, '\n'.join(lines), mx, temp)
            (OUT / j.name).write_text(f'<!-- {model} · {time.time()-t0:.0f} с · {usage} -->\n\n{ans}\n')
            j.rename(DONE / j.name); print(f'nemo: {j.name} готово за {time.time()-t0:.0f} с')
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode('utf-8', 'replace')
            print(f'nemo: {j.name} HTTP {e.code} {msg}')
            if e.code == 429: break          # лимит — остальное в следующий раз
            j.rename(FAIL / j.name)
        except Exception as e:
            print(f'nemo: {j.name} ошибка {type(e).__name__}: {str(e)[:200]}'); j.rename(FAIL / j.name)
        time.sleep(2)

if __name__ == '__main__':
    main(sys.argv[1:])
