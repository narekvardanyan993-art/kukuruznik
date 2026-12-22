#!/usr/bin/env node
// Самопроверка ожидания конечных CSS-анимаций перед заморозкой (settleAnimations из tools/check_site_settle.mjs).
// Страница-подделка: конечная анимация 700 мс (как перо панели) и бесконечная пульсация. Требование: после ожидания конечных не осталось,
// бесконечная не мешает и не держит ожидание; контроль: без ожидания конечная ещё идёт (тест ловит исходную ошибку); потолок ожидания срабатывает.
// Запуск: node tools/test_check_site_anim.mjs
import { needPkg, launchOrSkip } from './testenv.mjs';
import { settleAnimations, finiteAnimationsRunning } from './check_site_settle.mjs';
const puppeteer = await needPkg('puppeteer');
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const PAGE = (fin, inf) => `data:text/html,<style>@keyframes a{from{opacity:0}to{opacity:1}}.f{animation:a ${fin}ms linear 100ms both}.i{animation:a 300ms linear infinite}</style><div class=f>f</div><div class=i>i</div>`;
const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
try {
  const p = await browser.newPage();
  await p.goto(PAGE(700));
  rec('контроль: сразу после загрузки конечная анимация идёт (без ожидания состояние «посередине»)', (await finiteAnimationsRunning(p)) === 1);
  const t0 = Date.now(); const ok = await settleAnimations(p); const dt = Date.now() - t0;
  rec('ожидание вернулось успешно, конечных не осталось', ok === true && (await finiteAnimationsRunning(p)) === 0, `ok ${ok}`);
  rec('ждали примерно длину анимации, а не потолок (бесконечная не держит)', dt >= 300 && dt < 3000, `${dt} мс`);
  rec('бесконечная пульсация по-прежнему идёт (ожидание её не трогает)', (await p.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running').length)) === 1);
  const q = await browser.newPage(); await q.goto(PAGE(5000));
  const t1 = Date.now(); const ok2 = await settleAnimations(q, { maxMs: 600 });
  rec('потолок: слишком долгая анимация — false не раньше потолка, зависания нет', ok2 === false && Date.now() - t1 >= 550 && Date.now() - t1 < 2000);
  const r = await browser.newPage(); await r.setContent('<body>без анимаций</body>');
  rec('страница без анимаций — сразу true', (await settleAnimations(r)) === true);
} finally { await browser.close(); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
