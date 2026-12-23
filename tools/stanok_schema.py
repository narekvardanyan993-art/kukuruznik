"""Схема building.json format 2 для движка e2 (docs/STANOK.md §2.3, гейт G8).
Единственный источник ключей — e2/effects.schema.json. Здесь: проверка, умолчания, список файлов кадра.
Ошибка настроек = ГРОМКАЯ остановка: SystemExit с первой строкой «ОШИБКА building.json: …» по-русски, на диск ничего не пишется.

  from stanok_schema import resolve
  cfg, files = resolve(building_dict, frames_dir)     # cfg — проверенные настройки с умолчаниями (уходят в страницу), files — имена файлов кадров
"""
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / 'e2' / 'effects.schema.json'
LANGS = ('hy', 'ru', 'en')
SKY_MIN = 0.2          # кадр «с небом»: небо кончается ниже 20 % высоты (sky.end ≥ 0.2)


def load_schema(path=None):
    return json.loads(Path(path or SCHEMA_PATH).read_text(encoding='utf-8'))


def fail(msg):
    raise SystemExit('ОШИБКА building.json: ' + msg)


_DRAFT = None           # список замечаний черновика (resolve_draft) или None — обычная строгая проверка


def soft(msg):
    """Правило ПОЛНОТЫ здания (переводы подписи, солнце кадра, две изюминки, варианты героя в непогоду): у готового здания — ошибка,
    у здания в работе (resolve_draft: рисунки и герои ещё делаются) — замечание «до сборки осталось». Типы и ключи строги всегда."""
    if _DRAFT is None:
        fail(msg)
    _DRAFT.append(msg)


def resolve_draft(b, frames_dir=None, schema=None):
    """Проверка настроек здания В РАБОТЕ (шаги actor, show, config до первой полной сборки): неизвестные ключи, типы и диапазоны —
    ошибка, как всегда; правила полноты — список замечаний. Возвращает (cfg, files, замечания). Сборка (stanok build) — всегда строгая."""
    global _DRAFT
    _DRAFT = []
    try:
        out, files = resolve(b, frames_dir, schema)
        return out, files, list(_DRAFT)
    finally:
        _DRAFT = None


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _known(keys):
    return 'Есть: ' + ', '.join(sorted(keys)) + '.'


def _check_keys(obj, spec, where):
    """Неизвестный ключ — ошибка (STANOK_BREAK=schema-unknown выключает проверку: это красный случай самопроверки G8)."""
    if os.environ.get('STANOK_BREAK') == 'schema-unknown':
        return
    for k in obj:
        if k not in spec:
            fail('%s — ключа «%s» нет в схеме. %s' % (where, k, _known(spec)))


def _value(v, s, where, kind=None):
    """Проверяет значение v по описанию s; возвращает значение с подставленными умолчаниями."""
    t = s['type']
    if t == 'any':
        return v
    if t == 'const':
        if v != s['value']:
            fail('%s должно быть %r, а здесь %r' % (where, s['value'], v))
        return v
    if t in ('string', 'slug', 'name'):
        if not isinstance(v, str) or not v:
            fail('%s — нужна непустая строка, а здесь %r' % (where, v))
        if t != 'string' and not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', v):
            fail('%s — только латиница, цифры, «-» и «_», а здесь %r' % (where, v))
        return v
    if t == 'strings':
        if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
            fail('%s — нужен список строк' % where)
        return v
    if t == 'bool':
        if not isinstance(v, bool):
            fail('%s — нужно true или false, а здесь %r' % (where, v))
        return v
    if t == 'number':
        if not _is_num(v):
            fail('%s — нужно число, а здесь %r' % (where, v))
        if ('min' in s and v < s['min']) or ('max' in s and v > s['max']):
            fail('%s = %r вне диапазона %s…%s' % (where, v, s.get('min', '−∞'), s.get('max', '+∞')))
        return v
    if t == 'enum':
        if v not in s['values']:
            fail('%s = %r; можно: %s' % (where, v, ', '.join(s['values'])))
        return v
    if t == 'vec':
        if not isinstance(v, list) or len(v) != s['n'] or any(not _is_num(x) for x in v):
            fail('%s — нужен список из %d чисел, а здесь %r' % (where, s['n'], v))
        for x in v:
            if ('min' in s and x < s['min']) or ('max' in s and x > s['max']):
                fail('%s: число %r вне диапазона %s…%s' % (where, x, s.get('min'), s.get('max')))
        return v
    if t == 'rect':
        if not isinstance(v, list) or len(v) != 4 or any(not _is_num(x) for x in v) or not (0 <= v[0] < v[2] <= 1 and 0 <= v[1] < v[3] <= 1):
            fail('%s — нужен прямоугольник [x0, y0, x1, y1] в долях кадра (0…1), а здесь %r' % (where, v))
        return v
    if t == 'rects':
        if not isinstance(v, list):
            fail('%s — нужен список прямоугольников [[x0, y0, x1, y1], …], а здесь %r' % (where, v))
        return [_value(r, {'type': 'rect'}, '%s[%d]' % (where, i)) for i, r in enumerate(v)]
    if t == 'frameSize':
        if not isinstance(v, list) or len(v) != 2 or any(not isinstance(x, int) or isinstance(x, bool) or x < 64 for x in v):
            fail('%s — нужен размер кадра [ширина, высота] в пикселях, а здесь %r' % (where, v))
        if abs(v[0] / v[1] - 9 / 16) > 0.01 * 9 / 16:
            fail('%s = %r — кадры только вертикальные 9:16 (например [768, 1365])' % (where, v))
        return v
    if t == 'i18n':
        if not isinstance(v, dict) or any(k in v and (not isinstance(v[k], str) or not v[k]) for k in LANGS):
            fail('%s — нужны строки на трёх языках: hy, ru, en' % where)
        if any(l not in v for l in LANGS):
            soft('%s — нужны строки на трёх языках: hy, ru, en' % where)
        _check_keys(v, dict.fromkeys(LANGS), where)
        return v
    if t == 'sun':
        if v is None:
            return None
        if not isinstance(v, dict):
            fail('%s — нужно {"day": [u, v], "sunset": [u, v], "moon": [u, v]} или null' % where)
        _check_keys(v, dict.fromkeys(('day', 'sunset', 'moon')), where)
        for k in ('day', 'sunset', 'moon'):
            p = v.get(k)
            if not isinstance(p, list) or len(p) != 2 or any(not _is_num(x) or x < 0 or x > 1 for x in p):
                fail('%s.%s — нужна точка [u, v] в долях кадра, а здесь %r' % (where, k, p))
        return v
    if t == 'actors':
        return _actors(v, where)
    if t == 'windZones':
        return _wind_zones(v, where)
    if t == 'hotspots':
        return _hotspots(v, where)
    if t == 'inscriptions':
        return _inscriptions(v, where)
    if t == 'sale':
        return _sale(v, where)
    if t == 'postcard':
        return _postcard(v, where)
    if t == 'object':
        if v is False and s.get('orFalse'):
            return False
        if not isinstance(v, dict):
            fail('%s — нужен блок { … }%s, а здесь %r' % (where, ' или false' if s.get('orFalse') else '', v))
        return _object(v, s['keys'], where, kind)
    fail('схема: неизвестный тип «%s» у %s (e2/effects.schema.json)' % (t, where))


