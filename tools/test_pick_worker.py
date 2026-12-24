#!/usr/bin/env python3
"""Учения «лимит кончился — работа уходит следующему»: python3 tools/test_pick_worker.py [путь к раннеру]

1) tools/pick_worker.py на подставных agents.json / limits.json: низший, кто справится; бесплатное первым; чей недельный
   сгорит раньше; резерв 15 % на a; данные старше часа — «не знаю, пробую»; сон до ближайшего сброса.
2) Настоящий раннер (по умолчанию _private/b-runner.sh.new, если есть, иначе _private/b-runner.sh) — КОПИЯ во временной папке,
   вместо claude — подделка, которая на всё отвечает «лимит». Ключи и токены не читаются: в копии лежат файлы «FAKE-b» / «FAKE-a».
   Быстрая дорожка: разбор комментариев b → a (те же урезанные права) → насос Gemini; задача-код b → a → сон до сброса.
   Основная дорожка: код b → a → сон до сброса; текст b → a → Gemini. Плюс запас: очередь пуста 20 мин → задача из queue-zapas,
   пуст и запас → случай дежурному «нечего делать».
"""
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
FAILS = []


def check(name, ok, extra=''):
    print(('ок   ' if ok else 'FAIL ') + name + ('' if ok else '  →  %s' % str(extra)[:1500]))
    if not ok: FAILS.append(name)


# ---------------------------------------------------------------- 1. выбор
AGENTS = {'agents': [
    {'id': 'C', 'state': 'on', 'cost': 'limit', 'accounts': ['b', 'a'], 'reserve': {'a': 15}},
    {'id': 'GEM', 'state': 'on', 'cost': 'free', 'lane': 'gemini'},
    {'id': 'N', 'state': 'on', 'cost': 'free'}],
    'work': {'код': {'good': ['C'], 'fallback': []}, 'текст': {'good': ['C', 'GEM'], 'fallback': []},
             'армянский': {'good': ['GEM', 'C'], 'fallback': []}, 'комментарии': {'good': ['C'], 'fallback': ['GEM']}}}


def pw(tmp, now, *args):
    env = dict(os.environ, CHKA_ROOT=str(tmp), CHKA_NOW=str(now))
    r = subprocess.run([sys.executable, str(ROOT / 'tools/pick_worker.py'), *args], capture_output=True, text=True, env=env, timeout=30)
    return r.returncode, r.stdout.strip()


def unit():
    T = 1798120000
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); (tmp / '_private').mkdir()
        (tmp / '_private/agents.json').write_text(json.dumps(AGENTS, ensure_ascii=False))
        L = lambda d: (tmp / '_private/limits.json').write_text(json.dumps(d))
        acc = lambda u5, r5, u7, r7, seen=T - 60: {'five_hour': {'used': u5, 'resets': r5}, 'seven_day': {'used': u7, 'resets': r7}, 'seen': seen}
        L({'b': acc(40, T + 3600, 50, T + 5 * 86400), 'a': acc(10, T + 3600, 20, T + 2 * 86400)})
        check('pw: из двух аккаунтов первым тот, чей недельный сгорит раньше (a)', pw(tmp, T, 'order', 'код')[1].split() == ['C:a', 'C:b'], pw(tmp, T, 'explain', 'код'))
        check('pw: текст — сначала бесплатное (Gemini), хотя в списке C первый', pw(tmp, T, 'order', 'текст')[1].split()[0] == 'GEM')
        check('pw: комментарии — Gemini только запасом, после обоих аккаунтов', pw(tmp, T, 'order', 'комментарии')[1].split() == ['C:a', 'C:b', 'GEM'])
        L({'b': acc(40, T + 3600, 50, T + 2 * 86400), 'a': acc(10, T + 3600, 86, T + 2 * 86400, seen=T - 5 * 3600)})
        check('pw: на a недельный 86 % — 15 % оставлены чату с Нареком (даже по старым данным)', pw(tmp, T, 'order', 'код')[1].split() == ['C:b'], pw(tmp, T, 'explain', 'код'))
        L({'b': acc(100, T + 1800, 60, T + 2 * 86400), 'a': acc(100, T + 900, 30, T + 2 * 86400, seen=T - 2 * 3600)})
        check('pw: данные a старше часа — «не знаю», пробуем a; b с лимитом пропущен', pw(tmp, T, 'order', 'код')[1].split() == ['C:a'], pw(tmp, T, 'explain', 'код'))
        L({'b': acc(100, T + 1800, 60, T + 2 * 86400), 'a': acc(100, T + 900, 30, T + 2 * 86400)})
        rc, out = pw(tmp, T, 'order', 'код')
        check('pw: пусто у всех — код 3', rc == 3 and out == '', (rc, out))
        check('pw: сон до ближайшего сброса (+1 мин), а не 30 мин вслепую', pw(tmp, T, 'wait')[1] == str(900 + 60), pw(tmp, T, 'wait'))
        check('pw: пусто у C, но текст уходит Gemini — не спать', pw(tmp, T, 'wait', 'текст')[1] == '0')
        (tmp / '_private/gemini-pump.stop-until').write_text(str((T + 7200) * 1000))
        check('pw: насос на паузе после капчи — Gemini не предлагается', 'GEM' not in pw(tmp, T, 'order', 'текст')[1])
        L({})
        part = tmp / 'p.txt'; part.write_text("You've hit your limit · resets 9pm (Asia/Yerevan)\nRUNNER-LIMIT acct=b resets=%d\n" % (T + 4000))
        pw(tmp, T, 'limited', 'b', str(part))
        b = json.loads((tmp / '_private/limits.json').read_text())['b']
        check('pw: limited берёт время сброса из метки run_stream', b['blocked']['until'] == T + 4000, b)
        check('pw: is-limit — метка да, длинный отчёт со словами «rate limit» нет',
              pw(tmp, T, 'is-limit', str(part))[0] == 0 and (part.write_text('отчёт про rate limit\n' * 200) or pw(tmp, T, 'is-limit', str(part))[0] == 1))
        (tmp / 't.task').write_text('sonnet\nВИД: армянский\nвычитай')
        check('pw: вид из строки «ВИД:»', pw(tmp, T, 'kind', str(tmp / 't.task'))[1] == 'армянский')


