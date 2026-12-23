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
  sub: { y: 358, x0: 120, x1: 880, size: 54, maxW: 740, pad: 28 },    // субтитры: центр строки по y, один кегль
  final: { x0: 120, x1: 880, y0: 560, y1: 1000 },                      // плашка девиза
};
export const CHAR_W = 0.8;   // ширина буквы Noto Armenian Black ≈ 0,8 кегля (с запасом)
// виды планов для пар переходов студии (pairs.json)
export const KIND = { photo: 'photo', video: 'photo', map: 'map', final: 'final' };
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');

export function splitWords(text) { return text.split(/\s+/).filter(Boolean); }
const norm = (w) => w.replace(/[«»"“”.,:;!?։՝՞՛—–-]/g, '').toLowerCase();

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
  const X0 = t[0] * Wd, X1 = Wd * (1 - t[2]), Y0 = t[1] * Hd, Y1 = Hd * (1 - t[3]), tw = X1 - X0, th = Y1 - Y0;
  const iw = L.card.x1 - L.card.x0 - 2 * L.mat;
  let ih, cw, ch, x, y;
  if (p.whole) { ih = Math.round((iw * th) / tw); cw = tw; ch = th; x = X0; y = Y0; }
  else {
    ih = L.card.h - 2 * L.mat;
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
  return pl.map((p) => ({ key: p.key, slug: p.slug, label: p.label, r: p.site_radius_m ?? 50, data: p.data, post_credit: p.post_credit,
    x: +((p.lon - lon0) * KX).toFixed(1), y: +(-(p.lat - lat0) * KY).toFixed(1) }));
}

/** Главное: описание → план. */
export function buildPlan(desc, opts = {}) {
  const bad = [], warn = [];
  const text = (desc.voice?.text ?? desc.text ?? '').trim();
  const words = splitWords(text);
  const P = desc.plans;
  if (!P?.length) throw new Error('нет plans');
  if (P[P.length - 1].kind !== 'final') bad.push('последний план — не final (девиз и chka.am)');
  // 1) где в тексте начинается каждый план
  let from = 0;
  const startIdx = P.map((p, i) => {
    if (!p.meaning) bad.push(`план ${i + 1} (${p.id}): нет смысла в одну строку (meaning)`);
    if (p.kind !== 'final' && !p.words) bad.push(`план ${i + 1} (${p.id}): нет слов голоса, на которых он начинается (words)`);
    if (!p.words) return -1;
    const k = findStart(words, p.words, from);
    if (k < 0) { bad.push(`план ${i + 1} (${p.id}): слова «${p.words}» не найдены в тексте голоса после прошлого плана`); return -1; }
    from = k + 1;
    return k;
  });
  // 2) время слов: с голосом — из words.json; без голоса — темп чтения внутри плана (dur плана задан)
  const wt = [];
  let starts = [];
  if (desc.voice?.file) {
    const vw = readVoiceWords(desc.voice);
    if (vw.length !== words.length) bad.push(`слов в words.json ${vw.length}, в тексте ${words.length} — не тот дубль`);
    vw.forEach((x, i) => (wt[i] = { w: words[i] ?? x.w, s: x.s, e: x.e }));
    const lead = desc.lead ?? 0.12;
    starts = P.map((p, i) => (i === 0 ? 0 : startIdx[i] >= 0 ? Math.max(0, wt[startIdx[i]].s - lead) : null));
    starts = starts.map((s) => (s == null ? (wt.length ? wt[wt.length - 1].e + (desc.tail ?? 0.5) : 0) : s));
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
    const tr = { ...base, ...(b.trans || {}) };
    if (b.match && a.match) { tr.kind = 'ink'; tr.match = true; tr.dur = b.trans?.dur ?? PAIRS.kinds.ink.dur; tr.why = 'до → сегодня одного места: раскрытие от предмета'; }
    cuts.push({ at: +starts[i].toFixed(3), from: a.id, to: b.id, fromType: KIND[a.kind], toType: KIND[b.kind], ...tr });
  }
  bad.push(...checkPlan(cuts));
  // 4) мир: места и у каждого плана — своё место (по умолчанию — место прошлого плана)
  const places = opts.places ?? worldPlaces(desc.world);
  const byKey = Object.fromEntries(places.map((p) => [p.key, p]));
  let curPlace = null;
  const plans = P.map((p, i) => {
    const q = { ...p, i, start: +starts[i].toFixed(3), end: +(i + 1 < P.length ? starts[i + 1] : dur).toFixed(3) };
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
    if (!(q.kind === 'photo' || (q.kind === 'video' && !q.full))) return;
    const prev = plans[i - 1];
    const align = q.match && prev?.match && prev.matchC && prev.place === q.place && !q.whole ? { pt: q.match, at: prev.matchC } : null;
    const f = frameCard(q, align);
    q.rect = f.rect; q.kadrTrim = f.kadrTrim; q.crop = f.crop;
    if (q.move) q.move = { ...q.move, ...(q.move.at ? { at: f.toCard(q.move.at) } : {}), ...(q.move.path ? { path: q.move.path.map(f.toCard) } : {}) };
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
  for (const q of plans) {
    const m = q.move;
    if (m && !['light', 'outline', 'push'].includes(m.type)) bad.push(`план ${q.id}: движение «${m.type}» — только light / outline / push`);
    if (m?.type === 'push' && (m.zoom ?? 1.3) > 1.45) bad.push(`план ${q.id}: подъезд ×${m.zoom} — больше ×1,45 (снимок рассыпается)`);
    if (m?.type === 'outline' && (m.path?.length ?? 0) < 6) bad.push(`план ${q.id}: обводка — меньше 6 точек по краю предмета (линия пойдёт мимо)`);
  }
  // 6) камера, карточки, метки по времени (мир один: следующий план начинается с того же места)
  const Wd = desc.world || {};
  const look = { s: Wd.s ?? 1.35, b: Wd.bearing ?? -12, tilt: Wd.tilt ?? 46 };
  const st = { s: Wd.start?.s ?? 0.5, fly: Wd.start?.fly ?? 0.8, b: Wd.start?.bearing ?? 6, tilt: Wd.start?.tilt ?? 34 };
  const P0 = byKey[plans[0].place] || { x: 0, y: 0 };
  const cam = { init: { x: P0.x, y: P0.y, s: st.s, b: st.b, tilt: st.tilt }, keys: [{ t0: 0, t1: st.fly, to: { x: P0.x, y: P0.y, ...look } }] };
  const events = [{ t: 0.02, type: 'city', what: 'город рисуется от места' }, { t: 0.05, type: 'fly', what: `подлёт к ${P0.key ?? 'месту'}` }];
  const pins = [], rings = [];
  const arrive = (key, t) => {
    if (!key) return;
    if (!rings.some((r) => r.place === key)) rings.push({ place: key, t: +(Math.max(0, t - 0.6)).toFixed(3) });
    if (!pins.some((p) => p.place === key)) { pins.push({ place: key, t: +t.toFixed(3) }); events.push({ t, type: 'pin', what: `метка ${key}` }); }
  };
  let camPlace = plans[0].place, camPos = { x: P0.x, y: P0.y, ...look };
  arrive(camPlace, st.fly - 0.25);
  const RISE = 0.45, FOLD = 0.35;
  plans.forEach((q, i) => {
    const cin = cuts[i - 1], cout = cuts[i];
    const c0 = cin ? cin.at - cin.dur / 2 : 0;
    const moved = i > 0 && q.place && q.place !== camPlace;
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
      const to = { x: pl.x, y: pl.y, ...look };
      const d = Math.hypot(pl.x - camPos.x, pl.y - camPos.y);
      cam.keys.push({ t0, t1: t0 + F, to, fit: d > 300 ? 760 / d : undefined });
      events.push({ t: t0 - 0.1, type: 'fly', what: `перелёт к ${q.place}` });
      camPos = to; camPlace = q.place; arrival = t0 + F;
      arrive(q.place, arrival - 0.15);
    }
    q.arrival = +arrival.toFixed(3);
    if (q.kind === 'map') {
      if (!moved && i > 0) warn.push(`план ${q.id}: карта на том же месте — камере некуда лететь`);
      // название уходит раньше, чем из метки встаёт карточка (не наслаиваются)
      q.label = { t0: +(arrival + 0.3).toFixed(3), t1: +((cout ? cout.at - cout.dur / 2 : dur) - 0.3).toFixed(3) };
      events.push({ t: arrival + 0.3, type: 'label', what: `название ${q.place}` });
      return;
    }
    // карточка или съёмка: вход и уход
    let inn;
    if (q.full) inn = { kind: 'push', t0: c0, d: cin?.dur ?? RISE };
    else if (cin?.match) inn = { kind: 'reveal', t0: c0, d: cin.dur };
    else if (moved || i === 0) inn = { kind: 'rise', t0: arrival + (i === 0 ? 0.0 : 0.15), d: RISE };
    else inn = { kind: 'rise', t0: c0 + (plans[i - 1].rect ? FOLD * 0.5 : 0), d: RISE };
    let out = null;
    if (cout) {
      const n = plans[i + 1], c1 = cout.at - cout.dur / 2;
      if (q.full) out = { kind: 'push', t0: c1, d: cout.dur };
      else if (cout.match && n?.match) out = { kind: 'covered', t0: c1, d: cout.dur };
      else out = { kind: 'fold', t0: c1, d: FOLD };
    }
    q.inn = { ...inn, t0: +inn.t0.toFixed(3) }; q.out = out && { ...out, t0: +out.t0.toFixed(3) };
    events.push({ t: q.inn.t0, type: q.inn.kind, what: `${q.inn.kind} ${q.id}` });
    if (out && out.kind !== 'covered') events.push({ t: out.t0, type: out.kind === 'push' ? 'push' : 'fold', what: `${out.kind} ${q.id}` });
  });
  // 7) субтитры: одна строка, один кегль во всех планах, вверху окна; кусок ≤ 3 слов и не шире строки; слово появляется на своём времени
  const S = LAYOUT.sub, width = (ws) => ws.reduce((n, w) => n + w.length, 0) * CHAR_W * S.size + 0.3 * S.size * Math.max(0, ws.length - 1) + 2 * S.pad;
  for (const w of words) if (width([w]) > S.maxW) bad.push(`слово «${w}» шире строки субтитров при кегле ${S.size}`);
  const subs = [];
  let cur = null;
  wt.forEach((x, k) => {
    if (!x) return;
    const owner = plans.find((q) => q.start <= x.s && x.s < q.end);
    const planEnd = owner?.end ?? dur;
    if (!cur || cur.words.length >= (desc.sub_max ?? 3) || /[։.!?՞]$/.test(cur.words[cur.words.length - 1].w) || startIdx.includes(k)
      || width([...cur.words.map((y) => y.w), x.w]) > S.maxW) {
      cur = { words: [], s: x.s, e: 0, pos: 'top' };
      subs.push(cur);
    }
    cur.words.push({ w: x.w, s: +x.s.toFixed(3) });
    cur.e = Math.min(planEnd - 0.05, x.e + 0.9);
  });
  subs.forEach((s, i) => { if (subs[i + 1]) s.e = Math.min(s.e, subs[i + 1].s); s.e = +s.e.toFixed(3); s.s = +s.s.toFixed(3); s.size = S.size; });
  cam.keys.forEach((k) => { k.t0 = +k.t0.toFixed(3); k.t1 = +k.t1.toFixed(3); });
  events.sort((a, b) => a.t - b.t);
  return { name: desc.name, fps: FPS, w: W, h: H, dur: +dur.toFixed(3), win: WIN, layout: LAYOUT, anchor: ANCHOR,
    places, cam, pins, rings, events, plans, cuts, subs, words: wt, bad, warn };
}

/** Начало движения плана (свет, обводка, подъезд): на слове move.on или через delay после того, как карточка встала. */
export function moveStart(plan, P) {
  const m = plan.move;
  if (!m) return null;
  const ready = plan.inn ? plan.inn.t0 + plan.inn.d : plan.start;
  if (m.on) { const k = findStart(P.words.map((x) => x?.w ?? ''), m.on); if (k >= 0 && P.words[k]) return Math.max(P.words[k].s, ready); }
  return ready + (m.delay ?? 0.3);
}

/** События звука для рецепта tools/sound_system.py (каждое появление и уход — мягкий звук). db — к голосу (или ref_dbfs без голоса). */
export function soundEvents(plan, desc) {
  const ev = [];
  const add = (t, what, file, db, extra = {}) => ev.push({ t: +Math.max(0, t).toFixed(3), what, sound: file, layers: [{ file, db, lp: 5200, fade_in: 0.02, ...extra }] });
  // склейки: звук на начале перехода
  for (const c of plan.cuts) {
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
  };
  for (const e of plan.events) {
    const s = SND[e.type];
    if (!s) continue;     // fold, reveal — звук у склейки выше
    add(e.t, e.what, s[0], s[1], s[2]);
  }
  for (const q of plan.plans) {
    if (q.move) {
      const t = moveStart(q, plan);
      const f = { light: ['soft_bloom-1', -11], outline: ['pencil_line-1', -9], push: ['soft/soft_swish-1', -13] }[q.move.type];
      add(t, `${q.move.type} ${q.id}`, f[0], f[1], { len: q.move.type === 'outline' ? 0.9 : 0.8, fade_out: 0.25 });
    }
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
