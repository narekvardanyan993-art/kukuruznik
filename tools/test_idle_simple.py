#!/usr/bin/env python3
"""Тесты B15/B16 (заставка «Музей сегодня», простой вид): python3 tools/test_idle_simple.py"""
import sys, json, tempfile, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import idle_simple as S

DIGEST = """# Утренняя сводка chka.am — 2026-12-12

## Главное
- Ролики: +2172 просмотров за сутки (всего 90 065)

## Просмотры роликов
- tiktok: всего 61 261, за сутки +1524
- youtube: всего 18 930, за сутки +412
- instagram: всего 9 874, за сутки +236
- facebook: всего 692, за сутки +0
Лучшие за сутки: r25 tiktok +900

## Сайт и лавка
Сайт за 2026-12-11 (UTC): визитов 214, просмотров 980; лавка /buy→/pay→/thanks: 12→3→2
Откуда: прямые 90, tiktok 60
Заказы Polar за сутки: 2 (надпись 1, обои 1), сумма $18, возвратов 0

## Комментарии
- tiktok: всего 5, за сутки +1
"""

BACKLOG = '''# Дела
## СЕЙЧАС
- [ ] 15.12 | C | День публикации (104): бета → live | Нарек «выкладываем»
- [ ] 10.12 | C/советник | Microsoft Clarity (тепловые карты сайта) — код готов 10.12, не выложен | забыто
- [ ] 15.12 | C | Конд v5 (105) | Нарек
- [ ] 16.12 | C | Библиотека приёмов + гейт новизны (106) | Нарек
- [ ] 16.12 | C | Разбор эталонов TikTok t1–t3, мягкие SFX (s25) | Нарек
- [ ] 16.12 | C | шестая строка не показывается | Нарек
## ПОТОМ
- [ ] 01.01 | C | чужое | x
'''


def make(tmp, runner='', helper='', agents=None, todo=None, backlog=None, digest=DIGEST, day='2026-12-12'):
    r = Path(tmp)
    (r / 'report' / 'digest').mkdir(parents=True); (r / '_private' / 'runs').mkdir(parents=True)
    if digest is not None: (r / 'report' / 'digest' / (day + '.md')).write_text(digest, encoding='utf-8')
    (r / '_private' / 'runs' / '_runner.out').write_text(runner, encoding='utf-8')
    if agents is not None: (r / '_private' / 'agents.json').write_text(json.dumps(agents, ensure_ascii=False), encoding='utf-8')
    if todo is not None: (r / '_private' / 'todo.json').write_text(json.dumps(todo, ensure_ascii=False), encoding='utf-8')
    if backlog is not None: (r / '_private' / 'backlog.md').write_text(backlog, encoding='utf-8')
    h = r / 'helper.log'; h.write_text(helper, encoding='utf-8')
    return r, h


NOW = dt.datetime(2026, 12, 12, 19, 40)


def t_views_per_platform():
    v = S.parse_views(DIGEST)
    assert [x['name'] for x in v] == ['TikTok', 'YouTube', 'Instagram + Facebook'], v   # Meta — одна плитка (в content-stats одна строка)
    assert v[0]['total'] == 61261 and v[0]['day'] == 1524, v
    assert v[2]['total'] == 9874 + 692 and v[2]['day'] == 236, v   # «Комментарии» с тем же видом строк не попали
    old = S.parse_views('## Просмотры роликов\n- instagram+facebook: всего 100, за сутки +5\n- facebook: всего 7, за сутки +0\n')
    assert [(x['key'], x['total'], x['day']) for x in old] == [('instagram+facebook', 107, 5)], old   # все ключи Meta — одна плитка


def t_views_first_day_and_split():
    v = S.parse_views('## Просмотры роликов\n- instagram: всего 100\n- facebook: всего 7\n- tiktok: всего 1 000, за сутки -3\n')
    assert [x['key'] for x in v] == ['tiktok', 'instagram+facebook'], v
    assert v[0]['day'] == -3 and v[1]['day'] is None and v[1]['total'] == 107, v


