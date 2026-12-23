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
- [~] 15.12 | Агент1 | A20: крючки, 5×3 сценария | советник
- [ ] 16.12 | G | Вычитка армянского | Нарек
- [ ] 16.12 | Нарек+советник | Polar: поля обоев | Нарек
- [ ] 16.12 | советник | Patreon: разобрать отчёт | Нарек
- [ ] 16.12 | C | Библиотека приёмов (106) | Нарек
- [ ] 16.12 | C | восьмая строка не показывается | Нарек
## ПОТОМ
- [ ] 01.01 | C | чужое | x
'''
DONE = '''# Сделано
- 16.12 отказались: Codex — мало лимита
- 15.12 сделано: ролик дня
- 11.12 сделано: Clarity
- 09.12 сделано: давно
'''


def make(tmp, runner='', helper='', agents=None, todo=None, backlog=None, digest=DIGEST, day='2026-12-12', done=None):
    r = Path(tmp)
    (r / 'report' / 'digest').mkdir(parents=True); (r / '_private' / 'runs').mkdir(parents=True)
    if digest is not None: (r / 'report' / 'digest' / (day + '.md')).write_text(digest, encoding='utf-8')
    (r / '_private' / 'runs' / '_runner.out').write_text(runner, encoding='utf-8')
    if agents is not None: (r / '_private' / 'agents.json').write_text(json.dumps(agents, ensure_ascii=False), encoding='utf-8')
    if todo is not None: (r / '_private' / 'todo.json').write_text(json.dumps(todo, ensure_ascii=False), encoding='utf-8')
    if backlog is not None: (r / '_private' / 'backlog.md').write_text(backlog, encoding='utf-8')
    if done is not None: (r / '_private' / 'backlog-done.md').write_text(done, encoding='utf-8')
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
        assert [c['name'] for c in cards] == ['Claude 2', 'Google', 'Агент 1', 'Агент 2'], cards
        assert [c['working'] for c in cards] == [True, False, False, False], cards   # C: «старт» без «готово» → работает (лог не нужен); G: g-run 40 мин назад — старше 30 → ждёт; Duet без файлов — красный
        assert len(d['goals']) == 5, d['goals']   # до 5 строк; «в процессе» — первыми
        assert [g['t'] for g in d['goals']][:2] == ['A20: крючки, 5×3 сценария', 'День публикации: бета → live'], d['goals']
        page = S.render(d)
        for want in ('+1\u202f524', 'всего 61\u202f261', '214', 'гостей вчера', 'заказов 2 · $18', 'Агент 2', 'Главные дела', 'обновлено'):
            assert want in page, want
        assert page.count('class="ic"') == 4 and page.count('class="wi"') == 5 and page.count('<svg') == 4 + 5   # SVG только в значках агентов и исполнителей дел
        for bad in ('<polyline', '<canvas', 'class="tab', 'overflow:auto', 'overflow-y', 'работает над', 'сейчас</span>', 'дальше</span>'):
            assert bad not in page, bad


def t_empty_sources_render():
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, digest=None)
        page = S.render(S.collect(NOW, r, h))
        assert 'нет в сводке' in page and 'гостей нет в сводке' in page and 'целей нет' not in page and 'class="goals"' not in page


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
    assert 'padding:28px 32px' in r['.tile'] and 'grid-template-rows:36px 104px 34px 32px' in r['.tile'] and 'grid-template-columns:1fr 1fr 1.3fr 1fr' in r['.tiles']
    assert 'white-space:nowrap' in r['.tile p']
    empty = S.render({**S.sample(), 'views': [], 'site': {}})
    for t in re.findall(r'<div class="tile[^"]*">(.*?)</div>', empty):
        assert re.findall(r'<p class="(\w+)">', t) == ['lab', 'big', 'per', 'sub'], t


def t_goals_limit_and_empty():
    d = S.sample()
    page = S.render(d)
    assert page.count('<li class="g-') == S.GOALS_SHOWN == 5
    d['goals'] = []
    assert 'class="goals"' not in S.render(d)   # нечего показывать — блока нет


def t_backlog_parse():
    g = S.parse_backlog(BACKLOG)
    assert len(g) == 5 and [x['st'] for x in g] == ['wip'] + ['q'] * 4, g          # в процессе — первым, показываем 5
    assert [x['who'] for x in g] == ['агент1', 'c', 'c', 'g', 'нарек'], g   # «C/советник» → C, «Нарек+советник» → Нарек
    for x in g: assert '|' not in x['t'] and '(1' not in x['t'] and ' — ' not in x['t'] and not x['t'][:2].isdigit() and len(x['t']) <= 70, x
    assert len(S.backlog_all(BACKLOG)) == 8                                         # «всего» считает и непоказанные, ПОТОМ не входит
    assert S.parse_backlog('') == [] and S.parse_backlog('# x\n## ПОТОМ\n- [ ] 1.1 | C | чужое | x\n') == []   # нет раздела — пусто
    assert S.parse_backlog('## СЕЙЧАС\n- [x] 1.1 | C | сделано | x\n- [ ] 1.1 | C | ' + 'слово ' * 30 + '| x\n')[0]['t'].endswith('…')
    with tempfile.TemporaryDirectory() as tmp:       # нет файла — блока нет
        r, h = make(tmp)
        d = S.collect(NOW, r, h)
        assert d['goals'] == [] and 'class="goals"' not in S.render(d)
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, backlog=BACKLOG, done=DONE)
        d = S.collect(NOW, r, h)
        assert len(d['goals']) == 5
        assert d['stats'] == {'total': 8, 'wip': 1, 'week': 2}, d['stats']          # за 7 дней: 15.12 и 11.12; «отказались» и 09.12 не считаются
        page = S.render(d)
        assert 'class="goals"' in page and '<p class="cnt">в работе 1</p>' in page
        assert page.count('в процессе</em>') == 1 and page.count('в очереди</em>') == 4


def t_goal_badges():
    """У каждого дела справа значок исполнителя (Claude / Google / человек) с именем и статус; значок — SVG, не буква."""
    import re
    page = S.render(S.sample())
    rows = re.findall(r'<li class="g-(wip|q)"><span class="gt">([^<]*)</span><span class="who"><span class="wi">(<svg.*?</svg>)</span>([^<]*)</span><em class="stt"><i class="sd"></i>([^<]*)</em></li>', page)
    assert len(rows) == 5, rows
    assert [(x[0], x[3], x[4]) for x in rows][:4] == [('wip', 'Claude 2', 'в процессе'), ('wip', 'Агент 1', 'в процессе'), ('wip', 'Агент 2', 'в процессе'), ('q', 'Google', 'в очереди')], rows
    assert '#4285F4' in rows[3][2] and '#D97757' in rows[0][2] and '#D97757' not in rows[4][2]   # G — Google, C — Claude, Нарек — свой значок
    _, r = _css_rules()
    assert 'row-gap:10px' in r['.goals ul'] and 'padding:10px 22px' in r['.goals li']            # строки не слипаются
    assert 'animation:soft' in r['.g-wip .sd']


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
    """Агент — значок, имя, кнопка «Работает»/«Ждёт» и строка «чем занят». «Работает»: зелёная кромка + свечение, точка scale 1→1.6 за 1,6 с; «Ждёт»: бледнее (.6), без пульса."""
    import re
    page = S.render(S.sample())
    ag = re.findall(r'<div class="agent (on|off)"><span class="ic">(<svg.*?</svg>)</span><span class="nm">([^<]*)<small class="role">([^<]*)</small></span><p class="doing">([^<]*)</p><b class="state"><i class="dot"></i>([^<]*)</b></div>', page)
    assert [(a, n, r, w) for a, _, n, r, _, w in ag] == [('on', 'Claude 2', 'сборка · ролики и сайт', 'Работает'), ('off', 'Google', 'Google-агент · рисунки, разборы', 'Ждёт'),
        ('on', 'Агент 1', 'исследования', 'Работает'), ('off', 'Агент 2', 'продажи и звук', 'Ждёт'), ('on', 'Gemini Web', 'черновики', 'Работает')], ag   # роль — мелкая строка под именем
    assert all(x[4] for x in ag) and ag[0][4] == 'Заставка «Музей сегодня»', ag
    google = lambda svg: all(c in svg for c in ('#4285F4', '#EA4335', '#FBBC05', '#34A853'))
    assert [('#D97757' in svg, google(svg)) for _, svg, _, _, _, _ in ag] == [(True, False), (False, True), (True, False), (True, False), (False, False)]   # C и агенты — Claude, G — цветной Google; Gemini — свой значок (градиент)
    assert 'url(#gmg)' in ag[4][1] and ag[4][4] == 'в очереди 3 · за сутки 12'
    assert 'http' not in ''.join(x[1] for x in ag).replace('http://www.w3.org', '')                                                    # значки прямо в странице
    _, r = _css_rules()
    assert 'backdrop-filter:' not in r['.tile,.agent,.goals li'] and 'box-shadow' in r['.tile,.agent,.goals li']   # 16.12: backdrop-filter убран — в Chrome страница рисовалась белой
    assert 'animation:beat 1.6s' in r['.agent.on .dot'] and 'animation' not in r['.agent.off .dot'] and 'animation' not in r['.agent.off .state']
    assert 'scale(1.6)' in S.CSS and '--o:.6' in r['.agent.off'] and 'rgba(46,160,90' in r['.agent.on']


def t_light_glass_look():
    """Светлый фон #F1ECE3→#E7DFD3, текст #2A2420, за стеклом размытые пятна; стекло .45 белого, кромка, тень; без тёмных плашек."""
    css = S.CSS % S.PAL
    for want in ('#F1ECE3', '#E7DFD3', '#2A2420', 'mask-image:radial-gradient', 'rgba(255,255,255,.62)', '0 8px 30px rgba(0,0,0,.08)', 'rgba(255,255,255,.7)'):
        assert want in css, want
    page = S.render(S.sample())
    assert page.count('<i class="b') == 4 and 'class="blobs"' in page
    assert 'rgba(34,28,22' not in css and 'rgba(52,44,36' not in css


def t_hover_and_stagger():
    """Hover: плитки НЕ поднимаются и не масштабируются — только смена цвета/прозрачности стекла за 250 мс; появление по очереди с шагом 60 мс; без мигания."""
    css = S.CSS % S.PAL
    _, r = _css_rules()
    hov = [b for sel, b in r.items() if ':hover' in sel]
    assert hov and not any('transform' in b or 'translate' in b or 'scale' in b for b in hov), hov
    assert 'background-color:var(--glass-up)' in r['.tile:hover,.agent:hover,.goals li:hover'] and 'background-color 250ms' in r['.tile,.agent,.goals li']
    assert 'transform' not in r['.tile,.agent,.goals li'].split('transition:')[1]
    st = S.stagger_css()
    assert '.tile:nth-child(2){--d:60ms}' in st and '.agent:nth-child(1){--d:240ms}' in st and '.goals li:nth-child(5){--d:780ms}' in st
    assert 'prefers-reduced-motion' in css and 'animation:row' not in css   # появление по очереди убрано 16.12 (в фоновой вкладке замирало на opacity:0)


def t_agent_now_lines():
    """Строка под именем: C — «ЗАДАЧА:» из .task открытого захода (≤40 знаков), иначе now из agents.json; G — helper/Google-задание; Агент 1/2 — now из agents.json + busy_until."""
    now = dt.datetime(2026, 12, 15, 23, 40)
    assert S.short_task('заставка «Музей сегодня» (tools/idle_board.py) — 4-й отзыв Нарека') == 'Заставка «Музей сегодня»'
    assert len(S.short_task('очень длинная задача ' * 5)) <= 41 and S.short_task('очень длинная задача ' * 5).endswith('…')
    aj = {'agents': [{'id': 'C', 'now': 'Публикация сайта'}, {'id': 'G', 'now': 'Ждёт лимита'},
                     {'id': 'D1', 'now': 'Крючки и сценарии', 'busy_until': '2026-12-22'}, {'id': 'D2', 'now': 'Кафе', 'busy_until': '2026-12-14'}]}
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, runner='23:29 старт s99-x (opus)\n', helper='', agents=aj)
        (r / '_private' / 'runs' / 's99-x.task').write_text('# шапка\nЗАДАЧА: починить заставку (tools/x.py) — подробности\n', encoding='utf-8')
        c = S.agents(now, r, h)['cards']
        assert [x['now'] for x in c] == ['Починить заставку', 'Ждёт лимита', 'Крючки и сценарии', 'Кафе'], c   # C работает → фраза из .task
        assert [x['working'] for x in c] == [True, False, True, False], c                                   # Агент 1: сегодня ≤ busy_until; Агент 2: срок вышел → «Ждёт»
    with tempfile.TemporaryDirectory() as tmp:
        r2, h2 = make(tmp, runner='19:00 старт s99-x (opus)\n19:30 готово s99-x\n', agents=aj)
        c2 = S.agents(now, r2, h2)['cards']
        assert c2[0]['now'] == 'Публикация сайта' and c2[0]['working'] is False                             # свободен → now из agents.json
        jobs = {'jobs': [{'service': 'flow', 'status': 'submitted', 'submittedAt': (dt.datetime.utcnow() - dt.timedelta(minutes=5)).isoformat() + 'Z'}]}
        (r2 / '_private' / 'google-jobs.json').write_text(json.dumps(jobs))
        assert S.active_google(r2, dt.datetime.now()) == 'Видео и картинки во Flow'
    with tempfile.TemporaryDirectory() as tmp:   # нет данных — пустая строка, не падает
        r, h = make(tmp)
        assert [x['now'] for x in S.agents(now, r, h)['cards']] == [''] * 4


def t_gemini_card_only_with_data():
    """«Gemini · черновики» — пятая карточка, только если насос пишет себя в agents.json; нет данных — четыре."""
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, agents={'agents': [{'id': 'GEM', 'now': 'Черновики текстов', 'busy_until': '2026-12-20'}]})
        c = S.agents(NOW, r, h)['cards']
        assert [x['id'] for x in c][-1] == 'gemini' and len(c) == 5 and c[-1]['working'], c
        assert 'Черновики' in S.render({**S.sample(), 'agents': {'cards': c}}) and S.CARD_ROLE['gemini'] == 'черновики'
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp)
        assert len(S.agents(NOW, r, h)['cards']) == 4


def t_gemini_pump_card():
    """Насос веб-Gemini: есть _private/gemini-in → пятая карточка «Gemini Web» с цветным значком; «Работает» = очередь > 0 и нет gemini-pump.off / паузы; строка «в очереди N · за сутки M»."""
    NOW = dt.datetime.now()   # mtime файлов реальный
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp)
        g = r / '_private' / 'gemini-in'; (g / 'done').mkdir(parents=True)
        c = S.agents(NOW, r, h)['cards']
        assert c[-1]['id'] == 'gemini' and c[-1]['name'] == 'Gemini Web' and not c[-1]['working'] and c[-1]['now'] == 'в очереди 0 · за сутки 0', c[-1]   # пусто — «Ждёт»
        (g / 'a.md').write_text('x'); (g / 'b.md').write_text('y'); (g / 'done' / 'old.md').write_text('z')
        c = S.agents(NOW, r, h)['cards'][-1]
        assert c['working'] and c['now'] == 'в очереди 2 · за сутки 1', c                                                     # done/ свежий (mtime = сейчас)
        c = S.agents(NOW + dt.timedelta(days=2), r, h)['cards'][-1]
        assert c['now'] == 'в очереди 2 · за сутки 0', c                                                                      # через двое суток done/ уже не «за сутки»
        (r / '_private' / 'gemini-pump.off').write_text('')
        assert not S.agents(NOW, r, h)['cards'][-1]['working']                                                                # выключатель → «Ждёт», даже с очередью
        (r / '_private' / 'gemini-pump.off').unlink()
        (r / '_private' / 'gemini-pump.stop-until').write_text(str(int((NOW.timestamp() + 3600) * 1000)))
        assert not S.agents(NOW, r, h)['cards'][-1]['working']                                                                # пауза после капчи → «Ждёт»
        html = S.render({**S.sample(), 'agents': {'cards': S.agents(NOW, r, h)['cards']}})
        assert 'Gemini Web' in html and 'url(#gmg)' in html and 'в очереди 2' in html


def t_no_scroll_one_screen():
    """Один экран: ни прокрутки, ни вертикального переполнения в вёрстке; блоки уложены в 1080 px по высоте."""
    import re
    _, r = _css_rules()
    assert 'overflow:hidden' in r['html,body']
    h = lambda sel: int(re.search(r'[^-]height:(\d+)px', ' ' + r[sel]).group(1))
    total = 36 + h('header') + 2 * 20 + h('.tiles') + h('.bottom') + 40   # поля панелей 20; снизу страницы ≥ 40 px; агенты и дела делят строку .bottom
    assert total <= 1080, total
    _, r = _css_rules()
    assert 'padding:36px 112px 40px' in r['#stage'] and 'grid-template-columns:2fr 1fr' in r['.bottom']   # дела — колонка справа, ≈ треть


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
        # T16: время лога — от «now» теста, не от часов машины: иначе, если часы машины + 3 ч попадали в 90 мин после 23:29, «fast старт» казался живым и тест краснел
        (runs / 's21.log').write_text('x'); t = (now + dt.timedelta(minutes=1)).timestamp(); os.utime(runs / 's21.log', (t, t))
        assert S.agents(dt.datetime.fromtimestamp(t) + dt.timedelta(minutes=5), r, h)['cards'][0]['working'] is True
        assert S.agents(dt.datetime.fromtimestamp(t) + dt.timedelta(hours=3), r, h)['cards'][0]['working'] is False
        # G: старт без кода — свежий зелёный, закончился — красный, старый — красный
        hl = '2026-12-15 23:20:00 x\n  G старт gp-1\n'
        h.write_text(hl); assert S.agents(now, r, h)['cards'][1]['working'] is True
        h.write_text(hl + '  G gp-1 код=0\n'); assert S.agents(now, r, h)['cards'][1]['working'] is False
        h.write_text('2026-12-15 20:00:00 x\n  G старт gp-1\n'); assert S.agents(now, r, h)['cards'][1]['working'] is False
        # задание Google в google-jobs.json само статус G не включает (нужен g-run за 30 мин)
        jobs = {'jobs': [{'service': 'flow', 'status': 'submitted', 'submittedAt': (dt.datetime.utcnow() - dt.timedelta(minutes=10)).isoformat() + 'Z'}]}
        (r / '_private' / 'google-jobs.json').write_text(json.dumps(jobs))
        h.write_text('')
        assert S.g_working(r, dt.datetime.now(), None) is False
        # G упёрся в лимит на всех аккаунтах — «Ждёт», даже если g-run был минуту назад
        h.write_text('2026-12-15 23:38:00 g-run\n  G старт gp-2\n  G gp-2 лимит на всех аккаунтах — задача остаётся в очереди, повтор через 30 мин\n')
        assert S.agents(now, r, h)['cards'][1]['working'] is False
        # Duet: файл A… свежий → Duet 1; B… нет → красный
        di = r / '_private' / 'duet-in'; di.mkdir()
        (di / 'A19.patch').write_text('x'); tt = time.time(); os.utime(di / 'A19.patch', (tt, tt))
        n2 = dt.datetime.fromtimestamp(tt) + dt.timedelta(minutes=10)
        assert [c['working'] for c in S.agents(n2, r, h)['cards']][2:] == [True, False]
        assert [c['working'] for c in S.agents(n2 + dt.timedelta(hours=2), r, h)['cards']][2:] == [False, False]
    with tempfile.TemporaryDirectory() as tmp:   # вообще нет данных — все красные
        r, h = make(tmp)
        assert [c['working'] for c in S.agents(now, r, h)['cards']] == [False] * 4


def t_statuses_real_cases():
    """Случаи 16.12: долгий основной заход без свежего лога — «Работает» и строка из .task; старые fast без «готово» не держат C; busy:false — всегда «Ждёт»."""
    now = dt.datetime(2026, 12, 16, 14, 50)
    runner = ('14:01 старт 110-sound-system (opus)\n14:44 готово 110-sound-system\n14:44 старт 111-kond-v6 (opus)\n'
              '04:32 fast старт s29-board-polish\n04:36 fast старт s30-board-names\n14:48 fast старт s33-board-status\n')
    st = S.runner_state(runner.splitlines())
    assert st['open'] == ['111-kond-v6', 's33-board-status'], st      # старые fast закрыты новым fast
    with tempfile.TemporaryDirectory() as tmp:
        r, h = make(tmp, runner='13:30 старт 110-sound-system (opus)\n')   # 80 мин назад, лога нет
        (r / '_private' / 'runs' / '110-sound-system.task').write_text('ЗАДАЧА: звук как система (tools/sound_system.py) — детали\n', encoding='utf-8')
        c = S.agents(now, r, h)['cards'][0]
        assert c['working'] is True and c['now'] == 'Звук как система', c
    with tempfile.TemporaryDirectory() as tmp:   # зависшая fast-запись (старше 90 мин) C не держит
        r, h = make(tmp, runner='04:32 fast старт s29-board-polish\n')
        assert S.agents(now, r, h)['cards'][0]['working'] is False
    with tempfile.TemporaryDirectory() as tmp:   # busy:false — всегда «Ждёт», now из agents.json
        aj = {'agents': [{'id': 'C', 'now': 'Пауза', 'busy': False}, {'id': 'G', 'now': 'Ждёт лимита Google (~19.12)', 'busy': False}]}
        r, h = make(tmp, runner='14:44 старт 111-kond-v6 (opus)\n', helper='2026-12-16 14:40:00 g-run\n  G старт gp-3\n', agents=aj)
        c = S.agents(now, r, h)['cards']
        assert [x['working'] for x in c[:2]] == [False, False] and c[1]['now'] == 'Ждёт лимита Google', c
    with tempfile.TemporaryDirectory() as tmp:   # g-run 10 мин назад без лимита — «Работает»
        r, h = make(tmp, helper='2026-12-16 14:40:00 g-run\n  G старт gp-3\n')
        assert S.agents(now, r, h)['cards'][1]['working'] is True


def t_tile_fit():
    """Цифра плитки сжимается по ширине скриптом: span внутри .big и цикл fit в странице; «+99 999» в разметке есть."""
    page = S.render({**S.sample(), 'views': [{'key': 'tiktok', 'name': 'TikTok', 'total': 61261, 'day': 99999}]})
    assert '<p class="big"><span>+99\u202f999</span></p>' in page and 'sp.offsetWidth>p.clientWidth' in page


def t_mac_free_line():
    """«Мак: свободно N ГБ» в шапке; < 15 ГБ — красная (low), ≥ 15 — обычная; нет данных — строки нет."""
    ok = S.render({**S.sample(), 'mac_free_gb': 42})
    assert '<small class="mac">Мак: свободно 42 ГБ</small>' in ok
    low = S.render({**S.sample(), 'mac_free_gb': 12})
    assert '<small class="mac low">Мак: свободно 12 ГБ</small>' in low and '.date small.mac.low{color:#8a2c33' in low
    assert '<small class="mac">Мак: свободно 15 ГБ</small>' in S.render({**S.sample(), 'mac_free_gb': 15})
    assert 'Мак: свободно' not in S.render({**S.sample(), 'mac_free_gb': None})
    assert isinstance(S.collect(root=Path(tempfile.mkdtemp()))['mac_free_gb'], int)


if __name__ == '__main__':
    n = 0
    for k, f in list(globals().items()):
        if k.startswith('t_'): f(); n += 1; print('ok', k)
    print('%d тестов зелёные' % n)
