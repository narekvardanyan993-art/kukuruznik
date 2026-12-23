// Сборка роликов нового вида (sbor): описание ролика (json) → план кадра, камеры, переходов, субтитров и звука. Чистые функции, без рендера:
// их читают build.mjs (сборка) и test.mjs (тест). Кадр (Sbor.tsx) получает готовый план через inputProps.
//   node content/remotion/sbor/plan.mjs content/remotion/sbor/sbor-demo.json     # план и проверки, код 1 — красное
// Проход 2 (23.12): мир ролика — живая карта. Пустого фона нет: камера летит к месту, снимок встаёт крупно на самой карте у метки,
// под ним улицы и дома; «до → сегодня» — на одной точке карты, раскрытием от предмета; живая съёмка может идти на весь экран (full).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { transitionFor, checkPlan, PAIRS } from '../src/transitions/pairs.mjs';
import { ANCHOR } from './kamera.mjs';

export const FPS = 60, W = 1080, H = 1920;
// окно смысла (CLAUDE.md «Размеры» п.1): всё важное здесь
export const WIN = { x0: 120, x1: 880, y0: 300, y1: 1240 };
// раскладка: субтитры вверху окна (одна строка, один кегль во всех планах), карточка снимка — на всю ширину окна, стоит на метке (низ окна)
export const LAYOUT = {
  card: { x0: 120, x1: 880, y1: 1240, h: 820, hMin: 800, hMax: 940 },  // карточка с паспарту: ширина 760, высота 800–940
  mat: 14,                                                             // поле паспарту, px
  sub: { y: 358, yBottom: 1166, x0: 120, x1: 880, size: 54, maxW: 740, pad: 28 },    // субтитры: центр строки по y (yBottom — у снимка на всё окно), один кегль
  final: { x0: 120, x1: 880, y0: 560, y1: 1000 },                      // плашка девиза
};
// субтитры по голосу (Нарек 23.12): строка встаёт ≤ SUB_LEAD до первого слова и уходит ≤ SUB_TAIL + SUB_FADE после последнего
export const SUB_LEAD = 0.12, SUB_TAIL = 0.2, SUB_FADE = 0.15;
export const CHAR_W = 0.8;  // ширина буквы Noto Armenian Black ≈ 0,8 кегля (с запасом)
// виды планов для пар переходов студии (pairs.json)
// line — линия времени поверх карты (переход между мыслями), draw — чертёж линиями на бумаге карточки (схема)
export const KIND = { photo: 'photo', video: 'photo', map: 'map', final: 'final', line: 'timeline', draw: 'scheme',
  depth: 'photo', swap: 'photo', desk: 'photo', sketch: 'photo', grow: 'photo', quiet: 'photo' };
// приёмы 24.12 (README «Приёмы»): план-сцена на всё окно смысла, свой вход и выход — соседние сцены стыкуются без возврата к карте
export const STAGE = new Set(['depth', 'swap', 'desk', 'sketch', 'grow', 'quiet']);
export const PR = { inD: 0.45, cutD: 0.45, swapD: [0.8, 2.5], drawD: 1.6, fillD: 1.1, goD: 2.4, growD: 2.6, quietMax: 6, deskMove: 0.6 };
// линия времени: ось y на экране, поле x; длина хода головы (с) — 0,5–0,7 (задание 23.12, п. А)
export const TL = { y: 760, x0: 150, x1: 850, move: 0.6, base: 0.5 };
// чертёж (п. Б): метры → пиксели карточки; s1 — маленькая одна, s2 — большая вокруг; сдвиг маленькой от восточной стены зала, м
export const DRAW = { s1: 62, s2: 36, c1: [366, 400], c2: [366, 430], small: [5.4, 7.5], big: [14, 19.3], inset: 1.0, grow: 0.8, zoom: 0.6, morph: 0.5 };
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');

