// Данные карты для приёма «живая карта» (content/remotion/karta/): улицы, река, парки, дома вокруг места — из OpenStreetMap.
//   node tools/osm_fetch.mjs <slug> <lat> <lon> [--wide 3800] [--near 650]
//   node tools/osm_fetch.mjs <slug> <lat> <lon> --near 1800 --years   → work/osm/<slug>-years.json (дома с годами OSM для приёма sbor «город растёт»)
//   → content/remotion/karta/data/<slug>.json (метры от места, +x восток, +y юг; упрощено) + <slug>.osm-raw.json рядом (вне git)
// Канал — рабочий Chrome «C» (CDP 9222, фоновая вкладка, CLAUDE.md §8): запрос Overpass с его страницы, один заход = 2 запроса.
// Данные © участники OpenStreetMap, ODbL 1.0 — подпись в content/remotion/karta/LICENSE-DATA.md и в кадре сцены.
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
import { connectCDP } from './cdp_connect.mjs';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'content/remotion/karta/data');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function pw() { for (const b of ['content/remotion', '_private/mcp-browser']) { try { return createRequire(path.join(ROOT, b, 'package.json'))('playwright-core'); } catch {} } console.error('нет playwright-core'); process.exit(2); }

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? +args[i + 1] : d; };
const [slug, latS, lonS] = args;
if (!slug || !latS || !lonS) { console.error('node tools/osm_fetch.mjs <slug> <lat> <lon> [--wide м] [--near м]'); process.exit(2); }
const lat0 = +latS, lon0 = +lonS, WIDE = opt('--wide', 3800), NEAR = opt('--near', 650);

const Q_WIDE = `[out:json][timeout:90];(
 way(around:${WIDE},${lat0},${lon0})[highway~"^(motorway|trunk|primary|secondary|tertiary)$"];
 way(around:${WIDE},${lat0},${lon0})[waterway=river];
 way(around:${WIDE},${lat0},${lon0})[leisure=park];
 way(around:${WIDE},${lat0},${lon0})[landuse~"^(forest|grass)$"];
 way(around:${WIDE},${lat0},${lon0})[natural=wood];
);out geom qt;`;
const Q_NEAR = `[out:json][timeout:90];(
 way(around:${NEAR},${lat0},${lon0})[highway~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|pedestrian|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"];
 way(around:${NEAR},${lat0},${lon0})[building];
);out geom qt;`;

// --- проекция и упрощение ---
const KX = Math.cos(lat0 * Math.PI / 180) * 111320, KY = 110540;
const proj = (g) => g.map((p) => [(p.lon - lon0) * KX, -(p.lat - lat0) * KY]);
function dp(pts, tol) { // Дуглас — Пейкер
  if (pts.length < 3) return pts;
  const [a, b] = [pts[0], pts[pts.length - 1]];
  let best = -1, bi = 0; const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1e-9;
  for (let i = 1; i < pts.length - 1; i++) { const d = Math.abs(dy * pts[i][0] - dx * pts[i][1] + b[0] * a[1] - b[1] * a[0]) / L; if (d > best) { best = d; bi = i; } }
  if (best <= tol) return [a, b];
  return [...dp(pts.slice(0, bi + 1), tol).slice(0, -1), ...dp(pts.slice(bi), tol)];
}
function dpRing(pts, tol) { // замкнутое кольцо: у Пейкера начало = конец → делим по самой дальней точке
  if (pts.length < 4) return pts;
  let far = 1, best = -1; for (let i = 1; i < pts.length - 1; i++) { const d = Math.hypot(pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]); if (d > best) { best = d; far = i; } }
  return [...dp(pts.slice(0, far + 1), tol).slice(0, -1), ...dp(pts.slice(far), tol)];
}
const r1 = (pts) => pts.map(([x, y]) => [Math.round(x * 10) / 10, Math.round(y * 10) / 10]);
const ROAD_RANK = { motorway: 1, trunk: 1, primary: 2, secondary: 3, tertiary: 4, unclassified: 5, residential: 5, living_street: 5, pedestrian: 6 };
const rank = (h) => ROAD_RANK[h.replace('_link', '')] || 5;

