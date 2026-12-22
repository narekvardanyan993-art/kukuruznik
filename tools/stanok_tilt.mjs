#!/usr/bin/env node
// stanok_tilt — гейт G23 «герой едет с местом» и ролик наклона (отзыв Нарека 09.12: «при наклоне видно, что на картинку положили видео» —
// фотограф, собака). docs/STANOK.md §4.6.1, e2.0.92.
//   node tools/stanok_tilt.mjs --site DIR --page PAGE --out DIR --chrome PATH [--frames 0,4] [--states day,rain] [--steps 16] [--dsf 2]
//        [--query break=actors-depth] [--png 1]
// Телефон 390×844, ?vt=1&ui=0&life=loop (герой в игре, вес 1), тихо: дыхание камеры, облака, ветер, огни, осадки выключены. Время движка
// стоит, меняется только наклон: (0,0) → диагональ (−1,−1)…(1,1) → (−1,1)…(1,−1). На каждом наклоне два снимка: с героями и без (?off=actors).
// Мера: сдвиг точек героя (маска ролика) между наклоном T и (0,0) на снимке «с героями» минус сдвиг ТЕХ ЖЕ точек на снимке «без героев»
// (рисунок места). Герой едет с местом — разница 0; кусок героя едет по чужой глубине — разница = съезд окна (px экрана CSS).
// Край: средняя разница «с героями − без» в полосе 3 px у края маски, прирост против наклона (0,0) (0..255).
// Порог: съезд ≤ 1 px CSS на каждом наклоне. Итог: OUT/tilt.json; --png 1 — кадры «с героями» OUT/png/<кадр>_<состояние>_<k>.png для ролика.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const STEPS = +(opt.steps || 16), DSF = +(opt.dsf || 2), LIMIT = +(opt.limit || 1), STATES = (opt.states || 'day').split(',');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
const srv = http.createServer((q, r) => {     // Range (206): без него ролик не перематывается (lessons §4)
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
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'] });
guard(browser, 'G23');
const page = await browser.newPage();
const jsErrors = [];
page.on('pageerror', (e) => jsErrors.push('ошибка JS: ' + String(e.message).slice(0, 200)));
await page.setViewport({ width: W, height: H, deviceScaleFactor: DSF, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });
if (opt.png === '1') fs.mkdirSync(path.join(out, 'png'), { recursive: true });

const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle() {
  const t0 = Date.now();
  for (;;) {
    const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); });
    if (!p) return true;
    if (Date.now() - t0 > 30000) return false;
    await sleep(120);
  }
}
function decode(r) { const buf = Buffer.from(r.data, 'base64'), flip = Buffer.alloc(buf.length), row = r.w * 4; for (let y = 0; y < r.h; y++) buf.copy(flip, y * row, (r.h - 1 - y) * row, (r.h - y) * row); return { w: r.w, h: r.h, d: flip }; }
const grab = async (off) => decode(await page.evaluate(`(() => { ${off ? "window.__e2.off('actors', true);" : ''} window.__e2.redraw(); const p = window.__e2.pixels(); ${off ? "window.__e2.off('actors', false); window.__e2.redraw();" : ''} return { w: p.w, h: p.h, data: (${b64})(p.data) }; })()`));
const gray = (im) => { const g = new Float32Array(im.w * im.h); for (let i = 0; i < g.length; i++) g[i] = 0.299 * im.d[i * 4] + 0.587 * im.d[i * 4 + 1] + 0.114 * im.d[i * 4 + 2]; return g; };
// сдвиг (dx, dy) точек P (индексы) картинки A (наклон 0) в картинке B: минимум суммы квадратов + парабола (доли пикселя)
function shiftOf(A, B, w, h, P, R, c0) {
  const cx = c0 ? c0[0] : 0, cy = c0 ? c0[1] : 0;
  let best = Infinity, bx = 0, by = 0;
  // bound (17.12, G23 упирался в 900 с на одном кадре): сумма только растёт, n ≤ всех точек N → как только s / N > bound, среднее s / n
  // заведомо > bound — кандидат не лучший, считать дальше незачем. Победитель и его число — те же, что при полном переборе
  const cost = (dx, dy, stp, bound) => { const lim = bound === undefined || bound === Infinity ? Infinity : bound * Math.ceil(P.length / stp); let s = 0, n = 0; for (let k = 0; k < P.length; k += stp) { const i = P[k], x = i % w + dx, y = (i / w | 0) + dy; if (x < 0 || y < 0 || x >= w || y >= h) continue; const d = B[y * w + x] - A[i]; s += d * d; n++; if (s > lim) return Infinity; } return n ? s / n : Infinity; };
  const stp = c0 || P.length < 40000 * DSF * DSF ? 1 : 2;     // грубый поиск по всем точкам: по прореженным у двери свечи (доски) ловился чужой минимум
  for (let dy = cy - R; dy <= cy + R; dy++) for (let dx = cx - R; dx <= cx + R; dx++) { const c = cost(dx, dy, stp, best); if (c < best) { best = c; bx = dx; by = dy; } }
  if (!c0) return shiftOf(A, B, w, h, P, 2, [bx, by]);
  const par = (m, z, p) => { const d = m - 2 * z + p; return d > 1e-9 ? 0.5 * (m - p) / d : 0; };
  const z = cost(bx, by, 1);
  return [bx + E(par(cost(bx - 1, by, 1), z, cost(bx + 1, by, 1))), by + E(par(cost(bx, by - 1, 1), z, cost(bx, by + 1, 1))), z];
}
const E = (v) => Math.max(-0.5, Math.min(0.5, v));
// 22.12: грубый поиск — по РАЗМЫТЫМ картинкам (ящик радиуса r, два прохода), точный (±2 px + парабола) — по резким. Рябь воды (арык c)
// повторяется с шагом ~3 px: по резким грубый поиск цеплялся за соседнюю волну — 4,3–4,6 px только на крайних наклонах, на ±0,5 — 0,03
// (наклон в движке линейный: настоящий съезд на ±0,5 был бы вдвое меньше, а не в сто раз). Размытие убирает рябь, крупный сдвиг остаётся.
function boxBlur(g, w, h, r) {
  const t = new Float32Array(g.length), o = new Float32Array(g.length), n = 2 * r + 1;
  for (let y = 0; y < h; y++) { const row = y * w; let s = 0; for (let x = -r; x <= r; x++) s += g[row + Math.min(w - 1, Math.max(0, x))]; for (let x = 0; x < w; x++) { t[row + x] = s / n; s += g[row + Math.min(w - 1, x + r + 1)] - g[row + Math.max(0, x - r)]; } }
  for (let x = 0; x < w; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[Math.min(h - 1, Math.max(0, y)) * w + x]; for (let y = 0; y < h; y++) { o[y * w + x] = s / n; s += t[Math.min(h - 1, y + r + 1) * w + x] - t[Math.max(0, y - r) * w + x]; } }
  return o;
}
function shiftMS(A, B, Ab, Bb, w, h, P, R) { const c = shiftOf(Ab, Bb, w, h, P, R); return shiftOf(A, B, w, h, P, 2, [Math.round(c[0]), Math.round(c[1])]); }
const QUIET = ['breath', 'skymove', 'clouds', 'wind', 'lights', 'precip', 'hotspots'];
const TILTS = [[0, 0]];
for (let k = 0; k < STEPS; k++) { const t = -1 + 2 * k / (STEPS - 1); TILTS.push([t, t]); }
for (let k = 0; k < STEPS; k++) { const t = -1 + 2 * k / (STEPS - 1); TILTS.push([t, -t]); }
const result = { page: page_, query: opt.query || '', dsf: DSF, limitPx: LIMIT, tilts: TILTS, frames: [], problems: [] };
try {
  await page.goto(`${origin}/${page_}/?vt=1&ui=0&life=loop${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась: ' + JSON.stringify(await page.evaluate(() => window.E2 ? window.E2.errors : []).catch(() => [])));
    await sleep(250);
  }
  const cfg = await page.evaluate(() => ({ n: window.E2_BUILDING.frames.length, names: window.E2_BUILDING.frames.map((f) => f.name),
    actors: window.E2_BUILDING.frames.map((f) => ((f.effects.actors || {}).list || []).map((a) => a.id)) }));
  const frames = (opt.frames ? opt.frames.split(',').map(Number) : [...Array(cfg.n).keys()]).filter((f) => f < cfg.n && cfg.actors[f].length);
  await page.evaluate((k) => k.forEach((n) => window.__e2.off(n, true)), QUIET);
  for (const st of STATES) {
    await page.evaluate((s) => { if (s === 'rain' || s === 'snow') { window.__e2.setTod('day'); window.__e2.setWx(s); } else { window.__e2.setWx('none'); window.__e2.setTod(s); } }, st);
    await adv(st === 'night' ? 12000 : (st === 'day' ? 3200 : 12000));
    for (const f of frames) {
      const F = { frame: f, name: cfg.names[f], state: st, heroes: {} };
      await page.evaluate(() => window.__e2.tilt(0, 0));
      if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
        await page.evaluate((i) => window.__e2.go(i), f);
        for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      }
      await adv(2600); await settle();     // ?life=loop: герой выходит сразу, вес 1 после fadeS
      const dbg = await page.evaluate(() => window.__e2.fx('actors'));
      F.depthFix = dbg.depthFix; F.ready = dbg.ready;
      // 22.12: прогрев — один цикл «герои выкл/вкл» до опорного снимка: каждый снимок k ≥ 1 идёт после такого цикла, а опорный (0,0) шёл
      // без него — край на повторном (0,0) отличался от опорного на ~3,5 (report/live-ready-1222, пара f). Теперь опорный в том же состоянии
      await grab(true); await settle();
      const shots = [];
      for (let k = 0; k < TILTS.length; k++) {
        await page.evaluate((a) => window.__e2.tilt(a[0], a[1]), TILTS[k]);
        // 22.12: время между наклонами СТОИТ (как обещает шапка): наклон — сразу (__e2.tilt без сглаживания), redraw в settle() рисует тот же
        // момент. Было adv(16) на каждый наклон — ролик героя уходил на кадр вперёд, и G23 мерил собственное движение героя (вода арыка c,
        // дождь старика a и пары f): при наклоне (0,0) рисунок 0 px, «герой» 1,1–1,4 px (report/live-ready-1222)
        await settle();
        const on = await grab(false), off = await grab(true);
        const gOn = gray(on), gOff = gray(off), br = Math.max(2, Math.round(3 * on.w / W));     // радиус размытия: 3 px CSS
        shots.push({ on: gOn, off: gOff, onB: boxBlur(gOn, on.w, on.h, br), offB: boxBlur(gOff, on.w, on.h, br), w: on.w, h: on.h });
        if (opt.png === '1') { const png = new PNG({ width: on.w, height: on.h }); on.d.copy(png.data); fs.writeFileSync(path.join(out, 'png', `${cfg.names[f]}_${st}_${String(k).padStart(3, '0')}.png`), PNG.sync.write(png)); }
      }
      await page.evaluate(() => window.__e2.tilt(0, 0));
      const w = shots[0].w, h = shots[0].h, sc = w / W;
      for (const A of dbg.actors) {
        if (!A.pts.length || A.w < 0.5) { F.heroes[A.id] = { skipped: 'герой не в игре (вес ' + A.w + ')' }; continue; }
        // точки героя на экране (наклон 0): сетка маски 6 px кадра → квадраты вокруг каждой точки
        const pr = await page.evaluate((pts) => pts.map((p) => window.__e2.project(p[0], p[1], 0.5)), A.pts);
        const step = A.pts.length > 1 ? await0(pr) : 3;
        const M = new Uint8Array(w * h), r = Math.max(1, Math.ceil(step * sc * 0.6));
        for (const p of pr) { const x0 = Math.round(p[0] * sc), y0 = Math.round(p[1] * sc); for (let y = y0 - r; y <= y0 + r; y++) for (let x = x0 - r; x <= x0 + r; x++) if (x >= 0 && y >= 0 && x < w && y < h) M[y * w + x] = 1; }
        const P = [], band = [];
        for (let i = 0; i < M.length; i++) if (M[i]) { P.push(i); const x = i % w, y = i / w | 0, e = Math.round(3 * sc); let edge = false; for (const [dx, dy] of [[-e, 0], [e, 0], [0, -e], [0, e]]) { const xx = x + dx, yy = y + dy; if (xx < 0 || yy < 0 || xx >= w || yy >= h || !M[yy * w + xx]) { edge = true; break; } } if (edge) band.push(i); }
        const R = Math.ceil(16 * sc);
        // 22.12: сдвиг — только по точкам, которые при ЛЮБОМ кандидате (±R и уточнение ±2) остаются в снимке. Раньше точки у края экрана
        // выпадали из суммы у части кандидатов — кандидаты сравнивались на разных наборах точек, и выигрывал ложный (арык c уходит за нижний
        // край: на (+1,+1) с приближением — 3,65 px при 0,07 на (+0,5,+0,5)). Полоса края (edgeD) — по всем точкам, как было.
        const mg = R + 3, PM = P.filter((i) => { const x = i % w, y = i / w | 0; return x >= mg && y >= mg && x < w - mg && y < h - mg; });
        if (PM.length < 0.5 * P.length) result.problems.push(`кадр ${f + 1} (${cfg.names[f]}), ${st}: герой «${A.id}» больше чем наполовину у края экрана (${PM.length} из ${P.length} точек) — сдвиг не измерить`);
        const edgeD = (s) => { let t = 0; for (const i of band) t += Math.abs(s.on[i] - s.off[i]); return band.length ? t / band.length : 0; };
        const e0 = edgeD(shots[0]);
        const rows = [];
        let worst = 0, worstEdge = 0;
        for (let k = 1; k < shots.length; k++) {
          const so = shiftMS(shots[0].on, shots[k].on, shots[0].onB, shots[k].onB, w, h, PM, R), sp = shiftMS(shots[0].off, shots[k].off, shots[0].offB, shots[k].offB, w, h, PM, R);
          const rel = Math.hypot(so[0] - sp[0], so[1] - sp[1]) / sc, ed = edgeD(shots[k]) - e0;
          rows.push([TILTS[k][0], TILTS[k][1], +(so[0] / sc).toFixed(2), +(so[1] / sc).toFixed(2), +(sp[0] / sc).toFixed(2), +(sp[1] / sc).toFixed(2), +rel.toFixed(2), +ed.toFixed(2)]);
          worst = Math.max(worst, rel); worstEdge = Math.max(worstEdge, ed);
        }
        F.heroes[A.id] = { variant: A.cur, points: P.length, measured: PM.length, worstPx: +worst.toFixed(2), worstEdge: +worstEdge.toFixed(2), rows };
        if (worst > LIMIT) result.problems.push(`кадр ${f + 1} (${cfg.names[f]}), ${st}: герой «${A.id}» (${A.cur}) съезжает с места при наклоне на ${worst.toFixed(2)} px (можно ≤ ${LIMIT}) — окно героя видно`);
      }
      result.frames.push(F);
      console.log(`${cfg.names[f]} ${st}: ` + Object.entries(F.heroes).map(([k, v]) => `${k} ${v.worstPx ?? v.skipped}`).join(', ') + ` (depthFix ${F.depthFix})`);
    }
  }
} catch (e) {
  result.problems.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
function await0(pr) {     // шаг сетки точек маски на экране (px CSS): ближайший сосед первой точки
  let m = Infinity; for (let i = 1; i < Math.min(pr.length, 400); i++) { const d = Math.hypot(pr[i][0] - pr[0][0], pr[i][1] - pr[0][1]); if (d > 0.05 && d < m) m = d; }
  return isFinite(m) ? m : 3;
}
jsErrors.forEach((e) => result.problems.push(e));
fs.writeFileSync(path.join(out, 'tilt.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G23: проблем нет');
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