# ---------------------------------------------------------------- 2. раннер на подделке
FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
sys.stdin.read()
tok = os.environ.get('CLAUDE_CODE_OAUTH_TOKEN', '')
log = os.path.join(os.environ['FAKE_DIR'], 'calls.txt')
open(log, 'a').write('%s %s\n' % (tok, ' '.join(a for a in sys.argv[1:] if a in ('--strict-mcp-config', '--tools', '--mcp-config', '--permission-mode', 'default', 'acceptEdits'))))
r = int(os.environ['FAKE_RESET'])
print(json.dumps({'type': 'rate_limit_event', 'rate_limit_info': {'status': 'rejected', 'rateLimitType': 'five_hour', 'resetsAt': r}}))
print(json.dumps({'type': 'result', 'is_error': True, 'result': "You've hit your limit · resets 9pm (Asia/Yerevan)"}))
sys.exit(1)
'''


def tree(tmp, runner):
    r = Path(tmp) / 'repo'; h = Path(tmp) / 'home'; f = Path(tmp) / 'fake'
    for d in ('_private/queue', '_private/queue-fast', '_private/queue-zapas', '_private/runs', '_private/comments/head', 'tools'):
        (r / d).mkdir(parents=True, exist_ok=True)
    (h / 'chka-helper/inbox').mkdir(parents=True); f.mkdir()
    shutil.copy(runner, r / '_private/b-runner.sh')
    for t in ('pick_worker.py', 'run_stream.py'): shutil.copy(ROOT / 'tools' / t, r / 'tools' / t)
    shutil.copy(ROOT / '_private/agents.json', r / '_private/agents.json')
    for n in ('b-allow.txt', 'b-deny.txt', 'b-allow-comments.txt', 'b-deny-comments.txt', 'b-tools-comments.txt'):
        if (ROOT / '_private' / n).exists(): shutil.copy(ROOT / '_private' / n, r / '_private' / n)
    (r / '_private/b-mcp.json').write_text('{"mcpServers":{}}')
    for a in ('a', 'b'): (r / '_private' / ('.claude-%s-token' % a)).write_text('FAKE-' + a)
    (f / 'claude').write_text(FAKE); (f / 'claude').chmod(0o755)
    return r, h, f


def run_runner(r, h, f, reset, lane=None, extra=None):
    env = dict(os.environ, HOME=str(h), RUNNER_CC=str(f / 'claude'), RUNNER_NOSLEEP='1', FAKE_DIR=str(f), FAKE_RESET=str(reset))
    env.pop('RUNNER_RELOADED', None); env.pop('RUNNER_DRY', None)
    if lane == 'fast': env['RUNNER_LANE'] = 'fast'
    else: env['RUNNER_ONCE'] = '1'
    env.update(extra or {})
    p = subprocess.run(['bash', str(r / '_private/b-runner.sh')], capture_output=True, text=True, env=env, timeout=120)
    return p.stdout + p.stderr


def calls(f):
    p = f / 'calls.txt'
    return [l.split()[0] for l in p.read_text().splitlines()] if p.exists() else []


def sleep_ok(out, reset):
    m = re.search(r'сплю до (\d\d:\d\d) \((\d+) с\)', out)
    if not m: return False, out
    want = reset - int(time.time()) + 60
    return abs(int(m.group(2)) - want) < 30 and m.group(1) == time.strftime('%H:%M', time.localtime(reset + 60)), (m.group(0), want)


def runner_drills(runner):
    reset = int(time.time()) + 2 * 3600 + 17 * 60
    # быстрая дорожка: разбор комментариев b → a → Gemini за один заход
    with tempfile.TemporaryDirectory() as tmp:
        r, h, f = tree(tmp, runner)
        (r / '_private/comments/head/in-20261224T1900.md').write_text('# Новые\n\n## c1\n- Комментарий: <<<Помню это здание>>>\n')
        (r / '_private/comments/head/facts.md').write_text('# Справка\nПостроен в 1916.\n')
        (r / '_private/queue-fast/20261224T1900-comments-head.task').write_text(
            'sonnet|comments\nПАПКА: _private/comments\nПОЧЕМУ C: живой ответ от лица музея\nЗАДАЧА: разбор. Читать: head/in-20261224T1900.md и head/facts.md. Писать: только head/out-20261224T1900.txt\n')
        out = run_runner(r, h, f, reset, 'fast')
        cl = calls(f); raw = (f / 'calls.txt').read_text() if (f / 'calls.txt').exists() else ''
        check('fast/комментарии: подделка вызвана на b, потом на a', cl == ['FAKE-b', 'FAKE-a'], (cl, out))
        check('fast/комментарии: на a те же урезанные права (без MCP, --tools, permission default)',
              raw.count('--strict-mcp-config') == 2 and raw.count('--tools') == 2 and 'acceptEdits' not in raw, raw)
        req = list((r / '_private/gemini-in').glob('*.md'))
        body = req[0].read_text() if req else ''
        check('fast/комментарии: после a — запрос насосу Gemini (TYPE=gemini, ответ в head/gem-*.txt)',
              len(req) == 1 and body.startswith('TYPE=gemini; OUT=_private/comments/head/gem-20261224T1900.txt\n'), (req, body[:300], out))
        check('fast/комментарии: в запросе правила, комментарий и справка фактов', 'ЗАДАЧА: разбор' in body and 'Помню это здание' in body and 'Построен в 1916' in body, body[:800])
        check('fast/комментарии: в выводе «исчерпан b → … на a» и «… → Gemini», без сна',
              'исчерпан b → 20261224T1900-comments-head на a' in out and '→ 20261224T1900-comments-head → Gemini' in out and 'сплю' not in out, out)
        check('fast/комментарии: задача не вернулась в очередь (её взял Gemini)', not list((r / '_private/queue-fast').glob('*.task')))
        lim = json.loads((r / '_private/limits.json').read_text())
        check('fast: limits.json — b и a «лимит до сброса»', all((lim.get(a) or {}).get('blocked', {}).get('until') == reset for a in ('a', 'b')), lim)
    # быстрая дорожка: код — b → a → сон до сброса
    with tempfile.TemporaryDirectory() as tmp:
        r, h, f = tree(tmp, runner)
        (r / '_private/queue-fast/150-fast-code.task').write_text('sonnet\nЗАДАЧА: поправить код\n')
        out = run_runner(r, h, f, reset, 'fast')
        check('fast/код: b → a', calls(f) == ['FAKE-b', 'FAKE-a'], (calls(f), out))
        ok, why = sleep_ok(out, reset)
        check('fast/код: сон до минуты сброса из limits.json, а не 30 мин', ok, why)
        check('fast/код: задача вернулась в queue-fast, к Gemini не ушла', (r / '_private/queue-fast/150-fast-code.task').exists() and not (r / '_private/gemini-in').exists(), out)
    # основная дорожка: код — b → a → сон до сброса; текст — b → a → Gemini
    with tempfile.TemporaryDirectory() as tmp:
        r, h, f = tree(tmp, runner)
        (r / '_private/queue/151-code.task').write_text('opus\nЗАДАЧА: код\n')
        out = run_runner(r, h, f, reset)
        check('основная/код: b → a', calls(f) == ['FAKE-b', 'FAKE-a'] and 'старт 151-code (opus)' in out and 'лимит b → 151-code на a' in out, (calls(f), out))
        ok, why = sleep_ok(out, reset)
        check('основная/код: сон до сброса', ok, why)
        check('основная/код: задача снова в очереди', (r / '_private/queue/151-code.task').exists())
        log = (r / '_private/runs/151-code.log').read_text()
        check('основная/код: в логе END code=1 acct=b и acct=a', 'acct=b' in log and 'acct=a' in log and 'исполнители (код): C:b C:a' in log, log[-800:])
    with tempfile.TemporaryDirectory() as tmp:
        r, h, f = tree(tmp, runner)
        (r / '_private/queue/152-text.task').write_text('sonnet\nВИД: текст\nНапиши три крючка для ролика.\n')
        ag = json.loads((r / '_private/agents.json').read_text()); ag['work']['текст'] = {'good': ['C'], 'fallback': ['GEM']}
        (r / '_private/agents.json').write_text(json.dumps(ag, ensure_ascii=False))      # чтобы «C» шёл первым и было видно b → a → Gemini
        out = run_runner(r, h, f, reset)
        req = list((r / '_private/gemini-in').glob('*.md'))
        check('основная/текст: b → a → Gemini за один заход', calls(f) == ['FAKE-b', 'FAKE-a'] and 'лимит a → 152-text → Gemini' in out and len(req) == 1, (calls(f), out))
        check('основная/текст: запрос Gemini без строки «ВИД», ответ в gemini-out', req and 'ВИД:' not in req[0].read_text() and 'OUT=_private/gemini-out/152-text.txt' in req[0].read_text())
    # запас: очередь пуста > 20 мин, лимит есть → задача из queue-zapas; запас пуст → случай дежурному
    with tempfile.TemporaryDirectory() as tmp:
        r, h, f = tree(tmp, runner)
        (r / '_private/runs/.queue-empty-since').write_text(str(int(time.time()) - 21 * 60))
        (r / '_private/queue-zapas/z1-tidy.task').write_text('sonnet\nЗАДАЧА: из запаса\n')
        (r / '_private/limits.json').write_text(json.dumps({'b': {'five_hour': {'used': 10, 'resets': reset}, 'seven_day': {'used': 10, 'resets': reset}, 'seen': int(time.time())}}))
        out = run_runner(r, h, f, reset)
        check('запас: очередь пуста 21 мин → взята задача z1-tidy и запущена', 'из запаса z1-tidy.task' in out and 'старт z1-tidy' in out, out)
        (r / '_private/runs/.queue-empty-since').write_text(str(int(time.time()) - 25 * 60))
        for q in (r / '_private/queue').glob('*.task'): q.rename(r / '_private/runs' / (q.name + '.moved'))
        (r / '_private/limits.json').write_text(json.dumps({'b': {'five_hour': {'used': 10, 'resets': reset}, 'seven_day': {'used': 10, 'resets': reset}, 'seen': int(time.time())}}))
        out = run_runner(r, h, f, reset)
        sig = r / '_private/duty-signals/nothing-to-do.json'
        check('запас пуст → случай дежурному «нечего делать» (no_task)', sig.exists() and json.loads(sig.read_text()).get('no_task') is True, out)
        (r / '_private/queue/160-x.task').write_text('opus\nЗАДАЧА: x\n')
        run_runner(r, h, f, reset)
        check('работа появилась → случай снят (mv в done/)', not sig.exists() and list((r / '_private/duty-signals/done').glob('nothing-to-do-*.json')))


FAKE_AGY = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]; m = a[a.index('--model') + 1] if '--model' in a else ''
open(os.environ['FAKE_DIR'] + '/agy.txt', 'a').write(m + '\n')
if os.environ.get('FAKE_AGY') == 'fail': print('boom: something broke'); sys.exit(1)
if m not in ('Gemini Neon (High)', 'Gemini Neon (XHigh)'):
    print('error: invalid model selection (--model "%s" --effort ""): model %s is not recognized as a known model or custom model in settings' % (m, m))
    print('Available models:\n  Gemini Neon (XHigh)\n  Gemini Neon (High)\n  Gemini Neon (Low)'); sys.exit(1)
print('готово'); sys.exit(0)
'''


