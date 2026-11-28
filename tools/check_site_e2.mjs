// Страницы НОВОГО движка (e2, beta/tests/pogos-petros-e2/) в защитной проверке сайта (tools/check_site.mjs).
// Просмотрщик e1 (engine/, engine-k/) готов, когда <html data-loaded="all"> + window.Details + #stage без .loading, у него есть #dots, CONFIG, __viewer.
// У e2 ничего этого нет: своя готовность — атрибут <html data-e2> (e2/src/core/boot.js: 'first' — пришёл первый кадр, 'all' — все кадры,
// 'error' — загрузка сломалась) и окно window.__e2 (e2/src/core/ui.js). Поэтому старое ожидание давало «просмотрщик не загрузился за 2 минуты»,
// «кадров 0», а прогулка и структура e1 к e2 не применимы вовсе. Движок e2 здесь не менялся — проверка читает его признаки.
// Страницы e2 проверяются СНИМКАМИ (кадр × время суток × экран, A против B), консолью и 404; прогулка по кликам, структура и fps e1 к ним не применяются
// (e2 принимает станок: tools/stanok.py check, G1…G20, perf) — в отчёте у такой цели стоит пометка E2_NOTE.
import fs from 'fs';
import path from 'path';

export const E2_NOTE = 'новый движок (e2): проверено снимками (кадр × время суток × экран, A против B), консолью и 404; прогулка по кликам, структура и fps старого просмотрщика не применяются — их заменяет станок (stanok.py check)';
export const E2_QUERY = '?vt=1&ui=0&still=1';   // как в гейтах станка: время идёт только через __e2.advance, сцена без интерфейса и «дыхания» камеры

// Чей это просмотрщик: по сырому HTML страницы. e2 ставит <meta name="engine-version" content="e2.x.y">.
export const viewerEngine = (html) => (/<meta\s+name=["']engine-version["']\s+content=["']e2\./i.test(html) ? 'e2' : 'e1');
export const viewerEngineOf = (root, dir) => { const f = path.join(root, dir, 'index.html'); return fs.existsSync(f) ? viewerEngine(fs.readFileSync(f, 'utf8')) : 'e1'; };

// Состояние готовности e2 из страницы: { st: 'first'|'all'|'error'|null, api: есть ли window.__e2, errs: число ошибок движка }
export const e2State = (page) => page.evaluate(() => ({
  st: document.documentElement.getAttribute('data-e2'),
  api: !!window.__e2,
  errs: window.__e2 && window.__e2.errors ? window.__e2.errors().length : 0
})).catch(() => ({ st: null, api: false, errs: 0 }));

// Ждём 'all' (все кадры). 'error' — сразу честная ошибка, не «ждали 2 минуты». tries × stepMs — предел (по умолчанию 2 минуты, как у e1).
export async function waitE2Loaded(page, tag, { tries = 480, stepMs = 250, sleep = (ms) => new Promise((r) => setTimeout(r, ms)) } = {}) {
  let last = null;
  for (let i = 0; i < tries; i++) {
    last = await e2State(page);
    if (last.st === 'error') throw new Error(`${tag}: движок e2 сообщил об ошибке загрузки (data-e2=error)`);
    if (last.st === 'all' && last.api) return last;
    await sleep(stepMs);
  }
  throw new Error(`${tag}: движок e2 не загрузил все кадры за ${Math.round(tries * stepMs / 1000)} с (data-e2=${last && last.st})`);
}

// Сколько кадров у страницы e2: __e2.loaded(i) истинно, пока кадр есть (после последнего — ложь)
export const e2FrameCount = (page, cap = 40) => page.evaluate((c) => { let n = 0; while (n < c && window.__e2.loaded(n)) n++; return n; }, cap);

// Довести состояние до покоя. Две фазы (причина «не пришёл в покой», 28.11): ролики героев в режиме ?vt=1 ставятся на свой момент НАСТОЯЩЕЙ перемоткой <video>
// (seeked приходит событием браузера, e2/src/fx/actors.js: advance). Если гнать виртуальное время без пауз, цель перемотки сдвигается каждым шагом и pending
// не доходит до нуля никогда. Поэтому: 1) виртуальное время идёт, пока не кончится переход времени суток и затухание кадра (число шагов зависит только
// от движка, не от скорости Мака — A и B получают один и тот же виртуальный момент); 2) время СТОИТ (redraw того же момента), а мы ждём реальными паузами,
// пока ролики встанут на кадр (pending = 0), и ещё один redraw — кадр собран.
export async function e2Settle(page, { maxMs = 12000, stepMs = 200, realMs = 20000, pollMs = 40, sleep = (ms) => new Promise((r) => setTimeout(r, ms)) } = {}) {
  let t = 0, last = null;
  for (; t <= maxMs; t += stepMs) {
    last = await page.evaluate((s) => { window.__e2.advance(s, 32); const td = window.__e2.tod(); return { busy: !!(td && td.busy), fading: !!window.__e2.state().fading }; }, stepMs);
    if (!last.busy && !last.fading) break;
  }
  if (last && (last.busy || last.fading)) throw new Error(`движок e2 не пришёл в покой за ${maxMs / 1000} с (виртуальных): ${last.busy ? 'идёт смена времени суток' : 'кадр ещё гаснет'}`);
  let pend = -1;
  for (let r = 0; r <= realMs; r += pollMs) {
    pend = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); });
    if (!pend) { await page.evaluate(() => window.__e2.redraw()); return t; }
    await sleep(pollMs);
  }
  throw new Error(`движок e2 не пришёл в покой: ролики героев не встали на кадр за ${realMs / 1000} с (pending=${pend})`);
}

// Ошибки самого движка (__e2.errors()) — в проблемы страницы
export const e2EngineErrors = (page) => page.evaluate(() => (window.__e2 && window.__e2.errors ? window.__e2.errors().map((e) => String(e && e.message || e).slice(0, 200)) : [])).catch(() => []);

// Известные проблемы (tools/check_site.known.json): запись совпадает, если совпали все названные поля (target, type, msg — подстрока).
export const isKnown = (known, targetId, p) => known.find((k) => (!k.target || k.target === targetId) && (!k.type || k.type === p.type) && (!k.msg || (p.msg || '').includes(k.msg)));
