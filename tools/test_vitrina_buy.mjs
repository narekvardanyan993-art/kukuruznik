// Проверка покупки до Polar на копии сайта: /buy → шаги 1–4 → /pay → ссылка Polar. Телефон 390×844, headless Chrome (puppeteer).
//   node tools/test_vitrina_buy.mjs        код выхода 0 — всё зелёное. Ничего не публикует: копия в /tmp, касса Polar перехвачена (запрос не уходит).
// Копия: html — python3 tools/build_sale_pages.py --out (в т.ч. с --demo-sold B1 — проверка «продано»), assets/ — копия.
import puppeteer from 'puppeteer';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { readFileSync, existsSync, mkdtempSync, cpSync, statSync } from 'node:fs';
import { join, extname } from 'node:path';
import { tmpdir } from 'node:os';

const ROOT = new URL('..', import.meta.url).pathname;
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml' };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log('  ✗ ' + m); } else console.log('  ✓ ' + m); };

function site(sold) {
  const dir = mkdtempSync(join(tmpdir(), 'vit-'));
  cpSync(join(ROOT, 'assets'), join(dir, 'assets'), { recursive: true });
  const args = ['tools/build_sale_pages.py', '--out', dir];
  for (const s of sold) args.push('--demo-sold', s);
  execFileSync('python3', args, { cwd: ROOT, stdio: 'pipe' });
  return dir;
}
function serve(dir) {
  return new Promise((res) => {
    const s = createServer((q, r) => {
      const p = decodeURIComponent(q.url.split('?')[0]);
      let f = join(dir, p); if (existsSync(f) && statSync(f).isDirectory()) f = join(f, 'index.html');
      if (!existsSync(f)) { r.writeHead(404); r.end('no'); return; }
      r.writeHead(200, { 'content-type': MIME[extname(f)] || 'application/octet-stream' }); r.end(readFileSync(f));
    }).listen(0, () => res({ s, port: s.address().port }));
  });
}

