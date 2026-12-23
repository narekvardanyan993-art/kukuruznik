#!/usr/bin/env node
// Проверка новогодней открытки ny/ — Chrome и WebKit (Playwright), телефоны 375×667 и 390×844. Красное → код 1.
//   node tools/test_ny.mjs [--engine chrome|webkit] [--size 375|390] [--shots ПАПКА]
// Chrome: системный Google Chrome или PUPPETEER_EXECUTABLE_PATH; WebKit: node node_modules/playwright-core/cli.js install webkit
import http from 'http';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { needPkg } from './testenv.mjs';
const pw = await needPkg('playwright-core');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (n) => { const i = process.argv.indexOf(n); return i > 0 ? process.argv[i + 1] : null; };
const only = arg('--engine'), size = arg('--size'), shots = arg('--shots'); if (shots) fs.mkdirSync(shots, { recursive: true });
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.mp3': 'audio/mpeg' };
const srv = http.createServer((q, r) => {
  let f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0])); if (f.endsWith('/')) f += 'index.html';
  fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); r.end(); } else { r.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' }); r.end(b); } });
});
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const URL0 = `http://127.0.0.1:${srv.address().port}/ny/`;
const link = (s, l, to, from = '') => '#k' + Buffer.from(s + l + '\n' + to + (from ? '\n' + from : '')).toString('base64url') + '1';
const nap = (ms) => new Promise((ok) => setTimeout(ok, ms));
let red = 0, green = 0;
const ok = (c, name, info = '') => { if (c) green++; else { red++; console.log('  КРАСНОЕ', name, info); } };

