#!/usr/bin/env node
// Проверка новогодней открытки ny/ (второй проход) — Chrome и WebKit (Playwright), телефоны 375×667 и 390×844. Красное → код 1.
//   node tools/test_ny.mjs [--engine chrome|webkit] [--size 375|390] [--shots ПАПКА]
//   node tools/test_ny.mjs --film ПАПКА [--engine …] [--scene a|b|f] [--calm]   — записи по 10 с (начало, открытие, сцена), нужен ffmpeg в PATH
// Часы страницы — свои (performance.now и requestAnimationFrame шагает проверка): результат не зависит от скорости машины.
// Chrome: системный Google Chrome или PUPPETEER_EXECUTABLE_PATH; WebKit: node node_modules/playwright-core/cli.js install webkit
import http from 'http';
import fs from 'fs';
import path from 'path';
import { spawn } from 'child_process';
import { fileURLToPath } from 'url';
import { needPkg } from './testenv.mjs';
const pw = await needPkg('playwright-core');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (n) => { const i = process.argv.indexOf(n); return i > 0 ? process.argv[i + 1] : null; };
const only = arg('--engine'), size = arg('--size'), shots = arg('--shots'), filmDir = arg('--film'), sceneOnly = arg('--scene'), calmFilm = process.argv.includes('--calm'); if (shots) fs.mkdirSync(shots, { recursive: true });
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.css': 'text/css', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.mp3': 'audio/mpeg' };
const srv = http.createServer((q, r) => {
  let f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0])); if (f.endsWith('/')) f += 'index.html';
  fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); r.end(); } else { r.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' }); r.end(b); } });
});
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const URL0 = `http://127.0.0.1:${srv.address().port}/ny/`;
const link = (s, l, to, from = '') => '#k' + Buffer.from(s + l + '\n' + to + (from ? '\n' + from : '')).toString('base64url') + '1';
const nap = (ms) => new Promise((ok) => setTimeout(ok, ms));
const CLOCK = () => { window.__raf = window.requestAnimationFrame.bind(window); let T = 1000, id = 0, sd = 5; const q = new Map(); performance.now = () => T; window.requestAnimationFrame = (f) => { q.set(++id, f); return id; }; window.cancelAnimationFrame = (i) => q.delete(i); Math.random = () => { sd = (sd * 16807) % 2147483647; return sd / 2147483647; }; window.__tick = (ms) => { T += ms; const l = [...q.values()]; q.clear(); l.forEach((f) => f(T)); return T; }; };
// последние шаги — внутри настоящих кадров браузера: иначе WebKit на снимке отдаёт холст прошлого кадра
const go = (p, ms, step = 100) => p.evaluate(([n, s]) => { const k = Math.min(n, 3); for (let i = 0; i < n - k; i++) __tick(s); return new Promise((ok) => { let j = 0; const f = () => { if (j++ < k) { __tick(s); __raf(f); } else ok(); }; __raf(f); }); }, [Math.round(ms / step), step]);
const phone = (browser, w, h, more = {}) => browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: shots ? 2 : 1, isMobile: true, hasTouch: true, ...more });
const tapEnv = (p) => { const v = p.viewportSize(); return p.touchscreen.tap(v.width / 2, v.height / 2); };
const isReady = (p) => p.waitForFunction(() => document.documentElement.classList.contains('ok'), null, { polling: 50 });
const SHARE = () => { window.__sh = []; Object.defineProperty(navigator, 'share', { configurable: true, value: (d) => { window.__sh.push({ url: d.url, text: d.text, at: performance.now(), files: d.files && d.files.map((f) => [f.name, f.type, f.size]) }); return Promise.resolve(); } }); Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true }); };
let red = 0, green = 0;
const ok = (c, name, info = '') => { if (c) green++; else { red++; console.log('  КРАСНОЕ', name, String(info).slice(0, 400)); } };

