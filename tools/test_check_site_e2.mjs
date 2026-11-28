#!/usr/bin/env node
// Самопроверка: страницы нового движка (e2) в защитной проверке сайта (tools/check_site_e2.mjs, подключение — tools/check_site.mjs).
// Случай 28.11: на beta/tests/pogos-petros-e2 обе половины писали «просмотрщик не загрузился за 2 минуты», «кадров 0» — проверка ждала
// признаков старого просмотрщика (data-loaded=all, window.Details), которых у e2 нет; плюс 404 /favicon.ico (у страницы e2 нет <link rel=icon>).
// Браузер не нужен: страница — модель (vm / поддельный page).  Запуск: node tools/test_check_site_e2.mjs
import fs from 'fs';
import vm from 'vm';
import path from 'path';
import { fileURLToPath } from 'url';
import { viewerEngine, waitE2Loaded, e2Settle, e2FrameCount, isKnown, E2_NOTE, E2_QUERY } from './check_site_e2.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SRC = fs.readFileSync(path.join(HERE, 'check_site.mjs'), 'utf8');
const KNOWN = JSON.parse(fs.readFileSync(path.join(HERE, 'check_site.known.json'), 'utf8')).known;
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const rejects = async (fn) => { try { await fn(); return null; } catch (e) { return String(e.message); } };
const E2 = 'beta/tests/pogos-petros-e2';

// ---- 1. какой это движок ----
rec('страница e2 (meta engine-version e2.x) → e2', viewerEngine('<head><meta name="engine-version" content="e2.0.31"></head><div id="stage"></div>') === 'e2');
rec('страница e1 (engine-version e1.62) → e1', viewerEngine('<head><meta name="engine-version" content="e1.62"></head><div id="stage"></div>') === 'e1');
rec('страница e1 без метки версии → e1 (старое поведение по умолчанию)', viewerEngine('<div id="stage"></div>') === 'e1');
rec('шаблон e2/page.html (до подстановки версии) движком e2 ещё не считается, готовая страница — да', viewerEngine(fs.readFileSync(path.join(HERE, '..', 'e2', 'page.html'), 'utf8').replace('{{VERSION}}', 'e2.9.9')) === 'e2');

// ---- 2. контроль: старое ожидание на e2 не срабатывает (исходная ошибка), на e1 срабатывает ----
const m = SRC.match(/async function waitViewerLoaded[\s\S]*?page\.evaluate\((\(\) => [\s\S]*?)\)\.catch/);
rec('в check_site.mjs условие старого просмотрщика на месте', !!m && /data-loaded/.test(m[1]) && /window\.Details/.test(m[1]));
if (m) {
  const run = (attrs, win, stage) => {
    const g = vm.createContext({ window: win });
    g.document = { documentElement: { getAttribute: (k) => attrs[k] ?? null }, getElementById: () => stage };
    Object.assign(win, { document: g.document });
    return vm.runInContext(`(${m[1]})()`, g);
  };
  rec('контроль: страница e2 (data-e2=all, есть __e2, нет Details) старым ожиданием НЕ считается загруженной', run({ 'data-e2': 'all' }, { __e2: {} }, { classList: { contains: () => false } }) === false);
  rec('страница e1 (data-loaded=all + Details) старым ожиданием считается загруженной', run({ 'data-loaded': 'all' }, { Details: {} }, { classList: { contains: () => false } }) === true);
}

