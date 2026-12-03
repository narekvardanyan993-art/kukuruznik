#!/usr/bin/env node
// stanok_hs — варианты точек-инфо ?hs=V1..V4 (e2.0.46; отзыв Нарека 02.12 «точечки и окна дёшево, старьё»): ролик и снимки одного варианта.
//   node tools/stanok_hs.mjs --site DIR --page PAGE --out DIR --chrome PATH --hs V1 [--frame 0] [--key church] [--fps 30] [--lang ru]
// Телефон 390×844, dsf 2. Сцена — по виртуальным часам (?vt=1, шаг = 1/fps), переходы CSS — на паузе и ставятся на время ролика
// (document.getAnimations → pause → currentTime), поэтому ролик ровный, сколько бы ни шёл снимок. Сценарий ролика (5 с):
//   0–2,2 с точки проявляются (как при входе в кадр) · 2,4 с палец на точке · 2,55 с окно открывается · 4,3 с закрыть · до 5 с.
// Пишет OUT/<hs>/f0000.png… (кадры ролика), OUT/<hs>.json (состояния, места окна и героя, проблемы).
// Проверки (код 1): ошибки JS; настоящее касание не открывает окно; окно вне экрана/выреза; окно задевает героя кадра; точка меньше 44 px касания.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), HS = opt.hs, KEY = opt.key || 'church';
const FPS = +(opt.fps || 30), DT = 1000 / FPS, FRAME = +(opt.frame || 0);
const T_PRESS = 2400, T_OPEN = 2550, T_CLOSE = 4300, T_END = 5000;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => {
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
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000, args: ['--use-angle=' + (opt.angle || 'swiftshader'), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'] });
guard(browser, 'HS ' + HS);
const res = { hs: HS, key: KEY, frame: FRAME, fps: FPS, states: {}, problems: [] };
const bad = (s) => res.problems.push(s);
const fdir = path.join(out, HS);
fs.mkdirSync(fdir, { recursive: true });
for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));   // прошлый прогон не смешивается с новым (не удаляем)

async function load(vt) {
  const page = await browser.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200))); page.__errs = errs;
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await page.goto(`${origin}/${page_}/?perf=0&lang=${opt.lang || 'ru'}&f=${FRAME}&hs=${HS}${vt ? '&vt=1' : ''}`, { waitUntil: 'load', timeout: 90000 });
  for (let i = 0; i < 480; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 479) throw new Error('страница не загрузилась (' + s + ')');
    await sleep(250);
  }
  await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; });
  return page;
}
const rect = (page, sel) => page.evaluate((s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map((v) => +v.toFixed(1)); }, sel);
const inter = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));

