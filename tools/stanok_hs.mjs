#!/usr/bin/env node
// stanok_hs — точки-инфо «Луч» (e2.0.49, решение Нарека 05.12): снимки открытой точки на каждом кадре и ролик открытия/закрытия.
//   node tools/stanok_hs.mjs --site DIR --page PAGE --out DIR --chrome PATH --mode shots [--frames 0,1] [--tods day,raw,sunset,night] [--save day,night] [--probe 1] [--lang ru]
//   node tools/stanok_hs.mjs … --mode video [--frame 0] [--key church] [--fps 60]
// Телефон 390×844, dsf 2. Состояния: day — кнопка «День» (полдень V4), raw — «День» без дневной обработки (?off=daylook: сам рисунок), sunset, night.
// --probe 1 — у кадров без точек в building.e2.json ставит пробные точки (3 места × тексты facts) только в этой странице: проверить читаемость там,
//   где настоящих точек ещё нет (E2.Spots.provide; в файлы здания ничего не пишется).
// shots: для каждой точки каждого кадра в каждом состоянии — открыть, дождаться конца проявления, проверить (код 1 при любой проблеме):
//   · ЧИТАЕМОСТЬ: фон под текстом (кадр со скрытыми буквами, но с подкладом и затемнением) — 95-й процентиль яркости; контраст со светом букв ≥ 4,5
//     (запас: тень букв не считается); · размер: текст ≥ 16 px, заголовок ≥ 18 px; · окно в экране и вне выреза / ряда ‹ меню ›;
//     · окно не задевает героя; · точка ≥ 44 px; · ошибки JS. Пишет OUT/shots.json и снимки OUT/<кадр>_<состояние>_<ключ>.png (--save — какие состояния
//     сохранять для первой точки кадра; провалившиеся сохраняются всегда).
// video: ролик 6 с по виртуальным часам (?vt=1; CSS-переходы ставятся на паузу и на время ролика → ровный, сколько бы ни шёл снимок):
//   0–2,2 с точки проявляются · 2,4 с палец на точке · 2,55 с текст открывается · 4,6 с закрыть · до 6 с. Пишет OUT/video/f0000.png… и OUT/video.json.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), MODE = opt.mode || 'shots';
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
guard(browser, 'HS ' + MODE);
const res = { mode: MODE, problems: [] };
const bad = (s) => res.problems.push(s);
fs.mkdirSync(out, { recursive: true });

async function load(vt, extra) {
  const page = await browser.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200))); page.__errs = errs;
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await page.goto(`${origin}/${page_}/?perf=0&lang=${opt.lang || 'ru'}&f=${opt.frame || 0}${vt ? '&vt=1' : ''}${extra || ''}`, { waitUntil: 'load', timeout: 90000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась (' + s + ')');
    await sleep(250);
  }
  await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; });
  return page;
}
const rect = (page, sel) => page.evaluate((s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map((v) => +v.toFixed(1)); }, sel);
const inter = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
const adv = (page, ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle(page) { const t0 = Date.now(); for (;;) { const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); }); if (!p || Date.now() - t0 > 30000) return; await sleep(200); } }

// 95-й процентиль яркости (sRGB → линейная) картинки base64-png внутри страницы
const LUM = `(async (b64) => {
  const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode();
  const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d'); g.drawImage(im, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data, lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const L = []; for (let i = 0; i < d.length; i += 4 * 3) L.push(0.2126 * lin(d[i]) + 0.7152 * lin(d[i + 1]) + 0.0722 * lin(d[i + 2]));
  L.sort((a, b) => a - b); return { p50: L[Math.floor(L.length * 0.5)], p95: L[Math.floor(L.length * 0.95)], max: L[L.length - 1] };
})`;
const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
const L_TEXT = 0.2126 * lin(0xfb) + 0.7152 * lin(0xf5) + 0.0722 * lin(0xe8);   // цвет букв #fbf5e8

