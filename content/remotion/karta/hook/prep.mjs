// Крючок «Крепость»: данные карты региона Петербург — Москва — Ереван из Natural Earth (суша 50m, общественное достояние).
//   node content/remotion/karta/hook/prep.mjs  →  content/remotion/karta/hook/data/region.json
// Координаты — км от места (крепость, та же точка, что у data/krepost.json): +x восток, +y юг; синусоидальная проекция
// (x = Δlon·cos φ), чтобы у Еревана масштаб совпал с уличными данными в метрах. Границ стран нет — только суша (lessons: спорные границы).
import fs from 'fs';
import path from 'path';

const HERE = path.dirname(new URL(import.meta.url).pathname);
const ROOT = path.resolve(HERE, '../../../..');
const SRC = path.join(ROOT, 'library/ready/maps-natural-earth/land-50m.json');
export const ORIGIN = { lat: 40.1762, lon: 44.4995 }; // Эриванская крепость, Сардарский дворец (у завода «Ной»)
export const CITIES = {
  petersburg: { lat: 59.9386, lon: 30.3141 },
  moscow: { lat: 55.7558, lon: 37.6173 },
  yerevan: { lat: 40.1762, lon: 44.4995 },
};
const BOX = { lon0: 18, lon1: 62, lat0: 33, lat1: 68 };
export const km = (lat, lon) => [(lon - ORIGIN.lon) * 111.32 * Math.cos((lat * Math.PI) / 180), -(lat - ORIGIN.lat) * 110.57];

function dp(pts, tol) { // Дуглас — Пейкер
  if (pts.length < 4) return pts;
  const keep = new Uint8Array(pts.length); keep[0] = keep[pts.length - 1] = 1;
  const st = [[0, pts.length - 1]];
  while (st.length) {
    const [a, b] = st.pop(); let md = 0, mi = -1;
    const [ax, ay] = pts[a], [bx, by] = pts[b], L = Math.hypot(bx - ax, by - ay);
    for (let i = a + 1; i < b; i++) {
      // замкнутое кольцо (a == b): расстояние до точки, а не до прямой — иначе всё «на прямой» и кольцо схлопывается
      const d = L < 1e-9 ? Math.hypot(pts[i][0] - ax, pts[i][1] - ay) : Math.abs((bx - ax) * (ay - pts[i][1]) - (ax - pts[i][0]) * (by - ay)) / L;
      if (d > md) { md = d; mi = i; }
    }
    if (md > tol) { keep[mi] = 1; st.push([a, mi], [mi, b]); }
  }
  return pts.filter((_, i) => keep[i]);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const topo = JSON.parse(fs.readFileSync(SRC, 'utf8'));
  const { scale, translate } = topo.transform;
  const arcs = topo.arcs.map((arc) => { let x = 0, y = 0; return arc.map(([dx, dy]) => { x += dx; y += dy; return [x * scale[0] + translate[0], y * scale[1] + translate[1]]; }); });
  const arcPts = (i) => (i >= 0 ? arcs[i] : arcs[~i].slice().reverse());
  const rings = [];
  for (const g of topo.objects.land.geometries) {
    const polys = g.type === 'Polygon' ? [g.arcs] : g.arcs;
    for (const poly of polys) for (const ring of poly) {
      let pts = []; for (const a of ring) { const p = arcPts(a); pts = pts.concat(pts.length ? p.slice(1) : p); }
      if (!pts.some(([lo, la]) => lo > BOX.lon0 && lo < BOX.lon1 && la > BOX.lat0 && la < BOX.lat1)) continue;
      const k = dp(pts.map(([lo, la]) => km(la, lo)), 1.5).map(([x, y]) => [Math.round(x * 10) / 10, Math.round(y * 10) / 10]);
      if (k.length > 3) rings.push(k);
    }
  }
  const cities = Object.fromEntries(Object.entries(CITIES).map(([k, c]) => [k, km(c.lat, c.lon).map((v) => Math.round(v * 10) / 10)]));
  const out = path.join(HERE, 'data/region.json');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, JSON.stringify({ origin: ORIGIN, units: 'km', land: rings, cities, source: 'Natural Earth land 50m (public domain) via world-atlas 2.0.2' }));
  console.log('region.json:', rings.length, 'колец,', rings.reduce((s, r) => s + r.length, 0), 'точек; города', JSON.stringify(cities));
}
