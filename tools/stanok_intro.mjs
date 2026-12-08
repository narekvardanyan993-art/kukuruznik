#!/usr/bin/env node
// stanok_intro — приветствие вместо загрузки (e2.0.83, единственное: часы + знаки «chka.am» → карандаш → акварель; ?intro= убрано; прежняя загрузка — ?wl=1): снимки, замеры, ролики.
//   node tools/stanok_intro.mjs --site DIR --page PAGE --out DIR --chrome PATH --mode shots|timing|video [--fps 60] [--v 1,2,3,4]
// shots:  ?introrec=1 (всё на паузе, __intro.seek(мс) ставит миг) — iPhone 390×844, ru и hy, первый заход: 4 мига (25 %, 60 %, 100 % действия,
//         середина ухода) → OUT/V<n>-<lang>-<k>.png. Проверки: экран приветствия есть и в экране; язык текста = язык страницы (у «Часов» —
//         «Բարի գալուստ» / «Добро пожаловать»); к концу ухода экран прозрачен; анимации двигают только transform / opacity / filter (видеокарта →
//         60 к/с, пока главный поток занят сценой); нет ошибок JS.
// timing: настоящие часы и видеокарта Мака (Metal; в облаке — swiftshader, там главный поток после первого кадра занят ~1 с и замер хуже iPhone), сеть «быстрый 4G» (40 мс, 12 Мбит/с), без кэша: первый заход (пустой localStorage), повторный (тот же профиль),
//         касание на 300 мс. Замер: первый кадр (data-e2=first), начало действия (__intro.t.go), конец действия, экран ушёл (data-intro=gone) → OUT/timing.json.
//         Проверки: первый заход ≥ 1 с; e2.0.87 (Нарек 08.12 20:30 «всё очень быстро»): длительность первого захода от начала действия до ухода 4,5–5,1 с,
//         если кадр пришёл раньше конца действия; e2.0.87 (Нарек 09.12 00:30 «после обновления приветствия нет»): обновление той же вкладки (sessionStorage) —
//         короткое, но видимое: часы и «chka.am» есть, 1,3–1,9 с от начала действия; новая вкладка того же профиля — снова полное; касание — ушёл ≤ кадр + 0,7 с;
//         без параметра ?intro — экрана приветствия нет (прежняя загрузка).
// wk:     WebKit (Playwright, телефон iPhone 15 — движок Safari), e2.0.87, Нарек 09.12 00:30: новый заход — полное; обновление той же вкладки — короткое с часами и
//         «chka.am»; вкладку закрыть и открыть новую (тот же профиль) — снова полное; касание — сразу к сцене. Длительность — по часам страницы (что видит зритель).
// video:  ?introrec=1, кадры по 1/fps → OUT/V<n>-<first|repeat>/f0000.png… (mp4 и compare.mp4 2×2 собирает stanok.py intro).
// Код выхода 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site || '.'), page_ = (opt.page || '').replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), MODE = opt.mode || 'shots';
const FPS = +(opt.fps || 60), VS = (opt.v || '1').split(',').map(Number), VIEW = { width: 390, height: 844 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.css': 'text/css' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream';
  r.writeHead(200, { 'Content-Type': type, 'Content-Length': st.size, 'Cache-Control': 'no-store', 'Access-Control-Allow-Origin': '*' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000,
  args: ['--use-angle=' + (opt.angle || (MODE === 'timing' && process.platform === 'darwin' ? 'metal' : 'swiftshader')), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'] });
guard(browser, 'INTRO');
const res = { mode: MODE, problems: [], m: {} };
const bad = (t) => res.problems.push(t);
const WELCOME = { hy: 'Բարի գալուստ', ru: 'Добро пожаловать', en: 'Welcome' };
const NAMES = { 1: 'Часы + буквы → карандаш → акварель' };

// следит за моментами в самой странице (по её часам): первый кадр, приветствие ушло
const WATCH = () => {     // documentElement ещё может не быть — опрос каждые 8 мс по часам страницы
  window.__im = {};
  const id = setInterval(() => {
    const d = document.documentElement; if (!d) return;
    const s = d.getAttribute('data-e2'), g = d.getAttribute('data-intro');
    if ((s === 'first' || s === 'all') && window.__im.first == null) {     // первый кадр пришёл; paint — первый кадр экрана после него (главный поток снова свободен)
      window.__im.first = performance.now(); requestAnimationFrame(() => { window.__im.paint = performance.now(); });
    }
    if (g === 'gone' && window.__im.gone == null) window.__im.gone = performance.now();
    const ir = document.getElementById('intro');     // что было на экране приветствия (после ухода его уже нет): часы, строка
    if (ir && window.__im.row == null) { const r = [...ir.querySelectorAll('.w1 .sl > i')].map((e) => e.textContent).join(''); if (r) { window.__im.row = r; window.__im.clock = !!ir.querySelector('.clk'); } }
    if (window.__im.first != null && window.__im.gone != null) clearInterval(id);
  }, 8);
};

async function open(ctx, query, { rec = false, net = false } = {}) {
  const page = await ctx.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200))); page.__errs = errs;
  await page.setViewport(Object.assign({ deviceScaleFactor: 2, isMobile: true, hasTouch: true }, VIEW));
  await page.evaluateOnNewDocument(WATCH);
  if (net) {
    const cdp = await page.createCDPSession();
    await cdp.send('Network.enable');
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 40, downloadThroughput: 12e6 / 8, uploadThroughput: 4e6 / 8 });
  }
  await page.goto(`${origin}/${page_}/?perf=0${query}`, { waitUntil: 'domcontentloaded', timeout: 120000 });
  if (rec) {
    for (let i = 0; i < 960; i++) {
      const s = await page.evaluate(() => [document.documentElement.getAttribute('data-e2'), !!(window.__intro && window.__intro.ready())]).catch(() => [null, false]);
      if (s[0] === 'all' && s[1]) break;
      if (s[0] === 'error' || i === 959) throw new Error('страница не загрузилась (' + s[0] + ')');
      await sleep(250);
    }
    await sleep(400);     // сцена дорисовала первый кадр под приветствием
  }
  return page;
}

