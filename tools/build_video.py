#!/usr/bin/env python3
"""Сборка ролика с ffmpeg из _bin: python3 tools/build_video.py content/scenes/<имя>.json [доп. ключи]

Перед сборкой — проверка по закону роликов (_private/content-calendar.md, решение Нарека 25.11). Сцена обязана иметь
  "meta": {"release": "r6", "format": "01", "hook_type": "помнишь?", "hook_text": "Լենինի արձանը հիշո՞ւմ ես"}
и сборка ПАДАЕТ (код 3), если формат или тип вопроса не те, что в строке rN календаря; формат — как у одного из двух
прошлых роликов; тип вопроса — как у прошлого; hook_text — не вопрос, или его не видно и не слышно в первые 1,5 с.
Прошлые ролики — _private/content-stats.md (tools/video_log.py); после удачной сборки строка ролика пишется туда сама.
  --gate-only — только проверка, без сборки. Обхода у проверки нет: красное — править сцену, не проверку.
"""
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import video_log as vl

HOOK_SEC = 1.5
HS = '1,5'  # для сообщений
NO_VIDEO = ('--check', '--rhythm', '--still', '--dry', '--frames', '--gate-only')  # режимы, после которых ролика в журнал нет
NO_SCENE = ('--silences', '--measure')  # служебные замеры без сценария


def _plans_text(S, until):
    t, acc = 0.0, []
    for p in S.get('plans') or []:
        if t < until and p.get('text'):
            acc.append(str(p['text']))
        t += float(p.get('dur') or 0)
    return ' '.join(acc)


def hook_seen_heard(S, hook):
    """Ошибки «вопрос не виден / не слышен в первые 1,5 с» (как build.mjs ставит подписи и голос)."""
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


def gate(S, calendar=None, stats=None):
    """Список причин, по которым ролик не может выйти; пусто — можно собирать."""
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
    if kind not in vl.HOOK_TYPES:
        err.append(f'meta.hook_type «{kind}» — не тип из календаря: {" / ".join(vl.HOOK_TYPES)}')
    try:
        cal = vl.read_calendar(calendar)
    except FileNotFoundError as e:
        return err + [f'{e} — без закона ролик не собирается']
    row = cal.get(rel)
    if not row:
        return err + [f'meta.release «{rel}»: строки {rel} в календаре нет (есть: {", ".join(cal) or "ничего"}) — советник дописывает строки по средам']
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
    return err + hook_seen_heard(S, hook)


def main(argv):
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
        if '--gate-only' in argv:
            return 0
    elif not any(a in argv for a in NO_SCENE):
        print('нужен сценарий: python3 tools/build_video.py content/scenes/<имя>.json', file=sys.stderr)
        return 2
    env = dict(os.environ, PATH=str(ROOT / '_bin') + os.pathsep + '/opt/homebrew/bin:/usr/local/bin:' + os.environ.get('PATH', ''))
    rc = subprocess.call(['node', str(ROOT / 'content/remotion/build.mjs')] + argv, cwd=ROOT, env=env)
    if rc == 0 and scene and not any(a in argv for a in NO_VIDEO):
        row = vl.add(scene)
        print(f'журнал роликов: {vl.stats_path()} ← {row["дата"]} {row["ролик"]} {row["файл"]} {row["формат"]} «{row["тип вопроса"]}»')
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
