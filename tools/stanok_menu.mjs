#!/usr/bin/env node
// stanok_menu — четыре комплекта меню e2 (?menu=M1..M4, e2.0.65; отзыв Нарека 05.12): снимки, проверки, ролики, лист сравнения.
//   node tools/stanok_menu.mjs --site DIR --page PAGE --out DIR --chrome PATH --mode shots [--variants M1,M2,M3,M4] [--lang ru] [--frame 0]
//   node tools/stanok_menu.mjs … --mode video --variant M1 [--fps 60]
//   node tools/stanok_menu.mjs … --mode compare            (после shots: OUT/compare.jpg)
// shots: телефон 390×844 (и 375×667) по виртуальным часам (?vt=1): закрыто / открыто / «О здании» раскрыт → OUT/<V>-{closed,open,about}.png,
//   OUT/<V>-se-open.png (375×667), OUT/<V>-hy-open.png (армянский). Проверки (каждая — строка в OUT/menu.json problems):
//   все пункты на месте (время суток ×3, дождь, снег, сухо, «Ожить», «Оригинал», надпись если есть, язык ×3, размер ×2, кадры, «О здании»);
//   панель целиком в экране и не шире экрана (390 и 375, ru и hy); открытая панель занимает ≤ 62 % высоты 390×844; у панели и её карточек нет обводки
//   (border/outline); «О здании» закрыт при открытии и раскрывается кнопкой; кадр-интерьер — кнопки погоды неактивны.
// video: ролик 6,8 с по виртуальным часам (CSS-переходы на паузе и ставятся на время от рождения — ровно, сколько бы ни шёл снимок):
//   0,7 с открыть · 1,9 «Закат» · 3,0 «Дождь» · 4,1 «О здании» (M4 — сначала «Ещё») · 5,4 закрыть · до 6,8 с. Кружок — место касания. OUT/<V>/f0000.png…
// Код выхода 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site || '.'), page_ = (opt.page || '').replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), MODE = opt.mode || 'shots';
const VARS = (opt.variants || 'M1,M2,M3,M4').split(',');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream';
  r.writeHead(200, { 'Content-Type': type, 'Content-Length': st.size, 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000,
  args: ['--use-angle=' + (opt.angle || 'swiftshader'), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'] });
guard(browser, 'MENU');
const res = { mode: MODE, problems: [], m: {} };
const bad = (t) => res.problems.push(t);

async function load(V, view, lang, extra) {
  const page = await browser.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200))); page.__errs = errs;
  await page.setViewport(Object.assign({ deviceScaleFactor: 2, isMobile: true, hasTouch: true }, view));
  await page.goto(`${origin}/${page_}/?perf=0&vt=1&lang=${lang}&f=${opt.frame || 0}&menu=${V}${extra || ''}`, { waitUntil: 'load', timeout: 90000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась (' + s + ')');
    await sleep(250);
  }
  await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; window.__e2.advance(4200); window.__e2.redraw(); });
  return page;
}
// настоящие CSS-переходы (не виртуальные часы) — ждать, пока у всего документа не останется идущих переходов
async function settle(page, maxMs = 6000) {
  const t0 = Date.now();
  while (Date.now() - t0 < maxMs) {
    const n = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running' && isFinite(a.effect.getComputedTiming().endTime)).length);
    if (!n) break;
    await page.screenshot({ type: 'jpeg', quality: 10, clip: { x: 0, y: 0, width: 4, height: 4 } }).catch(() => null);   // кадр, чтобы часы документа шли
    await sleep(80);
  }
  await page.evaluate(() => { window.__e2.advance(150); window.__e2.redraw(); });   // бирка меню («Закрыть») обновляется по часам движка
}
const openMenu = (page) => page.evaluate(() => document.getElementById('menuBtn').click());
async function openAbout(page, V) {
  if (V === 'M4') { await page.evaluate(() => document.getElementById('m4More').click()); await settle(page); }
  await page.evaluate(() => document.getElementById('aboutTgl').click());
  await sleep(100); await page.evaluate(() => window.__e2.advance(600));
  await settle(page); await sleep(700); await settle(page);
}

