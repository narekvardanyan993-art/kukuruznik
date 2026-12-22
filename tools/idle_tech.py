#!/usr/bin/env python3
"""«Музей сегодня» v7 (B30): заставка — исполнители и техработник, без белого экрана.

На странице только факты из файлов, без ИИ и без сети:
  · «Мак: свободно N ГБ» — десятичные гигабайты, как в «Об этом Mac» (1 ГБ = 10⁹ байт), с тома данных /System/Volumes/Data;
  · исполнители — работает (зелёный) / ждёт (серый) / сломан (красный) и «последний раз»:
      «C» основная и вторая дорожки — _private/runs/_runner.out (+ очередь, + сторож); «G» — ~/chka-helper/helper.log (g-run);
      «Gemini веб» — насос: очередь _private/gemini-in и _private/runs/gemini-pump.log; Агент 1/2 — _private/duet-seen.json (нет файла — «нет данных»);
  · «Техработник» — «всё работает · N» или красным «сломано N», ниже все автоматизации из content/automations.json
    с точкой (зелёная / жёлтая / красная / серая — нет данных) и «последний раз», без кодов и путей.
Просмотров по площадкам, дел и «чем занят» здесь больше нет (B30).

Против белого экрана: index.html — постоянная оболочка, она больше не перезагружается сама (нет meta refresh).
Раз в минуту она подгружает data.js (тегом <script>, так работает и с file://) и меняет содержимое на месте, только если пришли
целые новые данные. Нет файла, файл недописан или сломан — остаётся прежнее и «обновлено N мин назад». Оба файла пишутся
атомарно (временный файл → fsync → os.replace); index.html переписывается, только когда меняется сама оболочка.

  python3 tools/idle_tech.py --data                       # что собрано (JSON)
  python3 tools/idle_tech.py --out DIR                    # записать index.html + data.js в DIR
  python3 tools/idle_tech.py --out DIR --png file.png     # и снимок без браузера (weasyprint + pdftoppm), если они есть
Вызывается из tools/idle_board.py --build (launchd am.chka.idleboard, каждые 10 мин).
"""
import os, re, sys, json, html, glob, shutil, hashlib, argparse, subprocess, tempfile, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tech_watch as TW

E = html.escape
VER = 'b30-1'            # меняется вместе с оболочкой: открытая страница перезагрузится один раз
STAGE = (1920, 1080)
MAC_LOW_GB = 15
TECH_FRESH_MIN = 30      # tech-status.json старше — считаем на месте
C_MAIN_MAX_H = 6
C_FAST_MAX_MIN = 90
G_LIVE_MIN = 30
PUMP_LIVE_MIN = 30
DUET_LIVE_MIN = 60
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
WEEKDAYS = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']


# ---------------------------------------------------------------- данные
def mac_free_gb(paths=('/System/Volumes/Data', '/')):
    """Свободно на Маке в десятичных ГБ (как показывает macOS). Том данных и системный — один контейнер APFS, цифра одна.
    «Очищаемое» место (purgeable), которое Finder прибавляет к «доступно», сюда не входит: это честный минимум."""
    for p in paths:
        try:
            if os.path.isdir(p): return shutil.disk_usage(p).free // 10 ** 9
        except Exception: pass
    return None


def at(t):
    return t.isoformat(sep=' ', timespec='seconds') if t else None


def runner_lanes(ctx):
    """Две дорожки «C» по _runner.out: последнее событие каждой, открыт ли заход."""
    p = ctx.root / '_private' / 'runs' / '_runner.out'
    sl = TW.stamp_lines(TW.tail(p), 'hm', TW.mtime(p))
    main = {'last': None, 'open': None}; fast = {'last': None, 'open': None}
    for t, l in sl:
        m = re.match(r'\d\d:\d\d (fast )?(старт|готово)\s+(\S+)', l)
        if m:
            lane = fast if m[1] else main
            lane['last'] = t or lane['last']
            if m[2] == 'старт': lane['open'] = (m[3], t)
            elif lane['open'] and lane['open'][0] == m[3]: lane['open'] = None
        elif 'лимит' in l:
            if t: main['last'] = t
            main['open'] = None
    return main, fast


