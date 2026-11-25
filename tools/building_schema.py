"""Проверка настроек здания (<здание>/building.json) перед сборкой страницы (docs/ENGINE-PLAN.md, п.3).

Ловит ошибки настроек ДО сборки и говорит по-русски, где именно: «кадр 3 (v_angle_2): нет ночной картинки …».
Проверяет: обязательные поля и их типы, неизвестные поля (опечатки), ссылки на кадры и файлы (существуют ли картинки на сайте),
не больше одного кадра с парадом, координаты в пределах 0–1, все видимые тексты на hy/ru/en, набор переопределяемых чисел (tuning).

  errors = validate(bdir, building_dict, site_root)   # список строк; пусто — всё хорошо

Допуски (всё остальное строго): координаты солнца и луны могут выходить за кадр на 0.05 (солнце у самого края рисунка);
описание и подпись превью (meta.description, meta.ogAlt) обязательны только на армянском — превью использует только его.
"""
import json

import posixpath
import re
from pathlib import Path

FIG_TYPES = ('sit', 'stand', 'chess', 'pigeon', 'balloon', 'leaf', 'grass')   # e1.22 FIGURES — тот же порядок, что в engine/viewer.js
FIG_MAX = 25
PIX_KINDS = ('flow', 'jet', 'ripple', 'glow', 'flame', 'win', 'halo', 'drift', 'nglow')   # e1.45: nglow — огни ночного рисунка Gemini мерцают   # e1.43: halo — свечение фрески в шоу candles, drift — облака неба плывут; e1.40 frames[].pix (viewer.js PIX)
PIX_KEYS = ('all', 'water', 'white', 'warm', 'dark')
PARADE_KINDS = ('planes', 'drones', 'heli', 'fireworks', 'balloons', 'banner', 'fx')   # виды парада (details.js): самолёты с дымом, дроны-флаг, вертолёт с флагом, салют, воздушные шары, знамя на фасаде (крупный план)
PARADE_SECONDS = {'planes': 26, 'drones': 22, 'heli': 26, 'fireworks': 23.5, 'balloons': 20, 'banner': 22, 'fx': 16}   # длина показа (details.js: dur / total), секунды

LANGS = ('hy', 'ru', 'en')
ENGINE = Path(__file__).resolve().parent.parent / 'engine'


def known_kinds():
    """События живых деталей — берём из details.js, чтобы список не разошёлся с движком."""
    src = (ENGINE / 'details.js').read_text(encoding='utf-8')
    a = src.index('var KINDS = {')
    return sorted(set(re.findall(r'^    (\w+): function \(fr\)', src[a:], re.M)))


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float('inf')


class Checker:
    def __init__(self, bdir, site):
        self.bdir, self.site, self.errors = bdir, Path(site), []
        self.head = '%s/building.json' % bdir

    def err(self, where, msg):
        self.errors.append('%s: %s: %s' % (self.head, where, msg))

    def errors_since(self, n):
        return len(self.errors) > n

    # --- примитивы ---
    def obj(self, v, where, required=(), optional=()):
        if not isinstance(v, dict):
            self.err(where, 'должен быть объект { … }, а не %s' % type(v).__name__)
            return None
        ok = True
        for k in required:
            if k not in v:
                self.err(where, 'нет обязательного поля «%s»' % k)
                ok = False
        for k in v:
            if k not in required and k not in optional:
                self.err(where, 'неизвестное поле «%s» (опечатка? допустимы: %s)' % (k, ', '.join(list(required) + list(optional))))
                ok = False
        return v if ok else None

    def string(self, v, where, allow_none=False, nonempty=True):
        if v is None and allow_none:
            return True
        if not isinstance(v, str) or (nonempty and not v.strip()):
            self.err(where, 'должна быть непустая строка')
            return False
        return True

    def number(self, v, where, lo=None, hi=None):
        if not is_num(v):
            self.err(where, 'должно быть число, а не %r' % (v,))
            return False
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            self.err(where, 'число %s вне допустимых пределов %s…%s' % (v, lo, hi))
            return False
        return True

    def numbers(self, v, where, n, lo=None, hi=None):
        if not isinstance(v, list) or len(v) != n:
            self.err(where, 'должен быть список из %d чисел, а не %r' % (n, v))
            return False
        return all([self.number(x, '%s[%d]' % (where, i + 1), lo, hi) for i, x in enumerate(v)])

    def boolean(self, v, where):
        if not isinstance(v, bool):
            self.err(where, 'должно быть true или false, а не %r' % (v,))
            return False
        return True

    def i18n(self, v, where, need=LANGS):
        if not isinstance(v, dict):
            self.err(where, 'должен быть объект с текстами %s' % '/'.join(need))
            return
        for l in need:
            if l not in v:
                self.err(where, 'нет текста на языке «%s»' % l)
            elif not isinstance(v[l], str) or not v[l].strip():
                self.err(where, 'текст на «%s» пустой или не строка' % l)
        for l in v:
            if l not in LANGS:
                self.err(where, 'неизвестный язык «%s» (допустимы hy, ru, en)' % l)

    def file(self, rel_path, where, what):
        if not isinstance(rel_path, str):
            return
        p = self.site / posixpath.normpath(posixpath.join(self.bdir, rel_path))
        if not p.exists():
            self.err(where, 'нет %s %s' % (what, posixpath.normpath(posixpath.join(self.bdir, rel_path))))


ROAD_MIN = 0.98   # доля точек пути машины внутри маски дорог (или за перекрытием)


def in_poly(u, v, poly):
    """Точка в многоугольнике (чёт-нечет): кольцо дороги задаётся «замочной скважиной» — внешний контур и внутренний обратным ходом."""
    ins = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > v) != (y2 > v) and u < x1 + (v - y1) * (x2 - x1) / (y2 - y1):
            ins = not ins
    return ins


def chaikin(pts, loop=False):
    """Как в details.js: 2 прохода сглаживания Чайкина (плавные повороты)."""
    pts = [list(p) for p in pts]
    for _ in range(2):
        n = len(pts); out = [] if loop else [pts[0]]
        for i in range(n if loop else n - 1):
            a, b = pts[i], pts[(i + 1) % n]
            out += [[a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25], [a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75]]
        if not loop:
            out.append(pts[-1])
        pts = out
    return pts


def path_samples(path, loop=False, step=0.002, aspect=768 / 1365, smooth=True, lane=0.0, size=(0.0, 0.0)):
    """Точки пути через каждые step (в долях высоты кадра); lane — сдвиг вправо по ходу (правостороннее движение), в длинах машины."""
    src = chaikin(path, loop) if smooth else [list(p) for p in path]
    pts = src + ([src[0]] if loop else [])
    seg = []
    for (u1, v1), (u2, v2) in zip(pts, pts[1:]):
        L = ((u2 - u1) * aspect) ** 2 + (v2 - v1) ** 2
        k = max(1, int(L ** 0.5 / step))
        seg += [(u1 + (u2 - u1) * t / k, v1 + (v2 - v1) * t / k, u2 - u1, v2 - v1) for t in range(k)]
    out = []
    for n, (u, v, du, dv) in enumerate(seg):
        if lane:
            s = n / max(1, len(seg) - 1); sz = size[0] + (size[1] - size[0]) * s
            for d in ((1, -1) if not loop else (1,)):
                dx, dy = du * aspect * d, dv * d; L = (dx * dx + dy * dy) ** 0.5 or 1
                out.append((u - dy / L * lane * sz / aspect, v + dx / L * lane * sz))
        else:
            out.append((u, v))
    return out


def road_coverage(am, presets_lane=None):
    """[(доля точек в маске дорог, доля «не на дороге и не за перекрытием» внутри кадра, число точек)] по каждой машине кадра.
    Точки — по сглаженному пути, с полосами в обе стороны (правостороннее движение)."""
    roads, occ = am.get('roads', []), [o['poly'] for o in am.get('occluders', [])]
    lanes = {'soviet-1950s': 0.3, 'trolley-line': 0.3, 'watering': 0.3}
    res = []
    for o in am.get('cars', []):
        pts = path_samples(o['path'], o.get('loop', False), smooth=o.get('smooth', True), lane=o.get('lane', lanes.get(o['preset'], 0.0)), size=o['size'])
        inside = [0 <= u <= 1 and 0 <= v <= 1 for u, v in pts]
        on = [any(in_poly(u, v, r) for r in roads) for u, v in pts]
        hid = [any(in_poly(u, v, q) for q in occ) for u, v in pts]
        hid_off = sum(1 for i in range(len(pts)) if inside[i] and hid[i] and not on[i])   # за домом вне маски — не считаем (перекрытые участки допустимы)
        n_in = max(1, sum(inside) - hid_off)
        on_road = sum(1 for i in range(len(pts)) if inside[i] and on[i]) / n_in
        off = sum(1 for i in range(len(pts)) if inside[i] and not on[i] and not hid[i]) / n_in
        res.append((on_road, off, len(pts)))
    return res