WIND_ZONE_KEYS = ('box', 'kind', 'exclude', 'amp', 'flutter', 'root', 'pick', 'night', 'note')
WIND_ZONE_KINDS = ('tree', 'bush', 'grass', 'cloth', 'awning')


def _wind_zones(v, where):
    """effects.wind.zones (docs/STANOK.md §4.3.1): зоны ветра кадра — порода, прямоугольник, необязательные amp / flutter / root / pick."""
    if not isinstance(v, list):
        fail('%s — нужен список зон [{"box": [x0, y0, x1, y1], "kind": "tree"}, …], а здесь %r' % (where, v))
    out = []
    for i, z in enumerate(v):
        w = '%s[%d]' % (where, i)
        if not isinstance(z, dict):
            fail('%s — нужна зона {"box": …, "kind": …}, а здесь %r' % (w, z))
        _check_keys(z, dict.fromkeys(WIND_ZONE_KEYS), w)
        if 'box' not in z:
            fail('%s.box — у зоны нет прямоугольника' % w)
        q = {'box': _value(z['box'], {'type': 'rect'}, w + '.box'), 'kind': _value(z.get('kind', 'tree'), {'type': 'enum', 'values': WIND_ZONE_KINDS}, w + '.kind'),
             'exclude': _value(z.get('exclude', []), {'type': 'rects'}, w + '.exclude')}
        if 'amp' in z:
            q['amp'] = _value(z['amp'], {'type': 'number', 'min': 0, 'max': 1}, w + '.amp')
        if 'flutter' in z:
            q['flutter'] = _value(z['flutter'], {'type': 'number', 'min': 0, 'max': 1}, w + '.flutter')
        if 'root' in z:
            q['root'] = _value(z['root'], {'type': 'enum', 'values': ('bottom', 'top')}, w + '.root')
        if 'pick' in z:
            q['pick'] = _value(z['pick'], {'type': 'enum', 'values': ('green', 'all')}, w + '.pick')
        if 'night' in z:      # false — на ночном рисунке в зоне то, чего нет днём (фонарь у кроны): ночью зона стоит
            q['night'] = _value(z['night'], {'type': 'bool'}, w + '.night')
        if 'note' in z:
            q['note'] = _value(z['note'], {'type': 'string'}, w + '.note')
        out.append(q)
    return out


def _actor_rects(g):
    """Прямоугольники героев кадра (сам герой и все его варианты): там рисунок закрыт роликом — ветер их обходит."""
    rs = []
    for a in (g['effects'].get('actors') or {}).get('list', []):
        rs.append(a['rect'])
        for vs in (a.get('media') or {}).values():
            for q in (vs if isinstance(vs, list) else [vs]):
                if isinstance(q, dict) and q.get('rect') and q['rect'] not in rs:
                    rs.append(q['rect'])
    return rs


ACTOR_KEYS = ('id', 'emotion', 'rect', 'hit', 'underShow', 'loop', 'media')     # loop (e2.0.93): вода, пламя — петля без пауз
ACTOR_SLOTS = ('day', 'sunset', 'night', 'rain', 'snow', 'tap')
VARIANT_KEYS = ('name', 'rect', 'video', 'webm', 'mask', 'image', 'imageRect', 'hours', 'end', 'lit', 'note')


