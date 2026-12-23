#!/usr/bin/env node
// stanok_sizes — B31 (план советника до 22.12): здание e2 на всех размерах iPhone одной загрузкой страницы — быстрее, чем
// stanok_menu.mjs (там на каждый вид своя загрузка, в облаке > 9 мин на вид). Страница грузится один раз, дальше меняется только
// размер окна: 375×667 (SE), 390×844 (12–14), 393×852 (15–16), 430×932 (Plus / Pro Max).
//   node tools/stanok_sizes.mjs --site DIR --page PAGE --out DIR --chrome PATH [--lang ru] [--frame 0]
// На каждый размер: снимок «меню закрыто» и «меню открыто» (OUT/<w>-<lang>-closed.png, -open.png) и проверки:
// страница не шире экрана; кнопка меню целиком в экране и ≥ 44×44; открытая панель целиком в экране; нет ошибок JS.
// Итог: OUT/sizes-<lang>.json и OUT/sizes-<lang>.jpg (лист). Проверки только читают страницу — движок не меняют.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), lang = opt.lang || 'ru';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', rg = q.headers.range;
  if (rg) {
    const m = /bytes=(\d*)-(\d*)/.exec(rg), a = m[1] ? +m[1] : 0, b = m[2] ? Math.min(+m[2], st.size - 1) : st.size - 1;
    r.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': b - a + 1 });
    fs.createReadStream(f, { start: a, end: b }).pipe(r); return;
  }
  r.writeHead(200, { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Content-Length': st.size });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const SIZES = [[375, 667], [390, 844], [393, 852], [430, 932]];
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars'] });
guard(browser, 'SIZES');      // T16: сторож, как у других гейтов станка — убитый по таймауту прогон не оставит Chrome-сироту
const res = { page: page_, lang, sizes: [], problems: [] };
const bad = (s) => res.problems.push(s);
fs.mkdirSync(out, { recursive: true });
try {
  const page = await browser.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200)));
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await page.goto(`${origin}/${page_}/?perf=0&vt=1&lang=${lang}&f=${opt.frame || 0}`, { waitUntil: 'load', timeout: 120000 });
  for (let i = 0; i < 2400; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 2399) throw new Error('страница не загрузилась (' + s + ')');
    await sleep(250);
  }
  await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; window.__e2.advance(4200); window.__e2.redraw(); });
  for (const [w, h] of SIZES) {
    await page.setViewport({ width: w, height: h, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await sleep(400);
    await page.evaluate(() => { window.dispatchEvent(new Event('resize')); window.__e2.advance(600); window.__e2.redraw(); });
    await sleep(300);
    const tag = w + '×' + h;
    const closed = await page.evaluate(() => {
      const m = document.getElementById('menuBtn'), r = m ? m.getBoundingClientRect() : null;
      return { sw: document.documentElement.scrollWidth, iw: innerWidth, ih: innerHeight, btn: r ? [r.left, r.top, r.right, r.bottom] : null };
    });
    await page.screenshot({ path: path.join(out, `${w}-${lang}-closed.png`) });
    if (closed.sw > closed.iw + 1) bad(`${tag}: страница шире экрана (${closed.sw} > ${closed.iw})`);
    if (!closed.btn) bad(`${tag}: нет кнопки меню`);
    else {
      const [l, t, r, b] = closed.btn;
      if (l < 0 || t < 0 || r > closed.iw + 0.5 || b > closed.ih + 0.5) bad(`${tag}: кнопка меню выходит за экран (${closed.btn.map(Math.round)})`);
      if (r - l < 44 || b - t < 44) bad(`${tag}: кнопка меню меньше 44×44 (${Math.round(r - l)}×${Math.round(b - t)})`);
    }
    await page.click('#menuBtn');
    for (let k = 0; k < 12; k++) { await page.evaluate(() => { window.__e2.advance(100); window.__e2.redraw(); }); await sleep(80); }
    await sleep(900);
    const open = await page.evaluate(() => {
      const p = document.getElementById('panel'), r = p ? p.getBoundingClientRect() : null;
      return { r: r ? [r.left, r.top, r.right, r.bottom] : null, sw: document.documentElement.scrollWidth, iw: innerWidth, ih: innerHeight,
        exp: (document.getElementById('menuBtn') || {}).getAttribute && document.getElementById('menuBtn').getAttribute('aria-expanded') };
    });
    await page.screenshot({ path: path.join(out, `${w}-${lang}-open.png`) });
    if (open.exp !== 'true') bad(`${tag}: меню не открылось по касанию`);
    if (open.r) {
      const [l, t, r, b] = open.r;
      if (l < -0.5 || t < -0.5 || r > open.iw + 0.5 || b > open.ih + 0.5) bad(`${tag}: открытая панель выходит за экран (${open.r.map(Math.round)})`);
    } else bad(`${tag}: нет панели меню`);
    if (open.sw > open.iw + 1) bad(`${tag}: с открытым меню страница шире экрана`);
    res.sizes.push({ w, h, closed, open });
    await page.click('#menuBtn').catch(() => {});
    for (let k = 0; k < 8; k++) { await page.evaluate(() => { window.__e2.advance(100); window.__e2.redraw(); }); await sleep(60); }
    await sleep(600);
  }
  errs.forEach((e) => bad('ошибка JS: ' + e));
  // лист: закрыто / открыто на каждом размере
  const img = (f) => 'data:image/png;base64,' + fs.readFileSync(path.join(out, f)).toString('base64');
  let html = '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#efe6d3;font:15px Georgia,serif}.g{display:flex;gap:14px;padding:14px;align-items:flex-start}' +
    '.c{display:flex;flex-direction:column;gap:6px;align-items:center}img{width:230px;border-radius:14px;box-shadow:0 3px 10px rgba(0,0,0,.2)}</style><div class="g">';
  for (const [w, h] of SIZES) html += `<div class="c"><b>${w}×${h} · ${lang}</b><img src="${img(`${w}-${lang}-closed.png`)}"><img src="${img(`${w}-${lang}-open.png`)}"></div>`;
  html += '</div>';
  const pg = await browser.newPage();
  await pg.setViewport({ width: 4 * 244 + 28, height: 900 });
  await pg.setContent(html, { waitUntil: 'load' });
  await pg.screenshot({ path: path.join(out, `sizes-${lang}.jpg`), type: 'jpeg', quality: 82, fullPage: true });
} catch (e) {
  bad('сбой: ' + String(e && e.stack || e).slice(0, 400));
}
fs.writeFileSync(path.join(out, `sizes-${lang}.json`), JSON.stringify(res, null, 1));
console.log('SIZES ' + lang + (res.problems.length ? ': ПРОБЛЕМЫ\n  - ' + res.problems.join('\n  - ') : ': проблем нет'));
await browser.close(); srv.close();
process.exit(res.problems.length ? 1 : 0);
