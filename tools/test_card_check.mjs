#!/usr/bin/env node
// Самопроверка проверки открытки (tools/card_check.mjs): на настоящем Chrome, на крошечной странице-подделке.
//   зелёная — share получает image/jpeg 1080×1920 одним вызовом (с оборотом — лицо + оборот одним вызовом, e1.51; запасной путь — по файлу);
//   красная (проверка НЕ ослаблена) — файла нет / не тот размер / не JPEG / два вызова share / share вызван без файла.
// Запуск: node tools/test_card_check.mjs  (в облаке: PUPPETEER_EXECUTABLE_PATH=…/chrome). Код выхода 0 — всё как должно быть, 2 — нет Chrome (пропуск).
// Пределы ожидания здесь: share — 15 с по событию (подделка сама сообщает «закончила»; красные идут быстро, зелёные не зависят от скорости машины), шрифты/бумага — 0,75 с (красный случай ждёт ровно столько); логика та же, что в боевых проверках.
import { needPkg, launchOrSkip } from './testenv.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { SHARE_HOOK, CARD_DETERMINISM, DOWNLOAD_HOOK, phoneCardStep, desktopCardStep } from './card_check.mjs';
const puppeteer = await needPkg('puppeteer');
const ENGINE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'engine');

// e1.28: нажатие «Открытка» открывает окно (body.card-open) с #cardGo, открытку отдаёт #cardGo; режим legacy — старая страница e1.27 (сразу share).
const PAGE = (mode) => `<!doctype html><meta charset=utf-8><style>#cardGo{display:none}body.card-open #cardGo{display:block}</style><body><button id=cardBtn style="width:120px;height:60px">card</button><button id=cardGo style="width:120px;height:60px">save</button><canvas id=cardPrev width=90 height=160></canvas><canvas id=cardPrevB width=90 height=160></canvas><button id=cardCfgClose>x</button><div id=cardToast style="width:120px;height:40px;background:#eee"><span>ready</span></div><button id=cardBack aria-pressed=false onclick="this.setAttribute('aria-pressed', this.getAttribute('aria-pressed') === 'true' ? 'false' : 'true')">back</button><script>
window.ChkaPostcard = {}; window.__fake = { clicks: 0, done: false, t0: 0, tShare: 0, err: null };   // журнал подделки: проверка ждёт done (событие), а не гадает паузой
window.__card = { fontsReady: () => ${mode === 'fonts' ? 'false' : 'true'}, paperReady: () => ${mode === 'paper' ? 'false' : 'true'} };
// картинка-подделка: градиент + полосы (не однотонная — «непустая»); flat — однотонная заливка (пустой холст iOS)
// side 'back' — оборот: светлая «бумага» со строками (на лицо не похож); превью окна (#cardPrev / #cardPrevB) рисуются тем же кодом
const paint = (c, flat, side) => { const w = c.width, h = c.height, x = c.getContext('2d');
  if (flat) { x.fillStyle = '#c96'; x.fillRect(0, 0, w, h); return; }
  if (side === 'back') { x.fillStyle = '#efe4c8'; x.fillRect(0, 0, w, h); x.fillStyle = '#4e4a8e'; for (let i = 0; i < 12; i++) x.fillRect(w * 0.1, h * (0.3 + i * 0.04), w * 0.8, h * 0.008); x.fillRect(w * 0.65, h * 0.08, w * 0.25, h * 0.15); return; }
  const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#9cc'); g.addColorStop(1, '#753'); x.fillStyle = g; x.fillRect(0, 0, w, h); x.fillStyle = '#222'; for (let i = 0; i < 40; i++) x.fillRect(((i * 97) % 1080) / 1080 * w, ((i * 211) % 1920) / 1920 * h, w * 0.055, h * 0.016); };
paint(document.getElementById('cardPrev'), false, 'front'); paint(document.getElementById('cardPrevB'), false, 'back');
const mk = (w, h, type, flat, side) => new Promise((res) => { const c = document.createElement('canvas'); c.width = w; c.height = h; paint(c, flat, side);
  c.toBlob((b) => res(new File([b], type === 'image/png' ? 'c.png' : (side === 'back' ? 'c-back.jpg' : 'c.jpg'), { type })), type, 0.9); });
const DESK = ${JSON.stringify(mode)}.startsWith('desk');
const dl = (f, name) => { const a = document.createElement('a'); a.href = URL.createObjectURL(f); a.download = name; document.body.appendChild(a); a.click(); a.remove(); };
const sendDesk = async () => {   // e1.36: компьютер — один клик, два скачивания (лицо сразу, оборот через 400 мс)
  const m = ${JSON.stringify(mode)}, withBack = document.getElementById('cardBack').getAttribute('aria-pressed') === 'true';
  const f = await mk(1080, 1920, m === 'desk_png' ? 'image/png' : 'image/jpeg', false, 'front');
  if (m === 'desk_share') { navigator.share && navigator.share({ files: [f] }); }
  dl(f, 'card-front.jpg');
  if (!withBack || m === 'desk_one') return;
  const b = m === 'desk_same' ? f : await mk(1080, 1920, 'image/jpeg', false, 'back');
  await new Promise((r) => setTimeout(r, 400)); dl(b, 'card-back.jpg');
};
let step2 = false, toastF = null;   // запасной путь (e1.51): плашка #cardToast → лицо, потом «Сохранить оборот» (кнопка с классом cc-go2)
const send = async () => { const F = window.__fake; F.t0 = performance.now(); try { await send1(); F.tShare = performance.now(); } catch (e) { F.err = String(e); } finally { F.done = true; } };
const send1 = async () => {
  const m = ${JSON.stringify(mode)};
  if (m === 'none') return;
  if (m === 'nofile') { navigator.share({}); return; }
  const withBack = document.getElementById('cardBack').getAttribute('aria-pressed') === 'true', go = document.getElementById('cardGo');
  if (DESK) { await sendDesk(); return; }
  const mkBack = () => mk(m === 'backsmall' ? 540 : 1080, m === 'backsmall' ? 960 : 1920, 'image/jpeg', m === 'backblank', 'back');
  const mkFront = () => mk(m === 'small' ? 540 : 1080, m === 'small' ? 960 : 1920, m === 'png' ? 'image/png' : 'image/jpeg', m === 'blank', 'front');
  if (step2) { step2 = false; go.classList.remove('cc-go2'); if (m !== 'fb_noback2') navigator.share({ files: [await mkBack()] }); return; }   // запасной путь: второе нажатие — оборот
  const f = m === 'swap' ? await mkBack() : await mkFront();
  if (withBack && m !== 'two') {   // e1.51: одно нажатие — оба файла одним share; отклонён — запасной путь: плашка → лицо, потом «Сохранить оборот»
    const b = m === 'same' ? f : (m === 'swap' ? await mkFront() : await mkBack());
    try { await navigator.share({ files: [f, b] }); } catch (e) {
      if (m === 'fb_none') return;
      toastF = f; document.getElementById('cardToast').classList.add('on');
    }
    return;
  }
  navigator.share({ files: [f] });
  if (withBack && m !== 'back1') { step2 = true; go.classList.add('cc-go2'); }   // e1.35: лицо ушло — кнопка «Сохранить оборот»
  if (m === 'twice') navigator.share({ files: [f] });
};
document.getElementById('cardBtn').onclick = () => { if (${JSON.stringify(mode)} === 'legacy') { window.__fake.clicks++; send(); } else document.body.classList.add('card-open'); };
document.getElementById('cardGo').onclick = () => { window.__fake.clicks++; if (${JSON.stringify(mode)} !== 'mute') send(); else window.__fake.done = true; };
document.getElementById('cardCfgClose').onclick = () => document.body.classList.remove('card-open');
document.getElementById('cardToast').onclick = () => { const t = document.getElementById('cardToast'); if (!toastF) return; t.classList.remove('on'); navigator.share({ files: [toastF] }); toastF = null; if (${JSON.stringify(mode)} !== 'fb_noback') { step2 = true; document.getElementById('cardGo').classList.add('cc-go2'); } };</script>`;
const srv = http.createServer((q, r) => {
  if (q.url.startsWith('/engine/postcard.js')) { r.writeHead(200, { 'Content-Type': 'text/javascript' }); r.end(fs.readFileSync(path.join(ENGINE, 'postcard.js'))); return; }
  if (q.url.startsWith('/determinism')) { r.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); r.end('<!doctype html><meta charset=utf-8><script src="/engine/postcard.js"></script>'); return; }
  const mode = (q.url.split('?')[1] || 'ok').replace(/\W/g, ''); r.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); r.end(PAGE(mode));
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const port = srv.address().port;
let browser;
try { browser = await puppeteer.launch({ headless: 'new', args: ['--no-sandbox'] }); } catch (e) { console.log('пропущено: нет Chrome для puppeteer (' + String(e.message).slice(0, 80) + ')'); srv.close(); process.exit(0); }
// CARD_TEST_CPU_SLOWDOWN=4 node tools/test_card_check.mjs — замедлить CPU страниц (как DevTools «CPU: 4× slowdown») и убедиться, что красные дают СВОЮ ошибку
const SLOW = Number(process.env.CARD_TEST_CPU_SLOWDOWN || 1);
if (SLOW > 1) { const np = browser.newPage.bind(browser); browser.newPage = async () => { const pg = await np(); const cdp = await pg.createCDPSession(); await cdp.send('Emulation.setCPUThrottlingRate', { rate: SLOW }); return pg; }; }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// e1.33+ (s34): пределы ожидания самопроверки — с запасом, а ждём СОБЫТИЕ: подделка сама ставит __fake.done, когда закончила все свои вызовы share.
// Раньше было жёсткое окно 1,5 с на share: на медленной машине (Mac mini, 8 ГБ) подделка не успевала вызвать share → вместо «файлов 1, нужно 2» / «2 раза»
// приходила «не ушла в share». Красный случай «share не звали вовсе» (mute/none) теперь тоже сразу, по событию done, а не по таймауту.
// Проверка настоящей открытки не менялась: пороги 1080×1920, JPEG, число файлов, 2 вызова — те же; settled в боевые проверки не передаётся.
const SHARE_MS = 15000, FONTS_MS = 750;   // FONTS_MS — красные «шрифты/бумага не догрузились» (там ждём ровно столько и проверяем, что красное есть)
const settledOf = (page) => async () => page.evaluate(() => !!(window.__fake && window.__fake.done));
let reclicks = 0;
// страница-подделка иногда не получает первый клик (окно ещё доезжает) — повторить нажатие «Сохранить», если подделка его не видела (журнал __fake.clicks)
const clickOf = (page) => async (sel) => {
  await page.click(sel);
  if (sel !== '#cardGo') return;
  for (let i = 0; i < 10; i++) { if (await page.evaluate(() => window.__fake.clicks > 0)) return; await sleep(100); }
  reclicks++; await page.click(sel);
};
const cases = [['ok', null], ['legacy', null], ['mute', 'не ушла в share'], ['small', '540×960'], ['png', 'тип image/png'], ['none', 'не ушла в share'], ['nofile', 'без файла'], ['twice', '2 раз'], ['fonts', 'шрифты открытки'], ['paper', 'бумага открытки'], ['blank', 'открытка в share пустая']];   // e1.35: пустой (однотонный) файл = красное   // e1.33: бумага грузится заранее — не успела = красное
let bad = 0;
// pp-25: прогресс по каждому случаю (номер/имя/время) — при зависании видно, на каком; сторож случая CASE_MS: завис = КРАСНЫЙ «завис», идём дальше
const T0 = Date.now(), TOTAL = 10 + 11 + 5 + 2;   // backCases + cases + deskCases + две открытки (determinism)
const CASE_MS = Number(process.env.CARD_TEST_CASE_MS || 120000);
let caseNo = 0;
const sec = (ms) => (ms / 1000).toFixed(1);
const step = async (name, fn) => {
  const n = ++caseNo, t = Date.now();
  console.log(`▶ ${String(n).padStart(2, '0')}/${TOTAL} ${name} (с начала ${sec(t - T0)} с)`);
  let timer;
  const hang = new Promise((_, rej) => { timer = setTimeout(() => rej(new Error('HANG')), CASE_MS); });
  try { return await Promise.race([fn(), hang]); }
  catch (e) {
    if (e && e.message === 'HANG') { bad++; console.log(`ОШИБКА  ${name}: завис дольше ${sec(CASE_MS)} с — случай прерван`); return undefined; }
    throw e;
  } finally { clearTimeout(timer); console.log(`  ↳ ${String(n).padStart(2, '0')}/${TOTAL} ${name}: ${sec(Date.now() - t)} с`); }
};
// e1.51: с оборотом — ОДНО нажатие, один share с двумя файлами 1080×1920 (лицо, оборот); двухшаговая страница e1.35 (two) — красная.
// Запасной путь (fail2: перехватчик отклоняет share с двумя файлами): плашка → лицо → «Сохранить оборот» → оборот.
const backCases = [['ok', null], ['two', 'одним share'], ['backsmall', 'оборот в share: 540×960'], ['backblank', 'оборот в share пустая'],
  ['same', 'одна и та же картинка'], ['swap', 'не лицо'],   // e1.36: баг iPhone — обе стороны = лицо (same); стороны перепутаны (swap)
  ['ok', null, true], ['fb_none', 'плашки «Открытка готова»', true], ['fb_noback', 'не стала «Сохранить оборот»', true], ['fb_noback2', 'не вызвало share', true]];
