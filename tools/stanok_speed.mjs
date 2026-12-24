#!/usr/bin/env node
// stanok_speed — замер «что качается, когда и зачем» страницы e2 (e2.0.110, задача «живые страницы быстро»).
//   node tools/stanok_speed.mjs --site DIR --page PAGE --out DIR [--chrome PATH] [--cpu 4] [--net fast4g|none] [--walk 3] [--step 6000] [--runs 1]
// Как G25: пустой кэш (--cache 1 — кэш браузера включён, но пуст: настоящий первый заход; без него — выключен, как в DevTools), сеть воркера тоже, Chrome 390×844 iPhone UA, «Fast 4G» DevTools (9 Мбит/с × 0,9, 165 мс), процессор ×4, сервер как GitHub Pages (gzip, Range).
// Проход: открыть → ждать step мс → касание правой стрелки (walk раз) → после каждого касания step мс. Итого кадров walk + 1.
// Метки (по часам страницы): draw — рисунок кадра виден (приветствие прозрачнее 0,6 и под ним живая сцена или плоский рисунок),
//   first — первый кадр движка, hero — первый герой с роликом (не loop) двигается, all — data-e2=all; taps — моменты касаний.
// Файлы: url, начало, конец, байты по сети; доля «до 4 с». Итог: OUT/speed.json + OUT/speed.md (таблица по убыванию веса).
// Только чтение: сайт не меняется. Код выхода 0 — отчёт записан, 2 — прогон не удался.
import http from 'http';
import zlib from 'zlib';
import fs from 'fs';
import path from 'path';
import { guard } from './stanok_guard.mjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const CACHE = opt.cache === '1', CPU = +(opt.cpu || 4), NET = (opt.net || 'fast4g').toLowerCase(), WALK = +(opt.walk ?? 3), STEP = +(opt.step || 6000), RUNS = +(opt.runs || 1);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(out, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.css': 'text/css', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };
const GZ = new Set(['.html', '.js', '.json', '.css', '.svg']);
const gzCache = new Map();
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const ext = path.extname(f).toLowerCase(), type = MIME[ext] || 'application/octet-stream', st = fs.statSync(f);
  const head = { 'Content-Type': type, 'Cache-Control': 'max-age=600', 'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Last-Modified': st.mtime.toUTCString() };
  if (GZ.has(ext) && /gzip/.test(q.headers['accept-encoding'] || '')) {
    let z = gzCache.get(f); if (!z) { z = zlib.gzipSync(fs.readFileSync(f), { level: 6 }); gzCache.set(f, z); }
    r.writeHead(200, { ...head, 'Content-Encoding': 'gzip', 'Content-Length': z.length, Vary: 'Accept-Encoding' }); r.end(z); return;
  }
  const rg = /bytes=(\d*)-(\d*)/.exec(q.headers.range || '');
  if (rg) {
    const a = rg[1] ? +rg[1] : 0, b = rg[2] ? Math.min(+rg[2], st.size - 1) : st.size - 1;
    r.writeHead(206, { ...head, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Content-Length': b - a + 1 });
    fs.createReadStream(f, { start: a, end: b }).pipe(r); return;
  }
  r.writeHead(200, { ...head, 'Content-Length': st.size });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;

const REC = () => {
  const R = window.__sp = { draw: null, first: null, all: null, hero: null, prev: {}, lh: 0, w: [] };
  const W0 = window.Worker;     // подготовка кадра в воркере: когда получила задание и когда вернула ответ
  if (W0) window.Worker = function (u, o) {
    const w = new W0(u, o), pm = w.postMessage.bind(w);
    w.postMessage = (m) => { R.w.push([Math.round(performance.now()), '>', m && m.method, m && m.id, m && m.args && m.args[1]]); return pm(m); };
    w.addEventListener('message', (e) => R.w.push([Math.round(performance.now()), '<', e.data && e.data.id]));
    return w;
  };
  const f = (t) => {
    try {
      const de = document.documentElement, E = window.__e2, it = document.getElementById('intro');
      const io = it ? +getComputedStyle(it).opacity : 0, st = de.getAttribute('data-e2') || '';
      if (R.first === null && (st === 'first' || st === 'all')) R.first = Math.round(t);
      if (R.all === null && st === 'all') R.all = Math.round(t);
      if (R.draw === null && (st === 'first' || st === 'all' || de.hasAttribute('data-flat')) && io <= 0.6) R.draw = Math.round(t);
      if (R.hero === null && E && E.heroes && t - R.lh >= 100) {
        R.lh = t;
        for (const h of E.heroes() || []) {
          if (h.loop || !h.video) continue;
          const p = R.prev[h.id];
          if (p && h.w >= 0.5 && h.vT !== null && p.vT !== null && h.vT !== p.vT) { R.hero = Math.round(t); break; }
          R.prev[h.id] = h;
        }
      }
    } catch (e) { /* страница ещё строится */ }
    requestAnimationFrame(f);
  };
  requestAnimationFrame(f);
};

const puppeteer = (await import('puppeteer-core')).default;
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 180000,
  args: ['--use-angle=' + (opt.angle || 'metal'), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--autoplay-policy=no-user-gesture-required'] });
guard(browser, 'speed');
const runs = [];
try {
  for (let run = 0; run < RUNS; run++) {
    const ctx = await browser.createBrowserContext();     // свой пустой кэш на каждый прогон
    const raw = await ctx.newPage();
    await raw.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1');
    await raw.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
    let ts0 = null; const req = {};
    // сеть страницы и сеть воркера подготовки (он сам качает файлы кадра; сессия страницы его запросов не видит) — одинаково замедлены
    const net = async (cdp, who) => {
      cdp.on('Network.requestWillBeSent', (e) => { if (ts0 === null) ts0 = e.timestamp; req[who + e.requestId] = { url: e.request.url.replace(origin, '').split('?')[0], who, start: Math.round((e.timestamp - ts0) * 1000), end: null, bytes: 0 }; });
      cdp.on('Network.dataReceived', (e) => { const q = req[who + e.requestId]; if (q && ts0 !== null) { q.bytes += e.encodedDataLength; (q.chunks = q.chunks || []).push([Math.round((e.timestamp - ts0) * 1000), e.encodedDataLength]); } });
      cdp.on('Network.loadingFinished', (e) => { const q = req[who + e.requestId]; if (q && ts0 !== null) { q.end = Math.round((e.timestamp - ts0) * 1000); q.total = e.encodedDataLength; } });
      await cdp.send('Network.enable');
      await cdp.send('Network.setCacheDisabled', { cacheDisabled: !CACHE });
      if (NET === 'fast4g') await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 165, downloadThroughput: 9e6 / 8 * 0.9, uploadThroughput: 1.5e6 / 8 * 0.9 });
    };
    const cdp = await raw.target().createCDPSession();
    await net(cdp, 'p');
    let nw = 0;
    raw.on('workercreated', (w) => { try { net(w.client, 'w' + (++nw)).catch(() => {}); } catch (e) { /* без сети воркера */ } });
    if (CPU > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU });
    await raw.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'no-preference' }]);
    const errs = [];
    raw.on('pageerror', (e) => errs.push(String(e).slice(0, 200)));
    await raw.evaluateOnNewDocument(REC);
    const url = origin + '/' + page_ + '/' + (opt.query ? '?' + opt.query : '');
    raw.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch(() => {});
    for (let k = 0; k < 300; k++) { const u = await raw.evaluate(() => location.href).catch(() => ''); if (u.startsWith(origin)) break; await sleep(10); }
    const pnow = () => raw.evaluate(() => performance.now()).catch(() => 0);
    const taps = [];
    const waitTo = async (ms) => { for (let k = 0; k < 2000; k++) { if (await pnow() >= ms) return; await sleep(50); } };
    await waitTo(STEP);
    for (let i = 0; i < WALK; i++) {
      const pos = await raw.evaluate(() => { const b = document.querySelector('.nav-arr.nav-r'); if (b) { const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; } return [innerWidth - 26, innerHeight / 2]; }).catch(() => [364, 422]);
      taps.push(Math.round(await pnow()));
      await raw.touchscreen.tap(pos[0], pos[1]);
      await waitTo(STEP * (i + 2));
    }
    const R = await raw.evaluate(() => { const R = window.__sp; return { draw: R.draw, first: R.first, all: R.all, hero: R.hero, frame: window.__e2 && window.__e2.state().frame,
      intro: window.__intro ? window.__intro.t : null, worker: R.w.slice(0, 40), dcl: Math.round(performance.getEntriesByType('navigation')[0].domContentLoadedEventStart) }; }).catch(() => ({}));
    await raw.close().catch(() => {}); await ctx.close().catch(() => {});
    // часы страницы и часы сети почти совпадают (navigationStart ≈ первый запрос): разница — в пределах десятков мс
    const files = Object.values(req).map((q) => {
      const tot = q.total || q.bytes;
      const by4 = q.chunks ? q.chunks.filter((c) => c[0] <= 4000).reduce((s, c) => s + c[1], 0) : (q.end != null && q.end <= 4000 ? tot : 0);
      return { url: q.url, who: q.who, start: q.start, end: q.end, bytes: tot, by4: Math.min(by4, tot) };
    });
    const sum = (k) => files.reduce((s, f) => s + (f[k] || 0), 0);
    runs.push({ marks: R, taps, errors: errs, bytes4s: sum('by4'), bytesAll: sum('bytes'), files });
  }
} catch (e) {
  console.error('сбой прогона: ' + String(e && e.stack || e).slice(0, 400));
  await browser.close().catch(() => {}); srv.close(); process.exit(2);
}
await browser.close().catch(() => {});
srv.close();
const med = (a) => { const s = a.filter((x) => x != null).sort((x, y) => x - y); return s.length ? s[Math.floor((s.length - 1) / 2)] : null; };
const sumUp = { page: page_, cache: CACHE, cpu: CPU, net: NET, walk: WALK, step: STEP, runs: RUNS,
  draw: med(runs.map((r) => r.marks.draw)), first: med(runs.map((r) => r.marks.first)), hero: med(runs.map((r) => r.marks.hero)),
  bytes4s: med(runs.map((r) => r.bytes4s)), bytesAll: med(runs.map((r) => r.bytesAll)) };
