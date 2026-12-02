#!/usr/bin/env node
// stanok_g19 — гейт G19 «третья волна по iPhone» страницы e2 (docs/STANOK.md §6), отзыв Нарека 21.11 на e2.0.25. Части (--parts):
//   fit   — ПК 1440×900: кадр вписан по высоте (высота кадра на экране ≤ FIT_H × высоты окна, весь по ширине в окне), снимок OUT/g19_fit_1440x900.png;
//           телефон 390×844 — как было: сцена во весь экран, кадр «cover» (без пустых полос). Было: на ПК «cover» по ширине — кадр втрое выше окна.
//   tier  — ступень качества (core/perf.js, та же логика через E2.Perf.sim на синтетических временах кадров): медленная загрузка и 4 подвисания
//           по 1,2 с при 60 к/с → full без смен; честные 30 к/с → ступень падает; снова 60 к/с → вернулась в full.
//           Было: fps окна средним — два «медленных» окна, и навсегда min (холст 1:1 — мыло на iPhone, без теней облаков — ярче): «полдень ужасный везде».
//   tone  — герой ночью в своём цвете: первый герой здания, у которого ночью идёт дневной ролик (старик A; --actor ID|all — другой или все); два мига; на точках, где днём
//           ролик = рисунку, ночь с героем против самого ночного рисунка (?off=actors) — среднее отклонение ≤ TONE_MAX. Было: ролик × размытое
//           отношение «ночь/день» — дрожь штриха Veo серила кожу и одежду, вокруг пропадал ночной рисунок («как мёртвые»). Было: ролик × размытое отношение «ночь/день» —
//           кожа и одежда серые, вокруг пары ночной рисунок пропадал («как мёртвые»).
//   show  — шоу «Ожить» ночью на кадре с шоу-роликом (B): (а) цена сборки куска (JS, мс на вызов) ночью / днём ≤ COST_MAX (было ×13 — у собаки падал FPS);
//           (б) «тень снесённого»: на миг, когда здание стёрто, пары точек по разные стороны старого силуэта, одинаковые днём (< 10), ночью отличаются
//           > GHOST_D не больше чем у GHOST_MAX пар.
//   fail  — честная плашка (e2.0.28): кадр не пришёл (картинки отдают 404) или не загрузился viewer.js → вместо пустого экрана плашка «страница не загрузилась»
//           (армянский + русский, «попробовать снова», «на главную», целиком в экране 390×844, без прокрутки вбок); «попробовать снова» при вернувшейся сети поднимает страницу и убирает плашку.
//           Красный случай: ?break=fail-silent (плашка не показывается — как до e2.0.28, пустой экран).
//   node tools/stanok_g19.mjs --site DIR --page PAGE --out DIR [--parts fit,tier,tone,show] [--query break=…] --chrome PATH
// Красные случаи (самопроверка stanok.py): ?break=fit-cover, ?break=perf-mean, ?break=actors-ratio, ?break=show-slow, ?break=show-ghost.
// Итог: OUT/g19.json (+ снимки). Код 0 — проблем нет, 1 — есть.
import { launchBrowser, engineOf } from './stanok_gwk.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const PARTS = (opt.parts || 'fit,fail,tier,tone,show').split(',');
// калибровка 21.11 (Мак, swiftshader): e2.0.25 — кадр на ПК 2687 px при окне 900; ступень lite после подвисаний; тон 4,19; шоу ×12,6, тень — см. g19.json
const FIT_H = 1.12, STALL_MS = 1200, TONE_MAX = +(opt.tonemax || 3.4), COST_MAX = +(opt.costmax || 5), GHOST_D = 6, BLUR_G = 3, GHOST_MAX = +(opt.ghostmax || 0.02);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
let block = null;      // часть fail: запросы, которые сервер «теряет» (404) — картинки кадра или viewer.js
const srv = http.createServer((q, r) => {     // Range (206): без него ролик не перематывается
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
  if (block && block.test(p)) { r.writeHead(404); r.end('blocked'); return; }
  if (!f.startsWith(site)) { r.writeHead(403); r.end(); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); r.end('not found'); return; }
  const st = fs.statSync(f), type = MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', rg = q.headers.range;
  if (rg) {
    const m = /bytes=(\d*)-(\d*)/.exec(rg), a = m[1] ? +m[1] : 0, b = m[2] ? Math.min(+m[2], st.size - 1) : st.size - 1;
    r.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${a}-${b}/${st.size}`, 'Accept-Ranges': 'bytes', 'Content-Length': b - a + 1, 'Cache-Control': 'no-store' });
    fs.createReadStream(f, { start: a, end: b }).pipe(r); return;
  }
  r.writeHead(200, { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Content-Length': st.size, 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((res) => srv.listen(0, '127.0.0.1', res));
const origin = 'http://127.0.0.1:' + srv.address().port;
const browser = await launchBrowser(opt, 'G19' + (engineOf(opt) === 'webkit' ? ' WebKit' : ''));
fs.mkdirSync(out, { recursive: true });
const result = { engine: engineOf(opt), page: page_, query: opt.query || '', limits: { FIT_H, STALL_MS, TONE_MAX, COST_MAX, GHOST_D, GHOST_MAX }, m: {}, problems: [] };
const bad = (t) => result.problems.push(t);
const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;

async function open(W, H, vt, extra) {
  const page = await browser.newPage({ width: W, height: H, isMobile: W < 800 });
  page.on('pageerror', (e) => bad('ошибка JS: ' + String(e.message).slice(0, 200)));
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: W < 800, hasTouch: W < 800 });
  const q = [vt ? 'vt=1' : '', 'ui=0', extra || '', opt.query || ''].filter(Boolean).join('&');
  await page.goto(`${origin}/${page_}/?${q}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась (' + W + '×' + H + ')');
    await sleep(250);
  }
  return page;
}
const advF = (page) => (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle(page) { const t0 = Date.now(); for (;;) { const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); }); if (!p || Date.now() - t0 > 30000) return; await sleep(200); } }
async function grab(page) {
  const r = await page.evaluate(`(() => { window.__e2.redraw(); const p = window.__e2.pixels(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; })()`);
  const buf = Buffer.from(r.data, 'base64'), flip = Buffer.alloc(buf.length), row = r.w * 4;
  for (let y = 0; y < r.h; y++) buf.copy(flip, y * row, (r.h - 1 - y) * row, (r.h - y) * row);
  return { w: r.w, h: r.h, d: flip };
}
const mx = (a, b, i) => Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
async function go(page, i) { const adv = advF(page); if ((await page.evaluate(() => window.__e2.state().frame)) === i) return; await page.evaluate((k) => window.__e2.go(k), i); for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; } }

