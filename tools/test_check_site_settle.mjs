#!/usr/bin/env node
// Самопроверка ожидания подписи кадра (tools/check_site_settle.mjs): страница-подделка с тем же поведением, что capSet движка
// (смена языка → класс on снимается, текст и on возвращаются через РЕАЛЬНЫЙ setTimeout 280 мс). Запуск: node tools/test_check_site_settle.mjs
import { needPkg, launchOrSkip } from './testenv.mjs';
import crypto from 'crypto';
import { settleCaption } from './check_site_settle.mjs';
const puppeteer = await needPkg('puppeteer');
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const html = (txt) => `<body style="margin:0;background:#ccc"><style>#frameCap{position:absolute;left:20px;bottom:20px;padding:6px;background:#f8f1e0;font:13px sans-serif;opacity:0}#frameCap.on{opacity:1}</style><div id="frameCap"><span>x</span></div><script>
var cap=document.getElementById('frameCap'),t=0;window.setLang=function(s){clearTimeout(t);cap.classList.remove('on');t=setTimeout(function(){cap.firstChild.textContent=s;cap.classList.add('on')},280)};
cap.firstChild.textContent=${JSON.stringify(txt)};cap.classList.add('on');</script>`;
const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
async function shot(text, delay, settle) {
  const p = await browser.newPage(); await p.setViewport({ width: 400, height: 200 });
  await p.setContent(html('старт')); await p.evaluate((s) => window.setLang(s), text);
  await new Promise((r) => setTimeout(r, delay));
  if (settle) await settleCaption(p);
  const b = await p.screenshot(); await p.close(); return crypto.createHash('sha1').update(b).digest('hex');
}
try {
  const hs = []; for (const d of [0, 60, 150, 400]) hs.push(await shot('Конец 1920-х', d, true));
  rec('со settleCaption снимки при любой задержке одинаковые', new Set(hs).size === 1, hs.join(' '));
  const raw = new Set(); for (const d of [0, 400]) raw.add(await shot('Конец 1920-х', d, false));
  rec('без ожидания снимки расходятся (тест ловит исходную ошибку)', raw.size > 1);
  const a = await shot('Конец 1920-х', 0, true), b = await shot('Конец 1930-х', 0, true);
  rec('другой текст плашки — снимки разные (проверка остаётся красной)', a !== b);
  const p = await browser.newPage(); await p.setContent('<body>нет плашки</body>');
  rec('нет #frameCap (телефон/здание без подписей) — сразу true', (await settleCaption(p)) === true); await p.close();
} finally { await browser.close(); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
