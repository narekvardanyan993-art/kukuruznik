#!/usr/bin/env python3
"""Станок chka.am — конвейер и гейты движка e2 (docs/STANOK.md). Путь здания: пакет → init → intake → layers → insert → build → check → бета.
Гейты G1, G2, G3, G5, G6, G7, G8, G9, G10, G12, G13, G14, G15, G16, G17, G18, G19, G20, G21, G22, G23, G24, G25 + гейт пакета, паритет, сверка шоу.

  python3 tools/stanok.py check   --story surb-nikolay [--selftest]   # гейт пакета buildings-next/<slug>/ (tools/stanok_pack.py)
  python3 tools/stanok.py init    surb-nikolay [--spare] [--force]    # пакет → tests/<slug>/building.e2.json (заготовка), zones.json, work/<slug>/
  python3 tools/stanok.py status  surb-nikolay                        # шаги здания с отметками по файлам и следующий шаг
  python3 tools/stanok.py intake  tests/<slug> <кадр> day|bg|night|sunset|snow <файл>   # приём рисунка Gemini в мастера (tools/stanok_layers.py)
  python3 tools/stanok.py layers  tests/<slug> [кадр] [--models ПАПКА]  # мастера → слои, глубина, закат, ночь, маска снега, числа неба; вставки журнала — заново
  python3 tools/stanok.py crop    tests/<slug> <кадр> --box u0,v0,u1,v1 --out вырезка.png [--version day|night|sunset]   # точный файл для правки Gemini
  python3 tools/stanok.py insert  tests/<slug> <кадр> <правка.png> --box u0,v0,u1,v1 [--kind object|flat|inscription] [--layer ground|building]
        [--id имя] [--night-edit ночная_правка.png] [--inscription "ТЕКСТ" [--spot B1]] [--dry-run]     # вставка во ВСЕ версии кадра (tools/stanok_insert.py)
  python3 tools/stanok.py insert  tests/<slug> --list | --remove <id>   # журнал вставок; убрать вставку (кадр собирается заново без неё)
  python3 tools/stanok.py insert  tests/<slug> <кадр> <правка.png> --box … --wx rain|snow|after [--actor герой] [--id имя]
        предмет только в непогоду (будка, зонт; after — радуга): картинка варианта героя, рисунок не меняется; snow — снег движка под предметом убран
  python3 tools/stanok.py replay  tests/<slug> [--frames a,b]           # пересобрать кадры из чистых файлов и журнала
  python3 tools/stanok.py original tests/<slug> <кадр> <фото> --year 1927 [--approx] --credit '{"hy":…,"ru":…,"en":…}' [--url …] [--crop u0,v0,u1,v1]
        [--fit x0,y0,x1,y1 | --pins "pu,pv:fu,fv; …"] [--dry-run] | <кадр> --remove   # «Оригинал»: архивное фото кадра → frames/<кадр>_orig.webp,
        место на рисунке по контуру (tools/stanok_original.py), лист report/original_<кадр>.jpg; в меню e2 — значок «Фото» (e2.0.90: ползунок фото ↔ рисунок прямо на сцене)
  python3 tools/stanok.py clip    <ролик.mp4> --out файл.mp4 [--seg с0,с1] [--crop x,y,w,h]   # удачный отрезок и зона героя из сырого ролика Veo
  python3 tools/stanok.py actor   tests/<slug> <кадр> <ролик.mp4> --window x,y,w,h --id <герой> [--slot day|sunset|night|rain|snow|tap]
        [--back возврат.mp4] [--seg с0,с1] [--out-end с] [--away с] [--hours ч0,ч1] [--image show_wx_….png] [--hit u0,v0,u1,v1]
        [--emotion true] [--night-drawing] [--name vid_…] [--mask diff|motion] [--mask-clip u0,v0,u1,v1] [--replace] [--dry-run]     # ролик героя Veo → vid_*.mp4/.webm + маска + запись в настройках
        --mask motion (петля, 02.12): маска — только то, что шевелится (размытый серый против первого кадра > 12), а не «ролик ≠ рисунок»:
        мелкий герой (собака, голубь) в окне, которое Veo перерисовал целиком, — вне героя остаётся сам рисунок (G16, G19)
        герой остаётся в кадре — петля (первый кадр = последний = рисунок); уходит — нужен --back: ролик Flow «первый кадр = пусто,
        последний = рисунок», он играется ВПЕРЁД (задом наперёд станок героя не возвращает). Окно — пиксели кадра, прижато к краю, если уходит
  python3 tools/stanok.py actor-cut tests/<slug> <кадр> --id <герой> --from <вариант> --keep u0,v0,u1,v1 --name vid_… --slot night [--dry-run]
        вариант героя из его же ролика: вне keep каждый кадр = кадр 0 (рисунок) — только режет (старик Погоса ночью без голубей, e2.0.45)
  python3 tools/stanok.py ends    tests/<slug> [--dry-run]            # у каждого ролика героя end — секунда, где кончилось движение (e2.0.45)
  python3 tools/stanok.py slim    tests/<slug> <vid_…>[,<vid_…>] [--max-kb 360] [--dry-run]   # e2.0.109: ролик героя в mp4 не крупнее max-kb (crf от 26; кадры те же)
  python3 tools/stanok.py check   tests/<slug> --gate G23             # e2.0.92: герой едет с местом при наклоне ±max (≤ 1 px), tools/stanok_tilt.mjs
  python3 tools/stanok.py tilt    tests/<slug> [--frames 0,4] [--states day,rain] [--out DIR]   # ролик наклона ±max по кадрам с героями + числа G23 (mp4 в DIR)
  python3 tools/stanok.py rec     tests/<slug> [--frames 0,5] [--states day,night] [--url бета] [--tag before|after] [--out DIR]   # ролики кадров до/после (stanok_rec.py)
  python3 tools/stanok.py check   tests/<slug> --gate G24             # e2.0.93: «ничего не статично» — ≥ 3 живых на кадре в каждом состоянии, небо живое (STANOK §4.6.3)
  python3 tools/stanok.py check   tests/<slug> --gate G22             # живая логика сцены: tests/<slug>/life.json против героев и ветра (docs/STANOK.md §4.6.2)
  python3 tools/stanok.py show    tests/<slug> <кадр> <ролик-снос.mp4> [--raw] [--rect u0,v0,u1,v1] [--hero-out уход.mp4 --hero-back возврат.mp4
        --window x,y,w,h] [--pre с] [--hold с] [--back-at с] [--out-end с] [--old-hero с0,с1 [--old-zone u0,v0,u1,v1]] [--after стало.png]
        [--compare живой.mp4] [--parts ПАПКА] [--dry-run]     # шоу кадра: снос (+ герой) → mp4 + webm частями, маска, show.dur / video.t / tod сами
        ролик-снос с готовой отмоткой и ровно в рамку — как есть; сырой Veo «было → стало» — с --raw (станок совместит и испечёт вперёд–пауза–назад)
  python3 tools/stanok.py vcmp    <ролик А> <ролик Б>                 # покадровая сверка двух роликов (числа + порог «тот же ролик»)
  python3 tools/stanok.py config  tests/<slug> get|set|unset <путь> [значение] | check   # настройки одной командой, только через схему и G14
        путь: pogos_b.effects.show.dur · pogos_b.effects.actors.list.b-dog.emotion · effects.weather.snow.accumS · look.sunSide
  python3 tools/stanok.py channel tests/<slug> [--out ПАПКА] [--frames a,b] [--dry-run] | --verify ПАПКА
        пакет контента здания для монтажа роликов: рисунки, ролики героев, шоу + index.json → content/raw/<slug>/
  python3 tools/stanok.py sheet   tests/<slug> [--frames 0,1] [--out DIR]   # листы 5 кнопок по кадрам (Chrome)
  python3 tools/stanok.py interior tests/<slug>:4 … [--as-interior tests/<slug>:2] [--out report/interior]   # интерьер: день | полдень | ночь | (было) снег | снег | закат | меню (Chrome)
  python3 tools/stanok.py noon    tests/<slug>[:0,1,3] … [--out report/noon]   # полдень V4 (e2.0.48): «было | полдень | + дождь | + снег | закат» (Chrome)
  python3 tools/stanok.py panel   tests/<slug> [--e1url URL] [--out report/panel-weather] [--cpu 1]   # меню e2: снимки (и e1 по ссылке), погода, шторки ?sheet=A|B|C|0 по кадрам (Chrome)
  python3 tools/stanok.py menus   tests/<slug> [--video 0] [--gates 0]   # меню e2 «Стекло»: снимки 390/375 ru/hy, проверки, ролик open.mp4 + лист, G7/G20/G12 → report/menu-luch/final/
  python3 tools/stanok.py intro   tests/<slug> [--out report/intro/final] [--video 0] [--timing 0]   # приветствие (e2.0.83): снимки 390×844 ru/hy, замер до первого кадра, ролики первого/повторного захода → report/intro/

  python3 tools/stanok.py migrate tests/pogos-petros            # building.json (v1) → building.e2.json (format 2): эффекты e2, точки, надписи, открытка,
        продажа, данные страницы (meta, facts, live, card…); чего в e2 ещё нет — в notYet. Повторный прогон — те же байты (кроме source)
  G15 (check, по файлам) — переезд: inscriptions и sale e2 = v1 (доставка надписи пишет в v1; stanok insert --inscription переносит сам),
        точки, их тексты, кадр надписи (?n=), открытка и продажа на странице e2 = CONFIG e1.62 из того же building.json v1
  G17 (check, Chrome) — герои и шоу «Ожить» в закат/ночь непрозрачны, как днём (по альфе снимка: со слоем и без × тон вкл/выкл), без тени,
        которой нет днём (tools/stanok_g17.mjs); красные случаи ?break=show-nightdiff (e2.0.20), ?break=actors-nightclip (e2.0.19)
  G18 (check, Chrome) — «День» не ярче и не мыльнее самого рисунка (?off=daylook — тот же конвейер без дневной обработки): яркость, белое,
        контраст штриха против «Заката» того же кадра (tools/stanok_g18.mjs); красные случаи ?break=noon-flat (полдень без теней, ×1,05), ?break=noon-ink (без туши штриха e2.0.100),
        ?break=tone-curve (глубина тона прежней кривой — закат чётче полудня, e2.0.103), ?break=noon-shade (тушь полудня ×0,9 при закатной ×0,68, e2.0.104)
  G19 (check, Chrome) — третья волна по iPhone (21.11): ПК 1440×900 вписан по высоте, ступень качества не падает от разовых подвисаний,
        герой ночью в своём цвете (как ночной рисунок), шоу ночью не дороже ×5 дня и без «тени снесённого» (tools/stanok_g19.mjs);
        красные случаи ?break=fit-cover, perf-mean, actors-ratio, show-slow, show-ghost (всё — e2.0.25)
        + часть fail (e2.0.28): кадр не пришёл / viewer.js не загрузился → плашка «страница не загрузилась» (hy+ru, «попробовать снова», «на главную»); красный ?break=fail-silent
  G20 (check, Chrome + WebKit, e2.0.29; e2.0.90 — «Фото» на сцене) — фото закрывает сцену (cover, без искажения), точка центра над серединой рисунка (±3 px от расчёта),
        линия на 60 % (слева фото, справа рисунок не тронут), линия тонкая, ручка ≥ 44 px, протяжка туда-сюда, взмах вбок не листает кадр, сцена на паузе,
        табличка с годом и автором/архивом, ссылка-источник (target=_blank, rel=noopener), выход биркой меню / касанием / смахом вниз, значок погашен на кадре
        без фото; снимки телефона и ПК (tools/stanok_g20.mjs); красные случаи ?break=orig-shift, orig-small. У здания без фото — ПРОПУЩЕНО
  G16, G17, G19 WebKit (check, 24.11) — те же гейты второй раз в WebKit Playwright (движок Safari, телефон iPhone 15; tools/stanok_gwk.mjs):
        Нарек смотрит на iPhone, а Chrome-прогон его не видит (в WebKit ночная сборка шоу была ×8 дня — в Chrome ×3,5). WebKit не установлен —
        ПРОПУЩЕНО и строка ВНИМАНИЕ; поставить: npm install --no-save playwright-core && node node_modules/playwright-core/cli.js install webkit
  --chrome none — гейты только по файлам (в службе B-runner Chrome виснет): G1, G6б, G7, G10, G12, G16, G17, G18, G19 и рендер G3 — ПРОПУЩЕНО
  Сторож Chrome: каждый запуск node + Chrome ≤ --run-timeout / STANOK_RUN_TIMEOUT (900 с), весь гейт ≤ --gate-timeout / STANOK_GATE_TIMEOUT (2400 с; самопроверка гейта —
        свой бюджет); по таймауту Chrome закрывается (tools/stanok_guard.mjs), гейт КРАСНЫЙ «ТАЙМАУТ …», а не висит
  python3 tools/stanok.py reap   # погасить сирот прошлых прогонов (headless Chrome puppeteer и tools/stanok_*.mjs без родителя); check о них предупреждает
  python3 tools/stanok.py build   tests/pogos-petros --site DIR # страница e2: DIR/beta/e2/<id>/ + движок DIR/e/<версия>/ + manifest + штамп
  python3 tools/stanok.py build   tests/pogos-petros --site DIR --beta   # страница беты: DIR/beta/tests/<slug>-e2/ + движок DIR/beta/e/<версия>/
  python3 tools/stanok.py beta    tests/pogos-petros [--dry-run]  # ТОЛЬКО советник: бета e2 в main (worktree от origin/main, коммит только этих папок, пуш)
  python3 tools/stanok.py beta-status tests/pogos-petros [--fetch 0]  # что РЕАЛЬНО на бете e2: страница есть, версия = e2/VERSION (после ЛЮБОЙ выкладки беты:
                                                                       # publish_beta.py стирает beta/ целиком — 21.11 так пропала e2.0.26)
  python3 tools/stanok.py live    tests/pogos-petros [--dry-run] [--message "…"]  # ТОЛЬКО советник после «да» Нарека: живое здание на e2 (бета == живое, шапка прежняя)
  python3 tools/stanok.py live    tests/surb-nikolay --new [--dry-run]  # первый выход здания сразу на e2: шапка из meta + live, едут about/history/og/card/manifest
  python3 tools/stanok.py perf    tests/pogos-petros [--frame 0] [--wx snow] [--cpu 4,6]   # замер скорости (Мак, Chrome с GPU) → tests/<slug>/report/perf_a_snow.md
  python3 tools/stanok.py check   tests/pogos-petros [--gate G1,G5,G7,G10,G12] [--frames 0,1] [--selftest] [--out DIR] [--e1site DIR] [--chrome PATH]
        G7 (кнопки), G10 (живость и изюминки), G16 (ни один слой не пропадает в сочетаниях время × погода), G1 (ветер) и G6(б) идут в Chrome; --frames — только эти кадры (в облачной VM весь дом — дольше 20 мин); --out — куда положить листы G7;
        --e1site — копия сайта на e1.62 с Кукурузником (report/stanok-p0/site-before.tgz) для красного случая G6 «дождь e1.62»
  python3 tools/stanok.py parity  tests/pogos-petros --out DIR [--frames 0,1] [--states day,sunset,night,rain,snow] [--tilts L,C,R] [--sky 1] [--chrome PATH]
        паритет с e1.62: сцена e2 против сцены e1.62, собранной из тех же кадров БЕЗ ещё не перенесённых эффектов (актёры, pix, шоу) и без
        теней облаков у обоих — 0 отличий; --sky 1 — паритет теней облаков: с порогом (e1.62 рисует их сеткой) и красным случаем «небо сдвинуто»
        «Снег» — последним: тающий снег e2 идёт сверху вниз, а не разом (tests/<здание>/migration-allowed.json — разрешённые отличия)
  python3 tools/stanok.py showcmp tests/pogos-petros --out DIR [--frames 0,1,2] [--chrome PATH]
        шоу «до/после» на e2 против e1.62: стоп-кадры показа (секунды — SHOW_SECS), день, наклон C; отличия — только migration-allowed.json

Настройки здания для e2 — <здание>/building.e2.json (v1 building.json рядом не трогается: на нём живут бета и live на e1.62).
Ошибка настроек — «ОШИБКА building.json: …», код выхода 1, на диск ничего не пишется (гейт G8).
Гейты с браузером (G6б, паритет) идут только там, где есть Chrome; без него — «ПРОПУЩЕНО» (не зелёный и не красный).
"""
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape as html_escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_engine      # noqa: E402
import stanok_actor      # noqa: E402
import stanok_insert     # noqa: E402
import stanok_layers     # noqa: E402
import stanok_pack       # noqa: E402
import stanok_masks      # noqa: E402
import stanok_original   # noqa: E402
import stanok_schema     # noqa: E402
import stanok_life       # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
E2 = ROOT / 'e2'


def ensure_ffmpeg():
    """CHKA_FFMPEG не задан → ffmpeg ищется так же, как в build_video.py: ROOT/_bin, /opt/homebrew/bin, /usr/local/bin, затем PATH.
    Находка пишется только в os.environ этого процесса (его читает stanok_actor.ffmpeg()); PATH и среда команд не меняются."""
    if os.environ.get('CHKA_FFMPEG'):
        return os.environ['CHKA_FFMPEG']
    path = os.pathsep.join([str(ROOT / '_bin'), '/opt/homebrew/bin', '/usr/local/bin', os.environ.get('PATH', '')])
    found = shutil.which('ffmpeg', path=path)
    if found:
        os.environ['CHKA_FFMPEG'] = found
    return found


