#!/usr/bin/env python3
"""Сборка ролика с ffmpeg из _bin: python3 tools/build_video.py content/scenes/<имя>.json [доп. ключи]

Перед сборкой — проверка по закону роликов (_private/content-calendar.md, решение Нарека 25.11). Сцена обязана иметь
  "meta": {"release": "r6", "format": "01", "hook_type": "помнишь?", "hook_text": "Լենինի արձանը հիշո՞ւմ ես"}
и сборка ПАДАЕТ (код 3), если формат или тип вопроса не те, что в строке rN календаря; формат — как у одного из двух
прошлых роликов; тип вопроса — как у прошлого; hook_text — не вопрос, или его не видно и не слышно в первые 1,5 с.
Прошлые ролики — _private/content-stats.md (tools/video_log.py); после удачной сборки строка ролика пишется туда сама.
Три правила (25.11), каждое — красная сборка с причиной:
  1 финал: последние ~3 с — девиз «Չկա, բայց կա» (голос vo шага и текст плана), затем отдельный экран chka.am (код 3);
  2 читаемость: текст подписи (tpos) не пересекает рамку картинки (box) — по геометрии сцены, плашки в шаблоне нет (код 3);
  3 пустота: пустой бумаги > 1/3 кадра дольше 1 с — по кадрам готового mp4, в сообщении секунда (код 6); экран chka.am в конце — исключение.
  --empty-check <mp4> [сцена.json] — только правило 3. Прямой запуск content/remotion/build.mjs тоже гонит закон (build_video.py --gate-only).
  --gate-only — только проверка, без сборки. Обхода у проверки нет: красное — править сцену, не проверку.

ОБЛОЖКА (решение 25.11: на Pinterest обложкой ушёл лист кадров проверки — красные полосы):
  перед рендером сборщик делает content/out/<имя>-cover.jpg 1080×1920 — рисунок здания в паспарту с мягкой тенью на бумаге
  в клетку, крупно вопрос meta.hook_text шрифтом сайта (Chka Serif), всё важное — в безопасной зоне TikTok и в обрезке
  сетки Instagram 3:4; без служебных пометок. Первый кадр ролика = эта обложка (держится 0,3 с, потом растворяется в
  движение; голос и подписи идут по своим временам). После сборки сверяется: первый кадр mp4 ≈ обложка, иначе код 5.
  Рисунок обложки: meta.cover_src (repo:…) или первый рисунок планов (не *_bg); meta.cover_crop [x0, y0, x1, y1] в долях.
  --cover-only <сцена> — только обложка (без meta — release и вопрос из строки календаря по имени g-rN).
  --publish-check content/out/<имя>.mp4 — проверка перед публикацией (код 4): есть <имя>-cover.jpg 1080×1920, первый
    кадр ролика = обложка; обложкой не может быть файл с sheet / check / tiktok / zoom / still в имени; голос проверен (ниже).

ГОЛОС (26.11, r6: «голос местами ускоряется», «девиз звучит два раза»): после рендера — content/remotion/voice_natural.py
  по итоговому миксу mp4 против исходного content/vo/<имя>.mp3: темп = 1,000 (сдвиг кусков ≤ 25 мс — паузы не резаны),
  одни и те же слова не звучат дважды, речь не обрезана концом ролика, лишней речи нет. Итог — content/out/<имя>-voice.json
  (с отпечатком mp4); красное — код 7. --publish-check без зелёного -voice.json того же mp4 — код 4.
  --voice-check content/scenes/<имя>.json — только эта проверка по готовому mp4.

БЕЗ ГОЛОСА (07.12, r18 — загадка zagadka-01): "voice": "none" — законный режим только для ЗАГАДКИ: meta.format 06 и в строке rN
  календаря (колонка «Здание») слова «без голоса» — их ставит советник. Иначе красное (код 3). В этом режиме:
  · вопрос первой секунды — только виден (крупный текст первого плана), «слышно» не проверяется — голоса нет;
  · финал без девиза голосом: последний план в последних ~3 с, ≥ 1 с, на экране знак «Չկա» (logo content/brand/… или «Չկա»
    в тексте) И chka.am; голоса на самом деле нет (нет блока vo в сцене и файла content/vo/<имя>.mp3|wav|m4a);
  · проверка голоса пишет <имя>-voice.json с "voice": "none" (зелёный только если голоса нет и в миксе голос не стоял);
  · --publish-check: подпись поста <имя>-caption.txt обязана быть и содержать «Չկա» и chka.am (код 4).
  Все остальные проверки (вопрос виден, читаемость, начало, картинки, стиль, текст, рамки, пустота, обложка) — те же.

V2 (07.12, docs/VIDEO-V2.md; решение Нарека: шаблон из шагов, голос-факты и «Семейный архив» исчерпаны): сцена с "v2": "A"|"B"|"C"
  проверяется gate_v2 (строка rN календаря, формат ≠ двух прошлых, тип вопроса ≠ прошлого — только если оба вопросы; запреты V2:
  нет family_ask / ask / подсказок; голос — блоком vo с файлом (с 09.12, решение Нарека 08.12); правило 16; у каждого плана — год и файл из пула архива или кадр станка) и собирается
  content/remotion/v2/build_v2.py (без Remotion). Проверки качества — там же (<имя>-v2.json: 1080×1920, 60 к/с, 12–25 с,
  −20 ± 1 LUFS (с голосом −14), пик ≤ −1,8 dBFS, резкость, текст в безопасной зоне TikTok); обложка = первый кадр — здесь. Требования старого
  шаблона (story-шаги, девиз голосом, 6 типов начала, стиль по 5 осям, R1–R32, пустота бумаги) к V2 не применяются.
"""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import video_log as vl
import studio_law as sl   # A11 (12.12): закон студийного монтажа, docs/STUDIO.md
import layouts as lay     # A16 (12.12): раскладки кадра table / kinetic / split

HOOK_SEC = 1.5
HS = '1,5'  # для сообщений
NO_VIDEO = ('--check', '--rhythm', '--still', '--dry', '--frames', '--gate-only', '--voice-check')  # режимы, после которых ролика в журнал нет
NO_SCENE = ('--silences', '--measure')  # служебные замеры без сценария


def plan_text(p):
    """Весь текст плана на экране: text + у наклейки-комментария вопрос музея comment.q (09.12, r24: слова зрителя —
    дословно в text, вопрос музея к ним — своя бумажная плашка под наклейкой, Plans.tsx)."""
    acc = [str(p['text'])] if p.get('text') else []
    c = p.get('comment') if p.get('key') == 'open' and p.get('open') == 'comment' else None
    if isinstance(c, dict) and str(c.get('q') or '').strip():
        acc.append(str(c['q']))
    return ' '.join(acc)


def _plans_text(S, until):
    t, acc = 0.0, []
    for p in S.get('plans') or []:
        if t < until and plan_text(p):
            acc.append(plan_text(p))
        t += float(p.get('dur') or 0)
    return ' '.join(acc)


SILENT_FMT = '06'            # без голоса — только загадка (content/formats/06-zagadka.md)
SILENT_MARK = 'без голоса'   # слова в строке rN календаря: советник разрешил ролик без голоса
VOICE_EXT = ('mp3', 'wav', 'm4a')


def silent(S):
    """Сцена объявила ролик без голоса ("voice": "none")."""
    return str(S.get('voice') or '').strip().lower() == 'none'


def voice_files(name):
    return [ROOT / 'content/vo' / f'{name}.{e}' for e in VOICE_EXT if (ROOT / 'content/vo' / f'{name}.{e}').exists()]


def law_silent(S, row):
    """voice:none — законно только у загадки (формат 06) и только если строка календаря говорит «без голоса»; голоса нет на деле."""
    if not silent(S):
        return []
    err, m = [], S.get('meta') or {}
    if str(m.get('format') or '').strip() != SILENT_FMT:
        err.append(f'"voice": "none" — без голоса можно только загадку (формат {SILENT_FMT}), а meta.format «{m.get("format")}»')
    if SILENT_MARK not in str(row.get('building') or '').lower():
        err.append(f'"voice": "none" — в строке {row.get("release")} календаря нет слов «{SILENT_MARK}»: ролик без голоса разрешает только строка календаря')
    if S.get('vo'):
        err.append('"voice": "none", а в сцене блок "vo" — голос или есть, или нет')
    name = S.get('name') or ''
    for f in voice_files(name):
        err.append(f'"voice": "none", а голос лежит: {f.relative_to(ROOT)} — убрать "voice": "none" (ролик с голосом) или голос не ставить')
    return err


def hook_seen_heard(S, hook):
    """Ошибки «вопрос не виден / не слышен в первые 1,5 с» (как build.mjs ставит подписи и голос).
    Без голоса ("voice": "none", загадка) — только «виден»: слышать нечего."""
    err, h = [], vl.norm(hook)
    steps = (S.get('story') or {}).get('steps') or []
    if not steps:
        return [f'в сцене нет story.steps — нечем проверить, что вопрос звучит и виден в первые {HS} с']
    v3 = bool(S.get('plans'))
    # видно: v3 — текст планов, которые начались до 1,5 с; старые сцены — подписи шагов (вход +0,08 с)
    lead = ((S.get('story') or {}).get('caption') or {}).get('lead', 0.08)
    seen = _plans_text(S, HOOK_SEC) if v3 else ' '.join(str(s.get('caption') or '') for s in steps if float(s.get('at', 0)) + lead < HOOK_SEC)
    if h not in vl.norm(seen):
        err.append(f'вопрос не виден в первые {HS} с: на экране «{seen.strip() or "пусто"}», а hook_text «{hook}» '
                   f'(крупный текст первого плана{"" if v3 else " / подпись первого шага"} должен содержать hook_text целиком)')
    if silent(S):
        return err
    # слышно: v3 — голос одним куском с vo.at; старые — фраза шага с at + vo.lead
    vo = S.get('vo') or {}
    early = [s for s in steps if float(s.get('at', 0)) + (float(vo.get('at', 0.05)) if v3 else float(s.get('vo_lead', vo.get('lead', 0.25)))) < HOOK_SEC]
    said = ' '.join(f"{s.get('vo') or ''} {s.get('vo_say') or ''}" for s in early)
    if v3 and float(vo.get('at', 0.05)) >= HOOK_SEC:
        err.append(f'голос начинается на {vo.get("at")} с — вопрос не звучит в первые {HS} с (vo.at)')
    elif h not in vl.norm(said):
        first = (steps[0].get('vo') or '').strip()
        err.append(f'вопрос не звучит в первые {HS} с: первая фраза голоса «{first or "нет"}», а hook_text «{hook}» '
                   '(фраза vo шага, который начинается до 1,5 с, должна содержать hook_text целиком)')
    return err


# ---------- ЗАКОН НАЧАЛА (Нарек 10.12, r26): первая секунда — КРЮЧОК, вопрос — редкий тип; в конце голосом не спрашиваем ----------
COMMENT_CALL = ('քոմենթ', 'մեկնաբանություն', 'գրիր', 'գրեք', 'կոմենտ', 'коммент', 'comment')
FIRST_PERSON_WORDS = {'ես', 'իմ', 'ինձ', 'ինձնից', 'եմ', 'էի', 'ինքս'}      # «я», «мой», «мне», связка «есть/был» 1-го лица
FIRST_PERSON_END = ('եցի', 'ացի', 'վեցի')                                # прошедшее 1-го лица: «կանգնեցի», «սպասեցի»


def first_person(text):
    words = vl.norm(text).split()
    return any(w in FIRST_PERSON_WORDS or w.endswith(FIRST_PERSON_END) for w in words)
HOOK_AUDIO_EXT = ('.mp3', '.wav', '.m4a')


def voice_phrases(S):
    """Фразы голоса по порядку: V2 — строка с [pause] из content/vo/<имя>.txt (как читает vo_eleven.py); шаблон — story.steps[].vo."""
    name = S.get('name') or ''
    vt = str((S.get('vo') or {}).get('text') or '')       # путь к тексту голоса в сцене (иначе content/vo/<имя>.txt)
    txt = Path(vt) if vt.startswith('/') else ROOT / (vt or f'content/vo/{name}.txt')
    if S.get('v2') and txt.exists():
        lines = [l for l in txt.read_text(encoding='utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')]
        one = [l for l in lines if '[pause]' in l]
        if one:
            return [p.strip() for p in one[-1].split('[pause]') if p.strip()]
        return [l.strip() for l in lines]
    return [str(s.get('vo_say') or s.get('vo') or '').strip() for s in (S.get('story') or {}).get('steps') or [] if s.get('vo') or s.get('vo_say')]


def hook_law_on(S):
    return release_num(S) >= vl.HOOK_LAW_FROM


def past_form(r):
    """Форма вопроса прошлого ролика: старый тип вопроса (до r26) → его слово; «вопрос» → meta.hook_text его сцены."""
    t = str(r.get('тип вопроса') or '').strip()
    if t in vl.FORM_OF_TYPE:
        return vl.FORM_OF_TYPE[t]
    f = ROOT / 'content/scenes' / (str(r.get('файл') or '') + '.json')
    if f.exists():
        try:
            return vl.hook_form((json.loads(f.read_text(encoding='utf-8')).get('meta') or {}).get('hook_text'))
        except Exception:
            return None
    return None


