#!/usr/bin/env node
// stanok_g16 — гейт G16 «ни один слой не пропадает» страницы e2 (docs/STANOK.md §6): каждое СОЧЕТАНИЕ время суток × погода на каждом кадре.
//   node tools/stanok_g16.mjs --site DIR --page PAGE --out DIR [--frames 0,1] [--tods day,sunset,night] [--wx none,rain,snow] [--query break=actors-version] --chrome PATH
// Баг 16.11 (живой Погос, кадр с собакой): будка (картинка погоды героя) жила только в дневном слое здания — на «Закате» и «Ночью» в снег
// и дождь её не было, собака лежала прямо на снегу. G10 смотрит состояния поодиночке и вес ролика, а не то, ВИДНО ли героя на экране.
// Здесь: кнопки времени и погоды берутся со страницы ([data-tod], [data-wx]) — новое состояние попадёт в перебор само. На каждом сочетании —
// снимок с героями и без них в ОДИН миг (?off=actors + redraw, как G10): «видимость» героя = точки его прямоугольника, где картинка отличается.
// Правило: герой, заметный днём в этой погоде (тот же слот: день и закат — дневной, дождь и снег — свой при любом времени), обязан быть
// заметен и на закате, и ночью — не меньше keep его дневной видимости. Слот «drawing» (ночью героя даёт сам рисунок) не сравнивается.
// Красные случаи (самопроверка stanok.py): ?break=actors-version (герой не пишется в закатный и ночной рисунок — ровно баг e1.62),
// ?break=actors-sunset (герои гаснут на закате).
// Итог: OUT/g16.json и OUT/g16_<кадр>.png (лист: строка на погоду, столбец на время). Код выхода 0 — проблем нет, 1 — есть.
import { launchBrowser, engineOf } from './stanok_gwk.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const KEEP = +(opt.keep || 0.5), MIN_PX = +(opt.minpx || 150), THR = 10;   // keep — доля дневной видимости; герой «заметен днём» — от MIN_PX точек
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
const srv = http.createServer((q, r) => {     // Range (206): без него ролик не перематывается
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
const W = 390, H = 844;
const browser = await launchBrowser(opt, 'G16' + (engineOf(opt) === 'webkit' ? ' WebKit' : ''));
const page = await browser.newPage();
const jsErrors = [];
page.on('pageerror', (e) => jsErrors.push('ошибка JS: ' + String(e.message).slice(0, 200)));
page.on('response', (r) => { if (r.status() >= 400 && r.url().startsWith(origin) && !/favicon/.test(r.url())) jsErrors.push('HTTP ' + r.status() + ' ' + r.url().replace(origin, '')); });
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });

const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
// 17.12: часы — шагом 64 мс (было 32 по умолчанию). Все переходы движка от шага не зависят (E2.lerpK, абсолютное время; S.dt в stage.js
// зажат ровно до 64 мс; ступень perf под ?vt=1 стоит), а каждый шаг — кадр в программном рендере Chrome (swiftshader): ~20 с ожидания на
// сочетание × 9 сочетаний = ~5600 кадров на кадр здания упирались в потолок 180 с (16.12: кадр 206 с, WebKit на GPU — 15 с). --step 32 — как было.
const STEP = +(opt.step || 64);
const adv = (ms) => page.evaluate((m, s) => window.__e2.advance(m, s), ms, STEP);
async function settle() {   // ролики героев встали на свой кадр (по настоящим часам, опрос раз в 200 мс — как G10)
  const t0 = Date.now();
  for (;;) {
    const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); });
    if (!p) return true;
    if (Date.now() - t0 > 30000) return false;
    await sleep(200);
  }
}
function decode(r) { const buf = Buffer.from(r.data, 'base64'), flip = Buffer.alloc(buf.length), row = r.w * 4; for (let y = 0; y < r.h; y++) buf.copy(flip, y * row, (r.h - 1 - y) * row, (r.h - y) * row); return { w: r.w, h: r.h, d: flip }; }
async function pair(dayToo) {   // один миг: с героями и без (частицы осадков выключены — они шевелят прямоугольник героя)
  // dayToo — ещё пара того же мига с выключенным тоном времени суток (__e2.off('tod'): дневные текстуры, ТОТ ЖЕ ролик и кадр ролика) — опора,
  // когда на закате/ночью выпал другой ролик пула, чем днём (24.11, WebKit: днём шла собака «идёт», на закате — «лежит почти в позе рисунка»)
  await settle();
  return page.evaluate(`(() => { const g = () => { const p = window.__e2.pixels(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; };
    const two = () => { window.__e2.redraw(); const on = g(); window.__e2.off('actors', true); window.__e2.redraw(); const off = g(); window.__e2.off('actors', false); return { on, off }; };
    window.__e2.off('precip', true); const a = two(); let d = null;
    if (${dayToo ? 'true' : 'false'}) { window.__e2.off('tod', true); d = two(); window.__e2.off('tod', false); }
    window.__e2.off('precip', false); window.__e2.redraw(); return { a, d }; })()`)
    .then((r) => ({ on: decode(r.a.on), off: decode(r.a.off), don: r.d ? decode(r.d.on) : null, doff: r.d ? decode(r.d.off) : null }));
}
function visible(a, b, box) {   // точек в box, где картинка с героем отличается от картинки без него больше THR
  let c = 0;
  for (let y = Math.max(0, Math.floor(box[1])); y < Math.min(a.h, Math.ceil(box[3])); y++) for (let x = Math.max(0, Math.floor(box[0])); x < Math.min(a.w, Math.ceil(box[2])); x++) {
    const i = (y * a.w + x) * 4;
    if (Math.max(Math.abs(a.d[i] - b.d[i]), Math.abs(a.d[i + 1] - b.d[i + 1]), Math.abs(a.d[i + 2] - b.d[i + 2])) > THR) c++;
  }
  return c;
}
const RU = { day: '«День»', sunset: '«Закат»', night: '«Ночь»', none: 'ясно', rain: '«Дождь»', snow: '«Снег»', fog: '«Туман»' };
const SLOT = (tod, wx) => (wx === 'rain' || wx === 'snow') ? wx : (tod === 'night' ? 'night' : 'day');
const result = { engine: engineOf(opt), page: page_, query: opt.query || '', keep: KEEP, minPx: MIN_PX, frames: [], problems: [] };
try {
  await page.goto(`${origin}/${page_}/?vt=1&ui=0${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась: ' + JSON.stringify(await page.evaluate(() => window.E2 ? window.E2.errors : []).catch(() => [])));
    await sleep(250);
  }
  const cfg = await page.evaluate(() => ({ n: window.E2_BUILDING.frames.length, names: window.E2_BUILDING.frames.map((f) => f.name),
    wx: window.E2_BUILDING.frames.map((f) => f.effects.weather || null), actors: window.E2_BUILDING.frames.map((f) => (f.effects.actors || {}).list || []),
    tods: [...new Set([...document.querySelectorAll('[data-tod]')].map((b) => b.getAttribute('data-tod')))],
    wxs: [...new Set([...document.querySelectorAll('[data-wx]')].map((b) => b.getAttribute('data-wx')))] }));
  const TODS = opt.tods ? opt.tods.split(',') : cfg.tods, WXS = opt.wx ? opt.wx.split(',') : ['none'].concat(cfg.wxs.filter((k) => k !== 'none'));
  result.tods = TODS; result.wxs = WXS;
  if (!TODS.length) result.problems.push('на странице нет кнопок времени суток [data-tod] — перебирать нечего');
  const frames = (opt.frames ? opt.frames.split(',').map(Number) : [...Array(cfg.n).keys()]).filter((f) => f < cfg.n && cfg.actors[f].length);
  await page.evaluate(() => window.__e2.off('breath', true));   // камера не «дышит»: прямоугольник героя на экране один и тот же
  await adv(1000);
  const project = async (r) => { const a = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), r[0], r[1]), b = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), r[2], r[3]); return [a[0], a[1], b[0], b[1]]; };
  for (const f of frames) {
    const F = { frame: f, name: cfg.names[f], problems: [], m: {} }, bad = (t) => F.problems.push(t), shots = {};
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
      await page.evaluate((i) => window.__e2.go(i), f);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      if ((await page.evaluate(() => window.__e2.state().frame)) !== f) { bad('кадр не открылся'); result.frames.push(F); continue; }
    }
    const wxOn = cfg.wx[f] || {};
    for (const w of WXS) {
      if (w !== 'none' && !wxOn[w]) continue;                         // у кадра нет этой погоды (интерьер) — нечего сравнивать
      for (const t of TODS) {
        // каждое сочетание — с чистого дня: время и погода ставятся заново, ждём, пока переход кончится (ночь ≈ 9,5 с, снег копится — 15 с)
        await page.evaluate(() => { window.__e2.setWx('none'); window.__e2.setTod('day'); }); await adv(9500);
        await page.evaluate((tt, ww) => { window.__e2.setTod(tt); window.__e2.setWx(ww); }, t, w);
        await adv(w === 'snow' ? 15000 : (t === 'night' ? 12000 : 6000));
        for (let k = 0; k < 40 && (await page.evaluate(() => { const q = window.__e2.tod(); return q && q.busy; })); k++) await adv(500);
        const P = await pair(t !== 'day'), dbg = await page.evaluate(() => window.__e2.fx('actors'));
        const key = t + '+' + w, M = F.m[key] = {};
        shots[key] = P.on;
        for (const h of cfg.actors[f]) {
          const A = (dbg && dbg.actors || []).find((q) => q.id === h.id);
          if (!A) { bad(RU[t] + ' + ' + RU[w] + ': героя «' + h.id + '» нет в движке'); continue; }
          const box = await project(A.figure || A.rect);
          M[h.id] = { slot: A.slot, want: SLOT(t, w), cur: A.cur, kind: A.kind, w: A.w, box: box.map(Math.round), vis: visible(P.on, P.off, box), visSame: P.don ? visible(P.don, P.doff, box) : null };
        }
      }
    }
    // правило: в каждом слоте герой, заметный «Днём», заметен и в остальных временах суток этого слота
    for (const w of WXS) for (const h of cfg.actors[f]) {
      const ref = F.m['day+' + w] && F.m['day+' + w][h.id];
      if (!ref) continue;
      for (const t of TODS) {
        if (t === 'day') continue;
        const q = F.m[t + '+' + w] && F.m[t + '+' + w][h.id];
        if (!q || q.want !== ref.want) continue;                       // другой слот (ночью без погоды — свой ночной ролик или рисунок)
        if (ref.vis < MIN_PX) continue;                                // днём герой ≈ рисунок (ролик из самого рисунка) — сравнивать не с чем
        // другой ролик пула, чем днём: опора — тот же миг и ролик в дневном тоне (visSame), и герой заметен не меньше MIN_PX; тот же ролик — как было
        if (q.cur !== ref.cur && q.visSame != null) {
          if (q.vis < Math.max(MIN_PX, KEEP * q.visSame)) bad(RU[t] + ' + ' + RU[w] + ': слой героя «' + h.id + '» пропал — заметно ' + q.vis + ' точек, а в тот же миг в дневном тоне ' + q.visSame + ' (нужно ≥ ' + Math.round(100 * KEEP) + ' % и ≥ ' + MIN_PX + '; идёт ' + (q.cur || 'ничего') + ', днём шёл ' + ref.cur + ', слот ' + q.slot + ')');
          continue;
        }
        if (q.vis < KEEP * ref.vis) bad(RU[t] + ' + ' + RU[w] + ': слой героя «' + h.id + '» пропал — заметно ' + q.vis + ' точек, а «Днём» в ту же погоду ' + ref.vis + ' (нужно ≥ ' + Math.round(100 * KEEP) + ' %; идёт ' + (q.cur || 'ничего') + ', слот ' + q.slot + ')');
      }
    }
    // лист: строка на погоду, столбец на время суток — кусок экрана вокруг героев
    const all = Object.values(F.m).flatMap((M) => Object.values(M).map((q) => q.box));
    if (all.length) {
      const bx = [Math.max(0, Math.min(...all.map((b) => b[0])) - 12), Math.max(0, Math.min(...all.map((b) => b[1])) - 12), Math.min(W, Math.max(...all.map((b) => b[2])) + 12), Math.min(H, Math.max(...all.map((b) => b[3])) + 12)].map(Math.round);
      const bw = bx[2] - bx[0], bh = bx[3] - bx[1], rows = WXS.filter((w) => TODS.some((t) => shots[t + '+' + w]));
      const png = new PNG({ width: (bw + 4) * TODS.length, height: (bh + 4) * rows.length }); png.data.fill(255);
      rows.forEach((w, ry) => TODS.forEach((t, cx) => { const s = shots[t + '+' + w]; if (!s) return;
        for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { const si = ((bx[1] + y) * W + bx[0] + x) * 4, di = ((ry * (bh + 4) + y) * png.width + cx * (bw + 4) + x) * 4; png.data[di] = s.d[si]; png.data[di + 1] = s.d[si + 1]; png.data[di + 2] = s.d[si + 2]; png.data[di + 3] = 255; } }));
      fs.writeFileSync(path.join(out, 'g16_' + cfg.names[f] + '.png'), PNG.sync.write(png));
    }
    await page.evaluate(() => { window.__e2.setWx('none'); window.__e2.setTod('day'); });
    await adv(9500);
    result.frames.push(F);
    F.problems.forEach((p) => result.problems.push('кадр ' + (f + 1) + ' (' + cfg.names[f] + '): ' + p));
  }
} catch (e) {
  result.problems.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
jsErrors.forEach((e) => result.problems.push(e));
fs.writeFileSync(path.join(out, 'g16.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G16: проблем нет');
console.log('ИТОГ: кадров ' + result.frames.length + ', проблем ' + result.problems.length);
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