// ---------- проверки открытой панели ----------
async function audit(page, V, tag) {
  const r = await page.evaluate((V) => {
    const W = innerWidth, H = innerHeight, q = (s) => document.querySelector(s);
    const shown = (e) => !!e && !e.closest('[hidden]') && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0;
    const need = { 'День': '[data-tod=day]', 'Закат': '[data-tod=sunset]', 'Ночь': '[data-tod=night]', 'Дождь': '[data-wx=rain]', 'Снег': '[data-wx=snow]', 'Сухо': '[data-wxoff]',
      'Язык hy': '[data-lang=hy]', 'Язык ru': '[data-lang=ru]', 'Язык en': '[data-lang=en]', 'Размер обычный': '[data-size=normal]', 'Размер крупный': '[data-size=large]',
      'Кадры': '#thumbs button', 'О здании': '#aboutTgl' };
    if (E2.fxGet('show')) need['Ожить'] = '[data-show]';
    if (E2.Orig && E2.Orig.any()) need['Оригинал'] = '[data-orig]';
    if (!q('#pSale').hidden) need['Надпись'] = '#saleBtn';
    const missing = Object.keys(need).filter((k) => { const e = q(need[k]); return !e || !(e.closest('#panel')) || (!shown(e) && !(V === 'M4' && e.closest('.m4-card'))); });
    // что видно сейчас (M4: веер; карточка «Ещё» — отдельно)
    const boxes = [];
    const more = q('#panel').classList.contains('more');
    const surf = V === 'M4' ? (more ? [q('.m4-card')] : [...document.querySelectorAll('#m4Fan .chip, #m4Fan .p-tag')].filter(shown)) : [q('#panel .panel-card')];
    surf.forEach((e) => { const b = e.getBoundingClientRect(); boxes.push([b.left, b.top, b.right, b.bottom]); });
    const lab = V === 'M4' && !more ? [...document.querySelectorAll('#m4Fan :is(.chip, .p-tag) span')].filter(shown).map((e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }) : [];
    const all = boxes.concat(lab);
    const out = all.filter((b) => b[0] < -0.5 || b[1] < -0.5 || b[2] > W + 0.5 || b[3] > H + 0.5).length;
    const top = Math.min(...all.map((b) => b[1])), bottom = Math.max(...all.map((b) => b[3]));
    const card = q('#panel .panel-card'), cs = getComputedStyle(card);
    const edges = [card, q('#panel')].concat(V === 'M4' ? [q('.m4-card')] : []).filter(Boolean).map((e) => { const c = getComputedStyle(e); return parseFloat(c.borderTopWidth) + parseFloat(c.outlineWidth || 0) * (c.outlineStyle === 'none' ? 0 : 1); });
    // кнопки M4 в веере не наезжают друг на друга
    let overlap = 0;
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const a = boxes[i], b = boxes[j]; if (Math.min(a[2], b[2]) - Math.max(a[0], b[0]) > 1 && Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > 1) overlap++; }
    return { W, H, missing, out, share: (bottom - top) / H, top, bottom, edge: Math.max(...edges), scrollW: document.documentElement.scrollWidth, overlap,
      aboutOpen: q('.p-about').classList.contains('open') };
  }, V);
  res.m[V + ':' + tag] = r;
  if (r.missing.length) bad(V + ' ' + tag + ': нет пунктов: ' + r.missing.join(', '));
  if (r.out) bad(V + ' ' + tag + ': ' + r.out + ' кусков меню за краем экрана');
  if (r.scrollW > r.W) bad(V + ' ' + tag + ': страница шире экрана (' + r.scrollW + ' > ' + r.W + ')');
  if (r.edge > 0) bad(V + ' ' + tag + ': у меню есть обводка (' + r.edge + ' px)');
  if (r.overlap) bad(V + ' ' + tag + ': кнопки меню наезжают друг на друга (' + r.overlap + ')');
  return r;
}

