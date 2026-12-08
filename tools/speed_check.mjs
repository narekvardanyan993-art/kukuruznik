#!/usr/bin/env node
// Ночная проверка скорости сайта на телефоне. Только чтение: сайт не меняется, ничего не публикуется, ИИ не нужен.
// Эмуляция iPhone 13 (390×844, касание), медленная 4G (как в Lighthouse: 1,6 Мбит/с вниз, 0,75 вверх, 150 мс), процессор ×4, кэш выключен.
// Страницы: главная; каждое живое здание (находятся по ссылкам с главной: папка, где есть id="stage"); бета Погоса на e2.
// Меряем: первый кадр рисунка (e2 — data-e2="first"; у e1 такого признака нет, берём LCP — самый крупный элемент),
//   полная загрузка (e2 — data-e2="all", иначе событие load + тишина сети 1,5 с), вес страницы (байты по сети), самые тяжёлые файлы.
// Пишет report/speed/ГГГГ-ММ-ДД.md и .json; сравнивает с последним более ранним .json.
// «⚠» вверху отчёта: первый кадр > 3 с или медленнее на 20 % против прошлого замера (первый кадр или полная загрузка).
//
//   node tools/speed_check.mjs [--base https://chka.am] [--runs 3] [--only slug,slug] [--out report/speed]
// Код выхода: 0 — отчёт записан (⚠ не ошибка), 2 — не смогли отработать.
import puppeteer, { KnownDevices } from 'puppeteer';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const arg = (n, d) => { const i = argv.indexOf('--' + n); return i >= 0 && argv[i + 1] ? argv[i + 1] : d; };
const BASE = arg('base', 'https://chka.am').replace(/\/$/, '');
const RUNS = Math.max(1, +arg('runs', 3));
const ONLY = arg('only', '') ? arg('only', '').split(',') : null;
const OUT = path.resolve(ROOT, arg('out', 'report/speed'));
const BETA = ['beta/tests/pogos-petros-e2/', 'Погос (бета e2)'];
const NOT_BUILDINGS = new Set(['beta', 'buy', 't', 'i', 'f', 'pay', 'thanks', 'shop', 'y', 'p', 'w', 'assets', 'engine', 'e2']);
const FIRST_LIMIT_MS = 3000, SLOWER = 0.20, IDLE_MS = 1500, CAP_MS = 120000;
const NET = { offline: false, latency: 150, downloadThroughput: 1638400 / 8, uploadThroughput: 750 * 1024 / 8 };

const today = new Date();
const pad = (n) => String(n).padStart(2, '0');
const DATE = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const median = (a) => { const s = a.filter((x) => x != null).sort((x, y) => x - y); return s.length ? s[Math.floor((s.length - 1) / 2)] : null; };
const sec = (ms) => ms == null ? '—' : (ms / 1000).toFixed(1) + ' с';
const mb = (b) => b == null ? '—' : (b / 1048576).toFixed(2) + ' МБ';

async function getText(url) {
  const r = await fetch(url, { redirect: 'follow', headers: { 'user-agent': 'chka-speed-check' } });
  return { status: r.status, text: r.ok ? await r.text() : '' };
}

