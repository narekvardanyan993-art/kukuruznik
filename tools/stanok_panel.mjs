#!/usr/bin/env node
// stanok_panel — меню-шторка e2 рядом с e1 (e2.0.42, отзыв Нарека 02.12): снимки панели, вкладка погоды, замер кадров шторки.
//   node tools/stanok_panel.mjs --site DIR --page PAGE --out DIR --chrome PATH [--e1url URL] [--variants A,B,C,0] [--cpu 1]
// 1) снимки: e2 (и e1 по --e1url — живая страница) на телефоне 390×844 и ПК 1440×900, панель открыта и долистана до погоды:
//    OUT/{e1,e2}-{phone,pc}.png, OUT/{e1,e2}-phone-weather.png (кнопки погоды по центру экрана), OUT/e2-phone-cloudy-wind.png (Тучи вкл, Ветер «буря»).
// 2) погода e2: «Тучи» меняют пасмурность (__e2.fx('weather').overcast), ветер — множитель порыва (__e2.fx('wind').levelK), название погоды
//    под кнопками на каждом языке (hy/ru/en — только слова своего языка), ночью «Тучи» неактивны.
// 3) шторка каждого варианта ?sheet=V: по кадрам браузера (requestAnimationFrame) — когда первая строка видна, когда шторка встала, сколько кадров
//    дольше 1,5 интервала экрана (рывки), перелёт ниже/выше места (отскок); закрытие — до исчезновения. Итог: OUT/panel.json.
// Код выхода 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), CPU = +(opt.cpu || 1);
const VARIANTS = (opt.variants || 'A,B,C,0').split(',');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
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
const result = { page: page_, cpu: CPU, problems: [], shots: [], weather: {}, sheet: {} };
const bad = (t) => result.problems.push(t);
fs.mkdirSync(out, { recursive: true });
// GPU настоящий (без swiftshader): замер кадров шторки — про плавность, а не про программный рендер гейтов
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 180000, args: ['--no-sandbox', '--hide-scrollbars', '--ignore-gpu-blocklist', '--enable-gpu-rasterization',
  '--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows'] });   // безголовый Chrome без этого держит кадры по 66 мс
guard(browser, 'PANEL');
// Кадры шторки — в ОКНЕ Chrome (headless: false): безголовый Chrome выпускает кадры раз в 66–100 мс даже на пустой странице (замер 02.12),
// окно на Маке — по частоте экрана (60/120 Гц). Окно открывается на время замера (~1 мин) и закрывается само.
const live = opt.window === '0' ? browser : await puppeteer.launch({ executablePath: opt.chrome, headless: false, protocolTimeout: 180000,
  args: ['--no-sandbox', '--hide-scrollbars', '--window-size=420,960', '--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows'] });
if (live !== browser) guard(live, 'PANEL-window');
const PHONE = { width: 390, height: 844, deviceScaleFactor: +(opt.dsf || 2), isMobile: true, hasTouch: true }, PC = { width: 1440, height: 900, deviceScaleFactor: 1 };

async function e2Page(view, query, br) {
  const page = await (br || browser).newPage();
  await page.setViewport(view);
  if (CPU > 1) { const cdp = await page.createCDPSession(); await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU }); }
  page.__errs = []; page.on('pageerror', (e) => page.__errs.push(String(e.message).slice(0, 200)));
  await page.goto(`${origin}/${page_}/?perf=0${query ? '&' + query : ''}`, { waitUntil: 'load', timeout: 90000 });
  for (let i = 0; i < 240; i++) { const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')); if (s === 'all') break; await sleep(250); }
  await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; });
  await sleep(2600);   // плашка ушла, прогрев шторки прошёл
  return page;
}
async function openPanel(page) { await page.evaluate(() => window.__e2.panel(true)); await sleep(1300); }
async function scrollTo(page, sel) {
  await page.evaluate((s) => { const e = document.querySelector(s), sc = document.querySelector('.panel-scroll'); if (!e || !sc) return; sc.scrollTop += e.getBoundingClientRect().top - sc.getBoundingClientRect().top - 12; }, sel);
  await sleep(400);
}
async function shot(page, name) { const f = path.join(out, name + '.png'); await page.screenshot({ path: f }); result.shots.push(f); }