try {
  if (MODE === 'shots') {
    const page = await load(true, '&off=clouds,breath,wind,skymove,drift' + (opt.query ? '&' + opt.query : ''));
    await page.evaluate(() => { window.__e2.setWx('none'); window.__e2.setTod('day'); }); await adv(page, 4000);
    const names = await page.evaluate(() => window.E2_BUILDING.frames.map((f) => f.name));
    const frames = opt.frames ? opt.frames.split(',').map(Number) : [...Array(names.length).keys()];
    const tods = (opt.tods || 'day,raw,sunset,night').split(','), saveTods = (opt.save || 'day,night').split(',');
    if (opt.probe === '1') {   // пробные точки только в странице; кадры с настоящими точками их не получают
      await page.evaluate(() => {
        const real = window.E2_BUILDING.frames.map((f) => (((f.effects || {}).hotspots || {}).list || []).length);
        const keys = Object.keys(window.E2_BUILDING.facts || {}).filter((k) => !/^(demolished|place)$/.test(k)), P = [[0.5, 0.45, 'building'], [0.22, 0.64, 'bg'], [0.78, 0.7, 'bg']];
        E2.Spots.provide((i) => (real[i] ? [] : P.map((p, k) => ({ key: keys[(i + k) % keys.length] || 'place', layer: p[2], u: p[0], v: p[1] }))));
      });
      await page.evaluate(() => { window.__e2.go(window.__e2.state().frame === 0 ? 1 : 0); }); for (let k = 0; k < 60; k++) { await adv(page, 100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
    }
    const rows = [];
    for (const f of frames) {
      if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
        await page.evaluate((i) => window.__e2.go(i), f);
        for (let k = 0; k < 60; k++) { await adv(page, 100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      }
      for (const st of tods) {
        await page.evaluate(() => window.__e2.still(false));
        const isTod = st === 'raw' ? 'day' : st;
        const okTod = await page.evaluate((t) => window.__e2.setTod(t), isTod);
        if (!okTod) { rows.push({ frame: f, name: names[f], tod: st, skipped: 'нет такого времени суток на кадре' }); continue; }
        await adv(page, st === 'night' ? 12000 : 4000); await settle(page);
        await page.evaluate((raw) => { window.__e2.off('daylook', !!raw); window.__e2.still(true); }, st === 'raw'); await settle(page);
        const keys = (await page.evaluate(() => window.__e2.spots().dots.map((d) => d.key)));
        let first = true;
        for (const key of keys) {
          const ok = await page.evaluate((k) => window.__e2.openSpot(k), key);
          if (!ok) { bad(`кадр ${names[f]} ${st}: точку ${key} не открыть`); continue; }
          await sleep(2200);   // проявление текста идёт по часам браузера (до ~1,3 с)
          const s = await page.evaluate(() => window.__e2.spots());
          const o = s.open, row = { frame: f, name: names[f], tod: st, key, box: o && o.box, side: o && o.side, cy: o && +((o.box[1] + o.box[3]) / 2 / 844).toFixed(2) };
          if (!o) { bad(`кадр ${names[f]} ${st} ${key}: текст не открылся`); rows.push(row); continue; }
          const safe = await rect(page, '#hsSafe'), bar = await rect(page, '#bar'), sx = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().left);
          for (const h of s.heroes || []) { const hr = [h[0] + sx, h[1], h[2] + sx, h[3]], a = inter(o.box, hr); if (a > 0.02 * (hr[2] - hr[0]) * (hr[3] - hr[1])) bad(`кадр ${names[f]} ${st} ${key}: текст задевает героя (${Math.round(a)} px²)`); }
          if (o.box[0] < 0 || o.box[2] > 390 || o.box[1] < safe[1] - 0.5 || (bar && bar[3] - bar[1] > 0 && o.box[3] > bar[1] + 0.5)) bad(`кадр ${names[f]} ${st} ${key}: текст вне места ${o.box} (вырез ${safe[1]}, ряд ${bar && bar[1]})`);
          for (const id of ['plate', 'plateTag']) { const pr = await rect(page, '#' + id); if (pr && pr[2] > pr[0] && +(await page.evaluate((i) => getComputedStyle(document.getElementById(i)).opacity, id)) > 0.2 && inter(o.box, pr) > 0) bad(`кадр ${names[f]} ${st} ${key}: текст накрывает плашку #${id}`); }
          const fs_ = await page.evaluate(() => { const t = document.getElementById('hsText'), h = document.getElementById('hsTitle'); return [parseFloat(getComputedStyle(t).fontSize), h.hidden ? null : parseFloat(getComputedStyle(h).fontSize)]; });
          row.font = fs_;
          if (fs_[0] < 16 || (fs_[1] !== null && fs_[1] < 18)) bad(`кадр ${names[f]} ${st} ${key}: мелкий текст ${fs_}`);
          // читаемость: фон под буквами (буквы скрыты, подклад и затемнение остаются)
          const tb = await page.evaluate(() => { const r = [...document.querySelectorAll('#hsTitle:not([hidden]), #hsText')].map((e) => e.getBoundingClientRect()); return [Math.min(...r.map((q) => q.left)), Math.min(...r.map((q) => q.top)), Math.max(...r.map((q) => q.right)), Math.max(...r.map((q) => q.bottom))]; });
          if (opt.save !== 'none' && (first && saveTods.includes(st))) { await page.screenshot({ path: path.join(out, `${String(f)}_${names[f]}_${st}_${key}.png`) }); row.saved = true; }
          await page.evaluate(() => document.querySelectorAll('#hsPopup > *').forEach((e) => { e.style.visibility = 'hidden'; }));
          const b64 = await page.screenshot({ clip: { x: tb[0], y: tb[1], width: tb[2] - tb[0], height: tb[3] - tb[1] }, encoding: 'base64' });
          await page.evaluate(() => document.querySelectorAll('#hsPopup > *').forEach((e) => { e.style.visibility = ''; }));
          const L = await page.evaluate(`${LUM}(${JSON.stringify(b64)})`);
          row.bg = { p50: +L.p50.toFixed(3), p95: +L.p95.toFixed(3) }; row.contrast = +((L_TEXT + 0.05) / (L.p95 + 0.05)).toFixed(2);
          if (row.contrast < 4.5) { bad(`кадр ${names[f]} ${st} ${key}: контраст ${row.contrast} < 4,5 (фон p95 ${row.bg.p95})`); if (!row.saved) { await page.screenshot({ path: path.join(out, `FAIL_${f}_${names[f]}_${st}_${key}.png`) }); } }
          rows.push(row); first = false;
          await page.evaluate(() => window.__e2.closeSpot ? window.__e2.closeSpot() : E2.Spots.close()); await sleep(900);
        }
        await page.evaluate(() => window.__e2.off('daylook', false));
      }
      await page.evaluate(() => { window.__e2.still(false); window.__e2.setTod('day'); }); await adv(page, 9000);
    }
    if (page.__errs.length) bad('ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
    // настоящее касание пальцем (живые часы не нужны): точка 44 px, касание открывает, касание мимо закрывает
    const real = rows.find((r) => r.key);
    if (real) {
      await page.evaluate((i) => window.__e2.go(i), real.frame); for (let k = 0; k < 60; k++) { await adv(page, 100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      await page.evaluate(() => window.__e2.still(false)); await adv(page, 2000); await sleep(1500);
      const d = (await page.evaluate(() => window.__e2.spots())).dots.find((x) => x.key === real.key);
      const hit = await page.evaluate(() => { const r = document.querySelector('.hs-dot').getBoundingClientRect(); return [r.width, r.height]; });
      if (Math.round(hit[0]) < 44 || Math.round(hit[1]) < 44) bad('касание точки ' + hit.map((v) => v.toFixed(1)).join('×') + ' px (< 44)');
      const sx = await page.evaluate(() => document.getElementById('stage').getBoundingClientRect().left);
      await page.touchscreen.tap(d.x + sx, d.y); await sleep(1600);
      const o = await page.evaluate(() => window.__e2.spots().open);
      if (!o || o.key !== real.key) bad('касание пальцем не открыло текст ' + real.key + ': ' + JSON.stringify(o));
      await page.touchscreen.tap(30, 420); await sleep(1000);
      if (await page.evaluate(() => window.__e2.spots().open)) bad('касание мимо текста не закрыло его');
      await page.touchscreen.tap(d.x + sx, d.y); await sleep(1600);
      const bx = await rect(page, '#hsBack');
      if (bx) { await page.touchscreen.tap((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2); await sleep(900); if (await page.evaluate(() => window.__e2.spots().open)) bad('кнопка × не закрыла текст'); }
    }
    res.rows = rows;
    const cs = rows.filter((r) => r.contrast); res.minContrast = cs.length ? Math.min(...cs.map((r) => r.contrast)) : null; res.points = cs.length;
    await page.close();
  } else {
    // ---------- ролик по виртуальным часам ----------
    const FPS = +(opt.fps || 60), DT = 1000 / FPS, KEY = opt.key || 'church', T_PRESS = 2400, T_OPEN = 2550, T_CLOSE = 4600, T_END = 6000;
    const fdir = path.join(out, 'video'); fs.mkdirSync(fdir, { recursive: true });
    for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));   // прошлый прогон не смешивается с новым (не удаляем)
    const page = await load(true);
    await adv(page, 4200);   // плашка ушла, кадр живёт
    await page.evaluate(() => {
      window.__hsAn = new Map();
      window.__hsTick = (T) => {   // новые переходы/анимации — на паузу от их рождения; все — на время T от рождения
        for (const a of document.getAnimations()) {
          if (!window.__hsAn.has(a)) { window.__hsAn.set(a, T); a.pause(); }
          try { a.currentTime = Math.max(0, T - window.__hsAn.get(a)); } catch (e) { /* закончилась и снята */ }
        }
      };
      document.querySelectorAll('.hs-dot').forEach((b) => b.classList.remove('show'));   // как при входе в кадр: одноразовое появление лесенкой
      getComputedStyle(document.querySelector('.hs-dot')).opacity;
    });
    const marks = {};
    let k = 0;
    for (let T = 0; T <= T_END + 0.1; T += DT, k++) {
      const t = Math.round(T);
      await page.evaluate((args) => {
        const [t, tp, to, tc, key, dt] = args;
        if (t > 0) window.__e2.advance(dt); else window.__e2.redraw();
        if (t <= 0) document.querySelectorAll('.hs-dot').forEach((b) => b.classList.add('show'));
        if (t >= tp && !window.__hsP) { window.__hsP = 1; E2.Spots.press(key, true); }
        if (t >= to && !window.__hsO) { window.__hsO = 1; E2.Spots.press(key, false); E2.Spots.open(key); }
        if (t >= tc && !window.__hsC) { window.__hsC = 1; document.getElementById('stage').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', clientX: 30, clientY: 420 })); }   // касание мимо текста
        document.querySelectorAll('#hsPopup, #hsPopup > *, #hsDim, .hs-dot').forEach((e) => getComputedStyle(e).opacity);   // переходы родились в этом кадре
        window.__hsTick(t);
        window.__e2.redraw();
      }, [t, T_PRESS, T_OPEN, T_CLOSE, KEY, DT]);
      await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
      if (!marks.open && T >= T_CLOSE - 100) marks.open = k;
    }
    res.frames = k; res.fps = FPS; res.marks = marks;
    if (page.__errs.length) bad('ошибки JS (ролик): ' + page.__errs.slice(0, 3).join('; '));
    await page.close();
  }
} catch (e) {
  bad('сбой: ' + String(e && e.stack || e).slice(0, 400));
}
fs.writeFileSync(path.join(out, MODE === 'shots' ? 'shots.json' : 'video.json'), JSON.stringify(res, null, 1));
console.log(MODE + ': ' + (MODE === 'shots' ? `точек ${res.points || 0}, наименьший контраст ${res.minContrast}` : `кадров ${res.frames || 0}`) + (res.problems.length ? '; ПРОБЛЕМЫ:\n  - ' + res.problems.join('\n  - ') : '; проблем нет'));
await browser.close(); srv.close();
process.exit(res.problems.length ? 1 : 0);