def validate(bdir, b, site):
    c = Checker(bdir, site)
    if not c.obj(b, 'файл', required=('format', 'id', 'meta', 'app', 'links', 'framesDir', 'text', 'facts', 'aboutFacts',
                                      'postcardFile', 'look', 'frames'), optional=('tuning', 'live', 'card', 'postcard', 'sale', 'inscriptions')):
        return c.errors
    if b['format'] != 1:
        c.err('format', 'неизвестный формат %r (нужен 1)' % (b['format'],))
    c.string(b['id'], 'id')

    # --- meta ---
    m = c.obj(b['meta'], 'meta', required=('url', 'title', 'description', 'ogImage', 'ogAlt', 'themeColor', 'favicon', 'appleTouchIcon', 'viewerVersion'))
    if m:
        if c.string(m['url'], 'meta.url') and not m['url'].startswith('https://'):
            c.err('meta.url', 'адрес должен начинаться с https://')
        c.i18n(m['title'], 'meta.title')
        c.i18n(m['description'], 'meta.description', need=('hy',))
        c.i18n(m['ogAlt'], 'meta.ogAlt', need=('hy',))
        if c.string(m['themeColor'], 'meta.themeColor') and not re.fullmatch(r'#[0-9a-fA-F]{6}', m['themeColor']):
            c.err('meta.themeColor', 'цвет должен быть вида #f5ecda')
        c.string(m['viewerVersion'], 'meta.viewerVersion')
        if c.string(m['favicon'], 'meta.favicon'):
            c.file(m['favicon'], 'meta.favicon', 'значка страницы')
        if c.string(m['appleTouchIcon'], 'meta.appleTouchIcon'):
            c.file(m['appleTouchIcon'], 'meta.appleTouchIcon', 'значка «на экран Домой»')
        if c.string(m['ogImage'], 'meta.ogImage', allow_none=True) and m['ogImage']:
            c.file(m['ogImage'], 'meta.ogImage', 'картинки превью')
    app = c.obj(b['app'], 'app', required=('name', 'shortName'))
    if app:
        c.string(app['name'], 'app.name')
        c.string(app['shortName'], 'app.shortName')
    lk = c.obj(b['links'], 'links', required=('home', 'history'))
    if lk:
        c.string(lk['home'], 'links.home')
        c.string(lk['history'], 'links.history', allow_none=True)
    if c.string(b['framesDir'], 'framesDir'):
        fd = posixpath.normpath(posixpath.join(bdir, b['framesDir']))
        if not (Path(site) / fd).is_dir():
            c.err('framesDir', 'нет папки с кадрами %s' % fd)
    if c.string(b['postcardFile'], 'postcardFile') and not b['postcardFile'].endswith('.png'):
        c.err('postcardFile', 'имя файла открытки должно оканчиваться на .png')
    # открытка «в сторис» (e1.27, s26): музейная табличка — название, годы, адрес chka.am/<здание>; без блока — название из панели
    if 'inscriptions' in b:   # e1.60: купленные надписи (личная ссылка ?n=<id>)
        if not isinstance(b['inscriptions'], list):
            c.err('inscriptions', 'список')
        else:
            seen = set()
            for k, ins in enumerate(b['inscriptions']):
                w = 'inscriptions[%d]' % k
                o = c.obj(ins, w, required=('id', 'frame', 'u', 'v', 'text'), optional=('year', 'layer', 'note', 'buyer'))
                if not o: continue
                if not (isinstance(ins['id'], str) and re.fullmatch(r'[a-z0-9-]{2,40}', ins['id'])): c.err(w + '.id', 'латиница/цифры/дефис, 2–40 знаков')
                elif ins['id'] in seen: c.err(w + '.id', 'повтор %r' % ins['id'])
                seen.add(ins.get('id'))
                for q in ('u', 'v'):
                    if not (isinstance(ins[q], (int, float)) and 0 <= ins[q] <= 1): c.err(w + '.' + q, 'число 0…1')
                if not (isinstance(ins['text'], str) and 1 <= len(ins['text']) <= 24): c.err(w + '.text', 'текст надписи 1–24 знака')
    if 'sale' in b:   # e1.57: «Оставить надпись» — ссылка покупки места и счётчик
        sl = c.obj(b['sale'], 'sale', required=('url', 'total', 'left'), optional=('note',))
        if sl:
            if c.string(sl['url'], 'sale.url') and not (sl['url'].startswith('/') or sl['url'].startswith('https://')):
                c.err('sale.url', 'ссылка — путь сайта (/buy/) или https://, а не %r' % sl['url'])
            for k in ('total', 'left'):
                if not isinstance(sl[k], int) or isinstance(sl[k], bool) or sl[k] < 0:
                    c.err('sale.' + k, 'целое число ≥ 0, а не %r' % (sl[k],))
            if isinstance(sl['total'], int) and isinstance(sl['left'], int) and sl['left'] > sl['total']:
                c.err('sale.left', 'мест осталось больше, чем всего (%d > %d)' % (sl['left'], sl['total']))
    if 'postcard' in b:
        pc = c.obj(b['postcard'], 'postcard', required=('name', 'years', 'url'), optional=('no', 'show', 'fact'))
        if pc:
            c.i18n(pc['name'], 'postcard.name')
            if isinstance(pc['name'], dict):
                for l, v in pc['name'].items():
                    if isinstance(v, str) and len(v) > 48:
                        c.err('postcard.name', 'название на «%s» длиннее 48 знаков — на табличке не поместится в две строки' % l)
            yr = pc['years']
            if isinstance(yr, dict):
                c.i18n(yr, 'postcard.years')
                yrs = [v for v in yr.values() if isinstance(v, str)]
            elif c.string(yr, 'postcard.years'):
                yrs = [yr]
            else:
                yrs = []
            for v in yrs:
                if len(v) > 32:
                    c.err('postcard.years', 'годы длиннее 32 знаков: %r' % v)
            if c.string(pc['url'], 'postcard.url') and not re.fullmatch(r'chka\.am(/[a-z0-9-]+)?', pc['url']):
                c.err('postcard.url', 'адрес на открытке — вида chka.am/<здание> (латиница, без https:// и слеша в конце), а не %r' % pc['url'])
            # e1.28 (9б-1): номер экспоната на табличке («ЭКСПОНАТ № 001») — целое 1…999, у каждого здания свой
            if 'no' in pc and (isinstance(pc['no'], bool) or not isinstance(pc['no'], int) or not 1 <= pc['no'] <= 999):
                c.err('postcard.no', 'номер экспоната — целое число от 1 до 999, а не %r' % (pc['no'],))
            # e1.34: короткий факт о здании на обороте открытки — 1-2 предложения, i18n, не длиннее 220 знаков на язык (3-4 строки оборота)
            if 'fact' in pc:
                c.i18n(pc['fact'], 'postcard.fact')
                if isinstance(pc['fact'], dict):
                    for l, v in pc['fact'].items():
                        if isinstance(v, str) and len(v) > 220:
                            c.err('postcard.fact', 'факт на «%s» длиннее 220 знаков — на обороте не поместится' % l)
            # e1.31 (9г): «во время праздника» — самый эффектный момент парада для открытки: кадр (номер среди видимых, с 0) и секунда показа;
            # night — свой момент для ночи (необязательно). Проверка вида кадра и длины показа — ниже, когда известны кадры
            if 'show' in pc:
                sh = c.obj(pc['show'], 'postcard.show', required=('frame', 't'), optional=('night', 'frames'))
                # e1.35: frames — секунда праздника для КАЖДОГО кадра с парадом ({"<кадр>": {"t": с, "night": с}}, замер s31): открытка
                # снимает праздник на том кадре, где стоит человек (раньше всегда на кадре frame — «Показать» перескакивал на него)
                if sh and 'frames' in sh:
                    fm = sh['frames']
                    if not isinstance(fm, dict) or not fm:
                        c.err('postcard.show.frames', 'нужен объект {"<номер кадра>": {"t": секунда, "night": секунда}}')
                    else:
                        for k, v in fm.items():
                            w = 'postcard.show.frames.%s' % k
                            if not re.fullmatch(r'\d+', str(k)):
                                c.err(w, 'ключ — номер кадра среди видимых (с 0), строкой: "0", "1"…')
                                continue
                            v = c.obj(v, w, required=('t',), optional=('night',))
                            if v:
                                c.number(v['t'], w + '.t', 0, 30)
                                if 'night' in v:
                                    c.number(v['night'], w + '.night', 0, 30)
                if sh:
                    for where, v in (('postcard.show', sh), ('postcard.show.night', sh.get('night'))):
                        if v is None:
                            continue
                        v = c.obj(v, where, required=('frame', 't'), optional=(('night', 'frames') if where == 'postcard.show' else ()))
                        if v and (isinstance(v['frame'], bool) or not isinstance(v['frame'], int) or v['frame'] < 0):
                            c.err(where + '.frame', 'номер кадра — целое число от 0 (среди видимых кадров), а не %r' % (v['frame'],))
                        if v:
                            c.number(v['t'], where + '.t', 0, 30)

    # --- тексты ---
    tx = c.obj(b['text'], 'text', required=('title', 'pageTitle', 'plaque', 'panelTitle', 'welcome'))
    if tx:
        for k in tx:
            c.i18n(tx[k], 'text.%s' % k)
    facts = b['facts']
    if not isinstance(facts, dict) or not facts:
        c.err('facts', 'нужен объект с фактами о здании (хотя бы один)')
        facts = {}
    for k, v in facts.items():
        c.i18n(v, 'facts.%s' % k)
    af = b['aboutFacts']
    if not isinstance(af, list) or not all(isinstance(x, str) for x in af):
        c.err('aboutFacts', 'должен быть список ключей фактов')
    else:
        for k in af:
            if k not in facts:
                c.err('aboutFacts', 'факта «%s» нет в facts' % k)

    # --- look ---
    look = c.obj(b['look'], 'look', required=('day', 'night', 'frameSize', 'sunSide'), optional=('hotspots', 'showNight', 'nightEdge', 'bronzeKeep', 'snow', 'gusts', 'noon', 'captions'))
    if look and 'snow' in look:   # e1.25 (s22): {accumS, meltS} — снег копится/тает, секунды
        so = c.obj(look['snow'], 'look.snow', required=('accumS', 'meltS'))
        for k in ('accumS', 'meltS'):
            if so and k in so and not (isinstance(so[k], (int, float)) and not isinstance(so[k], bool) and 1 <= so[k] <= 600):
                c.err('look.snow.' + k, 'секунды, число 1..600')
    if look and 'noon' in look:   # e1.43: нейтральный яркий дневной свет (рисунок Gemini «золотой час» → полдень; оранжевое остаётся закату)
        no = c.obj(look['noon'], 'look.noon', required=('wb', 'sat', 'lift', 'bright', 'sky'))
        if no:
            if 'wb' in no:
                c.numbers(no['wb'], 'look.noon.wb', 3, 0.5, 1.5)
            for k, lo_, hi_ in (('sat', 0, 1.5), ('lift', 0, 0.5), ('bright', 0.7, 1.4), ('sky', 0, 1)):
                if k in no:
                    c.number(no[k], 'look.noon.' + k, lo_, hi_)
    if look and 'gusts' in look:   # e1.25 (s22): ветер порывами
        go = c.obj(look['gusts'], 'look.gusts', required=('level', 'gap', 'attack', 'hold', 'decay', 'calm', 'boost', 'flutter', 'spring', 'damp', 'leanPx', 'delay'),
                   optional=('swayMaxPx', 'leaves'))   # e1.26 (s23): крона тянется по ветру без затягивания фона; летящие листья
        if go:
            num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
            if not (isinstance(go.get('level'), list) and len(go['level']) == 3 and all(num(v) and 0 <= v <= 2 for v in go['level'])):
                c.err('look.gusts.level', 'три числа 0..2: сила порывов при «тихо», «ветрено», «буря»')
            if not (isinstance(go.get('gap'), list) and len(go['gap']) == 2 and all(num(v) and 0.5 <= v <= 120 for v in go['gap']) and go['gap'][0] <= go['gap'][1]):
                c.err('look.gusts.gap', 'пауза между порывами [от, до] в секундах, 0,5..120')
            for k in ('attack', 'hold', 'decay', 'calm', 'boost', 'flutter', 'spring', 'damp', 'leanPx', 'delay'):
                if k in go and not (num(go[k]) and 0 <= go[k] <= 60):
                    c.err('look.gusts.' + k, 'число 0..60')
            if 'swayMaxPx' in go and not (num(go['swayMaxPx']) and 2 <= go['swayMaxPx'] <= 40):
                c.err('look.gusts.swayMaxPx', 'наибольший сдвиг кроны, px кадра: число 2..40')
            if 'leaves' in go:   # {colors: [[r,g,b,доля], …], size: [от, до] css px}
                lo = c.obj(go['leaves'], 'look.gusts.leaves', required=('colors', 'size'))
                if lo:
                    cl = lo.get('colors')
                    if not (isinstance(cl, list) and cl and all(isinstance(q, list) and len(q) == 4 and all(num(t) for t in q) and all(0 <= t <= 255 for t in q[:3]) and 0 < q[3] <= 1 for q in cl)):
                        c.err('look.gusts.leaves.colors', 'список цветов [r, g, b, доля]: r, g, b 0..255, доля 0..1')
                    sz = lo.get('size')
                    if not (isinstance(sz, list) and len(sz) == 2 and all(num(t) and 1 <= t <= 12 for t in sz) and sz[0] <= sz[1]):
                        c.err('look.gusts.leaves.size', 'длина листа [от, до] в css px, 1..12')
    if look and 'bronzeKeep' in look and look['bronzeKeep'] is not True:
        c.err('look.bronzeKeep', 'только true (бронза не тянется к зелени) или поле не задавать')
    if look and 'captions' in look:   # e1.54: подписи кадров на экране
        if look['captions'] is not True:
            c.err('look.captions', 'только true (показывать подписи кадров frames[].caption и подписи шоу showCaption на экране) или поле не задавать')
        elif not any(isinstance(f, dict) and f.get('caption') for f in b['frames']):
            c.err('look.captions', 'включено, но ни у одного кадра нет подписи frames[].caption')
    if look and 'nightEdge' in look and look['nightEdge'] != 'solid':
        c.err('look.nightEdge', 'край вырезки ночью: "solid" или поле не задавать')
    if look and 'hotspots' in look:   # e1.15: «обводка» с номерами удалена (s9: Нарек отверг) — точки только как у Кукурузника
        c.err('look.hotspots', 'настройки вида точек больше нет: точки-подсказки только как у живого Кукурузника')
    if look and 'showNight' in look and look['showNight'] not in ('bright', 'toned'):
        c.err('look.showNight', 'шоу ночью: "bright", "toned" (флаг в тон ночи, слабый тёплый свет снизу) или поле не задавать')
    if look:
        d = c.obj(look['day'], 'look.day', required=('skyTop', 'skyHor', 'mix', 'greenHue', 'greenPull', 'greenSat'))
        if d:
            c.numbers(d['skyTop'], 'look.day.skyTop', 3, 0, 1)
            c.numbers(d['skyHor'], 'look.day.skyHor', 3, 0, 1)
            for k in ('mix', 'greenHue', 'greenPull'):
                c.number(d[k], 'look.day.%s' % k, 0, 1)
            c.number(d['greenSat'], 'look.day.greenSat', 0, 10)
        n = c.obj(look['night'], 'look.night', required=('dim', 'mainLit', 'otherLit', 'mainWindowShare'))
        if n:
            c.number(n['dim'], 'look.night.dim', 0, 1)
            c.number(n['mainWindowShare'], 'look.night.mainWindowShare', 0, 1)
            for k in ('mainLit', 'otherLit'):
                if c.numbers(n[k], 'look.night.%s' % k, 2, 0, 1) and n[k][0] > n[k][1]:
                    c.err('look.night.%s' % k, 'первое число больше второго')
        fs = look['frameSize']
        if not (isinstance(fs, list) and len(fs) == 2 and all(isinstance(x, int) and not isinstance(x, bool) and 64 <= x <= 8192 for x in fs)):
            c.err('look.frameSize', 'должен быть [ширина, высота] целыми пикселями (64…8192), а не %r' % (fs,))
        elif abs(fs[0] * 16 / (fs[1] * 9) - 1) > 0.01:
            c.err('look.frameSize', 'кадры всех зданий — вертикальные 9:16, как у Кукурузника (768×1365); а у вас %d×%d' % (fs[0], fs[1]))
        if look['sunSide'] not in ('left', 'right'):
            c.err('look.sunSide', 'должно быть "left" или "right", а не %r' % (look['sunSide'],))

    # --- кадры ---
    frames = b['frames']
    if not isinstance(frames, list) or not frames:
        c.err('frames', 'нужен непустой список кадров')
        return c.errors
    kinds = set(known_kinds())
    parade, visible = [], 0
    names = set()
    for i, f in enumerate(frames):
        nm = f.get('name') if isinstance(f, dict) else None
        w = 'кадр %d%s' % (i + 1, ' (%s)' % nm if isinstance(nm, str) else '')
        fr = c.obj(f, w, required=('name', 'crop', 'flag', 'cloudShadow', 'wind', 'sky', 'sun', 'life', 'hotspots', 'nightLamps', 'nightHalo', 'lamps'),
                   optional=('hidden', 'parade', 'night', 'sunset', 'lawn', 'closeUp', 'bldDepth', 'showBand', 'fountains', 'depthRaw', 'ambient', 'skyBirds', 'nightWins', 'motionVideo', 'figures', 'snowMask', 'sway', 'fx', 'pix', 'spriteSnow', 'tiltK', 'noon', 'poses', 'snowFall', 'leafFly', 'wx', 'showVideo', 'caption', 'showCaption'))   # шаг 5 Погос-Петроса: подпись кадра и подпись шоу (тексты hy/ru/en; движок пока не показывает)
        if not fr:
            continue
        if not (isinstance(nm, str) and re.fullmatch(r'[A-Za-z0-9_\-]+', nm)):
            c.err(w, 'name — латиница, цифры, _ и - (например v_angle_2)')
            continue
        if nm in names:
            c.err(w, 'имя кадра %s уже есть в списке' % nm)
        names.add(nm)
        for k in ('caption', 'showCaption'):   # подпись кадра «эпоха · что видим», подпись шоу — по одной строке на язык, ≤ 120 знаков
            if k in fr:
                c.i18n(fr[k], '%s: %s' % (w, k))
                if isinstance(fr[k], dict):
                    for l, v in fr[k].items():
                        if isinstance(v, str) and len(v) > 120:
                            c.err('%s: %s' % (w, k), 'подпись на «%s» длиннее 120 знаков' % l)
                        if isinstance(v, str) and 'заглушк' in v:
                            c.err('%s: %s' % (w, k), 'в подписи на «%s» осталась заглушка' % l)
        hidden = fr.get('hidden', False)
        for k in ('hidden', 'night', 'sunset'):
            if k in fr:
                c.boolean(fr[k], '%s: %s' % (w, k))
        has_night, has_sunset = fr.get('night', True) is not False, fr.get('sunset', True) is not False
        if not hidden:
            visible += 1
        pv = fr.get('parade')
        if 'parade' in fr and not (pv is True or pv is False or (isinstance(pv, str) and pv.split(':')[0] in PARADE_KINDS and pv.split(':')[1:] in ([], ['behind']))):
            c.err('%s: parade' % w, 'true/false или вид парада: %s (можно с «:behind» — пролёт за зданием)' % ', '.join(PARADE_KINDS))
        if pv:
            if hidden:
                c.err(w, 'парад на скрытом кадре')
            else:
                parade.append(i + 1)
        # координаты и числа
        cr = fr['crop']
        if c.numbers(cr, '%s: crop' % w, 4, 0, 1) and not (cr[0] < cr[2] and cr[1] < cr[3]):
            c.err('%s: crop' % w, 'обрезка [x0, y0, x1, y1]: x0 должен быть меньше x1, y0 — меньше y1')
        if fr['flag'] is not None:
            if c.numbers(fr['flag'], '%s: flag' % w, 4, 0, 1) and (fr['flag'][0] + fr['flag'][2] > 1.0001 or fr['flag'][1] + fr['flag'][3] > 1.0001):
                c.err('%s: flag' % w, 'флаг [x, y, ширина, высота] выходит за кадр')
        nerr0 = len(c.errors)
        if 'ambient' in fr:       # e1.8: библиотека жизни (details.js, docs/ENGINE-LIFE.md): walkers / cars / flocks / occluders
            am = c.obj(fr['ambient'], '%s: ambient' % w, optional=('walkers', 'cars', 'flocks', 'occluders', 'lightBirds', 'roads', 'details', 'standers', 'scenes', 'persp'))
            if am:
                presets = {'walkers': ('far-pedestrians',), 'cars': ('soviet-street', 'trolley-line', 'soviet-1950s', 'watering'), 'flocks': ('pigeons', 'sky')}
                for kind in ('walkers', 'cars'):
                    for j, o in enumerate(am.get(kind, [])):
                        wo = '%s: ambient.%s[%d]' % (w, kind, j + 1)
                        oo = c.obj(o, wo, required=('preset', 'path', 'size'), optional=('n', 'bps', 'gap', 'loop', 'kinds', 'lane', 'smooth'))
                        if oo:
                            if oo['preset'] not in presets[kind]:
                                c.err(wo, 'preset: %s' % ' / '.join(presets[kind]))
                            if not isinstance(oo['path'], list) or len(oo['path']) < 2:
                                c.err(wo, 'path — список из 2+ точек [u, v] (по нарисованной дороге/тротуару)')
                            else:
                                for q in oo['path']:
                                    c.numbers(q, wo + '.path', 2, -0.2, 1.2)
                            c.numbers(oo['size'], wo + '.size', 2, 0.001, 0.08)
                            if kind == 'walkers' and max(oo['size']) > 0.03:
                                c.err(wo + '.size', 'люди только мелкие и далёкие (рост ≤ 0,03 высоты кадра) — правило Нарека 07.10.2026')
                            if 'n' in oo:
                                c.number(oo['n'], wo + '.n', 1, 8)
                for j, o in enumerate(am.get('flocks', [])):
                    wo = '%s: ambient.flocks[%d]' % (w, j + 1)
                    oo = c.obj(o, wo, required=('preset',), optional=('at', 'band', 'size', 'n', 'rest', 'fly', 'radius', 'every', 'night'))
                    if oo:
                        if 'night' in oo and oo['night'] is not False:   # e1.24 (s20): только false — ночью голубей нет
                            c.err(wo + '.night', 'только false (ночью голубей нет) или не задавать')
                        if oo['preset'] not in presets['flocks']:
                            c.err(wo, 'preset: pigeons / sky')
                        elif oo['preset'] == 'pigeons':
                            if 'at' not in oo or 'size' not in oo:
                                c.err(wo, 'pigeons: нужны at [u, v] и size')
                            else:
                                c.numbers(oo['at'], wo + '.at', 2, 0, 1)
                        elif 'band' not in oo:
                            c.err(wo, 'sky: нужна band [v0, v1]')
                        else:
                            c.numbers(oo['band'], wo + '.band', 2, 0, 1)
                        if 'n' in oo:
                            c.number(oo['n'], wo + '.n', 1, 30)
                for j, o in enumerate(am.get('occluders', [])):
                    wo = '%s: ambient.occluders[%d]' % (w, j + 1)
                    oo = c.obj(o, wo, required=('poly', 'base'), optional=('bld',))
                    if oo:
                        for q in oo['poly']:
                            c.numbers(q, wo + '.poly', 2, -0.2, 1.2)
                        c.number(oo['base'], wo + '.base', 0, 1.2)
                for j, q in enumerate(am.get('roads', [])):   # e1.10: маска проезжей части — многоугольники по нарисованной дороге
                    if not isinstance(q, list) or len(q) < 3:
                        c.err('%s: ambient.roads[%d]' % (w, j + 1), 'многоугольник [[u, v], …] из 3+ точек')
                    else:
                        for pt in q:
                            c.numbers(pt, '%s: ambient.roads[%d]' % (w, j + 1), 2, -0.3, 1.3)
                for key, sub in (('standers', 'spots'), ('scenes', 'items')):   # e1.11: стоящие люди и сценки (спрайты из Gemini)
                    if key in am:
                        o = c.obj(am[key], '%s: ambient.%s' % (w, key), required=(sub,), optional=('size',))
                        if o:
                            for q in o[sub]:
                                if not (isinstance(q, list) and len(q) >= 2 and is_num(q[0]) and is_num(q[1])):
                                    c.err('%s: ambient.%s.%s' % (w, key, sub), '[u, v, вид, ±1 — куда смотрит]')
                            if 'size' in o:
                                c.number(o['size'], '%s: ambient.%s.size' % (w, key), 0.001, 0.03)
                            for q in o[sub]:   # e1.13: люди и сценки — не на проезжей части (на G сценка стояла на пути машин)
                                if isinstance(q, list) and len(q) >= 2 and is_num(q[0]) and is_num(q[1]) and any(in_poly(q[0], q[1], r) for r in am.get('roads', [])):
                                    c.err('%s: ambient.%s' % (w, key), 'точка [%.3f, %.3f] — на проезжей части (маска ambient.roads): поставьте на тротуар' % (q[0], q[1]))
                if 'persp' in am:   # e1.13: [[v, длина машины в долях высоты кадра], …] по возрастанию v — машины крупнее ближе к зрителю
                    if not (isinstance(am['persp'], list) and len(am['persp']) >= 2):
                        c.err('%s: ambient.persp' % w, 'список [[v, длина], …] из 2+ точек')
                    else:
                        for q in am['persp']:
                            c.numbers(q, '%s: ambient.persp' % w, 2, 0, 1)
                if 'details' in am:   # e1.10: мелочи для крупных планов (details.js drawDetails)
                    wd = '%s: ambient.details' % w
                    dd = c.obj(am['details'], wd, optional=('perches', 'sparrows', 'leaves', 'swallows', 'glint', 'dapple', 'motes', 'glows', 'flakes'))
                    if dd:
                        spec = {'perches': (('spots',), ('n', 'size', 'bld')), 'sparrows': (('ledges',), ('n', 'size', 'bld')),
                                'leaves': (('areas',), ('n', 'fall', 'size')), 'swallows': (('band',), ('n', 'size', 'every')), 'glint': (('poly',), ('every', 'k', 'bld')),
                                'dapple': (('areas',), ('n', 'size')), 'motes': (('beam',), ('width', 'n')),
                                'glows': (('items',), ()), 'flakes': (('area',), ('n', 'size', 'speed'))}   # e1.38: огни всегда, редкие снежинки
                        for k, (req, opt) in spec.items():
                            if k in dd:
                                o = c.obj(dd[k], '%s.%s' % (wd, k), required=req, optional=opt)
                                if o:
                                    lst = o[req[0]]
                                    if not isinstance(lst, list) or not lst:
                                        c.err('%s.%s.%s' % (wd, k, req[0]), 'непустой список')
                        if 'perches' in dd and isinstance(dd['perches'], dict):
                            for q in dd['perches'].get('spots', []):
                                c.numbers(q, wd + '.perches.spots', 2, 0, 1)
                        if 'sparrows' in dd and isinstance(dd['sparrows'], dict):
                            for q in dd['sparrows'].get('ledges', []):
                                if not (isinstance(q, list) and len(q) in (4, 5) and all(is_num(x) for x in q)):
                                    c.err(wd + '.sparrows.ledges', 'карниз [u1, v1, u2, v2] или [u1, v1, u2, v2, 1] (1 — на слое здания)')
                if am.get('cars') and not c.errors_since(nerr0):
                    if not am.get('roads'):
                        c.err('%s: ambient.cars' % w, 'машины без маски дорог: нужна ambient.roads (нет честной дороги в кадре — машин нет; правило Нарека)')
                    else:
                        for j, (frac, off, n) in enumerate(road_coverage(am)):
                            if off > 0:
                                c.err('%s: ambient.cars[%d].path' % (w, j + 1), 'путь машины заходит на тротуар: %.1f%% точек вне дороги и не за перекрытием (нужно 0; tools/check_roads.py --overlay)' % (off * 100))
                            elif frac < ROAD_MIN:
                                c.err('%s: ambient.cars[%d].path' % (w, j + 1), 'путь машины вне дороги: внутри маски ambient.roads (или за перекрытием) %.1f%% точек, нужно ≥ %d%% (tools/check_roads.py рисует оверлей)' % (frac * 100, ROAD_MIN * 100))
        if 'skyBirds' in fr:      # e1.8: false — без трёх одиночных птиц движка (у кадра свои стаи)
            c.boolean(fr['skyBirds'], '%s: skyBirds' % w)
        if 'motionVideo' in fr:   # e1.13: синемаграф (tools/cinemagraph.py): {src, mask, on, hideLife}
            mvo = c.obj(fr['motionVideo'], '%s: motionVideo' % w, required=('mask',), optional=('src', 'on', 'hideLife', 'depth', 'cars', 'clips'))
            if mvo is not None:   # e1.16: clips [{src, cars}] (Flow: первый = последний кадр) или старое src
                if not mvo.get('src') and not mvo.get('clips'):
                    c.err('%s: motionVideo' % w, 'нужно src или clips [{src, cars}]')
                for j, cl in enumerate(mvo.get('clips') or []):   # e1.17: time day|night, speed (вшито в файл), rate (множитель движку)
                    clo = c.obj(cl, '%s: motionVideo.clips[%d]' % (w, j + 1), required=('src',), optional=('cars', 'time', 'speed', 'rate'))
                    if clo is not None and clo.get('time', 'day') not in ('day', 'night'):
                        c.err('%s: motionVideo.clips[%d].time' % (w, j + 1), 'только "day" или "night"')
        if 'nightWins' in fr:     # e1.12: true — окна других зданий (win2 из маски Gemini) горят и ночью с ночной картинкой
            c.boolean(fr['nightWins'], '%s: nightWins' % w)
        if 'snowMask' in fr:      # e1.25 (s22): маска снега кадра <имя>_snow.webp (из зимнего варианта Gemini)
            c.boolean(fr['snowMask'], '%s: snowMask' % w)
        if 'sway' in fr:          # e1.26 (s23): поля качания крон кадра <имя>_sway.png (tests/lenin/source/s23/sway23.py)
            c.boolean(fr['sway'], '%s: sway' % w)
        if 'depthRaw' in fr:      # e1.5: карта глубины кадра без растяжки контраста (значения файла = глубина в шейдере)
            c.boolean(fr['depthRaw'], '%s: depthRaw' % w)
        if 'poses' in fr:         # e1.44: позы фигур рисунка {layer, actors:[{rect, srcs, every, fade, night, order}]}
            po = c.obj(fr['poses'], '%s: poses' % w, required=('actors',), optional=('layer', 'tone', 'tap'))   # e1.53: tone, tap
            if po:
                if 'tone' in po:   # e1.53: {night, sunset: vid_*_tone.png, scale}
                    to = c.obj(po['tone'], '%s: poses.tone' % w, required=(), optional=('night', 'sunset', 'scale', 'note'))
                    if to:
                        for q in ('night', 'sunset'):
                            if q in to:
                                if not (isinstance(to[q], str) and to[q].startswith('vid_') and to[q].endswith('_tone.png')): c.err('%s: poses.tone.%s' % (w, q), 'карта vid_*_tone.png')
                                elif isinstance(b.get('framesDir'), str): c.file(posixpath.join(b['framesDir'], to[q]), '%s: poses.tone.%s' % (w, q), 'карта')
                        if 'scale' in to: c.number(to['scale'], '%s: poses.tone.scale' % w, 1, 255)
                if 'tap' in po:   # e1.53: {set, hit:[u0,v0,u1,v1]}
                    tp = c.obj(po['tap'], '%s: poses.tap' % w, required=('set', 'hit'), optional=('note',))
                    if tp:
                        if c.numbers(tp['hit'], '%s: poses.tap.hit' % w, 4, 0, 1) and not (tp['hit'][0] < tp['hit'][2] and tp['hit'][1] < tp['hit'][3]): c.err('%s: poses.tap.hit' % w, '[u0, v0, u1, v1]')
                        if not any(isinstance(a, dict) and a.get('set') == tp['set'] and a.get('tap') for a in po.get('actors') or []): c.err('%s: poses.tap' % w, 'в наборе нет ролика с tap: true')
                if po.get('layer', 'bld') not in ('bld', 'bg'):
                    c.err('%s: poses.layer' % w, 'bld или bg')
                acts = po.get('actors')
                if not isinstance(acts, list) or not acts:
                    c.err('%s: poses.actors' % w, 'непустой список актёров')
                else:
                    for j, a in enumerate(acts):
                        wa = '%s: poses.actors[%d]' % (w, j + 1)
                        ao = c.obj(a, wa, required=('rect',), optional=('srcs', 'every', 'fade', 'night', 'order', 'note', 'video', 'mask', 'wx', 'hours', 'set', 'tap', 'tone'))   # e1.53: set — набор роликов, tap — ролик тапа   # e1.49: video/mask — живое место Veo, wx — погодная версия; e1.52: hours
                        if ao and 'tone' in ao:   # e1.64: false — погодная поза НЕ пишется тоном в закат и ночь (ночью — ночной рисунок)
                            c.boolean(ao['tone'], wa + '.tone')
                            if not ao.get('wx') or ao.get('wx') == 'after': c.err(wa + '.tone', 'tone — только у погодной позы (wx rain / snow / true)')
                        if ao and ('set' in ao or 'tap' in ao):   # e1.53
                            if not (isinstance(ao.get('set'), str) and ao['set'] and 'video' in ao): c.err(wa + '.set', 'set — имя набора, только у видео-актёра')
                            if 'tap' in ao: c.boolean(ao['tap'], wa + '.tap')
                        if ao and 'hours' in ao:   # e1.52: часы зрителя [ч0, ч1) (через полночь — ч0 > ч1)
                            c.numbers(ao['hours'], wa + '.hours', 2, 0, 24)
                        if not ao:
                            continue
                        if c.numbers(ao['rect'], wa + '.rect', 4, 0, 1) and not (ao['rect'][0] < ao['rect'][2] and ao['rect'][1] < ao['rect'][3]):
                            c.err(wa + '.rect', '[u0, v0, u1, v1]: u0 < u1, v0 < v1')
                        if 'video' in ao:   # e1.49
                            if not (isinstance(ao['video'], str) and ao['video'].startswith('vid_') and ao['video'].endswith('.mp4')):
                                c.err(wa + '.video', 'видео vid_*.mp4')
                            elif isinstance(b.get('framesDir'), str):
                                c.file(posixpath.join(b['framesDir'], ao['video']), wa + '.video', 'видео')
                            if not (isinstance(ao.get('mask'), str) and ao['mask'].startswith('vid_') and ao['mask'].endswith('_mask.png')):
                                c.err(wa + '.mask', 'у видео нужна маска vid_*_mask.png')
                            continue
                        if 'wx' in ao and ao['wx'] not in (True, False, 'rain', 'snow', 'after'):   # e1.50: своя версия для дождя / снега
                            c.err(wa + '.wx', 'true, false, "rain" или "snow"')
                        if not (isinstance(ao.get('srcs'), list) and ao['srcs'] and all(s is None or (isinstance(s, str) and s.startswith('show_') and s.endswith('.png')) for s in ao.get('srcs') or [])):
                            c.err(wa + '.srcs', 'список картинок show_*.png (null — поза самого рисунка)')
                        if 'every' in ao:
                            c.numbers(ao['every'], wa + '.every', 2, 0.1, 60)
                        if 'fade' in ao:
                            c.number(ao['fade'], wa + '.fade', 0, 5)
        if 'showVideo' in fr:     # e1.50: видео-шоу кадра {rect, video, mask, layer, t:[с0,с1], fade:[вход,выход]}
            sv = c.obj(fr['showVideo'], '%s: showVideo' % w, required=('rect', 'video', 'mask'), optional=('layer', 't', 'fade', 'diff', 'note', 'keep', 'eraseV'))
            if sv:
                if c.numbers(sv['rect'], '%s: showVideo.rect' % w, 4, 0, 1) and not (sv['rect'][0] < sv['rect'][2] and sv['rect'][1] < sv['rect'][3]):
                    c.err('%s: showVideo.rect' % w, '[u0, v0, u1, v1]: u0 < u1, v0 < v1')
                for key, suf in (('video', '.mp4'), ('mask', '_mask.png')):
                    if not (isinstance(sv[key], str) and sv[key].startswith('vid_') and sv[key].endswith(suf)):
                        c.err('%s: showVideo.%s' % (w, key), 'файл vid_*' + suf)
                    elif isinstance(b.get('framesDir'), str):
                        c.file(posixpath.join(b['framesDir'], sv[key]), '%s: showVideo.%s' % (w, key), 'файл')
                if sv.get('layer', 'bld') not in ('bld', 'bg'):
                    c.err('%s: showVideo.layer' % w, 'bld или bg')
                if 't' in sv:
                    c.numbers(sv['t'], '%s: showVideo.t' % w, 2, 0, 600)
                if 'fade' in sv:
                    c.numbers(sv['fade'], '%s: showVideo.fade' % w, 2, 0, 10)
                if 'eraseV' in sv:   # e1.52: стирание здания по подложке — только выше этой доли кадра (горизонт подложки)
                    c.number(sv['eraseV'], '%s: showVideo.eraseV' % w, 0, 1)
                if 'keep' in sv:   # e1.52: здание не стирается по подложке (только с diff у слоя здания)
                    c.boolean(sv['keep'], '%s: showVideo.keep' % w)
                    if sv['keep'] and (sv.get('layer', 'bld') != 'bld' or 'diff' not in sv): c.err('%s: showVideo.keep' % w, 'keep — только у слоя здания с diff')
                if 'diff' in sv:   # e1.50: [lo, hi] — разница с рисунком (0..255), с которой берётся пиксель видео
                    c.numbers(sv['diff'], '%s: showVideo.diff' % w, 2, 0, 255)
                if fr.get('parade') != 'fx':
                    c.err('%s: showVideo' % w, 'видео-шоу только у кадра с "parade": "fx"')
        if 'leafFly' in fr:       # e1.47: листья на ветру (рисунки Gemini) {srcs, from:[[u0,v0,u1,v1]…], n:[тихо,буря], h, drift, fall}
            lf = c.obj(fr['leafFly'], '%s: leafFly' % w, required=('srcs', 'from'), optional=('n', 'h', 'drift', 'fall', 'note'))
            if lf:
                if not (isinstance(lf['srcs'], list) and lf['srcs'] and all(isinstance(x, str) and x.startswith('show_') and x.endswith('.png') for x in lf['srcs'])):
                    c.err('%s: leafFly.srcs' % w, 'список картинок show_*.png')
                if not (isinstance(lf['from'], list) and lf['from'] and all(isinstance(q, list) and len(q) == 4 and all(is_num(x) and -0.2 <= x <= 1.2 for x in q) for q in lf['from'])):
                    c.err('%s: leafFly.from' % w, 'список рамок [u0, v0, u1, v1] (доли кадра, можно чуть за краем)')
                if 'n' in lf: c.numbers(lf['n'], '%s: leafFly.n' % w, 2, 0, 24)
                if 'h' in lf: c.numbers(lf['h'], '%s: leafFly.h' % w, 2, 0.002, 0.08)
        if 'snowFall' in fr:      # e1.46: снегопад картинками Gemini при погоде «снег» {srcs, area, n, h:[мин,макс], speed, wind}
            sf = c.obj(fr['snowFall'], '%s: snowFall' % w, required=('srcs',), optional=('area', 'n', 'h', 'speed', 'wind'))
            if sf:
                if not (isinstance(sf['srcs'], list) and sf['srcs'] and all(isinstance(x, str) and x.startswith('show_') and x.endswith('.png') for x in sf['srcs'])):
                    c.err('%s: snowFall.srcs' % w, 'список картинок show_*.png')
                if 'area' in sf: c.numbers(sf['area'], '%s: snowFall.area' % w, 4, 0, 1)
                if 'n' in sf: c.number(sf['n'], '%s: snowFall.n' % w, 1, 80)
                if 'h' in sf: c.numbers(sf['h'], '%s: snowFall.h' % w, 2, 0.001, 0.05)
                if 'speed' in sf: c.number(sf['speed'], '%s: snowFall.speed' % w, 0.005, 0.5)
                if 'wind' in sf: c.number(sf['wind'], '%s: snowFall.wind' % w, -1, 1)
        if 'tiltK' in fr:         # e1.43: сила наклона кадра (1 — как у всех; E/F Погос-Петроса 0,2 — почти плоско, без «резины»)
            c.number(fr['tiltK'], '%s: tiltK' % w, 0.1, 1.5)
        if 'noon' in fr:          # e1.43: доля полуденной обработки кадра (look.noon), 0..1
            c.number(fr['noon'], '%s: noon' % w, 0, 1)
        if 'bldDepth' in fr:      # e1.5: здание кадра жёстко на этой глубине (0 — далеко, 1 — близко)
            c.number(fr['bldDepth'], '%s: bldDepth' % w, 0, 1)
        if 'showBand' in fr:      # e1.5: полоса парада [v верх, v низ] вместо sky.band
            sb = fr['showBand']
            if c.numbers(sb, '%s: showBand' % w, 2, 0, 1) and not sb[0] < sb[1]:
                c.err('%s: showBand' % w, '[верх, низ]: верх должен быть меньше низа')
        if 'fountains' in fr:     # e1.5: фонтаны (details.js): jets [[u, v, высота, полуширина]…], glints [[u, v]…], squash
            fo = c.obj(fr['fountains'], '%s: fountains' % w, required=('jets',), optional=('glints', 'squash', 'pool', 'blue'))
            if fo:
                if not isinstance(fo['jets'], list) or not (fo['jets'] or fo.get('glints')):   # e1.38: только блики (вода в арыке) — jets []
                    c.err('%s: fountains.jets' % w, 'непустой список [u, v, высота, полуширина] (пустой — только при glints)')
                else:
                    for q in fo['jets']:
                        c.numbers(q, '%s: fountains.jets' % w, 4, 0, 1)
                for q in fo.get('glints', []):
                    c.numbers(q, '%s: fountains.glints' % w, 2, 0, 1)
                if 'squash' in fo:
                    c.number(fo['squash'], '%s: fountains.squash' % w, 0.05, 1)
        c.number(fr['cloudShadow'], '%s: cloudShadow' % w, 0, 1)
        c.number(fr['wind'], '%s: wind' % w, 0, 10)
        if 'pix' in fr:   # e1.40: живость из самого рисунка (viewer.js PIX) — сдвиг/яркость пикселей рисунка в рамке, маска из цвета рисунка
            wp = '%s: pix' % w
            if not isinstance(fr['pix'], list) or not fr['pix']:
                c.err(wp, 'должен быть непустой список деталей')
            else:
                if len(fr['pix']) > 10:
                    c.err(wp, 'не больше 10 деталей на кадр (uniform-векторы шейдера)')
                for j, it in enumerate(fr['pix']):
                    wj = '%s[%d]' % (wp, j + 1)
                    kind = it.get('kind') if isinstance(it, dict) else None
                    geo = 'seg' if kind == 'flow' else 'box'
                    o2 = c.obj(it, wj, required=('kind', geo, 'p'), optional=('key', 'lo', 'hi', 'note', 'snowOff'))   # e1.62 snowOff — в снег деталь замирает
                    if not o2:
                        continue
                    if kind not in PIX_KINDS:
                        c.err(wj + '.kind', 'неизвестный вид %r (можно: %s)' % (kind, ', '.join(PIX_KINDS)))
                    g = it[geo]
                    if not (isinstance(g, list) and len(g) == 4 and all(is_num(x) and -0.1 <= x <= 1.1 for x in g)):
                        c.err('%s.%s' % (wj, geo), 'четыре доли кадра [u0, v0, u1, v1]')
                    elif geo == 'box' and not (g[2] > g[0] and g[3] > g[1]):
                        c.err(wj + '.box', 'рамка [u0, v0, u1, v1]: u1 > u0, v1 > v0')
                    if it.get('key', 'all') not in PIX_KEYS:
                        c.err(wj + '.key', 'маска %r (можно: %s)' % (it.get('key'), ', '.join(PIX_KEYS)))
                    if 'snowOff' in it and not isinstance(it['snowOff'], bool):
                        c.err(wj + '.snowOff', 'true/false')
                    for kk in ('lo', 'hi'):
                        if kk in it and not is_num(it[kk]):
                            c.err('%s.%s' % (wj, kk), 'должно быть число')
                    if not (isinstance(it['p'], list) and 1 <= len(it['p']) <= 4 and all(is_num(x) for x in it['p'])):
                        c.err(wj + '.p', 'от 1 до 4 чисел вида')
        fxo = fr.get('fx')
        if isinstance(fxo, dict) and 'tod' in fxo:   # e1.45: шоу ведёт время суток — [[с, p], …], с по возрастанию, p 0 (день) … 2,1667 (ночь)
            K = fxo['tod']
            if not (isinstance(K, list) and len(K) >= 2 and all(isinstance(q, list) and len(q) == 2 and is_num(q[0]) and is_num(q[1]) and 0 <= q[1] <= 2.1667 for q in K)
                    and all(K[i][0] < K[i + 1][0] for i in range(len(K) - 1))):
                c.err('%s: fx.tod' % w, 'список [[секунда, p], …] (секунды по возрастанию, p от 0 — день до 2,1667 — ночь)')
        if isinstance(fxo, dict):
            for j, it in enumerate(fxo.get('items') or []):
                if isinstance(it, dict) and it.get('kind') == 'letters':   # e1.46: надпись по буквам (атласы fix11.py insc)
                    wl = '%s: fx.items[%d]' % (w, j + 1)
                    wmode = isinstance(it.get('carve'), dict) and 'time' in it['carve']   # e1.52: пишется по карте времени (insc17.py) — без клеток
                    for kk in ('rect', 'size') + (() if wmode else ('cells',)) + (() if 'carve' in it else ('dark', 'fire', 'glow')):   # e1.51: carve — резьба (атласы fix16.py insc)
                        if kk not in it: c.err(wl, 'letters: нет %s' % kk)
                    if wmode:
                        cv = it['carve']
                        if not all(isinstance(cv.get(q), str) and cv[q].startswith('show_') for q in ('groove', 'light', 'time')):
                            c.err(wl + '.carve', '{groove, light, time} — картинки show_*')
                        elif isinstance(b.get('framesDir'), str):
                            for q in ('groove', 'light', 'time'): c.file(posixpath.join(b['framesDir'], cv[q]), '%s.carve.%s' % (wl, q), 'картинка')
                        wr = c.obj(it.get('write', {}), wl + '.write', required=(), optional=('t0', 'dur', 'soft', 'front'))
                        if 'blaze' in it:   # e1.53: огонь букв
                            bz = c.obj(it['blaze'], wl + '.blaze', required=(), optional=('t0', 'rise', 'hold', 'out', 'k', 'halo'))
                            if bz:
                                for q, lo, hi in (('t0', 0, 60), ('rise', 0.1, 30), ('hold', 0, 60), ('out', 0.1, 30), ('k', 0, 3), ('halo', 0, 3)):
                                    if q in bz: c.number(bz[q], '%s.blaze.%s' % (wl, q), lo, hi)
                        if wr:
                            for q, lo, hi in (('t0', 0, 60), ('dur', 0.5, 60), ('soft', 0.001, 0.5), ('front', 0, 2)):
                                if q in wr: c.number(wr[q], '%s.write.%s' % (wl, q), lo, hi)
                    elif 'carve' in it:
                        cv = it['carve']
                        if not (isinstance(cv, dict) and all(isinstance(cv.get(q), str) and cv[q].startswith('show_') for q in ('groove', 'light', 'ember1', 'ember2'))):
                            c.err(wl + '.carve', '{groove, light, ember1, ember2} — картинки show_*')
                        elif isinstance(b.get('framesDir'), str):
                            for q in ('groove', 'light', 'ember1', 'ember2'): c.file(posixpath.join(b['framesDir'], cv[q]), '%s.carve.%s' % (wl, q), 'картинка')
                    if isinstance(it.get('cells'), list) and not all(isinstance(q, list) and len(q) == 6 and all(is_num(x) for x in q) for q in it['cells']):
                        c.err(wl + '.cells', 'список [sx, sy, w, h, dx, dy]')
                if isinstance(it, dict) and it.get('kind') == 'image':
                    if 'blend' in it and it['blend'] not in ('multiply', 'screen'):
                        c.err('%s: fx.items[%d].blend' % (w, j + 1), 'multiply или screen')
                    if 'rect' in it and not (isinstance(it['rect'], list) and len(it['rect']) == 4 and all(is_num(x) for x in it['rect']) and it['rect'][2] > it['rect'][0] and it['rect'][3] > it['rect'][1]):
                        c.err('%s: fx.items[%d].rect' % (w, j + 1), 'рамка [u0, v0, u1, v1] в долях кадра')
        sk = c.obj(fr['sky'], '%s: sky' % w, required=('ref', 'end', 'band', 'clouds'), optional=('cloudScale',))
        if sk:
            c.number(sk['ref'], '%s: sky.ref' % w, 0, 2)
            c.number(sk['end'], '%s: sky.end' % w, 0, 1)
            if c.numbers(sk['band'], '%s: sky.band' % w, 2, 0, 1) and sk['band'][0] >= sk['band'][1]:
                c.err('%s: sky.band' % w, 'полоса неба [сверху, снизу]: первое число должно быть меньше второго')
            if not (isinstance(sk['clouds'], int) and not isinstance(sk['clouds'], bool) and 0 <= sk['clouds'] <= 10):
                c.err('%s: sky.clouds' % w, 'число облаков — целое 0…10')
            if 'cloudScale' in sk:
                c.number(sk['cloudScale'], '%s: sky.cloudScale' % w, 0.05, 3)
        sn = c.obj(fr['sun'], '%s: sun' % w, required=('day', 'sunset', 'moon'), optional=('dayDrawn',))
        if sn:
            for k in ('day', 'sunset', 'moon'):
                c.numbers(sn[k], '%s: sun.%s' % (w, k), 2, -0.05, 1.05)
            if 'dayDrawn' in sn:
                c.boolean(sn['dayDrawn'], '%s: sun.dayDrawn' % w)
        if 'lawn' in fr:
            lw = fr['lawn']
            if c.numbers(lw, '%s: lawn' % w, 4, 0, 1) and not (lw[0] < lw[2] and lw[1] < lw[3]):
                c.err('%s: lawn' % w, 'газон [u0, v0, u1, v1]: u0 < u1 и v0 < v1')
        life = c.obj(fr['life'], '%s: life' % w, required=('day', 'sunset', 'night'), optional=('nightRare',))
        if life:
            if 'nightRare' in life:   # e1.21: ночью одно событие за раз, пауза [мин, макс] секунд
                if c.numbers(life['nightRare'], '%s: life.nightRare' % w, 2, 5, 600) and not life['nightRare'][0] <= life['nightRare'][1]:
                    c.err('%s: life.nightRare' % w, '[мин, макс] секунд: мин ≤ макс')
            for t in ('day', 'sunset', 'night'):
                if not isinstance(life[t], list):
                    c.err('%s: life.%s' % (w, t), 'должен быть список событий')
                    continue
                for k in life[t]:
                    if k not in kinds:
                        c.err('%s: life.%s' % (w, t), 'неизвестное событие «%s» (есть: %s)' % (k, ', '.join(sorted(kinds))))
        if 'figures' in fr:   # e1.22: мелкие фигуры рисунка чуть движутся на месте (маска <кадр>_fig.png рядом с картинками кадра)
            fo = c.obj(fr['figures'], '%s: figures' % w, required=('items',))
            if fo:
                its = fo['items']
                if not isinstance(its, list) or not (1 <= len(its) <= FIG_MAX):
                    c.err('%s: figures.items' % w, 'список из 1…%d фигур [u0, v0, u1, v1, тип, сторона(, 1 — на слое здания(, множитель движения))]' % FIG_MAX)
                else:
                    for j, it in enumerate(its):
                        wj = '%s: figures.items[%d]' % (w, j + 1)
                        if not isinstance(it, list) or len(it) not in (6, 7, 8):
                            c.err(wj, '[u0, v0, u1, v1, тип, сторона(, 1 — на слое здания(, множитель движения))]'); continue
                        if c.numbers(it[:4], wj, 4, 0, 1) and not (it[0] < it[2] and it[1] < it[3] and it[2] - it[0] < 0.5 and it[3] - it[1] < 0.5):
                            c.err(wj, 'рамка: u0 < u1, v0 < v1, не больше половины кадра')
                        if it[4] not in FIG_TYPES:
                            c.err(wj, 'тип «%s» неизвестен (есть: %s)' % (it[4], ', '.join(FIG_TYPES)))
                        if it[5] not in (1, -1):
                            c.err(wj, 'сторона: 1 (смотрит вправо) или -1 (влево)')
                        if len(it) >= 7 and it[6] not in (0, 1):
                            c.err(wj, 'седьмое число: 1 — фигура на слое здания, 0 — на земле')
                        if len(it) == 8 and not (isinstance(it[7], (int, float)) and not isinstance(it[7], bool) and 0.2 <= it[7] <= 6):   # e1.23 (s19)
                            c.err(wj, 'восьмое число — множитель движения фигуры 0,2…6 (маска фигуры должна быть шире на столько же)')
                if not hidden and isinstance(b.get('framesDir'), str):
                    pm = '%s/%s_fig.png' % (posixpath.normpath(posixpath.join(bdir, b['framesDir'])), nm)
                    if not (Path(site) / pm).exists():
                        c.err(w, 'нет маски фигур %s (tests/lenin/source/s18/build_figures.py)' % pm)
        if 'closeUp' in fr:
            cu = c.obj(fr['closeUp'], '%s: closeUp' % w, optional=('glints', 'perch', 'mast', 'banner'))
            if cu:
                if 'glints' in cu:
                    c.boolean(cu['glints'], '%s: closeUp.glints' % w)
                if 'perch' in cu:
                    if not isinstance(cu['perch'], list) or not cu['perch']:
                        c.err('%s: closeUp.perch' % w, 'кромка крыши — непустой список точек [u, v]')
                    else:
                        for j, p in enumerate(cu['perch']):
                            c.numbers(p, '%s: closeUp.perch[%d]' % (w, j + 1), 2, 0, 1)
                if 'mast' in cu:
                    c.numbers(cu['mast'], '%s: closeUp.mast' % w, 4, 0, 1)
                if 'banner' in cu:   # знамя на фасаде (показ banner): [u середины, v карниза, v низа, полуширина по u]
                    c.numbers(cu['banner'], '%s: closeUp.banner' % w, 4, 0, 1)
                    if isinstance(cu['banner'], list) and len(cu['banner']) == 4 and all(isinstance(x, (int, float)) for x in cu['banner']) and cu['banner'][2] <= cu['banner'][1]:
                        c.err('%s: closeUp.banner' % w, 'низ знамени должен быть ниже карниза (третье число больше второго)')
        if 'wx' in fr:   # e1.48: погода кадра — k: [пасмурно, туман, мокро, снег на земле] множители 0..1, particles: частицы дождя/снега
            wo = c.obj(fr['wx'], '%s: wx' % w, required=(), optional=('k', 'particles', 'note'))
            if wo:
                if 'k' in wo:
                    c.numbers(wo['k'], '%s: wx.k' % w, 4, 0, 1)
                if 'particles' in wo:
                    c.boolean(wo['particles'], '%s: wx.particles' % w)
        hs = fr['hotspots']
        if not isinstance(hs, list):
            c.err('%s: hotspots' % w, 'должен быть список точек-подсказок')
        else:
            for j, h in enumerate(hs):
                hw = '%s: точка-подсказка %d' % (w, j + 1)
                h = c.obj(h, hw, required=('key', 'layer', 'u', 'v'), optional=('depth', 'r'))
                if not h:
                    continue
                if h['key'] not in facts:
                    c.err(hw, 'факта «%s» нет в facts' % h['key'])
                if h['layer'] not in ('building', 'bg'):
                    c.err(hw, 'layer должен быть "building" или "bg", а не %r' % (h['layer'],))
                c.number(h['u'], hw + ': u', 0, 1)
                c.number(h['v'], hw + ': v', 0, 1)
                if 'r' in h:   # e1.13: полуоси обводки (доли ширины и высоты кадра)
                    c.numbers(h['r'], hw + ': r', 2, 0.005, 0.5)
                if 'depth' in h:
                    c.number(h['depth'], hw + ': depth', 0, 1)
        for key in ('nightLamps', 'lamps'):
            lst = fr[key]
            if not isinstance(lst, list):
                c.err('%s: %s' % (w, key), 'должен быть список фонарей [u лампы, v лампы, u основания, v основания]')
                continue
            for j, l in enumerate(lst):
                c.numbers(l, '%s: %s[%d]' % (w, key, j + 1), 4, 0, 1)
        c.number(fr['nightHalo'], '%s: nightHalo' % w, 0, 3)
        if not has_night and fr['nightLamps']:
            c.err('%s: nightLamps' % w, 'фонари ночной картинки заданы, а ночной картинки у кадра нет (night: false) — они не используются, уберите их')
        # картинки: нужны только видимым кадрам
        if not hidden and isinstance(b.get('framesDir'), str):
            base = posixpath.normpath(posixpath.join(bdir, b['framesDir']))
            need = [('', 'дневной картинки'), ('_depth', 'карты глубины'), ('_bg', 'картинки фона'), ('_building', 'картинки здания'),
                    ('_env', 'карты окружения'), ('_win2', 'карты окон')]
            if has_sunset:
                need.append(('_sunset', 'картинки заката'))
            if has_night:
                need.append(('_night', 'ночной картинки'))
            if fr.get('sway') is True:
                need.append(('_sway.png', 'полей качания крон'))
            for suf, what in need:
                p = '%s/%s%s' % (base, nm, suf) + ('' if suf.endswith('.png') else '.webp')
                if not (Path(site) / p).exists():
                    c.err(w, 'нет %s %s' % (what, p) + ('' if suf not in ('_sunset', '_night') else ' (если её нет намеренно — "%s": false у кадра)' % suf[1:]))
    if visible == 0:
        c.err('frames', 'все кадры скрыты — нечего показывать')
    # e1.31: postcard.show — кадр должен быть видимым и с парадом, секунда — внутри длительности показа этого вида
    sh = (b.get('postcard') or {}).get('show') if isinstance(b.get('postcard'), dict) else None
    if isinstance(sh, dict):
        vis = [f for f in frames if isinstance(f, dict) and not f.get('hidden')]
        for where, v in (('postcard.show', sh), ('postcard.show.night', sh.get('night'))):
            if not isinstance(v, dict) or not isinstance(v.get('frame'), int) or isinstance(v.get('frame'), bool) or not is_num(v.get('t')):
                continue
            if not 0 <= v['frame'] < len(vis):
                c.err(where + '.frame', 'кадра %d нет среди видимых (их %d, нумерация с 0)' % (v['frame'], len(vis)))
                continue
            pv = vis[v['frame']].get('parade')
            if not pv:
                c.err(where + '.frame', 'на кадре %d нет парада (parade) — снимать нечего' % v['frame'])
                continue
            kind = 'planes' if pv is True else str(pv).split(':')[0]
            dur = PARADE_SECONDS.get(kind, 11)
            if v['t'] > dur:
                c.err(where + '.t', 'секунда %s позже конца показа «%s» (%s с)' % (v['t'], kind, dur))
        fm = sh.get('frames')
        if isinstance(fm, dict):
            for k, v in fm.items():
                if not re.fullmatch(r'\d+', str(k)) or not isinstance(v, dict):
                    continue
                w, i = 'postcard.show.frames.%s' % k, int(k)
                if not 0 <= i < len(vis):
                    c.err(w, 'кадра %d нет среди видимых (их %d, нумерация с 0)' % (i, len(vis)))
                    continue
                pv = vis[i].get('parade')
                if not pv:
                    c.err(w, 'на кадре %d нет парада (parade) — снимать нечего' % i)
                    continue
                kind = 'planes' if pv is True else str(pv).split(':')[0]
                dur = PARADE_SECONDS.get(kind, 11)
                for kk in ('t', 'night'):
                    if is_num(v.get(kk)) and v[kk] > dur:
                        c.err(w + '.' + kk, 'секунда %s позже конца показа «%s» (%s с)' % (v[kk], kind, dur))

    # --- tuning: переопределение чисел движка ---
    if 'tuning' in b:
        check_tuning(c, b['tuning'])
    # --- live / card: тестовое здание, переведённое в живые (tools/publish_building.py) ---
    if 'live' in b:
        lv = b['live']
        if not isinstance(lv, dict):
            c.err('live', 'должен быть объект')
        else:
            if c.string(lv.get('slug'), 'live.slug') and not re.fullmatch(r'[a-z0-9][a-z0-9-]*', lv['slug']):
                c.err('live.slug', 'адрес здания — латиница, цифры и дефис (например lenin)')
            if not isinstance(lv.get('meta', {}), dict):
                c.err('live.meta', 'должен быть объект')
            elif 'url' in lv.get('meta', {}) and not str(lv['meta']['url']).startswith('https://'):
                c.err('live.meta.url', 'адрес должен начинаться с https://')
    if 'card' in b:
        cd = c.obj(b['card'], 'card', required=('eyebrow', 'meta', 'image'), optional=('title', 'history', 'stack', 'sheet'))
        if cd:
            c.i18n(cd['eyebrow'], 'card.eyebrow')
            c.i18n(cd['meta'], 'card.meta')
            if 'title' in cd:
                c.i18n(cd['title'], 'card.title')
            c.string(cd['image'], 'card.image')
            if 'history' in cd:
                c.string(cd['history'], 'card.history', allow_none=True)
            if 'sheet' in cd:
                c.string(cd['sheet'], 'card.sheet')   # лист стопки главной, 480×600: assets/hub-sheets/<slug>.webp
            if 'stack' in cd and cd['stack'] not in ('a', 'b', 'c', 'd'):
                c.err('card.stack', 'место в стопке главной: a, b, c или d (sc-a … sc-d в hub.css)')
    return c.errors