// какие свойства двигают анимации приветствия (60 к/с: только то, что считает видеокарта)
const PROPS = () => {
  const ok = new Set(['transform', 'opacity', 'filter', 'offset', 'easing', 'composite', 'computedOffset']), badp = new Set();
  const root = document.getElementById('intro');
  document.getAnimations().forEach((a) => {
    const t = a.effect && a.effect.target;
    if (!t || !root || !(t === root || root.contains(t))) return;
    a.effect.getKeyframes().forEach((k) => Object.keys(k).forEach((p) => { if (!ok.has(p)) badp.add(p); }));
  });
  return [...badp];
};

if (MODE === 'shots') {
  const ctx = await browser.createBrowserContext();
  for (const v of VS) for (const lang of ['ru', 'hy']) {
    const page = await open(ctx, `&introrec=1&introfirst=1&lang=${lang}`, { rec: true });
    const info = await page.evaluate(() => ({ act: window.__intro.act(), total: window.__intro.total(), lang: window.__intro.lang, props: [] }));
    info.props = await page.evaluate(PROPS);
    if (info.props.length) bad(`V${v} ${lang}: анимация двигает не только transform/opacity/filter: ${info.props.join(', ')}`);
    if (info.lang !== lang) bad(`V${v}: язык приветствия ${info.lang}, а страницы ${lang}`);
    const marks = (await page.evaluate(() => window.__intro.marks && window.__intro.marks())) || [0.25, 0.5, 0.65, 0.85].map((k) => Math.round(info.act * k));     // часы и знаки · название и «Добро пожаловать» · карандаш · акварель по чуть-чуть (миги задаёт страница, e2.0.87)
    for (let k = 0; k < marks.length; k++) {
      await page.evaluate((t) => window.__intro.seek(t), marks[k]);
      await sleep(60);
      const g = await page.evaluate(() => { const r = document.getElementById('intro'); if (!r) return null; const b = r.getBoundingClientRect();
        return { x: b.left, y: b.top, w: b.width, h: b.height, op: +getComputedStyle(r).opacity, text: r.innerText.replace(/\s+/g, ' ').trim() }; });
      if (!g) { bad(`V${v} ${lang}: нет экрана приветствия`); break; }
      if (k === 0 && !(await page.evaluate(() => document.getElementById('intro').classList.contains('wl')))) bad(`V${v} ${lang}: у экрана приветствия нет класса wl (его ждут плашка кадра и прежние проверки)`);
      if (k === 0 && (g.x !== 0 || g.y !== 0 || g.w !== VIEW.width || g.h !== VIEW.height)) bad(`V${v} ${lang}: экран приветствия не во весь экран (${g.w}×${g.h})`);
      if (k === 1) {
        g.text = await page.evaluate(() => document.getElementById('intro').textContent.replace(/\s+/g, ' '));     // textContent: CSS прописные не мешают
        if (g.text.indexOf(WELCOME[lang]) < 0) bad(`V${v} ${lang}: нет «${WELCOME[lang]}» (текст: ${g.text.slice(0, 60)})`);
        for (const o of Object.keys(WELCOME)) if (o !== lang && g.text.indexOf(WELCOME[o]) >= 0) bad(`V${v} ${lang}: приветствие на чужом языке ${o}`);
        const row = await page.evaluate(() => [...document.querySelectorAll('#intro .w1 .sl > i')].map((e) => e.textContent).join(''));
        if (row !== 'chka.am') bad(`V${v} ${lang}: название «${row}», а нужно «chka.am» (только латиницей)`);
        if (/Չկա/.test(await page.evaluate(() => [...document.querySelectorAll('#intro .w1 .sl > i, #intro .hi')].map((e) => e.textContent).join('')))) bad(`V${v} ${lang}: в приветствии есть «Չկա»`);
      }
      if (k === 2) {     // карандаш: рисунок здания виден, цветной кадр ещё нет
        const o = await page.evaluate(() => ({ g: +getComputedStyle(document.querySelector('#intro .g2')).opacity, c: +getComputedStyle(document.querySelector('#intro .c')).opacity }));
        if (o.g < 0.6) bad(`V${v} ${lang}: на «карандаше» линия здания почти не видна (${o.g.toFixed(2)})`);
        if (o.c > 0.35) bad(`V${v} ${lang}: на «карандаше» цвет уже проступил (${o.c.toFixed(2)})`);
      }
      await page.screenshot({ path: path.join(out, `V${v}-${lang}-${k + 1}.png`) });
    }
    await page.evaluate((t) => window.__intro.seek(t + 5), info.total);
    const end = await page.evaluate(() => +getComputedStyle(document.getElementById('intro')).opacity);
    if (end > 0.01) bad(`V${v} ${lang}: к концу ухода экран приветствия не прозрачен (${end})`);
    if (page.__errs.length) bad(`V${v} ${lang}: ошибки JS: ${page.__errs.join(' | ')}`);
    res.m[`V${v}-${lang}`] = { act_ms: info.act, total_ms: info.total, shots_ms: marks };
    await page.close();
  }
  await ctx.close();
}