def t_site():
    s = S.parse_site(DIGEST)
    assert s == {'day': dt.date(2026, 12, 11), 'guests': 214, 'orders': 2, 'sum': '$18'}, s


def t_runner_states():
    assert S.runner_state(['19:12 старт s8-r25-video (opus)'])['state'] == 'busy'
    assert S.runner_state(['19:12 старт x (opus)', '19:40 готово x'])['state'] == 'free'
    assert S.runner_state(['19:12 старт x (opus)', '19:13 лимит, жду 30 мин'])['state'] == 'limit'
    assert S.runner_state([]) is None
    # две дорожки: «готово» fast-захода не делает «C» свободным, пока обычный заход идёт
    assert S.runner_state(['22:00 старт a (opus)', '22:05 fast старт b', '22:06 fast готово b'])['state'] == 'busy'
    assert S.runner_state(['22:00 старт a (opus)', '22:05 лимит — жду 30 мин'])['state'] == 'limit'


def t_helper_states():
    assert S.helper_state(['12:00 G старт видео Veo для кафе'])['what'] == 'видео Veo для кафе'
    assert S.helper_state(['12:00 G старт gemini', '12:05 G код 0'])['state'] == 'free'
    assert S.helper_state(['  G старт gp-20261212-210412', '  G gp-20261212-210412 код=0'])['state'] == 'free'
    assert S.helper_state(['  G старт gp-20261212-211514', '  G gp-20261212-211514 лимит на основном аккаунте — второй аккаунт (agy-b)', '  G gp-20261212-211514 → agy-c'])['state'] == 'busy'
    assert S.helper_state(['  G gp-20261212-195529 лимит на обоих аккаунтах — повтор через 30 мин'])['state'] == 'limit'
    assert S.helper_state(['12:00 G старт gemini', '12:01 G лимит до 13:00'])['state'] == 'limit'
    assert S.helper_state(['nothing here']) is None


def t_collect_and_render():
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, runner='19:12 старт s8-r25-video (opus)\n', helper='2026-12-12 19:00:00 x\n  G старт gemini\n',
                    backlog=BACKLOG)
        d = S.collect(NOW, r, h)
        cards = d['agents']['cards']
        assert [c['id'] for c in cards] == ['c', 'g', 'duet1', 'duet2'], cards
        assert [c['name'] for c in cards] == ['C', 'G', 'Агент 1', 'Агент 2'], cards
        assert [c['working'] for c in cards] == [False, True, False, False], cards   # C: старт 28 мин назад и свежего лога нет → стоит; G: старт 40 мин назад; Duet без файлов — нет данных = красный
        assert len(d['goals']) == 5, d['goals']
        assert [g['t'] for g in d['goals']][:2] == ['День публикации: бета → live', 'Microsoft Clarity (тепловые карты сайта)'], d['goals']
        page = S.render(d)
        for want in ('+1\u202f524', 'всего 61\u202f261', '214', 'гостей вчера', 'заказов 2 · $18', 'Агент 2', 'Главные цели', 'обновлено'):
            assert want in page, want
        assert page.count('<svg') == 4 and page.count('class="ic"') == 4   # SVG только в значках агентов
        for bad in ('<polyline', '<canvas', 'class="tab', 'overflow:auto', 'overflow-y', 'работает над', 'сейчас</span>', 'дальше</span>'):
            assert bad not in page, bad


def t_empty_sources_render():
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, digest=None)
        page = S.render(S.collect(NOW, r, h))
        assert 'нет в сводке' in page and 'гостей нет в сводке' in page and 'целей нет' not in page and 'class="panel goals"' not in page


def t_plural():
    assert [S.plural(n, 'гость', 'гостя', 'гостей') for n in (1, 2, 5, 11, 21, 214)] == ['гость', 'гостя', 'гостей', 'гостей', 'гость', 'гостей']


