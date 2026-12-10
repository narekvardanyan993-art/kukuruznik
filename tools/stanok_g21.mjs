#!/usr/bin/env node
// stanok_g21 — гейт G21 «живой слой», часть в браузере (docs/STANOK.md §4.6.1; отзыв Нарека 28.11 «одна и та же петля по кругу — глаз устаёт»).
//   node tools/stanok_g21.mjs --site DIR --page PAGE --out DIR [--frames 0,4] [--secs 90] [--query break=life-loop] --chrome PATH
// Телефон 390×844, ?vt=1&ui=0 (БЕЗ ?life=loop — меряется настоящее расписание), «День». На каждом кадре с героями движок ведут шагами
// по 0,5 с виртуального времени и читают __e2.fx('actors'). Проверки:
//   вход в кадр   — (e2.0.93) при входе в каждый кадр герой уже играет (вес ≈ 1), ролик с середины; loop (вода, пламя) — без пауз;
//   паузы         — у каждого героя за SECS не меньше двух выходов и двух пауз; пауза (конец ролика → следующий выход) в пределах
//                   REST_S движка (± шаг выборки); посреди паузы на месте героя ровно рисунок (возврат в рисунок, а не стоп-кадр ролика);
//   варианты      — у героя с ≥ 2 вариантами в слоте тот же вариант подряд не идёт, за SECS вышли все варианты;
//   не синхронно  — у героев одного кадра первый ролик кончается не в одну и ту же секунду (разница ≥ 0,3 с).
// Итог: OUT/g21.json. Код выхода 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const SECS = +(opt.secs || 90), STEP = 500;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
const srv = http.createServer((q, r) => {     // отдаёт Range (206): без него ролик не перематывается (lessons §4)
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', rg = q.headers.range;
  if (rg) {
    const m = /bytes=(\d*)-(\d*)/.exec(rg), a = m[1] ? +m[1] : 0, b = m[2] ? Math.min(+m[2], st.size - 1) : st.size - 1;
    r.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': b - a + 1, 'Cache-Control': 'no-store' });
    fs.createReadStream(f, { start: a, end: b }).pipe(r); return;
  }
  r.writeHead(200, { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Content-Length': st.size, 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const W = 390, H = 844;
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'] });
guard(browser, 'G21');
const page = await browser.newPage();
const jsErrors = [];
page.on('pageerror', (e) => jsErrors.push('ошибка JS: ' + String(e.message).slice(0, 200)));
page.on('response', (r) => { if (r.status() >= 400 && r.url().startsWith(origin) && !/favicon/.test(r.url())) jsErrors.push('HTTP ' + r.status() + ' ' + r.url().replace(origin, '')); });
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });

const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle() {   // ролики героев встали на свой кадр (реальное ожидание, время движка стоит)
  const t0 = Date.now();
  for (;;) {
    const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); });
    if (!p) return true;
    if (Date.now() - t0 > 30000) return false;
    await sleep(120);
  }
}
function decode(r) { const buf = Buffer.from(r.data, 'base64'), flip = Buffer.alloc(buf.length), row = r.w * 4; for (let y = 0; y < r.h; y++) buf.copy(flip, y * row, (r.h - 1 - y) * row, (r.h - y) * row); return { w: r.w, h: r.h, d: flip }; }
async function shot() { await settle(); return decode(await page.evaluate(`(() => { window.__e2.redraw(); const p = window.__e2.pixels(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; })()`)); }
async function shotOff() {
  return decode(await page.evaluate(`(() => { window.__e2.off('actors', true); window.__e2.redraw(); const p = window.__e2.pixels(); window.__e2.off('actors', false); window.__e2.redraw(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; })()`));
}
function changed(a, b, box, thr) {
  const x0 = Math.max(0, Math.floor(box[0])), y0 = Math.max(0, Math.floor(box[1])), x1 = Math.min(a.w, Math.ceil(box[2])), y1 = Math.min(a.h, Math.ceil(box[3]));
  let n = 0, c = 0;
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
    const i = (y * a.w + x) * 4, d = Math.max(Math.abs(a.d[i] - b.d[i]), Math.abs(a.d[i + 1] - b.d[i + 1]), Math.abs(a.d[i + 2] - b.d[i + 2]));
    n++; if (d > thr) c++;
  }
  return n ? c / n : 0;
}
const QUIET = ['breath', 'skymove', 'clouds', 'wind', 'lights', 'precip'];   // только герои: рисунок «на месте» сравнивается без соседнего движения
const DRAW_MAX = 0.005;     // на месте героя в паузе отличается от рисунка не больше 0,5 % точек (канал > 6)
const result = { page: page_, query: opt.query || '', secs: SECS, frames: [], problems: [] };
try {
  await page.goto(`${origin}/${page_}/?vt=1&ui=0${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась: ' + JSON.stringify(await page.evaluate(() => window.E2 ? window.E2.errors : []).catch(() => [])));
    await sleep(250);
  }
  const cfg = await page.evaluate(() => { const A = window.E2.fx.find((e) => e.name === 'actors'); return { n: window.E2_BUILDING.frames.length, names: window.E2_BUILDING.frames.map((f) => f.name),
    actors: window.E2_BUILDING.frames.map((f) => ((f.effects.actors || {}).list || []).map((a) => a.id)), REST: A.REST_S, FIRST: A.FIRST_S, fadeS: window.E2_BUILDING.effects.actors.fadeS }; });
  result.rest = cfg.REST; result.first = cfg.FIRST;
  const frames = (opt.frames ? opt.frames.split(',').map(Number) : [...Array(cfg.n).keys()]).filter((f) => f < cfg.n && cfg.actors[f].length);
  const project = async (r) => { const a = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), r[0], r[1]), b = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), r[2], r[3]); return [a[0], a[1], b[0], b[1]]; };
  await page.evaluate((k) => k.forEach((n) => window.__e2.off(n, true)), QUIET);
  let firstDone = false;
  for (const f of frames) {
    const F = { frame: f, name: cfg.names[f], problems: [], heroes: {} }, bad = (t) => F.problems.push(t);
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
      await page.evaluate((i) => window.__e2.go(i), f);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      if ((await page.evaluate(() => window.__e2.state().frame)) !== f) { bad('кадр не открылся'); result.frames.push(F); continue; }
    }
    await settle();
    let dbg = await page.evaluate(() => window.__e2.fx('actors'));
    const t0 = await page.evaluate(() => window.__e2.now());
    // e2.0.93 (отзыв Нарека 09.12 «при входе на кадр пара сначала стоит»): при входе в КАЖДЫЙ кадр герой уже в движении — играет (вес ≈ 1),
    // ролик не с начала; до e2.0.93 первый кадр был рисунком (FIRST_S). Красный случай — ?break=life-enter.
    for (const A of dbg.actors) {
      if (A.loop || !(A.pool && A.pool.length)) continue;     // предмет-петля; у героя нет ролика в этом состоянии (картинка погоды)
      F.heroes[A.id] = { enterPhase: A.phase, enterW: +(A.w || 0).toFixed(2) };
      if (A.phase !== 'play' || !(A.w > 0.9)) bad('герой «' + A.id + '» стоит рисунком при входе в кадр (' + A.phase + ', вес ' + (A.w || 0).toFixed(2) + ') — при входе он уже в движении (e2.0.93)');
    }
    firstDone = true;
    const log = {};      // id → [{t, phase, cur, plays, rests}]
    const drawn = {};    // id → проверено «посреди паузы — рисунок»
    for (let t = 0; t <= SECS * 1000; t += STEP) {
      if (t) { await adv(STEP); await settle(); }
      dbg = await page.evaluate(() => window.__e2.fx('actors'));
      if (dbg.overlap > 0 && !F.overlapSeen) { F.overlapSeen = true; bad('ролики накладываются: ' + dbg.overlap + ' точек, куда в один момент пишут два ролика (' + dbg.actors.filter((A) => A.w > 0).map((A) => A.id + ':' + A.cur).join(', ') + ') — в одном окне в один момент один ролик (e2.0.92)'); }
      const now = (await page.evaluate(() => window.__e2.now())) - t0;
      for (const A of dbg.actors) {
        (log[A.id] = log[A.id] || []).push({ t: now, phase: A.phase, cur: A.cur, last: A.last, plays: A.plays, rests: A.rests, restTo: A.restTo, pool: A.pool });
        const L = log[A.id], p = L[L.length - 2];
        // посреди паузы (после затухания ролика, до следующего выхода ≥ 0,5 с) — на месте героя ровно рисунок
        // 02.12 (e2.0.38): соседи, чьё окно перекрывает окно героя, в этот миг тоже в паузе и погасли — иначе в «рисунке на месте героя»
        // считалось движение соседа (лаваш под караваном, голубь под кошкой): площадь и порог замера те же, меняется только миг
        const calm = (B) => { const LB = log[B.id] || [], s = LB.filter((q) => q.phase === 'rest' && q.rests === B.rests);
          return B.phase === 'rest' && s.length && now - s[0].t >= cfg.fadeS * 1000 + 300; };
        const over = (r, q) => r[0] < q[2] && q[0] < r[2] && r[1] < q[3] && q[1] < r[3];
        // e2.0.93: сосед-петля (вода, пламя: loop) не гаснет никогда — его окно вычитается из места героя (меряется часть без соседа)
        const nbOk = dbg.actors.every((B) => B.id === A.id || B.loop || !over(A.rect, B.rect) || calm(B));
        let rr = A.rect;
        for (const B of dbg.actors) if (B.loop && B.id !== A.id && over(rr, B.rect)) {
          const L = B.rect[0] - rr[0], R = rr[2] - B.rect[2];
          rr = L >= R ? [rr[0], rr[1], Math.max(rr[0] + 1e-3, B.rect[0]), rr[3]] : [Math.min(rr[2] - 1e-3, B.rect[2]), rr[1], rr[2], rr[3]];
        }
        if (!drawn[A.id] && nbOk && A.phase === 'rest' && A.rests >= 1 && p && p.phase === 'rest' && A.restTo - (await page.evaluate(() => window.__e2.now())) > 500) {
          const since = L.filter((q) => q.phase === 'rest' && q.rests === A.rests);
          if (since.length && now - since[0].t >= cfg.fadeS * 1000 + 300) {
            drawn[A.id] = true;
            const on = await shot(), off = await shotOff(), d = changed(on, off, await project(rr), 6);
            (F.heroes[A.id] = F.heroes[A.id] || {}).restDiff = +d.toFixed(4);
            if (d > DRAW_MAX) bad('герой «' + A.id + '» в паузе не вернулся в рисунок: на его месте ' + (100 * d).toFixed(2) + ' % точек не как в рисунке (можно ≤ ' + (100 * DRAW_MAX) + ' %)');
          }
        }
      }
    }
    const firstRest = {};
    const loopIds = new Set(dbg.actors.filter((A) => A.loop).map((A) => A.id));
    for (const id of loopIds) if (log[id].some((q) => q.phase !== 'play')) bad('«' + id + '» (вода/пламя, loop) встал в паузу — петля без пауз');
    for (const id of Object.keys(log)) if (!loopIds.has(id) && !drawn[id]) bad('герой «' + id + '»: за ' + SECS + ' с не нашлось паузы (с погасшими соседями по окну), чтобы проверить «на месте героя — рисунок»');
    for (const id of Object.keys(log)) {
      if (loopIds.has(id)) continue;
      const L = log[id], H = F.heroes[id] = F.heroes[id] || {};
      const plays = [], rests = [];
      for (let i = 1; i < L.length; i++) {
        if (L[i].plays > L[i - 1].plays) plays.push({ t: L[i].t, v: L[i].last });
        if (L[i].rests > L[i - 1].rests) rests.push({ t: L[i].t });
      }
      if (L[0].phase === 'play') plays.unshift({ t: L[0].t, v: L[0].last });
      firstRest[id] = rests.length ? rests[0].t : null;
      const gaps = [];      // пауза: начало паузы → следующий выход
      for (const r of rests) { const nx = plays.find((q) => q.t > r.t); if (nx) gaps.push((nx.t - r.t) / 1000); }
      H.plays = plays.map((q) => [+(q.t / 1000).toFixed(1), q.v]); H.gaps = gaps.map((g) => +g.toFixed(1)); H.pool = L[L.length - 1].pool;
      if (plays.length < 2 || gaps.length < 2) { bad('герой «' + id + '» за ' + SECS + ' с: выходов ' + plays.length + ', пауз ' + gaps.length + ' (нужно ≥ 2 и ≥ 2) — ' + (gaps.length ? 'мало выходов' : 'пауз нет: ролик крутится по кругу')); continue; }
      const lo = cfg.REST[0] - STEP / 1000 - 0.05, hi = cfg.REST[1] + 2 * STEP / 1000 + 0.05;
      gaps.forEach((g) => { if (g < lo || g > hi) bad('герой «' + id + '»: пауза ' + g.toFixed(1) + ' с вне ' + cfg.REST[0] + '…' + cfg.REST[1] + ' с'); });
      const pool = H.pool || [];
      if (pool.length >= 2) {
        for (let i = 1; i < plays.length; i++) if (plays[i].v === plays[i - 1].v) { bad('герой «' + id + '»: вариант ' + plays[i].v + ' дважды подряд (' + (plays[i].t / 1000).toFixed(1) + ' с) — повтор'); break; }
        const seen = new Set(plays.map((q) => q.v));
        pool.forEach((v) => { if (!seen.has(v)) bad('герой «' + id + '»: вариант ' + v + ' за ' + SECS + ' с не вышел ни разу'); });
      }
    }
    // смена погоды посреди ролика (отзыв 09.12 «в дождь видео лезут друг на друга»): у героя свой ролик дождя — дневной должен погаснуть
    // раньше, чем выйдет дождевой; шаги 100 мс, 3 с после переключения — ни одной точки с двумя роликами
    const wxHero = await page.evaluate((f) => ((window.E2_BUILDING.frames[f].effects.actors || {}).list || []).filter((a) => {
      const d = (a.media.day || []).map((v) => v.name).join(), r = Array.isArray(a.media.rain) ? a.media.rain.map((v) => v.name).join() : ''; return r && r !== d; }).map((a) => a.id), f);
    if (wxHero.length) {
      let playing = false;
      for (let k = 0; k < 60 && !playing; k++) { await adv(250); await settle(); const d = await page.evaluate(() => window.__e2.fx('actors')); playing = d.actors.some((A) => wxHero.includes(A.id) && A.phase === 'play' && A.w > 0.9); }
      if (!playing) bad('смена погоды: герой с роликом дождя (' + wxHero.join(', ') + ') за 15 с не вышел — наложение не проверено');
      else {
        await page.evaluate(() => window.__e2.setWx('rain'));
        let worst = 0;
        for (let k = 0; k < 30; k++) { await adv(100); await settle(); const d = await page.evaluate(() => window.__e2.fx('actors')); worst = Math.max(worst, d.overlap); }
        F.wxOverlap = worst;
        if (worst > 0) bad('смена погоды посреди ролика: ' + worst + ' точек с двумя роликами сразу (дневной ещё гаснет, дождевой уже вышел) — в одном окне в один момент один ролик');
        await page.evaluate(() => window.__e2.setWx('none')); await adv(12000); await settle();
      }
    }
    // e2.0.93: при входе играют все — «не синхронно» теперь по концу первого ролика (у каждого героя своя секунда входа в ролик)
    const ids = Object.keys(firstRest).filter((k) => firstRest[k] !== null);
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++)
      if (Math.abs(firstRest[ids[i]] - firstRest[ids[j]]) < 300) bad('герои «' + ids[i] + '» и «' + ids[j] + '» замирают одновременно — синхронно');
    result.frames.push(F);
    F.problems.forEach((p) => result.problems.push('кадр ' + (f + 1) + ' (' + cfg.names[f] + '): ' + p));
  }
} catch (e) {
  result.problems.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
jsErrors.forEach((e) => result.problems.push(e));
fs.writeFileSync(path.join(out, 'g21.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G21: проблем нет');
console.log('ИТОГ: кадров ' + result.frames.length + ', проблем ' + result.problems.length);
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