for (const [mode, want, fail2] of backCases) await step('оборот/' + (fail2 ? 'запасной/' : '') + mode, async () => {
  const page = await browser.newPage();
  await page.evaluateOnNewDocument(SHARE_HOOK);
  await page.goto(`http://127.0.0.1:${port}/?${mode}`);
  const r = await phoneCardStep(page, { click: clickOf(page), sleep, shareMs: SHARE_MS, fontsMs: FONTS_MS, back: true, settled: settledOf(page), fail2: !!fail2 });
  const msgs = r.problems.map((p) => p.msg).join(' | ');
  const ok = want === null ? r.problems.length === 0 && !!r.backPng : r.problems.some((p) => p.msg.includes(want));
  if (!ok) bad++;
  console.log(`${ok ? 'OK   ' : 'ОШИБКА'}  оборот/${(fail2 ? 'запасной/' : '') + mode.padEnd(9)} ${want === null ? (fail2 ? 'зелёная (2 файла запасным путём)' : 'зелёная (2 файла одним нажатием)') : 'красная «' + want + '»'} — ${msgs.slice(0, 110) || 'без проблем'}`);
  await page.close();
});
for (const [mode, want] of cases) await step('телефон/' + mode, async () => {
  const page = await browser.newPage();
  await page.evaluateOnNewDocument(SHARE_HOOK);
  await page.goto(`http://127.0.0.1:${port}/?${mode}`);
  const t = Date.now();
  const r = await phoneCardStep(page, { click: clickOf(page), sleep, shareMs: SHARE_MS, fontsMs: FONTS_MS, settled: settledOf(page) });
  const msgs = r.problems.map((p) => p.msg).join(' | ');
  const ok = want === null ? r.problems.length === 0 && !!r.png : r.problems.some((p) => p.msg.includes(want));
  if (!ok) bad++;
  console.log(`${ok ? 'OK   ' : 'ОШИБКА'}  ${mode.padEnd(6)} ${want === null ? 'зелёная' : 'красная «' + want + '»'} — ${msgs.slice(0, 110) || 'без проблем'} (${((Date.now() - t) / 1000).toFixed(1)} с)`);
  await page.close();
});
// e1.36: компьютер — один клик «Сохранить открытку» = два скачивания card-front.jpg + card-back.jpg (без share, без второго шага)
const deskCases = [['desk_ok', null], ['desk_one', 'скачал 1 файл'], ['desk_same', 'одна и та же картинка'], ['desk_png', 'тип image/png'], ['desk_share', 'вызван navigator.share']];
for (const [mode, want] of deskCases) await step('компьютер/' + mode, async () => {
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  await page.evaluateOnNewDocument(DOWNLOAD_HOOK);
  await page.evaluateOnNewDocument(() => { window.__shares = []; const put = (k, v) => { try { Object.defineProperty(Navigator.prototype, k, { value: v, configurable: true, writable: true }); } catch (e) {} }; put('share', (d) => { window.__shares.push(d); return Promise.resolve(); }); });
  await page.goto(`http://127.0.0.1:${port}/?${mode}`);
  const r = await desktopCardStep(page, { click: clickOf(page), sleep, back: true, dlMs: SHARE_MS, settled: settledOf(page) });
  const msgs = r.problems.map((p) => p.msg).join(' | ');
  const ok = want === null ? r.problems.length === 0 && !!r.backPng : r.problems.some((p) => p.msg.includes(want));
  if (!ok) bad++;
  console.log(`${ok ? 'OK   ' : 'ОШИБКА'}  компьютер/${mode.padEnd(10)} ${want === null ? 'зелёная (2 скачивания одним кликом)' : 'красная «' + want + '»'} — ${msgs.slice(0, 120) || 'без проблем'}`);
  await page.close();
});
// Открытки двух копий сайта должны совпадать пиксель в пиксель: с CARD_DETERMINISM два compose (без seed) через паузу дают одно и то же; без него — разное
const sameTwice = async (withStub) => {
  const page = await browser.newPage();
  if (withStub) await page.evaluateOnNewDocument(CARD_DETERMINISM);
  await page.goto(`http://127.0.0.1:${port}/determinism`);
  const r = await page.evaluate(async () => {
    const src = document.createElement('canvas'); src.width = 1080; src.height = 1920; const x = src.getContext('2d'); const g = x.createLinearGradient(0, 0, 0, 1920); g.addColorStop(0, '#9cc'); g.addColorStop(1, '#753'); x.fillStyle = g; x.fillRect(0, 0, 1080, 1920);
    const o = { lang: 'ru', name: 'Памятник Ленину', years: '1940–1991', url: 'chka.am/lenin', film: true, date: new Date('2026-10-16T12:00:00') };
    const a = ChkaPostcard.compose(src, Object.assign({}, o)).toDataURL('image/png');
    await new Promise((r) => setTimeout(r, 40));
    const b = ChkaPostcard.compose(src, Object.assign({}, o)).toDataURL('image/png');
    return a === b;
  });
  await page.close();
  return r;
};
for (const [stub, want] of [[true, true], [false, false]]) {
  const got = await step('открытка/' + (stub ? 'с подменой' : 'без подмены'), () => sameTwice(stub));
  if (got === undefined) continue;   // завис — уже красный
  const ok = got === want; if (!ok) bad++;
  console.log(`${ok ? 'OK   ' : 'ОШИБКА'}  открытка при одинаковых входных данных ${stub ? 'с подменой Date.now (check_site): две копии совпадают' : 'без подмены: «зерно» разное (подмена нужна)'} — ${got ? 'совпали' : 'разные'}`);
}
if (reclicks) console.log(`заметка: повторное нажатие «Сохранить» понадобилось ${reclicks} раз — подделка не увидела первый клик`);
await browser.close(); srv.close();
console.log(`итого: ${caseNo}/${TOTAL} случаев за ${sec(Date.now() - T0)} с, красных ${bad}`);
process.exit(bad ? 1 : 0);
