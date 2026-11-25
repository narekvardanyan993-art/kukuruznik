#!/usr/bin/env node
// stanok_g17 — гейт G17 «герой и шоу ночью непрозрачны» страницы e2 (docs/STANOK.md §6): на каждом кадре с героями и с шоу-роликом,
// в каждом времени суток (день, закат, ночь) и погоде — слой героя (и слой шоу «Ожить») ложится в рисунок этого времени НЕПРОЗРАЧНО, как днём.
//   node tools/stanok_g17.mjs --site DIR --page PAGE --out DIR [--frames 1,2] [--tods day,sunset,night] [--wx none,rain,snow] [--query break=show-nightdiff]
//        [--keep 0.75] [--parts actors,show] --chrome PATH
// Баги: e2.0.19 — собака ночью прозрачная и с тёмным следом (герой писался в ночной рисунок только «отличием» от дня); e2.0.20 — то же
// осталось в шоу «Ожить» ночью: ролик шоу (собака, фаэтон, люди) клался в ночной рисунок «отличием», и всё, что в ролике пришло или сдвинулось,
// растворялось в ночи, а где ушло — оставляло тёмную «тень». G16 считает только «заметно ли», а заметна и прозрачная собака.
// Мерка «непрозрачность по снимку» — в ОДИН миг четыре снимка экрана: со слоем и без (?off=actors или ?off=show) × тон времени суток
// включён или выключен (__e2.off('tod') — шейдер показывает дневные текстуры того же мига: тот же ролик, тот же кадр ролика).
//   R  = размытое (без слоя, это время) / размытое (без слоя, день)  — тон времени суток в этом месте кадра;
//   T  = (со слоем, день) × R                                       — непрозрачный слой в тоне этого времени (так его кладёт и движок);
//   N  = (без слоя, это время) − (без слоя, день) × R             — своё у рисунка этого времени (окна, фонарь, ночной штрих);
//   со слоем ≈ a·T + b·N + c·Dr (наименьшие квадраты); непрозрачный слой: b = 0, «отличием» (прозрачный): b = 1. α = 1 − b.
// Точки меры: слой днём меняет содержимое (и попиксельно > DIFF, и размыто > LPD) и T заметно отличается от «без слоя» (> SEP).
// Правило: α закат/ночь ≥ keep (0,75); герою — если таких точек ≥ 3 % его окна. Лишняя тень: точек, где в это время со слоем темнее, чем без
// слоя, на ≥ 20 %, а днём там не темнее, — не больше 3 % окна слоя (дневная солнечная тень ролика ночью, тёмный след ушедшего).
// Герои мерятся до любого шоу на кадре (первый проход), потом шоу (второй) — стоп-кадры на 30/55/80 % окна ролика.
// Красные случаи (самопроверка stanok.py): ?break=show-nightdiff (шоу в закат/ночь «отличием» — баг e2.0.20), ?break=actors-nightclip (герой «отличием» — e2.0.19).
// Итог: OUT/g17.json и OUT/g17_<кадр>.png (лист: строка на случай; столбцы — день того же мига, это время, это время без слоя, ожидаемое T). Код 0 — проблем нет, 1 — есть.
import { launchBrowser, engineOf } from './stanok_gwk.mjs';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { PNG } from 'pngjs';