def g_drills():
    """«G»: модель пропала → первая с тем же уровнем из Available models, повтор один раз, agents.json обновлён; код не 0 → сигнал дежурному."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); r = tmp / 'repo'; h = tmp / 'home'; f = tmp / 'fake'
        for d in ('_private/g-queue', '_private/runs', 'tools'): (r / d).mkdir(parents=True)
        (h / 'chka-helper/inbox').mkdir(parents=True); f.mkdir()
        shutil.copy(ROOT / '_private/g-run.sh', r / '_private/g-run.sh'); shutil.copy(ROOT / 'tools/pick_worker.py', r / 'tools/pick_worker.py')
        ag = json.loads((ROOT / '_private/agents.json').read_text())
        for a in ag['agents']:
            if a['id'] == 'G': a['model'] = 'Gemini 3.8 Flash (High)'; a['model_strong'] = 'Gemini Neon (XHigh)'
        (r / '_private/agents.json').write_text(json.dumps(ag, ensure_ascii=False))
        (r / '_private/g-settings.json').write_text('{}')
        (f / 'agy').write_text(FAKE_AGY); (f / 'agy').chmod(0o755)
        env = dict(os.environ, HOME=str(h), GRUN_AGY=str(f / 'agy'), GRUN_HELPER=str(h / 'chka-helper'), GRUN_NOSCHED='1', FAKE_DIR=str(f))
        (r / '_private/g-queue/gp-1.task').write_text('MODEL=Gemini 3.8 Flash (High)|\nсделай опись\n')
        subprocess.run(['bash', str(r / '_private/g-run.sh')], env=env, timeout=60)
        tried = (f / 'agy.txt').read_text().split('\n')[:-1]
        G = next(a for a in json.loads((r / '_private/agents.json').read_text())['agents'] if a['id'] == 'G')
        hlog = (h / 'chka-helper/helper.log').read_text()
        check('G: пропавшая модель → «Gemini Neon (High)» (тот же уровень), повтор ровно один', tried == ['Gemini 3.8 Flash (High)', 'Gemini Neon (High)'], tried)
        check('G: новое имя модели записано в agents.json (одно место)', G['model'] == 'Gemini Neon (High)' and G['model_prev']['model'] == 'Gemini 3.8 Flash (High)', G)
        check('G: в helper.log «G старт» и «G gp-1 код=0», задача в done', 'G старт gp-1' in hlog and 'G gp-1 код=0' in hlog and (r / '_private/g-out/done/gp-1.task').exists(), hlog)
        check('G: замок снят после конца', not (r / '_private/runs/.grun.lock').exists())
        (r / '_private/g-queue/gp-2.task').write_text('сделай опись 2\n')
        subprocess.run(['bash', str(r / '_private/g-run.sh')], env=dict(env, FAKE_AGY='fail'), timeout=60)
        sig = r / '_private/duty-signals/g-run.json'
        check('G: код не 0 → случай дежурному (duty-signals/g-run.json)', sig.exists() and 'gp-2 код=1' in sig.read_text(), list((r / '_private').iterdir()))
        (r / '_private/g-queue/gp-3.task').write_text('MODEL=strong\nсделай опись 3\n')
        subprocess.run(['bash', str(r / '_private/g-run.sh')], env=env, timeout=60)
        tried = (f / 'agy.txt').read_text().split('\n')[:-1]
        check('G: MODEL=strong → model_strong из agents.json', tried[-1] == 'Gemini Neon (XHigh)', tried)
        check('G: следующий удачный заход снимает случай', not sig.exists() and list((r / '_private/duty-signals/done').glob('g-run-*.json')))
        (r / '_private/runs/.grun.lock').mkdir(); (r / '_private/runs/.grun.lock/pid').write_text(str(os.getpid()))
        (r / '_private/g-queue/gp-4.task').write_text('x\n')
        p = subprocess.run(['bash', str(r / '_private/g-run.sh')], env=env, timeout=60)
        check('G: замок от мёртвого/чужого процесса не держит навсегда (pid не g-run.sh → берём)', (r / '_private/g-out/done/gp-4.task').exists())


if __name__ == '__main__':
    unit()
    g_drills()
    runner = Path(sys.argv[1]) if len(sys.argv) > 1 else (ROOT / '_private/b-runner.sh.new' if (ROOT / '_private/b-runner.sh.new').exists() else ROOT / '_private/b-runner.sh')
    print('раннер:', runner)
    runner_drills(runner)
    print('\n%s' % ('ВСЁ ЗЕЛЁНОЕ' if not FAILS else 'КРАСНЫЕ: ' + ', '.join(FAILS)))
    sys.exit(1 if FAILS else 0)
