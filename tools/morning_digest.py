#!/usr/bin/env python3
"""Утренняя сводка без ИИ -> report/digest/ГГГГ-ММ-ДД.md (одна страница, <= 60 строк). Только чтение, наружу ничего не уходит
(кроме запросов на чтение к Cloudflare/Polar через tools/sales_report.py; ключи и адреса не печатаются).

  python3 tools/morning_digest.py            # сводка за сегодня (данные за вчера)
  python3 tools/morning_digest.py --date 2026-12-09
  python3 tools/morning_digest.py --offline  # без сети: сайт и Polar пропустить

Источники: _private/content-stats.json (просмотры; вчерашний прирост = разница со снимком в _private/digest-state.json),
Cloudflare + Polar (как tools/sales_report.py), _private/comments/ГГГГ-ММ-ДД.md и seen.json, report/google-fleet/today.md,
_private/runs/_runner.out и *.log (строки START/END), df. Запуск в 10:15 — report/digest/launchd.txt."""
import sys, os, re, json, shutil, argparse, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
OUT = ROOT / 'report' / 'digest'
STATS = ROOT / '_private' / 'content-stats.json'
STATE = ROOT / '_private' / 'digest-state.json'
COMM = ROOT / '_private' / 'comments'
FLEET = ROOT / 'report' / 'google-fleet' / 'today.md'
RUNS = ROOT / '_private' / 'runs'
MAX_LINES = 60