async function suite(name, browser) {
  const page = async (c, init) => {
    const p = await c.newPage(); p.errs = []; p.net = []; p.size = {}; p.wait = []; await p.addInitScript(CLOCK); if (init) await p.addInitScript(init);
    p.on('pageerror', (e) => p.errs.push(String(e.message))); p.on('console', (m) => { if (m.type() === 'error') p.errs.push(m.text()); });
    p.on('request', (q) => p.net.push(q.url() + ' ' + (q.postData() || ''))); p.on('response', (r) => p.wait.push(r.body().then((b) => { p.size[new URL(r.url()).pathname] = b.length; }, () => {}))); return p;
  };
  const weigh = async (p) => { await Promise.all(p.wait); let a = 0, b = 0; for (const [f, n] of Object.entries(p.size)) if (/-[htw]\.webp$/.test(f)) b += n; else a += n; return [a, b]; };
  const open = async (p, hash) => { await p.goto('about:blank'); await p.goto(URL0 + hash); await isReady(p); };
  const arrive = async (p) => { await p.evaluate(() => __ny.actors()); await go(p, 2600); };
  const unseal = async (p, ms = 7600) => { await arrive(p); await tapEnv(p); await go(p, ms); };
  const geo = (p) => p.evaluate(() => { const V = __ny.view, B = __ny.boxes(); return { w: V.w, h: V.h, rows: B, spire: __ny.spire(), name: B.filter((b) => b.c === 'n').map((b) => b.text).join('|'), full: document.getElementById('greet').textContent, written: __ny.written(), scroll: document.documentElement.scrollWidth, iw: innerWidth, tags: document.querySelectorAll('#greet *, #envName *').length }; });
  const inSky = (g, tag) => {
    ok(g.rows.length > 0 && g.rows.every((r) => r.l >= 4 && r.r <= g.w - 4 && r.t >= 0), tag + ': не вылезает', JSON.stringify(g.rows)); ok(g.rows.every((r) => r.b <= g.spire + 4), tag + ': в небе, не на стенах', g.spire + ' ' + JSON.stringify(g.rows));
    ok(g.rows.every((r) => r.px >= 10), tag + ': буквы читаемы', JSON.stringify(g.rows.map((r) => r.px))); ok(g.scroll <= g.iw + 1, tag + ': нет сдвига вбок');
  };
  const join = (t) => t.replace(/\|/g, ''), same = (g, to) => join(g.name).replace(/ /g, '') === to.replace(/ /g, '');
  for (const [w, h] of [[375, 667], [390, 844]].filter((x) => !size || +size === x[0])) {
    const c = await phone(browser, w, h), p = await page(c), at = `${name} ${w}×${h}`; let k = 0;
    // --- получатель: три алфавита, порядок и длина открытия, имя не уходит на сервер ---
    for (const [s, l, to, from] of [['a', 0, 'Սոնա', 'Արամ'], ['b', 1, 'Александра', 'Арам и Сона'], ['f', 2, 'Elizabeth', 'Aram']]) {
      p.net.length = 0; p.size = {}; p.wait = []; const hash = link(s, l, to, from), t = `${at} ${s} ${to}`; await open(p, hash); const [w1] = await weigh(p); ok(w1 < 1.5 * 1048576, `${t}: первая загрузка ≤ 1,5 МБ`, w1);
      const adr = await p.evaluate(() => [location.href, JSON.stringify(performance.getEntries()), document.title, document.documentElement.lang].join(' '));
      ok(!adr.includes('#'), `${t}: имя убрано из адреса и замеров до счётчика`, (adr.match(/.{60}#.{20}/) || [''])[0]); ok(adr.endsWith(['hy', 'ru', 'en'][l]), `${t}: язык ссылки`);
      await arrive(p); if (shots) await p.screenshot({ path: `${shots}/${name}-${w}-${++k}-env.png` });
      const ad = await p.evaluate(() => [document.getElementById('envName').textContent, __ny.addr()]); ok(ad[0] === to && ad[1].l > 4 && ad[1].r < ad[1].w - 6 && ad[1].b < ad[1].h, `${t}: имя на конверте`, JSON.stringify(ad));
      ok(await p.evaluate(() => getComputedStyle(document.querySelector('.addr')).visibility === 'visible' && getComputedStyle(document.querySelector('.rear')).visibility === 'hidden'), `${t}: конверт лежит адресом вверх`); await tapEnv(p); const log = [];
      for (let i = 0; i < 80; i++) { await go(p, 100); log.push(await p.evaluate(() => [__ny.S.night, __ny.S.lights, __ny.hero.live, __ny.boxes().length > 0, __ny.boxes().length > 0 && __ny.written()])); if (shots && [5, 11, 18, 24, 33, 43].includes(i)) await p.screenshot({ path: `${shots}/${name}-${w}-${k}-o${i}.png` }); }
      const first = (f) => (log.findIndex(f) + 1) / 10, T = { night: first((x) => x[0] >= 1), lit: first((x) => x[1] >= 1), hero: first((x) => x[2]), sky: first((x) => x[3]), end: first((x) => x[4]) };
      ok(T.night > 0 && T.night < T.lit && T.hero > T.night && T.sky > T.hero && T.end > T.sky, `${t}: порядок ночь → огни → герой → поздравление`, JSON.stringify(T)); ok(T.end >= 5 && T.end <= 7, `${t}: открытие 5–7 с`, T.end); if (w === 390) console.log(`  ${name} ${s}: открытие ${T.end} с`, JSON.stringify(T));
      const snd = await p.evaluate(() => [...new Set(__ny.sounds.log.map((x) => x[1]))]); ok(['s-card', 's-tear', 's-slide', 's-dark', 's-click', 's-settle', 's-pen', 'hum', 'wind'].every((n) => snd.includes(n)), `${t}: звук на каждом шаге`, snd.join());
      const g = await geo(p); ok(same(g, to) && g.full.includes('Շնորհավոր Նոր') && g.full.includes(from) && g.written, `${t}: поздравление`, JSON.stringify([g.name, g.full])); inSky(g, t);
      const [a1, a2] = await weigh(p); if (w === 390) console.log(`  ${name}: открытка ${s} — ${(a1 / 1024).toFixed(0)} КБ и ${(a2 / 1024).toFixed(0)} КБ героев следом`);
      const leak = p.net.filter((u) => u.includes(hash.slice(2, 14)) || decodeURIComponent(u).includes(to)); ok(leak.length === 0, `${t}: в запросах нет имени`, leak.join());
      ok(await p.evaluate(() => { const a = [...document.querySelectorAll('#after a')], r = a[1].getBoundingClientRect(); return a.length === 2 && a[0].textContent.length > 3 && a[1].getAttribute('href') === '/' && r.bottom <= innerHeight && !document.getElementById('after').hidden; }), `${t}: две строки после открытки`);
      ok(await p.evaluate(() => { const V = __ny.view, b = __ny.heroBox(), o = document.getElementById('own').getBoundingClientRect(); return (b[1] + b[3] * 0.72) / V.d <= o.top && b[0] / V.d < V.w * 0.8; }), `${t}: герой виден целиком над кнопкой`, await p.evaluate(() => JSON.stringify([__ny.heroBox(), __ny.view.d, document.getElementById('own').getBoundingClientRect().top])));
      if (shots) await p.screenshot({ path: `${shots}/${name}-${w}-${k}-card.png` });
      const jpg = (await p.screenshot({ type: 'jpeg', quality: 80 })).length; ok(jpg > w * h * 0.12, `${t}: на экране рисунок, а не пустой холст`, jpg);
      // герой: 10 секунд без стоп-кадра дольше секунды (снег на это время спрятан)
      const st = await p.evaluate(() => { __ny.still(true); let a = null, run = 0, worst = 0, sum = 0; for (let i = 0; i < 100; i++) { __tick(100); const b = __ny.peek(); if (a) { let n = 0; for (let j = 0; j < b.length; j += 4) { const d = Math.abs(b[j] - a[j]) + Math.abs(b[j + 1] - a[j + 1]) + Math.abs(b[j + 2] - a[j + 2]); if (d > 24) n++; } const f = n / (b.length / 4); sum += f; run = f < 0.0016 ? run + 0.1 : 0; worst = Math.max(worst, run); } a = b; } __ny.still(false); return [worst, sum / 99]; });
      ok(st[0] <= 1.001, `${t}: герой не стоит дольше 1 с`, st.join()); if (w === 390) console.log(`  ${name} ${s}: герой — самая долгая пауза ${st[0].toFixed(1)} с`);
      // касание
      const b0 = await p.evaluate(() => [__ny.wind(), __ny.S.cover]); await p.touchscreen.tap(w * 0.5, h * 0.55); const b1 = await p.evaluate(() => [__ny.wind(), __ny.state().clump, __ny.hero.tap, __ny.hero.boost]); await go(p, 900); if (shots) await p.screenshot({ path: `${shots}/${name}-${w}-${k}-tap.png` });
      ok(b1[0] > b0[0] + 500 && b1[1] > 10, `${t}: касание — вихрь и снег с ветки`, b1.join()); ok(s === 'b' ? b1[2] >= 0 : b1[3] > 0.8, `${t}: герой откликается`, b1.join()); await go(p, 5200); ok((await p.evaluate(() => __ny.wind())) < b1[0] * 0.25, `${t}: снег успокаивается`);
      const cv = await p.evaluate(() => __ny.S.cover); await go(p, 8000); ok(cv > b0[1] && (await p.evaluate(() => __ny.S.cover)) > cv + 0.05 || cv >= 1, `${t}: снег копится`, cv);
      if (s === 'b') { ok((await p.evaluate(() => __ny.hero.tap)) === -1, `${t}: собака снова живёт сама`); const tl = await p.evaluate(() => { const T = __ny.tilt; T.live = true; T.gx = 1; for (let i = 0; i < 15; i++) __tick(100); T.live = false; return T.x; }); ok(tl > 0.6, `${t}: наклон двигает слои`, tl); }
    }
    // --- перезагрузка, «Отправить свою», назад, новая ссылка ---
    await p.reload(); await isReady(p); ok(await p.evaluate(() => document.getElementById('envName').textContent === 'Elizabeth'), `${at}: перезагрузка`);
    await unseal(p); await p.click('#own'); await p.waitForFunction(() => document.documentElement.className.includes('send') && window.__ny, null, { polling: 50 }); ok(true, 'own'); await p.goBack(); await p.waitForFunction(() => document.documentElement.classList.contains('get') && window.__ny, null, { polling: 50 }); ok(true, 'назад');
    await p.evaluate((x) => { location.hash = x; }, link('a', 0, 'Սոնա')); await p.waitForFunction(() => window.NY.card && window.NY.card.to === 'Սոնա' && window.__ny, null, { polling: 50 }); ok(true, 'новая ссылка');
    // --- длинные имена во всех сценах; старая сцена c открывается как b ---
    for (const s of 'abf') for (const to of ['Щ'.repeat(24), 'WWWWWWWWWWW WWWWWWWWWWWW', 'Մ'.repeat(24), 'Սոնա-Մարիամ Արամյան-Սոն']) {
      await open(p, link(s, 1, to, 'Ш'.repeat(24))); await arrive(p); const a = await p.evaluate(() => __ny.addr()); ok(a.l > 4 && a.r < a.w - 6 && a.b < a.h - 2, `${at} ${s}: длинное имя на конверте`, JSON.stringify(a)); if (shots && s === 'b' && to[0] === 'Ս') await p.screenshot({ path: `${shots}/${name}-${w}-long-env.png` });
      await tapEnv(p); await go(p, 7600, 200); const g = await geo(p); inSky(g, `${at} ${s} длинное ${to.slice(0, 6)}`); ok(same(g, to), `${at}: длинное имя целиком`, g.name); if (shots && s === 'b' && to[0] === 'Ս') await p.screenshot({ path: `${shots}/${name}-${w}-long.png` });
    }
    await open(p, link('c', 0, 'Սոնա')); ok(await p.evaluate(() => __ny.state().scene === 'b'), `${at}: старая ссылка на улицу → собака`);
    // --- код в имени — просто текст ---
    for (const bad of ['<img src=x onerror=x()>', '"><svg onload=__x=1>', "'+__x+'&lt;b&gt;", '</p><script>__x=1//']) { await open(p, link('a', 0, bad, '<b onclick=__x=1>hi</b>')); await unseal(p, 7600); const g = await geo(p), x = await p.evaluate(() => typeof window.__x + typeof window.x + document.getElementById('envName').textContent); ok(same(g, bad) && g.full.includes(bad) && g.tags === 0 && x === 'undefinedundefined' + bad, `${at}: код в имени — текст`, g.name + ' ' + g.tags + x); }
    await open(p, link('a', 0, '\u202eabc\u0000\u200b  d\r', 'x')); ok((await p.textContent('#envName')) === 'abc d', `${at}: невидимые знаки убраны`);
    for (const h0 of ['#zzz', '#k%%%1', '#kAAAA1', '#k' + 'A'.repeat(900) + '1', '#k' + Buffer.from('z0\nX').toString('base64url') + '1']) { await open(p, h0); ok(await p.evaluate(() => document.documentElement.className.includes('send')), `${at}: битая ссылка → своя открытка`, h0.slice(0, 12)); }
    ok(p.errs.length === 0, `${at}: ошибок в консоли нет`, p.errs.join(' | ')); await c.close();

    // --- отправитель ---
    const c2 = await phone(browser, w, h, { acceptDownloads: true }), q = await page(c2, SHARE); await open(q, ''); const [f1] = await weigh(q); ok(f1 < 1.5 * 1048576, `${at}: первая загрузка ≤ 1,5 МБ`, f1); if (w === 390) console.log(`  ${name}: страница отправителя — ${(f1 / 1024).toFixed(0)} КБ до героев`);
    ok((await q.evaluate(() => document.documentElement.lang)) === 'hy', `${at}: по умолчанию армянский`); await go(q, 2500); if (shots) await q.screenshot({ path: `${shots}/${name}-${w}-desk.png` }); ok(await q.evaluate(() => getComputedStyle(document.querySelector('.back')).visibility === 'visible' && getComputedStyle(document.getElementById('front')).visibility === 'hidden'), `${at}: карточка лежит адресом вверх`);
    ok(await q.evaluate(() => { const r = document.getElementById('send').getBoundingClientRect(), c = document.getElementById('post').getBoundingClientRect(); return r.bottom <= innerHeight && r.height >= 44 && c.left >= -4 && c.right <= innerWidth + 4 && r.top >= c.bottom - 6; }), `${at}: карточка и кнопка на экране`);
    await q.click('#send'); await go(q, 600); ok(await q.evaluate(() => __sh.length === 0 && document.activeElement.id === 'to' && !__ny.state().sending), `${at}: без имени не отправляет`);
    await q.fill('#to', 'Ա'.repeat(40)); ok((await q.inputValue('#to')).length === 24, `${at}: не больше 24 знаков`); await go(q, 4000); ok(await q.evaluate(() => __ny.fields.to.end <= document.getElementById('post').offsetWidth - 8), `${at}: длинное имя на линии`);
    await q.fill('#to', ''); await go(q, 200); await q.fill('#to', 'Ս'); await go(q, 100); const p1 = await q.evaluate(() => [__ny.fields.to.W.i, __ny.fields.to.W.p]); await go(q, 700); const p2 = await q.evaluate(() => __ny.fields.to.W.i); ok(p1[0] === 0 && p1[1] > 0 && p1[1] < 1 && p2 === 1, `${at}: буква выводится пером, а не появляется`, p1 + ' ' + p2);
    await q.fill('#to', 'Սոնա'); await go(q, 100); ok(await q.evaluate(() => __ny.fields.to.W.i >= 1 && __ny.fields.to.W.i < 4), `${at}: написанное не переписывается`); await q.fill('#from', 'Արամ'); await go(q, 1600); ok(await q.evaluate(() => __ny.sounds.log.filter((x) => x[1] === 's-pen').length >= 8), `${at}: перо скрипит`);
    const seen = [await q.evaluate(() => __ny.state().scene)]; for (let i = 0; i < 2; i++) { await q.click('#marks'); await go(q, 1000); await nap(500); await go(q, 400); seen.push(await q.evaluate(() => __ny.state().scene)); } ok([...new Set(seen)].length === 3, `${at}: три марки меняют сцену`, seen.join()); await q.click('#marks'); await go(q, 1200); await q.click('#marks'); await go(q, 1000); await q.waitForFunction(() => __ny.state().cur === 'b', null, { polling: 50 }); await q.evaluate(() => __ny.actors()); await go(q, 500);
    ok(await q.evaluate(() => !document.querySelector('#stage').innerText.match(/կտտա|нажм|tap /i)), `${at}: подсказок нет`); const t0 = await q.evaluate(() => performance.now()); await q.click('#send'); for (const x of [400, 700, 1400, 500, 700]) { await go(q, x); if (shots) await q.screenshot({ path: `${shots}/${name}-${w}-send${(await q.evaluate(() => performance.now())) - t0}.png` }); if (x === 1400) { const g = await geo(q); inSky(g, `${at} карточка`); ok(same(g, 'Սոնա'), `${at}: на обороте поздравление`, g.name); } } await go(q, 900); await nap(50); await go(q, 700);
    const sh = (await q.evaluate(() => __sh))[0]; ok(sh && /\/ny\/#k[\w-]+1$/.test(sh.url) && !/Սոնա|Արամ/.test(sh.text), `${at}: «Поделиться» получает ссылку`, JSON.stringify(sh)); ok(sh && sh.at - t0 <= 4200, `${at}: от касания до «Поделиться» ≤ 4,2 с`, sh && sh.at - t0);
    const lg = await q.evaluate(() => __ny.sounds.log.map((x) => x[1])); ok(['s-stamp', 's-card', 's-fly', 'hum'].every((n) => lg.includes(n)), `${at}: штемпель, переворот, полёт — со звуком`, lg.join());
    ok(await q.evaluate(() => !document.getElementById('ready').hidden && document.querySelectorAll('#ready a').length === 1 && document.querySelector('#ready a').getAttribute('href') === '/shop/' && !/[$֏₽]|\d/.test(document.getElementById('ready').textContent)), `${at}: одна ссылка на лавку, цен нет`); if (shots) await q.screenshot({ path: `${shots}/${name}-${w}-ready.png` });
    const pic = await q.evaluate(async () => { const f = await __ny.picture(), i = new Image(); i.src = URL.createObjectURL(f); await i.decode(); const d = await new Promise((r) => { const x = new FileReader(); x.onload = () => r(x.result); x.readAsDataURL(f); }); return [i.naturalWidth, i.naturalHeight, f.type, f.size, d.split(',')[1]]; });
    ok(pic[0] === 1080 && pic[1] === 1920 && pic[2] === 'image/jpeg' && pic[3] > 150000, `${at}: картинка 1080×1920`, pic.slice(0, 4).join()); if (shots) fs.writeFileSync(`${shots}/${name}-${w}-story.jpg`, Buffer.from(pic[4], 'base64'));
    if (await q.evaluate(() => matchMedia('(pointer: coarse)').matches)) { await q.click('#save'); await nap(500); const f = (await q.evaluate(() => __sh)).at(-1).files; ok(f && f[0][0] === 'chka-ny.jpg' && f[0][2] > 150000, `${at}: «Сохранить картинку» отдаёт файл`, JSON.stringify(f)); }
    else { const [d] = await Promise.all([q.waitForEvent('download', { timeout: 15000 }), q.click('#save')]); ok(d.suggestedFilename() === 'chka-ny.jpg', `${at}: «Сохранить картинку» скачивает файл`); }
    await q.click('#again'); await go(q, 1200); ok(await q.evaluate(() => !document.getElementById('post').hidden && !document.getElementById('send').hidden && document.getElementById('to').value === '' && document.getElementById('from').value === 'Արամ'), `${at}: «Ещё одну» — чистая карточка`); if (shots) await q.screenshot({ path: `${shots}/${name}-${w}-again.png` });
    await open(q, new URL(sh.url).hash); await unseal(q); const g2 = await geo(q); ok(same(g2, 'Սոնա') && g2.full.includes('Արամ') && (await q.evaluate(() => __ny.state().scene)) === 'b', `${at}: ссылка туда и обратно`, g2.full); ok(q.errs.length === 0, `${at}: отправитель без ошибок`, q.errs.join(' | ')); await c2.close();

    // --- «Поделиться» отказал или его нет → вторая кнопка и копия ---
    const c3 = await phone(browser, w, h), z = await page(c3, () => { try { delete Navigator.prototype.share; } catch (e) {} Object.defineProperty(navigator, 'share', { configurable: true, value: undefined }); window.__cp = []; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: (t) => { window.__cp.push(t); return Promise.resolve(); } } }); });
    await open(z, ''); await z.fill('#to', 'Սոնա'); await z.click('#send'); await go(z, 4600); await nap(80); ok(await z.evaluate(() => /#k[\w-]+1$/.test(__cp[0]) && document.getElementById('said').textContent === 'Հղումը պատճենված է'), `${at}: запасной путь — копия ссылки`);
    await z.evaluate(() => { Object.defineProperty(navigator, 'share', { configurable: true, value: () => Promise.reject(new DOMException('x', 'NotAllowedError')) }); }); await z.click('#again'); await go(z, 1000); await z.fill('#to', 'Արամ'); await z.click('#send'); await go(z, 4600); await nap(80); ok(await z.evaluate(() => !document.getElementById('share2').hidden), `${at}: браузер не дал «Поделиться» — есть кнопка`); await c3.close();

    // --- «уменьшить движение»: снег, герой и свет идут; нет наклона, переворотов и рывков ---
    const c4 = await phone(browser, w, h, { reducedMotion: 'reduce' }), m = await page(c4); await open(m, link('b', 0, 'Սոնա', 'Արամ')); await arrive(m); await tapEnv(m); let turned = 0; for (let i = 0; i < 24; i++) { await go(m, 100); turned = Math.max(turned, await m.evaluate(() => { const e = document.getElementById('env'); return e.hidden ? 0 : Math.abs(+(e.style.transform.match(/rotateY\(([-\d.]+)/) || [0, 0])[1]); })); } await go(m, 5200); const g4 = await geo(m);
    ok(turned === 0, `${at}: меньше движения — конверт не переворачивается`, turned); ok(same(g4, 'Սոնա') && g4.written, `${at}: меньше движения — всё читается`, JSON.stringify(g4)); inSky(g4, `${at} меньше движения`);
    const mv = await m.evaluate(() => { const T = __ny.tilt; T.live = true; T.gx = 1; __ny.still(true); const a = __ny.peek(), h0 = __ny.hero.t; for (let i = 0; i < 12; i++) __tick(100); const b = __ny.peek(); let n = 0; for (let j = 0; j < b.length; j += 4) if (Math.abs(b[j] - a[j]) > 12) n++; __ny.still(false); return [n / (b.length / 4), __ny.hero.t - h0]; }); ok(mv[1] > 5 && mv[0] > 0.001, `${at}: меньше движения — герой живёт`, mv.join()); if (shots) await m.screenshot({ path: `${shots}/${name}-${w}-calm.png` }); await c4.close();

    // --- настоящие часы: сколько ест скрипт кадра ---
    const c5 = await phone(browser, w, h), r = await c5.newPage(); await r.goto(URL0 + link('b', 0, 'Սոնա', 'Արամ')); await isReady(r); await r.evaluate(() => __ny.actors()); await nap(1500); await tapEnv(r); await nap(9000); const sp = await r.evaluate(async () => { const s = __ny.stat; s.n = s.js = s.max = 0; await new Promise((x) => setTimeout(x, 3000)); return { n: s.n, avg: s.js / s.n, max: s.max }; }); console.log(`  ${at}: скрипт кадра ${sp.avg.toFixed(2)} мс в среднем, ${sp.max.toFixed(1)} мс худший, ${(sp.n / 3).toFixed(0)} кадров/с (без видеокарты)`); ok(sp.avg < 6, `${at}: кадр не ждёт скрипт`, sp.avg); await c5.close();
  }
}

// ---------- записи по 10 секунд ----------
async function film(name, browser) {
  fs.mkdirSync(filmDir, { recursive: true }); const FPS = 25, tail = calmFilm ? '-myagko' : '';
  const shoot = async (p, file, acts) => { const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-movflags', '+faststart', path.join(filmDir, file + '.mp4')]); for (let i = 0; i < 10 * FPS; i++) { const t = i * 1000 / FPS; while (acts.length && acts[0][0] <= t) await acts.shift()[1](); await go(p, 1000 / FPS, 1000 / FPS); ff.stdin.write(await p.screenshot({ type: 'jpeg', quality: 90 })); } ff.stdin.end(); await new Promise((x) => ff.on('close', x)); console.log('  запись', file); };
  for (const s of sceneOnly || 'abf') {
    const ctx = () => browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true, reducedMotion: calmFilm ? 'reduce' : 'no-preference' });
    let c = await ctx(), p = await c.newPage(); await p.addInitScript(CLOCK); await p.addInitScript(SHARE); await p.goto(URL0); await isReady(p); if (s !== 'a') { await go(p, 900); for (let i = 0; i < 'abf'.indexOf(s); i++) { await p.click('#marks'); await go(p, 700); await nap(700); await go(p, 500); } } await p.evaluate(() => __ny.actors());
    const A = [], T = [...'Սոնա'], F = [...'Արամ']; T.forEach((x, i) => A.push([1300 + i * 260, () => p.fill('#to', T.slice(0, i + 1).join(''))])); F.forEach((x, i) => A.push([3000 + i * 240, () => p.fill('#from', F.slice(0, i + 1).join(''))])); A.push([5000, () => p.click('#send')]); await shoot(p, `${s}-1-nachalo-${name}${tail}`, A); await c.close();
    c = await ctx(); p = await c.newPage(); await p.addInitScript(CLOCK); await p.goto(URL0 + link(s, 0, 'Սոնա', 'Արամ')); await isReady(p); await p.evaluate(() => __ny.actors()); await shoot(p, `${s}-2-otkrytie-${name}${tail}`, [[2300, () => tapEnv(p)]]); await shoot(p, `${s}-3-scena-${name}${tail}`, [[4500, () => p.touchscreen.tap(200, 520)]]); await c.close();
  }
}
let ran = 0;
for (const [name, start] of [
  ['chrome', () => pw.chromium.launch({ ...(process.env.PUPPETEER_EXECUTABLE_PATH ? { executablePath: process.env.PUPPETEER_EXECUTABLE_PATH } : { channel: 'chrome' }), args: ['--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] })],
  ['webkit', () => pw.webkit.launch()]]) {
  if (only && only !== name) continue;
  let b; try { b = await start(); } catch (e) { console.log(`пропущено: нет ${name} (${String(e.message).split('\n')[0].slice(0, 90)})`); continue; }
  console.log(`${name} ${b.version()}`); ran++; try { await (filmDir ? film : suite)(name, b); } catch (e) { red++; console.log('  КРАСНОЕ сбой', e.stack.split('\n').slice(0, 22).join('\n')); } await b.close();
}
srv.close();
console.log(red ? `КРАСНОЕ: ${red}, зелёных ${green}` : ran ? (filmDir ? 'записи готовы' : `ЗЕЛЁНОЕ: ${green} проверок, движков ${ran}`) : 'пропущено: нет ни одного браузера');
process.exit(red ? 1 : 0);