def _variant(v, where, rect):
    if not isinstance(v, dict):
        fail('%s — нужен вариант {name, video, mask} или {name, image}, а здесь %r' % (where, v))
    _check_keys(v, dict.fromkeys(VARIANT_KEYS), where)
    out = {'name': _value(v.get('name'), {'type': 'string'}, where + '.name'),
           'rect': _value(v.get('rect', rect), {'type': 'rect'}, where + '.rect')}
    for k in ('video', 'webm', 'mask', 'image'):
        out[k] = _value(v[k], {'type': 'string'}, where + '.' + k) if v.get(k) is not None else None
    out['imageRect'] = _value(v['imageRect'], {'type': 'rect'}, where + '.imageRect') if v.get('imageRect') is not None else None
    if out['imageRect'] and not out['image']:
        fail('%s.imageRect — прямоугольник картинки есть, а картинки (image) нет' % where)
    if not out['video'] and not out['image']:
        fail('%s — у варианта нет ни ролика (video), ни картинки (image)' % where)
    if out['video']:
        if not out['video'].endswith('.mp4'):
            fail('%s.video = %r — ролик героя — .mp4 (рядом .webm для браузеров без H.264)' % (where, out['video']))
        if not out['mask']:
            fail('%s.mask — у ролика нет маски: без неё ролик закрасил бы весь прямоугольник' % where)
        out['webm'] = out['webm'] or out['video'][:-4] + '.webm'
    h = v.get('hours')
    if h is not None and (not isinstance(h, list) or len(h) != 2 or any(not _is_num(x) or x < 0 or x > 24 for x in h)):
        fail('%s.hours — нужны часы [ч0, ч1) по местному времени (0…24), а здесь %r' % (where, h))
    out['hours'] = h
    e = v.get('end')      # e2.0.45: секунда ролика, где кончилось движение героя (считает `stanok ends` / `stanok actor`), дальше — пауза
    if e is not None and (not _is_num(e) or e <= 0 or not out['video']):
        fail('%s.end — конец движения героя в ролике, секунды > 0 (только у ролика), а здесь %r' % (where, e))
    out['end'] = e
    lit = v.get('lit')    # e2.0.45: «day» — ночной вариант вырезан из дневного ролика (stanok actor-cut): ночью тон как у дневного ролика
    if lit is not None and lit not in ('day',):
        fail('%s.lit — только "day" (вариант из дневного ролика), а здесь %r' % (where, lit))
    out['lit'] = lit
    return out


def _actors(v, where):
    """Герои кадра (эффект actors, docs/STANOK.md §4.6)."""
    if not isinstance(v, list):
        fail('%s — нужен список героев [{id, emotion, rect, media}, …], а здесь %r' % (where, v))
    out, ids = [], set()
    for i, a in enumerate(v):
        w = '%s[%d]' % (where, i)
        if not isinstance(a, dict):
            fail('%s — герой не блок { … }' % w)
        _check_keys(a, dict.fromkeys(ACTOR_KEYS), w)
        g = {'id': _value(a.get('id'), {'type': 'slug'}, w + '.id')}
        w = '%s (%s)' % (w, g['id'])
        if g['id'] in ids:
            fail('%s — id героя повторяется' % w)
        ids.add(g['id'])
        g['emotion'] = _value(a.get('emotion', False), {'type': 'bool'}, w + '.emotion')
        g['rect'] = _value(a.get('rect'), {'type': 'rect'}, w + '.rect')
        g['hit'] = _value(a['hit'], {'type': 'rect'}, w + '.hit') if a.get('hit') is not None else None
        g['underShow'] = _value(a.get('underShow', True), {'type': 'bool'}, w + '.underShow')
        if _value(a.get('loop', False), {'type': 'bool'}, w + '.loop'):
            g['loop'] = True
        if g.get('loop') and g['emotion']:
            fail('%s.loop — петля без пауз только у предмета (вода, пламя), не у изюминки: герой живёт расписанием (STANOK §4.6.1)' % w)
        m = a.get('media')
        if not isinstance(m, dict) or not m:
            fail('%s.media — нужен блок {day: […], rain: […], snow: […], …}' % w)
        _check_keys(m, dict.fromkeys(ACTOR_SLOTS), w + '.media')
        gm, names = {}, {}
        for sl, lst in m.items():
            ws = '%s.media.%s' % (w, sl)
            if sl == 'night' and lst == 'drawing':
                gm[sl] = 'drawing'
                continue
            if sl == 'tap':
                gm[sl] = _variant(lst, ws, g['rect'])
                vs = [gm[sl]]
            else:
                if not isinstance(lst, list) or not lst:
                    fail('%s — нужен непустой список вариантов%s' % (ws, ' или "drawing"' if sl == 'night' else ''))
                gm[sl] = vs = [_variant(x, '%s[%d]' % (ws, j), g['rect']) for j, x in enumerate(lst)]
            for x in vs:
                if x['name'] in names and names[x['name']] != x:
                    fail('%s — имя варианта «%s» уже занято другим вариантом этого героя' % (ws, x['name']))
                names[x['name']] = x
        if g['hit'] and 'tap' not in gm:
            fail('%s.hit — место тапа есть, а ролика тапа (media.tap) нет' % w)
        if 'tap' in gm and not g['hit']:
            fail('%s.media.tap — ролик тапа есть, а места тапа (hit) нет' % w)
        g['media'] = gm
        out.append(g)
    return out


