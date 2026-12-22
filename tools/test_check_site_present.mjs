#!/usr/bin/env node
// Самопроверка показа последнего кадра перед снимком (PRESENT_SRC / presented из tools/check_site_settle.mjs).
// Страница-подделка: настоящий requestAnimationFrame считается, потом подменяется виртуальным (как INIT_SCRIPT в check_site.mjs).
// Требование: presented() возвращает управление только после ≥ 2 настоящих кадров, при этом виртуальная очередь кадров не двигается;
// без presented() настоящих кадров между действиями нет (контроль: тест ловит исходную ошибку); страница без хука — не зависает.
// Запуск: node tools/test_check_site_present.mjs
import { needPkg, launchOrSkip } from './testenv.mjs';
import { PRESENT_SRC, presented } from './check_site_settle.mjs';
const puppeteer = await needPkg('puppeteer');
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const COUNT = `(() => { window.__native = 0; const o = window.requestAnimationFrame.bind(window); window.requestAnimationFrame = (f) => o((t) => { window.__native++; f(t); }); })();`;
const FAKE = `(() => { window.__virt = 0; window.requestAnimationFrame = () => { window.__virt++; return 0; }; })();`;
const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
try {
  const p = await browser.newPage();
  await p.evaluateOnNewDocument(COUNT); await p.evaluateOnNewDocument(PRESENT_SRC); await p.evaluateOnNewDocument(FAKE);
  await p.goto('data:text/html,<body>x</body>');
  const n0 = await p.evaluate(() => window.__native);
  const r = await presented(p);
  const n1 = await p.evaluate(() => window.__native), v1 = await p.evaluate(() => window.__virt);
  rec('presented() ждёт не меньше двух настоящих кадров', r === 1 && n1 - n0 >= 2, `было ${n0}, стало ${n1}, ответ ${r}`);
  rec('виртуальные кадры при этом не запрашиваются и не двигаются', v1 === 0, `virt ${v1}`);
  const n2 = await p.evaluate(() => window.__native); await new Promise((res) => setTimeout(res, 100));
  rec('контроль: без presented() настоящих кадров нет (подмена rAF их не вызывает)', (await p.evaluate(() => window.__native)) === n2);
  const q = await browser.newPage(); await q.setContent('<body>без хука</body>');
  rec('страница без хука (невиртуальная) — сразу 1', (await presented(q)) === 1);
} finally { await browser.close(); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