def t_sample_page():
    page = S.render(S.sample())
    assert 'overflow:hidden' in page and 'scale(' in page and 'width:1920px;height:1080px' in page
    assert 'W=1920,H=1080' in page and 'Math.min(innerWidth/W,innerHeight/H)' in page   # масштаб от окна, без прокрутки


def _css_rules():
    import re
    css = S.CSS % S.PAL
    return css, {sel.strip(): body for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)}


def t_font_sizes_b16():
    """B16: при 1920×1080 главные цифры ≥ 96 px, подписи плиток ≥ 28 px, всё остальное ≥ 20 px; цифры жирные."""
    import re
    css, r = _css_rules()
    px = lambda sel: int(re.search(r'font-size:(\d+)px', r[sel]).group(1))
    assert S.STAGE == (1920, 1080)
    assert px('.big') >= 96 and re.search(r'font-weight:(6|7)00', r['.big']), r['.big']
    for sel in ('.lab', '.per', '.sub'): assert px(sel) >= 28, sel
    assert px('.state') >= 28 and px('.agent .nm') >= 28
    sizes = [int(x) for x in re.findall(r'font-size:(\d+)px', css)]
    assert min(sizes) >= 20, sizes
    assert 'line-height:1.35' in r['body']


def t_contrast_b16():
    """B16: основной текст к фону ≥ 7:1, второстепенный ≥ 4,5:1 — на бумаге и лотке; светлый текст на тёмной плашке и на кнопках состояния ≥ 4,5:1."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    def ratio(a, b):
        x, y = sorted((lum(a), lum(b))); return (y + .05) / (x + .05)
    for fg, need in S.TEXT_ON.items():
        for bg in ('paper', 'tile'):
            assert ratio(S.PAL[fg], S.PAL[bg]) >= need, (fg, bg, round(ratio(S.PAL[fg], S.PAL[bg]), 2))
    for fg, need in S.TEXT_ON_DARK.items():
        assert ratio(S.PAL[fg], S.PAL['site']) >= need, (fg, round(ratio(S.PAL[fg], S.PAL['site']), 2))
    for bg in ('ok', 'stop'):    # текст кнопки «Работает» / «Ждёт»
        assert ratio(S.PAL['sel_ink'], S.PAL[bg]) >= 4.5, (bg, round(ratio(S.PAL['sel_ink'], S.PAL[bg]), 2))
    assert S.TEXT_ON['ink'] >= 7


def t_tiles_one_grid_b16():
    """B16: все плитки — одна сетка из четырёх строк в одном порядке; длинное название не переносится и не сдвигает цифры."""
    import re
    page = S.render(S.sample())
    tiles = re.findall(r'<div class="tile[^"]*">(.*?)</div>', page)
    assert len(tiles) == 4, tiles   # три платформы + сайт
    for t in tiles:
        assert re.findall(r'<p class="(\w+)">', t) == ['lab', 'big', 'per', 'sub'], t
    _, r = _css_rules()
    assert 'grid-template-rows:40px 118px 38px 36px' in r['.tile'] and 'grid-template-columns:1fr 1fr 1.3fr 1fr' in r['.tiles']
    assert 'white-space:nowrap' in r['.tile p']
    empty = S.render({**S.sample(), 'views': [], 'site': {}})
    for t in re.findall(r'<div class="tile[^"]*">(.*?)</div>', empty):
        assert re.findall(r'<p class="(\w+)">', t) == ['lab', 'big', 'per', 'sub'], t


def t_done_goals_hidden_b16():
    d = S.sample()
    page = S.render(d)
    assert '<li class="g-done"' not in page and page.count('<li class="g-') == S.GOALS_SHOWN
    d['goals'] = [{'t': 'всё сделано', 's': 'done'}]
    assert 'class="panel goals"' not in S.render(d)   # нечего показывать — блока нет


def t_backlog_parse():
    g = S.parse_backlog(BACKLOG)
    assert len(g) == 5 and g[0]['s'] == 'now' and all(x['s'] == 'next' for x in g[1:]), g
    t = [x['t'] for x in g]
    assert t[2] == 'Конд v5' or t[2].startswith('Конд v5'), t
    for x in t: assert '|' not in x and '(1' not in x and ' — ' not in x and not x[:2].isdigit() and len(x) <= 70, x
    assert S.parse_backlog('') == [] and S.parse_backlog('# x\n## ПОТОМ\n- [ ] 1.1 | C | чужое | x\n') == []   # нет раздела — пусто
    assert S.parse_backlog('## СЕЙЧАС\n- [x] 1.1 | C | сделано | x\n- [ ] 1.1 | C | ' + 'слово ' * 30 + '| x\n')[0]['t'].endswith('…')
    with tempfile.TemporaryDirectory() as tmp:       # нет файла — блока нет
        r, h = make(tmp)
        d = S.collect(NOW, r, h)
        assert d['goals'] == [] and 'class="panel goals"' not in S.render(d)
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, backlog=BACKLOG)
        assert len(S.collect(NOW, r, h)['goals']) == 5 and 'class="panel goals"' in S.render(S.collect(NOW, r, h))


def t_three_platform_tiles_meta_together():
    """Плиток платформ три: TikTok, YouTube, «Instagram + Facebook» (Meta в статистике — одна строка); отдельных Instagram/Facebook нет."""
    import re
    page = S.render(S.sample())
    labs = re.findall(r'<p class="lab">([^<]*)</p>', page)
    assert labs == ['TikTok', 'YouTube', 'Instagram + Facebook', 'Сайт'], labs
    d = S.sample(); d['views'] = [v for v in d['views'] if v['key'] != S.META]
    p2 = S.render(d)
    assert re.findall(r'<p class="lab">([^<]*)</p>', p2)[:3] == ['TikTok', 'YouTube', 'Instagram + Facebook'] and 'нет в сводке' in p2


def t_negative_gain_not_shown():
    """Минус в сводке (старый сбой сбора) на плитку не попадает: «—» и подпись про сбор, а не «−10 338»."""
    page = S.render({**S.sample(), 'views': [{'key': S.META, 'name': 'Instagram + Facebook', 'total': 5211, 'day': -10338}]})
    assert '10\u202f338' not in page and '−' not in page.split('<body>')[1] and 'сбор цифр не сошёлся' in page


def t_agents_state_button():
    """Агент — имя и кнопка-индикатор с текстом: «Работает» зелёная и пульсирует, «Ждёт» красная без пульса; про дела ничего."""
    import re
    page = S.render(S.sample())
    ag = re.findall(r'<div class="agent (on|off)"><span class="ic">(<svg.*?</svg>)</span><span class="nm">([^<]*)</span><b class="state"><i class="dot"></i>([^<]*)</b></div>', page)
    assert [(a, n, w) for a, _, n, w in ag] == [('on', 'C', 'Работает'), ('off', 'G', 'Ждёт'), ('on', 'Агент 1', 'Работает'), ('off', 'Агент 2', 'Ждёт')], ag
    assert [('#d97757' in svg, '#4285F4' in svg) for _, svg, _, _ in ag] == [(True, False), (False, True), (True, False), (True, False)]   # C и агенты — Claude, G — Google
    assert 'http' not in ''.join(svg for _, svg, _, _ in ag).replace('http://www.w3.org', '')                                              # значки прямо в странице
    _, r = _css_rules()
    _, r2 = _css_rules(); assert 'backdrop-filter:blur(' in r2['.tile,.agent,.goals li'] and 'box-shadow' in r2['.tile,.agent,.goals li']   # стекло как в меню e2
    assert 'animation:pulse' in r['.agent.on .state'] and 'animation' not in r['.agent.off .state']
    assert 'ролик' not in page.split('<section class="panel agents">')[1].split('</section>')[0]


def t_no_scroll_one_screen():
    """Один экран: ни прокрутки, ни вертикального переполнения в вёрстке; блоки уложены в 1080 px по высоте."""
    import re
    _, r = _css_rules()
    assert 'overflow:hidden' in r['html,body']
    h = lambda sel: int(re.search(r'[^-]height:(\d+)px', ' ' + r[sel]).group(1))
    total = 64 + h('header') + 3 * 24 + h('.tiles') + h('.agents') + (20 + 30 * 1.3 + 14 + 4 * 52 + 3 * 8 + 20)   # панели border-box: padding внутри высоты
    assert total <= 1080 - 64, total     # снизу остаётся строка «обновлено»


def t_agent_status():
    """Статусы по данным: C — заход без «готово» + свежий лог; G — «G старт» не старше 90 мин или активное задание Google; Duet — свежий файл A…/B…; нет данных — красный."""
    import os, time
    now = dt.datetime(2026, 12, 15, 23, 40)
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, runner='23:29 fast старт s21\n', helper='')
        runs = r / '_private' / 'runs'
        a = S.agents(now, r, h)
        assert [c['working'] for c in a['cards']] == [True, False, False, False], a   # старт 11 мин назад
        old = S.agents(now + dt.timedelta(hours=2), r, h)
        assert old['cards'][0]['working'] is False                                   # давно, лога нет — красный
        # свежий лог захода держит C зелёным, даже если «старт» давно
        (runs / 's21.log').write_text('x'); t = time.time(); os.utime(runs / 's21.log', (t, t))
        assert S.agents(dt.datetime.fromtimestamp(t) + dt.timedelta(minutes=5), r, h)['cards'][0]['working'] is True
        assert S.agents(dt.datetime.fromtimestamp(t) + dt.timedelta(hours=3), r, h)['cards'][0]['working'] is False
        # G: старт без кода — свежий зелёный, закончился — красный, старый — красный
        hl = '2026-12-15 23:20:00 x\n  G старт gp-1\n'
        h.write_text(hl); assert S.agents(now, r, h)['cards'][1]['working'] is True
        h.write_text(hl + '  G gp-1 код=0\n'); assert S.agents(now, r, h)['cards'][1]['working'] is False
        h.write_text('2026-12-15 20:00:00 x\n  G старт gp-1\n'); assert S.agents(now, r, h)['cards'][1]['working'] is False
        # G по заданию Google
        jobs = {'jobs': [{'service': 'flow', 'status': 'submitted', 'submittedAt': (dt.datetime.utcnow() - dt.timedelta(minutes=10)).isoformat() + 'Z'}]}
        (r / '_private' / 'google-jobs.json').write_text(json.dumps(jobs))
        h.write_text('')
        assert S.g_working(r, dt.datetime.now(), None) is True
        # Duet: файл A… свежий → Duet 1; B… нет → красный
        di = r / '_private' / 'duet-in'; di.mkdir()
        (di / 'A19.patch').write_text('x'); tt = time.time(); os.utime(di / 'A19.patch', (tt, tt))
        n2 = dt.datetime.fromtimestamp(tt) + dt.timedelta(minutes=10)
        assert [c['working'] for c in S.agents(n2, r, h)['cards']][2:] == [True, False]
        assert [c['working'] for c in S.agents(n2 + dt.timedelta(hours=2), r, h)['cards']][2:] == [False, False]
    with tempfile.TemporaryDirectory() as tmp:   # вообще нет данных — все красные
        r, h = make(tmp)
        assert [c['working'] for c in S.agents(now, r, h)['cards']] == [False] * 4


if __name__ == '__main__':
    n = 0
    for k, f in list(globals().items()):
        if k.startswith('t_'): f(); n += 1; print('ok', k)
    print('%d тестов зелёные' % n)
