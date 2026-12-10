#!/usr/bin/env node
// stanok_menu — меню e2 «Камера» (e2.0.66; v2 — e2.0.67: только значки, подпись при касании, стрелки по бокам, свайп): снимки, проверки, ролик, листы.
//   node tools/stanok_menu.mjs --site DIR --page PAGE --out DIR --chrome PATH --mode shots [--frame 0]
//   node tools/stanok_menu.mjs … --mode video [--fps 60]        → OUT/open/f0000.png… (ролик собирает stanok.py → OUT/open.mp4)
//   node tools/stanok_menu.mjs … --mode sheet [--fps 60]        (после video: покадровый лист открытия и закрытия → OUT/open-sheet.jpg)
//   node tools/stanok_menu.mjs … --mode board                   (после shots: лист всех снимков → OUT/board.jpg)
//   node tools/stanok_menu.mjs … --mode cards [--langs ru,hy] [--cframes 0,2,4]   (открытка «Луч»: лицо и оборот → OUT/postcard.jpg)
//   node tools/stanok_menu.mjs … --mode photo [--langs ru,hy] [--fps 60]   (e2.0.90 «Фото»: ролик OUT/photo/f0000.png… + снимки photo-<lang>-tip/slider.png)
//   node tools/stanok_menu.mjs … --mode cardicon [--langs ru,hy]                  (значок открытки ≤ 100 мс после остальных → OUT/menu-cardicon.json)
// shots: iPhone 390×844 и 375×667, ru и hy, по виртуальным часам (?vt=1): закрыто / открыто / «О здании» раскрыт / интерьер →
//   OUT/<w>-<lang>-{closed,open,about,interior}.png. Проверки (каждая — строка в OUT/menu-shots.json problems):
//   все пункты на месте и видны (время суток ×3, сухо, дождь, снег, «Ожить», «Фото», надпись если есть, кадры, язык ×3, размер ×2, «О здании»);
//   панель целиком в экране, страница не шире экрана; на 390×844 открытая панель ≤ 62 % высоты; ни одной обводки (панель, бумага, кнопки меню);
//   у каждой кнопки меню зона ≥ 44×44; ни одна подпись не обрезана и не вылезает из кнопки (hy длиннее); панель прижата к правому краю, кнопка меню —
//   справа внизу; бумага (#menuSkin) в открытом виде точно под панелью, в закрытом — капля у правого края на высоте кнопки; «О здании» закрыт при
//   открытии и раскрывается кнопкой; после закрытия меню открывается с начала; кадр-интерьер — кнопки погоды неактивны; ошибок JS нет.
//   v2: в меню и на кнопке «Меню» нет видимых слов (кроме кодов языка, Aa, номеров кадров и текста «О здании»); у каждой кнопки — подпись при касании
//   (#mfTip над значком, в экране, гаснет к ~1 с) и aria-label; стрелки кадров — по бокам на середине высоты, гаснут через 3 с, свайп по рисунку листает.
// video: ролик 6,8 с по виртуальным часам (CSS-переходы на паузе и ставятся на время от рождения — ровно, сколько бы ни шёл снимок):
//   0,7 с открыть · 1,9 «Закат» · 3,0 «Дождь» · 4,1 «О здании» · 5,4 закрыть · до 6,8 с. Кружок — место касания.
// Меню «Стекло» (e2.0.68, по умолчанию; Нарек 07.12 выбрал L3 «Луча»): снимки OUT/<w>-<lang>-{closed,open,tip,scroll,night,about,interior}.png, сверх
//   общих проверок: панель ≤ 48 % высоты экрана; у каждой группы — заголовок текстом над значками (виден, не обрезан); у каждого значка — своя
//   стеклянная ячейка (фон или кромка тенью, не border) и выбранная светлее остальных; между группами — разделитель; список прокручивается внутри
//   и докручивается до последней кнопки, край прокрутки отмечен. Ролик: открыть → прокрутка вниз и назад → касание «Закат» с подписью → закрыть, 7,2 с.
// Код выхода 0 — проблем нет, 1 — есть.
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site || '.'), page_ = (opt.page || '').replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out), MODE = opt.mode || 'shots';
const FPS = +(opt.fps || 60), T_OPEN = 600, T_CLOSE = 5900, T_END = 7200;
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