def law_hook(S, past, kind, hook):
    """С r26: тип крючка из HOOK_KINDS; ≠ двум прошлым роликам (кроме «вопроса»); у «вопроса» форма не повторяется в 3 роликах подряд (17.12); у каждого типа свой признак;
    финального вопроса и «пиши в комментариях» в голосе и на экране нет (зов — только в подписи поста)."""
    err = []
    if kind not in vl.HOOK_KINDS:
        return [f'закон начала: meta.hook_type «{kind}» — тип крючка один из: {" / ".join(vl.HOOK_KINDS)} (docs/VIDEO-V2.md §9)']
    if kind != vl.HOOK_Q:     # для вопроса тип может идти подряд — повторяться не должна ФОРМА вопроса (ниже)
        for r in past[-2:]:
            if vl.hook_class(r['тип вопроса']) == kind:
                err.append(f'закон начала: крючок «{kind}» — как у ролика {r["дата"]} {r["файл"]} ({r["ролик"]}); тип ≠ двум прошлым')
    q = vl.is_question(hook)
    if kind == vl.HOOK_Q:
        # решение советника 17.12 20:08 (вместо «не чаще 1 из 5»): форма вопроса не повторяется в 3 роликах подряд
        form = vl.hook_form(hook)
        for r in past[-2:]:
            if vl.hook_class(r['тип вопроса']) == vl.HOOK_Q and form and past_form(r) == form:
                err.append(f'закон начала: форма вопроса «{form}» — как у ролика {r["дата"]} {r["файл"]}; одна форма не повторяется в 3 роликах подряд '
                           '(Գիտե՞ս / Ո՞վ / Ինչո՞ւ / Կգուշակե՞ս …)')
        if not q:
            err.append(f'закон начала: крючок «вопрос», а hook_text «{hook}» — не вопрос')
    elif q:
        err.append(f'закон начала: hook_text «{hook}» — вопрос, а тип «{kind}»: вопрос — отдельный редкий тип, не маскировать')
    m = S.get('meta') or {}
    phrases = voice_phrases(S)
    vo_at = float((S.get('vo') or {}).get('at', 0.05)) if S.get('vo') else None
    if S.get('v2'):
        sh0 = (S.get('shots') or [{}])[0]
        seen = ' '.join(str(sh0.get(x) or '') for x in ('cap', 'sub')) if float(sh0.get('cap_at', 0.1)) <= HOOK_SEC else ''
        seen += ' ' + ' '.join(str(x) for x in (SETPIECES().get(sh0.get('setpiece'), {}).get('hook_words') or [])) if sh0.get('setpiece') else ''
        seen += ' ' + ' '.join(tx for at, tx in lay.texts(sh0) if at <= HOOK_SEC) if lay.name_of(sh0) else ''
    else:
        seen = _plans_text(S, HOOK_SEC) if S.get('plans') else ''
    heard = phrases[0] if phrases and vo_at is not None and vo_at < HOOK_SEC else ''
    if kind == 'звук эпохи':
        ha = m.get('hook_audio') or {}
        f = str(ha.get('file') or '')
        layers = [str(l.get('file') or '') for l in (S.get('audio') or {}).get('layers') or []]
        if not f or not f.endswith(HOOK_AUDIO_EXT) or not (ROOT / f).exists():
            err.append(f'закон начала: крючок «звук эпохи» — meta.hook_audio.file (звук объявления/радио, mp3/wav) не найден: «{f or "нет"}»')
        elif f not in layers:
            err.append(f'закон начала: звук крючка {f} не в audio.layers — его не слышно в ролике')
        if float(ha.get('at', 9)) > HOOK_SEC:
            err.append(f'закон начала: звук крючка начинается на {ha.get("at")} с — нужно ≤ {HS} с')
        if len(str(ha.get('what') or '').split()) < 3:
            err.append('закон начала: meta.hook_audio.what — чей это звук и откуда (синтез/своя запись), ≥ 3 слов: чужих записей нет')
    elif kind == 'тишина и слово':
        if len(vl.norm(hook).split()) > 2:
            err.append(f'закон начала: «тишина и слово» — одно-два слова, а hook_text «{hook}»')
        if vl.norm(hook) not in vl.norm(seen):
            err.append(f'закон начала: крючок «{hook}» не виден в первые {HS} с')
        if vo_at is not None and vo_at < 0.6:
            err.append(f'закон начала: «тишина и слово» — голос с {vo_at} с, тишины нет (vo.at ≥ 0,6)')
    else:
        if vl.norm(hook) not in vl.norm(seen) and vl.norm(hook) not in vl.norm(heard):
            err.append(f'закон начала: крючок «{hook}» не виден и не слышен в первые {HS} с (подпись первого плана или первая фраза голоса)')
        if kind == 'цитата документа' and len(str(m.get('hook_source') or '').split()) < 2:
            err.append('закон начала: «цитата документа» — meta.hook_source: какой документ/газета и где лежит копия')
        if kind == 'от лица места' and not first_person(hook):
            err.append(f'закон начала: «от лица места» — здание говорит «я», а в hook_text «{hook}» первого лица нет')
    # конец: последний вопрос голосом и зов в комментарии — нет (решение Нарека 10.12: «детские вопросы в начале и в конце»)
    if phrases and vl.is_question(phrases[-1]):
        err.append(f'закон начала: последняя фраза голоса — вопрос «{phrases[-1]}»; финал — утверждение (вопрос — только в подписи поста)')
    said = ' '.join(phrases).lower()
    shown = ' '.join(str(x) for x in (_v2_texts(S)[2:] if S.get('v2') else [plan_text(p) for p in S.get('plans') or []])).lower()
    for w in COMMENT_CALL:
        if w in said:
            err.append(f'закон начала: «{w}» в голосе — зов в комментарии только в подписи поста')
        if w in shown:
            err.append(f'закон начала: «{w}» на экране — зов в комментарии только в подписи поста')
    return err


# ---------- НОМЕРА (set pieces, Нарек 10.12 21:46: «просто текст и карусель фото»): 2–3 своих номера у каждого ролика V2 с r26 ----------
SETPIECES_JSON = ROOT / 'content/remotion/setpieces.json'
SP_MIN, SP_MAX = 2, 3


def SETPIECES(path=None):
    p = Path(path or os.environ.get('CHKA_SETPIECES') or SETPIECES_JSON)
    try:
        return json.loads(p.read_text(encoding='utf-8')).get('setpieces') or {}
    except (FileNotFoundError, ValueError):
        return {}


def _sp_code(reg, sid):
    """Код номера без пробелов и комментариев: у копии под новым именем он тот же (сравнение по функции компонента)."""
    e = reg.get(sid) or {}
    f = ROOT / str(e.get('file') or '')
    if not f.is_file():
        return None
    src = f.read_text(encoding='utf-8')
    comp = str(e.get('component') or '')
    if comp:   # один файл на ролик — сравнивается тело компонента номера
        m = re.search(r'export const ' + re.escape(comp) + r'\b.*?(?=\nexport const |\Z)', src, re.S)
        src = m.group(0).split('=', 1)[-1] if m else src
    src = re.sub(r'//[^\n]*|/\*.*?\*/', '', src, flags=re.S)
    return re.sub(r'\s+', '', src)


def law_setpieces(S, reg=None):
    """С r26 (V2): у ролика 2–3 номера; каждый — в реестре и принадлежит этому ролику; в ролике не повторяется; код не копия чужого."""
    reg = SETPIECES() if reg is None else reg
    name = S.get('name') or ''
    ids = [str(d['setpiece']) for d in S.get('shots') or [] if d.get('setpiece')]
    err = []
    if not SP_MIN <= len(ids) <= SP_MAX:
        err.append(f'номера: в ролике {len(ids)} номер(ов) — нужно {SP_MIN}–{SP_MAX} своих анимаций под эту историю (docs/VIDEO-V2.md §10); фото — только между ними')
    for sid in sorted(set(i for i in ids if ids.count(i) > 1)):
        err.append(f'номера: «{sid}» стоит в ролике {ids.count(sid)} раза — повтор номера')
    for sid in dict.fromkeys(ids):
        e = reg.get(sid)
        if not e:
            err.append(f'номера: «{sid}» нет в реестре content/remotion/setpieces.json')
            continue
        if e.get('scene') != name:
            err.append(f'номера: «{sid}» — номер ролика {e.get("scene")}, повтор чужого номера (сделать свой под эту историю)')
        if not e.get('composition') or not (ROOT / str(e.get('file') or '')).is_file():
            err.append(f'номера: у «{sid}» нет composition/file в реестре')
        if len(str(e.get('what') or '').split()) < 5:
            err.append(f'номера: у «{sid}» в реестре нет описания what (что происходит, ≥ 5 слов)')
        code = _sp_code(reg, sid)
        for other, oe in reg.items():
            if other != sid and oe.get('scene') != name and code and _sp_code(reg, other) == code:
                err.append(f'номера: код «{sid}» = код «{other}» ролика {oe.get("scene")} — копия чужого номера под новым именем')
    return err


# ---------- СЛОЙ ДЕТАЛЕЙ (решение Нарека 11.12, с r27): «ни одного плана „просто картинка“» ----------
DETAILS_FROM = 27
DETAIL_KINDS = ('ring', 'label', 'dim', 'counter', 'type')   # = build_v2.DETAIL_KINDS (что умеет рисовать сборщик)
DETAIL_NEED = {'ring': ('box',), 'label': ('text', 'point'), 'dim': ('boxes',), 'counter': ('from', 'to'), 'type': ('text',)}
# слой kit (A6, content/remotion/src/kit/Overlay.tsx) на фото — тоже деталь: обвод, стрелка, выноска, иконка, плашка (засвет — не деталь)
KIT_NEED = {'circle': ('box',), 'arrow': ('from', 'to'), 'callout': ('point', 'label', 'text'), 'icon': ('name', 'x', 'y'),
            'lowerthird': ('year', 'place'), 'flash': ()}


def law_layouts(S):
    """A16: план-раскладка — props верные и все картинки настоящие и лежат в репозитории (рисунки Gemini / фото; кодом не рисуем)."""
    err = []
    for i, d in enumerate(S.get('shots') or [], 1):
        if not lay.name_of(d):
            continue
        err += [f'план {i}: {e}' for e in lay.validate(d)]
        for src in lay.images(d):
            if re.match(r'^(https?:|data:)', str(src)):
                err.append(f'план {i}: картинка «{str(src)[:40]}» — не файл репозитория (раскладка берёт только свои картинки: work/…, content/…)')
            elif not (ROOT / str(src)).is_file():
                err.append(f'план {i}: файла {src} нет')
    return err


def law_details(S):
    """С r27 (V2): у каждого плана-фото (не номера) свой слой деталей "details" — текст по смыслу, обвод, линия, гаснущие окна,
    счётчик; голое фото с наездом и подписью — красное. Деталь должна появиться в первой половине плана, чтобы её успели увидеть."""
    if release_num(S) < DETAILS_FROM:
        return []
    err = []
    for i, d in enumerate(S.get('shots') or [], 1):
        if d.get('setpiece') or lay.name_of(d):   # номер и раскладка (A16) сами — слой событий; их детали — props
            continue
        dets = d.get('details') or []
        kits = d.get('kit') or []
        for j, x in enumerate(kits, 1):
            k = x.get('el')
            if k not in KIT_NEED:
                err.append(f'план {i}: kit {j} «{k}» — вид один из {", ".join(KIT_NEED)}')
                continue
            miss = [f for f in KIT_NEED[k] if x.get(f) in (None, '', [])]
            if miss:
                err.append(f'план {i}: kit {j} ({k}) без {", ".join(miss)}')
        kits = [x for x in kits if x.get('el') in KIT_NEED and x.get('el') != 'flash']
        if not dets and kits:
            dur = float(d.get('dur') or 0)
            first = min(float(x.get('at', 0.2)) for x in kits)
            if dur and first > dur / 2:
                err.append(f'план {i}: первый элемент kit на {first} с из {dur} — позже половины плана, его не успеют увидеть')
            continue
        if not dets:
            err.append(f'план {i}: фото без слоя деталей — «просто картинка» (решение Нарека 11.12): нужен "details" '
                       f'[{{"kind": {"|".join(DETAIL_KINDS)}, "at", …}}] — текст по смыслу, деталь, линия (docs/VIDEO-V2.md §11)')
            continue
        dur = float(d.get('dur') or 0)
        for j, x in enumerate(dets, 1):
            k = x.get('kind')
            if k not in DETAIL_KINDS:
                err.append(f'план {i}: деталь {j} «{k}» — вид один из {", ".join(DETAIL_KINDS)}')
                continue
            miss = [f for f in DETAIL_NEED[k] if x.get(f) in (None, '', [])]
            if miss:
                err.append(f'план {i}: деталь {j} ({k}) без {", ".join(miss)}')
        first = min(float(x.get('at', 0.2)) for x in dets)
        if dur and first > dur / 2:
            err.append(f'план {i}: первая деталь на {first} с из {dur} — позже половины плана, её не успеют увидеть')
    return err


# ---------- ЗВУК (A7, 11.12, с r28): свой звук на каждое событие, без шипения и свиста, не один на всё (docs/VIDEO-V2.md §12) ----------
SOUND_FROM = 28
SOUND_BAN = re.compile(r'whoosh|swoosh|swish|whistle|свист', re.I)
SOUND_HISS, SOUND_HISS_LEN, SOUND_ATTACK, SOUND_BED = 0.5, 0.3, 0.15, 1.0   # пороги — как R23 шаблона (rhythm.mjs): не ослаблять
SOUND_MAX_DB, SOUND_MUSIC_VO_DB, SOUND_SAME_SHARE = -6.0, -8.0, 0.5
SOUND_AMB_DB = -24          # M2 (11.12): атмосфера (audio.amb) не громче — фон едва слышен
_SFX_PROBE = {}


def sfx_probe(files):
    """Замер content/remotion/sfx_check.py (attack, hiss, loud) с кешем; файл, который не читается — {'error'}."""
    need = [f for f in files if f not in _SFX_PROBE]
    if need:
        r = subprocess.run([sys.executable, str(ROOT / 'content/remotion/sfx_check.py')] + [str(ROOT / f) for f in need],
                           capture_output=True, text=True, cwd=ROOT)
        try:
            got = json.loads(r.stdout or '{}')
        except ValueError:
            got = {}
        for f in need:
            _SFX_PROBE[f] = got.get(str(ROOT / f)) or {'error': (r.stderr or 'нет ответа')[-120:]}
    return {f: _SFX_PROBE[f] for f in files}


def law_sound(S):
    """С r28 (V2): у каждого плана (фото и номера) свой звук события "sfx"; звук не шипит и не свистит (R23), не громче голоса,
    один файл — не больше половины событий («один звук на всё»); с голосом музыка не громче −8 dB до приглушения."""
    if release_num(S) < SOUND_FROM:
        return []
    err, ev = [], []
    for i, d in enumerate(S.get('shots') or [], 1):
        xs = lay.sfx_of(d, i - 1)          # A16: у раскладки без своих "sfx" — звук на каждом событии (layouts.auto_sfx)
        if not xs:
            err.append(f'план {i}: без звука события "sfx" — у каждого события свой звук (docs/VIDEO-V2.md §12)')
        dur = float(d.get('dur') or 0)
        for x in xs:
            f = str(x.get('file') or '')
            ev.append(f)
            if not f or not (ROOT / f).is_file():
                err.append(f'план {i}: звука «{f}» нет в content/sfx/')
                continue
            if SOUND_BAN.search(f):
                err.append(f'план {i}: «{f}» — свист/whoosh запрещены (R23)')
            if float(x.get('db', -16)) > SOUND_MAX_DB:
                err.append(f'план {i}: «{f}» {x.get("db")} dB — громче {SOUND_MAX_DB:g} dB, спорит с голосом')
            if dur and float(x.get('at', 0)) > dur:
                err.append(f'план {i}: «{f}» на {x.get("at")} с — после конца плана ({dur:g} с)')
    files = sorted(set(f for f in ev if f and (ROOT / f).is_file()))
    for f, pr in sfx_probe(files).items():
        if 'error' in pr:
            err.append(f'звук «{f}» не читается: {pr["error"]}')
            continue
        if pr['hiss'] > SOUND_HISS and pr['loud'] > SOUND_HISS_LEN:
            err.append(f'звук «{f}» шипит: {pr["hiss"]:.2f} энергии выше 4 кГц дольше {SOUND_HISS_LEN:g} с (R23)')
        if pr['attack'] > SOUND_ATTACK and pr['loud'] < SOUND_BED:
            err.append(f'звук «{f}» нарастает {pr["attack"]:.2f} с до пика — свист/whoosh или опаздывает от события (R23)')
    if len(ev) >= 4:
        for f in sorted(set(ev)):
            if ev.count(f) > len(ev) * SOUND_SAME_SHARE:
                err.append(f'звук «{f}» стоит на {ev.count(f)} из {len(ev)} событий — «один звук на всё»')
    a = S.get('audio') or {}
    # M2 (11.12): атмосфера — едва слышно, под музыкой и событиями; файл есть
    if a.get('amb'):
        if not (ROOT / a['amb']).exists():
            err.append(f'атмосфера «{a["amb"]}» — файла нет')
        if float(a.get('amb_db', -30)) > SOUND_AMB_DB:
            err.append(f'атмосфера {a.get("amb_db")} dB — громче {SOUND_AMB_DB:g} dB: должна быть едва слышна')
    if S.get('vo') and a.get('music') and float(a.get('music_db', -6)) > SOUND_MUSIC_VO_DB:
        err.append(f'музыка {a.get("music_db", -6)} dB при голосе — нужно ≤ {SOUND_MUSIC_VO_DB:g} dB (и приглушение под голос)')
    return err