# --- точки, надписи, продажа, открытка (П5: переезд с e1.62; формы — те же, что в building.json v1) ---
HOTSPOT_KEYS = ('key', 'layer', 'u', 'v')
INSC_KEYS = ('id', 'frame', 'u', 'v', 'text', 'year', 'layer', 'spot', 'note')
INSC_ID = r'[a-z0-9-]{2,40}'          # та же форма, что ловит движок в ссылке ?n=<id> (e1.62 и e2): другая — ссылка покупателя не откроется
SOLD_NOTE = re.compile(r'место\s+([A-Z][0-9])')     # как в tools/build_sale_pages.py: «место B1» в note — проданное место
SALE_KEYS = ('url', 'total', 'left', 'note')
POSTCARD_KEYS = ('name', 'years', 'url', 'no', 'show', 'fact')


def _uv(x, where):
    if not _is_num(x) or not 0 <= x <= 1:
        fail('%s — нужна доля кадра 0…1, а здесь %r' % (where, x))
    return x


def _hotspots(v, where):
    if not isinstance(v, list):
        fail('%s — нужен список точек [{key, layer, u, v}, …], а здесь %r' % (where, v))
    out = []
    for i, h in enumerate(v):
        w = '%s[%d]' % (where, i)
        if not isinstance(h, dict):
            fail('%s — точка не блок { … }' % w)
        _check_keys(h, dict.fromkeys(HOTSPOT_KEYS), w)
        out.append({'key': _value(h.get('key'), {'type': 'string'}, w + '.key'),
                    'layer': _value(h.get('layer', 'building'), {'type': 'enum', 'values': ['building', 'bg']}, w + '.layer'),
                    'u': _uv(h.get('u'), w + '.u'), 'v': _uv(h.get('v'), w + '.v')})
    return out


def _inscriptions(v, where):
    if not isinstance(v, list):
        fail('%s — нужен список надписей [{id, frame, u, v, text, year, layer, spot}, …], а здесь %r' % (where, v))
    out, ids = [], set()
    for i, x in enumerate(v):
        w = '%s[%d]' % (where, i)
        if not isinstance(x, dict):
            fail('%s — надпись не блок { … }' % w)
        _check_keys(x, dict.fromkeys(INSC_KEYS), w)
        iid = x.get('id')
        if not isinstance(iid, str) or not re.fullmatch(INSC_ID, iid):
            fail('%s.id = %r — только строчная латиница, цифры и «-», 2–40 знаков: иначе личная ссылка ?n=<id> не откроется' % (w, iid))
        if iid in ids:
            fail('%s.id = %r — id надписи повторяется (две ссылки ?n= на одно)' % (w, iid))
        ids.add(iid)
        g = {'id': iid, 'frame': _value(x.get('frame'), {'type': 'name'}, w + '.frame'), 'u': _uv(x.get('u'), w + '.u'), 'v': _uv(x.get('v'), w + '.v'),
             'text': _value(x.get('text'), {'type': 'string'}, w + '.text'),
             'year': str(x['year']) if x.get('year') is not None else '',
             'layer': _value(x.get('layer', 'building'), {'type': 'enum', 'values': ['building', 'bg']}, w + '.layer')}
        sp = x.get('spot')
        if sp is None:
            m = SOLD_NOTE.search(str(x.get('note', '')))
            sp = m.group(1) if m else None
        if sp is not None and (not isinstance(sp, str) or not re.fullmatch(r'[A-Z][0-9]', sp)):
            fail('%s.spot = %r — место витрины, например «B1»' % (w, sp))
        g['spot'] = sp
        if x.get('note') is not None:
            g['note'] = _value(x['note'], {'type': 'string'}, w + '.note')
        out.append(g)
    return out


def _sale(v, where):
    if not isinstance(v, dict):
        fail('%s — нужен блок {url, total, left}' % where)
    _check_keys(v, dict.fromkeys(SALE_KEYS), where)
    t, l = v.get('total'), v.get('left')
    if not all(isinstance(q, int) and not isinstance(q, bool) for q in (t, l)) or not 0 <= l <= t:
        fail('%s.total / left — целые, 0 ≤ left ≤ total, а здесь %r / %r' % (where, t, l))
    out = {'url': _value(v.get('url'), {'type': 'string'}, where + '.url'), 'total': t, 'left': l}
    if v.get('note') is not None:
        out['note'] = _value(v['note'], {'type': 'string'}, where + '.note')
    return out


def _postcard(v, where):
    if not isinstance(v, dict):
        fail('%s — нужен блок {name, years, url, no, fact}' % where)
    _check_keys(v, dict.fromkeys(POSTCARD_KEYS), where)
    out = {'name': _value(v.get('name'), {'type': 'i18n'}, where + '.name'), 'years': _value(v.get('years'), {'type': 'i18n'}, where + '.years'),
           'url': _value(v.get('url'), {'type': 'string'}, where + '.url')}
    if not re.fullmatch(r'chka\.am(/[a-z0-9-]+)?', out['url']):
        fail('%s.url = %r — адрес на открытке: chka.am/<здание>' % (where, out['url']))
    no = v.get('no')
    if no is not None and (not isinstance(no, int) or isinstance(no, bool) or not 1 <= no <= 999):
        fail('%s.no = %r — номер экспоната, целое 1…999' % (where, no))
    out['no'] = no
    out['fact'] = _value(v['fact'], {'type': 'i18n'}, where + '.fact') if v.get('fact') is not None else None
    if v.get('show') is not None:
        out['show'] = v['show']       # момент праздника e1.62 ({frame, t, night?, frames: {"<кадр>": {t, night}}}) — «Во время праздника» (fx/postcard.js)
    return out