async function load(view, lang, extra) {
  const page = await browser.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200))); page.__errs = errs;
  await page.setViewport(Object.assign({ deviceScaleFactor: 2, isMobile: true, hasTouch: true }, view));
  await page.goto(`${origin}/${page_}/?perf=0&vt=1&lang=${lang}&f=${opt.frame || 0}${extra || ''}`, { waitUntil: 'load', timeout: 90000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась (' + s + ')');
    await sleep(250);
  }
  await page.evaluate(() => { const wl = document.querySelector('.wl'); if (wl) wl.hidden = true; window.__e2.advance(4200); window.__e2.redraw(); });
  await page.evaluate(() => {   // видимая форма элемента с clip-path: inset(…) → прямоугольник на экране [l, t, r, b]
    window.__clipShape = (el) => {
      const cs = getComputedStyle(el), b = el.getBoundingClientRect(), m = /inset\((.*?)(?: round .*)?\)$/.exec(cs.clipPath.trim());
      if (!m) return null;
      const tok = []; let d = 0, cur = '';
      for (const ch of m[1]) { if (ch === '(') d++; if (ch === ')') d--; if (ch === ' ' && !d) { if (cur) tok.push(cur); cur = ''; } else cur += ch; }
      if (cur) tok.push(cur);
      while (tok.length < 4) tok.push(tok[tok.length === 3 ? 1 : tok.length === 2 ? 0 : 0]);
      const val = (t, dim) => { const c = /calc\(\s*([\d.]+)%\s*-\s*([\d.]+)px\s*\)/.exec(t); if (c) return dim * c[1] / 100 - +c[2]; if (/%$/.test(t)) return dim * parseFloat(t) / 100; return parseFloat(t) || 0; };
      const [t, r, bo, l] = tok;
      return [b.left + val(l, b.width), b.top + val(t, b.height), b.right - val(r, b.width), b.bottom - val(bo, b.height)];
    };
  });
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
  await page.evaluate(() => { window.__e2.advance(150); window.__e2.redraw(); });   // слово на кнопке меню («Закрыть») обновляется по часам движка
}
const openMenu = async (page) => { await page.evaluate(() => document.getElementById('menuBtn').click()); await settle(page); await sleep(250); await settle(page); };
const closeMenu = async (page) => { await page.evaluate(() => { const m = document.getElementById('menuBtn'); m.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', button: 0 })); m.click(); }); await settle(page); };
async function openAbout(page) {
  await page.evaluate(() => document.getElementById('aboutTgl').click());
  await sleep(100); await page.evaluate(() => window.__e2.advance(600));
  await settle(page); await sleep(700); await settle(page);
}


// ---------- «Стекло» у всех окон (e2.0.75, Нарек 08.12: «ни одного окна в старом стиле») ----------
// окно — матовое (backdrop-filter, полупрозрачный фон), без border/outline у него и у всего внутри, скругление ≥ 10 px, тень, шрифт музея Chka Serif, вес ≤ 500;
// ячейки внутри (кнопки) — свой фон или кромка тенью, скругление ≥ 14 px
const GLASS_WINDOWS = {
  card: '#cardCfg', toast: '#cardToast', tip: '#mfTip', plate: '#plate', tag: '#plateTag', ogPlate: '#orig .og-plate', ogTag: '#orig .og-tag', ogDot: '#orig .og-dot', exit: '#immExit' };
async function glassProbe(page, tag, names) {
  const r = await page.evaluate((G, names) => {
    const lum = (c) => { const m = /rgba?\(([^)]+)\)/.exec(c || ''); if (!m) return 0; const v = m[1].split(',').map(parseFloat); return v.length > 3 ? v[3] : 1; };
    const out = [];
    for (const n of names) {
      const el = document.querySelector(G[n]);
      if (!el || !el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') { out.push(n + ': окна нет на экране'); continue; }
      const c = getComputedStyle(el), bf = c.backdropFilter || c.webkitBackdropFilter || 'none';
      if ((bf === 'none' || !/blur/.test(bf)) && n !== 'toast') out.push(n + ': нет матового стекла (backdrop-filter «' + bf + '»)');
      if (!(lum(c.backgroundColor) < 0.96) && !/gradient/.test(c.backgroundImage)) out.push(n + ': фон непрозрачный (' + c.backgroundColor + ')');
      if (c.boxShadow === 'none') out.push(n + ': нет тени / кромки');
      if (parseFloat(c.borderTopLeftRadius) < 10) out.push(n + ': скругление < 10 px');
      if (!/Chka Serif/.test(c.fontFamily)) out.push(n + ': шрифт не музейный (' + c.fontFamily.slice(0, 30) + ')');
      if (+c.fontWeight > 500) out.push(n + ': жирный шрифт (' + c.fontWeight + ')');
      for (const e of [el, ...el.querySelectorAll('*')]) {
        const k = getComputedStyle(e), bw = Math.max(...['Top', 'Right', 'Bottom', 'Left'].map((q) => (k['border' + q + 'Style'] === 'none' ? 0 : parseFloat(k['border' + q + 'Width']) || 0)));
        if (bw > 0) { out.push(n + ': обводка border ' + bw + ' px у ' + (e.id || e.className || e.tagName)); break; }
        if (k.outlineStyle !== 'none' && parseFloat(k.outlineWidth) > 0 && e !== document.activeElement) { out.push(n + ': outline у ' + (e.id || e.className || e.tagName)); break; }
      }
      for (const b of el.querySelectorAll('button')) {
        if (!b.getClientRects().length) continue;
        const k = getComputedStyle(b);
        if (!(lum(k.backgroundColor) > 0.04 || k.boxShadow !== 'none')) { out.push(n + ': у кнопки «' + (b.id || b.textContent.trim().slice(0, 12)) + '» нет ячейки'); break; }
        if (parseFloat(k.borderTopLeftRadius) < 14) { out.push(n + ': у кнопки «' + (b.id || '?') + '» скругление < 14 px'); break; }
        if (!/Chka Serif/.test(k.fontFamily)) { out.push(n + ': у кнопки «' + (b.id || '?') + '» не музейный шрифт'); break; }
      }
    }
    return out;
  }, GLASS_WINDOWS, names);
  for (const t of r) bad(tag + ': окно не «Стекло»: ' + t);
  return r;
}

// ---------- проверки открытой панели ----------
async function audit(page, tag) {
  const r = await page.evaluate(() => {
    const W = innerWidth, H = innerHeight, q = (s) => document.querySelector(s);
    const shown = (e) => !!e && !e.closest('[hidden]') && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0;
    const R = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
    const need = { 'День': '[data-tod=day]', 'Закат': '[data-tod=sunset]', 'Ночь': '[data-tod=night]', 'Дождь': '[data-wx=rain]', 'Снег': '[data-wx=snow]', 'Сухо': '[data-wxoff]',
      'Язык hy': '[data-lang=hy]', 'Язык ru': '[data-lang=ru]', 'Язык en': '[data-lang=en]', 'Размер обычный': '[data-size=normal]', 'Размер крупный': '[data-size=large]',
      'Кадры': '#thumbs button', 'О здании': '#aboutTgl', 'Во весь экран': '#fsBtn' };
    if (E2.fxGet('show')) need['Показ «Չկա, բայց կա»'] = '[data-show]';
    if (E2.Orig && E2.Orig.any()) need['Фото'] = '[data-orig]';
    if (!q('#pSale').hidden) need['Надпись'] = '#saleBtn';
    if (q('#cardBtn') && !q('#cardBtn').hidden) need['Открытка'] = '#cardBtn';
    const missing = Object.keys(need).filter((k) => { const e = q(need[k]); return !e || !e.closest('#panel') || !shown(e); });
    const card = q('#panel .panel-card'), skin = q('#menuSkin'), pr = R(card);
    const out = (pr[0] < -0.5 || pr[1] < -0.5 || pr[2] > W + 0.5 || pr[3] > H + 0.5) ? 1 : 0;
    // обводок нет: панель, бумага, тень, кнопки меню
    const edgeOf = (e) => { const c = getComputedStyle(e); return Math.max(parseFloat(c.borderTopWidth) || 0, parseFloat(c.borderLeftWidth) || 0) + (c.outlineStyle === 'none' ? 0 : parseFloat(c.outlineWidth) || 0); };
    const ctl = [...document.querySelectorAll('#panel button, #panel a.mf-b, #panel a.p-btn')].filter(shown);
    const edge = Math.max(...[card, q('#panel'), skin, q('#menuShade')].map(edgeOf), ...ctl.map(edgeOf));
    // зона касания ≥ 44 × 44 (миниатюры — по высоте ≥ 44)
    const small = ctl.filter((b) => { const x = b.getBoundingClientRect(); return x.height < 43.5 || (x.width < 43.5 && !b.closest('#thumbs')); }).map((b) => (b.id || b.getAttribute('data-tod') || b.getAttribute('data-wx') || b.getAttribute('data-lang') || b.textContent.trim().slice(0, 12)) + ' ' + Math.round(b.getBoundingClientRect().width) + '×' + Math.round(b.getBoundingClientRect().height));
    // подписи не обрезаны и не вылезают за кнопку
    const cut = ctl.filter((b) => { const bb = b.getBoundingClientRect(); return [...b.querySelectorAll('span:not(.tip-src):not(.mf-vh), b')].some((s) => { const x = s.getBoundingClientRect(); return (s.clientWidth > 0 && s.scrollWidth > s.clientWidth + 1) || x.left < bb.left - 0.5 || x.right > bb.right + 0.5 || x.bottom > bb.bottom + 0.5; }); })
      .map((b) => b.textContent.trim().slice(0, 18));
    // бумага в открытом виде — точно под панелью (видимая форма = clip-path бумаги)
    const cp = getComputedStyle(skin).clipPath, shape = window.__clipShape(skin);
    const skinOff = shape ? Math.max(...shape.map((v, i) => Math.abs(v - pr[i]))) : 99;
    const mb = R(q('#menuBtn')), sg = q('#stage'), st = { right: sg.offsetLeft + sg.offsetWidth };   // сцена при открытом меню отступает (transform) — край берём по раскладке
    // слов нет: видимый текст в меню — только коды языка, Aa, номера кадров, текст «О здании»; на кнопке «Меню» — ничего
    const okText = (n) => n.parentElement.closest('#langSeg, #sizeSeg, .th-num, .tip-src, .mf-vh, #aboutText, [hidden], .mf-h, .mf-w');   // .mf-h — заголовки групп «Стекла» (Нарек 07.12: заголовки текстом)
    const words = []; const tw = document.createTreeWalker(q('#panel'), NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) { if (!n.textContent.trim() || okText(n)) continue; const r = n.parentElement.getBoundingClientRect(), cs = getComputedStyle(n.parentElement);
      if (r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none') words.push(n.textContent.trim().slice(0, 16)); }
    const mbt = q('#menuBtn .pb-txt'); if (mbt && getComputedStyle(mbt).display !== 'none' && mbt.getBoundingClientRect().width > 1) words.push('кнопка меню: ' + mbt.textContent);
    const noTip = [...document.querySelectorAll('#panel [data-tip]')].filter(shown).filter((b) => !(b.getAttribute('aria-label') || '').trim()).map((b) => b.id || b.getAttribute('data-tip'));
    // «Луч»: у каждой видимой группы — заголовок текстом над значками, виден и не обрезан
    const heads = [...document.querySelectorAll('#panel .mf-g')].filter((g) => shown(g) && [...g.querySelectorAll('button, a')].some(shown)).map((g) => {
      const h = g.querySelector('.mf-h'), ok = !!h && shown(h) && h.textContent.trim().length > 0, hr = h ? h.getBoundingClientRect() : null, c1 = [...g.querySelectorAll('button, a')].find(shown);
      return { id: g.id, text: h ? h.textContent.trim() : '', ok, cut: !!h && h.scrollWidth > h.clientWidth + 1, above: !!hr && !!c1 && hr.bottom <= c1.getBoundingClientRect().top + 0.5 };
    });
    // «Стекло»: у каждого значка своя ячейка (фон или кромка тенью), выбранная — светлее; между группами — разделитель (Нарек 07.12 19:09: «где кто кончается»)
    const lum = (c) => { const m = /rgba?\(([^)]+)\)/.exec(c || ''); if (!m) return null; const v = m[1].split(',').map(parseFloat); return { a: v.length > 3 ? v[3] : 1, l: (v[0] + v[1] + v[2]) / 3 }; };
    const cellOf = (b) => { const c = getComputedStyle(b), bg = lum(c.backgroundColor); return (bg && bg.a > 0.04) || (c.boxShadow && c.boxShadow !== 'none'); };
    const pcells = [...document.querySelectorAll('#panel .mf-b')].filter(shown);
    const noCell = pcells.filter((b) => !cellOf(b) && !(b.closest('.seg') && b.classList.contains('on'))).map((b) => b.id || b.getAttribute('data-tod') || b.getAttribute('data-wx') || b.getAttribute('data-lang') || b.getAttribute('data-size') || '?');
    const ind = q('#pnTod .seg-ind'), cell0 = q('#pnTod .mf-b:not(.on)');
    const selA = ind ? (lum(getComputedStyle(ind).backgroundColor) || { a: 0 }).a : 0, cellA = cell0 ? (lum(getComputedStyle(cell0).backgroundColor) || { a: 0 }).a : 0;
    const groups = [...document.querySelectorAll('#panel .mf-g')].filter((g) => shown(g));
    const noLine = groups.slice(1).filter((g) => { const s = getComputedStyle(g, '::before'); return !(s.content && s.content !== 'none' && parseFloat(s.height) > 0); }).map((g) => g.id);
    const sc = q('.panel-scroll');
    return { W, H, missing, out, words, noTip, share: (pr[3] - pr[1]) / H, top: pr[1], right: st.right - pr[2], edge, small, cut, skinOff, clip: cp, menuRight: st.right - mb[2], menuBottom: H - mb[3],
      scrollW: document.documentElement.scrollWidth, aboutOpen: q('.p-about').classList.contains('open'), heads, scrollH: sc.scrollHeight, clientH: sc.clientHeight, noCell, selA, cellA, noLine };
  });
  res.m[tag] = r;
  if (r.missing.length) bad(tag + ': нет пунктов: ' + r.missing.join(', '));
  if (r.out) bad(tag + ': панель выходит за край экрана');
  if (r.scrollW > r.W) bad(tag + ': страница шире экрана (' + r.scrollW + ' > ' + r.W + ')');
  if (r.edge > 0) bad(tag + ': у меню есть обводка (' + r.edge + ' px)');
  if (r.small.length) bad(tag + ': кнопки меньше 44×44: ' + r.small.slice(0, 5).join(', '));
  if (r.cut.length) bad(tag + ': подписи обрезаны или вылезают: ' + r.cut.slice(0, 5).join(', '));
  if (r.words.length) bad(tag + ': в меню видны слова: ' + r.words.slice(0, 6).join(', '));
  if (r.noTip.length) bad(tag + ': у кнопок нет подписи (aria-label): ' + r.noTip.slice(0, 6).join(', '));
  if (r.right > 12.5) bad(tag + ': панель не у правого края (' + Math.round(r.right) + ' px)');
  if (r.menuRight > 16) bad(tag + ': кнопка меню не справа (' + Math.round(r.menuRight) + ' px от края)');
  if (r.skinOff > 1.5) bad(tag + ': бумага меню не совпадает с панелью (' + r.skinOff.toFixed(1) + ' px; ' + r.clip + ')');
  if (r.share > 0.48) bad(tag + ': панель занимает ' + Math.round(r.share * 100) + ' % высоты экрана (нужно ≈ 45 %, не больше 48 %)');
  const nh = r.heads.filter((h) => !h.ok || h.cut || !h.above);
  if (!r.heads.length) bad(tag + ': в меню нет групп с заголовком');
  else if (nh.length) bad(tag + ': у групп нет заголовка над значками или он обрезан: ' + nh.map((h) => h.id + (h.cut ? ' (обрезан «' + h.text + '»)' : '')).join(', '));
  if (r.noCell.length) bad(tag + ': у значков нет своей ячейки: ' + r.noCell.slice(0, 6).join(', '));
  if (!(r.selA > r.cellA + 0.2)) bad(tag + ': выбранная ячейка не светлее остальных (' + r.selA + ' против ' + r.cellA + ')');
  if (r.noLine.length) bad(tag + ': между группами нет разделителя: ' + r.noLine.join(', '));
  return r;
}
// закрыто: бумага — невидимая капля у правого края на высоте кнопки (отсюда она и рождается)
async function closedShape(page, tag) {
  const c = await page.evaluate(() => {
    const s = document.getElementById('menuSkin'), cs = getComputedStyle(s), mb = document.getElementById('menuBtn').getBoundingClientRect();
    const shape = window.__clipShape(s);
    return { vis: cs.visibility, op: +cs.opacity, shape, mb: [mb.left, mb.top, mb.right, mb.bottom], edge: (function (g) { return g.offsetLeft + g.offsetWidth; })(document.getElementById('stage')) };
  });
  res.m[tag + ':closed'] = c;
  if (c.vis !== 'hidden' && c.op > 0.02) bad(tag + ': закрытое меню видно (бумага не спрятана)');
  if (!c.shape || Math.abs(c.shape[2] - c.edge) > 1 || c.shape[2] - c.shape[0] > 14 || Math.abs((c.shape[1] + c.shape[3]) / 2 - (c.mb[1] + c.mb[3]) / 2) > 2)
    bad(tag + ': закрытая бумага не капля у правого края на высоте кнопки (' + JSON.stringify(c.shape) + ')');
}

try {
  if (MODE === 'shots') {
    const od = out; fs.mkdirSync(od, { recursive: true });
    for (const [w, view] of [['390', { width: 390, height: 844 }], ['375', { width: 375, height: 667 }]]) {
      for (const lang of ['ru', 'hy']) {
        if (opt.only && !String(opt.only).split(',').includes(w + '-' + lang)) continue;
        const tag = w + '-' + lang, ftag = tag, page = await load(view, lang);
        await page.screenshot({ path: path.join(od, ftag + '-closed.png') });
        await closedShape(page, tag);
        await openMenu(page);
        const a = await audit(page, tag);
        if (a.aboutOpen) bad(tag + ': «О здании» раскрыт сразу (нужно: свёрнут, раскрывается кнопкой)');
        if (w === '390' && a.share > 0.62) bad(tag + ': открытая панель занимает ' + Math.round(a.share * 100) + ' % высоты экрана (> 62 %)');
        await page.screenshot({ path: path.join(od, ftag + '-open.png') });
        // подпись при касании: над значком, в экране, слово на языке страницы; гаснет к ~1 с
        const tip = await page.evaluate(() => {
          const b = document.querySelector('[data-tod=sunset]'); b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true }));
          const t = document.getElementById('mfTip'), r = t.getBoundingClientRect(), br = b.getBoundingClientRect();
          return { on: t.classList.contains('on'), text: t.textContent, r: [r.left, r.top, r.right, r.bottom], above: r.bottom <= br.top + 0.5, W: innerWidth };
        });
        await settle(page, 1500);
        await page.screenshot({ path: path.join(od, ftag + '-tip.png') });
        await page.evaluate(() => window.__e2.advance(1150));
        tip.after = await page.evaluate(() => document.getElementById('mfTip').classList.contains('on'));
        res.m[tag + ':tip'] = tip;
        if (!tip.on || !tip.text.trim()) bad(tag + ': касание значка не показало подпись');
        else if (!tip.above || tip.r[0] < 0 || tip.r[2] > tip.W) bad(tag + ': подпись не над значком или за краем экрана');
        if (tip.after) bad(tag + ': подпись не погасла за ~1 с');
        {   // прокрутка внутри панели — до последней кнопки, край отмечен
          const s0 = await page.evaluate(() => ({ sc: document.getElementById('panel').getAttribute('data-sc') }));
          await page.evaluate(() => { const sc = document.querySelector('.panel-scroll'); sc.scrollTop = sc.scrollHeight; });
          await sleep(150); await settle(page, 2000);
          const s1 = await page.evaluate(() => {
            const sc = document.querySelector('.panel-scroll'), r = sc.getBoundingClientRect(), b = document.getElementById('aboutTgl').getBoundingClientRect();
            const hs = [...sc.querySelectorAll('.mf-h')].filter((h) => h.offsetParent !== null);
            return { can: sc.scrollHeight > sc.clientHeight + 8, top: sc.scrollTop, last: b.bottom <= r.bottom + 0.5 && b.top >= r.top - 0.5, sc: document.getElementById('panel').getAttribute('data-sc'),
              lastHead: hs.length ? hs[hs.length - 1].textContent : '' };
          });
          res.m[tag + ':scroll'] = { s0, s1 };
          if (!s1.can) bad(tag + ': в панели нечего прокручивать (всё влезло — панель не компактная?)');
          if (!s1.last) bad(tag + ': прокрутка не доводит до последней кнопки («О здании»)');
          if (s0.sc !== 'top' || s1.sc !== 'end') bad(tag + ': край прокрутки не отмечен (было ' + s0.sc + ', стало ' + s1.sc + ')');
          await page.screenshot({ path: path.join(od, ftag + '-scroll.png') });
          await page.evaluate(() => { document.querySelector('.panel-scroll').scrollTop = 0; }); await sleep(120); await settle(page, 2000);
        }
        // ночь: меню открыто на ночном рисунке — ячейки и разделители должны читаться и на тёмном
        await page.evaluate(() => { document.querySelector('[data-tod=night]').click(); window.__e2.advance(2600); window.__e2.redraw(); });
        await settle(page, 3000); await page.evaluate(() => window.__e2.advance(1200));
        await audit(page, tag + '-night');
        await page.screenshot({ path: path.join(od, ftag + '-night.png') });
        await page.evaluate(() => { document.querySelector('[data-tod=day]').click(); window.__e2.advance(2600); window.__e2.redraw(); });
        await settle(page, 3000); await page.evaluate(() => window.__e2.advance(1200));
        await openAbout(page);
        const ab = await page.evaluate(() => ({ open: document.querySelector('.p-about').classList.contains('open'), h: document.getElementById('aboutText').getBoundingClientRect().height }));
        res.m[tag + ':about'] = ab;
        if (!ab.open || ab.h < 20) bad(tag + ': кнопка «О здании» не раскрыла текст');
        {   // e2.0.80: «О здании» открывается С НАЧАЛА — заголовок раздела виден наверху списка, текст не прокручен в самый низ
          const sa = await page.evaluate(() => { const sc = document.querySelector('.panel-scroll'), g = document.getElementById('mfAboutG'), a = document.getElementById('aboutText'), r = sc.getBoundingClientRect(), h = g.getBoundingClientRect(), t = a.getBoundingClientRect();
            return { top: sc.scrollTop, max: sc.scrollHeight - sc.clientHeight, headTop: h.top - r.top, headVisible: h.top >= r.top - 1 && h.bottom <= r.bottom + 1, textTop: t.top - r.top, textVisible: t.top < r.bottom - 8 }; });
          res.m[tag + ':aboutScroll'] = sa;
          if (sa.max > 4 && !(sa.headVisible && sa.headTop < 80)) bad(tag + ': «О здании» открылось не с начала: заголовок раздела не виден наверху (' + JSON.stringify(sa) + ')');
          if (!sa.textVisible) bad(tag + ': начало текста «О здании» не видно после раскрытия (' + JSON.stringify(sa) + ')');
        }
        await audit(page, tag + '-about');
        await page.screenshot({ path: path.join(od, ftag + '-about.png') });
        // закрыть и открыть снова: «О здании» снова свёрнут
        await closeMenu(page); await page.evaluate(() => window.__e2.advance(800)); await sleep(200);
        await closedShape(page, tag + '-again');
        await openMenu(page);
        const again = await page.evaluate(() => document.querySelector('.p-about').classList.contains('open'));
        if (again) bad(tag + ': после закрытия меню открылось с раскрытым «О здании»');
        await closeMenu(page);
        // ---------- e2.0.75: «О здании» со словом, размер текста словами, окно открытки и все прочие окна — «Стекло» ----------
        const WORD = { ru: { about: 'О здании', normal: 'Классический', large: 'Большой' }, hy: { about: 'Շենքի մասին', normal: 'Դասական', large: 'Մեծ' } }[lang];
        await openMenu(page);
        const wd = await page.evaluate(() => {
          const t = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(), b = e.closest('button').getBoundingClientRect();
            return { text: e.textContent.trim(), vis: r.width > 4 && getComputedStyle(e).visibility !== 'hidden', inside: r.left >= b.left - 0.5 && r.right <= b.right + 0.5, fs: parseFloat(getComputedStyle(e).fontSize) }; };
          return { about: t('#aboutTgl .mf-w'), normal: t('[data-size=normal] .sz'), large: t('[data-size=large] .sz'), ico: !!document.querySelector('#aboutTgl svg.ic') };
        });
        res.m[tag + ':words'] = wd;
        for (const k of ['about', 'normal', 'large']) {
          const w = wd[k];
          if (!w) bad(tag + ': у кнопки «' + k + '» нет подписи словом');
          else if (w.text !== WORD[k] || !w.vis || !w.inside) bad(tag + ': подпись «' + k + '» — «' + w.text + '» (нужно «' + WORD[k] + '», видна ' + w.vis + ', внутри кнопки ' + w.inside + ')');
        }
        if (!wd.ico) bad(tag + ': у «О здании» пропал значок «i»');
        // «Классический» и «Большой»: выбор запоминается (localStorage), Классический крупнее прежнего «обычного» (15/13/17), Большой заметно крупнее Классического
        const fsOf = () => page.evaluate(() => { const c = getComputedStyle(document.documentElement); return { size: document.documentElement.getAttribute('data-textsize'), body: parseFloat(c.getPropertyValue('--fs-body')), small: parseFloat(c.getPropertyValue('--fs-small')), card: parseFloat(c.getPropertyValue('--fs-card')), ls: (() => { try { return localStorage.getItem('chka-textsize'); } catch (e) { return 'ERR'; } })() }; });
        const pickSize = async (v) => { await page.evaluate((v) => document.querySelector('[data-size=' + v + ']').click(), v); await page.evaluate(() => window.__e2.advance(1200)); await settle(page); await sleep(200); await settle(page); };
        await pickSize('normal'); const fN = await fsOf();
        await page.evaluate(() => { const sc = document.querySelector('.panel-scroll'), g = document.getElementById('mfSizeG'); sc.scrollTop = Math.max(0, g.offsetTop - 40); window.__e2.advance(300); }); await sleep(250); await settle(page);
        await page.screenshot({ path: path.join(od, ftag + '-size.png') });
        await audit(page, tag + '-size');
        await pickSize('large'); const fL = await fsOf(); await pickSize('normal');
        res.m[tag + ':textsize'] = { normal: fN, large: fL };
        if (fN.size !== 'normal' || fN.ls !== 'normal') bad(tag + ': «Классический» не выбран или не запомнен (' + JSON.stringify(fN) + ')');
        if (fL.size !== 'large' || fL.ls !== 'large') bad(tag + ': «Большой» не выбран или не запомнен (' + JSON.stringify(fL) + ')');
        if (!(fN.body > 15 && fN.small > 13 && fN.card > 17)) bad(tag + ': «Классический» не крупнее прежнего обычного (15/13/17): ' + fN.body + '/' + fN.small + '/' + fN.card);
        if (!(fL.body >= fN.body + 3 && fL.small >= fN.small + 2 && fL.card >= fN.card + 4)) bad(tag + ': «Большой» не заметно крупнее «Классического»: ' + fL.body + '/' + fL.small + '/' + fL.card + ' против ' + fN.body + '/' + fN.small + '/' + fN.card);
        // подпись при касании — в стекле
        await page.evaluate(() => { const b = document.querySelector('[data-tod=sunset]'); b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', button: 0 })); window.__e2.advance(150); });
        await sleep(350);
        await glassProbe(page, tag + '-tip', ['tip']);
        // окно «Открытка»: из меню, в стиле «Стекло»
        const hasCard = await page.evaluate(() => !!document.getElementById('cardBtn') && !document.getElementById('cardBtn').hidden);
        if (hasCard) {
          await page.evaluate(() => document.getElementById('cardBtn').click());
          await page.evaluate(() => window.__e2.advance(600)); await settle(page, 9000); await sleep(300); await settle(page, 9000);
          const co = await page.evaluate(() => { const c = document.getElementById('cardCfg'), r = c.getBoundingClientRect(), g = document.getElementById('cardGo').getBoundingClientRect(), H = innerHeight, W = innerWidth;
            return { open: document.body.classList.contains('card-open'), inside: r.left >= -0.5 && r.right <= W + 0.5 && r.top >= -0.5 && r.bottom <= H + 0.5, share: (r.bottom - r.top) / H, go: g.width > 40 && g.height >= 43.5, op: +getComputedStyle(c).opacity, prevs: [...c.querySelectorAll('canvas')].map((q) => q.width > 10), title: (document.getElementById('cardTitle') || {}).textContent }; });
          res.m[tag + ':card'] = co;
          if (!co.open) bad(tag + ': кнопка «Открытка» не открыла окно');
          if (!co.inside) bad(tag + ': окно открытки выходит за экран');
          if (co.share > 0.8) bad(tag + ': окно открытки занимает ' + Math.round(co.share * 100) + ' % высоты');
          if (!co.go) bad(tag + ': в окне открытки кнопка «Сохранить» меньше 44 px');
          if (co.op < 0.99) bad(tag + ': окно открытки не проявилось (' + co.op + ')');
          if (co.prevs.some((v) => !v)) bad(tag + ': в окне открытки не нарисованы лицо и оборот');
          {   // e2.0.80: живой предпросмотр — уменьшенная открытка такой, какой сохранится; оборот появляется, когда выбран «Добавить оборот»
            const pv = () => page.evaluate(() => { const f = document.getElementById('cardPrev'), b = document.getElementById('cardPrevB'), fr = f.getBoundingClientRect(), br = b.getBoundingClientRect(), pr = document.querySelector('#cardCfg .cc-prev');
              const ink = (c) => { const x = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < x.length; i += 40) if (x[i + 3] > 0 && (x[i] < 235 || x[i + 1] < 235 || x[i + 2] < 235)) n++; return n; };
              return { front: [fr.width, fr.height], backShown: br.width > 4, two: pr.classList.contains('two'), inkF: ink(f), inkB: br.width > 4 ? ink(b) : -1,
                fest: !!document.getElementById('cardFest') }; });
            const p0 = await pv();
            if (p0.backShown || p0.front[0] < 100 || p0.front[1] < 180 || p0.inkF < 50) bad(tag + ': предпросмотр открытки: лицо не нарисовано или мелкое, оборот показан без выбора (' + JSON.stringify(p0) + ')');
            if (p0.fest) bad(tag + ': в окне открытки осталась кнопка «Этот миг» (#cardFest; убрана в e2.0.87)');
            await page.evaluate(() => document.getElementById('cardBack').click()); await sleep(450);
            const p1 = await pv();
            if (!p1.backShown || !p1.two || p1.inkB < 50) bad(tag + ': «Добавить оборот» не показал оборот в предпросмотре (' + JSON.stringify(p1) + ')');
            res.m[tag + ':cardPrev'] = { p0, p1 };
          }
          {   // e2.0.87: подписи лица и оборота «Луч» — внутри своих полей и кадра (≥ 24 px от края), не налезают — на своих и на самых длинных строках, язык страницы + en
            const LONG = { ru: ['Церковь Святого Погоса и Петроса в центре старого Еревана', 'V–VI вв. – 1930–1931 · снесена по генплану'], hy: ['Սուրբ Պողոս-Պետրոս եկեղեցի՝ հին Երևանի սրտում', 'V–VI դդ. – 1930–1931 թթ․ ավերվել է'], en: ['Saints Poghos and Petros church in the heart of old Yerevan', 'Fifth–sixth century – 1930–1931 · demolished'] };
            const lab = {};
            for (const L of lang === 'en' ? ['en'] : [lang, 'en']) {
              if (L !== lang) { await page.evaluate((L) => document.querySelector('[data-lang=' + L + ']').click(), L); await page.evaluate(() => window.__e2.advance(900)); await settle(page, 6000); await sleep(300); }
              lab[L] = await page.evaluate((LONG) => { const l = window.E2.lang(), out = {}, mk = (v) => { const o = {}; o[l] = v; return o; };
                const one = (n, y) => { const r = window.__card.front(0.5, n, y); if (!r) return { bad: ['открытка не собралась'], n: 0, nb: 0 };
                  const sides = [['лицо', r.log.texts], ['оборот', r.log.back.texts]], badt = [];
                  for (const [sd, T] of sides) {
                    for (const q of T) { const b = q.box; if (q.x0 < b[0] - 0.5 || q.x1 > b[2] + 0.5 || q.y0 < b[1] - 0.5 || q.y1 > b[3] + 0.5 || q.x0 < 24 || q.x1 > 1056) badt.push(sd + ': ' + q.t); }
                    for (let a = 0; a < T.length; a++) for (let c = a + 1; c < T.length; c++) { const p = T[a], q = T[c]; if (Math.min(p.x1, q.x1) - Math.max(p.x0, q.x0) > 2 && Math.min(p.y1, q.y1) - Math.max(p.y0, q.y0) > 2) badt.push(sd + ': налезают «' + p.t + '» и «' + q.t + '»'); }
                  }
                  return { n: r.log.texts.length, nb: r.log.back.texts.length, bad: badt }; };
                out.own = one(); out.long = one(mk(LONG[l][0]), mk(LONG[l][1])); out.lang = l; return out; }, LONG);
            }
            if (lang !== 'en') { await page.evaluate((L) => document.querySelector('[data-lang=' + L + ']').click(), lang); await page.evaluate(() => window.__e2.advance(900)); await settle(page, 6000); await sleep(300); }
            res.m[tag + ':label'] = lab;
            for (const [L, o] of Object.entries(lab)) for (const k of ['own', 'long']) { const v = o[k];
              if (v.bad.length || v.n < 4 || v.nb < 4) bad(tag + ': подпись открытки вылезает или налезает (' + L + ', ' + k + '): ' + JSON.stringify(v)); }
          }
          await glassProbe(page, tag + '-card', ['card']);
          await page.evaluate(() => { document.getElementById('cardToast').classList.add('on'); }); await sleep(200);
          await glassProbe(page, tag + '-toast', ['toast']);
          await page.screenshot({ path: path.join(od, ftag + '-card.png') });
          // подпись при касании над превью
          await page.evaluate(() => { document.getElementById('cardToast').classList.remove('on'); const c = document.getElementById('cardPrev'); c.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', button: 0 })); });
          await sleep(300);
          const tp = await page.evaluate(() => { const t = document.getElementById('mfTip'); return { on: t.classList.contains('on'), text: t.textContent }; });
          if (!tp.on || !tp.text) bad(tag + ': подпись при касании над превью открытки не появилась');
          await glassProbe(page, tag + '-cardtip', ['tip']);
          await page.evaluate(() => document.getElementById('cardCfgClose').click()); await settle(page); await sleep(300);
          const gone = await page.evaluate(() => ({ open: document.body.classList.contains('card-open'), vis: getComputedStyle(document.getElementById('cardCfg')).visibility }));
          if (gone.open || gone.vis !== 'hidden') bad(tag + ': окно открытки не закрылось (' + JSON.stringify(gone) + ')');
        } else bad(tag + ': кнопки «Открытка» нет — окно не проверить');
        // «Фото» (e2.0.90): значок в меню, табличка, бирки и ручка линии — «Стекло»
        const hasOrig = await page.evaluate(() => !!(E2.Orig && E2.Orig.any()));
        if (hasOrig) {
          {   // e2.0.90 (Нарек 09.12 20:25): «Фото» — значок рядом с «Ожить» без слова; слово — подписью при касании («Фото» / «Լուսանկար»);
              // на кадре без снимка значок погашен (aria-disabled), касание показывает «Фото нет», режим не включается; ползунок — на каждом кадре со снимком.
              // Слово «До и после» не используется нигде на странице (решение Нарека).
            await openMenu(page);
            const OW = { ru: ['Посмотреть оригинал', 'Фото нет'], hy: ['Տեսնել բնօրինակը', 'Լուսանկար չկա'] }[lang];   // e2.0.91 (Нарек 09.12 21:04): «Посмотреть оригинал»
            const ob = await page.evaluate(() => { const b = document.querySelector('[data-orig]'), r = b.getBoundingClientRect(), sh = document.querySelector('[data-show]'), acts = b.closest('.mf-acts');
              const sr = sh ? sh.getBoundingClientRect() : null;
              return { tip: b.getAttribute('aria-label') || '', word: (b.textContent || '').trim(), ico: !!b.querySelector('svg.ic'), inActs: !!acts, rowShow: !!sr && Math.abs(sr.top - r.top) < 2, w: r.width, h: r.height,
                off: b.getAttribute('aria-disabled') === 'true', N: window.E2_BUILDING.frames.length, ba: /До и после|Առաջ և հետո|Before \/ After/.test(document.body.innerText + ' ' + [...document.querySelectorAll('[aria-label]')].map((e) => e.getAttribute('aria-label')).join(' ')) }; });
            res.m[tag + ':origBtn'] = ob;
            if (ob.ba) bad(tag + ': на странице есть слово «До и после» (Нарек: не использовать)');
            if (ob.word) bad(tag + ': у значка «Фото» видно слово «' + ob.word + '» (нужно — только значок, слово подписью при касании)');
            if (!ob.ico || !ob.inActs || !ob.rowShow || ob.w < 44 || ob.h < 44) bad(tag + ': значок «Фото» не рядом с «Ожить» или меньше 44 px (' + JSON.stringify(ob) + ')');
            if (ob.tip !== OW[ob.off ? 1 : 0]) bad(tag + ': значок «Фото» назван «' + ob.tip + '» (нужно «' + OW[ob.off ? 1 : 0] + '»)');
            {   // подпись при касании — то же «Стекло», что у остальных значков
              await page.evaluate(() => { const b = document.querySelector('[data-orig]'); b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true })); });
              await sleep(300);
              const tp = await page.evaluate(() => { const t = document.getElementById('mfTip'); return { on: t.classList.contains('on'), text: t.textContent }; });
              res.m[tag + ':origTip'] = tp;
              if (!tp.on || tp.text !== OW[ob.off ? 1 : 0]) bad(tag + ': подпись при касании значка «Фото» — «' + tp.text + '» (нужно «' + OW[ob.off ? 1 : 0] + '»)');
              await glassProbe(page, tag + '-origtip', ['tip']);
            }
            await closeMenu(page); await page.evaluate(() => window.__e2.advance(800));
            const per = [];
            for (let i = 0; i < ob.N; i++) {
              await page.evaluate((i) => { window.__e2.go(i); }, i);
              for (let k = 0; k < 40; k++) { await page.evaluate(() => window.__e2.advance(150)); if (await page.evaluate((i) => window.__e2.state().frame === i, i)) break; }
              await settle(page, 6000);
              const has = await page.evaluate((i) => E2.Orig.has(i), i);
              await openMenu(page);
              const bt = await page.evaluate(() => { const b = document.querySelector('[data-orig]'); return { off: b.getAttribute('aria-disabled') === 'true', text: b.getAttribute('aria-label') || '' }; });
              await closeMenu(page); await page.evaluate(() => window.__e2.advance(600));
              const row = { i, has, btn: bt };
              if (has) {
                if (bt.off || bt.text !== OW[0]) bad(tag + ': кадр ' + i + ' со снимком: значок «Фото» погашен или с чужой подписью (' + JSON.stringify(bt) + ')');
                await page.evaluate(() => window.__e2.orig('open'));
                for (let k = 0; k < 30; k++) { await page.evaluate(() => window.__e2.advance(250)); await sleep(60); if (await page.evaluate(() => window.__e2.orig().ready)) break; }
                const st = await page.evaluate(() => { window.__e2.orig('set', 0.25); window.__e2.advance(300); const a = window.__e2.orig(); window.__e2.orig('set', 0.75); window.__e2.advance(300); const b = window.__e2.orig(); return { ready: b.ready, a: a.cut, b: b.cut, img: !!b.img && b.img.width > 50 }; });
                row.slider = st;
                if (!st.ready || !st.img || Math.abs(st.a - 0.25) > 0.02 || Math.abs(st.b - 0.75) > 0.02) bad(tag + ': ползунок «Фото» на кадре ' + i + ' не работает (' + JSON.stringify(st) + ')');
                await page.evaluate(() => { window.__e2.orig('close'); window.__e2.advance(900); }); await sleep(100);
              } else if (!bt.off || bt.text !== OW[1]) bad(tag + ': кадр ' + i + ' без снимка: значок должен быть погашен с подписью «' + OW[1] + '» (' + JSON.stringify(bt) + ')');
              per.push(row);
            }
            res.m[tag + ':origFrames'] = per;
            await page.evaluate(() => { window.__e2.go(0); }); for (let k = 0; k < 40; k++) { await page.evaluate(() => window.__e2.advance(150)); if (await page.evaluate(() => window.__e2.state().frame === 0)) break; } await settle(page, 6000);
          }
          await openMenu(page);
          await page.evaluate(() => document.querySelector('[data-orig]').click());
          for (let k = 0; k < 12; k++) { await page.evaluate(() => window.__e2.advance(250)); await sleep(120); }
          await settle(page, 9000); await sleep(600); await settle(page, 9000);
          await glassProbe(page, tag + '-orig', ['ogPlate', 'ogTag', 'ogDot']);
          await page.screenshot({ path: path.join(od, ftag + '-orig.png') });
          await closeMenu(page); await page.evaluate(() => window.__e2.advance(1200)); await settle(page);
        }
        // ---------- e2.0.80: кнопка показа — подпись-девиз «Չկա, բայց կա», меню мягко закрывается, девиз проявляется на экране ~1,2 с, гаснет — идёт показ ----------
        if (await page.evaluate(() => { const sh = E2.fxGet('show'); return !!sh && sh.has(E2.Stage.frame()); })) {
          await openMenu(page);
          const sh = await page.evaluate(() => { const b = document.querySelector('[data-show]'); b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true }));
            const t = document.getElementById('mfTip'), r = t.getBoundingClientRect(), br = b.getBoundingClientRect(); return { tip: t.textContent, on: t.classList.contains('on'), above: r.bottom <= br.top + 0.5 }; });
          res.m[tag + ':showTip'] = sh;
          if (sh.tip !== 'Չկա, բայց կա' || !sh.on || !sh.above) bad(tag + ': подпись над значком показа — «' + sh.tip + '», нужно «Չկա, բայց կա» над значком (' + JSON.stringify(sh) + ')');
          await page.evaluate(() => document.querySelector('[data-show]').click());
          const tl = []; let shot = false;
          for (let t = 0; t <= 4500; t += 100) {
            await page.evaluate(() => window.__e2.advance(100, 20));   // шаг 20 мс: ровно 100 мс на тик (по умолчанию шаг 32 → 128 мс)
            const q = await page.evaluate(() => { const m = document.getElementById('motto'); return { t: 0, panel: document.body.classList.contains('panel-open'), on: m.classList.contains('on'), op: +getComputedStyle(m).opacity, run: !!(E2.fxGet('show') || {}).run, text: m.textContent }; });
            q.t = t + 100; tl.push(q);
            if (!shot && q.on && q.op > 0.9) { shot = true; await sleep(250); await page.screenshot({ path: path.join(od, ftag + '-motto.png') }); }
            if (q.run) break;
          }
          const tc = (tl.find((q) => !q.panel) || {}).t, tm = (tl.find((q) => q.on) || {}).t, tr = (tl.find((q) => q.run) || {}).t, mt = (tl.find((q) => q.on) || {}).text;
          res.m[tag + ':motto'] = { tc, tm, tr, text: mt };
          if (!tc || !tm || !tr || !(tc <= tm && tm < tr)) bad(tag + ': порядок показа неверный: меню закрылось ' + tc + ' мс, девиз ' + tm + ', показ ' + tr + ' (нужно: меню → девиз → показ)');
          else if (tr - tm < 1000 || tr - tm > 1800) bad(tag + ': девиз на экране ' + (tr - tm) + ' мс (нужно ≈ 1,2 с)');
          if (mt !== 'Չկա, բայց կա') bad(tag + ': девиз на экране — «' + mt + '»');
          await page.evaluate(() => window.__e2.show(-1)); await page.evaluate(() => window.__e2.advance(1500)); await settle(page, 6000);
          const after = await page.evaluate(() => ({ run: !!(E2.fxGet('show') || {}).run, on: document.body.classList.contains('show-on'), panel: document.body.classList.contains('panel-open'), orig: document.body.classList.contains('orig-on'), card: document.body.classList.contains('card-open'), fading: window.__e2.state().fading }));
          res.m[tag + ':afterShow'] = after;
          if (after.run || after.on || after.panel || after.orig || after.card) bad(tag + ': после показа остались открытые состояния ' + JSON.stringify(after));
        }
        // плашка кадра и бирка
        await page.evaluate(() => { const g = document.getElementById('plateTag'); g.classList.add('on'); g.click(); window.__e2.advance(600); });
        await sleep(500); await settle(page);
        await glassProbe(page, tag + '-plate', ['plate']);
        await page.screenshot({ path: path.join(od, ftag + '-plate.png') });
        await page.evaluate(() => window.__e2.advance(4500)); await sleep(500);
        await page.evaluate(() => document.getElementById('plateTag').classList.add('on')); await sleep(400);
        await glassProbe(page, tag + '-tag', ['tag']);
        // «Во весь экран»: кнопка выхода
        await openMenu(page);
        await page.evaluate(() => document.getElementById('fsBtn').click());
        await page.evaluate(() => { window.__e2.advance(800); if (!document.body.classList.contains('immersive')) document.body.classList.add('immersive'); }); await sleep(900); await settle(page);
        await glassProbe(page, tag + '-exit', ['exit']);
        await page.screenshot({ path: path.join(od, ftag + '-fs.png') });
        await page.evaluate(() => { document.getElementById('immExit').click(); document.body.classList.remove('immersive'); window.__e2.advance(600); });
        await sleep(300); await settle(page);
        if (await page.evaluate(() => document.body.classList.contains('panel-open'))) await closeMenu(page);
        await page.evaluate(() => window.__e2.advance(800)); await settle(page);
        // световые края (e2.0.70, вместо стрелок): две зоны ~17 % у краёв сцены, без значков и кнопок; видны после касания, через 3 с гаснут (зона нажатия остаётся);
        // e2.0.91: кадры ПО КРУГУ — на первом кадре свет и нажатие с обеих сторон; нажатие у правого края — волна и следующий кадр; свайп влево — тоже; нажатие у левого края на кадре 1 — назад;
        // на кадре 0 нажатие слева и свайп вправо — последний кадр, с последнего нажатие справа и свайп влево — снова кадр 0
        const tapAt = (x, y, id) => page.evaluate((x, y, id) => { const sg = document.getElementById('stage');
          sg.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: id, clientX: x, clientY: y }));
          sg.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: id, clientX: x, clientY: y })); }, x, y, id);
        const waitFrame = async (n) => { for (let k = 0; k < 40; k++) { await page.evaluate(() => window.__e2.advance(100)); if (await page.evaluate((n) => window.__e2.state().frame === n, n)) break; } return page.evaluate(() => window.__e2.state().frame); };
        const edgeInfo = () => page.evaluate(() => {
          const H = innerHeight, sg = document.getElementById('stage'), L = sg.offsetLeft, W = sg.offsetWidth;
          const e = ['l', 'r'].map((k) => { const el = document.querySelector('.edge.edge-' + k), r = el.getBoundingClientRect(), g = el.querySelector('.eg'), cs = getComputedStyle(el);
            return { k, w: r.width / W, top: r.top, bottom: r.bottom, left: r.left - L, right: L + W - r.right, shown: cs.display !== 'none', op: +getComputedStyle(g).opacity, pe: cs.pointerEvents, txt: el.textContent.trim(), btns: el.querySelectorAll('button, svg, img').length }; });
          return { e, H, idle: document.body.classList.contains('edges-idle'), arrows: document.querySelectorAll('.side-arrow, .arrow-btn, .nav-btn').length };
        });
        await tapAt(300, 500, 6); await page.evaluate(() => window.__e2.advance(900)); await settle(page);   // касание рисунка — свет виден
        const ar = await edgeInfo();
        await page.evaluate(() => window.__e2.advance(3200)); await settle(page);
        ar.idleOp = await edgeInfo();
        await page.screenshot({ path: path.join(od, ftag + '-edges-idle.png') });
        await tapAt(300, ar.H * 0.6, 8);   // касание рисунка (в середине, вне зон) — свет возвращается
        ar.wake = await page.evaluate(() => !document.body.classList.contains('edges-idle'));
        await page.evaluate(() => window.__e2.advance(900)); await settle(page);
        await page.screenshot({ path: path.join(od, ftag + '-edges-on.png') });
        ar.firstOn = await page.evaluate(() => ({ l: getComputedStyle(document.querySelector('.edge.edge-l')).display !== 'none', r: getComputedStyle(document.querySelector('.edge.edge-r')).display !== 'none' }));
        // нажатие в зоне погасшего правого края → волна → кадр 1
        await page.evaluate(() => window.__e2.advance(3200)); ar.idle1 = await page.evaluate(() => document.body.classList.contains('edges-idle'));
        const sw0 = await page.evaluate(() => document.getElementById('stage').offsetWidth + document.getElementById('stage').offsetLeft);
        await tapAt(sw0 - 22, ar.H * 0.45, 9);
        ar.waveOn = await page.evaluate(() => document.querySelector('.edge.edge-r').classList.contains('wave'));
        await page.evaluate(() => window.__e2.advance(120)); await page.evaluate(() => { for (const a of document.querySelector('.edge.edge-r .ew').getAnimations()) a.pause(); });
        await page.evaluate(() => { for (const a of document.querySelector('.edge.edge-r .ew').getAnimations()) a.currentTime = 150; });
        ar.waveOp = await page.evaluate(() => +getComputedStyle(document.querySelector('.edge.edge-r .ew')).opacity);
        await page.screenshot({ path: path.join(od, ftag + '-edges-wave.png') });
        await page.evaluate(() => { for (const a of document.querySelector('.edge.edge-r .ew').getAnimations()) a.play(); });
        ar.wave = await page.evaluate(() => { const w = document.querySelector('.edge.edge-r .ew'), r = w.getBoundingClientRect(), g = getComputedStyle(document.querySelector('.edge.edge-r .eg')).backgroundImage, wb = getComputedStyle(w).backgroundImage, an = w.getAnimations()[0];
          return { top: r.top, bottom: r.bottom, H: innerHeight, glow: g, waveBg: wb, dur: an ? an.effect.getTiming().duration : 0, warm: /rgba?\(255, (1\d\d|20\d), /.test(g + wb) }; });
        ar.tapFrame = await waitFrame(1);
        await page.evaluate(() => window.__e2.advance(600)); ar.waveOff = await page.evaluate(() => !document.querySelector('.edge.edge-r').classList.contains('wave'));
        // нажатие у левого края (теперь кадр 1 → свет слева есть) — назад, кадр 0
        ar.leftGeo = (await edgeInfo()).e[0];
        await tapAt(20, ar.H * 0.45, 10); await page.evaluate(() => window.__e2.advance(300)); ar.fadeMid = await page.evaluate(() => window.__e2.state().fading);
        await page.evaluate(() => window.__e2.advance(450)); ar.fadeEnd = await page.evaluate(() => window.__e2.state().fading);   // кадр перетекает 640 мс: к 300 мс ещё идёт, к 750 мс — закончилось
        ar.backFrame = await waitFrame(0);
        // по кругу (e2.0.91): кадр 0 → нажатие слева → последний; последний → нажатие справа → 0; кадр 0 → свайп вправо → последний; последний → свайп влево → 0
        const nLast = (await page.evaluate(() => window.E2_BUILDING.frames.length)) - 1;
        const swipe = (x0, x1, id) => page.evaluate((x0, x1, id) => { const sg = document.getElementById('stage'), y = innerHeight * 0.6;
          sg.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: id, clientX: x0, clientY: y }));
          sg.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: id, clientX: x1, clientY: y + 10 })); }, x0, x1, id);
        ar.loop = {};
        await page.evaluate(() => window.__e2.advance(900)); await tapAt(20, ar.H * 0.45, 11); ar.loop.tapBack = await waitFrame(nLast);
        await page.evaluate(() => window.__e2.advance(900)); await tapAt(sw0 - 22, ar.H * 0.45, 12); ar.loop.tapFwd = await waitFrame(0);
        await page.evaluate(() => window.__e2.advance(900)); await swipe(160, 300, 13); ar.loop.swBack = await waitFrame(nLast);
        await page.evaluate(() => window.__e2.advance(900)); await swipe(300, 160, 14); ar.loop.swFwd = await waitFrame(0);
        await page.evaluate(() => window.__e2.advance(900));
        // свайп влево — следующий кадр
        await page.evaluate(() => { const sg = document.getElementById('stage'), y = innerHeight * 0.6;
          sg.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: 7, clientX: 300, clientY: y }));
          sg.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: 7, clientX: 160, clientY: y + 10 })); });
        ar.frame = await waitFrame(1);
        await page.evaluate(() => window.__e2.advance(3200)); ar.idle2 = await page.evaluate(() => document.body.classList.contains('edges-idle'));
        res.m[tag + ':edges'] = ar;
        if (ar.arrows) bad(tag + ': стрелки остались (' + ar.arrows + ')');
        if (ar.e.some((x) => x.btns || x.txt || x.pe !== 'none')) bad(tag + ': в световых краях есть значок / текст / кнопка');
        if ([ar.e[1], ar.leftGeo].some((x) => !x.shown || x.w < 0.14 || x.w > 0.2 || x.top > 1 || x.bottom < ar.H - 1 || (x.k === 'l' ? x.left > 2 : x.right > 2))) bad(tag + ': световые края не 15–18 % ширины / не на всю высоту экрана: ' + JSON.stringify(ar.e));
        if (ar.firstOn.l !== true || ar.firstOn.r !== true) bad(tag + ': на первом кадре нет края слева или справа (кадры по кругу) ' + JSON.stringify(ar.firstOn));
        if (nLast > 0 && (ar.loop.tapBack !== nLast || ar.loop.tapFwd !== 0 || ar.loop.swBack !== nLast || ar.loop.swFwd !== 0)) bad(tag + ': кадры не по кругу (0 ←: ' + ar.loop.tapBack + ', последний →: ' + ar.loop.tapFwd + ', свайп 0 →: ' + ar.loop.swBack + ', свайп последний ←: ' + ar.loop.swFwd + ', нужно ' + nLast + '/0/' + nLast + '/0)');
        if (ar.e[1].op < 0.5) bad(tag + ': правый край не виден при открытии (прозрачность ' + ar.e[1].op + ')');
        if (!ar.idleOp.idle || ar.idleOp.e[1].op > 0.02) bad(tag + ': световые края не погасли через 3 с без касаний');
        if (!ar.wake) bad(tag + ': касание рисунка не вернуло свет краёв');
        if (!ar.idle1) bad(tag + ': перед нажатием края не погасли');
        if (!ar.waveOn || !(ar.waveOp > 0.15)) bad(tag + ': нажатие в погасшей зоне — нет волны (класс ' + ar.waveOn + ', прозрачность ' + ar.waveOp + ')');
        if (ar.tapFrame !== 1) bad(tag + ': нажатие у правого края не перелистнуло кадр (кадр ' + ar.tapFrame + ')');
        if (!ar.waveOff) bad(tag + ': волна не закончилась за 1 с');
        if (ar.wave.warm || !/rgba\(255, 255, 255, 0\.[1-9]/.test(ar.wave.glow) || !/rgba\(255, 255, 255/.test(ar.wave.waveBg)) bad(tag + ': свет краёв и волны не белый: ' + ar.wave.glow.slice(0, 120));
        if (ar.wave.top > 1 || ar.wave.bottom < ar.wave.H - 1) bad(tag + ': волна не на всю высоту экрана (' + Math.round(ar.wave.top) + '…' + Math.round(ar.wave.bottom) + ' из ' + ar.wave.H + ')');
        if (ar.wave.dur < 650 || ar.wave.dur > 900) bad(tag + ': волна идёт ' + ar.wave.dur + ' мс (нужно ≈ 700–800, в такт перетеканию 500–700 мс)');
        if (!ar.fadeMid || ar.fadeEnd) bad(tag + ': перетекание кадра при нажатии края не ≈ 500–700 мс (на 300 мс идёт: ' + ar.fadeMid + ', на 750 мс идёт: ' + ar.fadeEnd + ')');
        if (ar.backFrame !== 0) bad(tag + ': нажатие у левого края не вернуло кадр 0 (кадр ' + ar.backFrame + ')');
        if (ar.frame !== 1) bad(tag + ': свайп влево не перелистнул кадр (кадр ' + ar.frame + ')');
        if (!ar.idle2) bad(tag + ': после свайпа свет краёв не погас снова');
        await page.evaluate(() => window.__e2.go(0)); for (let k = 0; k < 30; k++) { await page.evaluate(() => window.__e2.advance(100)); if (await page.evaluate(() => window.__e2.state().frame === 0)) break; }
        await page.evaluate(() => window.__e2.advance(1500));
        // кадр-интерьер: кнопки погоды неактивны
        const fi = await page.evaluate(() => (window.E2_BUILDING.frames || []).findIndex((f) => f.kind === 'interior'));
        if (fi >= 0) {
          await page.evaluate((i) => window.__e2.go(i), fi);
          for (let k = 0; k < 40; k++) { await page.evaluate(() => window.__e2.advance(100)); if (await page.evaluate((i) => window.__e2.state().frame === i, fi)) break; }
          await page.evaluate(() => window.__e2.advance(1500));
          await openMenu(page);
          const dis = await page.evaluate(() => ['[data-wx=rain]', '[data-wx=snow]', '[data-wxoff]', '#windBtn'].map((s) => document.querySelector(s).disabled));
          res.m[tag + ':interior'] = { frame: fi, disabled: dis };
          if (dis.some((d) => !d)) bad(tag + ': на кадре-интерьере кнопки погоды активны');
          await audit(page, tag + '-interior');
          await page.screenshot({ path: path.join(od, ftag + '-interior.png') });
        }
        if (page.__errs.length) bad(tag + ': ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
        await page.close();
      }
    }
  } else if (MODE === 'video') {
    const DT = 1000 / FPS, fdir = path.join(out, 'open'); fs.mkdirSync(fdir, { recursive: true });
    for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));
    const page = await load({ width: 390, height: 844 }, opt.lang || 'ru');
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
        else if (e.closest('#panel')) e.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', button: 0, isPrimary: true }));   // касание: подпись над значком
        e.click(); return true;
      };
      // прокрутка списка пальцем — плавно (быстрый старт, долгое торможение), от времени ролика
      window.__scroll = (t, t0, t1, from, to) => { const sc = document.querySelector('.panel-scroll'); if (!sc || t < t0 || t > t1 + 20) return;
        const max = sc.scrollHeight - sc.clientHeight, k = Math.min(1, (t - t0) / (t1 - t0)), e = 1 - Math.pow(1 - k, 3);
        sc.scrollTop = Math.round((from + (to - from) * e) * max); };
    });
    const steps = [[T_OPEN, '#menuBtn'], [4500, '[data-tod=sunset]'], [T_CLOSE, '#menuBtn']];
    const scrolls = [[1700, 3000, 0, 1], [3300, 4200, 1, 0]];
    let k = 0, si = 0;
    for (let T = 0; T <= T_END + 0.1; T += DT, k++) {
      const t = Math.round(T), fire = [];
      while (si < steps.length && t >= steps[si][0]) fire.push(steps[si++][1]);
      await page.evaluate((args) => {
        const [t, dt, fire, scrolls] = args;
        if (t > 0) window.__e2.advance(dt); else window.__e2.redraw();
        fire.forEach((s) => window.__tap(s));
        scrolls.forEach((q) => window.__scroll(t, q[0], q[1], q[2], q[3]));
        void document.body.offsetWidth;   // переходы родились в этом кадре
        window.__tick(t);
        window.__e2.redraw();
      }, [t, DT, fire, scrolls]);

      await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
    }
    res.frames = k; res.fps = FPS;
    if (page.__errs.length) bad('ошибки JS (ролик): ' + page.__errs.slice(0, 3).join('; '));
    await page.close();
  } else if (MODE === 'edges') {
    // ролик нажатия у края (e2.0.70): касание рисунка — свет краёв, пауза, нажатие у правого края — волна и следующий кадр → OUT/edges/f0000.png… (mp4 собирает stanok.py)
    const DT = 1000 / FPS, fdir = path.join(out, 'edges'); fs.mkdirSync(fdir, { recursive: true });
    for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));
    const page = await load({ width: 390, height: 844 }, opt.lang || 'ru');
    await page.evaluate(() => {
      const st = document.createElement('style');
      st.textContent = '.tapdot{position:fixed;z-index:99;width:46px;height:46px;margin:-23px;border-radius:50%;pointer-events:none;background:radial-gradient(circle,rgba(255,255,255,.75) 0,rgba(255,255,255,.45) 45%,rgba(255,255,255,0) 70%)}';
      document.head.appendChild(st);
      window.__an = new Map();
      window.__tick = (T) => { for (const a of document.getAnimations()) { if (!window.__an.has(a)) { window.__an.set(a, T); a.pause(); } try { a.currentTime = Math.max(0, T - window.__an.get(a)); } catch (e) { /* снята */ } } };
      window.__tapXY = (x, y) => { const sg = document.getElementById('stage'), d = document.createElement('div'); d.className = 'tapdot'; d.style.left = x + 'px'; d.style.top = y + 'px'; document.body.appendChild(d);
        d.animate([{ opacity: 0, transform: 'scale(.6)' }, { opacity: 1, transform: 'scale(1)', offset: 0.25 }, { opacity: 0, transform: 'scale(1.15)' }], { duration: 650, easing: 'ease-out', fill: 'forwards' });
        for (const t of ['pointerdown', 'pointerup']) sg.dispatchEvent(new PointerEvent(t, { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: 5, clientX: x, clientY: y })); };
    });
    const steps = [[300, 250, 520], [4300, 366, 400]];   // [мс, x, y]: касание рисунка (в середине) → через 4 с (края погасли) нажатие у правого края
    let k = 0, si = 0;
    for (let T = 0; T <= 5400.1; T += DT, k++) {
      const t = Math.round(T), fire = [];
      while (si < steps.length && t >= steps[si][0]) fire.push(steps[si++]);
      await page.evaluate((args) => { const [t, dt, fire] = args;
        if (t > 0) window.__e2.advance(dt); else window.__e2.redraw();
        fire.forEach((q) => window.__tapXY(q[1], q[2]));
        void document.body.offsetWidth; window.__tick(t); window.__e2.redraw(); }, [t, DT, fire]);
      await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
    }
    res.frames = k; res.fps = FPS;
    res.frame = await page.evaluate(() => window.__e2.state().frame);
    if (res.frame !== 1) bad('ролик: нажатие у края не перелистнуло кадр (кадр ' + res.frame + ')');
    if (page.__errs.length) bad('ошибки JS (ролик краёв): ' + page.__errs.slice(0, 3).join('; '));
    await page.close();
  } else if (MODE === 'nav') {
    // e2.0.91 навигация по кадрам — три варианта на выбор Нареку (отзыв 09.12 21:04), только за ?nav=1|2|3: ролик 390×844 на каждый вариант
    // (касания — белое пятно) → OUT/nav<v>/f0000.png… (mp4 собирает ffmpeg); снимки OUT/nav<v>-<lang>.png (ru, hy) после смены кадра, OUT/nav3-<lang>-hint.png;
    // проверки: элементы варианта есть, кадры ПО КРУГУ (с первого назад — последний, с последнего вперёд — первый), подсказка варианта 3 на языке страницы,
    // в варианте 1 свет края ≤ 6 % и гаснет через ~1 с, в 2 и 3 света нет; кнопки вариантов 2 и 3 ≥ 44 px.
    const DT = 1000 / FPS, W = 390, H = 844, langs = (opt.langs || 'ru,hy').split(','), vars = (opt.navs || '1,2,3').split(',');
    const prep = async (page) => page.evaluate(() => {
      const st = document.createElement('style');
      st.textContent = '.tapdot{position:fixed;z-index:99;width:46px;height:46px;margin:-23px;border-radius:50%;pointer-events:none;background:radial-gradient(circle,rgba(255,255,255,.8) 0,rgba(255,255,255,.5) 45%,rgba(255,255,255,0) 70%)}';
      document.head.appendChild(st);
      window.__an = new Map();
      window.__tick = (T) => { for (const a of document.getAnimations()) { if (!window.__an.has(a)) { window.__an.set(a, T); a.pause(); } try { a.currentTime = Math.max(0, T - window.__an.get(a)); } catch (e) { /* снята */ } } };
      const dot = document.createElement('div'); dot.className = 'tapdot'; dot.style.opacity = '0'; document.body.appendChild(dot);
      window.__fing = (x, y, on) => { dot.style.left = x + 'px'; dot.style.top = y + 'px'; dot.style.opacity = on ? '1' : '0'; };
      const sg = document.getElementById('stage'), pe = (t, x, y, id) => sg.dispatchEvent(new PointerEvent(t, { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: id, clientX: x, clientY: y }));
      window.__tap = (x, y) => { pe('pointerdown', x, y, 5); pe('pointerup', x, y, 5); };
      window.__swipe = (x0, x1, y) => { pe('pointerdown', x0, y, 6); pe('pointerup', x1, y + 6, 6); };   // взмах одной парой событий: timeStamp — настоящее время, а ролик идёт медленнее
      window.__btn = (sel) => { const b = document.querySelector(sel), r = b.getBoundingClientRect(); b.click(); return [r.left + r.width / 2, r.top + r.height / 2]; };
    });
    const N = await (async () => { const p = await load({ width: W, height: H }, 'ru', '&nav=1'); const n = await p.evaluate(() => window.E2_BUILDING.frames.length); await p.close(); return n; })();
    const L = N - 1, ry = 0.47 * H;
    // сценарии: [мс, действие, …]; tap — касание сцены, edgeR / edgeL — нажатие у края, btn — кнопка, swipe — взмах x0 → x1, hint — подсказка, end — конец
    const SC = {
      1: [[400, 'tap', 200, 560], [2600, 'edgeR'], [4200, 'edgeR'], [5800, 'swipe', 120, 300], [7400, 'edgeL'], [8900, 'edgeL'], [10600, 'end']],
      2: [[700, 'btn', '#nav .nav-r'], [2300, 'btn', '#nav .nav-r'], [3900, 'swipe', 120, 300], [5500, 'btn', '#nav .nav-l'], [7100, 'btn', '#nav .nav-l'], [8900, 'end']],
      3: [[200, 'hint'], [3600, 'swipe', 300, 120], [5300, 'btn', '#nav .nav-dot:last-child'], [6900, 'swipe', 300, 120], [8600, 'end']]
    };
    const WANT = { 1: [0, 1, 2, 1, 0, L], 2: [0, 1, 2, 1, 0, L], 3: [0, 1, L, 0] };
    for (const v of vars) {
      const page = await load({ width: W, height: H }, langs[0], '&nav=' + v + '&navhint=1');
      await prep(page);
      const fdir = path.join(out, 'nav' + v); fs.mkdirSync(fdir, { recursive: true });
      for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));
      const st = { frames: [], hintSeen: false, edgeMax: 0, edgeLate: null };
      const sc = SC[v].slice(), endT = sc[sc.length - 1][0];
      let k = 0, si = 0, swipeAnim = null, lastFr = await page.evaluate(() => window.__e2.state().frame);
      st.frames.push(lastFr);
      for (let T = 0; T <= endT + 0.1; T += DT, k++) {
        const t = Math.round(T), fire = [];
        while (si < sc.length && t >= sc[si][0]) fire.push(sc[si++]);
        for (const q of fire) if (q[1] === 'swipe') swipeAnim = { t0: t, x0: q[2], x1: q[3] };
        const r = await page.evaluate((args) => { const [t, dt, fire, sw, RY] = args;
          if (t > 0) window.__e2.advance(dt); else window.__e2.redraw();
          const SW = document.getElementById('stage').offsetWidth;
          for (const q of fire) {
            if (q[1] === 'tap') { window.__fing(q[2], q[3], 1); window.__tap(q[2], q[3]); }
            if (q[1] === 'edgeR') { window.__fing(SW - 22, RY, 1); window.__tap(SW - 22, RY); }
            if (q[1] === 'edgeL') { window.__fing(22, RY, 1); window.__tap(22, RY); }
            if (q[1] === 'btn') { const xy = window.__btn(q[2]); window.__fing(xy[0], xy[1], 1); }
            if (q[1] === 'hint') window.__e2.nav('hint');
          }
          if (sw) { const k = Math.min(1, (t - sw.t0) / 260), x = sw.x0 + (sw.x1 - sw.x0) * (k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2); window.__fing(x, RY + 40, k < 1); if (k >= 1) window.__swipe(sw.x0, sw.x1, RY + 40); }
          else if (!fire.length) window.__fing(0, 0, 0);
          void document.body.offsetWidth; window.__tick(t); window.__e2.redraw();
          const eg = [...document.querySelectorAll('.edge .eg')].map((e) => { const cs = getComputedStyle(e), m = cs.display === 'none' || getComputedStyle(e.parentNode).display === 'none' ? [] : (cs.backgroundImage.match(/rgba?\([^)]*\)/g) || []);
            return Math.max(0, ...m.map((c) => { const p = c.match(/[\d.]+/g); return p.length > 3 ? +p[3] : 1; })) * +cs.opacity; });
          return { frame: window.__e2.state().frame, fading: window.__e2.state().fading, nav: window.__e2.nav(), edge: Math.max(0, ...eg) };
        }, [t, DT, fire, swipeAnim, ry]);
        if (swipeAnim && t - swipeAnim.t0 >= 260) swipeAnim = null;
        if (!r.fading && r.frame !== lastFr) { lastFr = r.frame; st.frames.push(r.frame); }
        if (r.nav.hint) { st.hintSeen = true; st.hintText = r.nav.hintText; }
        st.edgeMax = Math.max(st.edgeMax, r.edge);
        if (v === '1' && t >= 400 + 1000 + 900 + 50 && t < 2600 && st.edgeLate === null) st.edgeLate = r.edge;   // 1 с видно + 0,9 с гаснет
        st.last = r.nav;
        await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
        if (v === '3' && Math.abs(t - 1600) < DT / 2 + 0.1) await page.screenshot({ path: path.join(out, 'nav3-' + langs[0] + '-hint.png') });
        if (Math.abs(t - (v === '3' ? 4900 : 3200)) < DT / 2 + 0.1) await page.screenshot({ path: path.join(out, 'nav' + v + '-' + langs[0] + '.png') });
      }
      st.frameN = k;
      res.m['nav' + v] = st;
      if (JSON.stringify(st.frames) !== JSON.stringify(WANT[v])) bad('nav' + v + ': кадры шли ' + st.frames.join('→') + ' (нужно ' + WANT[v].join('→') + ', по кругу)');
      if (v === '1') { if (st.edgeMax > 0.0605) bad('nav1: свет края ' + st.edgeMax.toFixed(3) + ' > 6 %'); if (st.edgeLate > 0.005) bad('nav1: свет края не погас после касания (' + st.edgeLate + ')'); if (!/^\d+ \/ \d+$/.test(st.last.count)) bad('nav1: нет счётчика «2 / 5» (' + st.last.count + ')'); }
      if (v !== '1' && st.edgeMax > 0.001) bad('nav' + v + ': у краёв виден свет (' + st.edgeMax.toFixed(3) + ')');
      if (v === '2' && st.last.arrows !== 2) bad('nav2: стрелок ' + st.last.arrows);
      if (v === '3') { if (st.last.dots !== N) bad('nav3: отрезков ' + st.last.dots + ' из ' + N); if (!st.hintSeen) bad('nav3: подсказки смахом не было'); }
      const sz = await page.evaluate(() => [...document.querySelectorAll('#nav button')].map((b) => { const r = b.getBoundingClientRect(); return Math.min(r.width, r.height); }));
      if (sz.some((x) => x < 44)) bad('nav' + v + ': кнопка меньше 44 px (' + sz.map((x) => x.toFixed(0)).join(',') + ')');
      const sw = await page.evaluate(() => [document.scrollingElement.scrollWidth, innerWidth]); if (sw[0] > sw[1]) bad('nav' + v + ': страница шире экрана');
      if (page.__errs.length) bad('nav' + v + ': ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
      await page.close();
      for (const lang of langs.slice(1)) {     // снимки других языков: тот же вариант после смены кадра (и подсказка варианта 3)
        const p2 = await load({ width: W, height: H }, lang, '&nav=' + v + '&navhint=1');
        await prep(p2);
        if (v === '3') {
          await p2.evaluate(() => { window.__e2.nav('hint'); window.__e2.advance(200); window.__tick(0); });
          await p2.evaluate(() => { window.__e2.advance(1100); window.__tick(1100); window.__e2.redraw(); });
          const h = await p2.evaluate(() => window.__e2.nav()); res.m['nav3-' + lang] = h;
          const HT = { hy: 'Սահեցրեք՝ թերթելու համար', ru: 'Смахните, чтобы листать', en: 'Swipe to browse' }[lang];
          if (h.hintText !== HT) bad('nav3 ' + lang + ': подсказка «' + h.hintText + '» (нужно «' + HT + '»)');
          await p2.screenshot({ path: path.join(out, 'nav3-' + lang + '-hint.png') });
        }
        await p2.evaluate(() => window.__e2.go(1));
        for (let i = 0; i < 30; i++) { await p2.evaluate(() => window.__e2.advance(100)); if (await p2.evaluate(() => !window.__e2.state().fading && window.__e2.state().frame === 1)) break; }
        await p2.evaluate(() => { window.__e2.advance(3200); window.__tick(6000); window.__e2.redraw(); });
        await p2.screenshot({ path: path.join(out, 'nav' + v + '-' + lang + '.png') });
        if (p2.__errs.length) bad('nav' + v + ' ' + lang + ': ошибки JS: ' + p2.__errs.slice(0, 3).join('; '));
        await p2.close();
      }
    }
    res.fps = FPS;
  } else if (MODE === 'navx') {
    // e2.0.94 стрелки 2a…2d (Нарек 10.12 11:31 «слишком простые», 11:33 «не мешать, гаснуть красиво»), только за ?nav=2a|2b|2c|2d:
    // ролик 390×844 на вариант: стрелки погашены → касание сцены (появление «Лучом») → касание правой стрелки (нажатие, волна, переход) → 2,4 с без касаний → затухание
    // → OUT/nav2x/f0000.png… (mp4 и удаление кадров — stanok.py menus --navx 1); снимки OUT/navx-<v>-day.png (видны, после перехода), -fade.png (≈ 3,6 с после касания),
    // -night.png (ночь, видны). Проверки: 2 стрелки ≥ 44 px, кадр 0 → 1 нажатием, видны ≥ 95 % после касания, погасли (2d — еле видна 10–30 %), без света краёв,
    // в меню/фото/показе/открытке/«во весь экран» стрелок нет и после них не всплывают сами; 2b — превью соседей, 2c — имена соседей (ru и hy).
    const DT = 1000 / FPS, W = 390, H = 844, vars = (opt.navs || '2a,2b,2c,2d').split(','), T_TAP = 1000, T_SHOT = 2000, T_END = 4600;
    const prep = async (page) => page.evaluate(() => {
      const st = document.createElement('style');
      st.textContent = '.tapdot{position:fixed;z-index:99;width:46px;height:46px;margin:-23px;border-radius:50%;pointer-events:none;background:radial-gradient(circle,rgba(255,255,255,.8) 0,rgba(255,255,255,.5) 45%,rgba(255,255,255,0) 70%)}';
      document.head.appendChild(st);
      window.__an = new Map();
      window.__tick = (T) => { for (const a of document.getAnimations()) { if (!window.__an.has(a)) { window.__an.set(a, T); a.pause(); } try { a.currentTime = Math.max(0, T - window.__an.get(a)); } catch (e) { /* снята */ } } };
      const dot = document.createElement('div'); dot.className = 'tapdot'; dot.style.opacity = '0'; document.body.appendChild(dot);
      window.__fing = (x, y, on) => { dot.style.left = x + 'px'; dot.style.top = y + 'px'; dot.style.opacity = on ? '1' : '0'; };
      const sg = document.getElementById('stage'), pe = (el, t, x, y, id) => el.dispatchEvent(new PointerEvent(t, { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: id, clientX: x, clientY: y }));
      window.__tap = (x, y) => { pe(sg, 'pointerdown', x, y, 5); pe(sg, 'pointerup', x, y, 5); };
      window.__btn = (sel) => { const b = document.querySelector(sel), r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; pe(b, 'pointerdown', x, y, 6); pe(b, 'pointerup', x, y, 6); b.click(); return [x, y]; };
    });
    const edgeLight = () => Math.max(0, ...[...document.querySelectorAll('.edge .eg')].map((e) => { const cs = getComputedStyle(e), m = cs.display === 'none' || getComputedStyle(e.parentNode).display === 'none' ? [] : (cs.backgroundImage.match(/rgba?\([^)]*\)/g) || []);
      return Math.max(0, ...m.map((c) => { const p = c.match(/[\d.]+/g); return p.length > 3 ? +p[3] : 1; })) * +cs.opacity; }));
    const run = async (page, t0, t1, tStart, fdir, k0, onT) => {   // виртуальное время t0 → t1 шагами DT; кадры ролика — если fdir
      let k = k0;
      for (let T = t0; T <= t1 + 0.1; T += DT, k++) {
        const t = Math.round(T);
        await page.evaluate((args) => { const [t, dt] = args; window.__e2.advance(dt); void document.body.offsetWidth; window.__tick(t); window.__e2.redraw(); }, [t, DT]);
        if (onT) await onT(t);
        if (fdir) await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
      }
      return k;
    };
    for (const v of vars) {
      const L = v.charAt(1), st = { vis: null, fade: null, frames: [], edgeMax: 0 };
      const page = await load({ width: W, height: H }, 'ru', '&nav=' + v);
      await prep(page);
      const fdir = path.join(out, 'nav' + v); fs.mkdirSync(fdir, { recursive: true });
      for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));
      await page.evaluate(() => { window.__e2.nav('sleep'); window.__tick(0); window.__e2.redraw(); });
      await sleep(900);   // 2b: превью соседей разбираются в настоящем времени
      st.frames.push(await page.evaluate(() => window.__e2.state().frame));
      let k = 0, lastFr = st.frames[0], shot = false;
      const fired = {};
      const onT = async (t) => {
        const act = !fired.tap && t >= 150 ? 'tap' : !fired.btn && t >= T_TAP ? 'btn' : ''; if (act) fired[act] = true;
        const r = await page.evaluate((act) => {
          if (act === 'tap') { window.__fing(195, 640, 1); window.__tap(195, 640); }
          else if (act === 'btn') { const xy = window.__btn('#nav .nav-r'); window.__fing(xy[0], xy[1], 1); }
          else window.__fing(0, 0, 0);
          return { frame: window.__e2.state().frame, fading: window.__e2.state().fading, nav: window.__e2.nav() };
        }, act);
        r.edge = await page.evaluate(edgeLight); st.edgeMax = Math.max(st.edgeMax, r.edge);
        if (!r.fading && r.frame !== lastFr) { lastFr = r.frame; st.frames.push(r.frame); }
        if (!shot && t >= T_SHOT) { shot = true; st.vis = r.nav.vis; st.shot = r.nav; await page.screenshot({ path: path.join(out, 'navx-' + v + '-day.png') }); }
        st.last = r.nav;
      };
      k = await run(page, 0, T_END, 0, fdir, 0, onT);
      st.fade = st.last.vis; st.frameN = k;
      await page.screenshot({ path: path.join(out, 'navx-' + v + '-fade.png') });
      if (JSON.stringify(st.frames) !== '[0,1]') bad('nav' + v + ': кадры шли ' + st.frames.join('→') + ' (нужно 0→1 нажатием стрелки)');
      if (st.shot && st.shot.arrows !== 2) bad('nav' + v + ': стрелок ' + st.shot.arrows);
      if (!(st.vis >= 0.95)) bad('nav' + v + ': после касания стрелки не видны (' + st.vis + ')');
      if (L === 'd' ? !(st.fade >= 0.1 && st.fade <= 0.3) : !(st.fade <= 0.02)) bad('nav' + v + ': через 3,6 с без касаний видимость ' + st.fade + (L === 'd' ? ' (нужно 10–30 %)' : ' (нужно погаснуть)'));
      if (st.edgeMax > 0.001) bad('nav' + v + ': у краёв виден свет (' + st.edgeMax.toFixed(3) + ')');
      if (L === 'b' && st.shot && JSON.stringify(st.shot.pics) !== JSON.stringify([0, 2])) bad('nav2b: превью соседей ' + JSON.stringify(st.shot.pics) + ' (нужно [0,2])');
      if (L === 'c' && st.shot && !(st.shot.names.length === 2 && st.shot.names.every((n) => n && !/^\d+$/.test(n)))) bad('nav2c: имена соседей ' + JSON.stringify(st.shot.names));
      const sz = await page.evaluate(() => [...document.querySelectorAll('#nav button')].map((b) => { const r = b.getBoundingClientRect(); return Math.min(r.width, r.height); }));
      if (sz.some((x) => x < 44)) bad('nav' + v + ': кнопка меньше 44 px (' + sz.map((x) => x.toFixed(0)).join(',') + ')');
      for (const cls of ['panel-open', 'orig-on', 'show-on', 'card-open', 'immersive']) {     // стрелок нет совсем — и после закрытия не всплывают сами
        // show-on движок ставит и снимает сам каждый тик (core/ui.js) — шоу запускаем настоящее (кадр с шоу, __e2.show), остальное — классом
        const h = await page.evaluate(async (c) => {
          const E = window.__e2, n = 8;
          if (c === 'show-on') { let ok = false;   // кадр с шоу может ещё грузиться и идёт перетекание — ждём по настоящим часам до 8 с на кадр
            const S = E2.fxGet('show'), fs = S && S.B && S.B.frames ? S.B.frames.map((f, i) => i).filter((i) => S.has(i)) : [];
            if (!fs.length) return ['nobshow'];   // в здании нет шоу (Никольский) — нечего проверять; проверка — на здании с шоу (Погос)
            for (const i of fs) { if (ok) break; E.go(i); for (let w = 0; w < 80 && !ok; w++) { E.advance(100); ok = !!E.show(i, 1); if (!ok) await new Promise((r) => setTimeout(r, 100)); } }
            if (!ok) return ['noshow'];
            E.nav('wake'); E.show(E.state().frame, 1); E.advance(300); E.redraw(); const a = E.nav(), on = document.body.classList.contains('show-on');
            E.show(-1); E.advance(300); E.redraw(); const b = E.nav(); return [a.hidden && on, b.awake]; }
          E.nav('wake'); document.body.classList.add(c); E.advance(300); E.redraw();
          const a = E.nav(); document.body.classList.remove(c); E.advance(300); E.redraw(); const b = E.nav(); return [a.hidden, b.awake]; }, cls);
        if (h[0] === 'nobshow') { res.m['nav' + v + '-show'] = 'в здании нет шоу — show-on не проверялся'; continue; }
        if (h[0] === 'noshow') { bad('nav' + v + ': шоу не запустилось ни на одном кадре — проверка show-on невозможна'); continue; }
        if (!h[0]) bad('nav' + v + ': стрелки видны при ' + cls); if (h[1]) bad('nav' + v + ': после ' + cls + ' стрелки всплыли без касания');
      }
      const sw = await page.evaluate(() => [document.scrollingElement.scrollWidth, innerWidth]); if (sw[0] > sw[1]) bad('nav' + v + ': страница шире экрана');
      if (page.__errs.length) bad('nav' + v + ': ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
      await page.close();
      // ночь: тот же кадр 1, стрелки видны
      const p2 = await load({ width: W, height: H }, 'ru', '&nav=' + v);
      await prep(p2);
      await p2.evaluate(() => { window.__e2.go(1); window.__e2.advance(1500); document.querySelector('[data-tod=night]').click(); window.__e2.advance(2600); window.__e2.redraw(); window.__e2.nav('sleep'); window.__tick(0); });
      await sleep(900);
      await p2.evaluate(() => window.__tap(195, 640));
      await run(p2, 0, 1000, 0, null, 0, null);
      await p2.screenshot({ path: path.join(out, 'navx-' + v + '-night.png') });
      if (p2.__errs.length) bad('nav' + v + ' ночь: ошибки JS: ' + p2.__errs.slice(0, 3).join('; '));
      await p2.close();
      if (L === 'c') {     // имена соседей на армянском
        const p3 = await load({ width: W, height: H }, 'hy', '&nav=' + v);
        const nm = await p3.evaluate(() => { window.__e2.advance(300); return window.__e2.nav().names; });
        res.m['nav2c-hy'] = nm;
        if (!(nm.length === 2 && nm.every((n) => /[Ա-և]/.test(n)))) bad('nav2c hy: имена соседей не по-армянски ' + JSON.stringify(nm));
        await p3.close();
      }
      res.m['nav' + v] = st;
    }
    res.fps = FPS;
  } else if (MODE === 'photo') {
    // e2.0.90 «Фото» (Нарек 09.12 20:25): ролик 390×844 — меню → касание значка «Фото» (подпись) → линия выезжает, фото слева, рисунок справа →
    // ручку пальцем влево, вправо, к середине → смах вниз (выход) → OUT/photo/f0000.png… (mp4 собирает stanok.py menus --photo 1);
    // снимки OUT/photo-<lang>-tip.png (подпись при касании) и OUT/photo-<lang>-slider.png (режим) для каждого языка из --langs (ru,hy)
    const DT = 1000 / FPS, fdir = path.join(out, 'photo'); fs.mkdirSync(fdir, { recursive: true });
    for (const f of fs.readdirSync(fdir)) if (/^f\d+\.png$/.test(f)) fs.renameSync(path.join(fdir, f), path.join(fdir, 'old-' + f));
    const langs = (opt.langs || 'ru,hy').split(','), W = 390, H = 844;
    const prep = async (page) => page.evaluate(() => {
      const st = document.createElement('style');
      st.textContent = '.tapdot{position:fixed;z-index:99;width:46px;height:46px;margin:-23px;border-radius:50%;pointer-events:none;background:radial-gradient(circle,rgba(255,255,255,.8) 0,rgba(255,255,255,.5) 45%,rgba(255,255,255,0) 70%)}';
      document.head.appendChild(st);
      window.__an = new Map();
      window.__tick = (T) => { for (const a of document.getAnimations()) { if (!window.__an.has(a)) { window.__an.set(a, T); a.pause(); } try { a.currentTime = Math.max(0, T - window.__an.get(a)); } catch (e) { /* снята */ } } };
      const dot = document.createElement('div'); dot.className = 'tapdot'; dot.style.opacity = '0'; document.body.appendChild(dot); window.__dot = dot;
      window.__fing = (x, y, on) => { dot.style.left = x + 'px'; dot.style.top = y + 'px'; dot.style.opacity = on ? '1' : '0'; };
      window.__ptr = (type, x, y) => { const el = document.elementFromPoint(x, y) || document.getElementById('stage');
        el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerType: 'touch', isPrimary: true, pointerId: 7, clientX: x, clientY: y })); };
      window.__tapEl = (sel) => { const b = document.querySelector(sel), r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
        b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: 8, clientX: x, clientY: y }));
        b.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerType: 'touch', isPrimary: true, pointerId: 8, clientX: x, clientY: y }));
        b.click(); return [x, y]; };
    });
    // сценарий: [мс, действие]
    const KY = 0.56 * H, path_ = [];
    const seg = (t0, t1, x0, y0, x1, y1) => { for (let t = t0; t <= t1; t += 1000 / 60) { const k = (t - t0) / (t1 - t0), e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; path_.push([t, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e]); } };
    for (const lang of langs) {
      const page = await load({ width: W, height: H }, lang);
      await prep(page);
      const video = lang === langs[0];
      const T_MENU = 400, T_ICON = 1500, T_DRAG = 4200, T_DOWN = 9400, T_END_P = 10800;
      path_.length = 0;
      seg(T_DRAG, T_DRAG + 1000, 0.6 * W, KY, 0.12 * W, KY); seg(T_DRAG + 1000, T_DRAG + 2600, 0.12 * W, KY, 0.88 * W, KY);
      seg(T_DRAG + 2600, T_DRAG + 3600, 0.88 * W, KY, 0.32 * W, KY); seg(T_DRAG + 3600, T_DRAG + 4400, 0.32 * W, KY, 0.5 * W, KY);
      const DOWN0 = [0.3 * W, 0.36 * H], DOWN1 = [0.31 * W, 0.36 * H + 190];
      let k = 0, pi = 0, done = {}, st = {};
      for (let T = 0; T <= T_END_P + 0.1; T += DT, k++) {
        const t = Math.round(T), acts = [];
        if (t >= T_MENU && !done.menu) { done.menu = 1; acts.push(['tap', '#menuBtn']); }
        if (t >= T_ICON && !done.icon) { done.icon = 1; acts.push(['tap', '[data-orig]']); }
        if (t >= T_DRAG && !done.dd) { done.dd = 1; acts.push(['down', path_[0][1], path_[0][2]]); }
        while (pi < path_.length && path_[pi][0] <= t) { acts.push(['move', path_[pi][1], path_[pi][2]]); pi++; }
        if (pi >= path_.length && done.dd && !done.du) { done.du = 1; const q = path_[path_.length - 1]; acts.push(['up', q[1], q[2]]); }
        if (t >= T_DOWN && !done.sd) { done.sd = 1; acts.push(['down', DOWN0[0], DOWN0[1]]); }
        if (t >= T_DOWN && t <= T_DOWN + 260) { const e = (t - T_DOWN) / 260; acts.push(['move', DOWN0[0] + (DOWN1[0] - DOWN0[0]) * e, DOWN0[1] + (DOWN1[1] - DOWN0[1]) * e]); }
        if (t > T_DOWN + 260 && !done.su) { done.su = 1; acts.push(['up', DOWN1[0], DOWN1[1]]); }
        const r = await page.evaluate((args) => { const [t, dt, acts] = args;
          if (t > 0) window.__e2.advance(dt); else window.__e2.redraw();
          for (const a of acts) {
            if (a[0] === 'tap') { const xy = window.__tapEl(a[1]); window.__fing(xy[0], xy[1], true); window.__tapAt = t; }
            else { window.__ptr(a[0] === 'down' ? 'pointerdown' : a[0] === 'up' ? 'pointerup' : 'pointermove', a[1], a[2]); window.__fing(a[1], a[2], a[0] !== 'up'); }
          }
          if (window.__tapAt !== undefined && t - window.__tapAt > 220 && !window.__held) window.__fing(0, 0, false);
          window.__held = acts.some((a) => a[0] === 'down' || a[0] === 'move') ? true : (acts.some((a) => a[0] === 'up') ? false : window.__held);
          void document.body.offsetWidth; window.__tick(t); window.__e2.redraw();
          const o = window.__e2.orig(), tip = document.getElementById('mfTip');
          return { on: o.on, cut: o.cut, ready: o.ready, frame: window.__e2.state().frame, held: E2.Stage.hold(), tip: tip.classList.contains('on') ? tip.textContent : '' };
        }, [t, DT, acts]);
        if (r.tip && !st.tip) st.tip = r.tip;
        if (r.on) { st.opened = true; st.minCut = Math.min(st.minCut ?? 1, r.cut); st.maxCut = Math.max(st.maxCut ?? 0, r.cut); if (!r.held) st.notHeld = true; }
        if (r.frame !== 0) st.frameChanged = true;
        st.last = r;
        if (video) await page.screenshot({ path: path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png') });
        if (Math.abs(t - (T_ICON + 250)) < DT / 2 + 0.1) await page.screenshot({ path: path.join(out, 'photo-' + lang + '-tip.png') });
        if (Math.abs(t - (T_DRAG + 4800)) < DT / 2 + 0.1) await page.screenshot({ path: path.join(out, 'photo-' + lang + '-slider.png') });
      }
      res['photo-' + lang] = st;
      const OW = { ru: 'Посмотреть оригинал', hy: 'Տեսնել բնօրինակը', en: 'See the original' }[lang];   // e2.0.91
      if (st.tip !== OW) bad(lang + ': подпись при касании значка «Фото» — «' + (st.tip || '') + '» (нужно «' + OW + '»)');
      if (!st.opened) bad(lang + ': режим «Фото» не открылся');
      else {
        if (st.minCut > 0.2 || st.maxCut < 0.8) bad(lang + ': ручка не прошла туда-сюда (cut ' + st.minCut + '…' + st.maxCut + ')');
        if (st.notHeld) bad(lang + ': сцена не на паузе в режиме «Фото»');
      }
      if (st.frameChanged) bad(lang + ': в режиме «Фото» сменился кадр');
      if (st.last.on || st.last.held) bad(lang + ': смах вниз не вывел из режима «Фото» (' + JSON.stringify(st.last) + ')');
      if (page.__errs.length) bad(lang + ': ошибки JS (ролик «Фото»): ' + page.__errs.slice(0, 3).join('; '));
      if (video) { res.frames = k; res.fps = FPS; }
      await page.close();
    }
  } else if (MODE === 'sheet') {
    // покадровый лист: открытие (0–600 мс от касания) и закрытие (0–480 мс), каждые 2 кадра при 60 к/с (33 мс)
    const fdir = path.join(out, 'open'), fr = (ms) => Math.round(ms * FPS / 1000);
    const pick = (t0, span, step) => { const a = []; for (let ms = 0; ms <= span; ms += step) a.push([ms, fr(t0 + ms)]); return a; };
    const rows = [['Открытие', pick(T_OPEN, 450, 25)], ['Закрытие', pick(T_CLOSE, 350, 25)]];
    const img = (k) => 'data:image/png;base64,' + fs.readFileSync(path.join(fdir, 'f' + String(k).padStart(4, '0') + '.png')).toString('base64');
    let h = '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#efe6d3;font:15px/1.3 Georgia,serif;color:#2b2620}.w{padding:16px}h1{margin:0 0 4px;font-size:22px}p{margin:0 0 12px}' +
      '.r{display:grid;grid-template-columns:repeat(10,150px);gap:8px;margin-bottom:18px}.c{font-size:12px;text-align:center}.c img{width:150px;height:auto;display:block;border-radius:10px;box-shadow:0 2px 6px rgba(0,0,0,.18);margin-bottom:3px}h2{margin:6px 0 8px;font-size:17px}</style><div class="w">' +
      '<h1>Меню «Стекло» — покадровый лист (60 к/с, шаг 25 мс)</h1><p>Панель рождается из правого края на высоте кнопки и выстреливает вверх-влево короткой упругой пружиной (перелёт ~4,6 % и остановка к ~280 мс); закрытие — тот же путь обратно, быстро и мягко. Время — от касания.</p>';
    for (const [title, list] of rows) { h += '<h2>' + title + '</h2><div class="r">'; for (const [ms, k] of list) h += '<div class="c"><img src="' + img(k) + '">' + ms + ' мс</div>'; h += '</div>'; }
    h += '</div>';
    const page = await browser.newPage();
    await page.setViewport({ width: 32 + 10 * 158, height: 800, deviceScaleFactor: 1 });
    await page.setContent(h, { waitUntil: 'load' });
    await page.screenshot({ path: path.join(out, 'open-sheet.jpg'), type: 'jpeg', quality: 84, fullPage: true });
    await page.close();
  } else if (MODE === 'cards') {
    // открытка «Луч» (e2.0.87, единственная — выбор Нарека 08.12 20:30; ?card= убран): лицо и оборот так, как сохранятся (__card.front → тот же make, что у «Сохранить»),
    // ru/hy, кадры --cframes (0,2,4); на последнем кадре — самая длинная подпись (LONG). Проверки по журналу строк (plog и plog.back): каждая строка внутри своего
    // поля и кадра 1080×1920 (≥ 24 px от края), строки не налезают; на лице — название целиком, девиз «Չկա, բայց կա», chka.am, место и год; на обороте — девиз,
    // chka.am, «Кому», год. → OUT/cards/<язык>-f<кадр>[-long]-{front,back}.jpg, OUT/postcard.jpg (лицо | оборот, строки — язык × кадр), OUT/menu-cards.json
    const LANGS = (opt.langs || 'ru,hy').split(','), FR = (opt.cframes || '0,2,4').split(',').map(Number);
    const LONG = { ru: ['Церковь Святого Погоса и Петроса в центре старого Еревана', 'V–VI вв. – 1930–1931 · снесена по генплану'], hy: ['Սուրբ Պողոս-Պետրոս եկեղեցի՝ հին Երևանի սրտում', 'V–VI դդ. – 1930–1931 թթ․ ավերվել է'], en: ['Saints Poghos and Petros church in the heart of old Yerevan', 'Fifth–sixth century – 1930–1931 · demolished'] };
    const TO = { ru: 'Кому', hy: 'Ում', en: 'To' };
    const cdir = path.join(out, 'cards'); fs.mkdirSync(cdir, { recursive: true });
    const W = 1080, H = 1920, M = 24, cells = {};
    // e2.0.88 (Нарек 09.12 03:11, открытка — для сторис): безопасная зона Instagram/TikTok Stories — сверху 14 %, снизу 20 %, по бокам 6 % заняты панелями.
    // Каждая строка лица и оборота и марка оборота — целиком внутри; на листе postcard.jpg зона обведена.
    const SAFE = [Math.round(W * 0.06), Math.round(H * 0.14), Math.round(W * 0.94), Math.round(H * 0.8)];
    const inSafe = (r) => r[0] >= SAFE[0] - 0.5 && r[1] >= SAFE[1] - 0.5 && r[2] <= SAFE[2] + 0.5 && r[3] <= SAFE[3] + 0.5;
    const lines = (tag, side, T) => {
      for (const q of T) {
        const b = q.box;
        if (q.x0 < b[0] - 0.5 || q.x1 > b[2] + 0.5 || q.y0 < b[1] - 0.5 || q.y1 > b[3] + 0.5) bad(tag + ' ' + side + ': строка вне своего поля: «' + q.t + '» ' + JSON.stringify([q.x0, q.y0, q.x1, q.y1]) + ' поле ' + JSON.stringify(b));
        if (q.x0 < M || q.x1 > W - M || q.y0 < M || q.y1 > H - M) bad(tag + ' ' + side + ': строка у края открытки: «' + q.t + '»');
        if (!inSafe([q.x0, q.y0, q.x1, q.y1])) bad(tag + ' ' + side + ': строка вне безопасной зоны сторис ' + JSON.stringify(SAFE) + ': «' + q.t + '» ' + JSON.stringify([q.x0, q.y0, q.x1, q.y1]));
      }
      for (let a = 0; a < T.length; a++) for (let b = a + 1; b < T.length; b++) { const p = T[a], q = T[b];
        if (Math.min(p.x1, q.x1) - Math.max(p.x0, q.x0) > 2 && Math.min(p.y1, q.y1) - Math.max(p.y0, q.y0) > 2) bad(tag + ' ' + side + ': строки налезают: «' + p.t + '» и «' + q.t + '»'); }
      return T.map((q) => q.t).join(' | ');
    };
    for (const L of LANGS) {
      const page = await load({ width: 390, height: 844 }, L);
      await page.evaluate(() => window.__card.bldLoad());
      for (let n = 0; n < 200; n++) { const ok = await page.evaluate(() => window.__card.fontsReady()); if (ok) break; await page.evaluate(() => window.__e2.advance(100)); await sleep(150); }
      for (const [k, f] of FR.entries()) {
        await page.evaluate((f) => { window.__e2.go(f); window.__e2.advance(2600); window.__e2.redraw(); }, f); await settle(page, 6000);
        await page.evaluate(() => window.__card.bldLoad());
        const long = k === FR.length - 1;
        const r = await page.evaluate((arg) => { const [long, LONG] = arg, l = window.E2.lang(), mk = (v) => { const o = {}; o[l] = v; return o; };
          return long ? window.__card.front(0.9, mk(LONG[l][0]), mk(LONG[l][1])) : window.__card.front(0.9); }, [long, LONG]);
        const tag = L + '-f' + f + (long ? '-long' : '');
        if (!r) { bad(tag + ': открытка не собралась'); continue; }
        fs.writeFileSync(path.join(cdir, tag + '-front.jpg'), Buffer.from(r.url.split(',')[1], 'base64'));
        fs.writeFileSync(path.join(cdir, tag + '-back.jpg'), Buffer.from(r.back.split(',')[1], 'base64'));
        const all = lines(tag, 'лицо', r.log.texts), allB = lines(tag, 'оборот', r.log.back.texts);
        const P0 = await page.evaluate(() => window.E2_BUILDING.postcard), nm = long ? LONG[L][0] : (P0.name[L] || P0.name.en);
        if (!nm.split(/\s+/).every((w) => all.includes(w))) bad(tag + ' лицо: название не целиком: ' + nm);
        for (const need of ['Չկա, բայց կա', 'chka.am', String(new Date().getFullYear()), L === 'hy' ? 'Երևան' : 'Ереван']) if (!all.includes(need)) bad(tag + ' лицо: нет «' + need + '»');
        for (const need of ['Չկա, բայց կա', 'chka.am', String(new Date().getFullYear()), TO[L]]) if (!allB.includes(need)) bad(tag + ' оборот: нет «' + need + '»');
        if (!r.log.back.stamp) bad(tag + ' оборот: нет марки');
        else if (!inSafe(r.log.back.stamp)) bad(tag + ' оборот: марка вне безопасной зоны сторис ' + JSON.stringify(r.log.back.stamp));
        cells[tag] = { L, f, long, n: r.log.texts.length, nb: r.log.back.texts.length, stamp: r.log.back.stamp };
      }
      if (page.__errs.length) bad(L + ': ошибки JS: ' + page.__errs.slice(0, 3).join('; '));
      await page.close();
    }
    res.m.cards = cells;
    // postcard.jpg: лицо | оборот; строки — язык × кадр (последняя строка языка — самая длинная подпись)
    const img = (t) => fs.existsSync(path.join(cdir, t + '.jpg')) ? 'data:image/jpeg;base64,' + fs.readFileSync(path.join(cdir, t + '.jpg')).toString('base64') : '';
    let h = '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#efe6d3;font:15px/1.3 Georgia,serif;color:#2b2620}.g{display:grid;grid-template-columns:120px repeat(4,300px);gap:14px;padding:18px;align-items:start}' +
      '.t{grid-column:1/-1;font-size:22px;font-weight:700}.h{font-weight:700;text-align:center;font-size:17px}.r{font-weight:700;align-self:center}img{width:300px;display:block;border-radius:10px;box-shadow:0 3px 10px rgba(0,0,0,.2)}' +
      '.c{position:relative}.z{position:absolute;left:6%;right:6%;top:14%;bottom:20%;outline:2px dashed rgba(255,70,50,.95);pointer-events:none}</style>' +
      '<div class="g"><div class="t">Открытка «Луч» (' + (opt.label || 'e2') + ') — лицо и оборот, как сохранятся, 1080×1920; «длинная» — самая длинная подпись; красный пунктир — безопасная зона сторис (сверху 14 %, снизу 20 %, по бокам 6 %)</div><div></div>' +
      '<div class="h">лицо</div><div class="h">оборот</div><div class="h">лицо</div><div class="h">оборот</div>';
    const rows = []; for (const L of LANGS) for (const [k, f] of FR.entries()) rows.push(L + '-f' + f + (k === FR.length - 1 ? '-long' : ''));
    for (let i = 0; i < rows.length; i += 2) {
      h += '<div class="r">' + rows.slice(i, i + 2).join('<br>') + '</div>';
      for (const t of rows.slice(i, i + 2)) for (const sd of ['front', 'back']) { const s = img(t + '-' + sd); h += s ? '<div class="c"><img src="' + s + '"><div class="z"></div></div>' : '<div></div>'; }
    }
    h += '</div>';
    const page = await browser.newPage();
    await page.setViewport({ width: 120 + 4 * 314 + 50, height: 800, deviceScaleFactor: 1 });
    await page.setContent(h, { waitUntil: 'load' });
    await page.screenshot({ path: path.join(out, 'postcard.jpg'), type: 'jpeg', quality: 86, fullPage: true });
    await page.close();
  } else if (MODE === 'cardicon') {
    // e2.0.87 (Нарек 08.12 20:30: «значок открытки появляется через пару секунд после остальных»): настоящие часы, «быстрый 4G», без кэша; в самой странице
    // каждые 4 мс — когда в меню впервые стоят значки (время суток, язык, миниатюры кадров) и когда — значок открытки (#pnCard #cardBtn, не hidden, есть рамка).
    // Проверка: значок открытки ≤ 100 мс после остальных. → OUT/menu-cardicon.json
    for (const L of (opt.langs || 'ru,hy').split(',')) {
      const page = await browser.newPage();
      const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200)));
      await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
      await page.evaluateOnNewDocument(() => {
        window.__ic = {};
        const vis = (e) => !!e && !e.hidden && !e.closest('[hidden]') && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
        const id = setInterval(() => {
          if (!document.body) return;
          const others = ['[data-tod]', '[data-lang]:not([hidden])', '#thumbs button'].map((q) => document.querySelector('#panel ' + q));
          if (window.__ic.others == null && others.every(vis)) window.__ic.others = performance.now();
          if (window.__ic.card == null && vis(document.querySelector('#pnCard #cardBtn'))) window.__ic.card = performance.now();
          if (window.__ic.all == null && document.documentElement.getAttribute('data-e2') === 'all') window.__ic.all = performance.now();
          if (window.__ic.others != null && window.__ic.card != null && window.__ic.all != null) clearInterval(id);
        }, 4);
      });
      const cdp = await page.createCDPSession();
      await cdp.send('Network.enable'); await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 40, downloadThroughput: 12e6 / 8, uploadThroughput: 4e6 / 8 });
      await page.goto(`${origin}/${page_}/?perf=0&lang=${L}`, { waitUntil: 'domcontentloaded', timeout: 90000 });
      let m = null;
      for (let i = 0; i < 300; i++) { m = await page.evaluate(() => Object.assign({}, window.__ic)).catch(() => null); if (m && m.others != null && m.card != null && m.all != null) break; await sleep(100); }
      for (const k of Object.keys(m || {})) m[k] = Math.round(m[k]);
      m.delta = m.card != null && m.others != null ? m.card - m.others : null;
      res.m[L] = m;
      if (m.others == null) bad(L + ': значки меню так и не появились');
      else if (m.card == null) bad(L + ': значок открытки так и не появился (все кадры пришли на ' + m.all + ' мс)');
      else if (m.delta > 100) bad(L + ': значок открытки появился на ' + m.delta + ' мс позже остальных (нужно ≤ 100 мс)');
      if (errs.length) bad(L + ': ошибки JS: ' + errs.slice(0, 3).join('; '));
      await page.close();
    }
  } else if (MODE === 'board') {
    const COLS = [['open', 'Меню открыто'], ['size', 'Размер текста'], ['about', 'О здании'], ['card', 'Окно открытки'], ['orig', 'Оригинал'], ['plate', 'Плашка кадра'], ['fs', 'Во весь экран']];
    const ROWS = [['390-ru', 'iPhone 390×844 · ru'], ['390-hy', 'iPhone 390×844 · hy'], ['375-ru', 'iPhone 375×667 · ru'], ['375-hy', 'iPhone 375×667 · hy']];
    const img = (f) => fs.existsSync(path.join(out, f)) ? 'data:image/png;base64,' + fs.readFileSync(path.join(out, f)).toString('base64') : '';
    let h = '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#efe6d3;font:15px/1.3 Georgia,serif;color:#2b2620}.g{display:grid;grid-template-columns:150px repeat(7,260px);gap:12px;padding:18px;align-items:start}' +
      '.t{grid-column:1/-1;font-size:22px;font-weight:700}.h{font-weight:700;text-align:center}.r{font-weight:700;align-self:center}img{width:260px;display:block;border-radius:16px;box-shadow:0 3px 10px rgba(0,0,0,.18)}</style>' +
      '<div class="g"><div class="t">Меню «Стекло» v4 — e2.0.75: «О здании» со словом, размер текста «Классический / Большой», окно открытки и все окна меню — «Стекло»</div><div></div>';
    for (const [, t] of COLS) h += '<div class="h">' + t + '</div>';
    for (const [k, t] of ROWS) { h += '<div class="r">' + t + '</div>'; for (const [c] of COLS) { const s = img(k + '-' + c + '.png'); h += s ? '<img src="' + s + '">' : '<div></div>'; } }
    h += '</div>';
    const page = await browser.newPage();
    await page.setViewport({ width: 150 + 7 * 272 + 36 + 12, height: 800, deviceScaleFactor: 1.25 });
    await page.setContent(h, { waitUntil: 'load' });
    await page.screenshot({ path: path.join(out, 'board.jpg'), type: 'jpeg', quality: 84, fullPage: true });
    await page.close();
  }
} catch (e) {
  bad('сбой: ' + String(e && e.stack || e).slice(0, 400));
}
fs.writeFileSync(path.join(out, 'menu-' + MODE + '.json'), JSON.stringify(res, null, 1));
console.log('MENU ' + MODE + (MODE === 'video' ? ': кадров ' + res.frames : '') + (res.problems.length ? '; ПРОБЛЕМЫ:\n  - ' + res.problems.join('\n  - ') : '; проблем нет'));
await browser.close(); srv.close();
process.exit(res.problems.length ? 1 : 0);