def g_last(ctx):
    """Последний g-run в helper.log: (время, состояние busy|free|limit|None)."""
    lines = TW.tail(ctx.home / 'chka-helper' / 'helper.log', 60000)
    last, state = None, None
    for i, l in enumerate(lines):
        m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (g-run|g-plan)\b', l)
        if m: last = dt.datetime.fromisoformat(m[1]); state = 'busy'
        elif last and re.search(r'\bG\b', l):
            if 'лимит на всех' in l or ('лимит' in l and 'второй аккаунт' not in l and 'на основном' not in l): state = 'limit'
            elif re.search(r'\bG\s+(код|готово)\b|код=\d', l): state = 'free'
    return last, state


DUET_SKIP = re.compile(r'советник|^ОЧЕРЕДЬ|^Задача|^ПРАВИЛ|^НАПОМИНАН|^ОТЗЫВ|-pack|tw-logs|^ВОПРОС для Duet', re.I)
DUET_RE = {'D1': re.compile(r'^(?:ОТВЕТ\s+|ВОПРОС для советника\s*[—-]\s*)?A(?:\d|-)'), 'D2': re.compile(r'^(?:ОТВЕТ\s+|ВОПРОС для советника\s*[—-]\s*)?B(?:\d|-)')}


def duet_drive(key):
    """Время последнего файла, который сдал Агент 1 (A…) / Агент 2 (B…) в папку «chka — сценарии» на Диске (Google Drive для Mac)."""
    home = Path(os.path.expanduser('~'))
    best = None
    for folder in glob.glob(str(home / 'Library' / 'CloudStorage' / 'GoogleDrive-*' / '*' / 'chka — сценарии')):
        for f in os.scandir(folder):
            n = f.name
            if DUET_SKIP.search(n) or not DUET_RE[key].search(n): continue
            t = dt.datetime.fromtimestamp(f.stat().st_mtime)
            if best is None or t > best: best = t
    return best


def duet(ctx, key):
    # 1) кэш от помощника (у launchd-заставки нет доступа к ~/Library/CloudStorage; помощник пишет _private/duet-drive.json по inbox/duet-scan)
    c = TW.jload(ctx.root / '_private' / 'duet-drive.json')
    if isinstance(c, dict) and c.get(key):
        try: return dt.datetime.fromisoformat(c[key])
        except Exception: pass
    try:
        t = duet_drive(key)
        if t: return t
    except Exception:
        pass
    d = TW.jload(ctx.root / '_private' / 'duet-seen.json')
    if not isinstance(d, dict): return None
    v = d.get(key) or {}
    try: return dt.datetime.fromisoformat(str(v.get('last', ''))).astimezone().replace(tzinfo=None)
    except Exception: return None


def fresh(t, now, minutes):
    return bool(t) and 0 <= (now - t).total_seconds() <= minutes * 60