def _sale_rules(out, names):
    """Надписи и продажа вместе: кадр надписи есть, одно место не продано дважды, проданных = total − left (как сверяет витрина)."""
    ins, sale = out.get('inscriptions') or [], out.get('sale')
    for i, x in enumerate(ins):
        if x['frame'] not in names:
            fail('inscriptions[%d] (%s).frame = %r — такого кадра нет. Есть: %s' % (i, x['id'], x['frame'], ', '.join(names)))
    sold = [x['spot'] for x in ins if x['spot']]
    if len(set(sold)) != len(sold):
        fail('inscriptions — одно место продано дважды: %s' % ', '.join(sorted(sold)))
    if sale is not None:
        if any(not x['spot'] for x in ins):
            fail('inscriptions — надпись %s без места (spot или note «место XX»): витрина не знает, какое место продано' % next(x['id'] for x in ins if not x['spot']))
        if len(sold) != sale['total'] - sale['left']:
            fail('sale — рассинхрон с надписями: продано по inscriptions %d (%s), а sale.total − sale.left = %d' % (len(sold), ', '.join(sold) or '—', sale['total'] - sale['left']))


def actor_files(lst):
    """Файлы героев кадра (для manifest и проверки «файл есть»)."""
    fs = []
    for a in lst or []:
        for sl, m in a['media'].items():
            for v in ([m] if isinstance(m, dict) else (m if isinstance(m, list) else [])):
                fs += [v[k] for k in ('video', 'webm', 'mask', 'image') if v.get(k)]
    return fs


def _default(s, kind):
    if kind and 'byKind' in s and kind in s['byKind']:
        return True, s['byKind'][kind]
    if 'default' in s:
        return True, json.loads(json.dumps(s['default']))
    if s['type'] == 'object':            # блок без своих значений — собрать из умолчаний ключей
        return True, {}
    return False, None


def _object(obj, spec, where, kind=None):
    _check_keys(obj, spec, where)
    out = {}
    for k, s in spec.items():
        w = where + '.' + k if where else k
        if k in obj:
            out[k] = _value(obj[k], s, w, kind)
        elif s.get('optional'):
            continue
        else:
            ok, d = _default(s, kind)
            if not ok:
                soft('%s — обязательного ключа нет' % w)     # у здания в работе значение появится на своём шаге (слои, вычитка)
                continue
            out[k] = _value(d, s, w, kind) if s['type'] == 'object' else d
    return out


def effect_names(schema=None):
    return list((schema or load_schema())['effects'].keys())


