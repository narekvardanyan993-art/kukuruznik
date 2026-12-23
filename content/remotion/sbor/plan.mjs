// Сборка роликов нового вида (sbor): описание ролика (json) → план кадра, переходов, субтитров и звука. Чистые функции, без рендера:
// их читают build.mjs (сборка) и test.mjs (тест). Кадр (Sbor.tsx) получает готовый план через inputProps.
//   node content/remotion/sbor/plan.mjs content/remotion/sbor/sbor-demo.json     # план и проверки, код 1 — красное
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { transitionFor, checkPlan, PAIRS } from '../src/transitions/pairs.mjs';
import { timing as kartaTiming, cues as kartaCues } from '../karta/timeline.mjs';

export const FPS = 60, W = 1080, H = 1920;
// окно смысла (CLAUDE.md «Размеры» п.1): всё важное здесь
export const WIN = { x0: 120, x1: 880, y0: 300, y1: 1240 };
// раскладка внутри окна: карточка снимка/съёмки сверху, субтитры снизу (верхний слой)
export const LAYOUT = {
  card: { x0: 132, x1: 868, y0: 320, y1: 1080 },   // место карточки (с паспарту и тенью — ещё в окне)
  mat: 14,                                         // поле паспарту, px
  sub: { y: 1168, x0: 150, x1: 850, size: 66 },   // строка субтитров: центр по y
};
// виды переходов: студийные push / ink (pairs.json) + «совпадение точки» (до → сегодня одного места) — это ink с выравниванием
export const KIND = { photo: 'photo', video: 'photo', map: 'map', final: 'final' };
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');

/** Слова голоса: из words.json дубля ({words:[{w,s,e}]} или [{word,start,end}]) или без голоса — по темпу чтения внутри плана. */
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