def workers(ctx, tech):
    """Шесть строк: id, name, state (on|wait|bad|nodata), last."""
    now = ctx.now; ti = {i['id']: i for i in tech.get('items', [])}
    bad = lambda k: ti.get(k, {}).get('state') == 'broken'
    aj = {a.get('id'): a for a in (TW.jload(ctx.root / '_private' / 'agents.json', {}) or {}).get('agents', [])}
    main, fast = runner_lanes(ctx)
    res = []
    # «C» основная: открыт заход и он не старше C_MAIN_MAX_H (или свежий лог захода)
    st = 'wait'
    if main['open']:
        name, t0 = main['open']
        log = TW.mtime(ctx.root / '_private' / 'runs' / (name + '.log'))
        if fresh(log, now, 20) or fresh(t0, now, C_MAIN_MAX_H * 60): st = 'on'
    if bad('runner_c'): st = 'bad'
    res.append({'id': 'c', 'name': 'Claude на Маке', 'role': 'основная дорожка', 'state': st if main['last'] else 'nodata', 'last': at(main['last'])})
    st = 'on' if fast['open'] and fresh(fast['open'][1], now, C_FAST_MAX_MIN) else 'wait'
    if bad('runner_c_fast'): st = 'bad'
    res.append({'id': 'c2', 'name': 'Claude на Маке', 'role': 'вторая дорожка', 'state': st if fast['last'] else 'nodata', 'last': at(fast['last'])})
    gl, gs = g_last(ctx)
    st = 'on' if gs == 'busy' and fresh(gl, now, G_LIVE_MIN) else 'wait'
    if (aj.get('G') or {}).get('busy') is False and st == 'on': st = 'wait'
    res.append({'id': 'g', 'name': 'Google-агент', 'role': 'Antigravity', 'state': st if gl else 'nodata', 'last': at(gl)})
    pi = ti.get('geminipump', {})
    pl = dt.datetime.fromisoformat(pi['last']) if pi.get('last') else None
    q = len(glob.glob(str(ctx.root / '_private' / 'gemini-in' / '*.md')))
    st = 'bad' if pi.get('state') == 'broken' else ('on' if q and fresh(pl, now, PUMP_LIVE_MIN) else 'wait')
    res.append({'id': 'gemini', 'name': 'Gemini в браузере', 'role': ('в очереди %d' % q) if q else 'очередь пуста',
                'state': st if (pl or q) else 'nodata', 'last': at(pl)})
    # Nemotron (NVIDIA, бесплатно): очередь _private/nemo-in, время — последнее изменение в _private/nemo-out или лога насоса
    nq = len(glob.glob(str(ctx.root / '_private' / 'nemo-in' / '*.md')))
    outs = glob.glob(str(ctx.root / '_private' / 'nemo-out' / '*.md'))
    nl = max([TW.mtime(Path(x)) for x in outs] or [None], key=lambda x: x or dt.datetime.min) if outs else None
    nlog = TW.mtime(ctx.root / '_private' / 'runs' / 'nemo.log')
    nl = max([x for x in (nl, nlog) if x] or [None], key=lambda x: x or dt.datetime.min)
    res.append({'id': 'nemo', 'name': 'Nemotron (NVIDIA)', 'role': ('в очереди %d' % nq) if nq else 'очередь пуста',
                'state': ('on' if nq and fresh(nl, now, PUMP_LIVE_MIN) else 'wait') if (nl or nq) else 'nodata', 'last': at(nl)})
    for k, nm in (('D1', 'Агент 1'), ('D2', 'Агент 2')):
        t = duet(ctx, k)
        res.append({'id': k.lower(), 'name': nm, 'role': 'Claude в облаке', 'state': ('on' if fresh(t, now, DUET_LIVE_MIN) else 'wait') if t else 'nodata', 'last': at(t)})
    return res


def tech_status(ctx):
    """Свежий _private/tech-status.json (≤ TECH_FRESH_MIN) или подсчёт на месте тем же сторожем."""
    p = ctx.root / '_private' / 'tech-status.json'
    st = TW.jload(p)
    try: ok = st and ctx.now - dt.datetime.fromisoformat(st['checked']) <= dt.timedelta(minutes=TECH_FRESH_MIN)
    except Exception: ok = False
    if ok: return st
    reg = ctx.root / TW.REG if (ctx.root / TW.REG).exists() else ROOT / TW.REG
    return TW.collect(ctx, TW.jload(reg, {}).get('items', []))


def collect(ctx=None, mac_free=None):
    ctx = ctx or TW.Ctx()
    tech = tech_status(ctx)
    return {'now': at(ctx.now), 'mac_free_gb': mac_free if mac_free is not None else mac_free_gb(),
            'workers': workers(ctx, tech), 'tech': tech}


# ---------------------------------------------------------------- вёрстка
AV = {'c': 'C', 'c2': 'C²', 'g': 'G', 'gemini': '✦', 'nemo': 'N', 'd1': 'A1', 'd2': 'A2'}
WORD = {'on': 'работает', 'wait': 'ждёт', 'bad': 'сломан', 'nodata': 'нет данных'}
TDOT = {'ok': 'g', 'idle': 'g', 'late': 'y', 'warn': 'y', 'broken': 'r', 'nodata': 'n'}
TORDER = {'r': 0, 'y': 1, 'g': 2, 'n': 3}


def when(s, now):
    if not s: return 'нет данных'
    t = dt.datetime.fromisoformat(s); n = dt.datetime.fromisoformat(now)
    if t.date() == n.date(): return 'в ' + t.strftime('%H:%M')
    if t.date() == n.date() - dt.timedelta(days=1): return 'вчера в ' + t.strftime('%H:%M')
    return '%d %s' % (t.day, MONTHS[t.month - 1])


def reason(it):
    """Коротко, почему не зелёная: первая фраза сторожа без имени автоматизации в начале."""
    for w in it.get('why', []):
        if w['level'] in ('broken', 'late', 'warn'):
            t = w['text']
            if t.startswith(it['name']): t = t[len(it['name']):].lstrip(' :')
            return t[:1].upper() + t[1:]
    return ''