def flat_defaults():
    return json.loads((ENGINE / 'config.json').read_text(encoding='utf-8'))


def check_tuning(c, tuning, defaults=None, path='tuning'):
    """tuning: любое число из engine/config.json можно переопределить в настройках здания (тот же вид: число, список, вложенный объект)."""
    defaults = flat_defaults() if defaults is None else defaults
    if not isinstance(tuning, dict):
        c.err(path, 'должен быть объект')
        return
    for k, v in tuning.items():
        w = '%s.%s' % (path, k)
        if k not in defaults:
            c.err(w, 'такого числа нет в движке (engine/config.json); допустимы: %s' % ', '.join(sorted(defaults)))
            continue
        d = defaults[k]
        if isinstance(d, dict):
            check_tuning(c, v, d, w)
        elif isinstance(d, list):
            if not (isinstance(v, list) and len(v) == len(d) and all(is_num(x) == is_num(y) for x, y in zip(v, d))):
                c.err(w, 'должен быть список той же длины (%d) и того же вида, что у движка: %s' % (len(d), json.dumps(d)))
        elif isinstance(d, bool):
            c.boolean(v, w)
        elif is_num(d):
            c.number(v, w)
        elif isinstance(d, str):
            c.string(v, w)
        else:
            c.err(w, 'это значение нельзя переопределить')