/** Главное: описание → план. */
export function buildPlan(desc) {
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
    // план без слов (final) — после последнего слова + выдох
    starts = starts.map((s, i) => (s == null ? (wt.length ? wt[wt.length - 1].e + (desc.tail ?? 0.5) : 0) : s));
  } else {
    let t = 0;
    starts = P.map((p) => { const s = t; t += +p.dur || 0; return s; });
    const pace = { word: 0.3, first: 0.35, ...(desc.pace || {}) };
    P.forEach((p, i) => {
      if (startIdx[i] < 0) return;
      const next = startIdx.slice(i + 1).find((k) => k >= 0) ?? words.length;
      let tt = starts[i] + pace.first;
      for (let k = startIdx[i]; k < next; k++) { const d = pace.word + 0.04 * Math.max(0, words[k].length - 6); wt[k] = { w: words[k], s: tt, e: tt + d * 0.9 }; tt += d; }
      if (tt > starts[i] + (+p.dur) + 0.2) warn.push(`план ${p.id}: слова не успевают за ${p.dur} с без голоса`);
    });
  }
  const dur = desc.voice?.file ? starts[starts.length - 1] + (+P[P.length - 1].dur || 2.2) : starts[starts.length - 1] + (+P[P.length - 1].dur || 2.2);
  // 3) переходы по парам студии (pairs.json); «до → сегодня» одного места — совпадение точки (ink с выравниванием)
  const cuts = [];
  for (let i = 1; i < P.length; i++) {
    const a = P[i - 1], b = P[i];
    const base = transitionFor(KIND[a.kind], KIND[b.kind]);
    const tr = { ...base, ...(b.trans || {}) };
    if (b.match && a.match) { tr.kind = 'ink'; tr.match = true; tr.dur = b.trans?.dur ?? PAIRS.kinds.ink.dur; tr.why = 'до → сегодня одного места: точка совпадает'; }
    cuts.push({ at: +starts[i].toFixed(3), from: a.id, to: b.id, fromType: KIND[a.kind], toType: KIND[b.kind], ...tr });
  }
  bad.push(...checkPlan(cuts));
  // 4) раскладка карточек: снимок целиком в месте карточки; при совпадении точки — второй снимок сдвинут так, чтобы точка легла туда же
  const L = LAYOUT, cw = L.card.x1 - L.card.x0 - 2 * L.mat, ch = L.card.y1 - L.card.y0 - 2 * L.mat;
  const plans = P.map((p, i) => {
    const q = { ...p, i, start: +starts[i].toFixed(3), end: +(i + 1 < P.length ? starts[i + 1] : dur).toFixed(3) };
    if (p.kind === 'photo' || p.kind === 'video') {
      const [iw, ih] = p.size || [1000, 1000];
      const k = Math.min(cw / iw, ch / ih);
      const w = Math.round(iw * k), h = Math.round(ih * k);
      q.rect = { x: Math.round((L.card.x0 + L.card.x1 - w) / 2), y: Math.round((L.card.y0 + L.card.y1 - h) / 2), w, h };
    }
    return q;
  });
  plans.forEach((q, i) => {
    if (!q.match || !q.rect) return;
    const a = plans[i - 1];
    if (!a?.match) return;                       // точка — для следующего плана
    if (!a.rect) { bad.push(`план ${q.id}: совпадение точки — прошлый план не снимок`); return; }
    const ax = a.rect.x + a.match[0] * a.rect.w, ay = a.rect.y + a.match[1] * a.rect.h;
    let x = Math.round(ax - q.match[0] * q.rect.w), y = Math.round(ay - q.match[1] * q.rect.h);
    // не выходить из места карточки; остаток несовпадения — в отчёт
    const nx = Math.min(Math.max(x, L.card.x0 + L.mat), L.card.x1 - L.mat - q.rect.w), ny = Math.min(Math.max(y, L.card.y0 + L.mat), L.card.y1 - L.mat - q.rect.h);
    q.matchMiss = Math.round(Math.hypot(nx - x, ny - y));
    if (q.matchMiss > 40) warn.push(`план ${q.id}: точка совпадает с промахом ${q.matchMiss} px (карточка упёрлась в окно)`);
    q.rect = { ...q.rect, x: nx, y: ny };
  });
  // 5) окно смысла: карточка с полем, субтитры, финал
  for (const q of plans) if (q.rect) {
    const r = { x0: q.rect.x - L.mat, x1: q.rect.x + q.rect.w + L.mat, y0: q.rect.y - L.mat, y1: q.rect.y + q.rect.h + L.mat };
    if (r.x0 < WIN.x0 || r.x1 > WIN.x1 || r.y0 < WIN.y0 || r.y1 > WIN.y1) bad.push(`план ${q.id}: карточка вне окна смысла ${JSON.stringify(r)}`);
    const m = q.move;
    if (m && !['light', 'outline', 'push'].includes(m.type)) bad.push(`план ${q.id}: движение «${m.type}» — только light / outline / push`);
    if (m?.type === 'push' && (m.zoom ?? 1.3) > 1.45) bad.push(`план ${q.id}: подъезд ×${m.zoom} — больше ×1,45 (снимок рассыпается)`);
  }
  // 6) субтитры: кусками по ≤ 3 слова (и не через конец фразы), каждое слово появляется на своём времени
  const subs = [];
  let cur = null;
  wt.forEach((x, k) => {
    if (!x) return;
    const owner = plans.find((q) => q.start <= x.s && x.s < q.end);
    const planEnd = owner?.end ?? dur;
    if (!cur || cur.words.length >= (desc.sub_max ?? 3) || /[։.!?՞]$/.test(cur.words[cur.words.length - 1].w) || startIdx.includes(k)) {
      // на карте внизу окна стоят её метка и название — субтитры там вверху окна
      cur = { words: [], s: x.s, e: 0, pos: owner?.kind === 'map' ? 'top' : 'bottom' };
      subs.push(cur);
    }
    cur.words.push({ w: x.w, s: +x.s.toFixed(3) });
    cur.e = Math.min(planEnd - 0.05, x.e + 0.9);
  });
  subs.forEach((s, i) => { if (subs[i + 1]) s.e = Math.min(s.e, subs[i + 1].s); s.e = +s.e.toFixed(3); s.s = +s.s.toFixed(3); });
  return { name: desc.name, fps: FPS, w: W, h: H, dur: +dur.toFixed(3), win: WIN, layout: LAYOUT, plans, cuts, subs, words: wt, bad, warn };
}

/** Начало движения плана (свет, обводка, подъезд): на слове move.on или через 0,6 с после входа. */
export function moveStart(plan, P) {
  const m = plan.move;
  if (!m) return null;
  if (m.on) { const k = findStart(P.words.map((x) => x?.w ?? ''), m.on); if (k >= 0 && P.words[k]) return P.words[k].s; }
  return plan.start + (m.delay ?? 0.6);
}

