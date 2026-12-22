// Монтажёр, шаг 2 (Duet B, 19.12): переход ink — последний штрих уходящей сцены перетекает в первый штрих следующей.
// Чистые функции без remotion-рендера: сцены Duet A берут отсюда путь штриха на склейке (подключение — в Studio.tsx/scenes.tsx, это файлы A).
// Штрих меряется по длине (@remotion/paths), обе линии делятся на N равных точек, точки едут по кривой easeInOut из style/tokens.ts.
import { getLength, getPointAtLength } from '@remotion/paths';

/** N точек, равномерно по длине пути d. */
export const resample = (d, n = 64) => {
  const L = getLength(d);
  return Array.from({ length: n }, (_, i) => { const p = getPointAtLength(d, (L * i) / (n - 1)); return [p.x, p.y]; });
};

const bez = (p1x, p1y, p2x, p2y) => (x) => {
  x = Math.max(0, Math.min(1, x));
  let lo = 0, hi = 1, s = x;
  for (let i = 0; i < 24; i++) {
    s = (lo + hi) / 2;
    const bx = 3 * (1 - s) * (1 - s) * s * p1x + 3 * (1 - s) * s * s * p2x + s * s * s;
    if (bx < x) lo = s; else hi = s;
  }
  return 3 * (1 - s) * (1 - s) * s * p1y + 3 * (1 - s) * s * s * p2y + s * s * s;
};
export const easeInOut = bez(0.65, 0, 0.35, 1);   // = style/tokens.ts motion.ease.inOut

/** Доля перехода k (0…1) в момент t: половина до склейки at, половина после. */
export const carryK = (t, at, dur) => Math.max(0, Math.min(1, (t - (at - dur / 2)) / Math.max(1e-6, dur)));

/** Путь штриха на доле k: из fromD (обвод, ось, маркер) в toD (улица, ось, подчёркивание). Замкнутый обвод «раскрывается» в линию. */
export const inkCarry = (fromD, toD, k, n = 64) => {
  const a = resample(fromD, n), b = resample(toD, n), e = easeInOut(k);
  const pts = a.map((p, i) => [p[0] + (b[i][0] - p[0]) * e, p[1] + (b[i][1] - p[1]) * e]);
  return 'M' + pts.map((p) => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' L');
};

/** Толщина штриха на доле k: от толщины уходящего к толщине входящего. */
export const inkWidth = (wFrom, wTo, k) => wFrom + (wTo - wFrom) * easeInOut(k);
