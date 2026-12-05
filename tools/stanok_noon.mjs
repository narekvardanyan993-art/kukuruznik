#!/usr/bin/env node
// stanok_noon — снимки сцены e2 по состояниям для листов полудня и интерьера (stanok.py noon, stanok.py interior; e2.0.48).
//   node tools/stanok_noon.mjs --site DIR --page PAGE --out DIR --chrome PATH [--query …] [--frames 0,1,3] [--states day,raw,sunset,night,rain,snow] [--tag noon]
// Состояния: day — кнопка «День» (полдень); raw — «День» без дневной обработки (?off=daylook: сам рисунок); sunset, night — кнопки;
// rain, snow — «День» + осадки, снимок через 16 с (снег лёг, частицы стоят в стоп-кадре); menu — страница с открытым меню при снеге
// (снимок с интерфейсом: на интерьере пункты погоды погашены). Файл: OUT/<состояние>_<кадр>.png (day — OUT/<tag>_<кадр>.png).
// Как G18: телефон 390×844, dsf 2, всё движение стоит (облака, ветер, дыхание, осадки), сцена без интерфейса (__e2.pixels()).
// Пишет OUT/<tag>_<кадр>.png («День» с этим запросом) и при --sunset 1 — OUT/sunset_<кадр>.png. Код 0 — снято всё.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), tag = opt.tag || 'day';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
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
guard(browser, 'NOON');
const page = await browser.newPage();
const errs = [];
page.on('pageerror', (e) => errs.push('ошибка JS: ' + String(e.message).slice(0, 200)));
await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });
const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle() { const t0 = Date.now(); for (;;) { const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); }); if (!p || Date.now() - t0 > 30000) return; await sleep(200); } }
async function save(name) {
  const r = await page.evaluate(`(() => { for (let k = 0; k < 3; k++) window.__e2.redraw(); const p = window.__e2.pixels(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; })()`);
  const buf = Buffer.from(r.data, 'base64'), png = new PNG({ width: r.w, height: r.h }), row = r.w * 4;
  for (let y = 0; y < r.h; y++) buf.copy(png.data, y * row, (r.h - 1 - y) * row, (r.h - y) * row);
  fs.writeFileSync(path.join(out, name + '.png'), PNG.sync.write(png));
}
let shot = 0;
const st0 = opt.states || '';
try {
  await page.goto(`${origin}/${page_}/?vt=1${st0.includes('menu') ? '' : '&ui=0'}&off=clouds,breath,wind,skymove,drift${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась');
    await sleep(250);
  }
  const names = await page.evaluate(() => window.E2_BUILDING.frames.map((f) => f.name));
  const frames = opt.frames ? opt.frames.split(',').map(Number) : [...Array(names.length).keys()];
  await page.evaluate(() => { window.__e2.setWx('none'); window.__e2.setTod('day'); }); await adv(4000);
  const states = (opt.states || (opt.sunset === '1' ? 'day,sunset' : 'day')).split(',');
  async function freeze() { await settle(); await page.evaluate(() => window.__e2.still(true)); }
  for (const f of frames) {
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
      await page.evaluate((i) => window.__e2.go(i), f);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
    }
    await adv(1500);
    for (const st of states) {
      if (st === 'day' || st === 'raw') {
        await freeze();
        if (st === 'raw') await page.evaluate(() => window.__e2.off('daylook', true));
        await save((st === 'day' ? tag : 'raw') + '_' + names[f]); shot++;
        await page.evaluate(() => { window.__e2.off('daylook', false); window.__e2.still(false); });
      } else if (st === 'sunset' || st === 'night') {
        await page.evaluate((t) => window.__e2.setTod(t), st); await adv(st === 'night' ? 12000 : 4000); await freeze();
        await save(st + '_' + names[f]); shot++;
        await page.evaluate(() => { window.__e2.still(false); window.__e2.setTod('day'); }); await adv(9000);
      } else if (st === 'rain' || st === 'snow') {
        await page.evaluate((k) => window.__e2.setWx(k), st); await adv(16000); await freeze();
        await save(st + '_' + names[f]); shot++;
        await page.evaluate(() => { window.__e2.still(false); window.__e2.setWx('none'); }); await adv(32000);
      } else if (st === 'menu') {     // меню на этом кадре (снимок страницы с интерфейсом): видно, какие пункты погашены
        await page.evaluate(() => window.__e2.setWx('snow')); await adv(2000);
        await page.evaluate(() => window.__e2.panel(true, true)); await adv(600); await sleep(800);
        await page.screenshot({ path: path.join(out, 'menu_' + names[f] + '.png') }); shot++;
        await page.evaluate(() => { window.__e2.panel(false, true); window.__e2.setWx('none'); }); await adv(32000);
      } else throw new Error('неизвестное состояние ' + st);
    }
    await page.evaluate(() => window.__e2.still(false));
  }
} catch (e) {
  errs.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
console.log((errs.length ? errs.join('\n') + '\n' : '') + 'NOON ' + tag + ': снимков ' + shot);
await browser.close(); srv.close();
process.exit(errs.length ? 1 : 0);