function convert(wide, near) {
  const out = { slug, center: [lat0, lon0], wide_m: WIDE, near_m: NEAR, roads: [], water: [], parks: [], streets: [], buildings: [],
    attribution: '© OpenStreetMap contributors, ODbL 1.0', fetched: new Date().toISOString() };
  for (const e of wide.elements || []) {
    if (!e.geometry) continue; const t = e.tags || {}; const p = proj(e.geometry);
    if (t.highway) out.roads.push({ r: rank(t.highway), n: t['name:hy'] || t.name || '', p: r1(dp(p, 6)) });
    else if (t.waterway) out.water.push({ p: r1(dp(p, 6)) });
    else out.parks.push({ p: r1(dpRing(p, 8)) });
  }
  for (const e of near.elements || []) {
    if (!e.geometry) continue; const t = e.tags || {}; const p = proj(e.geometry);
    if (t.building) {
      const lv = +(t['building:levels'] || 0) || (t.height ? +t.height / 3.2 : 0) || 0;
      const cx = p.reduce((s, q) => s + q[0], 0) / p.length, cy = p.reduce((s, q) => s + q[1], 0) / p.length;
      out.buildings.push({ lv: Math.round(lv), c: [Math.round(cx), Math.round(cy)], p: r1(dpRing(p, 0.8)) });
    } else if (t.highway) out.streets.push({ r: rank(t.highway), n: t['name:hy'] || t.name || '', p: r1(dp(p, 1.5)) });
  }
  return out;
}

