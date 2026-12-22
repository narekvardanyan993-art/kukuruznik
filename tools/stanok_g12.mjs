#!/usr/bin/env node
// stanok_g12 — гейт G12 «интерфейс» страницы e2 (docs/STANOK.md §5.4–5.5, §6): панель открывается быстро, плашка приходит и уходит.
//   node tools/stanok_g12.mjs --site DIR --page PAGE --out DIR --chrome PATH [--cpu 4] [--query break=panel-slow]
// Телефон 390×844, НАСТОЯЩЕЕ время (CSS-переходы идут по часам браузера, виртуальных часов тут нет), процессор замедлен ×--cpu (по умолчанию 4).
// Проверки:
//   плашка  — на 0,5 с после первого кадра она есть (название и подпись), на 2,95 с её уже нет (держится 2,4 с — e2.0.25), на 4-й секунде
//             есть бирка; смена кадра плашку сама НЕ приводит (один раз за заход, e2.0.25); тап по бирке — плашка снова;
//             плашка и бирка не ложатся на прямоугольники изюминок кадра (по карте экрана, как G7).
//   панель  — тап по меню → первая строка («День») видна (непрозрачность ≥ 0,5) и под пальцем именно она ≤ 300 мс; закрытие ≤ 60 % времени открытия + 50 мс;
//             тап по «Ночь» в панели меняет время суток (__e2.tod().name).
// Красные случаи: ?break=panel-slow (панель открывается 1,2 с), ?break=plate-cover (плашка на герое), ?break=plate-old (плашка e2.0.23: 3 с, на каждом кадре).
// Итог: OUT/g12.json. Код выхода 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard, touchIds } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), CPU = +(opt.cpu || 4);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PLATE_GONE_MS = +(opt.plateGone || 2950);
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream';
  r.writeHead(200, { 'Content-Type': type, 'Content-Length': st.size, 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const result = { page: page_, cpu: CPU, query: opt.query || '', problems: [], m: {} };
const bad = (t) => result.problems.push(t);
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 120000, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars'] });
guard(browser, 'G12');
try {
  const page = touchIds(await browser.newPage());
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const cdp = await page.createCDPSession(); await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU });
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200)));
  await page.goto(`${origin}/${page_}/?perf=0${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  // момент, когда зритель впервые видит сцену: страница сказала «первый кадр» (data-e2=first) И экран загрузки начал уходить (e2.0.30: .wl.out/hidden;
  // плашка ждёт его — core/ui.js) — от него отсчёт плашки
  await page.evaluate(() => { window.__t = {}; const id = setInterval(() => { const s = document.documentElement.getAttribute('data-e2'), wl = document.querySelector('.wl');
    if ((s === 'first' || s === 'all') && (!wl || wl.hidden || wl.classList.contains('out'))) { window.__t.first = performance.now(); window.__t.wl = !!wl; clearInterval(id); } }, 15); });
  for (let i = 0; i < 480; i++) { if ((await page.evaluate(() => window.__t.first || 0))) break; await sleep(250); }
  result.m.loader = await page.evaluate(() => window.__t.wl);
  const t0 = await page.evaluate(() => window.__t.first);
  if (!t0) throw new Error('страница не дошла до первого кадра');
  const sinceFirst = () => page.evaluate(() => performance.now() - window.__t.first);
  const waitTo = async (ms) => { const n = await sinceFirst(); if (n < ms) await sleep(ms - n); };
  const UI = () => page.evaluate(() => window.__e2.ui());
  await waitTo(500); const u1 = await UI(); result.m.plate500 = { on: u1.plate, text: u1.plateText, pos: u1.pos, at: Math.round(await sinceFirst()) };
  if (!u1.plate) bad('плашки нет на 0,5 с после первого кадра');
  else if (!u1.plateText.trim()) bad('плашка пустая');
  // изюминки: плашка/бирка не ложатся на прямоугольники
  const heroes = () => page.evaluate(() => { const a = window.__e2.fx('actors'); if (!a || !a.actors) return []; return a.actors.map((A) => { const r = A.figure || A.rect, p = window.__e2.project(r[0], r[1], 0.5), q = window.__e2.project(r[2], r[3], 0.5); return [Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])]; }); });
  const hit = (r, B) => B.some((b) => Math.min(r[2], b[2]) - Math.max(r[0], b[0]) > 2 && Math.min(r[3], b[3]) - Math.max(r[1], b[1]) > 2);
  const H = await heroes();
  if (u1.plate && hit(u1.plateRect, H)) bad('плашка лежит на изюминке кадра');
  // e2.0.25 (отзыв Нарека 20.11): плашка уходит раньше — к 2,95 с её нет (держится 2,4 с; e2.0.23 — 3 с, красный)
  await waitTo(PLATE_GONE_MS); const u3 = await UI(); result.m.plateGone = { on: u3.plate, at: Math.round(await sinceFirst()) };
  if (u3.plate) bad('плашка ещё видна на ' + (PLATE_GONE_MS / 1000) + ' с после первого кадра (нужно: ушла раньше 3 с)');
  await waitTo(4200); const u4 = await UI(); result.m.plate4s = { on: u4.plate, tag: u4.tag, tagPos: u4.tagPos, at: Math.round(await sinceFirst()) };
  if (u4.plate) bad('плашка не ушла к 4-й секунде');
  if (!u4.tag) bad('после плашки нет бирки');
  else if (hit(u4.tagRect, H)) bad('бирка лежит на изюминке кадра');
  // плашка приходит сама ОДИН раз за заход: следующий кадр — без неё (только бирка). e2.0.23 показывал её на каждой смене кадра (красный)
  await page.evaluate(() => window.__e2.go(window.__e2.state().frame + 1));
  let sawPlate = false;
  for (let k = 0; k < 30; k++) { await sleep(100); if ((await UI()).plate) sawPlate = true; }
  const u6 = await UI(); result.m.nextFrame = { frame: u6.frame, plate: sawPlate, tag: u6.tag };
  if (sawPlate) bad('плашка пришла снова на смене кадра (нужно: сама — один раз за заход)');
  if (!u6.tag) bad('на следующем кадре нет бирки');
  // тап по бирке — плашка снова
  const tb = await page.$('#plateTag'), bb = tb && (await tb.boundingBox());
  if (bb) { await page.touchscreen.tap(bb.x + bb.width / 2, bb.y + bb.height / 2); await sleep(600); const u5 = await UI(); result.m.tagTap = { plate: u5.plate }; if (!u5.plate) bad('тап по бирке не вернул плашку'); await sleep(3600 * 1.0); }
  // панель: тап по меню → когда первая строка видна и под пальцем
  await page.evaluate(() => {
    window.__p = { t: 0, vis: 0, close: 0 };
    const m = document.getElementById('menuBtn');
    m.addEventListener('pointerdown', () => { window.__p.t = performance.now(); window.__p.vis = 0; window.__p.close = 0; const was = document.body.classList.contains('panel-open');
      (function f() {
        const b = document.querySelector('#pnTod [data-tod=day]'), pn = document.getElementById('panel'), r = b.getBoundingClientRect(), op = +getComputedStyle(pn).opacity;
        const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2), under = !!el && (el === b || b.contains(el));
        if (!was) { if (op >= 0.5 && under && getComputedStyle(pn).visibility === 'visible') { window.__p.vis = performance.now() - window.__p.t; return; } }
        else if (op <= 0.05 || getComputedStyle(pn).visibility === 'hidden') { window.__p.close = performance.now() - window.__p.t; return; }
        if (performance.now() - window.__p.t < 4000) requestAnimationFrame(f);
      })(); }, true);
  });
  const mb = await (await page.$('#menuBtn')).boundingBox();
  await page.touchscreen.tap(mb.x + mb.width / 2, mb.y + mb.height / 2); await sleep(1800);
  const open = await page.evaluate(() => ({ ms: window.__p.vis, open: window.__e2.ui().panel }));
  result.m.panelOpenMs = Math.round(open.ms);
  if (!open.open) bad('тап по меню не открыл панель');
  else if (!open.ms) bad('панель открылась, но первая строка не стала видимой и нажимаемой за 4 с');
  else if (open.ms > 300) bad('панель открывается ' + Math.round(open.ms) + ' мс (> 300 мс при замедлении ×' + CPU + ')');
  const nb = await (await page.$('#pnTod [data-tod=night]')).boundingBox();
  await page.touchscreen.tap(nb.x + nb.width / 2, nb.y + nb.height / 2); await sleep(900);
  const tod = await page.evaluate(() => window.__e2.tod());
  result.m.todAfterTap = tod && tod.name;
  if (!tod || tod.name !== 'night') bad('тап по «Ночь» в панели не сменил время суток (' + (tod && tod.name) + ')');
  const mb2 = await (await page.$('#menuBtn')).boundingBox();
  await page.touchscreen.tap(mb2.x + mb2.width / 2, mb2.y + mb2.height / 2); await sleep(1200);
  const cl = await page.evaluate(() => ({ ms: window.__p.close, open: window.__e2.ui().panel }));
  result.m.panelCloseMs = Math.round(cl.ms);
  if (cl.open) bad('повторный тап по меню не закрыл панель');
  else if (open.ms && cl.ms && cl.ms > 0.6 * open.ms + 50) bad('закрытие ' + Math.round(cl.ms) + ' мс дольше 60 % открытия (' + Math.round(open.ms) + ' мс) + 50 мс');
  if (errs.length) bad('ошибки JS: ' + errs.slice(0, 3).join('; '));
  const e2e = await page.evaluate(() => window.__e2.errors()); if (e2e.length) bad('ошибки движка: ' + e2e.slice(0, 3).join('; '));
} catch (e) { bad('прогон упал: ' + String(e.message).slice(0, 300)); }
fs.mkdirSync(out, { recursive: true });
fs.writeFileSync(path.join(out, 'g12.json'), JSON.stringify(result, null, 1));
await browser.close(); srv.close();
console.log('G12 ' + (result.problems.length ? 'КРАСНЫЙ' : 'зелёный') + ' ' + JSON.stringify(result.m) + result.problems.map((p) => '\n  - ' + p).join(''));
process.exit(result.problems.length ? 1 : 0);
