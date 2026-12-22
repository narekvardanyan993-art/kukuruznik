#!/usr/bin/env node
// Монтажёр, шаг 2: улицы OpenStreetMap (ответ Overpass «out geom») → сцена map в board.json.
// Из облака Overpass закрыт — запрос делается на Маке одной командой (см. «ОТВЕТ A-СТ2»), файл кладётся в content/studio/ИМЯ/osm.json.
//   node content/remotion/src/scenes/osm_streets.mjs content/studio/ИМЯ/osm.json --board content/studio/ИМЯ/board.json --scene s2
// major — primary/secondary/trunk/tertiary, minor — residential и прочие; куски одной улицы склеиваются по общему концу;
// точки прореживаются (шаг ≥ 0,00004°), остаются ≤ maxStreets самых длинных (главные первыми).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const MAJOR = /^(trunk|primary|secondary|tertiary)(_link)?$/;
export const osmToStreets = (osm, { maxStreets = 24, minStep = 0.00004 } = {}) => {
  const ways = (osm.elements ?? []).filter((e) => e.type === 'way' && e.geometry?.length > 1 && e.tags?.highway);
  const lines = ways.map((w) => ({ name: w.tags['name:hy'] ?? w.tags.name ?? '', kind: MAJOR.test(w.tags.highway) ? 'major' : 'minor', pts: w.geometry.map((g) => [g.lon, g.lat]) }));
  // склейка кусков с одним именем по совпадающим концам
  const eq = (a, b) => Math.abs(a[0] - b[0]) < 1e-7 && Math.abs(a[1] - b[1]) < 1e-7;
  let merged = true;
  while (merged) {
    merged = false;
    outer: for (let i = 0; i < lines.length; i++) for (let j = 0; j < lines.length; j++) {
      if (i === j || !lines[i].name || lines[i].name !== lines[j].name) continue;
      const A = lines[i].pts, B = lines[j].pts;
      let pts = null;
      if (eq(A[A.length - 1], B[0])) pts = [...A, ...B.slice(1)];
      else if (eq(A[A.length - 1], B[B.length - 1])) pts = [...A, ...B.slice(0, -1).reverse()];
      if (pts) { lines[i].pts = pts; lines.splice(j, 1); merged = true; break outer; }
    }
  }
  const len = (p) => p.slice(1).reduce((a, q, k) => a + Math.hypot(q[0] - p[k][0], q[1] - p[k][1]), 0);
  for (const l of lines) l.pts = l.pts.filter((q, k, arr) => k === 0 || k === arr.length - 1 || Math.hypot(q[0] - arr[k - 1][0], q[1] - arr[k - 1][1]) >= minStep)
    .map((q) => [+q[0].toFixed(6), +q[1].toFixed(6)]);
  lines.sort((a, b) => (a.kind === b.kind ? len(b.pts) - len(a.pts) : a.kind === 'major' ? -1 : 1));
  const keep = lines.slice(0, maxStreets);
  const all = keep.flatMap((l) => l.pts);
  const bbox = [Math.min(...all.map((q) => q[0])), Math.min(...all.map((q) => q[1])), Math.max(...all.map((q) => q[0])), Math.max(...all.map((q) => q[1]))];
  return { bbox, streets: keep };
};

if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
  const a = process.argv.slice(2), opt = (n) => { const i = a.indexOf(n); return i >= 0 ? a[i + 1] : null; };
  const res = osmToStreets(JSON.parse(fs.readFileSync(a[0], 'utf8')));
  const bp = opt('--board');
  if (!bp) { console.log(JSON.stringify(res)); process.exit(0); }
  const b = JSON.parse(fs.readFileSync(bp, 'utf8'));
  const s = b.scenes.find((x) => x.id === opt('--scene') && x.type === 'map');
  if (!s) { console.error('нет сцены map с таким id'); process.exit(1); }
  Object.assign(s.p, { source: 'osm', credit: '© OpenStreetMap', bbox: opt('--bbox') ? JSON.parse(opt('--bbox')) : res.bbox, streets: res.streets });
  fs.writeFileSync(bp, JSON.stringify(b, null, 1) + '\n');
  console.log(`карта ${s.id}: улиц ${res.streets.length}, bbox ${s.p.bbox.join(', ')} — проверь target.lon/lat и streetLabel.name`);
}
