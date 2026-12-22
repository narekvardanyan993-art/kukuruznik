#!/usr/bin/env node
// Самопроверка обновления слоя точек-подсказок перед снимком (REFRESH_DOTS_SRC / refreshDots из tools/check_site_settle.mjs).
// Требование: контейнер #hotspots прячется и возвращается (инлайн-стиль display как был), число точек и их transform/классы не меняются,
// положение точки на экране остаётся тем же; страница без #hotspots — 0 и без ошибок (контроль: хук есть не везде).
// Запуск: node tools/test_check_site_dots.mjs
import { needPkg, launchOrSkip } from './testenv.mjs';
import { REFRESH_DOTS_SRC, refreshDots } from './check_site_settle.mjs';
const puppeteer = await needPkg('puppeteer');
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const HTML = encodeURIComponent('<body style="margin:0"><div id="hotspots" style="position:absolute;inset:0"><button class="hs-dot show" style="position:absolute;transform:translate(120.37px,80.62px);width:22px;height:22px">a</button><button class="hs-dot" style="position:absolute;transform:translate(300.5px,50.25px);width:22px;height:22px">b</button></div></body>');
const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
try {
  const p = await browser.newPage(); await p.evaluateOnNewDocument(REFRESH_DOTS_SRC);
  await p.goto('data:text/html,' + HTML);
  const snap = () => p.evaluate(() => { const h = document.getElementById('hotspots'); return JSON.stringify([h.style.display, [...h.children].map((d) => [d.style.transform, d.className, JSON.stringify(d.getBoundingClientRect())])]); });
  const before = await snap(); const n = await refreshDots(p); const after = await snap();
  rec('возвращает число точек', n === 2, String(n));
  rec('transform, классы, положение точек и display контейнера те же после обновления', before === after, before + ' ≠ ' + after);
  const hidden = await p.evaluate(() => { const h = document.getElementById('hotspots'); h.style.display = 'none'; return window.__refreshDots() === 2 && h.style.display === 'none'; });
  rec('прежний display контейнера восстанавливается как был (в т.ч. none)', hidden);
  const q = await browser.newPage(); await q.evaluateOnNewDocument(REFRESH_DOTS_SRC); await q.goto('data:text/html,' + encodeURIComponent('<body>без точек</body>'));
  rec('страница без #hotspots — 0, без ошибок', (await refreshDots(q)) === 0);
  const r = await browser.newPage(); await r.goto('data:text/html,<body>без хука</body>');
  rec('страница без хука — 0, без ошибок', (await refreshDots(r)) === 0);
} finally { await browser.close(); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
