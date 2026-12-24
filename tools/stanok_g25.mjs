#!/usr/bin/env node
// stanok_g25 — гейт G25 «первая секунда» страницы e2 (e2.0.105; Нарек 23.12 21:47: «вправо-влево нажал, не переходило… очень медленно… всё статично»).
//   node tools/stanok_g25.mjs --site DIR --page PAGE --out DIR [--chrome PATH] [--engine chrome|webkit] [--query break=tap-drop] [--net fast4g|none] [--cpu 4]
// Как настоящий первый заход: кэш пуст, приветствие полное (метки визита нет), НАСТОЯЩЕЕ время (без ?vt=1). Chrome — сеть «Fast 4G» DevTools
// (9 Мбит/с × 0,9 вниз, 1,5 × 0,9 вверх, 165 мс) и процессор ×4; WebKit (движок Safari, iPhone 15) — без замедления (Playwright его не умеет).
// Видеокарта — настоящая (--angle metal, как велит lessons §12 для замеров времени; swiftshader съедает процессор у воркера подготовки и врёт на секунды).
// Сервер — как GitHub Pages: gzip у html/js/json/css, Range у роликов (без Range Safari ролик не играет), Cache-Control max-age=600.
// Проверки (гейт):
//   касание  — на 1-й секунде после открытия — касание правой стрелки (место капли «›»; движка может ещё не быть): кадр обязан смениться
//              на следующий (≤ 8 с после касания), касание не теряется; видимый отклик (смена кадра, плоский рисунок, нажатие стекла) — в отчёт.
//   герой    — к 3-й секунде на текущем кадре хоть один герой движется: вес ролика ≥ 0,5 и секунда ролика меняется (не вода/пламя loop).
// Замеры (в отчёт, для таблицы до/после): первый кадр движка (data-e2=first), «виден» (приветствие прозрачнее 0,6 и кадр есть), байты за 4 с
// и до «виден», переход между кадрами после полной загрузки (касание стрелки → конец смены), повторный вход из кэша (Chrome).
//   reduced motion — тот же «герой к 3-й секунде» при системной настройке «Уменьшить движение» (мягкий режим e2.0.106: выключены только наклон
//              датчиком, наезды камеры шоу, «дыхание» камеры и приближение при смене кадра).
// Красные случаи: ?break=tap-drop (касание до готовности кадра пропадает, как до e2.0.105), ?break=actors-late (герои стоят первые 4 с),
// ?break=rm-still (при «Уменьшить движение» герои выключены, как до e2.0.106).
// Итог: OUT/g25.json (problems, m). Код выхода 0 — проблем нет, 1 — есть.
import http from 'http';
import zlib from 'zlib';
import fs from 'fs';
import path from 'path';
import { guard } from './stanok_guard.mjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const ENGINE = (opt.engine || 'chrome').toLowerCase(), CPU = +(opt.cpu || 4), NET = (opt.net || 'fast4g').toLowerCase();
const TAP_AT = +(opt.tapAt || 1000), HERO_BY = +(opt.heroBy || 3000), WATCH = +(opt.watch || 9000);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(out, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.css': 'text/css', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };
const GZ = new Set(['.html', '.js', '.json', '.css', '.svg']);
const gzCache = new Map();
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const ext = path.extname(f).toLowerCase(), type = MIME[ext] || 'application/octet-stream', st = fs.statSync(f);
  const head = { 'Content-Type': type, 'Cache-Control': 'max-age=600', 'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Last-Modified': st.mtime.toUTCString() };
  if (GZ.has(ext) && /gzip/.test(q.headers['accept-encoding'] || '')) {
    let z = gzCache.get(f); if (!z) { z = zlib.gzipSync(fs.readFileSync(f), { level: 6 }); gzCache.set(f, z); }
    r.writeHead(200, { ...head, 'Content-Encoding': 'gzip', 'Content-Length': z.length, Vary: 'Accept-Encoding' }); r.end(z); return;
  }
  const rg = /bytes=(\d*)-(\d*)/.exec(q.headers.range || '');
  if (rg) {
    const a = rg[1] ? +rg[1] : 0, b = rg[2] ? Math.min(+rg[2], st.size - 1) : st.size - 1;
    r.writeHead(206, { ...head, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Content-Length': b - a + 1 });
    fs.createReadStream(f, { start: a, end: b }).pipe(r); return;
  }
  r.writeHead(200, { ...head, 'Content-Length': st.size });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const result = { page: page_, engine: ENGINE, net: NET, cpu: ENGINE === 'chrome' ? CPU : 1, query: opt.query || '', problems: [], m: {} };
const bad = (t) => result.problems.push(t);

// запись в странице с первой миллисекунды: по каждому кадру браузера — что видно; герои — 10 раз в секунду
const REC = () => {
  const R = window.__g25 = { s: [], tap: null, h: [], w: [] };
  const W0 = window.Worker;     // когда подготовка кадра (core/prep.js в воркере) получила задание и вернула ответ — разбор «где уходит время»
  if (W0) window.Worker = function (u, o) {
    const w = new W0(u, o), pm = w.postMessage.bind(w);
    w.postMessage = (m) => { R.w.push([Math.round(performance.now()), '>', m && m.method, m && m.id]); return pm(m); };
    w.addEventListener('message', (e) => R.w.push([Math.round(performance.now()), '<', e.data && e.data.id, e.data && e.data.res && e.data.res.T]));
    return w;
  };
  addEventListener('pointerdown', (e) => { if (R.tap === null) R.tap = e.timeStamp; }, true);
  let lh = 0;
  const f = (t) => {
    try {
      const de = document.documentElement, E = window.__e2, it = document.getElementById('intro');
      const io = it ? +getComputedStyle(it).opacity : 0;
      const st = E && E.state ? E.state() : null, tp = E && E.taps ? E.taps() : null;
      const fl = document.querySelector('.e2-flat'), flo = fl ? +getComputedStyle(fl).opacity : 0;
      const press = !!document.querySelector('.nav-arr.press');
      R.s.push([Math.round(t), de.getAttribute('data-e2') || '', +io.toFixed(2), st ? st.frame : -1, st ? (st.fading ? 1 : 0) : 0, +flo.toFixed(2), press ? 1 : 0, tp ? tp.want : null,
        de.hasAttribute('data-flat') ? 1 : 0]);     // [8] — плоский рисунок первого кадра из приветствия (e2.0.105, page.html #introF)
      if (E && E.heroes && t - lh >= 100) { lh = t; const hs = E.heroes(); if (hs) R.h.push([Math.round(t), hs]); }
      else if (E && !E.heroes && E.fx && t - lh >= 250) {     // движок до e2.0.105 (замер «до»): тот же смысл из отладки героев
        lh = t; const d = E.fx('actors');
        if (d && d.actors) R.h.push([Math.round(t), d.actors.map((a) => ({ id: a.id, loop: a.loop, w: a.w, vT: a.vT, video: a.kind === 'clip', noplay: false }))]);
      }
    } catch (e) { /* страница ещё строится */ }
    requestAnimationFrame(f);
  };
  requestAnimationFrame(f);
};

function analyse(R, tapWall) {
  const m = {};
  const first = R.s.find((q) => q[1] === 'first' || q[1] === 'all');
  m.firstMs = first ? first[0] : null;
  const vis = R.s.find((q) => (q[1] === 'first' || q[1] === 'all') && q[2] <= 0.6);
  m.visibleMs = vis ? vis[0] : null;
  // рисунок кадра виден: приветствие прозрачнее 0,6, а под ним живая сцена или плоский рисунок того же кадра (e2.0.105)
  const draw = R.s.find((q) => (q[1] === 'first' || q[1] === 'all' || q[8] === 1) && q[2] <= 0.6);
  m.drawMs = draw ? draw[0] : null;
  m.tapMs = R.tap !== null ? Math.round(R.tap) : tapWall;
  // всё, что после второго (контрольного) касания, первому касанию не засчитывается: иначе потерянное касание «находилось» сменой от второго
  const cut = R.t2 != null ? R.t2 : Infinity;
  const f0 = R.s.length ? R.s[0][3] : 0;
  // отклик: первый кадр браузера после касания, где видно действие — смена/перетекание кадра, плоский рисунок, нажатое стекло
  const resp = m.tapMs != null ? R.s.find((q) => q[0] >= m.tapMs && q[0] < cut && (q[4] === 1 || q[5] > 0.05 || q[6] === 1 || (q[3] > 0 && q[3] !== f0))) : null;
  m.responseMs = resp ? resp[0] - m.tapMs : null;
  const moved = m.tapMs != null ? R.s.find((q) => q[0] >= m.tapMs && q[0] < cut && q[3] === 1) : null;
  m.frameAfterTapMs = moved ? moved[0] - m.tapMs : null;
  m.lastFrame = R.s.length ? R.s[R.s.length - 1][3] : null;
  // герой движется: вес ≥ 0,5 и секунда ролика сменилась между соседними замерами (не loop)
  let heroAt = null; const prev = {};
  for (const [t, hs] of R.h) {
    for (const h of hs) {
      if (h.loop || !h.video) continue;
      const p = prev[h.id];
      if (p && h.w >= 0.5 && h.vT !== null && p.vT !== null && h.vT !== p.vT && heroAt === null) heroAt = t;
      prev[h.id] = h;
    }
    if (heroAt !== null) break;
  }
  m.heroMs = heroAt;
  m.heroLog = R.h.filter((q, k) => k % 5 === 0).slice(0, 30);
  m.noplay = R.h.some(([, hs]) => hs.some((h) => h.noplay));
  return m;
}

let browser = null;
try {
  if (ENGINE === 'webkit') {
    const { webkit } = await import('playwright-core');
    guard(null, 'G25');
    browser = await webkit.launch({ headless: true });
  } else {
    const puppeteer = (await import('puppeteer-core')).default;
    browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 180000,
      args: ['--use-angle=' + (opt.angle || 'metal'), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--autoplay-policy=no-user-gesture-required'] });
    guard(browser, 'G25');
  }
  const url = origin + '/' + page_ + '/' + (opt.query ? '?' + opt.query : '');
  async function visit(cold, doTap, rm) {
    rm = rm || 'no-preference';
    let page, cdp = null, raw;
    const bytes = []; let t0wall = null;
    if (ENGINE === 'webkit') {
      const IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
      const ctx = await browser.newContext({ userAgent: IPHONE_UA, viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true, serviceWorkers: 'block', reducedMotion: rm });
      raw = await ctx.newPage();
      await raw.addInitScript(REC);
      raw.on('pageerror', (e) => result.m.errors = (result.m.errors || []).concat(String(e).slice(0, 200)));
      t0wall = Date.now();
      raw.goto(url, { waitUntil: 'commit', timeout: 60000 }).catch(() => {});
      page = { ev: (fn, a) => raw.evaluate(fn, a), tap: (x, y) => raw.touchscreen.tap(x, y), close: () => ctx.close() };
    } else {
      raw = await browser.newPage();
      await raw.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1');
      await raw.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
      cdp = await raw.target().createCDPSession();
      await cdp.send('Network.enable');
      await cdp.send('Network.setCacheDisabled', { cacheDisabled: !!cold });
      if (NET === 'fast4g') await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 165, downloadThroughput: 9e6 / 8 * 0.9, uploadThroughput: 1.5e6 / 8 * 0.9 });
      if (CPU > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU });
      await raw.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: rm }]);     // headless Chrome на Маке отдаёт «уменьшить движение» — тогда героев нет вовсе
      let ts0 = null;
      const urls = {}, starts = {};
      cdp.on('Network.requestWillBeSent', (e) => { if (ts0 === null) ts0 = e.timestamp; urls[e.requestId] = e.request.url.replace(origin, '').split('?')[0]; starts[e.requestId] = Math.round((e.timestamp - ts0) * 1000); });
      cdp.on('Network.loadingFinished', (e) => { if (ts0 !== null) bytes.push([Math.round((e.timestamp - ts0) * 1000), e.encodedDataLength, urls[e.requestId] || '', starts[e.requestId]]); });
      raw.on('pageerror', (e) => result.m.errors = (result.m.errors || []).concat(String(e).slice(0, 200)));
      await raw.evaluateOnNewDocument(REC);
      t0wall = Date.now();
      raw.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch(() => {});     // у puppeteer нет «commit» — не ждём, касание идёт по часам страницы
      for (let k = 0; k < 300; k++) { const u = await raw.evaluate(() => location.href).catch(() => ''); if (u.startsWith(origin)) break; await sleep(10); }
      page = { ev: (fn, a) => raw.evaluate(fn, a), tap: (x, y) => raw.touchscreen.tap(x, y), close: () => raw.close() };
    }
    // ждём 1-ю секунду по часам страницы и касаемся места правой стрелки
    let now = 0;
    for (let k = 0; k < 400; k++) { now = await page.ev(() => performance.now()).catch(() => 0); if (now >= TAP_AT - 25) break; await sleep(15); }
    const pos = await page.ev(() => { const b = document.querySelector('.nav-arr.nav-r'); if (b) { const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, 1]; } return [innerWidth - 26, innerHeight / 2, 0]; }).catch(() => [364, 422, 0]);
    const tapWall = await page.ev(() => Math.round(performance.now())).catch(() => null);
    if (doTap) await page.tap(pos[0], pos[1]);
    await sleep(Math.max(0, WATCH - (Date.now() - t0wall)));
    // переход после загрузки: ещё одно касание стрелки → конец смены
    let trans = null;
    if (doTap) {
      for (let k = 0; k < 60; k++) { const ok = await page.ev(() => document.documentElement.getAttribute('data-e2') === 'all').catch(() => false); if (ok) break; await sleep(500); }
      await page.ev(() => { window.__g25.t2 = null; addEventListener('pointerdown', (e) => { window.__g25.t2 = e.timeStamp; }, { capture: true, once: true }); });
      const p2 = await page.ev(() => { const b = document.querySelector('.nav-arr.nav-r'); if (!b) return null; const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }).catch(() => null);
      const f1 = await page.ev(() => window.__e2 && window.__e2.state().frame).catch(() => null);
      if (p2) {
        await page.tap(p2[0], p2[1]);
        await sleep(2500);
        trans = await page.ev((f1) => { const R = window.__g25; if (R.t2 == null) return null; const s = R.s.filter((q) => q[0] >= R.t2); const st = s.find((q) => q[4] === 1); const end = s.find((q) => q[4] === 0 && q[3] !== f1); return { start: st ? st[0] - R.t2 : null, end: end ? Math.round(end[0] - R.t2) : null }; }, f1).catch(() => null);
      }
    }
    const R = await page.ev(() => window.__g25).catch(() => null);
    const e2err = await page.ev(() => [document.documentElement.getAttribute('data-e2'), window.__e2 ? window.__e2.errors().slice(0, 8).map(String) : 'нет __e2', typeof window.E2, window.E2 && E2.fxGet('actors') ? [E2.fxGet('actors').reduced, matchMedia('(prefers-reduced-motion: reduce)').matches] : null]).catch((e) => String(e));
    const vids = await page.ev(() => [...document.querySelectorAll('video')].map((v) => ({ muted: v.muted, playsinline: v.hasAttribute('playsinline'), paused: v.paused, ready: v.readyState }))).catch(() => []);
    await page.close().catch(() => {});
    const m = R ? analyse(R, tapWall) : {};
    m.e2 = e2err; m.tapPos = pos; m.trans = trans; m.worker = R ? R.w.slice(0, 30) : null; m.videos = vids.length; m.videoAttrs = vids.slice(0, 3);
    if (bytes.length) {
      const sum = (lim) => bytes.filter((b) => b[0] <= lim).reduce((s, b) => s + b[1], 0);
      m.net = bytes.slice(0, 60);
      m.bytes4s = sum(4000); m.bytesAll = sum(1e9); m.bytesFirst = m.firstMs ? sum(m.firstMs) : null; m.bytesVisible = m.visibleMs ? sum(m.visibleMs + 150) : null;
    }
    return m;
  }
  // заход 1 — касание на 1-й секунде; заход 2 — без касаний (первый кадр, «виден», герой текущего кадра, байты); заход 3 — повторный вход из кэша
  const cold = await visit(true, true);
  const calm = await visit(true, false);
  // заход 4 (e2.0.106, «мягкий режим»): системная настройка «Уменьшить движение» — герои, ветер, снег идут как обычно (до e2.0.105 стояли)
  const rmv = await visit(true, false, 'reduce');
  result.m.cold = cold; result.m.calm = calm; result.m.rm = rmv;
  if (ENGINE === 'chrome' && !opt.query) result.m.warm = await visit(false, false);     // повторный вход: кэш браузера (метка визита — та же вкладка → короткое приветствие)
  if (cold.tapMs == null) bad('касание на 1-й секунде не дошло до страницы (нет события pointerdown)');
  else if (cold.frameAfterTapMs == null) bad('касание стрелки на ' + (cold.tapMs / 1000).toFixed(2) + ' с потеряно: до контрольного касания (' + (WATCH / 1000).toFixed(0) + '+ с) кадр не сменился на следующий');
  if (calm.heroMs == null || calm.heroMs > HERO_BY) bad('к ' + (HERO_BY / 1000) + '-й секунде герой не двигается' + (calm.heroMs != null ? ' (первое движение на ' + (calm.heroMs / 1000).toFixed(2) + ' с)' : ' (движения не было вовсе)'));
  if (rmv.heroMs == null || rmv.heroMs > HERO_BY) bad('reduced motion: к ' + (HERO_BY / 1000) + '-й секунде герой не двигается' + (rmv.heroMs != null ? ' (первое движение на ' + (rmv.heroMs / 1000).toFixed(2) + ' с)' : ' (движения не было вовсе)'));
} catch (e) {
  bad('сбой прогона: ' + String(e && e.stack || e).slice(0, 300));
} finally {
  if (browser) await browser.close().catch(() => {});
  srv.close();
}
fs.writeFileSync(path.join(out, 'g25.json'), JSON.stringify(result, null, 1));
const C = result.m.calm;
console.log(JSON.stringify({ problems: result.problems, calm: C && { first: C.firstMs, draw: C.drawMs, visible: C.visibleMs, hero: C.heroMs, b4: C.bytes4s, bVis: C.bytesVisible, all: C.bytesAll }, cold: result.m.cold && { first: result.m.cold.firstMs, visible: result.m.cold.visibleMs, tap: result.m.cold.tapMs, resp: result.m.cold.responseMs, frameAfterTap: result.m.cold.frameAfterTapMs, hero: result.m.cold.heroMs, b4: result.m.cold.bytes4s, trans: result.m.cold.trans }, warm: result.m.warm && { first: result.m.warm.firstMs, visible: result.m.warm.visibleMs, hero: result.m.warm.heroMs, b4: result.m.warm.bytes4s } }));
process.exit(result.problems.length ? 1 : 0);