// ---- 3. ожидание e2 (поддельная страница: evaluate отдаёт заданные состояния по очереди) ----
const fakePage = (states) => { let i = 0; return { evaluate: async () => states[Math.min(i++, states.length - 1)], calls: () => i }; };
const quick = { tries: 5, stepMs: 1, sleep: async () => {} };
rec('e2: data-e2=first → all: ждёт и принимает', await rejects(() => waitE2Loaded(fakePage([{ st: null, api: false, errs: 0 }, { st: 'first', api: true, errs: 0 }, { st: 'all', api: true, errs: 0 }]), 't', quick)) === null);
rec('e2: all без window.__e2 — ещё не готово (не принимает)', (await rejects(() => waitE2Loaded(fakePage([{ st: 'all', api: false, errs: 0 }]), 't', quick)) || '').includes('не загрузил'));
const er = await rejects(() => waitE2Loaded(fakePage([{ st: 'first', api: true, errs: 0 }, { st: 'error', api: true, errs: 1 }]), 't', quick));
rec('e2: data-e2=error — сразу честная ошибка, не «2 минуты»', !!er && er.includes('ошибке загрузки') && !er.includes('2 минуты'), er);
const to = await rejects(() => waitE2Loaded(fakePage([{ st: 'first', api: true, errs: 0 }]), 't', quick));
rec('e2: только first — ошибка по сроку с причиной (data-e2=first)', !!to && to.includes('data-e2=first'), to);
rec('e2: упавший evaluate (страница ещё грузится) не роняет ожидание', await rejects(() => waitE2Loaded({ evaluate: (() => { let k = 0; return async () => { if (k++ < 2) throw new Error('ctx'); return { st: 'all', api: true, errs: 0 }; }; })() }, 't', quick)) === null);

// ---- 3б. покой движка и число кадров ----
{
  // Модель движка: tod занят первые 3 шага виртуального времени; ролик встаёт на кадр ТОЛЬКО когда время стоит (redraw) и прошло >= 3 реальных пауз.
  // Если время всё ещё идёт (advance) — цель перемотки уходит и pending не падает (так вело себя старое ожидание: 12 с «виртуальных» без пауз).
  const mk = () => { const E = { adv: 0, redraw: 0, still: 0, sleeps: 0 };
    const win = { __e2: { advance: () => { E.adv++; E.still = 0; return true; }, redraw: () => { E.redraw++; E.still++; return true; },
      tod: () => ({ busy: E.adv < 3 }), state: () => ({ fading: false }), pending: () => (E.still >= 4 ? 0 : 1) } };
    const g = vm.createContext({ window: win });
    return { E, page: { evaluate: async (fn, arg) => vm.runInContext(`(${fn})(${JSON.stringify(arg)})`, g) } }; };
  const sl = (E) => async () => { E.sleeps++; };
  { const { E, page } = mk();
    const r = await rejects(() => e2Settle(page, { sleep: sl(E) }));
    rec('e2Settle: время идёт, пока кончится переход суток, потом стоит, пока ролики встанут', r === null && E.adv === 3 && E.sleeps >= 2, `advance ${E.adv}, redraw ${E.redraw}, пауз ${E.sleeps}`);
    const m2 = mk(); await rejects(() => e2Settle(m2.page, { sleep: sl(m2.E) }));
    rec('e2Settle: число шагов виртуального времени не зависит от пауз (A и B — один момент)', m2.E.adv === E.adv); }
  { const { E, page } = mk(); E.adv = -1e9;   // переход не кончается
    const r = await rejects(() => e2Settle(page, { maxMs: 1000, stepMs: 200, sleep: sl(E) }));
    rec('e2Settle: зависший переход суток — ошибка с причиной, не бесконечное ожидание', !!r && r.includes('не пришёл в покой') && r.includes('смена времени суток'), r); }
  { const pg = { evaluate: async (fn) => (String(fn).includes('advance') ? { busy: false, fading: false } : 1) };
    const r = await rejects(() => e2Settle(pg, { realMs: 200, pollMs: 40, sleep: async () => {} }));
    rec('e2Settle: ролики не встали — ошибка с pending, не бесконечное ожидание', !!r && r.includes('pending=1'), r); }
  { const pg = { evaluate: async (fn) => (String(fn).includes('advance') ? { busy: false, fading: true } : 0) };
    const r = await rejects(() => e2Settle(pg, { maxMs: 400, stepMs: 200 }));
    rec('e2Settle: кадр не гаснет до конца — ошибка', !!r && r.includes('гаснет'), r); }
  rec('captureE2 зовёт e2Settle перед каждым снимком', /const snap = async[\s\S]*?await e2Settle\(page\)/.test(SRC));
  rec('e2FrameCount: считает кадры по __e2.loaded(i)', await (async () => { const g = vm.createContext({ window: { __e2: { loaded: (i) => i < 6 } } }); const pg = { evaluate: async (fn, arg) => vm.runInContext(`(${fn})(${arg})`, g) }; return (await e2FrameCount(pg)) === 6; })());
}