def gate(S, calendar=None, stats=None):
    """Список причин, по которым ролик не может выйти; пусто — можно собирать."""
    if S.get('v2'):
        return gate_v2(S, calendar, stats)
    m = S.get('meta')
    if not isinstance(m, dict):
        return ['в сцене нет "meta" — ролик без строки календаря не собирается. Нужно: "meta": {"release": "rN", "format": "NN", '
                '"hook_type": "<тип из календаря>", "hook_text": "<армянский вопрос первой секунды>"} — всё из строки rN '
                '_private/content-calendar.md']
    err = [f'meta.{k} пусто' for k in ('release', 'format', 'hook_type', 'hook_text') if not str(m.get(k) or '').strip()]
    if err:
        return err
    rel, fmt, kind, hook = str(m['release']).strip(), str(m['format']).strip(), str(m['hook_type']).strip(), str(m['hook_text']).strip()
    if not (len(fmt) == 2 and vl.fmt_code(fmt) == fmt):
        err.append(f'meta.format «{fmt}» — нужен номер формата 01–10 (content/formats/NN-*.md), две цифры')
    new_law = hook_law_on(S)
    if kind not in vl.HOOK_TYPES and not new_law:
        err.append(f'meta.hook_type «{kind}» — не тип из календаря: {" / ".join(vl.HOOK_TYPES)}')
    try:
        cal = vl.read_calendar(calendar)
    except FileNotFoundError as e:
        return err + [f'{e} — без закона ролик не собирается']
    row = cal.get(rel)
    if not row:
        return err + [f'meta.release «{rel}»: строки {rel} в календаре нет (есть: {", ".join(cal) or "ничего"}) — советник дописывает строки по средам']
    if new_law:   # с r26 — закон начала (крючок), а не «первая секунда = вопрос»
        past = vl.previous(vl.read_stats(stats), row['date'], rel) if row['date'] else []
        if fmt != row['format']:
            err.append(f'формат {fmt} ≠ строке {rel} календаря: там «{row["format_text"]}»')
        if kind != row['hook_type']:
            err.append(f'тип крючка «{kind}» ≠ строке {rel} календаря: там «{row["hook_type"]}»')
        two = [r for r in past[-2:] if r['формат'] == fmt]
        if two:
            err.append(f'формат {fmt} уже был в одном из двух прошлых роликов: ' + ', '.join(f'{r["дата"]} {r["файл"]}' for r in two) + ' — правило 1 rotation.md')
        return (err + law_hook(S, past, kind, hook) + law_silent(S, row) + law_final(S) + law_readable(S) + law_opening(S, past)
                + law_pictures(S) + law_style(S, past))
    if fmt != row['format']:
        err.append(f'формат {fmt} ≠ строке {rel} календаря: там «{row["format_text"]}» → meta.format = "{row["format"]}" и структура '
                   f'content/formats/{row["format"]}-*.md, а не копия прошлого ролика')
    if kind != row['hook_type']:
        err.append(f'тип вопроса «{kind}» ≠ строке {rel} календаря: там «{row["hook_type"]}»')
    past = vl.previous(vl.read_stats(stats), row['date'], rel) if row['date'] else []
    two = [r for r in past[-2:] if r['формат'] == fmt]
    if two:
        err.append(f'формат {fmt} уже был в одном из двух прошлых роликов: ' + ', '.join(f'{r["дата"]} {r["файл"]} ({r["ролик"]})' for r in two)
                   + ' — правило 1 rotation.md')
    if past and past[-1]['тип вопроса'] == kind:
        r = past[-1]
        err.append(f'тип вопроса «{kind}» — как у прошлого ролика {r["дата"]} {r["файл"]} ({r["ролик"]}) — правило 3 календаря')
    k = vl.hook_kind(hook)
    if k == vl.NO_Q:
        err.append(f'hook_text «{hook}» — не вопрос (нет ՞ или ?): первая секунда — ВОПРОС зрителю про знакомое место, не факт')
    elif k != '?' and k != kind:
        err.append(f'hook_text «{hook}» по словам — вопрос «{k}», а meta.hook_type «{kind}»')
    return (err + law_silent(S, row) + hook_seen_heard(S, hook) + law_final(S) + law_readable(S) + law_opening(S, past) + law_pictures(S)
            + law_first_second(S) + law_style(S, past))


# ---------- V2 (07.12, docs/VIDEO-V2.md): три формата лидеров ниши вместо шаблона из шагов ----------
V2_FORMATS = ('A', 'B', 'C')
V2_SRC_OK = ('work/archive-pool/', 'tests/', 'work/today-places/', 'content/remotion/assets/')
# готовые рисунки Gemini в погоде — мастера станка (stanok intake … snow): в tests/<здание>/frames от них лежит только маска снега,
# сам рисунок — в work/<здание>/winter/ (lessons.md: «снег» в ролик — рисунком Gemini). Только эти папки, не любой work/.
V2_SRC_MASTERS = re.compile(r'work/[a-z0-9-]+/winter/[a-e]\.(jpe?g|png|webp)$')
# рисунки Gemini для ролика (A13, 12.12: Конд v3 — e_domes в фото-плане): только папка work/<тема>-art/, только с запросом рисунка
# (<имя>.txt рядом или в req/) и только если подпись поста говорит «Gemini» (честность подписей, STUDIO §6)
V2_SRC_ART = re.compile(r'work/[a-z0-9-]+-art/[a-z0-9_]+\.(jpe?g|png|webp)$')
# правило 16 календаря (Нарек 05.12): темы, где виновник жив или известен сегодня, — не брать (hy / ru / en)
RULE16_TOPICS = ('Փակ շուկա', 'Пак Шука', 'Крытый рынок', 'Հյուսիսային պողոտա', 'Северный проспект', 'կրկես', 'цирк',
                 'Ֆիրդուսի', 'Фирдуси', 'Սևան', 'Севан', 'Իսահակյան', 'Исаакян')
# решение Нарека 07.12: без «Семейного архива», подсказок и просьб прислать фото
V2_BANNED = ('ընտանեկան', 'ուղարկիր', 'ուղարկեք', 'տատիկ', 'Հուշում', 'հուշում', 'Direct')


def _v2_texts(S):
    out = [str((S.get('meta') or {}).get('hook_text') or ''), str(S.get('caption') or '')]
    for d in S.get('shots') or []:
        out += [str(d.get('cap') or ''), str(d.get('sub') or '')]
        out += [t for _, t in lay.texts(d)]      # A16: тексты раскладки — под те же запреты и правило 16
    return out


def gate_v2(S, calendar=None, stats=None):
    """Закон V2: строка календаря, запреты решения Нарека 07.12, правило 16, источники кадров. Пусто — можно собирать."""
    m = S.get('meta')
    if not isinstance(m, dict):
        return ['V2: в сцене нет "meta" (release, format, hook_type, hook_text из строки rN календаря)']
    err = [f'meta.{k} пусто' for k in ('release', 'format', 'hook_type', 'hook_text') if not str(m.get(k) or '').strip()]
    if err:
        return err
    rel, fmt, kind, hook = (str(m[k]).strip() for k in ('release', 'format', 'hook_type', 'hook_text'))
    if S.get('v2') not in V2_FORMATS:
        err.append(f'"v2": «{S.get("v2")}» — формат V2 один из {", ".join(V2_FORMATS)} (docs/VIDEO-V2.md §3)')
    new_law = hook_law_on(S)
    if new_law:
        pass   # тип крючка проверяет law_hook ниже
    elif kind not in vl.HOOK_TYPES + [vl.NO_Q]:
        err.append(f'meta.hook_type «{kind}» — тип из календаря ({" / ".join(vl.HOOK_TYPES)}) или «{vl.NO_Q}»')
    try:
        cal = vl.read_calendar(calendar)
    except FileNotFoundError as e:
        return err + [f'{e} — без закона ролик не собирается']
    row = cal.get(rel)
    if not row:
        return err + [f'meta.release «{rel}»: строки {rel} в календаре нет']
    if fmt != row['format']:
        err.append(f'формат {fmt} ≠ строке {rel} календаря («{row["format_text"]}»)')
    if kind != row['hook_type']:
        err.append(f'тип {"крючка" if new_law else "вопроса"} «{kind}» ≠ строке {rel} календаря: там «{row["hook_type"]}»')
    if 'V2' not in row['building']:
        err.append(f'строка {rel} календаря не объявляет V2 (в колонке «Здание» нет «V2-{S.get("v2")}») — формат V2 ставит советник/календарь')
    past = vl.previous(vl.read_stats(stats), row['date'], rel) if row['date'] else []
    two = [r for r in past[-2:] if r['формат'] == fmt]
    if two:
        err.append(f'формат {fmt} уже был в одном из двух прошлых роликов: ' + ', '.join(f'{r["дата"]} {r["файл"]}' for r in two) + ' — правило 1 rotation.md')
    shots = S.get('shots') or []
    if not shots:
        return err + ['V2: в сцене нет "shots"']
    if new_law:
        err += law_hook(S, past, kind, hook) + law_setpieces(S) + law_layouts(S) + law_details(S) + law_sound(S)
        err += sl.law_studio(S, past, _scenes_dir())   # A11: с r29 — ритм, движение, звук, голос, чтение, «не как два прошлых»
        err += law_final_v2(S)                         # A11: с r29 — девиз голосом и текстом + chka.am в каждом ролике V2
    else:
        if past and kind != vl.NO_Q and past[-1]['тип вопроса'] == kind:
            err.append(f'тип вопроса «{kind}» — как у прошлого ролика {past[-1]["файл"]} — правило 3 календаря')
        k = vl.hook_kind(hook)
        if kind != vl.NO_Q and k == vl.NO_Q:
            err.append(f'hook_text «{hook}» — не вопрос, а meta.hook_type «{kind}»')
        first = ' '.join(str(shots[0].get(x) or '') for x in ('cap', 'sub', 'year'))
        if vl.norm(hook) not in vl.norm(first) or float(shots[0].get('cap_at', 0.1)) > HOOK_SEC:
            err.append(f'крючок «{hook}» не виден в первые {HS} с: строка первого плана «{first.strip()}» (cap_at ≤ {HS})')
    # голос (решение Нарека 08.12: «без голоса больше не делать», живая подача, не лекция) — запрет 07.12 снят;
    # голос в V2 — только блоком "vo" и настоящим файлом (build_v2.py сводит его, музыка под ним приглушается, −14 LUFS)
    if S.get('vo'):
        vf = str(S['vo'].get('file') or f'content/vo/{S.get("name")}.mp3')
        vf = vf[5:] if vf.startswith('repo:') else vf
        if not (ROOT / vf).exists():
            err.append(f'V2: блок "vo", а файла голоса {vf} нет — python3 tools/vo_eleven.py {S.get("name")}')
    elif S.get('voice') not in (None, 'none'):
        err.append('V2: голос задаётся блоком "vo" ({"file", "at"}), а не полем "voice"')
    # остальные запреты решения Нарека 07.12 — в силе
    if m.get('family_ask') or any(str(d.get('key') or '') == 'ask' for d in shots):
        err.append('V2: «Семейный архив» (family_ask / шаг ask) убран решением Нарека 07.12')
    tx = ' '.join(_v2_texts(S))
    for w in V2_BANNED:
        if w in tx:
            err.append(f'V2: «{w}» в тексте — подсказки и просьбы прислать фото убраны (решение Нарека 07.12)')
    # правило 16
    if len(str(m.get('rule16') or '').split()) < 3:
        err.append('правило 16: meta.rule16 пусто — одной фразой, почему в ролике нет живых людей и нынешних виновников')
    for w in RULE16_TOPICS:
        if w.lower() in tx.lower():
            err.append(f'правило 16: «{w}» — тема с живым/нынешним виновником, не брать')
    # источники и годы
    for i, d in enumerate(shots, 1):
        for f in [d.get('src'), d.get('then')] + (lay.images(d) if lay.name_of(d) else []):   # A16: картинки раскладки — те же источники
            if not f or re.match(r'^(https?:|data:)', str(f)):
                continue
            f = str(f)[5:] if str(f).startswith('repo:') else str(f)
            if not (ROOT / f).exists():
                err.append(f'план {i}: файла {f} нет')
            elif V2_SRC_ART.fullmatch(f):
                if 'Gemini' not in str(S.get('caption') or ''):
                    err.append(f'план {i}: {f} — рисунок Gemini, а подпись поста (caption) не говорит, что рисунки — Gemini')
                if not (ROOT / f).with_suffix('.txt').exists() and not (ROOT / Path(f).parent / 'req' / (Path(f).stem + '.txt')).exists():
                    err.append(f'план {i}: {f} — нет запроса рисунка ({Path(f).stem}.txt рядом или в req/)')
            elif not (f.startswith(V2_SRC_OK) or V2_SRC_MASTERS.fullmatch(f)):
                err.append(f'план {i}: {f} — не из пула архива / кадров станка ({", ".join(V2_SRC_OK)})')
            elif f.startswith('work/archive-pool/'):
                pool = ROOT / 'work/archive-pool' / (Path(f).parent.name + '.md')
                if not pool.exists() or Path(f).name not in pool.read_text(encoding='utf-8'):
                    err.append(f'план {i}: {Path(f).name} нет в таблице {pool.relative_to(ROOT)} (год и лицензия)')
        if not re.fullmatch(r'\d{4}', str(d.get('year') or '')) and S.get('v2') == 'A':
            err.append(f'план {i}: у формата A у каждого плана год (year)')
        if S.get('v2') == 'C' and str(d.get('src') or '').startswith('work/archive-pool/') and not re.fullmatch(r'\d{4}', str(d.get('year') or '')):
            err.append(f'план {i}: у архивного фото формата C год (year) — каждый кадр с источником и годом')
    return err


def v2_mp4(mp4):
    f = Path(mp4).parent / f'{Path(mp4).stem}-v2.json'
    try:
        return f.exists() and json.loads(f.read_text(encoding='utf-8')).get('format') == 'v2'
    except ValueError:
        return False


def v2_publish_errors(mp4):
    """V2: отчёт <имя>-v2.json зелёный и от этого же mp4."""
    R = json.loads((Path(mp4).parent / f'{Path(mp4).stem}-v2.json').read_text(encoding='utf-8'))
    if Path(mp4).exists() and R.get('sha1') != _sha1(mp4):
        return [f'{Path(mp4).stem}-v2.json — от другой сборки (mp4 изменился): пересобрать']
    return [f'V2 красный: {e}' for e in R.get('errors', [])] or ([] if R.get('verdict') == 'green' else ['V2 красный'])


# ---------- правила 7–9 (Нарек 27.11: «начало везде одинаковое… крутится одна и та же картинка»): начало, повторы, доли ----------
OPENINGS_JSON = ROOT / 'content/remotion/openings.json'


def _openings():
    return json.loads(OPENINGS_JSON.read_text(encoding='utf-8'))


def _scenes_dir():
    return Path(os.environ.get('CHKA_SCENES') or ROOT / 'content/scenes')


def _norm_file(f):
    f = str((f.get('file') if isinstance(f, dict) else f) or '').strip()
    return f[5:] if f.startswith('repo:') else f


def plan_files(p):
    """Все файлы картинок плана (src, src2, cut, isrc, srcs[]) без «repo:»; запись сайта — тоже файл."""
    out = [_norm_file(p[k]) for k in ('src', 'src2', 'cut', 'isrc') if p.get(k)]
    out += [_norm_file(x) for x in p.get('srcs') or [] if x]
    return [f for f in out if f]


def kind_of(f, S):
    """Вид файла: meta.kinds[путь] или по пути (openings.json, infer); None — не узнан."""
    kinds = (S.get('meta') or {}).get('kinds') or {}
    for key in (f, 'repo:' + f):
        if key in kinds:
            return kinds[key]
    for kind, rx in _openings()['infer']:
        if re.search(rx, f):
            return kind
    return None


