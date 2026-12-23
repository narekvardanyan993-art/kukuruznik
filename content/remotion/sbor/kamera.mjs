// Камера мира-карты сборки sbor: чистые функции без fs (их читают plan.mjs и кадр Mir.tsx в браузере).
// Мир — метры от первого места (+x восток, +y юг). Камера: центр (x, y) — точка мира, которая стоит в ANCHOR кадра; s — пикс/м; b — поворот; tilt — наклон.
// Движение только со смыслом: камера летит к месту, о котором говорит голос, и там стоит (дрейфа и качания нет).
export const ANCHOR = [500, 1290];   // точка места в кадре: у подножия карточки снимка (низ окна смысла 1240)
export const PERSP = 1600;

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;

/** cubic-bezier(x1, y1, x2, y2) как в CSS: x → y (Ньютон + деление пополам). */
export function bezier(x1, y1, x2, y2) {
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const X = (u) => ((ax * u + bx) * u + cx) * u, Y = (u) => ((ay * u + by) * u + cy) * u, dX = (u) => (3 * ax * u + 2 * bx) * u + cx;
  return (x) => {
    x = clamp(x);
    let u = x;
    for (let i = 0; i < 8; i++) { const d = dX(u); if (Math.abs(d) < 1e-6) break; const nu = u - (X(u) - x) / d; if (nu < 0 || nu > 1) break; u = nu; }
    let lo = 0, hi = 1;
    for (let i = 0; i < 30 && Math.abs(X(u) - x) > 1e-7; i++) { if (X(u) < x) lo = u; else hi = u; u = (lo + hi) / 2; }
    return Y(u);
  };
}
// перелёт: быстрый старт, мягкая посадка (docs/VIDEO.md «Кривые»)
export const flyEase = bezier(0.34, 0, 0.12, 1);

/** Где камера в момент t. cam = { init: {x,y,s,b,tilt}, keys: [{t0, t1, to: {x,y,s,b,tilt}, fit?: s}] } по времени. */
export function camAt(cam, t) {
  let cur = { ...cam.init };
  for (const k of cam.keys) {
    if (t < k.t0) break;
    const a = cur, b = k.to;
    if (t >= k.t1) { cur = { ...b }; continue; }
    const e = flyEase((t - k.t0) / (k.t1 - k.t0));
    // масштаб по логарифму; далёкий перелёт — дугой: на середине видно оба места (fit), потом снова ближе
    const la = Math.log(a.s), lb = Math.log(b.s);
    const bump = k.fit ? Math.max(0, (la + lb) / 2 - Math.log(k.fit)) : 0;
    const ls = lerp(la, lb, e) - bump * 4 * e * (1 - e);
    return { x: lerp(a.x, b.x, e), y: lerp(a.y, b.y, e), s: Math.exp(ls), b: lerp(a.b, b.b, e), tilt: lerp(a.tilt, b.tilt, e) };
  }
  return cur;
}

const rot = (v, deg) => { const r = (deg * Math.PI) / 180, c = Math.cos(r), s = Math.sin(r); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c]; };
/** Точка мира → кадр (тот же наклон, что CSS у плоскости карты). f — масштаб перспективы в этой точке. */
export function project(c, w) {
  const v = rot([(w[0] - c.x) * c.s, (w[1] - c.y) * c.s], c.b);
  const q = [ANCHOR[0] + v[0], ANCHOR[1] + v[1]];
  const tr = (c.tilt * Math.PI) / 180, dy = q[1] - ANCHOR[1];
  const f = PERSP / (PERSP - dy * Math.sin(tr));
  return { x: ANCHOR[0] + (q[0] - ANCHOR[0]) * f, y: ANCHOR[1] + dy * Math.cos(tr) * f, f };
}

/** Где на экране дальний край плоскости карты (её верх top, px плоскости) при наклоне tilt: там была ровная черта (y ≈ 272 при 46°). */
export function farEdgeY(tilt, top) {
  const tr = (tilt * Math.PI) / 180, dy = top - ANCHOR[1], f = PERSP / (PERSP - dy * Math.sin(tr));
  return ANCHOR[1] + dy * Math.cos(tr) * f;
}
/** Маска плоскости карты на экране: до края и чуть ниже — прозрачно, дальше плавно тает в бумагу (без черты). */
export function horizonFade(tilt, top) {
  const e = Math.max(-200, farEdgeY(tilt, top));
  return { edge: e, stops: [[0, 0], [e + 6, 0], [e + 90, 0.35], [e + 230, 1]] };
}