// ---- 4. известные проблемы: только favicon страницы e2, чужие 404 и старые страницы — по-прежнему провал ----
const fav = { type: 'HTTP 404', msg: '/favicon.ico' }, echo = { type: 'console.error', msg: 'Failed to load resource: the server responded with a status of 404 (Not Found)' };
rec('404 /favicon.ico у страницы e2 — известная, с причиной', !!isKnown(KNOWN, E2, fav) && !!isKnown(KNOWN, E2, fav).reason);
rec('его эхо в консоли у страницы e2 — известное', !!isKnown(KNOWN, E2, echo));
rec('ДРУГОЙ 404 у страницы e2 — провал (не известная)', !isKnown(KNOWN, E2, { type: 'HTTP 404', msg: '/beta/tests/pogos-petros-e2/frames/a.webp' }));
rec('404 другого значка у e2 не прикрыт (apple-touch-icon)', !isKnown(KNOWN, E2, { type: 'HTTP 404', msg: '/apple-touch-icon.png' }));
rec('ошибка страницы (pageerror) у e2 — провал', !isKnown(KNOWN, E2, { type: 'ошибка страницы', msg: 'x is not defined' }));
rec('ошибка движка e2 — провал', !isKnown(KNOWN, E2, { type: 'ошибка движка e2', msg: 'boot' }));
for (const old of ['beta/tests/pogos-petros', 'kukuruznik', 'lenin', 'beta/kukuruznik', 'hub']) rec(`старая страница ${old}: 404 /favicon.ico — по-прежнему провал`, !isKnown(KNOWN, old, fav) && !isKnown(KNOWN, old, echo));

// ---- 5. подключение в check_site.mjs: e2 → снимки, e1 → как было ----
rec('discover помечает движок цели (engine)', /engine: viewerEngineOf\(root, dir\)/.test(SRC));
rec('e2 снимается captureE2 (адрес ?vt=1&ui=0&still=1), e1 — captureViewer + прогулка', /if \(t\.engine === 'e2'\) return captureE2\(/.test(SRC) && /const x = await captureViewer\(/.test(SRC) && /const w = await captureWalk\(/.test(SRC) && E2_QUERY === '?vt=1&ui=0&still=1');
rec('структура e1 не применяется к e2, к старым — применяется', /x\.kind === 'viewer' && x\.engine !== 'e2'\)\) \{[^\n]*\n\s*const r = await checkStructure/.test(SRC));
rec('fps e1 не меряется у e2 (список пар и сам замер)', /t\.kind === 'viewer' && t\.engine !== 'e2'\)\.map/.test(SRC) && /x\.engine !== 'e2' && \(!fpsIds/.test(SRC));
rec('ожидание e1 у captureViewer, captureWalk, checkStructure, fps — не тронуто (waitViewerLoaded ×3, data-loaded в прогулке)', (SRC.match(/await waitViewerLoaded\(page, target\.id\)/g) || []).length === 3 && /getAttribute\('data-loaded'\) === 'all' && !!window\.Details/.test(SRC));
rec('в отчёте у цели e2 честная пометка «новый движок: проверено снимками»', /новый движок \(e2\): проверено снимками/.test(E2_NOTE) && /T\.note = E2_NOTE/.test(SRC));
rec('известные проблемы не глушат все 404: у записи e2 есть target и точный адрес', KNOWN.every((k) => k.target && k.type && k.msg && k.reason));

console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