def resolve(b, frames_dir=None, schema=None):
    """Проверяет настройки здания (format 2). Возвращает (cfg, files):
    cfg — настройки с умолчаниями: look, effectsOn, effects (здание), frames[] (name, kind, caption, effects, files — пока без адресов);
    files — список имён файлов кадров из папки кадров, которые нужны включённым эффектам (для manifest);
    cfg['derived'] — производные файлы (маски), которые сборка считает сама: {frame, effect, key, file, maker, from}.
    frames_dir — папка кадров: если задана, каждый нужный файл обязан существовать."""
    S = schema or load_schema()
    if not isinstance(b, dict):
        fail('настройки — не блок { … }')
    if b.get('format') != 2:
        fail('«format» должен быть 2 (это настройки для движка e2), а здесь %r' % (b.get('format'),))
    top = S['top']
    _check_keys(b, top, 'верхний уровень')
    FX = S['effects']
    out = {'format': 2}
    for k, s in top.items():
        if k in ('effects', 'frames', 'format'):
            continue
        if k in b:
            out[k] = _value(b[k], s, k)
        elif not s.get('optional'):
            ok, d = _default(s, None)
            if not ok:
                fail('%s — обязательного ключа нет' % k)
            out[k] = _value(d, s, k) if s['type'] == 'object' else d
    # --- эффекты здания ---
    be = b.get('effects', {})
    if not isinstance(be, dict):
        fail('effects — нужен блок { … }')
    for e in be:
        if e not in FX:
            fail('effects.%s — такого эффекта нет. %s' % (e, _known(FX)))
    out['effects'] = {e: _object(be.get(e, {}), FX[e].get('building', {}), 'effects.' + e) for e in FX}
    out['effectsOn'] = list(FX.keys())
    fdir = Path(frames_dir) if frames_dir else None
    # производные файлы здания (лист частиц): станок собирает их из списков файлов в настройках эффекта
    out['files'], bderived = {}, []
    for e in FX:
        for q in FX[e].get('derivedBuilding', []):
            src = {k: list(v) for k, v in out['effects'][e][q['fromLists']].items() if v}
            if not src:
                continue
            if fdir is not None:
                for k, lst in src.items():
                    for fn in lst:
                        if not (fdir / fn).is_file():
                            fail('effects.%s.%s.%s — нет файла %s; папка %s' % (e, q['fromLists'], k, fn, fdir))
            out['files'][q['file']] = q['pattern']
            bderived.append({'frame': None, 'effect': e, 'key': q['file'], 'file': q['pattern'], 'maker': q['maker'], 'from': src})
    # --- кадры ---
    fr = b.get('frames')
    if not isinstance(fr, list) or not fr:
        fail('frames — нужен непустой список кадров')
    seen, frames, files, derived = set(), [], [], bderived
    for i, f in enumerate(fr):
        if not isinstance(f, dict):
            fail('кадр %d — не блок { … }' % (i + 1))
        nm = f.get('name')
        tag = 'кадр %d (%s)' % (i + 1, nm if isinstance(nm, str) else '?')
        _check_keys(f, S['frame'], tag)
        g = {}
        for k, s in S['frame'].items():
            if k == 'effects':
                continue
            if k in f:
                g[k] = _value(f[k], s, tag + ', ' + k)
            elif not s.get('optional'):
                fail('%s, %s — обязательного ключа нет' % (tag, k))
        if g['name'] in seen:
            fail('%s — имя кадра повторяется' % tag)
        seen.add(g['name'])
        fe = f.get('effects', {})
        if not isinstance(fe, dict):
            fail('%s, effects — нужен блок { … }' % tag)
        for e in fe:
            if e not in FX:
                fail('%s, effects.%s — такого эффекта нет. %s' % (tag, e, _known(FX)))
        g['effects'] = {e: _object(fe.get(e, {}), FX[e].get('frame', {}), tag + ', effects.' + e, g['kind']) for e in FX}
        # --- файлы кадра ---
        g['files'] = {}
        for e in FX:
            for key, pat in FX[e].get('files', {}).items():
                g['files'][key] = pat.replace('{name}', g['name'])
            for q in FX[e].get('filesIf', []):
                v = g['effects'][e].get(q['key'])
                if v:      # 'sub' — имя файла записано в самих настройках (блок с ключом sub); иначе — по шаблону от имени кадра
                    g['files'][q['file']] = v[q['sub']] if q.get('sub') else q['pattern'].replace('{name}', g['name'])
        for fn in actor_files((g['effects'].get('actors') or {}).get('list')):     # ролики, маски и картинки героев: ключ — само имя файла
            g['files'][fn] = fn
        shv = (g['effects'].get('show') or {}).get('video')
        if shv:
            if not shv['video'].endswith('.mp4'):
                fail('%s, effects.show.video.video = %r — ролик шоу — .mp4 (рядом .webm)' % (tag, shv['video']))
            shv['webm'] = shv.get('webm') or shv['video'][:-4] + '.webm'
            for fn in (shv['video'], shv['webm'], shv['mask']):
                g['files'][fn] = fn
        shf = g['effects'].get('show') or {}
        for fn in ([shf['letters'][k] for k in ('groove', 'light', 'time')] if shf.get('letters') else []) + ([shf['image']['src']] if shf.get('image') else []):
            g['files'][fn] = fn     # атласы надписи и картинка шоу fx: ключ — само имя файла
        if fdir is not None:
            for key, fn in g['files'].items():
                if not (fdir / fn).is_file():
                    fail('%s — нет файла %s (нужен эффекту, ключ «%s»); папка %s' % (tag, fn, key, fdir))
        files.extend(g['files'].values())
        # производные файлы (маски): их считает станок при сборке из файлов кадра (tools/stanok_masks.py); в папке кадров их нет
        for e in FX:
            for q in FX[e].get('derived', []):
                if q.get('key') and not g['effects'][e].get(q['key']):
                    continue
                src = {k: pat.replace('{name}', g['name']) for k, pat in q['from'].items()}
                if fdir is not None:
                    for k, fn in src.items():
                        if not (fdir / fn).is_file():
                            fail('%s — нет файла %s (из него станок считает %s для эффекта %s); папка %s' % (tag, fn, q['pattern'].replace('{name}', g['name']), e, fdir))
                fn = q['pattern'].replace('{name}', g['name'])
                g['files'][q['file']] = fn
                dq = {'frame': len(frames), 'effect': e, 'key': q['file'], 'file': fn, 'maker': q['maker'], 'from': src}
                if q.get('params'):      # настройки для станка: «frame:<ключ>» — из кадра, «building:<ключ>» — из настроек эффекта здания
                    dq['params'] = {pk: (_actor_rects(g) if pv == 'frame:@actors' else (g['effects'][e] if pv.startswith('frame:') else out['effects'][e]).get(pv.split(':', 1)[1]))
                                    for pk, pv in q['params'].items()}
                    if not dq['params'].get('zones'):        # без зон — старый путь кроны (Погос): герои и рисунок дня ему не нужны, файлы те же
                        dq['params'].pop('zones', None); dq['params'].pop('guard', None)
                derived.append(dq)
        _frame_rules(g, tag)
        _frame_budget(g, tag, S)
        frames.append(g)
    out['frames'] = frames
    # 23.12 (первый выход Никольского): шоу нет ни на одном кадре — эффект show не включается, и меню не показывает мёртвую серую кнопку
    # «Չկա, բայց կա» (core/ui.js прячет #pnShow и [data-show], когда fx show нет). Хоть один кадр с шоу — всё как было.
    if 'show' in out['effectsOn'] and not any((g['effects'].get('show') or {}).get('type', 'none') != 'none' for g in frames):
        out['effectsOn'] = [e for e in out['effectsOn'] if e != 'show']
    facts = out.get('facts') if isinstance(out.get('facts'), dict) else {}
    for i, g in enumerate(frames):        # текст точки — из facts здания, на трёх языках (иначе карточка пустая)
        for j, h in enumerate((g['effects'].get('hotspots') or {}).get('list', [])):
            if h['key'] not in facts:
                fail('кадр %d (%s), effects.hotspots.list[%d].key = %r — такого текста нет в facts. Есть: %s' % (i + 1, g['name'], j, h['key'], ', '.join(sorted(facts)) or '—'))
            _value(facts[h['key']], {'type': 'i18n'}, 'facts.' + h['key'])
    _sale_rules(out, [g['name'] for g in frames])
    if 'actors' in FX:     # «≥ 2 изюминки на здание» (docs/STANOK.md §4.6, G8)
        emo = [a['id'] for f in frames for a in (f['effects'].get('actors') or {}).get('list', []) if a['emotion']]
        if len(emo) < 2:
            soft('effects.actors — героев с эмоцией (emotion: true) на здание %d (%s), нужно не меньше двух: собака, старик с голубями, пара, кошка… (docs/STANOK.md §4.6)' % (len(emo), ', '.join(emo) or 'нет'))
    out['derived'] = derived     # сборка считает эти файлы и убирает ключ из настроек страницы
    if S.get('budget'):
        out['budget'] = {k: v for k, v in S['budget'].items() if k != 'about'}     # движок и гейт G7 сверяют с ним собранный шейдер и число частиц
    return out, sorted(set(files))