/** События звука для рецепта tools/sound_system.py (каждое появление и уход — мягкий звук). db — к голосу (или ref_dbfs без голоса). */
export function soundEvents(plan, desc) {
  const ev = [];
  const add = (t, what, file, db, extra = {}) => ev.push({ t: +t.toFixed(3), what, sound: file, layers: [{ file, db, lp: 5200, fade_in: 0.02, ...extra }] });
  for (const c of plan.cuts) {
    if (c.kind === 'push') add(c.at - c.dur / 2 + 0.02, `въезд ${c.to}`, 'air_move-1', -8, { len: 0.6, fade_out: 0.2 });
    else add(c.at - c.dur / 2 + 0.02, `${c.match ? 'совпадение точки' : 'линия'} ${c.to}`, 'brush_swipe-1', -9, { len: 0.6, fade_out: 0.2 });
  }
  for (const q of plan.plans) {
    if (q.kind === 'photo' || q.kind === 'video') {
      if (q.i > 0 && plan.cuts[q.i - 1]?.kind === 'push') add(q.start + plan.cuts[q.i - 1].dur / 2 - 0.03, `легла ${q.id}`, 'paper_card-1', -10, { len: 0.5 });
      const t = moveStart(q, plan);
      if (t != null) {
        const f = { light: ['soft_bloom-1', -11], outline: ['pencil_line-1', -9], push: ['soft/soft_swish-1', -13] }[q.move.type];
        add(t, `${q.move.type} ${q.id}`, f[0], f[1], { len: q.move.type === 'outline' ? 0.9 : 0.8, fade_out: 0.25 });
      }
    }
    if (q.kind === 'map') {
      const pl = JSON.parse(fs.readFileSync(path.resolve(ROOT, q.place), 'utf8'));
      const place = { ...pl, timing: { ...(pl.timing || {}), ...(q.timing || {}) } };
      const t0 = q.start - (plan.cuts[q.i - 1]?.dur ?? 0) / 2;    // кадр 0 карты — начало входа слоя
      for (const c of kartaCues(place)) {
        if (c.bed || t0 + c.at > q.end - 0.15) continue;
        // карта сжата по времени: её звук рядом (< 0,3 с) с уже стоящим — лишний, иначе каша и следующий не слышен над тишиной
        if (ev.some((e) => Math.abs(e.t - (t0 + Math.max(0, c.at))) < 0.3)) continue;
        add(t0 + Math.max(0, c.at), `карта: ${c.file}`, c.file, c.db + 12, { lp: c.lp ?? 5200, fade_in: c.attack ?? 0.03, len: c.len ?? 1.2 });
        ev[ev.length - 1].hush_before = 0.1;   // хвост прошлого звука обрывается мягко: следующий движок карты слышен над тишиной
      }
    }
    if (q.kind === 'final') {
      add(q.start + 0.3, 'черта под девизом', 'pencil_line-1', -12, { len: 0.6, fade_out: 0.2 });
      add(q.start + 0.7, 'chka.am', 'soft/soft_plate-1', -10, { len: 0.7 });
    }
  }
  for (const s of plan.subs) add(s.s - 0.02, `субтитры «${s.words[0].w}…»`, 'soft_tick-1', -17, { len: 0.25, fade_out: 0.1 });
  ev.sort((a, b) => a.t - b.t);
  // щелчок субтитров рядом с другим звуком (±0,15 с) не нужен — тот звук уже отмечает появление
  const isSub = (e) => e.what.startsWith('субтитры');
  return ev.filter((e) => !isSub(e) || !ev.some((o) => !isSub(o) && Math.abs(o.t - e.t) < 0.15));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const f = process.argv[2];
  if (!f) { console.log('node content/remotion/sbor/plan.mjs <описание ролика>.json'); process.exit(0); }
  const desc = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), f), 'utf8'));
  for (const p of desc.plans) if ((p.kind === 'photo' || p.kind === 'video') && !p.size) p.size = [1000, 1000];
  const pl = buildPlan(desc);
  console.log(`${pl.name}: ${pl.dur} с, планов ${pl.plans.length}`);
  for (const q of pl.plans) console.log(`  ${q.start.toFixed(2)}–${q.end.toFixed(2)} ${q.kind.padEnd(6)} ${q.id.padEnd(10)} «${q.words ?? '—'}» — ${q.meaning}`);
  for (const c of pl.cuts) console.log(`  склейка ${c.at} ${c.from} → ${c.to}: ${c.kind} ${c.dur} с (${c.why})`);
  for (const w of pl.warn) console.log('  внимание:', w);
  if (pl.bad.length) { console.log('КРАСНОЕ:\n  ' + pl.bad.join('\n  ')); process.exit(1); }
  console.log('всё зелёное');
}
