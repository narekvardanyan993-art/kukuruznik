"""«Музей сегодня» v5: 4 понятных числа с периодом + цели с подзадачами (_private/todo.json).
Только файлы проекта, без сети и ИИ. Вызывается из tools/idle_board.py build()."""
import re, json, html, datetime as dt
from pathlib import Path
import idle_board as B

E = html.escape
TODO = B.P / 'todo.json'
ICON = {'done': '✓', 'now': '●', 'next': '○', 'you': '★', 'later': '·'}
WORD = {'done': 'сделано', 'now': 'идёт', 'next': 'в очереди', 'you': 'ждёт тебя', 'later': 'потом'}
ORDER = {'you': 0, 'now': 1, 'next': 2, 'later': 3, 'done': 4}


def day_word(d, now):
    if d == now.date(): return 'сегодня, %d %s' % (d.day, B.MONTHS[d.month - 1])
    if d == now.date() - dt.timedelta(days=1): return 'вчера, %d %s' % (d.day, B.MONTHS[d.month - 1])
    return '%d %s' % (d.day, B.MONTHS[d.month - 1])


def site_day(now):
    for dd in (now.date(), now.date() - dt.timedelta(days=1)):
        t = B.rd(B.ROOT / 'report' / 'digest' / (dd.isoformat() + '.md'))
        m = re.search(r'Сайт за (\d{4}-\d\d-\d\d)', t)
        if m: return dt.date.fromisoformat(m[1])
    return None


def hm(t): return t.strftime('%H:%M') if t else '—'


def tiles(d):
    now = d['now']; p = d['platforms']; s = d['site']; v = d['video']
    sd = site_day(now)
    per_site = ('за ' + day_word(sd, now).replace('вчера, ', 'вчера,\n')) if sd else 'нет данных'
    pt = p['updated']
    views_per = ('за сутки до %s' % hm(pt)) if pt else 'нет данных'
    guests = s.get('visits'); orders = s.get('orders')
    if v['today']:
        if v['where']: vs = 'вышел в 20:00'
        elif v['sched']: vs = 'выйдет сегодня в %s' % (v['sched_at'] or '20:00')
        else: vs = 'готовится'
        vt = v['today']['topic']
    else:
        vt, vs = 'сегодня ролика нет', ''
    out = []
    out.append(('Просмотры', '+' + B.num(p['day_total']), views_per, 'всего у всех роликов — ' + B.num(p['total'])))
    out.append(('Гости', str(guests) if guests is not None else '—', per_site, 'сколько человек открыли chka.am'))
    out.append(('Продажи', str(orders) if orders is not None else '—', per_site, 'заказов в лавке'))
    return out, (vt, vs)


def goals_html(todo, now):
    """Вкладки-цели (мини-меню) + список задач выбранной цели. Сделанное свёрнуто: 2 последних + «и ещё N»."""
    goals = sorted(todo.get('goals', []), key=lambda g: 0 if g.get('imp') == 'big' else 1)
    tabs, panes = [], []
    for k, g in enumerate(goals):
        it = g.get('items', [])
        done = [x for x in it if x.get('s') == 'done']
        live = sorted([x for x in it if x.get('s') != 'done'], key=lambda x: (ORDER.get(x.get('s'), 9), 0 if x.get('imp') == 'big' else 1))
        you = sum(1 for x in it if x.get('s') == 'you')
        pct = int(100 * len(done) / (len(it) or 1))
        tabs.append('<button class="tab%s" data-k="%d"><span class="tn">%s</span><span class="tb"><span style="width:%d%%"></span></span><span class="tc">сделано %d из %d%s</span></button>'
                    % (' small' if g.get('imp') != 'big' else '', k, E(g['title']), pct, len(done), len(it), (' · ★ %d' % you) if you else ''))
        li = []
        for x in live:
            st = x.get('s', 'next'); meta = ' · '.join(y for y in (x.get('who', ''), x.get('when', '')) if y)
            li.append('<li class="s-%s%s"><i>%s</i><span class="t">%s</span><span class="m">%s</span></li>'
                      % (st, ' sm' if x.get('imp') == 'small' else '', ICON.get(st, '○'), E(x['t']), E(meta)))
        for x in done[-2:]:
            li.append('<li class="s-done"><i>✓</i><span class="t">%s</span><span class="m">%s</span></li>' % (E(x['t']), E(x.get('date', ''))))
        if len(done) > 2: li.append('<li class="more"><i></i><span class="t">и ещё %d сделано раньше</span><span class="m"></span></li>' % (len(done) - 2))
        panes.append('<div class="pane" data-k="%d"><p class="why">%s</p><ul>%s</ul></div>' % (k, E(g.get('why', '')), ''.join(li)))
    return '<nav class="tabs">%s</nav>%s' % (''.join(tabs), ''.join(panes))


