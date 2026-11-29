// Пункт 7 починки монтажа (29.11): ЖИВОЙ ФОН — разбор покадрового замера (src/parts/Audit.tsx driftSample → строки TXDRIFT).
// Меряется настоящий DOM браузера: точки мотивов фона (data-drift внутри data-bg-part, Backdrop.tsx) в каждом кадре.
//   backdrop-fast  — точка мотива быстрее BACKDROP_CHECK.fast px/с (фон «бегает», отвлекает от фото и текста);
//   backdrop-still — фон стоит: ни одна видимая точка мотива не движется быстрее moveMin px/с дольше stillMax с (отзыв Нарека: «на фоне что-то движется»).
// Почти прозрачная часть (растворение на стыке, < 0,3) не меряется.
import { BACKDROP } from './plans.mjs';

export const BACKDROP_CHECK = { fast: BACKDROP.driftMax, moveMin: 1.0, stillMax: 3.0, minOpacity: 0.3 };
export const BACKDROP_ROWS = { 'backdrop-fast': 'живой фон: мотив быстрее потолка', 'backdrop-still': 'живой фон: стоит' };

/** samples: [{f, d: [[key, x, y, opacity], …]}]; fps; every — шаг кадров замера. → {groups, stats: {key: max px/с}, measured} */
export const driftGroups = (samples, fps, every = 1) => {
  const C = BACKDROP_CHECK;
  const byF = new Map();
  for (const s of samples) {
    const m = byF.get(s.f) ?? new Map();
    for (const [k, x, y, o] of s.d) if (!m.has(k)) m.set(k, { x, y, o });
    byF.set(s.f, m);
  }
  const fs = [...byF.keys()].sort((a, b) => a - b);
  const stats = {}, hits = [], still = [];
  for (let j = 1; j < fs.length; j++) {
    const f0 = fs[j - 1], f1 = fs[j];
    if (f1 - f0 > every + 1e-6) continue;
    const dt = (f1 - f0) / fps, A = byF.get(f0), B = byF.get(f1);
    let best = 0;
    for (const [k, b] of B) {
      const a = A.get(k);
      if (!a || a.o < C.minOpacity || b.o < C.minOpacity) continue;
      const v = Math.hypot(b.x - a.x, b.y - a.y) / dt;
      stats[k] = Math.max(stats[k] ?? 0, +v.toFixed(2));
      best = Math.max(best, v);
      if (v > C.fast) hits.push({ k: 'backdrop-fast', s: k, t: +(f1 / fps).toFixed(2), v });
    }
    still.push({ t0: f0 / fps, t1: f1 / fps, moving: best >= C.moveMin });
  }
  // «стоит»: подряд идущие отрезки без движения дольше stillMax
  for (let i = 0; i < still.length;) {
    if (still[i].moving) { i++; continue; }
    let j = i;
    while (j + 1 < still.length && !still[j + 1].moving && Math.abs(still[j + 1].t0 - still[j].t1) < 1e-6) j++;
    const len = still[j].t1 - still[i].t0;
    if (len > C.stillMax) hits.push({ k: 'backdrop-still', s: 'фон', t: +still[i].t0.toFixed(2), t1: +still[j].t1.toFixed(2), v: len });
    i = j + 1;
  }
  const groups = [], open = new Map();
  for (const h of hits.sort((a, b) => a.t - b.t)) {
    if (h.k === 'backdrop-still') { groups.push({ k: h.k, what: BACKDROP_ROWS[h.k], s: h.s, from: h.t, to: h.t1, over: +(h.v - C.stillMax).toFixed(2), peak: +h.v.toFixed(2) }); continue; }
    const id = `${h.k}|${h.s}`, g = open.get(id);
    if (g && h.t - g.to <= (every * 3) / fps + 1e-6) { g.to = h.t; g.peak = Math.max(g.peak, +h.v.toFixed(2)); g.over = +(g.peak - C.fast).toFixed(2); }
    else { const n = { k: h.k, what: BACKDROP_ROWS[h.k], s: h.s, from: h.t, to: h.t, over: +(h.v - C.fast).toFixed(2), peak: +h.v.toFixed(2) }; open.set(id, n); groups.push(n); }
  }
  return { groups, stats, measured: Object.keys(stats).length > 0 };
};
