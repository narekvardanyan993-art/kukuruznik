#!/usr/bin/env python3
"""Самопроверка сборщика страниц (tools/build_pages.py): испорченные настройки должны ОСТАНАВЛИВАТЬ сборку с понятным текстом.

  python3 tools/test_build_pages.py

Берёт настоящие настройки Кукурузника и тестовых зданий, портит копию (один дефект за раз) и запускает настоящую сборку
во временной копии сайта (кадры — пустые файлы-заглушки). Для каждого дефекта проверяет: сборка остановилась (SystemExit),
в сообщении есть ожидаемый русский текст, на диск в beta/ ничего не записано. Целые настройки должны собираться.
Код выхода 0 — всё как ожидалось. publish_beta.py запускает это перед каждой публикацией.
"""
import copy
import os
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages as bp   # noqa: E402

ROOT = bp.ROOT


def make_site(tmp, bdirs):
    """Временная копия сайта: только имена файлов (пустые заглушки) — сборка проверяет их наличие, содержимое не читает."""
    site = tmp / 'site'
    site.mkdir()
    (site / 'CNAME').write_text('chka.am\n')
    for f in ('kukuruznik/icons/favicon.png', 'kukuruznik/icons/apple-touch-icon.png', 'kukuruznik/og.jpg', 'assets/favicon-32.png', 'assets/icon-180.png'):
        (site / f).parent.mkdir(parents=True, exist_ok=True)
        (site / f).write_bytes(b'')
    for bd in bdirs:
        b = bp.load_building(bd)
        base = site / bp.site_path(bd, b['framesDir'])
        base.mkdir(parents=True, exist_ok=True)
        for f in b['frames']:
            for suf in ('', '_depth', '_bg', '_bg_depth', '_building', '_env', '_win2', '_sunset', '_night'):
                (base / (f['name'] + suf + '.webp')).write_bytes(b'')
    return site


def make_root(tmp, bdir, building):
    root = tmp / 'root'
    (root / bdir).mkdir(parents=True, exist_ok=True)
    (root / bdir / 'building.json').write_text(building if isinstance(building, str) else json.dumps(building, ensure_ascii=False, indent=1), encoding='utf-8')
    return root


def run_case(name, bdir, mutate, expect, remove=None):
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-build-'))
    try:
        site = make_site(tmp, [bdir])
        b = copy.deepcopy(bp.load_building(bdir))
        out = mutate(b)
        root = make_root(tmp, bdir, out if isinstance(out, str) else b)
        if remove:
            (site / remove).unlink()
        try:
            bp.build_beta(site, [bdir], root=root)
            return name, False, 'сборка НЕ остановилась'
        except SystemExit as e:
            msg = str(e)
        if expect not in msg:
            return name, False, 'сообщение без ожидаемого текста «%s»:\n%s' % (expect, msg)
        if (site / 'beta').exists():
            return name, False, 'сборка остановилась, но на диск в beta/ что-то записано'
        return name, True, msg.split('\n')[1].strip('• ') if '\n' in msg else msg
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def set_(path_fn):
    def f(b):
        path_fn(b)
        return b
    return f


def page_config(html_text):
    """CONFIG из собранной страницы (JSON, вшитый в страницу)."""
    a = html_text.index('var CONFIG = ') + len('var CONFIG = ')
    return json.JSONDecoder().raw_decode(html_text[a:])[0]


def strings(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)
    elif isinstance(o, str):
        yield o


