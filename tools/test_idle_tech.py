#!/usr/bin/env python3
"""Тесты заставки B30 (исполнители + техработник, без белого экрана): python3 tools/test_idle_tech.py

Белый экран проверяется без браузера, в два шага:
  1) запись: 200 перезаписей data.js/index.html, пока другой поток непрерывно их читает, — ни одного пустого или недописанного чтения;
  2) страница: настоящий скрипт оболочки (из index.html) выполняется в node с подменённым DOM; ему по очереди подаются
     200 «загрузок» data.js, снятых во время перезаписей, плюс намеренно битые (пустой файл, половина файла, мусор, нет файла).
     После каждой загрузки содержимое страницы не пустое — «белых кадров» 0.
Настоящих кадров Chrome здесь нет (в облаке нет браузера); на Маке то же самое снимает tools/test_idle_tech_white.mjs.
"""
import os, re, sys, json, shutil, random, tempfile, threading, subprocess, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import idle_tech as I
import test_tech_watch as TT

NOW = TT.NOW


def data(tmp, now=NOW):
    c = TT.mac_tree(tmp)
    c.now = now
    return I.collect(c, 17), c


def t_board_content():
    with tempfile.TemporaryDirectory() as tmp:
        d, _ = data(tmp)
        b = I.body(d)
        assert 'Мак: свободно 17 ГБ' in b
        assert 'сломано 2' in b and 'Instagram и Facebook не читаются' in b, b
        for gone in ('за сутки', 'Главные дела', 'TikTok</p>', 'Собирает ролик', 'Система обучения'):   # просмотров, дел и «чем занят» нет
            assert gone not in b, gone
        ws = {w['id']: w for w in d['workers']}
        assert [w['id'] for w in d['workers']] == ['c', 'c2', 'g', 'gemini', 'nemo', 'd1', 'd2']
        assert ws['c']['state'] == 'wait' and ws['c']['last'].endswith('17:12:00'), ws['c']
        assert ws['gemini']['state'] == 'wait' and ws['gemini']['last'].endswith('10:41:04'), ws['gemini']   # очередь пуста — ждёт, не сломан
        assert ws['g']['state'] == 'nodata', ws['g']                      # в хвосте помощника нет g-run
        for k in ('d1', 'd2'): assert ws[k]['state'] in ('wait', 'on') and ws[k]['last'], ws[k]
        assert not re.search(r'_private|\.log|/Users|#c=|\b\d{3}-[a-z]', b), 'коды или пути на странице'


def t_workers_states():
    with tempfile.TemporaryDirectory() as tmp:
        d, c = data(tmp)
        # «C» основная работает: свежий «старт» без «готово»
        p = c.root / '_private' / 'runs' / '_runner.out'
        p.write_text(p.read_text() + '21:20 старт 132-x (opus)\n'); TT.touch(p, '21:20')
        (c.root / '_private' / 'gemini-in' / '105-y.md').write_text('TYPE=gemini')
        g = c.root / '_private' / 'runs' / 'gemini-pump.log'
        g.write_text(g.read_text() + '2026-12-18 21:30:00 отправляю 105-y.md (gemini) → x\n'); TT.touch(g, '21:30')
        (c.root / '_private' / 'duet-seen.json').write_text(json.dumps({'D1': {'last': '2026-12-18T21:10+04:00'}}))
        h = c.home / 'chka-helper' / 'helper.log'
        h.write_text(h.read_text() + '2026-12-18 21:25:00 g-run\n  G старт gp-1\n')
        os.environ['TZ'] = 'Asia/Yerevan'
        try:
            import time; time.tzset()
            ws = {w['id']: w for w in I.collect(c, 17)['workers']}
        finally:
            os.environ.pop('TZ'); time.tzset()
        assert ws['c']['state'] == 'on', ws['c']
        assert ws['gemini']['state'] == 'on' and 'в очереди 1' in ws['gemini']['role'], ws['gemini']
        assert ws['g']['state'] == 'wait', ws['g']                        # советник: «G» busy:false — ждёт
        assert ws['d1']['state'] == 'on' and ws['d2']['state'] == 'nodata', (ws['d1'], ws['d2'])
        # насос сломан (капча) — красный
        g.write_text(g.read_text() + '2026-12-18 21:31:00 КАПЧА → стоп насоса на 6 ч (x)\n'); TT.touch(g, '21:31')
        ws = {w['id']: w for w in I.collect(c, 17)['workers']}
        assert ws['gemini']['state'] == 'bad', ws['gemini']


