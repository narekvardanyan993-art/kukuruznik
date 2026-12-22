#!/usr/bin/env node
// Самопроверка advanceSettled (tools/check_site_settle.mjs): страница-подделка берёт картинку-спрайт лениво (new Image() в кадре) и
// «событие» (гроздь листьев) пропускает, пока картинка не пришла — как leafStep движка. Скорость загрузки картинки (0 / 150 / 700 мс)
// не должна менять итог при одинаковых файлах; без advanceSettled — меняет (тест ловит исходную ошибку); другая анимация — другой итог.
// Запуск: node tools/test_check_site_images.mjs
import { needPkg, launchOrSkip } from './testenv.mjs';
import { IMAGES_SRC, RANDOM_SRC, advanceSettled } from './check_site_settle.mjs';
const puppeteer = await needPkg('puppeteer');
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');
const INIT = () => {
  let vt = 1000, q = [];
  performance.now = () => vt;
  window.requestAnimationFrame = (cb) => { q.push(cb); return q.length; };
  window.__advance = (ms) => window.__rndAdv(() => { const n = Math.ceil(ms / 16); for (let i = 0; i < n; i++) { vt += 16; const c = q; q = []; c.forEach((cb) => cb(vt)); } });
};
// «движок»: с первого кадра запрашивает спрайт; в кадре 40 (≈ 640 мс) — порыв: листья рождаются, только если спрайт уже загружен
const PAGE = (extra) => `<body><script>
var im = null, leaves = 0, frames = 0;
function frame(now) { frames++; if (!im) { im = new Image(); im.src = '/leaf.png?x=' + Math.random(); }
  if (frames === 40 && im.complete && im.naturalWidth) leaves = ${extra ? 9 : 5};
  requestAnimationFrame(frame); }
frame(performance.now());</script>`;   // первая отрисовка при загрузке (как frame(performance.now()) в движке)
const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
async function leavesFor(delayMs, { settled, extra = false }) {
  const page = await browser.newPage();
  await page.evaluateOnNewDocument(RANDOM_SRC); await page.evaluateOnNewDocument(IMAGES_SRC); await page.evaluateOnNewDocument(INIT);
  await page.setRequestInterception(true);
  page.on('request', (r) => {
    const u = r.url();
    if (u.endsWith('/page')) r.respond({ status: 200, contentType: 'text/html', body: PAGE(extra) });
    else if (u.includes('/leaf.png')) setTimeout(() => r.respond({ status: 200, contentType: 'image/png', body: PNG }).catch(() => {}), delayMs);
    else r.respond({ status: 404, body: '' });
  });
  await page.goto('http://t.test/page', { waitUntil: 'domcontentloaded' });
  // в кадрах (≈2 с): в обычной проверке между кусками реальное время идёт
  if (settled) await advanceSettled(page, 2000);
  else { await new Promise((r) => setTimeout(r, 300)); await page.evaluate(() => window.__advance(2000)); }   // как «sleep(3000)» проверки перед adv
  const n = await page.evaluate(() => leaves); await page.close(); return n;
}
try {
  const ok = []; for (const d of [0, 150, 700]) ok.push(await leavesFor(d, { settled: true }));
  rec('с advanceSettled итог не зависит от скорости загрузки картинки', new Set(ok).size === 1 && ok[0] === 5, ok.join(','));
  const raw = []; for (const d of [0, 700]) raw.push(await leavesFor(d, { settled: false }));
  rec('контроль: без advanceSettled итог зависит от загрузки (тест ловит исходную ошибку)', new Set(raw).size > 1, raw.join(','));
  rec('другая анимация (другое число листьев) — итог другой (проверка остаётся красной)', (await leavesFor(0, { settled: true, extra: true })) !== ok[0]);
  // видео: пока клип не готов — «ждут» > 0; битый клип (ошибка) не должен вешать ожидание
  const pv = await browser.newPage();
  await pv.evaluateOnNewDocument(IMAGES_SRC); await pv.evaluateOnNewDocument(RANDOM_SRC); await pv.evaluateOnNewDocument(INIT);
  await pv.setRequestInterception(true);
  pv.on('request', (r) => { const u = r.url(); if (u.endsWith('/page')) r.respond({ status: 200, contentType: 'text/html', body: '<body>' }); else if (u.includes('/v.mp4')) setTimeout(() => r.respond({ status: 200, contentType: 'video/mp4', body: Buffer.from('not a video') }).catch(() => {}), 600); else r.respond({ status: 404, body: '' }); });
  await pv.goto('http://t.test/page', { waitUntil: 'domcontentloaded' });
  await pv.evaluate(() => { const v = document.createElement('video'); v.preload = 'auto'; v.src = '/v.mp4'; document.body.appendChild(v); });
  const during = await pv.evaluate(() => window.__imgPending());
  await advanceSettled(pv, 100);
  const after = await pv.evaluate(() => window.__imgPending());
  rec('видео в загрузке учитывается, после ответа (даже с ошибкой) ожидание заканчивается', during > 0 && after === 0, `${during}/${after}`);
  await pv.close();
} finally { await browser.close(); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