def opening_of(S):
    """Тип начала сцены: meta.opening; у старых сцен — по первому плану (open → его вид, screen → phone, split → split, иначе «рисунок:<приём>»)."""
    m = (S.get('meta') or {}).get('opening')
    if m:
        return str(m).strip()
    pl = (S.get('plans') or [None])[0]
    if not pl:
        return None
    for name, d in _openings()['types'].items():
        if d['key'] == pl.get('key') and d.get('open') == pl.get('open'):
            return name
    return f'рисунок:{pl.get("key")}'


def law_opening(S, past):
    """Правило 7: сцена объявляет meta.opening из 6 типов; первый план — именно он; тип не повторяет ни один из двух прошлых роликов."""
    plans = S.get('plans') or []
    if not plans:
        return []
    T = _openings()['types']
    op = str((S.get('meta') or {}).get('opening') or '').strip()
    if op not in T:
        return [f'meta.opening «{op or "нет"}» — первый кадр объявляется одним из: {", ".join(T)} (content/remotion/openings.json). '
                'Плашка-вопрос сверху + рисунок в рамке — не начало']
    err, d, p0 = [], T[op], plans[0]
    if p0.get('key') != d['key'] or (d.get('open') and p0.get('open') != d['open']):
        err.append(f'начало «{op}»: первый план — приём «{d["key"]}»' + (f' с "open": "{d["open"]}"' if d.get('open') else '')
                   + f', а в сцене «{p0.get("key")}»' + (f' / open «{p0.get("open")}»' if p0.get('open') else ''))
    for f in plan_files(p0):
        k = kind_of(f, S)
        if k in ('prop', None):
            continue
        if k not in d['kinds']:
            err.append(f'начало «{op}»: в первом плане {f} — «{k}», нужны: {", ".join(d["kinds"])} (рисованный кадр в первом плане — не начало)')
    for r in past[-2:]:
        sp = _scenes_dir() / f'{r["файл"]}.json'
        if not sp.exists():
            continue
        try:
            po = opening_of(json.loads(sp.read_text(encoding='utf-8')))
        except (ValueError, OSError):
            continue
        if po == op:
            err.append(f'тип начала «{op}» — как у ролика {r["дата"]} {r["файл"]} ({r["ролик"]}): среди двух прошлых он уже был — правило 7')
    return err


def law_pictures(S):
    """Правила 8–9: один файл — не больше чем в 2 планах; рисованных ≤ 40 % длительности; разных архивных фото (и газет) ≥ 5."""
    plans = S.get('plans') or []
    if not plans:
        return []
    L = _openings()['limits']
    err, uses, kinds = [], {}, {}
    total = sum(float(p.get('dur') or 0) for p in plans) or 1.0
    drawn = 0.0
    for i, p in enumerate(plans, 1):
        fs = plan_files(p)
        for f in dict.fromkeys(fs):
            uses.setdefault(f, []).append(i)
        ks = []
        for f in fs:
            k = kinds.setdefault(f, kind_of(f, S))
            if k not in (None, 'prop'):
                ks.append(k)
        if ks:
            drawn += float(p.get('dur') or 0) * ks.count('drawn') / len(ks)
    for f, k in kinds.items():
        if k is None:
            err.append(f'вид картинки {f} не определён — запишите в meta.kinds (путь → {"/".join(_openings()["kinds"])})')
    for f, ps in uses.items():
        if len(ps) > L['same_file_max_plans']:
            err.append(f'один файл {f} в {len(ps)} планах ({", ".join(map(str, ps))}) — не больше {L["same_file_max_plans"]}: нужны другие архивные фото')
    if drawn / total > L['drawn_share_max'] + 1e-9:
        err.append(f'рисованных кадров {drawn / total:.0%} длительности ({drawn:.1f} из {total:.1f} с) — не больше {L["drawn_share_max"]:.0%}; '
                   'остальное — архивные фото, газеты, сегодня')
    arch = sorted(f for f, k in kinds.items() if k in ('archive', 'newspaper'))
    if len(arch) < L['archive_min']:
        err.append(f'разных архивных фото (и газет) {len(arch)} — нужно не меньше {L["archive_min"]}')
    return err


# ---------- пункт 8 починки монтажа (29.11) «разнообразие и начало»: стиль ролика не повторяет прошлые ----------
# Нарек 28.11 23:00: «однотипность — проблема №1… стиль текста и анимаций меняется от ролика к ролику». Стиль = 5 осей
# (content/remotion/styles.json): начало + набор фонов + палитра + набор переходов + набор звуков. Сцена r11+ может объявить
# meta.style; не объявила — ось выбирается сама (по кругу от номера ролика, мимо двух прошлых роликов журнала). Итог пишется
# в content/out/<имя>-style.json — его берёт шаблон (build.mjs) и следующий ролик (как «прошлый»). Прошлый ролик без файла
# стиля — стиль выводится из его сцены (старые: один лист, рез, капли).
STYLES_JSON = ROOT / 'content/remotion/styles.json'
OUT_DIR = Path(os.environ.get('CHKA_OUT') or ROOT / 'content/out')


def _styles():
    return json.loads(STYLES_JSON.read_text(encoding='utf-8'))


def release_num(S):
    m = re.fullmatch(r'r(\d+)', str((S.get('meta') or {}).get('release') or '').strip())
    return int(m.group(1)) if m else 0


def style_path(name):
    return OUT_DIR / f'{name}-style.json'


def _hex(c):
    c = str(c).lstrip('#')
    return tuple(int(c[k:k + 2], 16) for k in (0, 2, 4)) if re.fullmatch(r'[0-9a-fA-F]{6}', c) else None


def palette_of_accent(acc, ST=None):
    """Ближайшая палитра к цвету акцента (brand.accent сцены)."""
    ST = ST or _styles()
    a = _hex(acc)
    pals = {k: v for k, v in ST['palette'].items() if not k.startswith('_')}
    if not a:
        return next(iter(pals))
    return min(pals, key=lambda k: sum((x - y) ** 2 for x, y in zip(a, _hex(pals[k]['accent']))))


def _choices(ST, axis):
    return [k for k, v in ST[axis].items() if not k.startswith('_') and not (isinstance(v, dict) and v.get('legacy'))]


def legacy_style(S, ST=None):
    """Стиль старой сцены (до правила): из её начала и акцента; фон — один лист (живой — по семьям частей не узнать → «archive»), рез, капли."""
    ST = ST or _styles()
    live = release_num(S) >= int(ST['from']) or isinstance(S.get('parts'), list)
    return {'opening': opening_of(S) or '—', 'backdrop': 'archive' if live and S.get('backdrop') is not False else 'sheet',
            'palette': palette_of_accent((S.get('brand') or {}).get('accent') or '#8A2C33', ST), 'transitions': 'cut', 'sfx': 'drops'}


def past_style(r, ST=None):
    """Стиль прошлого ролика журнала: content/out/<файл>-style.json, иначе — из сцены; нет ни того, ни другого — None."""
    f = style_path(r['файл'])
    if f.exists():
        try:
            return json.loads(f.read_text(encoding='utf-8'))['style']
        except (ValueError, KeyError, OSError):
            pass
    sp = _scenes_dir() / f'{r["файл"]}.json'
    if not sp.exists():
        return None
    try:
        return legacy_style(json.loads(sp.read_text(encoding='utf-8')), ST)
    except (ValueError, OSError):
        return None


def style_of(S, past):
    """(стиль {ось: значение}, откуда {ось: 'сцена'|'авто'|…}, ошибки). Авто — по кругу от номера ролика, мимо значений прошлых двух."""
    ST = _styles()
    own = (S.get('meta') or {}).get('style') or {}
    err, st, src = [], {}, {}
    if not isinstance(own, dict):
        return {}, {}, [f'meta.style — объект {{backdrop, palette, transitions, sfx}}, а не «{own}»']
    for k in own:
        if k not in ST['axes']:
            err.append(f'meta.style.{k} — нет такой оси стиля; есть: {", ".join(ST["axes"][1:])} (начало — meta.opening)')
    st['opening'], src['opening'] = str((S.get('meta') or {}).get('opening') or '—'), 'meta.opening'
    prev = [p for p in (past_style(r, ST) for r in past[-2:]) if p]
    n = release_num(S)
    for ax in ST['axes'][1:]:
        ch = _choices(ST, ax)
        v = own.get(ax)
        if v is None and ax == 'palette' and (S.get('brand') or {}).get('accent'):
            v, src[ax] = palette_of_accent(S['brand']['accent'], ST), 'brand.accent'
        if v is not None:
            if v not in ch:
                err.append(f'meta.style.{ax} «{v}» — есть: {", ".join(ch)} (content/remotion/styles.json)')
                v = None
            else:
                src.setdefault(ax, 'сцена')
        if v is None:
            rot = [ch[(n + k) % len(ch)] for k in range(len(ch))]
            used1 = {p.get(ax) for p in prev[-1:]}
            used2 = {p.get(ax) for p in prev}
            v = next((c for c in rot if c not in used2), None) or next((c for c in rot if c not in used1), rot[0])
            src[ax] = 'авто'
        st[ax] = v
    return st, src, err


def law_style(S, past):
    """Правило пункта 8: с прошлым роликом совпадает ≤ same_prev осей стиля из 5, с позапрошлым ≤ same_prev2. Действует с r11."""
    ST = _styles()
    if release_num(S) < int(ST['from']) or not S.get('plans'):
        return []
    st, src, err = style_of(S, past)
    if err:
        return err
    lim = {1: int(ST['same_prev']), 2: int(ST['same_prev2'])}
    for back, r in ((1, past[-1] if past else None), (2, past[-2] if len(past) > 1 else None)):
        if not r:
            continue
        p = past_style(r, ST)
        if not p:
            continue
        same = [ax for ax in ST['axes'] if p.get(ax) == st.get(ax)]
        if len(same) > lim[back]:
            who = 'прошлого' if back == 1 else 'позапрошлого'
            err.append(f'стиль ролика как у {who} {r["дата"]} {r["файл"]} ({r["ролик"]}): совпадают {len(same)} из {len(ST["axes"])} осей '
                       f'({", ".join(f"{ax} «{st[ax]}»" for ax in same)}) — можно не больше {lim[back]}. Поменять в meta.style '
                       f'(или убрать явные значения — сборка выберет сама): {", ".join(ax for ax in same if src.get(ax) != "авто" and ax != "opening") or "meta.opening"}')
    return err


def law_first_second(S):
    """Пункт 8: первая секунда — сильный кадр с вопросом: вопрос целиком в ПЕРВОМ плане, и в нём картинка (не голый текст). С r11."""
    if release_num(S) < int(_styles()['from']) or not S.get('plans'):
        return []
    p0, hook = S['plans'][0], str((S.get('meta') or {}).get('hook_text') or '')
    err = []
    if vl.norm(hook) not in vl.norm(plan_text(p0)):
        err.append(f'первая секунда: вопрос «{hook}» не в первом плане (там «{plan_text(p0) or "нет текста"}») — сильный кадр = картинка + вопрос сразу')
    if not plan_files(p0):
        err.append('первая секунда: в первом плане нет картинки — голый текст не сильный кадр (начало из openings.json)')
    return err