fs.writeFileSync(path.join(out, 'speed.json'), JSON.stringify({ summary: sumUp, runs }, null, 1));
const r0 = runs[0], kb = (b) => (b / 1024).toFixed(0), s = (ms) => ms == null ? '—' : (ms / 1000).toFixed(2);
const md = ['# Замер ' + page_ + ' (Chrome 390×844, ' + NET + ', CPU ×' + CPU + ', кэш ' + (CACHE ? 'браузера (пустой)' : 'выключен, как DevTools') + ', проход ' + (WALK + 1) + ' кадра по ' + STEP / 1000 + ' с)', '',
  `рисунок виден ${s(sumUp.draw)} с · первый кадр движка ${s(sumUp.first)} с · герой двигается ${s(sumUp.hero)} с · за 4 с ${(sumUp.bytes4s / 1048576).toFixed(2)} МБ · весь проход ${(sumUp.bytesAll / 1048576).toFixed(2)} МБ (медиана ${RUNS})`,
  'касания (прогон 1): ' + r0.taps.map(s).join(', ') + ' с · DOMContentLoaded ' + s(r0.marks.dcl) + ' с · приветствие ' + JSON.stringify(r0.marks.intro) + (r0.errors.length ? ' · ошибки: ' + r0.errors.join(' | ') : ''), '',
  '| файл | кто | КБ | до 4 с, КБ | начало, с | конец, с |', '|---|---|---|---|---|---|',
  ...r0.files.filter((f) => f.bytes > 0).sort((a, b) => b.bytes - a.bytes).map((f) => `| ${f.url.replace(/^\/beta\/(tests\/[^/]+\/)?/, '')} | ${f.who === 'p' ? 'стр.' : 'воркер'} | ${kb(f.bytes)} | ${kb(f.by4)} | ${s(f.start)} | ${s(f.end)} |`)];
fs.writeFileSync(path.join(out, 'speed.md'), md.join('\n') + '\n');
console.log(JSON.stringify(sumUp));
