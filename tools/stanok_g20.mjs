#!/usr/bin/env node
// stanok_g20 — гейт G20 «Оригинал» страницы e2 (e2.0.29, fx/original.js): архивное фото кадра на своём месте, шторка рисунок ↔ фото.
// Телефон 390×844 и ПК 1440×900, по виртуальным часам (?vt=1) и без «дыхания» (?still=1). На каждом кадре с фото (effects.original.photo):
//   место  — e2.0.31: фото ПО ЦЕНТРУ рамки (±PLACE_PX), вписано целиком (не вылезает), занимает ≥ FILL_MIN (80 %) рамки по ширине ИЛИ высоте, без искажения
//            пропорций, под табличкой не лежит; шторка после открытия на OPEN_CUT (60 %); красные случаи ?break=orig-shift (не по центру), ?break=orig-small (мелкое);
//   данные — у КАЖДОГО кадра есть фото и точка центра (кадр без «Оригинала» — красный);
//   подпись — автор/архив мелко на самом фото: текст из настроек, целиком в экране, на стороне фото (правее шторки), не под табличкой;
//   загрузка — e2.0.30: экран загрузки (?wl=1) виден сразу после открытия страницы и уходит сам после первого кадра (≤ WL_GONE_MS);
//   шторка — после открытия линия у середины; справа от линии на месте фото экран ОТЛИЧАЕТСЯ от чистого рисунка (≥ SIDE_MIN), слева — совпадает (≤ LEFT_MAX);
//            протяжка влево — линия идёт за пальцем (мышью); закрытие биркой меню — фото уходит, бирка снова «Меню»;
//   табличка — целиком в экране, год и автор/архив из настроек, ссылка «источник» = url и открывается в новой вкладке (target=_blank, rel=noopener); стрелки кадров спрятаны; страница не шире экрана;
//   меню — пункт «Оригинал» есть; на кадре без фото — неактивен.
// Снимки (для отчёта и глаз Нарека): OUT/g20_<W>x<H>_<кадр>.png — сцена (пиксели WebGL) + интерфейс; OUT/g20_<W>x<H>_menu.png — меню с пунктом.
//   node tools/stanok_g20.mjs --site DIR --page PAGE --out DIR [--query break=…] [--engine webkit] --chrome PATH
// Итог: OUT/g20.json. Код 0 — проблем нет, 1 — есть.
import { launchBrowser, engineOf } from './stanok_gwk.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const PLACE_PX = 3, SIDE_MIN = 18, LEFT_MAX = 4, FILL_MIN = 0.8, OPEN_CUT = 0.6, WL_GONE_MS = 9000;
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
const browser = await launchBrowser(opt, 'G20' + (engineOf(opt) === 'webkit' ? ' WebKit' : ''));
fs.mkdirSync(out, { recursive: true });
const result = { engine: engineOf(opt), page: page_, query: opt.query || '', limits: { PLACE_PX, SIDE_MIN, LEFT_MAX, FILL_MIN, OPEN_CUT, WL_GONE_MS }, m: {}, problems: [] };
const bad = (t) => result.problems.push(t);