if (MODE === 'timing') {
  const one = async (ctx, q, tap, again) => {     // again — та же вкладка, обновление страницы
    let page;
    if (again) { page = again; await page.reload({ waitUntil: 'domcontentloaded', timeout: 120000 }); } else page = await open(ctx, q, { net: true });
    if (tap) { await sleep(300); await page.touchscreen.tap(VIEW.width / 2, VIEW.height / 2).catch(() => {}); }
    let m = null;
    for (let i = 0; i < 240; i++) {
      m = await page.evaluate(() => ({ first: window.__im.first, paint: window.__im.paint, gone: window.__im.gone, has: !!window.__intro, act: window.__intro ? window.__intro.act() : null,
        short: window.__intro ? window.__intro.short : null, mode: window.__intro ? window.__intro.mode : null, clock: !!window.__im.clock,
        row: window.__im.row || '', nav: performance.timing.navigationStart, t: window.__intro ? Object.assign({}, window.__intro.t) : null, intro: document.documentElement.getAttribute('data-intro') })).catch(() => null);
      if (m && m.first != null && (m.gone != null || !m.has)) break;
      await sleep(100);
    }
    m.errs = page.__errs.slice(); page.__errs.length = 0;
    if (!tap && !again) return Object.assign(m, { page });
    await page.close();
    for (const k of ['first', 'paint', 'gone']) if (m[k] != null) m[k] = Math.round(m[k]);
    return m;
  };
  for (const v of VS) {
    const ctx = await browser.createBrowserContext();
    const a = await one(ctx, `&lang=ru`), b = await one(ctx, '', false, a.page);     // b — обновление той же вкладки
    delete a.page;
    const d = await one(ctx, `&lang=ru`); d.page.close(); delete d.page;           // d — новая вкладка того же профиля: снова полное
    const ctx2 = await browser.createBrowserContext();
    const c = await one(ctx2, `&lang=ru`, true);
    await ctx.close(); await ctx2.close();
    res.m['V' + v] = { first: a, reload: b, newtab: d, tap: c };
    const tag = `V${v} «${NAMES[v]}»`;
    if (a.gone == null) bad(`${tag}: первый заход — приветствие не ушло`);
    else {
      if (a.short) bad(`${tag}: первый заход показан короткой версией`);
      if (a.gone < 1000) bad(`${tag}: первый заход короче 1 с (${a.gone} мс)`);
      if (a.t && a.t.go != null) {
        a.dur = (a.t.start != null && a.t.lv != null ? a.t.start + a.t.lv : a.gone) - a.t.go;     // что видит зритель: конец угасания по часам анимаций (gone — снятие узла, оно ждёт главный поток)
        if (a.first <= a.t.go + a.act && (a.dur < 4500 || a.dur > 5100)) bad(`${tag}: первый заход идёт ${a.dur} мс от начала действия, нужно 4,5–5,1 с (кадр пришёл на ${a.first} мс)`);
      } else bad(`${tag}: страница не отдала начало действия (__intro.t.go)`);
      if (a.gone < a.first) bad(`${tag}: приветствие ушло раньше первого кадра`);
    }
    if (b.gone == null) bad(`${tag}: повторный заход — приветствие не ушло`);
    else {
      if (b.mode !== 'short') bad(`${tag}: обновление вкладки — не короткая версия (${b.mode})`);
      if (!b.clock || b.row !== 'chka.am') bad(`${tag}: обновление вкладки — нет часов или «chka.am» (${b.row})`);
      if (b.t && b.t.go != null) {
        b.dur = (b.t.start != null && b.t.lv != null ? b.t.start + b.t.lv : b.gone) - b.t.go;
        if (b.first <= b.t.go + b.act && (b.dur < 1300 || b.dur > 1900)) bad(`${tag}: обновление вкладки — приветствие идёт ${b.dur} мс от начала действия, нужно 1,3–1,9 с`);
      } else bad(`${tag}: обновление — страница не отдала начало действия (__intro.t.go)`);
    }
    if (d.mode !== 'full') bad(`${tag}: новая вкладка того же профиля — не полное приветствие (${d.mode})`);
    if (c.gone == null) bad(`${tag}: касание — приветствие не ушло`);
    else if (c.gone > Math.max(c.first, 300) + 700) bad(`${tag}: касание на 300 мс — ушло только на ${c.gone} мс (кадр ${c.first} мс)`);
    for (const [n, x] of [['первый', a], ['обновление', b], ['новая вкладка', d], ['касание', c]]) if (x.errs.length) bad(`${tag} ${n}: ошибки JS: ${x.errs.join(' | ')}`);
  }
  const ctx = await browser.createBrowserContext();
  const p = await open(ctx, '&lang=ru&wl=1');
  await sleep(800);
  const none = await p.evaluate(() => ({ intro: !!document.getElementById('intro'), wl: !!document.querySelector('.wl') }));
  if (none.intro) bad('с ?wl=1 экран приветствия есть (должна быть прежняя загрузка)');
  if (!none.wl) bad('с ?wl=1 нет прежнего экрана загрузки');
  res.m.oldLoader = none;
  await ctx.close();
}