def check_stamps():
    """s24: адреса кадров и масок в собранных страницах — со ?v=<хэш содержимого файла> (кэш Safari), у ВСЕХ зданий. Возвращает (ok, строки отчёта)."""
    out, ok = [], True
    HEX = re.compile(r'\?v=[0-9a-f]{8}$')
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-stamp-'))
    try:
        bdirs = ['kukuruznik', 'tests/lenin', 'tests/test-1']
        site = make_site(tmp, bdirs)
        bp.build_beta(site, bdirs)
        for bd in bdirs:
            cfg = page_config((site / 'beta' / bd / 'index.html').read_text(encoding='utf-8'))
            urls = [u for fr in cfg['FRAMES'] for u in strings(fr) if u.endswith(('.webp', '.png')) or '?v=' in u]
            masks = [s['motionVideo']['mask'] for s in cfg['SCENE'] if s.get('motionVideo')]
            clips = [c['src'] for s in cfg['SCENE'] if s.get('motionVideo') for c in s['motionVideo'].get('clips', [])]
            bad = [u for u in urls + masks if not HEX.search(u)]
            badc = [c for c in clips if not HEX.search(c)]   # s25: ролики тоже со ?v
            good = bool(urls) and not bad and not badc
            ok &= good
            out.append('%s  %s: адресов кадров %d, масок %d, роликов %d — все со ?v=<хэш>%s%s' % ('OK   ' if good else 'ОШИБКА', bd, len(urls), len(masks), len(clips), (', без: ' + ', '.join(bad[:3])) if bad else '', (', ролики без ?v: ' + ', '.join(badc[:2])) if badc else ''))
        # хэш = содержимое настоящего файла кадра Ленина, а живая страница Ленина (place_live_files + build_live) получает те же хэши
        cfg = page_config((site / 'beta' / 'tests/lenin' / 'index.html').read_text(encoding='utf-8'))
        fdir = ROOT / 'tests' / 'lenin' / 'frames'
        wrong = [u for u in strings(cfg['FRAMES']) if '?v=' in u and u.split('?v=')[1] != bp.file_hash(fdir / posixpath_name(u))]
        bp.place_live_files(site, 'lenin')
        bp.build_live(site, ['lenin'], engine_from=site / 'beta' / 'engine')
        live = page_config((site / 'lenin' / 'index.html').read_text(encoding='utf-8'))
        pair = lambda c: sorted((posixpath_name(u), u.split('?v=')[1]) for u in strings(c['FRAMES']) + strings(c['SCENE']) if '?v=' in u)
        strings_l = lambda o: list(strings(o))
        same = [(posixpath_name(u), u.split('?v=')[1]) for u in strings_l(live['FRAMES'])] == [(posixpath_name(u), u.split('?v=')[1]) for u in strings_l(cfg['FRAMES'])]
        good = not wrong and same
        # s25: ролик — ?v у mp4 и тот же в запасном webm; движок (mvSetClip из viewer.js) срезает ?v перед .mp4 → .webm и возвращает; файл webm находится
        vids = [c['src'] for s in cfg['SCENE'] if s.get('motionVideo') for c in s['motionVideo'].get('clips', [])]
        vids_ok = bool(vids) and all(HEX.search(v) and (fdir / posixpath_name(v).replace('.mp4', '.webm')).is_file() and (fdir / posixpath_name(v)).is_file() for v in vids)
        js = engine_js_check(vids[0]) if vids else 'нет роликов'
        good = good and vids_ok and js is None
        ok &= good
        out.append('%s  хэш = содержимое настоящего файла (tests/lenin/frames); живой Ленин получает ровно те же хэши, что бета%s' % ('OK   ' if good else 'ОШИБКА', (' — не совпали: ' + ', '.join(wrong[:3])) if wrong else ''))
        out.append('%s  ролики синемаграфа: %d клипов со ?v=<хэш mp4+webm>, mp4 и webm на месте, mvSetClip: с H.264 — .mp4?v, без — .webm?v%s' % ('OK   ' if vids_ok and js is None else 'ОШИБКА', len(vids), (' — ' + js) if js else ''))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # новый файл с прежним именем -> другой адрес (ради этого всё и делается); соседние файлы — прежние
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-stamp-'))
    try:
        site = make_site(tmp, ['kukuruznik'])
        def urls_of():
            bp.build_beta(site, ['kukuruznik'])
            c = page_config((site / 'beta' / 'kukuruznik' / 'index.html').read_text(encoding='utf-8'))
            return {posixpath_name(u): u for u in strings(c['FRAMES']) if '?v=' in u}
        a = urls_of()
        (site / 'kukuruznik' / 'frames' / 'v_angle_0.webp').write_bytes(b'new picture')
        b2 = urls_of()
        changed = sorted(k for k in a if a[k] != b2[k])
        good = changed == ['v_angle_0.webp'] and len(a) > 5
        ok &= good
        out.append('%s  файл кадра изменился при том же имени -> другой ?v= только у него (изменились: %s)' % ('OK   ' if good else 'ОШИБКА', ', '.join(changed) or '—'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ok, out


def check_with_building():
    """s25: publish_engine --with-building — новый движок + УЖЕ живое здание (Ленин) в одной сборке. Копия «живого сайта»: старый движок e1.4, старый Ленин
    (одна заглушка кадра), главная со «старой» карточкой. Без здания сборка живых останавливается (так было до s25); с ним — проходит,
    ночь/sway/snow/видео попадают в живую папку, живое == бета. Возвращает (ok, строки отчёта)."""
    import publish_engine as pe
    out, ok = [], True
    def rec(name, good, extra=''):
        nonlocal ok
        ok &= bool(good)
        out.append('%s  %s%s' % ('OK   ' if good else 'ОШИБКА', name, (' — ' + extra) if extra else ''))
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-withb-'))
    try:
        site = make_site(tmp, ['kukuruznik'])
        (site / 'engine').mkdir()
        (site / 'engine' / 'VERSION').write_text('e1.4\n')
        (site / 'engine' / 'viewer.js').write_text('// старый движок\n')
        (site / 'lenin' / 'frames').mkdir(parents=True)
        (site / 'lenin' / 'index.html').write_text('<html>старый Ленин</html>')
        (site / 'lenin' / 'frames' / 'lenin_1.webp').write_bytes(b'')
        hub0 = (ROOT / 'index.html').read_text(encoding='utf-8')
        old_hub = hub0.replace('Площадь Ленина · Ереван', 'Площадь СТАРАЯ · Ереван')
        (site / 'index.html').write_text(old_hub, encoding='utf-8')
        (site / '404.html').write_text((ROOT / '404.html').read_text(encoding='utf-8').replace("lenin: 'lenin/', ", ''), encoding='utf-8')
        bp.build_beta(site, ['kukuruznik', 'tests/lenin'])
        bd = bp.live_buildings(site=site)
        # 1. без здания: старая папка Ленина не годится новой сборке — стоп (то, из-за чего флаг понадобился)
        try:
            bp.build_live(site, bd, engine_from=site / 'beta' / 'engine')
            stop = 'сборка НЕ остановилась'
        except SystemExit as e:
            stop = None if 'lenin_1_night.webp' in str(e) else 'не тот текст: ' + str(e)[:150]
        rec('без --with-building: живой Ленин со старой папкой — сборка останавливается (недостающие кадры ночи/sway)', not stop, stop or '')
        # 2. с зданием: папка из исходника + карточка главной + 404, потом сборка живых на движке беты
        files = bp.place_live_files(site, 'lenin') + bp.place_hub_and_404(site, 'lenin')
        try:
            bp.build_live(site, bd, engine_from=site / 'beta' / 'engine')
            err = None
        except SystemExit as e:
            err = str(e)[:300]
        rec('с --with-building: сборка живых зданий проходит настройки без ошибок', err is None, err or '')
        if err is None:
            rec('движок в живых = %s' % bp.engine_version(), (site / 'engine' / 'VERSION').read_text().strip() == bp.engine_version() and bp.engine_files(site / 'engine') == bp.engine_files(bp.ENGINE))
            fr = site / 'lenin' / 'frames'
            need = ['lenin_1_night.webp', 'lenin_1_sway.png', 'lenin_1_snow.webp', 'lenin_1_motion_1.mp4', 'lenin_1_motion_1.webm', 'lenin_1_motion_mask.png', 'lenin_1_win2.webp']
            miss = [n for n in need if not (fr / n).is_file()] + [n for n in ('about.html', 'history.html', 'og.jpg', 'card.webp') if not (site / 'lenin' / n).is_file()]
            rec('в живой папке: ночь, sway, snow, видео mp4+webm, маска, about/history/og/card', not miss, ', '.join(miss))
            cfg = page_config((site / 'lenin' / 'index.html').read_text(encoding='utf-8'))
            f0 = cfg['FRAMES'][0]
            rec('живая страница Ленина ссылается на ночь/sway/snow со ?v', all(k in f0 and '?v=' in f0[k] for k in ('night', 'sway', 'snow')))
            rec('живое == проверенная бета (CONFIG страницы, файлы frames побайтно)', not bp.live_vs_beta_config(site, 'lenin'), '; '.join(bp.live_vs_beta_config(site, 'lenin')))
            (fr / 'lenin_1_sway.png').write_bytes(b'x')
            bad = bp.live_vs_beta_config(site, 'lenin')
            rec('порча файла живой папки ловится сверкой с бетой', bool(bad) and 'lenin_1_sway.png' in bad[0])
            rec('главная: карточка Ленина на месте, остальное как было; 404: lenin в known',
                (site / 'index.html').read_text(encoding='utf-8') == hub0 and "lenin: 'lenin/'" in (site / '404.html').read_text(encoding='utf-8') and files[-2:] == ['index.html', '404.html'])
        # 3. чужая правка главной вне карточки — стоп
        (site / 'index.html').write_text(old_hub.replace('<h1>', '<h1 class="x">', 1), encoding='utf-8')
        try:
            bp.place_hub_and_404(site, 'lenin')
            hub_stop = 'не остановилась'
        except SystemExit as e:
            hub_stop = None if 'не только карточкой' in str(e) else str(e)[:150]
        rec('главная на сайте с чужим отличием вне карточки — публикация останавливается', not hub_stop, hub_stop or '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # что скрипт вправе менять в main: с флагом — ещё папка здания, главная, 404; без флага — как раньше
    a0, a1 = pe.allowed_paths(['kukuruznik']), pe.allowed_paths(['kukuruznik', 'lenin'], 'lenin')
    good = (a0('engine/viewer.js') and a0('beta/x') and a0('kukuruznik/index.html') and not a0('lenin/frames/a.webp') and not a0('index.html') and not a0('404.html')
            and a1('lenin/frames/a.webp') and a1('index.html') and a1('404.html') and a1('lenin/index.html') and not a1('kukuruznik/frames/a.webp') and not a1('tools/x.py') and not a1('assets/x.css'))
    rec('allowed_paths: без флага как раньше; с флагом + папка здания, главная, 404; остальное нельзя', good)
    # флаг с неизвестным адресом — стоп до любых действий с git
    old_argv = sys.argv
    sys.argv = ['publish_engine.py', '--with-building', 'nope', '--dry-run']
    try:
        pe.main()
        why = 'не остановился'
    except SystemExit as e:
        why = None if 'нет тестового здания' in str(e) else str(e)[:150]
    finally:
        sys.argv = old_argv
    rec('--with-building с неизвестным адресом — СТОП до git', not why, why or '')
    return ok, out


def check_postcard():
    """s26 (e1.27): открытка «в сторис» — табличка из building.json у ОБОИХ настоящих зданий (название hy/ru/en, годы, chka.am/<здание>) вшита в
    страницу (CONFIG.POSTCARD); движок подключает postcard.js раньше viewer.js; у кнопок открытки и окна «Настроить» есть тексты на трёх языках;
    имя файла открытки прежнее (.png — скачивание на ПК, .jpg — «Поделиться» на телефоне). Возвращает (ok, строки отчёта)."""
    out, ok = [], True
    def rec(name, good, extra=''):
        nonlocal ok
        ok &= bool(good)
        out.append('%s  открытка: %s%s' % ('OK   ' if good else 'ОШИБКА', name, (' — ' + extra) if extra else ''))
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-card-'))
    try:
        bdirs = ['kukuruznik', 'tests/lenin']
        site = make_site(tmp, bdirs)
        bp.build_beta(site, bdirs)
        for bd, url in (('kukuruznik', 'chka.am/kukuruznik'), ('tests/lenin', 'chka.am/lenin')):
            html_text = (site / 'beta' / bd / 'index.html').read_text(encoding='utf-8')
            cfg = page_config(html_text)
            pc = cfg.get('POSTCARD') or {}
            good = isinstance(pc.get('name'), dict) and all((pc['name'].get(l) or '').strip() for l in ('hy', 'ru', 'en')) and re.fullmatch(r'\d{4}–\d{4}', str(pc.get('years', ''))) and pc.get('url') == url
            rec('%s — табличка в странице (%s, %s, %s)' % (bd, pc.get('name', {}).get('hy'), pc.get('years'), pc.get('url')), good)
            a, b = html_text.find('postcard.js?v='), html_text.find('viewer.js?v=')
            rec('%s — postcard.js подключён раньше viewer.js' % bd, 0 <= a < b)
            rec('%s — файл открытки %s' % (bd, cfg.get('POSTCARD_FILE')), str(cfg.get('POSTCARD_FILE', '')).endswith('.png'))
            ui = cfg['UI_I18N']
            miss = [k for k in ('postcard', 'fullscreen', 'cardTitle', 'cardLine', 'cardSave', 'cardSaveBack', 'cardDlNote', 'cardDlFront', 'cardDlBack', 'cardReady', 'cardGrpDate', 'cardToday', 'cardMyYear', 'cardExhibit', 'cardRare', 'cardRareB', 'sizeNormal', 'sizeLarge', 'cardGrpMoment', 'cardGrpBack', 'cardDawn', 'cardBlue', 'cardBack', 'cardBackHint', 'cardCode', 'cardShow', 'cardTo', 'cardShowOn') if not all((ui.get(k) or {}).get(l) for l in ('hy', 'ru', 'en'))]
            rec('%s — тексты кнопок и окна на hy/ru/en' % bd, not miss, ', '.join(miss))
            ids = [i for i in ('cardBtn', 'fsBtn', 'pActs', 'cardCfg', 'cardPrev', 'cardLine', 'cardGo', 'cardToast', 'cardFlash', 'cardDateSeg', 'cardYear', 'cardNo', 'cardRareB', 'sizeSeg', 'cardTod', 'cardTime', 'cardWx', 'cardBack', 'cardPrevB', 'cardShow', 'cardTo', 'cardLine', 'cardShowOn') if 'id="%s"' % i not in html_text]
            rec('%s — пара кнопок, окно (превью, «Сохранить», дата, подпись) и плашка в странице' % bd, not ids, ', '.join(ids))
            rec('%s — отдельной кнопки «Настроить» нет (e1.28), «Свой ракурс» убран (e1.30)' % bd, 'id="cardCfgBtn"' not in html_text and 'cardHold' not in html_text and 'cardAim' not in html_text)
            rec('%s — e1.32: без «плёнки» и без подсказки под превью; «шоу» в интерфейсе нет — «Праздник»' % bd, 'id="cardFilm"' not in html_text and 'data-i18n="cardHint"' not in html_text and 'шоу' not in html_text.lower() and 'Во время праздника' in html_text
                and ui.get('cardShowOn', {}).get('ru') == 'Во время праздника' and ui.get('cardShowOn', {}).get('hy') == 'Տոնի ժամանակ' and ui.get('cardShowOn', {}).get('en') == 'During the celebration' and not any('шоу' in (v.get('ru') or '').lower() or 'show' in (v.get('en') or '').lower().split() for v in ui.values() if isinstance(v, dict)))
            cwx = re.findall(r'data-cwx="(\w+)"', html_text)
            rec('%s — в «Моменте» только заметные эффекты: снег, дождь, туман (замер s30)' % bd, cwx == ['snow', 'rain', 'fog'], str(cwx))
            rec('%s — своя строка и «Кому» — в группе «Оборот»' % bd, html_text.find('data-grp="back"') < html_text.find('id="cardLine"') and html_text.find('data-grp="back"') < html_text.find('id="cardTo"') and 'maxlength="30"' in html_text)
            grp = re.findall(r'<section class="cc-grp" data-grp="(\w+)"( hidden)?', html_text)
            rec('%s — группы окна (e1.35): Момент, Дата, Оборот — все видны, по порядку; «Подписи» (язык) нет' % bd, grp == [('moment', ''), ('date', ''), ('back', '')], str(grp))
            rec('%s — e1.35: своего переключателя языка в окне открытки нет (язык = язык страницы)' % bd, 'data-clang' not in html_text and 'cardGrpSign' not in html_text)
            rec('%s — номер экспоната в странице (%s)' % (bd, pc.get('no')), isinstance(pc.get('no'), int) and pc['no'] >= 1)
        rec('postcard.js скопирован в beta/engine/', (site / 'beta' / 'engine' / 'postcard.js').is_file())
        nos = [page_config((site / 'beta' / bd / 'index.html').read_text(encoding='utf-8')).get('POSTCARD', {}).get('no') for bd in bdirs]
        rec('номера экспонатов разные у разных зданий (%s)' % nos, len(set(nos)) == len(nos))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ok, out


CARD_CHECK_TIMEOUT = 900   # pp-25: было 180 с — на Mac mini M2 8 ГБ мало для 28 случаев в Chrome


def check_card_check():
    """s27: проверка открытки на телефоне (check_site → «прогулка») и размещение по зданию. (1) Тексты кода: перехватчик share ставится на телефоне ДО
    загрузки, шаг проверяет JPEG 1080×1920 и один вызов; путь ПК (PNG-скачивание) на месте; Date.now для postcard.js подменяется (одинаковые открытки у
    двух копий сайта). (2) Настоящий Chrome на странице-подделке: зелёная и пять красных (нет файла / не тот размер / PNG / два вызова / без файла) —
    tools/test_card_check.mjs; нет Chrome — пропуск. (3) Размещение: viewer.js передаёт карту здания в postcard.js, у postcard.js три размера таблички
    и запасные места штемпеля. Возвращает (ok, строки отчёта)."""
    import subprocess
    out, ok = [], True
    def rec(name, good, extra=''):
        nonlocal ok
        ok &= bool(good)
        out.append('%s  открытка/проверка: %s%s' % ('OK   ' if good else 'ОШИБКА', name, (' — ' + extra) if extra else ''))
    T = ROOT / 'tools'
    cs, cc = (T / 'check_site.mjs').read_text(encoding='utf-8'), (T / 'card_check.mjs').read_text(encoding='utf-8')
    rec('check_site: share подменяется на телефоне до загрузки, шаг общий с быстрой проверкой',
        "from './card_check.mjs'" in cs and 'if (mobile) await page.evaluateOnNewDocument(SHARE_HOOK)' in cs and 'phoneCardStep(page' in cs and 'CARD_DETERMINISM' in cs)
    rec('check_site: путь ПК (скачивание PNG, blob + a.download) без изменений', "window.__lastImageBlob && window.__download ? true : null" in cs and "'walk-10-postcard.png'" in cs)
    rec('шаг «Открытка → окно → Сохранить» общий для телефона и ПК (e1.28), окно закрывается после шага',
        'export async function cardTapSave' in cc and 'await cardTapSave(page, { click, sleep })' in cs and 'cardTapSave(page, { click, sleep, back })' in cc and 'await cardSheetClose(page, sleep)' in cs)
    rec('шаг телефона: без оборота 1 файл, с оборотом 2 (e1.29); check_card_phone проверяет оба случая; Math.random для postcard.js подменяется',
        'back: true' in (T / 'check_card_phone.mjs').read_text(encoding='utf-8') and 'Math.random = function' in cc and "backCases" in (T / 'test_card_check.mjs').read_text(encoding='utf-8'))
    rec('шаг телефона: JPEG, 1080×1920, один вызов, файл за 20 с', "'image/jpeg'" in cc and 'f.w !== 1080 || f.h !== 1920' in cc and 'const need = back ? 2 : 1' in cc and 'r.n !== taps' in cc and 'shareMs = 20000' in cc)
    rec('e1.35: с оборотом — два нажатия (по файлу на share), оба файла непустые; кадр после «Показать» не сбрасывается — проверка на настоящей странице',
        "cc-go2" in cc and 'пустая: однотонная' in cc and 'export async function cardFrameKeepStep' in cc and 'cardFrameKeepStep(page' in (T / 'check_card_phone.mjs').read_text(encoding='utf-8'))
    vj = (ROOT / 'engine' / 'viewer.js').read_text(encoding='utf-8')
    rec('e1.36: компьютер — один клик = два скачивания (card-front.jpg, card-back.jpg) + плашка-ссылки; share только на телефоне/планшете; второй шаг — сразу оборот',
        'if (!TOUCH_DEV) { desktopSave(back); return; }' in vj and "'card-back.jpg'" in vj and 'id="cardDl"' in (ROOT / 'engine' / 'page.html').read_text(encoding='utf-8')
        and '&& TOUCH_DEV;' in vj and 'if (goBack && cfg.back && shareOK) { deliverCard(cfg.card, cfg.back);' in vj and 'export async function desktopCardStep' in cc and 'function sideChecks' in cc)
    rec('e1.35: праздник открытки — на текущем кадре (frameIndex), файлы собираются заранее (toBlob), share — по одному файлу',
        'var fi = frameIndex, st = PARADE_STYLES[fi];' in vj and 'function cardFilesPrep()' in vj and 'shareFile(f, function () { goStep(second); })' in vj)
    rec('check_card_phone.mjs — быстрая проверка одной страницы на том же шаге', "phoneCardStep" in (T / 'check_card_phone.mjs').read_text(encoding='utf-8'))
    for f in ('card_check.mjs', 'check_card_phone.mjs', 'test_card_check.mjs', 'check_site.mjs'):
        r = subprocess.run(['node', '--check', str(T / f)], capture_output=True, text=True)
        rec('node --check tools/%s' % f, r.returncode == 0, r.stderr.strip()[-150:])
    try:   # pp-25: 28 случаев в настоящем Chrome на Mac mini 8 ГБ идут дольше 180 с; прогресс по случаям — в выводе test_card_check.mjs
        r = subprocess.run(['node', str(T / 'test_card_check.mjs')], capture_output=True, text=True, timeout=CARD_CHECK_TIMEOUT)
    except subprocess.TimeoutExpired as e:
        part = e.stdout.decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
        last = [l for l in part.splitlines() if l.startswith(('▶', '  ↳'))][-2:]
        rec('настоящий Chrome: test_card_check.mjs уложился в %d с' % CARD_CHECK_TIMEOUT, False, 'не уложился; последний случай: %s' % (' / '.join(last) or 'не начался (запуск Chrome?)'))
        r = None   # остальные проверки группы идут дальше
    if r is None:
        pass
    elif r.returncode == 2:
        out.append('ПРОПУЩЕНО  открытка/проверка: нет Chrome для puppeteer — зелёная/красные случаи не прогнаны (%s)' % r.stdout.strip()[-100:])
    else:
        rec('настоящий Chrome: зелёная и красные случаи (test_card_check.mjs)', r.returncode == 0, '' if r.returncode == 0 else (r.stdout + r.stderr).strip()[-300:])
    vj, pj = (ROOT / 'engine' / 'viewer.js').read_text(encoding='utf-8'), (ROOT / 'engine' / 'postcard.js').read_text(encoding='utf-8')
    rec('viewer.js передаёт карту здания в открытку', 'function cardBuildingMask' in vj and 'cfg.mask = cardBuildingMask()' in vj and 'cfg.mask : cardBuildingMask()' in vj and "projectB(f, 0, 0)" in vj)
    rec('viewer.js: «табло» при смене языка; «Свой ракурс» убран из цикла кадра; «Показать» снимает сцену и возвращает её; лицо без своей строки (e1.30)',
        'function tabloSwap' in vj and 'tabloSwap(function () {' in vj and 'tiltHold' not in vj and 'function shoot(w)' in vj and 'sceneRestore(S)' in vj and "o.line = '';" in vj and "CWX = ['snow', 'rain', 'fog']" in vj)
    dj = (ROOT / 'engine' / 'details.js').read_text(encoding='utf-8')
    rec('«Во время праздника» (e1.31): шоу снимается на кадре и секунде из building.json, парад замораживается и обрывается, кадр и сцена возвращаются',
        all(k in vj for k in ('function shootRun', 'function cardShowCfg', 'function frameJump', 'paradeFreeze', 'paradeStop', 'w.show && !!cardShowCfg(w)', "cardSet.show")) and all(k in dj for k in ('paradeFreeze: freezeParade', 'paradeStop: stopParadeNow', 'par.fix')))
    rec('postcard.js (e1.32): оборот — бумага, «от руки», «Кому», марка + штемпель, одна строка выходных данных (без рамок, заголовка, «Куда», индекса); на табличке нет адреса — он в дуге штемпеля; старая бумага на лице',
        'function composeBack' in pj and 'o.to' in pj and 'o.time' in pj and 'function code(seed)' in pj and 'function topLine' not in pj and 'function agedPaper' in pj and 'o.paperBack' in pj
        and 'ПОЧТОВАЯ КАРТОЧКА' not in pj and 'Индекс предприятия' not in pj and 'x.fillText(o.url' not in pj and 'String(o.url).toUpperCase()' in pj)
    pp = sorted((ROOT / 'engine' / 'paper').glob('*.webp')) if (ROOT / 'engine' / 'paper').exists() else []
    rec('бумага открытки (e1.33): engine/paper — 1–2 webp, каждый ≤ 200 КБ; грузится заранее в простое, после шрифтов и не раньше data-loaded=all (cardPaperWhenLoaded), открытка ждёт её в проверке (paperReady)', 1 <= len(pp) <= 2 and all(q.stat().st_size <= 200 * 1024 for q in pp) and 'function cardPaperLoad' in vj and "engineUrl('paper/' + name)" in vj and 'cardFontsLoad().then(cardPaperWhenLoaded)' in vj and "getAttribute('data-loaded') === 'all'" in vj and 'paperReady: cardPaperReady' in vj and 'cardPaperLoad().then(function () { if (bodyEl' in vj,
        ', '.join('%s %d КБ' % (q.name, q.stat().st_size // 1024) for q in pp))
    rec('окно (e1.32): 2D-настройки (язык, дата, оборот, строка, «Кому») перерисовываются сразу, «Показать» — только для сцены', 'function redraw2D' in vj and "wantKey(cfg.want) !== cfg.srcKey" in vj and vj.count('redraw2D(') >= 7)
    rec('postcard.js: карта здания, три размера таблички, запасные места штемпеля', 'function bldMap' in pj and all(k in pj for k in ('PQ.full', 'PQ.compact', 'PQ.mini')) and 'function stampPlace' in pj and 'waves: waves' in pj)
    return ok, out


LENIN_E136_REF = '092b51b'   # pp-26: main до релиза e1.54 (07.11.2026) — живой Ленин на движке e1.36, эталон вида Ленина
LENIN_LOOK_TIMEOUT = 900
# pp-27 (08.11.2026): светлая кайма снята в самих слоях здания кадров 1–4. Эталон вида = движок e1.36 и все файлы Ленина с 092b51b,
# КРОМЕ этих четырёх слоёв — они подменяются утверждёнными чищеными (sha256 ниже). Любая другая правка слоя здания — красный
# (sha), любая правка движка/ночи/снега/других кадров — красный (снимки), как и раньше.
LENIN_BUILDING_FIXED = {
    'lenin_1_building.webp': '6714fd7f3f1c3f669512a3e203b8d319ee14362e47834af8a756a2c721c5debb',
    'lenin_2_building.webp': 'df00206dbf3bfddc256f48e79c9a15fd68d37c58cd64b39aa9b29a2f4aaa52af',
    'lenin_3_building.webp': '60aaf4c5752197860412dde6c2ce048d1bde1877d444047b4a2786e5d12bc3d4',
    'lenin_4_building.webp': '8d0d042166b300264a5d835118282b265fa4777759d1d1bc20dc37032760eb85',
}
# 16.11.2026: ночь кадров 1–2 переписана 09.11 (d731521: подсветка статуи, пятна фонарей, свет города; Нарек одобрил) — в эталон
# идут эти утверждённые байты (sha256), а не ночь 092b51b. Порог снимков прежний; любая другая правка этих файлов — красный (sha).
LENIN_NIGHT_FIXED = {
    'lenin_1_night.webp': '2cb074b31d362d70f2c4ec1a8dec5567a882dbf1047c9f99f2a744b0dcd18a14',
    'lenin_2_night.webp': 'ff10c597c4138d783839fdf829c2815d1d7d3697cb093e9e34cea1ec874b1a29',
}
LENIN_REF_FIXED = dict(LENIN_BUILDING_FIXED, **LENIN_NIGHT_FIXED)
# 16.11.2026, вариант (а) (Нарек одобрил): e1.36 рисует новую ночь иначе (окна nightWins), поэтому снимки НОЧИ КАДРОВ 1–2 сверяются
# не с e1.36, а со снимком e1.62 одобренной ночи: движок e1.62 из git (LENIN_E162_REF, engine/VERSION = e1.62) + утверждённые байты
# ночи (sha выше). Остальные снимки — по-прежнему против e1.36. Порог lenin_look.mjs не меняется.
LENIN_E162_REF = '7d76d59'
LENIN_E162_SHOTS = ['night-f0', 'night-f1']


def check_lenin_look():
    """pp-26 (07.11.2026): Ленин на текущем движке ≈ эталон e1.36. Эталон — копия сайта из git (LENIN_E136_REF: engine/ e1.36 + lenin/),
    кандидат — та же копия, где Ленин собран сейчас так же, как его соберёт publish_engine (place_live_files + build_live c рабочим engine/).
    tools/lenin_look.mjs снимает обе в одном Chrome с виртуальным временем: день кадры 1–5, ночь 1–5, снег; отличие сверх шума — КРАСНЫЙ.
    Самопроверка: подменённая «матовая» ночь обязана краснеть. Нет Chrome — ПРОПУЩЕНО. Возвращает (ok, строки).
    pp-27: слои здания кадров 1–4 в эталоне = утверждённые чищеные (LENIN_BUILDING_FIXED); рабочие файлы обязаны совпасть с ними по sha256
    (эта часть идёт и без Chrome)."""
    import subprocess
    import hashlib
    out, ok = [], True
    def rec(name, good, extra=''):
        nonlocal ok
        ok &= bool(good)
        out.append('%s  Ленин ≈ e1.36: %s%s' % ('OK   ' if good else 'ОШИБКА', name, (' — ' + extra) if extra else ''))
    T = ROOT / 'tools'
    r = subprocess.run(['node', '--check', str(T / 'lenin_look.mjs')], capture_output=True, text=True)
    rec('node --check tools/lenin_look.mjs', r.returncode == 0, r.stderr.strip()[-150:])
    g = subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-t', LENIN_E136_REF], capture_output=True, text=True)
    if g.stdout.strip() != 'commit':
        out.append('ПРОПУЩЕНО  Ленин ≈ e1.36: в git нет эталона %s (неполная копия репозитория)' % LENIN_E136_REF)
        return ok, out
    tmp = Path(tempfile.mkdtemp(prefix='chka-lenin-look-'))
    try:
        ref, cand = tmp / 'ref', tmp / 'cand'
        ref.mkdir()
        ar = subprocess.run(['git', '-C', str(ROOT), 'archive', LENIN_E136_REF, '--', 'CNAME', '404.html', 'assets', 'engine', 'lenin'], capture_output=True)
        if ar.returncode != 0:
            rec('эталон из git', False, ar.stderr.decode('utf-8', 'replace')[-200:])
            return ok, out
        subprocess.run(['tar', '-x', '-C', str(ref)], input=ar.stdout, check=True)
        rec('эталон: движок e1.36', (ref / 'engine' / 'VERSION').read_text(encoding='utf-8').strip() == 'e1.36')
        fdir = ROOT / 'tests' / 'lenin' / 'frames'
        wrong = [n for n, h in sorted(LENIN_BUILDING_FIXED.items())
                 if not (fdir / n).is_file() or hashlib.sha256((fdir / n).read_bytes()).hexdigest() != h]
        rec('слои здания кадров 1–4 = утверждённая чистка каймы 08.11 (sha256, pp-27)', not wrong, ', '.join(wrong))
        wrong_n = [n for n, h in sorted(LENIN_NIGHT_FIXED.items())
                   if not (fdir / n).is_file() or hashlib.sha256((fdir / n).read_bytes()).hexdigest() != h]
        rec('ночь кадров 1–2 = утверждённая ночь 09.11 (d731521, sha256)', not wrong_n, ', '.join(wrong_n))
        wrong += wrong_n
        old = [n for n in LENIN_REF_FIXED if (ref / 'lenin' / 'frames' / n).is_file()]
        rec('эталон: в 092b51b есть все 4 старых слоя здания и 2 старые ночи (подменяются утверждёнными)', len(old) == len(LENIN_REF_FIXED))
        for n, h in LENIN_REF_FIXED.items():   # в эталон — именно утверждённые байты (по sha), а не то, что сейчас лежит в рабочей папке
            if n not in wrong:
                shutil.copyfile(fdir / n, ref / 'lenin' / 'frames' / n)
        shutil.copytree(ref, cand)
        bp.place_live_files(cand, 'lenin', root=ROOT)
        bp.build_live(cand, ['lenin'], engine_from=ROOT / 'engine', root=ROOT)
        lk = bp.engine_version(ROOT / bp.engine_name('lenin'))   # Ленин заморожен на engine-k/ (FROZEN), а не на рабочем engine/
        rec('кандидат: Ленин собран на своём движке %s/ %s' % (bp.engine_name('lenin'), lk), 'content="%s"' % lk in (cand / 'lenin' / 'index.html').read_text(encoding='utf-8'))
        # эталон ночи 1–2 (вариант а): та же сборка, что у кандидата, но движок — e1.62 из git (LENIN_E162_REF), ночь — утверждённые байты
        ref62, eng62 = tmp / 'ref62', tmp / 'engine62'
        eng62.mkdir()
        ae = subprocess.run(['git', '-C', str(ROOT), 'archive', LENIN_E162_REF, 'engine'], capture_output=True)
        if ae.returncode != 0:
            rec('эталон ночи 1–2: движок e1.62 из git %s' % LENIN_E162_REF, False, ae.stderr.decode('utf-8', 'replace')[-200:])
            return ok, out
        subprocess.run(['tar', '-x', '-C', str(eng62)], input=ae.stdout, check=True)
        rec('эталон ночи 1–2: движок из %s = e1.62' % LENIN_E162_REF, (eng62 / 'engine' / 'VERSION').read_text(encoding='utf-8').strip() == 'e1.62')
        shutil.copytree(ref, ref62)
        bp.place_live_files(ref62, 'lenin', root=ROOT)
        bp.build_live(ref62, ['lenin'], root=ROOT)          # Ленин заморожен (FROZEN → engine-k/): engine/ ему не нужен
        fk = bp.engine_name('lenin')
        rec('эталон ночи 1–2: Ленин на замороженном %s/' % fk, fk != 'engine' and (ref62 / fk / 'VERSION').is_file())
        shutil.rmtree(ref62 / fk)                            # временная копия: движок Ленина — снимок e1.62 из git, а не рабочий engine-k/
        shutil.copytree(eng62 / 'engine', ref62 / fk)
        bad62 = [n for n, h in sorted(LENIN_NIGHT_FIXED.items())
                 if hashlib.sha256((ref62 / 'lenin' / 'frames' / n).read_bytes()).hexdigest() != h]
        rec('эталон ночи 1–2: в сборке e1.62 лежит утверждённая ночь 09.11 (sha256)', not bad62, ', '.join(bad62))
        try:   # один путь листания на всех трёх копиях: снег и ночь зависят от пути (снимки по частям давали ложный красный снег)
            r = subprocess.run(['node', str(T / 'lenin_look.mjs'), '--a', str(ref), '--a2', str(ref62), '--a2-shots', ','.join(LENIN_E162_SHOTS),
                                '--b', str(cand), '--out', str(tmp / 'shots'), '--selftest'], capture_output=True, text=True, timeout=LENIN_LOOK_TIMEOUT)
        except subprocess.TimeoutExpired:
            rec('снимки уложились в %d с' % LENIN_LOOK_TIMEOUT, False)
            return ok, out
        if r.returncode == 2:
            out.append('ПРОПУЩЕНО  Ленин ≈ e1.36: нет Chrome для puppeteer — снимки не сняты (%s)' % r.stdout.strip()[-100:])
        else:
            lines = [l for l in r.stdout.splitlines() if l.startswith(('OK', 'ОШИБКА', 'итого'))]
            rec('день 1–5, ночь 3–5, снег — как e1.36, ночь 1–2 — как снимок e1.62 одобренной ночи 09.11; подменённая ночь ловится (tools/lenin_look.mjs)',
                r.returncode == 0, '' if r.returncode == 0 else ' | '.join(l for l in lines if not l.startswith('OK'))[-500:] or (r.stdout + r.stderr).strip()[-300:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ok, out


def engine_js_check(clip_src):
    """Запускает настоящий mvSetClip из engine/viewer.js (node, заглушка видео): с H.264 адрес = base + mp4?v, без — base + webm?v;
    старый адрес без ?v ведёт себя как раньше. Возвращает None (всё верно) или текст ошибки."""
    import subprocess
    code = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('function mvSetClip(S, j) {'), b = src.indexOf('function mvOpen(', a);
if (a < 0 || b < 0) { console.log('нет mvSetClip в viewer.js'); process.exit(0); }
const mvSetClip = new Function('return (' + src.slice(a, b).trim().replace(/\}\s*$/, '}') + ')')();
const run = (s, h264) => { const S = { clips: [{ src: s }], base: 'B/', h264, v: { load() {} } }; mvSetClip(S, 0); return S.v.src; };
const q = process.argv[2], bad = [];
const base = q.split('?')[0], qs = q.slice(base.length), webm = base.replace(/\.mp4$/, '.webm');
if (run(q, true) !== 'B/' + q) bad.push('H.264: ' + run(q, true));
if (run(q, false) !== 'B/' + webm + qs) bad.push('без H.264: ' + run(q, false));
if (run(base, true) !== 'B/' + base) bad.push('старый адрес H.264: ' + run(base, true));
if (run(base, false) !== 'B/' + webm) bad.push('старый адрес без H.264: ' + run(base, false));
console.log(bad.join('; '));
"""
    r = subprocess.run(['node', '-e', code, str(bp.ENGINE / 'viewer.js'), clip_src], capture_output=True, text=True)
    return None if r.returncode == 0 and not r.stdout.strip() else (r.stdout.strip() or r.stderr.strip()[-200:])


def posixpath_name(u):
    return u.split('?')[0].rsplit('/', 1)[-1]


def _viewer_fingerprints(site, slugs):
    """Отпечатки просмотрщиков (tools/check_site_fps.mjs viewerFingerprint) живых зданий в копии сайта: {slug: hex|None}."""
    import json as _json
    import subprocess
    js = ("import { viewerFingerprint } from %s; const [root, ...ids] = process.argv.slice(1);"
          "console.log(JSON.stringify(Object.fromEntries(ids.map((id) => [id, viewerFingerprint(root, { id, kind: 'viewer', url: '/' + id + '/' })]))));"
          % _json.dumps((ROOT / 'tools' / 'check_site_fps.mjs').as_uri()))
    r = subprocess.run(['node', '--input-type=module', '-e', js, str(site)] + list(slugs), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError('check_site_fps.mjs: ' + r.stderr.strip()[-300:])
    return _json.loads(r.stdout)


def check_fps_rules():
    """18.11: правила fps защитной проверки — tools/test_check_site_fps.mjs (без Chrome). Возвращает (ok, строки отчёта)."""
    import subprocess
    T = ROOT / 'tools'
    out, ok = [], True
    for f in ('check_site_fps.mjs', 'test_check_site_fps.mjs'):
        r = subprocess.run(['node', '--check', str(T / f)], capture_output=True, text=True)
        ok &= r.returncode == 0
        out.append('%s  fps-правила: node --check tools/%s%s' % ('OK   ' if r.returncode == 0 else 'ОШИБКА', f, '' if r.returncode == 0 else ' — ' + r.stderr.strip()[-150:]))
    r = subprocess.run(['node', str(T / 'test_check_site_fps.mjs')], capture_output=True, text=True, timeout=120)
    last = (r.stdout.strip().splitlines() or ['нет вывода'])[-1]
    ok &= r.returncode == 0
    out.append('%s  fps-правила: tools/test_check_site_fps.mjs — %s' % ('OK   ' if r.returncode == 0 else 'ОШИБКА', last))
    if r.returncode:
        out += ['       ' + l for l in r.stdout.splitlines() if l.startswith('FAIL')]
    return ok, out


def check_publish_hub():
    """s39: publish_hub выкладывает главную ВМЕСТЕ со всем, что меняет редизайн (общие стили/скрипты, about/history зданий с общим подвалом).
    Копия живого сайта — git archive origin/main. Красные случаи: старый список из трёх файлов (главная без hub.css), чужой подвал на странице,
    правка файла движка (меняет страницы зданий — чужие для publish_hub). Возвращает (ok, строки отчёта)."""
    import subprocess
    import tarfile
    import io
    import publish_hub as ph
    out, ok = [], True
    def rec(name, good, extra=''):
        nonlocal ok
        ok &= bool(good)
        out.append('%s  %s%s' % ('OK   ' if good else 'ОШИБКА', name, (' — ' + extra) if extra else ''))
    r = subprocess.run(['git', '-C', str(ROOT), 'archive', 'origin/main'], capture_output=True)
    if r.returncode:
        return True, ['OK     publish_hub: нет origin/main — проверка пропущена']
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-hub-'))
    try:
        site = tmp / 'site'
        site.mkdir()
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode='r:') as t:
            t.extractall(site)
        files = ph.payload(site=site)
        need = ['index.html', 'assets/hub.css', 'assets/hub-museum.css', 'assets/story.css', 'assets/chka-common.js', 'assets/chka-count.js', 'assets/hub.js',
                'assets/hub-pages.css', 'assets/history.css', 'assets/compare-kuk-photo-720.webp', 'assets/compare-kuk-drawing-720.webp',   # s40
                'kukuruznik/about.html', 'kukuruznik/history.html'] + ['%s/%s' % (s, n) for s in bp.test_live_slugs() for n in bp.OWN_PAGES] + ph.SALE_PAGES + ph.SALE_ASSETS   # С1
        miss = [f for f in need if f not in files]
        rec('publish_hub: едут главная, общие стили/скрипты и about/history всех живых зданий', not miss, ('нет: ' + ', '.join(miss)) if miss else '')
        rec('publish_hub: каждая страница едет со всеми своими файлами assets/', not ph.payload_problems(files), '; '.join(ph.payload_problems(files)[:3]))
        # 27.11: файлы, на которые ссылается главная (в т. ч. от корня «/assets/…» и листы стопки), едут с ней, даже если на main их нет
        hub_src = (ROOT / 'index.html').read_text(encoding='utf-8')
        lost = [f for f in ph.hub_needs(hub_src) if f not in files and not (site / f).exists()]
        rec('publish_hub: всё, на что ссылается главная, на сайте или едет коммитом (chka-count.js, hub-sheets/*)', not lost, ', '.join(lost))
        sheets = sorted(set(re.findall(r'src="(assets/hub-sheets/[^"?]+)', hub_src)))
        rec('publish_hub: листы стопки hub-sheets/* едут', bool(sheets) and all(f in files for f in sheets), ', '.join(f for f in sheets if f not in files))
        root_ref = ph.asset_refs({'index.html': b'<script src="/assets/chka-count.js?v=1"></script><img src="assets/hub-sheets/a.webp">'})
        rec('publish_hub: ссылка от корня /assets/… считается, как относительная', sorted(root_ref) == ['assets/chka-count.js', 'assets/hub-sheets/a.webp'], str(sorted(root_ref)))
        nocount = {k: v for k, v in files.items() if k != 'assets/chka-count.js'}
        rec('publish_hub: без chka-count.js по ссылке /assets/… — стоп', any('chka-count.js' in x for x in ph.payload_problems(nocount)))
        extra = [f for f in files if f.startswith('assets/') and f not in ph.asset_refs(files) and f not in ph.SHARED_ASSETS and f not in ph.SALE_ASSETS]
        rec('publish_hub: из assets/ едет только то, на что есть ссылка или постоянный список', not extra, ', '.join(extra[:3]))
        old = {k: v for k, v in files.items() if k in ('index.html', 'assets/hub-museum.css', 'kukuruznik/card.webp')}
        rec('publish_hub: старый список (index.html + hub-museum.css + card.webp) ловится — главная уехала бы без hub.css',
            any('assets/hub.css' in x for x in ph.payload_problems(old)))
        nosrc = {k: v for k, v in files.items() if k != 'assets/compare-kuk-drawing-720.webp'}
        rec('publish_hub (s40): картинка только из srcset тоже считается — без неё стоп', any('compare-kuk-drawing-720.webp' in x for x in ph.payload_problems(nosrc)))
        nosale = {k: v for k, v in files.items() if k != 'assets/sale.css'}
        rec('publish_hub (С1): без assets/sale.css страницы продажи не уезжают — стоп', any('assets/sale.css' in x for x in ph.payload_problems(nosale)))
        pages = {k: v.decode('utf-8') for k, v in files.items() if k.endswith(('about.html', 'history.html'))}
        old_look = [k for k, t in pages.items() if 'fonts.googleapis' in t or 'hub-pages.css' not in t or 'class="x-head' not in t or 'class="x-tabs' not in t or 'tiktok' in t.lower()]
        rec('страницы экспоната (s40): этикетка-шапка, вкладки, стиль главной; без Google-шрифтов и TikTok', not old_look, ', '.join(old_look))
        rec('publish_hub: подвал одинаковый на всех страницах', not ph.footer_problems(files), ', '.join(ph.footer_problems(files)))
        bad = dict(files)
        k = next(p for p in bad if p.endswith('about.html'))
        bad[k] = bad[k].replace(b'<footer class="foot', b'<footer class="foot old', 1)
        rec('publish_hub: чужой подвал на странице ловится', ph.footer_problems(bad) == [k])
        live = [d.decode('utf-8') for p, d in files.items() if p.endswith('.html') and not p.startswith('beta/') and p not in ph.SALE_PAGES]   # С1: страницы продажи — noindex намеренно (как был /buy)
        rec('publish_hub: живые страницы без noindex и без tests/', all('noindex' not in t and '"tests/' not in t and '/tests/' not in t for t in live))
        changed = [f for f, d in files.items() if not (site / f).is_file() or (site / f).read_bytes() != d]
        live_ids = bp.live_buildings(site=site)
        fp0 = _viewer_fingerprints(site, live_ids)
        live_engines = sorted({m for k in live_ids if (site / k / 'index.html').is_file()
                               for m in re.findall(r'src="\.\./([^"?]+)/viewer\.js', (site / k / 'index.html').read_text(encoding='utf-8', errors='ignore'))})
        for f, d in files.items():
            (site / f).parent.mkdir(parents=True, exist_ok=True)
            (site / f).write_bytes(d)
        # 18.11: fps check_site мерит только здания, чьи файлы меняются; выкладка главной (с синтетической правкой каждого её файла,
        # чтобы случай не пустел, когда main догнал ветку) не меняет отпечаток ни одного живого здания
        synth = tmp / 'site-fp'
        shutil.copytree(site, synth)
        for f in files:
            p = synth / f
            p.write_bytes(p.read_bytes() + (b'\n<!--fp-->' if f.endswith('.html') else b'\n/*fp*/' if f.endswith(('.css', '.js')) else b'\0'))
        fp1, fp2 = _viewer_fingerprints(site, live_ids), _viewer_fingerprints(synth, live_ids)
        rec('check_site fps: выкладка главной не меняет отпечаток живых зданий (%s) — fps у них не мерится' % ', '.join(live_ids),
            fp0 and fp0 == fp1 == fp2 and all(fp0.values()), 'было %s, стало %s / %s' % (fp0, fp1, fp2) if not (fp0 == fp1 == fp2) else 'отпечатков нет' if not fp0 or not all(fp0.values()) else '')
        # 23.12: живые здания стоят на e/<версия>/ (e2) и engine-k/; красный случай — на тех движках, что живые страницы берут на самом деле
        for e in live_engines:
            eng = synth / e / 'viewer.js'
            users = [k for k in live_ids if ('../%s/viewer.js' % e) in (synth / k / 'index.html').read_text(encoding='utf-8', errors='ignore')]
            before = _viewer_fingerprints(synth, live_ids)
            eng.write_bytes(eng.read_bytes() + b'\n// fp-red\n')
            after = _viewer_fingerprints(synth, live_ids)
            moved = [k for k in live_ids if after[k] != before[k]]
            rec('check_site fps (красный случай): правка %s/viewer.js меняет отпечаток ровно его зданий (%s) — у них fps мерится' % (e, ', '.join(users) or 'нет'),
                users and moved == users, '' if users and moved == users else 'изменились: %s' % moved)
        rec('check_site fps: живые движки найдены (e/<версия>/ и engine-k/): %s' % (', '.join(live_engines) or 'нет'),
            any(e.startswith('e/') for e in live_engines) and 'engine-k' in live_engines)
        # engine/ (e1) живые страницы больше не берёт: его правка не меняет отпечаток ни одного живого здания
        eng = synth / 'engine' / 'viewer.js'
        if eng.is_file():
            before = _viewer_fingerprints(synth, live_ids)
            eng.write_bytes(eng.read_bytes() + b'\n// fp-red\n')
            moved = [k for k in live_ids if _viewer_fingerprints(synth, live_ids)[k] != before[k]]
        else:
            moved = []
        rec('check_site fps: правка engine/viewer.js не меняет отпечаток ни одного живого здания', not moved, 'изменились: %s' % moved if moved else '')
        shutil.rmtree(synth, ignore_errors=True)
        aff = ph.affected_pages(site, changed)
        own = {p for p in files if p.endswith('.html')}
        sale_only = bool(changed) and all(f in ph.SALE_PAGES or f in ph.SALE_ASSETS for f in changed)   # витрина v2 (14.11): меняется только витрина
        if changed and not sale_only:
            # ветка отличается от origin/main по payload главной — index.html обязан попасть в затронутые.
            aff_ok = 'index.html' in aff and not ph.foreign_pages(site, changed, own)   # правка общего счётчика (chka-count.js) живые страницы не «чужие»
        else:
            # s45: main догнал ветку (Нарек уже опубликовал payload главной публикацией hub) — changed закономерно пуст,
            # и это не баг: affected_pages не обязана находить страницы без изменений. Защиту «ничего чужого» всё равно
            # проверяем на синтетическом дифф (меняем байт в payload-копии index.html на диске site, а не в files —
            # files публикации не трогаем), а что обнаружение живо — отдельно, той же синтетикой.
            synth_site = tmp / 'site-synth'
            shutil.copytree(site, synth_site)
            (synth_site / 'index.html').write_bytes(files['index.html'] + b'<!--synthetic s45-->')
            synth_aff = ph.affected_pages(synth_site, ['index.html'])
            # витрина v2: если отличается только витрина — затронуты ровно её страницы (не главная, не здания)
            aff_ok = (set(aff) <= set(ph.SALE_PAGES) if sale_only else not aff) and 'index.html' in synth_aff and set(synth_aff) <= own
        rec('publish_hub: меняются только главная и about/history (%d стр.)' % len(aff), aff_ok,
            ', '.join(sorted(set(aff) - (set(ph.SALE_PAGES) if sale_only else own))) if changed else ('обнаружение не сработало на синтетической правке index.html' if not aff_ok else ''))
        foreign = set(ph.affected_pages(site, changed + ['engine/viewer.js'])) - own
        rec('publish_hub: правка движка задела бы страницы зданий — это ловится', bool(foreign))
        # 23.12: «правка движка» — движки, которые живые страницы берут на самом деле (e/<версия>/, engine-k/); каждый по отдельности ловится
        live_pages = {'%s/index.html' % k for k in live_ids}
        caught = {e: sorted(set(ph.foreign_pages(site, ['assets/chka-count.js', e + '/viewer.js'], own)) & live_pages) for e in live_engines}
        e1_live = sorted(set(ph.affected_pages(site, ['engine/viewer.js'])) & live_pages)
        rec('publish_hub: правка только chka-count.js не делает живые страницы «чужими», а с ней вместе правка движка — по-прежнему ловится',
            not ph.foreign_pages(site, ['assets/chka-count.js'], own) and bool(live_engines) and all(caught.values()),
            'не ловится: %s' % ', '.join(e for e, v in caught.items() if not v) if live_engines and not all(caught.values()) else '' if live_engines else 'живых движков нет')
        rec('publish_hub: правка engine/viewer.js не меняет ни одной живой страницы (живые на e/<версия>/ и engine-k/)', not e1_live, ', '.join(e1_live))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ok, out


CURSOR_OK = {'pointer', 'var(--cp)', 'default', 'auto', 'inherit', 'grab', 'grabbing', 'ew-resize', 'not-allowed', 'text'}
CURSOR_FILES = ['index.html', 'kukuruznik/about.html', 'kukuruznik/history.html', 'tests/lenin/about.html', 'tests/lenin/history.html',
                'assets/hub.css', 'assets/hub-museum.css', 'assets/hub-pages.css', 'assets/story.css', 'assets/history.css',
                'assets/chka-common.js', 'assets/hub.js', 'assets/story.js', 'assets/history.js', 'assets/gallery.js', 'assets/i18n.js']


def cursor_problems(text):
    """Что на главной и страницах about/history рисует свой курсор или «круг у курсора»: cursor:url(), image-set, лупа (zoom-in/zoom-out,
    у неё круг), crosshair, none, переменные --cn/--cw из движка, стили курсора из скриптов. Пусто — только системный курсор."""
    bad = []
    for m in re.finditer(r'cursor\s*:\s*([^;}\n]+)', text):
        v = m.group(1).strip().rstrip(';').strip()
        v = re.sub(r'\s*!important$', '', v)
        if v.split(',')[0].strip() not in CURSOR_OK or 'url(' in v or 'image-set' in v:
            bad.append('cursor: ' + v)
    if re.search(r'--c[nw]\s*:', text):
        bad.append('--cn/--cw (курсоры движка)')
    if re.search(r'style\.cursor|\.cursor\s*=|cursor-?(ring|dot|follow)', text):
        bad.append('курсор из скрипта')
    return bad


def check_sale_pages():
    """Витрина v2 (14.11.2026; С1 — 11.11): страницы продажи надписи — /buy, /t, /i, /f, /pay, /thanks — из одного шаблона (tools/build_sale_pages.py).
    Файлы на диске и assets/spots/spots.json == шаблон; места и «продано» — из building.json (inscriptions + sale) и сходятся между собой;
    /t /i /f отличаются от /buy только src; /pay берёт src, место и текст только из белых списков; витрина сама никуда не перекидывает;
    счётчик на всех; красные случаи: испорченный sale, рассинхрон «продано», чужое место, двойная продажа, надпись без места, рукой правленая страница."""
    import build_sale_pages as bs
    import json
    out, ok = [], True
    def rec(name, good, extra=''):
        nonlocal ok
        ok &= bool(good)
        out.append('%s  %s%s' % ('OK   ' if good else 'ОШИБКА', name, (' — ' + extra) if extra else ''))
    def disk(f):
        return (ROOT / f / 'index.html').read_text(encoding='utf-8') if (ROOT / f / 'index.html').is_file() else ''
    snip = bs.SNIP.search(disk('buy'))
    snippet = snip.group(1) if snip else ''
    rec('sale: на всех страницах счётчик Cloudflare (<!--chka-analytics-->)', bool(snippet) and all(bs.SNIP.search(disk(f)) and bs.SNIP.search(disk(f)).group(1) == snippet for f in bs.PAGES), 'нет сниппета в buy/index.html' if not snippet else '')
    # 25.11: beacon Cloudflare подключает ТОЛЬКО assets/chka-count.js; страницы — тегом <script src data-token>, без своих копий логики
    import subprocess
    tracked = subprocess.run(['git', 'ls-files', '*.html'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    own = []
    for f in tracked:
        if f.startswith(('engine-k/', 'work/', 'report/', '_private/')) or not (ROOT / f).is_file():
            continue
        t = (ROOT / f).read_text(encoding='utf-8', errors='ignore')
        if 'cloudflareinsights' in t or 'data-cf-beacon' in t:
            own.append(f)
    rec('count: ни одна страница не подключает beacon сама (только через assets/chka-count.js)', not own, ', '.join(own[:5]))
    rec('count: в сниппете страниц — общий скрипт с токеном', snippet.startswith('<script src="/assets/chka-count.js?v=') and 'data-token="' in snippet and 'defer' in snippet)
    sale = bs.sale_block()
    spots = bs.load_spots()
    sold = bs.sold_from_building()
    pages = bs.build(sale, snippet)
    stale = [f for f in bs.PAGES if disk(f) != pages[f]]
    rec('sale: 6 страниц на диске == шаблон (build_sale_pages --check)', not stale, ('правлено руками или устарело: ' + ', '.join(stale) + ' — python3 tools/build_sale_pages.py') if stale else '')
    pj = (ROOT / bs.SPOTS_JSON).read_text(encoding='utf-8')
    rec('sale: публичный список мест %s == шаблон (sold из building.json)' % bs.SPOTS_JSON, pj == bs.public_json(spots, set(sold)))
    pub = json.loads(pj)
    keys = set().union(*[set(s) for s in pub['spots']])
    rec('sale: в публичном списке мест только геометрия и sold (без текстов и личных данных)', keys <= {'id', 'frame', 'type', 'x', 'y', 'cx', 'cy', 'max_len', 'crop', 'sold'}, ', '.join(sorted(keys)))
    rec('sale: вся витрина — один шаблон: /t /i /f == /buy с точностью до src кнопки',
        all(pages[f].replace('/pay/?src=' + src, '/pay/?src=@').replace('data-src="%s"' % src, 'data-src="@"') == pages['buy'].replace('/pay/?src=site', '/pay/?src=@').replace('data-src="site"', 'data-src="@"')
            for f, src in bs.CHANNELS.items()))
    rec('sale: кнопка каналов -> /pay/?src=tiktok|instagram|facebook|site, кнопка одна',
        all(pages[f].count('href="/pay/') == 1 and pages[f].count('class="btn cta"') == 1 and ('href="/pay/?src=%s"' % src) in pages[f] for f, src in bs.CHANNELS.items()) and [bs.CHANNELS[f] for f in ('t', 'i', 'f')] == ['tiktok', 'instagram', 'facebook'])
    rec('sale: витрина сама никуда не перекидывает (нет refresh / location.replace)',
        all('http-equiv="refresh"' not in pages[f] and 'location.replace' not in pages[f] for f in bs.CHANNELS))
    js = (ROOT / 'assets' / 'sale.js').read_text(encoding='utf-8')
    rec('sale: переход в sale.js только на /pay (data-page="pay"), утм из белого списка', js.count('location.replace') == 1 and js.index("page === 'pay'") < js.index('location.replace') and "ok.indexOf(m[1]) >= 0 ? m[1] : 'site'" in js)
    rec('sale: /pay передаёт в Polar место только из свободных, текст — только буквы; поля custom_field_data.<слаг> и reference_id',
        "free.indexOf(ms[1]) >= 0 ? ms[1] : ''" in js and "text.replace(/[^\\p{L}\\p{M}' +\\-]/gu, '')" in js and "'&custom_field_data.' + f[0]" in js and "'&reference_id='" in js)
    rec('sale: витрина меняет ссылку оплаты при выборе места и текста (&spot=, &text=)', "href += '&spot=' + st.spot.id" in js and "href += '&text=' + encodeURIComponent(textOf())" in js)
    free = [s['id'] for s in spots['spots'] if s['id'] not in sold]
    rec('sale: /pay — касса Polar, каналы %s, свободные места, поля %s, запасной переход без JS с utm_source=site' % (','.join(bs.PAY_CHANNELS), ','.join(bs.POLAR_FIELDS)),
        ('data-polar="%s"' % bs.POLAR_URL) in pages['pay'] and ('data-channels="%s"' % ','.join(bs.PAY_CHANNELS)) in pages['pay'] and ('data-spots="%s"' % ','.join(free)) in pages['pay']
        and ('data-fields="%s"' % ','.join(bs.POLAR_FIELDS)) in pages['pay'] and ('<noscript><meta http-equiv="refresh" content="3; url=%s?utm_source=site">' % bs.POLAR_URL) in pages['pay'])
    marks = lambda t: re.findall(r'<button type="button" class="spot( sold)?[^"]*" data-spot="([A-Z][0-9])"[^>]*?( disabled)?>', t)
    m = marks(pages['buy'])
    rec('sale: места из sale (всего %d, свободно %d): %d меток, продано %d (штамп и disabled)' % (sale['total'], sale['left'], len(m), sale['total'] - sale['left']),
        len(m) == sale['total'] and sum(1 for x in m if x[0]) == sale['total'] - sale['left'] and all(bool(x[0]) == bool(x[2]) for x in m)
        and pages['buy'].count('class="stamp"') == sale['total'] - sale['left'])
    p5 = bs.build({'total': 8, 'left': 5}, snippet, sold=['A1', 'B2', 'C1'])
    p0 = bs.build({'total': 8, 'left': 0}, snippet, sold=list(bs.WHERE))
    m5 = marks(p5['buy'])
    rec('sale: продано A1 B2 C1 -> 3 метки «продано» именно там и «5 из 8», /pay их не берёт; продано всё -> 8 и /pay без мест',
        sorted(x[1] for x in m5 if x[0]) == ['A1', 'B2', 'C1'] and ' 5 ' in p5['buy'] and 'data-spots="A2,B1,C2,F1,F2"' in p5['pay']
        and sum(1 for x in marks(p0['buy']) if x[0]) == 8 and 'data-spots=""' in p0['pay'])
    import json as _j
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-sale-'))
    try:
        bad = []
        for name, sl in (('нет sale', None), ('left > total', {'total': 8, 'left': 9}), ('left < 0', {'total': 8, 'left': -1}), ('left строкой', {'total': 8, 'left': '8'}), ('total = 0', {'total': 0, 'left': 0}), ('left = True', {'total': 8, 'left': True})):
            f = tmp / 'b.json'
            f.write_text(_j.dumps({} if sl is None else {'sale': sl}), encoding='utf-8')
            try:
                bs.sale_block(f)
                bad.append(name)
            except SystemExit:
                pass
        rec('sale: испорченный sale (нет блока, left>total, <0, строка, total=0, bool) останавливает сборку', not bad, ', '.join(bad))
        bad = []
        for name, sl, sd in (('left=7, продано 0', {'total': 8, 'left': 7}, []), ('left=8, продано B1', {'total': 8, 'left': 8}, ['B1']),
                             ('чужое место Z9', {'total': 8, 'left': 7}, ['Z9']), ('B1 дважды', {'total': 8, 'left': 6}, ['B1', 'B1']),
                             ('total=9 при 8 местах', {'total': 9, 'left': 9}, [])):
            try:
                bs.build(sl, snippet, sold=sd)
                bad.append(name)
            except SystemExit:
                pass
        f = tmp / 'b2.json'
        f.write_text(_j.dumps({'sale': {'total': 8, 'left': 7}, 'inscriptions': [{'id': 'x', 'note': 'stanok insert'}]}), encoding='utf-8')
        try:
            bs.sold_from_building(f)
            bad.append('надпись без места')
        except SystemExit:
            pass
        f.write_text(_j.dumps({'inscriptions': [{'id': 'a', 'note': 'место B1'}, {'id': 'b', 'spot': 'F2'}]}), encoding='utf-8')
        if bs.sold_from_building(f) != ['B1', 'F2']:
            bad.append('note «место B1» / spot F2 не прочитаны')
        rec('sale: «продано» сходится с sale (рассинхрон, чужое место, двойная продажа, total ≠ мест, надпись без места — стоп; note и spot читаются)', not bad, ', '.join(bad))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    hand = dict(pages)
    hand['buy'] = hand['buy'].replace('$15', '$14')
    rec('sale: правка страницы руками (цена) ловится сверкой с шаблоном', hand['buy'] != disk('buy'))
    crops = [ROOT / bs.SPOTS_DIR / ('%s.webp' % s) for s in bs.WHERE]
    rec('sale: вырезки мест — webp ≤ 40 КБ (8 шт.)', all(p.is_file() and p.read_bytes()[8:12] == b'WEBP' and p.stat().st_size <= 40 * 1024 for p in crops),
        ', '.join('%s %d КБ' % (p.name, p.stat().st_size // 1024) for p in crops if p.is_file() and p.stat().st_size > 40 * 1024))
    other = [ROOT / f for f in bs.spot_files() if not any(f.endswith('/%s.webp' % s) for s in bs.WHERE)]
    rec('sale: кадры, примеры и og есть, каждый ≤ 200 КБ', all(p.is_file() and p.stat().st_size <= 200 * 1024 for p in other),
        ', '.join('%s %d КБ' % (p.name, p.stat().st_size // 1024) for p in other if p.is_file() and p.stat().st_size > 200 * 1024))
    rec('sale: армянские строки есть у каждого ключа, кадра и места (hy не пустой)',
        all(v[0].strip() and re.search('[Ա-֏]', v[0]) for v in list(bs.STR.values()) + list(bs.FRAMES.values()) + list(bs.WHERE.values())))
    rec('sale: нет почты в страницах (адреса почты в репозиторий нельзя)', not any(re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', pages[f]) for f in bs.PAGES))
    rec('sale: нет «Нарек из Еревана» и подобного (имя владельца в текстах)', not any(re.search(r'Нарек|Նարեկ|Narek\b', pages[f]) for f in bs.PAGES))
    # Лавка музея (19.11, концепт A): /shop, /w, обе кассы через /pay, /thanks для обоих товаров, ссылка на главной
    rec('shop: /shop ведёт на страницу надписи /buy/ и на обои /w/, цены $15 и $3, без кнопок оплаты',
        'href="/buy/"' in pages['shop'] and 'href="/w/"' in pages['shop'] and '$%d' % bs.PRICE_USD in pages['shop'] and '$%d' % bs.WALL_USD in pages['shop'] and '/pay/' not in pages['shop'])
    rec('shop: /w — одна кнопка -> /pay/?item=w&src=site, превью обоев есть на диске',
        pages['w'].count('class="btn"') == 1 and 'href="/pay/?item=w&amp;src=site"' in pages['w'] and all((ROOT / f).is_file() for f in bs.shop_files()))
    rec('shop: /pay знает обе кассы (надпись и обои), sale.js берёт кассу обоев только при item=w и тогда не шлёт место',
        ('data-polar-w="%s"' % bs.POLAR_WALL) in pages['pay'] and bs.POLAR_WALL != bs.POLAR_URL and "box.getAttribute(wall ? 'data-polar-w' : 'data-polar')" in js
        and "spot = !wall && ms" in js)
    rec('shop: /thanks — текст надписи и текст обоев (по ?item=w или последнему выбору)', re.search(r'class="[^"]*\bth-insc\b[^"]*"(?! hidden)', pages['thanks']) and re.search(r'class="th-w[^"]*" hidden', pages['thanks']) and "p.item === 'w'" in js)
    exs = re.findall(r'data-spot="([A-Z][0-9])" data-type="(\w+)"[^>]*data-n="(\d)" data-ex="([\w.-]+)" data-exn="(\d)"', pages['buy'])
    tys = {sid: ty for sid, ty, _, _, _ in exs}
    nos = {n: sid for sid, _, n, _, _ in exs}
    rec('shop: у каждого места надписи есть пример художника (лавка V1: свой рисунок у %d мест); чужой пример — только того же типа и с подписью «с места № N»' % len(bs.EX2_SRC),
        len(exs) == len(bs.WHERE) and all((ROOT / bs.SPOTS_DIR / ex).is_file() and ex == bs.ex2_of(sid)[0] for sid, _, _, ex, _ in exs)
        and all((n == en) == (sid in bs.EX2_SRC) for sid, _, n, _, en in exs) and all(tys[nos[en]] == ty for _, ty, _, _, en in exs)
        and 'class="ex-from"' in pages['buy'])
    hub = (ROOT / 'index.html').read_text(encoding='utf-8')
    # 07.12 (волна 1, решение Нарека): покупка — только в лавке; у карточек кнопки «Оставить надпись» нет, кнопка лавки — иконка без слова
    rec('shop: на главной круглая кнопка лавки == build_pages.shop_link (одна, в шапке, значок без видимого слова), старой ссылки нет, кнопки надписи у карточек НЕТ',
        bp.hub_with_shop_link(hub) == hub and hub.count('shop-btn-r1" href="/shop/"') == 1 and 'class="shop-link"' not in hub and hub.index('shop-btn-r1" href') < hub.index('lang-switch-mount')
        and 'class="card-sale"' not in hub and '<svg' in bp.shop_link() and 'aria-label=' in bp.shop_link())
    return ok, out


def check_hub_cards():
    """s41 (10б-фикс): карточки главной — обложка → about, две кнопки (3D и о здании), вложенных ссылок нет; курсор только системный."""
    lines, ok_all = [], True
    hub = (ROOT / 'index.html').read_text(encoding='utf-8')

    def card_ok(slug, html_):
        hrefs = re.findall(r'<a class="([^"]*)" href="([^"]*)"', html_)
        want = [('cover', '%s/about.html' % slug), ('btn btn-3d', '%s/' % slug), ('btn btn-ghost btn-about', '%s/about.html' % slug)]
        nested = re.search(r'<a\b[^>]*>(?:(?!</a>).)*<a\b', html_, re.S)
        return (hrefs == want and not nested and html_.count('data-transition') == 1 and all(('lang="%s"' % l) in html_ for l in bp.LANGS)
                and html_.count('class="card-in sticker"') == 1   # s42: вся карточка — один лист-стикер
                and html_.index('class="st-top"') < html_.index('class="cover"'))   # s43: «Зал · Экспонат №» — внутри наклейки, над обложкой

    for slug in ('kukuruznik', 'lenin'):
        m = re.search(r'<li class="card reveal">(?:(?!</li>).)*?href="%s/about\.html".*?</li>' % slug, hub, re.S)
        good = bool(m) and card_ok(slug, m.group(0))
        lines.append('%s  главная: карточка %s — одна наклейка (зал/экспонат внутри), обложка → about.html, кнопки «3D» (%s/) и «о здании» (about.html), без вложенных ссылок, hy/ru/en' % ('OK   ' if good else 'ОШИБКА', slug, slug))
        ok_all &= good
    # e1.54 / шаг 8: наклейка ещё не живого здания — на живой главной скрыта (метки хранят заглушку «скоро»), на бете/в предпросмотре видна
    pend = bp.pending_slugs()
    for slug, src in pend.items():
        sp = bp._card_span(hub, slug)
        inner = hub[sp[0]:sp[1]] if sp else ''
        hidden = bool(sp) and 'class="card soon reveal"' in inner and 'card-in sticker' not in inner and ('href="%s/' % slug) not in inner
        shown_h = bp.hub_with_pending_cards(hub)
        m = re.search(r'<li class="card reveal">(?:(?!</li>).)*?href="beta/%s/about\.html".*?</li>' % re.escape(src), shown_h, re.S)
        vis = bool(m) and 'card-in sticker' in m.group(0) and ('beta/%s/card.webp' % src) in m.group(0) and 'class="card soon' not in shown_h[bp._card_span(shown_h, slug)[0]:bp._card_span(shown_h, slug)[1]]
        live_ok = slug not in bp.test_live_slugs() and 'href="%s/' % slug not in hub
        good = hidden and vis and live_ok and (ROOT / src / 'card.webp').is_file() and (ROOT / src / 'card.webp').stat().st_size < 80 * 1024
        lines.append('%s  наклейка %s: на живой главной скрыта (заглушка «скоро» в метках), на бете видна (ссылки в beta/%s/); card.webp ≤ 80 КБ' % ('OK   ' if good else 'ОШИБКА', slug, src))
        ok_all &= bool(good)
    red_p = (bool(pend) and 'card-in sticker' in bp.hub_with_pending_cards(hub) and bp.hub_with_pending_cards(hub) != hub) or (not pend and bp.hub_with_pending_cards(hub) == hub)   # pp-22: все наклейки уже live — бета-главная = живая
    h2 = re.sub(r'<!-- card:pogos-petros( [^>]*)? -->', '', hub, count=1)   # pp-22: у живой карточки метка с пояснением
    try:
        bp.hub_with_card(h2, 'pogos-petros', 'x'); red_m = False
    except SystemExit:
        red_m = True
    lines.append('%s  красные случаи наклейки: без меток карточка не ставится, пока не live — живая главная не меняется' % ('OK   ' if red_m and red_p else 'ОШИБКА'))
    ok_all &= bool(red_m and red_p)
    old = '<li class="card reveal"><a class="card-in" href="kukuruznik/" data-transition><div class="pic"></div><span class="go">3D</span></a></li>'
    nest = '<li class="card"><a class="cover" href="x/about.html"><a class="btn btn-3d" href="x/"></a></a></li>'
    red = not card_ok('kukuruznik', old) and not card_ok('x', nest)
    lines.append('%s  красные случаи: старая «вся карточка = 3D» и вложенные ссылки ловятся' % ('OK   ' if red else 'ОШИБКА'))
    ok_all &= red
    # 07.12 (волна 1, решение Нарека): у ВСЕХ карточек одна подпись второй кнопки — «О здании» (hy/ru/en), «О памятнике» на главной нет
    abouts = re.findall(r'<a class="btn btn-ghost btn-about"[^>]*>.*?</a>', hub, re.S)
    want_a = ''.join('<span class="i18n-inline" lang="%s">%s</span>' % (l, bp.ABOUT_DEFAULT[l]) for l in bp.LANGS)
    ok_l = len(abouts) >= 3 and all(want_a in a for a in abouts) and 'О памятнике' not in hub and 'Հուշարձանի մասին' not in hub
    lines.append('%s  подпись второй кнопки у всех карточек одна — «О здании» / «Շենքի մասին» / «About the building» (%d карточек)' % ('OK   ' if ok_l else 'ОШИБКА', len(abouts)))
    ok_all &= ok_l
    # s43: гранат «стены» — две совмещённые картинки Gemini (карандаш + акварель) вместо SVG; цифра архивных фото = фото в витринах
    from PIL import Image
    lay = {n: ROOT / 'assets' / ('pg-%s.webp' % n) for n in ('pencil-920', 'water-920', 'pencil-560', 'water-560', 'brush', 'wash')}
    miss = [n for n, f in lay.items() if not f.is_file()]
    big = [n for n, f in lay.items() if f.is_file() and f.stat().st_size > 160 * 1024]
    same = not miss and Image.open(lay['pencil-920']).size == Image.open(lay['water-920']).size and Image.open(lay['pencil-560']).size == Image.open(lay['water-560']).size
    ok_pg = (not miss and not big and same and '<svg class="pg"' not in hub and 'class="pg-l pg-pencil"' in hub and 'class="pg-l pg-water"' in hub
             and 'url("pg-brush.webp")' in (ROOT / 'assets/hub-museum.css').read_text(encoding='utf-8'))
    lines.append('%s  гранат: карандаш и акварель Gemini одного размера, каждая ≤ 160 КБ, маски кисти на месте, старого SVG нет%s' % (
        'OK   ' if ok_pg else 'ОШИБКА', '' if ok_pg else ' — нет: %s, тяжёлые: %s' % (miss, big)))
    ok_all &= ok_pg
    shown = re.search(r'<dd data-num="(\d+)">', hub)
    real = sum((ROOT / f).read_text(encoding='utf-8').count('class="g-item') for f in ['kukuruznik/about.html'] + ['%s/about.html' % s for s in bp.test_live_slugs().values()])
    ok_n = bool(shown) and int(shown.group(1)) == real
    lines.append('%s  стена: «архивные фото» = фото в витринах about живых зданий (%s / %d)' % ('OK   ' if ok_n else 'ОШИБКА', shown.group(1) if shown else '—', real))
    ok_all &= ok_n
    # pp-22: счётчик — производный, публикация здания может его менять; любая другая правка главной вне карточки — по-прежнему стоп
    any_slug = next(iter(bp.test_live_slugs()))
    h_old = re.sub(r'<dd data-num="\d+">\d+</dd>', '<dd data-num="1">1</dd>', hub)
    ok_c = not bp.hub_outside_diff(h_old, hub, any_slug) and bool(bp.hub_outside_diff(h_old.replace('<h1', '<h1 class="x"', 1), hub, any_slug))
    lines.append('%s  публикация здания: счётчик «архивные фото» может меняться, другая правка главной вне карточки — стоп' % ('OK   ' if ok_c else 'ОШИБКА'))
    ok_all &= ok_c
    c2 = [f for f in CURSOR_FILES if (ROOT / f).is_file() and re.search(r'c2pa', (ROOT / f).read_text(encoding='utf-8'), re.I)]
    lines.append('%s  в страницах и стилях главной нет C2PA-метаданных%s' % ('OK   ' if not c2 else 'ОШИБКА', '' if not c2 else ' — ' + ', '.join(c2)))
    ok_all &= not c2
    bad = {f: cursor_problems((ROOT / f).read_text(encoding='utf-8')) for f in CURSOR_FILES if (ROOT / f).is_file()}
    bad = {f: b for f, b in bad.items() if b}
    lines.append('%s  курсор: на главной и about/history только системный (%d файлов)%s' % ('OK   ' if not bad else 'ОШИБКА', len(CURSOR_FILES), '' if not bad else ' — ' + str(bad)))
    ok_all &= not bad
    red_c = all(cursor_problems(t) for t in ('a { cursor: url(x.svg) 4 4, auto; }', '.g { cursor: zoom-in; }', ':root { --cn: url(a.svg); }', 'document.body.style.cursor = "none"'))
    lines.append('%s  красные случаи курсора: url(), лупа zoom-in, --cn, курсор из скрипта ловятся' % ('OK   ' if red_c else 'ОШИБКА'))
    ok_all &= red_c
    return ok_all, lines




def check_intro_overlay():
    """Приветствие «время назад к году здания» на Кукурузнике и Ленине (engine-k заморожен: слой ложится поверх страницы). Возвращает (ок, строки)."""
    import subprocess as sp_
    res = []
    pages = {}
    for bd in ('kukuruznik', 'tests/lenin', 'tests/test-1'):
        b = bp.load_building(bd)
        pages[bd] = bp.render(b, bd, 'beta/%s/' % bd, 'beta/%s/' % bp.engine_name(bd), beta=True)
    jsx = (bp.INTRO_DIR / 'intro-overlay.js').read_text(encoding='utf-8')
    for bd, slug, year in (('kukuruznik', 'kukuruznik', 1979), ('tests/lenin', 'lenin', 1940)):
        h = pages[bd]
        ok = (h.count('intro-overlay/intro-overlay.js?v=') == 1 and 'data-building="%s"' % slug in h and '"year":%d' % year in h
              and h.index('window.CHKA_INTRO') < h.index('intro-overlay.js') < h.index('</head>'))
        res.append(('%s: слой подключён один раз, год %d из данных сборки, данные раньше скрипта' % (bd, year), ok))
        txt = json.dumps(bp.load_building(bd)['text'], ensure_ascii=False)
        res.append(('%s: год %d есть в текстах самого здания (building.json)' % (bd, year), str(year) in txt))
        res.append(('%s: тот же год в запасных данных самого слоя' % bd, ('%s: { year: %d' % (slug, year)) in jsx))
        for lg in ('hy', 'ru', 'en'):
            res.append(('%s: есть название и подпись на %s' % (bd, lg), bool(bp.INTRO[slug]['name'].get(lg)) and bool(bp.INTRO[slug]['label'].get(lg))))
    res.append(('здание без слоя (tests/test-1) — страница без слоя', 'intro-overlay' not in pages['tests/test-1'] and bp.place_intro('tests/test-1', '/nonexistent') == []))
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-intro-'))
    try:
        got = bp.place_intro('kukuruznik', tmp)
        res.append(('файлы слоя ложатся рядом со страницей (js, css, три рисунка часов)', sorted(f.name for f in got) == sorted(bp.INTRO_FILES) and all(f.stat().st_size > 0 for f in got)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    css = (bp.INTRO_DIR / 'intro-overlay.css').read_text(encoding='utf-8')
    res.append(('касание = пропуск, один раз за визит (chka-visit, 30 мин), на главной слоя нет',
                'pointerdown' in jsx and "'chka-visit'" in jsx and '30 * 60 * 1000' in jsx and 'intro-overlay' not in (ROOT / 'index.html').read_text(encoding='utf-8')))
    res.append(('слой поверх страницы (#chkaIntro, position: fixed)', '#chkaIntro' in css and 'fixed' in css))
    r = sp_.run(['git', 'diff', '--quiet', 'HEAD', '--', 'engine-k', 'engine'], cwd=str(ROOT))
    res.append(('engine-k/ и engine/ слоем не тронуты (git diff пуст)', r.returncode == 0))
    return all(ok for _, ok in res), ['%s  intro: %s' % ('OK   ' if ok else 'ОШИБКА', what) for what, ok in res]


def guarded(fn):
    """pp-23: группа проверок, упавшая с исключением (в том числе SystemExit сборщика), — красная строка с причиной, а не обрыв всего теста
    (обрыв выглядел в publish_* как «последняя строка OK», причина уходила в stderr)."""
    import traceback
    try:
        return fn()
    except BaseException as e:   # noqa: B902 — SystemExit сборщика тоже ловим: это и есть красный случай
        if isinstance(e, KeyboardInterrupt):
            raise
        tb = traceback.format_exc().strip().splitlines()
        return False, ['УПАЛО  %s: %s: %s' % (fn.__name__, type(e).__name__, str(e).strip().replace('\n', ' | ')[:600])] + ['       ' + l for l in tb[-8:]]

def main():
    import publish_beta as pbn
    pbn_node = pbn.ensure_node()   # pp-23: node вне PATH — найти в обычных местах или понятный СТОП
    K = 'kukuruznik'
    cases = [
        # --- пять обязательных дефектов ---
        ('1. нет ночной картинки кадра', K, lambda b: b, 'кадр 3 (v_angle_2): нет ночной картинки kukuruznik/frames/v_angle_2_night.webp', 'kukuruznik/frames/v_angle_2_night.webp'),
        ('2. неизвестный вид парада', K, set_(lambda b: b['frames'][3].__setitem__('parade', 'rockets')), 'вид парада', None),
        ('3. координата вне 0–1', K, set_(lambda b: b['frames'][1]['hotspots'][0].__setitem__('v', 1.4)), 'кадр 2 (v_angle_1): точка-подсказка 1: v: число 1.4 вне допустимых пределов 0…1', None),
        ('4. нет перевода на en', K, set_(lambda b: b['facts']['tower1'].pop('en')), 'facts.tower1: нет текста на языке «en»', None),
        ('5. неверный тип (обрезка строкой)', K, set_(lambda b: b['frames'][3].__setitem__('crop', '0,0,1,1')), 'кадр 4 (v_angle_3): crop: должен быть список из 4 чисел', None),
        # --- дополнительно ---
        ('6. опечатка в имени поля', K, set_(lambda b: b['frames'][0].__setitem__('hotspot', b['frames'][0].pop('hotspots'))), 'кадр 1 (v_angle_0): нет обязательного поля «hotspots»', None),
        ('7. файл — не JSON', K, lambda b: '{"format": 1, ', 'не читается как JSON', None),
        ('8. tuning: числа нет в движке', K, set_(lambda b: b.__setitem__('tuning', {'LOOK': {'lampHalo': {'brightness': 2}}})), 'tuning.LOOK.lampHalo.brightness: такого числа нет в движке', None),
        ('9. нет дневной картинки кадра', K, lambda b: b, 'кадр 5 (v_angle_4): нет дневной картинки kukuruznik/frames/v_angle_4.webp', 'kukuruznik/frames/v_angle_4.webp'),
        ('10. точка ссылается на несуществующий факт', K, set_(lambda b: b['frames'][0]['hotspots'][0].__setitem__('key', 'nope')), 'факта «nope» нет в facts', None),
        ('11. все кадры скрыты', K, set_(lambda b: [f.__setitem__('hidden', True) for f in b['frames']]), 'все кадры скрыты', None),
        ('12. фонари ночной картинки при night: false', K, set_(lambda b: b['frames'][0].__setitem__('night', False)), 'night: false', None),
        ('13. кадр не 9:16 (2:3)', K, set_(lambda b: b['look'].__setitem__('frameSize', [768, 1145])), 'вертикальные 9:16', None),
        ('14. снег без времени таяния (e1.25)', K, set_(lambda b: b['look'].__setitem__('snow', {'accumS': 35})), 'нет обязательного поля «meltS»', None),
        ('15. порывы: сила не тремя числами (e1.25)', K, set_(lambda b: b['look'].__setitem__('gusts', {'level': [1, 1], 'gap': [5, 11], 'attack': 1, 'hold': 1, 'decay': 3, 'calm': 0.5, 'boost': 1, 'flutter': 1, 'spring': 0.5, 'damp': 0.3, 'leanPx': 6, 'delay': 0.6})), 'look.gusts.level', None),
        ('16. маска снега кадра не да/нет (e1.25)', K, set_(lambda b: b['frames'][0].__setitem__('snowMask', 'yes')), 'snowMask', None),
        ('17. поля качания крон кадра не да/нет (e1.26)', K, set_(lambda b: b['frames'][0].__setitem__('sway', 1)), 'sway', None),
        ('18. сдвиг кроны вне 2..40 px (e1.26)', K, set_(lambda b: b['look'].__setitem__('gusts', {'level': [0.3, 0.8, 1], 'gap': [5, 11], 'attack': 1, 'hold': 1, 'decay': 3, 'calm': 0.5, 'boost': 1, 'flutter': 1, 'spring': 0.5, 'damp': 0.3, 'leanPx': 6, 'delay': 0.6, 'swayMaxPx': 90})), 'look.gusts.swayMaxPx', None),
        ('19. листья без размера (e1.26)', K, set_(lambda b: b['look'].__setitem__('gusts', {'level': [0.3, 0.8, 1], 'gap': [5, 11], 'attack': 1, 'hold': 1, 'decay': 3, 'calm': 0.5, 'boost': 1, 'flutter': 1, 'spring': 0.5, 'damp': 0.3, 'leanPx': 6, 'delay': 0.6, 'leaves': {'colors': [[60, 120, 30, 1]]}})), 'нет обязательного поля «size»', None),
        ('20. кадр с sway без файла полей (e1.26)', K, set_(lambda b: b['frames'][1].__setitem__('sway', True)), '_sway.png', None),
        ('27. подписи кадров: look.captions строкой (e1.54)', 'tests/pogos-petros', set_(lambda b: b['look'].__setitem__('captions', 'yes')), 'look.captions', None),
        ('28. подписи кадров включены, ни у одного кадра нет caption (e1.54)', 'tests/pogos-petros', set_(lambda b: [f.pop('caption', None) for f in b['frames']]), 'ни у одного кадра нет подписи', None),
        ('29. подпись кадра без перевода на en (e1.54)', 'tests/pogos-petros', set_(lambda b: b['frames'][0]['caption'].pop('en')), 'caption', None),
        ('21. открытка: нет названия на en (e1.27)', K, set_(lambda b: b['postcard']['name'].pop('en')), 'postcard.name: нет текста на языке «en»', None),
        ('22. открытка: адрес с https:// (e1.27)', K, set_(lambda b: b['postcard'].__setitem__('url', 'https://chka.am/kukuruznik/')), 'postcard.url', None),
        ('23. открытка: нет годов (e1.27)', K, set_(lambda b: b['postcard'].pop('years')), 'postcard: нет обязательного поля «years»', None),
        ('24. открытка: опечатка в поле (e1.27)', K, set_(lambda b: b['postcard'].__setitem__('yaers', '1979')), 'неизвестное поле «yaers»', None),
        ('25. открытка: номер экспоната строкой (e1.28)', K, set_(lambda b: b['postcard'].__setitem__('no', '1')), 'postcard.no', None),
        ('26. открытка: номер экспоната 0 (e1.28)', K, set_(lambda b: b['postcard'].__setitem__('no', 0)), 'postcard.no', None),
    ]
    ok_all = True
    print('Испорченные настройки — сборка должна остановиться с понятным текстом:\n')
    for name, bd, mut, expect, rm in cases:
        n, ok, msg = run_case(name, bd, mut, expect, rm)
        ok_all &= ok
        print('%s  %s\n      → %s\n' % ('OK   ' if ok else 'ОШИБКА', n, msg))
    # целые настройки собираются
    tmp = Path(tempfile.mkdtemp(prefix='chka-test-build-'))
    try:
        bdirs = bp.default_buildings()
        site = make_site(tmp, bdirs)
        files = bp.build_beta(site, bdirs)
        good = any(f.endswith('beta/kukuruznik/index.html') or f == 'beta/kukuruznik/index.html' for f in files)
        print('%s  целые настройки (%s) собираются: %d файлов' % ('OK   ' if good else 'ОШИБКА', ', '.join(bdirs), len(files)))
        ok_all &= good
        # тестовые здания нигде не упоминаются: ни в перенаправлении беты, ни в страницах Кукурузника
        leak = [f for f in ('beta/index.html', 'beta/kukuruznik/index.html', 'beta/kukuruznik/manifest.json') if 'tests' in (site / f).read_text(encoding='utf-8')]
        print('%s  тестовые здания нигде не упоминаются%s' % ('OK   ' if not leak else 'ОШИБКА', (': ' + ', '.join(leak)) if leak else ''))
        ok_all &= not leak
        # живые здания (этап 5): только из проверенного движка; живой движок, не совпадающий с исходником, останавливает сборку
        live = bp.live_buildings(site=site)
        lf = bp.build_live(site, live, engine_from=site / 'beta' / 'engine')
        page = (site / 'kukuruznik' / 'index.html').read_text(encoding='utf-8')
        ver = bp.engine_version()
        refs = re.findall(r'(?:href|src)="(\.\./engine-k/[^"]*)"|url\((\.\./engine-k/[^)]*)\)', page)
        refs = [a or b for a, b in refs]
        stray = re.findall(r'(?:href|src)="(\.\./engine/[^"]*)"|url\((\.\./engine/[^)]*)\)', page)   # П0: ни одного адреса на живой engine/
        kver = bp.engine_version(bp.ENGINE_K)
        good = (live == ['kukuruznik'] and 'engine/VERSION' in lf and 'engine-k/VERSION' in lf and 'kukuruznik/index.html' in lf and refs and not stray
                and all(r.endswith('?v=' + kver) for r in refs) and 'noindex' not in page and 'tests' not in page
                and bp.engine_files(site / 'engine-k') == bp.engine_files(bp.ENGINE_K))
        print('%s  живые здания (%s) собираются: Кукурузник на замороженном engine-k/ (%d адресов, все с ?v=%s, ни одного на engine/), без noindex' % ('OK   ' if good else 'ОШИБКА', ', '.join(live), len(refs), kver))
        ok_all &= bool(good)
        # живое здание == проверенная бета (publish_engine --expect-change): равны; порча живой страницы и шапки — ловится
        vb = bp.live_vs_beta(site, live)
        lp = site / 'kukuruznik' / 'index.html'
        orig = lp.read_text(encoding='utf-8')
        lp.write_text(orig.replace('<canvas', '<canvas data-x="1"', 1), encoding='utf-8')
        vb_bad = bp.live_vs_beta(site, live)
        lp.write_text(orig, encoding='utf-8')
        hc_same = bp.head_changes(orig.replace('?v=' + ver, '?v=e0.0'), orig)
        hc_bad = bp.head_changes(orig, orig.replace('og:title', 'og:titl', 1))
        good = not vb and vb_bad and not hc_same and hc_bad
        print('%s  живое == бета (страницы, манифест, движок) распознаётся, порча и смена шапки ловятся' % ('OK   ' if good else 'ОШИБКА'))
        ok_all &= bool(good)
        # publish_engine --expect-change: остальные страницы — побайтно (untouched_problems), без пикселей
        exempt = {'kukuruznik/index.html', 'beta/kukuruznik/index.html'}
        live_changed = {'engine/VERSION', 'engine/viewer.js', 'engine/details.js', 'kukuruznik/index.html'}
        n_ok = bp.untouched_problems(site, live_changed, exempt)
        n_beta = bp.untouched_problems(site, live_changed | {'beta/engine/viewer.js'}, exempt)   # бета-движок тронут — тестовые здания затронуты
        n_page = bp.untouched_problems(site, live_changed | {'beta/tests/test-1/index.html'}, exempt)   # страница тестового здания изменена
        (site / 'kukuruznik' / 'history.html').write_text('<link href="../assets/x.css"><script src="../engine/viewer.js"></script>', encoding='utf-8')
        n_dep = bp.untouched_problems(site, live_changed, exempt)   # страница about/history зависит от живого движка
        (site / 'kukuruznik' / 'history.html').unlink()
        good = (not n_ok and any('beta/tests/test-1' in x for x in n_beta) and any('beta/tests/test-1/index.html зависит' in x for x in n_page)
                and any(x.startswith('kukuruznik/history.html') for x in n_dep))
        print('%s  --expect-change: остальные страницы побайтно — нетронутые проходят, тронутая страница, её зависимость и beta/engine/ ловятся' % ('OK   ' if good else 'ОШИБКА'))
        ok_all &= bool(good)
        # publish_beta --expect-change (то же правило, что у publish_engine): пиксели только у целей, чьи файлы меняются, и у новых;
        # все остальные страницы — побайтно как на main, любое отличие вне beta/ = красная до check_site
        all_files = {str(f.relative_to(site)) for f in site.rglob('*') if f.is_file()}
        lenin = {f for f in all_files if f.startswith('beta/tests/lenin/')}
        ids1, new1, pr1 = bp.changed_targets(site, lenin, all_files - lenin)                       # новое здание: только оно
        ids2, new2, pr2 = bp.changed_targets(site, {'beta/engine/viewer.js'}, all_files)           # новый бета-движок: все бета-здания, кроме замороженных Кукурузника и Ленина; живые нет
        ids5, new5, pr5 = bp.changed_targets(site, {'beta/engine-k/viewer.js'}, all_files)         # замороженный движок тронут (так быть не должно): Кукурузник и Ленин видны
        ids3, new3, pr3 = bp.changed_targets(site, lenin | {'kukuruznik/index.html'}, all_files - lenin)   # лишнее: живая страница
        ids4, new4, pr4 = bp.changed_targets(site, lenin | {'engine-k/viewer.js'}, all_files - lenin)       # лишнее: замороженный живой движок (от него зависит живой Кукурузник)
        ids6, new6, pr6 = bp.changed_targets(site, lenin | {'engine/viewer.js'}, all_files - lenin)         # живой engine/ Кукурузника не касается (он заморожен на engine-k/)
        import publish_beta as pb
        seen = []
        real_run = pb.subprocess.run
        pb.subprocess.run = lambda cmd, **kw: (seen.append(cmd), type('R', (), {'returncode': 0})())[1]
        try:
            pb.run_check('x', True, only=ids1, allow_only=ids1)
        finally:
            pb.subprocess.run = real_run
        cmd = seen[0] if seen else []
        exp1 = ['beta/tests/lenin'] + ['beta/tests/lenin/' + n[:-5] for n in bp.OWN_PAGES if (ROOT / 'tests' / 'lenin' / n).is_file()]   # Ленин + его архив/история (если есть)
        good = (ids1 == exp1 and new1 == exp1 and not pr1
                and 'beta/kukuruznik' not in ids1 and 'beta/tests/test-1' not in ids1
                and 'beta/kukuruznik' not in ids2 and 'beta/tests/test-1' in ids2 and 'beta/tests/lenin' not in ids2 and 'beta/tests/pogos-petros' in ids2 and not new2 and not pr2
                and ids5 == ['beta/kukuruznik', 'beta/tests/lenin'] and not new5 and not pr5   # П1: Ленин заморожен вместе с Кукурузником — от beta/engine/ не зависит, от beta/engine-k/ зависит
                and any(x.startswith('kukuruznik/index.html') for x in pr3) and any(x.startswith('kukuruznik/index.html') for x in pr4)
                and not any(x.startswith('kukuruznik/index.html') for x in pr6)
                and cmd[cmd.index('--only') + 1] == ','.join(exp1) and cmd[cmd.index('--allow-change') + 1] == ','.join(exp1))
        print('%s  publish_beta --expect-change: пиксели только у изменяемых и новых целей (Ленин и его страницы), нетронутые не снимаются, живая страница/движок в изменениях = красная, в check_site уходят точные --only/--allow-change' % ('OK   ' if good else 'ОШИБКА'))
        ok_all &= bool(good)
        # publish_building: пары «бета ⇄ живое» нет (twins=False), у publish_beta/publish_engine — есть (по умолчанию)
        seen2 = []
        pb.subprocess.run = lambda cmd, **kw: (seen2.append(cmd), type('R', (), {'returncode': 0})())[1]
        try:
            pb.run_check('x', strict=True, allow_extra=['hub', 'lenin'], only=['hub', 'kukuruznik', 'lenin'], twins=False)
            pb.run_check('x', strict=True)
        finally:
            pb.subprocess.run = real_run
        good = len(seen2) == 2 and '--compare-as' not in seen2[0] and '--compare-as' in seen2[1] and seen2[0][seen2[0].index('--only') + 1] == 'hub,kukuruznik,lenin'
        print('%s  publish_building: check_site без пары «бета ⇄ живое»; publish_beta/publish_engine — с парой' % ('OK   ' if good else 'ОШИБКА'))
        ok_all &= bool(good)
        # живое здание из tests/<имя> (publish_building): файлы на месте, без noindex и без tests/, адрес и превью живые;
        # карточка на главной в исходнике == собранная из building.json; до публикации на сайте publish_engine его не видит
        for slug in bp.test_live_slugs():
            pf = bp.place_live_files(site, slug)
            lf2 = bp.build_live(site, [slug])
            pg = (site / slug / 'index.html').read_text(encoding='utf-8')
            subs = [(site / slug / n).read_text(encoding='utf-8') for n in bp.OWN_PAGES if (site / slug / n).is_file()]
            b2 = bp.load_live(slug)[1]
            hub_src = (ROOT / 'index.html').read_text(encoding='utf-8')
            st = bp.render_stack(slug)
            card_ok = bp.render_card(slug) in hub_src and (st is None or st in hub_src)   # карточка и (если задано card.stack) картинка в стопке — как из building.json
            good = ('noindex' not in pg and all('noindex' not in s for s in subs) and 'tests/' not in pg and all('tests/' not in s for s in subs)
                    and ('<link rel="canonical" href="%s">' % b2['meta']['url']) in pg
                    and (not b2['meta']['ogImage'] or ('og:image" content="%s%s"' % (b2['meta']['url'], b2['meta']['ogImage'])) in pg)
                    and '%s/index.html' % slug in lf2 and any(f.startswith(slug + '/frames/') for f in pf)
                    and {Path(f).name for f in pf if f.startswith(slug + '/frames/')} == {f.name for f in bp.own_frame_files(ROOT / bp.test_live_slugs()[slug] / bp.load_live(slug)[1]['framesDir'])}   # pp-22: живое = тот же список файлов кадров, что у беты
                    and slug in bp.live_buildings(site=site) and slug not in bp.live_buildings(site=tmp / 'нет-сайта'))
            print('%s  живое здание %s из tests/: файлы, адрес, превью, без noindex и tests/%s' % ('OK   ' if good else 'ОШИБКА', slug, '' if card_ok else ' — НО карточка на главной не совпадает с building.json (card)'))
            ok_all &= bool(good and card_ok)
            shutil.rmtree(site / slug)
        (site / 'engine' / 'viewer.js').write_text('// старый движок\n', encoding='utf-8')
        frozen_saved = dict(bp.FROZEN)
        bp.FROZEN.clear()   # здание не на заморозке: живой engine/ обязан совпасть с исходником (так остановится любое здание на engine/)
        try:
            bp.build_live(site, live)
            stale = 'сборка НЕ остановилась'
        except SystemExit as e:
            stale = None if 'не совпадает с исходником' in str(e) else 'не тот текст: ' + str(e)[:200]
        finally:
            bp.FROZEN.update(frozen_saved)
        print('%s  живой движок не совпадает с исходником — сборка живых зданий останавливается%s' % ('OK   ' if not stale else 'ОШИБКА', (': ' + stale) if stale else ''))
        ok_all &= not stale
        # П0 (docs/STANOK.md §2.2): Кукурузник от живого engine/ не зависит — собирается и при «чужом» engine/; замороженный движок на сайте не правится
        try:
            lk = bp.build_live(site, ['kukuruznik'])
            kuk_ok = 'kukuruznik/index.html' in lk
        except SystemExit as e:
            kuk_ok = False
        (site / 'engine-k' / 'viewer.js').write_text('// чужой замороженный движок\n', encoding='utf-8')
        try:
            bp.build_live(site, ['kukuruznik'])
            frozen = 'сборка НЕ остановилась'
        except SystemExit as e:
            frozen = None if 'Он не правится' in str(e) else 'не тот текст: ' + str(e)[:200]
        print('%s  Кукурузник на engine-k/: от живого engine/ не зависит; изменённый engine-k/ на сайте останавливает сборку%s' % ('OK   ' if kuk_ok and not frozen else 'ОШИБКА', (': ' + frozen) if frozen else '' if kuk_ok else ': не собрался при чужом engine/'))
        ok_all &= bool(kuk_ok and not frozen)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok_wb, lines_wb = guarded(check_with_building)
    for l in lines_wb:
        print(l)
    ok_all &= ok_wb
    ok_st, lines_st = guarded(check_stamps)
    for l in lines_st:
        print(l)
    ok_all &= ok_st
    ok_pc, lines_pc = guarded(check_postcard)
    for l in lines_pc:
        print(l)
    ok_all &= ok_pc
    ok_cc, lines_cc = guarded(check_card_check)
    for l in lines_cc:
        print(l)
    ok_all &= ok_cc
    ok_fr, lines_fr = guarded(check_fps_rules)   # 18.11: fps — только у меняющихся зданий, ниже 50 — предупреждение, стоп — 2 прогона подряд
    for l in lines_fr:
        print(l)
    ok_all &= ok_fr
    ok_ll, lines_ll = guarded(check_lenin_look)   # pp-26: вид Ленина = e1.36
    for l in lines_ll:
        print(l)
    ok_all &= ok_ll
    ok_io, lines_io = guarded(check_intro_overlay)   # 10.12: приветствие на Кукурузнике и Ленине
    for l in lines_io:
        print(l)
    ok_all &= ok_io
    ok_ph, lines_ph = guarded(check_publish_hub)
    for l in lines_ph:
        print(l)
    ok_all &= ok_ph
    ok_hc, lines_hc = guarded(check_hub_cards)
    for l in lines_hc:
        print(l)
    ok_all &= ok_hc
    ok_sp, lines_sp = guarded(check_sale_pages)   # С1: страницы продажи
    for l in lines_sp:
        print(l)
    ok_all &= ok_sp
    # стопка главной: картинка здания встаёт на место силуэта, повтор ничего не меняет, чужое место и вне-диффы ловятся
    hub0 = (ROOT / 'index.html').read_text(encoding='utf-8')
    base = re.sub(r'\s*<!-- stack:lenin .*?<!-- /stack:lenin -->', '\n      <div class="stack-card sc-c"><div class="sc-pic"><svg class="ghost" viewBox="0 0 200 200"><use href="#ghost-statue"/></svg></div></div>', hub0, flags=re.S)
    cardh, stackh = bp.render_card('lenin'), bp.render_stack('lenin')
    h1 = bp.hub_with_card(base, 'lenin', cardh, stackh)
    h2 = bp.hub_with_card(h1, 'lenin', cardh, stackh)
    kuk = [l for l in hub0.splitlines() if 'stack-card sc-d' in l]
    try:
        bp.hub_with_card(h1.replace('<!-- stack:lenin', '<!-- x:lenin').replace('<!-- /stack:lenin', '<!-- /x:lenin'), 'lenin', cardh, stackh)
        busy = False
    except SystemExit:
        busy = True   # место sc-c уже занято картинкой, а не силуэтом, и меток нет — СТОП, чужую картинку не затираем
    ok_s = (h1 == hub0 and h2 == h1 and stackh and 'assets/hub-sheets/lenin.webp' in stackh and 'width="480" height="600"' in stackh and '#ghost-statue"/></svg></div></div>' not in h1.split('<main')[1]
            and not bp.hub_outside_diff(base, h1, 'lenin') and [l for l in h1.splitlines() if 'stack-card sc-d' in l] == kuk and busy
            and bp.hub_outside_diff(base, h1.replace('<h1>', '<h1 class="x">', 1), 'lenin'))
    print('%s  стопка главной: картинка Ленина из card.stack/card.image на месте силуэта, повтор без изменений, Кукурузник и остальное не тронуты, правка вне карточки/стопки ловится' % ('OK   ' if ok_s else 'ОШИБКА'))
    ok_all &= bool(ok_s)
    # переопределение чисел движка настройками здания (tuning): Тест-1 переопределяет два числа, остальное остаётся как у движка; Тест-2 не переопределяет
    e = json.loads((bp.ENGINE / 'config.json').read_text(encoding='utf-8'))
    c1, c2 = bp.make_config(bp.load_building('tests/test-1'), 'x/'), bp.make_config(bp.load_building('tests/test-2'), 'x/')
    ok_t = (c1['LOOK']['lampHalo']['core'] == 1.5 and c1['LOOK']['windowGlow']['strength'] == 1.8
            and c1['LOOK']['lampHalo']['coreSize'] == e['LOOK']['lampHalo']['coreSize'] and c1['LOOK']['stars'] == e['LOOK']['stars']
            and c2['LOOK'] == e['LOOK'])
    print('%s  tuning: Тест-1 переопределил 2 числа (lampHalo.core 1.5, windowGlow.strength 1.8), остальные — как у движка; Тест-2 без переопределений' % ('OK   ' if ok_t else 'ОШИБКА'))
    ok_all &= ok_t
    # pp-23: упавшая группа проверок видна причиной (а не обрывом), и publish_* показывают все красные пункты и stderr
    import publish_beta as pbx
    def _boom():
        raise SystemExit('СБОРКА ОСТАНОВЛЕНА: проба')
    okg, lg = guarded(_boom)
    fake = type('R', (), {'returncode': 1, 'stdout': 'OK     a\nОШИБКА  b — причина\nOK     c\n', 'stderr': 'Traceback …\nSystemExit: x'})()
    rep = pbx.selftest_report(fake)
    ok_g = (okg is False and lg[0].startswith('УПАЛО  _boom: SystemExit: СБОРКА ОСТАНОВЛЕНА: проба')
            and 'ОШИБКА  b — причина' in rep and 'SystemExit: x' in rep and 'красные пункты (1)' in rep)
    print('%s  обрыв группы проверок — красная строка с причиной; publish_* показывают все красные пункты и stderr' % ('OK   ' if ok_g else 'ОШИБКА'))
    ok_all &= ok_g
    # pp-23/pp-24: node не в PATH. Только ПОДСТАВНЫЕ папки (CHKA_NODE_SEARCH + свой HOME + PATH без node): настоящие /opt/homebrew,
    # /usr/local на машине теста не участвуют (на Маке с Homebrew кейс «нет нигде» находил настоящий node и краснел).
    import subprocess as sp_, shutil as sh_
    real_node = sh_.which('node') or pbn_node
    ok_n2, why_n2 = False, 'нет node для подстановки'
    if real_node:
        tmpn = Path(tempfile.mkdtemp(prefix='chka-test-node-'))
        try:
            bin_ = tmpn / 'bin'; bin_.mkdir()   # PATH теста: без node
            home = tmpn / 'home'; home.mkdir()
            nvm = home / '.nvm' / 'versions' / 'node' / 'v99.0.0' / 'bin'
            sysbrew = tmpn / 'sys' / 'opt' / 'homebrew' / 'bin'   # подставной «системный» Homebrew
            sysbrew.mkdir(parents=True)
            (sysbrew / 'node').symlink_to(real_node)
            code = 'import sys; sys.path.insert(0, %r); import publish_beta as p; print("NODE=" + p.ensure_node())' % str(ROOT / 'tools')
            def run(search):
                return sp_.run([sys.executable, '-c', code], capture_output=True, text=True,
                               env={'PATH': str(bin_), 'HOME': str(home), 'CHKA_NODE_SEARCH': os.pathsep.join(search)})
            nvm_pat = '~/.nvm/versions/node/*/bin/node'
            r0 = run([nvm_pat])                                   # нет нигде (подставной Homebrew существует, но не в списке)
            nvm.mkdir(parents=True); (nvm / 'node').symlink_to(real_node)
            r1 = run([nvm_pat])                                   # только в ~/.nvm
            r2 = run([str(sysbrew / 'node'), nvm_pat])            # «Мак с Homebrew»: Homebrew в списке первым
            checks = {'нет нигде → СТОП': r0.returncode != 0 and 'не найден node' in r0.stderr,
                      '~/.nvm → найден': ('NODE=' + str(nvm / 'node')) in r1.stdout,
                      'Homebrew первым': ('NODE=' + str(sysbrew / 'node')) in r2.stdout}
            ok_n2 = all(checks.values())
            why_n2 = ', '.join(k for k, v in checks.items() if not v)
        finally:
            shutil.rmtree(tmpn, ignore_errors=True)
    print('%s  node вне PATH (только подставные папки): нет нигде — понятный СТОП, ~/.nvm — находится, Homebrew — первым%s' % ('OK   ' if ok_n2 else 'ОШИБКА', (' — не прошло: ' + why_n2) if not ok_n2 else ''))
    ok_all &= ok_n2
    print('\nИТОГ: %s' % ('всё как ожидалось' if ok_all else 'ЕСТЬ ОШИБКИ'))
    return 0 if ok_all else 1


if __name__ == '__main__':
    try:
        rc = main()
    except BaseException as e:   # pp-23: обрыв теста — в stdout с причиной (publish_* показывают stdout)
        if isinstance(e, KeyboardInterrupt):
            raise
        import traceback
        print('УПАЛО  test_build_pages: %s: %s' % (type(e).__name__, str(e).strip().replace('\n', ' | ')[:600]))
        print(traceback.format_exc())
        print('\nИТОГ: ЕСТЬ ОШИБКИ (тест прервался)')
        rc = 1
    sys.stdout.flush()
    sys.exit(rc)