def you_list(todo):
    return [x['t'] for g in todo.get('goals', []) for x in g.get('items', []) if x.get('s') == 'you']


CSS = """
html,body{background:#fbf6ea;color:#241e1a;overflow:hidden;width:100%;height:100%}
#stage{position:absolute;width:1440px;height:900px;transform-origin:0 0;padding:44px 60px;display:grid;grid-template-columns:470px 1fr;gap:44px}
.k{font-size:14px;letter-spacing:.2em;text-transform:uppercase;color:#8a2c33;margin-bottom:6px}
h1{font-size:44px;font-weight:500;letter-spacing:-.02em;line-height:1.05}
.fresh{font-size:16px;color:#5f5348;margin:8px 0 22px}
.card{background:#fff;border-radius:6px;box-shadow:0 1px 2px rgba(36,30,26,.12),0 16px 36px -24px rgba(36,30,26,.5);padding:16px 22px;margin-bottom:14px}
.nums{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:14px}
.nums .card{margin:0;padding:14px 16px}
.lbl{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:#4a4038;font-weight:600}
.big{font-size:54px;line-height:1;letter-spacing:-.04em;font-weight:500;margin:10px 0 6px}
.per{font-size:16px;line-height:1.25;color:#8a2c33}
.vt{font-size:25px;line-height:1.18;margin:8px 0 6px}
.c1 .one{font-size:19px;line-height:1.3;margin-top:6px}
.you{background:#fbefe9;border:1px solid #efcfc4;box-shadow:none}
.you .lbl{color:#a5372c}.you ul{list-style:none;margin-top:8px}.you li{font-size:19px;line-height:1.3;padding:3px 0}.you li:before{content:'★ ';color:#c0392b}
.rest{font-size:22px;font-style:italic;color:#8a2c33;margin-top:6px}
.right h2{font-size:14px;letter-spacing:.18em;text-transform:uppercase;font-weight:600;color:#4a4038;display:flex;justify-content:space-between;align-items:baseline;margin:6px 0 14px}
.right h2 span{text-transform:none;letter-spacing:.02em;font-weight:400;color:#6f6358;font-size:15px}
.tabs{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}
.tab{all:unset;cursor:pointer;background:#f3ecdd;border-radius:10px;padding:12px 14px 11px;display:flex;flex-direction:column;gap:7px;border:1px solid rgba(36,30,26,.08);transition:background .25s,box-shadow .25s}
.tab:hover{background:#efe5d2}
.tab.on{background:#fff;box-shadow:0 1px 2px rgba(36,30,26,.14),0 14px 30px -20px rgba(36,30,26,.55);border-color:transparent}
.tn{font-size:20px;font-weight:600;color:#241e1a}.tab.small .tn{font-weight:500;color:#4a4038}
.tb{height:5px;background:#e4d9c4;border-radius:5px;overflow:hidden}.tb span{display:block;height:100%;background:#8a2c33;border-radius:5px}
.tc{font-size:14px;color:#5f5348}
.pane{display:none;background:#fff;border-radius:8px;box-shadow:0 1px 2px rgba(36,30,26,.12),0 18px 40px -26px rgba(36,30,26,.5);padding:16px 26px 12px}
.pane.on{display:block;animation:fade .35s ease}@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.why{font-size:16px;color:#5f5348;margin:2px 0 8px}
.pane ul{list-style:none}
.pane li{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:10px;align-items:baseline;padding:9px 0;border-top:1px solid rgba(36,30,26,.08);font-size:21px;line-height:1.25}
.pane li i{font-style:normal;text-align:center;color:#6f6358}
.pane li .m{font-size:15px;color:#5f5348;white-space:nowrap}
.pane li.s-now i{color:#8a2c33}.s-now .t{font-weight:600}
.s-you .t{font-weight:600;color:#a5372c}.pane li.s-you i{color:#c0392b}.s-you .m{color:#a5372c}
.s-done .t{color:#857869}.pane li.s-done i{color:#5e8a4c}.s-later .t{color:#6f6358}
li.sm .t{font-size:19px}.more .t{font-size:16px;font-style:italic;color:#857869}
.legend{font-size:14px;color:#6f6358;margin-top:12px;display:flex;gap:18px}
"""