def t_mac_free_decimal():
    gb = I.mac_free_gb(('/',))
    assert gb == shutil.disk_usage('/').free // 10 ** 9, gb
    assert I.mac_free_gb(('/нет-такой-папки',)) is None


def t_page_static():
    with tempfile.TemporaryDirectory() as tmp:
        d, _ = data(tmp)
        h = I.shell(d, 'file:///f/')
        assert 'http-equiv="refresh"' not in h                          # страница сама не перезагружается
        assert 'backdrop-filter' not in h.split('</style>')[0].replace('/* backdrop', '')
        assert not re.search(r'@keyframes[^{]*\{[^}]*opacity:\s*0', h)  # нет появления с нуля (замирало в фоне — белый экран)
        assert 'style="background:#EDE6DA"' in h and 'font-display:swap' in h
        assert h.rstrip().endswith('</html>')


def t_publish_rewrites_shell_once():
    with tempfile.TemporaryDirectory() as tmp:
        d, _ = data(tmp)
        out = Path(tmp) / 'idle'
        assert I.publish(out, d) is True
        for i in range(5):
            d2 = dict(d, now=(NOW + dt.timedelta(minutes=10 * (i + 1))).isoformat(sep=' '))
            assert I.publish(out, d2) is False, 'оболочка не менялась — index.html не трогаем'
        (out / 'index.html').write_text('<html><meta http-equiv="refresh" content="300"></html>')
        assert I.publish(out, d) is True                                # старая страница с перезагрузкой заменяется


def snapshot_loads(tmp, n=200):
    """200 перезаписей в одном потоке и непрерывное чтение в другом; возвращает (снятые загрузки data.js, плохие чтения)."""
    d, _ = data(tmp)
    out = Path(tmp) / 'idle'; I.publish(out, d)
    stop = threading.Event(); bad = []; loads = []
    def writer():
        for i in range(n):
            I.publish(out, dict(d, now=(NOW + dt.timedelta(minutes=i + 1)).isoformat(sep=' '), mac_free_gb=10 + i % 40))
        stop.set()
    def reader():
        k = 0
        while not stop.is_set() or k < n:
            for name, end in (('index.html', '</html>\n'), ('data.js', ');\n')):
                try: t = (out / name).read_text(encoding='utf-8')
                except FileNotFoundError: bad.append((name, 'нет файла')); continue
                if not t.endswith(end): bad.append((name, len(t)))
                elif name == 'data.js' and (not loads or loads[-1] != t): loads.append(t)
            k += 1
    th = [threading.Thread(target=writer), threading.Thread(target=reader)]
    for t in th: t.start()
    for t in th: t.join(120)
    return loads, bad, (out / 'index.html').read_text(encoding='utf-8')


def t_atomic_200_rewrites():
    with tempfile.TemporaryDirectory() as tmp:
        loads, bad, _ = snapshot_loads(tmp)
        assert not bad, bad[:5]
        assert len(loads) >= 20, len(loads)                             # читатель действительно видел смену данных


