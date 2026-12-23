#!/usr/bin/env python3
"""Тесты сторожа Chrome-гейтов (16.11): зависший node-скрипт гейта обязан покраснеть «ТАЙМАУТ» за бюджет, а не висеть вечно.
  python3 tools/test_stanok_guard.py
"""
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stanok  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HANG = "setInterval(() => {}, 1000);"        # node, который никогда не кончится сам


def test_run_timeout_red():
    """Запуск дольше --run-timeout: код 124, «ТАЙМАУТ» в выводе, остановлен за таймаут + ≤ 15 с."""
    stanok.RUN_TIMEOUT_S, keep = 3, stanok.RUN_TIMEOUT_S
    try:
        t = time.monotonic()
        r = stanok.run_node(['node', '-e', HANG], 'hang')
        dt = time.monotonic() - t
    finally:
        stanok.RUN_TIMEOUT_S = keep
    assert r.returncode == 124 and 'ТАЙМАУТ' in r.stdout, (r.returncode, r.stdout)
    assert dt < 18, dt


def test_gate_budget_red():
    """Бюджет гейта кончился — следующий запуск сразу красный, без старта node."""
    stanok.gate_clock('GX', budget=0.001)
    time.sleep(0.01)
    try:
        r = stanok.run_node(['node', '-e', HANG], 'hang')
    finally:
        stanok._gate.update(name=None, deadline=None)
    assert r.returncode == 124 and 'бюджет гейта GX' in r.stdout, r.stdout


def test_g7_run_timeout_is_problem():
    """Таймаут прогона гейта = проблема гейта (красный), даже если в папке лежит старый зелёный отчёт."""
    out = Path(tempfile.mkdtemp(prefix='guard-g7-'))
    (out / 'g7.json').write_text('{"frames": [], "problems": []}', encoding='utf-8')     # старый «зелёный» отчёт
    keep = stanok.run_node
    stanok.run_node = lambda args, label=None: stanok.subprocess.CompletedProcess(args, 124, 'ТАЙМАУТ: G7 не закончил за 1 с', '')
    try:
        probs = stanok.g7_run('/nonexistent', 'p', 'chrome', out)
    finally:
        stanok.run_node = keep
    assert probs and 'ТАЙМАУТ' in probs[0], probs


def test_guard_deadline():
    """tools/stanok_guard.mjs: по STANOK_DEADLINE_S скрипт выходит с кодом 124 и «ТАЙМАУТ» (Chrome закрыт), а не висит."""
    js = "import { guard } from '%s'; guard({ process: () => null }, 'T'); %s" % ((ROOT / 'tools' / 'stanok_guard.mjs').as_uri(), HANG)
    t = time.monotonic()
    r = stanok.subprocess.run(['node', '--input-type=module', '-e', js], capture_output=True, text=True, timeout=30,
                              env=dict(stanok.os.environ, STANOK_DEADLINE_S='2'))
    assert r.returncode == 124 and 'ТАЙМАУТ 2 с' in r.stdout, (r.returncode, r.stdout, r.stderr)
    assert time.monotonic() - t < 15


def test_all_chrome_runs_guarded():
    """Каждый скрипт станка с puppeteer.launch подключает сторожа; в stanok.py нет node-запусков мимо run_node (кроме perf — он интерактивный)."""
    for p in sorted((ROOT / 'tools').glob('stanok_*.mjs')):
        s = p.read_text(encoding='utf-8')
        if 'puppeteer.launch' in s:
            # stanok_gwk.mjs (e2.0.27) зовёт свой браузер «b»: guard(b, name) — тот же сторож (T16: тест догнал код)
            assert "from './stanok_guard.mjs'" in s and re.search(r'\bguard\((browser|b)\b', s), p.name
        elif 'launchBrowser(' in s:
            assert "from './stanok_gwk.mjs'" in s, p.name      # сторожа ставит launchBrowser
    src = (ROOT / 'tools' / 'stanok.py').read_text(encoding='utf-8')
    # единственное исключение — webkit_path(): node только спрашивает путь к WebKit у playwright-core, Chrome не запускает,
    # свой timeout=60 (T16: появилось в e2.0.27 вместе с G16 в WebKit)
    probe = "subprocess.run(['node', '-e', \"import('playwright-core').then(m => console.log(m.webkit.executablePath()))"
    assert src.count("subprocess.run(['node'") == src.count(probe) <= 1, 'node мимо run_node'
    if probe in src:
        assert 'timeout=60' in src.split(probe, 1)[1].split('\n')[1], 'у запроса пути WebKit нет своего таймаута'


if __name__ == '__main__':
    bad = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ок      ' + name)
            except Exception as e:
                bad += 1
                print('КРАСНЫЙ ' + name + ': ' + str(e)[:300])
    print('ИТОГ: ' + ('все тесты зелёные' if not bad else 'красных: %d' % bad))
    sys.exit(1 if bad else 0)
