// Пункт 4 починки монтажа (29.11): ДВИЖЕНИЕ ФОТО — разбор покадрового замера (src/parts/Audit.tsx motionSample → строки TXMOTION).
// Меряется настоящий DOM браузера: окно картинки (data-mo) и сама картинка (data-img) в каждом кадре, уже со всеми transform
// (камера, наклон 3D, «плавание» поля, качание). Пороги — MOTION_CHECK (plans.mjs), с запасом над правилом шаблона MOTION.
//   pan-x   — проезд вбок внутри рамки: сдвиг картинки, который не объясняется наездом от точки окна (поле 20–80 %), > panX px/с
//             или за план больше panXsum px;
//   pan-y   — вверх-вниз внутри рамки быстрее panY px/с;
//   zoom    — наезд/отъезд быстрее zoom (доля в секунду);
//   card    — карточка (окно) едет по экрану быстрее cardX / cardY px/с (влёт data-enter и переходы не считаются);
//   wipe    — ручка шторки быстрее wipe px/с;
//   jerk    — рывок: скорость между соседними замерами прыгнула (упор камеры в край, скачок карточки, излом кривой).
// Не меряются: копии пролёта под размытием (data-fly), переходы плана (data-trans), влёт карточки (data-enter), почти прозрачное.
import { MOTION_CHECK as C } from './plans.mjs';

export const MOTION_ROWS = {
  'motion-pan-x': 'движение: проезд вбок внутри рамки', 'motion-pan-y': 'движение: вверх-вниз быстрее потолка', 'motion-zoom': 'движение: наезд быстрее потолка',
  'motion-card': 'движение: карточка едет быстрее потолка', 'motion-wipe': 'движение: шторка быстрее потолка', 'motion-jerk': 'движение: рывок',
};

