// Проверка покупки до Polar на копии сайта — лавка V1 «Бумага и чернила» (21.11): /shop (приветствие) → /buy /t /i /f (место: ‹ › точки + свайп,
// имя на бирке) → /pay → ссылка Polar → /thanks (свидетельство). Телефон 390×844, headless Chrome (puppeteer).
//   node tools/test_vitrina_buy.mjs        код выхода 0 — всё зелёное. Ничего не публикует: копия в /tmp, касса Polar перехвачена (запрос не уходит).
// /buy — 4 шага (материал → место → имя → проверка и оплата), «Шаг N из 4», кнопки «Назад / Дальше», рисунок ничем не закрыт.
// Копия: html — python3 tools/build_sale_pages.py --out (в т.ч. с --demo-sold B1 — проверка «продано»), assets/ — копия.
// Каждый экран: окно ровно 390×844 (шире — iPhone уменьшил страницу), без прокрутки, кнопки на экране.
import { needPkg, launchOrSkip } from './testenv.mjs';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { readFileSync, existsSync, mkdtempSync, cpSync, statSync } from 'node:fs';
import { join, extname } from 'node:path';
import { tmpdir } from 'node:os';
const puppeteer = await needPkg('puppeteer');

const ROOT = new URL('..', import.meta.url).pathname;
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const W = 390, H = 844;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log('  ✗ ' + m); } else console.log('  ✓ ' + m); };