def jload(p, default=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return default


def n(x): return '{:,}'.format(int(x)).replace(',', ' ')


# ---------- просмотры роликов ----------
# Плитки заставки: три — TikTok, YouTube, «Instagram + Facebook». Meta в content-stats отдаёт кросспост одной строкой
# «instagram+facebook» (отдельный facebook — одна строка), поэтому все три ключа Meta считаются одной плиткой.
META = 'instagram+facebook'
TILE_OF = {'tiktok': 'tiktok', 'youtube': 'youtube', 'instagram': META, 'instagram+facebook': META, 'facebook': META}
TILE_ORDER = ['tiktok', 'youtube', META]
HIST_DAYS = 7


def view_gains(cur, snaps):
    """Прирост за сутки по парам «видео|платформа». cur — сегодняшние просмотры {ключ: число}; snaps — прежние снимки (по порядку дат).
    Считаем только пары, которые есть и сегодня, и в последнем прежнем снимке. Просмотры не уменьшаются: база пары — максимум
    по последним снимкам (нулевой «сбойный» снимок её не обнуляет), а число ниже базы — ошибка сбора: прирост 0, пара в bad,
    «всего» не падает. Возвращает (gain, total, bad): gain и total — {ключ: число}, bad — список ключей-ошибок."""
    gain, total, bad = {}, {}, []
    last = snaps[-1] if snaps else None
    for k, v in cur.items():
        total[k] = v
        if last is None or k not in last: continue
        base = max([sn[k] for sn in snaps[-HIST_DAYS:] if k in sn and sn[k] is not None] or [0])
        if v < base:
            bad.append(k); total[k] = base; gain[k] = 0
        else:
            gain[k] = v - base
    return gain, total, bad


def views_block(today, notes):
    d = jload(STATS)
    if not d: return ['нет _private/content-stats.json (stats_collect не запускался)'], None
    cur = {}
    for r in d.get('rows', []):
        if r.get('missing') or r.get('views') is None: continue
        cur['%s|%s' % (r['id'], r['platform'])] = r['views']
    st = jload(STATE, {}) or {}
    snaps = [st[k] for k in sorted(st) if k < today.isoformat()]
    first = not snaps
    st[today.isoformat()] = cur
    try: STATE.write_text(json.dumps(st, ensure_ascii=False), encoding='utf-8')
    except Exception: pass
    coll = (d.get('collected') or '')[:10]
    if coll and coll < (today - dt.timedelta(days=1)).isoformat():
        notes.append('цифры роликов устарели: сняты %s' % coll)
    gain, tot, bad = view_gains(cur, snaps)
    lines, plat = [], {}
    for k, v in tot.items():
        pl = TILE_OF.get(k.split('|')[1], k.split('|')[1])
        a = plat.setdefault(pl, [0, 0])
        a[0] += v
        a[1] += gain.get(k, 0)
    if first: lines.append('(первый снимок — прироста за сутки пока нет, показаны всего просмотров)')
    for pl in TILE_ORDER + [p for p in plat if p not in TILE_ORDER]:
        if pl not in plat: continue
        t, g = plat[pl]
        lines.append('- %s: всего %s%s' % (pl, n(t), (', за сутки %+d' % g) if not first else ''))
    if not first:
        best = sorted(((g, k) for k, g in gain.items() if g > 0), reverse=True)[:5]
        if best: lines.append('Лучшие за сутки: ' + '; '.join('%s %s %+d' % (k.split('|')[0], TILE_OF.get(k.split('|')[1], k.split('|')[1]), g) for g, k in best))
    if bad:
        notes.append('ошибка сбора просмотров (число упало, не учтено): ' + ', '.join(sorted(bad)[:4]) + ('…' if len(bad) > 4 else ''))
        lines.append('Не учтено как ошибка сбора (просмотры не уменьшаются): %d — %s' % (len(bad), ', '.join(sorted(bad)[:6])))
    errs = d.get('errors') or []
    if errs: lines.append('Не прочитано: %d площадок/строк' % len(errs))
    total = sum(v[0] for v in plat.values())
    day_total = sum(v[1] for v in plat.values()) if not first else None
    return lines, (total, day_total)


# ---------- сайт и лавка ----------
def site_block(today, offline, notes):
    if offline: return ['пропущено (--offline)'], None
    try:
        import sales_report as sr
    except Exception:
        return ['sales_report.py не импортируется'], None
    k = sr.load_keys()
    if any(not k.get(x) for x in ('cloudflare_api_token', 'cloudflare_account_id', 'polar_token')):
        return ['нет ключей в _private/sales-keys.json — пропущено'], None
    y = today - dt.timedelta(days=1)
    a = dt.datetime.combine(y, dt.time(0, 0), dt.timezone.utc); b = a + dt.timedelta(days=1)
    lines, res = [], {}
    try:
        s = sr.summarize(sr.fetch_cloudflare(k, a, b), [], None, None)
        p = s['pages']
        lines.append('Сайт за %s (UTC): визитов %s, просмотров %s; лавка /buy→/pay→/thanks: %s→%s→%s' % (
            y.isoformat(), n(s['visits']), n(s['views']), n(s['funnel']['/buy']), n(s['funnel']['/pay']), n(s['funnel']['/thanks'])))
        srcs = sorted(s['sources'].items(), key=lambda kv: -kv[1])[:4]
        if srcs: lines.append('Откуда: ' + ', '.join('%s %s' % (a_, n(v)) for a_, v in srcs))
        res['visits'] = s['visits']; res['buy'] = s['funnel']['/buy']
    except Exception as e:
        lines.append('Cloudflare: не получилось (%s)' % str(e)[:80]); notes.append('Cloudflare не ответил')
    try:
        o = [x for x in sr.fetch_polar(k, a, b)]
        s2 = sr.summarize([], o, None, None)
        lines.append('Заказы Polar за сутки: %d (надпись %d, обои %d), сумма %s, возвратов %d' % (
            s2['orders'], s2['products']['inscription']['n'], s2['products']['wallpapers']['n'], sr.money(s2['gross']), s2['refunded']))
        res['orders'] = s2['orders']
        bal = sr.fetch_balance(k)
        if bal is not None: lines.append('Баланс к выводу: %s (цель %s)' % (sr.money(bal / 100), sr.money(sr.GOAL_WITHDRAW)))
    except Exception as e:
        lines.append('Polar: не получилось (%s)' % str(e)[:80]); notes.append('Polar не ответил')
    return lines, res


# ---------- комментарии ----------
def score(c):
    t = c.get('text') or ''
    return len(t) + (80 if '?' in t or '՞' in t else 0)


def comments_block(today):
    seen = jload(COMM / 'seen.json', {}) or {}
    items = list((seen.get('items') or {}).values())
    since = (dt.datetime.combine(today, dt.time(0, 0)) - dt.timedelta(days=1)).astimezone(dt.timezone.utc).isoformat()
    new = [c for c in items if (c.get('firstSeen') or '') >= since[:19] and not c.get('replied')]
    if not items: return ['нет _private/comments/seen.json (comments_collect не запускался)'], 0
    lines = ['Новых за сутки: %d (всего в учёте %d, без ответа %d)' % (len(new), len(items), sum(1 for c in items if not c.get('replied')))]
    for c in sorted(new, key=score, reverse=True)[:5]:
        t = re.sub(r'\s+', ' ', c.get('text') or '')[:110]
        lines.append('- [%s] %s: %s' % (c.get('platform', '?'), (c.get('author') or '?')[:20], t))
    return lines, len(new)


# ---------- флот Google ----------
def fleet_block():
    if not FLEET.exists(): return ['нет report/google-fleet/today.md (флот не отчитался)']
    txt = [l.rstrip() for l in FLEET.read_text(encoding='utf-8').splitlines() if l.strip()]
    key = [l for l in txt if re.search(r'приш|готов|ждёт|ждет|приём|прием|упал|ошиб|done|wait|fail', l, re.I)]
    pick = (key or txt)[:6]
    return ['- ' + re.sub(r'^[#\-\*\s]+', '', l)[:130] for l in pick]


# ---------- очередь «C» ----------
def runs_block(today, notes):
    since = dt.datetime.combine(today, dt.time(0, 0)) - dt.timedelta(days=1)
    done, failed, running = [], [], []
    for lg in RUNS.glob('*.log'):
        try:
            if dt.datetime.fromtimestamp(lg.stat().st_mtime) < since: continue
            tail = lg.read_text(encoding='utf-8', errors='replace')[-6000:]
        except Exception: continue
        ms = re.findall(r'^(START|END) (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(?: code=(\d+))?', tail, re.M)
        if not ms: continue
        kind, ts, code = ms[-1]
        name = lg.stem
        if kind == 'START': running.append(name); continue
        if dt.datetime.fromisoformat(ts) < since: continue
        (done if code == '0' else failed).append('%s(%s)' % (name, code) if code != '0' else name)
        if code != '0': failed[-1] = '%s code=%s' % (name, code)
    lines = ['Готово за сутки: %d%s' % (len(done), (' — ' + ', '.join(sorted(done)[:8]) + ('…' if len(done) > 8 else '')) if done else '')]
    lines.append('Упало: %d%s' % (len(failed), (' — ' + ', '.join(failed[:6])) if failed else ''))
    if running: lines.append('Идёт сейчас/оборвано: ' + ', '.join(sorted(running)[:5]))
    ro = RUNS / '_runner.out'
    if ro.exists():
        try:
            with open(ro, 'rb') as f:
                f.seek(0, 2); f.seek(max(0, f.tell() - 20000))
                tl = f.read().decode('utf-8', 'replace').splitlines()
            lim = sum(1 for l in tl if 'лимит' in l)
            last = [l for l in tl if re.match(r'\d\d:\d\d (fast )?(старт|готово)', l)][-1:]
            lines.append('Раннер: лимитных пауз в хвосте лога %d%s' % (lim, ('; последнее: ' + last[0]) if last else ''))
            if failed: notes.append('в очереди «C» упало: %d' % len(failed))
        except Exception: pass
    return lines, len(done), len(failed)


def disk_block(notes):
    u = shutil.disk_usage(str(ROOT))
    free = u.free / 1e9; pct = 100 * u.used / u.total
    if free < 20: notes.append('мало места на диске: свободно %.0f ГБ' % free)
    return ['Диск: свободно %.0f ГБ из %.0f (занято %.0f %%)' % (free, u.total / 1e9, pct)]


# ---------- приёмы (самообучающаяся библиотека, tools/moves_score.py; без ИИ) ----------
def moves_block(today, notes, res=None, picks=None):
    """Пересчёт score приёмов из _private/content-stats.json + content/moves-used.json (пишет _private/moves-score.json) и набор 70/30
    на следующий ролик. Ошибка пересчёта не валит сводку: строка в notes."""
    try:
        import moves, moves_score
        if res is None:
            res = moves_score.compute()
            moves_score.write(res)
            picks = moves.pick(6, score=res, seed=today.toordinal())
        return moves_score.summary_lines(res, picks=picks)
    except Exception as e:
        notes.append('приёмы: %s' % str(e)[:60])
        return ['Не посчитано: %s' % str(e)[:80]]


SALES = ROOT / '_private' / 'sales'      # недельная сводка продаж (launchd am.chka.sales, пн 09:50 → week-<понедельник>.md)


def sales_week_line(today, sales_dir=None):
    """Понедельник: одна строка из недельной сводки продаж (tools/sales_report.py); других дней — None."""
    if today.weekday() != 0: return None
    f = Path(sales_dir or SALES) / ('week-%s.md' % today.isoformat())
    t = f.read_text(encoding='utf-8', errors='replace') if f.exists() else ''
    if 'ВЕРДИКТ' not in t: return 'Продажи за неделю: сводки нет (недельная сводка не вышла — дежурный откроет случай)'
    get = lambda pre: next((l.strip() for l in t.splitlines() if l.startswith(pre)), '')
    site = re.search(r'ВИЗИТОВ (\d+)', get('Сайт:')); pol = get('Polar итого:').replace('Polar итого:', '').strip()
    head = get('НЕДЕЛЯ')
    return 'Продажи за неделю%s: визитов %s; Polar %s; %s' % ((' ' + head.split(' ', 1)[1]) if head.count(' ') else '',
                                                              site.group(1) if site else '?', pol or '?', get('ВЕРДИКТ').replace('ВЕРДИКТ: ', ''))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--date'); ap.add_argument('--offline', action='store_true')
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
    notes = []
    v_lines, v_tot = views_block(today, notes)
    s_lines, s_res = site_block(today, a.offline, notes)
    c_lines, c_new = comments_block(today)
    f_lines = fleet_block()
    r = runs_block(today, notes); r_lines, r_done, r_fail = r
    d_lines = disk_block(notes)
    m_lines = moves_block(today, notes)

    main_ = []
    if v_tot and v_tot[1] is not None: main_.append('Ролики: +%s просмотров за сутки (всего %s)' % (n(v_tot[1]), n(v_tot[0])))
    elif v_tot: main_.append('Ролики: всего %s просмотров (прирост — со второго дня)' % n(v_tot[0]))
    if s_res and 'visits' in s_res: main_.append('Сайт: %s визитов, заказов Polar %s' % (n(s_res['visits']), s_res.get('orders', '?')))
    else: main_.append('Сайт и лавка: данных нет')
    main_.append('Комментариев новых: %d; «C» за сутки: готово %d, упало %d' % (c_new, r_done, r_fail))
    if notes: main_[-1] += ' | ⚠ ' + '; '.join(notes[:2])
    sw = sales_week_line(today)
    if sw: main_.append(sw)                 # отдельной строкой, только по понедельникам

    out = ['# Утренняя сводка chka.am — %s' % today.isoformat(), '', '## Главное'] + ['- ' + m for m in main_[:4]]
    for title, ls in (('Просмотры роликов', v_lines), ('Приёмы роликов', m_lines), ('Сайт и лавка', s_lines), ('Комментарии', c_lines),
                      ('Флот Google', f_lines), ('Очередь «C»', r_lines), ('Диск', d_lines)):
        out += ['', '## ' + title] + ls
    if len(out) > MAX_LINES:
        out = out[:MAX_LINES - 1] + ['… (обрезано до %d строк)' % MAX_LINES]
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / (today.isoformat() + '.md')
    f.write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(str(f.relative_to(ROOT)), '(%d строк)' % len(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
