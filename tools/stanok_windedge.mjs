#!/usr/bin/env node
// stanok_windedge — «виден ли ветер на телефоне»: на сколько пикселей ЭКРАНА 390×844 (iPhone, точки CSS) сдвигается край кроны (e2.0.109, задача 179).
//   node tools/stanok_windedge.mjs --site DIR --page PAGE --out DIR --chrome PATH [--frames 0,1] [--query …] [--n 40]
// G1 меряет один общий сдвиг по всей расширенной маске кроны: в неё входят неподвижная подложка и деревья с разной фазой — число выходит
// меньше настоящего (0,34 px кадра при видимом качании). Здесь — местный сдвиг: точки на краю кроны (край маски станка <кадр>_crown.png
// с сильным перепадом яркости поперёк), у каждой окно 9×9 экрана, сдвиг по x, при котором «без ветра» лучше всего совпадает с «с ветром»
// (шаг 0,25 px, ±12 px). Тот же миг рисуется с ветром и без (?off=wind), как в G1. Адрес ?vt=1&ui=0&still=1, день, без погоды, наклон 0.
// Итог: по каждому кадру p50 и p90 по точкам самого сильного мига и медиана по времени; «вне кроны» — сколько пикселей экрана
// дальше maxPx+4 кадра от кроны изменилось (стены, стволы, небо — должно быть 0). Файл OUT/windedge.json.
// Код выхода 0 — замер сделан (порогов нет: пороги держит гейт G1); 2 — страница не загрузилась.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const W = 390, H = 844, N = +(opt.n || 40), STEP = 330, DELTA = 6, R = 4, DMAX = 12, PTS = 400;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', rg = q.headers.range;
  if (rg) { const m = /bytes=(\d*)-(\d*)/.exec(rg), a = m[1] ? +m[1] : 0, b = m[2] ? Math.min(+m[2], st.size - 1) : st.size - 1; r.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': b - a + 1, 'Cache-Control': 'no-store' }); fs.createReadStream(f, { start: a, end: b }).pipe(r); return; }
  r.writeHead(200, { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Content-Length': st.size, 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;

function dilate(m, w, h, r) {
  const t = new Uint8Array(w * h), o = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) { const s = new Int32Array(w + 1); for (let x = 0; x < w; x++) s[x + 1] = s[x] + (m[y * w + x] ? 1 : 0); for (let x = 0; x < w; x++) t[y * w + x] = s[Math.min(w, x + r + 1)] - s[Math.max(0, x - r)] > 0 ? 1 : 0; }
  for (let x = 0; x < w; x++) { const s = new Int32Array(h + 1); for (let y = 0; y < h; y++) s[y + 1] = s[y] + t[y * w + x]; for (let y = 0; y < h; y++) o[y * w + x] = s[Math.min(h, y + r + 1)] - s[Math.max(0, y - r)] > 0 ? 1 : 0; }
  return o;
}
const pct = (a, p) => { if (!a.length) return 0; const s = a.slice().sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };

const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'] });
guard(browser, 'windedge');
const page = await browser.newPage();
const report = { page: page_, query: opt.query || '', screen: [W, H], frames: [], errors: [] };
page.on('pageerror', (e) => report.errors.push(String(e.message).slice(0, 200)));
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
let code = 0;
try {
  await page.goto(`${origin}/${page_}/?vt=1&ui=0&still=1${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) { const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null); if (s === 'all') break; if (s === 'error' || i === 959) throw new Error('data-e2=' + s); await sleep(250); }
  const cfg = await page.evaluate(() => window.E2_BUILDING);
  const want = opt.frames ? opt.frames.split(',').map(Number) : null;
  const list = cfg.frames.map((f, i) => [f, i]).filter(([f, i]) => f.effects.wind && f.effects.wind.on && f.files.crown && (!want || want.includes(i)));
  const maxPx = cfg.effects.wind.maxPx, FWd = cfg.look.frameSize[0];
  await adv(3000);
  for (const [f, i] of list) {
    const Rr = { idx: i, name: f.name };
    report.frames.push(Rr);
    if ((await page.evaluate(() => window.__e2.state().frame)) !== i) {
      await page.evaluate((k) => window.__e2.go(k), i);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
    }
    await page.evaluate(() => { window.__e2.setWx('none'); window.__e2.setTod('day'); window.__e2.tilt(0, 0); window.__e2.off('wind', false); });
    await adv(3500);
    const png = PNG.sync.read(fs.readFileSync(path.join(site, page_, f.files.crown.split('?')[0]))), cw = png.width, ch = png.height, core = new Uint8Array(cw * ch);
    for (let q = 0; q < cw * ch; q++) if (Math.max(Math.abs(png.data[q * 4] - 128), Math.abs(png.data[q * 4 + 1] - 128), Math.abs(png.data[q * 4 + 2] - 128)) > 2) core[q] = 1;
    const wide = dilate(core, cw, ch, Math.ceil(maxPx) + 4);
    const pr = await page.evaluate(() => { const a = window.__e2.project(0, 0, 0.5), b = window.__e2.project(1, 1, 0.5); return [a[0], a[1], b[0] - a[0], b[1] - a[1]]; });
    const per = Math.abs(pr[2]) / FWd;                                 // пикселей экрана на пиксель кадра
    const mCore = new Uint8Array(W * H), mWide = new Uint8Array(W * H);
    for (let Y = 0; Y < H; Y++) for (let X = 0; X < W; X++) {
      const u = (X + 0.5 - pr[0]) / pr[2], v = (Y + 0.5 - pr[1]) / pr[3];
      if (u < 0 || u >= 1 || v < 0 || v >= 1) continue;
      const q = Math.floor(v * ch) * cw + Math.floor(u * cw), o = (H - 1 - Y) * W + X;
      if (core[q]) mCore[o] = 1; if (wide[q]) mWide[o] = 1;
    }
    const res = await page.evaluate((coreB64, wideB64, n, step, W_, H_, R_, DM, PT, delta) => {
      const dec = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
      const core = dec(coreB64), wide = dec(wideB64);
      const lumA = (a) => { const L = new Float32Array(W_ * H_); for (let q = 0; q < W_ * H_; q++) L[q] = 0.299 * a[q * 4] + 0.587 * a[q * 4 + 1] + 0.114 * a[q * 4 + 2]; return L; };
      const shot = (off) => { window.__e2.off('wind', off); window.__e2.redraw(); const p = new Uint8Array(window.__e2.pixels().data); window.__e2.off('wind', false); return p; };
      // точки края кроны: на краю маски ядра, перепад яркости поперёк ≥ 18 (на рисунке «без ветра»)
      window.__e2.redraw();
      const L0 = lumA(shot(true)), cand = [];
      for (let y = R_ + 1; y < H_ - R_ - 1; y++) for (let x = R_ + DM + 1; x < W_ - R_ - DM - 1; x++) {
        const q = y * W_ + x;
        if (!core[q] || (core[q - 1] && core[q + 1] && core[q - W_] && core[q + W_])) continue;
        const gx = Math.abs(L0[q + 1] - L0[q - 1]);
        if (gx >= 18) cand.push([gx, x, y]);
      }
      cand.sort((a, b) => b[0] - a[0]);
      const pts = [], taken = new Uint8Array(W_ * H_);
      for (const [, x, y] of cand) { if (taken[y * W_ + x]) continue; pts.push([x, y]); for (let dy = -6; dy <= 6; dy++) for (let dx = -6; dx <= 6; dx++) { const yy = y + dy, xx = x + dx; if (yy >= 0 && yy < H_ && xx >= 0 && xx < W_) taken[yy * W_ + xx] = 1; } if (pts.length >= PT) break; }
      const rows = [];
      for (let k = 0; k < n; k++) {
        window.__e2.advance(step, 32);
        const on = lumA(shot(false)), off = lumA(shot(true));
        let out = 0;
        for (let q = 0; q < W_ * H_; q++) if (!wide[q] && Math.abs(on[q] - off[q]) > delta) out++;
        const ds = [];
        for (const [x, y] of pts) {
          let be = Infinity, bd = 0, e0 = 0;
          for (let d = -DM; d <= DM + 1e-9; d += 0.25) {
            let e = 0;
            for (let dy = -R_; dy <= R_; dy++) for (let dx = -R_; dx <= R_; dx++) {
              const yy = y + dy, xs = x + dx - d, x0 = Math.floor(xs), f = xs - x0, r = yy * W_;
              e += Math.abs(on[r + x + dx] - (off[r + x0] * (1 - f) + off[r + x0 + 1] * f));
            }
            if (Math.abs(d) < 1e-9) e0 = e;
            if (e < be - 1e-6 || (Math.abs(e - be) <= 1e-6 && Math.abs(d) < Math.abs(bd))) { be = e; bd = d; }
          }
          ds.push(e0 - be > 0.15 * e0 + 20 ? Math.abs(bd) : 0);           // сдвиг засчитан, если совпадение заметно лучше, чем «стоит на месте»
        }
        const fx = window.__e2.fx('wind') || {};
        rows.push({ out, ds, gust: +(fx.gust || 0).toFixed(3), t: +(fx.t || 0).toFixed(2) });
      }
      return { rows, npts: pts.length };
    }, Buffer.from(mCore).toString('base64'), Buffer.from(mWide).toString('base64'), N, STEP, W, H, R, DMAX, PTS, DELTA);
    const p50 = res.rows.map((r) => pct(r.ds, 0.5)), p90 = res.rows.map((r) => pct(r.ds, 0.9));
    const kBest = p90.indexOf(Math.max(...p90));
    Object.assign(Rr, {
      points: res.npts, screenPerFramePx: +per.toFixed(3),
      edgeScreenPx: { p50AtPeak: pct(res.rows[kBest].ds, 0.5), p90AtPeak: p90[kBest], p90Median: pct(p90, 0.5), p50Median: pct(p50, 0.5) },
      outMax: Math.max(...res.rows.map((r) => r.out)), p90Series: p90, gust: res.rows.map((r) => r.gust)
    });
    console.log(`${f.name}: точек ${res.npts}; край кроны, px экрана 390: сильный миг p50 ${Rr.edgeScreenPx.p50AtPeak} / p90 ${Rr.edgeScreenPx.p90AtPeak}; обычно (медиана по времени) p50 ${Rr.edgeScreenPx.p50Median} / p90 ${Rr.edgeScreenPx.p90Median}; вне кроны изменилось ${Rr.outMax} px`);
  }
} catch (e) { report.errors.push('fatal: ' + e.message); code = 2; }
fs.writeFileSync(path.join(out, 'windedge.json'), JSON.stringify(report, null, 1));
if (report.errors.length) console.log('ошибки: ' + report.errors.slice(0, 3).join('; '));
await browser.close(); srv.close();
process.exit(code);