try {
  if (PARTS.includes('fit')) {
    for (const [W, H] of [[1440, 900], [390, 844]]) {
      const page = await open(W, H, true);
      const m = await page.evaluate(() => { const s = document.getElementById('stage').getBoundingClientRect(), p0 = window.__e2.project(0, 0, 0.5), p1 = window.__e2.project(1, 1, 0.5);
        return { stage: [s.left, s.top, s.width, s.height], top: [p0[0] + s.left, p0[1]], bot: [p1[0] + s.left, p1[1]] }; });
      const fh = m.bot[1] - m.top[1], fw = m.bot[0] - m.top[0];
      result.m['fit_' + W] = { frameOnScreen: [+fw.toFixed(1), +fh.toFixed(1)], stage: m.stage };
      if (W > 800) {
        if (fh > FIT_H * H) bad(`ПК ${W}×${H}: кадр на экране ${Math.round(fh)} px в высоту при окне ${H} (нужно ≤ ${Math.round(FIT_H * H)}) — огромный, не вписан по высоте`);
        if (m.top[0] < -0.06 * fw || m.bot[0] > W + 0.06 * fw) bad(`ПК ${W}×${H}: кадр не помещается по ширине (${Math.round(m.top[0])}…${Math.round(m.bot[0])} px)`);
        // снимок окна: холст WebGL (скриншот страницы в безголовом Chrome его не видит) на бумаге страницы, на месте сцены
        const S = await grab(page), png = new PNG({ width: W, height: H }), sl = Math.round(m.stage[0]);
        for (let i = 0; i < W * H; i++) { png.data[i * 4] = 0xf5; png.data[i * 4 + 1] = 0xec; png.data[i * 4 + 2] = 0xda; png.data[i * 4 + 3] = 255; }
        for (let y = 0; y < Math.min(H, S.h); y++) for (let x = 0; x < S.w && sl + x < W; x++) if (sl + x >= 0) S.d.copy(png.data, (y * W + sl + x) * 4, (y * S.w + x) * 4, (y * S.w + x) * 4 + 4);
        fs.writeFileSync(path.join(out, `g19_fit_${W}x${H}.png`), PNG.sync.write(png));
      } else {
        if (Math.abs(m.stage[2] - W) > 1 || Math.abs(m.stage[3] - H) > 1) bad(`телефон ${W}×${H}: сцена не во весь экран (${m.stage.join(', ')})`);
        if (m.top[1] > 1 || m.bot[1] < H - 1) bad(`телефон ${W}×${H}: кадр не закрывает экран по высоте — пустые полосы`);
      }
      await page.close();
    }
  }
  if (PARTS.includes('fail')) {
    const FAIL_WAIT = 20000, vis = () => document.documentElement.hasAttribute('data-e2-fail');
    async function waitFail(page, ms) { for (let t = 0; t < ms; t += 250) { if (await page.evaluate(vis).catch(() => false)) return true; await sleep(250); } return false; }
    const q = opt.query ? '?' + opt.query : '';
    for (const [name, re] of [['кадр не пришёл', /\.(webp|png|jpe?g|mp4|webm)$/i], ['viewer.js не загрузился', /\/viewer\.js$/]]) {
      block = re;
      const page = await browser.newPage({ width: 390, height: 844, isMobile: true });
      await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
      await page.goto(`${origin}/${page_}/${q}`, { waitUntil: 'load', timeout: 60000 }).catch(() => null);
      if (!(await waitFail(page, FAIL_WAIT))) { bad(`плашка «страница не загрузилась» не появилась (${name}) за ${FAIL_WAIT / 1000} с — на iPhone пустой экран`); await page.close(); continue; }
      const m = await page.evaluate(() => { const r = (id) => { const e = document.getElementById(id), b = e && e.getBoundingClientRect(); return b ? [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)] : null; };
        const c = document.querySelector('#loadFail .lf-card'), tx = c ? c.textContent : '';
        return { card: r('loadFail') && (() => { const b = c.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; })(), retry: r('loadRetry'), home: r('loadHome'), homeHref: document.getElementById('loadHome').getAttribute('href'),
          hy: /Էջը չբեռնվեց/.test(tx), ru: /Страница не загрузилась/.test(tx), sw: document.documentElement.scrollWidth, iw: window.innerWidth, ih: window.innerHeight, shown: getComputedStyle(document.getElementById('loadFail')).display }; });
      result.m['fail_' + (name[0] === 'к' ? 'frame' : 'viewer')] = m;
      if (m.shown === 'none') bad(`плашка (${name}) не показана`);
      if (!m.hy || !m.ru) bad(`в плашке (${name}) нет текста: ${m.hy ? '' : 'по-армянски '}${m.ru ? '' : 'по-русски'}`);
      if (!m.retry || m.retry[3] - m.retry[1] < 44) bad(`кнопка «попробовать снова» (${name}) ниже 44 px или её нет`);
      if (!m.home || m.homeHref !== '/') bad(`ссылка «на главную» (${name}) не ведёт на / (${m.homeHref})`);
      if (m.card && (m.card[0] < 0 || m.card[2] > m.iw || m.card[1] < 0 || m.card[3] > m.ih)) bad(`плашка (${name}) не помещается в экран ${m.iw}×${m.ih}: ${m.card.join(',')}`);
      if (m.sw > m.iw) bad(`плашка (${name}): страница шире экрана (${m.sw} > ${m.iw})`);
      if (name[0] === 'к') {
        fs.writeFileSync(path.join(out, 'g19_fail.png'), await page.screenshot({}));
        // сеть вернулась → «попробовать снова» поднимает страницу и убирает плашку
        block = null;
        await page.evaluate(() => document.getElementById('loadRetry').click()).catch(() => null);
        let up = false;
        for (let t = 0; t < 90000 && !up; t += 500) { await sleep(500); const s = await page.evaluate(() => [document.documentElement.getAttribute('data-e2'), document.documentElement.hasAttribute('data-e2-fail'), /[?&]r=\d+/.test(location.search)]).catch(() => null); up = !!s && (s[0] === 'first' || s[0] === 'all') && !s[1] && s[2]; }
        if (!up) bad('«попробовать снова» при вернувшейся сети не подняла страницу (или не убрала плашку)');
      }
      await page.close();
    }
    block = null;
  }
  if (PARTS.includes('tier')) {
    // логика ступени (core/perf.js) на синтетических временах кадров — E2.Perf.sim: живое время машины проверки гуляет 40–57 к/с
    const page = await open(390, 844, true);
    const F = 16.7, cases = {
      stalls: [[60, 300, false], [F, 150], [1200, 1], [F, 150], [1200, 1], [F, 150], [1200, 1], [F, 150], [1200, 1], [F, 600]],   // загрузка 18 с, потом 60 к/с и 4 подвисания
      slow: [[F, 450], [33.3, 600]],                     // честно медленно: 30 к/с на 60-кадровом устройстве — ступень обязана упасть
      back: [[F, 450], [33.3, 300], [F, 1500]]           // провал до min, потом 25 с снова 60 к/с — ступень обязана вернуться (3 окна на ступень)
    };
    const r = await page.evaluate((c) => { const o = {}; for (const k of Object.keys(c)) o[k] = window.E2.Perf.sim ? window.E2.Perf.sim(c[k]) : null; return o; }, cases);
    result.m.tier = r;
    if (!r.stalls) bad('у движка нет E2.Perf.sim — логику ступени проверить нечем (движок старше e2.0.26)');
    else {
      if (r.stalls.tier !== 'full' || r.stalls.changes.length) bad(`ступень качества упала (${r.stalls.changes.join(' → ') || r.stalls.tier}) от медленной загрузки и 4 разовых подвисаний по 1,2 с при 60 к/с — на iPhone холст мельче (мыло) и без теней облаков (ярче): «полдень ужасный везде»`);
      if (r.slow.tier === 'full') bad('ступень качества не падает при честных 30 к/с на 60-кадровом устройстве — лестница качества сломана');
      if (r.back.tier !== 'full') bad(`ступень качества не вернулась в full, когда снова 60 к/с (осталась ${r.back.tier})`);
    }
    await page.close();
  }
  if (PARTS.includes('tone') || PARTS.includes('show')) {
    const page = await open(390, 844, true), adv = advF(page), W = 390;
    await page.evaluate(() => { ['clouds', 'breath', 'wind', 'skymove', 'drift'].forEach((n) => window.__e2.off(n, true)); window.__e2.setWx('none'); });
    const cfg = await page.evaluate(() => window.E2_BUILDING.frames.map((f) => ({ name: f.name, actors: ((f.effects.actors || {}).list || []).map((a) => ({ id: a.id, day: !!a.media.day, night: a.media.night === undefined || a.media.night === 'drawing' })), show: (f.effects.show || {}).type === 'video' && (f.effects.show.video || {}).eraseV != null && !f.effects.show.cam })));     // шоу со сносом, без наезда камеры
    if (PARTS.includes('tone')) {
      // Гейт меряет первого такого героя здания (как с 21.11). --actor ID — другой герой, --actor all — все (замеры 02.12, report/pogos-regress):
      // «все» гейтом не включено — между снимками дня и ночи ролик уходит на 6 с вперёд, и у героя, который ходит по окну (караван, лаваш
      // Никольского), точки «ролик = рисунку» днём ночью уже под героем — замер врёт, нужен свой способ (стоп ролика на смену суток).
      const todo = [];
      cfg.forEach((f, i) => f.actors.forEach((a) => { if (a.day && a.night && (opt.actor === 'all' || (opt.actor ? opt.actor === a.id : !todo.length))) todo.push([i, a.id]); }));
      if (!todo.length) result.m.tone = 'нет героя с дневным роликом без ночного — ПРОПУЩЕНО';
      else result.m.tone = [];
      for (const [fi, aid] of todo) {
        await go(page, fi);
        const A = (await page.evaluate(() => window.__e2.fx('actors'))).actors.find((a) => a.id === aid);
        if (!A) { bad(`кадр ${fi + 1} (${cfg[fi].name}): героя ${aid} нет в движке`); continue; }
        const p0 = await page.evaluate((r) => window.__e2.project(r[0], r[1], 0.5), A.rect), p1 = await page.evaluate((r) => window.__e2.project(r[2], r[3], 0.5), A.rect);
        const box = [Math.max(0, Math.round(p0[0])), Math.max(0, Math.round(p0[1])), Math.min(W, Math.round(p1[0])), Math.min(844, Math.round(p1[1]))];
        const G = {};
        for (const tod of ['day', 'night']) {
          await page.evaluate((t) => window.__e2.setTod(t), tod); await adv(6000); await settle(page);
          await page.evaluate(() => window.__e2.still(true));
          for (const t of [0, 1]) {
            if (t) { await page.evaluate(() => window.__e2.still(false)); await adv(1300); await settle(page); await page.evaluate(() => window.__e2.still(true)); }
            for (const off of [false, true]) { await page.evaluate((o) => { window.__e2.off('actors', o); for (let k = 0; k < 3; k++) window.__e2.redraw(); }, off); await settle(page); G[tod + t + (off ? 'O' : 'A')] = await grab(page); }
            await page.evaluate(() => window.__e2.off('actors', false));
          }
          await page.evaluate(() => window.__e2.still(false));
        }
        let sum = 0, n = 0;
        for (const t of [0, 1]) for (let y = box[1]; y < box[3]; y++) for (let x = box[0]; x < box[2]; x++) {
          const i = (y * W + x) * 4;
          if (mx(G['day' + t + 'A'].d, G['day' + t + 'O'].d, i) < 10) { sum += mx(G['night' + t + 'A'].d, G['night' + t + 'O'].d, i); n++; }
        }
        const dev = n ? sum / n : 0;
        result.m.tone.push({ frame: cfg[fi].name, actor: A.id, box, points: n, dev: +dev.toFixed(2) });
        if (!n) continue;     // окно героя вне экрана 390×844 (points 0 в g19.json); ни одного измеренного — красное ниже
        if (dev > TONE_MAX) bad(`кадр ${fi + 1} (${cfg[fi].name}), герой ${A.id} ночью: там, где ролик = рисунку, ночь с героем отходит от ночного рисунка в среднем на ${dev.toFixed(2)} (нужно ≤ ${TONE_MAX}) — герой «мёртвого» цвета, вокруг пропадает ночной рисунок`);
        const png = new PNG({ width: (box[2] - box[0]) * 3 + 16, height: box[3] - box[1] }); png.data.fill(255);
        ['night0O', 'night0A', 'night1A'].forEach((k, j) => { const S = G[k]; for (let y = box[1]; y < box[3]; y++) S.d.copy(png.data, ((y - box[1]) * png.width + j * (box[2] - box[0] + 8)) * 4, (y * W + box[0]) * 4, (y * W + box[2]) * 4); });
        fs.writeFileSync(path.join(out, 'g19_tone_' + A.id + '.png'), PNG.sync.write(png));
      }
      if (todo.length && !result.m.tone.some((T) => T.points > 0)) bad('тон ночью не измерен: окна всех героев с дневным роликом вне экрана 390×844');
    }
    if (PARTS.includes('show')) {
      const si = cfg.findIndex((f) => f.show && f.actors.length);
      if (si < 0) result.m.show = 'нет кадра со сносом в шоу-ролике (eraseV, без камеры) и героями — ПРОПУЩЕНО';
      else {
        await go(page, si);
        await page.evaluate(() => { window.__g19 = { n: 0, ms: 0 }; const e = window.E2.fxGet('show'), f0 = e.compose; e.compose = function () { const t = performance.now(); const r = f0.apply(this, arguments); window.__g19.n++; window.__g19.ms += performance.now() - t; return r; }; });
        const len = await page.evaluate((i) => window.E2_BUILDING.frames[i].effects.show.dur, si);
        const T0 = len * 0.44, T1 = len * 0.53, cost = {};
        for (const tod of ['day', 'night']) {
          await page.evaluate((t) => window.__e2.setTod(t), tod); await adv(6000); await settle(page);
          await page.evaluate((s) => window.__e2.show(window.__e2.state().frame, s), T0); await adv(500); await settle(page);
          await page.evaluate(() => { window.__g19.n = 0; window.__g19.ms = 0; });
          for (let s = T0; s < T0 + 3; s += 0.2) { await page.evaluate((x) => window.__e2.show(window.__e2.state().frame, x), s); await adv(40); await settle(page); }
          cost[tod] = await page.evaluate(() => window.__g19.ms / Math.max(1, window.__g19.n));
          await page.evaluate(() => window.__e2.show(-1)); await adv(2000);
        }
        const ratio = cost.night / Math.max(0.5, cost.day);
        result.m.show = { frame: cfg[si].name, msDay: +cost.day.toFixed(1), msNight: +cost.night.toFixed(1), ratio: +ratio.toFixed(2) };
        if (ratio > COST_MAX) bad(`кадр ${si + 1} (${cfg[si].name}), «Ожить» ночью: сборка куска шоу ${cost.night.toFixed(0)} мс против ${cost.day.toFixed(0)} днём — ×${ratio.toFixed(1)} (нужно ≤ ×${COST_MAX}): падает FPS`);
        // тень снесённого: ночь, стоп-кадр T1 (здание стёрто); день того же мига — тон выключен (__e2.off('tod'))
        await page.evaluate((t) => window.__e2.setTod(t), 'night'); await adv(6000); await settle(page);
        await page.evaluate((s) => window.__e2.show(window.__e2.state().frame, s), T1); await adv(500); await settle(page);
        const Q = {};
        for (const [k, sh, td] of [['n1', true, true], ['d1', true, false], ['d0', false, false]]) {
          await page.evaluate((a) => { window.__e2.off('show', !a[0]); window.__e2.off('tod', !a[1]); for (let k2 = 0; k2 < 3; k2++) window.__e2.redraw(); }, [sh, td]); await settle(page); Q[k] = await grab(page);
        }
        await page.evaluate(() => { window.__e2.off('show', false); window.__e2.off('tod', false); window.__e2.show(-1); });
        const H = 844, E = new Uint8Array(W * H);
        for (let i = 0; i < W * H; i++) E[i] = mx(Q.d1.d, Q.d0.d, i * 4) > 40 ? 1 : 0;      // здесь шоу стёрло (или сменило) старое
        // уровень тона, а не штрих: обе картинки размыты на BLUR_G px (фактура ночного неба рисунка — не тень)
        const blurG = (S) => { const R = BLUR_G, o = new Float32Array(W * H * 3), t = new Float32Array(W * H * 3);
          for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) for (let c = 0; c < 3; c++) { let a = 0, n = 0; for (let k = -R; k <= R; k++) { const xx = x + k; if (xx >= 0 && xx < W) { a += S.d[(y * W + xx) * 4 + c]; n++; } } t[(y * W + x) * 3 + c] = a / n; }
          for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) for (let c = 0; c < 3; c++) { let a = 0, n = 0; for (let k = -R; k <= R; k++) { const yy = y + k; if (yy >= 0 && yy < H) { a += t[(yy * W + x) * 3 + c]; n++; } } o[(y * W + x) * 3 + c] = a / n; }
          return o; };
        const bd1 = blurG(Q.d1), bn1 = blurG(Q.n1), m3 = (A, i, j) => Math.max(Math.abs(A[i] - A[j]), Math.abs(A[i + 1] - A[j + 1]), Math.abs(A[i + 2] - A[j + 2]));
        const skyish = (p) => bd1[p * 3 + 2] > bd1[p * 3] + 15 && bd1[p * 3 + 2] > 120;
        let pairs = 0, ghost = 0;
        for (let y = 0; y < H; y += 2) for (let x = 8; x < W - 8; x += 2) {
          const p = y * W + x; if (!E[p] || !skyish(p)) continue;     // только небо на месте снесённого (днём голубое): там тень видна
          for (const dx of [-8, 8]) {
            const q = p + dx; if (E[q]) continue;
            if (!skyish(q) || m3(bd1, p * 3, q * 3) >= 6) continue;     // днём (после шоу) по разные стороны одинаково
            pairs++; if (m3(bn1, p * 3, q * 3) > GHOST_D) ghost++;
          }
        }
        const gs = pairs ? ghost / pairs : 0;
        result.m.ghost = { pairs, ghost, share: +gs.toFixed(3), sec: +T1.toFixed(2) };
        if (pairs >= 50 && gs > GHOST_MAX) bad(`кадр ${si + 1} (${cfg[si].name}), «Ожить» ночью на ${T1.toFixed(1)} с: у ${(100 * gs).toFixed(0)} % пар точек по разные стороны снесённого (днём одинаковых) ночью разница > ${GHOST_D} (нужно ≤ ${100 * GHOST_MAX} %) — «тень здания», которого нет`);
        const png = new PNG({ width: W * 2 + 8, height: H }); png.data.fill(255);
        [Q.d1, Q.n1].forEach((S, j) => { for (let y = 0; y < H; y++) S.d.copy(png.data, (y * png.width + j * (W + 8)) * 4, y * W * 4, (y + 1) * W * 4); });
        fs.writeFileSync(path.join(out, 'g19_show.png'), PNG.sync.write(png));
      }
    }
    await page.close();
  }
} catch (e) {
  bad('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
fs.writeFileSync(path.join(out, 'g19.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G19: проблем нет');
console.log('ИТОГ: ' + JSON.stringify(result.m) + ', проблем ' + result.problems.length);
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