/** samples: [{f, m: [[key, wx0, wy0, wx1, wy1, ix0, iy0, ix1, iy1, skip], …]}]; fps; every — шаг кадров замера. → {groups, stats} */
export const motionGroups = (samples, fps, every = 1) => {
  const byKey = new Map();
  for (const s of samples) for (const r of s.m) {
    const k = r[0];
    if (!byKey.has(k)) byKey.set(k, new Map());
    const m = byKey.get(k), prev = m.get(s.f);
    // копии одного плана в кадре (пролёт рисует план 6 раз): хоть одна «не мерить» — кадр не меряется;
    // два окна одной картинки в плане (порядок DOM постоянный) — меряется первое
    if (!prev) m.set(s.f, { w: r.slice(1, 5), i: r.slice(5, 9), skip: !!r[9] });
    else prev.skip = prev.skip || !!r[9];
  }
  const hits = [];
  const stats = {};
  const jk = Math.max(1, every / 2);   // при редком замере плавное ускорение копится между замерами — рывок = скачок, порог шире
  for (const [key, m] of byKey) {
    const fs = [...m.keys()].sort((a, b) => a - b);
    const wipe = key.includes('|wipe-');
    let prevV = null, sumX = 0;
    const st = { panX: 0, panY: 0, zoom: 0, cardX: 0, cardY: 0, wipe: 0, jerk: 0, panXsum: 0 };
    for (let j = 1; j < fs.length; j++) {
      const f0 = fs[j - 1], f1 = fs[j], A = m.get(f0), B = m.get(f1);
      if (f1 - f0 > every + 1e-6 || A.skip || B.skip) { prevV = null; continue; }
      const dt = (f1 - f0) / fps, t = +(f1 / fps).toFixed(2);
      const add = (k, v, over) => hits.push({ f: f1, t, k, s: key.split('|')[0] + ' · ' + key.split('|')[1].split('/').pop(), over: +over.toFixed(2), v: +v.toFixed(2), key });
      if (wipe) {
        const ax = key.endsWith('wipe-y') ? 1 : 0;
        const v = Math.abs(((B.w[ax] + B.w[ax + 2]) - (A.w[ax] + A.w[ax + 2])) / 2 / dt);
        st.wipe = Math.max(st.wipe, v);
        if (v > C.wipe) add('motion-wipe', v, v - C.wipe);
        continue;
      }
      const V = {};
      for (const ax of [0, 1]) {
        const ww = B.w[ax + 2] - B.w[ax];
        // скорость точки картинки, стоящей в x окна (координаты окна): La/Lb — левый край картинки от окна, da/db — её ширина
        const La = A.i[ax] - A.w[ax], Lb = B.i[ax] - B.w[ax], da = A.i[ax + 2] - A.i[ax], db = B.i[ax + 2] - B.i[ax];
        const kw = ww / Math.max(1, A.w[ax + 2] - A.w[ax]);   // окно само подросло (плавание поля) — точка окна x уехала в x·kw
        const d = (x) => Lb + ((x - La) / da) * db - x * kw;
        const x0 = 0.2 * (A.w[ax + 2] - A.w[ax]), x1 = 0.8 * (A.w[ax + 2] - A.w[ax]), d0 = d(x0), d1 = d(x1);
        V[ax ? 'panY' : 'panX'] = (d0 * d1 <= 0 ? 0 : Math.abs(d0) < Math.abs(d1) ? d0 : d1) / dt;
        V[ax ? 'cardY' : 'cardX'] = (((B.w[ax] + B.w[ax + 2]) - (A.w[ax] + A.w[ax + 2])) / 2) / dt;
      }
      V.zoom = Math.log((B.i[2] - B.i[0]) / (A.i[2] - A.i[0])) / dt;
      sumX += V.panX * dt;
      for (const k of ['panX', 'panY', 'zoom', 'cardX', 'cardY']) st[k] = Math.max(st[k], Math.abs(V[k]));
      if (Math.abs(V.panX) > C.panX) add('motion-pan-x', V.panX, Math.abs(V.panX) - C.panX);
      if (Math.abs(V.panY) > C.panY) add('motion-pan-y', V.panY, Math.abs(V.panY) - C.panY);
      if (Math.abs(V.zoom) > C.zoom) add('motion-zoom', V.zoom, Math.abs(V.zoom) - C.zoom);
      if (Math.abs(V.cardX) > C.cardX) add('motion-card', V.cardX, Math.abs(V.cardX) - C.cardX);
      if (Math.abs(V.cardY) > C.cardY) add('motion-card', V.cardY, Math.abs(V.cardY) - C.cardY);
      if (prevV) {
        const jp = Math.max(Math.abs(V.panX - prevV.panX), Math.abs(V.panY - prevV.panY)), jz = Math.abs(V.zoom - prevV.zoom), jc = Math.max(Math.abs(V.cardX - prevV.cardX), Math.abs(V.cardY - prevV.cardY));
        st.jerk = Math.max(st.jerk, jp / (C.jerkPan * jk), jz / (C.jerkZoom * jk), jc / (C.jerkCard * jk));
        if (jp > C.jerkPan * jk) add('motion-jerk', jp, jp - C.jerkPan * jk);
        else if (jz > C.jerkZoom * jk) add('motion-jerk', jz, jz - C.jerkZoom * jk);
        else if (jc > C.jerkCard * jk) add('motion-jerk', jc, jc - C.jerkCard * jk);
      }
      prevV = V;
    }
    st.panXsum = Math.abs(sumX);
    if (Math.abs(sumX) > C.panXsum) hits.push({ f: fs[fs.length - 1], t: +(fs[fs.length - 1] / fps).toFixed(2), k: 'motion-pan-x', s: key.split('|')[0] + ' · ' + key.split('|')[1].split('/').pop() + ` (за план ${Math.round(sumX)} px)`, over: +(Math.abs(sumX) - C.panXsum).toFixed(1), v: +sumX.toFixed(1), key });
    stats[key] = Object.fromEntries(Object.entries(st).map(([k, v]) => [k, +v.toFixed(3)]));
  }
  // группы: один ключ и одно нарушение в подряд идущих замерах → «с … по … с»
  const groups = [];
  const open = new Map();
  for (const h of hits.sort((a, b) => a.f - b.f)) {
    const id = `${h.k}|${h.s}`, g = open.get(id);
    if (g && h.f - g.last <= every * 3) { g.last = h.f; g.to = h.t; g.over = Math.max(g.over, h.over); g.peak = Math.abs(h.v) > Math.abs(g.peak) ? h.v : g.peak; }
    else { const n = { k: h.k, s: h.s, from: h.t, to: h.t, last: h.f, over: h.over, peak: h.v, r: [] }; open.set(id, n); groups.push(n); }
  }
  return { groups: groups.map(({ last, ...g }) => ({ ...g, what: MOTION_ROWS[g.k] })), stats };
};