const POLAR = 'https://buy.polar.sh/';
async function run(browser, base, sold, leftExpect) {
  const p = await browser.newPage();
  await p.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const polarHits = [];
  await p.setRequestInterception(true);
  p.on('request', (r) => {
    const u = r.url();
    if (u.startsWith(POLAR)) { polarHits.push(u); r.respond({ status: 200, contentType: 'text/html', body: '<html>polar stub</html>' }); }
    else if (u.startsWith(base) || u.startsWith('data:')) r.continue();
    else r.abort();
  });
  const errs = []; p.on('pageerror', (e) => errs.push(String(e)));
  const step = () => p.evaluate(() => +document.querySelector('.step.on').getAttribute('data-step'));
  const click = (sel) => p.evaluate((s) => { const e = document.querySelector(s); if (!e || e.disabled) return false; e.click(); return true; }, sel);
  const spotList = () => p.evaluate(() => [...document.querySelectorAll('.spot')].map((b) => ({ id: b.dataset.spot, sold: b.disabled, type: b.dataset.type, max: +b.dataset.max })));

  // все четыре канала: шаг 1 → шаг 2, места, «продано» против sale.left
  for (const folder of ['buy', 't', 'i', 'f']) {
    await p.goto(base + '/' + folder + '/', { waitUntil: 'load' });
    await sleep(300);
    ok(await step() === 1, `/${folder}/ шаг 1 (канал ${await p.evaluate(() => document.body.getAttribute('data-src'))})`);
    const want = { buy: 'site', t: 'tiktok', i: 'instagram', f: 'facebook' }[folder];
    ok(await p.evaluate((w) => document.querySelector('.step[data-step="4"] a.btn').getAttribute('href').startsWith('/pay/?src=' + w), want), `/${folder}/ кнопка оплаты несёт src=${want}`);
    ok(await click('.step[data-step="1"] [data-next]'), `/${folder}/ шаг 1: «дальше» нажимается`);
    await sleep(200);
    ok(await step() === 2, `/${folder}/ → шаг 2`);
    ok(await p.evaluate(() => document.querySelector('.step[data-step="2"] [data-next]').disabled), `/${folder}/ шаг 2: «дальше» выключена до выбора места`);
    const sp = await spotList();
    const free = sp.filter((s) => !s.sold);
    ok(sp.length === 8 && free.length === leftExpect, `/${folder}/ мест ${sp.length}, свободно ${free.length} (ждём ${leftExpect})`);
    ok(JSON.stringify(sp.filter((s) => s.sold).map((s) => s.id).sort()) === JSON.stringify([...sold].sort()), `/${folder}/ проданные: ${sp.filter((s) => s.sold).map((s) => s.id).join(',') || '—'} = ждём ${sold.join(',') || '—'}`);
    const fr = await p.evaluate(() => document.querySelector('.free').textContent);
    ok(fr.includes(String(leftExpect)) && fr.includes('8'), `/${folder}/ счётчик «${fr.trim()}»`);
  }

  // полный путь по каждому свободному месту
  await p.goto(base + '/buy/', { waitUntil: 'load' });
  const spotsAll = await spotList();
  for (const s of spotsAll.filter((x) => !x.sold)) {
    const txtA = s.type === 'couple' ? ['Ա', 'Լ'] : ['Աննա'];
    const expectText = s.type === 'couple' ? 'Ա + Լ' : txtA[0].toUpperCase();
    await p.goto(base + '/buy/', { waitUntil: 'load' }); await sleep(250);
    await click('.step[data-step="1"] [data-next]'); await sleep(150);
    await p.evaluate((id) => document.querySelector('.spot[data-spot="' + id + '"]').click(), s.id); await sleep(100);
    ok(await p.evaluate(() => !document.querySelector('.step[data-step="2"] [data-next]').disabled), `${s.id}: после выбора «дальше» активна`);
    await click('.step[data-step="2"] [data-next]'); await sleep(200);
    ok(await step() === 3, `${s.id}: шаг 3`);
    ok(await p.evaluate(() => document.querySelector('.step[data-step="3"] [data-next]').disabled), `${s.id}: шаг 3 — «дальше» выключена, пока текста нет`);
    if (s.type === 'couple') { await p.type('#na', txtA[0]); await p.type('#nb', txtA[1]); }
    else { await p.type('#n1', txtA[0].toLowerCase()); }
    await sleep(100);
    ok(await p.evaluate(() => !document.querySelector('.step[data-step="3"] [data-next]').disabled), `${s.id}: текст введён — «дальше» активна`);
    ok(await p.evaluate((t) => document.querySelector('.yv').textContent.trim() === t, expectText), `${s.id}: текст под примером = «${expectText}»`);
    await click('.step[data-step="3"] [data-next]'); await sleep(200);
    ok(await step() === 4, `${s.id}: шаг 4`);
    const sum = await p.evaluate(() => [document.querySelector('.sum-spot').textContent.trim(), document.querySelector('.sum-text').textContent.trim()]);
    ok(sum[0] !== '—' && sum[1] === expectText, `${s.id}: итог «${sum[0]}» / «${sum[1]}»`);
    const href = await p.evaluate(() => document.querySelector('.step[data-step="4"] a.btn').getAttribute('href'));
    ok(href.includes('spot=' + s.id) && href.includes('text='), `${s.id}: ссылка оплаты ${href}`);
    polarHits.length = 0;
    await Promise.all([p.waitForNavigation({ waitUntil: 'load', timeout: 8000 }).catch(() => {}), click('.step[data-step="4"] a.btn')]);
    ok(p.url().includes('/pay/'), `${s.id}: пришли на /pay/`);
    await sleep(1800);
    const to = polarHits[0] || '';
    let u = null; try { u = new URL(to); } catch (e) { u = null; }
    ok(!!u && to.startsWith(POLAR + 'polar_cl_'), `${s.id}: ушли на кассу Polar`);
    if (u) {
      ok(u.searchParams.get('custom_field_data.spot') === s.id, `${s.id}: custom_field_data.spot = ${u.searchParams.get('custom_field_data.spot')}`);
      ok(u.searchParams.get('custom_field_data.inscription') === expectText, `${s.id}: custom_field_data.inscription = «${u.searchParams.get('custom_field_data.inscription')}»`);
      ok(u.searchParams.get('reference_id') === s.id + ':' + expectText, `${s.id}: reference_id = ${u.searchParams.get('reference_id')}`);
      ok(u.searchParams.get('utm_source') === 'site', `${s.id}: utm_source = ${u.searchParams.get('utm_source')}`);
    }
  }

  // /pay напрямую: проданное место и мусор не доходят до Polar
  const direct = async (qs) => { polarHits.length = 0; await p.goto(base + '/pay/' + qs, { waitUntil: 'load' }); await sleep(1700); return polarHits[0] ? new URL(polarHits[0]) : null; };
  for (const sid of sold) { const u = await direct('?src=site&spot=' + sid + '&text=TEST'); ok(u && !u.searchParams.get('custom_field_data.spot'), `/pay: проданное ${sid} не попадает в ссылку`); }
  let u = await direct('?src=tiktok&spot=A1&text=%3Cscript%3EAnna'); ok(u && u.searchParams.get('utm_source') === 'tiktok' && !/[<>]/.test(u.searchParams.get('custom_field_data.inscription') || ''), '/pay: канал t, из текста вычищено <>');
  u = await direct(''); ok(u && u.searchParams.get('utm_source') === 'site' && !u.searchParams.get('custom_field_data.spot'), '/pay без параметров: касса с utm_source=site');
  await p.goto(base + '/buy/', { waitUntil: 'load' }); await sleep(200);
  ok(await p.evaluate(() => [...document.querySelectorAll('[data-go="3"],[data-go="4"]')].every((b) => b.disabled)), 'индикатор: шаги 3 и 4 закрыты до места');
  ok(errs.length === 0, 'ошибок JS нет' + (errs.length ? ': ' + errs.join(' | ') : ''));
  await p.close();
}

const browser = await puppeteer.launch({ headless: 'new' });
try {
  for (const sold of [[], ['B1']]) {
    console.log(`\n== сайт, проданные: ${sold.join(',') || 'нет'} ==`);
    const dir = site(sold); const { s, port } = await serve(dir);
    try { await run(browser, 'http://localhost:' + port, sold, 8 - sold.length); } finally { s.close(); }
  }
} finally { await browser.close(); }
console.log(fails ? `\nКРАСНОЕ: ${fails}` : '\nВСЁ ЗЕЛЁНОЕ');
process.exit(fails ? 1 : 0);