function site(sold) {
  const dir = mkdtempSync(join(tmpdir(), 'vit-'));
  cpSync(join(ROOT, 'assets'), join(dir, 'assets'), { recursive: true });
  cpSync(join(ROOT, 'engine', 'fonts'), join(dir, 'engine', 'fonts'), { recursive: true });   // шрифты лавки (sale*.css → /engine/fonts), на сайте они есть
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
  await p.setViewport({ width: W, height: H, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const polarHits = [], missing = [];
  await p.setRequestInterception(true);
  p.on('request', (r) => {
    const u = r.url();
    if (u.startsWith(POLAR)) { polarHits.push(u); r.respond({ status: 200, contentType: 'text/html', body: '<html>polar stub</html>' }); }
    else if (u.startsWith(base) || u.startsWith('data:')) r.continue();
    else r.abort();
  });
  p.on('response', (r) => { if (r.status() === 404 && r.url().startsWith(base)) missing.push(r.url().slice(base.length)); });
  const errs = []; p.on('pageerror', (e) => errs.push(String(e)));
  const click = (sel) => p.evaluate((s) => { const e = document.querySelector(s); if (!e || e.disabled) return false; e.click(); return true; }, sel);
  const spotList = () => p.evaluate(() => [...document.querySelectorAll('.spot')].map((b) => ({ id: b.dataset.spot, sold: b.disabled, type: b.dataset.type, max: +b.dataset.max })));
  const cur = () => p.evaluate(() => { const b = document.querySelector('.spot[aria-pressed="true"]'); return b ? b.dataset.spot : null; });
  const fit = async (what) => {
    const m = await p.evaluate(() => ({ iw: innerWidth, ih: innerHeight, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
      low: Math.max(0, ...[...document.querySelectorAll('.cta, .btn, .pager')].filter((e) => e.offsetParent).map((e) => e.getBoundingClientRect().bottom)) }));
    ok(m.iw === W && m.ih === H && m.sw <= m.iw && m.sh <= m.ih && m.low <= m.ih, `${what}: один экран ${m.iw}×${m.ih} (прокрутка ${m.sw}×${m.sh}, низ кнопок ${Math.round(m.low)})`);
  };
  const stepNow = () => p.evaluate(() => +document.querySelector('#spot').dataset.step);
  const toStep = async (n) => { for (let k = 0; k < 5 && (await stepNow()) < n; k++) { await click('.wnext'); await sleep(250); } };
  const want = { buy: 'site', t: 'tiktok', i: 'instagram', f: 'facebook', y: 'youtube', p: 'pinterest' };

  // приветствие
  for (const l of ['hy', 'ru', 'en']) {
    await p.goto(base + '/shop/?lang=' + l, { waitUntil: 'load' }); await sleep(300);
    await fit(`/shop ${l}`);
  }
  ok(await p.evaluate(() => document.querySelector('a.cta').getAttribute('href') === '/buy/'), '/shop: кнопка ведёт на /buy/');
  ok(await p.evaluate(() => document.querySelectorAll('.stack .pc img').length === 3), '/shop: три открытки с примерами на столе');
  ok(await p.evaluate(() => { const a = document.querySelector('.prod-main'), b = document.querySelector('.prod-wall');
    const ca = a.querySelector('a.cta'), cb = b.querySelector('a.cta2'); return !!ca && !!cb && ca.getAttribute('href') === '/buy/' && cb.getAttribute('href') === '/w/' && /\$3/.test(cb.textContent)
      && b.getBoundingClientRect().height >= 100 && b.querySelectorAll('.fan img').length === 3 && a.getBoundingClientRect().height > b.getBoundingClientRect().height; }),
    '/shop: обои — вторая полноценная карточка (картинки, цена $3, кнопка на /w/), «место» крупнее и главная');
  ok(await p.evaluate(() => { const r = document.querySelector('.prod-wall .cta2').getBoundingClientRect(); return r.height >= 44 && r.bottom <= innerHeight; }), '/shop: кнопка обоев ≥ 44 px и на экране');
  ok(await p.evaluate((n) => document.querySelector('.w-meta').textContent.includes(String(n)), leftExpect), `/shop: «свободно ${leftExpect}»`);

  // все четыре канала: кнопка несёт канал, места, «продано» против sale.left, листание
  for (const folder of ['buy', 't', 'i', 'f', 'y', 'p']) {
    await p.goto(base + '/' + folder + '/', { waitUntil: 'load' }); await sleep(400);
    ok(await p.evaluate(() => document.body.dataset.page === 'insc'), `/${folder}/ страница места`);
    ok(await p.evaluate((w) => document.querySelector('a.btn.cta').getAttribute('href').startsWith('/pay/?src=' + w), want[folder]), `/${folder}/ кнопка оплаты несёт src=${want[folder]}`);
    const sp = await spotList();
    const free = sp.filter((s) => !s.sold);
    ok(sp.length === 8 && free.length === leftExpect, `/${folder}/ мест ${sp.length}, свободно ${free.length} (ждём ${leftExpect})`);
    ok(JSON.stringify(sp.filter((s) => s.sold).map((s) => s.id).sort()) === JSON.stringify([...sold].sort()), `/${folder}/ проданные: ${sp.filter((s) => s.sold).map((s) => s.id).join(',') || '—'} = ждём ${sold.join(',') || '—'}`);
    const fr = await p.evaluate(() => document.querySelector('.free').textContent);
    ok(fr.includes(String(leftExpect)) && fr.includes('8'), `/${folder}/ счётчик «${fr.trim()}»`);
    const c0 = await cur();
    ok(!!c0 && !sold.includes(c0), `/${folder}/ открыто свободное место ${c0}`);
    ok(await p.evaluate(() => document.querySelector('a.btn.cta').getAttribute('aria-disabled') === 'true'), `/${folder}/ без имени кнопка приглушена`);
  }
  for (const l of ['hy', 'ru', 'en']) {
    for (const id of ['B1', 'C1', 'C2']) {
      if (sold.includes(id)) continue;
      await p.goto(base + `/buy/?lang=${l}&s=${id}`, { waitUntil: 'load' }); await sleep(400);
      await fit(`/buy ${l} ${id} шаг 1`);
      await toStep(2); await fit(`/buy ${l} ${id} шаг 2`);
      await toStep(3); await fit(`/buy ${l} ${id} шаг 3`);
      await p.type('#nm', id === 'C1' ? 'ԱԼ' : 'ԱԼԵՔՍԱՆԴՐԱ'.slice(0, id === 'C2' ? 6 : 10)); await sleep(150);
      await fit(`/buy ${l} ${id} шаг 3 с именем`);
      await toStep(4); await fit(`/buy ${l} ${id} шаг 4`);
      ok(await p.evaluate(() => document.querySelector('#spot .stp-n b.stn') && [...document.querySelectorAll('.stn')].every((e) => e.textContent === '4')), `/buy ${l} ${id}: «Шаг 4 из 4»`);
    }
  }

  // листание: › ‹, точка, свайп — только по свободным местам, по кругу
  await p.goto(base + '/buy/', { waitUntil: 'load' }); await sleep(400);
  const free = (await spotList()).filter((s) => !s.sold).map((s) => s.id);
  await toStep(2); ok(await stepNow() === 2, 'шаг 2 «место» открыт кнопкой «Дальше»');
  ok(await p.evaluate(() => { const ph = document.querySelector('.ph').getBoundingClientRect(); return [...document.querySelectorAll('.w-top, .w-ctl button, .w-ctl a, .stp')].filter((e) => e.offsetParent).every((e) => { const r = e.getBoundingClientRect(); return r.bottom <= ph.top + 1 || r.top >= ph.bottom - 1; }); }),
    'шаг 2: ни одна кнопка и подпись не лежит поверх рисунка');
  const start = await cur(), i0 = free.indexOf(start);
  await click('.next'); await sleep(500);
  ok(await cur() === free[(i0 + 1) % free.length], `› : ${start} → ${await cur()} (ждём ${free[(i0 + 1) % free.length]})`);
  await click('.prev'); await sleep(500);
  ok(await cur() === start, `‹ : назад на ${await cur()}`);
  await click('.prev'); await sleep(500);
  ok(await cur() === free[(i0 - 1 + free.length) % free.length], `‹ по кругу: ${await cur()}`);
  const pick = free[free.length - 1];
  await click(`.spot[data-spot="${pick}"]`); await sleep(500);
  ok(await cur() === pick, `точка ${pick}: открыто ${await cur()}`);
  ok(await p.evaluate((id) => document.querySelector('.ex').getAttribute('src').endsWith(document.querySelector(`.spot[data-spot="${id}"]`).dataset.ex), pick), `${pick}: на открытке пример своего места`);
  for (const sid of sold) {
    ok(!(await click(`.spot[data-spot="${sid}"]`)), `проданное ${sid}: точка не нажимается`);
    await sleep(400); ok(await cur() === pick, `проданное ${sid}: место не сменилось`);
  }
  const box = await p.evaluate(() => { const r = document.querySelector('.stage').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; });
  const swipe = async (dx) => { await p.mouse.move(box.x, box.y); await p.mouse.down(); for (let k = 1; k <= 6; k++) await p.mouse.move(box.x + dx * k / 6, box.y + 2); await p.mouse.up(); await sleep(550); };
  const ip = free.indexOf(pick);
  await swipe(-140);
  ok(await cur() === free[(ip + 1) % free.length], `свайп влево: ${pick} → ${await cur()}`);
  await swipe(140);
  ok(await cur() === pick, `свайп вправо: назад на ${await cur()}`);
  await swipe(-30);
  ok(await cur() === pick, 'короткий сдвиг (< 56 px) место не листает');
  ok(await p.evaluate(() => !/[a-zа-яա-ֆ]/i.test(document.querySelector('.ph').textContent.replace(/[\s·]/g, '').replace(document.querySelector('.soldmark').textContent.replace(/\s/g, ''), ''))), 'на рисунке нет набранного имени (только на бирке)');

  // полный путь по каждому свободному месту: без имени к кассе не пускает, имя → бирка → /pay → Polar
  for (const s of (await spotList()).filter((x) => !x.sold)) {
    const txtA = s.type === 'couple' ? ['Ա', 'Լ'] : ['Աննա'];
    const expectText = s.type === 'couple' ? 'Ա + Լ' : txtA[0].toUpperCase();
    await p.goto(base + '/buy/?s=' + s.id, { waitUntil: 'load' }); await sleep(400);
    ok(await cur() === s.id, `${s.id}: ?s= открыл место`);
    polarHits.length = 0;
    await toStep(3);
    await click('.wnext'); await sleep(300);
    ok(p.url().includes('/buy/') && await stepNow() === 3 && await p.evaluate(() => !document.querySelector('.need').hidden), `${s.id}: без имени дальше не пускает, подсказка «напиши»`);
    if (s.type === 'couple') await p.type('#nm', txtA[0] + txtA[1]);
    else await p.type('#nm', txtA[0].toLowerCase());
    await sleep(150);
    ok(await p.evaluate(() => document.querySelector('a.btn.cta').getAttribute('aria-disabled') === 'false'), `${s.id}: текст введён — кнопка активна`);
    await click('.wnext'); await sleep(300);
    ok(await stepNow() === 4 && await p.evaluate(() => !document.querySelector('a.btn.cta').hidden && document.querySelector('.sum-name').textContent.trim().length > 0), `${s.id}: шаг 4 — проверка и кнопка оплаты`);
    await click('.wback'); await sleep(250);
    ok(await stepNow() === 3 && await p.evaluate(() => document.querySelector('#nm').value.length > 0), `${s.id}: «Назад» возвращает на имя, имя сохранено`);
    await click('.wnext'); await sleep(250);
    const tagText = await p.evaluate(() => [...document.querySelectorAll('.nmv .l')].map((x) => x.textContent).join(''));
    ok(tagText.replace(/\s/g, '') === expectText.replace(/\s/g, ''), `${s.id}: на бирке «${tagText}» (ждём «${expectText}»)`);
    const href = await p.evaluate(() => document.querySelector('a.btn.cta').getAttribute('href'));
    ok(href.includes('spot=' + s.id) && href.includes('text=' + encodeURIComponent(expectText)), `${s.id}: ссылка оплаты ${href}`);
    await Promise.all([p.waitForNavigation({ waitUntil: 'load', timeout: 8000 }).catch(() => {}), click('a.btn.cta')]);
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
  // имя длиннее места обрезается, не-буквы — «только буквы»
  await p.goto(base + '/buy/?s=A2', { waitUntil: 'load' }); await sleep(400);
  if (!sold.includes('A2')) {
    await toStep(3);
    await p.type('#nm', 'ԱԼԵՔՍԱՆԴՐԱ'); await sleep(100);
    ok(await p.evaluate(() => [...document.querySelector('#nm').value].length === 6), 'A2: имя обрезано до 6 букв');
    await p.evaluate(() => { const i = document.querySelector('#nm'); i.value = ''; i.dispatchEvent(new Event('input')); });
    await p.type('#nm', 'ANNA1'); await sleep(100);
    ok(await p.evaluate(() => !document.querySelector('.bad').hidden && document.querySelector('a.btn.cta').getAttribute('aria-disabled') === 'true'), 'A2: цифра — «только буквы», кнопка приглушена');
  }

  // /pay напрямую: проданное место и мусор не доходят до Polar
  const direct = async (qs) => { polarHits.length = 0; await p.goto(base + '/pay/' + qs, { waitUntil: 'load' }); await sleep(1700); return polarHits[0] ? new URL(polarHits[0]) : null; };
  for (const sid of sold) { const u = await direct('?src=site&spot=' + sid + '&text=TEST'); ok(u && !u.searchParams.get('custom_field_data.spot'), `/pay: проданное ${sid} не попадает в ссылку`); }
  let u = await direct('?src=tiktok&spot=A1&text=%3Cscript%3EAnna'); ok(u && u.searchParams.get('utm_source') === 'tiktok' && !/[<>]/.test(u.searchParams.get('custom_field_data.inscription') || ''), '/pay: канал t, из текста вычищено <>');
  u = await direct(''); ok(u && u.searchParams.get('utm_source') === 'site' && !u.searchParams.get('custom_field_data.spot'), '/pay без параметров: касса с utm_source=site');

  // «Спасибо»: свидетельство с именем и местом (имя — на бумаге свидетельства), без выбора — общий текст, обои — свой
  for (const l of ['hy', 'ru', 'en']) {
    await p.goto(base + '/thanks/?lang=' + l, { waitUntil: 'load' });
    await p.evaluate(() => localStorage.setItem('chka-sale-pick', JSON.stringify({ item: 'insc', spot: 'C2', where: '', text: 'ԱՐԱՄ', t: Date.now() })));
    await p.reload({ waitUntil: 'load' }); await sleep(400);
    ok(await p.evaluate(() => document.querySelector('.c-name').textContent.replace(/\s/g, '') === 'ԱՐԱՄ' && !document.querySelector('.c-place').hidden
      && document.querySelector('.c-img').getAttribute('src').endsWith('ex2-c2.webp')), `/thanks ${l}: свидетельство «ԱՐԱՄ», место C2 с примером`);
    await fit(`/thanks ${l}`);
  }
  await p.evaluate(() => localStorage.clear()); await p.reload({ waitUntil: 'load' }); await sleep(300);
  ok(await p.evaluate(() => document.querySelector('.c-name').hidden && !document.querySelector('.c-gen').hidden), '/thanks без выбора: общий текст, без имени');
  await p.goto(base + '/thanks/?item=w', { waitUntil: 'load' }); await sleep(300);
  ok(await p.evaluate(() => document.querySelector('.th-insc').hidden && !document.querySelector('.th-w').hidden), '/thanks?item=w: текст обоев');

  ok(missing.length === 0, 'нет 404' + (missing.length ? ': ' + [...new Set(missing)].join(' ') : ''));
  ok(errs.length === 0, 'ошибок JS нет' + (errs.length ? ': ' + errs.join(' | ') : ''));
  await p.close();
}

const browser = await launchOrSkip(puppeteer, { headless: 'new' });
try {
  for (const sold of [[], ['B1']]) {
    console.log(`\n== сайт, проданные: ${sold.join(',') || 'нет'} ==`);
    const dir = site(sold); const { s, port } = await serve(dir);
    try { await run(browser, 'http://localhost:' + port, sold, 8 - sold.length); } finally { s.close(); }
  }
} finally { await browser.close(); }
console.log(fails ? `\nКРАСНОЕ: ${fails}` : '\nВСЁ ЗЕЛЁНОЕ');
process.exit(fails ? 1 : 0);
