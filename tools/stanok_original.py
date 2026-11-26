"""Шаг станка «оригинал» (e2.0.29): архивное фото, по которому сделан рисунок кадра, → кадр здания.

  python3 tools/stanok.py original tests/<slug> <кадр> <фото> --year 1927 [--approx] --credit '{"hy": "…", "ru": "…", "en": "…"}' [--url https://pastvu.com/p/…]
        [--crop u0,v0,u1,v1] [--fit x0,y0,x1,y1 | --pins "pu,pv:fu,fv; pu,pv:fu,fv"] [--dry-run]
  python3 tools/stanok.py original tests/<slug> <кадр> --remove        # у кадра больше нет фото (пункт меню на нём неактивен; гейт G20 — красный)
  python3 tools/stanok.py original tests/<slug> <кадр> --center u,v [--license …]   # e2.0.30: только точка центра / лицензия у уже подключённого фото
  python3 tools/stanok.py originals tests/<slug> [--from work/originals/<slug>.md] [--dry-run]   # e2.0.30: все кадры из файла данных «G»

ТОЧКА ЦЕНТРА (e2.0.30, отзыв Нарека): --center u,v — место на ФОТО (доли фото), которое при открытии «Оригинала» стоит ровно под шторкой
посередине экрана (то же место, что в середине рисунка). Без --center станок берёт точку фото под серединой кадра по месту fit.
Движок ставит фото так, что эта точка — под шторкой, а фото закрывает экран (см. e2/src/fx/original.js). У КАЖДОГО кадра должно быть фото
с точкой центра — иначе гейт G20 красный (missing()).

Файл данных work/originals/<slug>.md (готовит «G») — таблица markdown, строка = кадр; столбцы по заголовку (порядок любой):
  | кадр | фото | год | автор | архив | лицензия | url | центр | crop | fit | pins |
  кадр — имя кадра (pogos_a); фото — путь от корня репозитория или от work/originals/ (пусто или «—» — фото ещё нет, кадр в списке пустых);
  год — «1927» или «~1930» (около); автор — имя латиницей или «неизвестен»; архив — PastVu / Wikimedia Commons; лицензия — «PD», «CC BY-SA 4.0»;
  центр — «u,v» (доли фото); crop/fit/pins — как у original. Кадр, у которого фото с тем же url уже подключено, не переносится заново —
  обновляются только центр, лицензия и подпись.

Что делает: фото (обрезанное --crop, если на нём полоса водяного знака) → frames/<кадр>_orig.webp (длинная сторона ≤ 1400 px, WebP q82);
место фото на кадре — effects.original.photo.fit в building.e2.json (через схему, как все шаги станка); лист проверки
tests/<slug>/report/original_<кадр>.jpg (слева — фото полупрозрачно поверх рисунка, справа — шторка: половина рисунок, половина фото).

Место фото (fit — прямоугольник в долях кадра, может выходить за кадр; масштаб по x и y один — фото не тянется):
  auto (по умолчанию) — по контурам: карты контуров рисунка и фото (Собель, размытие), перебор масштаба, сдвиг — корреляция БЕЗ среднего
        (TM_CCOEFF_NORMED; урок §12: обычное произведение даёт 0,5 и чужому кадру); условие «по месту»: фото накрывает ≥ 45 % кадра и само видно ≥ 60 %.
        Рисунок Gemini не копия фото (ракурс и пропорции свои): авто попадает на фронтальных кадрах; на остальных — смотреть лист и ставить --pins.
  --pins — пары точек «фото → кадр» в долях (крест колокольни на фото → крест на рисунке; низ стены → низ стены): масштаб и сдвиг по МНК.
  --fit  — прямоугольник руками.
"""
import json
import os
import re
from pathlib import Path

import numpy as np
from PIL import Image

import stanok_actor
import stanok_insert as si