if (MODE === 'wk') {
  const { webkit } = await import('playwright-core');
  const wk = await webkit.launch({ headless: true });
  const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
  const ctx = await wk.newContext({ userAgent: UA, viewport: VIEW, deviceScaleFactor: 2, isMobile: true, hasTouch: true, serviceWorkers: 'block' });
  await ctx.addInitScript(WATCH);
  const url = `${origin}/${page_}/?perf=0&lang=ru`;
  const look = async (page, tap) => {
    if (tap) { await sleep(400); await page.touchscreen.tap(VIEW.width / 2, VIEW.height / 2).catch(() => {}); }
    let m = null;
    for (let i = 0; i < 300; i++) {
      m = await page.evaluate(() => ({ first: window.__im.first, gone: window.__im.gone, has: !!window.__intro, mode: window.__intro ? window.__intro.mode : null, act: window.__intro ? window.__intro.act() : null,
        t: window.__intro ? Object.assign({}, window.__intro.t) : null, row: window.__im.row || '', clock: !!window.__im.clock })).catch(() => null);
      if (m && m.first != null && (m.gone != null || !m.has)) break;
      await sleep(100);
    }
    if (m && m.t && m.t.go != null) m.dur = (m.t.start != null && m.t.lv != null ? m.t.start + m.t.lv : m.gone) - m.t.go;
    return m;
  };
  const errs = []; ctx.on('weberror', (e) => errs.push(String(e.error()).slice(0, 200)));
  const p1 = await ctx.newPage();
  await p1.goto(url, { waitUntil: 'domcontentloaded', timeout: 120000 });
  const a = await look(p1);
  await p1.reload({ waitUntil: 'domcontentloaded', timeout: 120000 });
  const b = await look(p1);
  await p1.close();                                                    // вкладку закрыли
  const p2 = await ctx.newPage();                                      // и открыли сайт заново
  await p2.goto(url, { waitUntil: 'domcontentloaded', timeout: 120000 });
  const d = await look(p2);
  await p2.reload({ waitUntil: 'domcontentloaded', timeout: 120000 });
  const e = await look(p2, true);                                     // обновление + касание
  await p2.close();
  res.m.webkit = { version: wk.version(), first: a, reload: b, reopen: d, tap: e };
  const tag = 'WebKit (iPhone 15)';
  for (const [n, x, want, lo, hi] of [['новый заход', a, 'full', 4500, 5100], ['обновление вкладки', b, 'short', 1300, 1900], ['закрыть и открыть вкладку', d, 'full', 4500, 5100]]) {
    if (!x || x.gone == null) { bad(`${tag} ${n}: приветствие не ушло`); continue; }
    if (x.mode !== want) bad(`${tag} ${n}: показано ${x.mode}, нужно ${want}`);
    if (!x.clock || x.row !== 'chka.am') bad(`${tag} ${n}: не видно часов и «chka.am» (${x.row})`);
    if (x.first <= x.t.go + x.act && (x.dur < lo || x.dur > hi)) bad(`${tag} ${n}: идёт ${x.dur} мс, нужно ${lo / 1000}–${hi / 1000} с`);
  }
  if (!e || e.gone == null) bad(`${tag} касание: приветствие не ушло`);
  else if (e.gone > Math.max(e.first, e.t.skip || 0) + 700) bad(`${tag} касание: ушло на ${e.gone} мс (кадр ${e.first}, касание ${e.t.skip})`);
  if (errs.length) bad(`${tag}: ошибки JS: ${errs.join(' | ')}`);
  await wk.close();
}