// Живые здания: ссылки-папки с главной, внутри которых страница с просмотрщиком (id="stage").
async function discoverBuildings() {
  const home = await getText(BASE + '/');
  if (home.status !== 200) throw new Error('главная не открылась: HTTP ' + home.status);
  const slugs = [...new Set([...home.text.matchAll(/href="(?:https:\/\/chka\.am)?\/?([a-z0-9-]+)\/?(?:[?#][^"]*)?"/gi)].map((m) => m[1].toLowerCase()))]
    .filter((s) => !NOT_BUILDINGS.has(s));
  const found = [];
  for (const s of slugs) {
    try { const r = await getText(`${BASE}/${s}/`); if (r.status === 200 && /id=["']stage["']/.test(r.text)) found.push(s); } catch { /* пропуск */ }
  }
  return found;
}

async function measureOnce(browser, url) {
  const page = await browser.newPage();
  const res = { first: null, full: null, bytes: 0, files: [], errors: [], firstKind: null };
  try {
    await page.emulate(KnownDevices['iPhone 13']);
    await page.setCacheEnabled(false);
    const cdp = await page.createCDPSession();
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', NET);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
    const reqs = new Map();
    let lastNet = Date.now(), inflight = 0;
    cdp.on('Network.requestWillBeSent', (e) => { inflight++; lastNet = Date.now(); reqs.set(e.requestId, { url: e.request.url, bytes: 0, status: 0 }); });
    cdp.on('Network.dataReceived', () => { lastNet = Date.now(); });
    cdp.on('Network.responseReceived', (e) => { const r = reqs.get(e.requestId); if (r) r.status = e.response.status; });
    cdp.on('Network.loadingFinished', (e) => { inflight = Math.max(0, inflight - 1); lastNet = Date.now(); const r = reqs.get(e.requestId); if (r) r.bytes = e.encodedDataLength || 0; });
    cdp.on('Network.loadingFailed', (e) => { inflight = Math.max(0, inflight - 1); lastNet = Date.now(); const r = reqs.get(e.requestId); if (r) { r.failed = true; } });
    page.on('pageerror', (e) => res.errors.push(String(e.message || e).slice(0, 120)));
    // наблюдатели ставим до любых скриптов страницы
    await page.evaluateOnNewDocument(() => {
      window.__sp = { lcp: null, first: null, all: null, e2: false };
      try { new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__sp.lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true }); } catch (e) { /* нет LCP */ }
      const mark = () => {
        const de = document.documentElement;
        if (!de) return;
        const S = window.__sp, now = performance.now();
        const st = de.getAttribute('data-e2');
        if (st) S.e2 = true;
        if ((st === 'first' || st === 'all') && S.first == null) S.first = now;
        if (st === 'all' && S.all == null) S.all = now;
        // e1: просмотрщик со #stage; первый кадр — #stage потерял класс loading, все кадры — data-loaded="all"
        const stg = document.getElementById('stage');
        if (stg && !S.e2) {
          S.e1 = true;
          if (stg.classList.contains('loading')) S.sawLoading = true;
          else if (S.sawLoading && S.first == null) S.first = now;
          if (de.getAttribute('data-loaded') === 'all' && S.all == null) S.all = now;
        }
      };
      // documentElement в начале документа ещё нет — наблюдаем сам документ целиком и дополнительно опрашиваем (25 мс)
      new MutationObserver(mark).observe(document, { attributes: true, childList: true, subtree: true, attributeFilter: ['data-e2', 'data-loaded', 'class'] });
      setInterval(mark, 25);
      mark();
    });
    const t0 = Date.now();
    await page.goto(url, { waitUntil: 'load', timeout: CAP_MS }).catch((e) => res.errors.push('goto: ' + String(e.message).slice(0, 80)));
    const loadAt = Date.now() - t0;
    // страница e2 — по подключённому движку (/e/e2.x.y/); под нагрузкой data-e2 появляется поздно, а сеть уже затихла
    const isE2 = await page.evaluate(() => !!document.querySelector('script[src*="/e/e2."], script[src*="e2/"]')).catch(() => false);
    // ждём конца загрузки: e2 — «all»; иначе тишина сети IDLE_MS
    for (;;) {
      const sp = await page.evaluate(() => window.__sp).catch(() => null);
      if (sp && isE2) sp.e2 = true;
      const el = Date.now() - t0;
      const viewer = sp && (sp.e2 || sp.e1);
      if (viewer && sp.all != null) { res.full = Math.round(sp.all); break; }
      // висящие запросы (потоки, метрики) не считаем: важно, что новых данных нет IDLE_MS (только у страниц без просмотрщика)
      if (!viewer && Date.now() - lastNet > IDLE_MS && el >= loadAt) { res.full = Math.round(Math.max(loadAt, lastNet - t0)); break; }
      if (el > CAP_MS) { res.full = null; res.errors.push('полная загрузка дольше ' + CAP_MS / 1000 + ' с'); break; }
      await sleep(200);
    }
    const sp = await page.evaluate(() => window.__sp).catch(() => null);
    if (sp && isE2) sp.e2 = true;
    if (argv.includes('--debug')) console.error('  sp=' + JSON.stringify(sp));
    if (sp) {
      if ((sp.e2 || sp.e1) && sp.first != null) { res.first = Math.round(sp.first); res.firstKind = sp.e2 ? 'e2' : 'e1'; }
      else if (sp.lcp != null) { res.first = Math.round(sp.lcp); res.firstKind = 'LCP'; }
    }
    const all = [...reqs.values()].filter((r) => r.bytes > 0 || r.status);
    res.status = all[0] ? all[0].status : 0;   // первый запрос — сама страница
    const list = all.slice();
    res.bytes = list.reduce((s, r) => s + r.bytes, 0);
    res.files = list.sort((a, b) => b.bytes - a.bytes).slice(0, 5).map((r) => ({ url: r.url.replace(BASE, '') || r.url, bytes: r.bytes }));
    res.bad = list.filter((r) => r.status >= 400).map((r) => r.status + ' ' + r.url.replace(BASE, ''));
  } finally { await page.close().catch(() => {}); }
  return res;
}

async function measure(browser, url) {
  const runs = [];
  for (let i = 0; i < RUNS; i++) {
    const r = await measureOnce(browser, url);
    console.error(`  ${url} прогон ${i + 1}/${RUNS}: кадр ${sec(r.first)}, загрузка ${sec(r.full)}, ${mb(r.bytes)}`);
    runs.push(r);
  }
  const pick = runs.slice().sort((a, b) => (a.full ?? 1e12) - (b.full ?? 1e12))[Math.floor((runs.length - 1) / 2)];
  return {
    first: median(runs.map((r) => r.first)), full: median(runs.map((r) => r.full)), bytes: median(runs.map((r) => r.bytes)),
    firstKind: pick.firstKind, files: pick.files, bad: pick.bad || [], errors: [...new Set(runs.flatMap((r) => r.errors))], status: pick.status, runs: runs.length
  };
}

function previousData() {
  if (!fs.existsSync(OUT)) return null;
  const f = fs.readdirSync(OUT).filter((n) => /^\d{4}-\d\d-\d\d\.json$/.test(n) && n < DATE + '.json').sort().pop();
  return f ? { date: f.slice(0, 10), data: JSON.parse(fs.readFileSync(path.join(OUT, f), 'utf8')) } : null;
}

function delta(now, was) {
  if (now == null || was == null || was === 0) return { txt: '—', slow: false };
  const d = (now - was) / was;
  return { txt: (d >= 0 ? '+' : '') + Math.round(d * 100) + ' %', slow: d >= SLOWER };
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const targets = [{ id: 'home', title: 'Главная', url: BASE + '/' }];
  let discoverErr = null;
  try { for (const s of await discoverBuildings()) targets.push({ id: s, title: 'Здание: ' + s, url: `${BASE}/${s}/` }); } catch (e) { discoverErr = String(e.message || e); }
  targets.push({ id: 'beta-pogos', title: BETA[1], url: `${BASE}/${BETA[0]}` });
  const list = ONLY ? targets.filter((t) => ONLY.includes(t.id)) : targets;

  const browser = await puppeteer.launch({ headless: true, args: ['--no-sandbox'] });
  const results = {};
  try { for (const t of list) { try { results[t.id] = { title: t.title, url: t.url, ...(await measure(browser, t.url)) }; } catch (e) { results[t.id] = { title: t.title, url: t.url, error: String(e.message || e).slice(0, 160) }; } } }
  finally { await browser.close().catch(() => {}); }

  const prev = previousData();
  const warns = [];
  const rows = [], details = [];
  for (const [id, r] of Object.entries(results)) {
    if (r.error) { warns.push(`${r.title}: замер не удался — ${r.error}`); rows.push(`| ${r.title} | ошибка | | | | |`); continue; }
    const p = prev && prev.data.results && prev.data.results[id];
    const dF = delta(r.first, p && p.first), dL = delta(r.full, p && p.full);
    if (r.first != null && r.first > FIRST_LIMIT_MS) warns.push(`${r.title}: первый кадр ${sec(r.first)} (> 3 с)`);
    if (r.first == null) warns.push(`${r.title}: первый кадр не определён`);
    if (r.status && r.status >= 400) warns.push(`${r.title}: HTTP ${r.status}`);
    if (dF.slow) warns.push(`${r.title}: первый кадр медленнее на ${dF.txt} (${sec(p.first)} → ${sec(r.first)})`);
    if (dL.slow) warns.push(`${r.title}: полная загрузка медленнее на ${dL.txt} (${sec(p.full)} → ${sec(r.full)})`);
    rows.push(`| ${r.title} | ${sec(r.first)}${r.firstKind === 'LCP' ? ' (LCP)' : ''} | ${sec(r.full)} | ${mb(r.bytes)} | ${prev ? `${dF.txt} / ${dL.txt}` : 'нет вчерашнего'} | ${r.status || '—'} |`);
    details.push(`### ${r.title}\n${r.url}` + (r.errors.length ? `\nОшибки: ${r.errors.join('; ')}` : '') + (r.bad.length ? `\nНе загрузилось: ${r.bad.slice(0, 5).join('; ')}` : '') + '\n' + r.files.map((f) => `- ${mb(f.bytes)} — ${f.url.slice(0, 110)}`).join('\n'));
  }
  if (discoverErr) warns.push('список зданий не получен: ' + discoverErr);

  const head = warns.length ? warns.map((w) => '⚠ ' + w).join('\n') + '\n\n' : '';
  const md = `${head}# Скорость сайта на телефоне — ${DATE}\n\n` +
    `iPhone 13 (390×844), медленная 4G (1,6 Мбит/с, 150 мс), процессор ×4, кэш выключен; медиана из ${RUNS} прогонов. База: ${BASE}.\n` +
    `Первый кадр: e2 — data-e2="first"; e1 — #stage потерял класс loading; главная — LCP. Полная загрузка: e2 — data-e2="all"; e1 — data-loaded="all"; главная — тишина сети ${IDLE_MS / 1000} с.\n` +
    `Сравнение: ${prev ? prev.date : 'нет прошлого замера'}. Порог: первый кадр > 3 с или медленнее на 20 %.\n\n` +
    `| Страница | Первый кадр | Полная загрузка | Вес | Против ${prev ? prev.date : 'вчера'} (кадр / загрузка) | HTTP |\n|---|---|---|---|---|---|\n${rows.join('\n')}\n\n## Самые тяжёлые файлы\n\n${details.join('\n\n')}\n`;
  fs.writeFileSync(path.join(OUT, DATE + '.md'), md);
  fs.writeFileSync(path.join(OUT, DATE + '.json'), JSON.stringify({ date: DATE, base: BASE, runs: RUNS, results }, null, 1));
  console.log(path.join(OUT, DATE + '.md'), warns.length ? `(⚠ ${warns.length})` : '(без ⚠)');
}

main().catch((e) => { console.error(e); process.exit(2); });
