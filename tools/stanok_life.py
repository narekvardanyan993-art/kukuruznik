#!/usr/bin/env python3
"""G22 «живая логика сцены» (docs/STANOK.md §4.6.2; отзыв Нарека 02.12: «ночью всё замерзает», «голубей ночью быть не должно», «в дождь и снег
никто не стоит под открытым небом», «деревья — тупые картинки», «на каждом кадре должно происходить что-то интересное»).

Таблица здания — tests/<slug>/life.json (пишет агент вместе с героями, проверяет станок):
{
 "frames": {
  "<кадр>": {
   "place": "где мы, эпоха",                         # обязательно
   "interest": "что на кадре интересного — глазами зрителя",   # обязательно: пустой кадр — красный
   "windNone": "почему на кадре нечему качаться",    # только если ветра нет (интерьер — сам без ветра)
   "heroes": {
    "<id героя>": {
     "kind": "person|animal|bird|thing", "sky": "open|roof", "nocturnal": true?  # ночная птица (сыч, сова): ей ночью можно
     "cover": "umbrella|newspaper|awning"?             # герой сам под укрытием (зонт, газета над головой, навес) — в дождь/снег это укрытие
     "day":    {"by": "clip", "do": "что делает", "dayOnly": true?},
     "sunset": {"by": "clip", "do": "…"},
     "night":  {"by": "clip|day-clip|away", "do": "…", "fit": "почему дневное действие уместно ночью (для day-clip)"},
     "rain":   {"by": "clip|shelter|away|day-clip|indoor", "do": "…", "cover": "под чем (для shelter)"},
     "snow":   {…как rain…},
     "wind":   {"do": "что делает в ветер"}
    }
   }
  }
 }
}
by: clip — свой ролик слота; day-clip — дневной ролик (ночью в ночном тоне; в непогоду — как днём); shelter — свой ролик/картинка
слота, герой укрыт (cover); away — героя в этом состоянии нет (свой вариант слота: картинка места без него); indoor — на кадре этой
погоды нет; image — у предмета своя картинка слота (замёрзший фонтан); none — предмет (kind: thing) в этом состоянии не участвует.

Запреты (красное): у героя нет строки или состояния; «by» не сходится с настройками (заявлен ролик, а его нет); птица ночью не «away»;
человек, животное или птица под открытым небом в дождь/снег не укрыты и не ушли (дневной ролик под дождём); живой герой стоит
рисунком (by: drawing); дневное действие (dayOnly — газета, кормление голубей) ночью; кадр без героя с роликом днём или без живого
ночью — пустой кадр; кадр не интерьер без зон ветра и без windNone — неподвижность в ветер.
"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATES = ('day', 'sunset', 'night', 'rain', 'snow', 'wind')
COVERS = ('umbrella', 'newspaper', 'awning')   # укрытие, которое герой держит/несёт сам: зонт, газета над головой, навес
KINDS = ('person', 'animal', 'bird', 'thing')
LIVING = ('person', 'animal', 'bird')
BY = {'day': ('clip', 'image', 'none'), 'sunset': ('clip', 'image', 'none'), 'night': ('clip', 'day-clip', 'away', 'image', 'none'),
      'rain': ('clip', 'shelter', 'away', 'day-clip', 'indoor', 'image', 'none'), 'snow': ('clip', 'shelter', 'away', 'day-clip', 'indoor', 'image', 'none')}
RU = {'day': 'день', 'sunset': 'закат', 'night': 'ночь', 'rain': 'дождь', 'snow': 'снег', 'wind': 'ветер'}


def life_path(bdir):
    p = Path(bdir)
    return (p if p.is_absolute() else ROOT / p) / 'life.json'


def _vids(m, slot):
    v = m.get(slot)
    return [q for q in v if isinstance(q, dict)] if isinstance(v, list) else ([v] if isinstance(v, dict) else [])


def check(cfg, life):
    """cfg — building.e2.json после stanok_schema.resolve (кадры с kind, effects.weather.rain/snow, effects.wind, effects.actors);
    life — таблица. Возвращает (проблемы, строки отчёта)."""
    probs, rows = [], []
    bad = probs.append
    LF = (life or {}).get('frames')
    if not isinstance(LF, dict):
        return ['life.json: нет таблицы frames — у здания нет живой логики сцены (docs/STANOK.md §4.6.2)'], rows
    names = [f['name'] for f in cfg['frames']]
    for k in LF:
        if k not in names:
            bad('life.json: кадра %s нет в здании (есть: %s)' % (k, ', '.join(names)))
    for f in cfg['frames']:
        n, kind = f['name'], f.get('kind', 'wide')
        L = LF.get(n)
        tag = 'кадр %s' % n
        if not isinstance(L, dict):
            bad('%s: нет строки в life.json — что здесь происходит днём, ночью, в дождь, снег и ветер?' % tag)
            continue
        for key in ('place', 'interest'):
            if not str(L.get(key) or '').strip():
                bad('%s: пусто «%s» — %s' % (tag, key, 'где мы и в какое время' if key == 'place' else 'что на кадре интересного (пустой кадр — красный)'))
        fx = f.get('effects') or {}
        wx = fx.get('weather') or {}
        has = {'rain': bool(wx.get('rain')), 'snow': bool(wx.get('snow'))}
        wd = fx.get('wind') or {}
        if kind != 'interior' and not (wd.get('on') and (wd.get('zones') or wd.get('box'))):
            if not str(L.get('windNone') or '').strip():
                bad('%s: ветра нет (effects.wind без on и зон) — в ветер кадр стоит «тупой картинкой»; зоны по §4.3.1 или windNone с причиной' % tag)
        if kind != 'interior' and wd.get('on') and wd.get('box') and not wd.get('zones'):
            bad('%s: ветер старым box (одна крона) — зоны по всему лёгкому кадра (§4.3.1: кроны, кусты, трава, ткань, тенты)' % tag)
        acts = {a['id']: a for a in ((fx.get('actors') or {}).get('list') or [])}
        H = L.get('heroes') or {}
        for hid in acts:
            if hid not in H:
                bad('%s: герой «%s» есть в настройках, а в life.json его строки нет' % (tag, hid))
        for hid in H:
            if hid not in acts:
                bad('%s: в life.json герой «%s», а в настройках кадра его нет' % (tag, hid))
        live_day = live_night = 0
        for hid, R in H.items():
            a = acts.get(hid)
            if a is None or not isinstance(R, dict):
                continue
            w = '%s, герой «%s»' % (tag, hid)
            hk, sky, m = R.get('kind'), R.get('sky', 'open'), a.get('media') or {}
            if hk not in KINDS:
                bad('%s: kind %r — нужен один из %s' % (w, hk, ', '.join(KINDS)))
                continue
            if R.get('cover') is not None and R.get('cover') not in COVERS:
                bad('%s: cover %r — зонт, газета над головой или навес: %s' % (w, R.get('cover'), ', '.join(COVERS)))
            if sky not in ('open', 'roof'):
                bad('%s: sky %r — open (под открытым небом) или roof (под крышей, аркой, навесом)' % (w, sky))
            day_clip = any(q.get('video') for q in _vids(m, 'day'))
            for s in STATES:
                S = R.get(s)
                if not isinstance(S, dict) or not str(S.get('do') or '').strip():
                    bad('%s: нет состояния «%s» (%s) с «do» — что он делает или где он' % (w, s, RU[s]))
                    continue
                if s == 'wind':
                    continue
                by = S.get('by')
                if by == 'drawing':
                    if hk in LIVING:
                        bad('%s, %s: by drawing — живой герой стоит мёртвым рисунком' % (w, RU[s]))
                    continue
                if by not in BY[s]:
                    bad('%s, %s: by %r — можно %s' % (w, RU[s], by, ', '.join(BY[s])))
                    continue
                if by == 'image':
                    if hk != 'thing':
                        bad('%s, %s: by image — неподвижная картинка только у предмета (kind thing); живой герой — ролик' % (w, RU[s]))
                    elif not any(q.get('image') for q in _vids(m, s)):
                        bad('%s, %s: by image, а картинки в media.%s нет' % (w, RU[s], s))
                    continue
                if by == 'none':
                    if hk != 'thing':
                        bad('%s, %s: by none — только у предмета (kind thing); живой герой где-то есть или ушёл (away)' % (w, RU[s]))
                    continue
                own = _vids(m, s)
                if s in ('rain', 'snow') and not has[s] and by != 'indoor':
                    bad('%s, %s: на кадре этой погоды нет — by indoor' % (w, RU[s]))
                    continue
                if by == 'indoor':
                    if has[s]:
                        bad('%s, %s: by indoor, а погода на кадре идёт' % (w, RU[s]))
                    continue
                if by == 'clip':
                    src = own if s != 'sunset' else (own or _vids(m, 'day'))
                    if not any(q.get('video') for q in src):
                        bad('%s, %s: by clip, а своего ролика в media.%s нет' % (w, RU[s], s if s != 'sunset' else 'day'))
                if by == 'day-clip':
                    if not day_clip:
                        bad('%s, %s: by day-clip, а дневного ролика нет' % (w, RU[s]))
                    if s == 'night':
                        if own and not all(q.get('lit') == 'day' for q in own):
                            bad('%s, ночь: by day-clip, а в media.night свой ролик — by clip' % w)
                        if not str(S.get('fit') or '').strip():
                            bad('%s, ночь: дневной ролик ночью — нужно «fit»: почему это действие уместно ночью' % w)
                        if (R.get('day') or {}).get('dayOnly'):
                            bad('%s, ночь: дневное действие («%s», dayOnly) идёт и ночью — ночью нужно ночное' % (w, R['day'].get('do')))
                    elif own:
                        bad('%s, %s: by day-clip, а у героя свой вариант слота — by clip/shelter/away' % (w, RU[s]))
                if by in ('shelter', 'away') and not own:
                    bad('%s, %s: by %s, а своего варианта (media.%s) нет — ' % (w, RU[s], by, s)
                        + ('героя укрывает только новый ролик/картинка' if by == 'shelter' else 'нужна картинка места без героя (Gemini)'))
                if by == 'shelter' and not str(S.get('cover') or '').strip():
                    bad('%s, %s: by shelter без «cover» — под чем он укрыт?' % (w, RU[s]))
                if hk == 'bird' and s == 'night' and by != 'away' and not R.get('nocturnal'):
                    bad('%s: птица ночью (%s) — голубей ночью быть не должно: by away и картинка места без неё (Gemini)' % (w, by))
                if hk in LIVING and s in ('rain', 'snow') and has[s] and sky == 'open' and by in ('clip', 'day-clip') and R.get('cover') not in COVERS:
                    bad('%s, %s: %s под открытым небом (%s) — в дождь и снег никто не стоит открыто: shelter (cover) или away'
                        % (w, RU[s], {'person': 'человек', 'animal': 'животное', 'bird': 'птица'}[hk], by))
            dn = (R.get('day') or {}).get('by')
            nn = (R.get('night') or {}).get('by')
            if hk != 'thing' or day_clip:
                live_day += dn == 'clip' and day_clip
                live_night += nn in ('clip', 'day-clip') and (hk != 'bird' or bool(R.get('nocturnal')))
            rows.append({'frame': n, 'hero': hid, 'kind': hk, 'sky': sky, **{s: (R.get(s) or {}).get('by', '—') for s in STATES if s != 'wind'}})
        if not live_day:
            bad('%s: пустой кадр — нет ни одного героя с роликом днём (на каждом кадре что-то происходит; ТЗ «G» — work/<здание>/alive-plan.md)' % tag)
        elif not live_night:
            bad('%s: ночью кадр мёртв — ни одного живого героя ночью (ночью — ночное: фонарь, свеча, кто-то не спит)' % tag)
    return probs, rows


def gate(bdir, cfg):
    p = life_path(bdir)
    if not p.is_file():
        return ['нет %s — таблица живой логики сцены (docs/STANOK.md §4.6.2)' % p.name], []
    try:
        life = json.loads(p.read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        return ['%s не читается: строка %d: %s' % (p.name, e.lineno, e.msg)], []
    return check(cfg, life)


def selftest(bdir, cfg):
    """Каждая поломка таблицы или настроек обязана покраснеть своим текстом. Список (гейт, случай, покраснел?)."""
    p = life_path(bdir)
    if not p.is_file():
        return [('G22', 'нет life.json — самопроверка ПРОПУЩЕНА', None)]
    life = json.loads(p.read_text(encoding='utf-8'))
    res = []

    def first_hero(pred=lambda f, a, R: True):
        for f in cfg['frames']:
            for a in ((f.get('effects') or {}).get('actors') or {}).get('list') or []:
                R = life['frames'].get(f['name'], {}).get('heroes', {}).get(a['id'])
                if R and pred(f, a, R):
                    return f, a
        return None, None

    def case(title, word, mut_life=None, mut_cfg=None):
        L, C = copy.deepcopy(life), copy.deepcopy(cfg)
        if (mut_life and mut_life(L, C) is False) or (mut_cfg and mut_cfg(L, C) is False):
            res.append(('G22', title + ' — ПРОПУЩЕНО: у здания нет подходящего героя', None))
            return
        probs = check(C, L)[0]
        res.append(('G22', title, any(word in q for q in probs)))

    f0, a0 = first_hero()
    if not f0:
        return [('G22', 'у здания нет героев — самопроверка ПРОПУЩЕНА', None)]
    H = lambda L: L['frames'][f0['name']]['heroes'][a0['id']]
    case('у героя нет состояния «ночь»', 'нет состояния «night»', lambda L, C: H(L).pop('night'))
    case('герой из настроек без строки в таблице', 'его строки нет', lambda L, C: L['frames'][f0['name']]['heroes'].pop(a0['id']))
    case('живой герой стоит рисунком (by drawing)', 'мёртвым рисунком', lambda L, C: H(L).update(kind='person', day={'by': 'drawing', 'do': 'сидит'}))
    case('голубь ночью (птица, by day-clip)', 'птица ночью', lambda L, C: H(L).update(kind='bird', night={'by': 'day-clip', 'do': 'клюёт', 'fit': 'x'}))
    case('человек под открытым небом в дождь (дневной ролик)', 'под открытым небом',
         lambda L, C: _rain_open(L, C, f0, a0))
    case('герой с cover неверного вида', 'cover', lambda L, C: H(L).update(cover='шляпа'))
    case('газета ночью (dayOnly + day-clip)', 'ночью нужно ночное', lambda L, C: _day_only(L, C, f0, a0))
    case('заявлен ролик, которого нет', 'своего ролика', lambda L, C: _no_clip(L, C, f0, a0))
    case('пустой кадр (героев с роликом нет)', 'пустой кадр', mut_cfg=lambda L, C: _empty(L, C, f0))
    case('ветра на кадре нет (неподвижность в ветер)', 'ветра нет', mut_cfg=lambda L, C: _no_wind(L, C))
    return res


def _rain_open(L, C, f0, a0):   # без cover: зонт/газета снимаются, иначе случай не красный
    f = next(q for q in C['frames'] if q['name'] == f0['name'])
    f.setdefault('effects', {}).setdefault('weather', {})['rain'] = True
    a = next(q for q in f['effects']['actors']['list'] if q['id'] == a0['id'])
    a['media'].pop('rain', None)
    L['frames'][f0['name']]['heroes'][a0['id']].update(kind='person', sky='open', rain={'by': 'day-clip', 'do': 'сидит под дождём'})
    L['frames'][f0['name']]['heroes'][a0['id']].pop('cover', None)


def _day_only(L, C, f0, a0):
    f = next(q for q in C['frames'] if q['name'] == f0['name'])
    a = next(q for q in f['effects']['actors']['list'] if q['id'] == a0['id'])
    if not any(v.get('video') for v in _vids(a['media'], 'day')):
        return False
    a['media'].pop('night', None)
    R = L['frames'][f0['name']]['heroes'][a0['id']]
    R['day'] = dict(R.get('day') or {}, dayOnly=True, do='читает газету')
    R['night'] = {'by': 'day-clip', 'do': 'читает газету', 'fit': 'x'}


def _no_clip(L, C, f0, a0):
    f = next(q for q in C['frames'] if q['name'] == f0['name'])
    a = next(q for q in f['effects']['actors']['list'] if q['id'] == a0['id'])
    a['media']['night'] = 'drawing'
    L['frames'][f0['name']]['heroes'][a0['id']]['night'] = {'by': 'clip', 'do': 'ночной ролик'}


def _empty(L, C, f0):
    f = next(q for q in C['frames'] if q['name'] == f0['name'])
    f['effects']['actors'] = {'list': []}
    L['frames'][f0['name']]['heroes'] = {}


def _no_wind(L, C):
    f = next((q for q in C['frames'] if q.get('kind') != 'interior'), None)
    if f is None:
        return False
    f.setdefault('effects', {})['wind'] = {'on': False}
    L['frames'][f['name']].pop('windNone', None)