def write_style(S, past, scene_path=None):
    """content/out/<имя>-style.json: стиль, откуда каждая ось, и таблицы осей для шаблона (build.mjs читает этот файл)."""
    ST = _styles()
    if release_num(S) < int(ST['from']) or not S.get('plans'):
        return None
    st, src, err = style_of(S, past)
    if err:
        return None
    name = S.get('name') or Path(scene_path).stem
    J = {'name': name, 'release': S['meta']['release'], 'style': st, 'source': src,
         'past': [{'файл': r['файл'], 'ролик': r['ролик'], 'style': past_style(r, ST)} for r in past[-2:]],
         'tables': {ax: ST[ax][st[ax]] for ax in ST['axes'][1:]}}
    p = style_path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(J, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return p


def past_of(S, stats=None, calendar=None):
    """Прошлые ролики журнала для сцены (как в gate)."""
    try:
        row = vl.read_calendar(calendar).get(str((S.get('meta') or {}).get('release') or ''))
    except FileNotFoundError:
        return []
    return vl.previous(vl.read_stats(stats), row['date'], row['release']) if row and row['date'] else []


# ---------- три правила 25.11: финал, читаемость, пустота ----------
MOTTO = 'Չկա, բայց կա'
FINAL_SEC = 3.0          # «последние ~3 с»: девиз + экран chka.am
FINAL_SLACK = 1.5        # допуск: девиз начинается не раньше, чем за FINAL_SEC + FINAL_SLACK до конца
# 28.11, пункт 3 починки монтажа «пустота» (отзыв Нарека «пустых мест много»): строже — было 1/3 и 1,0 с. Карточки растит сетка зон
# шаблона (content/remotion/plans.mjs GRID), каждый план проверяет R27 (картинка ≥ 55 % поля); здесь — итог по готовому mp4.
EMPTY_MAX = 1 / 4        # доля пустой бумаги в поле контента
EMPTY_SEC = 0.7          # дольше этого — сборка падает
EMPTY_FPS = 4            # кадров в секунду при замере по готовому mp4
# рамка картинки у приёмов без своего "box" (plans.mjs KEYS) и места текста (plans.mjs TPOS)
_FRAME, _TALL = [190, 600, 890, 1300], [190, 560, 890, 1500]
KEY_BOX = {'ticker': _FRAME, 'cutout': _FRAME, 'split': _FRAME, 'iris': _TALL, 'push': _TALL, 'match': _TALL, 'panels': _TALL,
           'stack': [190, 700, 890, 1170], 'tilt3d': [170, 640, 910, 1180], 'screen': [270, 540, 810, 1560]}
TPOS = {'top': [123, 290, 957, 650], 'mid': [123, 700, 827, 1100], 'low': [123, 1110, 827, 1425],
        'high': [123, 290, 957, 520], 'left': [123, 290, 640, 580], 'right': [440, 290, 957, 580]}


def screens(S):
    """[(начало, длит., текст на экране, план|None)] — планы v3; у старых сцен — подписи шагов."""
    out, t = [], 0.0
    if S.get('plans'):
        for p in S['plans']:
            d = float(p.get('dur') or 0)
            out.append((t, d, str(p.get('text') or ''), p))
            t += d
    else:
        for s in (S.get('story') or {}).get('steps') or []:
            out.append((float(s.get('at', 0)), float(s.get('dur') or 0), str(s.get('caption') or ''), None))
    return out


BRAND_DIR = 'repo:content/brand/'
SIGN = 'Չկա'


def law_final_silent(S):
    """Финал загадки без голоса (07.12): последний план — в последних ~3 с, ≥ 1 с, на экране знак «Չկա» и chka.am."""
    sc = screens(S)
    if not sc:
        return ['финал: нет планов / шагов — нечем проверить знак «Չկա» и chka.am']
    total = max(t + d for t, d, _, _ in sc)
    t0, d, tx, p = sc[-1]
    err = []
    if t0 < total - FINAL_SEC - FINAL_SLACK:
        err.append(f'финал без голоса: последний план с {t0:.1f} с, а ролик {total:.1f} с — знак и chka.am должны стоять в последних ~{FINAL_SEC:g} с')
    if d < 1.0:
        err.append(f'финал без голоса: последний план {d:.1f} с — меньше 1 с')
    if 'chka.am' not in tx.lower().replace('*', ''):
        err.append(f'финал без голоса: последний экран «{tx.strip() or "без текста"}» — без chka.am')
    logo = str((p or {}).get('logo') or '')
    if not (logo.startswith(BRAND_DIR) or vl.norm(SIGN) in vl.norm(tx)):
        err.append(f'финал без голоса: на последнем экране нет знака «{SIGN}» (logo из content/brand/ или «{SIGN}» в тексте)')
    return err


def law_final(S):
    """Правило 1: последние ~3 с — девиз «Չկա, բայց կա» (голос и текст на экране), затем экран chka.am.
    Загадка без голоса ("voice": "none", law_silent) — law_final_silent: знак «Չկա» и chka.am на последнем экране."""
    if silent(S):
        if sl.on(S):   # A11 (с r29): девиз голосом и текстом — в КАЖДОМ ролике; без голоса роликов больше нет (Нарек 08.12)
            return law_final_silent(S) + [f'финал: ролик без голоса ("voice": "none") — с r{sl.STUDIO_FROM} девиз «{MOTTO}» звучит голосом в каждом ролике']
        return law_final_silent(S)
    sc = screens(S)
    if not sc:
        return ['финал: нет планов / шагов — нечем проверить девиз и экран chka.am']
    total = max(t + d for t, d, _, _ in sc)
    m, err = vl.norm(MOTTO), []
    mi = [i for i, (_, _, tx, _) in enumerate(sc) if m in vl.norm(tx)]
    last_t, last_d, last_tx, _ = sc[-1]
    if not mi:
        err.append(f'финал: девиза «{MOTTO}» нет в тексте на экране ни одного плана — последние ~{FINAL_SEC:g} с ролика: девиз (голос и текст), затем экран chka.am')
    else:
        i = mi[-1]
        if sc[i][0] < total - FINAL_SEC - FINAL_SLACK:
            err.append(f'финал: девиз на экране с {sc[i][0]:.1f} с, а ролик {total:.1f} с — девиз должен стоять в последних ~{FINAL_SEC:g} с')
        if i == len(sc) - 1:
            err.append('финал: после девиза нет отдельного экрана chka.am — девиз и chka.am в одном плане')
    if 'chka.am' not in last_tx.lower().replace('*', ''):
        err.append(f'финал: последний экран «{last_tx.strip() or "без текста"}» — без chka.am')
    elif last_d < 1.0:
        err.append(f'финал: экран chka.am {last_d:.1f} с — меньше 1 с')
    steps = (S.get('story') or {}).get('steps') or []
    n_said = sum(vl.norm(str(s.get('vo_say') or s.get('vo') or '')).count(m) for s in steps)
    if n_said > 1:
        err.append(f'финал: девиз «{MOTTO}» в тексте голоса {n_said} раза — голосом он звучит ровно один раз, в конце')
    say = [s for s in steps if m in vl.norm(f"{s.get('vo') or ''} {s.get('vo_say') or ''}")]
    if not say:
        err.append(f'финал: девиз «{MOTTO}» не звучит — ни в одной фразе голоса (vo шага)')
    elif max(float(s.get('at', 0)) for s in say) < total - FINAL_SEC - FINAL_SLACK:
        err.append(f'финал: девиз звучит с {max(float(s.get("at", 0)) for s in say):.1f} с, а ролик {total:.1f} с — голос девиза в последних ~{FINAL_SEC:g} с')
    return err


def _v2_screen_items(S, i, d, t0):
    """[(время от начала ролика, текст)] — что план i пишет на экране: cap/sub, тексты kit и деталей, final_words номера (реестр)."""
    out = []
    for k in ('cap', 'sub'):
        if d.get(k):
            out.append((t0 + float(d.get(f'{k}_at', 0) or 0), str(d[k])))
    for key in ('kit', 'details'):
        for x in d.get(key) or []:
            if isinstance(x, dict) and x.get('text'):
                out.append((t0 + float(x.get('at', 0) or 0), str(x['text'])))
    out += [(t0 + at, tx) for at, tx in lay.texts(d)]   # A16: тексты раскладки (слова, подписи, бирки)
    sp = SETPIECES().get(d.get('setpiece'), {}) if d.get('setpiece') else {}
    fw = sp.get('final_words') or []                 # номер сам пишет девиз/chka.am: слова и время от начала плана
    fat = float((d.get('props') or {}).get('finalAt', sp.get('final_at', 0)) or 0)
    out += [(t0 + fat, str(w)) for w in fw]
    return out


def _vo_text_lines(S):
    """Текст голоса V2 построчно без разметки «|| пауза || интонация» (vo_phrases) и без [pause]."""
    return [re.sub(r'\s*\|\|.*$', '', p).strip() for p in voice_phrases(S)]


def _vo_words(S):
    vo = S.get('vo') or {}
    f = str(vo.get('file') or f'content/vo/{S.get("name")}.mp3')
    f = ROOT / (f[5:] if f.startswith('repo:') else f)
    try:
        return json.loads(f.with_name(f.stem + '-words.json').read_text(encoding='utf-8')).get('words') or []
    except (OSError, ValueError):
        return []


def law_final_v2(S):
    """С r29 (A11, Нарек: девиз — во всех финалах роликов): в КАЖДОМ ролике V2 последние ~3 с — девиз «Չկա, բայց կա»
    голосом (ровно один раз, в конце) и текстом на экране, а последним — chka.am (≥ 1 с, после девиза)."""
    if not sl.on(S):
        return []
    shots = S.get('shots') or []
    if not shots:
        return ['финал: нет планов — нечем проверить девиз и экран chka.am']
    durs = sl.durations(S)
    total, t0s, t = sum(durs), [], 0.0
    for du in durs:
        t0s.append(t); t += du
    edge = total - FINAL_SEC - FINAL_SLACK
    m, err = vl.norm(MOTTO), []
    items = [x for i, d in enumerate(shots) for x in _v2_screen_items(S, i, d, t0s[i])]
    mt = [at for at, tx in items if m in vl.norm(tx)]
    if not mt:
        err.append(f'финал: девиза «{MOTTO}» нет на экране — последние ~{FINAL_SEC:g} с: девиз текстом (cap/sub, kit или final_words номера) и голосом, затем chka.am')
    elif max(mt) < edge:
        err.append(f'финал: девиз на экране с {max(mt):.1f} с, а ролик {total:.1f} с — девиз в последних ~{FINAL_SEC:g} с')
    last = _v2_screen_items(S, len(shots) - 1, shots[-1], t0s[-1])
    ca = [at for at, tx in last if 'chka.am' in tx.lower().replace('*', '')]
    if not ca:
        err.append('финал: в последнем плане нет chka.am на экране (sub/cap, kit или final_words номера)')
    else:
        if total - min(ca) < 1.0:
            err.append(f'финал: chka.am на экране {total - min(ca):.1f} с — меньше 1 с')
        if mt and min(ca) + 1e-6 < max(mt):
            err.append('финал: chka.am появляется раньше девиза — порядок: девиз, затем chka.am')
    if not S.get('vo'):
        return err + [f'финал: голоса нет — девиз «{MOTTO}» звучит голосом в каждом ролике (без голоса роликов больше нет, Нарек 08.12)']
    said = _vo_text_lines(S)
    n = sum(vl.norm(p).count(m) for p in said)
    if n == 0:
        err.append(f'финал: девиз «{MOTTO}» не звучит — его нет в тексте голоса (content/vo/{S.get("name")}.txt)')
    elif n > 1:
        err.append(f'финал: девиз «{MOTTO}» в голосе {n} раза — звучит ровно один раз, в конце')
    elif m not in vl.norm(said[-1]):
        err.append(f'финал: девиз «{MOTTO}» не в последней фразе голоса — он закрывает ролик')
    ws = _vo_words(S)
    if n == 1 and ws:
        mw = vl.norm(MOTTO).split()
        nw = [vl.norm(str(w.get('w') or '')) for w in ws]
        hit = [k for k in range(len(nw) - len(mw) + 1) if nw[k:k + len(mw)] == mw]
        if hit:
            at = float((S.get('vo') or {}).get('at', 0) or 0) + float(ws[hit[-1]].get('start') or 0)
            if at < edge:
                err.append(f'финал: девиз звучит с {at:.1f} с, а ролик {total:.1f} с — голос девиза в последних ~{FINAL_SEC:g} с')
    return err


def _hit(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 4 and min(a[3], b[3]) - max(a[1], b[1]) > 4


def _plate_open(p):
    """photo-full: вопрос лежит на собственной бумажной плашке поверх фото на весь экран — так задумано (Plans.tsx, OpenK)."""
    return p.get('key') == 'open' and p.get('open') == 'photo-full'


def law_readable(S):
    """Правило 2: текст подписи не лежит поверх рисунка/фото (пересечение рамки картинки). Плашки в шаблоне нет — только вне рамки.
    По геометрии сцены: рамка — plan.box (или рамка приёма по умолчанию), место текста — plan.tpos (или по умолчанию)."""
    err = []
    for i, p in enumerate(S.get('plans') or []):
        if not p.get('text') or _plate_open(p):
            continue
        box = p.get('box')
        if box == 'bleed':
            box = [0, 0, 1080, 1920]
        elif not isinstance(box, list) and (p.get('src') or p.get('srcs') or p.get('cut')) and p.get('key') in KEY_BOX:
            box = KEY_BOX[p['key']]
        if not isinstance(box, list) or len(box) != 4:
            continue   # у плана нет рамки картинки (текст на бумаге)
        tp = p.get('tpos') or ('mid' if p.get('key') in ('slam', 'gather') else 'top')
        tb = tp if isinstance(tp, list) else TPOS.get(tp, TPOS['top'])
        if _hit(box, tb):
            err.append(f'читаемость: план {i + 1} «{p.get("key")}»: текст «{vl.norm(p["text"])}» (tpos {tp}, y {tb[1]}–{tb[3]}) лежит поверх картинки '
                       f'(рамка y {box[1]}–{box[3]}) — текст на плашке или вне рамки: tpos выше/ниже рамки или рамка меньше')
    return err + law_readable_motion(S, {int(e.split()[2]) for e in err})


def law_readable_motion(S, skip=()):
    """Правило 2 во времени (25.11, лист r6 шаг 6): рамка в сцене стоит, а картинки двигаются — части разреза разъезжаются,
    карточки стопки ложатся, лупа растёт. Плашка текста и фишки-подписи не должны наезжать на картинку ни в один момент плана.
    Геометрия — та же, что рисует шаблон (content/remotion/rects.mjs → plans.mjs picRects / textRects)."""
    fr = frame_rects(S)
    if fr is None:
        return []
    err, seen = [], set(skip)
    for f in fr['frames']:
        k = f['plan']
        p = S['plans'][k - 1]
        if k in seen or _plate_open(p) or not (p.get('src') or p.get('srcs') or p.get('cut') or p.get('src2')):
            continue   # план без картинки (текст на бумаге) — как в статической проверке
        for tx in f['texts']:
            hit = next((r for r in f['pics'] if _hit(r, tx['r'])), None)
            if hit:
                what = f'текст «{vl.norm(p.get("text") or "")}»' if tx['kind'] == 'text' else 'фишка-подпись'
                err.append(f'читаемость: план {k} «{f["key"]}» на {f["t"]:.2f} с: {what} (y {tx["r"][1]:.0f}–{tx["r"][3]:.0f}) наезжает на картинку '
                           f'(y {hit[1]:.0f}–{hit[3]:.0f}, x {hit[0]:.0f}–{hit[2]:.0f}) — картинка движется в плашку: рамку ниже / меньше разъезд (gap), подписи — фишками вне фото')
                seen.add(k)
                break
    return err


_RECTS = {}


def frame_rects(S, fps=None):
    """Прямоугольники картинок и текстов по времени (content/remotion/rects.mjs); None — у сцены нет планов v3."""
    if not S.get('plans'):
        return None
    fps = fps or EMPTY_FPS
    key = (json.dumps(S, sort_keys=True, ensure_ascii=False), fps)
    if key in _RECTS:
        return _RECTS[key]
    from PIL import Image
    sizes = {}
    for p in S['plans']:
        for f in ('src', 'src2', 'cut', 'isrc', 'srcs'):
            v = p.get(f)
            for sp in (v if isinstance(v, list) else [v]):
                k = sp if isinstance(sp, str) else (sp or {}).get('file') or (sp or {}).get('src') if isinstance(sp, dict) else None
                if isinstance(k, str) and k not in sizes:
                    fp = _repo(k)
                    if fp.is_file():
                        try:
                            with Image.open(fp) as im:
                                sizes[k] = list(im.size)
                        except Exception:
                            pass   # видео / кадры — размер не нужен для рамок (cover по рамке плана)
    r = subprocess.run(['node', str(ROOT / 'content/remotion/rects.mjs')], input=json.dumps({'scene': S, 'sizes': sizes, 'fps': fps}),
                       capture_output=True, text=True, cwd=ROOT, env=_env())
    if r.returncode != 0:
        raise SystemExit(f'rects.mjs: {r.stderr.strip()[-400:]}')
    _RECTS[key] = json.loads(r.stdout)
    return _RECTS[key]


# Где мерить пустоту (25.11, лист r6): поле контента — между полями TikTok по бокам и от плашки до низа обрезки 3:4.
# Раньше мерили весь кадр 1080×1920 по цвету: поля по бокам, светлое небо и мостовая акварели считались «бумагой» →
# 40–60 % в КАЖДОМ кадре, красное сплошным куском 0–22,8 с, плохой кадр (стопка, 75 %) от хорошего не отличался.
EMPTY_ZONE = (110, 285, 970, 1700)


def empty_profile(mp4, exempt=None, rects=None):
    """Доля пустой бумаги в поле контента (EMPTY_ZONE) в каждом кадре замера (EMPTY_FPS к/с) готового mp4.
    Пустой блок (60×60 px кадра) — цвета бумаги, ровный и НЕ внутри картинки или места текста этого момента (rects — frame_rects:
    светлое небо рисунка — не бумага). exempt — [(с, по)]: экран chka.am в конце (там 0)."""
    import numpy as np
    W, H, B = 108, 192, 6
    S_ = 1080 / W * B                       # сторона блока в px кадра (60)
    zc0, zr0 = -(-EMPTY_ZONE[0] // S_), -(-EMPTY_ZONE[1] // S_)
    zc1, zr1 = EMPTY_ZONE[2] // S_, EMPTY_ZONE[3] // S_
    by_t = {round(f['t'] * EMPTY_FPS): f for f in (rects or {}).get('frames', [])}
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(mp4), '-vf', f'fps={EMPTY_FPS},scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, env=_env()).stdout
    fr = np.frombuffer(raw[:len(raw) // (W * H * 3) * W * H * 3], np.uint8).reshape(-1, H, W, 3).astype(float)
    paper = np.array([239, 226, 198.])
    fr_empty = []
    for i, f in enumerate(fr):
        t = i / EMPTY_FPS
        if any(a <= t < b for a, b in exempt or []):
            fr_empty.append(0.0)
            continue
        b = f.reshape(H // B, B, W // B, B, 3).transpose(0, 2, 1, 3, 4).reshape(H // B, W // B, -1, 3)
        ok = (np.abs(b.mean(2) - paper).max(-1) < 45) & (b.std(2).max(-1) < 20)
        # cover hold: кадры обложки (первые 0,3 с) сдвигают время ролика? — нет: голос и планы идут по своим временам
        g = by_t.get(i)
        if g is not None:
            cy, cx = (np.mgrid[0:H // B, 0:W // B] + 0.5) * S_
            for r in g['pics'] + [x['r'] for x in g['texts']]:
                ok &= ~((cx >= r[0]) & (cx <= r[2]) & (cy >= r[1]) & (cy <= r[3]))
        fr_empty.append(float(ok[int(zr0):int(zr1), int(zc0):int(zc1)].mean()))
    return fr_empty


def _runs(fr_empty, lim, sec):
    runs, i = [], 0
    while i < len(fr_empty):
        if fr_empty[i] > lim:
            j = i
            while j + 1 < len(fr_empty) and fr_empty[j + 1] > lim:
                j += 1
            if (j - i + 1) / EMPTY_FPS > sec:
                runs.append((i / EMPTY_FPS, (j + 1) / EMPTY_FPS, max(fr_empty[i:j + 1])))
            i = j + 1
        else:
            i += 1
    return runs


def empty_runs(mp4, exempt=None, rects=None):
    """Правило 3 по готовому mp4: пустая бумага > EMPTY_MAX (1/4) поля контента (EMPTY_ZONE) дольше EMPTY_SEC (0,7 с). Возвращает [(с, по, доля макс.)]."""
    return _runs(empty_profile(mp4, exempt, rects), EMPTY_MAX, EMPTY_SEC)


# 29.11, пункт 7 починки монтажа «живой фон»: фон меняется по частям (бумага, клетка, карта, газета, размытое фото, цветная бумага)
# и на нём движутся мотивы. Чтобы правило 3 не ослабло, голый фон КАЖДОЙ части и каждого стыка обязан читаться той же проверкой
# пустоты как бумага (≥ PAPER_MIN блоков поля): иначе пустой кадр на карте или на размытом фото прошёл бы как «заполненный».
# Кадры голого фона рисует audit_text.mjs (--bg-out, props only: 'backdrop'); отчёт — content/out/<имя>-bgcheck.json (его читает --publish-check).
PAPER_MIN = 0.9


def paper_share(png):
    """Доля блоков поля контента (EMPTY_ZONE), которые проверка пустоты считает бумагой, на одном кадре (тот же классификатор, что empty_profile)."""
    import numpy as np
    W, H, B = 108, 192, 6
    S_ = 1080 / W * B
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(png), '-vf', f'scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, env=_env()).stdout
    f = np.frombuffer(raw[:W * H * 3], np.uint8).reshape(H, W, 3).astype(float)
    b = f.reshape(H // B, B, W // B, B, 3).transpose(0, 2, 1, 3, 4).reshape(H // B, W // B, -1, 3)
    ok = (np.abs(b.mean(2) - np.array([239, 226, 198.])).max(-1) < 45) & (b.std(2).max(-1) < 20)
    zc0, zr0 = -(-EMPTY_ZONE[0] // S_), -(-EMPTY_ZONE[1] // S_)
    zc1, zr1 = EMPTY_ZONE[2] // S_, EMPTY_ZONE[3] // S_
    return float(ok[int(zr0):int(zr1), int(zc0):int(zc1)].mean())


def law_paper(name):
    """Пункт 7: кадры голого фона из <имя>-textaudit.json → доля «бумаги»; пишет <имя>-bgcheck.json. Возвращает (ошибки, отчёт|None).
    Нет живого фона у ролика — ([], None)."""
    ta = OUT / f'{name}-textaudit.json'
    if not ta.exists():
        return [], None
    bd = (json.loads(ta.read_text(encoding='utf-8')) or {}).get('backdrop')
    if not bd:
        return [], None
    bad, rows = [], []
    for st in bd.get('stills') or []:
        p = Path(st['file'])
        if not p.exists():
            bad.append(f'фон как бумага: нет кадра {p.name} ({st["what"]}, {st["t"]} с) — пересобрать')
            continue
        v = paper_share(p)
        rows.append({'t': st['t'], 'part': st['part'], 'what': st['what'], 'paper': round(v, 3)})
        if v < PAPER_MIN:
            bad.append(f'фон как бумага: {st["what"]} на {st["t"]} с — проверка пустоты узнаёт бумагу только в {int(v * 100)} % поля (нужно ≥ {int(PAPER_MIN * 100)} %): '
                       'фон этой семьи слишком громкий / не того цвета — тише мотив или светлее семья в Backdrop.tsx, не порог')
    if not bd.get('stills'):
        bad.append('фон как бумага: кадров голого фона нет (audit_text.mjs без --bg-out) — пересобрать')
    rep = {'verdict': 'red' if bad else 'green', 'paper_min': PAPER_MIN, 'parts': bd.get('parts'), 'stills': rows, 'errors': bad}
    (OUT / f'{name}-bgcheck.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    return bad, rep


def law_empty(mp4, S=None):
    sc = screens(S) if S else []
    exempt = [(sc[-1][0], sc[-1][0] + sc[-1][1])] if sc else []
    fr = frame_rects(S) if S else None
    def where(a):
        k = next((i for i, (t, d, _, _) in enumerate(sc) if t <= a < t + d), None)
        return f', план {k + 1} «{(sc[k][3] or {}).get("key", "")}»' if k is not None and sc[k][3] else ''
    return [f'пустота: с {a:.1f} по {b:.1f} с (секунда {int(a)}{where(a)}) пустой бумаги до {int(m * 100)}% поля кадра (порог {int(EMPTY_MAX * 100)}%) дольше {EMPTY_SEC:g} с — '
            'крупнее картинка / плотнее кадр' for a, b, m in empty_runs(mp4, exempt, fr)]


# ---------- место на диске и уборка временного (28.11.2026: диск Мака переполнился, встали все агенты) ----------
OUT = ROOT / 'content/out'
MIN_FREE_GB = 10                       # меньше — сборку не начинаем
PROPS = ROOT / 'content/remotion/.props'
VID_CACHE = ROOT / 'content/remotion/public/_vid'
VID_KEEP_DAYS = 5                      # кэш кадров из видео (build.mjs касается папки при каждом попадании) старше — убираем
# промежуточное, которое сборка пишет в .props/<имя>-… и после готового ролика читать уже не нужно (build.mjs читает только своё же в этом прогоне)
PROPS_TEMP = ('-bg', '-final.wav', '-mix.wav', '-musstem.wav', '-vomeas.wav', '-vostem.wav', '-vostem-check.wav', '-vo-squeezed.wav', '-video.mp4')


TMP_REMOTION = ('remotion-webpack-bundle-', 'remotion-v4-', 'react-motion-render')   # то, что оставляет рендер Remotion в temp (бандл = копия public/ ≈ 1 ГБ)


def sweep_stale_tmp(max_age_h=1):
    """Брошенные упавшей/убитой сборкой бандлы Remotion в системной temp (28.11: шесть штук ≈ 6 ГБ забили диск).
    Только свои имена и только старше max_age_h часов — живой рендер моложе. Возвращает освобождённые МБ."""
    import tempfile
    freed, now = 0, time.time()
    for p in Path(tempfile.gettempdir()).glob('*'):
        if not p.name.startswith(TMP_REMOTION) or not p.is_dir():
            continue
        try:
            if now - p.stat().st_mtime < max_age_h * 3600:
                continue
            freed += sum(f.stat().st_size for f in p.rglob('*') if f.is_file())
            shutil.rmtree(p, ignore_errors=True)
        except OSError:
            pass
    return freed // 1048576


def free_gb(path):
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free / 1024 ** 3


def need_space(what):
    """Тяжёлая работа не начинается, если свободно < MIN_FREE_GB. Возвращает текст СТОП или ''."""
    try:
        f = free_gb(OUT)
    except OSError:
        return ''
    if f < MIN_FREE_GB:
        return (f'СТОП: мало места — свободно {f:.1f} ГБ, нужно не меньше {MIN_FREE_GB} ГБ ({what}). '
                f'Работу не начинаю, чтобы не упасть посреди. Освободи диск (отчёты проверок и временные файлы сборки чистятся сами, '
                f'но сейчас их мало) и запусти снова.')
    return ''


def cleanup_build(name):
    """После УСПЕШНОЙ сборки убирает только то, что сборщик сам создал как временное: промежуточные дорожки .props/<имя>-*,
    черновики content/out/<имя>-tmp-*, устаревший кэш кадров public/_vid, чужие промежуточные .props старше суток
    (если готовый ролик есть). Готовые файлы (mp4, обложка, отчёты, <имя>.json) не трогает. Возвращает освобождённые МБ."""
    freed = 0
    def rm(p):
        nonlocal freed
        try:
            if p.is_dir():
                freed += sum(f.stat().st_size for f in p.rglob('*') if f.is_file())
                shutil.rmtree(p, ignore_errors=True)
            elif p.exists():
                freed += p.stat().st_size
                p.unlink()
        except OSError:
            pass
    for suf in PROPS_TEMP:
        rm(PROPS / f'{name}{suf}')
    for p in OUT.glob(f'{name}-tmp-*'):
        rm(p)
    now = time.time()
    if PROPS.is_dir():
        for p in PROPS.iterdir():
            for suf in PROPS_TEMP:
                if p.name.endswith(suf) and now - p.stat().st_mtime > 86400:
                    base = p.name[:-len(suf)]
                    if suf != '-video.mp4' or (OUT / f'{base}.mp4').exists():   # без ролика silent-видео нужно для --audio-only
                        rm(p)
                    break
    if VID_CACHE.is_dir():
        for d in VID_CACHE.iterdir():
            if d.is_dir() and now - d.stat().st_mtime > VID_KEEP_DAYS * 86400:
                rm(d)
    return freed // 1048576


# ---------- обложка ----------
COVER_W, COVER_H = 1080, 1920
COVER_HOLD = 0.3                       # столько секунд первый кадр ролика = обложка (потом растворение 0,15 с)
COVER_BAD = ('sheet', 'check', 'tiktok', 'zoom', 'still', 'rhythm')   # служебные файлы — обложкой никогда
FIRST_FRAME_MAX = 6.0                  # средняя разница первого кадра mp4 и обложки (0–255, 270×480) — выше = не обложка
# зона (zone.mjs tiktok): текст — x 110…970, y 270…1440; сетка Instagram 3:4 — y 240…1680; всё важное — y 290…1650
PAPER = '#efe2c6'
INK = (42, 36, 32)
ACCENT = (138, 44, 51)
HY_FONT = ROOT / 'engine/fonts/NotoSerifArmenian-armenian.woff2'
LAT_FONT = ROOT / 'engine/fonts/NotoSerif-latin.woff2'


def cover_path(name):
    return OUT / f'{name}-cover.jpg'


def _repo(p):
    p = str(p)
    return ROOT / (p[5:] if p.startswith('repo:') else p)


def cover_meta(S, scene_path=None):
    """meta для обложки: из сцены; нет meta — строка календаря по имени g-rN (release, hook_text = пример первой фразы)."""
    m = dict(S.get('meta') or {})
    if not str(m.get('hook_text') or '').strip():
        name = S.get('name') or (Path(scene_path).stem if scene_path else '')
        rel = m.get('release') or (re.search(r'(r\d+)$', name) or [None, None])[1]
        row = vl.read_calendar().get(rel) if rel else None
        if not row or not row.get('example') or row['example'].startswith('('):
            raise SystemExit(f'обложка: нет meta.hook_text и нет готовой фразы в строке {rel or "?"} календаря')
        m.update(release=rel, hook_text=row['example'].strip(), hook_type=row['hook_type'], format=row['format'])
    return m


def cover_src(S, m):
    """Рисунок для обложки: meta.cover_src или первый рисунок планов/карточек (не подложка *_bg, не маска)."""
    if m.get('cover_src'):
        return _repo(m['cover_src'])
    cand = []
    for p in (S.get('plans') or []) + (S.get('cards') or []):
        for k in ('src', 'src2', 'srcs', 'img', 'image'):
            v = p.get(k)
            for s in (v if isinstance(v, list) else [v]):
                if isinstance(s, dict):
                    s = s.get('file') or s.get('src')
                if isinstance(s, str) and re.search(r'\.(webp|png|jpe?g)$', s, re.I):
                    cand.append(s)
    for s in cand:
        f = _repo(s)
        if f.exists() and not re.search(r'(_bg|_mask|_sky|_depth|_alpha)', f.name, re.I):
            return f
    raise SystemExit('обложка: в сцене нет рисунка (meta.cover_src = "repo:tests/<здание>/frames/<кадр>.webp")')


def _font(path, size, weight):
    from PIL import ImageFont
    f = ImageFont.truetype(str(path), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


# 26.11 (обложка r7): в армянском шрифте нет «» — были квадратики; «՞» без раскладки (raqm нет) стоял с дырой.
# Знак берёт шрифт по своему блоку: армянские — HY, остальные («», цифры, дефис) — латинский; «՞» садится на гласную.
_HY_MARKS = '\u055e\u055b\u055c'


def _font_for(ch, f_hy):
    if '\u0530' <= ch <= '\u058f' or '\ufb13' <= ch <= '\ufb17':
        return f_hy
    return _font(LAT_FONT, f_hy.size, 700)


def _mixed(draw, xy, text, f_hy, fill=None, measure=False):
    """Рисует (или меряет) строку посимвольно со своим шрифтом у каждого знака. -> ширина."""
    x, y = xy
    x0 = x
    for ch in text:
        f = _font_for(ch, f_hy)
        adv = draw.textlength(ch, font=f)
        if ch in _HY_MARKS:          # знак над гласной: без своей ширины, над концом прошлой буквы
            if not measure:
                draw.text((x - adv * 0.75, y), ch, font=f, fill=fill)
            x += adv * 0.15
            continue
        if not measure:
            draw.text((x, y), ch, font=f, fill=fill)
        x += adv
    return x - x0


def _wrap(draw, words, font, width):
    lines, cur = [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if _mixed(draw, (0, 0), t, font, measure=True) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _paper():
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new('RGB', (COVER_W, COVER_H), PAPER)
    pf = ROOT / 'engine/paper/old-paper-1.webp'
    if pf.exists():
        pp = Image.open(pf).convert('RGB').resize((COVER_W, COVER_H))
        im = Image.blend(im, pp, 0.85)
    # тетрадная клетка как в ролике (Paper.tsx): шаг 60, каждая пятая линия плотнее; умножение
    grid = Image.new('RGB', (COVER_W, COVER_H), (255, 255, 255))
    g = ImageDraw.Draw(grid)
    minor, major = (226, 228, 232), (206, 210, 218)   # rgba(45,63,94,.13/.22) на белом
    for x in range(0, COVER_W, 60):
        g.line([(x, 0), (x, COVER_H)], fill=major if x % 300 == 0 else minor, width=2 if x % 300 == 0 else 1)
    for y in range(0, COVER_H, 60):
        g.line([(0, y), (COVER_W, y)], fill=major if y % 300 == 0 else minor, width=2 if y % 300 == 0 else 1)
    from PIL import ImageChops
    im = ImageChops.multiply(im, grid)
    d = ImageDraw.Draw(im, 'RGBA')
    d.line([(96, 0), (96, COVER_H)], fill=(138, 44, 51, 56), width=2)   # поле тетради
    # виньетка
    v = Image.new('L', (COVER_W, COVER_H), 0)
    ImageDraw.Draw(v).ellipse([-260, -180, COVER_W + 260, COVER_H + 120], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new('RGB', (COVER_W, COVER_H), (60, 40, 22))
    im = Image.composite(im, Image.blend(im, dark, 0.30), v)
    return im


def cover_accent(S, name):
    """Цвет слова-вопроса обложки: палитра стиля ролика (пункт 8 — обложки разные, как и ролики), иначе цвет сайта."""
    f = style_path(name)
    if release_num(S) >= 11 and f.exists():
        try:
            J = json.loads(f.read_text(encoding='utf-8'))
            own = (S.get('brand') or {}).get('accent') if J['source'].get('palette') == 'brand.accent' else None
            return _hex(own or J['tables']['palette']['accent']) or ACCENT
        except (ValueError, KeyError, OSError):
            pass
    return ACCENT


def make_cover(S, scene_path=None, out=None):
    """content/out/<имя>-cover.jpg 1080×1920. Возвращает путь."""
    from PIL import Image, ImageDraw, ImageFilter
    name = S.get('name') or Path(scene_path).stem
    m = cover_meta(S, scene_path)
    hook = str(m['hook_text']).replace('*', '').strip()
    src = cover_src(S, m)
    im = _paper()
    # --- рисунок: вырезка 4:5 (или meta.cover_crop), паспарту, мягкая тень, лёгкий наклон ---
    art = Image.open(src).convert('RGB')
    aw, ah = art.size
    if m.get('cover_crop'):
        x0, y0, x1, y1 = m['cover_crop']
        art = art.crop((round(x0 * aw), round(y0 * ah), round(x1 * aw), round(y1 * ah)))
    else:
        r = 0.8
        if aw / ah > r:
            w = round(ah * r); x = (aw - w) // 2; art = art.crop((x, 0, x + w, ah))
        else:
            h = round(aw / r); y = max(0, min(ah - h, round(ah * 0.5 - h / 2))); art = art.crop((0, y, aw, y + h))
    box_w, box_h = 720, 860                                # рамка рисунка — между вопросом и низом обрезки 3:4
    s = min(box_w / art.width, box_h / art.height)
    art = art.resize((round(art.width * s), round(art.height * s)), Image.LANCZOS)
    mat = 20
    card = Image.new('RGB', (art.width + 2 * mat, art.height + 2 * mat), (255, 253, 247))
    card.paste(art, (mat, mat))
    ImageDraw.Draw(card).rectangle([mat - 1, mat - 1, mat + art.width, mat + art.height], outline=(214, 206, 190), width=1)
    ang = -1.2
    card_a = card.convert('RGBA').rotate(ang, resample=Image.BICUBIC, expand=True)
    cx, top = COVER_W // 2, 670
    px, py = cx - card_a.width // 2, top
    sh = Image.new('L', (COVER_W, COVER_H), 0)
    ImageDraw.Draw(sh).rectangle([px + 14, py + 30, px + card_a.width - 14, py + card_a.height + 16], fill=150)
    sh = sh.filter(ImageFilter.GaussianBlur(28))
    im = Image.composite(Image.new('RGB', im.size, (42, 30, 20)), im, sh.point(lambda v: int(v * 0.55)))
    im.paste(card_a, (px, py), card_a)
    # --- вопрос: Chka Serif Bold, слово с вопросом (՞/?) — цветом сайта; 1–3 строки в x 120…960, y 300…650 ---
    d = ImageDraw.Draw(im)
    acc = cover_accent(S, name)
    words = hook.split()
    for size in range(112, 50, -4):
        f = _font(HY_FONT, size, 700)
        lines = _wrap(d, words, f, 840)
        lh = round(size * 1.22)
        if len(lines) <= 3 and lh * len(lines) <= 350:
            break
    y = 300 + (350 - lh * len(lines)) // 2
    for ln in lines:
        x = (COVER_W - _mixed(d, (0, 0), ln, f, measure=True)) / 2
        for w in ln.split(' '):
            col = acc if re.search('[՞?]', w) else INK
            x += _mixed(d, (x, y), w, f, fill=col)
            x += d.textlength(' ', font=f)
        y += lh
    # --- подпись музея под рисунком (в обрезке 3:4, выше 1680) ---
    fb = _font(LAT_FONT, 34, 600)
    tag = 'chka.am'
    d.text(((COVER_W - d.textlength(tag, font=fb)) / 2, py + card_a.height + 16), tag, font=fb, fill=(42, 36, 32))
    out = Path(out or cover_path(name))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, 'JPEG', quality=92, optimize=True, progressive=True)
    return out


def _frame0(mp4):
    """Первый кадр mp4 → 270×480 серый (байты)."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(mp4), '-vf', 'scale=270:480,format=gray', '-frames:v', '1', '-f', 'rawvideo', '-'],
                       capture_output=True, env=_env())
    return r.stdout


def _env():
    return dict(os.environ, PATH=str(ROOT / '_bin') + os.pathsep + '/opt/homebrew/bin:/usr/local/bin:' + os.environ.get('PATH', ''))


def first_frame_diff(mp4, cover):
    from PIL import Image
    a = _frame0(mp4)
    if len(a) != 270 * 480:
        return None
    b = Image.open(cover).convert('L').resize((270, 480), Image.BILINEAR).tobytes()
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


# ---------- закон 09.12: обложка не дублирует обложки прошлых роликов того же здания ----------
COVER_DUP_MAX = 40        # dHash 16×16 (256 бит): расстояние ≤ порога = «дубль» (r24 старая против r12 = 29; разные ролики ≥ 60)


def cover_dhash(path, n=16):
    from PIL import Image
    px = list(Image.open(path).convert('L').resize((n + 1, n), Image.LANCZOS).getdata())
    return [1 if px[y * (n + 1) + x] > px[y * (n + 1) + x + 1] else 0 for y in range(n) for x in range(n)]


def _bld_key(s):
    return re.split(r'[\s(—,:]', str(s or '').strip().lower() or '?')[0]


def cover_dup_errors(name, cover=None):
    """Красное, если обложка похожа на обложку более раннего ролика того же здания (по календарю роликов)."""
    try:
        cal = vl.read_calendar()
    except Exception:
        return []
    m = re.fullmatch(r'g-(r\d+)', name)
    if not m or m.group(1) not in cal:
        return []
    me = int(m.group(1)[1:])
    key = _bld_key(cal[m.group(1)]['building'])
    cov = Path(cover) if cover else cover_path(name)
    if not cov.exists():
        return []
    mine, err = cover_dhash(cov), []
    for r, row in cal.items():
        n = int(r[1:])
        if n >= me or _bld_key(row['building']) != key:
            continue
        other = cover_path(f'g-{r}')
        if not other.exists():
            continue
        dist = sum(a != b for a, b in zip(mine, cover_dhash(other)))
        if dist <= COVER_DUP_MAX:
            err.append(f'обложка {cov.name} похожа на {other.name} (то же здание, расстояние {dist} ≤ {COVER_DUP_MAX}) — в сетке профиля выглядит дублем; нужна другая (фото, цвет, композиция)')
    return err



def publish_check(mp4, cover=None):
    """Причины, по которым ролик нельзя публиковать без настоящей обложки; пусто — можно."""
    mp4 = Path(mp4)
    name = mp4.stem
    err = []
    cov = Path(cover) if cover else mp4.parent / f'{name}-cover.jpg'   # обложка лежит рядом с роликом
    low = cov.name.lower()
    bad = [w for w in COVER_BAD if w in low]
    if bad:
        err.append(f'«{cov.name}» — служебный файл ({", ".join(bad)}) — обложкой быть не может; обложка — только {name}-cover.jpg')
    elif cov.name != f'{name}-cover.jpg':
        err.append(f'обложка «{cov.name}» — нужна ровно {name}-cover.jpg (её делает build_video.py)')
    if not mp4.exists():
        err.append(f'нет ролика {mp4}')
    if not cov.exists():
        err.append(f'нет обложки {cov} — публикация без обложки запрещена (python3 tools/build_video.py content/scenes/{name}.json)')
        return err
    from PIL import Image
    with Image.open(cov) as im:
        if im.size != (COVER_W, COVER_H) or im.format != 'JPEG':
            err.append(f'обложка {cov.name}: {im.format} {im.size[0]}×{im.size[1]} — нужна JPEG {COVER_W}×{COVER_H}')
    if mp4.exists():
        dlt = first_frame_diff(mp4, cov)
        if dlt is None:
            err.append(f'не прочитан первый кадр {mp4.name}')
        elif dlt > FIRST_FRAME_MAX:
            err.append(f'первый кадр {mp4.name} ≠ обложке (разница {dlt:.1f} > {FIRST_FRAME_MAX}) — ролик собран без обложки, пересобрать')
    err += cover_dup_errors(name, cov)
    return err


# ---------- голос в своей скорости, каждая фраза — один раз (26.11) ----------
def _sha1(f):
    import hashlib
    h = hashlib.sha1()
    with open(f, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def voice_path(name):
    return OUT / f'{name}-voice.json'


def voice_check(S, name, mp4=None):
    """Проверка голоса по итоговому миксу. -> (ошибки, отчёт); отчёт пишется в content/out/<имя>-voice.json."""
    mp4 = Path(mp4 or OUT / f'{name}.mp4').resolve()
    err, rep = [], {'mp4': str(mp4.relative_to(ROOT)) if ROOT in mp4.parents else str(mp4)}
    vj = OUT / f'{name}-vo.json'
    if silent(S):   # загадка без голоса (07.12): зелёное — только если голоса нет нигде
        if not mp4.exists():
            err.append(f'нет ролика {mp4}')
        err += [f'"voice": "none", а голос лежит: {f.relative_to(ROOT)}' for f in voice_files(name)]
        if not vj.exists():
            err.append(f'нет {vj.name} — сборка не записала, что голоса нет')
        elif json.loads(vj.read_text(encoding='utf-8')).get('voice'):
            err.append(f'"voice": "none", а в сборке стоял голос {json.loads(vj.read_text(encoding="utf-8")).get("voice")}')
        rep.update(errors=err, verdict='red' if err else 'green', sha1=_sha1(mp4) if mp4.exists() else None, voice='none')
        voice_path(name).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
        return err, rep
    src = next((ROOT / 'content/vo' / f'{name}.{e}' for e in ('mp3', 'wav', 'm4a') if (ROOT / 'content/vo' / f'{name}.{e}').exists()), None)
    if not mp4.exists():
        err.append(f'нет ролика {mp4}')
    elif not src:
        err.append(f'нет голоса content/vo/{name}.mp3 — ролик без голоса к посту не готов')
    elif not vj.exists():
        err.append(f'нет {vj.relative_to(ROOT)} — сборка не записала, как стоит голос')
    else:
        V = json.loads(vj.read_text(encoding='utf-8'))
        used = [str(x) for x in V.get('voice') or []]
        if used != [str(src.relative_to(ROOT))]:
            err.append(f'в ролике голос {used or "—"}, а не исходный {src.relative_to(ROOT)} — голос ставится целиком, как записан (без ужатых копий)')
        ph = V.get('phrases') or []
        if len(ph) != 1:
            err.append(f'голос разрезан на {len(ph)} кусков — у v3 голос идёт одним куском, как записан')
        if any(abs(float(p.get('tempo', 1)) - 1) > 1e-6 for p in ph):
            err.append('в сборке голос ускорен (tempo ≠ 1) — запрещено')
        if ph:
            at, frm = float(ph[0]['at']), float(ph[0]['file_from'])
            words = ROOT / 'content/vo' / f'{name}-words.json'
            dur = float(S.get('dur') or sum(float(p.get('dur') or 0) for p in S.get('plans') or []))
            r = subprocess.run(['python3', str(ROOT / 'content/remotion/voice_natural.py'), str(mp4), str(src), f'{at}', f'{frm}',
                                str(words) if words.exists() else '-', f'{dur}'], capture_output=True, text=True, env=_env())
            try:
                res = json.loads(r.stdout.strip().split('\n')[-1])
            except ValueError:
                res = {'errors': [f'voice_natural.py не отработал: {r.stderr.strip()[-300:]}']}
            rep.update(res)
            err += res.get('errors', [])
    rep.update(errors=err, verdict='red' if err else 'green', sha1=_sha1(mp4) if mp4.exists() else None,
               voice=str(src.relative_to(ROOT)) if src else None)
    rep.pop('speech', None)
    voice_path(name).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    return err, rep


def pron_errors(name):
    """Пункт 9 починки (29.11): текст голоса готов для диктора. Красное: цифры/латиница после словаря; озвучка сделана с другого текста
    или до правки словаря (content/vo/<имя>-pron.json от vo_eleven). Слова «на прослушку» — не красное, печатаются в publish-check."""
    try:
        import vo_eleven as VE
        sc = ROOT / 'content/scenes' / f'{name}.json'
        ph, notes, lint = VE.spoken_phrases(name, json.loads(sc.read_text(encoding='utf-8')) if sc.exists() else None)
    except SystemExit:
        return [], []     # нет текста голоса — это ловит voice_check
    err = [f'голос: {x}' for x in lint]
    rec = ROOT / 'content/vo' / f'{name}-pron.json'
    if rec.exists():
        R = json.loads(rec.read_text(encoding='utf-8'))
        if R.get('spoken_sha1') != VE.spoken_sha1(ph):
            err.append(f'голос озвучен с другого текста (текст ролика или словарь content/remotion/assets/pronunciation.json менялись после озвучки) — переозвучить: python3 tools/vo_eleven.py {name}')
    return err, [n for n in notes if 'наблюдения' in n]


def screen_mp4(mp4):
    """Формат 07 «живой музей» (07.12): ролик — запись экрана сайта (tools/build_site_video.py), отчёт <имя>-screen.json."""
    f = Path(mp4).parent / f'{Path(mp4).stem}-screen.json'
    try:
        return f.exists() and json.loads(f.read_text(encoding='utf-8')).get('format') == '07'
    except ValueError:
        return False


def screen_publish_errors(mp4):
    """Запись экрана: размер, 60 к/с, 12–15 с, звук есть и тихий, меню и кнопок в кадре нет, ошибок движка нет."""
    R = json.loads((Path(mp4).parent / f'{Path(mp4).stem}-screen.json').read_text(encoding='utf-8'))
    return [f'запись экрана красная: {e}' for e in R.get('errors', [])] or ([] if R.get('verdict') == 'green' else ['запись экрана красная'])


def silent_mp4(mp4):
    """Ролик собран как загадка без голоса: его -voice.json говорит "voice": "none"."""
    f = voice_path(Path(mp4).stem)
    try:
        return f.exists() and json.loads(f.read_text(encoding='utf-8')).get('voice') == 'none'
    except ValueError:
        return False


def caption_publish_errors(mp4):
    """Загадка без голоса (07.12): знак и адрес не звучат — значит, подпись поста обязана их нести."""
    if not (silent_mp4(mp4) or screen_mp4(mp4) or v2_mp4(mp4)):
        return []
    f = Path(mp4).parent / f'{Path(mp4).stem}-caption.txt'
    if not f.exists():
        return [f'без голоса: нет подписи поста {f.name} — в ней обязательны «{SIGN}» и chka.am']
    tx = f.read_text(encoding='utf-8')
    return [f'без голоса: в подписи {f.name} нет «{w}»' for w in (SIGN, 'chka.am') if w not in tx]


def pron_publish_errors(mp4):
    if silent_mp4(mp4):
        return []   # голоса нет — произносить нечего
    m = re.match(r'g-r(\d+)$', Path(mp4).stem)
    return pron_errors(Path(mp4).stem)[0] if m and int(m.group(1)) >= 11 else []


def voice_publish_errors(mp4):
    mp4 = Path(mp4)
    f = voice_path(mp4.stem)
    if not f.exists():
        return [f'голос не проверен: нет {f.name} (python3 tools/build_video.py --voice-check content/scenes/{mp4.stem}.json)']
    R = json.loads(f.read_text(encoding='utf-8'))
    if mp4.exists() and R.get('sha1') != _sha1(mp4):
        return [f'{f.name} — от другой сборки (mp4 изменился) — проверить голос заново (--voice-check)']
    if R.get('verdict') != 'green':
        return [f'голос красный: {e}' for e in R.get('errors', [])] or ['голос красный']
    return []


def text_publish_errors(mp4):
    """Текст в кадре (пункт 1 починки монтажа, 28.11): покадровая проверка content/remotion/audit_text.mjs, отчёт <имя>-textaudit.json.
    Красный отчёт — не публиковать. Отчёта нет — ошибка у роликов, где проверка уже есть в сборке (релиз r11 и дальше); старые rN без неё."""
    mp4 = Path(mp4)
    f = mp4.parent / f'{mp4.stem}-textaudit.json'
    if not f.exists():
        m = re.match(r'g-r(\d+)$', mp4.stem)
        return [f'текст в кадре не проверен: нет {f.name} (пересобрать: python3 tools/build_video.py content/scenes/{mp4.stem}.json)'] if m and int(m.group(1)) >= 11 else []
    R = json.loads(f.read_text(encoding='utf-8'))
    if R.get('verdict') != 'green':
        # группы текста и рамок идут одним отчётом (пункт 2 починки монтажа, 28.11): у рамок k = frame-* / corner
        # движение фото (пункт 4 починки, 29.11): k = motion-*, over — превышение потолка (px/с или доля/с)
        def kind(k):
            return 'рамка/уголок' if k.startswith(('frame', 'corner')) else 'движение фото' if k.startswith('motion') else 'текст вылезает'
        return [f'{kind(str(g.get("k", "")))}: {g["what"]} «{g["s"]}» с {g["from"]} по {g["to"]} с (на {g["over"]}{"" if str(g.get("k", "")).startswith("motion") else " px"})' for g in R.get('groups', [])] or ['текст в кадре красный']
    m = re.match(r'g-r(\d+)$', mp4.stem)
    if m and int(m.group(1)) >= 11 and int(R.get('frame_checked') or 0) < 2:
        return [f'рамки и уголки не проверены: в {f.name} нет frame_checked ≥ 2 (пересобрать: python3 tools/build_video.py content/scenes/{mp4.stem}.json)']
    if m and int(m.group(1)) >= 11 and int(R.get('motion_checked') or 0) < 4:
        return [f'движение фото не проверено: в {f.name} нет motion_checked ≥ 4 (пересобрать: python3 tools/build_video.py content/scenes/{mp4.stem}.json)']
    # пункт 7 починки (29.11): живой фон — у r11+ метка покадровой проверки фона и зелёный отчёт «фон как бумага»
    if m and int(m.group(1)) >= 11:
        if int(R.get('backdrop_checked') or 0) < 7:
            return [f'живой фон не проверен: в {f.name} нет backdrop_checked ≥ 7 (пересобрать: python3 tools/build_video.py content/scenes/{mp4.stem}.json)']
        bg = mp4.parent / f'{mp4.stem}-bgcheck.json'
        if not bg.exists():
            return [f'живой фон: нет {bg.name} — проверка «фон читается как бумага» не прошла (пересобрать)']
        B = json.loads(bg.read_text(encoding='utf-8'))
        if B.get('verdict') != 'green':
            return B.get('errors') or ['живой фон: фон как бумага — красный']
    return []


def main(argv):
    if '--publish-check' in argv:
        i = argv.index('--publish-check')
        nxt = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else ''
        scene_p = next((a for a in argv if a.endswith('.json')), None)
        if nxt.endswith('.json'):
            scene_p, nxt = nxt, ''
        mp4 = nxt or (str(OUT / f'{Path(scene_p).stem}.mp4') if scene_p else '')   # имя сцены → content/out/<имя>.mp4
        if not mp4:
            print('--publish-check: нужен content/out/<имя>.mp4 или content/scenes/<имя>.json', file=sys.stderr)
            return 4
        cov = argv[argv.index('--cover') + 1] if '--cover' in argv else None
        if v2_mp4(mp4):   # V2: голоса и шаблонного текста нет — свои проверки качества (<имя>-v2.json)
            bad = publish_check(mp4, cov) + v2_publish_errors(mp4) + caption_publish_errors(mp4)
            if bad:
                print(f'СТОП: {Path(mp4).name} не публикуется:', file=sys.stderr)
                for b in bad:
                    print(f'  ✗ {b}', file=sys.stderr)
                return 4
            R = json.loads((Path(mp4).parent / f'{Path(mp4).stem}-v2.json').read_text(encoding='utf-8'))
            print(f'обложка: зелёная — {Path(mp4).stem}-cover.jpg (1080×1920, первый кадр ролика = обложка)')
            print(f'V2-{R.get("v2")}: зелёный — {R["size"]}, {R["fps"]} к/с, {R["dur"]} с, {R["lufs"]} LUFS, пик {R["peak_dbfs"]} dBFS, '
                  f'увеличение ≤ ×{max(x["upscale"] for x in R["shots"])}, резкость ≥ {min(x["sharp"] for x in R["shots"])}, текст в зоне TikTok')
            print(f'голос: нет (V2); подпись поста несёт «{SIGN}» и chka.am')
            return 0
        scr = screen_mp4(mp4)   # формат 07: голоса, произношения и текста в кадре нет — проверки шаблонных роликов к записи экрана не применяются
        bad = (publish_check(mp4, cov) + (screen_publish_errors(mp4) if scr else voice_publish_errors(mp4) + pron_publish_errors(mp4)
               + text_publish_errors(mp4)) + caption_publish_errors(mp4))
        if bad:
            print(f'СТОП: {Path(mp4).name} не публикуется — обложка / голос:', file=sys.stderr)
            for b in bad:
                print(f'  ✗ {b}', file=sys.stderr)
            return 4
        print(f'обложка: зелёная — {Path(mp4).with_name(Path(mp4).stem + "-cover.jpg")} (1080×1920, первый кадр ролика = обложка)')
        if scr:
            print('запись экрана (формат 07): зелёная — 1080×1920, 60 к/с, 12–15 с, музыка тихо, меню и кнопок в кадре нет, голоса нет')
            return 0
        if silent_mp4(mp4):
            print(f'голос: нет — загадка без голоса ({voice_path(Path(mp4).stem).name}: "voice": "none", голоса в сборке нет; тот же mp4); '
                  f'подпись поста несёт «{SIGN}» и chka.am')
        else:
            print(f'голос: зелёный — {voice_path(Path(mp4).stem).name} (темп 1,000, паузы не резаны, повторов нет; тот же mp4)')
        if re.match(r'g-r(\d+)$', Path(mp4).stem) and int(Path(mp4).stem[3:]) >= 11 and not silent_mp4(mp4):
            print('произношение: зелёное — цифры и аббревиатуры в голосе записаны словами, озвучка совпадает со словарём')
            for w in pron_errors(Path(mp4).stem)[1]:
                print(f'  · {w}')
        if (Path(mp4).parent / f'{Path(mp4).stem}-textaudit.json').exists():
            print('текст в кадре: зелёный — ни одна буква не вылезает за плашку, рамку и безопасный кадр ни в одном кадре')
            print('рамки и уголки: зелёные — поле паспарту ровное, скругления концентричны, щелей между фото и рамкой нет, уголки на 12 px от края рамки')
            print('движение фото: зелёное — проезда вбок внутри рамки нет, наезд и вверх-вниз под потолком скорости, рывков нет ни в одном кадре')
            bg = Path(mp4).parent / f'{Path(mp4).stem}-bgcheck.json'
            if bg.exists():
                B = json.loads(bg.read_text(encoding='utf-8'))
                low = min([r['paper'] for r in B.get('stills') or []] or [1])
                print(f'живой фон: зелёный — части {" → ".join(B.get("parts") or [])}; мотивы движутся не быстрее потолка; голый фон читается как бумага (мин. {int(low * 100)} %)')
        sp = style_path(Path(mp4).stem)
        if sp.exists():
            J = json.loads(sp.read_text(encoding='utf-8'))
            print('стиль ролика: ' + ' · '.join(f'{k} {v}' for k, v in J['style'].items()) + ' — не как у прошлых ('
                  + ', '.join(x['файл'] for x in J.get('past') or []) + ')')
        return 0
    if '--voice-check' in argv:   # python3 tools/build_video.py --voice-check content/scenes/<имя>.json [content/out/<имя>.mp4]
        scene_p = next((a for a in argv if a.endswith('.json')), None)
        if not scene_p:
            print('--voice-check: нужен content/scenes/<имя>.json', file=sys.stderr)
            return 2
        S = json.loads(Path(scene_p).read_text(encoding='utf-8'))
        name = S.get('name') or Path(scene_p).stem
        mp4 = next((a for a in argv if a.endswith('.mp4')), None)
        bad, rep = voice_check(S, name, mp4)
        for b in bad:
            print(f'  ✗ {b}', file=sys.stderr)
        print(f'голос: {"красный" if bad else "зелёный"} — темп ×{rep.get("tempo")}, сдвиг {rep.get("drift_max")} с, '
              f'найден на {rep.get("found_share")} кусков, повторов {len(rep.get("repeats") or [])} → {voice_path(name).relative_to(ROOT)}')
        return 7 if bad else 0
    if '--empty-check' in argv:   # python3 tools/build_video.py --empty-check content/out/<имя>.mp4 [content/scenes/<имя>.json]
        i = argv.index('--empty-check')
        scene_p = next((a for a in argv if a.endswith('.json')), None)
        bad = law_empty(argv[i + 1], json.loads(Path(scene_p).read_text(encoding='utf-8')) if scene_p else None)
        for b in bad:
            print(f'  ✗ {b}', file=sys.stderr)
        return 6 if bad else 0
    if '--paper-check' in argv:   # python3 tools/build_video.py --paper-check <имя> — пункт 7: голый фон из последнего textaudit читается как бумага
        name = argv[argv.index('--paper-check') + 1]
        name = Path(name).stem if name.endswith(('.json', '.mp4')) else name
        bad, rep = law_paper(name)
        for b in bad:
            print(f'  ✗ {b}', file=sys.stderr)
        if rep:
            print(f'фон как бумага: {rep["verdict"]} — ' + ', '.join(f'{r["what"]} {int(r["paper"] * 100)} %' for r in rep['stills']))
        else:
            print('фон как бумага: у ролика нет живого фона')
        return 6 if bad else 0
    if '--cover-only' in argv:
        scene = next((a for a in argv if a.endswith('.json')), None)
        S = json.loads(Path(scene).read_text(encoding='utf-8'))
        p = make_cover(S, scene)
        print(f'обложка: {p.relative_to(ROOT)}')
        return 0
    scene = next((a for a in argv if a.endswith('.json')), None)
    if '--stdin' in argv:
        print('СТОП: сцену — только файлом content/scenes/<имя>.json (иначе нечем проверить закон роликов)', file=sys.stderr)
        return 3
    if scene:
        S = json.loads(Path(scene).read_text(encoding='utf-8'))
        bad = gate(S)
        if bad:
            print(f'СТОП: ролик {S.get("name") or scene} не собирается — закон роликов (_private/content-calendar.md):', file=sys.stderr)
            for b in bad:
                print(f'  ✗ {b}', file=sys.stderr)
            return 3
        print(f'закон роликов: зелёный ({S["meta"]["release"]}, формат {S["meta"]["format"]}, «{S["meta"]["hook_type"]}»)')
        sp = write_style(S, past_of(S), scene)
        if sp:
            J = json.loads(sp.read_text(encoding='utf-8'))
            print('стиль ролика: ' + ' · '.join(f'{k} {v}' + ('' if J['source'].get(k) in ('сцена', 'meta.opening') else f' ({J["source"][k]})') for k, v in J['style'].items())
                  + ' — не как у прошлых: ' + ('; '.join(f'{x["файл"]} {"/".join(str(v) for v in (x["style"] or {}).values())}' for x in J['past']) or 'прошлых нет'))
        if '--gate-only' in argv:
            return 0
        if S.get('v2'):
            return build_v2(S, scene, argv)
    elif not any(a in argv for a in NO_SCENE):
        print('нужен сценарий: python3 tools/build_video.py content/scenes/<имя>.json', file=sys.stderr)
        return 2
    env = _env()
    if not any(a in argv for a in ('--gate-only', '--check', '--rhythm', '--still', '--voice-check', '--silences', '--measure')):
        mb = sweep_stale_tmp()
        if mb:
            print(f'место: убраны брошенные бандлы Remotion в temp, {mb} МБ')
        stop = need_space('сборка ролика')
        if stop:
            print(stop, file=sys.stderr)
            return 8
    video = scene and not any(a in argv for a in NO_VIDEO) and '--audio-only' not in argv
    extra = []
    if video:
        # обложка — до рендера: она же первый кадр ролика (Items.tsx, kind 'cover')
        cov = make_cover(S, scene)
        print(f'обложка: {cov.relative_to(ROOT)} (1080×1920; первый кадр ролика, {str(COVER_HOLD).replace(".", ",")} с)')
        extra = ['--cover', str(cov), '--cover-hold', str(COVER_HOLD)]
    rc = subprocess.call(['node', str(ROOT / 'content/remotion/build.mjs')] + argv + extra, cwd=ROOT, env=dict(env, CHKA_LAW_OK='1'))
    if rc == 0 and video:
        name = S.get('name') or Path(scene).stem
        bad = publish_check(OUT / f'{name}.mp4')
        if bad:
            print('СТОП: обложка ролика красная:', file=sys.stderr)
            for b in bad:
                print(f'  ✗ {b}', file=sys.stderr)
            return 5
        print(f'обложка: зелёная — первый кадр {name}.mp4 = {name}-cover.jpg')
        bad = law_empty(OUT / f'{name}.mp4', S)
        if bad:
            print(f'СТОП: ролик {name} не выходит — пустой кадр:', file=sys.stderr)
            for b in bad:
                print(f'  ✗ {b}', file=sys.stderr)
            return 6
        print(f'пустота: зелёная — пустой бумаги больше {int(EMPTY_MAX * 100)} % поля дольше {EMPTY_SEC:g} с нигде нет')
        bad, rep = law_paper(name)
        if bad:
            print(f'СТОП: ролик {name} не выходит — живой фон ослабил бы проверку пустоты:', file=sys.stderr)
            for b in bad:
                print(f'  ✗ {b}', file=sys.stderr)
            return 6
        if rep:
            low = min([r['paper'] for r in rep['stills']] or [1])
            print(f'живой фон: зелёный — голый фон каждой части и стыка читается как бумага (мин. {int(low * 100)} %)')
        if S.get('plans'):
            bad, rep = voice_check(S, name)
            if bad:
                print(f'СТОП: ролик {name} не выходит — голос (темп / повторы / обрезка):', file=sys.stderr)
                for b in bad:
                    print(f'  ✗ {b}', file=sys.stderr)
                return 7
            print('голос: нет — загадка без голоса, голоса в сборке нет' if silent(S) else
                  f'голос: зелёный — темп ×{rep.get("tempo")}, сдвиг кусков ≤ {rep.get("drift_max")} с, '
                  f'найден на {rep.get("found_share")} кусков, повторов нет')
    if rc == 0 and scene and not any(a in argv for a in NO_VIDEO):
        mb = cleanup_build(S.get('name') or Path(scene).stem)
        print(f'место: временные файлы сборки убраны, освобождено {mb} МБ; свободно {free_gb(OUT):.1f} ГБ')
        row = vl.add(scene)
        print(f'журнал роликов: {vl.stats_path()} ← {row["дата"]} {row["ролик"]} {row["файл"]} {row["формат"]} «{row["тип вопроса"]}»')
    return rc


def build_v2(S, scene, argv):
    """V2: сборка content/remotion/v2/build_v2.py (там же проверки качества) → обложка = первый кадр → журнал роликов."""
    if '--check' in argv:
        return 0
    stop = need_space('сборка ролика V2')
    if stop:
        print(stop, file=sys.stderr)
        return 8
    rc = subprocess.call([sys.executable, str(ROOT / 'content/remotion/v2/build_v2.py'), scene], cwd=ROOT, env=_env())
    if rc != 0:
        print(f'СТОП: V2 {S["name"]} красный (проверки качества — content/out/{S["name"]}-v2.json)', file=sys.stderr)
        return rc
    name = S.get('name') or Path(scene).stem
    bad = publish_check(OUT / f'{name}.mp4')
    if bad:
        for b in bad:
            print(f'  ✗ {b}', file=sys.stderr)
        return 5
    print(f'обложка: зелёная — первый кадр {name}.mp4 = {name}-cover.jpg')
    row = vl.add(scene)
    print(f'журнал роликов: {vl.stats_path()} ← {row["дата"]} {row["ролик"]} {row["файл"]} {row["формат"]} «{row["тип вопроса"]}»')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