async function open(W, H, extra) {
  const mob = W < 800;
  const page = await browser.newPage({ width: W, height: H, isMobile: mob });
  page.on('pageerror', (e) => bad(`${W}×${H}: ошибка JS: ` + String(e.message).slice(0, 200)));
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: mob, hasTouch: mob });
  const q = ['vt=1', 'still=1', 'lang=ru', opt.query || '', extra || ''].filter(Boolean).join('&');
  await page.goto(`${origin}/${page_}/?${q}`, { waitUntil: extra ? 'domcontentloaded' : 'load', timeout: 60000 });
  if (extra) return page;
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась (' + W + '×' + H + ')');
    await sleep(250);
  }
  return page;
}
const adv = (page, ms) => page.evaluate((m) => window.__e2.advance(m), ms);
// снимок «как на экране»: WebGL в headless снимается чёрным — пиксели сцены (__e2.pixels в том же evaluate, что redraw) кладутся холстом под интерфейс
async function shot(page, file) {
  await page.evaluate(() => {
    const p = (window.__e2.redraw(), window.__e2.pixels()), gl = document.getElementById('gl');
    let c = document.getElementById('g20shot');
    if (!c) { c = document.createElement('canvas'); c.id = 'g20shot'; c.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block'; gl.after(c); }
    c.width = p.w; c.height = p.h;
    const x = c.getContext('2d'), im = x.createImageData(p.w, p.h), row = p.w * 4;
    for (let y = 0; y < p.h; y++) im.data.set(p.data.subarray((p.h - 1 - y) * row, (p.h - y) * row), y * row);
    x.putImageData(im, 0, 0); gl.style.visibility = 'hidden';
  });
  await sleep(120);
  const buf = await page.screenshot(file ? { path: file } : {});
  await page.evaluate(() => { const c = document.getElementById('g20shot'); if (c) c.remove(); document.getElementById('gl').style.visibility = ''; });
  return PNG.sync.read(Buffer.isBuffer(buf) ? buf : Buffer.from(buf));
}
function regionDiff(a, b, x0, y0, x1, y1) {   // средняя разница каналов в прямоугольнике (CSS px = пиксели снимка при масштабе 1)
  x0 = Math.max(0, Math.round(x0)); y0 = Math.max(0, Math.round(y0)); x1 = Math.min(a.width, Math.round(x1)); y1 = Math.min(a.height, Math.round(y1));
  let s = 0, n = 0;
  for (let y = y0; y < y1; y += 2) for (let x = x0; x < x1; x += 2) { const i = (y * a.width + x) * 4; s += Math.abs(a.data[i] - b.data[i]) + Math.abs(a.data[i + 1] - b.data[i + 1]) + Math.abs(a.data[i + 2] - b.data[i + 2]); n += 3; }
  return n ? s / n : 0;
}

// загрузка (e2.0.30): приветствие с пером — сразу; уходит само после первого кадра; плашка кадра — после него
{
  const page = await open(390, 844, 'wl=1');
  const w0 = await page.evaluate(() => { const e = document.querySelector('.wl'); return e ? { hidden: e.hidden, out: e.classList.contains('out'), text: e.textContent.trim(), z: getComputedStyle(e).zIndex } : null; });
  result.m.loader = { start: w0 };
  if (!w0 || w0.hidden || w0.out) bad('загрузка: экрана загрузки нет сразу после открытия страницы');
  else if (!w0.text) bad('загрузка: на экране загрузки нет приветствия');
  await sleep(700); await page.screenshot({ path: path.join(out, 'g20_390x844_loader.png') });
  const t0 = Date.now(); let gone = false;
  while (Date.now() - t0 < WL_GONE_MS) { gone = await page.evaluate(() => { const e = document.querySelector('.wl'); return !e || e.hidden; }); if (gone) break; await sleep(200); }
  result.m.loader.goneMs = Date.now() - t0;
  if (!gone) bad(`загрузка: экран загрузки не ушёл за ${WL_GONE_MS / 1000} с`);
  await page.close();
}

for (const [W, H] of [[390, 844], [1440, 900]]) {
  const tag = `${W}×${H}`, page = await open(W, H);
  const frames = await page.evaluate(() => window.E2_BUILDING.frames.map((f, i) => ({ i, name: f.name, photo: (f.effects.original || {}).photo || null })));
  const withPhoto = frames.filter((f) => f.photo);
  if (!withPhoto.length) { bad(`${tag}: ни у одного кадра нет фото (effects.original.photo) — нечего проверять`); await page.close(); continue; }
  // меню: пункт «Оригинал» есть; на кадре без фото — неактивен
  const noPhoto = frames.find((f) => !f.photo);
  await page.evaluate(() => window.__e2.panel(true, true)); await adv(page, 800);
  const menu = await page.evaluate(() => { const b = document.querySelector('[data-orig]'); const s = document.getElementById('pnOrig'); return { has: !!b && !s.hidden, text: b ? b.textContent.trim() : '', disabled: b ? b.disabled : null }; });
  if (!menu.has) bad(`${tag}: в меню нет пункта «Оригинал»`);
  await page.evaluate(() => { const b = document.querySelector('[data-orig]'); if (b) b.scrollIntoView({ block: 'center' }); });
  await shot(page, path.join(out, `g20_${W}x${H}_menu.png`));
  await page.evaluate(() => window.__e2.panel(false, true)); await adv(page, 400);
  for (const f of frames.filter((q) => !q.photo || !q.photo.center)) bad(`${tag}: кадр ${f.name} без «Оригинала» (${f.photo ? 'нет точки центра' : 'нет фото'})`);
  if (noPhoto) {
    await page.evaluate((i) => window.__e2.go(i), noPhoto.i); await adv(page, 2500);
    const d = await page.evaluate(() => document.querySelector('[data-orig]').disabled);
    if (!d) bad(`${tag}: на кадре ${noPhoto.name} фото нет, а пункт «Оригинал» активен`);
    if (await page.evaluate(() => window.__e2.orig('open'))) bad(`${tag}: на кадре ${noPhoto.name} без фото «Оригинал» открылся`);
  }
  result.m[tag] = {};
  for (const f of withPhoto) {
    const m = (result.m[tag][f.name] = {});
    await page.evaluate((i) => window.__e2.go(i), f.i); await adv(page, 2500);
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f.i) { bad(`${tag} ${f.name}: кадр не открылся`); continue; }
    await adv(page, 300);
    const clean = await shot(page, null);
    if (!(await page.evaluate(() => window.__e2.orig('open')))) { bad(`${tag} ${f.name}: «Оригинал» не открылся`); continue; }
    let st = null;
    for (let k = 0; k < 80; k++) { await adv(page, 100); st = await page.evaluate(() => window.__e2.orig()); if (st.ready && k >= 18) break; await sleep(50); }
    await sleep(1600);                                   // проявление фото — CSS-переход по настоящим часам
    await adv(page, 100); st = await page.evaluate(() => window.__e2.orig());
    if (!st.ready) { bad(`${tag} ${f.name}: фото не загрузилось`); continue; }
    // место (e2.0.31, уточнение Нарека 26.11): фото ПО ЦЕНТРУ экрана и вписано целиком — по ширине или высоте не меньше FILL_MIN рамки; шторка на 60 %
    const sr0 = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().toJSON());
    const iw = st.img.right - st.img.left, ih = st.img.bottom - st.img.top, midX = sr0.left + sr0.width / 2;
    const dx = Math.abs((st.img.left + st.img.right) / 2 - midX), fillW = iw / sr0.width, fillH = ih / sr0.height, fill = Math.max(fillW, fillH);
    m.centerPx = +dx.toFixed(2); m.cut = st.cut; m.fillW = +fillW.toFixed(3); m.fillH = +fillH.toFixed(3);
    if (dx > PLACE_PX) bad(`${tag} ${f.name}: фото не по центру экрана — ${dx.toFixed(1)} px от середины (порог ${PLACE_PX})`);
    if (st.img.left < sr0.left - 1 || st.img.right > sr0.right + 1 || st.img.top < sr0.top - 1 || st.img.bottom > sr0.bottom + 1) bad(`${tag} ${f.name}: фото не вписано в экран (вылезает за рамку)`);
    if (fill < FILL_MIN) bad(`${tag} ${f.name}: фото мелкое — ${(fillW * 100).toFixed(0)} % рамки по ширине, ${(fillH * 100).toFixed(0)} % по высоте (нужно ≥ ${FILL_MIN * 100} % хотя бы по одной)`);
    if (st.img.top < st.plate.bottom - 2) bad(`${tag} ${f.name}: фото залезло под табличку`);
    if (Math.abs(st.cut - OPEN_CUT) > 0.03) bad(`${tag} ${f.name}: после открытия линия не на ${OPEN_CUT * 100} % (cut ${st.cut})`);
    if (f.photo.size && Math.abs(iw / ih - f.photo.size[0] / f.photo.size[1]) > 0.01 * (f.photo.size[0] / f.photo.size[1])) bad(`${tag} ${f.name}: фото растянуто (пропорции не как у файла)`);
    const scr = await shot(page, path.join(out, `g20_${W}x${H}_${f.name}.png`));
    const sr = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().toJSON());
    const cx = sr.left + st.cut * sr.width;
    const top = Math.max(st.img.top, st.plate.bottom + 4), bot = Math.min(st.img.bottom, H - 90);
    const right = regionDiff(scr, clean, Math.max(cx + 30, st.img.left + 4), top, Math.min(st.img.right - 4, sr.right - 4), bot);
    const left = regionDiff(scr, clean, sr.left + 4, top, cx - 60, bot);
    m.diffPhotoSide = +right.toFixed(2); m.diffDrawingSide = +left.toFixed(2);
    if (right < SIDE_MIN) bad(`${tag} ${f.name}: справа от линии фото не видно (разница с рисунком ${right.toFixed(1)} < ${SIDE_MIN})`);
    if (cx - 60 > sr.left + 30 && left > LEFT_MAX) bad(`${tag} ${f.name}: слева от линии рисунок испорчен (разница ${left.toFixed(1)} > ${LEFT_MAX})`);
    // табличка
    if (st.plate.left < 0 || st.plate.right > W || st.plate.top < 0 || st.plate.bottom > H) bad(`${tag} ${f.name}: табличка вылезла из экрана`);
    if (!st.text.includes(f.photo.year)) bad(`${tag} ${f.name}: на табличке нет года («${st.text}»)`);
    const cb = st.creditBox;
    m.credit = st.credit;
    if (!st.credit.includes(f.photo.credit.ru)) bad(`${tag} ${f.name}: на фото нет подписи автора/архива («${st.credit}»)`);
    else if (!cb || cb.width < 4 || cb.left < 0 || cb.right > W || cb.top < 0 || cb.bottom > H) bad(`${tag} ${f.name}: подпись автора вне экрана`);
    else if (cb.left < cx) bad(`${tag} ${f.name}: подпись автора не на стороне фото (левее шторки)`);
    else if (cb.top < st.plate.bottom) bad(`${tag} ${f.name}: подпись автора залезла под табличку`);
    const ui = await page.evaluate(() => ({ href: (document.querySelector('#orig .og-plate a:not([hidden])') || {}).href || '', target: (document.querySelector('#orig .og-plate a:not([hidden])') || {}).target || '', rel: (document.querySelector('#orig .og-plate a:not([hidden])') || {}).rel || '', arrows: [...document.querySelectorAll('.edge')].some((e) => getComputedStyle(e).display !== 'none') ? 1 : 0,
      word: document.querySelector('#menuBtn .pb-txt').textContent, sw: document.scrollingElement.scrollWidth, iw: window.innerWidth }));
    if (f.photo.url && ui.href !== f.photo.url) bad(`${tag} ${f.name}: ссылка «источник» ведёт не туда (${ui.href})`);
    if (f.photo.url && ui.target !== '_blank') bad(`${tag} ${f.name}: ссылка «источник» не открывается в новой вкладке (target=«${ui.target}»)`);
    if (f.photo.url && !/noopener/.test(ui.rel)) bad(`${tag} ${f.name}: у ссылки «источник» нет rel=noopener (rel=«${ui.rel}»)`);
    if (+ui.arrows > 0.05) bad(`${tag} ${f.name}: световые края кадров видны поверх оригинала`);
    if (ui.word !== 'Закрыть') bad(`${tag} ${f.name}: бирка меню «${ui.word}», а должна быть «Закрыть»`);
    if (ui.sw > ui.iw) bad(`${tag} ${f.name}: страница шире экрана (${ui.sw} > ${ui.iw})`);
    // протяжка влево — линия за пальцем
    const mouse = (page.raw || page).mouse, y = sr.top + sr.height * 0.4;
    await mouse.move(cx, y); await mouse.down(); await mouse.move(sr.left + sr.width * 0.15, y, { steps: 6 }); await mouse.up();
    await adv(page, 800);
    const c2 = (await page.evaluate(() => window.__e2.orig())).cut; m.cutAfterDrag = c2;
    if (c2 > 0.25) bad(`${tag} ${f.name}: протяжка влево не сдвинула линию (cut ${c2})`);
    // закрыть биркой меню
    await page.evaluate(() => document.getElementById('menuBtn').click());
    await adv(page, 1500);
    const cl = await page.evaluate(() => ({ on: window.__e2.orig().on, body: document.body.classList.contains('orig-on'), word: document.querySelector('#menuBtn .pb-txt').textContent }));
    if (cl.on || cl.body) bad(`${tag} ${f.name}: бирка меню не закрыла оригинал`);
    else if (cl.word !== 'Меню') bad(`${tag} ${f.name}: после закрытия бирка «${cl.word}», а не «Меню»`);
  }
  await page.close();
}
await browser.close(); srv.close();
fs.writeFileSync(path.join(out, 'g20.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? 'G20 КРАСНЫЙ:\n - ' + result.problems.join('\n - ') : 'G20 зелёный');
process.exit(result.problems.length ? 1 : 0);
