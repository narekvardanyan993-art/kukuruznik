#!/usr/bin/env node
// stanok_g18 — гейт G18 «полдень как рисунок» страницы e2 (docs/STANOK.md §6): кнопка «День» не пересвечивает и не мылит рисунок.
//   node tools/stanok_g18.mjs --site DIR --page PAGE --out DIR [--frames 0,1] [--query break=noon-flat] --chrome PATH
// Отзыв Нарека 20.11 (iPhone, e2.0.23): «полдень: всё слишком ярко и размазано, глаз режет; тон — как у других времён суток: чёткий штрих,
// без пересвета и мыла». Закат и ночь — сами рисунки Gemini (или тон поверх них), день — рисунок через дневную обработку шейдера (tod: небо,
// зелень, полдень). Мера — три снимка (телефон 390×844, dsf 2, всё движение стоит: облака, ветер, дыхание, осадки; ролики героев выключены): «День»; «День» с
// ?off=daylook (тот же конвейер, дневная обработка выключена — на экране сам рисунок); «Закат» того же кадра. Ниже линии неба кадра:
//   штрих   — относительный контраст штриха (средний |снимок − он же размытый на 2 px| / средняя яркость) «Дня» / «Заката» ≥ SHARP (1,0):
//             меньше — днём штрих бледнее, чем в другое время суток, «мыло»;
//   ярче    — средняя яркость «Дня» / рисунка ≤ BRIGHT (1,0): полдень не светлее самого рисунка;
//   белое   — точек «выбито в белое» (≥ 250) у «Дня» больше, чем у рисунка, не больше чем на CLIP (0,5 % окна).
// Красный случай (самопроверка stanok.py): ?break=noon-flat — полдень без теней от зенита и туши, ×1,05 (e2.0.48).
// Итог: OUT/g18.json и OUT/g18_<кадр>.png (День | рисунок | Закат). Код 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const BRIGHT = 1.0, CLIP = 0.005, SHARP = 1.0;     // калибровка 20.11: e2.0.23 ярче рисунка ×1,018–1,046 на всех кадрах, штрих/закат 0,98–1,13; e2.0.25 — 0,96–0,99 и 1,07–1,27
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
guard(browser, 'G18');
const page = await browser.newPage();
const jsErrors = [];
page.on('pageerror', (e) => jsErrors.push('ошибка JS: ' + String(e.message).slice(0, 200)));
await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });
const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle() { const t0 = Date.now(); for (;;) { const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); }); if (!p || Date.now() - t0 > 30000) return; await sleep(200); } }
function decode(r) { const buf = Buffer.from(r.data, 'base64'), flip = Buffer.alloc(buf.length), row = r.w * 4; for (let y = 0; y < r.h; y++) buf.copy(flip, y * row, (r.h - 1 - y) * row, (r.h - y) * row); return { w: r.w, h: r.h, d: flip }; }
async function grab(daylook) {
  return decode(await page.evaluate(`(() => { window.__e2.off('daylook', ${!daylook}); for (let k = 0; k < 3; k++) window.__e2.redraw();
    const p = window.__e2.pixels(); const r = { w: p.w, h: p.h, data: (${b64})(p.data) }; window.__e2.off('daylook', false); window.__e2.redraw(); return r; })()`));
}
const lum = (d, i) => 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
function blurL(S, y0) {   // яркость, размытая на 2 px (две оси, скользящее среднее), строки от y0
  const w = S.w, h = S.h - y0, a = new Float32Array(w * h), t = new Float32Array(w * h), R = 2;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) a[y * w + x] = lum(S.d, ((y0 + y) * w + x) * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let s = 0, n = 0; for (let k = -R; k <= R; k++) { const xx = x + k; if (xx >= 0 && xx < w) { s += a[y * w + xx]; n++; } } t[y * w + x] = s / n; }
  const o = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let s = 0, n = 0; for (let k = -R; k <= R; k++) { const yy = y + k; if (yy >= 0 && yy < h) { s += t[yy * w + x]; n++; } } o[y * w + x] = s / n; }
  return { a, o };
}
function ink(S, y0) {   // относительный контраст штриха: средний |L − L размытая| / средняя L
  const b = blurL(S, y0); let s = 0, l = 0; for (let j = 0; j < b.a.length; j++) { s += Math.abs(b.a[j] - b.o[j]); l += b.a[j]; } return s / Math.max(l, 1);
}
function measure(A, B, y0) {
  const w = A.w, ba = blurL(A, y0), bb = blurL(B, y0);
  let la = 0, lb = 0, ca = 0, cb = 0, sa = 0, sb = 0, n = 0;
  for (let y = y0; y < A.h; y++) for (let x = 0; x < w; x++) {
    const i = (y * w + x) * 4, j = (y - y0) * w + x, a = ba.a[j], b = bb.a[j];
    la += a; lb += b; if (a >= 250) ca++; if (b >= 250) cb++;
    sa += Math.abs(a - ba.o[j]); sb += Math.abs(b - bb.o[j]); n++;
  }
  return { bright: +(la / Math.max(lb, 1)).toFixed(4), clip: +((ca - cb) / n).toFixed(5), inkDraw: +(sa / Math.max(sb, 1e-6)).toFixed(4), n };
}
const result = { page: page_, query: opt.query || '', limits: { BRIGHT, CLIP, SHARP }, frames: [], problems: [] };
try {
  // 18.12: и без роликов героев (off=actors, как эталон G10/G16/G17): фонтан и пара Погоса f снимались «Днём» и «Закатом» на разных фазах
  // струи — штрих f плавал 0,94…1,01 между прогонами одной сборки. Тушь полудня в окнах героев и так не работает (hk), мерится рисунок.
  // На e2.0.98 без героев f = 0,8953 — то же «мыло», что с героями (report/day-publish-1512/g18-actors-off): гейт видит поломку и так.
  await page.goto(`${origin}/${page_}/?vt=1&ui=0&off=clouds,breath,wind,skymove,drift,actors${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась');
    await sleep(250);
  }
  const cfg = await page.evaluate(() => ({ n: window.E2_BUILDING.frames.length, names: window.E2_BUILDING.frames.map((f) => f.name), end: window.E2_BUILDING.frames.map((f) => (f.effects.tod.sky || {}).end || 0) }));
  const frames = opt.frames ? opt.frames.split(',').map(Number) : [...Array(cfg.n).keys()];
  await page.evaluate(() => { window.__e2.setWx('none'); window.__e2.setTod('day'); }); await adv(4000);
  for (const f of frames) {
    const F = { frame: f, name: cfg.names[f], problems: [] }, bad = (t) => F.problems.push(t);
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
      await page.evaluate((i) => window.__e2.go(i), f);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
    }
    await adv(1500); await settle(); await page.evaluate(() => window.__e2.still(true));
    const A = await grab(true), B = await grab(false);
    await page.evaluate(() => { window.__e2.still(false); window.__e2.setTod('sunset'); }); await adv(4000); await settle(); await page.evaluate(() => window.__e2.still(true));
    const S = await grab(true);
    await page.evaluate(() => { window.__e2.still(false); window.__e2.setTod('day'); }); await adv(4000);
    const yv = await page.evaluate((e) => window.__e2.project(0.5, e, 0.5)[1], cfg.end[f]), sc = A.h / 844, y0 = Math.max(0, Math.min(A.h - 40, Math.round(yv * sc)));
    const m = measure(A, B, y0); m.sharp = +(ink(A, y0) / Math.max(ink(S, y0), 1e-6)).toFixed(4); F.m = m; F.y0 = y0;
    if (m.bright > BRIGHT) bad('«День» ярче рисунка ×' + m.bright + ' (нужно ≤ ' + BRIGHT + ') — пересвет');
    if (m.clip > CLIP) bad('«День» выбивает в белое ещё ' + (100 * m.clip).toFixed(2) + ' % точек (нужно ≤ ' + (100 * CLIP) + ' %)');
    if (m.sharp < SHARP) bad('«День»: штрих бледнее, чем на «Закате», — относительный контраст ×' + m.sharp + ' (нужно ≥ ' + SHARP + ') — «мыло»');
    const png = new PNG({ width: A.w * 3 + 16, height: A.h }); png.data.fill(255);
    [A, B, S].forEach((S, k) => { for (let y = 0; y < S.h; y++) S.d.copy(png.data, (y * png.width + k * (A.w + 8)) * 4, y * S.w * 4, (y + 1) * S.w * 4); });
    fs.writeFileSync(path.join(out, 'g18_' + cfg.names[f] + '.png'), PNG.sync.write(png));
    result.frames.push(F);
    F.problems.forEach((p) => result.problems.push('кадр ' + (f + 1) + ' (' + cfg.names[f] + '): ' + p));
  }
} catch (e) {
  result.problems.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
jsErrors.forEach((e) => result.problems.push(e));
fs.writeFileSync(path.join(out, 'g18.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G18: проблем нет');
console.log('ИТОГ: кадров ' + result.frames.length + ', проблем ' + result.problems.length);
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