try {
  if (MODE === 'shots') {
    for (const V of VARS) {
      const page = await load(V, { width: 390, height: 844 }, opt.lang || 'ru');
      await page.screenshot({ path: path.join(out, V + '-closed.png') });
      await openMenu(page); await settle(page); await sleep(300); await settle(page);
      const a = await audit(page, V, '390');
      if (a.aboutOpen) bad(V + ': «О здании» раскрыт сразу (нужно: свёрнут, раскрывается кнопкой)');
      if (V !== 'M4' && a.share > 0.62) bad(V + ': открытая панель занимает ' + Math.round(a.share * 100) + ' % высоты экрана (> 62 %)');
      await page.screenshot({ path: path.join(out, V + '-open.png') });
      await openAbout(page, V);
      const ab = await page.evaluate(() => ({ open: document.querySelector('.p-about').classList.contains('open'), h: document.getElementById('aboutText').getBoundingClientRect().height }));
      res.m[V + ':about'] = ab;
      if (!ab.open || ab.h < 20) bad(V + ': кнопка «О здании» не раскрыла текст');
      await page.screenshot({ path: path.join(out, V + '-about.png') });
      // закрыть и открыть снова: блок «О здании» снова свёрнут, M4 — снова веер
      await page.evaluate(() => document.getElementById('menuBtn').click()); await settle(page);
      await page.evaluate(() => window.__e2.advance(800)); await openMenu(page); await settle(page);
      const again = await page.evaluate(() => ({ about: document.querySelector('.p-about').classList.contains('open'), more: document.getElementById('panel').classList.contains('more') }));
      if (again.about || again.more) bad(V + ': после закрытия меню открылось не с начала (' + JSON.stringify(again) + ')');
      await page.evaluate(() => document.getElementById('menuBtn').click()); await settle(page);
      // кадр-интерьер: кнопки погоды неактивны
      const fi = await page.evaluate(() => (window.E2_BUILDING.frames || []).findIndex((f) => f.kind === 'interior'));
      if (fi >= 0) {
        await page.evaluate((i) => window.__e2.go(i), fi);
        for (let k = 0; k < 40; k++) { await page.evaluate(() => window.__e2.advance(100)); if (await page.evaluate((i) => window.__e2.state().frame === i, fi)) break; }
        await page.evaluate(() => window.__e2.advance(1500));
        await openMenu(page); await settle(page);
        const dis = await page.evaluate(() => ['[data-wx=rain]', '[data-wx=snow]', '[data-wxoff]'].map((s) => document.querySelector(s).disabled));
        res.m[V + ':interior'] = { frame: fi, disabled: dis };
        if (dis.some((d) => !d)) bad(V + ': на кадре-интерьере кнопки погоды активны');
        await page.screenshot({ path: path.join(out, V + '-interior.png') });
      }
      if (page.__errs.length) bad(V + ': ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
      await page.close();
      // маленький iPhone 375×667 и армянский (длиннее)
      for (const [tag, view, lang] of [['se', { width: 375, height: 667 }, opt.lang || 'ru'], ['hy', { width: 390, height: 844 }, 'hy'], ['se-hy', { width: 375, height: 667 }, 'hy']]) {
        const p2 = await load(V, view, lang);
        await openMenu(p2); await settle(p2); await sleep(300); await settle(p2);
        const b = await audit(p2, V, tag);
        await p2.screenshot({ path: path.join(out, V + '-' + tag + '-open.png') });
        if (V === 'M4') { await p2.evaluate(() => document.getElementById('m4More').click()); await settle(p2); await audit(p2, V, tag + '-more'); await p2.screenshot({ path: path.join(out, V + '-' + tag + '-more.png') }); }
        if (p2.__errs.length) bad(V + ' ' + tag + ': ошибки JS: ' + p2.__errs.slice(0, 3).join('; '));
        await p2.close();
      }
    }
  } else if (MODE === 'video') {
    const V = opt.variant, FPS = +(opt.fps || 60), DT = 1000 / FPS, T_END = 6800;
    const fdir = path.join(out, V); fs.mkdirSync(fdir, { recursive: true });
    for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));
    const page = await load(V, { width: 390, height: 844 }, opt.lang || 'ru');
    await page.evaluate(() => {
      // кружок касания (только в ролике): появляется в точке нажатия и тает
      const st = document.createElement('style');
      st.textContent = '.tapdot{position:fixed;z-index:99;width:46px;height:46px;margin:-23px;border-radius:50%;pointer-events:none;background:radial-gradient(circle,rgba(255,255,255,.75) 0,rgba(255,255,255,.45) 45%,rgba(255,255,255,0) 72%);box-shadow:0 0 0 1.5px rgba(47,42,37,.25)}';
      document.head.appendChild(st);
      window.__an = new Map();
      window.__tick = (T) => { for (const a of document.getAnimations()) { if (!window.__an.has(a)) { window.__an.set(a, T); a.pause(); } try { a.currentTime = Math.max(0, T - window.__an.get(a)); } catch (e) { /* снята */ } } };
      window.__tap = (sel) => {
        const e = document.querySelector(sel); if (!e) return false;
        const b = e.getBoundingClientRect(), d = document.createElement('div'); d.className = 'tapdot'; d.style.left = (b.left + b.width / 2) + 'px'; d.style.top = (b.top + b.height / 2) + 'px'; document.body.appendChild(d);
        d.animate([{ opacity: 0, transform: 'scale(.6)' }, { opacity: 1, transform: 'scale(1)', offset: 0.25 }, { opacity: 0, transform: 'scale(1.15)' }], { duration: 650, easing: 'ease-out', fill: 'forwards' });
        if (e.id === 'menuBtn' && document.body.classList.contains('panel-open')) e.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', button: 0 }));
        e.click(); return true;
      };
    });
    const steps = V === 'M4'
      ? [[700, '#menuBtn'], [1900, '[data-tod=sunset]'], [3000, '[data-wx=rain]'], [3900, '#m4More'], [4600, '#aboutTgl'], [5600, '#menuBtn']]
      : [[700, '#menuBtn'], [1900, '[data-tod=sunset]'], [3000, '[data-wx=rain]'], [4100, '#aboutTgl'], [5400, '#menuBtn']];
    let k = 0, si = 0;
    for (let T = 0; T <= T_END + 0.1; T += DT, k++) {
      const t = Math.round(T), fire = [];
      while (si < steps.length && t >= steps[si][0]) fire.push(steps[si++][1]);
      await page.evaluate((args) => {
        const [t, dt, fire] = args;
        if (t > 0) window.__e2.advance(dt); else window.__e2.redraw();
        fire.forEach((s) => window.__tap(s));
        void document.body.offsetWidth;   // переходы родились в этом кадре
        window.__tick(t);
        window.__e2.redraw();
      }, [t, DT, fire]);
      await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
    }
    res.frames = k; res.fps = FPS;
    if (page.__errs.length) bad('ошибки JS (ролик): ' + page.__errs.slice(0, 3).join('; '));
    await page.close();
  } else if (MODE === 'compare') {
    const NAMES = {
      M1: ['M1 «Лист»', 'Шторка снизу во всю ширину, как в айфоне. Картинка отступает назад. Закрыть — кнопкой или смахнуть вниз.'],
      M2: ['M2 «Карточка»', 'Небольшая карточка вырастает из кнопки и стоит над ней. Картинка почти не тускнеет.'],
      M3: ['M3 «Закладка»', 'Красная лента-закладка справа. Страница выезжает сбоку, как лист книги; картинка сдвигается влево.'],
      M4: ['M4 «Веер»', 'Главные кнопки раскрываются дугой вокруг кнопки. Остальное — под «Ещё».']
    };
    const ROWS = [['closed', 'Закрыто'], ['open', 'Открыто'], ['about', '«О здании» раскрыт']];
    const img = (f) => 'data:image/png;base64,' + fs.readFileSync(path.join(out, f)).toString('base64');
    const W = 300, cols = VARS.length;
    let h = '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#efe6d3;font:16px/1.3 "Noto Serif",Georgia,serif;color:#2f2a25}' +
      '.g{display:grid;grid-template-columns:110px repeat(' + cols + ',' + W + 'px);gap:14px;padding:18px}.h b{display:block;font-size:20px}.h span{display:block;font-size:13.5px;margin-top:4px;min-height:54px}' +
      '.r{writing-mode:vertical-rl;transform:rotate(180deg);font-size:19px;font-weight:700;text-align:center;align-self:center;justify-self:center}img{width:' + W + 'px;border-radius:18px;box-shadow:0 4px 14px rgba(0,0,0,.18);display:block}' +
      '.t{grid-column:1/-1;font-size:24px;font-weight:700}.n{grid-column:1/-1;font-size:14px;opacity:.75}</style><div class="g"><div class="t">Меню — 4 варианта на выбор (e2.0.65, ?menu=M1…M4, iPhone 390×844)</div><div></div>';
    for (const V of VARS) h += '<div class="h"><b>' + NAMES[V][0] + '</b><span>' + NAMES[V][1] + '</span></div>';
    for (const [k, t] of ROWS) { h += '<div class="r">' + t + '</div>'; for (const V of VARS) h += '<img src="' + img(V + '-' + k + '.png') + '">'; }
    h += '<div class="n">У всех: бумага без обводок, мягкие тени, открывается и закрывается одной плавной пружиной, «О здании» свёрнут — раскрывается кнопкой. Ролики: M1.mp4 … M4.mp4.</div></div>';
    const page = await browser.newPage();
    await page.setViewport({ width: 110 + cols * (W + 14) + 36 + 14, height: 800, deviceScaleFactor: 1.5 });
    await page.setContent(h, { waitUntil: 'load' });
    const hh = await page.evaluate(() => document.querySelector('.g').getBoundingClientRect().height);
    await page.setViewport({ width: 110 + cols * (W + 14) + 36 + 14, height: Math.ceil(hh), deviceScaleFactor: 1.5 });
    await page.screenshot({ path: path.join(out, 'compare.jpg'), type: 'jpeg', quality: 86, fullPage: true });
    await page.close();
  }
} catch (e) {
  bad('сбой: ' + String(e && e.stack || e).slice(0, 400));
}
fs.writeFileSync(path.join(out, MODE === 'video' ? 'video-' + opt.variant + '.json' : 'menu-' + MODE + '.json'), JSON.stringify(res, null, 1));
console.log('MENU ' + MODE + (MODE === 'video' ? ' ' + opt.variant + ': кадров ' + res.frames : '') + (res.problems.length ? '; ПРОБЛЕМЫ:\n  - ' + res.problems.join('\n  - ') : '; проблем нет'));
await browser.close(); srv.close();
process.exit(res.problems.length ? 1 : 0);
