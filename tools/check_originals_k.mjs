#!/usr/bin/env node
// check_originals_k — «Оригинал» на замороженном engine-k (Кукурузник, Ленин; engine-k/original.js, разрешение Нарека 26.11). То же, что G20 станка для e2:
//   у КАЖДОГО кадра есть фото (пункт меню активен); после открытия шторка на 60 %, фото по центру и вписано (≥ 80 % рамки по ширине или высоте), ссылка в новой вкладке; ранее: ТОЧКА ЦЕНТРА фото ровно под шторкой (≤ PLACE_PX),
//   фото не растянуто, закрывает экран по высоте и правую половину (телефон ≥ COVER_PHONE), табличка с «Оригинал» и ссылкой «источник» в экране,
//   подпись автора — на стороне фото, в экране; протяжка влево двигает линию; «Закрыть» закрывает. Снимок каждого кадра с открытым оригиналом:
//   OUT/k_<страница>_<W>x<H>_<кадр>.png.
// Сайт собирает вызывающий (бета: build_pages.build_beta(SITE, ['kukuruznik', 'tests/lenin']) в копии main):
//   node tools/check_originals_k.mjs --site SITE --pages beta/kukuruznik,beta/tests/lenin --out DIR [--engine webkit] [--chrome PATH]
// Итог: OUT/k.json. Код 0 — проблем нет, 1 — есть.
import { launchBrowser, engineOf } from './stanok_gwk.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), out = path.resolve(opt.out), pages = (opt.pages || 'beta/kukuruznik,beta/tests/lenin').split(',');
const PLACE_PX = 3, FILL_MIN = 0.8, OPEN_CUT = 0.6;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.woff2': 'font/woff2', '.css': 'text/css' };
const srv = http.createServer((q, r) => {
  let f = path.join(site, decodeURIComponent(q.url.split('?')[0]));
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', rg = q.headers.range;
  if (rg) {
    const m = /bytes=(\d*)-(\d*)/.exec(rg), a = m[1] ? +m[1] : 0, b = m[2] ? Math.min(+m[2], st.size - 1) : st.size - 1;
    r.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': b - a + 1 });
    fs.createReadStream(f, { start: a, end: b }).pipe(r); return;
  }
  r.writeHead(200, { 'Content-Type': type, 'Content-Length': st.size, 'Cache-Control': 'no-store' }); fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const browser = await launchBrowser(opt, 'originals-k' + (engineOf(opt) === 'webkit' ? ' WebKit' : ''));
fs.mkdirSync(out, { recursive: true });
const result = { engine: engineOf(opt), m: {}, problems: [] };
const bad = (t) => result.problems.push(t);

for (const pg of pages) {
  for (const [W, H] of [[390, 844], [1440, 900]]) {
    const tag = `${pg} ${W}×${H}`, mob = W < 800, short = pg.replace(/^beta\//, '').replace(/\//g, '-');
    const page = await browser.newPage({ width: W, height: H, isMobile: mob });
    page.on('pageerror', (e) => bad(`${tag}: ошибка JS: ` + String(e.message).slice(0, 200)));
    await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: mob, hasTouch: mob });
    await page.goto(`${origin}/${pg}/?lang=ru`, { waitUntil: 'load', timeout: 90000 });
    await page.evaluate(() => { try { localStorage.setItem('chka-lang', 'ru'); } catch (e) {} });
    for (let i = 0; i < 240; i++) {   // приветствие ушло, первый кадр на месте
      const ok = await page.evaluate(() => { const st = document.getElementById('stage'), wl = document.querySelector('.wl'); return !!window.__viewer && !!window.__orig && st && !st.classList.contains('loading') && (!wl || wl.hidden); }).catch(() => false);
      if (ok) break;
      if (i === 239) { bad(`${tag}: страница не загрузилась (или нет engine-k/original.js)`); }
      await sleep(250);
    }
    const n = await page.evaluate(() => window.CONFIG.FRAMES.length).catch(() => 0);
    result.m[tag] = {};
    for (let i = 0; i < n; i++) {
      if (i > 0) {
        await page.evaluate(() => document.getElementById('nextBtn').click());
        for (let k = 0; k < 120; k++) { const s = await page.evaluate(() => ({ f: window.__viewer.frame(), fd: window.__viewer.fading() })); if (s.f === i && !s.fd) break; await sleep(250); }
        await sleep(900);
      }
      const name = await page.evaluate((j) => window.__orig.name(j), i), m = (result.m[tag][name] = {});
      if (!(await page.evaluate(() => window.__orig.has()))) { bad(`${tag} ${name}: у кадра нет «Оригинала»`); continue; }
      if (await page.evaluate(() => document.getElementById('korigBtn').disabled)) bad(`${tag} ${name}: пункт «Оригинал» в меню неактивен`);
      if (!(await page.evaluate(() => window.__orig.open()))) { bad(`${tag} ${name}: «Оригинал» не открылся`); continue; }
      let st = null;
      for (let k = 0; k < 60; k++) { await sleep(150); st = await page.evaluate(() => window.__orig.state()); if (st.ready && Math.abs(st.cut - OPEN_CUT) < 0.002) break; }
      await sleep(900); st = await page.evaluate(() => window.__orig.state());
      if (!st.ready) { bad(`${tag} ${name}: фото не загрузилось (${st.src})`); continue; }
      const sr = st.stage, iw = st.img.width, ih = st.img.height, mid = sr.left + sr.width / 2;
      const dx = Math.abs((st.img.left + st.img.right) / 2 - mid), fillW = iw / sr.width, fillH = ih / sr.height;
      Object.assign(m, { centerPx: +dx.toFixed(2), cut: st.cut, fillW: +fillW.toFixed(3), fillH: +fillH.toFixed(3), credit: st.credit, plate: st.text });
      if (Math.abs(st.cut - OPEN_CUT) > 0.03) bad(`${tag} ${name}: после открытия линия не на 60 % (cut ${st.cut})`);
      if (dx > PLACE_PX) bad(`${tag} ${name}: фото не по центру экрана — ${dx.toFixed(1)} px`);
      if (st.img.left < sr.left - 1 || st.img.right > sr.right + 1 || st.img.top < sr.top - 1 || st.img.bottom > sr.bottom + 1) bad(`${tag} ${name}: фото не вписано в экран`);
      if (Math.max(fillW, fillH) < FILL_MIN) bad(`${tag} ${name}: фото мелкое — ${(fillW * 100).toFixed(0)} % по ширине, ${(fillH * 100).toFixed(0)} % по высоте (нужно ≥ 80 % хотя бы по одной)`);
      if (st.img.top < st.plate.bottom - 2) bad(`${tag} ${name}: фото залезло под табличку`);
      if (Math.abs(iw / ih - st.size[0] / st.size[1]) > 0.01 * st.size[0] / st.size[1]) bad(`${tag} ${name}: фото растянуто`);
      const lk = await page.evaluate(() => { const a = document.querySelector('#korig .og-plate a:not([hidden])'); return a ? { t: a.target, r: a.rel } : null; });
      if (!lk || lk.t !== '_blank' || !/noopener/.test(lk.r)) bad(`${tag} ${name}: ссылка «источник» не в новой вкладке (target=_blank, rel=noopener)`);
      if (!/Оригинал/.test(st.text) || !/источник/.test(st.text)) bad(`${tag} ${name}: на табличке нет «Оригинал» или «источник» («${st.text}»)`);
      if (st.plate.left < 0 || st.plate.right > W || st.plate.top < 0 || st.plate.bottom > H) bad(`${tag} ${name}: табличка вылезла из экрана`);
      const cb = st.creditBox;
      if (!/^фото: .+/.test(st.credit)) bad(`${tag} ${name}: нет подписи автора на фото`);
      else if (cb.left < mid || cb.right > W || cb.top < 0 || cb.bottom > H) bad(`${tag} ${name}: подпись автора не на стороне фото или вне экрана`);
      await page.screenshot({ path: path.join(out, `k_${short}_${W}x${H}_${name}.png`) });
      // протяжка влево и закрытие
      const mouse = (page.raw || page).mouse, y = sr.top + sr.height * 0.4;
      await mouse.move(mid, y); await mouse.down(); await mouse.move(sr.left + sr.width * 0.15, y, { steps: 6 }); await mouse.up();
      await sleep(900);
      const c2 = (await page.evaluate(() => window.__orig.state())).cut; m.cutAfterDrag = c2;
      if (c2 > 0.25) bad(`${tag} ${name}: протяжка влево не сдвинула линию (cut ${c2})`);
      await page.evaluate(() => document.querySelector('#korig .og-close').click());
      await sleep(1400);
      if ((await page.evaluate(() => window.__orig.state())).on) bad(`${tag} ${name}: «Закрыть» не закрыл оригинал`);
    }
    if (n === 0) bad(`${tag}: нет кадров`);
    await page.close();
  }
}
await browser.close(); srv.close();
fs.writeFileSync(path.join(out, 'k.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? 'Оригинал engine-k КРАСНЫЙ:\n - ' + result.problems.join('\n - ') : 'Оригинал engine-k зелёный');
process.exit(result.problems.length ? 1 : 0);