if (MODE === 'video') {
  const ctx = await browser.createBrowserContext();
  for (const v of VS) for (const kind of ['first', 'repeat']) {
    const page = await open(ctx, `&introrec=1&lang=${opt.lang || 'ru'}&${kind === 'first' ? 'introfirst' : 'introshort'}=1`, { rec: true });
    const total = await page.evaluate(() => window.__intro.total()), dir = path.join(out, `V${v}-${kind}`);
    fs.mkdirSync(dir, { recursive: true });
    for (const f of fs.readdirSync(dir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(dir, f), path.join(dir, 'old-' + f));
    const n = Math.ceil((total + 350) / 1000 * FPS) + Math.round(0.25 * FPS);     // 0,25 с до начала (тот же первый миг) и 0,35 с рисунка после
    for (let i = 0; i < n; i++) {
      const t = Math.max(0, (i - Math.round(0.25 * FPS)) * 1000 / FPS);
      await page.evaluate((x) => window.__intro.seek(x), t);
      await page.screenshot({ path: path.join(dir, 'f' + String(i).padStart(4, '0') + '.png') });
    }
    res.m[`V${v}-${kind}`] = { total_ms: total, frames: n };
    if (page.__errs.length) bad(`V${v} ${kind}: ошибки JS: ${page.__errs.join(' | ')}`);
    await page.close();
  }
  await ctx.close();
}

fs.writeFileSync(path.join(out, `intro-${MODE}.json`), JSON.stringify(res, null, 1));
console.log(`INTRO ${MODE}: ${res.problems.length ? 'КРАСНЫЙ\n  - ' + res.problems.join('\n  - ') : 'зелёный'}`);
await browser.close(); srv.close();
process.exit(res.problems.length ? 1 : 0);