ensure_ffmpeg()
CFG_NAME = 'building.e2.json'
# Слова, которые в исходниках e2 разрешены только в core/clock.js (гейт G6а). Исключения — с причиной.
TIME_WORDS = ('Date.now', 'new Date', 'performance.now', 'setTimeout', 'setInterval', 'Math.random', 'requestAnimationFrame')
TIME_ALLOW = {('core/clock.js', w): 'единственный источник времени' for w in TIME_WORDS}
TIME_ALLOW[('core/prep.js', 'setTimeout')] = 'пауза перед повторной загрузкой картинки (не движение; файл — копия prep.js e1.62)'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def webkit_path():
    """Путь к WebKit Playwright (движок Safari) для прогона G16/G17/G19 «как на iPhone», или None (не установлен).
    Поставить: npm install --no-save playwright-core && node node_modules/playwright-core/cli.js install webkit (≈ 75 МБ)."""
    if os.environ.get('STANOK_WEBKIT') == '0':
        return None
    try:
        r = subprocess.run(['node', '-e', "import('playwright-core').then(m => console.log(m.webkit.executablePath())).catch(() => console.log(''))"],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    p = r.stdout.strip()
    return p if p and Path(p).exists() else None


def chrome_path(arg=None):
    for p in (arg, os.environ.get('CHKA_CHROME'), '/usr/bin/google-chrome', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'):
        if p and Path(p).exists():
            return p
    return None


# ---------------------------------------------------------------- сборка страницы
def read_building(bdir):
    p = ROOT / bdir / CFG_NAME if not Path(bdir).is_absolute() else Path(bdir) / CFG_NAME
    if not p.is_file():
        raise SystemExit('ОШИБКА building.json: нет файла %s' % p)
    raw = p.read_bytes()
    try:
        return json.loads(raw.decode('utf-8')), raw, p
    except json.JSONDecodeError as e:
        raise SystemExit('ОШИБКА building.json: %s не читается как JSON (строка %d, символ %d): %s' % (p.name, e.lineno, e.colno, e.msg))


BETA_PAGE = 'beta/tests/%s-e2/'     # страница e2 в бете (рядом с бетой e1.62 beta/tests/<slug>/, её не трогает); движок — beta/e/<версия>/


def build(bdir, site, page=None, e2=E2, building=None, quiet=False, eng_root='', stamp_raw=None):
    """Собирает страницу здания на e2. Возвращает папку страницы (от корня сайта). Сначала ВСЕ проверки, потом запись.
    eng_root — где на сайте лежат версии движка e/<версия>/ ('' — корень сайта; 'beta/' — внутри беты: публикация беты коммитит только beta/)."""
    if building is None:
        b, raw, bpath = read_building(bdir)
    else:
        b, raw, bpath = building, stamp_raw or json.dumps(building, ensure_ascii=False, sort_keys=True).encode('utf-8'), None   # stamp_raw — файл настроек, из которого сделан building (шаг live)
    src = (bpath.parent if bpath else (ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)))
    fdir_name = b.get('framesDir', 'frames/') if isinstance(b, dict) else 'frames/'
    cfg, files = stanok_schema.resolve(b, src / fdir_name)
    if not (e2 / 'viewer.js').is_file() or not (e2 / 'prep.js').is_file():
        raise SystemExit('ОШИБКА сборки: движок e2 не собран (python3 tools/build_engine.py)')
    ver = build_engine.version(e2)
    site = Path(site)
    page = (page or 'beta/e2/%s/' % cfg['id']).strip('/') + '/'
    eng_dir = site / eng_root / 'e' / ver
    eng = {n: (e2 / n).read_bytes() for n in ('viewer.js', 'prep.js')}
    eng.update(lib_files(e2))                        # открытка: postcard.js, бумага, шрифты (копии e1.62 — e2/lib/, гейт G5)
    eng['VERSION'] = (ver + '\n').encode()
    for n, data in eng.items():                      # выпущенная версия неизменяема
        if (eng_dir / n).is_file() and (eng_dir / n).read_bytes() != data:
            raise SystemExit('ОШИБКА сборки: на сайте уже лежит другой движок версии %s (%se/%s/%s). Версия неизменяема — смени e2/VERSION.' % (ver, eng_root, ver, n))
    manifest = {'schema': 1, 'building': cfg['id'], 'engine': ver, 'files': {}}
    for fn in files:
        data = (src / fdir_name / fn).read_bytes()
        manifest['files'][fn] = {'sha256': sha(data), 'bytes': len(data)}
    # производные файлы (маски огней, карты погоды): считает станок из файлов кадра, в репозитории их нет (tools/stanok_masks.py)
    made = {}
    for d in cfg.pop('derived', []):
        if d['file'] not in made:
            made[d['file']] = stanok_masks.make(d['maker'], {k: (str(src / fdir_name / v) if isinstance(v, str) else [str(src / fdir_name / x) for x in v]) for k, v in d['from'].items()}, params=d.get('params'))
        data, meta = made[d['file']]
        manifest['files'][d['file']] = {'sha256': sha(data), 'bytes': len(data), 'derived': d['maker']}
        tgt = cfg['frames'][d['frame']] if d['frame'] is not None else cfg
        tgt.setdefault('derived', {})[d['key']] = meta
    # e2.0.110 (задача «живые страницы быстро»): PNG кадра (маски, крона, погода, огни) уходят на сайт WebP без потерь — те же пиксели (сверка
    # после сжатия, альфа и цвет под прозрачным — exact), на треть легче. Исходники в frames/ — прежние PNG. STANOK_PNG=1 — как до e2.0.110.
    lossless = {}
    for fn in list(files) + list(made):
        if fn.lower().endswith('.png') and fn not in lossless:
            data = made[fn][0] if fn in made else (src / fdir_name / fn).read_bytes()
            w = png_to_webp(data)
            if w is not None:
                lossless[fn] = (webp_name(fn, set(files) | set(made)), w)
                manifest['files'][lossless[fn][0]] = {'sha256': sha(w), 'bytes': len(w), 'lossless': fn}
    for f in cfg['frames'] + [cfg]:      # файлы кадров и файлы здания (лист частиц)
        f['files'] = {k: 'frames/%s?v=%s' % ((lossless[fn][0], manifest['files'][lossless[fn][0]]['sha256'][:8]) if fn in lossless else (fn, manifest['files'][fn]['sha256'][:8]))
                      for k, fn in f.get('files', {}).items()}
    depth = page.count('/')
    cfg['engine'] = {'base': '../' * depth + eng_root + 'e/%s/' % ver, 'version': ver}
    man_text = json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + '\n'
    stamp = {'building': sha(raw), 'schema': sha((e2 / 'effects.schema.json').read_bytes()), 'engine': ver,
             'engineSrc': build_engine.src_sha(e2), 'manifest': sha(man_text.encode('utf-8'))}
    title = ((b.get('text') or {}).get('title') or {}).get('ru') or cfg['id']
    html = (e2 / 'page.html').read_text(encoding='utf-8')
    for k, v in (('{{VERSION}}', ver), ('{{STAMP}}', stamp['building'][:16]), ('{{TITLE}}', title), ('{{ENGINE}}', cfg['engine']['base']),
                 ('{{CONFIG}}', json.dumps(cfg, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'))):
        html = html.replace(k, v)
    # --- запись ---
    eng_dir.mkdir(parents=True, exist_ok=True)
    for n, data in eng.items():
        (eng_dir / n).parent.mkdir(parents=True, exist_ok=True)
        (eng_dir / n).write_bytes(data)
    out = site / page
    (out / 'frames').mkdir(parents=True, exist_ok=True)
    for fn in files:
        shutil.copyfile(src / fdir_name / fn, out / 'frames' / fn)
    for fn, (data, _) in made.items():
        (out / 'frames' / fn).write_bytes(data)
    for fn, (wn, data) in lossless.items():      # рядом с PNG (его страница больше не просит; прямые ссылки на старый адрес не ломаются)
        (out / 'frames' / wn).write_bytes(data)
    (out / 'frames' / 'manifest.json').write_text(man_text, encoding='utf-8')
    (out / 'build.json').write_text(json.dumps(stamp, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    (out / 'index.html').write_text(html, encoding='utf-8')
    if not quiet:
        print('собрано: %s (e2 %s, кадров %d, файлов %d + производных %d)' % (page, ver, len(cfg['frames']), len(files), len(made)))
    return page


def webp_name(fn, taken):
    """x_mask.png → x_mask.webp; занято другим файлом кадра — x_mask.png.webp."""
    w = fn[:-4] + '.webp'
    return w if w not in taken else fn + '.webp'


def png_to_webp(data):
    """PNG → WebP без потерь, если пиксели после сжатия те же и файл легче на ≥ 10 %; иначе None (остаётся PNG).
    Не трогаются: PNG с цветовым профилем или гаммой (iCCP/gAMA/cHRM — браузер показал бы <img> иначе), 16 бит, без Pillow, STANOK_PNG=1."""
    if os.environ.get('STANOK_PNG') == '1':
        return None
    if any(t in data[:4096] for t in (b'iCCP', b'gAMA', b'cHRM')):
        return None
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        im = Image.open(io.BytesIO(data))
        if im.mode not in ('L', 'LA', 'RGB', 'RGBA', 'P'):
            return None
        if im.mode in ('P', 'LA'):
            im = im.convert('RGBA')
        b = io.BytesIO()
        im.save(b, 'WEBP', lossless=True, quality=100, method=4, exact=True)
        w = b.getvalue()
        if len(w) > 0.9 * len(data):
            return None
        back = Image.open(io.BytesIO(w))
        if back.size != im.size or back.convert('RGBA').tobytes() != im.convert('RGBA').tobytes():
            return None
        return w
    except Exception:
        return None


LIB_FROM_E1 = 'engine'     # e2/lib/ — копии файлов e1.62 (открытка: postcard.js, paper/, fonts/); правятся только вместе с оригиналом, G5 сверяет байты


def lib_files(e2=E2):
    """Файлы библиотек движка (e2/lib/…) → {путь в e/<версия>/: байты}. Выходят рядом с viewer.js и неизменяемы вместе с версией."""
    d = e2 / 'lib'
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob('*')) if p.is_file()} if d.is_dir() else {}


def lib_check(e2=E2):
    """G5 для библиотек: e2/lib/<файл> — байт в байт тот же, что <engine>/<файл> e1.62 (пока e1.62 живёт рядом). Исходники библиотек не входят
    в sha исходников e2 (build.lock.json), поэтому их неизменность держит эта сверка: правка копии без оригинала — красный."""
    probs, src = [], ROOT / LIB_FROM_E1
    for n, data in lib_files(e2).items():
        o = src / n
        if not o.is_file():
            probs.append('e2/lib/%s: нет оригинала %s/%s — сверить нечем' % (n, LIB_FROM_E1, n))
        elif o.read_bytes() != data:
            probs.append('e2/lib/%s не совпадает с %s/%s (копия e1.62 правлена? выпущенный движок неизменяем)' % (n, LIB_FROM_E1, n))
    if 'postcard.js' not in lib_files(e2):
        probs.append('e2/lib/postcard.js нет — открытке нечем рисовать')
    return probs


def page_config(site, page):
    html = (Path(site) / page / 'index.html').read_text(encoding='utf-8')
    m = re.search(r'window\.E2_BUILDING = (\{.*\});</script>', html)
    return json.loads(m.group(1).replace('<\\/', '</')), html


# ---------------------------------------------------------------- перенос настроек v1 → format 2 (П1: parallax + tod)
# ключи tuning v1, которые уже перенесены в effects (или сознательно не переезжают: свет кодом — LAMP_BREATH → lights, NIGHT_MAIN_WINS)
TUNING_MOVED = ('MAX_SHIFT_X', 'MAX_SHIFT_Y', 'ZOOM_NEAR', 'BREATH_AMPLITUDE', 'BUILDING_DEPTH_PIXEL', 'LAMP_BREATH', 'NIGHT_MAIN_WINS')
TUNING_MOVED_FX = {'weather': ('WEATHER', 'WX_PARTICLES', 'RAIN_DROPS'),     # переезжают вместе со своим эффектом (пока его нет в схеме — notYet)
                   'sky': ('CLOUD_FIELD', 'CLOUD_FIELD_NIGHT', 'CLOUD_FIELD_SCALE', 'CLOUD_FIELD_SPEED')}
FRAME_MOVED_FX = {'weather': ('snowMask', 'wx'), 'sky': ('cloudShadow',), 'actors': ('poses',), 'show': ('showVideo', 'parade'), 'hotspots': ('hotspots',)}
# П5: данные страницы, продажи и открытки — переезжают как есть (та же форма, что в v1; схема проверяет типы, надписи и продажу вместе)
TOP_MOVED = ('meta', 'app', 'links', 'facts', 'aboutFacts', 'postcardFile', 'postcard', 'live', 'card', 'sale', 'inscriptions')


def frame_sky(f, kind, cf):
    """Небо кадра v1 → effects.sky кадра: сила тени облаков (cloudShadow × CLOUD_FIELD; 0 в e1.62 читался как 0,12) и плывущие облака
    рисунка (первая деталь pix с kind: drift). Интерьер — без неба (в e1.62 тени облаков шли и под крышей — не переносится)."""
    if kind == 'interior':
        return {'shadow': 0, 'drift': False}
    s = {'shadow': round((f.get('cloudShadow') or 0.12) * (cf or 1), 4), 'drift': False}
    for p in f.get('pix') or []:
        if p.get('kind') == 'drift':
            s['drift'] = {'box': p['box'], 'px': p['p'][0], 'periodS': p['p'][1], 'phase': p['p'][2] if len(p['p']) > 2 else 0}
            break
    return s


def frame_weather(f, kind, fdir):
    """Погода кадра v1 → effects.weather кадра: frames[].wx (множители e1.48), snowMask, радуга из поз (wx: after)."""
    k = (f.get('wx') or {}).get('k', [1, 1, 1, 1])
    parts = (f.get('wx') or {}).get('particles', True)
    on = kind != 'interior' and bool(parts) and any(k[:3])
    w = {'rain': on, 'snow': on, 'snowMask': on and bool(f.get('snowMask')) and bool(k[3]) and (fdir / (f['name'] + '_snow.webp')).is_file()}
    for a in (f.get('poses') or {}).get('actors', []):
        if a.get('wx') == 'after' and a.get('srcs'):
            w['rainbow'] = {'file': a['srcs'][0], 'rect': [round(min(max(x, 0), 1), 5) for x in a['rect']]}
    return w


def _iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0


def frame_actors(f, kind, wx):
    """Позы и ролики v1 (frames[].poses, e1.44–e1.59) → effects.actors кадра (docs/STANOK.md §4.6). Записи с перекрывающимися
    прямоугольниками — один герой; ролики по часам зрителя: утро и день → media.day, вечер и ночь (19–5) → media.night; погода (wx) —
    картинка Gemini + ролик поверх неё в одном варианте; tap — ролик тапа (poses.tap.hit — место). Радуга (wx: after) — эффект weather.
    Карты тона (poses.tone) не переезжают: тон «версия / день» движок считает сам. emotion — у героя есть дневная петля и свои
    варианты на каждую погоду кадра (стандарт изюминки)."""
    P = f.get('poses') or {}
    groups = []
    for a in P.get('actors', []):
        if a.get('wx') == 'after':
            continue
        g = next((q for q in groups if _iou(q['rect'], a['rect']) >= 0.4), None)
        if g is None:
            g = {'rect': a['rect'], 'items': []}
            groups.append(g)
        g['items'].append(a)
    out = []
    for g in groups:
        first = next((a for a in g['items'] if a.get('video')), g['items'][0])
        stem = (first.get('video') or (first.get('srcs') or ['x'])[0]).rsplit('.', 1)[0]
        stem = re.sub(r'^(vid_|show_wx_|show_pose_)', '', stem)
        toks = stem.split('_')
        aid = '-'.join(toks[:2] if first.get('video') else toks)
        media, imgs = {}, {}
        var = lambda a: {k: v for k, v in (('name', a['video'].rsplit('.', 1)[0]), ('rect', [round(x, 5) for x in a['rect']]), ('video', a['video']),
                                            ('mask', a.get('mask')), ('hours', a.get('hours'))) if v is not None}
        for a in g['items']:
            w = a.get('wx')
            slots = ['rain', 'snow'] if w is True else ([w] if w else [])
            if not a.get('video'):
                for sl in slots:
                    imgs[sl] = a
                continue
            v = var(a)
            if a.get('tap'):
                media['tap'] = v
            elif slots:
                for sl in slots:
                    media.setdefault(sl, []).append(dict(v))
            else:
                h = a.get('hours')
                if h and h[0] > h[1]:
                    media.setdefault('night', []).append(v)
                else:
                    media.setdefault('day', []).append(v)
        for sl, im in imgs.items():      # картинка погоды (Gemini) — под роликом той же погоды; ролика нет — одна картинка
            src = im['srcs'][0]
            if media.get(sl):
                for v in media[sl]:
                    v['image'] = src
                    if [round(x, 5) for x in im['rect']] != v['rect']:
                        v['imageRect'] = [round(x, 5) for x in im['rect']]
            else:
                media[sl] = [{'name': src.rsplit('.', 1)[0], 'rect': [round(x, 5) for x in im['rect']], 'image': src}]
        if 'night' not in media and 'day' in media:
            media['night'] = 'drawing'
        ws = [k for k in ('rain', 'snow') if wx.get(k)]
        a = {'id': aid, 'emotion': bool(media.get('day')) and all(media.get(k) for k in ws), 'rect': [round(x, 5) for x in g['rect']], 'media': media}
        tp = P.get('tap')
        if tp and 'tap' in media:
            a['hit'] = [round(x, 5) for x in tp['hit']]
        out.append(a)
    return out


SHOW_GRADES = ('candles', 'doorlight', 'cinema')     # fx.items e1.62 — обработка пикселей сцены (details.js SHK → viewer.js showGrade)


def show_items_left(f):
    """Детали fx.items кадра v1, которых шоу e2 (type fx) не умеет: их кадр остаётся в notYet целиком (шоу не переносится)."""
    left, grades = [], 0
    for it in (f.get('fx') or {}).get('items') or []:
        k = it.get('kind')
        if k in SHOW_GRADES:
            grades += 1
            ok = grades == 1
        elif k == 'letters':
            ok = bool((it.get('carve') or {}).get('time'))      # резьба штрихами по карте времени (e1.52); старые клетки букв — нет
        elif k == 'image':
            ok = not any(it.get(q) for q in ('rect', 'blend', 'hole'))
        else:
            ok = False
        if not ok:
            left.append(k)
    return left


def frame_show(f):
    """Шоу кадра v1 (кнопка парада со стилем fx) → effects.show кадра: showVideo e1.50 + fx.cam e1.43 + fx.tod e1.45 → type video;
    fx.items без ролика (обработка candles / doorlight / cinema + огни pix flame/halo, буквы-резьба letters, картинка image) → type fx;
    showCaption → caption. Кадр с деталями, которых e2 не умеет (show_items_left), — без шоу, fx остаётся в notYet."""
    sv, fx = f.get('showVideo'), f.get('fx') or {}
    items = fx.get('items') or []
    if not sv and items and not show_items_left(f):
        out = {'type': 'fx', 'dur': fx.get('dur', 16), 'tod': fx.get('tod')}     # 16 — FX_DUR e1.62
        if fx.get('cam'):
            out['cam'] = {k: fx['cam'][k] for k in ('at', 'zoom', 'to', 't') if k in fx['cam']}
        for it in items:
            k = it['kind']
            if k in SHOW_GRADES:
                out['grade'] = dict({'kind': k}, **{q: it[q] for q in ('t', 'fade') if q in it})
            elif k == 'letters':
                C = it['carve']
                out['letters'] = dict({'rect': [round(x, 6) for x in it['rect']], 'groove': C['groove'], 'light': C['light'], 'time': C['time']},
                                      **{q: it[q] for q in ('t', 'fade', 'lightK', 'write', 'blaze') if q in it})
            elif k == 'image':
                out['image'] = {q: it[q] for q in ('src', 't', 'fade', 'alpha', 'rise', 'ease', 'steady', 'glow') if q in it}
        if out.get('grade') and out['grade']['kind'] in ('candles', 'doorlight'):     # огни, которыми живёт обработка; порядок — как в pix (номер огня = фаза)
            out['pix'] = [{q: p[q] for q in ('kind', 'box', 'key', 'lo', 'hi', 'p') if q in p} for p in f.get('pix') or [] if p.get('kind') in ('flame', 'halo')]
        if f.get('showCaption'):
            out['caption'] = f['showCaption']
        return out
    if not sv:
        return {'type': 'none'}
    v = {k: sv[k] for k in ('rect', 'video', 'mask', 't', 'fade', 'diff', 'keep', 'eraseV') if sv.get(k) is not None}
    v['rect'] = [round(min(max(x, 0), 1), 6) for x in v['rect']]
    out = {'type': 'video', 'dur': fx.get('dur', sv['t'][1] + 1), 'video': v, 'tod': fx.get('tod')}
    if fx.get('cam'):
        out['cam'] = {k: fx['cam'][k] for k in ('at', 'zoom', 'to', 't') if k in fx['cam']}
    return out


def migrate(bdir):
    """building.json (v1, e1.62) → building.e2.json. Переносит только то, что уже есть в e2/effects.schema.json;
    остальное перечисляет в notYet. Числа — те же, что видит e1.62 (tuning здания поверх engine/config.json)."""
    src = ROOT / bdir
    v1 = json.loads((src / 'building.json').read_text(encoding='utf-8'))
    base = json.loads((ROOT / 'engine' / 'config.json').read_text(encoding='utf-8'))
    tun, look = v1.get('tuning', {}), v1.get('look', {})
    get = lambda k: tun.get(k, base.get(k))
    lk = dict(base.get('LOOK', {}))
    for k, v in (tun.get('LOOK') or {}).items():
        lk[k] = dict(lk.get(k, {}), **v)
    S = stanok_schema.load_schema()
    FX = S['effects']

    def trim(obj, spec, kind=None):     # убрать значения, равные умолчанию схемы
        out = {}
        for k, v in obj.items():
            s = spec[k]
            if s['type'] == 'object' and isinstance(v, dict):
                t = trim(v, s['keys'], kind)
                if t:
                    out[k] = t
                continue
            ok, d = stanok_schema._default(s, kind)
            if not ok or d != v:
                out[k] = v
        return out

    par = {'shiftX': get('MAX_SHIFT_X'), 'shiftY': get('MAX_SHIFT_Y'), 'zoomNear': get('ZOOM_NEAR'), 'baseScale': get('BASE_SCALE'),
           'depthBlurPx': get('DEPTH_BLUR_PX'), 'smooth': get('SMOOTH'), 'returnMs': get('RETURN_MS'), 'crossfadeMs': get('FRAME_CROSSFADE_MS'),
           'maxTiltDeg': get('MAX_TILT_X_DEG'), 'breath': {'amp': get('BREATH_AMPLITUDE'), 'periodS': get('BREATH_PERIOD_S')}}
    sp, sm = lk['sunsetProc'], lk['sunsetSmear']
    tod = {'day': look['day'], 'noon': {} if look.get('noon') else False,     # полдень e2 — свой (V4, 05.12): ключи v1 не переезжают 'daySunsetS': get('DAY_SUNSET_S'), 'sunsetNightS': get('SUNSET_NIGHT_S'),
           'sunsetProc': {k: sp[k] for k in ('tint', 'skyLow', 'skyHigh', 'glowColor', 'glowStrength', 'windowColor', 'windowStrength')},
           'sunsetShade': {'length': sm['length'], 'strength': sm['strength'], 'dark': sm['dark']},
           'night': {'dim': (look.get('night') or {}).get('dim', get('NIGHT_DIM'))}}
    # огни (П2): мерцание nglow и фонари кодом e1.62 не переезжают — их заменяет эффект lights; из старого берётся только «дыхание» фонаря
    lights = {'flicker': {'lamp': get('LAMP_BREATH') or 0.03}}
    # погода (П2): доли «пасмурно / мокро» и снег — как видит e1.62; частицы — другие намеренно (листы Gemini в сцене), их цвет не переносится
    fdir = src / v1.get('framesDir', 'frames/')
    lw, W1, sn = lk['weather'], get('WEATHER') or {}, look.get('snow') or {}
    weather = {'fadeMs': get('WEATHER_FADE_MS'), 'overcast': {'gray': lw['overcastGray'], 'dim': lw['overcastDim'], 'sky': lw['overcastSky']}, 'wetDim': lw['wetDim'],
               'rain': {'overcast': W1.get('rain', [0.35])[0], 'wet': W1.get('rain', [0, 0, 0.45])[2], 'drops': min(400, get('RAIN_DROPS') or 380)},
               'snow': {'overcast': W1.get('snow', [0.35])[0], 'accumS': sn.get('accumS', 12), 'meltS': sn.get('meltS', 30), 'tint': lw['snowTint'], 'k': lw['snowK']},
               'sprites': {'flakes': sorted(p.name for p in fdir.glob('show_flake_*.png'))[:8], 'rain': sorted(p.name for p in fdir.glob('show_rain_*.png'))[:8]}}
    # небо (П2): поле теней облаков — те же числа, что у e1.62 (CLOUD_FIELD*); тени туч в непогоду — LOOK.weather.overcastShadow.
    # Режим «два пятна» (CLOUD_FIELD = 0) в e2 не переехал: у эффекта один режим — поле
    sky = {'clouds': {'scale': get('CLOUD_FIELD_SCALE') or 2.4, 'speed': get('CLOUD_FIELD_SPEED') or 0.011, 'night': get('CLOUD_FIELD_NIGHT') or 0,
                      'overcast': lw.get('overcastShadow', 0.3)}}
    if not get('BUILDING_DEPTH_PIXEL'):
        raise SystemExit('перенос: у здания BUILDING_DEPTH_PIXEL = false, а в e2 глубина здания всегда по точкам — сначала пересобрать слои')
    old = json.loads((src / CFG_NAME).read_text(encoding='utf-8')) if (src / CFG_NAME).is_file() else {}
    oldf = {f['name']: f for f in old.get('frames', [])}
    frames, moved = [], {'name', 'caption', 'crop', 'sky', 'sun', 'tiltK', 'noon', 'sunset', 'hidden'}
    moved |= {'nightHalo', 'nightWins', 'nightLamps', 'lamps'}     # свет кодом e1.62 не переезжает (docs/STANOK.md §2.2): ночь — рисунок Gemini + lights
    tun_moved = set(TUNING_MOVED)
    for e in FX:                                                   # ключи эффекта считаются перенесёнными, только когда эффект есть в схеме
        moved |= set(FRAME_MOVED_FX.get(e, ()))
        tun_moved |= set(TUNING_MOVED_FX.get(e, ()))
    not_yet = set()
    for f in v1['frames']:
        tk, end = f.get('tiltK'), f['sky']['end']
        kind = 'wide' if tk is None or tk > 0.5 else ('interior' if end < 0.05 else 'close')
        has_sunset = bool(f.get('sunset', True)) and (src / v1.get('framesDir', 'frames/') / (f['name'] + '_sunset.webp')).is_file()
        fe = {'parallax': {'tilt': 1 if tk is None else tk, 'crop': f.get('crop', [0, 0, 1, 1])},
              'tod': {'sky': {'ref': f['sky']['ref'], 'end': end}, 'noonK': f.get('noon', 1) if look.get('noon') else 0,
                      'sunsetPicture': has_sunset, 'sun': f.get('sun') if end >= stanok_schema.SKY_MIN else None},
              'lights': {},
              'weather': frame_weather(f, kind, fdir),
              'sky': frame_sky(f, kind, get('CLOUD_FIELD'))}
        fe['actors'] = {'list': frame_actors(f, kind, fe['weather'] if kind != 'interior' else {})}
        fe['show'] = frame_show(f)
        fe['hotspots'] = {'list': [{k: h[k] for k in ('key', 'layer', 'u', 'v') if k in h} for h in f.get('hotspots') or []]}
        g = {'name': f['name'], 'kind': kind}
        if f.get('caption'):
            g['caption'] = f['caption']
        g['effects'] = {e: trim(fe[e], FX[e]['frame'], kind) for e in fe if e in FX}
        for e, v in (oldf.get(f['name'], {}).get('effects') or {}).items():     # то, чего в v1 нет (ветер: box крон — рука станка П3), — из прежнего building.e2.json
            if e in FX and e not in fe:
                g['effects'][e] = v
        g['effects']['tod'].setdefault('sun', fe['tod']['sun'])   # ключ обязателен (null — у кадра без неба)
        g['effects']['tod'].setdefault('sky', {})['end'] = end
        frames.append(g)
        not_yet |= {k for k, v in f.items() if k not in moved and v not in (None, [], {}, False, 0)
                    and not (k == 'fx' and 'show' in FX and not (v or {}).get('items'))      # fx без деталей кодом = камера и время суток шоу — перенесены
                    and not (k in ('fx', 'showCaption') and 'show' in FX and fe['show']['type'] == 'fx')}     # шоу из рисунка (type fx) и его подпись — перенесены
    top_s = stanok_schema.load_schema()['top']
    top = {k: v1[k] for k in TOP_MOVED if k in v1 and k in top_s}
    if v1.get('framesDir', 'frames/') != 'frames/':
        top['framesDir'] = v1['framesDir']
    not_top = sorted('top.' + k for k in v1 if k not in top and k not in ('format', 'id', 'text', 'look', 'tuning', 'frames', 'framesDir'))
    # look.captions — подписи кадров (плашка П6) и подпись шоу на пике показа (e2.0.19, core/ui.js): перенесены, не notYet
    # postcard.show — «Во время праздника» на открытке: с e2.0.19 читает fx/postcard.js (не notYet)
    out = {'format': 2, 'id': v1['id'], 'source': '%s/building.json (v1, движок e1.62)' % bdir,
           'notYet': sorted('frames[].' + k for k in not_yet) + sorted('tuning.' + k for k in tun if k not in tun_moved) + not_top}
    out.update(top)
    out.update({'text': v1.get('text'), 'look': {'frameSize': look['frameSize'], 'sunSide': look.get('sunSide', 'left')},
           'effects': {e: trim(v, FX[e]['building']) for e, v in (('parallax', par), ('tod', tod), ('lights', lights), ('weather', weather), ('sky', sky)) if e in FX},
           'frames': frames})
    stanok_schema.resolve(out, src / v1.get('framesDir', 'frames/'))     # перенесённое обязано проходить схему
    p = src / CFG_NAME
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('перенесено: %s (кадров %d; ещё не в e2: %d ключей — см. notYet)' % (p.relative_to(ROOT) if ROOT in p.parents else p, len(frames), len(out['notYet'])))


# ---------------------------------------------------------------- эталон e1.62 без ещё не перенесённых эффектов (для паритета)
def build_ref(bdir, site, sky=False, show=False):
    """Страница здания на e1.62 (engine/), где выключено всё, чего в e2 ещё нет: актёры, pix (кроме плывущих облаков), шоу, листья, события неба.
    Остаются наклон, время суток, погода, плывущие облака рисунка (pix drift → sky.drift). Кадры те же.
    sky=False — без теней облаков (точный паритет: 0 отличий); sky=True — с ними, как в building.json (паритет теней: с порогом)."""
    import build_pages
    v1 = json.loads((ROOT / bdir / 'building.json').read_text(encoding='utf-8'))
    for f in v1['frames']:
        items = (f.get('fx') or {}).get('items')
        keep = ('showVideo', 'fx') if show and f.get('showVideo') and not items else ()     # сверка шоу: видео-шоу, камера, время суток остаются
        if show and not f.get('showVideo') and items and not show_items_left(f):
            keep = ('fx',)      # шоу из рисунка (e2 type fx): детали fx и огни pix flame/halo, которыми живёт обработка
        for k in ('poses', 'leafFly', 'showVideo', 'fx', 'showCaption'):
            if k not in keep:
                f.pop(k, None)
        pix = f.pop('pix', None) or []
        drift = [q for q in pix if q.get('kind') == 'drift'][:1]     # облака рисунка плывут — эффект sky (П2)
        fire = [q for q in pix if q.get('kind') in ('flame', 'halo')] if keep == ('fx',) else []
        if drift or fire:
            f['pix'] = fire + drift     # огни первыми: номер огня в шейдере e1.62 = его фаза мерцания (у e2 — тот же порядок, effects.show.pix)
        f['parade'] = 'fx' if keep else False
        if not sky:
            f['cloudShadow'] = 1e-9     # 0 движок e1.62 читает как «нет значения» и ставит 0,12
        f['life'] = {'day': [], 'sunset': [], 'night': []}
    (v1.get('postcard') or {}).pop('show', None)     # «праздник» на открытке — без шоу снимать нечего
    # Поле облаков e1.62 рисует сцену СЕТКОЙ (тень считается в вершинах): координаты кадра интерполируются по мелким треугольникам
    # и расходятся с обычным прямоугольником на доли пикселя — шум на штрихах (~2 % пикселей). Поэтому точный паритет идёт без теней
    # облаков (и у e2 — ?off=clouds), а тени сравниваются отдельно и с порогом (parity --sky 1).
    if not sky:
        v1.setdefault('tuning', {}).update({'CLOUD_FIELD': 0, 'CLOUD_FIELD_NIGHT': 0})
        v1['tuning'].setdefault('LOOK', {}).setdefault('weather', {})['overcastShadow'] = 0     # тени туч в непогоду — тоже облака (эффект sky)
    site = Path(site)
    site.mkdir(parents=True, exist_ok=True)
    (site / 'CNAME').write_text('chka.am\n')
    if not (site / 'assets').exists():
        os.symlink(ROOT / 'assets', site / 'assets')
    root = Path(tempfile.mkdtemp(prefix='stanok-ref-root-'))
    (root / bdir).mkdir(parents=True)
    (root / bdir / 'building.json').write_text(json.dumps(v1, ensure_ascii=False), encoding='utf-8')
    for p in (ROOT / bdir).iterdir():
        if p.name != 'building.json':
            os.symlink(p, root / bdir / p.name)
    for p in ROOT.iterdir():
        if p.name not in ('tests', '.git') and not (root / p.name).exists():
            os.symlink(p, root / p.name)
    build_pages.build_beta(site, bdirs=[bdir], root=root)
    return 'beta/%s/' % bdir


# ---------------------------------------------------------------- гейты
def gate_g5(site, page, bdir, e2=E2, building_raw=None):
    """Кэш и версия: движок из папки своей версии и неизменён; у каждого файла кадра ?v=<sha>; штамп сборки = текущие настройки."""
    probs = list(build_engine.check(e2))
    site = Path(site)
    cfg, html = page_config(site, page)
    ver = build_engine.version(e2)
    if cfg['engine']['version'] != ver:
        probs.append('страница собрана на движке %s, а e2/VERSION = %s' % (cfg['engine']['version'], ver))
    m = re.search(r'<script src="([^"]*)viewer\.js\?v=([^"]+)"', html)
    if not m or not m.group(1).endswith('e/%s/' % ver) or m.group(2) != ver:
        probs.append('движок на странице подключён не из папки версии e/%s/' % ver)
    edir = Path(os.path.normpath(str(site / page / cfg['engine']['base'])))     # e/<версия>/ от корня сайта или внутри беты (beta/e/<версия>/)
    for n in ('viewer.js', 'prep.js'):
        p = edir / n
        if not p.is_file() or p.read_bytes() != (e2 / n).read_bytes():
            probs.append('%s/%s на сайте не совпадает с e2/%s' % (os.path.relpath(edir, site), n, n))
    probs += lib_check(e2)
    for n, data in lib_files(e2).items():
        p = edir / n
        if not p.is_file() or p.read_bytes() != data:
            probs.append('%s/%s на сайте не совпадает с e2/lib/%s' % (os.path.relpath(edir, site), n, n))
    man = json.loads((site / page / 'frames' / 'manifest.json').read_text(encoding='utf-8'))['files']
    for f in cfg['frames']:
        for key, url in f['files'].items():
            mm = re.fullmatch(r'frames/([^?]+)\?v=([0-9a-f]{8})', url)
            if not mm:
                probs.append('кадр %s: у файла «%s» нет ?v=<sha> (%s)' % (f['name'], key, url))
                continue
            fn, v = mm.groups()
            p = site / page / 'frames' / fn
            real = sha(p.read_bytes())[:8] if p.is_file() else None
            if fn not in man or man[fn]['sha256'][:8] != v or real != v:
                probs.append('кадр %s: %s — ?v=%s, а файл на сайте %s (старая картинка останется в кэше)' % (f['name'], fn, v, real))
    stamp = json.loads((site / page / 'build.json').read_text(encoding='utf-8'))
    raw = building_raw if building_raw is not None else read_building(bdir)[1]
    if stamp['building'] != sha(raw):
        probs.append('штамп сборки не совпадает с текущим %s — страница собрана из старых настроек' % CFG_NAME)
    if stamp['engine'] != ver or stamp['engineSrc'] != build_engine.src_sha(e2):
        probs.append('штамп сборки: движок страницы не тот, что в e2/ сейчас')
    return probs


def gate_g13(site, page):
    """Файлы: всё, на что ссылаются настройки, есть в manifest с верным sha; лишних файлов в папке кадров нет."""
    probs = []
    site = Path(site)
    cfg, _ = page_config(site, page)
    fdir = site / page / 'frames'
    man = json.loads((fdir / 'manifest.json').read_text(encoding='utf-8'))['files']
    for f in cfg['frames']:
        for key, url in f['files'].items():
            fn = url.split('?')[0].split('/', 1)[1]
            if fn not in man:
                probs.append('кадр %s: файл %s (ключ «%s») не записан в manifest.json — на сайт не доедет' % (f['name'], fn, key))
    for fn, q in man.items():
        p = fdir / fn
        if not p.is_file():
            probs.append('%s есть в manifest.json, а файла на сайте нет' % fn)
        elif sha(p.read_bytes()) != q['sha256'] or p.stat().st_size != q['bytes']:
            probs.append('%s: файл на сайте не тот, что в manifest.json (sha или размер)' % fn)
    for p in sorted(fdir.iterdir()):
        if p.name != 'manifest.json' and p.name not in man:
            probs.append('%s лежит в папке кадров, но его нет в manifest.json' % p.name)
    return probs


# ---------------------------------------------------------------- П5: продажи и данные страницы — e2 против e1.62 (гейт G15, по файлам)
SALE_FIELDS = ('inscriptions', 'sale')


def sale_sync(bdir):
    """Продажа надписи пишется в building.json v1 (на нём живёт e1.62: deliver_inscription, stanok insert --inscription). Здесь те же
    inscriptions и sale переносятся в building.e2.json — только эти два поля, через схему (красная запись не пишется). Нет e2-файла — False."""
    src = ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)
    p1, p2 = src / 'building.json', src / CFG_NAME
    if not p1.is_file() or not p2.is_file():
        return False
    v1, v2 = json.loads(p1.read_text(encoding='utf-8')), json.loads(p2.read_text(encoding='utf-8'))
    out = {}
    for k, v in v2.items():                       # порядок ключей прежний; новое поле — перед text
        if k == 'text':
            for f in SALE_FIELDS:
                if f in v1 and f not in v2:
                    out[f] = v1[f]
        if k in SALE_FIELDS:
            if k in v1:
                out[k] = v1[k]
            continue
        out[k] = v
    for f in SALE_FIELDS:
        if f in v1 and f not in out:
            out[f] = v1[f]
    stanok_schema.resolve(out, src / out.get('framesDir', 'frames/'))
    p2.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return True


def e1_page_data(b1, frames_url='frames/'):
    """Что видит e1.62 (CONFIG живой страницы, tools/build_pages.make_config): точки по кадрам (с точками надписей), тексты точек, кадр
    каждой надписи (?n=), открытка, продажа. Тот же make_config, что собирает live и бету e1.62."""
    import build_pages
    C = build_pages.make_config(b1, frames_url)
    names = [f['name'] for f in build_pages.visible_frames(b1)]
    hs = [[{k: h[k] for k in ('key', 'layer', 'u', 'v') if k in h} for h in fr] for fr in C['HOTSPOTS']]
    texts = {h['key']: C['I18N'].get(h['key']) for fr in C['HOTSPOTS'] for h in fr}
    return {'frames': names, 'hotspots': hs, 'texts': texts, 'inscr': {k: names[v] for k, v in (C.get('INSCR') or {}).items()},
            'postcard': C.get('POSTCARD'), 'postcardFile': C.get('POSTCARD_FILE'), 'sale': C.get('SALE')}


INSC_LBL = {'hy': 'Փորագրություն՝ %s · %s', 'ru': 'Надпись: %s · %s', 'en': 'Carved: %s · %s'}     # как в fx/inscriptions.js и build_pages.py


def e2_page_data(cfg):
    """То же самое — из настроек собранной страницы e2 (что получает движок): точки эффекта hotspots + точки надписей (fx/inscriptions.js)."""
    names = [f['name'] for f in cfg['frames']]
    hs = [[dict(h) for h in (f['effects'].get('hotspots') or {}).get('list', [])] for f in cfg['frames']]
    texts = {h['key']: (cfg.get('facts') or {}).get(h['key']) for fr in hs for h in fr}
    for x in cfg.get('inscriptions') or []:
        key = 'insc:' + x['id']
        hs[names.index(x['frame'])].append({'key': key, 'layer': x['layer'], 'u': x['u'], 'v': x['v']})
        texts[key] = {l: INSC_LBL[l] % (x['text'], x['year']) for l in INSC_LBL}
    pc = cfg.get('postcard')
    if pc is not None:
        pc = {k: v for k, v in pc.items() if v is not None}
    return {'frames': names, 'hotspots': hs, 'texts': texts, 'inscr': {x['id']: x['frame'] for x in cfg.get('inscriptions') or []},
            'postcard': pc, 'postcardFile': cfg.get('postcardFile'), 'sale': cfg.get('sale')}


def _diff(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append('%s.%s — %s' % (path, k, 'только на e2' if k not in a else 'нет на e2'))
            else:
                out += _diff(a[k], b[k], '%s.%s' % (path, k))
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return ['%s — на e1.62 %d, на e2 %d' % (path, len(a), len(b))]
        return [q for i, (x, y) in enumerate(zip(a, b)) for q in _diff(x, y, '%s[%d]' % (path, i))]
    if isinstance(a, float) or isinstance(b, float):
        return [] if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) < 1e-9 else ['%s: e1.62 %r, e2 %r' % (path, a, b)]
    return [] if a == b else ['%s: e1.62 %r, e2 %r' % (path, a, b)]


def gate_g15(bdir, site, page, b1=None, b2=None):
    """Переезд (docs/STANOK.md §2.4 п.6), по файлам: (а) продажи — inscriptions и sale в building.e2.json те же, что в building.json v1
    (туда пишет доставка надписи), id надписи годится для ?n=; (б) данные страницы e2 (точки, их тексты, кадр каждой надписи, открытка,
    продажа) = CONFIG e1.62 из building.json v1 — отличий нет (разрешённых отличий для данных нет: migration-allowed.json — про пиксели)."""
    src = ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)
    p1 = src / 'building.json'
    if b1 is None:
        if not p1.is_file():
            return [], 'нет building.json v1 — сверять не с чем'
        b1 = json.loads(p1.read_text(encoding='utf-8'))
    b2 = b2 if b2 is not None else read_building(bdir)[0]
    probs = []
    for f in SALE_FIELDS:
        if b1.get(f) != b2.get(f):
            probs.append('%s в %s ≠ building.json v1 (продажа доставлена в v1, а в e2 нет): python3 tools/stanok.py migrate %s' % (f, CFG_NAME, bdir))
    for x in b2.get('inscriptions') or []:
        if not re.fullmatch(stanok_schema.INSC_ID, str(x.get('id'))):
            probs.append('надпись %r: id не годится для ссылки ?n=<id>' % x.get('id'))
    cfg = page_config(site, page)[0]
    probs += ['данные страницы: ' + q for q in _diff(e1_page_data(b1), e2_page_data(cfg))]
    n = sum(len(x) for x in e1_page_data(b1)['hotspots'])
    return probs, ' (точек на e1.62 %d, надписей %d, мест продано %d из %d)' % (n, len(b1.get('inscriptions') or []),
        (b1.get('sale') or {}).get('total', 0) - (b1.get('sale') or {}).get('left', 0), (b1.get('sale') or {}).get('total', 0))


def selftest_g15(bdir):
    """Красные случаи G15: продажа доставлена в v1, а в e2 нет; точка сдвинута; у открытки другое название; надпись на другом кадре."""
    res = []
    src = ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)
    b1 = json.loads((src / 'building.json').read_text(encoding='utf-8'))
    b2 = read_building(bdir)[0]
    names = [f['name'] for f in b2['frames']]

    def run(v1, v2):
        site = Path(tempfile.mkdtemp(prefix='stanok-g15-'))
        try:
            page = build(bdir, site, building=v2, quiet=True)
            return gate_g15(bdir, site, page, b1=v1, b2=v2)[0]
        finally:
            shutil.rmtree(site, ignore_errors=True)
    sold = json.loads(json.dumps(b1))
    sold.setdefault('inscriptions', []).append({'id': 'g15-test', 'frame': names[1], 'u': 0.5, 'v': 0.6, 'text': 'TEST', 'year': '2026', 'layer': 'building', 'note': 'место B1'})
    sold['sale'] = dict(sold.get('sale') or {'url': '/buy/', 'total': 8, 'left': 8}, left=(sold.get('sale') or {'left': 8})['left'] - 1)
    res.append(('G15', 'продажа доставлена в building.json v1, а в building.e2.json нет', any('≠ building.json v1' in q for q in run(sold, b2))))
    both = json.loads(json.dumps(b2)); both['inscriptions'] = sold['inscriptions']; both['sale'] = sold['sale']
    res.append(('G15', 'та же продажа в обоих файлах — зелёный (контроль)', not run(sold, both)))
    moved = json.loads(json.dumps(b2))
    hl = next(f['effects']['hotspots']['list'] for f in moved['frames'] if (f['effects'].get('hotspots') or {}).get('list'))
    hl[0]['u'] = round(hl[0]['u'] + 0.05, 4)
    res.append(('G15', 'точка на e2 сдвинута на 5 % кадра', any('данные страницы' in q and '.u' in q for q in run(b1, moved))))
    pc = json.loads(json.dumps(b2)); pc['postcard'] = dict(pc['postcard'], name=dict(pc['postcard']['name'], ru='Другое'))
    res.append(('G15', 'у открытки e2 другое название', any('postcard' in q for q in run(b1, pc))))
    other = json.loads(json.dumps(both)); other['inscriptions'][-1]['frame'] = names[2]
    res.append(('G15', 'надпись на e2 на другом кадре (ссылка ?n= открыла бы не тот кадр)', any('inscr' in q for q in run(sold, other))))
    return res


def bad_configs(good):
    """Испорченные настройки для G8: (название, копия с одним дефектом, кусок ожидаемого сообщения)."""
    def mod(fn):
        b = json.loads(json.dumps(good))
        fn(b)
        return b
    f0 = lambda b: b['frames'][0]
    sky = next(i for i, f in enumerate(good['frames']) if f['effects']['tod'].get('sun'))
    return [
        ('неизвестный ключ эффекта здания', mod(lambda b: b['effects'].setdefault('parallax', {}).update({'shiftXX': 0.01})), 'shiftXX'),
        ('неизвестный ключ эффекта кадра', mod(lambda b: f0(b)['effects'].setdefault('parallax', {}).update({'ampl': 1})), 'ampl'),
        ('неизвестный ключ кадра', mod(lambda b: f0(b).update({'wind': 1.2})), 'wind'),
        ('неизвестный ключ верхнего уровня (старый tuning)', mod(lambda b: b.update({'tuning': {'NO_SWAY': True}})), 'tuning'),
        ('неизвестный эффект', mod(lambda b: b['effects'].update({'fountain': {}})), 'fountain'),
        ('не тот тип', mod(lambda b: b['effects'].setdefault('parallax', {}).update({'shiftX': '0.02'})), 'нужно число'),
        ('число вне диапазона', mod(lambda b: b['effects'].setdefault('parallax', {}).update({'shiftX': 0.5})), 'вне диапазона'),
        ('нет обязательного ключа', mod(lambda b: f0(b)['effects']['tod']['sky'].pop('end')), 'обязательного ключа нет'),
        ('нет файла кадра', mod(lambda b: f0(b).update({'name': 'no_such_frame'})), 'нет файла'),
        ('закатной картинки нет, а настройка говорит «есть»', mod(lambda b: b['frames'][sky]['effects']['tod'].update({'sunsetPicture': True}) if not good['frames'][sky]['effects']['tod'].get('sunsetPicture') else b['frames'][sky].update({'name': 'no_such_frame'})), 'нет файла'),
        ('закатное солнце не в небе', mod(lambda b: b['frames'][sky]['effects']['tod']['sun'].update({'sunset': [0.5, 0.99]})), 'не в небе'),
        ('кадр не 9:16', mod(lambda b: b['look'].update({'frameSize': [1024, 1024]})), '9:16'),
        ('format не 2', mod(lambda b: b.update({'format': 1})), 'format'),
        ('имя кадра повторяется', mod(lambda b: b['frames'].append(json.loads(json.dumps(b['frames'][0])))), 'повторяется'),
        ('неизвестный kind', mod(lambda b: f0(b).update({'kind': 'panorama'})), 'panorama'),
        ('тени облаков в интерьере', mod(lambda b: (f0(b).update({'kind': 'interior'}), f0(b)['effects'].setdefault('parallax', {}).update({'tilt': 0.2}), f0(b)['effects']['tod'].update({'sun': None}), f0(b)['effects']['tod']['sky'].update({'end': 0.01}), f0(b)['effects'].update({'weather': {}, 'wind': {}, 'sky': {'shadow': 0.15}}))), 'неба нет'),
        ('прямоугольник плывущих облаков не от верха кадра', mod(lambda b: f0(b)['effects'].setdefault('sky', {}).update({'drift': {'box': [0, 0.3, 1, 0.5], 'px': 20, 'periodS': 80}})), 'от верха кадра'),
        ('героев с эмоцией меньше двух', mod(lambda b: [a.update({'emotion': False}) for f in b['frames'][1:] for a in (f['effects'].get('actors') or {}).get('list', [])]), 'не меньше двух'),
        ('у изюминки нет варианта в снег', mod(lambda b: next(a for f in b['frames'] for a in (f['effects'].get('actors') or {}).get('list', []) if a.get('emotion'))['media'].pop('snow')), 'снег'),
        ('ролик героя без маски', mod(lambda b: next(a for f in b['frames'] for a in (f['effects'].get('actors') or {}).get('list', []) if a.get('emotion'))['media']['day'][0].pop('mask')), 'маски'),
        ('дождь в интерьере', mod(lambda b: (f0(b).update({'kind': 'interior'}), f0(b)['effects'].setdefault('parallax', {}).update({'tilt': 0.2}), f0(b)['effects']['tod'].update({'sun': None}), f0(b)['effects']['tod']['sky'].update({'end': 0.01}), f0(b)['effects'].update({'weather': {'rain': True}, 'sky': {}, 'wind': {}}))), 'ни дождя'),
        ('ветер в интерьере', mod(lambda b: (f0(b).update({'kind': 'interior'}), f0(b)['effects'].setdefault('parallax', {}).update({'tilt': 0.2}), f0(b)['effects']['tod'].update({'sun': None}), f0(b)['effects']['tod']['sky'].update({'end': 0.01}), f0(b)['effects'].update({'weather': {}, 'sky': {}, 'wind': {'on': True, 'box': [0, 0, 0.2, 0.2]}}))), 'ветра внутри нет'),
        ('крупный план с полным наклоном', mod(lambda b: (f0(b).update({'kind': 'close'}), f0(b)['effects'].setdefault('parallax', {}).update({'tilt': 1}))), 'почти плоские'),
    ] + p5_bad_configs(good, mod)


INSC_T = {'id': 'g8-one', 'u': 0.5, 'v': 0.6, 'text': 'TEST', 'year': '2026', 'layer': 'building', 'spot': 'B1'}


def p5_bad_configs(good, mod):
    """П5 (G8): точки, надписи, продажа, открытка — каждая испорченная копия обязана остановить сборку."""
    f0 = lambda b: b['frames'][0]
    fr = good['frames'][min(1, len(good['frames']) - 1)]['name']
    ins = lambda **k: dict(INSC_T, frame=fr, **k)
    out = [('текста точки нет в facts', mod(lambda b: f0(b)['effects'].setdefault('hotspots', {}).setdefault('list', []).append({'key': 'no_such_fact', 'layer': 'building', 'u': 0.5, 'v': 0.5})), 'нет в facts'),
           ('точка за кадром', mod(lambda b: f0(b)['effects'].setdefault('hotspots', {}).setdefault('list', []).append({'key': 'x', 'layer': 'building', 'u': 1.2, 'v': 0.5})), 'доля кадра')]
    if good.get('sale'):
        left1 = lambda b, n=1: b['sale'].update({'left': b['sale']['total'] - n})
        out += [('id надписи не годится для ?n=', mod(lambda b: (b.update({'inscriptions': [ins(id='Narek 1')]}), left1(b))), '?n='),
                ('надпись на несуществующем кадре', mod(lambda b: (b.update({'inscriptions': [dict(ins(), frame='no_such_frame')]}), left1(b))), 'такого кадра нет'),
                ('продажа: надпись есть, а sale.left не уменьшен', mod(lambda b: b.update({'inscriptions': [ins()]})), 'рассинхрон'),
                ('одно место продано дважды', mod(lambda b: (b.update({'inscriptions': [ins(), ins(id='g8-two')]}), left1(b, 2))), 'продано дважды'),
                ('sale.left больше total', mod(lambda b: b['sale'].update({'left': b['sale']['total'] + 1})), 'left')]
    if good.get('postcard'):
        out.append(('адрес открытки не chka.am', mod(lambda b: b['postcard'].update({'url': 'example.com/x'})), 'chka.am/<здание>'))
    return out


def gate_g8(bdir):
    """Схема падает громко: каждая испорченная копия настроек обязана остановить сборку с русским текстом и ничего не записать."""
    probs = []
    good = read_building(bdir)[0]
    cases = bad_configs(good)
    for name, bad, expect in cases:
        site = Path(tempfile.mkdtemp(prefix='stanok-g8-'))
        try:
            build(bdir, site, building=bad, quiet=True)
            probs.append('«%s»: испорченные настройки СОБРАЛИСЬ' % name)
        except SystemExit as e:
            msg = str(e)
            if not msg.startswith('ОШИБКА building.json: '):
                probs.append('«%s»: сообщение не начинается с «ОШИБКА building.json: » (%s)' % (name, msg[:80]))
            elif expect not in msg:
                probs.append('«%s»: в сообщении нет «%s» (%s)' % (name, expect, msg[:120]))
        if any(site.rglob('*')):
            probs.append('«%s»: сборка остановилась, но на диск что-то записано' % name)
        shutil.rmtree(site, ignore_errors=True)
    # бюджет кадра (docs/STANOK.md §5.1): со схемой, где бюджет заведомо мал, настройки обязаны остановиться и назвать самый дорогой эффект
    S = stanok_schema.load_schema()
    if S.get('budget'):
        S['budget'] = dict(S['budget'], cost=1)
        try:
            stanok_schema.resolve(json.loads(json.dumps(good)), None, S)
            probs.append('бюджет: кадр дороже бюджета, а настройки прошли')
        except SystemExit as e:
            if 'бюджет кадра' not in str(e) or 'Самый дорогой' not in str(e):
                probs.append('бюджет: сообщение не называет бюджет и самый дорогой эффект (%s)' % str(e)[:120])
    # целые настройки собираются, а значение из настроек доходит до страницы (ключ-эхо)
    site = Path(tempfile.mkdtemp(prefix='stanok-g8-'))
    echo = json.loads(json.dumps(good))
    echo['effects'].setdefault('parallax', {})['depthBlurPx'] = 7.25
    try:
        page = build(bdir, site, building=echo, quiet=True)
        if page_config(site, page)[0]['effects']['parallax']['depthBlurPx'] != 7.25:
            probs.append('ключ-эхо: значение из настроек не дошло до страницы')
    except SystemExit as e:
        probs.append('целые настройки не собрались: %s' % str(e)[:160])
    shutil.rmtree(site, ignore_errors=True)
    return probs, len(cases)


def gate_g6a(e2=E2):
    """Время и случайность — только из core/clock.js: поиск запрещённых слов по исходникам e2."""
    probs = []
    for p in sorted((e2 / 'src').rglob('*.js')):
        rel = str(p.relative_to(e2 / 'src'))
        for n, line in enumerate(p.read_text(encoding='utf-8').split('\n'), 1):
            code = line.split('//')[0]
            for w in TIME_WORDS:
                if w in code and (rel, w) not in TIME_ALLOW:
                    probs.append('%s:%d — %s вне core/clock.js (движение мимо часов движка)' % (rel, n, w))
    return probs


# ---------------------------------------------------------------- сторож Chrome-гейтов (16.11: check --selftest висел 40+ мин без вывода)
# Каждый node-скрипт с Chrome идёт через run_node: своя группа процессов, таймаут на запуск и общий бюджет на гейт.
# По таймауту — SIGTERM группе (tools/stanok_guard.mjs закрывает Chrome), через 10 с — SIGKILL; гейт краснеет «ТАЙМАУТ», а не висит.
RUN_TIMEOUT_S = int(os.environ.get('STANOK_RUN_TIMEOUT', '900'))     # один запуск node + Chrome
GATE_TIMEOUT_S = int(os.environ.get('STANOK_GATE_TIMEOUT', '2400'))  # весь гейт (все его запуски, включая самопроверку)
_gate = {'name': None, 'deadline': None}


def gate_clock(name, budget=None):
    """Начать отсчёт бюджета гейта name (check и самопроверка зовут перед каждым гейтом)."""
    import time
    _gate['name'] = name
    _gate['deadline'] = time.monotonic() + (budget or GATE_TIMEOUT_S)


def run_node(args, label=None, cap=None):
    """subprocess.run для node-скриптов с Chrome — с таймаутом. Возвращает CompletedProcess; при таймауте returncode 124 и «ТАЙМАУТ …» в stdout.
    cap — свой потолок одного запуска, с (G16: 180 с — Chrome гейта не висит дольше 3 мин)."""
    import signal
    import time
    left = min(RUN_TIMEOUT_S, cap) if cap else RUN_TIMEOUT_S
    if _gate['deadline'] is not None:
        left = min(left, _gate['deadline'] - time.monotonic())
    tag = label or Path(str(args[1])).stem
    if left <= 0:
        return subprocess.CompletedProcess(args, 124, 'ТАЙМАУТ: бюджет гейта %s (%d с) исчерпан до запуска %s' % (_gate['name'], GATE_TIMEOUT_S, tag), '')
    env = dict(os.environ, STANOK_DEADLINE_S=str(max(5, int(left) - 5)))     # node сам закроет Chrome за 5 с до нашего таймаута
    t0 = time.monotonic()
    print('   · %s %s … (≤ %d с)' % (_gate['name'] or '', tag, left), flush=True)
    p = subprocess.Popen([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, start_new_session=True)
    try:
        out, err = p.communicate(timeout=left)
        print('     готово за %d с (код %d)' % (time.monotonic() - t0, p.returncode), flush=True)
        return subprocess.CompletedProcess(args, p.returncode, out, err)
    except subprocess.TimeoutExpired:
        out, err = '', ''     # 18.12: группа уже вышла (ProcessLookupError на первом killpg) → out не было — UnboundLocalError ронял весь check
        for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
            try:
                os.killpg(p.pid, sig)
            except (ProcessLookupError, PermissionError):
                break
            try:
                out, err = p.communicate(timeout=wait)
                break
            except subprocess.TimeoutExpired:
                out, err = '', ''
        msg = 'ТАЙМАУТ: %s не закончил за %d с — остановлен вместе с Chrome' % (tag, left)
        print('     ' + msg, flush=True)
        return subprocess.CompletedProcess(args, 124, msg + '\n' + (out or ''), err or '')


def stale_chrome():
    """Сироты прошлых прогонов: headless Chrome puppeteer и node-скрипты станка без живого родителя (ppid 1). Они грузят машину —
    замеры времени (G12, G4) врут, серии идут вдвое дольше. Список (pid, команда)."""
    try:
        out = subprocess.run(['ps', '-axo', 'pid=,ppid=,command='], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return []
    res = []
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) == 3 and parts[1] == '1' and ('puppeteer_dev_chrome_profile' in parts[2] or re.search(r'tools/stanok_\w+\.mjs', parts[2])):
            res.append((int(parts[0]), parts[2][:120]))
    return res


def reap():
    """stanok.py reap — погасить сирот прошлых прогонов (только ppid 1: headless Chrome puppeteer и tools/stanok_*.mjs)."""
    import signal
    st = stale_chrome()
    for pid, cmd in st:
        try:
            os.kill(pid, signal.SIGKILL)
            print('погашен %d  %s' % (pid, cmd))
        except (ProcessLookupError, PermissionError) as e:
            print('не погашен %d: %s' % (pid, e))
    print('сирот: %d' % len(st))
    return 0


def px(args, chrome):
    return run_node(['node', str(ROOT / 'tools' / 'stanok_px.mjs')] + [str(a) for a in args] + ['--chrome', chrome], 'px ' + str(args[0]))


G6_STATES = 'day,sunset,night,snow,rain'     # все 5 состояний (docs/STANOK.md §6, G6): осадки e2 — строго от часов движка


def gate_g6b(site, page, chrome, frames='0', work=None, states=None):
    """Два прогона с одинаковыми шагами времени обязаны дать одинаковые пиксели (все состояния e2, движение включено:
    «дыхание» камеры, мерцание огней, осадки) + ключ-эхо в prep."""
    work = Path(work or tempfile.mkdtemp(prefix='stanok-g6-'))
    for n in ('a', 'b'):
        r = px(['shoot', '--engine', 'e2', '--site', site, '--page', page, '--out', work / n, '--frames', frames, '--states', states or G6_STATES, '--tilts', 'C,R', '--move', '1'], chrome)
        if r.returncode != 0:
            return ['прогон %s не прошёл: %s' % (n, (r.stdout + r.stderr).strip()[-300:])]
    r = px(['compare', work / 'a', work / 'b', '--delta', '0', '--share', '0'], chrome)
    probs = [] if r.returncode == 0 else ['два одинаковых прогона дали разные пиксели: ' + r.stdout.strip().split('\n')[-1]]
    info = json.loads((work / 'a' / 'index.json').read_text())
    cfg = page_config(site, page)[0]
    if info.get('prepCfg', {}).get('DEPTH_BLUR_PX') != cfg['effects']['parallax']['depthBlurPx']:
        probs.append('ключ-эхо: effects.parallax.depthBlurPx не дошёл до подготовки картинок (prep.js)')
    if info.get('errors'):
        probs.append('ошибки движка: ' + '; '.join(info['errors'][:3]))
    return probs


LIFE_LOOP = 'life=loop'    # e2.0.32: герои живут по расписанию (ролик → рисунок → пауза). Гейты тона и видимости героя (G7 G10 G16 G17 G19)
                           # меряют его В ИГРЕ — со старой петлёй без пауз; само расписание (паузы, варианты, не синхронно) меряет G21 без ключа.


def life_q(query=None):
    return '&'.join(q for q in (LIFE_LOOP, query) if q)


def g7_run(site, page, chrome, out, frames=None, buttons=None, query=None):
    """Прогон tools/stanok_g7.mjs. Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g7.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('buttons', buttons), ('query', life_q(query))):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G7' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g7.json'
    if not jp.is_file():
        return ['прогон G7 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    rep = json.loads(jp.read_text(encoding='utf-8'))
    try:                                    # листы: PNG → JPG (docs/STANOK.md §6: report/sheet_<кадр>.jpg)
        from PIL import Image
        for F in rep['frames']:
            if F.get('sheet'):
                im = Image.open(out / F['sheet']).convert('RGB')
                im.save(out / F['sheet'].replace('.png', '.jpg'), quality=82)
                os.remove(out / F['sheet'])
    except Exception:                       # нет PIL или нельзя удалить (VM) — остаются PNG
        pass
    return rep['problems']


def gate_g7(site, page, chrome, out, frames=None):
    """Кнопки: настоящий тап по каждой кнопке каждого кадра → виртуальное время → снимок и проверки (tools/stanok_g7.mjs).
    Плюс короткий прогон первого кадра на минимальной ступени (?tier=min): слабый телефон обязан остаться без теней облаков (§5.1)."""
    probs = g7_run(site, page, chrome, out, frames)
    first = (frames or '0').split(',')[0]
    return probs + ['?tier=min: ' + q for q in g7_run(site, page, chrome, Path(out) / 'tier-min', first, 'day', 'tier=min')]


def g1_run(site, page, chrome, out, frames=None, query=None, n=None):
    """Прогон tools/stanok_g1.mjs (ветер). Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g1.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('query', query), ('n', n)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G1' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g1.json'
    if not jp.is_file():
        return ['прогон G1 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


def gate_g1(site, page, chrome, out, frames=None):
    """Ветер (эффект wind): кроны качаются, фон за ними стоит, сдвиг не больше потолка, качание плавное (tools/stanok_g1.mjs)."""
    return g1_run(site, page, chrome, out, frames)


def g10_run(site, page, chrome, out, frames=None, query=None, states=None):
    """Прогон tools/stanok_g10.mjs (живость и изюминки). Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g10.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('query', life_q(query)), ('states', states)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G10' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g10.json'
    if not jp.is_file():
        return ['прогон G10 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


def hero_frames(bdir):
    """Кадры с изюминками (emotion: true) — на них G10 по умолчанию."""
    b = read_building(bdir)[0]
    return [i for i, f in enumerate(b['frames']) if any(a.get('emotion') for a in (f.get('effects', {}).get('actors') or {}).get('list', []))]


def gate_g10(site, page, chrome, out, bdir, frames=None):
    """Живость: кадр меняется ≥ 2 % экрана за 5 с; изюминки живут во всех версиях кадра (день, закат, ночь, дождь, снег), не мельче
    minFigure высоты экрана, тап по герою с hit запускает ролик тапа (tools/stanok_g10.mjs). По умолчанию — кадры с изюминками."""
    return g10_run(site, page, chrome, out, frames or ','.join(map(str, hero_frames(bdir))))


# красные случаи G10: каждая поломка обязана дать свою проблему (кадр — первый с изюминкой)
G10_CASES = [('break=actors-sunset', 'day,sunset', 'пропала', '?break=actors-sunset — герой гаснет на закате (старая ошибка e1: «актёр пропал на «Закате»»)'),
             ('break=actors-wxfreeze', 'day,rain,snow', 'замерла', '?break=actors-wxfreeze — в дождь и снег ролик героя стоит'),
             ('break=actors-nightdrawing', 'day,night', '«Ночь»: изюминка', '?break=actors-nightdrawing — ночью герой = ночной рисунок, замер (e2.0.23, отзыв Нарека 20.11: пара, старик)'),
             ('off=actors,clouds,skymove,breath,wind,lights', 'day', 'мёртвый кадр', '?off=actors,… — кадр без героев и неба (мёртвый кадр)')]


def selftest_g10(bdir, site, page, chrome):
    if not chrome:
        return [('G10', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    hf = hero_frames(bdir)
    if not hf:
        return [('G10', 'у здания нет изюминок — самопроверка ПРОПУЩЕНА', None)]
    res = []
    for query, states, expect, title in G10_CASES:
        probs = g10_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g10-self-'), str(hf[0]), query, states)
        res.append(('G10', title, any(expect in p for p in probs)))
    return res


G16_RUN_CAP_S = int(os.environ.get('STANOK_G16_CAP', '180'))   # один запуск Chrome гейта G16 — не дольше 3 мин (иначе КРАСНЫЙ «ТАЙМАУТ»)


def g16_run(site, page, chrome, out, frames=None, query=None, tods=None, wx=None, bdir=None, engine=None):
    """Прогон tools/stanok_g16.mjs (ни один слой не пропадает ни в одном сочетании время × погода). Возвращает список проблем.
    Каждый кадр — свой запуск Chrome с потолком G16_RUN_CAP_S (весь дом одним запуском в 3 мин не влезает); frames не задан — кадры с героями."""
    out = Path(out)
    fl = [x for x in str(frames).split(',') if x != ''] if frames else ([str(i) for i in actor_frames(bdir)] if bdir else [None])
    probs = []
    for fr in fl:
        o = out / ('f%s' % fr) if fr is not None and len(fl) > 1 else out
        args = ['node', str(ROOT / 'tools' / 'stanok_g16.mjs'), '--site', str(site), '--page', page, '--out', str(o), '--chrome', chrome]
        for k, v in (('frames', fr), ('query', life_q(query)), ('tods', tods), ('wx', wx), ('engine', engine)):
            if v:
                args += ['--' + k, str(v)]
        r = run_node(args, 'G16' + (' WebKit' if engine == 'webkit' else '') + (' кадр ' + str(int(fr) + 1) if fr is not None else '') + (' ?' + query if query else ''), cap=G16_RUN_CAP_S)
        if r.returncode == 124:
            probs.append(r.stdout.strip().split('\n')[0])
            continue
        jp = o / 'g16.json'
        if not jp.is_file():
            probs.append('прогон G16 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:])
            continue
        probs += json.loads(jp.read_text(encoding='utf-8'))['problems']
    return probs


def actor_frames(bdir, wx_only=False):
    """Кадры с героями (effects.actors.list); wx_only — только те, у кого есть свой вариант на дождь или снег."""
    b = read_building(bdir)[0]
    return [i for i, f in enumerate(b['frames']) if any((not wx_only) or ('rain' in a.get('media', {}) or 'snow' in a.get('media', {}))
                                                         for a in (f.get('effects', {}).get('actors') or {}).get('list', []))]


# красные случаи G16 (баг 16.11: будка Погоса пропадала на «Закате» и «Ночью» в снег и дождь — герой не писался в рисунок версии)
G16_CASES = [('break=actors-version', 'day,sunset,night', 'snow,rain', 'пропал', '?break=actors-version — герой не пишется в закатный и ночной рисунок (будка e1.62)'),
             ('break=actors-sunset', 'day,sunset', 'none', 'пропал', '?break=actors-sunset — герои гаснут на закате')]


def selftest_g16(bdir, site, page, chrome):
    if not chrome:
        return [('G16', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    wf, af = actor_frames(bdir, True), actor_frames(bdir)
    if not af:
        return [('G16', 'у здания нет героев — самопроверка ПРОПУЩЕНА', None)]
    res = []
    for query, tods, wx, expect, title in G16_CASES:
        fr = (wf or af)[0] if 'version' in query else af[0]
        probs = g16_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g16-self-'), str(fr), query, tods, wx if wf or wx == 'none' else 'none')
        res.append(('G16', title, any(expect in p for p in probs)))
    return res


G17_RUN_CAP_S = int(os.environ.get('STANOK_G17_CAP', '300'))   # один запуск Chrome гейта G17 (один кадр, все времена суток) — не дольше 5 мин


def show_video_frames(bdir):
    """Кадры с шоу-роликом (effects.show.type == video)."""
    b = read_building(bdir)[0]
    return [i for i, f in enumerate(b['frames']) if ((f.get('effects', {}).get('show') or {}).get('type') == 'video')]


def g17_run(site, page, chrome, out, frames=None, query=None, tods=None, parts=None, bdir=None, engine=None):
    """Прогон tools/stanok_g17.mjs (герои и шоу «Ожить» в закат/ночь непрозрачны, как днём, и без тени, которой нет днём). Возвращает список проблем.
    Кадр — свой запуск Chrome с потолком G17_RUN_CAP_S; frames не задан — кадры с героями или шоу-роликом."""
    out = Path(out)
    if frames:
        fl = [x for x in str(frames).split(',') if x != '']
    elif bdir:
        fl = [str(i) for i in sorted(set(actor_frames(bdir)) | set(show_video_frames(bdir)))]
    else:
        fl = [None]
    probs = []
    for fr in fl:
        o = out / ('f%s' % fr) if fr is not None and len(fl) > 1 else out
        args = ['node', str(ROOT / 'tools' / 'stanok_g17.mjs'), '--site', str(site), '--page', page, '--out', str(o), '--chrome', chrome]
        for k, v in (('frames', fr), ('query', life_q(query)), ('tods', tods), ('parts', parts), ('engine', engine)):
            if v:
                args += ['--' + k, str(v)]
        r = run_node(args, 'G17' + (' WebKit' if engine == 'webkit' else '') + (' кадр ' + str(int(fr) + 1) if fr is not None else '') + (' ?' + query if query else ''), cap=G17_RUN_CAP_S)
        if r.returncode == 124:
            probs.append(r.stdout.strip().split('\n')[0])
            continue
        jp = o / 'g17.json'
        if not jp.is_file():
            probs.append('прогон G17 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:])
            continue
        probs += json.loads(jp.read_text(encoding='utf-8'))['problems']
    return probs


# красные случаи G17 (отзыв Нарека 19.11 на e2.0.20: «ночью жмёшь „Ожить“ — собака снова прозрачная и с тенью, объекты будто прозрачные»):
# шоу и герой пишутся в закатный и ночной рисунок только «отличием» от дня — всё, что в ролике пришло или сдвинулось, просвечивает
G17_CASES = [('break=show-nightdiff', 'day,sunset,night', 'show', 'прозрачный', '?break=show-nightdiff — шоу «Ожить» в закат/ночь «отличием» (e2.0.20)'),
             ('break=show-nightsun', 'day,night', 'show', 'дневная тень ролика ночью', '?break=show-nightsun — шоу ночью с дневной светотенью ролика (e2.0.23, отзыв Нарека 20.11)'),
             ('break=actors-nightclip', 'day,sunset,night', 'actors', 'прозрачный', '?break=actors-nightclip — герой в закат/ночь «отличием» (e2.0.19)')]


def selftest_g17(bdir, site, page, chrome):
    if not chrome:
        return [('G17', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    sf, af = show_video_frames(bdir), actor_frames(bdir)
    res = []
    for query, tods, parts, expect, title in G17_CASES:
        fl = sf if parts == 'show' else af
        if not fl:
            res.append(('G17', title + ' — у здания нет таких слоёв, ПРОПУЩЕНО', None))
            continue
        probs = g17_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g17-self-'), str(fl[1] if len(fl) > 1 else fl[0]), query, tods, parts)
        res.append(('G17', title, any(expect in p for p in probs)))
    return res


def g18_run(site, page, chrome, out, frames=None, query=None):
    """Прогон tools/stanok_g18.mjs (полдень: «День» не ярче и не мыльнее рисунка). Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g18.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('query', query)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G18' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g18.json'
    if not jp.is_file():
        return ['прогон G18 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


# красный случай G18 (отзыв Нарека 20.11 на e2.0.23: «полдень слишком ярко и размазано, глаз режет»)
G18_CASES = [('break=noon-flat', 'пересвет|мыло', '?break=noon-flat — полдень без теней от зенита и туши, ×1,05'),
             ('break=noon-ink,noon-shade', 'мыло', '?break=noon-ink,noon-shade — полдень e2.0.98 без туши штриха (e2.0.100) после глубины тона e2.0.92'),
             ('break=tone-curve,noon-shade', 'мыло', '?break=tone-curve,noon-shade — глубина тона кривой l − k·4l(1−l)² (e2.0.92–0.102): закат чётче полудня'),
             ('break=noon-shade', 'мыло', '?break=noon-shade — тушь полудня ×0,9 при закатной ×0,68 (e2.0.56–0.103): закат чётче полудня (B31)')]


def selftest_g18(bdir, site, page, chrome):
    if not chrome:
        return [('G18', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    res = []
    for query, expect, title in G18_CASES:
        probs = g18_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g18-self-'), None, query)
        res.append(('G18', title, any(re.search(expect, p) for p in probs)))
    return res


def g25_run(site, page, chrome, out, query=None, engine=None):
    """Прогон tools/stanok_g25.mjs (e2.0.105, «первая секунда»: касание стрелки на 1-й секунде не теряется, герой движется к 3-й секунде;
    Chrome — сеть Fast 4G и процессор ×4, WebKit — движок Safari без замедления). Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g25.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('query', query), ('engine', engine)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G25' + (' WebKit' if engine == 'webkit' else '') + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g25.json'
    if not jp.is_file():
        return ['прогон G25 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


# красные случаи G25: касание до готовности кадра пропадает (как до e2.0.105), герои стоят первые 4 с, при «Уменьшить движение» героев нет
G25_CASES = [('break=tap-drop', 'потеряно', '?break=tap-drop — касание до готовности кадра пропадает (как до e2.0.105)'),
             ('break=actors-late', 'герой не двигается', '?break=actors-late — герои стоят первые 4 с'),
             ('break=rm-still', 'reduced motion:', '?break=rm-still — при «Уменьшить движение» герои выключены (как до e2.0.106)')]


def g25_selftest(site, page, chrome):
    if not chrome:
        return [('G25', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    res = []
    for query, expect, title in G25_CASES:
        probs = g25_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g25-self-'), query)
        res.append(('G25', title, any(expect in p for p in probs)))
    return res


def g19_run(site, page, chrome, out, query=None, parts=None, engine=None):
    """Прогон tools/stanok_g19.mjs (третья волна по iPhone, 21.11: экран ПК, ступень качества, тон героя ночью, шоу ночью — цена и тень).
    Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g19.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('query', life_q(query)), ('parts', parts), ('engine', engine)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G19' + (' WebKit' if engine == 'webkit' else '') + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g19.json'
    if not jp.is_file():
        return ['прогон G19 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


# красные случаи G19 (отзыв Нарека 21.11 на e2.0.25): каждая поломка — своя часть гейта, своя проблема
G19_CASES = [('break=fit-cover', 'fit', 'огромный', '?break=fit-cover — на ПК «cover» по ширине (e2.0.25: «бета на Маке огромная»)'),
             ('break=perf-mean', 'tier', 'ступень качества упала', '?break=perf-mean — fps окна средним, ступень падает от подвисаний (e2.0.25: «полдень размыто и ярко»)'),
             ('break=actors-ratio', 'tone', 'мёртвого', '?break=actors-ratio — герой ночью × размытое отношение (e2.0.25: «пара как мёртвые»)'),
             ('break=show-slow', 'show', 'падает FPS', '?break=show-slow — сборка шоу ночью как в e2.0.25 (×13 дня)'),
             ('break=show-ghost', 'show', 'тень здания', '?break=show-ghost — земля под снесённым ночью одним тоном (e2.0.25: «тень здания»)'),
             ('break=fail-silent', 'fail', 'не появилась', '?break=fail-silent — страница не загрузилась молча, пустой экран (до e2.0.28; отчёт 1d: «404 молча ведёт на главную»)')]


def g21_run(site, page, chrome, out, frames=None, query=None, secs=None):
    """Прогон tools/stanok_g21.mjs (живой слой: паузы, варианты, не синхронно, первый кадр = рисунок). БЕЗ ?life=loop — меряется
    настоящее расписание героев. Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g21.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('query', query), ('secs', secs)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G21' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g21.json'
    if not jp.is_file():
        return ['прогон G21 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


def gate_g21(bdir, site, page, chrome, out, frames=None):
    """G21 «живой слой» (docs/STANOK.md §4.6.1): (а) файлы — движение каждого ролика героя целиком внутри окна и маски (фотограф 28.11:
    тело за краем окна, там стоит рисунок — двойник); (б) браузер — расписание: ролик → рисунок → пауза → другой вариант, не синхронно."""
    names = [f['name'] for i, f in enumerate(read_building(bdir)[0]['frames']) if str(i) in frames.split(',')] if frames else None
    probs, rows = stanok_actor.gate_window(bdir, names)
    note = ' (роликов героев по окну и маске: %d' % len(rows)
    if chrome:
        probs += g21_run(site, page, chrome, Path(out), frames)
        note += '; расписание в браузере: %s)' % out
    else:
        note += '; расписание ПРОПУЩЕНО: нет Chrome)'
    return probs, note


def selftest_g21(bdir, site, page, chrome):
    res = stanok_actor.selftest_window(bdir)
    if not chrome:
        return res + [('G21', 'расписание в браузере ПРОПУЩЕНО: нет Chrome', None)]
    fr = [i for i, f in enumerate(read_building(bdir)[0]['frames']) if (f.get('effects', {}).get('actors') or {}).get('list')]
    if not fr:
        return res + [('G21', 'у здания нет героев — самопроверка расписания ПРОПУЩЕНА', None)]
    probs = g21_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g21-self-'), str(fr[0]), 'break=life-loop', 45)
    res.append(('G21', 'петля без пауз (?break=life-loop, e2.0.31)', any('пауз нет' in p for p in probs)))
    multi = [i for i, f in enumerate(read_building(bdir)[0]['frames']) for a in (f.get('effects', {}).get('actors') or {}).get('list', [])
             if any(isinstance(m, list) and len(m) >= 2 for k, m in a.get('media', {}).items() if k == 'day')]
    if multi:
        probs = g21_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g21-self-'), str(multi[0]), 'break=life-repeat')
        res.append(('G21', 'тот же вариант подряд (?break=life-repeat)', any('дважды подряд' in p for p in probs)))
    else:
        res.append(('G21', 'у здания нет героя с двумя дневными вариантами — случай «повтор» ПРОПУЩЕН', None))
    # e2.0.93: при входе в кадр герой уже в движении (ролик с середины) — до e2.0.93 стоял рисунком FIRST_S (отзыв 09.12 «пара сначала стоит»)
    probs = g21_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g21-self-'), str(fr[0]), 'break=life-enter', 12)
    res.append(('G21', 'при входе в кадр герой стоит рисунком (?break=life-enter, e2.0.93)', any('при входе в кадр' in p for p in probs)))
    two = [i for i, f in enumerate(read_building(bdir)[0]['frames'])
           if len([a for a in (f.get('effects', {}).get('actors') or {}).get('list') or [] if not a.get('loop') and a.get('media', {}).get('day')]) >= 2]
    if two:    # e2.0.36: у всех героев кадра одна задержка первого выхода → «одновременно»; e2.0.93 — один конец первого ролика
        probs = g21_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g21-self-'), str(two[0]), 'break=life-sync', 20)
        res.append(('G21', 'герои кадра замирают одновременно (?break=life-sync, e2.0.36/0.93)', any('одновременно' in p for p in probs)))
    else:
        res.append(('G21', 'у здания нет кадра с двумя героями — случай «синхронно» ПРОПУЩЕН', None))
    # e2.0.92: смена погоды посреди ролика смешивала два ролика героя в одном окне (отзыв 09.12 «в дождь видео лезут друг на друга»)
    wx = [i for i, f in enumerate(read_building(bdir)[0]['frames']) for a in (f.get('effects', {}).get('actors') or {}).get('list', [])
          if isinstance(a.get('media', {}).get('rain'), list) and [v['name'] for v in a['media']['rain']] != [v['name'] for v in a['media'].get('day', [])]]
    if wx:
        probs = g21_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g21-self-'), str(wx[0]), 'break=actors-overlap', 20)
        res.append(('G21', 'два ролика в одном окне (?break=actors-overlap, e2.0.92)', any('двумя роликами' in p or 'накладываются' in p for p in probs)))
    else:
        res.append(('G21', 'у здания нет героя со своим роликом дождя — случай «накладываются» ПРОПУЩЕН', None))
    return res


def tilt_run(site, page, chrome, out, frames=None, query=None, states=None, png=False, steps=None):
    """Прогон tools/stanok_tilt.mjs (G23: герой едет с местом при наклоне, e2.0.92). Список проблем."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_tilt.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('query', query), ('states', states), ('steps', steps), ('png', '1' if png else None)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G23' + (' ?' + query if query else ''))
    if r.returncode == 124:     # 17.12: первая строка stdout — прогресс кадра («a-old 0.13»), выглядела как замер; в итог — строка таймаута
        lines = [l for l in (r.stdout + '\n' + r.stderr).strip().split('\n') if l.strip()]
        return [next((l for l in lines if 'ТАЙМАУТ' in l), 'ТАЙМАУТ: G23 не закончил — Chrome закрыт') + ' (успел: ' + '; '.join(l for l in lines if ' (depthFix ' in l) + ')']
    jp = out / 'tilt.json'
    if not jp.is_file():
        return ['прогон G23 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


def gate_g23(bdir, site, page, chrome, out, frames=None):
    """G23 «герой едет с местом» (отзыв Нарека 09.12, e2.0.92): наклон ±max (с силой наклона кадра), сдвиг точек героя относительно
    рисунка места ≤ 1 px CSS (tools/stanok_tilt.mjs)."""
    if not chrome:
        return [], ' (ПРОПУЩЕНО: нет Chrome)'
    # 5 шагов на диагональ: −1, −0,5, 0, 0,5, 1 по обеим диагоналям — крайние ±max всегда в замере (съезд растёт с наклоном линейно);
    # 16 шагов на кадр с героем — ~4 мин в программном рендере, 4 кадра × 2 состояния не влезали в 900 с (10.12)
    # 17.12: день и дождь — отдельными запусками (у каждого свой потолок 900 с, бюджет гейта общий): у Погоса 4 кадра × 2 состояния
    # одним запуском не влезали даже после ускорения перебора (6 из 8 за 895 с)
    probs = []
    for st in ('day', 'rain'):
        probs += tilt_run(site, page, chrome, Path(out) / st, frames, states=st, steps='5')
    return probs, ' (наклон ±max, день и дождь: %s/{day,rain}/tilt.json)' % out


def cmd_tilt(bdir, opt):
    """Ролик наклона ±max по кадрам с героями (отзыв 09.12): числа G23 + mp4 на кадр/состояние в --out; кадры PNG убираются после mp4."""
    chrome = chrome_path(opt.get('chrome'))
    if not chrome:
        raise SystemExit('tilt: нужен Chrome')
    out = Path(opt.get('out') or (ROOT / 'report' / 'tilt' / bdir.rstrip('/').split('/')[-1]))
    out.mkdir(parents=True, exist_ok=True)
    site = Path(tempfile.mkdtemp(prefix='stanok-tilt-site-'))
    b = read_building(bdir)[0]
    build(bdir, site, quiet=True)
    page = 'beta/e2/%s' % b['id']
    fr = opt.get('frames') or ','.join(str(i) for i, f in enumerate(b['frames']) if (f.get('effects', {}).get('actors') or {}).get('list'))
    probs = tilt_run(site, page, chrome, out, fr, opt.get('query'), opt.get('states', 'day'), png=True, steps=opt.get('steps', '24'))
    ff = os.environ.get('CHKA_FFMPEG')
    png = out / 'png'
    made = []
    if ff and png.is_dir():
        for key in sorted({p.name.rsplit('_', 1)[0] for p in png.glob('*.png')}):
            mp4 = out / (key + '.mp4')
            r = subprocess.run([ff, '-v', 'error', '-y', '-framerate', '12', '-i', str(png / (key + '_%03d.png')), '-vf', 'scale=780:-2',
                                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', str(mp4)], capture_output=True, text=True)
            if r.returncode == 0:
                made.append(mp4.name)
                for p in png.glob(key + '_*.png'):
                    p.unlink()
            else:
                probs.append('ролик %s не собрался: %s' % (key, r.stderr.strip()[-200:]))
    shutil.rmtree(site, ignore_errors=True)
    print('ролики: %s' % ', '.join(made))
    print('\n'.join(probs) if probs else 'G23: проблем нет')
    return 1 if probs else 0


def selftest_g23(bdir, site, page, chrome):
    if not chrome:
        return [('G23', 'наклон в браузере ПРОПУЩЕН: нет Chrome', None)]
    fr = [i for i, f in enumerate(read_building(bdir)[0]['frames']) if (f.get('effects', {}).get('actors') or {}).get('list')]
    if not fr:
        return [('G23', 'у здания нет героев — самопроверка наклона ПРОПУЩЕНА', None)]
    probs = tilt_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g23-self-'), ','.join(map(str, fr)), 'break=actors-depth', steps=4)
    return [('G23', 'кусок героя едет по глубине здания (?break=actors-depth, до e2.0.92)', any('съезжает' in p for p in probs))]


G19_TONE_REF = ROOT / 'tests' / 'pogos-petros'    # здание-эталон формулы тона героя ночью (старик a-old: широкая маска, ролик стоит на месте)


def resolved_cfg(bdir):
    b, _, bpath = read_building(bdir)
    return stanok_schema.resolve(b, bpath.parent / (b.get('framesDir', 'frames/') if isinstance(b, dict) else 'frames/'))[0]


def g22_run(site, page, chrome, out, frames=None, query=None, secs=None, states=None):
    """Прогон tools/stanok_g22.mjs: герой не стоит рисунком дольше паузы своего состояния (день, ночь). Список проблем."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g22.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('frames', frames), ('query', query), ('secs', secs), ('states', states)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G22' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g22.json'
    if not jp.is_file():
        return ['прогон G22 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


def gate_g22(bdir, site, page, chrome, out, frames=None):
    """G22 «живая логика сцены» (docs/STANOK.md §4.6.2): (а) по файлам — tests/<slug>/life.json против героев, погоды и ветра кадра;
    (б) браузер — герой не стоит мёртвым рисунком дольше паузы расписания днём и ночью."""
    probs, rows = stanok_life.gate(bdir, resolved_cfg(bdir))
    note = ' (таблица life.json: героев %d' % len(rows)
    if chrome:
        probs += g22_run(site, page, chrome, Path(out), frames)
        note += '; «стоит рисунком» день/ночь: %s)' % out
    else:
        note += '; «стоит рисунком» ПРОПУЩЕНО: нет Chrome)'
    return probs, note


G24_STATES = ('day', 'sunset', 'night', 'rain', 'snow')
G24_MIN = 3             # живых элементов на кадре в каждом состоянии (отзыв Нарека 09.12 «ничего не должно выглядеть как статичная картинка»)
G24_SKY = 0.15          # небо «в кадре», если полоса неба рисунка (tod.sky.end) не уже этой доли высоты — тогда одно из живых обязано быть в небе


def g24_count(cfg):
    """G24 «ничего не статично» (e2.0.93, docs/STANOK.md §4.6.3): по каждому кадру и состоянию — что на нём живёт.
    Считается только то, что движок реально двигает: герой/предмет с роликом в этом состоянии (картинка-поза не в счёт), ветер по зонам,
    тени облаков по земле, облака рисунка плывут (sky.drift), осадки (дождь, снег — и в небе), огни ночью. Небо: облака плывут, осадки
    или ролик, чьё окно лежит в полосе неба (стая Veo). Возврат: {кадр: {состояние: {'live': [...], 'sky': bool, 'needSky': bool}}}."""
    out = {}
    for f in cfg['frames']:
        e, inner = f.get('effects', {}), f.get('kind') == 'interior'
        sky_end = ((e.get('tod') or {}).get('sky') or {}).get('end') or 0
        need_sky = not inner and sky_end >= G24_SKY
        wx = e.get('weather') or {}
        wind = (e.get('wind') or {}).get('on') and (e.get('wind') or {}).get('zones')
        sk = e.get('sky') or {}
        rows = {}
        for st in G24_STATES:
            live, sky = [], False
            for a in (e.get('actors') or {}).get('list') or []:
                m = a.get('media') or {}
                p = m.get(st)
                if st == 'sunset' and p is None:
                    p = m.get('day')
                if st == 'night' and (p is None or p == 'drawing'):
                    p = m.get('day')        # ночью без своего — дневной ролик в ночном тоне (e2.0.25)
                if st in ('rain', 'snow') and p is None:
                    p = m.get('day')        # погоды у героя нет — живёт как днём (fx/actors.js poolOf)
                if isinstance(p, list) and any(v.get('video') for v in p):
                    live.append('ролик «%s»' % a['id'])
                    r = a.get('rect') or [0, 1, 0, 1]
                    if need_sky and r[3] <= sky_end + 0.02:
                        sky = True
            if wind and not inner:
                live.append('ветер (%d зон)' % len(wind))
            if not inner and (sk.get('shadow') or 0) > 0:
                live.append('тени облаков')
            if not inner and sk.get('drift'):
                live.append('облака плывут')
                sky = True
            if st in ('rain', 'snow') and wx.get(st) and not inner:
                live.append('дождь' if st == 'rain' else 'снег')
                sky = True
            if st == 'night' and (e.get('lights') or {}).get('on'):
                live.append('огни ночью')
            rows[st] = {'live': live, 'sky': sky, 'needSky': need_sky}
        out[f['name']] = rows
    return out


def gate_g24(bdir, out=None, cfg=None):
    """G24: на кадре в любом состоянии ≥ G24_MIN живых элементов, одно из них — в небе, если небо в кадре. Красное — пустое небо или
    статичный кадр. Таблица — OUT/g24.md."""
    cnt = g24_count(cfg or resolved_cfg(bdir))
    probs, lines = [], ['| кадр | состояние | живых | небо | что живёт |', '|---|---|---|---|---|']
    for fn, rows in cnt.items():
        for st, r in rows.items():
            n = len(r['live'])
            lines.append('| %s | %s | %d | %s | %s |' % (fn, st, n, ('да' if r['sky'] else 'ПУСТОЕ') if r['needSky'] else '—', ', '.join(r['live']) or '—'))
            if n < G24_MIN:
                probs.append('%s, %s: живых элементов %d (нужно ≥ %d) — кадр выглядит статичной картинкой: %s' % (fn, st, n, G24_MIN, ', '.join(r['live']) or 'ничего'))
            if r['needSky'] and not r['sky']:
                probs.append('%s, %s: небо в кадре пустое — нет ни плывущих облаков, ни стаи, ни осадков' % (fn, st))
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / 'g24.md').write_text('# G24 «ничего не статично» — %s\n\n' % Path(bdir).name + '\n'.join(lines) + '\n', encoding='utf-8')
    return probs, ' (кадров %d × %d состояний; таблица: %s)' % (len(cnt), len(G24_STATES), (Path(out) / 'g24.md') if out else '—')


def selftest_g24(bdir):
    import copy
    cfg, res = resolved_cfg(bdir), []
    sky = [i for i, f in enumerate(cfg['frames']) if f.get('kind') != 'interior' and (((f['effects'].get('tod') or {}).get('sky') or {}).get('end') or 0) >= G24_SKY]
    if sky:
        c = copy.deepcopy(cfg)
        f = c['frames'][sky[0]]
        f['effects'].setdefault('sky', {})['drift'] = False
        f['effects'].setdefault('actors', {})['list'] = []
        probs, _ = gate_g24(bdir, cfg=c)
        res.append(('G24', 'небо кадра пустое (облака не плывут, стаи нет) — красное', any(f['name'] in p and 'небо' in p and 'пустое' in p and ', day:' in p for p in probs)))
    else:
        res.append(('G24', 'у здания нет кадра с небом — случай «пустое небо» ПРОПУЩЕН', None))
    c = copy.deepcopy(cfg)
    f = c['frames'][0]
    f['effects']['actors'] = {'list': []}
    f['effects']['wind'] = {'on': False, 'zones': []}
    f['effects']['sky'] = {'shadow': 0, 'drift': False}
    probs, _ = gate_g24(bdir, cfg=c)
    res.append(('G24', 'кадр без героев, ветра и неба — статичная картинка, красное', any(f['name'] + ', day: живых элементов 0' in p for p in probs)))
    c = copy.deepcopy(cfg)
    for f in c['frames']:
        for a in (f['effects'].get('actors') or {}).get('list') or []:
            for k, v in list((a.get('media') or {}).items()):
                if isinstance(v, list):
                    a['media'][k] = [dict(q, video=None) for q in v]
    probs, _ = gate_g24(bdir, cfg=c)
    base, _ = gate_g24(bdir)
    res.append(('G24', 'герой картинкой без ролика не считается живым (живых меньше, чем с роликами)', len(probs) > len(base) or any('живых элементов' in p for p in probs)))
    return res


def selftest_g22(bdir, site, page, chrome):
    res = stanok_life.selftest(bdir, resolved_cfg(bdir))
    if not chrome:
        return res + [('G22', '«стоит рисунком» в браузере ПРОПУЩЕНО: нет Chrome', None)]
    fr = [i for i, f in enumerate(read_building(bdir)[0]['frames']) if (f.get('effects', {}).get('actors') or {}).get('list')]
    if not fr:
        return res + [('G22', 'у здания нет героев — самопроверка «стоит рисунком» ПРОПУЩЕНА', None)]
    # ночью герой замер (до e2.0.25: «drawing» — ночной рисунок, неподвижен) — отзыв Нарека 20.11 и 02.12
    probs = g22_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g22-self-'), str(fr[-1]), 'break=actors-nightdrawing', 40, 'night')
    res.append(('G22', 'ночью герой стоит рисунком (?break=actors-nightdrawing)', any('стоит рисунком' in p for p in probs)))
    return res


def selftest_g19(bdir, site, page, chrome):
    """Красные случаи G19 на своём здании. Случай «тон» (?break=actors-ratio) ломает формулу ДВИЖКА (общую для всех зданий), а мерится на
    первом герое здания с дневным роликом ночью: у Никольского это собака a-dog с маской «только движение» (21 % окна) — там формула почти
    не работает, поломка даёт 1,3 против нормы 2,14 (02.12, report/pogos-regress). Тогда случай проверяется ещё и на эталоне G19_TONE_REF
    (Погос, тот же движок): покраснел там — формула и гейт ловят поломку; строка отчёта называет оба здания. Порог и замер — те же."""
    if not chrome:
        return [('G19', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    res, ref = [], None
    for query, parts, expect, title in G19_CASES:
        probs = g19_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g19-self-'), query, parts)
        ok = any(expect in p for p in probs)
        if not ok and parts == 'tone' and Path(bdir).resolve() != G19_TONE_REF.resolve():
            if ref is None:
                rs = Path(tempfile.mkdtemp(prefix='stanok-g19-ref-'))
                ref = (rs, build(G19_TONE_REF, rs, quiet=True))
            ok = any(expect in p for p in g19_run(ref[0], ref[1], chrome, tempfile.mkdtemp(prefix='stanok-g19-self-'), query, parts))
            title += ' — на %s не краснеет (герой гейта не чувствует формулу), проверено на эталоне %s' % (Path(bdir).name, G19_TONE_REF.name)
        res.append(('G19', title, ok))
    return res


def g12_run(site, page, chrome, out, query=None, cpu=4):
    """Прогон tools/stanok_g12.mjs (панель и плашка, П6; время настоящее, процессор ×cpu). Возвращает список проблем (пустой — зелёный)."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g12.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome, '--cpu', str(cpu)]
    if query:
        args += ['--query', query]
    r = run_node(args, 'G12' + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g12.json'
    if not jp.is_file():
        return ['прогон G12 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


# красные случаи G12: каждая поломка обязана дать свою проблему
G12_CASES = [('break=panel-slow', 'мс (> 300', '?break=panel-slow — панель открывается 1,2 с (e1.62: строки с задержкой до 2 с)'),
             ('break=plate-cover', 'лежит на изюминке', '?break=plate-cover — плашка поверх старика (как 09.11)'),
             ('break=plate-old', 'ещё видна', '?break=plate-old — плашка e2.0.23 держится 3 с (отзыв Нарека 20.11: уходить раньше)'),
             ('break=plate-old', 'пришла снова', '?break=plate-old — плашка e2.0.23 на каждой смене кадра (отзыв 20.11: один раз за заход)')]


def selftest_g12(bdir, site, page, chrome):
    if not chrome:
        return [('G12', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    res = []
    for query, expect, title in G12_CASES:
        probs = g12_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g12-self-'), query)
        res.append(('G12', title, any(expect in p for p in probs)))
    return res


# красные случаи ветра (на кадре с деревьями): каждая поломка обязана дать свою проблему
G1_CASES = [('break=wind-smear', 'вне кроны', '?break=wind-smear — фон тянется за кроной (сдвигается картинка, а не крона)'),
            ('break=wind-far', 'вне кроны', '?break=wind-far — крона уходит дальше потолка maxPx'),
            ('break=wind-dead', 'не качается', '?break=wind-dead — ветра нет совсем')]


def selftest_g1(bdir, site, page, chrome):
    if not chrome:
        return [('G1', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None)]
    res = []
    b = read_building(bdir)[0]
    idx = [i for i, f in enumerate(b['frames']) if (f.get('effects', {}).get('wind') or {}).get('on')]
    if not idx:
        return [('G1', 'у здания нет кадров с ветром — самопроверка ПРОПУЩЕНА', None)]
    frames = str(idx[0] if len(idx) == 1 else idx[1])      # кадр с густой кроной (у Погоса — b: кипарисы)
    for query, expect, title in G1_CASES:
        probs = g1_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g1-self-'), frames, query, 24)
        res.append(('G1', title, any(expect in p for p in probs)))
    return res


# ---------------------------------------------------------------- вставки (docs/STANOK.md §3) и гейт G3
def frame_index(bdir):
    return {f['name']: i for i, f in enumerate(read_building(bdir)[0]['frames'])}


def g3_render(bdir, chrome, out=None, work=None, states=None, clean=None):
    """G3 по рендеру: страница со вставками против страницы без них (чистые файлы) — на каждой из 5 кнопок вставка обязана быть видна.
    Снимки сцены — tools/stanok_px.mjs; лист «со вставкой / без» — <out>/g3_<кадр>.jpg. clean — готовая папка снимков «без вставок»
    (самопроверка снимает её один раз). Возвращает (проблемы, таблица)."""
    si = stanok_insert
    work = si.work_dir(bdir, work)
    j = si.load_journal(work)
    names = sorted({e['frame'] for e in j['inserts']})
    if not names:
        return [], []
    states = tuple(states or si.G3_STATES)
    b = read_building(bdir)[0]
    idx = {f['name']: i for i, f in enumerate(b['frames']) if f['name'] in names}
    out = Path(out or tempfile.mkdtemp(prefix='stanok-g3-'))
    jobs = [(bdir, out / 'with')] + ([] if clean else [(str(si.clean_copy(bdir, work)), out / 'clean')])
    for src, dest in jobs:
        site = Path(tempfile.mkdtemp(prefix='stanok-g3-site-'))
        page = build(src, site, quiet=True)
        r = px(['shoot', '--engine', 'e2', '--site', site, '--page', page, '--out', dest, '--frames', ','.join(str(i) for i in sorted(idx.values())),
                '--states', ','.join(states), '--tilts', 'C', '--png', '1'], chrome)
        if r.returncode != 0:
            return ['снимки не получились: ' + (r.stdout + r.stderr).strip()[-300:]], []
    clean = Path(clean or out / 'clean')
    probs, rows = si.g3_render_compare(out / 'with', clean, idx, j['inserts'], b['look']['frameSize'], states=states)
    try:                                    # лист: кнопки в ряд, сверху со вставкой, снизу без
        from PIL import Image
        for name, i in idx.items():
            tiles = [[Image.open(d / ('f%d-%s-tC.png' % (i, st))).convert('RGB') for st in states] for d in (out / 'with', clean)]
            w, h = tiles[0][0].size
            sheet = Image.new('RGB', (w * len(states), h * 2), 'white')
            for r_, row in enumerate(tiles):
                for c, im in enumerate(row):
                    sheet.paste(im, (c * w, r_ * h))
            sheet.save(out / ('g3_%s.jpg' % name), quality=85)
    except Exception as e:                  # лист — удобство, не проверка
        print('   (лист G3 не собран: %s)' % str(e)[:120])
    (out / 'g3.json').write_text(json.dumps({'problems': probs, 'rows': rows}, ensure_ascii=False, indent=1), encoding='utf-8')
    return probs, rows


def gate_g3(bdir, chrome, out=None, work=None):
    """Вставка во всех версиях кадра: по файлам (журнал, каждая версия, вне вставок — только шум), идемпотентность (повторная сборка —
    те же байты) и, если есть Chrome, по рендеру 5 кнопок. Возвращает (проблемы, примечание)."""
    si = stanok_insert
    probs, n = si.gate_g3_files(bdir, work)
    probs += si.gate_g3_idem(bdir, work)
    note = ' (вставок в журнале: %d' % n
    if n and chrome:
        rp, rows = g3_render(bdir, chrome, out, work)
        probs += rp
        note += '; 5 кнопок: ' + ', '.join('%s %d px' % (q['button'], q['changedPx']) for q in rows)
    elif n:
        note += '; по рендеру 5 кнопок ПРОПУЩЕНО: нет Chrome'
    return probs, note + ')'


def temp_building(bdir, name):
    """Копия папки здания для опытов и самопроверок: файлы кадра name — настоящими копиями (в них пишет вставка), остальное — ссылками."""
    si = stanok_insert
    src, fdir = si.bpath(bdir), si.frames_dir(bdir)
    tmp = Path(tempfile.mkdtemp(prefix='stanok-tb-')) / src.name
    (tmp / 'frames').mkdir(parents=True)
    own = {fn for _, fn in si.frame_files(name)}
    for p in fdir.iterdir():
        if p.name in own:
            shutil.copyfile(p, tmp / 'frames' / p.name)
        else:
            os.symlink(p, tmp / 'frames' / p.name)
    for cfg in (CFG_NAME, 'migration-allowed.json'):
        if (src / cfg).is_file():
            c = json.loads((src / cfg).read_text(encoding='utf-8'))
            if cfg == CFG_NAME:
                c['framesDir'] = 'frames/'
            (tmp / cfg).write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding='utf-8')
    return tmp


def selftest_edit(bdir):
    """Тестовая «правка» для самопроверки G3 на любом здании: кусок самого рисунка с перевёрнутой серединой (пиксели того же рисунка,
    ничего не дорисовано; живёт только во временной копии). Возвращает (кадр, прямоугольник, файл правки) — место без героев."""
    import numpy as np
    from PIL import Image
    si = stanok_insert
    b = read_building(bdir)[0]
    fdir = si.frames_dir(bdir)
    order = sorted(b['frames'], key=lambda f: (not (fdir / (f['name'] + '_sunset.webp')).is_file(), not (fdir / (f['name'] + '_night.webp')).is_file()))
    for f in order:
        day = si.read_img(fdir / (f['name'] + '.webp'))[..., :3]
        H, W = day.shape[:2]
        rects = [a['rect'] for a in ((f.get('effects') or {}).get('actors') or {}).get('list', [])]
        for v0 in (0.62, 0.72, 0.5, 0.38):
            for u0 in (0.34, 0.12, 0.56):
                box = [u0, v0, u0 + 0.3, v0 + 0.17]
                if any(si._inter([box[0] - 0.05, box[1] - 0.05, box[2] + 0.05, box[3] + 0.05], r) > 0 for r in rects):
                    continue
                x0, y0, x1, y1 = si.box_px(box, W, H)
                c = day[y0:y1, x0:x1].copy()
                h, w = c.shape[:2]
                ya, yb, xa, xb = int(h * 0.3), int(h * 0.7), int(w * 0.3), int(w * 0.7)
                if c[ya:yb, xa:xb].std() < 14:
                    continue
                c[ya:yb, xa:xb] = c[ya:yb, xa:xb][::-1, ::-1]
                p = Path(tempfile.mkdtemp(prefix='stanok-edit-')) / 'selftest_edit.png'
                Image.fromarray(c).save(p)
                return f['name'], box, p
    return None


def selftest_g3(bdir, chrome):
    """Красные случаи G3 (во временной копии здания, журнал настоящего здания не трогается)."""
    si = stanok_insert
    t = selftest_edit(bdir)
    if not t:
        return [('G3', 'нет места для тестовой вставки без героев — самопроверка ПРОПУЩЕНА', None)]
    name, box, edit = t
    res = []

    def fresh(only=None):
        tb, work = temp_building(bdir, name), Path(tempfile.mkdtemp(prefix='stanok-work-'))
        si.insert(str(tb), name, edit, box, kind='flat', iid='selftest', work=work, only=only, quiet=True)
        return tb, work
    tb, work = fresh()
    ok_files = not si.gate_g3_files(str(tb), work)[0] and not si.gate_g3_idem(str(tb), work)
    res.append(('G3', 'контроль: обычная вставка во все версии — зелёный', ok_files))
    tb1, w1 = fresh(only=('day',))
    p1 = si.gate_g3_files(str(tb1), w1)[0]
    res.append(('G3', 'вставка только в день (--only day, урок pp-17): нет на закате и ночью', any('закат' in q or 'ночь' in q for q in p1)))
    os.environ['STANOK_BREAK'] = 'insert-dup'
    try:
        res.append(('G3', 'повторная вставка поверх уже собранных файлов (двойная надпись)', len(si.gate_g3_idem(str(tb), work)) > 0))
    finally:
        del os.environ['STANOK_BREAK']
    tb2, w2 = fresh()
    night = name + '_night.webp'
    (tb2 / 'frames' / night).write_bytes((w2 / 'base' / night).read_bytes())      # «новую ночь положили руками» — вставка в ней пропала
    res.append(('G3', 'версию перезаписали мимо станка (новая ночь положена руками)', any('мимо станка' in q for q in si.gate_g3_files(str(tb2), w2)[0])))
    si.replay(str(tb2), work=w2, quiet=True)
    res.append(('G3', 'контроль: replay возвращает вставку в перезаписанную версию', not si.gate_g3_files(str(tb2), w2)[0]))
    if chrome:
        g = Path(tempfile.mkdtemp(prefix='stanok-g3-self-'))
        rp, rows = g3_render(str(tb), chrome, g / 'ok', work)
        res.append(('G3', 'контроль по рендеру: обычная вставка видна на 5 кнопках', not rp and len(rows) == 5))
        # свои снимки «без вставки»: чистая страница перекодирует ровно те файлы, что перекодировала вставка, — чужие снимки дали бы шум WebP
        rp1, rows1 = g3_render(str(tb1), chrome, g / 'only-day', w1, states=('day', 'sunset', 'night'))
        res.append(('G3', 'по рендеру: вставка только в день не видна на «Закате» или «Ночью»', any('sunset' in q or 'night' in q for q in rp1)))
    else:
        res.append(('G3', 'по рендеру 5 кнопок ПРОПУЩЕНО: нет Chrome', None))
    return res


# ---------------------------------------------------------------- самопроверки (красные случаи)
BREAK_FX = '''// ТЕСТОВЫЙ эффект самопроверки G6: движение по настоящим часам и случайности (так делать нельзя).
E2.effect({ name: 'tod_break', glsl: function () { return null; },
  step: function (S) { S.shiftX += 0.004 * Math.random() + 0.000001 * (performance.now() % 1000); } });
'''


def copy_e2():
    tmp = Path(tempfile.mkdtemp(prefix='stanok-e2-')) / 'e2'
    shutil.copytree(E2, tmp)
    return tmp


def selftest(bdir, gates, chrome, e1site=None):
    """Каждый гейт обязан покраснеть на своей известной поломке. Возвращает список (гейт, случай, ок?)."""
    res = []
    site = Path(tempfile.mkdtemp(prefix='stanok-self-'))
    page = build(bdir, site, quiet=True)
    red = lambda probs: len(probs) > 0
    if 'G5' in gates:
        gate_clock('G5 самопроверка')
        e2 = copy_e2()
        (e2 / 'src' / 'fx' / 'tod.js').write_text((e2 / 'src' / 'fx' / 'tod.js').read_text(encoding='utf-8') + '\n// правка без смены версии\n', encoding='utf-8')
        res.append(('G5', 'правка e2/src без смены VERSION', red(build_engine.check(e2))))
        (e2 / 'lib' / 'postcard.js').write_bytes((e2 / 'lib' / 'postcard.js').read_bytes() + '\n// правка копии e1.62\n'.encode('utf-8'))
        res.append(('G5', 'копия postcard.js e1.62 (e2/lib) правлена без оригинала', any('e2/lib/postcard.js' in q for q in lib_check(e2))))
        s2 = Path(tempfile.mkdtemp(prefix='stanok-self-'))
        p2 = build(bdir, s2, quiet=True)
        fn = sorted((s2 / p2 / 'frames').glob('*.webp'))[0]
        fn.write_bytes(fn.read_bytes() + b'\0')
        res.append(('G5', 'подмена кадра без нового sha', red(gate_g5(s2, p2, bdir))))
        raw = read_building(bdir)[1] + b'\n '
        res.append(('G5', 'настройки изменились после сборки (штамп)', red(gate_g5(site, page, bdir, building_raw=raw))))
    if 'G13' in gates:
        gate_clock('G13 самопроверка')
        s3 = Path(tempfile.mkdtemp(prefix='stanok-self-'))
        p3 = build(bdir, s3, quiet=True)
        mp = s3 / p3 / 'frames' / 'manifest.json'
        man = json.loads(mp.read_text(encoding='utf-8'))
        gone = sorted(man['files'])[0]
        del man['files'][gone]
        mp.write_text(json.dumps(man), encoding='utf-8')
        res.append(('G13', 'ссылка на файл вне manifest', any('не записан в manifest' in p for p in gate_g13(s3, p3))))
        s4 = Path(tempfile.mkdtemp(prefix='stanok-self-'))
        p4 = build(bdir, s4, quiet=True)
        os.remove(sorted((s4 / p4 / 'frames').glob('*.webp'))[0])
        res.append(('G13', 'файл из manifest не доехал', red(gate_g13(s4, p4))))
    if 'G8' in gates:
        gate_clock('G8 самопроверка')
        os.environ['STANOK_BREAK'] = 'schema-unknown'
        try:
            res.append(('G8', 'схема пропускает неизвестные ключи', red(gate_g8(bdir)[0])))
        finally:
            del os.environ['STANOK_BREAK']
    if 'G6' in gates:
        gate_clock('G6 самопроверка')
        e2 = copy_e2()
        (e2 / 'src' / 'fx' / 'tod_break.js').write_text(BREAK_FX, encoding='utf-8')
        res.append(('G6', '(а) эффект с настоящими часами и Math.random в исходниках', red(gate_g6a(e2))))
        if chrome:
            # (б) тот же эффект вшит в движок: два прогона обязаны разойтись. Как дождь e1.62 под виртуальным временем (находка П0).
            (e2 / 'VERSION').write_text('e2.0.0-break\n')
            (e2 / 'viewer.js').write_text(build_engine.build_text(e2, extra=['fx/tod_break.js']), encoding='utf-8')
            s5 = Path(tempfile.mkdtemp(prefix='stanok-self-'))
            p5 = build(bdir, s5, e2=e2, quiet=True)
            html = (s5 / p5 / 'index.html').read_text(encoding='utf-8').replace('"effectsOn":[', '"effectsOn":["tod_break",', 1)
            (s5 / p5 / 'index.html').write_text(html, encoding='utf-8')
            res.append(('G6', '(б) два прогона с эффектом мимо часов дают разные пиксели', red(gate_g6b(s5, p5, chrome, states='day,sunset'))))
            res.append(selftest_e1_rain(e1site, chrome))
        else:
            res.append(('G6', '(б) ПРОПУЩЕНО: нет Chrome', None))
    if 'G7' in gates:
        gate_clock('G7 самопроверка')
        res += selftest_g7(bdir, site, page, chrome)
    if 'G1' in gates:
        gate_clock('G1 самопроверка')
        res += selftest_g1(bdir, site, page, chrome)
    if 'G10' in gates:
        gate_clock('G10 самопроверка')
        res += selftest_g10(bdir, site, page, chrome)
    if 'G16' in gates:
        gate_clock('G16 самопроверка')
        res += selftest_g16(bdir, site, page, chrome)
    if 'G17' in gates:
        gate_clock('G17 самопроверка')
        res += selftest_g17(bdir, site, page, chrome)
    if 'G18' in gates:
        gate_clock('G18 самопроверка')
        res += selftest_g18(bdir, site, page, chrome)
    if 'G19' in gates:
        gate_clock('G19 самопроверка')
        res += selftest_g19(bdir, site, page, chrome)
    if 'G20' in gates:
        gate_clock('G20 самопроверка')
        res += selftest_g20(bdir, site, page, chrome)
    if 'G21' in gates:
        gate_clock('G21 самопроверка')
        res += selftest_g21(bdir, site, page, chrome)
    if 'G22' in gates:
        gate_clock('G22 самопроверка')
        res += selftest_g22(bdir, site, page, chrome)
    if 'G23' in gates:
        gate_clock('G23 самопроверка')
        res += selftest_g23(bdir, site, page, chrome)
    if 'G24' in gates:
        gate_clock('G24 самопроверка')
        res += selftest_g24(bdir)
    if 'G25' in gates:
        gate_clock('G25 самопроверка')
        res += g25_selftest(site, page, chrome)
    if 'G12' in gates:
        gate_clock('G12 самопроверка')
        res += selftest_g12(bdir, site, page, chrome)
    if 'G3' in gates:
        gate_clock('G3 самопроверка')
        res += selftest_g3(bdir, chrome)
    if 'G2' in gates:
        gate_clock('G2 самопроверка')
        res += stanok_layers.selftest_g2(bdir)
    if 'G9' in gates:
        gate_clock('G9 самопроверка')
        res += stanok_layers.selftest_g9(bdir)
    if 'G14' in gates:
        gate_clock('G14 самопроверка')
        res += stanok_actor.selftest_timing(bdir)
    if 'G15' in gates:
        gate_clock('G15 самопроверка')
        res += selftest_g15(bdir)
    return res


def selftest_e1_rain(e1site, chrome, page='kukuruznik', runs=3):
    """Красный случай G6(б) на старом движке (находка П0, docs/STANOK.md §4.2): дождь e1.62 под виртуальным временем и с зафиксированной
    случайностью даёт РАЗНЫЕ снимки в двух прогонах одной и той же страницы. Проверка «два прогона — одни пиксели» обязана это
    поймать. e1site — копия сайта на e1.62 с Кукурузником (эталон П0: report/stanok-p0/site-before.tgz, распаковать). Расхождение
    случается не в каждой паре прогонов (в П0 — в половине), поэтому прогонов до трёх: красный, как только два разошлись."""
    title = 'дождь e1.62 (Кукурузник): два прогона одной страницы расходятся'
    if not e1site:
        return ('G6', title + ' — ПРОПУЩЕНО: нужен --e1site ПАПКА (распакованный report/stanok-p0/site-before.tgz)', None)
    if not (Path(e1site) / page / 'index.html').is_file():
        return ('G6', title + ' — ПРОПУЩЕНО: в %s нет страницы %s' % (e1site, page), None)
    seen = []
    for n in range(runs):
        out = Path(tempfile.mkdtemp(prefix='stanok-e1rain-'))
        r = run_node(['node', str(ROOT / 'tools' / 'stanok_look.mjs'), '--site', str(e1site), '--page', page, '--out', str(out), '--chrome', chrome,
                            '--frames', '0,1', '--states', 'day,snow,rain', '--tilts', 'C'], 'look e1.62 дождь')
        shots = sorted((out / page).glob('f*-rain-tC.png'))
        if len(shots) < 2:
            return ('G6', title + ' — прогон не дал снимков: ' + (r.stdout + r.stderr).strip()[-200:], False)
        seen.append([sha(p.read_bytes()) for p in shots])
        if any(seen[-1] != q for q in seen[:-1]):
            return ('G6', title + ' (на %d-м прогоне)' % (n + 1), True)
    return ('G6', title + ' — за %d прогона не разошлись (в П0 расходились в половине пар)' % runs, False)


def selftest_g7(bdir, site, page, chrome):
    """Красные случаи G7 (на первом кадре): каждая известная поломка обязана дать свою проблему."""
    res = []
    # убрали ночной рисунок кадра — сборка обязана остановиться (ночи «фильтром» в e2 нет)
    src = (ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir))
    b = read_building(bdir)[0]
    tmp = Path(tempfile.mkdtemp(prefix='stanok-g7-nonight-'))
    (tmp / 'frames').mkdir()
    gone = b['frames'][0]['name'] + '_night.webp'
    for p in (src / b.get('framesDir', 'frames/')).iterdir():
        if p.name != gone:
            os.symlink(p, tmp / 'frames' / p.name)
    (tmp / CFG_NAME).write_text(json.dumps(dict(b, framesDir='frames/'), ensure_ascii=False), encoding='utf-8')
    s0 = Path(tempfile.mkdtemp(prefix='stanok-self-'))
    try:
        build(str(tmp), s0, quiet=True)
        res.append(('G7', 'убрали <кадр>_night.webp — сборка обязана остановиться', False))
    except SystemExit as e:
        res.append(('G7', 'убрали <кадр>_night.webp — сборка обязана остановиться', gone in str(e) and not any(s0.rglob('*'))))
    if not chrome:
        res.append(('G7', 'поломки в браузере ПРОПУЩЕНЫ: нет Chrome', None))
        return res
    cases = [('break=tod', 'day,sunset,night', 'кнопка не работает', '?break=tod — кнопки времени суток ничего не делают'),
             ('break=lights-all', 'day,night', 'разом', '?break=lights-all — все окна зажигаются разом, а не по одному'),
             ('break=lights-cells', 'day,night', 'клетки', '?break=lights-cells — мерцание клетками, а не по огню целиком'),
             ('break=bar-cover', 'day', 'закрывают изюминку', '?break=bar-cover — кнопки поверх старика (как плашка 09.11)')] + G7_WX_CASES + G7_SKY_CASES
    for query, buttons, expect, title in cases:
        frames = '0'
        if isinstance(buttons, tuple):
            buttons, frames = buttons
            if frames == 'interior':
                idx = [i for i, f in enumerate(b['frames']) if f.get('kind') == 'interior']
                if not idx:
                    res.append(('G7', title + ' — ПРОПУЩЕНО: у здания нет интерьера', None))
                    continue
                frames = str(idx[0])
        probs = g7_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g7-self-'), frames, buttons, query)
        res.append(('G7', title, any(expect in p for p in probs)))
    return res


# красные случаи погоды (эффект weather). Интерьер — кадр kind: interior здания (у Погоса — 5-й); нет такого кадра — случай пропускается.
G7_WX_CASES = [('break=precip-pop', 'day,snow,rain', 'из ниоткуда', '?break=precip-pop — частицы появляются посреди кадра разом («шарики из ниоткуда»)'),
               ('break=precip-noland', 'day,snow', 'сквозь', '?break=precip-noland — снежинки летят сквозь крыши и землю'),
               ('break=snow-flat', 'day,snow', 'не сверху вниз', '?break=snow-flat — снег проявляется везде разом, а не сверху вниз'),
               ('break=wx-interior', ('day,snow,rain', 'interior'), 'не должно', '?break=wx-interior — осадки в интерьере'),
               ('break=inside-menu', ('day,snow', 'interior'), 'активна', '?break=inside-menu — кнопки погоды на интерьере не погашены'),
               ('break=inside-warm', ('day,sunset', 'interior'), 'закатной окраски', '?break=inside-warm — интерьер на закате красится закатом')]


# красные случаи неба (эффект sky); все — в «Дне»
G7_SKY_CASES = [('break=sky-still', 'day', 'стоят', '?break=sky-still — небо не идёт по часам: тени облаков стоят'),
                ('break=sky-hard', 'day', 'резкий', '?break=sky-hard — тень облаков с резким краем'),
                ('break=sky-thick', 'day', 'гуще', '?break=sky-thick — тень облаков втрое гуще заданной'),
                ('break=sky-all', 'day', 'на небе', '?break=sky-all — тень облаков лежит и на небе'),
                ('break=sky-interior', ('day', 'interior'), 'не должно', '?break=sky-interior — тени облаков в интерьере'),
                ('tier=min&break=sky-min', 'day', 'минимальной', '?tier=min&break=sky-min — на минимальной ступени тени облаков не выключились')]


def g20_run(site, page, chrome, out, query=None, engine=None):
    """Прогон tools/stanok_g20.mjs («Оригинал», e2.0.29: фото на своём месте, шторка, табличка, закрытие; снимки телефона и ПК). Список проблем."""
    out = Path(out)
    args = ['node', str(ROOT / 'tools' / 'stanok_g20.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k, v in (('query', query), ('engine', engine)):
        if v:
            args += ['--' + k, str(v)]
    r = run_node(args, 'G20' + (' WebKit' if engine == 'webkit' else '') + (' ?' + query if query else ''))
    if r.returncode == 124:
        return [r.stdout.strip().split('\n')[0]]
    jp = out / 'g20.json'
    if not jp.is_file():
        return ['прогон G20 не дал отчёта: ' + (r.stdout + r.stderr).strip()[-300:]]
    return json.loads(jp.read_text(encoding='utf-8'))['problems']


def has_original(bdir):
    """У здания есть хоть одно фото «Оригинала» (effects.original.photo) — иначе G20 нечего проверять."""
    return any(((f.get('effects') or {}).get('original') or {}).get('photo') for f in read_building(bdir)[0].get('frames', []))


def g20_static(bdir, cfg=None):
    """G20 без браузера (e2.0.30, решение Нарека 26.11): «Оригинал» — у КАЖДОГО кадра: фото + точка центра. Нет — красный, кадр назван."""
    cfg = cfg if cfg is not None else read_building(bdir)[0]
    return ['кадр %s: %s — stanok.py originals %s (данные: work/originals/<здание>.md) или original … --center u,v' % (n, why, bdir)
            for n, why in stanok_original.missing(cfg)]


def selftest_g20(bdir, site, page, chrome):
    cfg = copy.deepcopy(read_building(bdir)[0])
    if cfg.get('frames'):
        cfg['frames'][0].setdefault('effects', {}).setdefault('original', {})['photo'] = False
    res = [('G20', 'кадр без «Оригинала» (фото снято) — красный без браузера', any('нет фото' in q for q in g20_static(bdir, cfg)))]
    if cfg.get('frames') and len(cfg['frames']) > 1:
        c2 = copy.deepcopy(read_building(bdir)[0]); ph = ((c2['frames'][1].get('effects') or {}).get('original') or {}).get('photo')
        if ph:
            ph.pop('center', None)
            res.append(('G20', 'фото без точки центра — красный без браузера', any('точки центра' in q for q in g20_static(bdir, c2))))
    if not chrome:
        return res + [('G20', 'поломка в браузере ПРОПУЩЕНА: нет Chrome', None)]
    if not has_original(bdir):
        return res + [('G20', 'поломка в браузере ПРОПУЩЕНА: у здания нет ни одного фото «Оригинала»', None)]
    probs = g20_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g20-self-'), 'break=orig-shift')
    res.append(('G20', '?break=orig-shift — фото сдвинуто на четверть экрана (не по центру)', any('не по центру' in q for q in probs)))
    probs = g20_run(site, page, chrome, tempfile.mkdtemp(prefix='stanok-g20-self-'), 'break=orig-small')
    return res + [('G20', '?break=orig-small — фото вдвое меньше (мелкое посередине)', any('фото мелкое' in q for q in probs))]


def check(bdir, gates, chrome, do_selftest, frames=None, out=None, e1site=None):
    try:
        sys.stdout.reconfigure(line_buffering=True)     # вывод по строке и в трубе (b-runner, | tee): видно, какой гейт идёт
    except AttributeError:
        pass
    bad = 0
    if chrome:
        st = stale_chrome()
        if st:
            print('ВНИМАНИЕ: висят %d сирот прошлых прогонов (pid %s) — машина нагружена, замеры времени G12 неверны. '
                  'Погасить: python3 tools/stanok.py reap' % (len(st), ', '.join(str(p) for p, _ in st[:6])), flush=True)
    site = Path(tempfile.mkdtemp(prefix='stanok-check-'))
    page = build(bdir, site, quiet=True)
    (site / PID_NAME).write_text(str(os.getpid()))
    # 24.11: G16/G17/G19 — ещё раз в WebKit (движок Safari, iPhone 15): Нарек смотрит на iPhone, а Chrome-прогон зелёный «не про то»
    wk = webkit_path() if chrome and any(g in gates for g in ('G16', 'G17', 'G19', 'G20', 'G25')) else None
    wk_skip = []
    def show(g, probs, extra=''):
        nonlocal bad
        if probs:
            bad += 1
            print('%s КРАСНЫЙ%s' % (g, extra))
            for p in probs[:12]:
                print('   - ' + p)
        else:
            print('%s зелёный%s' % (g, extra))
    if 'G1' in gates:
        gate_clock('G1')
        if chrome:
            g1out = (Path(out) / 'g1') if out else Path(tempfile.mkdtemp(prefix='stanok-g1-'))
            show('G1', gate_g1(site, page, chrome, g1out, frames), ' (кадры: %s; лист и числа: %s)' % (frames or 'все с ветром', g1out))
        else:
            print('G1 ПРОПУЩЕНО: нет Chrome (ветер проверяется только в браузере)')
    if 'G2' in gates:
        gate_clock('G2')
        probs, rows = stanok_layers.gate_g2(bdir, frames)
        show('G2', probs, ' (кайма по файлам слоя здания: %d кадров; часть (б) — контур на рендере при наклоне — ещё не в станке)' % len(rows))
    if 'G3' in gates:
        gate_clock('G3')
        probs, note = gate_g3(bdir, chrome, (Path(out) / 'g3') if out else None)
        show('G3', probs, note)
    if 'G9' in gates:
        gate_clock('G9')
        probs, rows = stanok_layers.gate_g9(bdir, frames)
        show('G9', probs, ' (версий против дня: %d; наибольший сдвиг %d px)' % (len(rows), max([max(abs(q.get('dx', 0)), abs(q.get('dy', 0))) for q in rows] or [0])))
    if 'G5' in gates:
        gate_clock('G5')
        show('G5', gate_g5(site, page, bdir))
    if 'G6' in gates:
        gate_clock('G6')
        probs = gate_g6a()
        if chrome:
            probs += gate_g6b(site, page, chrome)
            show('G6', probs)
        else:
            show('G6', probs, ' — только (а) поиск по исходникам; (б) два прогона ПРОПУЩЕНО: нет Chrome')
    if 'G7' in gates:
        gate_clock('G7')
        if chrome:
            g7out = Path(out) if out else Path(tempfile.mkdtemp(prefix='stanok-g7-'))
            show('G7', gate_g7(site, page, chrome, g7out, frames), ' (кадры: %s; листы и числа: %s)' % (frames or 'все', g7out))
        else:
            print('G7 ПРОПУЩЕНО: нет Chrome (кнопки проверяются только в браузере)')
    if 'G10' in gates:
        gate_clock('G10')
        if chrome:
            g10out = (Path(out) / 'g10') if out else Path(tempfile.mkdtemp(prefix='stanok-g10-'))
            show('G10', gate_g10(site, page, chrome, g10out, bdir, frames), ' (кадры: %s; листы и числа: %s)' % (frames or 'с изюминками', g10out))
        else:
            print('G10 ПРОПУЩЕНО: нет Chrome (живость проверяется только в браузере)')
    if 'G16' in gates:
        gate_clock('G16')
        if chrome:
            g16out = (Path(out) / 'g16') if out else Path(tempfile.mkdtemp(prefix='stanok-g16-'))
            show('G16', g16_run(site, page, chrome, g16out, frames, bdir=bdir),' (кадры: %s; сочетания время × погода, лист и числа: %s)' % (frames or 'с героями', g16out))
            if wk:
                show('G16 WebKit', g16_run(site, page, chrome, g16out / 'webkit', frames, bdir=bdir, engine='webkit'), ' (то же в движке Safari, iPhone 15: %s)' % (g16out / 'webkit'))
            else:
                wk_skip.append('G16')
        else:
            print('G16 ПРОПУЩЕНО: нет Chrome (слои в сочетаниях состояний проверяются только в браузере)')
    if 'G17' in gates:
        gate_clock('G17')
        if chrome:
            g17out = (Path(out) / 'g17') if out else Path(tempfile.mkdtemp(prefix='stanok-g17-'))
            show('G17', g17_run(site, page, chrome, g17out, frames, bdir=bdir),
                 ' (кадры: %s; герои и шоу «Ожить» в закат/ночь непрозрачны, как днём, без тени; листы и числа: %s)' % (frames or 'с героями и шоу', g17out))
            if wk:
                show('G17 WebKit', g17_run(site, page, chrome, g17out / 'webkit', frames, bdir=bdir, engine='webkit'), ' (то же в движке Safari, iPhone 15: %s)' % (g17out / 'webkit'))
            else:
                wk_skip.append('G17')
        else:
            print('G17 ПРОПУЩЕНО: нет Chrome (непрозрачность слоёв проверяется только в браузере)')
    if 'G18' in gates:
        gate_clock('G18')
        if chrome:
            g18out = (Path(out) / 'g18') if out else Path(tempfile.mkdtemp(prefix='stanok-g18-'))
            show('G18', g18_run(site, page, chrome, g18out, frames), ' (полдень: штрих как на закате, не ярче рисунка; листы и числа: %s)' % g18out)
        else:
            print('G18 ПРОПУЩЕНО: нет Chrome (полдень проверяется только в браузере)')
    if 'G19' in gates:
        gate_clock('G19')
        if chrome:
            g19out = (Path(out) / 'g19') if out else Path(tempfile.mkdtemp(prefix='stanok-g19-'))
            show('G19', g19_run(site, page, chrome, g19out), ' (ПК вписан, ступень не падает, герой ночью в своём цвете, шоу ночью: цена и тень; снимки и числа: %s)' % g19out)
            if wk:
                show('G19 WebKit', g19_run(site, page, chrome, g19out / 'webkit', engine='webkit'), ' (то же в движке Safari, iPhone 15: %s)' % (g19out / 'webkit'))
            else:
                wk_skip.append('G19')
        else:
            print('G19 ПРОПУЩЕНО: нет Chrome (экран, ступень и ночь проверяются только в браузере)')
    if 'G20' in gates:
        gate_clock('G20')
        show('G20 данные', g20_static(bdir), ' (у каждого кадра фото «Оригинала» и точка центра)')
        if not chrome:
            print('G20 браузер ПРОПУЩЕНО: нет Chrome («Оригинал» на экране проверяется только в браузере)')
        elif not has_original(bdir):
            print('G20 браузер ПРОПУЩЕНО: у здания нет ни одного фото «Оригинала»')
        else:
            g20out = (Path(out) / 'g20') if out else Path(tempfile.mkdtemp(prefix='stanok-g20-'))
            show('G20', g20_run(site, page, chrome, g20out), ' («Оригинал»: фото на своём месте, шторка, табличка; снимки телефона и ПК: %s)' % g20out)
            if wk:
                show('G20 WebKit', g20_run(site, page, chrome, g20out / 'webkit', engine='webkit'), ' (то же в движке Safari, iPhone 15: %s)' % (g20out / 'webkit'))
            else:
                wk_skip.append('G20')
    if 'G21' in gates:
        gate_clock('G21')
        g21out = (Path(out) / 'g21') if out else Path(tempfile.mkdtemp(prefix='stanok-g21-'))
        probs, note = gate_g21(bdir, site, page, chrome, g21out, frames)
        show('G21', probs, note)
    if 'G22' in gates:
        gate_clock('G22')
        g22out = (Path(out) / 'g22') if out else Path(tempfile.mkdtemp(prefix='stanok-g22-'))
        probs, note = gate_g22(bdir, site, page, chrome, g22out, frames)
        show('G22', probs, note)
    if 'G23' in gates:
        gate_clock('G23')
        g23out = (Path(out) / 'g23') if out else Path(tempfile.mkdtemp(prefix='stanok-g23-'))
        fr23 = ','.join(str(i) for i, f in enumerate(read_building(bdir)[0]['frames']) if (f.get('effects', {}).get('actors') or {}).get('list') and (not frames or str(i) in frames.split(',')))
        if fr23:
            probs, note = gate_g23(bdir, site, page, chrome, g23out, fr23)
            show('G23', probs, note)
        else:
            print('G23 ПРОПУЩЕНО: у здания нет героев')
    if 'G24' in gates:
        gate_clock('G24')
        probs, note = gate_g24(bdir, (Path(out) / 'g24') if out else (Path(bdir) / 'report'))
        show('G24', probs, note)
    if 'G25' in gates:
        gate_clock('G25')
        if chrome:
            g25out = (Path(out) / 'g25') if out else Path(tempfile.mkdtemp(prefix='stanok-g25-'))
            show('G25', g25_run(site, page, chrome, g25out), ' (касание стрелки на 1-й секунде не теряется, герой движется к 3-й; Fast 4G, процессор ×4; числа: %s)' % g25out)
            if wk:
                show('G25 WebKit', g25_run(site, page, chrome, g25out / 'webkit', engine='webkit'), ' (то же в движке Safari, iPhone 15: %s)' % (g25out / 'webkit'))
            else:
                wk_skip.append('G25')
        else:
            print('G25 ПРОПУЩЕНО: нет Chrome (первая секунда проверяется только в браузере)')
    if 'G12' in gates:
        gate_clock('G12')
        if chrome:
            g12out = (Path(out) / 'g12') if out else Path(tempfile.mkdtemp(prefix='stanok-g12-'))
            show('G12', g12_run(site, page, chrome, g12out), ' (панель ≤ 300 мс при ×4, плашка один раз за заход, ушла к 2,95 с; числа: %s)' % g12out)
        else:
            print('G12 ПРОПУЩЕНО: нет Chrome (панель и плашка проверяются только в браузере)')
    if 'G8' in gates:
        gate_clock('G8')
        probs, n = gate_g8(bdir)
        show('G8', probs, ' (%d испорченных настроек + целые)' % n)
    if 'G13' in gates:
        gate_clock('G13')
        show('G13', gate_g13(site, page))
    if 'G14' in gates:
        gate_clock('G14')
        probs, n = stanok_actor.gate_timing(bdir, [f['name'] for i, f in enumerate(read_building(bdir)[0]['frames']) if str(i) in frames.split(',')] if frames else None)
        show('G14', probs, ' (роликов шоу и героев сверено с таймингами и масками: %d)' % n)
    if 'G15' in gates:
        gate_clock('G15')
        probs, note = gate_g15(bdir, site, page)
        show('G15', probs, note)
    if do_selftest:
        print('--- самопроверка: гейт обязан покраснеть на известной поломке ---')
        for g, case, ok in selftest(bdir, gates, chrome, e1site):
            if ok is None:
                print('%s самопроверка: %s' % (g, case))
            else:
                print('%s самопроверка %s: %s' % (g, 'ок (покраснел)' if ok else 'ПРОВАЛ (не покраснел)', case))
                bad += 0 if ok else 1
    if wk_skip:
        print('ВНИМАНИЕ: %s в WebKit (Safari) ПРОПУЩЕНЫ — WebKit не установлен (node node_modules/playwright-core/cli.js install webkit); '
              'зелёный Chrome не значит «как на iPhone»' % ', '.join(wk_skip))
    print('ИТОГ: %s' % (('всё зелёное' + (' (без WebKit: %s)' % ', '.join(wk_skip) if wk_skip else '')) if not bad else 'красных: %d' % bad))
    return 1 if bad else 0


SKY_NOISE = (3, 0.06)      # паритет теней облаков: канал > 3 не больше чем у 6 % пикселей снимка. Откуда: e1.62 с полем облаков рисует сцену
                           # сеткой — без единой ошибки переноса ≈ 2–3 % пикселей на штрихах расходятся больше чем на 3 (замер П1 и П2)
SKY_SHIFT_S = 25           # красный случай: небо e2 сдвинуто на столько секунд — тени лежат в других местах, паритет обязан покраснеть


def parity(bdir, out, chrome, frames=None, states='day,sunset,night,rain,snow', delta=None, share=None, tilts='L,C,R', sky=False, settle=None):
    """Сцена e2 против сцены e1.62 (без ещё не перенесённых эффектов). Пиксель «другой», если канал отличается больше delta;
    снимок красный, если таких пикселей больше share (доля).
    Обычный прогон — без теней облаков у обоих движков: порог 3 / 0,05 % (на деле 0 отличий). Облака рисунка плывут у обоих (время неба
    e2 ставится по часам e1.62 в момент каждого снимка).
    sky=True — паритет теней облаков: оба движка с тенями, порог SKY_NOISE (шум сетки e1.62), и обязательный красный случай: то же
    со сдвигом неба e2 на SKY_SHIFT_S секунд обязано покраснеть (иначе порог ничего не ловит)."""
    if not chrome:
        print('ПРОПУЩЕНО: нет Chrome')
        return 2
    delta = (SKY_NOISE[0] if sky else 3) if delta is None else delta
    share = (SKY_NOISE[1] if sky else 0.0005) if share is None else share
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    s1, s2 = Path(tempfile.mkdtemp(prefix='stanok-par-e1-')), Path(tempfile.mkdtemp(prefix='stanok-par-e2-'))
    p1, p2 = build_ref(bdir, s1, sky=sky), build(bdir, s2, quiet=True)
    fa = ['--frames', frames] if frames else []
    fa += ['--settle', settle] if settle else []
    allow = (ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)) / 'migration-allowed.json'      # разрешённые отличия здания (docs/STANOK.md §2.4 п.5)
    off = sorted({q['off'] for q in json.loads(allow.read_text(encoding='utf-8')).get('allowed', []) if q.get('off')}) if allow.is_file() else ['precip']
    off = sorted(set(off) | {'wind', 'actors'})        # ветер e2 — новое, в e1.62 так нет: сцена сравнивается без него (его проверяет G1)
    if not sky:
        off = sorted(set(off) | {'clouds'})

    def shoot(eng, site, page, dest, extra=()):
        # частицы осадков в e2 другие намеренно (migration-allowed.json, записи с ключом off): сравнивается сцена без них; у e1.62 они на отдельном холсте
        qa = (['--query', 'off=' + ','.join(off)] if off else []) + ['--times', out / 'e1' / 'index.json'] + list(extra) if eng == 'e2' else []
        r = px(['shoot', '--engine', eng, '--site', site, '--page', page, '--out', dest, '--states', states, '--tilts', tilts, '--png', '1'] + fa + qa, chrome)
        print(r.stdout.strip()[-400:])
        if r.returncode != 0:
            print(r.stderr.strip()[-600:])
        return r.returncode
    if shoot('e1', s1, p1, out / 'e1') or shoot('e2', s2, p2, out / 'e2'):
        return 1
    al = (['--allow', allow] if allow.is_file() else []) + (['--only', 'sky'] if sky else [])
    r = px(['compare', out / 'e1', out / 'e2', '--delta', delta, '--share', share, '--report', out / 'parity.json'] + al, chrome)
    print(r.stdout.strip())
    code = r.returncode
    if sky:
        if shoot('e2', s2, p2, out / 'e2-shift', ['--timeshift', SKY_SHIFT_S]):
            return 1
        r2 = px(['compare', out / 'e1', out / 'e2-shift', '--delta', delta, '--share', share, '--report', out / 'parity-shift.json'] + al, chrome)
        rows = [q for q in json.loads((out / 'parity-shift.json').read_text())['rows'] if 'red' in q]
        red = sum(1 for q in rows if q['red'])
        print('красный случай (небо e2 сдвинуто на %d с): красных %d из %d — %s' % (SKY_SHIFT_S, red, len(rows), 'ок (покраснел)' if r2.returncode else 'ПРОВАЛ (не покраснел: порог ничего не ловит)'))
        code = code or (0 if r2.returncode else 1)
    return code


def beta_stale_out(site, page, slug, tag=''):
    """Бета пишется поверх прошлой выкладки: файл, снятый из здания (например, `stanok actor --replace`), остаётся в frames/ беты
    и G13 справедливо краснеет («лежит в папке кадров, но его нет в manifest.json»). Такие файлы выносятся из страницы беты
    переносом (не удалением) в report/beta-stale/<slug>-<метка>/ — в коммит беты они уходят как убранные. Возвращает список имён."""
    fdir = Path(site) / page / 'frames'
    man = json.loads((fdir / 'manifest.json').read_text(encoding='utf-8'))['files']
    stale = [p for p in sorted(fdir.iterdir()) if p.is_file() and p.name != 'manifest.json' and p.name not in man]
    if stale:
        dest = ROOT / 'report' / 'beta-stale' / ('%s-%s' % (slug, __import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S')))
        dest.mkdir(parents=True, exist_ok=True)
        for p in stale:
            shutil.move(str(p), str(dest / p.name))
        print('%sсо страницы беты убрано лишнее (нет в manifest.json): %s → %s' % (tag, ', '.join(p.name for p in stale), dest.relative_to(ROOT)))
    return [p.name for p in stale]


def publish_beta_e2(bdir, dry=False):
    """Бета e2 на сайт (только советник; агент из промпта не запускает): временный worktree от origin/main → страница
    beta/tests/<slug>-e2/ + движок beta/e/<версия>/ → G5 и G13 на собранном → коммит ТОЛЬКО этих папок → обычный пуш в main.
    Бета e1.62 (beta/tests/<slug>/) и всё остальное в main не трогаются. Внимание: tools/publish_beta.py пересобирает beta/ целиком —
    после него страницу e2 нужно выложить заново этой командой (пока build_pages не умеет e2 — П5)."""
    import publish_beta as pb
    tag = '[dry-run] ' if dry else ''
    slug = bdir.split('/')[-1]
    page = BETA_PAGE % slug
    pb.git(ROOT, 'fetch', pb.REMOTE, pb.BRANCH)
    base = pb.git(ROOT, 'rev-parse', '%s/%s' % (pb.REMOTE, pb.BRANCH))
    tmp = Path(tempfile.mkdtemp(prefix='chka-beta-e2-'))
    print('%sвременный worktree: %s (от %s/%s = %s)' % (tag, tmp, pb.REMOTE, pb.BRANCH, base[:7]))
    try:
        pb.git(ROOT, 'worktree', 'add', '--detach', str(tmp), base)
        build(bdir, tmp, page, eng_root='beta/')
        beta_stale_out(tmp, page, slug, tag)
        probs = gate_g5(tmp, page, bdir) + gate_g13(tmp, page)
        if probs:
            raise SystemExit('%sпубликация остановлена: %s' % (tag, '; '.join(probs[:5])))
        ver = build_engine.version(E2)
        pb.git(tmp, 'add', '-A', page.rstrip('/'), 'beta/e/%s' % ver)
        staged = pb.git(tmp, 'diff', '--cached', '--name-only').splitlines()
        outside = [p for p in staged if not (p.startswith(page) or p.startswith('beta/e/'))]
        if outside:
            raise SystemExit('%sв коммит попало что-то кроме %s и beta/e/: %s — стоп' % (tag, page, outside[:5]))
        if not staged:
            print('%sизменений нет — публиковать нечего' % tag)
            return 0
        print('%sфайлов в коммите: %d (%s + beta/e/%s)' % (tag, len(staged), page, ver))
        msg = 'beta e2: %s на %s' % (slug, ver)
        if dry:
            print('[dry-run] СДЕЛАЛ БЫ: git commit -m "%s" && git push %s HEAD:%s (обычный пуш)' % (msg, pb.REMOTE, pb.BRANCH))
            print('[dry-run] ссылка после публикации: https://chka.am/%s?v=%s' % (page, ver))
            return 0
        pb.git(tmp, 'commit', '-m', msg)
        head = pb.git(tmp, 'rev-parse', 'HEAD')
        pb.git(tmp, 'push', pb.REMOTE, 'HEAD:%s' % pb.BRANCH)
        print('запушено в %s/%s: %s — https://chka.am/%s?v=%s' % (pb.REMOTE, pb.BRANCH, head[:7], page, ver))
        return 0
    finally:
        pb.remove_worktree(tmp)
        print('%sвременный worktree удалён' % tag)


def beta_status(bdir, fetch=True):
    """Что РЕАЛЬНО лежит на бете e2 (origin/main = сайт): страница beta/tests/<slug>-e2/ есть? на какой версии движка? движок beta/e/<версия>/ на месте?
    Беда 24.11: e2.0.26 выложена 21.11 11:11 (8bf274b), а в 12:16 tools/publish_beta.py (движок e1.65, 9620aab) пересобрал beta/ целиком и стёр
    страницу e2; 404.html на сайте молча уводит на главную — Нарек трое суток смотрел живой Погос e1.65 (вода фонтана e1, собака e1 ночью) и
    считал, что «три волны правок не видны». Код 0 — на бете версия e2/VERSION; 1 — нет страницы / другая версия / нет движка."""
    import publish_beta as pb
    slug = str(bdir).rstrip('/').split('/')[-1]
    page = BETA_PAGE % slug
    ver = build_engine.version(E2)
    ref = '%s/%s' % (pb.REMOTE, pb.BRANCH)
    if fetch:
        try:
            pb.git(ROOT, 'fetch', pb.REMOTE, pb.BRANCH)
        except BaseException as e:      # нет сети — сверка по последнему известному origin/main (так и пишется)
            print('ВНИМАНИЕ: git fetch не прошёл (%s) — сверка по последнему известному %s' % (str(e)[:120], ref))
    head = pb.git(ROOT, 'log', '-1', '--format=%h %ad', '--date=format:%d.%m %H:%M', ref)
    url = 'https://chka.am/%s?v=%s' % (page, ver)
    r = subprocess.run(['git', 'show', '%s:%sindex.html' % (ref, page)], cwd=str(ROOT), capture_output=True, text=True)
    if r.returncode != 0:
        last = pb.git(ROOT, 'log', '-2', '--format=%h %ad %s', '--date=format:%d.%m %H:%M', ref, '--', page + 'index.html').splitlines()
        print('КРАСНЫЙ: на бете НЕТ страницы %s (%s = %s). Ссылка %s ведёт в 404 → главная → живое здание e1.' % (page, ref, head, url))
        if last:
            print('   стёрта коммитом: %s' % last[0])
            if len(last) > 1:
                print('   до того была:     %s' % last[1])
        print('   выложить заново (советник): python3 tools/stanok.py beta %s --dry-run, потом без --dry-run' % bdir)
        return 1
    m = re.search(r'name="engine-version" content="([^"]+)"', r.stdout)
    on = m.group(1) if m else '?'
    eng = subprocess.run(['git', 'cat-file', '-e', '%s:beta/e/%s/viewer.js' % (ref, on)], cwd=str(ROOT), capture_output=True).returncode == 0
    if on != ver or not eng:
        print('КРАСНЫЙ: на бете %s движок %s%s, в ветке %s. Выложить: python3 tools/stanok.py beta %s' % (page, on, '' if eng else ' (папки beta/e/%s/ нет)' % on, ver, bdir))
        return 1
    print('зелёный: на бете %s — %s (%s = %s) → %s' % (page, on, ref, head, url))
    return 0


# ---------------------------------------------------------------- шаг «e2 → live» (19.11): живое здание на e2
LIVE_HEAD_IGNORE = re.compile(r'name="(?:engine-version|build-stamp)"|rel="preload"')   # не шапка для соцсетей и поиска: версия движка и предзагрузка файлов e1


def live_head_tags(html):
    """Теги шапки, которые видят соцсети, поиск и iPhone (meta, link, title + язык html), без версии движка и предзагрузок."""
    m = re.search(r'<head[^>]*>(.*?)</head>', html, re.S)
    tags = re.findall(r'<(?:meta|link|title)\b[^>]*>(?:[^<]*</title>)?', m.group(1) if m else '')
    lang = re.search(r'<html[^>]*\blang="([^"]*)"', html)
    return [t for t in tags if not LIVE_HEAD_IGNORE.search(t)], (lang.group(1) if lang else '')


def live_page_html(e2_html, old_html, analytics=''):
    """Страница e2 (как на бете) + шапка живой страницы e1: описание, canonical, иконки, manifest, og/twitter, viewport, заголовок, язык html —
    ровно как были на сайте; убираются служебные теги беты (noindex, свой viewport, заголовок «· e2»). analytics — счётчик посещений (как на e1)."""
    tags, lang = live_head_tags(old_html)
    if not tags or not any(t.startswith('<title') for t in tags):
        raise SystemExit('СТОП live: у живой страницы на сайте не нашлась шапка (title/meta) — переносить нечего')
    h = e2_html
    for pat in (r'^<meta name="viewport"[^>]*>\n', r'^<meta name="robots"[^>]*>\n', r'^<title>[^<]*</title>\n'):
        h, n = re.subn(pat, '', h, count=1, flags=re.M)
        if n != 1:
            raise SystemExit('СТОП live: в e2/page.html не нашлось %s — шаблон изменился, шаг live надо поправить' % pat)
    keep = [t for t in tags if 'charset=' not in t]
    assert h.count('<meta charset="utf-8">\n') == 1
    h = h.replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + ''.join(t + '\n' for t in keep), 1)
    h = re.sub(r'<html lang="[^"]*">', '<html lang="%s">' % lang, h, count=1)
    if analytics:
        assert h.count('</head>') == 1
        h = h.replace('</head>', analytics + '\n</head>', 1)
    return h


LIVE_NEW_PAGES = ('about.html', 'history.html', 'og.jpg', 'card.webp', 'manifest.json')   # первый выход (--new): едут вместе со страницей


def live_e2_paths(slug, ver, new=False):
    """Что шаг live имеет право менять в main: страница здания, её кадры и штамп, движок e/<версия>/. Остальное (about, history, gallery, og,
    manifest.json, главная, витрина, e1 engine/) — не трогается. new — первый выход здания (--new): ещё about.html, history.html, og.jpg,
    card.webp, manifest.json и gallery/ этого здания (у живого здания их несут publish_hub и publish_building)."""
    extra = tuple('%s/%s' % (slug, n) for n in LIVE_NEW_PAGES) if new else ()
    return lambda p: (p in ('%s/index.html' % slug, '%s/build.json' % slug) + extra or p.startswith('%s/frames/' % slug) or p.startswith('%s/_prev-frames/' % slug)
                      or (new and p.startswith('%s/gallery/' % slug)) or p.startswith('e/%s/' % ver))


LIVE_DRAFT_WORDS = re.compile(r'бета|черновик|заглушк|ЗАГЛУШК|\bbeta\b|\bdraft\b|TODO|բետա|սևագիր', re.I)


def live_new_head(b, slug, e2_html, ver):
    """Шапка ПЕРВОЙ живой страницы (--new): у здания ещё нет живой страницы, с которой её можно перенести. Собирается той же функцией, что у
    живых страниц e1 (build_pages.make_head: description, canonical, иконки, manifest, theme-color, og/twitter с og.jpg 1200×630), из meta
    здания с блоком live поверх; viewport — как у беты e2 (Нарек видел его на iPhone); заголовок — meta.title.hy без «· e2»; язык — hy.
    Возвращает html-заготовку <html><head>…</head></html> — дальше её теги кладёт live_page_html так же, как у переезда."""
    import build_pages as bp
    vp = re.search(r'^<meta name="viewport"[^>]*>$', e2_html, re.M)
    if not vp:
        raise SystemExit('СТОП live --new: в странице e2 нет <meta name="viewport"> — шаблон изменился, шаг live надо поправить')
    head = bp.make_head(b, slug, slug + '/', beta=False, version=ver)
    return '<html lang="hy">\n<head>\n%s\n%s\n<title>%s</title>\n</head></html>' % (head, vp.group(0), html_escape(b['meta']['title']['hy']))


def live_new_pages(bdir, site, slug, b, raw_b):
    """Первый выход (--new): about.html, history.html, gallery/ здания (адреса от корня сайта пересчитаны под <slug>/, noindex снят —
    build_pages.copy_own_pages, как у publish_building), og.jpg (live.meta.ogImage), card.webp (card.image), manifest.json (make_manifest).
    Возвращает (файлы, проблемы): адреса беты/tests в страницах, слова «бета»/«черновик», нет картинки — проблема."""
    import build_pages as bp
    out, probs, d = [], [], Path(site) / slug
    for name in bp.copy_own_pages(bdir, d, slug + '/'):
        out.append(name)
        if name.endswith('.html'):
            pg = d / name
            t = bp._NOINDEX.sub('', pg.read_text(encoding='utf-8'))
            pg.write_text(t, encoding='utf-8')
            bad = sorted(set(re.findall(r'(?:href|src)="([^"]*(?:beta/|tests/|-e2/)[^"]*)"', t)))
            if bad:
                probs.append('%s/%s ведёт на бету: %s' % (slug, name, ', '.join(bad[:3])))
            w = sorted(set(m.group(0) for m in LIVE_DRAFT_WORDS.finditer(t)))
            if w:
                probs.append('%s/%s: слова беты/черновика на живой странице: %s' % (slug, name, ', '.join(w[:5])))
            if 'name="robots"' in t or 'name="googlebot"' in t:
                probs.append('%s/%s: остался noindex' % (slug, name))
    for name in sorted({'about.html', (b.get('links') or {}).get('history') or 'about.html'}):   # about — с карточки главной; history — из меню здания
        if not (d / name).is_file():
            probs.append('нет %s/%s (%s/%s) — на неё ведут главная или меню здания' % (slug, name, bdir, name))
    for rp, what in ((b['meta'].get('ogImage'), 'live.meta.ogImage'), ((raw_b.get('card') or {}).get('image'), 'card.image')):
        if not rp:
            probs.append('нет %s — превью для соцсетей / карточки главной' % what)
            continue
        f = (ROOT / bdir / rp)
        if not f.is_file():
            probs.append('нет файла %s/%s (%s)' % (bdir, rp, what))
            continue
        (d / rp).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, d / rp)
        out.append(rp)
    og = d / (b['meta'].get('ogImage') or 'og.jpg')
    if og.is_file():
        from PIL import Image
        with Image.open(og) as im:
            if im.size != (1200, 630) or im.format != 'JPEG':
                probs.append('%s: %s %dx%d, а шапка обещает JPEG 1200×630' % (og.name, im.format, im.size[0], im.size[1]))
    (d / 'manifest.json').write_text(bp.make_manifest(b, slug, slug + '/'), encoding='utf-8')
    out.append('manifest.json')
    return out, probs


def publish_live_e2(bdir, dry=False, message=None, new=False):
    """ЖИВОЕ здание на e2 (только советник после «да» Нарека; агент из промпта — только --dry-run). Временный worktree от origin/main →
    страница <live.slug>/ на e2 + движок e/<версия>/ → проверки → коммит ТОЛЬКО этих файлов → обычный пуш в main. Откат — git revert коммита.
    Защиты (как у publish_engine): 1) на бете уже стоит ЭТА версия e2 (beta/e/<версия>/ == e2/ побайтно) и страница беты собрана из ЭТИХ
    настроек (CONFIG беты == CONFIG живой, кроме адреса движка и ссылки «на главную» — блок live) — на живой идёт ровно то, что Нарек видел на iPhone;
    2) шапка живой страницы (соцсети, поиск, иконки, язык) прежняя; 3) G5 и G13 на собранном; 4) в коммите только <slug>/index.html, build.json,
    frames/ и e/<версия>/. После шага tools/publish_engine.py и build_pages.build_live страницу этого здания больше не пересобирают (она на e2).
    new=True (--new, 23.12, Никольский) — ПЕРВЫЙ выход здания сразу на e2: живой страницы ещё нет (есть — стоп), шапка — из meta здания с
    блоком live поверх (live_new_head), вместе со страницей едут about.html, history.html, og.jpg, card.webp, manifest.json (live_new_pages);
    защиты те же. Главная и 404.html этим шагом не меняются — карточку на главной выкладывает publish_hub после живой страницы."""
    import publish_beta as pb
    tag = '[dry-run] ' if dry else ''
    ver = build_engine.version(E2)
    pb.git(ROOT, 'fetch', pb.REMOTE, pb.BRANCH)
    base = pb.git(ROOT, 'rev-parse', '%s/%s' % (pb.REMOTE, pb.BRANCH))
    tmp = Path(tempfile.mkdtemp(prefix='chka-live-e2-'))
    print('%sвременный worktree: %s (от %s/%s = %s)' % (tag, tmp, pb.REMOTE, pb.BRANCH, base[:7]))
    try:
        pb.git(ROOT, 'worktree', 'add', '--detach', str(tmp), base)
        slug, probs = live_e2_build(bdir, tmp, new=new)
        if probs:
            raise SystemExit('%sпубликация остановлена:\n  • %s' % (tag, '\n  • '.join(probs[:8])))
        pb.git(tmp, 'add', '-A', slug, 'e/%s' % ver)
        staged = pb.git(tmp, 'diff', '--cached', '--name-status', '-M').splitlines()
        bad = live_e2_staged_problems(staged, slug, ver, new=new)
        if bad:
            raise SystemExit('%sв коммит попало лишнее или удаление: %s — стоп' % (tag, bad[:5]))
        if not staged:
            print('%sизменений нет — публиковать нечего' % tag)
            return 0
        kinds = {'A': 'добавлено', 'M': 'изменено'}
        print('%sфайлы коммита (%d): %s' % (tag, len(staged), ', '.join('%s %d' % (v, sum(1 for l in staged if l[0] == k)) for k, v in kinds.items())))
        for l in staged:
            print('%s  %s' % (tag, l))
        print('%sбета == живое (движок %s, настройки), %s, G5 и G13 зелёные' % (tag, ver, 'шапка из meta + live, about/history без беты' if new else 'шапка прежняя'))
        msg = message or 'live: %s на движке %s (%s)' % (slug, ver, 'первый выход здания, шаг станка live --new' if new else 'шаг станка e2 → live')
        if dry:
            print('[dry-run] СДЕЛАЛ БЫ: git commit -m "%s" && git push %s HEAD:%s (обычный пуш); ничего не отправлено' % (msg, pb.REMOTE, pb.BRANCH))
            print('[dry-run] после публикации: https://chka.am/%s/?v=%s' % (slug, ver))
            return 0
        pb.git(tmp, 'commit', '-m', msg)
        head = pb.git(tmp, 'rev-parse', 'HEAD')
        pb.git(tmp, 'push', pb.REMOTE, 'HEAD:%s' % pb.BRANCH)
        print('запушено в %s/%s: %s — https://chka.am/%s/?v=%s' % (pb.REMOTE, pb.BRANCH, head[:7], slug, ver))
        print('откат одним коммитом: git revert %s (из временного worktree main, затем пуш)' % head[:7])
        return 0
    finally:
        pb.remove_worktree(tmp)
        print('%sвременный worktree удалён' % tag)


def live_e2_staged_problems(staged, slug, ver, new=False):
    """Строки `git diff --cached --name-status`, которых шагу live нельзя: вне разрешённых путей или удаление файла."""
    ok = live_e2_paths(slug, ver, new)
    return [l for l in staged if l.startswith('D') or not all(ok(x) for x in l.split('\t')[1:])]   # R100\tстарый\tновый — оба пути разрешены


def live_e2_build(bdir, site, e2=E2, new=False):
    """Сборка живой страницы e2 в копии сайта site (от main) + все проверки. Возвращает (slug, проблемы); проблемы есть — в main не идёт."""
    import build_pages as bp
    site = Path(site)
    b, raw, _ = read_building(bdir)
    live = b.get('live') or {}
    slug = live.get('slug')
    if not slug:
        return None, ['в %s/%s нет live.slug — здание не живое' % (bdir, CFG_NAME)]
    probs = ['движок e2 не собран из исходников: %s' % p for p in build_engine.check(e2)]
    if probs:
        return slug, probs
    ver = build_engine.version(e2)
    beta_page = BETA_PAGE % str(bdir).rstrip('/').split('/')[-1]
    beng = site / 'beta' / 'e' / ver
    for n in ('viewer.js', 'prep.js'):
        if not (beng / n).is_file():
            probs.append('на бете нет движка %s (beta/e/%s/%s): сначала stanok.py beta и iPhone Нарека' % (ver, ver, n))
        elif (beng / n).read_bytes() != (e2 / n).read_bytes():
            probs.append('beta/e/%s/%s не равен e2/%s — на бете другой движок той же версии' % (ver, n, n))
    if not (site / beta_page / 'index.html').is_file():
        probs.append('на сайте нет беты %s' % beta_page)
    old_p = site / slug / 'index.html'
    if new and (site / slug).exists():
        probs.append('на сайте уже есть папка %s/ — это не первый выход: шаг live без --new' % slug)
    elif not new and not old_p.is_file():
        probs.append('на сайте нет живой страницы %s/index.html — шаг для уже живого здания (первый выход на e2 — live --new)' % slug)
    if probs:
        return slug, probs
    old_html = None if new else old_p.read_text(encoding='utf-8')
    # кадры прошлой сборки (e1 или прошлая e2) — не стираются и не перемешиваются с новыми: целиком переезжают в <slug>/_prev-frames/<версия>/
    # (откат git revert вернёт их на место); новая папка frames/ — только файлы e2 (G13: лишних файлов в кадрах нет)
    ov = re.search(r'<meta name="engine-version" content="([^"]+)"', old_html or '')
    fd = site / slug / 'frames'
    if fd.is_dir() and not new:
        keep = site / slug / '_prev-frames' / (ov.group(1) if ov else 'old')
        if keep.exists():
            return slug, ['%s уже есть — прошлые кадры этой версии уже отложены, разобраться руками' % keep.relative_to(site)]
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(fd), str(keep))
    bl = json.loads(raw.decode('utf-8'))
    bp.deep_merge(bl, {k: v for k, v in live.items() if k not in bp.LIVE_ONLY_KEYS})   # адреса живой страницы (ссылка «на главную» и т. п.)
    page = build(bdir, site, slug + '/', e2=e2, building=bl, quiet=True, stamp_raw=raw)
    cfg_live, e2_html = page_config(site, page)
    cfg_beta, _ = page_config(site, beta_page)
    drop = lambda c: {k: v for k, v in c.items() if k not in ('engine', 'links', 'live', 'meta')}   # адрес движка и адреса страницы — разные по смыслу
    if drop(cfg_live) != drop(cfg_beta):
        d = _diff(drop(cfg_beta), drop(cfg_live))
        probs.append('настройки живой страницы не равны бете %s (первые отличия: %s) — сначала stanok.py beta и iPhone' % (beta_page, '; '.join(d[:4]) or 'порядок/типы'))
    extra = []
    if new:
        old_html = live_new_head(bl, slug, e2_html, ver)
        extra, pp = live_new_pages(bdir, site, slug, bl, json.loads(raw.decode('utf-8')))
        probs += pp
        must = {'canonical': '<link rel="canonical" href="%s">' % html_escape(bl['meta']['url']), 'og:image': 'property="og:image"', 'manifest': 'rel="manifest"', 'title': '<title>'}
        probs += ['в шапке новой живой страницы нет %s' % k for k, v in must.items() if v not in old_html]
        if '/beta/' in bl['meta']['url'] or not bl['meta']['url'].rstrip('/').endswith('/' + slug):
            probs.append('адрес страницы (meta.url с live.meta) %s — не живой адрес /%s/' % (bl['meta']['url'], slug))
    html = live_page_html(e2_html, old_html, bp.analytics_snippet())
    (site / page / 'index.html').write_text(html, encoding='utf-8')
    ot, ol = live_head_tags(old_html)
    nt, nl = live_head_tags(html)
    hc = ['было: %s' % t for t in ot if t not in nt] + ['стало: %s' % t for t in nt if t not in ot] + (['язык: %s → %s' % (ol, nl)] if ol != nl else [])
    if hc:
        probs.append('шапка живой страницы изменилась: %s' % '; '.join(hc[:4]))
    if 'name="robots"' in html:
        probs.append('на живой странице остался noindex')
    probs += gate_g5(site, page, bdir, e2=e2) + gate_g13(site, page)
    return slug, probs


COMMANDS = 'init, status, intake, layers, crop, insert, replay, clip, actor, actor-cut, ends, show, vcmp, config, channel, original, originals, migrate, build, sheet, perf, check, beta, beta-status, live, parity, showcmp, ref'
SHOW_SECS = {0: [2, 5, 8, 10.5], 1: [3, 8, 14, 20, 26], 2: [2.5, 5, 8, 10.5],     # секунды сверки шоу A, B, C Погоса: наезд, середина, развязка, угасание
             3: [3, 6, 10, 16, 23],      # D: свет из двери растёт, ночь легла, надпись пишется, буквы горят, гаснут
             4: [3, 6, 10, 15, 21],      # E: сумрак и ч/б, свечи по очереди, фрески светятся, цвет вернулся, выход
             5: [1.5, 4, 8, 12, 16]}     # F: кино темнеет, призрак проявляется, держится, тает, цвет возвращается


def show_parity(bdir, out, chrome, frames=None):
    """Шоу «до/после» на e2 против e1.62 (эталон: та же страница e1.62 с видео-шоу, камерой и временем суток, без героев и деталей кодом):
    стоп-кадр показа на заданных секундах, день, наклон C, ролик встаёт на свою секунду в обоих движках. Отличия — только из
    migration-allowed.json (как у паритета). Без теней облаков у обоих (их сверяет parity --sky 1)."""
    if not chrome:
        print('ПРОПУЩЕНО: нет Chrome')
        return 2
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    b = read_building(bdir)[0]
    idx = [i for i, f in enumerate(b['frames']) if (f.get('effects', {}).get('show') or {}).get('type', 'none') != 'none']
    if frames:
        idx = [i for i in idx if str(i) in frames.split(',')]
    spec = ';'.join('%d:%s' % (i, ','.join(str(x) for x in SHOW_SECS.get(i, [2, 5, 8]))) for i in idx)
    s1, s2 = Path(tempfile.mkdtemp(prefix='stanok-show-e1-')), Path(tempfile.mkdtemp(prefix='stanok-show-e2-'))
    p1, p2 = build_ref(bdir, s1, show=True), build(bdir, s2, quiet=True)
    allow = (ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)) / 'migration-allowed.json'
    off = sorted({q['off'] for q in json.loads(allow.read_text(encoding='utf-8')).get('allowed', []) if q.get('off')} | {'clouds', 'wind', 'actors'})
    for eng, site, page, extra in (('e1', s1, p1, []), ('e2', s2, p2, ['--query', 'off=' + ','.join(off), '--times', out / 'e1' / 'index.json'])):
        r = px(['shoot', '--engine', eng, '--site', site, '--page', page, '--out', out / eng, '--show', spec, '--tilts', 'C', '--png', '1'] + extra, chrome)
        print(r.stdout.strip()[-400:])
        if r.returncode != 0:
            print(r.stderr.strip()[-600:])
            return 1
    r = px(['compare', out / 'e1', out / 'e2', '--delta', 3, '--share', 0.0005, '--report', out / 'show.json'] + (['--allow', allow] if allow.is_file() else []), chrome)
    print(r.stdout.strip())
    return r.returncode


def check_story(slug, do_selftest=False):
    """Гейт пакета здания buildings-next/<slug>/ (S1; RUNBOOK §8: пакет из четырёх файлов + чек-лист)."""
    probs = stanok_pack.gate_pack(slug)
    bad = 1 if probs else 0
    print('пакет %s %s' % (slug, 'КРАСНЫЙ' if probs else 'зелёный'))
    for q in probs[:20]:
        print('   - ' + q)
    if do_selftest:
        print('--- самопроверка: гейт обязан покраснеть на известной поломке ---')
        for g, case, ok in stanok_pack.selftest_pack(slug):
            if ok is None:
                print('%s самопроверка: %s' % (g, case))
            else:
                print('%s самопроверка %s: %s' % (g, 'ок (покраснел)' if ok else 'ПРОВАЛ (не покраснел)', case))
                bad += 0 if ok else 1
    print('ИТОГ: %s' % ('всё зелёное' if not bad else 'красных: %d' % bad))
    return 1 if bad else 0


def _of(opt):
    return tuple(int(x) for x in re.split(r'[x,]', opt['of'])) if opt.get('of') else None


def cmd_insert(bdir, pos, opt):
    """stanok.py insert <здание> <кадр> <правка.png> --box … [--layer ground|building] [--kind object|flat|inscription] [--id имя]
    [--night-edit ночная_правка.png] [--inscription "ТЕКСТ" [--spot B1]] [--note …] [--dry-run] · insert <здание> --list · insert <здание> --remove <id>
    · insert <здание> <кадр> <правка.png> --box … --wx rain|snow|after [--actor герой] [--id имя]"""
    si = stanok_insert
    work = opt.get('work')
    if opt.get('list'):
        j = si.load_journal(si.work_dir(bdir, work))
        for e in j['inserts']:
            print('%-24s кадр %-10s %-11s %-9s %s  %s' % (e['id'], e['frame'], e['kind'], e['layer'], e['when'], ' '.join('%s:%s' % (v, q['action']) for v, q in e.get('versions', {}).items() if q['action'] not in ('не трогает', 'нет файла'))))
        print('вставок: %d, убранных: %d (журнал: %s)' % (len(j['inserts']), len(j.get('removed', [])), si.work_dir(bdir, work) / 'journal.json'))
        return 0
    if opt.get('remove'):
        e = si.remove(bdir, opt['remove'], work)
        print('вставка «%s» убрана, кадр %s пересобран (запись — в removed журнала)' % (e['id'], e['frame']))
        return 0
    if len(pos) < 3 or 'box' not in opt:
        raise SystemExit(cmd_insert.__doc__)
    text = opt.get('inscription')
    kind = 'inscription' if text else opt.get('kind', 'object')
    if opt.get('wx') and ('kind' in opt or 'layer' in opt):
        raise SystemExit('insert --wx: предмет непогоды — без --kind и --layer (он не ложится в рисунок, а встаёт картинкой варианта героя)')
    if 'only' in opt and not os.environ.get('STANOK_TEST'):
        raise SystemExit('--only — тестовый ключ самопроверки G3 (STANOK_TEST=1); в работе вставка всегда идёт во все версии')
    e = si.insert(bdir, pos[1], pos[2], si.parse_box(opt['box'], _of(opt)), layer=opt.get('layer'), kind=kind, iid=opt.get('id'), night_edit=opt.get('night-edit'),
                  work=work, only=tuple(opt['only'].split(',')) if opt.get('only') else None, text=text, note=opt.get('note'), dry=bool(opt.get('dry-run')),
                  wx=opt.get('wx'), actor=opt.get('actor'))
    if text:
        d = si.deliver(bdir, e, text, opt.get('spot'), dry=bool(opt.get('dry-run')))
        if d:
            print('%sнадпись в building.json: %s' % ('[dry-run] ' if opt.get('dry-run') else '', json.dumps(d, ensure_ascii=False)))
            if not opt.get('dry-run') and sale_sync(bdir):
                print('надпись и счётчик мест — и в %s (страница e2: точка «Надпись», ссылка ?n=%s)' % (CFG_NAME, e['id']))
    return 0


def _nums(text, n=None, who=''):
    v = [float(x) for x in re.split(r'[,; ]+', str(text).strip()) if x != '']
    if n and len(v) != n:
        raise SystemExit('%s: нужно %d чисел через запятую, получено «%s»' % (who, n, text))
    return v


def _flag(opt, key):
    return str(opt.get(key, '')).lower() in ('true', '1', 'yes', 'да')


def cmd_actor(bdir, pos, opt):
    if len(pos) < 3 or 'window' not in opt or 'id' not in opt:
        raise SystemExit('actor: stanok.py actor <здание> <кадр> <ролик.mp4> --window x,y,w,h --id <герой> [--slot day|sunset|night|rain|snow|tap] '
                         '[--back возврат.mp4] [--seg с0,с1] [--out-end с] [--away с] [--hours ч0,ч1] [--image файл.png] [--hit u0,v0,u1,v1] [--emotion true] [--replace] [--dry-run]')
    stanok_actor.actor(bdir, pos[1], pos[2], opt['window'], opt['id'], slot=opt.get('slot', 'day'), vname=opt.get('name'), back_path=opt.get('back'),
                       seg=tuple(_nums(opt['seg'], 2, '--seg')) if opt.get('seg') else None, out_end=float(opt['out-end']) if opt.get('out-end') else None,
                       away=float(opt.get('away', 1.0)), mode=opt.get('mode', 'auto'), scale=float(opt.get('scale', 2.0)),
                       hours=_nums(opt['hours'], 2, '--hours') if opt.get('hours') else None, image=opt.get('image'),
                       image_rect=_nums(opt['image-rect'], 4, '--image-rect') if opt.get('image-rect') else None, emotion=_flag(opt, 'emotion') if 'emotion' in opt else None,
                       hit=_nums(opt['hit'], 4, '--hit') if opt.get('hit') else None, night_drawing=bool(opt.get('night-drawing')), pingpong=bool(opt.get('pingpong')),
                       kind=opt.get('kind', 'hero'), crf=int(opt.get('crf', 20)), max_kb=int(opt.get('max-kb', 900)), work=opt.get('work'), dry=bool(opt.get('dry-run')),
                       mask_mode=opt.get('mask', 'diff'), mask_clip=_nums(opt['mask-clip'], 4, '--mask-clip') if opt.get('mask-clip') else None,
                       replace=bool(opt.get('replace')))
    return 0


def cmd_show(bdir, pos, opt):
    if len(pos) < 3:
        raise SystemExit('show: stanok.py show <здание> <кадр> <ролик-снос.mp4> [--raw] [--rect u0,v0,u1,v1] [--hero-out уход.mp4 --hero-back возврат.mp4 --window x,y,w,h] '
                         '[--pre с] [--hold с] [--back-at с] [--out-end с] [--old-hero с0,с1 [--old-zone u0,v0,u1,v1]] [--after стало.png] [--compare живой.mp4] [--dry-run]')
    f = lambda k, d=None: float(opt[k]) if opt.get(k) is not None else d
    rep_ = stanok_actor.show(bdir, pos[1], pos[2], out_name=opt.get('name'), mask_mode=opt.get('mask', 'make'), crf=int(opt.get('crf', 23)), webm_crf=int(opt.get('webm-crf', 38)),
                             parts_dir=opt.get('parts'), work=opt.get('work'), dry=bool(opt.get('dry-run')),
                             rect=_nums(opt['rect'], 4, '--rect') if opt.get('rect') else None, baked=not opt.get('raw'), pause=f('pause', 2.0), rev_speed=f('rev-speed', 2.5),
                             after=opt.get('after'), hero_out=opt.get('hero-out'), hero_back=opt.get('hero-back'), window=opt.get('window'), pre=f('pre'), hold=f('hold', 1.2),
                             back_at=f('back-at'), out_end=f('out-end'), old_hero=tuple(_nums(opt['old-hero'], 2, '--old-hero')) if opt.get('old-hero') else None,
                             old_zone=_nums(opt['old-zone'], 4, '--old-zone') if opt.get('old-zone') else None)
    if opt.get('compare') and not opt.get('dry-run'):
        return cmd_vcmp(str(stanok_insert.frames_dir(bdir) / (rep_['name'] + '.mp4')), opt['compare'])
    return 0


def cmd_original(bdir, pos, opt):
    """stanok.py original <здание> <кадр> <фото> --year … --credit '{…}' [--url …] [--crop …] [--fit … | --pins …] [--dry-run] · original <здание> <кадр> --remove"""
    if len(pos) < 2 or (len(pos) < 3 and not (opt.get('remove') or opt.get('center') or opt.get('license'))):
        raise SystemExit(stanok_original.__doc__)
    stanok_original.original(bdir, pos[1], pos[2] if len(pos) > 2 else None, year=opt.get('year'), approx=bool(opt.get('approx')), credit=opt.get('credit'), url=opt.get('url'),
                             crop=opt.get('crop'), fit=opt.get('fit'), pins=opt.get('pins'), remove=bool(opt.get('remove')), dry=bool(opt.get('dry-run')),
                             center=opt.get('center'), license=opt.get('license'))
    return 0


def cmd_originals(bdir, opt):
    """stanok.py originals <здание> [--from work/originals/<slug>.md] [--dry-run] — «Оригинал» всех кадров из файла данных «G» (e2.0.30)."""
    empty = stanok_original.originals(bdir, opt.get('from'), dry=bool(opt.get('dry-run')))
    return 1 if empty else 0


def cmd_vcmp(a, b):
    r = stanok_actor.compare_videos(a, b)
    probs = stanok_actor.same_video(r)
    print('сверка роликов: кадров %d и %d; средняя разница %.3f уровня (худший кадр %d: %.3f); PSNR средний %.2f dB, худший %.2f dB; пикселей с разницей > 16: в среднем %.3f %%, худший кадр %.3f %%'
          % (r['frames_a'], r['frames_b'], r['mean_diff'], r['worst_frame'], r['max_frame_diff'], r['psnr_mean'], r['psnr_min'], r['share_over16_mean'] * 100, r['share_over16_max'] * 100))
    print('ИТОГ: %s' % ('тот же ролик (в пределах порога)' if not probs else 'РАЗНЫЕ ролики:\n   - ' + '\n   - '.join(probs)))
    return 1 if probs else 0


MIN_FREE_GB = 10                                  # меньше свободного места — тяжёлую работу не начинаем (28.11: диск Мака переполнился)
TMP_PREFIXES = ('stanok-', 'chka-beta-e2-', 'chka-live-e2-')   # временные папки самого станка (mkdtemp выше)
# --- полдень V4 по умолчанию и интерьер (e2.0.48, решения Нарека 05.12): снимки состояний и листы для глаза ---
def state_shots(bdir, chrome, out, frames=None, states='day', tag='day', cfg_mod=None, prefix='', query=None):
    """Снимки состояний кадров здания (tools/stanok_noon.mjs) в out: <состояние>_<кадр>.png. cfg_mod(b) — правка настроек
    во временной копии здания (кадры — ссылками, building.e2.json — копия; в tests/ ничего не пишется). prefix — к имени файла.
    query — добавка к адресу страницы (например break=wx-interior — «как было» до правила интерьера).
    Возвращает (имена кадров, проблемы)."""
    src = ROOT / bdir if not Path(bdir).is_absolute() else Path(bdir)
    b = read_building(bdir)[0]
    tmpb = None
    if cfg_mod:
        tmpb = Path(tempfile.mkdtemp(prefix='stanok-mod-'))
        for q in src.iterdir():
            if q.name != CFG_NAME:
                os.symlink(q, tmpb / q.name)
        cfg = json.loads((src / CFG_NAME).read_text(encoding='utf-8'))
        cfg_mod(cfg)
        (tmpb / CFG_NAME).write_text(json.dumps(cfg, ensure_ascii=False), encoding='utf-8')
    site = Path(tempfile.mkdtemp(prefix='stanok-noon-'))
    shots = Path(tempfile.mkdtemp(prefix='stanok-shots-')) if prefix else Path(out)
    probs = []
    try:
        page = build(str(tmpb or bdir), site, quiet=True)
        args = ['node', str(ROOT / 'tools' / 'stanok_noon.mjs'), '--site', str(site), '--page', page, '--out', str(shots), '--chrome', chrome,
                '--tag', tag, '--states', states]
        if frames:
            args += ['--frames', frames]
        if query:
            args += ['--query', query]
        r = run_node(args, 'NOON ' + bdir)
        if r.returncode:
            probs.append('%s: %s' % (bdir, (r.stdout + r.stderr).strip()[-300:]))
        if prefix:
            Path(out).mkdir(parents=True, exist_ok=True)
            for q in shots.glob('*.png'):
                shutil.move(str(q), str(Path(out) / (prefix + q.name)))
    finally:
        shutil.rmtree(site, ignore_errors=True)
        if tmpb:
            shutil.rmtree(tmpb, ignore_errors=True)
        if prefix:
            shutil.rmtree(shots, ignore_errors=True)
    names = [f['name'] for f in b['frames']]
    idx = [int(x) for x in frames.split(',')] if frames else range(len(names))
    return [names[i] for i in idx], probs


def _sheet_fonts():
    from PIL import ImageFont
    fdir = '/System/Library/Fonts/Supplemental/'
    try:
        return ImageFont.truetype(fdir + 'Arial.ttf', 20), ImageFont.truetype(fdir + 'Arial Bold.ttf', 30)
    except OSError:
        f = ImageFont.load_default()
        return f, f


def grid_sheet(rows, cols, title, path, cw=240, notes=()):
    """Лист: rows — [(подпись строки, {столбец: путь png или None})], cols — [(ключ, подпись)]. Нет снимка — «—»."""
    from PIL import Image, ImageDraw
    F, FB = _sheet_fonts()
    ch = round(cw * 844 / 390)
    top = 60 + 26 * len(notes) + 34
    sheet = Image.new('RGB', (24 + len(cols) * (cw + 8) + 16, top + len(rows) * (ch + 40) + 16), 'white')
    d = ImageDraw.Draw(sheet)
    d.text((24, 16), title, fill='black', font=FB)
    for i, n in enumerate(notes):
        d.text((24, 60 + 26 * i), n, fill='#333', font=F)
    for j, (_, lab) in enumerate(cols):
        d.text((24 + j * (cw + 8), top - 30), lab, fill='black', font=F)
    for k, (rl, cells) in enumerate(rows):
        y0 = top + k * (ch + 40)
        d.text((24, y0 + 4), rl, fill='#a33', font=F)
        for j, (key, _) in enumerate(cols):
            pth = cells.get(key)
            x0 = 24 + j * (cw + 8)
            if pth and Path(pth).is_file():
                im = Image.open(pth).convert('RGB')
                sheet.paste(im.resize((cw, round(im.height * cw / im.width)), Image.LANCZOS).crop((0, 0, cw, ch)), (x0, y0 + 30))
            else:
                d.rectangle((x0, y0 + 30, x0 + cw, y0 + 30 + ch), outline='#bbb')
                d.text((x0 + cw // 2 - 6, y0 + 30 + ch // 2), '—', fill='#999', font=FB)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, quality=88)
    return path


def cmd_noon(pos, opt, chrome):
    """stanok.py noon tests/pogos-petros tests/surb-nikolay [--out report/noon] — полдень V4 (по умолчанию с e2.0.48) на всех кадрах:
    лист «было (снимок shots/now_<кадр>.png прошлого прогона, если есть) | полдень | полдень + дождь | полдень + снег | закат» → v4-default.jpg."""
    if not chrome:
        raise SystemExit('noon: нужен Chrome')
    out = Path(opt.get('out') or (ROOT / 'report' / 'noon'))
    shots = out / 'v4'
    rows, probs = [], []
    for item in pos:
        bdir, _, fr = item.partition(':')
        n, pr = state_shots(bdir.rstrip('/'), chrome, shots, fr or None, 'day,rain,snow,sunset', 'noon')
        probs += pr
        rows += [(x, {'was': out / 'shots' / ('now_' + x + '.png'), 'noon': shots / ('noon_' + x + '.png'), 'rain': shots / ('rain_' + x + '.png'),
                      'snow': shots / ('snow_' + x + '.png'), 'sunset': shots / ('sunset_' + x + '.png')}) for x in n]
    for q in probs:
        print('   - ' + q)
    if probs:
        return 1
    cols = [('was', 'было (e2.0.47)'), ('noon', 'полдень V4'), ('rain', 'V4 + дождь'), ('snow', 'V4 + снег'), ('sunset', 'закат')]
    print('лист: %s' % grid_sheet(rows, cols, 'Полдень = V4 «тени от зенита» по умолчанию (%s)' % (ROOT / 'e2' / 'VERSION').read_text().strip(), out / 'v4-default.jpg', cw=200,
                                  notes=('«было» — снимок прогона 53-noon-variants (полдень e2.0.25); прочерк — кадр тогда не снимался',)))
    return 0


def as_interior(names):
    """Правка настроек для предпросмотра «если этот кадр — интерьер» (stanok interior --as-interior): kind interior, без погоды, ветра и неба."""
    def mod(cfg):
        for f in cfg['frames']:
            if f['name'] in names:
                f['kind'] = 'interior'
                fe = f.setdefault('effects', {})
                fe.setdefault('parallax', {})['tilt'] = min(0.2, fe.get('parallax', {}).get('tilt', 0.2))
                for k in ('weather', 'wind', 'sky'):
                    fe.pop(k, None)
    return mod


def cmd_interior(pos, opt, chrome):
    """stanok.py interior tests/pogos-petros:4 tests/surb-nikolay:2 [--as-interior tests/surb-nikolay:2] [--out report/interior] —
    лист интерьера «день (сам рисунок) | полдень | ночь | (было) снег — ?break=wx-interior | снег сейчас | закат | меню при снеге» → sheet.jpg. --as-interior — та же строка
    для кадра, который пока НЕ интерьер (временная копия настроек с kind: interior; в tests/ ничего не меняется)."""
    if not chrome:
        raise SystemExit('interior: нужен Chrome')
    out = Path(opt.get('out') or (ROOT / 'report' / 'interior'))
    shots = out / 'shots'
    states = 'raw,day,sunset,night,snow,menu'
    rows, probs = [], []
    jobs = [(item, None, '') for item in pos]
    if opt.get('as-interior'):
        jobs.append((opt['as-interior'], 'as', 'as_'))
    for item, mode, pre in jobs:
        bdir, _, fr = item.partition(':')
        bdir = bdir.rstrip('/')
        kinds = {f['name']: f.get('kind', 'wide') for f in read_building(bdir)[0]['frames']}
        names = [f['name'] for f in read_building(bdir)[0]['frames']]
        sel = [names[int(x)] for x in fr.split(',')] if fr else names
        n, pr = state_shots(bdir, chrome, shots, fr or None, states, 'noon', as_interior(sel) if mode else None, pre)
        probs += pr
        # «(было) снег» — тот же кадр, как до правила интерьера: ?break=wx-interior пускает осадки внутрь (красный случай G7)
        probs += state_shots(bdir, chrome, shots, fr or None, 'snow', 'noon', as_interior(sel) if mode else None, pre + 'was_', 'break=wx-interior')[1]
        for x in n:
            lab = x + (' — ЕСЛИ сделать интерьером (не включено)' if mode else ' · kind: ' + kinds[x] + ('' if kinds[x] == 'interior' else ' — сейчас НЕ интерьер, погода идёт'))
            cells = {c: shots / (pre + ('noon' if c == 'day' else c) + '_' + x + '.png') for c in ('raw', 'day', 'sunset', 'night', 'snow', 'menu')}
            cells['was'] = shots / (pre + 'was_snow_' + x + '.png')
            rows.append((lab, cells))
    for q in probs:
        print('   - ' + q)
    if probs:
        return 1
    cols = [('raw', 'день: рисунок'), ('day', 'полдень («День»)'), ('night', 'ночь'), ('was', '(было) снег'), ('snow', 'снег сейчас'), ('sunset', 'закат'), ('menu', 'меню при снеге')]
    print('лист: %s' % grid_sheet(rows, cols, 'Интерьер: день | полдень | ночь | (было) снег | снег сейчас (%s)' % (ROOT / 'e2' / 'VERSION').read_text().strip(), out / 'sheet.jpg', cw=210,
                                  notes=('Интерьер (kind: interior): осадков, мокрого, снега, ветра и закатной окраски нет; пасмурно снаружи — свет чуть тусклее;',
                                         'полдень — ярче там, где свет нарисован (и под окнами рисунка, если есть маска окон); пункты погоды в меню погашены.')))
    return 0


def cmd_panel(pos, opt, chrome):
    """stanok.py panel tests/pogos-petros [--e1url https://chka.am/pogos-petros/] [--out report/panel-weather] — меню e2 (tools/stanok_panel.mjs)."""
    if not chrome:
        raise SystemExit('panel: нужен Chrome')
    bdir = pos[0].rstrip('/')
    out = Path(opt.get('out') or (ROOT / 'report' / 'panel-weather'))
    site = Path(tempfile.mkdtemp(prefix='stanok-panel-'))
    page = build(bdir, site, quiet=True)
    args = ['node', str(ROOT / 'tools' / 'stanok_panel.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome,
            '--cpu', str(opt.get('cpu', 1)), '--variants', opt.get('variants', 'A,B,C,0')]
    if opt.get('e1url'):
        args += ['--e1url', opt['e1url']]
    r = run_node(args, 'PANEL')
    shutil.rmtree(site, ignore_errors=True)
    print((r.stdout + r.stderr).strip()[-3000:])
    return r.returncode


def cmd_hotspots(pos, opt, chrome):
    """stanok.py hotspots tests/<slug> [--frames 0,1] [--tods day,raw,sunset,night] [--save day,night] [--probe 1] [--video 1 --key church --frame 0] [--out report/hotspots/v4-default] —
    точки-инфо «Луч» (tools/stanok_hs.mjs, e2.0.49): открытая точка на каждом кадре в каждом состоянии на телефоне 390×844 — читаемость
    (контраст ≥ 4,5 по буквам), размер, место, герой; --probe 1 — пробные точки там, где настоящих нет. --video 1 — ролик открытия/закрытия → open.mp4."""
    if not chrome:
        raise SystemExit('hotspots: нужен Chrome')
    global RUN_TIMEOUT_S
    RUN_TIMEOUT_S = int(opt.get('run-timeout', 3000))        # снимки всех кадров × времён суток идут дольше обычного запуска
    bdir = pos[0].rstrip('/')
    out = Path(opt.get('out') or (ROOT / 'report' / 'hotspots' / 'v4-default')) / (Path(bdir).name if not opt.get('video') else '')
    out.mkdir(parents=True, exist_ok=True)
    site = Path(tempfile.mkdtemp(prefix='stanok-hs-'))
    page = build(bdir, site, quiet=True)
    args = ['node', str(ROOT / 'tools' / 'stanok_hs.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    for k in ('frames', 'tods', 'save', 'probe', 'frame', 'key', 'fps', 'lang'):
        if opt.get(k) is not None:
            args += ['--' + k, str(opt[k])]
    args += ['--mode', 'video' if opt.get('video') else 'shots']
    r = run_node(args, 'HS')
    print((r.stdout + r.stderr).strip()[-3000:])
    shutil.rmtree(site, ignore_errors=True)
    if opt.get('video') and r.returncode == 0:
        j = json.loads((out / 'video.json').read_text())
        mp4 = out / 'open.mp4'
        if mp4.exists():
            mp4.rename(out / 'open.prev.mp4')
        ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
        subprocess.run([ff, '-v', 'error', '-y', '-framerate', str(j['fps']), '-i', str(out / 'video' / 'f%04d.png'), '-vf', 'scale=780:-2:flags=lanczos',
                        '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(mp4)], check=True)
        print('   ' + str(mp4))
    return r.returncode


def cmd_menus(pos, opt, chrome):
    """stanok.py menus tests/<slug> [--video 0] [--gates 0] [--photo 1] [--nav 1] [--navx 1 [--navs 2a,2b,2c,2d]] [--g7 0] [--g20 0] [--g12 0] [--g7frames all|0,1] [--fps 60] [--out report/menu-luch/final] —
    меню e2 «Стекло» (e2.0.68, одно меню по умолчанию; tools/stanok_menu.mjs): снимки iPhone 390×844 и 375×667, ru и hy — закрыто / открыто /
    касание / прокрутка / ночь / «О здании» / интерьер — и проверки (все пункты, в экране, ≤ 48 % высоты, без border/outline, ячейка у каждого
    значка и выбранная светлее, разделители и заголовки групп, прокрутка до последней кнопки, кнопки ≥ 44×44, подписи не обрезаны, панель у правого
    края, бумага под панелью, капля у края в закрытом виде, интерьер — погода неактивна) → OUT/board.jpg; ролик OUT/open.mp4 (7,2 с, 60 к/с) и
    покадровый лист OUT/open-sheet.jpg; G7 (все кадры), G20, G12 → OUT/gates.json (G12 судить только на Маке)."""
    if not chrome:
        raise SystemExit('menus: нужен Chrome')
    global RUN_TIMEOUT_S
    RUN_TIMEOUT_S = int(opt.get('run-timeout', 3000))
    bdir = pos[0].rstrip('/')
    out = Path(opt.get('out') or (ROOT / 'report' / 'menu-luch' / 'final'))
    out.mkdir(parents=True, exist_ok=True)
    site = Path(tempfile.mkdtemp(prefix='stanok-menu-'))
    page = build(bdir, site, quiet=True)
    base = ['node', str(ROOT / 'tools' / 'stanok_menu.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
    if opt.get('only'):      # --only 390-ru,390-hy — только эти виды (ширина-язык) в режиме shots
        base += ['--only', str(opt['only'])]
    code = 0
    if opt.get('shots', '1') != '0':
        r = run_node(base + ['--mode', 'shots'], 'MENU')
        print((r.stdout + r.stderr).strip()[-3000:])
        code |= r.returncode
        r = run_node(base + ['--mode', 'board'], 'MENU-board')
        print((r.stdout + r.stderr).strip()[-600:])
        code |= r.returncode
    if opt.get('video', '1') != '0':
        fps = str(opt.get('fps', 60))
        ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
        r = run_node(base + ['--mode', 'video', '--fps', fps], 'MENU-video')
        print((r.stdout + r.stderr).strip()[-600:])
        code |= r.returncode
        if r.returncode == 0:
            mp4 = out / 'open.mp4'
            if mp4.exists():
                mp4.rename(out / 'open.prev.mp4')
            subprocess.run([ff, '-v', 'error', '-y', '-framerate', fps, '-i', str(out / 'open' / 'f%04d.png'), '-vf', 'scale=780:-2:flags=lanczos',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', fps, '-movflags', '+faststart', str(mp4)], check=True)
            print('   ' + str(mp4))
            r = run_node(base + ['--mode', 'sheet', '--fps', fps], 'MENU-sheet')
            print((r.stdout + r.stderr).strip()[-600:])
            code |= r.returncode
    if opt.get('edges', '1') != '0':     # ролик нажатия у светового края (e2.0.70) → OUT/edges-tap.mp4
        fps = str(opt.get('fps', 60))
        ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
        r = run_node(base + ['--mode', 'edges', '--fps', fps], 'MENU-edges')
        print((r.stdout + r.stderr).strip()[-600:])
        code |= r.returncode
        if r.returncode == 0:
            subprocess.run([ff, '-v', 'error', '-y', '-framerate', fps, '-i', str(out / 'edges' / 'f%04d.png'), '-vf', 'scale=780:-2:flags=lanczos',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', fps, '-movflags', '+faststart', str(out / 'edges-tap.mp4')], check=True)
            print('   ' + str(out / 'edges-tap.mp4'))
    if opt.get('photo', '0') != '0':     # e2.0.90 «Фото»: ролик 390×844 (меню → значок → ручка туда-сюда → смах вниз) → OUT/photo-slider.mp4 + снимки ru/hy
        fps = str(opt.get('fps', 60))
        ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
        r = run_node(base + ['--mode', 'photo', '--fps', fps, '--langs', str(opt.get('langs', 'ru,hy'))], 'MENU-photo')
        print((r.stdout + r.stderr).strip()[-1500:])
        code |= r.returncode
        if (out / 'photo' / 'f0000.png').exists():
            subprocess.run([ff, '-v', 'error', '-y', '-framerate', fps, '-i', str(out / 'photo' / 'f%04d.png'), '-vf', 'scale=780:-2:flags=lanczos',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', fps, '-movflags', '+faststart', str(out / 'photo-slider.mp4')], check=True)
            print('   ' + str(out / 'photo-slider.mp4'))
    if opt.get('nav', '0') != '0':     # A19 (12.12): варианты 1|2|3 убраны из движка (e2.0.96) — навигация одна, «стеклянная капля» (--navx 1)
        print('СТОП --nav: варианты навигации 1|2|3 убраны из движка (e2.0.96, A19); ролик и снимки капли — --navx 1')
        code |= 1
    if opt.get('nav', '0') == 'old-variants':     # e2.0.91 навигация по кадрам, варианты ?nav=1|2|3 (только для истории; режим nav в stanok_menu.mjs теперь красный): ролики 390×844 → OUT/1.mp4 2.mp4 3.mp4 + снимки ru/hy → OUT/compare.jpg
        fps = str(opt.get('fps', 30))
        ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
        r = run_node(base + ['--mode', 'nav', '--fps', fps, '--langs', str(opt.get('langs', 'ru,hy'))], 'MENU-nav')
        print((r.stdout + r.stderr).strip()[-1500:])
        code |= r.returncode
        for v in '123':
            if (out / ('nav' + v) / 'f0000.png').exists():
                subprocess.run([ff, '-v', 'error', '-y', '-framerate', fps, '-i', str(out / ('nav' + v) / 'f%04d.png'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '18',
                                '-pix_fmt', 'yuv420p', '-r', fps, '-movflags', '+faststart', str(out / (v + '.mp4'))], check=True)
                print('   ' + str(out / (v + '.mp4')))
                if (out / (v + '.mp4')).stat().st_size > 0:     # кадры (≈ 1 ГБ PNG на вариант, с old-* прошлых прогонов) уже в mp4 — инструмент убирает своё (lessons §0, disk-1)
                    shutil.rmtree(out / ('nav' + v), ignore_errors=True)
        shots = ['nav1-ru', 'nav2-ru', 'nav3-ru-hint', 'nav3-ru', 'nav1-hy', 'nav2-hy', 'nav3-hy-hint', 'nav3-hy']
        if all((out / (s + '.png')).exists() for s in shots):     # лист сравнения: верхний ряд ru, нижний hy (1 · 2 · 3 подсказка · 3 полоска)
            args = [ff, '-v', 'error', '-y']
            for s in shots:
                args += ['-i', str(out / (s + '.png'))]
            subprocess.run(args + ['-filter_complex', '[0][1][2][3]hstack=4[a];[4][5][6][7]hstack=4[b];[a][b]vstack=2,scale=1640:-2', '-q:v', '3', str(out / 'compare.jpg')], check=True)
            print('   ' + str(out / 'compare.jpg'))
    if opt.get('navx', '0') != '0':    # e2.0.94 стрелки ?nav=2a|2b|2c|2d: ролики 390×844 → OUT/2a.mp4…2d.mp4 (кадры после mp4 убираются) + OUT/compare.jpg (4 колонки × день / ночь / затухла)
        fps = str(opt.get('fps', 30))
        ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
        vs = str(opt.get('navs', '2d')).split(',')     # A19: в движке только капля 2d
        r = run_node(base + ['--mode', 'navx', '--fps', fps, '--navs', ','.join(vs)], 'MENU-navx')
        print((r.stdout + r.stderr).strip()[-1500:])
        code |= r.returncode
        for v in vs:
            fd = out / ('nav' + v)
            if (fd / 'f0000.png').exists():
                subprocess.run([ff, '-v', 'error', '-y', '-framerate', fps, '-i', str(fd / 'f%04d.png'), '-vf', 'scale=780:-2:flags=lanczos', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18',
                                '-pix_fmt', 'yuv420p', '-r', fps, '-movflags', '+faststart', str(out / (v + '.mp4'))], check=True)
                print('   ' + str(out / (v + '.mp4')))
                if (out / (v + '.mp4')).stat().st_size > 0:     # кадры уже в mp4 — инструмент убирает своё (lessons §0, disk-1)
                    shutil.rmtree(fd, ignore_errors=True)
        rows = [('day', 'день'), ('night', 'ночь'), ('fade', 'затухла · 3,6 с')]
        if all((out / ('navx-%s-%s.png' % (v, rw))).exists() for v in vs for rw, _ in rows):
            from PIL import Image, ImageDraw, ImageFont
            def font(sz):
                for f in ('/System/Library/Fonts/Supplemental/Arial.ttf', '/System/Library/Fonts/Helvetica.ttc', '/Library/Fonts/Arial Unicode.ttf'):
                    if Path(f).exists():
                        return ImageFont.truetype(f, sz)
                return ImageFont.load_default()
            CW, CH, G, TOP, LEFT = 390, 844, 14, 56, 0
            sheet = Image.new('RGB', (LEFT + len(vs) * CW + (len(vs) + 1) * G, TOP + len(rows) * (CH + 40) + G), (24, 22, 20))
            dr, f1, f2 = ImageDraw.Draw(sheet), font(34), font(22)
            for ci, v in enumerate(vs):
                x = LEFT + G + ci * (CW + G)
                dr.text((x + 4, 12), v, fill=(255, 248, 236), font=f1)
                for ri, (rw, nm) in enumerate(rows):
                    y = TOP + ri * (CH + 40)
                    dr.text((x + 4, y + 8), nm, fill=(214, 204, 188), font=f2)
                    sheet.paste(Image.open(out / ('navx-%s-%s.png' % (v, rw))).convert('RGB').resize((CW, CH), Image.LANCZOS), (x, y + 40))
            sheet.save(out / 'compare.jpg', quality=88)
            print('   ' + str(out / 'compare.jpg'))
    if opt.get('gates', '1') != '0':
        g7f = opt.get('g7frames', 'all')
        p7 = g7_run(site, page, chrome, out / 'g7', frames=None if g7f == 'all' else g7f) if opt.get('g7', '1') != '0' else []
        p20 = g20_run(site, page, chrome, out / 'g20') if opt.get('g20', '1') != '0' else []
        p12, m12 = [], {}
        if opt.get('g12', '1') != '0':
            p12 = g12_run(site, page, chrome, out / 'g12')
            m12 = json.loads((out / 'g12' / 'g12.json').read_text(encoding='utf-8')).get('m', {}) if (out / 'g12' / 'g12.json').is_file() else {}
        gates = {'G7': p7, 'G20': p20, 'G12': p12, 'G12_open_ms': m12.get('panelOpenMs'), 'G12_close_ms': m12.get('panelCloseMs')}
        print('G7 %s · G20 %s · G12 %s (открытие %s мс, закрытие %s мс)' % ('зелёный' if not p7 else 'КРАСНЫЙ: ' + '; '.join(p7[:4]), 'зелёный' if not p20 else 'КРАСНЫЙ: ' + '; '.join(p20[:4]),
                                                                     'зелёный' if not p12 else 'КРАСНЫЙ: ' + '; '.join(p12), m12.get('panelOpenMs'), m12.get('panelCloseMs')))
        code |= 1 if (p12 or p7 or p20) else 0
        (out / 'gates.json').write_text(json.dumps(gates, ensure_ascii=False, indent=1), encoding='utf-8')
    shutil.rmtree(site, ignore_errors=True)
    return 1 if code else 0


def cmd_intro(pos, opt, chrome):
    """stanok.py intro tests/<slug> [--out report/intro] [--fps 60] [--v 1,2,3,4] [--video 0] [--timing 0] — приветствие вместо загрузки (e2.0.79, ?intro=1..4;
    tools/stanok_intro.mjs): снимки 390×844 ru/hy (OUT/V<n>-<lang>-<1..4>.png, лист OUT/board.jpg), замер времени до первого кадра и ухода — первый заход,
    повторный, касание (OUT/intro-timing.json), ролики первого и повторного захода OUT/V<n>-first.mp4, V<n>-repeat.mp4 (60 к/с) и OUT/compare.mp4 2×2
    (только при нескольких вариантах --v 1,2,3,4; с e2.0.83 вариант один). Код 1 — есть красное."""
    if not chrome:
        raise SystemExit('intro: нужен Chrome')
    global RUN_TIMEOUT_S
    RUN_TIMEOUT_S = int(opt.get('run-timeout', 3000))
    bdir = pos[0].rstrip('/')
    out = Path(opt.get('out') or (ROOT / 'report' / 'intro'))
    out.mkdir(parents=True, exist_ok=True)
    site = Path(tempfile.mkdtemp(prefix='stanok-intro-'))
    page = build(bdir, site, quiet=True)
    vs = opt.get('v', '1')
    base = ['node', str(ROOT / 'tools' / 'stanok_intro.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome, '--v', vs]
    if opt.get('lang'):     # e2.0.89: язык роликов (по умолчанию ru)
        base += ['--lang', opt['lang']]
    ff = shutil.which('ffmpeg', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', ''))
    enc = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    code = 0
    for mode in ('shots', 'timing', 'video'):
        if opt.get(mode, '1') == '0':
            continue
        r = run_node(base + ['--mode', mode, '--fps', str(opt.get('fps', 60))], 'INTRO-' + mode)
        print((r.stdout + r.stderr).strip()[-2500:])
        code |= r.returncode
        if mode == 'shots' and r.returncode in (0, 1):     # лист снимков: строки — вариант × язык, столбцы — 4 мига
            rows = [(v, l) for v in vs.split(',') for l in ('ru', 'hy')]
            ins, flt = [], []
            for i, (v, l) in enumerate(rows):
                for k in range(1, 5):
                    ins += ['-i', str(out / ('V%s-%s-%d.png' % (v, l, k)))]
            n = len(rows) * 4
            for i in range(n):
                flt.append('[%d:v]scale=260:-2[s%d]' % (i, i))
            lay = '|'.join('%d_%d' % (260 * (i % 4), 563 * (i // 4)) for i in range(n))
            flt.append(''.join('[s%d]' % i for i in range(n)) + 'xstack=inputs=%d:layout=%s:fill=white' % (n, lay))
            subprocess.run([ff, '-v', 'error', '-y'] + ins + ['-filter_complex', ';'.join(flt), '-frames:v', '1', '-q:v', '3', str(out / 'board.jpg')], check=True)
            print('   ' + str(out / 'board.jpg'))
        if mode == 'video' and r.returncode == 0:
            fps = str(opt.get('fps', 60))
            for v in vs.split(','):
                for kind in ('first', 'repeat'):
                    mp4 = out / ('V%s-%s.mp4' % (v, kind))
                    if mp4.exists():
                        mp4.rename(out / ('V%s-%s.prev.mp4' % (v, kind)))
                    subprocess.run([ff, '-v', 'error', '-y', '-framerate', fps, '-i', str(out / ('V%s-%s' % (v, kind)) / 'f%04d.png'), '-vf', 'scale=780:-2:flags=lanczos']
                                   + enc + ['-r', fps, str(mp4)], check=True)
                    print('   ' + str(mp4))
            if vs == '1,2,3,4':
                parts = []
                for kind in ('first', 'repeat'):
                    lens = [float(subprocess.run([shutil.which('ffprobe', path=str(ROOT / '_bin') + os.pathsep + os.environ.get('PATH', '')), '-v', 'error', '-show_entries',
                                                  'format=duration', '-of', 'csv=p=0', str(out / ('V%d-%s.mp4' % (v, kind)))], capture_output=True, text=True).stdout.strip() or 0)
                            for v in (1, 2, 3, 4)]
                    dur = max(lens) + 0.4
                    tmp = out / ('compare-%s.mp4' % kind)
                    flt = ';'.join('[%d:v]scale=390:-2,tpad=stop_mode=clone:stop_duration=%.2f[v%d]' % (i, dur - lens[i], i) for i in range(4))
                    flt += ';[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|390_0|0_844|390_844:fill=white,trim=duration=%.2f' % dur
                    subprocess.run([ff, '-v', 'error', '-y'] + sum([['-i', str(out / ('V%d-%s.mp4' % (v, kind)))] for v in (1, 2, 3, 4)], [])
                                   + ['-filter_complex', flt] + enc + ['-r', fps, str(tmp)], check=True)
                    parts.append(tmp)
                lst = out / 'compare.txt'
                lst.write_text(''.join("file '%s'\n" % p.name for p in parts), encoding='utf-8')
                cmp_ = out / 'compare.mp4'
                if cmp_.exists():
                    cmp_.rename(out / 'compare.prev.mp4')
                subprocess.run([ff, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(cmp_)], check=True)
                print('   ' + str(cmp_))
    shutil.rmtree(site, ignore_errors=True)
    return 1 if code else 0


LIGHT_CMDS = ('reap', 'status', 'init', 'vcmp', 'channel')     # лёгкие команды — без проверки места


PID_NAME = '.stanok-pid'


def pid_alive(pf):
    """В папке лежит номер процесса станка, и этот процесс жив?"""
    try:
        os.kill(int(Path(pf).read_text().strip()), 0)
        return True
    except (OSError, ValueError):
        return False


def sweep_stale_tmp(max_age_h=3):
    """Убирает ТОЛЬКО свои брошенные временные папки станка (stanok-*, chka-beta-e2-*, chka-live-e2-*) старше max_age_h часов:
    проверки с mkdtemp без --out их не удаляли. Живой прогон моложе. Возвращает (сколько папок, МБ)."""
    import time
    n, size = 0, 0
    for q in Path(tempfile.gettempdir()).glob('*'):
        if not q.name.startswith(TMP_PREFIXES) or not q.is_dir():
            continue
        try:
            if time.time() - q.stat().st_mtime < max_age_h * 3600:
                continue
            if pid_alive(q / PID_NAME):     # B31: живой check дольше 3 ч (Мак под нагрузкой) — его сайт не трогать, иначе соседний запуск станка
                continue                    # удалял страницу посреди прогона и гейты падали «страница не загрузилась»
            size += sum(f.stat().st_size for f in q.rglob('*') if f.is_file())
            shutil.rmtree(q, ignore_errors=True)
            n += 1
        except OSError:
            pass
    return n, size // 1048576


def need_space():
    """Текст СТОП, если на диске < MIN_FREE_GB; иначе ''."""
    try:
        free = shutil.disk_usage(tempfile.gettempdir()).free / 1024 ** 3
        free = min(free, shutil.disk_usage(ROOT).free / 1024 ** 3)
    except OSError:
        return ''
    if free < MIN_FREE_GB:
        return ('СТОП: мало места — свободно %.1f ГБ, нужно не меньше %d ГБ. Станок не запускаю, чтобы не упасть посреди работы. '
                'Освободи диск и запусти снова.' % (free, MIN_FREE_GB))
    return ''


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd not in LIGHT_CMDS:
        n, mb = sweep_stale_tmp()
        if n:
            print('уборка: убрано %d брошенных временных папок станка, %d МБ' % (n, mb))
        stop = need_space()
        if stop:
            print(stop, file=sys.stderr)
            return 8
    opt = {}
    pos = []
    i = 0
    while i < len(rest):
        if rest[i].startswith('--'):
            if rest[i] in ('--selftest', '--beta', '--dry-run', '--list', '--spare', '--force', '--raw', '--night-drawing', '--pingpong', '--remove', '--approx', '--new', '--replace'):
                opt[rest[i][2:]] = True
            else:
                opt[rest[i][2:]] = rest[i + 1]
                i += 1
        else:
            pos.append(rest[i])
        i += 1
    if cmd == 'reap':                                            # погасить сирот прошлых прогонов (headless Chrome, stanok_*.mjs с ppid 1)
        return reap()
    if cmd == 'check' and opt.get('story'):                      # гейт пакета здания (S1): stanok.py check --story <slug> [--selftest]
        return check_story(opt['story'], bool(opt.get('selftest')))
    if cmd == 'channel' and opt.get('verify'):                  # гейт готового пакета контента: stanok.py channel --verify content/raw/<slug>
        probs = stanok_actor.channel_check(opt['verify'])
        print('пакет контента %s %s%s' % (opt['verify'], 'КРАСНЫЙ' if probs else 'зелёный', ''.join('\n   - ' + q for q in probs[:20])))
        return 1 if probs else 0
    if not pos:
        raise SystemExit('нужна папка здания, например tests/pogos-petros')
    if cmd == 'clip':                                            # здесь аргумент — сырой ролик
        if 'out' not in opt:
            raise SystemExit('clip: stanok.py clip <ролик.mp4> --out файл.mp4 [--seg с0,с1] [--crop x,y,w,h]')
        print(json.dumps(stanok_actor.cut_clip(pos[0], opt['out'], _nums(opt['crop'], 4, '--crop') if opt.get('crop') else None,
                                               tuple(_nums(opt['seg'], 2, '--seg')) if opt.get('seg') else None), ensure_ascii=False))
        return 0
    if cmd == 'vcmp':
        if len(pos) < 2:
            raise SystemExit('vcmp: stanok.py vcmp <ролик А> <ролик Б>')
        return cmd_vcmp(pos[0], pos[1])
    if cmd in ('init', 'status'):                                # здесь аргумент — slug пакета buildings-next/<slug>
        slug = pos[0].strip('/').split('/')[-1]
        if cmd == 'init':
            stanok_pack.init(slug, force=bool(opt.get('force')), spare=bool(opt.get('spare')))
        else:
            stanok_pack.status(slug)
        return 0
    if cmd == 'panel':                                           # меню e2: снимки, погода, шторки → report/panel-weather/
        return cmd_panel(pos, opt, chrome_path(opt.get('chrome')))
    if cmd == 'hotspots':                                        # варианты точек-инфо ?hs=V1..V4 → report/hotspots/compare.jpg, V*.jpg, V*.mp4
        return cmd_hotspots(pos, opt, chrome_path(opt.get('chrome')))
    if cmd == 'menus':                                           # меню «Камера» → report/menu-final/board.jpg, open.mp4, open-sheet.jpg, gates.json
        return cmd_menus(pos, opt, chrome_path(opt.get('chrome')))
    if cmd == 'intro':                                           # приветствие ?intro=1..4 → report/intro/board.jpg, V*-first/repeat.mp4, compare.mp4, intro-timing.json
        return cmd_intro(pos, opt, chrome_path(opt.get('chrome')))
    if cmd == 'noon':                                            # полдень V4 на всех кадрах (+ дождь, снег, закат): здания[:кадры] → report/noon/v4-default.jpg
        return cmd_noon(pos, opt, chrome_path(opt.get('chrome')))
    if cmd == 'interior':                                        # лист интерьера: здания:кадры [--as-interior здание:кадр] → report/interior/sheet.jpg
        return cmd_interior(pos, opt, chrome_path(opt.get('chrome')))
    bdir = pos[0].rstrip('/') or '/'          # абсолютный путь (временная копия здания) остаётся абсолютным
    global RUN_TIMEOUT_S, GATE_TIMEOUT_S
    RUN_TIMEOUT_S = int(opt.get('run-timeout', RUN_TIMEOUT_S))        # --run-timeout С — один запуск node + Chrome
    GATE_TIMEOUT_S = int(opt.get('gate-timeout', GATE_TIMEOUT_S))     # --gate-timeout С — весь гейт
    chrome = None if opt.get('chrome') == 'none' else chrome_path(opt.get('chrome'))     # --chrome none — только гейты по файлам (Chrome под службой виснет)
    if cmd == 'migrate':
        migrate(bdir)
    elif cmd == 'tilt':                                          # e2.0.92: ролик наклона ±max + числа G23 (герой едет с местом)
        return cmd_tilt(bdir, opt)
    elif cmd == 'rec':                                           # e2.0.93: ролики кадров «до / после» (вход, наклон, состояния) — tools/stanok_rec.py
        import stanok_rec
        return stanok_rec.rec(bdir, opt, build, len(read_building(bdir)[0]['frames']), ensure_ffmpeg())
    elif cmd == 'build':
        if 'site' not in opt:
            raise SystemExit('нужен --site ПАПКА (копия сайта; в репозиторий страница e2 пока не собирается)')
        if opt.get('beta'):
            build(bdir, opt['site'], BETA_PAGE % bdir.split('/')[-1], eng_root='beta/')
        else:
            build(bdir, opt['site'], opt.get('page'))
    elif cmd == 'beta':
        return publish_beta_e2(bdir, dry=bool(opt.get('dry-run')))
    elif cmd == 'beta-status':                                   # что реально на бете e2 (страница есть? версия = e2/VERSION?) — после ЛЮБОЙ выкладки беты
        return beta_status(bdir, fetch=opt.get('fetch') != '0')
    elif cmd == 'live':
        return publish_live_e2(bdir, dry=bool(opt.get('dry-run')), message=opt.get('message'), new=bool(opt.get('new')))
    elif cmd == 'check':
        gates = opt.get('gate', 'G1,G2,G3,G5,G6,G7,G8,G9,G10,G12,G13,G14,G15,G16,G17,G18,G19,G20,G21,G22,G23,G24,G25').split(',')
        return check(bdir, gates, chrome, bool(opt.get('selftest')), opt.get('frames'), opt.get('out'), opt.get('e1site'))
    elif cmd == 'parity':
        return parity(bdir, opt.get('out', tempfile.mkdtemp(prefix='stanok-parity-')), chrome, opt.get('frames'), opt.get('states', 'day,sunset,night,rain,snow'),
                      float(opt['delta']) if 'delta' in opt else None, float(opt['share']) if 'share' in opt else None, opt.get('tilts', 'L,C,R'),
                      sky=opt.get('sky') == '1', settle=opt.get('settle'))
    elif cmd == 'showcmp':
        return show_parity(bdir, opt.get('out', tempfile.mkdtemp(prefix='stanok-show-')), chrome, opt.get('frames'))
    elif cmd == 'intake':
        if len(pos) < 4:
            raise SystemExit('intake: stanok.py intake <здание> <кадр> day|bg|night|sunset|snow <файл>')
        stanok_layers.intake(bdir, pos[1], pos[2], pos[3], opt.get('work'))
    elif cmd == 'layers':
        reps = stanok_layers.layers(bdir, pos[1] if len(pos) > 1 else None, opt.get('work'), opt.get('models'))
        return 1 if any(r.get('g9') or r.get('g2') for r in reps) else 0
    elif cmd == 'perf':
        if not chrome:
            raise SystemExit('perf: нужен Chrome с GPU (только Мак: в облачной VM fps не меряется — G4, docs/STANOK.md §5.3)')
        site = Path(tempfile.mkdtemp(prefix='stanok-perf-'))
        page = build(bdir, site, quiet=True)
        out = Path(opt.get('out') or (ROOT / bdir / 'report' / 'perf_a_snow.md'))
        args = ['node', str(ROOT / 'tools' / 'stanok_perf.mjs'), '--site', str(site), '--page', page, '--out', str(out), '--chrome', chrome]
        for k in ('frame', 'wx', 'cpu', 'secs'):
            if opt.get(k):
                args += ['--' + k, str(opt[k])]
        r = subprocess.run(args)
        print('таблица: %s' % out)
        return r.returncode
    elif cmd == 'sheet':
        if not chrome:
            raise SystemExit('sheet: нужен Chrome (в VM Мака его нет — облако или Терминал Мака)')
        site = Path(tempfile.mkdtemp(prefix='stanok-sheet-'))
        out = Path(opt.get('out') or (ROOT / bdir / 'report'))
        probs = g7_run(site, build(bdir, site, quiet=True), chrome, out, opt.get('frames'))
        print('листы 5 кнопок: %s (sheet_<кадр>.jpg)%s' % (out, ''.join('\n   - ' + q for q in probs[:12])))
        return 1 if probs else 0
    elif cmd == 'crop':
        if len(pos) < 2 or 'box' not in opt or 'out' not in opt:
            raise SystemExit('crop: stanok.py crop <здание> <кадр> --box u0,v0,u1,v1 --out файл.png [--version day|night|sunset]')
        print(json.dumps(stanok_insert.crop(bdir, pos[1], stanok_insert.parse_box(opt['box'], _of(opt)), opt['out'], opt.get('version', 'day'), opt.get('work')), ensure_ascii=False))
    elif cmd == 'insert':
        return cmd_insert(bdir, pos, opt)
    elif cmd == 'actor':
        return cmd_actor(bdir, pos, opt)
    elif cmd == 'actor-cut':                                     # вариант героя из его же ролика, вне keep — кадр 0 (старик без голубей ночью)
        if len(pos) < 2 or not all(opt.get(k) for k in ('from', 'keep', 'name', 'slot', 'id')):
            raise SystemExit('actor-cut: stanok.py actor-cut <здание> <кадр> --id <герой> --from <вариант> --keep u0,v0,u1,v1 --name vid_… --slot night|day|… [--dry-run]')
        stanok_actor.actor_cut(bdir, pos[1], opt['from'], _nums(opt['keep'], 4, '--keep'), opt['name'], opt['slot'], opt['id'], dry=bool(opt.get('dry-run')))
    elif cmd == 'slim':                                          # e2.0.109: ролик героя в frames/ — mp4 не крупнее --max-kb (кучер Никольского 660–730 КБ)
        if len(pos) < 2:
            raise SystemExit('slim: stanok.py slim <здание> <vid_…>[,<vid_…>] [--max-kb 360] [--crf 26] [--key-s с] [--dry-run]')
        stanok_actor.slim(bdir, pos[1].split(','), max_kb=int(opt.get('max-kb', 360)), crf=int(opt.get('crf', 26)), key_s=float(opt['key-s']) if opt.get('key-s') else None, dry=bool(opt.get('dry-run')))
    elif cmd == 'ends':                                          # e2.0.45: конец движения у каждого ролика героя (variant.end) — тихий хвост не держит героя рисунком
        stanok_actor.ends(bdir, dry=bool(opt.get('dry-run')))
    elif cmd == 'show':
        return cmd_show(bdir, pos, opt)
    elif cmd == 'config':
        if len(pos) < 2:
            raise SystemExit('config: stanok.py config <здание> get|set|unset <путь> [значение] | check')
        stanok_actor.config(bdir, pos[1], pos[2] if len(pos) > 2 else None, pos[3] if len(pos) > 3 else None, dry=bool(opt.get('dry-run')))
    elif cmd == 'channel':
        stanok_actor.channel(bdir, opt.get('out'), opt['frames'].split(',') if opt.get('frames') else None, dry=bool(opt.get('dry-run')))
    elif cmd == 'original':
        return cmd_original(bdir, pos, opt)
    elif cmd == 'originals':
        return cmd_originals(bdir, opt)
    elif cmd == 'replay':
        stanok_insert.replay(bdir, opt['frames'].split(',') if opt.get('frames') else None, opt.get('work'))
    elif cmd == 'ref':
        print(build_ref(bdir, opt['site']))
    else:
        raise SystemExit('неизвестная команда %s (есть: %s)' % (cmd, COMMANDS))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