async function overpass(page, q, host) {
  // переход страницы по адресу запроса (как живой браузер): на fetch из вкладки overpass-api.de отвечает 406
  const url = host + '/api/interpreter?data=' + encodeURIComponent(q.replace(/\n/g, ''));
  const resp = await page.goto(url, { timeout: 120000, waitUntil: 'load' });
  const txt = resp ? await resp.text() : '';
  if (!resp || !resp.ok()) throw new Error('overpass ' + (resp && resp.status()) + ' ' + txt.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').slice(0, 200));
  try { return JSON.parse(txt); } catch { throw new Error('не JSON: ' + txt.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').slice(0, 400)); }
}

// ---------- запасной путь: векторные плитки OpenFreeMap (данные OSM, схема OpenMapTiles) ----------
// Overpass бывает недоступен (22.12: зеркала без базы, основной рвёт соединение) → берём 2×2 плитки z12 (город) и z14 (квартал).
function pbf(buf) { // минимальный разбор protobuf: {поле: [значения]}; длинные поля — Buffer
  const out = {}; let i = 0;
  const varint = () => { let r = 0, m = 1, b; do { b = buf[i++]; r += (b & 127) * m; m *= 128; } while (b & 128); return r; };
  while (i < buf.length) {
    const key = varint(), f = Math.floor(key / 8), w = key & 7; let v;
    if (w === 0) v = varint();
    else if (w === 2) { const n = varint(); v = buf.subarray(i, i + n); i += n; }
    else if (w === 1) { v = buf.readDoubleLE(i); i += 8; }
    else if (w === 5) { v = buf.readFloatLE(i); i += 4; }
    else throw new Error('pbf wire ' + w);
    (out[f] ||= []).push(v);
  }
  return out;
}
const packed = (b) => { const r = []; let i = 0; while (i < b.length) { let x = 0, m = 1, c; do { c = b[i++]; x += (c & 127) * m; m *= 128; } while (c & 128); r.push(x); } return r; };
const zz = (n) => (n % 2 ? -(n + 1) / 2 : n / 2);
function tileValue(b) { const v = pbf(b); if (v[1]) return v[1][0].toString(); if (v[2]) return v[2][0]; if (v[3]) return v[3][0]; if (v[4]) return v[4][0]; if (v[5]) return v[5][0]; if (v[6]) return zz(v[6][0]); if (v[7]) return !!v[7][0]; return null; }
function decodeTile(buf, tx, ty, z) {
  const layers = {};
  for (const lb of pbf(buf)[3] || []) {
    const L = pbf(lb); const name = L[1][0].toString(); const ext = L[5] ? L[5][0] : 4096;
    const keys = (L[3] || []).map((k) => k.toString()), vals = (L[4] || []).map(tileValue);
    const feats = [];
    for (const fb of L[2] || []) {
      const F = pbf(fb); const type = F[3] ? F[3][0] : 0; const tags = {};
      const t = F[2] ? packed(F[2][0]) : []; for (let k = 0; k < t.length; k += 2) tags[keys[t[k]]] = vals[t[k + 1]];
      const g = F[4] ? packed(F[4][0]) : []; const rings = []; let cur = null, x = 0, y = 0;
      for (let k = 0; k < g.length;) {
        const cmd = g[k] & 7, cnt = g[k] >> 3; k++;
        if (cmd === 7) { if (cur && cur.length) cur.push(cur[0]); continue; }
        for (let c = 0; c < cnt; c++) {
          x += zz(g[k++]); y += zz(g[k++]);
          if (cmd === 1) { cur = []; rings.push(cur); }
          const X = (tx + x / ext) / 2 ** z, Y = (ty + y / ext) / 2 ** z;
          cur.push({ lon: X * 360 - 180, lat: Math.atan(Math.sinh(Math.PI * (1 - 2 * Y))) * 180 / Math.PI, u: x, v: y });
        }
      }
      feats.push({ type, tags, rings });
    }
    layers[name] = feats;
  }
  return layers;
}
const ringArea = (r) => { let a = 0; for (let i = 0; i + 1 < r.length; i++) a += r[i].u * r[i + 1].v - r[i + 1].u * r[i].v; return a / 2; };
const TCLASS = { motorway: 'motorway', trunk: 'trunk', primary: 'primary', secondary: 'secondary', tertiary: 'tertiary', minor: 'residential' };
function tileXY(z) { const n = 2 ** z; const x = (lon0 + 180) / 360 * n; const lr = lat0 * Math.PI / 180; const y = (1 - Math.log(Math.tan(lr) + 1 / Math.cos(lr)) / Math.PI) / 2 * n; return [x, y]; }
function tiles2x2(z) { const [x, y] = tileXY(z); const x0 = Math.floor(x - 0.5), y0 = Math.floor(y - 0.5); return [[x0, y0], [x0 + 1, y0], [x0, y0 + 1], [x0 + 1, y0 + 1]]; }
async function fromTiles(page) {
  const tj = await page.goto('https://tiles.openfreemap.org/planet', { timeout: 30000 });
  const tmpl = JSON.parse(await tj.text()).tiles[0];
  const get = async (z, x, y) => { await sleep(600 + Math.random() * 900); const b64 = await page.evaluate(async (u) => { const r = await fetch(u); if (!r.ok) throw new Error('плитка ' + r.status); const a = new Uint8Array(await r.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 8192) s += String.fromCharCode(...a.subarray(i, i + 8192)); return btoa(s); }, tmpl.replace('{z}', z).replace('{x}', x).replace('{y}', y));
    return decodeTile(Buffer.from(b64, 'base64'), x, y, z); }; // плитка переходом страницы = «скачивание» → fetch с той же страницы
  const out = { slug, center: [lat0, lon0], wide_m: WIDE, near_m: NEAR, roads: [], water: [], parks: [], streets: [], buildings: [], source: 'OpenFreeMap vector tiles (OpenMapTiles schema)',
    attribution: '© OpenStreetMap contributors, ODbL 1.0 · OpenMapTiles · OpenFreeMap', fetched: new Date().toISOString() };
  const far = (p, R) => p.every(([x, y]) => Math.hypot(x, y) > R * 1.5) ;
  const polys = (f) => f.rings.filter((r) => r.length > 3 && ringArea(r) > 0); // наружные кольца (по часовой в плитке)
  for (const [x, y] of tiles2x2(12)) {
    const L = await get(12, x, y);
    for (const f of L.transportation || []) { const c = TCLASS[f.tags.class]; if (!c || f.tags.brunnel === 'tunnel') continue; for (const r of f.rings) { const p = proj(r); if (!far(p, WIDE)) out.roads.push({ r: rank(c), n: '', p: r1(dp(p, 6)) }); } }
    for (const f of L.waterway || []) { if (f.tags.class !== 'river') continue; for (const r of f.rings) out.water.push({ p: r1(dp(proj(r), 6)) }); }
    for (const f of L.water || []) for (const r of polys(f)) out.water.push({ poly: 1, p: r1(dpRing(proj(r), 6)) });
    for (const f of [...(L.park || []), ...(L.landcover || []).filter((q) => /wood|grass|forest/.test(q.tags.class))]) for (const r of polys(f)) out.parks.push({ p: r1(dpRing(proj(r), 8)) });
  }
  for (const [x, y] of tiles2x2(14)) {
    const L = await get(14, x, y);
    for (const f of L.transportation || []) { const c = TCLASS[f.tags.class]; if (!c || f.tags.brunnel === 'tunnel') continue; for (const r of f.rings) { const p = proj(r); if (!far(p, NEAR)) out.streets.push({ r: rank(c), n: '', p: r1(dp(p, 1.5)) }); } }
    for (const f of L.transportation_name || []) { const n = f.tags['name:hy'] || f.tags.name; if (!n) continue; for (const r of f.rings) { const p = proj(r); if (!far(p, NEAR)) out.streets.push({ r: 9, n, p: r1(dp(p, 3)) }); } }
    for (const f of L.building || []) for (const r of polys(f)) {
      const p = proj(r); const cx = p.reduce((s, q) => s + q[0], 0) / p.length, cy = p.reduce((s, q) => s + q[1], 0) / p.length;
      if (Math.hypot(cx, cy) > NEAR) continue;
      out.buildings.push({ lv: Math.round((+f.tags.render_height || 0) / 3.2), c: [Math.round(cx), Math.round(cy)], p: r1(dpRing(p, 0.8)) });
    }
  }
  // стык плиток режет дома на куски с одной стороны — куски одного дома лежат рядом, на вид это не мешает
  return out;
}

const { chromium } = pw();
const browser = await connectCDP(chromium);
const ctx = bgCtx(browser);
let code = 0;
try {
  const page = await ctx.newPage();
  // зеркала Overpass по очереди: основной сервер бывает перегружен
  if (args.includes('--years')) {
    // годы домов квартала (приём sbor «город растёт»): дома с тегами дат как есть в OSM; года нет — null (дом бледный), годы не выдумываются
    const Q = `[out:json][timeout:90];way(around:${NEAR},${lat0},${lon0})[building];out geom qt;`;
    let near = null;
    for (const h of ['https://overpass-api.de', 'https://overpass.kumi.systems', 'https://maps.mail.ru/osm/tools/overpass', 'https://overpass.private.coffee']) {
      try { near = await overpass(page, Q, h); console.log('Overpass:', h); break; } catch (e) { console.error('не вышло', h, String(e.message).split('\n')[0]); await sleep(4000); }
    }
    if (!near) throw new Error('Overpass недоступен — годов нет (плитки без дат)');
    const KEYS = ['start_date', 'building:start_date', 'construction_date', 'year_of_construction'];
    const year = (t) => { for (const k of KEYS) { const m = String(t[k] ?? '').match(/(1[5-9]\d\d|20\d\d)/); if (m) return { y: +m[1], k, v: t[k] }; } return null; };
    const out = { slug, center: [lat0, lon0], near_m: NEAR, buildings: [], attribution: '© OpenStreetMap contributors, ODbL 1.0', fetched: new Date().toISOString() };
    for (const e of near.elements || []) {
      if (!e.geometry) continue; const t = e.tags || {}, p = proj(e.geometry), yr = year(t);
      const cx = p.reduce((s, q) => s + q[0], 0) / p.length, cy = p.reduce((s, q) => s + q[1], 0) / p.length;
      out.buildings.push({ id: e.id, c: [Math.round(cx), Math.round(cy)], p: r1(dpRing(p, 0.8)), y: yr?.y ?? null, ...(yr ? { tag: `${yr.k}=${yr.v}` } : {}), ...(t.name ? { n: t['name:hy'] || t.name } : {}) });
    }
    const yd = path.join(ROOT, 'work/osm'); fs.mkdirSync(yd, { recursive: true });   // вне git (крупно; ODbL — подпись в посте)
    fs.writeFileSync(path.join(yd, `${slug}-years.json`), JSON.stringify(out));
    console.log(`OK ${slug}-years: домов ${out.buildings.length}, с годом ${out.buildings.filter((b) => b.y).length}`);
    await bgFinish(browser); process.exit(0);
  }
  let wide = null, near = null;
  for (const h of args.includes('--tiles') ? [] : ['https://overpass-api.de', 'https://overpass.private.coffee']) {
    try {
      wide = await overpass(page, Q_WIDE, h);
      await sleep(3000 + Math.random() * 5000); // бережно к общему серверу
      near = await overpass(page, Q_NEAR, h);
      console.log('Overpass:', h); break;
    } catch (e) { console.error('не вышло', h, String(e.message).split('\n')[0]); await sleep(4000); }
  }
  let data;
  fs.mkdirSync(OUT, { recursive: true });
  if (near && !args.includes('--tiles')) {
    fs.writeFileSync(path.join(ROOT, 'report/studio/scena-karta', `${slug}.osm-raw.json`), JSON.stringify({ wide, near }));
    data = convert(wide, near);
  } else { console.log('Overpass недоступен → плитки OpenFreeMap'); data = await fromTiles(page); }
  fs.writeFileSync(path.join(OUT, `${slug}.json`), JSON.stringify(data));
  console.log(`OK ${slug}: дорог ${data.roads.length}, рек ${data.water.length}, парков ${data.parks.length}, улиц ${data.streets.length}, домов ${data.buildings.length}`);
} catch (e) { console.error('ОШИБКА', e.message); code = 1; }
finally { await bgFinish(browser); }
process.exit(code);