HARNESS = r"""
const vm = require('vm'), fs = require('fs');
const page = fs.readFileSync(process.argv[2], 'utf8');
const loads = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const script = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const first = page.match(/<div id="board">([\s\S]*?)<\/div><small id="upd"/)[1];
const el = (id) => ({ id, innerHTML: id === 'board' ? first : '', textContent: '', className: '', style: {}, dataset: {} });
const E = { stage: el('stage'), board: el('board'), upd: el('upd') };
const timers = []; let reloads = 0, clock = Date.parse(process.argv[4]);
const ctx = { document: { getElementById: (i) => E[i], createElement: () => ({}), head: { appendChild() {} } },
  location: { reload() { reloads++; } }, addEventListener() {}, innerWidth: 1920, innerHeight: 1080,
  setInterval(f) { timers.push(f); }, Date: class extends Date { static now() { return clock; } } };
ctx.window = ctx;
vm.createContext(ctx); vm.runInContext(script, ctx);
let white = 0, changed = 0, prev = E.board.innerHTML, errors = 0;
for (const src of loads) {
  if (src !== null) { try { vm.runInContext(src, ctx); } catch (e) { errors++; } }   // null — файла нет (onerror)
  clock += 60000;
  const h = E.board.innerHTML;
  if (!h || h.length < 200 || !h.includes('Техработник')) white++;
  if (h !== prev) { changed++; prev = h; }
}
// старые данные: «обновлено N мин назад» краснеет после 25 минут без новых данных
clock += 30 * 60000; timers[0]();
console.log(JSON.stringify({ white, changed, errors, reloads, upd: E.upd.textContent, stale: E.upd.className }));
"""


def t_no_white_frames_200():
    node = shutil.which('node')
    assert node, 'нужен node'
    with tempfile.TemporaryDirectory() as tmp:
        loads, bad, page = snapshot_loads(tmp)
        rnd = random.Random(30)
        feed = []
        for i, t in enumerate(loads[:200]):
            feed.append(t)
            r = rnd.random()                                            # между настоящими — битые загрузки
            if r < .15: feed.append(t[:len(t) // 2])                    # недописанный файл
            elif r < .25: feed.append('')                               # пустой файл
            elif r < .32: feed.append(None)                             # файла нет
            elif r < .37: feed.append('<html>мусор')                    # не тот файл
            elif r < .40: feed.append('window.__board&&window.__board({"ver":"b30-1","built":"x","html":"","end":"ok"});')   # пустые данные
        while len(feed) < 200 + 60: feed.append(loads[-1][: len(loads[-1]) // 3])
        pf = Path(tmp) / 'page.html'; pf.write_text(page, encoding='utf-8')
        lf = Path(tmp) / 'loads.json'; lf.write_text(json.dumps(feed), encoding='utf-8')
        hj = Path(tmp) / 'h.js'; hj.write_text(HARNESS, encoding='utf-8')
        start = re.search(r'data-built="([^"]+)"', page)[1].replace(' ', 'T')
        r = subprocess.run([node, str(hj), str(pf), str(lf), start], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr[-800:]
        res = json.loads(r.stdout.strip().splitlines()[-1])
        assert res['white'] == 0, res
        assert res['changed'] >= min(20, len(loads) - 1), res          # новые данные доходят до экрана
        assert res['errors'] > 0, res                                   # битые загрузки действительно были
        assert res['reloads'] == 0 and res['stale'] == 'stale' and 'мин назад' in res['upd'], res
        print('    загрузок %d (битых среди них ~%d), белых кадров %d, смен содержимого %d'
              % (len(feed), len(feed) - len(loads[:200]), res['white'], res['changed']))


def t_new_version_reloads_once():
    node = shutil.which('node')
    with tempfile.TemporaryDirectory() as tmp:
        d, _ = data(tmp)
        page = I.shell(d)
        js = I.data_js(d).replace('"ver": "%s"' % I.VER, '"ver": "b30-2"')
        pf = Path(tmp) / 'p.html'; pf.write_text(page); lf = Path(tmp) / 'l.json'; lf.write_text(json.dumps([js]))
        hj = Path(tmp) / 'h.js'; hj.write_text(HARNESS)
        r = subprocess.run([node, str(hj), str(pf), str(lf), NOW.isoformat()], capture_output=True, text=True, timeout=60)
        res = json.loads(r.stdout.strip().splitlines()[-1])
        assert res['reloads'] == 1 and res['white'] == 0, res


if __name__ == '__main__':
    bad = 0
    for n, f in list(globals().items()):
        if n.startswith('t_') and callable(f):
            try: f(); print('ок  ', n)
            except AssertionError as e: bad += 1; print('FAIL', n, str(e)[:900])
    print('итог:', 'всё зелёное' if not bad else '%d упало' % bad)
    sys.exit(1 if bad else 0)