try {
  // ---------- 1. настоящее касание пальцем (живые часы): открывает, второе касание мимо — закрывает ----------
  {
    const page = await load(false);
    await sleep(4200);   // плашка ушла, точки проявились
    const st = await page.evaluate(() => window.__e2.spots());
    const d = st && st.dots.find((x) => x.key === KEY);
    if (!d) throw new Error('нет точки ' + KEY + ' на кадре ' + FRAME + ': ' + JSON.stringify(st && st.dots.map((x) => x.key)));
    const hit = await page.evaluate(() => { const r = document.querySelector('.hs-dot').getBoundingClientRect(); return [r.width, r.height]; });
    if (Math.round(hit[0]) < 44 || Math.round(hit[1]) < 44) bad('касание точки ' + hit.map((v) => v.toFixed(1)).join('×') + ' px (< 44)');   // 43,99998 — дробь вёрстки, не меньше
    const sx = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().left);
    await page.touchscreen.tap(d.x + sx, d.y); await sleep(1300);
    const o = await page.evaluate(() => window.__e2.spots().open);
    if (!o || o.key !== KEY) bad('касание пальцем не открыло окно ' + KEY + ': ' + JSON.stringify(o));
    await page.touchscreen.tap(30, 420); await sleep(900);
    if (await page.evaluate(() => window.__e2.spots().open)) bad('касание мимо окна не закрыло его');
    if (page.__errs.length) bad('ошибки JS (касание): ' + page.__errs.slice(0, 3).join('; '));
    await page.close();
  }
  // ---------- 2. ролик по виртуальным часам ----------
  const page = await load(true);
  await page.evaluate(() => window.__e2.advance(4200));   // плашка ушла, кадр живёт
  await page.evaluate(() => {
    window.__hsT = 0; window.__hsAn = new Map();
    window.__hsTick = (T) => {   // новые переходы/анимации — на паузу от их рождения; все — на время T от рождения
      for (const a of document.getAnimations()) {
        if (!window.__hsAn.has(a)) { window.__hsAn.set(a, T); a.pause(); }
        try { a.currentTime = Math.max(0, T - window.__hsAn.get(a)); } catch (e) { /* закончилась и снята */ }
      }
    };
    // точки — как при входе в кадр: снять «show», дать стилю встать, вернуть (одноразовое появление лесенкой)
    document.querySelectorAll('.hs-dot').forEach((b) => b.classList.remove('show'));
    getComputedStyle(document.querySelector('.hs-dot')).opacity;
  });
  const shotsAt = { rest: 2200, press: T_PRESS + 90, open: T_CLOSE - 100, close: T_CLOSE + 110 };
  let k = 0;
  for (let T = 0; T <= T_END + 0.1; T += DT, k++) {
    const t = Math.round(T);
    await page.evaluate((args) => {
      const [t, tp, to, tc, key, dt] = args;
      if (t > 0) window.__e2.advance(dt);
      else window.__e2.redraw();
      if (t <= 0) document.querySelectorAll('.hs-dot').forEach((b) => b.classList.add('show'));
      if (t >= tp && !window.__hsP) { window.__hsP = 1; E2.Spots.press(key, true); }
      if (t >= to && !window.__hsO) { window.__hsO = 1; E2.Spots.press(key, false); E2.Spots.open(key); }
      if (t >= tc && !window.__hsC) { window.__hsC = 1; E2.Spots.close(); }
      document.querySelectorAll('#hsPopup, #hsLine, #hsDim, .hs-dot').forEach((e) => getComputedStyle(e).opacity);   // переходы родились в этом кадре
      window.__hsTick(t);
      window.__e2.redraw();
    }, [t, T_PRESS, T_OPEN, T_CLOSE, KEY, DT]);
    await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
    for (const [name, at] of Object.entries(shotsAt)) {
      if (!res.states[name] && T >= at) {
        res.states[name] = { frame: k, t };
        if (name === 'open') {
          const s = await page.evaluate(() => window.__e2.spots());
          res.states.open.box = await rect(page, '#hsPopup'); res.states.open.side = s.open && s.open.side; res.states.open.heroes = s.heroes;
          res.states.open.dot = (s.dots.find((x) => x.key === KEY) || {});
          res.states.open.safe = await rect(page, '#hsSafe'); res.states.open.bar = await rect(page, '#bar');
          res.states.open.title = await page.evaluate(() => { const e = document.getElementById('hsTitle'); return e ? e.textContent : null; });
          res.states.open.text = await page.evaluate(() => document.getElementById('hsText').textContent);
        }
      }
    }
  }
  res.frames = k;
  const o = res.states.open;
  if (!o || !o.box) bad('окно не открылось в ролике');
  else {
    const sx = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().left);
    for (const h of o.heroes || []) { const hr = [h[0] + sx, h[1], h[2] + sx, h[3]], a = inter(o.box, hr); if (a > 0.02 * (hr[2] - hr[0]) * (hr[3] - hr[1])) bad('окно задевает героя: ' + Math.round(a) + ' px² (окно ' + o.box + ', герой ' + hr.map(Math.round) + ')'); }
    if (o.box[0] < 0 || o.box[2] > 390 || o.box[1] < o.safe[1] - 0.5 || (o.bar && o.box[3] > o.bar[1] + 0.5)) bad('окно вне места: ' + o.box + ' (вырез ' + o.safe[1] + ', ряд ‹ меню › ' + (o.bar && o.bar[1]) + ')');
  }
  if (page.__errs.length) bad('ошибки JS (ролик): ' + page.__errs.slice(0, 3).join('; '));
  await page.close();
} catch (e) {
  bad('сбой: ' + String(e && e.stack || e).slice(0, 400));
}
fs.writeFileSync(path.join(out, HS + '.json'), JSON.stringify(res, null, 1));
console.log(HS + ': кадров ' + (res.frames || 0) + (res.problems.length ? '; ПРОБЛЕМЫ:\n  - ' + res.problems.join('\n  - ') : '; проблем нет'));
await browser.close(); srv.close();
process.exit(res.problems.length ? 1 : 0);