def body(d):
    """Содержимое страницы (одна и та же разметка — и в index.html, и в data.js)."""
    now = dt.datetime.fromisoformat(d['now'])
    tech = d['tech']
    items = [i for i in tech['items'] if i.get('board', True)]
    rows = []
    for it in sorted(items, key=lambda i: (TORDER[TDOT.get(i['state'], 'n')], i['name'])):
        dot = TDOT.get(it['state'], 'n'); why = reason(it) if dot in ('r', 'y') else ''
        rows.append('<li class="t-%s"><i class="dot"></i><span class="tn">%s%s</span><span class="tl">%s</span></li>' % (
            dot, E(it['name']), ('<small>%s</small>' % E(why)) if why else '', E(when(it['last'], d['now']) if it['state'] != 'nodata' else 'нет данных')))
    nb = sum(1 for i in items if i['state'] == 'broken'); nw = sum(1 for i in items if i['state'] in ('late', 'warn'))
    if nb: head = '<p class="th bad">сломано %d%s</p>' % (nb, (' <small>· предупреждений %d</small>' % nw) if nw else '')
    else: head = '<p class="th ok">всё работает · %d%s</p>' % (len(items), (' <small>· предупреждений %d</small>' % nw) if nw else '')
    ws = ''.join('<li class="w-%s"><i class="av av-%s">%s</i><span class="wn">%s<small>%s</small></span><b class="ws"><i></i>%s</b><span class="wl">%s</span></li>' % (
        w['state'], w['id'], AV.get(w['id'], '•'), E(w['name']), E(w['role']), WORD[w['state']], ('последний раз<br>' + E(when(w['last'], d['now']))) if w['last'] else 'нет данных') for w in d['workers'])
    gb = d.get('mac_free_gb')
    mac = ('<span class="mac%s">Мак: свободно %d ГБ</span>' % (' low' if gb < MAC_LOW_GB else '', gb)) if gb is not None else ''
    date = '%s, %d %s' % (WEEKDAYS[now.weekday()], now.day, MONTHS[now.month - 1])
    return ('<header><h1>Музей <b>сегодня</b></h1><p class="date">%s %s</p></header>'
            '<div class="cols"><section class="work"><h2>Исполнители</h2><ul>%s</ul></section>'
            '<section class="tech"><h2>Техработник</h2>%s<ul>%s</ul></section></div>') % (E(date), mac, ws, head, ''.join(rows))