async function suite(name, browser) {
  const phone = (w, h, more = {}) => browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: shots ? 2 : 1, isMobile: true, hasTouch: true, ...more });
  const page = async (c) => {
    const p = await c.newPage(); p.errs = []; p.net = []; p.bytes = 0; p.wait = [];
    p.on('pageerror', (e) => p.errs.push(String(e.message))); p.on('console', (m) => { if (m.type() === 'error') p.errs.push(m.text()); });
    p.on('request', (q) => p.net.push(q.url() + ' ' + (q.postData() || '')));
    p.on('response', (r) => p.wait.push(r.body().then((b) => { p.bytes += b.length; }, () => {})));
    return p;
  };
  const open = async (p, hash) => { await p.goto('about:blank'); await p.goto(URL0 + hash); await p.waitForFunction(() => document.documentElement.classList.contains('ok')); };
  // дошло до конца: буквы на месте, две строки видны
  const unseal = async (p) => { await p.click('#seal'); await p.waitForSelector('#after:not([hidden])', { timeout: 40000 }); await nap(400); };
  const geo = (p) => p.evaluate(() => {
    const st = document.getElementById('stage').getBoundingClientRect(), g = document.getElementById('greet'), V = window.__ny.view, sc = window.__ny.state().scene;
    const rows = [...g.querySelectorAll('.g,.sub,.n,.f')].map((e) => { const r = document.createRange(); r.selectNodeContents(e); const b = r.getBoundingClientRect(); return { c: e.className, l: b.left - st.left, r: b.right - st.left, t: b.top - st.top, b: b.bottom - st.top, fs: parseFloat(getComputedStyle(e).fontSize) }; });
    const spire = ({ a: 568, c: 470, f: 700 }[sc] - V.y) * V.s, n = g.querySelector('.n');
    return { w: st.width, h: st.height, rows, spire, name: n && [...n.querySelectorAll('.w')].map((w) => w.textContent).join(' '), full: g.querySelector('.sr').textContent, dim: [...g.querySelectorAll('.w > span')].filter((s) => +getComputedStyle(s).opacity < 0.99).length, scroll: document.documentElement.scrollWidth, tags: g.querySelectorAll('img,script,svg,iframe,b,a').length };
  });
  const inSky = (g, tag) => {
    ok(g.rows.every((r) => r.l >= 4 && r.r <= g.w - 4 && r.t >= 0), tag + ': не вылезает', JSON.stringify(g.rows)); ok(g.rows.every((r) => r.b <= g.spire + 2), tag + ': в небе, не на стенах', g.spire + ' ' + JSON.stringify(g.rows));
    ok(g.rows.every((r) => r.fs >= 10.5), tag + ': буквы читаемы', JSON.stringify(g.rows.map((r) => r.fs))); ok(g.scroll <= g.w + 1, tag + ': нет сдвига вбок');
  };
  for (const [w, h] of [[375, 667], [390, 844]].filter((x) => !size || +size === x[0])) {
    const c = await phone(w, h), p = await page(c), at = `${name} ${w}×${h}`;
    // --- три алфавита, имя не уходит на сервер ---
    let k = 0;
    for (const [s, l, to, from] of [['a', 0, 'Անահիտ', 'Նարեկ'], ['c', 1, 'Александра', 'Нарек и Лилит'], ['f', 2, 'Elizabeth', 'Narek']]) {
      p.net.length = 0; p.bytes = 0; p.wait = []; const hash = link(s, l, to, from); await open(p, hash);
      const adr = await p.evaluate(() => [location.href, JSON.stringify(performance.getEntries()), document.title, document.documentElement.lang].join(' '));
      ok(!adr.includes('#'), `${at} ${to}: имя убрано из адреса и замеров до счётчика`, (adr.match(/.{60}#.{20}/) || [''])[0]); ok(adr.endsWith(['hy', 'ru', 'en'][l]), `${at} ${to}: язык ссылки`, adr);
      if (shots) await p.screenshot({ path: `${shots}/${name}-${w}-${++k}-seal.png` });
      const slip = await p.evaluate(() => { const e = document.getElementById('slipName'), r = document.createRange(); r.selectNodeContents(e); const b = r.getBoundingClientRect(), s = document.querySelector('.slip').getBoundingClientRect(); return [e.textContent, b.left, b.right, s.bottom, innerWidth]; });
      ok(slip[0] === to && slip[1] > 4 && slip[2] < slip[4] - 4, `${at} ${to}: обложка`, slip.join());
      await unseal(p); await Promise.all(p.wait); const g = await geo(p);
      ok(g.name === to && g.full.includes('Շնորհավոր Նոր') && g.full.includes(from), `${at} ${to}: поздравление`, g.full); ok(g.dim === 0, `${at} ${to}: все буквы проявились`, g.dim); inSky(g, `${at} ${to}`);
      ok(p.bytes < 1.5 * 1048576, `${at} ${to}: загрузка ≤ 1,5 МБ`, p.bytes); if (w === 390) console.log(`  ${name}: открытка ${s} — ${(p.bytes / 1024).toFixed(0)} КБ вместе со звуком`);
      const leak = p.net.filter((u) => u.includes(hash.slice(2, 14)) || decodeURIComponent(u).includes(to)); ok(leak.length === 0, `${at} ${to}: в запросах нет имени`, leak.join());
      ok(await p.evaluate(() => document.getElementById('own').textContent.length > 3 && document.querySelector('#after .old').getAttribute('href') === '/' && document.querySelectorAll('#after a').length === 2), `${at}: две строки после открытки`);
      if (shots) await p.screenshot({ path: `${shots}/${name}-${w}-${k}-card.png` });
    }
    // --- перезагрузка не теряет открытку; «Отправить свою» ведёт на чистую страницу ---
    await p.reload(); ok(await p.evaluate(() => document.documentElement.classList.contains('get') && document.getElementById('slipName').textContent === 'Elizabeth'), `${at}: перезагрузка`);
    await unseal(p); await p.click('#own'); await p.waitForFunction(() => document.documentElement.className.includes('send') && window.__ny); ok(true, 'own');
    await p.goBack(); await p.waitForFunction(() => document.documentElement.classList.contains('get') && window.__ny); ok(true, 'назад к открытке');
    await p.evaluate((x) => { location.hash = x; }, link('a', 0, 'Նոր')); await p.waitForFunction(() => window.NY.card && window.NY.card.to === 'Նոր' && window.__ny); ok(true, 'новая ссылка в той же вкладке');
    // --- длинные имена во всех сценах ---
    for (const s of 'acf') for (const to of ['Щ'.repeat(24), 'WWWWWWWWWWW WWWWWWWWWWWW', 'Մ'.repeat(24), 'Մարիամ-Աննա Տեր-Պետրոսյան']) { await open(p, link(s, 1, to, 'Ш'.repeat(24))); ok(await p.evaluate(() => { const r = document.createRange(); r.selectNodeContents(document.getElementById('slipName')); const b = r.getBoundingClientRect(); return b.left > 4 && b.right < innerWidth - 4; }), `${at} ${s}: длинное имя на обложке`); if (s === 'c') await unseal(p); else { await p.click('#seal'); await p.waitForSelector('#greet .n'); } const g = await geo(p); inSky(g, `${at} ${s} длинное ${to.slice(0, 6)}`); ok([...g.name].length <= 24, 'до 24 знаков', g.name); if (shots && s === 'c' && to[0] === 'Մ' && to[1] === 'ա') await p.screenshot({ path: `${shots}/${name}-${w}-long.png` }); }
    // --- код в имени — просто текст ---
    for (const bad of ['<img src=x onerror=x()>', '"><svg onload=__x=1>', "'+__x+'&lt;b&gt;", '</p><script>__x=1//']) { await open(p, link('a', 0, bad, '<b onclick=__x=1>hi</b>')); await unseal(p); const g = await geo(p), x = await p.evaluate(() => typeof window.__x + typeof window.x); ok(g.name === bad && g.tags === 0 && x === 'undefinedundefined', `${at}: код в имени — текст`, g.name + ' ' + g.tags + x); }
    await open(p, link('a', 0, '\u202eabc\u0000\u200b  d\r', 'x')); ok((await p.textContent('#slipName')) === 'abc d', `${at}: невидимые знаки убраны`);
    for (const h0 of ['#zzz', '#k%%%1', '#kAAAA1', '#k' + 'A'.repeat(900) + '1', '#k' + Buffer.from('z0\nX').toString('base64url') + '1']) { await open(p, h0); ok(await p.evaluate(() => document.documentElement.className.includes('send')), `${at}: битая ссылка → своя открытка`, h0.slice(0, 12)); }
    ok(p.errs.length === 0, `${at}: ошибок в консоли нет`, p.errs.join(' | ')); await c.close();

    // --- отправитель ---
    const c2 = await phone(w, h, { acceptDownloads: true }), q = await page(c2);
    await q.addInitScript(() => { window.__sh = []; Object.defineProperty(navigator, 'share', { configurable: true, value: (d) => { window.__sh.push({ url: d.url, text: d.text, files: d.files && d.files.map((f) => [f.name, f.type, f.size]) }); return Promise.resolve(); } }); Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true }); });
    await open(q, ''); await Promise.all(q.wait); ok(q.bytes < 1.5 * 1048576, `${at}: первая загрузка ≤ 1,5 МБ`, q.bytes); if (w === 390) console.log(`  ${name}: страница отправителя — ${(q.bytes / 1024).toFixed(0)} КБ`);
    ok((await q.evaluate(() => document.documentElement.lang)) === 'hy', `${at}: по умолчанию армянский`);
    await q.click('#send'); ok(await q.evaluate(() => window.__sh.length === 0 && document.activeElement.id === 'to'), `${at}: без имени не отправляет`);
    await q.fill('#to', 'Ա'.repeat(40)); await nap(150); ok((await q.inputValue('#to')).length === 24, `${at}: не больше 24 знаков`);
    await q.fill('#to', 'Գոհար'); await q.fill('#from', 'Լևոն'); await q.click('[data-s="c"]'); await nap(1600); inSky(await geo(q), `${at} отправитель`);
    ok(await q.evaluate(() => { const r = document.getElementById('send').getBoundingClientRect(); return r.bottom <= innerHeight && r.right <= innerWidth && r.height >= 44; }), `${at}: кнопка на экране`);
    if (shots) await q.screenshot({ path: `${shots}/${name}-${w}-send.png` });
    await q.click('#send'); await q.waitForSelector('#ready:not([hidden])'); const sh = (await q.evaluate(() => window.__sh))[0];
    ok(/\/ny\/#k[\w-]+1$/.test(sh.url) && !/Գոհար|Լևոն/.test(sh.text), `${at}: «Поделиться» получает ссылку`, JSON.stringify(sh)); ok(await q.evaluate(() => document.querySelectorAll('#panel a').length === 1 && document.querySelector('#panel a').getAttribute('href') === '/shop/' && !/[$֏₽]|\d/.test(document.getElementById('ready').textContent)), `${at}: одна ссылка на лавку, цен нет`);
    await nap(700); if (shots) await q.screenshot({ path: `${shots}/${name}-${w}-ready.png` });
    // картинка
    const pic = await q.evaluate(async () => { const f = await window.__ny.picture(), i = new Image(); i.src = URL.createObjectURL(f); await i.decode(); const d = await new Promise((r) => { const x = new FileReader(); x.onload = () => r(x.result); x.readAsDataURL(f); }); return [i.naturalWidth, i.naturalHeight, f.type, f.size, d.split(',')[1]]; });
    ok(pic[0] === 1080 && pic[1] === 1920 && pic[2] === 'image/jpeg' && pic[3] > 150000, `${at}: картинка 1080×1920`, pic.slice(0, 4).join()); if (shots) fs.writeFileSync(`${shots}/${name}-${w}-story.jpg`, Buffer.from(pic[4], 'base64'));
    const coarse = await q.evaluate(() => matchMedia('(pointer: coarse)').matches);
    if (coarse) { await q.click('#save'); await nap(500); const f = (await q.evaluate(() => window.__sh)).at(-1).files; ok(f && f[0][0] === 'chka-ny.jpg' && f[0][2] > 150000, `${at}: «Сохранить картинку» отдаёт файл`, JSON.stringify(f)); }
    else { const [d] = await Promise.all([q.waitForEvent('download', { timeout: 15000 }), q.click('#save')]); ok(d.suggestedFilename() === 'chka-ny.jpg', `${at}: «Сохранить картинку» скачивает файл`); }
    // ссылка туда и обратно
    await open(q, new URL(sh.url).hash); await unseal(q); const g2 = await geo(q); ok(g2.name === 'Գոհար' && g2.full.includes('Լևոն'), `${at}: ссылка туда и обратно`, g2.full);
    // вихрь и наклон
    const before = await q.evaluate(() => window.__ny.wind()); await q.touchscreen.tap(w / 2, h * 0.55); const blow = await q.evaluate(() => window.__ny.wind()); ok(blow > before + 500, `${at}: касание поднимает снег`, before + ' → ' + blow);
    await nap(5200); const calmed = await q.evaluate(() => window.__ny.wind()); ok(calmed < blow * 0.2, `${at}: снег успокаивается`, calmed);
    const tl = await q.evaluate(async () => { const T = window.__ny.tilt; T.live = true; T.gx = 1; await new Promise((r) => setTimeout(r, 1500)); return T.x; }); ok(tl > 0.6, `${at}: наклон двигает слои`, tl);
    const st = await q.evaluate(async () => { const s = window.__ny.stat; s.n = s.js = s.max = 0; await new Promise((r) => setTimeout(r, 3000)); return { n: s.n, avg: s.js / s.n, max: s.max }; }); console.log(`  ${at}: скрипт кадра ${st.avg.toFixed(2)} мс в среднем, ${st.max.toFixed(1)} мс худший, кадров ${(st.n / 3).toFixed(0)}/с (без видеокарты)`); ok(st.avg < 6, `${at}: кадр не ждёт скрипт`, st.avg);
    ok(q.errs.length === 0, `${at}: отправитель без ошибок`, q.errs.join(' | ')); await c2.close();

    // --- нет «Поделиться» → копирование ---
    const c3 = await phone(w, h), z = await page(c3); await z.addInitScript(() => { try { delete Navigator.prototype.share; } catch (e) {} Object.defineProperty(navigator, 'share', { configurable: true, value: undefined }); window.__cp = []; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: (t) => { window.__cp.push(t); return Promise.resolve(); } } }); });
    await open(z, ''); await z.fill('#to', 'Լիլիթ'); await z.click('#send'); await z.waitForSelector('#ready:not([hidden])'); await nap(200); ok(await z.evaluate(() => /#k[\w-]+1$/.test(window.__cp[0]) && document.getElementById('said').textContent === 'Հղումը պատճենված է'), `${at}: запасной путь — копия ссылки`); await c3.close();

    // --- «уменьшить движение» ---
    const c4 = await phone(w, h, { reducedMotion: 'reduce' }), m = await page(c4); await open(m, link('f', 0, 'Հասմիկ', 'Տիգրան')); await unseal(m); await nap(3000); const g4 = await geo(m); ok(g4.name === 'Հասմիկ' && g4.dim === 0 && await m.evaluate(() => document.getElementById('seal').hidden), `${at}: меньше движения — всё читается`, JSON.stringify(g4)); inSky(g4, `${at} меньше движения`);
    const a = await m.screenshot(), n0 = await m.evaluate(() => window.__ny.stat.n); await nap(1200); ok(n0 === 0 && Buffer.compare(a, await m.screenshot()) === 0, `${at}: меньше движения — картинка стоит`); if (shots) await m.screenshot({ path: `${shots}/${name}-${w}-calm.png` }); await c4.close();
  }
}
let ran = 0;
for (const [name, start] of [
  ['chrome', () => pw.chromium.launch({ ...(process.env.PUPPETEER_EXECUTABLE_PATH ? { executablePath: process.env.PUPPETEER_EXECUTABLE_PATH } : { channel: 'chrome' }), args: ['--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] })],
  ['webkit', () => pw.webkit.launch()]]) {
  if (only && only !== name) continue;
  let b; try { b = await start(); } catch (e) { console.log(`пропущено: нет ${name} (${String(e.message).split('\n')[0].slice(0, 90)})`); continue; }
  console.log(`${name} ${b.version()}`); ran++; try { await suite(name, b); } catch (e) { red++; console.log('  КРАСНОЕ сбой', e.stack.split('\n').slice(0, 6).join('\n')); } await b.close();
}
srv.close();
console.log(red ? `КРАСНОЕ: ${red}, зелёных ${green}` : ran ? `ЗЕЛЁНОЕ: ${green} проверок, движков ${ran}` : 'пропущено: нет ни одного браузера');
process.exit(red ? 1 : 0);