CFG = 'building.e2.json'
MAX_SIDE = 1400
AUTO_W = 240              # ширина кадра при поиске по контурам (быстро, контуры крупных форм)
COVER_FRAME, COVER_PHOTO = 0.45, 0.60
WEAK = 0.30               # совпадение ниже — авто ненадёжно, станок просит --pins


class OrigError(SystemExit):
    def __init__(self, msg):
        super().__init__('ОШИБКА original: ' + msg)


def _gray(img):
    return np.asarray(img.convert('L'), dtype=np.float32)


def _edges(g, blur):
    import cv2
    g = cv2.GaussianBlur(g, (0, 0), 1.2)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    m = np.sqrt(gx * gx + gy * gy)
    m = np.clip(m / (np.percentile(m, 99) + 1e-6), 0, 1)
    return cv2.GaussianBlur(m, (0, 0), blur)


def auto_fit(drawing, photo):
    """Место фото на рисунке по контурам. Возвращает (fit, score)."""
    import cv2
    d = _gray(drawing)
    W = AUTO_W
    H = int(round(W * d.shape[0] / d.shape[1]))
    de = _edges(cv2.resize(d, (W, H), interpolation=cv2.INTER_AREA), 2.0)
    p0 = _gray(photo)
    best = None
    for s in np.geomspace(0.3, 1.6, 40):          # высота фото — доля высоты кадра
        ph = int(round(s * H))
        pw = int(round(ph * p0.shape[1] / p0.shape[0]))
        if pw < 40 or ph < 40:
            continue
        pe = _edges(cv2.resize(p0, (pw, ph), interpolation=cv2.INTER_AREA), 2.0)
        mx, my = int(pw * 0.3), int(ph * 0.3)
        pad = cv2.copyMakeBorder(de, my, my, mx, mx, cv2.BORDER_REFLECT)
        if pad.shape[0] < ph or pad.shape[1] < pw:
            continue
        r = cv2.matchTemplate(pad, pe, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.mgrid[0:r.shape[0], 0:r.shape[1]]
        X0, Y0 = xs - mx, ys - my
        ow = np.clip(np.minimum(X0 + pw, W) - np.maximum(X0, 0), 0, None)
        oh = np.clip(np.minimum(Y0 + ph, H) - np.maximum(Y0, 0), 0, None)
        ok = (ow * oh >= COVER_FRAME * W * H) & (ow * oh >= COVER_PHOTO * pw * ph)
        if not ok.any():
            continue
        _, v, _, loc = cv2.minMaxLoc(np.where(ok, r, -1).astype(np.float32))
        x0, y0 = loc[0] - mx, loc[1] - my
        if best is None or v > best[1]:
            best = ([x0 / W, y0 / H, (x0 + pw) / W, (y0 + ph) / H], float(v))
    if best is None:
        raise OrigError('по контурам место не нашлось (фото слишком другое по пропорциям) — поставь --pins или --fit')
    return [round(float(x), 4) for x in best[0]], round(best[1], 3)


def parse_pins(text):
    """«pu,pv:fu,fv; pu,pv:fu,fv» → [((pu, pv), (fu, fv)), …] (доли фото → доли кадра), не меньше двух пар."""
    out = []
    for part in [q for q in re.split(r'[;|]', str(text)) if q.strip()]:
        a, _, b = part.partition(':')
        try:
            pu, pv = [float(x) for x in a.split(',')]
            fu, fv = [float(x) for x in b.split(',')]
        except ValueError:
            raise OrigError('--pins: пара «%s» — нужно «pu,pv:fu,fv» (доли фото : доли кадра)' % part.strip())
        out.append(((pu, pv), (fu, fv)))
    if len(out) < 2:
        raise OrigError('--pins: нужно не меньше двух пар точек (масштаб и сдвиг), получено %d' % len(out))
    return out


def pins_fit(pins, photo_size, frame_size):
    """Масштаб (один на x и y) и сдвиг по МНК из пар точек; возвращает fit в долях кадра."""
    PW, PH = photo_size
    W, H = frame_size
    A, b = [], []
    for (pu, pv), (fu, fv) in pins:
        A.append([pu * PW, 1, 0]); b.append(fu * W)
        A.append([pv * PH, 0, 1]); b.append(fv * H)
    (s, tx, ty), *_ = np.linalg.lstsq(np.array(A, float), np.array(b, float), rcond=None)
    if s <= 0:
        raise OrigError('--pins: точки дали отрицательный масштаб — пары перепутаны местами?')
    return [round(float(x), 4) for x in (tx / W, ty / H, (tx + s * PW) / W, (ty + s * PH) / H)]


def parse_nums(text, n, who):
    v = [float(x) for x in re.split(r'[,; ]+', str(text).strip()) if x]
    if len(v) != n:
        raise OrigError('%s: нужно %d чисел через запятую, получено «%s»' % (who, n, text))
    return v


def parse_center(text):
    u, v = parse_nums(text, 2, '--center') if isinstance(text, str) else [float(x) for x in text]
    if not (0 <= u <= 1 and 0 <= v <= 1):
        raise OrigError('--center — доли фото 0…1, получено %r' % (text,))
    return [round(u, 4), round(v, 4)]


def auto_center(fit):
    """Точка фото под серединой кадра по месту fit (то же место, что в середине рисунка); от края фото не ближе 0,15."""
    x0, y0, x1, y1 = fit
    c = lambda t: round(min(0.85, max(0.15, t)), 4)
    return [c((0.5 - x0) / ((x1 - x0) or 1)), c((0.5 - y0) / ((y1 - y0) or 1))]


def update(bdir, cfg, f, frame, fdir, center=None, license=None, dry=False):
    """Только точка центра / лицензия / размер у уже подключённого фото (файл и место fit не трогаются)."""
    rec = ((f.get('effects') or {}).get('original') or {}).get('photo')
    if not rec:
        raise OrigError('у кадра %s нет фото — сначала original <здание> %s <фото> --year … --credit …' % (frame, frame))
    if center is not None:
        rec['center'] = parse_center(center)
    elif 'center' not in rec:
        rec['center'] = auto_center(rec['fit'])
    if license is not None:
        rec['license'] = str(license)
    of = fdir / ('%s_orig.webp' % frame)
    if of.is_file():
        rec['size'] = list(Image.open(of).size)
    if dry:
        print('[dry-run] кадр %s: центр %s, лицензия %s' % (frame, rec['center'], rec.get('license', '—')))
        return rec
    stanok_actor.check_cfg(bdir, cfg)
    stanok_actor.save_cfg(bdir, cfg, fdir)
    print('кадр %s: центр %s, лицензия %s, размер %s' % (frame, rec['center'], rec.get('license', '—'), rec.get('size')))
    return rec


def missing(cfg):
    """Кадры без «Оригинала» или без точки центра — [(кадр, что не так)]. Пусто — у каждого кадра есть фото и центр (гейт G20)."""
    out = []
    for f in cfg.get('frames', []):
        rec = ((f.get('effects') or {}).get('original') or {}).get('photo')
        if not rec:
            out.append((f.get('name'), 'нет фото «Оригинала»'))
        elif not rec.get('center'):
            out.append((f.get('name'), 'нет точки центра (center)'))
    return out


UNKNOWN = {'hy': 'հեղինակն անհայտ է', 'ru': 'автор неизвестен', 'en': 'author unknown'}


def _clean(v):
    return re.sub(r'[*`]', '', v or '').strip()


def norm_row(r):
    """Строка таблицы «G» (любой из двух видов: столбцы станка или «Кадр | Название | Файл фото | Источник | Лицензия | Центр (x, y) | …»)
    → {кадр, фото, год, approx, автор, архив, лицензия, url, центр, crop, fit, pins, ref}. ref — снимок «только референс» (на сайт не идёт)."""
    g = lambda *keys: next((_clean(v) for k, v in r.items() for key in keys if k.startswith(key)), '')
    src = g('источник')
    url = g('url') or (re.search(r'\((https?://[^)\s]+)\)', r.get('источник', '') or '') or [None, ''])[1]
    lic_raw = g('лицензия')
    low = lic_raw.lower()
    m = re.search(r'CC BY(?:-SA)? \d\.\d', lic_raw)
    lic = m.group(0) if m else ('PD' if ('pd' in low or 'достояни' in low) else lic_raw)
    ref = 'референс' in low and not m   # «Референс / PD-…» — права не подтверждены: на сайт не идёт, пока «G» не впишет лицензию без «референс»
    year = g('год')
    if not year:
        ys = re.findall(r'\b(1[89]\d\d|20\d\d)\b', re.sub(r'\[[^\]]*\]\([^)]*\)', '', src))
        year = ys[0] if ys else ''
        if ys and re.search(r'(ок\.|около|~)\s*' + ys[0], src):
            year = '~' + year
    author = g('автор')
    if not author:
        ma = re.search(r'автор\s+([^,;()\[\]]+)', lic_raw + ' ' + src)
        author = ma.group(1).strip() if ma else 'неизвестен'
    arch = g('архив') or ('PastVu' if 'pastvu' in url else 'Wikimedia Commons' if 'wikimedia' in url else '')
    c = g('центр')
    nums = re.findall(r'\d*\.\d+|\d+', c)
    crop = g('crop') or ('0,0,1,0.974' if 'pastvu' in url else '')   # у снимков PastVu внизу полоса водяного знака
    return {'кадр': g('кадр'), 'фото': g('файл фото', 'фото'), 'год': year, 'автор': author, 'архив': arch, 'лицензия': lic, 'url': url,
            'центр': ','.join(nums[:2]) if len(nums) >= 2 else '', 'crop': crop, 'fit': g('fit'), 'pins': g('pins'), 'ref': ref}


def read_table(md):
    """work/originals/<slug>.md → [строки norm_row] (первая таблица markdown со столбцами «кадр» и «фото»/«файл фото»)."""
    rows, head = [], None
    for line in Path(md).read_text(encoding='utf-8').splitlines():
        t = line.strip()
        if not t.startswith('|'):
            if head and rows:
                break
            continue
        cells = [c.strip() for c in t.strip('|').split('|')]
        if head is None:
            low = [_clean(c).lower() for c in cells]
            if 'кадр' in low and any(c in ('фото', 'файл фото') for c in low):
                head = low
            continue
        if all(set(c) <= set('-: ') for c in cells):
            continue
        rows.append(norm_row(dict(zip(head, cells + [''] * (len(head) - len(cells))))))
    if head is None:
        raise OrigError('%s: нет таблицы со столбцами «кадр» и «фото»' % md)
    return rows


def credit_of(author, archive):
    a = (author or '').strip()
    unk = not a or a.lower() in ('неизвестен', 'автор неизвестен', 'unknown', 'аноним', '—', '-')
    tail = (' / ' + archive.strip()) if archive and archive.strip() not in ('—', '-') else ''
    return {l: (UNKNOWN[l] if unk else a) + tail for l in ('hy', 'ru', 'en')}


def originals(bdir, md=None, dry=False):
    """Все кадры здания из файла данных «G». Возвращает список пустых кадров (фото ещё нет)."""
    slug = si.bpath(bdir).name
    md = Path(md) if md else si.ROOT / 'work' / 'originals' / ('%s.md' % slug)
    if not md.is_file():
        raise OrigError('нет файла данных %s («G» готовит work/originals/<здание>.md)' % md)
    cfg = json.loads((si.bpath(bdir) / CFG).read_text(encoding='utf-8'))
    names = [f.get('name') for f in cfg.get('frames', [])]
    rows = {r.get('кадр'): r for r in read_table(md)}
    empty = []
    for n in names:
        r = rows.get(n)
        val = lambda k: str(r.get(k) or '').strip() if r else ''
        ph = val('фото')
        if not r or not ph or ph in ('—', '-'):
            empty.append(n)
            print('кадр %s: фото нет в %s — пустой' % (n, md.name))
            continue
        if r.get('ref'):
            empty.append(n)
            print('кадр %s: снимок «только референс» (лицензия: %s) — на сайт не идёт, кадр пустой' % (n, val('лицензия')))
            continue
        src = Path(ph)
        if not src.is_absolute():
            src = (si.ROOT / ph) if (si.ROOT / ph).is_file() else md.parent / ph
        year = val('год')
        approx = year.startswith(('~', '≈', 'около', 'c.'))
        year = year.lstrip('~≈').replace('около', '').replace('c.', '').strip()
        cur = ((next(f for f in cfg['frames'] if f.get('name') == n).get('effects') or {}).get('original') or {}).get('photo')
        opt = dict(center=val('центр') or None, license=val('лицензия') or None)
        if cur and val('url') and cur.get('url') == val('url') and (si.frames_dir(bdir) / ('%s_orig.webp' % n)).is_file():
            original(bdir, n, None, dry=dry, **opt)
            if not dry:                                    # подпись и год — из файла данных (фото и место прежние)
                c2 = json.loads((si.bpath(bdir) / CFG).read_text(encoding='utf-8'))
                rec = next(f for f in c2['frames'] if f.get('name') == n)['effects']['original']['photo']
                rec.update(credit=credit_of(val('автор'), val('архив')), year=year, approx=approx)
                stanok_actor.check_cfg(bdir, c2)
                stanok_actor.save_cfg(bdir, c2, si.frames_dir(bdir))
            continue
        original(bdir, n, str(src), year=year, approx=approx, credit=credit_of(val('автор'), val('архив')), url=val('url') or None,
                 crop=val('crop') or None, fit=val('fit') or None, pins=val('pins') or None, dry=dry, **opt)
    if empty:
        print('ПУСТЫЕ кадры (нет фото в %s): %s — гейт G20 будет красным, пока их нет' % (md, ', '.join(empty)))
    return empty


def sheet(drawing, photo, fit, out):
    """Лист проверки: слева фото на 55 % поверх рисунка, справа шторка посередине."""
    fr = drawing.convert('RGB')
    W, H = fr.size
    x0, y0, x1, y1 = fit
    p = photo.convert('RGB').resize((max(1, int((x1 - x0) * W)), max(1, int((y1 - y0) * H))))
    lay = fr.copy()
    lay.paste(p, (int(round(x0 * W)), int(round(y0 * H))))
    mix = Image.blend(fr, lay, 0.55)
    half = fr.copy()
    half.paste(lay.crop((W // 2, 0, W, H)), (W // 2, 0))
    t = Image.new('RGB', (W * 2 + 12, H), 'white')
    t.paste(mix, (0, 0)); t.paste(half, (W + 12, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    t.resize((t.width // 2, t.height // 2)).save(out, quality=84)


def original(bdir, frame, photo_path=None, year=None, approx=False, credit=None, url=None, crop=None, fit=None, pins=None, remove=False, dry=False,
             center=None, license=None):
    p = si.bpath(bdir) / CFG
    if not p.is_file():
        raise OrigError('нет %s в %s (шаг для зданий на e2)' % (CFG, si.bpath(bdir)))
    cfg = json.loads(p.read_text(encoding='utf-8'))
    f = stanok_actor.frame_cfg(cfg, frame, 'original')
    fdir = si.frames_dir(bdir)
    eff = f.setdefault('effects', {})
    if remove:
        eff.setdefault('original', {})['photo'] = False
        if not dry:
            stanok_actor.save_cfg(bdir, cfg, fdir)
        print('%sкадр %s: фото убрано (файл %s_orig.webp остаётся в frames/ — ничего не удаляем)' % ('[dry-run] ' if dry else '', frame, frame))
        return None
    if not photo_path and (center is not None or license is not None):
        return update(bdir, cfg, f, frame, fdir, center=center, license=license, dry=dry)
    if not photo_path or not year or not credit:
        raise OrigError('нужны фото, --year и --credit (см. stanok.py original без аргументов)')
    try:
        cred = json.loads(credit) if isinstance(credit, str) else credit
    except json.JSONDecodeError as e:
        raise OrigError('--credit — JSON {"hy": …, "ru": …, "en": …}: %s' % e)
    src = Path(photo_path)
    if not src.is_absolute():
        src = Path.cwd() / src
    if not src.is_file():
        raise OrigError('нет файла фото %s' % src)
    ph = Image.open(src)
    ph.load()
    ph = ph.convert('RGB')
    if crop:
        u0, v0, u1, v1 = parse_nums(crop, 4, '--crop')
        if not (0 <= u0 < u1 <= 1 and 0 <= v0 < v1 <= 1):
            raise OrigError('--crop — доли фото 0…1, u0 < u1, v0 < v1')
        ph = ph.crop((round(u0 * ph.width), round(v0 * ph.height), round(u1 * ph.width), round(v1 * ph.height)))
    k = min(1.0, MAX_SIDE / max(ph.size))
    if k < 1:
        ph = ph.resize((round(ph.width * k), round(ph.height * k)), Image.LANCZOS)
    day = fdir / ('%s.webp' % frame)
    if not day.is_file():
        raise OrigError('нет рисунка кадра %s — сначала intake/layers' % day)
    drawing = Image.open(day)
    if fit:
        how, score, box = 'fit', None, [round(x, 4) for x in parse_nums(fit, 4, '--fit')]
    elif pins:
        how, score, box = 'pins', None, pins_fit(parse_pins(pins), ph.size, drawing.size)
    else:
        how = 'auto'
        box, score = auto_fit(drawing, ph)
    if not (box[0] < box[2] and box[1] < box[3]):
        raise OrigError('место фото перевёрнуто: %r' % box)
    ov_w = min(box[2], 1) - max(box[0], 0)
    ov_h = min(box[3], 1) - max(box[1], 0)
    if ov_w <= 0.2 or ov_h <= 0.2:
        raise OrigError('фото почти не лежит на кадре (%r) — проверь --fit/--pins' % box)
    rec = {'year': str(year), 'approx': bool(approx), 'credit': cred, 'fit': box, 'how': how, 'size': [ph.width, ph.height],
           'center': parse_center(center) if center is not None else auto_center(box)}
    if license:
        rec['license'] = str(license)
    if url:
        rec['url'] = url
    if score is not None:
        rec['score'] = score
    rep = si.bpath(bdir) / 'report' / ('original_%s.jpg' % frame)
    out = fdir / ('%s_orig.webp' % frame)
    if dry:
        print('[dry-run] кадр %s: фото %dx%d → %s; место %s (%s%s)' % (frame, ph.width, ph.height, out.name, box, how, ', совпадение %.3f' % score if score is not None else ''))
        return rec
    eff.setdefault('original', {})['photo'] = rec
    stanok_actor.check_cfg(bdir, cfg)              # сначала схема (без файлов): ошибка в записи — фото в frames/ не пишется
    tmp = out.with_name(out.name + '.tmp')          # через временный файл: в копии здания кадры — ссылки, запись не должна уйти в оригинал по ссылке
    ph.save(tmp, 'WEBP', quality=82, method=6)
    os.replace(tmp, out)
    eff.setdefault('original', {})['photo'] = rec
    stanok_actor.save_cfg(bdir, cfg, fdir)
    sheet(drawing, ph, box, rep)
    print('кадр %s: фото %dx%d → %s (%d КБ); место %s (%s%s); лист: %s' % (frame, ph.width, ph.height, out.relative_to(si.bpath(bdir)), out.stat().st_size // 1024, box, how,
                                                                       ', совпадение %.3f' % score if score is not None else '', rep))
    if how == 'auto' and score < WEAK:
        print('ВНИМАНИЕ: совпадение контуров %.3f < %.2f — посмотри лист; не на месте — повтори с --pins (крест → крест, угол → угол)' % (score, WEAK))
    return rec