const argv = process.argv.slice(2), opt = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { opt[argv[i].slice(2)] = argv[i + 1]; i++; }
const site = path.resolve(opt.site), page_ = opt.page.replace(/^\/+|\/+$/g, ''), out = path.resolve(opt.out);
const SUN_R = 7, SUN_K = 0.75, GLOW_K = 1.35, SUN_MAX = +(opt.sunmax || 0.10), GLOW_MAX = +(opt.glowmax || 0.03), SUN_AREA = 0.10;
const KEEP = +(opt.keep || 0.75), MIN_PX = +(opt.minpx || 150), DIFF = +(opt.diff || 48), DARKR = 0.2, DARK_MAX = 0.03, BLUR = 3, LP = 3, LPD = 40, NV = 40, SNR = +(opt.snr ?? 0.5), SEP = 24, AREA_K = 0.03;
// BLUR — как тон движка (toneBlurPx 6 px кадра ≈ 3 px экрана 390); LPD — слой меняет содержимое (размыто на LP), а не дрожит штрихом и не стоит
// почти в позе рисунка (там движок по замыслу берёт рисунок версии); NV — у рисунка этого времени своего (окна, фонарь, ночной штрих) хватает,
// чтобы прозрачность была видна; меньше — мерить нечем (alpha = null, не красный и не зелёный); AREA_K — герой меряется, если слой меняет
// хотя бы такую долю его окна (иначе точки — пятно земли у края ролика, а не сам герой: собака Погоса ночью, 181 точка из ~25 тыс.)
const PARTS = (opt.parts || 'actors,show').split(',');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.webm': 'video/webm' };
const srv = http.createServer((q, r) => {     // Range (206): без него ролик не перематывается
  const p = decodeURIComponent(q.url.split('?')[0]); let f = path.join(site, p);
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
const W = 390, H = 844;
const browser = await launchBrowser(opt, 'G17' + (engineOf(opt) === 'webkit' ? ' WebKit' : ''));
const page = await browser.newPage();
const jsErrors = [];
page.on('pageerror', (e) => jsErrors.push('ошибка JS: ' + String(e.message).slice(0, 200)));
page.on('response', (r) => { if (r.status() >= 400 && r.url().startsWith(origin) && !/favicon/.test(r.url())) jsErrors.push('HTTP ' + r.status() + ' ' + r.url().replace(origin, '')); });
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
fs.mkdirSync(out, { recursive: true });

const b64 = `(px) => { let s = ''; const C = 0x8000; for (let i = 0; i < px.length; i += C) s += String.fromCharCode.apply(null, px.subarray(i, i + C)); return btoa(s); }`;
const adv = (ms) => page.evaluate((m) => window.__e2.advance(m), ms);
async function settle() {   // ролики героев и шоу встали на свой кадр (по настоящим часам, опрос раз в 200 мс — как G10, G16)
  const t0 = Date.now();
  for (;;) {
    const p = await page.evaluate(() => { window.__e2.redraw(); return window.__e2.pending(); });
    if (!p) return true;
    if (Date.now() - t0 > 30000) return false;
    await sleep(200);
  }
}
function decode(r) { const buf = Buffer.from(r.data, 'base64'), flip = Buffer.alloc(buf.length), row = r.w * 4; for (let y = 0; y < r.h; y++) buf.copy(flip, y * row, (r.h - 1 - y) * row, (r.h - y) * row); return { w: r.w, h: r.h, d: flip }; }
// один миг, четыре снимка: слой (actors | show) вкл/выкл × тон времени суток вкл/выкл. Слой и тон переключаются и перерисовываются трижды:
// герои и шоу пишут общий кусок слоя здания по очереди (шоу гасит героев, погасло — герои пишут снова), один redraw — ещё не установилось.
async function quad(layer) {
  await settle();
  return page.evaluate(`(() => { const g = () => { const p = window.__e2.pixels(); return { w: p.w, h: p.h, data: (${b64})(p.data) }; };
    const set = (lay, tod) => { window.__e2.off('${layer}', !lay); window.__e2.off('tod', !tod); for (let k = 0; k < 3; k++) window.__e2.redraw(); };
    window.__e2.off('precip', true);
    set(true, true); const on = g(); set(false, true); const off = g(); set(true, false); const don = g(); set(false, false); const doff = g();
    set(true, true); window.__e2.off('precip', false); window.__e2.redraw(); return { on, off, don, doff }; })()`)
    .then((r) => ({ on: decode(r.on), off: decode(r.off), don: decode(r.don), doff: decode(r.doff) }));
}
function blur3(d, w, h, x0, y0, x1, y1, rad) {   // скользящее среднее (две оси) по прямоугольнику, 3 канала → Float32Array (x1−x0)×(y1−y0)×3
  const bw = x1 - x0, bh = y1 - y0, a = new Float32Array(bw * bh * 3), t = new Float32Array(bw * bh * 3);
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) for (let c = 0; c < 3; c++) a[(y * bw + x) * 3 + c] = d[((y0 + y) * w + x0 + x) * 4 + c];
  for (let y = 0; y < bh; y++) for (let c = 0; c < 3; c++) { let s = 0, n = 0; for (let k = 0; k <= rad && k < bw; k++) { s += a[(y * bw + k) * 3 + c]; n++; }
    for (let x = 0; x < bw; x++) { t[(y * bw + x) * 3 + c] = s / n; const ad = x + rad + 1, rm = x - rad; if (ad < bw) { s += a[(y * bw + ad) * 3 + c]; n++; } if (rm >= 0) { s -= a[(y * bw + rm) * 3 + c]; n--; } } }
  for (let x = 0; x < bw; x++) for (let c = 0; c < 3; c++) { let s = 0, n = 0; for (let k = 0; k <= rad && k < bh; k++) { s += t[(k * bw + x) * 3 + c]; n++; }
    for (let y = 0; y < bh; y++) { a[(y * bw + x) * 3 + c] = s / n; const ad = y + rad + 1, rm = y - rad; if (ad < bh) { s += t[(ad * bw + x) * 3 + c]; n++; } if (rm >= 0) { s -= t[(rm * bw + x) * 3 + c]; n--; } } }
  return a;
}
// непрозрачность слоя по снимку (см. шапку): α, тёмный след, точек меры; T — ожидаемая картинка (для листа)
function opacity(Q, box, zoom = 1, sun = false) {   // zoom — наезд камеры шоу: тон движка размыт в пикселях КАДРА, на экране — во столько раз шире
  const x0 = Math.max(0, Math.floor(box[0])), y0 = Math.max(0, Math.floor(box[1])), x1 = Math.min(W, Math.ceil(box[2])), y1 = Math.min(H, Math.ceil(box[3]));
  if (x1 - x0 < 4 || y1 - y0 < 4) return { px: 0, alpha: null, dark: 0, sunF: null, glowF: null, T: null };
  const BZ = Math.round(BLUR * zoom), bw = x1 - x0, bo = blur3(Q.off.d, W, H, x0, y0, x1, y1, BZ), bd = blur3(Q.doff.d, W, H, x0, y0, x1, y1, BZ);
  // мелко размытые (LP px) — «меняет ли слой содержимое» и «темнее ли»: дрожь штриха ролика Veo не в счёт
  const LZ = Math.round(LP * zoom);
  const sOn = blur3(Q.on.d, W, H, x0, y0, x1, y1, LZ), sOff = blur3(Q.off.d, W, H, x0, y0, x1, y1, LZ);
  const sDon = blur3(Q.don.d, W, H, x0, y0, x1, y1, LZ), sDoff = blur3(Q.doff.d, W, H, x0, y0, x1, y1, LZ);
  const T = Buffer.from(Q.on.d), ys = [], xt = [], xn = [], xd = [];
  let px = 0, dark = 0, all = 0; const chg = [];
  // общий тон этого времени по окну (медиана размытых «без слоя, это время / без слоя, день») — «тёмный след» меряется и от него: светлее него
  // «без слоя» бывает только свет рисунка этого времени (фонарь, окна) — погасший вместе со снесённым, это не тень
  const Rm = [0, 1, 2].map((c) => { const a = []; for (let k = c; k < bo.length; k += 3 * 13) a.push(bo[k] / Math.max(bd[k], 8)); a.sort((u, v) => u - v); return Math.min(1.6, a[a.length >> 1] || 1); });
  const lj = (a, j) => 0.299 * a[j] + 0.587 * a[j + 1] + 0.114 * a[j + 2];
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
    const i = (y * W + x) * 4, j = ((y - y0) * bw + (x - x0)) * 3;
    let lay = 0, lps = 0;
    for (let c = 0; c < 3; c++) { lay = Math.max(lay, Math.abs(Q.don.d[i + c] - Q.doff.d[i + c])); lps = Math.max(lps, Math.abs(sDon[j + c] - sDoff[j + c])); }
    const t = [0, 1, 2].map((c) => Q.don.d[i + c] * Math.min(1.6, bo[j + c] / Math.max(bd[j + c], 8)));
    for (let c = 0; c < 3; c++) T[i + c] = Math.min(255, t[c]);
    // тёмный след / лишняя тень: в это время слой затемняет место (размыто) больше чем на долю DARKR, а днём здесь не затемняет — тени нет днём, а
    // ночью есть (дневная солнечная тень ролика ночью, след «отличием», где что-то ушло). Доля — от всех точек слоя.
    all++;
    const lOff = lj(sOff, j), lDoff = lj(sDoff, j);
    if (lj(sOn, j) < lOff * (1 - DARKR) - 3 && lj(sDon, j) > lDoff * (1 - DARKR / 2) && lj(sOn, j) < (0.299 * sDon[j] * Rm[0] + 0.587 * sDon[j + 1] * Rm[1] + 0.114 * sDon[j + 2] * Rm[2]) * (1 - DARKR)) dark++;
    if (lay <= DIFF || lps <= LPD) continue;
    chg.push(j);        // слой днём здесь не меняет содержимое (или только дрожь штриха) — не мера прозрачности
    // непрозрачный слой в тоне этого времени (размыто) неотличим от рисунка этого времени без слоя (ночной рисунок сам держит героя в этой позе,
    // светлее под фонарём) — «прозрачен» он или нет, по снимку не сказать: не мера
    let sep = 0;
    for (let c = 0; c < 3; c++) sep = Math.max(sep, Math.abs(sDon[j + c] * Math.min(1.6, bo[j + c] / Math.max(bd[j + c], 8)) - sOff[j + c]));
    if (sep <= SEP) continue;
    px++;
    if (opt.debug) T[i] = 255, T[i + 1] = 0, T[i + 2] = 0;
    for (let c = 0; c < 3; c++) {
      const dr = Q.doff.d[i + c] * Math.min(1.6, bo[j + c] / Math.max(bd[j + c], 8));
      ys.push(Q.on.d[i + c]); xt.push(t[c]); xd.push(dr); xn.push(Q.off.d[i + c] - dr);
    }
  }
  dark = all ? dark / all : 0;
  // e2.0.25 (отзыв Нарека 20.11 «в „Ожить“ ночью всё ещё тень»): дневная светотень ролика ночью. Старая мерка «темнее, а днём не темнее» эту тень
  // не видит: солнечная тень ролика темнит и днём. Мера — по НОВОМУ (точки, где слой меняет содержимое): крупная яркость (размыто SUN_R px экрана)
  // ниже средней по новому на долю 1 − SUN_K и днём, и в это время — тень дня осталась (тень портика, тёмная сторона у башни); выше средней
  // в GLOW_K раз только в это время — чужой свет (фонарь и окна снесённого рисунка пятнами на новом). Доля от точек нового; только шоу, только ночь.
  let sunF = null, glowF = null;
  if (sun && chg.length >= Math.max(200, SUN_AREA * all)) {     // новое — крупный кусок (здание): тон мелкого нового — местный свет по праву
    const RZ = Math.round(SUN_R * zoom), bOn = blur3(Q.on.d, W, H, x0, y0, x1, y1, RZ), bDon = blur3(Q.don.d, W, H, x0, y0, x1, y1, RZ);
    let mOn = 0, mDon = 0; for (const j of chg) { mOn += lj(bOn, j); mDon += lj(bDon, j); } mOn /= chg.length; mDon /= chg.length;
    let ns = 0, ng = 0;
    for (const j of chg) { const a = lj(bOn, j) / mOn, d = lj(bDon, j) / mDon; if (a < SUN_K && d < SUN_K) ns++; if (a > GLOW_K && d < 1.1) ng++; }
    sunF = ns / chg.length; glowF = ng / chg.length;
  }
  // со слоем ≈ a·T + b·N + c·Dr + e: T — слой в тоне этого времени, Dr — дневной фон в этом тоне, N = (без слоя) − Dr — то, что есть только
  // в рисунке этого времени (окна, фонарь, ночной штрих). Непрозрачный слой: b = 0; «отличием» (прозрачный): b = 1 — фон этого времени
  // просвечивает сквозь слой. Непрозрачность α = 1 − b. Нет своего у рисунка этого времени (N ≈ 0) — просвечивать нечему, мерить нечего.
  const n = ys.length;
  if (n < 30) return { px, alpha: null, dark, sunF, glowF, T: { d: T } };
  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length, my = mean(ys), mt = mean(xt), mn = mean(xn), md = mean(xd);
  let stt = 0, snn = 0, sdd = 0, stn = 0, std = 0, snd = 0, sty = 0, sny = 0, sdy = 0;
  for (let k = 0; k < n; k++) {
    const a = xt[k] - mt, b = xn[k] - mn, c = xd[k] - md, yv = ys[k] - my;
    stt += a * a; snn += b * b; sdd += c * c; stn += a * b; std += a * c; snd += b * c; sty += a * yv; sny += b * yv; sdy += c * yv;
  }
  if (snn / n < NV) return { px, alpha: null, nv: snn / n, dark, sunF, glowF, T: { d: T } };     // рисунок этого времени ≈ день в тоне: просвечивать нечему
  const M3 = [[stt, stn, std], [stn, snn, snd], [std, snd, sdd]], rhs = [sty, sny, sdy];
  const det = (m) => m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
  const D0 = det(M3);
  if (!(Math.abs(D0) > 1e-9)) return { px, alpha: null, dark, sunF, glowF, T: { d: T } };
  const col = (k) => M3.map((r, ri) => r.map((v, ci) => (ci === k ? rhs[ri] : v)));
  const bN = det(col(1)) / D0;
  // 25.11 (ложный красный G17 WebKit, Погос B «Закат», шоу на 35,53 с): точки меры — 2 тыс. точек, где конец ролика закрывает собаку рисунка; своё
  // у закатного рисунка там — только иначе нарисованная собака, и местный тон R её почти поглощает: √nv ≈ 6–7 при промахе модели rms ≈ 25.
  // b по такому сигналу — шум: с поломкой ?break=show-nightdiff там тот же α = 0, что и без неё (мера не отличает «отличием» от непрозрачного),
  // а nv у порога NV гуляет (Chrome 30 — не мера, WebKit 41–52 — «прозрачный»). Мерить можно, только если своё у рисунка этого времени не тонет
  // в промахе: √nv ≥ SNR · rms (у честных мер 0,75–0,84, у этой 0,26–0,28; у всех красных самопроверок — выше SNR). Иначе alpha = null.
  const aT = det(col(0)) / D0, cD = det(col(2)) / D0;
  let sse = 0; for (let k = 0; k < n; k++) { const r = (ys[k] - my) - aT * (xt[k] - mt) - bN * (xn[k] - mn) - cD * (xd[k] - md); sse += r * r; }
  const rms = Math.sqrt(sse / n);
  if (Math.sqrt(snn / n) < SNR * rms) return { px, alpha: null, b: bN, nv: snn / n, rms, dark, sunF, glowF, T: { d: T } };
  return { px, alpha: Math.max(0, Math.min(1, 1 - bN)), b: bN, a: aT, nv: snn / n, rms, dark, sunF, glowF, T: { d: T } };
}
const RU = { day: '«День»', sunset: '«Закат»', night: '«Ночь»', none: 'ясно', rain: '«Дождь»', snow: '«Снег»' };
const result = { engine: engineOf(opt), page: page_, query: opt.query || '', keep: KEEP, darkMax: DARK_MAX, frames: [], problems: [] };
try {
  await page.goto(`${origin}/${page_}/?vt=1&ui=0${opt.query ? '&' + opt.query : ''}`, { waitUntil: 'load', timeout: 60000 });
  for (let i = 0; i < 960; i++) {
    const s = await page.evaluate(() => document.documentElement.getAttribute('data-e2')).catch(() => null);
    if (s === 'all') break;
    if (s === 'error' || i === 959) throw new Error('страница не загрузилась: ' + JSON.stringify(await page.evaluate(() => window.E2 ? window.E2.errors : []).catch(() => [])));
    await sleep(250);
  }
  const cfg = await page.evaluate(() => ({ n: window.E2_BUILDING.frames.length, names: window.E2_BUILDING.frames.map((f) => f.name),
    wx: window.E2_BUILDING.frames.map((f) => f.effects.weather || null), actors: window.E2_BUILDING.frames.map((f) => (f.effects.actors || {}).list || []),
    show: window.E2_BUILDING.frames.map((f) => { const s = f.effects.show; return s && s.type === 'video' && s.video ? { rect: s.video.rect, t: s.video.t, dur: s.dur || null, cam: s.cam || null } : null; }),
    tods: [...new Set([...document.querySelectorAll('[data-tod]')].map((b) => b.getAttribute('data-tod')))] }));
  const TODS = opt.tods ? opt.tods.split(',') : cfg.tods, WXS = opt.wx ? opt.wx.split(',') : ['none'];
  result.tods = TODS; result.wxs = WXS;
  const frames = (opt.frames ? opt.frames.split(',').map(Number) : [...Array(cfg.n).keys()])
    .filter((f) => f < cfg.n && ((PARTS.includes('actors') && cfg.actors[f].length) || (PARTS.includes('show') && cfg.show[f])));
  await page.evaluate(() => window.__e2.off('breath', true));   // камера не «дышит»: четыре снимка одного мига совпадают по месту
  await adv(1000);
  const project = async (r) => { const a = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), r[0], r[1]), b = await page.evaluate((u, v) => window.__e2.project(u, v, 0.5), r[2], r[3]); return [a[0], a[1], b[0], b[1]]; };
  for (const f of frames) {
    const F = { frame: f, name: cfg.names[f], problems: [], m: {} }, bad = (t) => F.problems.push(t), rows = [];
    if ((await page.evaluate(() => window.__e2.state().frame)) !== f) {
      await page.evaluate((i) => window.__e2.go(i), f);
      for (let k = 0; k < 60; k++) { await adv(100); if (!(await page.evaluate(() => window.__e2.state().fading))) break; }
      if ((await page.evaluate(() => window.__e2.state().frame)) !== f) { bad('кадр не открылся'); result.frames.push(F); continue; }
    }
    const wxOn = cfg.wx[f] || {};
    // два прохода: сначала герои во всех временах (до любого шоу на кадре), потом шоу. Герои после шоу днём на «Закате» в этой цепочке теряли
    // бабочку (только в гейте: «шоу днём → стоп → закат» руками и зондом — бабочка на месте; причина не найдена — chka-log 20.11)
    for (const pass of ['actors', 'show']) for (const w of WXS) {
      if (w !== 'none' && !wxOn[w]) continue;
      if (!PARTS.includes(pass) || (pass === 'actors' ? !cfg.actors[f].length : !cfg.show[f])) continue;
      for (const t of TODS) {
        await page.evaluate(() => { window.__e2.show(-1); window.__e2.setWx('none'); window.__e2.setTod('day'); }); await adv(9500);
        await page.evaluate((tt, ww) => { window.__e2.setTod(tt); window.__e2.setWx(ww); }, t, w);
        await adv(w === 'snow' ? 15000 : (t === 'night' ? 12000 : 6000));
        for (let k = 0; k < 40 && (await page.evaluate(() => { const q = window.__e2.tod(); return q && q.busy; })); k++) await adv(500);
        const key = t + '+' + w;
        // у кадра нет своего рисунка этого времени (закат A, C, D…) — тон делает шейдер из дневной картинки со слоем: слой непрозрачен по построению,
        // а мерка «тон = отношение рисунков» к обработке шейдером неприменима — не мера (в g17.json own: false)
        const own = t === 'day' || await page.evaluate((i, tt) => { const F = window.E2 && window.E2.Frames.get(i); return !!(F && (tt === 'night' ? F.nb : F.sb)); }, f, t);
        // герои (шоу не идёт)
        if (pass === 'actors' && PARTS.includes('actors') && cfg.actors[f].length) {
          const Q = await quad('actors'), dbg = await page.evaluate(() => window.__e2.fx('actors'));
          for (const h of cfg.actors[f]) {
            const A = (dbg && dbg.actors || []).find((q) => q.id === h.id);
            if (!A) { bad(RU[t] + ' + ' + RU[w] + ': героя «' + h.id + '» нет в движке'); continue; }
            const box = await project(A.figure || A.rect), o = opacity(Q, box), mp = Math.max(MIN_PX, AREA_K * (box[2] - box[0]) * (box[3] - box[1]));
            F.m[key + ':' + h.id] = { part: 'actors', id: h.id, own, minPx: Math.round(mp), slot: A.slot, cur: A.cur, px: o.px, alpha: o.alpha === null ? null : +o.alpha.toFixed(3), a: o.a === undefined ? null : +o.a.toFixed(3), nv: o.nv === undefined ? null : +o.nv.toFixed(1), rms: o.rms === undefined ? null : +o.rms.toFixed(1), dark: +o.dark.toFixed(4) };
            if (own && o.px >= mp && o.alpha !== null) rows.push({ label: key + ' ' + h.id, box, Q, T: o.T });
          }
        }
        // шоу «Ожить»: стоп-кадры на трёх секундах окна ролика
        if (pass === 'show' && PARTS.includes('show') && cfg.show[f]) {
          const S = cfg.show[f], t0 = S.t[0], t1 = S.dur ? Math.min(S.t[1], S.dur) : S.t[1], box = await project(S.rect);
          for (const k of [0.3, 0.55, 0.8]) {
            const sec = +(t0 + (t1 - t0) * k).toFixed(2);
            await page.evaluate((i, s) => { window.__e2.show(-1); return window.__e2.show(i, s); }, f, sec);
            await adv(400);
            const C = S.cam, ss = (a, b, x) => { const q = Math.max(0, Math.min(1, (x - a) / Math.max(0.01, b - a))); return q * q * (3 - 2 * q); };
            const zk = C && C.t ? ss(C.t[0], C.t[1], sec) * (1 - ss(C.t[2], C.t[3], sec)) : 0, zoom = C ? 1 + ((C.zoom || 1) - 1) * zk : 1;
            const Q = await quad('show'), o = opacity(Q, box, zoom, t === 'night');
            F.m[key + ':show@' + sec] = { part: 'show', sec, own, px: o.px, alpha: o.alpha === null ? null : +o.alpha.toFixed(3), a: o.a === undefined ? null : +o.a.toFixed(3), nv: o.nv === undefined ? null : +o.nv.toFixed(1), rms: o.rms === undefined ? null : +o.rms.toFixed(1), dark: +o.dark.toFixed(4), sun: o.sunF === null ? null : +o.sunF.toFixed(4), glow: o.glowF === null ? null : +o.glowF.toFixed(4) };
            if (own && o.px >= MIN_PX && o.alpha !== null) rows.push({ label: key + ' show@' + sec, box, Q, T: o.T });
          }
          await page.evaluate(() => window.__e2.show(-1)); await adv(400);
        }
      }
    }
    for (const [k, q] of Object.entries(F.m)) {
      const [tw] = k.split(':'), [t, w] = tw.split('+'), what = q.part === 'show' ? 'шоу «Ожить» на ' + q.sec + ' с' : 'герой «' + q.id + '»';
      if (t === 'day') continue;
      if (q.dark > DARK_MAX) bad(RU[t] + ' + ' + RU[w] + ': ' + what + ' — лишняя тень / тёмный след ' + (100 * q.dark).toFixed(1) + ' % точек (днём её нет; нужно ≤ ' + (100 * DARK_MAX) + ' %)');
      if (q.sun != null && q.sun > SUN_MAX) bad(RU[t] + ' + ' + RU[w] + ': ' + what + ' — дневная тень ролика ночью ' + (100 * q.sun).toFixed(1) + ' % нового (нужно ≤ ' + (100 * SUN_MAX) + ' %)');
      if (q.glow != null && q.glow > GLOW_MAX) bad(RU[t] + ' + ' + RU[w] + ': ' + what + ' — чужой свет ночью на новом ' + (100 * q.glow).toFixed(1) + ' % (фонарь и окна снесённого рисунка; нужно ≤ ' + (100 * GLOW_MAX) + ' %)');
      if (q.own === false || q.px < (q.minPx || MIN_PX) || q.alpha === null) continue;
      if (q.alpha < KEEP) bad(RU[t] + ' + ' + RU[w] + ': ' + what + ' прозрачный — непрозрачность ' + q.alpha + ' (днём 1, нужно ≥ ' + KEEP + '; точек ' + q.px + ')');
    }
    // лист: строка на случай (кусок экрана вокруг слоя); столбцы — день того же мига, это время, это время без слоя, ожидаемое T
    if (rows.length) {
      const bw = Math.min(W, Math.max(...rows.map((r) => Math.ceil(r.box[2] - r.box[0]))) + 16), bh = Math.min(H, Math.max(...rows.map((r) => Math.ceil(r.box[3] - r.box[1]))) + 16);
      const png = new PNG({ width: (bw + 4) * 4, height: (bh + 4) * rows.length }); png.data.fill(255);
      rows.forEach((r, ry) => [r.Q.don, r.Q.on, r.Q.off, r.T].forEach((s, cx) => {
        const ox = Math.max(0, Math.min(W - bw, Math.round(r.box[0]) - 8)), oy = Math.max(0, Math.min(H - bh, Math.round(r.box[1]) - 8));
        for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { const si = ((oy + y) * W + ox + x) * 4, di = ((ry * (bh + 4) + y) * png.width + cx * (bw + 4) + x) * 4; png.data[di] = s.d[si]; png.data[di + 1] = s.d[si + 1]; png.data[di + 2] = s.d[si + 2]; png.data[di + 3] = 255; }
      }));
      fs.writeFileSync(path.join(out, 'g17_' + cfg.names[f] + '.png'), PNG.sync.write(png));
      fs.writeFileSync(path.join(out, 'g17_' + cfg.names[f] + '_rows.txt'), rows.map((r) => r.label).join('\n') + '\n');
    }
    await page.evaluate(() => { window.__e2.show(-1); window.__e2.setWx('none'); window.__e2.setTod('day'); });
    await adv(9500);
    result.frames.push(F);
    F.problems.forEach((p) => result.problems.push('кадр ' + (f + 1) + ' (' + cfg.names[f] + '): ' + p));
  }
} catch (e) {
  result.problems.push('сбой прогона: ' + String(e && e.message || e).slice(0, 300));
}
jsErrors.forEach((e) => result.problems.push(e));
fs.writeFileSync(path.join(out, 'g17.json'), JSON.stringify(result, null, 1));
console.log(result.problems.length ? result.problems.join('\n') : 'G17: проблем нет');
console.log('ИТОГ: кадров ' + result.frames.length + ', проблем ' + result.problems.length);
await browser.close(); srv.close();
process.exit(result.problems.length ? 1 : 0);
