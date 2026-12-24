#!/usr/bin/env python3
"""«Музей сегодня» v8 (146): страница ТОЛЬКО показывает _private/status.json — своих выводов не делает.

Источник правды один: _private/status.json, его пишет техработник (tools/tech_watch.py → tools/status_truth.py).
На странице:
  · сверху один вывод: «всё живо» (зелёный) только при нуле сломанных и нуле «не знаю»; иначе «сломано N» (красный)
    или «не знаю N» (жёлтый); мелко — сколько без дела и сколько работает;
  · «данные от ЧЧ:ММ». Старше 20 минут — страница сама (скрипт в браузере, без сборщика) краснеет: «данные устарели»;
    status.json нет или он битый — красное «нет данных техработника»;
  · три колонки: исполнители (из _private/agents.json, через status.json), результаты (что считается доказательством,
    когда было, как часто должно быть), техработник (автоматизации реестра). У каждой строки одно из четырёх состояний:
    работает / стоит без дела / сломано / не знаю.

Против белого экрана (B30): index.html — постоянная оболочка без meta refresh; раз в минуту она подгружает data.js
(тегом <script>, работает и с file://) и меняет содержимое на месте, только если пришли целые новые данные.
Оба файла пишутся атомарно (временный файл → fsync → os.replace); index.html — только когда меняется оболочка.

  python3 tools/idle_tech.py --data                       # что показала бы страница (JSON)
  python3 tools/idle_tech.py --out DIR                    # записать index.html + data.js в DIR
  python3 tools/idle_tech.py --out DIR --png file.png     # и снимок без браузера (weasyprint + pdftoppm), если они есть
Вызывается из tools/idle_board.py --build (launchd am.chka.idleboard, каждые 10 мин).
"""
import os, re, sys, json, html, shutil, hashlib, argparse, subprocess, tempfile, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tech_watch as TW

E = html.escape
VER = 'b146-2'           # меняется вместе с оболочкой: открытая страница перезагрузится один раз
STAGE = (1920, 1080)
MAC_LOW_GB = 15
STALE_MIN = 20           # то же число пишет техработник в status.json (stale_min); здесь — если поля нет
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
WEEKDAYS = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
WORD = {'works': 'работает', 'idle': 'без дела', 'broken': 'сломано', 'unknown': 'не знаю'}
ORDER = {'broken': 0, 'unknown': 1, 'idle': 2, 'works': 3}


# ---------------------------------------------------------------- данные (только чтение)
def at(t):
    return t.isoformat(sep=' ', timespec='seconds') if t else None


def read_status(root):
    s = TW.jload(Path(root) / '_private' / 'status.json')
    if not isinstance(s, dict) or s.get('end') != 'ok' or not s.get('checked') or not isinstance(s.get('verdict'), dict): return None
    try: dt.datetime.fromisoformat(s['checked'])
    except Exception: return None
    return s


def collect(ctx=None, mac_free=None):
    """Что показать: время сборки страницы и status.json как есть (mac_free — только для снимков на копиях)."""
    ctx = ctx or TW.Ctx()
    s = read_status(ctx.root)
    gb = mac_free if mac_free is not None else (s or {}).get('mac_free_gb')
    return {'now': at(ctx.now), 'status': s, 'mac_free_gb': gb}


# ---------------------------------------------------------------- вёрстка
def when(s, now):
    if not s: return 'нет данных'
    t = dt.datetime.fromisoformat(str(s)[:19]); n = dt.datetime.fromisoformat(now)
    if t.date() == n.date(): return 'в ' + t.strftime('%H:%M')
    if t.date() == n.date() - dt.timedelta(days=1): return 'вчера в ' + t.strftime('%H:%M')
    return '%d %s' % (t.day, MONTHS[t.month - 1])


def li(r, now, sub=None):
    st = r.get('state') if r.get('state') in WORD else 'unknown'
    small = sub if sub is not None else (r.get('doing') if st == 'works' and r.get('doing') else r.get('why') or '')
    note = (' <em>%s</em>' % E(r['note'])) if r.get('note') else ''
    return ('<li class="s-%s"><i class="dot"></i><span class="nm">%s%s<small>%s</small></span><b class="st">%s</b><span class="tl">%s</span></li>'
            % (st, E(r.get('name', '?')), note, E(small), WORD[st], E(when(r.get('last'), now))))