CSS = """
.av{display:inline-flex;align-items:center;justify-content:center;width:58px;height:58px;border-radius:16px;font-style:normal;font-family:Helvetica,Arial,sans-serif;font-weight:800;font-size:24px;color:#fff;box-shadow:0 2px 6px rgba(0,0,0,.18)}
.av-c,.av-c2{background:#D97757}.av-g{background:#4285F4}.av-gemini{background:linear-gradient(135deg,#4F7CF7,#9B6BF2)}.av-nemo{background:#76B900}.av-d1{background:#7A5AF8}.av-d2{background:#C0569B}
html{background:#EDE6DA}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100%;overflow:hidden;background:#EDE6DA}
body{font-family:'Chka Serif','Noto Serif','DejaVu Serif',Georgia,serif;color:#2A2420;line-height:1.3;-webkit-font-smoothing:antialiased;font-variant-numeric:lining-nums tabular-nums}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;padding:40px 96px 0;transform-origin:0 0}
header{display:flex;align-items:baseline;justify-content:space-between;height:78px}
h1{font-size:56px;font-weight:600}h1 b{color:#8a2c33;font-weight:600}
.date{font-size:30px;color:#5c554c;font-weight:500}
.mac{margin-left:22px;font-size:30px;color:#2A2420;font-weight:600}.mac.low{color:#8a2c33}
#upd{display:block;text-align:right;font-size:24px;color:#5c554c;margin-top:2px}#upd.stale{color:#8a2c33;font-weight:600}
.cols{display:flex;gap:40px;margin-top:34px}
.work{flex:0 0 820px}.tech{flex:1 1 auto;min-width:0}
h2{font-size:30px;font-weight:600;letter-spacing:.02em;margin:0 0 14px 4px;color:#2A2420}
ul{list-style:none}
.work li{display:grid;grid-template-columns:auto minmax(0,1fr) auto 300px;column-gap:20px;align-items:center;height:104px;padding:0 28px;margin-bottom:14px;border-radius:24px;background:#F7F2EA;border:2px solid #E2D8C8}
.wn{min-width:0;font-size:40px;font-weight:600;line-height:1.1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wn small{display:block;font-size:24px;font-weight:500;color:#5c554c;margin-top:4px;overflow:hidden;text-overflow:ellipsis}
.ws{display:inline-flex;align-items:center;gap:10px;height:56px;padding:0 20px;border-radius:16px;font-size:30px;font-weight:600;color:#fff;white-space:nowrap}
.ws i{display:inline-block;flex:0 0 14px;width:14px;height:14px;border-radius:50%;background:#fff}
.wl{text-align:right;font-size:24px;line-height:1.25;color:#5c554c}
.w-on{border-color:#3f6b52!important}.w-on .ws{background:#3f6b52}
.w-wait .ws,.w-nodata .ws{background:#8b847a}
.w-bad{border-color:#a3343c!important;background:#F6E6E4!important}.w-bad .ws{background:#a3343c}
.th{font-size:46px;font-weight:700;line-height:1.1;margin:0 0 16px 4px}.th.ok{color:#2f6b47}.th.bad{color:#a3343c}
.th small{font-size:28px;font-weight:600;color:#8a6a1f}
.tech li{display:flex;align-items:center;gap:16px;min-height:50px;padding:6px 6px;border-bottom:1px solid #DED3C2}
.tech .dot{flex:0 0 20px;height:20px;border-radius:50%}
.t-g .dot{background:#3f8a5c}.t-y .dot{background:#d39b1f}.t-r .dot{background:#c0393f}.t-n .dot{background:#b5ada2}
.tn{flex:1 1 auto;min-width:0;font-size:28px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tn small{display:block;font-size:22px;font-weight:600;color:#a3343c;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.t-y .tn small{color:#8a6a1f}
.tl{flex:0 0 auto;font-size:24px;color:#5c554c;white-space:nowrap}
@media (max-aspect-ratio:1/1){
 #stage{width:1080px;height:1920px;padding:40px 48px 0}
 .cols{flex-direction:column;gap:26px}.work{flex:0 0 auto}
 .work li{height:96px;margin-bottom:10px}
}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

SHELL = """<!doctype html>
<html lang="ru" style="background:#EDE6DA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>Музей сегодня</title>
<style>%(face)s%(css)s</style></head>
<body style="background:#EDE6DA"><div id="stage"><div id="board">%(body)s</div><small id="upd" data-built="%(built)s">обновлено в %(hm)s</small></div>
<script>
(function(){
  var VER=%(ver)s, built=%(built_js)s, s=document.getElementById('stage'), b=document.getElementById('board'), u=document.getElementById('upd');
  function size(){var port=innerHeight>innerWidth; return port?[1080,1920]:[1920,1080];}
  function fit(){var z=size(),k=Math.min(innerWidth/z[0],innerHeight/z[1]);
    s.style.transform='translate('+Math.max(0,(innerWidth-z[0]*k)/2)+'px,'+Math.max(0,(innerHeight-z[1]*k)/2)+'px) scale('+k+')';}
  addEventListener('resize',fit);fit();
  function tick(){var m=Math.floor((Date.now()-new Date(built.replace(' ','T')))/60000);
    u.textContent=m<1?'обновлено только что':'обновлено '+m+' мин назад'; u.className=m>25?'stale':'';}
  /* новые данные кладёт data.js: window.__board({...}). Недописанный или битый файл просто не вызовет эту функцию — экран остаётся прежним */
  window.__board=function(d){
    if(!d||d.end!=='ok'||typeof d.html!=='string'||d.html.length<200) return false;
    if(d.ver!==VER){location.reload();return false;}
    if(d.built!==built){b.innerHTML=d.html;built=d.built;}
    tick();return true;};
  function load(){var x=document.createElement('script');x.src='data.js?t='+Date.now();
    x.onload=x.onerror=function(){if(x.parentNode)x.parentNode.removeChild(x);};document.head.appendChild(x);}
  window.__load=load;   /* для теста на Маке: tools/test_idle_tech_white.mjs */
  tick();setInterval(tick,30000);setInterval(load,60000);
})();
</script>
</body></html>
"""


def font_face(fonts):
    if not fonts: return ''
    return ''.join("@font-face{font-family:'Chka Serif';src:url('%s%s') format('woff2');unicode-range:%s;font-weight:400 700;font-display:swap}" % (fonts, f, r)
                   for f, r in (('NotoSerif-cyrillic.woff2', 'U+0400-045F,U+0490-0491,U+2116'),
                                ('NotoSerif-latin.woff2', 'U+0000-00FF,U+2000-206F,U+20AC,U+2212'),
                                ('NotoSerifArmenian-armenian.woff2', 'U+0530-058F')))


def shell(d, fonts=None):
    now = dt.datetime.fromisoformat(d['now'])
    return SHELL % {'face': font_face(fonts), 'css': CSS, 'body': body(d), 'built': d['now'], 'built_js': json.dumps(d['now']),
                    'hm': now.strftime('%H:%M'), 'ver': json.dumps(VER)}


def data_js(d):
    """Целый файл — одна строка вызова; признак конца end:"ok" стоит последним полем."""
    return 'window.__board&&window.__board(%s);\n' % json.dumps({'ver': VER, 'built': d['now'], 'html': body(d), 'end': 'ok'}, ensure_ascii=False)


def write_atomic(p, text):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.' + p.name + '.', suffix='.tmp', dir=str(p.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def shell_key(text):
    """Оболочка без данных: меняется только при новой вёрстке/скрипте — тогда index.html и переписываем."""
    t = re.sub(r'<div id="board">.*?</div><small id="upd"[^>]*>[^<]*</small>', '', text, flags=re.S)
    t = re.sub(r'built=("[^"]*")', 'built=""', t)
    return hashlib.sha1(t.encode('utf-8')).hexdigest()


def publish(out_dir, d, fonts=None):
    """data.js — всегда; index.html — если его нет, он старого вида (meta refresh) или оболочка изменилась. Возвращает, переписан ли index.html."""
    out_dir = Path(out_dir); idx = out_dir / 'index.html'
    write_atomic(out_dir / 'data.js', data_js(d))
    new = shell(d, fonts)
    try: old = idx.read_text(encoding='utf-8')
    except Exception: old = ''
    if 'http-equiv="refresh"' in old or not old or shell_key(old) != shell_key(new):
        write_atomic(idx, new); return True
    return False


def snapshot(html_file, png, size=STAGE):
    """Снимок без браузера: weasyprint → PDF (страница ровно 1920×1080) → pdftoppm → PNG. Скрипт не выполняется — видно то, что вшито в index.html."""
    try: from weasyprint import HTML, CSS as WCSS
    except Exception as e: print('снимок: нет weasyprint (%s)' % e); return 1
    with tempfile.TemporaryDirectory() as td:
        pdf = Path(td) / 'b.pdf'
        # weasyprint путает unicode-range у подмножеств шрифта (цифры уходят в кириллический файл) — для снимка системный serif
        src = re.sub(r'@font-face\{[^}]*\}', '', Path(html_file).read_text(encoding='utf-8'))
        HTML(string=src, base_url=str(Path(html_file).parent)).write_pdf(str(pdf), stylesheets=[WCSS(string='@page{size:%dpx %dpx;margin:0}html,body{width:%dpx;height:%dpx}' % (size + size))])
        r = subprocess.run(['pdftoppm', '-png', '-r', '96', '-singlefile', str(pdf), str(Path(td) / 'b')], capture_output=True, text=True, timeout=120)
        if r.returncode: print(r.stderr[-500:]); return 1
        Path(png).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(Path(td) / 'b.png', png)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--data', action='store_true'); ap.add_argument('--out'); ap.add_argument('--png')
    ap.add_argument('--root', default=str(ROOT)); ap.add_argument('--home'); ap.add_argument('--tmp', default='/tmp')
    ap.add_argument('--now'); ap.add_argument('--mac-free', type=int, help='свободно на Маке, ГБ (для снимка на копиях)')
    a = ap.parse_args(argv)
    ctx = TW.Ctx(a.root, a.home, a.tmp, dt.datetime.fromisoformat(a.now) if a.now else None)
    d = collect(ctx, a.mac_free)
    if a.data or not a.out:
        print(json.dumps(d, ensure_ascii=False, indent=1)); return 0
    fonts = (ROOT / 'engine' / 'fonts').as_uri() + '/' if (ROOT / 'engine' / 'fonts').is_dir() else None
    publish(a.out, d, fonts)
    print('записано', a.out)
    if a.png: return snapshot(Path(a.out) / 'index.html', a.png)
    return 0


if __name__ == '__main__':
    sys.exit(main())
