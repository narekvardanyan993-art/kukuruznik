#!/usr/bin/env node
// stanok_g22 — гейт G22 «живая логика сцены», часть в браузере (docs/STANOK.md §4.6.2; отзыв Нарека 02.12 «ночью всё замерзает —
// пара на последнем кадре Погоса застывает»).
//   node tools/stanok_g22.mjs --site DIR --page PAGE --out DIR [--frames 0,5] [--states day,night] [--secs 60] [--query break=…] --chrome PATH
// Телефон 390×844, ?vt=1&ui=0, БЕЗ ?life=loop (настоящее расписание героев). На каждом кадре с героями × состояние: движок ведут шагами по
// 0,5 с виртуального времени, снимок каждый шаг; у каждого героя — доля точек его прямоугольника, изменившихся с прошлого шага (> 6).
// «Стоит» — шаг, где изменилось < STILL (соседнее движение — ветер, небо, огни, осадки — выключено). Проверка: самый долгий отрезок «стоит»
// у героя не дольше паузы расписания этого состояния (REST_S или REST_NIGHT_S движка) + затухание fadeS + ДОПУСК. Иначе герой стоит
// мёртвым рисунком дольше паузы — «заморозка» (ночью тёмный неподвижный рисунок читается как стоп-кадр).
// Итог: OUT/g22.json; код 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const SECS = +(opt.secs || 60), STEP = 500, STATES = (opt.states || 'day,night').split(',');
const STILL = 0.003;      // < 0,3 % точек прямоугольника героя изменилось за 0,5 с — стоит (дрожь сжатия и тон — ниже)
const SLACK = 1.5;        // допуск, с: шаг выборки, догрузка ролика, мягкое начало ролика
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
guard(browser, 'G22');
const page = await browser.newPage();
const jsErrors = [];
page.on('pageerror', (e) => jsErrors.push('ошибка JS: ' + String(e.message).slice(0, 200)));
page.on('response', (r) => { if (r.status() >= 400 && r.url().startsWith(origin) && !/favicon/.test(r.url())) jsErrors.push('HTTP ' + r.status() + ' ' + r.url().replace(origin, '')); });
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });
const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle() {
  const t0 = Date.now();
  for (;;) {
    const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); });
    if (!p || Date.now() - t0 > 30000) return;
    await sleep(120);
  }
}
async function shot() { await settle(); const r = await page.evaluate(`(() => { window.__e2.redraw(); const p = window.__e2.pixels(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; })()`); return { w: r.w, h: r.h, d: Buffer.from(r.data, 'base64') }; }
function changed(a, b, box) {     // pixels() — снизу вверх (WebGL): строка y экрана = h - 1 - y
  let n = 0, c = 0;
  for (let y = Math.max(0, Math.floor(box[1])); y < Math.min(a.h, box[3]); y++) for (let x = Math.max(0, Math.floor(box[0])); x < Math.min(a.w, box[2]); x++) {
    const i = ((a.h - 1 - y) * a.w + x) * 4, d = Math.max(Math.abs(a.d[i] - b.d[i]), Math.abs(a.d[i + 1] - b.d[i + 1]), Math.abs(a.d[i + 2] - b.d[i + 2]));
    n++; if (d > 6) c++;
  }
  return n ? c / n : 0;
}
const QUIET = ['breath', 'skymove', 'clouds', 'wind', 'lights', 'precip'];
const result = { page: page_, query: opt.query || '', secs: SECS, states: STATES, frames: [], problems: [] };
try {
  await page.goto(`${origin}/${page_}/?vt=1&ui=0${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась');
    await sleep(250);
  }
  const cfg = await page.evaluate(() => { const A = window.E2.fx.find((e) => e.name === 'actors'); return { n: window.E2_BUILDING.frames.length, names: window.E2_BUILDING.frames.map((f) => f.name),
    actors: window.E2_BUILDING.frames.map((f) => ((f.effects.actors || {}).list || []).filter((a) => Object.values(a.media).some((m) => Array.isArray(m) ? m.some((v) => v.video) : m && m.video)).map((a) => a.id)),
    REST: A.REST_S, RESTN: A.REST_NIGHT_S || A.REST_S, fadeS: window.E2_BUILDING.effects.actors.fadeS }; });
  const frames = (opt.frames ? opt.frames.split(',').map(Number) : [...Array(cfg.n).keys()]).filter((f) => f < cfg.n && cfg.actors[f].length);
  await page.evaluate((k) => k.forEach((n) => window.__e2.off(n, true)), QUIET);
  for (const f of frames) {
    const F = { frame: f, name: cfg.names[f], states: {} };
    for (const st of STATES) {
      await page.evaluate((i) => window.__e2.go(i), f);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      await page.evaluate((s) => { window.__e2.setWx(s === 'rain' || s === 'snow' ? s : 'none'); window.__e2.setTod(s === 'night' ? 'night' : s === 'sunset' ? 'sunset' : 'day'); }, st);
      await adv(12000); await settle();
      const dbg = await page.evaluate(() => window.__e2.fx('actors'));
      const heroes = dbg.actors.filter((A) => cfg.actors[f].includes(A.id));
      const boxes = {};
      for (const A of heroes) {
        const p0 = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), A.rect[0], A.rect[1]), p1 = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), A.rect[2], A.rect[3]);
        boxes[A.id] = [p0[0], p0[1], p1[0], p1[1]];
      }
      const rest = st === 'night' ? cfg.RESTN : cfg.REST, limit = rest[1] + cfg.fadeS + SLACK;
      const run = {}, best = {}, moving = {}, tl = {};
      let prev = await shot();
      for (let t = STEP; t <= SECS * 1000; t += STEP) {
        await adv(STEP);
        const s = await shot();
        for (const id of Object.keys(boxes)) {
          const d = changed(s, prev, boxes[id]);
          (tl[id] = tl[id] || []).push(+(100 * d).toFixed(2));
          if (d < STILL) { run[id] = (run[id] || 0) + STEP / 1000; best[id] = Math.max(best[id] || 0, run[id]); } else { run[id] = 0; moving[id] = (moving[id] || 0) + 1; }
        }
        prev = s;
      }
      const R = F.states[st] = {};
      for (const id of Object.keys(boxes)) {
        R[id] = { still_max_s: +(best[id] || 0).toFixed(1), moving_share: +((moving[id] || 0) / (SECS * 1000 / STEP)).toFixed(2), limit_s: +limit.toFixed(1), tl: tl[id] };
        if ((best[id] || 0) > limit) result.problems.push('кадр ' + (f + 1) + ' (' + cfg.names[f] + '), ' + st + ': герой «' + id + '» стоит рисунком ' + (best[id] || 0).toFixed(1) + ' с подряд (можно ≤ ' + limit.toFixed(1) + ' с: пауза ' + rest[1] + ' с + затухание + допуск) — «заморозка»');
      }
    }
    result.frames.push(F);
  }
} catch (e) {
  result.problems.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
jsErrors.forEach((e) => result.problems.push(e));
fs.writeFileSync(path.join(out, 'g22.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G22 браузер: проблем нет');
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
