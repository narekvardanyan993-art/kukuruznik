#!/usr/bin/env node
// stanok_g20 — гейт G20 «Оригинал» страницы e2 (e2.0.29, fx/original.js): архивное фото кадра на своём месте, шторка рисунок ↔ фото.
// Телефон 390×844 и ПК 1440×900, по виртуальным часам (?vt=1) и без «дыхания» (?still=1). На каждом кадре с фото (effects.original.photo):
//   место  — e2.0.90 (Нарек 09.12 20:25, сравнение прямо на сцене): фото ЗАКРЫВАЕТ всю сцену (нет пустого края, «cover»), без искажения пропорций,
//            его точка центра (effects.original.photo.center) — над серединой рисунка на экране, а где так остался бы пустой край — минимальный сдвиг
//            (место сверяется с расчётом гейта ±PLACE_PX); линия после открытия на OPEN_CUT (60 %);
//            красные случаи ?break=orig-shift (не по центру), ?break=orig-small (мелкое);
//   данные — у КАЖДОГО кадра есть фото и точка центра (кадр без «Оригинала» — красный);
//   источник — e2.0.91 (Нарек 09.12 21:04): на сцене и в окне фото НЕТ ни ссылки на чужой сайт, ни строки автора/архива, ни адреса url (они — на странице истории здания);
//   загрузка — e2.0.30: экран загрузки (?wl=1) виден сразу после открытия страницы и уходит сам после первого кадра (≤ WL_GONE_MS);
//   линия  — e2.0.90: слева от линии на месте фото экран ОТЛИЧАЕТСЯ от чистого рисунка (≥ SIDE_MIN), справа — совпадает с ним (≤ LEFT_MAX: сцена на паузе);
//            линия тонкая (≤ 4 px) и на месте, ручка ≥ KNOB_MIN (44 px); протяжка за ручку влево и обратно вправо — линия за пальцем туда-сюда;
//            взмах вбок вне ручки — тоже линия, кадр не меняется; сцена на паузе (E2.Stage.hold) и снята после выхода;
//            выход: бирка меню (бирка снова «Меню»), короткое касание вне ручки, смах вниз;
//   табличка — целиком в экране, год из настроек; стрелки кадров спрятаны; страница не шире экрана;
//   меню — значок «Фото» есть; на кадре без фото — погашен (aria-disabled) и режим не включает.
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
const PLACE_PX = 3, SIDE_MIN = 18, LEFT_MAX = 4, OPEN_CUT = 0.6, WL_GONE_MS = 9000, KNOB_MIN = 44;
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
const result = { engine: engineOf(opt), page: page_, query: opt.query || '', limits: { PLACE_PX, SIDE_MIN, LEFT_MAX, OPEN_CUT, WL_GONE_MS, KNOB_MIN }, m: {}, problems: [] };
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
  const menu = await page.evaluate(() => { const b = document.querySelector('[data-orig]'); const s = document.getElementById('pnOrig'); return { has: !!b && !s.hidden, tip: b ? b.getAttribute('aria-label') || '' : '', disabled: b ? b.getAttribute('aria-disabled') === 'true' : null }; });
  if (!menu.has) bad(`${tag}: в меню нет значка «Фото»`);
  await page.evaluate(() => { const b = document.querySelector('[data-orig]'); if (b) b.scrollIntoView({ block: 'center' }); });
  await shot(page, path.join(out, `g20_${W}x${H}_menu.png`));
  await page.evaluate(() => window.__e2.panel(false, true)); await adv(page, 400);
  for (const f of frames.filter((q) => !q.photo || !q.photo.center)) bad(`${tag}: кадр ${f.name} без «Оригинала» (${f.photo ? 'нет точки центра' : 'нет фото'})`);
  if (noPhoto) {
    await page.evaluate((i) => window.__e2.go(i), noPhoto.i); await adv(page, 2500);
    await page.evaluate(() => window.__e2.panel(true, true)); await adv(page, 800);
    const d = await page.evaluate(() => document.querySelector('[data-orig]').getAttribute('aria-disabled') === 'true');
    if (!d) bad(`${tag}: на кадре ${noPhoto.name} фото нет, а значок «Фото» не погашен`);
    await page.evaluate(() => document.querySelector('[data-orig]').click()); await adv(page, 800);
    if (await page.evaluate(() => window.__e2.orig().on)) bad(`${tag}: на кадре ${noPhoto.name} без фото значок «Фото» включил режим`);
    await page.evaluate(() => window.__e2.panel(false, true)); await adv(page, 400);
    if (await page.evaluate(() => window.__e2.orig('open'))) bad(`${tag}: на кадре ${noPhoto.name} без фото «Фото» открылось`);
  }
  result.m[tag] = {};
  for (const f of withPhoto) {
    const m = (result.m[tag][f.name] = {});
    await page.evaluate((i) => window.__e2.go(i), f.i); await adv(page, 2500);
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f.i) { bad(`${tag} ${f.name}: кадр не открылся`); continue; }
    await adv(page, 300);
    const clean = await shot(page, null);
    if (!(await page.evaluate(() => window.__e2.orig('open')))) { bad(`${tag} ${f.name}: «Фото» не открылось`); continue; }
    let st = null;
    for (let k = 0; k < 80; k++) { await adv(page, 100); st = await page.evaluate(() => window.__e2.orig()); if (st.ready && k >= 18) break; await sleep(50); }
    await sleep(1600);                                   // проявление фото — CSS-переход по настоящим часам
    await adv(page, 100); st = await page.evaluate(() => window.__e2.orig());
    if (!st.ready) { bad(`${tag} ${f.name}: фото не загрузилось`); continue; }
    if (!st.on || !st.img) { bad(`${tag} ${f.name}: режим «Фото» закрылся сам после открытия (${JSON.stringify({ on: st.on, frame: st.frame, cut: st.cut })})`); continue; }
    // место (e2.0.90): фото закрывает сцену («cover», без искажения), точка центра — над серединой рисунка; пустой край не допускается — тогда минимальный сдвиг
    const sr0 = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().toJSON());
    const iw = st.img.right - st.img.left, ih = st.img.bottom - st.img.top, ps = f.photo.size || [iw, ih];
    const kk = Math.max(sr0.width / ps[0], sr0.height / ps[1]), ew = ps[0] * kk, eh = ps[1] * kk, c = f.photo.center || [0.5, 0.5];
    const clampv = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
    const ex0 = clampv(st.drawMid[0] - sr0.left - c[0] * ew, Math.min(0, sr0.width - ew), Math.max(0, sr0.width - ew));
    const ey0 = clampv(st.drawMid[1] - sr0.top - c[1] * eh, Math.min(0, sr0.height - eh), Math.max(0, sr0.height - eh));
    const dx = Math.max(Math.abs(st.img.left - sr0.left - ex0), Math.abs(st.img.top - sr0.top - ey0));
    const dc = Math.hypot(st.centerPx[0] - st.drawMid[0], st.centerPx[1] - st.drawMid[1]), fillW = iw / sr0.width, fillH = ih / sr0.height;
    m.placePx = +dx.toFixed(2); m.centerToMidPx = +dc.toFixed(1); m.cut = st.cut; m.fillW = +fillW.toFixed(3); m.fillH = +fillH.toFixed(3); m.held = st.held;
    if (fillW < 0.999 || fillH < 0.999) bad(`${tag} ${f.name}: фото мелкое — не закрывает сцену (${(fillW * 100).toFixed(0)} % по ширине, ${(fillH * 100).toFixed(0)} % по высоте, нужно 100 %)`);
    else if (dx > PLACE_PX) bad(`${tag} ${f.name}: фото не по центру рисунка — ${dx.toFixed(1)} px от расчётного места (точка центра над серединой рисунка, порог ${PLACE_PX})`);
    if (st.img.left > sr0.left + 1 || st.img.right < sr0.right - 1 || st.img.top > sr0.top + 1 || st.img.bottom < sr0.bottom - 1) bad(`${tag} ${f.name}: у фото пустой край (не закрывает сцену)`);
    if (Math.abs(st.cut - OPEN_CUT) > 0.03) bad(`${tag} ${f.name}: после открытия линия не на ${OPEN_CUT * 100} % (cut ${st.cut})`);
    if (f.photo.size && Math.abs(iw / ih - f.photo.size[0] / f.photo.size[1]) > 0.01 * (f.photo.size[0] / f.photo.size[1])) bad(`${tag} ${f.name}: фото растянуто (пропорции не как у файла)`);
    if (!st.held) bad(`${tag} ${f.name}: сцена не на паузе под фото (E2.Stage.hold)`);
    if (!st.knob || st.knob.width < KNOB_MIN - 0.5 || st.knob.height < KNOB_MIN - 0.5) bad(`${tag} ${f.name}: ручка меньше ${KNOB_MIN} px (${st.knob ? st.knob.width.toFixed(0) : '—'})`);
    if (!st.line || st.line.width > 4 || Math.abs((st.line.left + st.line.right) / 2 - (sr0.left + st.cut * sr0.width)) > 2) bad(`${tag} ${f.name}: линия не тонкая или не на месте (${JSON.stringify(st.line)})`);
    const scr = await shot(page, path.join(out, `g20_${W}x${H}_${f.name}.png`));
    const sr = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().toJSON());
    const cx = sr.left + st.cut * sr.width;
    const top = Math.max(st.img.top, st.plate.bottom + 4), bot = Math.min(st.img.bottom, H - 90);
    const left = regionDiff(scr, clean, sr.left + 4, top, cx - 30, bot);                 // фото
    const right = regionDiff(scr, clean, cx + 60, top, sr.right - 4, bot);               // рисунок (ручка и бирки — у линии, не в счёт)
    m.diffPhotoSide = +left.toFixed(2); m.diffDrawingSide = +right.toFixed(2);
    if (left < SIDE_MIN) bad(`${tag} ${f.name}: слева от линии фото не видно (разница с рисунком ${left.toFixed(1)} < ${SIDE_MIN})`);
    if (cx + 60 < sr.right - 30 && right > LEFT_MAX) bad(`${tag} ${f.name}: справа от линии рисунок испорчен (разница ${right.toFixed(1)} > ${LEFT_MAX})`);
    // табличка
    if (st.plate.left < 0 || st.plate.right > W || st.plate.top < 0 || st.plate.bottom > H) bad(`${tag} ${f.name}: табличка вылезла из экрана`);
    if (!st.text.includes(f.photo.year)) bad(`${tag} ${f.name}: на табличке нет года («${st.text}»)`);
    // источник (e2.0.91): ни ссылки, ни автора/архива, ни адреса снимка — ни в окне фото, ни на плашке кадра
    const ui = await page.evaluate((cr, url) => { const vis = [...document.querySelectorAll('#orig, #plate, #plateTag')].map((e) => e.textContent).join(' '), host = url ? new URL(url).host : '';
      return { links: document.querySelectorAll('#orig a').length, credit: !!cr && [cr.ru, cr.hy, cr.en].some((c) => c && vis.includes(c)), url: !!host && (vis.includes(host) || !!document.querySelector('a[href*="' + host + '"]')),
        srcWord: /источник ↗|աղբյուրը ↗|source ↗/.test(vis), arrows: [...document.querySelectorAll('.edge')].some((e) => getComputedStyle(e).display !== 'none') ? 1 : 0,
        word: document.querySelector('#menuBtn .pb-txt').textContent, sw: document.scrollingElement.scrollWidth, iw: window.innerWidth }; }, f.photo.credit || null, f.photo.url || '');
    m.source = { links: ui.links, credit: ui.credit, url: ui.url, srcWord: ui.srcWord };
    if (ui.links) bad(`${tag} ${f.name}: в окне фото есть ссылка (${ui.links}) — источник только на странице истории`);
    if (ui.credit) bad(`${tag} ${f.name}: на сцене видна строка автора/архива фото — источник только на странице истории`);
    if (ui.url || ui.srcWord) bad(`${tag} ${f.name}: на сцене виден адрес/«источник» чужого сайта — только на странице истории`);
    if (+ui.arrows > 0.05) bad(`${tag} ${f.name}: световые края кадров видны поверх фото`);
    if (ui.word !== 'Закрыть') bad(`${tag} ${f.name}: бирка меню «${ui.word}», а должна быть «Закрыть»`);
    if (ui.sw > ui.iw) bad(`${tag} ${f.name}: страница шире экрана (${ui.sw} > ${ui.iw})`);
    // протяжка за ручку влево и обратно вправо — линия за пальцем туда-сюда
    const mouse = (page.raw || page).mouse, ky = (st.knob.top + st.knob.bottom) / 2, kx = (st.knob.left + st.knob.right) / 2;
    await mouse.move(kx, ky); await mouse.down(); await mouse.move(sr.left + sr.width * 0.15, ky, { steps: 6 }); await adv(page, 600);
    const c2 = (await page.evaluate(() => window.__e2.orig())).cut; m.cutAfterDrag = c2;
    await mouse.move(sr.left + sr.width * 0.85, ky, { steps: 8 }); await mouse.up(); await adv(page, 800);
    const c3 = (await page.evaluate(() => window.__e2.orig())).cut; m.cutAfterDragBack = c3;
    if (c2 > 0.25) bad(`${tag} ${f.name}: протяжка ручки влево не сдвинула линию (cut ${c2})`);
    if (c3 < 0.75) bad(`${tag} ${f.name}: протяжка ручки обратно вправо не сдвинула линию (cut ${c3})`);
    // взмах вбок вне ручки (как свайп кадров) — двигает линию, кадр прежний, фото не закрывается
    const y2 = sr.top + sr.height * 0.3;
    await mouse.move(sr.left + sr.width * 0.5, y2); await mouse.down(); await mouse.move(sr.left + sr.width * 0.3, y2, { steps: 3 }); await mouse.up(); await adv(page, 800);
    const sw = await page.evaluate(() => ({ cut: window.__e2.orig().cut, on: window.__e2.orig().on, frame: window.__e2.state().frame }));
    m.swipe = sw;
    if (sw.frame !== f.i || !sw.on) bad(`${tag} ${f.name}: взмах вбок в режиме «Фото» сменил кадр или закрыл фото (${JSON.stringify(sw)})`);
    else if (sw.cut > 0.6) bad(`${tag} ${f.name}: взмах вбок вне ручки не сдвинул линию (cut ${sw.cut})`);
    // выход 1: бирка меню
    await page.evaluate(() => document.getElementById('menuBtn').click());
    await adv(page, 1500);
    const cl = await page.evaluate(() => ({ on: window.__e2.orig().on, body: document.body.classList.contains('orig-on'), held: E2.Stage.hold(), word: document.querySelector('#menuBtn .pb-txt').textContent }));
    if (cl.on || cl.body) bad(`${tag} ${f.name}: бирка меню не закрыла фото`);
    else if (cl.word !== 'Меню') bad(`${tag} ${f.name}: после закрытия бирка «${cl.word}», а не «Меню»`);
    if (cl.held) bad(`${tag} ${f.name}: после выхода сцена осталась на паузе`);
    if (f !== withPhoto[0]) continue;
    // выход 2: короткое касание вне ручки; выход 3: смах вниз (на первом кадре с фото)
    const reopen = async () => { await page.evaluate(() => window.__e2.orig('open')); for (let k = 0; k < 30; k++) { await adv(page, 100); if ((await page.evaluate(() => window.__e2.orig())).ready && k > 14) break; await sleep(40); } };
    await reopen();
    await mouse.click(sr.left + sr.width * 0.15, sr.top + sr.height * 0.45); await adv(page, 1500);
    if (await page.evaluate(() => window.__e2.orig().on)) bad(`${tag} ${f.name}: касание вне ручки не закрыло фото`);
    await reopen();
    await mouse.move(sr.left + sr.width * 0.3, sr.top + sr.height * 0.35); await mouse.down();
    await mouse.move(sr.left + sr.width * 0.31, sr.top + sr.height * 0.35 + 160, { steps: 5 }); await mouse.up(); await adv(page, 1500);
    if (await page.evaluate(() => window.__e2.orig().on)) bad(`${tag} ${f.name}: смах вниз не закрыл фото`);
    if (await page.evaluate(() => E2.Stage.hold())) bad(`${tag} ${f.name}: после смаха вниз сцена осталась на паузе`);
  }
  await page.close();
}
await browser.close(); srv.close();
fs.writeFileSync(path.join(out, 'g20.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? 'G20 КРАСНЫЙ:\n - ' + result.problems.join('\n - ') : 'G20 зелёный');
process.exit(result.problems.length ? 1 : 0);
