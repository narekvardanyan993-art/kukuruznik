#!/usr/bin/env node
// stanok_perf — замер скорости страницы e2 (docs/STANOK.md §5.3, П6): загрузка и «что сколько стоит» кадра в снег. Только на Маке, в настоящем Chrome с GPU.
//   node tools/stanok_perf.mjs --site DIR --page PAGE --out FILE.md --chrome PATH [--frame 0] [--wx snow] [--cpu 4,6] [--secs 4]
// 1) Загрузка (процессор ×4, сеть без ограничений): мс до data-e2=first (первый кадр на экране) и до data-e2=all; число и вес файлов к этим моментам.
// 2) Таблица «что сколько стоит»: телефон 390×844, dpr 2, ступень full зафиксирована (?perf=0), погода --wx на кадре --frame; fps по настоящим часам за --secs секунд
//    для замедления --cpu (по умолчанию 4 и 6) и для наборов выключателей (E2.off, как ?off=…): всё включено → без осадков → без героев → без неба → без ветра →
//    без огней → всё выключено (чистая сцена). Разница с «всё включено» — цена выключенной части.
// 3) То же на ступенях ?tier=lite и ?tier=min (G4: полная ≥ 50 fps на ×4, лёгкая ≥ 30 fps на ×6).
// Итог — markdown-таблица OUT; код выхода 1, если нарушен порог G4 (кадр A в снег: ×4 full ≥ 50 или ×6 lite ≥ 30). Время настоящее: виртуальных часов нет.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const FRAME = +(opt.frame || 0), WX = opt.wx || 'snow', CPUS = (opt.cpu || '4,6').split(',').map(Number), SECS = +(opt.secs || 4);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', rg = q.headers.range;
  if (rg) { const m = /bytes=(\d*)-(\d*)/.exec(rg), a = m[1] ? +m[1] : 0, b = m[2] ? Math.min(+m[2], st.size - 1) : st.size - 1; r.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': b - a + 1 }); fs.createReadStream(f, { start: a, end: b }).pipe(r); return; }
  r.writeHead(200, { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Content-Length': st.size, 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 600000, args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--enable-gpu', '--hide-scrollbars'] });
guard(browser, 'perf');
const rows = [], load = [], problems = [];
async function open(query, cpu) {
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const cdp = await page.createCDPSession(); await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
  let bytes = 0, files = 0; const marks = {};
  page.on('response', async (r) => { try { const b = await r.buffer(); bytes += b.length; files++; } catch (e) { /* ролики по Range — не считаем */ } });
  await page.evaluateOnNewDocument(() => { window.__m = {}; new MutationObserver(() => { const s = document.documentElement.getAttribute('data-e2'); if (s && !window.__m[s]) window.__m[s] = performance.now(); }).observe(document.documentElement, { attributes: true }); });
  await page.goto(`${origin}/${page_}/?${query}`, { waitUntil: 'load', timeout: 120000 });
  for (let i = 0; i < 600; i++) { const m = await page.evaluate(() => window.__m); if (m.first) marks.first = m.first; if (m.all) { marks.all = m.all; break; } await sleep(250); }
  return { page, marks, stat: () => ({ bytes, files }) };
}
const fps = (page, secs) => page.evaluate((s) => new Promise((res) => { let n = 0, worst = 0, t0 = performance.now(), last = t0; (function f(t) { n++; worst = Math.max(worst, t - last); last = t; if (t - t0 < s * 1000) requestAnimationFrame(f); else res({ fps: n * 1000 / (t - t0), worst }); })(t0); }), secs);
try {
  // 1) загрузка
  for (const cpu of CPUS) {
    const o = await open('perf=0', cpu);
    load.push({ cpu, first: Math.round(o.marks.first || 0), all: Math.round(o.marks.all || 0), mb: +(o.stat().bytes / 1048576).toFixed(1), files: o.stat().files });
    await o.page.close();
  }
  // 2) цена частей на ступени full и на lite/min
  const SETS = [['всё включено', []], ['без осадков', ['precip']], ['без героев', ['actors']], ['без неба (тени, облака)', ['sky', 'skymove', 'clouds', 'drift']], ['без ветра', ['wind']], ['без огней', ['lights']],
    ['чистая сцена (всё выключено)', ['precip', 'actors', 'sky', 'skymove', 'clouds', 'drift', 'wind', 'lights', 'rainbow']]];
  for (const tier of ['full', 'lite', 'min']) {
    for (const cpu of CPUS) {
      const o = await open(tier === 'full' ? 'perf=0' : 'tier=' + tier, cpu), p = o.page;
      await p.evaluate((i) => window.__e2.go(i), FRAME); await sleep(2500);
      await p.evaluate((w) => window.__e2.setWx(w), WX); await sleep(7000);       // снег успел лечь
      const T = await p.evaluate(() => window.__e2.state().tier);
      for (const [name, offs] of SETS) {
        if (tier !== 'full' && offs.length) continue;                              // на lite/min — только «всё включено»
        await p.evaluate((l) => { ['precip', 'actors', 'sky', 'skymove', 'clouds', 'drift', 'wind', 'lights', 'rainbow'].forEach((k) => window.__e2.off(k, l.includes(k))); }, offs);
        await sleep(600);
        const r = await fps(p, SECS);
        rows.push({ tier: T, cpu, name, fps: +r.fps.toFixed(1), worst: Math.round(r.worst) });
      }
      await p.close();
    }
  }
} catch (e) { problems.push('прогон упал: ' + String(e.message).slice(0, 300)); }
const get = (t, c) => (rows.find((r) => r.tier === t && r.cpu === c && r.name === 'всё включено') || {}).fps;
if (get('full', 4) !== undefined && get('full', 4) < 50) problems.push(`G4: ступень full ×4 — ${get('full', 4)} fps (< 50)`);
if (get('lite', 6) !== undefined && get('lite', 6) < 30) problems.push(`G4: ступень lite ×6 — ${get('lite', 6)} fps (< 30)`);
let md = `# perf: кадр ${FRAME + 1}, ${WX} — ${page_}\n\nChrome на Маке, 390×844, dpr 2, GPU. Движок: ${path.basename(site)}. fps по настоящим часам за ${SECS} с; «самый долгий» — худший кадр, мс.\n\n## Загрузка (сеть без ограничений)\n\n| процессор | до первого кадра, мс | до «всё», мс | МБ | файлов |\n|---|---|---|---|---|\n`;
load.forEach((l) => { md += `| ×${l.cpu} | ${l.first} | ${l.all} | ${l.mb} | ${l.files} |\n`; });
md += `\n## Что сколько стоит\n\n| ступень | процессор | набор | fps | самый долгий кадр |\n|---|---|---|---|---|\n`;
rows.forEach((r) => { md += `| ${r.tier} | ×${r.cpu} | ${r.name} | ${r.fps} | ${r.worst} |\n`; });
md += `\n## Итог\n\n${problems.length ? problems.map((p) => '- ' + p).join('\n') : 'пороги G4 соблюдены (full ×4 ≥ 50, lite ×6 ≥ 30)'}\n`;
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, md);
await browser.close(); srv.close();
console.log(md);
process.exit(problems.length ? 1 : 0);
