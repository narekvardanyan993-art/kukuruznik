#!/usr/bin/env node
// Самопроверка обновления панели ПК перед снимком (REFRESH_PANEL_SRC / refreshPanel из tools/check_site_settle.mjs).
// Требование: #panel прячется и возвращается (инлайн-стиль display как был), прокрутка панели и вложенных элементов и их положение те же;
// страница без #panel или без хука — 0 без ошибок. Контроль: простое скрытие display:none САМО по себе сбрасывает прокрутку (тест ловит, зачем нужно восстановление).
// Запуск: node tools/test_check_site_panel.mjs
import { needPkg, launchOrSkip } from './testenv.mjs';
import { REFRESH_PANEL_SRC, refreshPanel } from './check_site_settle.mjs';
const puppeteer = await needPkg('puppeteer');
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const HTML = encodeURIComponent('<body style="margin:0"><div id="panel" style="position:absolute;left:10px;top:10px;width:200px;height:100px;overflow:auto"><div id="in" style="height:600px;position:relative"><i id="m" style="position:absolute;top:300px">m</i></div></div></body>');
const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
try {
  const p = await browser.newPage(); await p.evaluateOnNewDocument(REFRESH_PANEL_SRC); await p.goto('data:text/html,' + HTML);
  await p.evaluate(() => { document.getElementById('panel').scrollTop = 237; });
  const snap = () => p.evaluate(() => { const e = document.getElementById('panel'); return JSON.stringify([e.style.display, e.scrollTop, JSON.stringify(document.getElementById('m').getBoundingClientRect())]); });
  const before = await snap(); const n = await refreshPanel(p); const after = await snap();
  rec('возвращает 1, прокрутка, положение и display те же после обновления', n === 1 && before === after, before + ' ≠ ' + after);
  const seen = await p.evaluate(() => new Promise((res) => { const e = document.getElementById('panel'); let hid = 0; const o = new MutationObserver((m) => { m.forEach((x) => { if (/display:\s*none/.test(x.oldValue || '')) hid++; }); }); o.observe(e, { attributes: true, attributeFilter: ['style'], attributeOldValue: true }); window.__refreshPanel(); setTimeout(() => { o.disconnect(); res(hid); }, 50); }));
  rec('контроль: панель действительно прячется на время обновления (наблюдатель стиля видит display:none)', seen >= 1, String(seen));
  const hid = await p.evaluate(() => { const e = document.getElementById('panel'); e.style.display = 'none'; return window.__refreshPanel() === 1 && e.style.display === 'none'; });
  rec('прежний display восстанавливается как был (в т.ч. none)', hid);
  const q = await browser.newPage(); await q.evaluateOnNewDocument(REFRESH_PANEL_SRC); await q.goto('data:text/html,' + encodeURIComponent('<body>без панели</body>'));
  rec('страница без #panel — 0', (await refreshPanel(q)) === 0);
  const r = await browser.newPage(); await r.goto('data:text/html,<body>без хука</body>');
  rec('страница без хука — 0', (await refreshPanel(r)) === 0);
} finally { await browser.close(); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