JS = """<script>(function(){
function fit(){var s=Math.min(innerWidth/1440,innerHeight/900),st=document.getElementById('stage');
st.style.transform='scale('+s+')';st.style.left=(innerWidth-1440*s)/2+'px';st.style.top=(innerHeight-900*s)/2+'px'}
function ago(ms){var m=Math.floor((Date.now()-ms)/60000);if(m<1)return'только что';if(m<60)return m+' мин назад';var h=Math.floor(m/60);if(h<24)return h+' ч назад';return Math.floor(h/24)+' дн назад'}
function upd(){var a=document.querySelectorAll('[data-t]');for(var i=0;i<a.length;i++){var t=+a[i].getAttribute('data-t');if(t)a[i].textContent=ago(t)}}
function pick(k){var t=document.querySelectorAll('.tab,.pane');for(var i=0;i<t.length;i++)t[i].classList.toggle('on',t[i].getAttribute('data-k')==k);try{localStorage.setItem('chka-tab',k)}catch(e){}}
var k='0';try{k=localStorage.getItem('chka-tab')||'0'}catch(e){}
if(!document.querySelector('.tab[data-k="'+k+'"]'))k='0';
document.addEventListener('click',function(e){var b=e.target.closest('.tab');if(b)pick(b.getAttribute('data-k'))});
pick(k);fit();upd();addEventListener('resize',fit);setInterval(upd,60000)})()</script>"""


def render(d, base):
    now = d['now']
    try: todo = json.loads(TODO.read_text(encoding='utf-8'))
    except Exception: todo = {'goals': []}
    tl, (vt, vs) = tiles(d)
    nums = ''.join('<div class="card"><div class="lbl">%s</div><div class="big">%s</div><div class="per">%s</div></div>' % (E(a), E(b), E(c)) for a, b, c, e in tl)
    c = d['c']
    cnow = c['doing'] or (('отдыхает до ' + c['next']) if c['limit'] and c['next'] else ('ждёт: ' + c['waiting'] if c['waiting'] else 'свободен'))
    you = you_list(todo)
    you_html = ('<ul>%s</ul>' % ''.join('<li>%s</li>' % E(x) for x in you[:3])) if you else '<p class="rest">Ничего. Отдыхай.</p>'
    tu = None
    try: tu = dt.datetime.fromisoformat(todo.get('updated', ''))
    except Exception: pass
    stamp = int(tu.timestamp() * 1000) if tu else 0
    face = B.FACE_T % (base, base, base)
    return ("""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta http-equiv="refresh" content="300"><title>Չկա — музей сегодня</title>
<style>%s%s</style></head><body><div id="stage">
<div class="left"><div class="k">Չկա, բայց կա · музей сегодня</div><h1>%s</h1>
<div class="fresh">собрано в %s · цифры роликов от %s</div>
<div class="nums">%s</div>
<div class="card"><div class="lbl">Ролик дня</div><div class="vt">%s</div><div class="per">%s</div></div>
<div class="card c1"><div class="lbl">«C» сейчас</div><div class="one">%s</div></div>
<div class="card you"><div class="lbl">Ждёт тебя</div>%s</div></div>
<div class="right"><h2>Цели и задачи <span>список обновлён <span data-t="%d">%s</span></span></h2>%s
<div class="legend"><span>★ ждёт тебя</span><span>● идёт сейчас</span><span>○ в очереди</span><span>· потом</span><span>✓ сделано</span></div></div>
</div>%s</body></html>""" % (face, CSS, B.dateline(now), now.strftime('%H:%M'), hm(d['platforms']['updated']), nums, E(vt), E(vs), E(cnow), you_html,
                               stamp, B.ago(tu, now) if tu else '—', goals_html(todo, now), JS))