def _frame_budget(g, tag, S):
    """Бюджет кадра (docs/STANOK.md §5.1): сумма очков эффектов, которые на этом кадре работают. Выше бюджета — стоп, с самым дорогим."""
    B, FX = S.get('budget'), S['effects']
    if not B:
        return
    wx, lt, sk, wd = g['effects'].get('weather'), g['effects'].get('lights'), g['effects'].get('sky'), g['effects'].get('wind')
    idle = {'wind': wd is not None and not wd['on'], 'weather': wx is not None and not (wx['rain'] or wx['snow']), 'lights': lt is not None and not lt['on'],
            'sky': sk is not None and not (sk['shadow'] or sk['drift'])}
    cost = {e: FX[e].get('cost', 0) for e in FX if not idle.get(e)}
    total = sum(cost.values())
    if total > B['cost']:
        top = max(cost, key=lambda e: cost[e])
        fail('%s — эффекты кадра стоят %d очков, бюджет кадра %d (effects.schema.json, budget.cost). Самый дорогой: %s (%d). Выключи эффект на этом кадре или упрости его'
             % (tag, total, B['cost'], top, cost[top]))


def _frame_rules(g, tag):
    """Правила кадра поверх типов (docs/STANOK.md §2.3)."""
    tod = g['effects'].get('tod')
    if tod is not None:
        end, sun = (tod.get('sky') or {}).get('end'), tod.get('sun')
        if end is None:                                              # черновик: небо кадра ещё не посчитано (stanok layers)
            pass
        elif end >= SKY_MIN:
            if sun is None:
                soft('%s, effects.tod.sun — у кадра с небом солнце обязательно: {"day": [u, v], "sunset": [u, v], "moon": [u, v]}' % tag)
            for k in ('day', 'sunset', 'moon') if sun is not None else ():
                if sun[k][1] >= end:
                    fail('%s, effects.tod.sun.%s = %r — не в небе: небо кончается на %.2f высоты (sky.end), а точка на %.2f' % (tag, k, sun[k], end, sun[k][1]))
        elif sun is not None:
            fail('%s, effects.tod.sun — у кадра без неба (sky.end = %.2f < %.2f) солнца нет: поставь null' % (tag, end, SKY_MIN))
    wd = g['effects'].get('wind')
    if wd is not None and wd['on'] and not wd.get('box') and not wd.get('zones'):
        soft('%s, effects.wind — ветер включён, а где искать качающееся не сказано: zones (деревья, кусты, трава, ткань, тенты) или box вокруг крон' % tag)
    if wd is not None and wd.get('zones') and not wd['on'] and g['kind'] != 'interior':      # в интерьере ветра нет по схеме (byKind) — зоны там просто не нужны
        fail('%s, effects.wind.zones — зоны ветра есть, а ветер выключен (on: false): ветер обязателен на каждом кадре (docs/STANOK.md §4.3.1)' % tag)
    if wd is not None and g['kind'] == 'interior' and wd['on']:
        fail('%s, effects.wind — интерьер: ветра внутри нет (on: false; kind: interior ставит это сам, docs/STANOK.md §2.5)' % tag)
    if g['kind'] != 'interior' and (g['effects'].get('tod') or {}).get('beam') is not None:
        fail('%s, effects.tod.beam — свет из окон только у интерьера (kind: interior)' % tag)
    wx = g['effects'].get('weather')
    if wx is not None and g['kind'] == 'interior' and (wx['rain'] or wx['snow'] or wx['snowMask'] or wx['rainbow']):
        fail('%s, effects.weather — интерьер: ни дождя, ни снега, ни радуги (rain, snow, snowMask — false; kind: interior ставит это сам)' % tag)
    if wx is not None and wx['snowMask'] and not wx['snow']:
        fail('%s, effects.weather.snowMask — маска снега есть, а снег на кадре выключен (snow: false)' % tag)
    ac = g['effects'].get('actors')
    if ac is not None:
        for a in ac['list']:
            w = '%s, effects.actors (%s)' % (tag, a['id'])
            if a['emotion'] and 'day' not in a['media']:
                soft('%s — у изюминки нет дневной петли (media.day)' % w)
            if a['emotion'] and wx is not None and (wx['rain'] or wx['snow']):
                for k in ('rain', 'snow'):
                    if wx[k] and k not in a['media']:
                        soft('%s — у изюминки нет своего варианта в %s (media.%s): в непогоду герой не замирает и не пропадает (docs/STANOK.md §4.6)' % (w, 'дождь' if k == 'rain' else 'снег', k))
    sh = g['effects'].get('show')
    if sh is not None and sh['type'] == 'video':
        if not sh['video']:
            fail('%s, effects.show — тип video, а ролика (video: {rect, video, mask, t}) нет' % tag)
        if not (sh['video']['t'][0] < sh['video']['t'][1] <= sh['dur'] + 1e-6):
            fail('%s, effects.show.video.t = %r — окно ролика [с0 < с1] внутри длины шоу dur = %r' % (tag, sh['video']['t'], sh['dur']))
        c = sh['cam']
        if c and not (c['t'][0] <= c['t'][1] <= c['t'][2] <= c['t'][3] <= sh['dur'] + 1e-6):
            fail('%s, effects.show.cam.t = %r — наезд и отъезд по порядку и внутри длины шоу %r' % (tag, c['t'], sh['dur']))
        if sh['tod'] is not None and (not isinstance(sh['tod'], list) or any(not isinstance(q, list) or len(q) != 2 or not all(_is_num(x) for x in q) or not 0 <= q[1] <= 2.1667 for q in sh['tod'])):
            fail('%s, effects.show.tod — нужен список [[секунда, p], …], p от 0 (день) до 2.1667 (ночь)' % tag)
    elif sh is not None and sh['type'] == 'fx':
        if sh['video']:
            fail('%s, effects.show — тип fx, а ролик (video) задан: ролик — тип video' % tag)
        if not (sh['grade'] or sh['letters'] or sh['image']):
            fail('%s, effects.show — тип fx, а ни grade, ни letters, ни image нет' % tag)
        for k in ('grade', 'letters', 'image'):
            q = sh[k]
            if q and q.get('t') is not None and not (q['t'][0] < q['t'][1] <= sh['dur'] + 1e-6):
                fail('%s, effects.show.%s.t = %r — окно [с0 < с1] внутри длины шоу dur = %r' % (tag, k, q['t'], sh['dur']))
        c = sh['cam']
        if c and not (c['t'][0] <= c['t'][1] <= c['t'][2] <= c['t'][3] <= sh['dur'] + 1e-6):
            fail('%s, effects.show.cam.t = %r — наезд и отъезд по порядку и внутри длины шоу %r' % (tag, c['t'], sh['dur']))
        if sh['tod'] is not None and (not isinstance(sh['tod'], list) or any(not isinstance(q, list) or len(q) != 2 or not all(_is_num(x) for x in q) or not 0 <= q[1] <= 2.1667 for q in sh['tod'])):
            fail('%s, effects.show.tod — нужен список [[секунда, p], …], p от 0 (день) до 2.1667 (ночь)' % tag)
        px = sh['pix']
        if not isinstance(px, list) or len(px) > 12:
            fail('%s, effects.show.pix — нужен список огней (не больше 12)' % tag)
        if px and not (sh['grade'] and sh['grade']['kind'] in ('candles', 'doorlight')):
            fail('%s, effects.show.pix — огни живут только в обработке candles или doorlight (grade)' % tag)
        for j, q in enumerate(px):
            w = '%s, effects.show.pix[%d]' % (tag, j)
            if not isinstance(q, dict):
                fail('%s — нужен блок {kind, box, key, lo, hi, p}' % w)
            _check_keys(q, dict.fromkeys(('kind', 'box', 'key', 'lo', 'hi', 'p')), w)
            _value(q.get('kind'), {'type': 'enum', 'values': ['flame', 'halo']}, w + '.kind')
            _value(q.get('box'), {'type': 'rect'}, w + '.box')
            _value(q.get('key', 'all'), {'type': 'enum', 'values': ['all', 'water', 'white', 'warm', 'dark']}, w + '.key')
            for k in ('lo', 'hi'):
                if k in q:
                    _value(q[k], {'type': 'number', 'min': 0, 'max': 1}, w + '.' + k)
            p = q.get('p')
            if not isinstance(p, list) or not 1 <= len(p) <= 4 or not all(_is_num(x) for x in p):
                fail('%s.p — нужен список из 1–4 чисел' % w)
    if sh is not None and sh['type'] != 'fx' and (sh['grade'] or sh['letters'] or sh['image'] or sh['pix']):
        fail('%s, effects.show — grade, pix, letters, image — только у типа fx' % tag)
    if sh is not None and sh['type'] == 'none' and (sh['video'] or sh['cam']):
        fail('%s, effects.show — ролик или камера есть, а type: none' % tag)
    sk = g['effects'].get('sky')
    if sk is not None and g['kind'] == 'interior' and (sk['shadow'] or sk['drift']):
        fail('%s, effects.sky — интерьер: неба нет, ни теней облаков, ни плывущих облаков (shadow: 0, drift: false; kind: interior ставит это сам)' % tag)
    if sk is not None and sk['drift'] and sk['drift']['box'][1] > 0.02:
        fail('%s, effects.sky.drift.box = %r — прямоугольник неба начинается от верха кадра (y0 = 0), а здесь от %.2f' % (tag, sk['drift']['box'], sk['drift']['box'][1]))
    if g['kind'] in ('close', 'interior') and g['effects']['parallax']['tilt'] > 0.5:
        fail('%s, effects.parallax.tilt = %r — крупные планы и интерьеры почти плоские (≤ 0.5; обычно 0.2)' % (tag, g['effects']['parallax']['tilt']))