// ---------- e1: живая страница (как образец; только читается) ----------
async function e1Shots(url) {
  for (const [tag, view] of [['phone', PHONE], ['pc', PC]]) {
    const page = await browser.newPage();
    await page.setViewport(view);
    try {
      await page.goto(url, { waitUntil: 'load', timeout: 90000 });
      await sleep(9000);   // экран загрузки и приветствие e1
      await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; });
      const m = await page.$('#menuBtn, #panelBtn, [aria-controls=panel]');
      if (m) { await m.click(); await sleep(2600); }
      await shot(page, 'e1-' + tag);
      if (tag === 'phone') {
        await page.evaluate(() => { const e = document.getElementById('wxChips') || document.getElementById('precipSeg'); if (e) e.scrollIntoView({ block: 'center' }); });
        await sleep(700); await shot(page, 'e1-phone-weather');
        result.e1 = await page.evaluate(() => Array.from(document.querySelectorAll('#todSeg [data-i18n], #precipSeg [data-i18n], #wxChips [data-i18n], .p-grp h3, #wxName')).map((e) => e.textContent.trim()).filter(Boolean));
      }
    } catch (e) { bad('e1 ' + tag + ': ' + String(e.message).slice(0, 200)); }
    await page.close();
  }
}

try {
  if (opt.e1url) await e1Shots(opt.e1url);
  // ---------- e2: снимки ----------
  for (const [tag, view] of [['phone', PHONE], ['pc', PC]]) {
    const page = await e2Page(view, 'lang=ru');
    await openPanel(page); await shot(page, 'e2-' + tag);
    if (tag === 'phone') {
      await scrollTo(page, '#pnWx'); await shot(page, 'e2-phone-weather');
      // ---------- погода: тучи и ветер ----------
      const W = (n) => page.evaluate((x) => window.__e2.fx(x), n);
      const w0 = await W('weather'), v0 = await W('wind');
      await page.tap('[data-sky=cloudy]'); await sleep(300);
      for (let k = 0; k < 2; k++) { await page.tap('#windBtn'); await sleep(250); }
      await sleep(4600);   // fadeMs 4 с, ветер 2,5 с
      const w1 = await W('weather'), v1 = await W('wind');
      const ui1 = await page.evaluate(() => ({ name: document.getElementById('wxName').textContent, cloudOn: document.querySelector('[data-sky=cloudy]').classList.contains('on'), wind: document.getElementById('windBtn').getAttribute('data-wind') }));
      await shot(page, 'e2-phone-cloudy-wind');
      result.weather.before = { overcast: w0.overcast, cloudy: w0.cloudy, windLevel: v0.level, windK: v0.levelK };
      result.weather.after = { overcast: w1.overcast, cloudy: w1.cloudy, windLevel: v1.level, windK: v1.levelK, ui: ui1 };
      if (!(w1.overcast > w0.overcast + 0.2)) bad('«Тучи» не сделали пасмурно: ' + w0.overcast + ' → ' + w1.overcast);
      if (!(v1.level === 2 && v1.levelK > 2)) bad('«Ветер» ×2 не дал бурю: уровень ' + v1.level + ', множитель ' + v1.levelK);
      if (v0.levelK !== 1) bad('ветер по умолчанию не 1 (вид изменился): ' + v0.levelK);
      if (ui1.name !== 'Пасмурно') bad('название погоды «' + ui1.name + '», нужно «Пасмурно»');
      // языки: слова только своего языка
      const words = {};
      for (const l of ['hy', 'ru', 'en']) {
        await page.evaluate((x) => { const b = document.querySelector('[data-lang=' + x + ']'); b.click(); }, l); await sleep(1400);
        words[l] = await page.evaluate(() => Array.from(document.querySelectorAll('#pnSky [data-i18n], #wxName')).map((e) => e.textContent.trim()));
        const mix = words[l].join(' ');
        const re = { hy: /[А-Яа-яA-Za-z]/, ru: /[Ա-ևA-Za-z]/, en: /[Ա-ևА-Яа-я]/ }[l];
        if (re.test(mix)) bad('язык ' + l + ': чужие буквы в «Небо и воздух»: ' + mix);
      }
      result.weather.words = words;
      await page.evaluate(() => document.querySelector('[data-lang=ru]').click()); await sleep(900);
      await page.evaluate(() => window.__e2.setTod('night')); await sleep(700);
      const nt = await page.evaluate(() => ({ dis: document.querySelector('[data-sky=cloudy]').disabled, title: document.querySelector('[data-sky=cloudy]').title, cloudy: window.__e2.fx('weather').cloudy }));
      result.weather.night = nt;
      if (!nt.dis || nt.cloudy) bad('ночью «Тучи» не погасли: ' + JSON.stringify(nt));
      if (page.__errs.length) bad('ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
    }
    await page.close();
  }
  // ---------- шторка: варианты ----------
  for (const V of VARIANTS) {
    const page = await e2Page(PHONE, 'lang=ru&sheet=' + V, live);
    const runs = [];
    // фон: те же кадры браузера без шторки (сцена живёт) — от них считаются рывки шторки
    const base = await page.evaluate(() => new Promise((res) => { const g = []; let l = 0; const t0 = performance.now(); (function f(ts) { if (l) g.push(ts - l); l = ts; if (performance.now() - t0 < 1500) requestAnimationFrame(f); else res(g); })(); }));
    const bs = base.slice().sort((a, b) => a - b), bMed = bs[Math.floor(bs.length / 2)] || 16.7, bJank = base.filter((g) => g > 1.5 * bMed).length / Math.max(1, base.length);
    for (let k = 0; k < 3; k++) {
      await page.evaluate(() => {
        const pn = document.getElementById('panel'), b = document.querySelector('#pnTod [data-tod=day]');
        window.__m = { t0: 0, fr: [], open: true };
        const y = () => { const m = new DOMMatrixReadOnly(getComputedStyle(pn).transform); return m.m42; };
        document.getElementById('menuBtn').addEventListener('pointerdown', function h() {
          window.__m.t0 = performance.now(); window.__m.open = !document.body.classList.contains('panel-open');
          (function f(ts) { const r = b.getBoundingClientRect(), el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            window.__m.fr.push([performance.now() - window.__m.t0, y(), +getComputedStyle(pn).opacity, !!el && (el === b || b.contains(el)), getComputedStyle(pn).visibility]);
            if (performance.now() - window.__m.t0 < 900) requestAnimationFrame(f); })();
        }, { once: true, capture: true });
      });
      const mb = await (await page.$('#menuBtn')).boundingBox();
      await page.touchscreen.tap(mb.x + mb.width / 2, mb.y + mb.height / 2); await sleep(1300);
      const o = await page.evaluate(() => window.__m);
      await page.evaluate(() => {
        const pn = document.getElementById('panel'); window.__m = { t0: 0, fr: [] };
        const y = () => new DOMMatrixReadOnly(getComputedStyle(pn).transform).m42;
        document.getElementById('menuBtn').addEventListener('pointerdown', function () {
          window.__m.t0 = performance.now();
          (function f() { window.__m.fr.push([performance.now() - window.__m.t0, y(), +getComputedStyle(pn).opacity, false, getComputedStyle(pn).visibility]); if (performance.now() - window.__m.t0 < 600) requestAnimationFrame(f); })();
        }, { once: true, capture: true });
      });
      await page.touchscreen.tap(mb.x + mb.width / 2, mb.y + mb.height / 2); await sleep(900);
      const c = await page.evaluate(() => window.__m);
      const vis = o.fr.find((q) => q[2] >= 0.5 && q[3] && q[4] === 'visible');
      const ys = o.fr.map((q) => q[1]), y0 = ys[0];
      const settle = (() => { for (let i = 0; i < o.fr.length; i++) if (o.fr.slice(i).every((q) => Math.abs(q[1]) < 0.5)) return o.fr[i][0]; return null; })();
      const mv = o.fr.find((q) => q[4] === 'visible' && q[2] > 0.5), anim = settle && mv ? settle - mv[0] : null;   // своё время шторки: от первого кадра, где она видна, до «встала»
      const over = Math.max(0, -Math.min(...ys));        // ушла выше места — отскок
      const back = ys.some((v, i) => i > 0 && v > ys[i - 1] + 0.5);   // на подъёме поехала вниз
      const gaps = o.fr.slice(1).map((q, i) => q[0] - o.fr[i][0]).filter((g, i) => o.fr[i + 1][0] <= (settle || 500));
      const iv = bMed;
      const jank = gaps.filter((g) => g > 1.5 * iv).length, jankBase = +(bJank * gaps.length).toFixed(1);
      const gone = c.fr.find((q) => q[2] <= 0.05 || q[4] === 'hidden');
      runs.push({ visibleMs: vis ? Math.round(vis[0]) : null, settleMs: settle && Math.round(settle), animMs: anim && Math.round(anim), startY: Math.round(y0), overshootPx: +over.toFixed(2), backstep: back,
        frames: gaps.length, frameMs: +iv.toFixed(1), janky: jank, jankyBase: jankBase, maxGapMs: Math.round(Math.max(0, ...gaps)), closeMs: gone ? Math.round(gone[0]) : null });
      await sleep(500);
    }
    result.sheet[V] = runs; result.base = result.base || {}; result.base[V] = { frameMs: +bMed.toFixed(1), jankShare: +bJank.toFixed(3) };
    for (const r of runs) {
      if (V !== '0' && r.overshootPx > 0.5) bad('шторка ' + V + ': отскок выше места ' + r.overshootPx + ' px');
      if (V !== '0' && r.backstep) bad('шторка ' + V + ': на подъёме поехала назад');
      if (V !== '0' && r.janky > Math.ceil(r.jankyBase) + 1) bad('шторка ' + V + ': рывков ' + r.janky + ' против ' + r.jankyBase + ' у сцены без шторки (кадр > 1,5 × ' + r.frameMs + ' мс)');
      if (V !== '0' && r.animMs > 450 + 1.5 * r.frameMs) bad('шторка ' + V + ': своё время ' + r.animMs + ' мс (> 450 мс + кадр)');
    }
    if (V !== '0') {   // снимок середины подъёма: фон затемнён/отступил/размыт
      await page.evaluate(() => window.__e2.panel(true)); await sleep(140); await shot(page, 'e2-sheet-' + V + '-mid');
      await sleep(1200); await shot(page, 'e2-sheet-' + V);
      await page.evaluate(() => window.__e2.panel(false)); await sleep(600);
    }
    if (page.__errs.length) bad('шторка ' + V + ': ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
    await page.close();
  }
  // ---------- смахнуть вниз пальцем (вариант по умолчанию) ----------
  {
    const page = await e2Page(PHONE, 'lang=ru', live);
    await openPanel(page);
    const cdp = await page.createCDPSession();
    const r = await page.evaluate(() => { const b = document.getElementById('pnTitle').getBoundingClientRect(); return [b.left + 40, b.top + b.height / 2]; });
    const pts = [[r[0], r[1]]]; for (let i = 1; i <= 8; i++) pts.push([r[0], r[1] + i * 28]);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: pts[0][0], y: pts[0][1] }] });
    for (const p of pts.slice(1)) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: p[0], y: p[1] }] }); await sleep(16); }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await sleep(700);
    const st = await page.evaluate(() => ({ open: document.body.classList.contains('panel-open'), vis: getComputedStyle(document.getElementById('panel')).visibility, tr: document.getElementById('panel').style.transform }));
    result.swipe = st;
    if (st.open || st.vis !== 'hidden') bad('смахивание вниз не закрыло шторку: ' + JSON.stringify(st));
    // короткое протягивание (40 px) — шторка возвращается на место
    await openPanel(page);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: r[0], y: r[1] }] });
    for (let i = 1; i <= 4; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: r[0], y: r[1] + i * 10 }] }); await sleep(60); }
    await sleep(120);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await sleep(700);
    const st2 = await page.evaluate(() => ({ open: document.body.classList.contains('panel-open'), y: new DOMMatrixReadOnly(getComputedStyle(document.getElementById('panel')).transform).m42 }));
    result.swipeBack = st2;
    if (!st2.open || Math.abs(st2.y) > 0.5) bad('короткое протягивание не вернуло шторку на место: ' + JSON.stringify(st2));
    await page.close();
  }
} catch (e) { bad('прогон упал: ' + String(e.stack || e.message).slice(0, 400)); }
fs.writeFileSync(path.join(out, 'panel.json'), JSON.stringify(result, null, 1));
await browser.close(); if (live !== browser) await live.close(); srv.close();
const brief = Object.fromEntries(Object.entries(result.sheet).map(([k, v]) => [k, v.map((r) => `${r.visibleMs}/${r.animMs}/${r.closeMs}мс f${r.frameMs} j${r.janky}~${r.jankyBase} o${r.overshootPx}`).join(' ')]));
console.log('PANEL ' + (result.problems.length ? 'КРАСНЫЙ' : 'зелёный') + ' ' + JSON.stringify(brief) + result.problems.map((p) => '\n  - ' + p).join(''));
process.exit(result.problems.length ? 1 : 0);