def body(d):
    """Содержимое страницы (одна и та же разметка — и в index.html, и в data.js)."""
    now = dt.datetime.fromisoformat(d['now'])
    s = d.get('status')
    date = '%s, %d %s' % (WEEKDAYS[now.weekday()], now.day, MONTHS[now.month - 1])
    gb = d.get('mac_free_gb')
    mac = ('<span class="mac%s">Мак: свободно %d ГБ</span>' % (' low' if gb < MAC_LOW_GB else '', gb)) if isinstance(gb, int) else ''
    head = '<header><h1>Музей <b>сегодня</b></h1><p class="date">%s %s</p></header>' % (E(date), mac)
    if not s:
        return (head + '<div class="verdict v-broken"><p class="vt">нет данных техработника</p>'
                '<p class="vs">файла состояния нет или он битый — ничего не показываю, чтобы не врать</p></div>'
                '<h2 class="hidden">Техработник</h2><p class="built">страница собрана в %s</p>' % now.strftime('%H:%M'))
    v = s['verdict']
    checked = dt.datetime.fromisoformat(s['checked'])
    age = int((now - checked).total_seconds() // 60)
    stale = age > int(s.get('stale_min') or STALE_MIN)
    vt = 'данные устарели' if stale else v.get('text', '')
    vcls = 'broken' if stale else v.get('state', 'unknown')
    vs = ('сломано %d · не знаю %d · без дела %d · работает %d' % (v.get('broken', 0), v.get('unknown', 0), v.get('idle', 0), v.get('works', 0)))
    top = [str(x) for x in (s.get('top') or [])][:4]          # строки дежурного (tools/duty.py): Нареку и «готово, не забрано»
    if top: head += '<div class="top" id="top">%s</div>' % ''.join('<p>%s</p>' % E(x) for x in top)
    cols = []
    for title, key in (('Исполнители', 'executors'), ('Результаты', 'results'), ('Техработник', 'automations')):
        rows = sorted(s.get(key) or [], key=lambda r: (ORDER.get(r.get('state'), 1), r.get('name', '')))
        cols.append('<section class="col c-%s"><h2>%s</h2><ul>%s</ul></section>' % (key, title, ''.join(li(r, d['now']) for r in rows)))
    return (head + '<div class="verdict v-%s" id="verdict"><p class="vt" data-text="%s">%s</p><p class="vs">%s</p>'
            '<p class="age" id="age" data-checked="%s">данные от %s</p></div><div class="cols">%s</div>'
            '<p class="built">страница собрана в %s</p>') % (
        vcls, E(v.get('text', '')), E(vt), E(vs), E(s['checked']), checked.strftime('%H:%M'), ''.join(cols), now.strftime('%H:%M'))


CSS = """
html{background:#EDE6DA}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100%;overflow:hidden;background:#EDE6DA}
body{font-family:'Chka Serif','Noto Serif','DejaVu Serif',Georgia,serif;color:#2A2420;line-height:1.25;-webkit-font-smoothing:antialiased;font-variant-numeric:lining-nums tabular-nums}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;padding:30px 60px 0;transform-origin:0 0}
header{display:flex;align-items:baseline;justify-content:space-between;height:64px}
h1{font-size:50px;font-weight:600}h1 b{color:#8a2c33;font-weight:600}
.date{font-size:28px;color:#5c554c;font-weight:500}
.mac{margin-left:22px;font-size:28px;color:#2A2420;font-weight:600}.mac.low{color:#8a2c33}
.verdict{display:flex;align-items:baseline;gap:28px;margin-top:10px;padding:14px 30px;border-radius:24px;border:3px solid}
.vt{font-size:54px;font-weight:700;line-height:1.1}
.vs{font-size:26px;font-weight:600;color:#5c554c;flex:1 1 auto}
.age{font-size:28px;font-weight:700}
.v-works{background:#E3EFE6;border-color:#3f8a5c}.v-works .vt,.v-works .age{color:#2f6b47}
.v-unknown{background:#F7EED3;border-color:#d39b1f}.v-unknown .vt,.v-unknown .age{color:#7a5a12}
.v-broken{background:#F6E1DF;border-color:#c0393f}.v-broken .vt,.v-broken .age{color:#a3343c}
#stage.stale .verdict{background:#F6E1DF!important;border-color:#c0393f!important}
#stage.stale .verdict .vt,#stage.stale .verdict .age{color:#a3343c!important}
#stage.stale .cols{opacity:.45}
.cols{display:flex;gap:26px;margin-top:18px}
.top{margin-top:10px;padding:10px 30px;border-radius:20px;background:#F6E1DF;border:3px solid #c0393f}
.top p{font-size:28px;line-height:1.3;color:#7a2228;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.col{flex:1 1 0;min-width:0}.c-automations{flex:1.05 1 0}
h2{font-size:28px;font-weight:600;letter-spacing:.02em;margin:0 0 8px 4px}
.hidden{display:none}
ul{list-style:none}
.col li{display:grid;grid-template-columns:18px minmax(0,1fr) auto;grid-template-rows:auto auto;column-gap:12px;align-items:center;
  padding:7px 14px;margin-bottom:6px;border-radius:14px;background:#F7F2EA;border:2px solid #E2D8C8}
.c-automations li{grid-template-columns:16px minmax(0,1fr) auto 118px;grid-template-rows:auto;padding:3px 12px;margin-bottom:4px}
.c-automations .dot{grid-row:auto;width:16px;height:16px}
.c-automations .tl{grid-column:auto}
.dot{width:18px;height:18px;border-radius:50%;grid-row:1/3}
.nm{font-size:24px;font-weight:600;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nm em{font-style:normal;font-size:19px;color:#5c554c;font-weight:500}
.nm small{display:block;font-size:19px;font-weight:500;color:#5c554c;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.c-automations .nm{font-size:22px}.c-automations .nm small{font-size:17px}
.st{font-size:21px;font-weight:700;white-space:nowrap;text-align:right}
.tl{grid-column:3;font-size:18px;color:#5c554c;white-space:nowrap;text-align:right}
.s-works .dot{background:#3f8a5c}.s-works .st{color:#2f6b47}
.s-idle .dot{background:#8b847a}.s-idle .st{color:#5c554c}
.s-unknown .dot{background:#d39b1f}.s-unknown .st{color:#7a5a12}.s-unknown{border-color:#E8CF8A!important;background:#FBF4E0!important}
.s-broken .dot{background:#c0393f}.s-broken .st{color:#a3343c}.s-broken{border-color:#D99A9E!important;background:#F8E7E5!important}
.s-broken .nm small{color:#a3343c}.s-unknown .nm small{color:#7a5a12}
.built{position:absolute;right:60px;bottom:10px;font-size:18px;color:#5c554c}
#upd{position:absolute;left:60px;bottom:10px;font-size:20px;color:#5c554c}#upd.stale{color:#a3343c;font-weight:700}
@media (max-aspect-ratio:1/1){
 #stage{width:1080px;height:1920px;padding:30px 30px 0}
 .cols{flex-direction:column;gap:14px}
 .verdict{flex-wrap:wrap}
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
  var LIMIT=%(stale)d;
  function size(){var port=innerHeight>innerWidth; return port?[1080,1920]:[1920,1080];}
  function fit(){var z=size(),k=Math.min(innerWidth/z[0],innerHeight/z[1]);
    s.style.transform='translate('+Math.max(0,(innerWidth-z[0]*k)/2)+'px,'+Math.max(0,(innerHeight-z[1]*k)/2)+'px) scale('+k+')';}
  addEventListener('resize',fit);fit();
  /* возраст считается от времени ДАННЫХ техработника (data-checked), а не от сборки страницы: сборщик встал — страница краснеет сама */
  function tick(){
    var a=document.getElementById('age'), c=a&&a.getAttribute?a.getAttribute('data-checked'):null;
    var t=c?new Date(c.replace(' ','T')):new Date(built.replace(' ','T'));
    var m=Math.floor((Date.now()-t)/60000), old=m>LIMIT;
    u.textContent=(m<1?'данные только что':'данные '+m+' мин назад')+(old?' — устарели':'');
    u.className=old?'stale':''; s.className=old?'stale':'';
    if(a&&old){a.textContent='данные устарели: им '+m+' мин';
      var v=document.getElementById('verdict'); if(v){var p=v.querySelector?v.querySelector('.vt'):null; if(p)p.textContent='данные устарели';}}
  }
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
                    'hm': now.strftime('%H:%M'), 'ver': json.dumps(VER), 'stale': STALE_MIN}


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