export function splitWords(text) { return text.split(/\s+/).filter(Boolean); }
const norm = (w) => w.replace(/[«»"“”.,:;!?։՝՞՛—–…-]/g, '').toLowerCase();

/** Точка внутри многоугольника (луч). */
export function inPoly([x, y], poly) {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
}
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

/** Разбор: куски большой церкви по рядам кладки (снимок A, пиксели) вокруг неподвижной маленькой. Кусок — 1–2 ряда камня, ширина 2–4 камня,
 *  швы рядов вразбежку; берётся, если хоть часть его в big и вне small. Время: волны (первая — левая стена, вторая — правая), сверху вниз. */
export function razborPieces(pair, crop, rect, waves) {
  const R = rng(pair.seed ?? 7), course = pair.course ?? 25;
  const [cx, cy, cw, ch] = crop, sx = rect.w / cw, sy = rect.h / ch;
  const xs = pair.big.map((p) => p[0]), ys = pair.big.map((p) => p[1]);
  const X0 = Math.max(cx, Math.min(...xs)), X1 = Math.min(cx + cw, Math.max(...xs)), Y0 = Math.max(cy, Math.min(...ys)), Y1 = Math.min(cy + ch, Math.max(...ys));
  const split = pair.split ?? pair.small.reduce((a, p) => a + p[0], 0) / pair.small.length;
  const out = [];
  // швы кладки: rows — y швов рядов (пиксели снимка A); кусок — 1–2 ряда между швами, ширина 1–2 камня, вразбежку
  const rows = pair.rows ?? (() => { const a = []; for (let y = Y0; y < Y1 + course; y += course) a.push(y); return a; })();
  for (let i = 0; i + 1 < rows.length; ) {
    const n = R() < 0.3 && i + 2 < rows.length ? 2 : 1;
    const y = rows[i], h = rows[i + n] - rows[i];
    i += n;
    if (y + h <= Y0 || y >= Y1) continue;
    const stone = pair.rows ? (rows[Math.min(rows.length - 1, i)] - rows[Math.max(0, i - 1)]) * 1.9 : course * 2;
    let x = X0 - R() * stone;
    while (x < X1) {
      const w = pair.rows ? stone * (R() < 0.5 ? 1 : 2) * (0.9 + R() * 0.2) : course * (2.2 + R() * 2.4);
      const smp = [];
      for (let a = 0.1; a < 1; a += 0.2) for (let b = 0.15; b < 1; b += 0.35) smp.push([x + a * w, y + b * h]);
      const hit = smp.filter((p) => inPoly(p, pair.big) && !inPoly(p, pair.small)).length;
      if (hit >= 2) out.push({ x, y, w, h, ys: rows.slice(i - n, i + 1), wave: x + w / 2 < split ? 0 : 1, key: y + R() * course * 2.2 });
      x += w;
    }
  }
  // рваный край в кровле и небе (pair.rough: poly — область, пиксели A; amp — размах, step — шаг): швы ломаные, но общие у соседей —
  // смещение шва зависит только от точки шва (горизонтальный — от x на общей сетке, вертикальный — ноль на швах рядов), куски сходятся без щелей
  // излом в два масштаба (крупный — каждые 3 шага, мелкая крошка — каждый шаг), без ровной «пилы»; узлы крупного лежат на сетке мелкого
  const RG = pair.rough, st = RG?.step ?? 5, K = 3;
  const hsh = (a, b, s = 0) => { let h = Math.imul(Math.round(a * 8) ^ 0x9e3779b1 ^ s, 0x85ebca6b) ^ Math.imul(Math.round(b * 8) + 0x632be5ab, 0xc2b2ae35);
    h ^= h >>> 13; h = Math.imul(h, 0x27d4eb2f); h ^= h >>> 15; return (h >>> 0) / 4294967296; };
  const amp = (x, y) => (RG && inPoly([x, y], RG.poly) ? (RG.amp ?? 8) : 0);
  const nz = (a, b, k) => { const c0 = Math.floor(k / K) * K, u = (k - c0) / K;
    const cv = (c) => hsh(c * st, b, 77) * 2 - 1;
    return (cv(c0) * (1 - u) + cv(c0 + K) * u) * 0.8 + (hsh(a, b) * 2 - 1) * 0.3; };
  const fH = (x, Y) => { const i = Math.floor(x / st), u = x / st - i, v = (k) => nz(k * st, Y, k) * amp(k * st, Y); return v(i) * (1 - u) + v(i + 1) * u; };
  const grid = (a, b) => { const r = [a]; for (let g = Math.floor(a / st) + 1; g * st < b - 0.01; g++) r.push(g * st); r.push(b); return r; };
  const vEdge = (X, Ya, Yb) => { const m = Math.max(1, Math.round((Yb - Ya) / st)), hh = (Yb - Ya) / m, r = [];
    for (let j = 1; j < m; j++) { const y = Ya + j * hh, env = Math.min(1, j / 2, (m - j) / 2); r.push([X + nz(X * 3 + j, Ya, j) * amp(X, y) * env, y]); } return r; };
  const polyOf = (p) => {
    if (!RG) return null;
    const x0 = p.x, x1 = p.x + p.w, ys = p.ys, top = ys[0], bot = ys[ys.length - 1], pts = [];
    for (const x of grid(x0, x1)) pts.push([x, top + fH(x, top)]);
    for (let b = 0; b + 1 < ys.length; b++) { if (b > 0) pts.push([x1, ys[b] + fH(x1, ys[b])]); pts.push(...vEdge(x1, ys[b], ys[b + 1])); }
    for (const x of grid(x0, x1).reverse()) pts.push([x, bot + fH(x, bot)]);
    for (let b = ys.length - 2; b >= 0; b--) { pts.push(...vEdge(x0, ys[b], ys[b + 1]).reverse()); if (b > 0) pts.push([x0, ys[b] + fH(x0, ys[b])]); }
    return pts.flatMap(([x, y]) => [+((x - cx) * sx).toFixed(1), +((y - cy) * sy).toFixed(1)]);
  };
  const res = [];
  waves.forEach((wv, k) => {
    const ps = out.filter((p) => p.wave === k).sort((a, b) => a.key - b.key);
    ps.forEach((p, i) => {
      // первый кусок первой волны — блок из first_n соседних камней сразу: в первую секунду видно, что стена уходит
      const fn = k === 0 ? (pair.first_n ?? 1) : 1, j = Math.max(0, i - fn + 1), n = Math.max(1, ps.length - fn);
      const u = i < fn ? 0 : j / n;
      const t = wv.t0 + (wv.t1 - wv.t0) * Math.pow(u, 0.85);
      const poly = polyOf(p);
      res.push({ r: [+((p.x - cx) * sx).toFixed(1), +((p.y - cy) * sy).toFixed(1), +(p.w * sx).toFixed(1), +(p.h * sy).toFixed(1)], ...(poly ? { poly } : {}), t: +t.toFixed(3), wave: k,
        rot:+((R() - 0.5) * 34).toFixed(2), vx: +((R() - 0.5) * 140).toFixed(1), vy: +(-40 - R() * 90).toFixed(1) });
    });
  });
  return res.sort((a, b) => a.t - b.t);
}

/** Субтитры: годы и числа голос читает словами, на экране — цифрами (desc.digits: [["հազար ինը հարյուր երեսունվեց", "1936"], …]). */
export function digitTokens(words, digits = []) {
  const toks = [];
  for (let k = 0; k < words.length; ) {
    let hit = null;
    for (const [phrase, num] of digits) {
      const ph = splitWords(phrase).map(norm);
      if (ph.every((w, j) => words[k + j] && norm(words[k + j]) === w)) { hit = { n: ph.length, num }; break; }
    }
    if (hit) { const last = words[k + hit.n - 1], tail = (last.match(/[.,:;!?։՝՞…]+$/) || [''])[0]; toks.push({ k, n: hit.n, w: hit.num + tail }); k += hit.n; }
    else { toks.push({ k, n: 1, w: words[k] }); k++; }
  }
  return toks;
}

/** Индекс слова, с которого начинается план (plan.words — первые слова плана, как в тексте голоса). */
export function findStart(words, startWords, from = 0) {
  if (!startWords) return -1;
  const sw = splitWords(startWords).map(norm);
  for (let i = from; i <= words.length - sw.length; i++) if (sw.every((w, k) => norm(words[i + k]) === w)) return i;
  return -2;
}

function readVoiceWords(v) {
  const j = JSON.parse(fs.readFileSync(path.resolve(ROOT, v.words), 'utf8'));
  const arr = Array.isArray(j) ? j : j.words;
  return arr.map((x) => ({ w: x.w ?? x.word ?? x.text, s: +(x.s ?? x.start), e: +(x.e ?? x.end) }));
}

/** Кадрирование снимка под карточку. size — снимок целиком [w, h]; trim — полоса архива (доли); точки описания (at, path, match) — доли снимка целиком.
 *  Горизонтальный (и любой) снимок режется под вертикаль карточки вокруг focus (о чём говорит голос) или так, чтобы точка align.pt легла в align.at карточки;
 *  whole — снимок целиком на всю ширину окна (только если смысл в целом виде). Возвращает trim для kadr (доли снимка целиком), карточку и перевод точек. */
export function frameCard(p, align) {
  const L = LAYOUT, [Wd, Hd] = p.size || [1000, 1000], t = p.trim || [0, 0, 0, 0];
  const cardH = p.big ? L.card.hMax : L.card.h;   // big — снимок на всё окно (760 × 940), субтитры тогда внизу карточки
  const X0 = t[0] * Wd, X1 = Wd * (1 - t[2]), Y0 = t[1] * Hd, Y1 = Hd * (1 - t[3]), tw = X1 - X0, th = Y1 - Y0;
  const iw = L.card.x1 - L.card.x0 - 2 * L.mat;
  let ih, cw, ch, x, y;
  if (p.whole) { ih = Math.round((iw * th) / tw); cw = tw; ch = th; x = X0; y = Y0; }
  else {
    ih = cardH - 2 * L.mat;
    const a = iw / ih;
    if (tw / th > a) { ch = th; cw = th * a; } else { cw = tw; ch = tw / a; }
    let cx, cy;
    if (align) { cx = align.pt[0] * Wd - align.at[0] * cw; cy = align.pt[1] * Hd - align.at[1] * ch; }
    else { const f = p.focus || [(X0 + X1) / 2 / Wd, (Y0 + Y1) / 2 / Hd]; cx = f[0] * Wd - cw / 2; cy = f[1] * Hd - ch / 2; }
    x = Math.min(Math.max(cx, X0), X1 - cw); y = Math.min(Math.max(cy, Y0), Y1 - ch);
  }
  const rect = { x: L.card.x0 + L.mat, y: L.card.y1 - L.mat - ih, w: iw, h: ih };
  const toCard = (q) => [+((q[0] * Wd - x) / cw).toFixed(4), +((q[1] * Hd - y) / ch).toFixed(4)];
  const kadrTrim = [x / Wd, y / Hd, 1 - (x + cw) / Wd, 1 - (y + ch) / Hd].map((v) => +Math.max(0, v).toFixed(5));
  return { rect, kadrTrim, toCard, crop: [Math.round(x), Math.round(y), Math.round(cw), Math.round(ch)] };
}

/** Места мира: файлы places/<slug>.json → метры от первого места (+x восток, +y юг). */
export function worldPlaces(world) {
  // значение — файл места или {place, data}: data — свои данные карты (шире, чем у сцены «живая карта»)
  const keys = Object.keys(world?.places || {});
  const pl = keys.map((k) => { const v = world.places[k], f = typeof v === 'string' ? v : v.place;
    const j = JSON.parse(fs.readFileSync(path.resolve(ROOT, f), 'utf8')); return { key: k, ...j, data: (typeof v === 'object' && v.data) || j.data }; });
  if (!pl.length) return [];
  const lat0 = pl[0].lat, lon0 = pl[0].lon, KX = Math.cos((lat0 * Math.PI) / 180) * 111320, KY = 110540;
  // data_origin [lat, lon] — данные карты сняты вокруг другой точки (соседнее место): сдвиг данных к месту, в метрах
  return pl.map((p) => ({ key: p.key, slug: p.slug, label: p.label, r: p.site_radius_m ?? 50, data: p.data, post_credit: p.post_credit,
    x: +((p.lon - lon0) * KX).toFixed(1), y: +(-(p.lat - lat0) * KY).toFixed(1),
    ...(p.data_origin ? { dox: +((p.data_origin[1] - p.lon) * KX).toFixed(1), doy: +(-(p.data_origin[0] - p.lat) * KY).toFixed(1) } : {}) }));
}

/** Приём: окно сцены (как снимок big — 760 × 940 с паспарту, всё окно смысла) и обрез снимка под него (kadr --trim, --box). */
export function stageFrame(q, bad) {
  const f = frameCard({ size: q.size || [1000, 1000], trim: q.trim, focus: q.focus, big: true });
  q.stage = f.rect; q.kadrTrim = f.kadrTrim; q.crop = f.crop;
  const mapPts = (pts) => pts.map(f.toCard);
  if (q.kind === 'swap') {
    // граница «было — стало» идёт по контуру предмета (contour — доли снимка A целиком, ≥ 6 точек); B совмещается с A (align_pair)
    if (!q.pair?.src || !q.pair?.align) bad.push(`план ${q.id}: было — стало без второго снимка, совмещённого с первым (pair.src, pair.align)`);
    if ((q.contour?.length ?? 0) < 6) bad.push(`план ${q.id}: было — стало — контур предмета меньше 6 точек (граница пойдёт прямой шторкой)`);
    else q.contourC = mapPts(q.contour);
  }
  if (q.kind === 'quiet') {
    // живой предмет — настоящая съёмка в маленьком окне (box), кадр вокруг poi; окно и слова — в окне смысла
    const v = q.live || {};
    if (!v.src) bad.push(`план ${q.id}: тишина без живого предмета (live.src — настоящая съёмка)`);
    const box = v.box || [300, 380], [Wd, Hd] = v.size || [1920, 1080], z = v.zoom ?? 0.3;
    const ch = Hd * z, cw = ch * box[0] / box[1], poi = v.poi || [0.5, 0.5];
    const x = Math.min(Math.max(poi[0] * Wd - cw / 2, 0), Wd - cw), y = Math.min(Math.max(poi[1] * Hd - ch / 2, 0), Hd - ch);
    q.liveTrim = [x / Wd, y / Hd, 1 - (x + cw) / Wd, 1 - (y + ch) / Hd].map((u) => +Math.max(0, u).toFixed(5));
    q.liveBox = box;
  }
  if (q.kind === 'desk') {
    if (!(q.items?.length >= 2)) bad.push(`план ${q.id}: на столе меньше двух настоящих вещей (items)`);
    for (const it of q.items || []) if (!it.src) bad.push(`план ${q.id}: вещь на столе без снимка (src)`);
  }
  if (q.kind === 'grow' && !q.data) bad.push(`план ${q.id}: город растёт без данных OSM (data — karta/data/<slug>-years.json)`);
  const o = { x0: q.stage.x - LAYOUT.mat, x1: q.stage.x + q.stage.w + LAYOUT.mat, y0: q.stage.y - LAYOUT.mat, y1: q.stage.y + q.stage.h + LAYOUT.mat };
  if (o.x0 < WIN.x0 || o.x1 > WIN.x1 || o.y0 < WIN.y0 || o.y1 > WIN.y1) bad.push(`план ${q.id}: сцена приёма вне окна смысла`);
}

/** Приём во времени: вход на склейке (или с кадра 0), выход на следующей; внутри — движения по словам голоса. Звук — события plan.events. */
export function stageTime(q, i, { cin, cout, c0, dur, wordIn, events, bad }) {
  // under — прошлый план тоже приём: он уходит сверху и открывает этот, а этот под ним уже стоит целиком (карта в стыке не видна)
  const inn = { kind: q.kind, t0: +(i === 0 ? 0 : c0).toFixed(3), d: i === 0 ? 0 : cin?.dur ?? PR.inD, under: i > 0 && STAGE.has(cin?.fromKind) };
  const out = cout ? { kind: q.kind, t0: +(cout.at - cout.dur / 2).toFixed(3), d: cout.dur } : null;
  q.inn = inn; q.out = out;
  const ready = inn.t0 + inn.d, leave = out ? out.t0 : q.end;
  const at = (w, def, what) => { if (!w) return def; const t = wordIn(q, w); if (t == null) { bad.push(`план ${q.id}: ${what} — слово «${w}» не в этом плане`); return def; } return Math.max(t, ready); };
  const ev = (t, type, what) => events.push({ t: +t.toFixed(3), type, what: `${what} (${q.id})` });
  const pr = {};
  if (i > 0) ev(inn.t0, `${q.kind}_in`, `вход: ${q.kind}`);
  if (out) ev(out.t0, `${q.kind}_out`, `выход: ${q.kind}`);
  if (q.kind === 'depth') {
    // камера медленно проходит внутрь снимка: слои расходятся (дальний ×1,025, средний ×1,06, ближний ×1,12 от низа кадра), приехала — стоит
    pr.go = { t0: +at(q.go_on, ready + 0.15, 'проход внутрь').toFixed(3), d: q.go_d ?? PR.goD };
    if (pr.go.t0 + pr.go.d > leave + 0.01) bad.push(`план ${q.id}: проход внутрь не успевает встать до выхода (${(pr.go.t0 + pr.go.d).toFixed(2)} > ${leave.toFixed(2)})`);
    ev(pr.go.t0, 'depth_go', 'камера идёт внутрь снимка');
  }
  if (q.kind === 'swap') {
    pr.swap = { t0: +at(q.on, ready + 0.3, 'было — стало').toFixed(3), d: q.d ?? 1.4 };
    if (pr.swap.d < PR.swapD[0] || pr.swap.d > PR.swapD[1]) bad.push(`план ${q.id}: было — стало ${pr.swap.d} с — вне ${PR.swapD.join('–')}`);
    if (pr.swap.t0 + pr.swap.d + 0.5 > leave) bad.push(`план ${q.id}: «стало» стоит меньше 0,5 с до выхода`);
    ev(pr.swap.t0, 'swap', 'граница идёт по контуру');
  }
  if (q.kind === 'sketch') {
    pr.draw = { t0: +(ready + 0.05).toFixed(3), d: q.draw_d ?? PR.drawD };
    pr.fill = { t0: +at(q.fill_on, pr.draw.t0 + pr.draw.d * 0.85, 'линия становится снимком').toFixed(3), d: q.fill_d ?? PR.fillD };
    if (pr.fill.t0 + pr.fill.d + 0.4 > leave) bad.push(`план ${q.id}: снимок из линий стоит меньше 0,4 с до выхода`);
    ev(pr.draw.t0, 'sketch_draw', 'карандаш рисует контур снимка'); ev(pr.fill.t0, 'sketch_fill', 'линия становится фотографией');
  }
  if (q.kind === 'desk') {
    // вещи ложатся на стол по одной; камера («рука») переходит к вещи на её слове (on), стоит; выход — внутрь последней вещи
    pr.land = (q.items || []).map((_, k) => +(ready - 0.1 + k * 0.28).toFixed(3));
    // соседние вещи — разные звуки бумаги (тот же звук ближе 0,3 с рецепт снимает как кашу)
    pr.land.forEach((t, k) => ev(t + 0.32, k % 2 ? 'desk_land2' : 'desk_land', `на стол ложится ${q.items[k].type ?? 'снимок'}`));
    pr.look = [];
    (q.items || []).forEach((it, k) => { if (!it.on) return; const t = at(it.on, null, 'взгляд к вещи'); if (t != null) { pr.look.push({ k, t0: +t.toFixed(3), d: PR.deskMove }); ev(t, 'desk_move', `рука камеры к вещи ${k + 1}`); } });
    for (let k = 1; k < pr.look.length; k++) if (pr.look[k].t0 < pr.look[k - 1].t0 + PR.deskMove + 0.5) bad.push(`план ${q.id}: взгляд к вещи ${pr.look[k].k + 1} раньше, чем встал у прошлой (стоит < 0,5 с)`);
    if (pr.land.length && pr.look[0] && pr.look[0].t0 < pr.land[pr.land.length - 1] + 0.45) bad.push(`план ${q.id}: камера уходит к вещи раньше, чем легла последняя`);
  }
  if (q.kind === 'grow') {
    pr.count = { t0: +at(q.on, ready + 0.5, 'счёт лет').toFixed(3), d: q.d ?? PR.growD, from: q.years?.[0] ?? 1600, to: q.years?.[1] ?? 2026 };
    if (pr.count.t0 + pr.count.d + 0.4 > leave) bad.push(`план ${q.id}: счёт лет не встаёт до выхода`);
    ev(ready - 0.3, 'grow_draw', 'квартал рисуется бледно'); ev(pr.count.t0, 'grow_count', `годы ${pr.count.from} → ${pr.count.to}`);
  }
  if (q.kind === 'quiet') {
    pr.open = { t0: +(ready + 0.1).toFixed(3), d: 0.7 };
    ev(pr.open.t0, 'quiet_open', 'окно живого предмета открывается');
  }
  q.pr = pr;
}

/** Главное: описание → план. */
export function buildPlan(desc, opts = {}) {
  const bad = [], warn = [];
  // текст голоса: voice.text, text или text_file (одним куском; строки файла — фразы для субтитров литературного варианта)
  const text = (desc.voice?.text ?? desc.text ?? (desc.text_file ? fs.readFileSync(path.resolve(ROOT, desc.text_file), 'utf8') : '')).trim();
  const words = splitWords(text);
  const lineOf = [];
  text.split(/\n+/).filter((l) => l.trim()).forEach((l, li) => splitWords(l).forEach(() => lineOf.push(li)));
  const P = desc.plans;
  if (!P?.length) throw new Error('нет plans');
  if (P[P.length - 1].kind !== 'final') bad.push('последний план — не final (девиз и chka.am)');
  // 1) где в тексте начинается каждый план
  let from = 0;
  // after — план начинается, когда договорены эти слова (конец мысли + gap): так встаёт линия времени между мыслями
  const afterIdx = P.map(() => -1);
  const startIdx = P.map((p, i) => {
    if (!p.meaning) bad.push(`план ${i + 1} (${p.id}): нет смысла в одну строку (meaning)`);
    if (p.kind !== 'final' && !p.words && !p.after) bad.push(`план ${i + 1} (${p.id}): нет слов голоса, на которых он начинается (words или after)`);
    if (p.after) {
      const k = findStart(words, p.after, from);
      if (k < 0) { bad.push(`план ${i + 1} (${p.id}): слова after «${p.after}» не найдены после прошлого плана`); return -1; }
      afterIdx[i] = k + splitWords(p.after).length - 1; from = afterIdx[i] + 1;
      return -1;
    }
    if (!p.words) return -1;
    const k = findStart(words, p.words, from);
    if (k < 0) { bad.push(`план ${i + 1} (${p.id}): слова «${p.words}» не найдены в тексте голоса после прошлого плана`); return -1; }
    from = k + 1;
    return k;
  });
  // 2) время слов: с голосом — из words.json; без голоса — темп чтения внутри плана (dur плана задан)
  const wt = [], voiceGaps = [];
  let starts = [];
  if (desc.voice?.file) {
    const vw = readVoiceWords(desc.voice);
    if (vw.length !== words.length) bad.push(`слов в words.json ${vw.length}, в тексте ${words.length} — не тот дубль`);
    vw.forEach((x, i) => (wt[i] = { w: words[i] ?? x.w, s: x.s, e: x.e }));
    // тишина в голос (voice.gaps: [{after, sec}]): дубль не перезаписывается — рецепт звука вставляет sec тишины в паузу после слов after,
    // время слов после неё сдвигается; разрез — середина паузы между словами
    for (const g of desc.voice.gaps || []) {
      const k = findStart(words, g.after), n = splitWords(g.after).length, last = k + n - 1;
      if (k < 0 || !wt[last + 1]) { bad.push(`тишина в голос: слова «${g.after}» не найдены или после них ничего нет`); continue; }
      const cut = +((wt[last].e + wt[last + 1].s) / 2).toFixed(3);
      for (let j = last + 1; j < wt.length; j++) wt[j] = { ...wt[j], s: +(wt[j].s + g.sec).toFixed(3), e: +(wt[j].e + g.sec).toFixed(3) };
      // рецепт звука вставляет тишину во время ДУБЛЯ (с конца к началу): разрез — без прошлых вставок раньше него
      const before = voiceGaps.reduce((a, [c, s]) => a + (c < cut ? s : 0), 0);
      voiceGaps.push([+(cut - before).toFixed(3), g.sec]);
    }
    starts = P.map((p, i) => (i === 0 ? 0 : startIdx[i] >= 0 ? Math.max(0, wt[startIdx[i]].s - (p.lead ?? desc.lead ?? 0.12)) : afterIdx[i] >= 0 ? wt[afterIdx[i]].e + (p.gap ?? 0.25) : null));
    starts = starts.map((s) => (s == null ? (wt.length ? wt[wt.length - 1].e + (desc.tail ?? 0.5) : 0) : s));
  } else if (desc.pace?.cps) {
    // без голоса, но как с голосом: время слов — темп чтения (знаков в секунду), паузы по знакам; планы начинаются на своих словах.
    // Придёт голос — words.json того же текста заменит только это время (планы, переходы, субтитры считаются так же).
    const { cps, start = 0.3, comma = 0.18, sentence = 0.55, dots = 0.45 } = desc.pace;
    let tt = start;
    words.forEach((w, k) => {
      const d = w.replace(/[«»"“”.,:;!?։՝՞՛—–…-]/g, '').length / cps;
      wt[k] = { w, s: +tt.toFixed(3), e: +(tt + d).toFixed(3) };
      tt += d + 1 / cps + (/…$/.test(w) ? dots : /[։.!?՞]$/.test(w) ? sentence : /[,՝:;—]$/.test(w) ? comma : 0);
    });
    const lead = desc.lead ?? 0.12;
    starts = P.map((p, i) => (i === 0 ? 0 : startIdx[i] >= 0 ? Math.max(0, wt[startIdx[i]].s - (p.lead ?? lead)) : afterIdx[i] >= 0 ? wt[afterIdx[i]].e + (p.gap ?? 0.25) : null));
    starts = starts.map((s) => (s == null ? wt[wt.length - 1].e + (desc.tail ?? 0.5) : s));
  } else {
    let t = 0;
    starts = P.map((p) => { const s = t; t += +p.dur || 0; return s; });
    const pace = { word: 0.3, first: 0.35, ...(desc.pace || {}) };
    P.forEach((p, i) => {
      if (startIdx[i] < 0) return;
      const next = startIdx.slice(i + 1).find((k) => k >= 0) ?? words.length;
      let tt = starts[i] + (i === 0 ? pace.first : pace.first);
      for (let k = startIdx[i]; k < next; k++) { const d = pace.word + 0.04 * Math.max(0, words[k].length - 6); wt[k] = { w: words[k], s: tt, e: tt + d * 0.9 }; tt += d; }
      if (tt > starts[i] + (+p.dur) + 0.2) warn.push(`план ${p.id}: слова не успевают за ${p.dur} с без голоса`);
    });
  }
  const dur = starts[starts.length - 1] + (+P[P.length - 1].dur || 2.2);
  // 3) переходы по парам студии (pairs.json); «до → сегодня» одного места — совпадение точки (ink: раскрытие от предмета)
  const cuts = [];
  for (let i = 1; i < P.length; i++) {
    const a = P[i - 1], b = P[i];
    const base = transitionFor(KIND[a.kind], KIND[b.kind]);
    const tr = { ...base, ...((STAGE.has(a.kind) || STAGE.has(b.kind)) ? { dur: PR.cutD, why: `стык приёма: выход ${a.kind}, вход ${b.kind}` } : {}), ...(b.trans || {}) };
    if (b.match && a.match) { tr.kind = 'ink'; tr.match = true; tr.dur = b.trans?.dur ?? PAIRS.kinds.ink.dur; tr.why = 'до → сегодня одного места: раскрытие от предмета'; }
    cuts.push({ at: +starts[i].toFixed(3), from: a.id, to: b.id, fromType: KIND[a.kind], toType: KIND[b.kind], fromKind: a.kind, ...tr });
  }
  bad.push(...checkPlan(cuts));
  // 4) мир: места и у каждого плана — своё место (по умолчанию — место прошлого плана)
  const places = opts.places ?? worldPlaces(desc.world);
  const byKey = Object.fromEntries(places.map((p) => [p.key, p]));
  let curPlace = null;
  const plans = P.map((p, i) => {
    const q = { ...p, i, start: +starts[i].toFixed(3), end: +(i + 1 < P.length ? starts[i + 1] : dur).toFixed(3) };
    if (afterIdx[i] >= 0) {
      // новый кусок — только когда прошлая фраза договорена и есть пауза (задание 23.12): after кончается точкой мысли, до следующего слова ≥ 0,3 с
      const k = afterIdx[i], nx = wt[k + 1];
      if (!/[։.!?՞…]$/.test(words[k])) bad.push(`план ${p.id}: after «${p.after}» — не конец мысли (нет точки)`);
      if (nx && wt[k] && nx.s - wt[k].e < 0.3) bad.push(`план ${p.id}: после «${p.after}» пауза ${(nx.s - wt[k].e).toFixed(2)} с — меньше 0,3`);
    }
    if (p.kind !== 'final') {
      if (p.place && !byKey[p.place]) bad.push(`план ${p.id}: места «${p.place}» нет в world.places`);
      curPlace = p.place ?? curPlace;
      q.place = curPlace;
      if (!curPlace && places.length) bad.push(`план ${p.id}: не сказано, где он на карте (place)`);
    }
    return q;
  });
  // 5) карточки: крупно, на всю ширину окна; при совпадении точки второй снимок режется так, чтобы точка легла туда же
  plans.forEach((q, i) => {
    if (q.kind === 'draw') {
      // чертёж: карточка на всё окно (как снимок big), бумага карточки; точка совпадения — та же, что у следующего снимка (ставится ниже)
      const f = frameCard({ size: [1000, 1000], big: true });
      q.big = true; q.rect = f.rect;
      const o = { x0: q.rect.x - LAYOUT.mat, x1: q.rect.x + q.rect.w + LAYOUT.mat, y0: q.rect.y - LAYOUT.mat, y1: q.rect.y + q.rect.h + LAYOUT.mat };
      if (o.x0 < WIN.x0 || o.x1 > WIN.x1 || o.y0 < WIN.y0 || o.y1 > WIN.y1) bad.push(`план ${q.id}: чертёж вне окна смысла`);
      return;
    }
    if (STAGE.has(q.kind)) { stageFrame(q, bad); return; }
    if (!(q.kind === 'photo' || (q.kind === 'video' && !q.full))) return;
    if (q.same_as) {
      // тот же кадр, что у плана same_as (layer b — второй снимок пары, уже совмещённый): обрез и карточка те же
      const o = plans.find((x) => x.id === q.same_as);
      if (!o?.rect) { bad.push(`план ${q.id}: same_as «${q.same_as}» — нет такого плана раньше`); return; }
      q.size = o.size; q.big = o.big;
    }
    const prev = plans[i - 1];
    const align = !q.same_as && q.match && prev?.match && prev.matchC && prev.place === q.place && !q.whole ? { pt: q.match, at: prev.matchC } : null;
    const o = q.same_as && plans.find((x) => x.id === q.same_as);
    // same_as — тот же кадр (обрез и карточка) плана same_as; точки плана — доли того же снимка целиком
    const f = o ? { rect: o.rect, kadrTrim: o.kadrTrim, crop: o.crop, toCard: (pt) => [+((pt[0] * o.size[0] - o.crop[0]) / o.crop[2]).toFixed(4), +((pt[1] * o.size[1] - o.crop[1]) / o.crop[3]).toFixed(4)] }
      : frameCard(q, align);
    q.rect = f.rect; q.kadrTrim = f.kadrTrim; q.crop = f.crop;
    const mapMove = (m) => m && { ...m, ...(m.at ? { at: f.toCard(m.at) } : {}), ...(m.path ? { path: m.path.map(f.toCard) } : {}),
      ...(m.ray ? { ray: { ...m.ray, from: f.toCard(m.ray.from), to: f.toCard(m.ray.to) } } : {}),
      ...(m.lines ? { lines: m.lines.map(([x0, y0, x1, y1]) => [...f.toCard([x0, y0]), ...f.toCard([x1, y1])]) } : {}) };
    q.move = mapMove(q.move); if (q.move2) q.move2 = mapMove(q.move2);
    // деталь: короткий наезд на часть того же снимка (окно, рабочие, снег) — приехал, стоит, обратно к целому
    if (q.zoom) q.zoomCard = q.zoom.map((z) => ({ ...z, at: f.toCard(z.at) }));
    if (q.pair && !q.same_as) {
      // главный кадр: два снимка одной точки (A — до, B — во время сноса), B совмещён в кадр A (tools/align_pair.py); обрез один на оба
      const wordT = (w) => { const k = findStart(words, w); return k >= 0 && wt[k] ? wt[k].s : null; };
      const pr = q.pair, waves = (pr.waves || []).map((wv) => ({ t0: wv.t0 ?? wordT(wv.on), t1: wordT(wv.until) ?? (wv.t0 ?? 0) + 2 }));
      if (waves.some((wv) => wv.t0 == null || wv.t1 == null || wv.t1 <= wv.t0)) bad.push(`план ${q.id}: волны разбора — слова не найдены или конец раньше начала`);
      const toC = (pt) => [+((pt[0] - f.crop[0]) * q.rect.w / f.crop[2]).toFixed(1), +((pt[1] - f.crop[1]) * q.rect.h / f.crop[3]).toFixed(1)];
      q.razbor = { pieces: razborPieces(pr, f.crop, q.rect, waves), big: pr.big.map(toC), small: pr.small.map(toC),
        outside: pr.sky ? [pr.sky.t0, pr.sky.t0 + (pr.sky.d ?? 0.8)] : [waves[0].t0 + 1.0, waves[waves.length - 1].t1], smallSwap: [wordT(pr.small_on) ?? waves[waves.length - 1].t1, pr.small_dur ?? 0.7] };
      if (q.razbor.pieces.length < 30) bad.push(`план ${q.id}: кусков разбора ${q.razbor.pieces.length} — мало (стены не уходят кусками)`);
      // небо и края вне силуэта меняются один раз и мягко (≤ 1,2 с) и раньше, чем уходит верхний ряд (иначе ступеньки неба по кровле)
      if (pr.sky && (pr.sky.d ?? 0.8) > 1.2) bad.push(`план ${q.id}: небо меняется дольше 1,2 с (двойные ветки)`);
      if (pr.sky && pr.sky.t0 + (pr.sky.d ?? 0.8) > q.razbor.pieces.filter((pc) => pc.r[1] < q.rect.h * 0.35).map((pc) => pc.t).sort((x, y) => x - y)[(pr.first_n ?? 1)] + 0.3)
        bad.push(`план ${q.id}: небо ещё не сменилось, а верхние куски уже уходят (ступеньки)`);
      if (waves[0].t0 > 1.0) bad.push(`план ${q.id}: первый кусок стены уходит позже первой секунды (${waves[0].t0} с)`);
    }
    if (q.match) q.matchC = f.toCard(q.match);
    if (align) {
      const pa = [prev.rect.x + prev.matchC[0] * prev.rect.w, prev.rect.y + prev.matchC[1] * prev.rect.h];
      const pb = [q.rect.x + q.matchC[0] * q.rect.w, q.rect.y + q.matchC[1] * q.rect.h];
      q.matchMiss = Math.round(Math.hypot(pa[0] - pb[0], pa[1] - pb[1]));
      if (q.matchMiss > 40) warn.push(`план ${q.id}: точка совпадает с промахом ${q.matchMiss} px (снимок упёрся в край)`);
    }
    const outerH = q.rect.h + 2 * LAYOUT.mat, outerW = q.rect.w + 2 * LAYOUT.mat;
    const r = { x0: q.rect.x - LAYOUT.mat, x1: q.rect.x + q.rect.w + LAYOUT.mat, y0: q.rect.y - LAYOUT.mat, y1: q.rect.y + q.rect.h + LAYOUT.mat };
    if (r.x0 < WIN.x0 || r.x1 > WIN.x1 || r.y0 < WIN.y0 || r.y1 > WIN.y1) bad.push(`план ${q.id}: карточка вне окна смысла ${JSON.stringify(r)}`);
    if (outerW !== WIN.x1 - WIN.x0) bad.push(`план ${q.id}: карточка ${outerW} px — не на всю ширину окна`);
    if (!q.whole && (outerH < LAYOUT.card.hMin || outerH > LAYOUT.card.hMax)) bad.push(`план ${q.id}: высота карточки ${outerH} вне ${LAYOUT.card.hMin}–${LAYOUT.card.hMax}`);
    if (q.whole && outerH > LAYOUT.card.hMax) bad.push(`план ${q.id}: снимок целиком выше окна (${outerH} px) — резать под вертикаль (focus)`);
  });
  // чертёж → снимок той же точки: контур маленькой с чертежа перетекает в контур маленькой на снимке (обводка следующего плана), раскрытие от неё
  plans.forEach((q, i) => {
    if (q.kind !== 'draw' || !q.match) return;
    const n = plans[i + 1];
    if (!n?.matchC || JSON.stringify(n.rect) !== JSON.stringify(q.rect)) { bad.push(`план ${q.id}: чертёж с совпадением — следующий план не снимок с той же карточкой и точкой (match)`); return; }
    q.matchC = n.matchC;
    if (n.move?.type === 'outline' && n.move.path?.length >= 6) q.morphPath = n.move.path;
    else bad.push(`план ${q.id}: контуру маленькой не во что перетечь — у следующего плана нет обводки`);
  });
  for (const q of plans) {
    const m = q.move;
    for (const mm of [m, q.move2]) if (mm && !['light', 'outline', 'push', 'lines', 'melt', 'plaster'].includes(mm.type)) bad.push(`план ${q.id}: движение «${mm.type}» — только light / outline / push / lines / melt / plaster`);
    // plaster — штукатурка настоящей съёмки (src) закрывает предмет по контуру path слева направо, как шпатель
    for (const mm of [m, q.move2]) if (mm?.type === 'plaster' && (!mm.src || (mm.path?.length ?? 0) < 6)) bad.push(`план ${q.id}: штукатурка — нет съёмки (src) или контура (path ≥ 6 точек)`);
    if (m?.type === 'melt' && (m.path?.length ?? 0) < 6) bad.push(`план ${q.id}: таяние — контур того, что остаётся, меньше 6 точек`);
    if (m?.type === 'lines' && !(m.lines?.length >= 1)) bad.push(`план ${q.id}: свет по строкам — нет строк (lines)`);
    if (m?.type === 'push' && (m.zoom ?? 1.3) > 1.45) bad.push(`план ${q.id}: подъезд ×${m.zoom} — больше ×1,45 (снимок рассыпается)`);
    if (m?.type === 'outline' && (m.path?.length ?? 0) < 6) bad.push(`план ${q.id}: обводка — меньше 6 точек по краю предмета (линия пойдёт мимо)`);
  }
  // 6) камера, карточки, метки по времени (мир один: следующий план начинается с того же места)
  // слово внутри плана (то же слово раньше в тексте — не его)
  const wordIn = (q, w) => { const from = Math.max(0, wt.findIndex((x) => x && x.s >= q.start - 0.2)), k = findStart(words, w, from); return k >= 0 && wt[k] && wt[k].s < q.end ? wt[k].s : null; };
  const Wd = desc.world || {};
  const look = { s: Wd.s ?? 1.35, b: Wd.bearing ?? -12, tilt: Wd.tilt ?? 46 };
  const st = { s: Wd.start?.s ?? 0.5, fly: Wd.start?.fly ?? 0.8, b: Wd.start?.bearing ?? 6, tilt: Wd.start?.tilt ?? 34 };
  const P0 = byKey[plans[0].place] || { x: 0, y: 0 };
  const cam = { init: { x: P0.x, y: P0.y, s: st.s, b: st.b, tilt: st.tilt }, keys: [{ t0: 0, t1: st.fly, to: { x: P0.x, y: P0.y, ...look } }] };
  // холодный старт (снимок с кадра 0): город не рисуется и камера не летит — их звуков нет, первым звучит само место
  const cold = !!plans[0].cold || STAGE.has(plans[0].kind);   // приём первым — стоит с кадра 0, без подлёта
  const events = cold ? [] : [{ t: 0.02, type: 'city', what: 'город рисуется от места' }, { t: 0.05, type: 'fly', what: `подлёт к ${P0.key ?? 'месту'}` }];
  const pins = [], rings = [], pinHide = [];
  const arrive = (key, t) => {
    if (!key) return;
    if (!rings.some((r) => r.place === key)) rings.push({ place: key, t: +(Math.max(0, t - 0.6)).toFixed(3) });
    if (!pins.some((p) => p.place === key)) { pins.push({ place: key, t: +t.toFixed(3) }); if (!(cold && t < 0.5)) events.push({ t, type: 'pin', what: `метка ${key}` }); }
  };
  let camPlace = plans[0].place, camPos = { x: P0.x, y: P0.y, ...look };
  arrive(camPlace, st.fly - 0.25);
  const RISE = 0.45, FOLD = 0.35;
  plans.forEach((q, i) => {
    const cin = cuts[i - 1], cout = cuts[i];
    const c0 = cin ? cin.at - cin.dur / 2 : 0;
    // stay — карточка встаёт из метки там, где камера уже стоит (после нырка карты к углу улиц камера не возвращается)
    const moved = i > 0 && q.place && !q.stay && (q.place !== camPlace || (q.kind === 'map' && q.cam));
    let arrival = i === 0 ? st.fly : c0;
    if (q.kind === 'final') {
      // финал: камера поднимается и показывает все места ролика сразу; девиз — на плашке поверх города
      const vis = places.filter((p) => pins.some((x) => x.place === p.key));
      if (vis.length) {
        const xs = vis.map((p) => p.x), ys = vis.map((p) => p.y);
        const d = Math.max(1, Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)));
        const to = { x: (Math.max(...xs) + Math.min(...xs)) / 2, y: (Math.max(...ys) + Math.min(...ys)) / 2, s: Math.min(look.s / 2, (Wd.final_px ?? 640) / d), b: look.b, tilt: look.tilt - 6 };
        const t0 = c0 + FOLD * 0.6;
        cam.keys.push({ t0, t1: t0 + (q.fly ?? 1.1), to }); camPos = to;
        events.push({ t: t0, type: 'fly', what: 'камера поднимается: все места ролика' });
      }
      q.plate = { t0: +(c0 + 0.1).toFixed(3) };
      return;
    }
    if (moved) {
      const pl = byKey[q.place];
      if (!pl) return;
      const t0 = c0 + (plans[i - 1].kind === 'map' ? 0 : FOLD * 0.6), F = q.fly ?? (q.kind === 'map' ? 1.35 : 1.0);
      // карта на том же месте: камера опускается ближе (q.cam — s, tilt, bearing, сдвиг dx/dy в метрах); следующий план — обратно к виду места
      const to = { x: pl.x + (q.cam?.dx ?? 0), y: pl.y + (q.cam?.dy ?? 0), ...look, ...(q.cam?.s ? { s: q.cam.s } : {}), ...(q.cam?.tilt ? { tilt: q.cam.tilt } : {}), ...(q.cam?.bearing != null ? { b: q.cam.bearing } : {}) };
      const d = Math.hypot(pl.x - camPos.x, pl.y - camPos.y);
      cam.keys.push({ t0, t1: t0 + F, to, fit: d > 300 ? 760 / d : undefined });
      events.push({ t: t0 - 0.1, type: 'fly', what: `перелёт к ${q.place}` });
      camPos = to; camPlace = q.place; arrival = t0 + F;
      arrive(q.place, arrival - 0.15);
      if (q.cam) camPlace = `${q.place}@cam`;   // следующий план того же места вернёт камеру к обычному виду
    }
    q.arrival = +arrival.toFixed(3);
    if (STAGE.has(q.kind)) { stageTime(q, i, { cin, cout, c0, dur, wordIn, events, bad }); return; }
    if (q.kind === 'line') {
      // линия времени между мыслями: карточка опустилась в метку — голова линии идёт к году (0,5–0,7 с), год встаёт; первый раз линия
      // сначала рисуется до rewind_from и отматывается назад. Вид (view — годы по краям поля) у каждого раза свой: по-разному близко
      const prevLine = [...plans.slice(0, i)].reverse().find((x) => x.kind === 'line');
      const t0 = c0 + (plans[i - 1]?.rect ? FOLD * 0.7 : 0.1);
      const from = prevLine?.tl.year ?? q.rewind_from;
      if (from == null) bad.push(`план ${q.id}: первой линии времени не сказано, откуда она идёт (rewind_from)`);
      const base = prevLine ? 0 : TL.base;   // первый раз: ось рисуется слева направо до года, где мы сейчас
      const tm = t0 + base + (prevLine ? 0 : 0.25);
      q.tl = { t0: +t0.toFixed(3), base, tm: +tm.toFixed(3), d: TL.move, from, year: q.year, label: q.label ?? String(q.year), view: q.view, prevView: prevLine?.tl.view ?? q.view, first: !prevLine };
      if (!(q.view?.length === 2 && q.view[1] > q.view[0])) bad.push(`план ${q.id}: у линии времени нет вида (view: [год слева, год справа])`);
      if (prevLine && Math.abs(Math.log((q.view[1] - q.view[0]) / (prevLine.view[1] - prevLine.view[0]))) < 0.15) bad.push(`план ${q.id}: линия времени так же близко, как в прошлый раз (каждый раз по-разному)`);
      if (q.quake) {
        const tq = wordIn(q, q.quake);
        if (tq == null) bad.push(`план ${q.id}: землетрясение — слово «${q.quake}» не в этом плане`);
        else { q.tl.quake = +tq.toFixed(3); events.push({ t: tq, type: 'quake', what: `землетрясение ${q.year}: линия вздрагивает, карта качнулась` }); }
      }
      if (q.span) {
        // скобка под линией между прошлым годом и этим, подпись — сколько прошло («400 տարի»), на слове
        const tsp = wordIn(q, q.span.on);
        if (tsp == null || tsp < tm + TL.move) bad.push(`план ${q.id}: скобка «${q.span.text}» — слово «${q.span.on}» не в плане или раньше, чем встал год`);
        else { q.tl.span = { t0: +tsp.toFixed(3), text: q.span.text }; events.push({ t: tsp, type: 'span', what: `под линией: ${q.span.text}` }); }
      }
      events.push({ t: t0, type: prevLine ? 'tl_move' : 'tl_draw', what: `линия времени ${from} → ${q.year}` });
      events.push({ t: tm + TL.move, type: 'tl_year', what: `год встаёт: ${q.tl.label}` });
      return;
    }
    if (q.kind === 'map') {
      if (!moved && i > 0) warn.push(`план ${q.id}: карта на том же месте — камере некуда лететь`);
      if (q.text) q.labelText = q.text;   // своё название и подпись на карте (место то же, смысл другой)
      // название уходит раньше, чем из метки встаёт карточка (не наслаиваются)
      // label_on / sub_on — название и подпись встают на своих словах; label_hold — название стоит, пока из метки не встанет карточка
      const tl = q.label_on ? wordIn(q, q.label_on) : null, ts = q.sub_on ? wordIn(q, q.sub_on) : null;
      if (q.label_on && tl == null) bad.push(`план ${q.id}: название — слово «${q.label_on}» не в этом плане`);
      if (q.sub_on && ts == null) bad.push(`план ${q.id}: подпись — слово «${q.sub_on}» не в этом плане`);
      const lt0 = Math.max(arrival + 0.3, tl ?? 0);
      q.label = { t0: +lt0.toFixed(3), t1: +((cout ? cout.at - cout.dur / 2 : dur) + (q.label_hold ? 0.3 : -0.3)).toFixed(3), ...(ts != null ? { sub: +Math.max(lt0 + 0.3, ts).toFixed(3) } : {}) };
      events.push({ t: lt0, type: 'label', what: `название ${q.place}` });
      if (ts != null) events.push({ t: q.label.sub, type: 'sub', what: `подпись на карте ${q.id}` });
      if (q.cam2) {
        // ещё ближе на слове (cam2: {on, s, tilt}) — «во дворе института»: сменилась крупность, камера встала
        const tc = wordIn(q, q.cam2.on);
        if (tc == null) bad.push(`план ${q.id}: камера ближе — слово «${q.cam2.on}» не в этом плане`);
        else {
          const to = { ...camPos, ...(q.cam2.s ? { s: q.cam2.s } : {}), ...(q.cam2.tilt ? { tilt: q.cam2.tilt } : {}) };
          cam.keys.push({ t0: tc, t1: tc + (q.cam2.fly ?? 0.9), to }); camPos = to;
          events.push({ t: tc, type: 'fly', what: `камера ближе (${q.id})` });
        }
      }
      if (q.hide_pin) {
        // «маленькая снова прячется» — метка уходит в карту на слове и встаёт, когда кончается план
        const th = wordIn(q, q.hide_pin);
        if (th == null) bad.push(`план ${q.id}: метка прячется — слово «${q.hide_pin}» не в этом плане`);
        else { pinHide.push({ place: q.place, t0: +th.toFixed(3), t1: +q.end.toFixed(3) }); events.push({ t: th, type: 'pin_hide', what: `метка прячется ${q.id}` }); }
      }
      return;
    }
    // карточка или съёмка: вход и уход
    let inn;
    if (i === 0 && q.cold) inn = { kind: 'cold', t0: 0, d: 0 };   // с кадра 0 — снимок уже стоит (первая мысль без подлёта)
    else if (q.full) inn = { kind: 'push', t0: c0, d: cin?.dur ?? RISE };
    else if (cin?.match) inn = { kind: 'reveal', t0: c0, d: cin.dur };
    else if (moved || i === 0) inn = { kind: 'rise', t0: arrival + (i === 0 ? 0.0 : 0.15), d: RISE };
    else inn = { kind: 'rise', t0: c0 + (plans[i - 1].rect ? FOLD * 0.5 : 0), d: RISE };
    // после линии времени карточка встаёт, когда год уже встал (линия не перебивается)
    const pl = plans[i - 1];
    if (pl?.tl && inn.kind === 'rise') inn.t0 = Math.max(inn.t0, pl.tl.tm + pl.tl.d + 0.15);
    let out = null;
    if (cout) {
      const n = plans[i + 1], c1 = cout.at - cout.dur / 2;
      if (q.full) out = { kind: 'push', t0: c1, d: cout.dur };
      else if (cout.match && n?.match) out = { kind: 'covered', t0: c1, d: cout.dur };
      else out = { kind: 'fold', t0: c1, d: FOLD };
    }
    q.inn = { ...inn, t0: +inn.t0.toFixed(3) }; q.out = out && { ...out, t0: +out.t0.toFixed(3) };
    if (q.kind === 'draw') {
      // чертёж (п. Б): маленькая рисуется линиями, размеры; на слове grow_on вокруг неё вырастает большая (вид отъезжает), её размеры;
      // в конце (перед раскрытием снимка) контур маленькой перетекает в контур маленькой на снимке, остальное уходит
      const ready = q.inn.t0 + q.inn.d, tg = q.grow_on ? wordIn(q, q.grow_on) : null;
      if (q.grow_on && tg == null) bad.push(`план ${q.id}: чертёж — слово «${q.grow_on}» не в этом плане`);
      // start_big — тот же чертёж сразу целиком: зал, внутри маленькая (hidden — за штукатуркой: пунктир, без света)
      const tBig = q.start_big ? q.inn.t0 - 3 : tg == null ? null : Math.max(tg, ready + 0.05);
      const morph = q.morphPath && q.out ? { t0: +(q.out.t0 - DRAW.morph).toFixed(3), d: DRAW.morph, path: q.morphPath } : null;
      // daynight — счёт лет: свет обходит план по кругу (день → ночь → день), turns оборотов за dur с от слова on
      let dn = null;
      if (q.daynight) {
        const tn = wordIn(q, q.daynight.on);
        if (tn == null) bad.push(`план ${q.id}: день и ночь — слово «${q.daynight.on}» не в этом плане`);
        else { dn = { t0: +tn.toFixed(3), d: q.daynight.dur ?? 1.8, turns: q.daynight.turns ?? 3 }; events.push({ t: tn, type: 'daynight', what: `чертёж: день и ночь обходят план (${q.id})` }); }
        if (dn && dn.d / dn.turns < 0.45) bad.push(`план ${q.id}: день и ночь быстрее 0,45 с на круг — мелькание`);
      }
      q.drawing = { ...DRAW, start_big: !!q.start_big, hidden: !!q.hidden_small, dn, ready: +ready.toFixed(3), tBig: tBig == null ? null : +tBig.toFixed(3), morph };
      if (q.start_big) { const leave = morph ? morph.t0 : q.out ? q.out.t0 : q.end; if (leave - ready < 0.6) bad.push(`план ${q.id}: чертёж стоит меньше 0,6 с`); }
      else {
      const done = tBig != null ? tBig + Math.max(DRAW.zoom, 0.1 + DRAW.grow) + 0.4 : ready + 1.0;   // всё нарисовано и размеры стоят
      const leave = morph ? morph.t0 : q.out ? q.out.t0 : q.end;
      if (leave - done < 0.6) bad.push(`план ${q.id}: чертёж стоит готовым меньше 0,6 с (${(leave - done).toFixed(2)} с) — размеры не прочитать`);
      if (tBig == null) events.push({ t: ready + 0.05, type: 'draw_line', what: `чертёж: маленькая рисуется (${q.id})` }, { t: ready + 0.75, type: 'draw_dim', what: `чертёж: размеры маленькой` });
      else events.push({ t: tBig, type: 'draw_line', what: `чертёж: вокруг вырастает большая (${q.id})` }, { t: tBig + 0.1 + DRAW.grow - 0.15, type: 'draw_dim', what: `чертёж: размеры зала` });
      if (morph) events.push({ t: morph.t0, type: 'draw_morph', what: `чертёж: контур маленькой ложится на снимок` });
      }
    }
    events.push({ t: q.inn.t0, type: q.inn.kind, what: `${q.inn.kind} ${q.id}` });
    if (out && out.kind !== 'covered') events.push({ t: out.t0, type: out.kind === 'push' ? 'push' : 'fold', what: `${out.kind} ${q.id}` });
  });
  // линия времени: не больше пяти раз, назад — один раз; год встаёт раньше, чем из метки поднимается следующая карточка
  const lines = plans.filter((q) => q.tl);
  if (lines.length > 5) bad.push(`линия времени ${lines.length} раз — больше пяти (мельтешение)`);
  if (lines.filter((q) => q.tl.year < q.tl.from).length > 1) bad.push('линия времени отматывается назад больше одного раза');
  for (const q of lines) {
    const n = plans[q.i + 1], land = q.tl.tm + q.tl.d;
    if (n?.inn && n.inn.t0 < land + 0.15) bad.push(`план ${q.id}: следующая карточка встаёт (${n.inn.t0}) раньше, чем встал год ${q.tl.label} (${land.toFixed(2)})`);
    if (q.tl.d < 0.5 || q.tl.d > 0.7) bad.push(`план ${q.id}: линия идёт ${q.tl.d} с — вне 0,5–0,7`);
  }
  // 6б) ярлык на карточке: год или счёт лет (from → to на слове on — слово ищется внутри плана); appear_on — ярлык встаёт только к счёту
  for (const q of plans) {
    if (!q.tag || !q.inn) continue;
    q.tag = { ...q.tag, t0: +(q.inn.t0 + q.inn.d + (q.inn.kind === 'cold' ? 0.12 : 0.15)).toFixed(3) };
    if (q.tag.from != null) {
      const t = wordIn(q, q.tag.on); if (t == null) bad.push(`план ${q.id}: счёт — слово «${q.tag.on}» не найдено в плане`);
      q.tag.ton = +(t ?? q.tag.t0 + 0.5).toFixed(3); q.tag.dur = q.tag.dur ?? 1.5;
      if (q.tag.appear_on) q.tag.t0 = +Math.max(q.tag.t0, q.tag.ton - 0.4).toFixed(3);
    } else if (q.tag.on) {
      // текстовый ярлык на слове (название улиц — когда голос его говорит)
      const t = wordIn(q, q.tag.on); if (t == null) bad.push(`план ${q.id}: ярлык — слово «${q.tag.on}» не в этом плане`);
      else q.tag.t0 = +Math.max(q.tag.t0, t - 0.05).toFixed(3);
    }
    events.push({ t: q.tag.t0, type: 'tag', what: `ярлык ${q.id}`, ...(q.tag.db != null ? { db: q.tag.db } : {}) });   // tag.db — свой уровень (ярлык под словом)
    if (q.tag.from != null) events.push({ t: q.tag.ton, type: 'count', what: `счёт ${q.tag.from} → ${q.tag.to}` });
  }
  // 6в) движение гаснет на слове off (обводка: «заштукатурили — и её стало не видно»)
  for (const q of plans) {
    for (const key of ['move', 'move2']) {
      if (!q[key]?.off) continue;
      const t = wordIn(q, q[key].off);
      if (t == null) { bad.push(`план ${q.id}: слово off «${q[key].off}» не в этом плане`); continue; }
      q[key] = { ...q[key], toff: +t.toFixed(3) };
      events.push({ t, type: 'off', what: `линия гаснет ${q.id}` });
    }
  }
  // 6г) деталь (zoom): наезд на слове on, стоит, обратно к целому на слове back (или за 0,7 с до конца плана); ×z ≤ 2,2, снимок на экране не крупнее ×2 своих точек
  const ZD = 0.55;
  for (const q of plans) {
    if (!q.zoomCard) continue;
    q.zoomCard = q.zoomCard.map((z) => {
      // d — ход подъезда (короткий подъезд — 0,35–0,45 с), lead — раньше слова, hold — сколько стоит у детали (потом сразу к целому)
      const d = z.d ?? ZD, w0 = z.t0 ?? wordIn(q, z.on), t0 = w0 == null ? null : w0 - (z.lead ?? 0);
      const t1 = z.back ? wordIn(q, z.back) : z.hold != null && t0 != null ? t0 + d + z.hold : q.end - 0.7 - d;
      if (t0 == null || t1 == null) bad.push(`план ${q.id}: деталь — слово «${t0 == null ? z.on : z.back}» не в этом плане`);
      if (d < 0.3 || d > 0.6) bad.push(`план ${q.id}: подъезд к детали ${d} с — вне 0,3–0,6`);
      const zz = { at: z.at, z: z.z, why: z.why, t0: +(t0 ?? q.start).toFixed(3), t1: +(t1 ?? q.end).toFixed(3), d };
      if (zz.t1 - zz.t0 < d + 0.6 - 1e-6) bad.push(`план ${q.id}: деталь стоит меньше 0,6 с (${zz.t0}–${zz.t1})`);
      if (q.out && zz.t1 + d > q.out.t0 + 0.02) bad.push(`план ${q.id}: деталь не вернулась к целому до ухода карточки`);
      if (z.z > 2.2) bad.push(`план ${q.id}: деталь ×${z.z} — больше ×2,2`);
      const up = q.size && q.crop ? (z.z * q.rect.h) / q.crop[3] : 1;
      if (up > 2.0) bad.push(`план ${q.id}: деталь ×${z.z} — снимок на экране ×${up.toFixed(2)} своих точек (> ×2, рассыпается)`);
      events.push({ t: zz.t0, type: 'zoom', what: `деталь ${q.id}: ${z.why ?? ''}` }, { t: zz.t1, type: 'zoom', what: `снова целое ${q.id}` });
      return zz;
    });
    const zs = q.zoomCard;
    for (let k = 1; k < zs.length; k++) if (zs[k].t0 < zs[k - 1].t1 + zs[k - 1].d - 1e-6) bad.push(`план ${q.id}: детали наслаиваются`);
  }
  // 6е) снег настоящей съёмки поверх снимка (kadr flakes): начинается на слове on, тихо идёт до конца плана; rate — медленнее съёмки
  for (const q of plans) {
    if (!q.snow) continue;
    const t = q.snow.on ? wordIn(q, q.snow.on) : q.start;
    if (t == null) { bad.push(`план ${q.id}: снег — слово «${q.snow.on}» не в этом плане`); continue; }
    const len = q.snow.len ?? 8, rate = q.snow.rate ?? 1, end = q.out ? q.out.t0 + q.out.d : q.end;
    q.snowT = { t0: +t.toFixed(3), t1: +end.toFixed(3), rate };
    if ((end - t) * rate > len + 0.05) bad.push(`план ${q.id}: снега ${len} с съёмки не хватает до конца плана (${((end - t) * rate).toFixed(2)} с при rate ${rate})`);
    if (rate < 0.7) bad.push(`план ${q.id}: снег замедлен сильнее ×0,7 — неживой`);
    events.push({ t, type: 'snow', what: `снег пошёл (${q.id})` });
  }
  // 6ж) вопрос крупно (ask у линии времени): предложение-вопрос голоса встаёт крупно над линией, слово за словом; пауза после — загадка
  //     (слова вопроса не идут субтитрами — это и есть субтитры, крупно)
  const askRange = [];
  for (const q of plans) {
    if (!q.ask) continue;
    const k = findStart(words, q.ask, Math.max(0, wt.findIndex((x) => x && x.s >= q.start - 0.3)));
    if (k < 0 || !wt[k] || wt[k].s > q.end) { bad.push(`план ${q.id}: вопрос — слово «${q.ask}» не в этом плане`); continue; }
    let e = k; while (e < words.length - 1 && !/[։.!?]$/.test(words[e])) e++;
    const n = plans[q.i + 1], t1 = (n?.inn?.t0 ?? q.end) + 0.1;
    q.askT = { t0: +(wt[k].s - 0.02).toFixed(3),   // встаёт с первым словом (в паузе до него — карандаш линии)
      t1: +t1.toFixed(3), s: wt[k].s - 0.05, e: wt[e].e + 0.05 };
    if (t1 - wt[e].e < 0.6) bad.push(`план ${q.id}: вопрос стоит после голоса меньше 0,6 с — паузы-загадки нет`);
    askRange.push(q);
    events.push({ t: q.askT.t0, type: 'ask', what: `вопрос крупно (${q.id})` });
  }
  // 6д) первое слово и первое движение — в первые 0,3 с (задание 23.12, п.5)
  const FB = desc.first_by;   // ролик требует: первое слово и первое движение не позже FB с
  if (FB != null && wt[0] && wt[0].s > FB) bad.push(`первое слово звучит в ${wt[0].s} с — позже ${FB} с`);
  const motions = plans.flatMap((q) => [...(q.razbor ? [q.razbor.pieces[0]?.t] : []), ...(q.zoomCard || []).map((z) => z.t0)]).filter((x) => x != null);
  const firstMotion = Math.min(cold ? 99 : 0, ...motions);
  if (FB != null && firstMotion > FB) bad.push(`первое движение в ${firstMotion} с — позже ${FB} с`);
  // 7) субтитры: одна строка, один кегль во всех планах, вверху окна; кусок ≤ 3 слов и не шире строки; слово появляется на своём времени
  const S = LAYOUT.sub, width = (ws) => ws.reduce((n, w) => n + w.length, 0) * CHAR_W * S.size + 0.3 * S.size * Math.max(0, ws.length - 1) + 2 * S.pad;
  const subs = [];
  let cur = null;
  // слова на экране: из голоса (числа цифрами) или литературный вариант (subs_lines — строка на строку голоса; время — по доле звучания внутри строки)
  // литературный вариант (subs_lines) запрещён: субтитры = голос слово в слово, числа цифрами (Нарек 23.12 «иногда субтитры не совпадают»)
  if (desc.subs_lines) bad.push('субтитры: subs_lines запрещены — субтитры = голос слово в слово (Нарек 23.12)');
  let shownW;
  if (!shownW) shownW = digitTokens(words, desc.digits).map(({ k, n, w }) => wt[k] && { w, s: wt[k].s, e: wt[k + n - 1]?.e ?? wt[k].e, k }).filter(Boolean);
  for (const q of askRange) {
    q.askT.words = shownW.filter((x) => x.s >= q.askT.s && x.s < q.askT.e).map((x) => ({ w: x.w, s: +x.s.toFixed(3), e: +x.e.toFixed(3) }));
    if (!q.askT.words.length) bad.push(`план ${q.id}: у вопроса нет слов`);
  }
  shownW = shownW.filter((x) => !askRange.some((q) => x.s >= q.askT.s && x.s < q.askT.e));
  // тишина: слова плана — крупно на пустом листе (это и есть субтитры), строкой не дублируются
  for (const q of plans.filter((x) => x.kind === 'quiet')) {
    const ws = shownW.filter((x) => x.s >= q.start - 0.05 && x.s < q.end);
    if (!ws.length) bad.push(`план ${q.id}: тишина без слов`);
    if (ws.length > PR.quietMax) bad.push(`план ${q.id}: тишина — ${ws.length} слов (больше ${PR.quietMax}: это уже не одно слово)`);
    const key = q.word ? ws.findIndex((x) => norm(x.w) === norm(q.word)) : ws.length - 1;
    if (q.word && key < 0) bad.push(`план ${q.id}: главного слова «${q.word}» нет среди слов плана`);
    q.pr.words = ws.map((x, k) => ({ w: x.w, s: +x.s.toFixed(3), e: +x.e.toFixed(3), key: k === key }));
    shownW = shownW.filter((x) => !ws.includes(x));
  }
  const planStarts = plans.map((q) => q.start);
  shownW.forEach((x, j) => {
    if (width([x.w]) > S.maxW) bad.push(`слово «${x.w}» шире строки субтитров при кегле ${S.size}`);
    const owner = plans.find((q) => q.start <= x.s && x.s < q.end);
    const planEnd = owner?.end ?? dur;
    const prevW = shownW[j - 1];
    const newPlan = x.k != null ? startIdx.includes(x.k) : prevW && planStarts.some((p) => prevW.s < p && x.s >= p - 0.13);
    const last = cur?.words[cur.words.length - 1]?.w ?? '';
    // кусок ≤ 3 слов; не держится без смены дольше 1,6 с звучания (длинное число — отдельно); после запятой — новый, если кусок уже долгий
    const long = cur && cur.words.length >= 2 && (x.e - cur.s > 1.6 || (/[,՝]$/.test(last) && x.e - cur.s > 1.1));
    if (!cur || cur.words.length >= (desc.sub_max ?? 3) || /[։.!?՞]$/.test(last) || newPlan || long
      || width([...cur.words.map((y) => y.w), x.w]) > S.maxW) {
      // subs_pos "card" — у любой карточки субтитры на одном месте, внизу карточки (как у снимка на всё окно); иначе внизу только у big
      cur = { words: [], s: x.s, e: 0, pos: (desc.subs_pos === 'card' ? owner?.rect : owner?.big) ? 'bottom' : 'top', ...(owner?.subs_y ? { y: owner.subs_y } : {}) };
      subs.push(cur);
    }
    // e слова — конец звучания (у числа — конец последнего его слова): золото горит, пока слово звучит
    cur.words.push({ w: x.w, s: +x.s.toFixed(3), e: +x.e.toFixed(3) });
    // строка уходит не позже 0,4 с после конца последнего слова (SUB_TAIL + 0,15 с ухода в Sbor.tsx; Нарек 23.12 «субтитры не совпадают»)
    cur.e = Math.min(planEnd - 0.05, x.e + SUB_TAIL, x.s + 2.0);
  });
  subs.forEach((s, i) => { if (subs[i + 1]) s.e = Math.min(s.e, subs[i + 1].s); s.e = +s.e.toFixed(3); s.s = +s.s.toFixed(3); s.size = S.size; });
  // кусок не висит без смены дольше 2,2 с (смена — новое слово или уход)
  for (const s of subs) {
    const ts = [...s.words.map((w) => w.s), s.e];
    const hold = Math.max(...ts.slice(1).map((v, i) => v - ts[i]));
    if (hold > 2.2) bad.push(`субтитр «${s.words.map((w) => w.w).join(' ')}» висит без смены ${hold.toFixed(2)} с`);
  }
  // субтитры = голос: слово в слово (числа цифрами), строка не раньше голоса > 0,15 с и не дольше 0,4 с после конца фразы
  if (wt.some(Boolean)) for (const m of subsVsVoice({ subs, plans, words: wt }, words, desc.digits)) bad.push(`субтитры ≠ голос: ${m}`);
  cam.keys.forEach((k) => { k.t0 = +k.t0.toFixed(3); k.t1 = +k.t1.toFixed(3); });
  events.sort((a, b) => a.t - b.t);
  // 8) что нового видит зритель и когда (задание 23.12 «не скучно»): события плана (кроме ухода карточки), движения со смыслом,
  //    куски разбора; дольше max_gap без нового — дыра (красное)
  const seen = events.filter((e) => e.type !== 'fold').map((e) => ({ t: +e.t.toFixed(2), what: e.what }));
  const PW = { words: wt };
  for (const q of plans) {
    for (const m of [q.move, q.move2]) {
      if (!m) continue;
      const t = moveStart(q, PW, m);
      if (t == null) continue;
      if (m.type === 'lines') (m.lines || []).forEach((_, i) => seen.push({ t: +(t + i * (m.per ?? 0.9)).toFixed(2), what: `свет по строке ${i + 1} (${q.id})` }));
      else seen.push({ t: +t.toFixed(2), what: `${m.type} (${q.id})` });
    }
    if (q.razbor) {
      const P = q.razbor.pieces;
      [0, 1].forEach((w) => { const ps = P.filter((p) => p.wave === w); if (ps.length) seen.push({ t: +ps[0].t.toFixed(2), what: `стена ${w ? 'правая' : 'левая'} уходит кусками (${q.id})` }); });
      seen.push({ t: +q.razbor.smallSwap[0].toFixed(2), what: `маленькая проступает целиком (${q.id})` });
    }
    if (q.plate) seen.push({ t: +(q.plate.t0).toFixed(2), what: 'девиз' }, { t: +(q.plate.t0 + 0.75).toFixed(2), what: 'chka.am' });
  }
  seen.sort((a, b) => a.t - b.t);
  const holes = [];
  for (let k = 1; k < seen.length; k++) if (seen[k].t - seen[k - 1].t > (desc.max_gap ?? 99)) holes.push({ from: seen[k - 1].t, to: seen[k].t, gap: +(seen[k].t - seen[k - 1].t).toFixed(2) });
  const tailGap = dur - (seen[seen.length - 1]?.t ?? 0);
  if (desc.max_gap) for (const h of holes) bad.push(`дыра ${h.gap} с без нового события: ${h.from}–${h.to} с`);
  return { name: desc.name, fps: FPS, w: W, h: H, dur: +dur.toFixed(3), win: WIN, layout: LAYOUT, anchor: ANCHOR, tlGeo: TL,
    places, cam, pins, rings, pinHide, events, seen, holes, tailGap: +tailGap.toFixed(2), plans, cuts, subs, words: wt, voiceGaps, firstMotion, bad, warn };
}

/** Сверка субтитров с голосом (Нарек 23.12): всё, что видно словами (строки субтитров + вопрос крупно), по порядку времени —
 *  ровно слова текста голоса (числа — цифрами по desc.digits), каждое на своём времени; строка встаёт не раньше голоса > 0,15 с
 *  (SUB_LEAD) и уходит не позже 0,4 с после последнего слова (SUB_TAIL + SUB_FADE). Возвращает список расхождений (пусто — зелёное). */
export function subsVsVoice(P, words, digits = []) {
  const out = [];
  const wt = P.words;
  const want = digitTokens(words, digits).filter(({ k }) => wt[k]).map(({ k, n, w }) => ({ w, s: wt[k].s, e: wt[k + n - 1]?.e ?? wt[k].e }));
  const got = [...P.subs.flatMap((x) => x.words), ...P.plans.filter((q) => q.askT).flatMap((q) => q.askT.words), ...P.plans.filter((q) => q.kind === 'quiet' && q.pr?.words).flatMap((q) => q.pr.words)].sort((a, b) => a.s - b.s);
  const n = Math.max(want.length, got.length);
  for (let i = 0; i < n && out.length < 12; i++) {
    const a = want[i], b = got[i];
    if (!a || !b) { out.push(`слово ${i + 1}: голос «${a?.w ?? '—'}», на экране «${b?.w ?? '—'}»`); continue; }
    if (a.w !== b.w) out.push(`слово ${i + 1}: голос «${a.w}», на экране «${b.w}»`);
    else if (Math.abs(a.s - b.s) > 0.02) out.push(`слово «${a.w}» на экране в ${b.s} с, звучит в ${a.s.toFixed(2)} с`);
  }
  const voiced = (w) => want.find((x) => Math.abs(x.s - w.s) <= 0.02);
  for (const x of P.subs) {
    const first = voiced(x.words[0]), last = voiced(x.words[x.words.length - 1]);
    if (!first || !last) continue;
    if (first.s - (x.s - SUB_LEAD) > 0.15 + 1e-6) out.push(`строка «${x.words.map((w) => w.w).join(' ')}» встаёт за ${(first.s - x.s + SUB_LEAD).toFixed(2)} с до голоса`);
    if (x.e + SUB_FADE - last.e > 0.4 + 1e-6) out.push(`строка «${x.words.map((w) => w.w).join(' ')}» висит ${(x.e + SUB_FADE - last.e).toFixed(2)} с после голоса`);
  }
  return out;
}

/** (Не используется с 23.12: subs_lines запрещены.) Литературные субтитры по времени голоса: строка субтитров = строка голоса; слово получает время по доле звучания внутри строки
 *  (буквы; число цифрами весит, как его слова в голосе — desc.digits). Паузы голоса сохраняются: слово на границе встаёт на начало следующего. */
export function subsFromLines(lines, words, wt, lineOf, digits = []) {
  const L = lines.map((l) => splitWords(l));
  const nL = Math.max(...lineOf) + 1;
  if (L.length !== nL) return null;
  const letters = (w) => w.replace(/[«»"“”.,:;!?։՝՞՛—–…-]/g, '').length || 1;
  const numW = (w) => { const d = (w.match(/[0-9]+/) || [])[0]; if (!d) return null; const hit = digits.find(([, n]) => (n.match(/[0-9]+/) || [])[0] === d); return hit ? letters(hit[0].replace(/ /g, '')) + 4 : null; };
  const out = [];
  const END = /[։.!?՞]$/;
  const sentences = (arr, wOf) => { const g = [[]]; arr.forEach((x) => { g[g.length - 1].push(x); if (END.test(wOf(x))) g.push([]); }); return g.filter((x) => x.length); };
  const segs = [];
  for (let li = 0; li < nL; li++) {
    const vi = lineOf.map((l, k) => (l === li ? k : -1)).filter((k) => k >= 0 && wt[k]);
    if (!vi.length) continue;
    // по предложениям, если их столько же; иначе — строкой целиком
    const vs = sentences(vi, (k) => words[k]), ls = sentences(L[li], (w) => w);
    if (vs.length === ls.length) vs.forEach((v, j) => segs.push([v, ls[j]])); else segs.push([vi, L[li]]);
  }
  for (const [vi, lw] of segs) {
    const vw = vi.map((k) => letters(words[k])), VT = vw.reduce((a, b) => a + b, 0);
    const at = (pos) => {   // доля звучания строки → время
      let acc = 0;
      for (let j = 0; j < vi.length; j++) {
        const x = wt[vi[j]];
        if (pos < acc + vw[j] - 1e-9 || j === vi.length - 1) return x.s + (x.e - x.s) * Math.min(1, Math.max(0, (pos - acc) / vw[j]));
        acc += vw[j];
      }
      return wt[vi[vi.length - 1]].e;
    };
    const sw = lw.map((w) => numW(w) ?? letters(w)), ST = sw.reduce((a, b) => a + b, 0);
    let acc = 0;
    lw.forEach((w, j) => { const a = (acc / ST) * VT, b = ((acc + sw[j]) / ST) * VT; out.push({ w, s: +at(a).toFixed(3), e: +at(b - 1e-6).toFixed(3) }); acc += sw[j]; });
  }
  return out;
}

/** Начало движения плана (свет, обводка, подъезд): на слове move.on или через delay после того, как карточка встала. */
export function moveStart(plan, P, m = plan.move) {
  if (!m) return null;
  // from_inn — линия уже стоит с начала раскрытия (в неё перетёк контур чертежа)
  if (m.from_inn && plan.inn) return plan.inn.t0;
  const ready = plan.inn ? plan.inn.t0 + plan.inn.d : plan.start;
  // слово on ищется с начала плана (то же слово раньше в тексте — не его)
  if (m.on) { const from = Math.max(0, P.words.findIndex((x) => x && x.s >= plan.start - 0.2)); const k = findStart(P.words.map((x) => x?.w ?? ''), m.on, from); if (k >= 0 && P.words[k]) return Math.max(P.words[k].s, ready); }
  return ready + (m.delay ?? 0.3);
}

/** События звука для рецепта tools/sound_system.py (каждое появление и уход — мягкий звук). db — к голосу (или ref_dbfs без голоса). */
export function soundEvents(plan, desc) {
  const ev = [];
  const add = (t, what, file, db, extra = {}) => ev.push({ t: +Math.max(0, t).toFixed(3), what, sound: file, layers: [{ file, db, lp: 5200, fade_in: 0.02, ...extra }] });
  // склейки: звук на начале перехода
  const stg = new Set(plan.plans.filter((q) => STAGE.has(q.kind)).map((q) => q.id));
  for (const c of plan.cuts) {
    if (stg.has(c.from) || stg.has(c.to)) continue;   // стык приёма — свой звук входа/выхода (события *_in, *_out)
    if (c.match) add(c.at - c.dur / 2 + 0.02, `раскрытие от предмета ${c.to}`, 'brush_swipe-1', -9, { len: 0.6, fade_out: 0.2 });
    else add(c.at - c.dur / 2 + 0.02, `${c.fromType === 'photo' ? 'уход в метку' : 'название уходит'} → ${c.to}`, 'soft/soft_swish-1', -12, { len: 0.5, fade_out: 0.2 });
  }
  const SND = {
    city: ['pencil_line-1', -14, { len: 1.0, fade_out: 0.3 }],
    fly: ['air_move-1', -9, { len: 0.9, fade_out: 0.3 }],
    pin: ['soft/soft_land-1', -13, { lp: 4200, fade_in: 0.04, len: 0.5 }],
    label: ['soft/gal_label-2', -12, { lp: 4500, fade_in: 0.04, len: 0.6 }],
    rise: ['paper_card-1', -10, { len: 0.5 }],
    push: ['air_move-1', -10, { len: 0.6, fade_out: 0.2 }],
    tag: ['soft/soft_land-1', -15, { lp: 4200, len: 0.4 }],
    count: ['counter_roll-1', -14, { len: 1.4, fade_out: 0.3 }],
    off: ['soft/soft_swish-2', -15, { len: 0.7, fade_out: 0.3 }],
    zoom: ['soft/soft_swish-1', -15, { len: 0.5, fade_out: 0.2 }],
    // линия времени и чертёж — карандаш по бумаге; землетрясение — низкий гул один раз
    tl_draw: ['eleven/pencil_map-1', -12, { len: 1.3, fade_out: 0.35 }],
    tl_move: ['eleven/pencil_map-1', -13, { len: 0.75, fade_out: 0.25 }],
    tl_year: ['soft/gal_label-2', -9, { lp: 4500, fade_in: 0.03, len: 0.6 }],   // год встаёт; soft_land у начала слова тонул (+14 dB не хватало)
    quake: ['eleven/quake_low-1', -8, { len: 1.8, fade_in: 0.05, fade_out: 0.6, lp: 2400 }],
    draw_line: ['eleven/pencil_map-1', -11, { len: 1.4, fade_out: 0.4 }],
    draw_dim: ['pencil_line-1', -15, { len: 0.6, fade_out: 0.2 }],
    draw_morph: ['soft/soft_swish-2', -15, { len: 0.6, fade_out: 0.25 }],
    // «не скучно» (23.12): снег пошёл, вопрос встал, метка прячется, подпись на карте, день и ночь (под счётом — свой мягкий звук)
    snow: ['soft/soft_dreamy-1', -17, { len: 0.75, fade_in: 0.15, fade_out: 0.35 }],   // короткий: дальше камни стены в паузе
    ask: ['soft/gal_label-2', -11, { lp: 4500, fade_in: 0.03, len: 0.6 }],
    pin_hide: ['soft/soft_swish-1', -15, { len: 0.5, fade_out: 0.2 }],
    sub: ['soft/soft_land-1', -15, { lp: 4200, len: 0.4 }],
    span: ['pencil_line-1', -14, { len: 0.6, fade_out: 0.2 }],
    daynight: ['soft/soft_glow-1', -16, { len: 1.6, fade_in: 0.1, fade_out: 0.5 }],
    // приёмы 24.12: у каждого свой вход, выход и звук движения
    depth_in: ['soft/soft_enter-1', -12, { len: 0.6, fade_out: 0.2 }],          // окно открывается из точки
    depth_go: ['air_move-1', -16, { len: 2.2, fade_in: 0.3, fade_out: 0.8, lp: 3000 }],   // тихий воздух: камера идёт внутрь
    depth_out: ['air_move-1', -10, { len: 0.7, fade_out: 0.25 }],                // насквозь
    swap_in: ['paper_slide-1', -12, { len: 0.6, fade_out: 0.2 }],
    swap: ['ink_bleed-1', -11, { len: 1.6, fade_in: 0.05, fade_out: 0.5 }],     // граница течёт по контуру
    swap_out: ['paper_slide-2', -12, { len: 0.6, fade_out: 0.2 }],
    desk_in: ['paper_slide-1', -13, { len: 0.5, fade_out: 0.2 }],
    desk_land: ['paper_card-1', -12, { len: 0.45, fade_out: 0.15 }],            // отпечаток лёг на стол
    desk_land2: ['paper_slide-2', -13, { len: 0.45, fade_out: 0.15 }],
    desk_move: ['soft/soft_swish-1', -15, { len: 0.6, fade_out: 0.2 }],
    desk_out: ['soft/soft_swish-2', -13, { len: 0.6, fade_out: 0.2 }],
    sketch_in: ['paper_slide-2', -13, { len: 0.5, fade_out: 0.2 }],
    sketch_draw: ['eleven/pencil_map-1', -10, { len: 1.6, fade_out: 0.4 }],
    sketch_fill: ['soft/soft_glow-1', -13, { len: 1.2, fade_in: 0.1, fade_out: 0.4 }],
    sketch_out: ['soft/soft_swish-2', -14, { len: 0.5, fade_out: 0.2 }],
    grow_in: ['soft/soft_enter-1', -13, { len: 0.5, fade_out: 0.2 }],
    grow_draw: ['eleven/pencil_map-1', -14, { len: 0.9, fade_out: 0.3 }],
    grow_count: ['counter_roll-1', -15, { len: 2.4, fade_out: 0.5 }],
    grow_year: ['soft/pen_dot-1', -12, { len: 0.3, fade_out: 0.1 }],          // дом с годом встал тёмным
    grow_out: ['air_move-1', -11, { len: 0.7, fade_out: 0.25 }],
    quiet_in: ['soft/soft_dreamy-1', -16, { len: 0.9, fade_in: 0.1, fade_out: 0.4 }],
    quiet_open: ['warm_hum-1', -15, { len: 2.4, fade_in: 0.3, fade_out: 0.9 }],
    quiet_word: ['soft/soft_plate-1', -13, { len: 0.6 }],
    quiet_out: ['soft/soft_swish-1', -15, { len: 0.5, fade_out: 0.2 }],
  };
  for (const e of plan.events) {
    const s = SND[e.type];
    if (!s) continue;     // fold, reveal — звук у склейки выше
    add(e.t, e.what, s[0], e.db ?? s[1], s[2]);
  }
  // начало ролика: свой звук места (снег под ногами — зима 1936), тихо, под первым кадром
  if (desc.sound?.open) add(0.0, `начало: ${desc.sound.open}`, desc.sound.open, desc.sound.open_db ?? -14, { len: 1.8, fade_out: 0.4 });
  for (const q of plan.plans) {
    if (q.razbor) {
      // разбор: куски уходят — звук камня группами (не на каждый кусок), после последнего — пыль оседает и тишина
      const P = q.razbor.pieces, F = ['stone_crumble-1', 'eleven/crack_stone-1', 'eleven/stones_scatter-1', 'eleven/wall_crumble_soft-1'];
      let last = -9, n = 0;
      for (const pc of P) {
        if (pc.t - last < (q.pair?.snd_gap ?? 0.55)) continue;
        last = pc.t;
        add(pc.t + 0.18, `стена: куски уходят (${q.id})`, F[n % F.length], n === 0 ? -9 : -12, { len: 1.0, fade_out: 0.35, lp: 4800 });
        n++;
      }
      const tEnd = Math.max(...P.map((pc) => pc.t)) + 0.6;
      add(tEnd, `пыль оседает (${q.id})`, 'stone_settle-1', -15, { len: 1.6, fade_out: 0.6, lp: 3800 });
    }
    for (const m of [q.move, q.move2]) {
      if (!m) continue;
      const t = moveStart(q, plan, m);
      const f = { light: ['soft_bloom-1', -11], outline: ['pencil_line-1', m.thin ? -13 : -9], push: ['soft/soft_swish-1', -13], lines: ['soft/soft_glow-1', -12], melt: ['soft/soft_swish-2', -13], plaster: ['brush_swipe-1', -12] }[m.type];
      if (m.type === 'plaster' && m.strokes) {
        // шорох шпателя на каждый мазок, тихо (тайминг мазков — как в Sbor.tsx: шаг 0,75 длины мазка)
        const sd = (m.d ?? 1.8) / (0.75 * (m.strokes - 1) + 1);
        for (let i = 0; i < m.strokes; i++) add(t + i * sd * 0.75, `шпатель ${i + 1}/${m.strokes} ${q.id}`, 'brush_swipe-1', -16, { len: Math.min(0.5, sd), fade_out: 0.15 });
        continue;
      }
      if (m.warm) add(t, `тёплая нота ${q.id}`, 'warm_hum-1', -11, { len: 2.6, fade_in: 0.15, fade_out: 0.9 });
      else add(t, `${m.type} ${q.id}`, f[0], f[1], { len: m.type === 'outline' || m.type === 'melt' || m.type === 'plaster' ? 0.9 : m.type === 'lines' ? 1.4 : 0.8, fade_out: 0.25 });
    }
    if (q.kind === 'quiet') for (const w of q.pr?.words ?? []) if (w.key) add(w.s, `главное слово ${q.id}`, 'soft/soft_plate-1', -13, { len: 0.6 });
    if (q.kind === 'final') {
      add(q.plate.t0 + 0.35, 'черта под девизом', 'pencil_line-1', -12, { len: 0.6, fade_out: 0.2 });
      add(q.plate.t0 + 0.75, 'chka.am', 'soft/soft_plate-1', -10, { len: 0.7 });
    }
  }
  for (const s of plan.subs) add(s.s - 0.02, `субтитры «${s.words[0].w}…»`, 'soft_tick-1', -17, { len: 0.25, fade_out: 0.1 });
  ev.sort((a, b) => a.t - b.t);
  // тот же звук ближе 0,3 с к уже стоящему — лишний; щелчок субтитров рядом с другим звуком (±0,15 с) не нужен
  const isSub = (e) => e.what.startsWith('субтитры');
  const out = [];
  for (const e of ev) {
    if (isSub(e) && ev.some((o) => !isSub(o) && Math.abs(o.t - e.t) < 0.15)) continue;
    // под долгим звуком (тёплая нота, пыль, снег) щелчок субтитра тонет — не ставим
    if (isSub(e) && ev.some((o) => !isSub(o) && (o.layers[0].len ?? 0) >= 1.5 && o.t < e.t && e.t < o.t + o.layers[0].len)) continue;
    if (!isSub(e) && out.some((o) => !isSub(o) && o.sound === e.sound && Math.abs(o.t - e.t) < 0.3)) continue;   // тот же звук подряд — каша
    out.push(e);
  }
  return out;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const f = process.argv[2];
  if (!f) { console.log('node content/remotion/sbor/plan.mjs <описание ролика>.json'); process.exit(0); }
  const desc = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), f), 'utf8'));
  for (const p of desc.plans) if ((p.kind === 'photo' || p.kind === 'video') && !p.size) p.size = [1000, 1000];
  const pl = buildPlan(desc);
  console.log(`${pl.name}: ${pl.dur} с, планов ${pl.plans.length}`);
  for (const q of pl.plans) console.log(`  ${q.start.toFixed(2)}–${q.end.toFixed(2)} ${q.kind.padEnd(6)} ${q.id.padEnd(10)} ${String(q.place ?? '').padEnd(8)} «${q.words ?? '—'}» — ${q.meaning}`);
  for (const c of pl.cuts) console.log(`  склейка ${c.at} ${c.from} → ${c.to}: ${c.kind} ${c.dur} с (${c.why})`);
  for (const k of pl.cam.keys) console.log(`  камера ${k.t0}–${k.t1} → (${k.to.x.toFixed(0)}, ${k.to.y.toFixed(0)}) ×${k.to.s.toFixed(2)}`);
  for (const w of pl.warn) console.log('  внимание:', w);
  if (pl.bad.length) { console.log('КРАСНОЕ:\n  ' + pl.bad.join('\n  ')); process.exit(1); }
  console.log('всё зелёное');
}
