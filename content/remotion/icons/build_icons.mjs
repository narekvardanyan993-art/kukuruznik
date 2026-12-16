#!/usr/bin/env node
// icons-1612: собирает библиотеку иконок роликов из пакетов с открытой лицензией (Lucide ISC, Phosphor MIT, Tabler MIT,
// useAnimations MIT) по словарю icons/dict.json. Рисунков не рисует — только берёт пути из пакетов, красит и задаёт движение.
//   node content/remotion/icons/build_icons.mjs
// Пишет: icons/static.ts (4 стиля статичных), icons/lottie/<id>.json + icons/lottie.ts (анимации Lottie), icons/licenses/*.
// gen:<tabler-имя> — своя Lottie «рисуется штрихом» из пути Tabler (trim path + движение по смыслу), когда в useAnimations смысла нет.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const NM = path.join(HERE, '..', 'node_modules');
const require = createRequire(import.meta.url);
const DICT = JSON.parse(fs.readFileSync(path.join(HERE, 'dict.json'), 'utf8'));
const INK = [0x1e / 255, 0x1b / 255, 0x18 / 255, 1];            // вид C «Галерея»: ink #1E1B18

const svgFile = (set, name) => {
  if (set === 'lucide') return path.join(NM, 'lucide-static/icons', `${name}.svg`);
  if (set === 'tabler') return path.join(NM, '@tabler/icons/icons/outline', `${name}.svg`);
  if (set === 'phosphor-light') return path.join(NM, '@phosphor-icons/core/assets/light', `${name}-light.svg`);
  if (set === 'phosphor-duotone') return path.join(NM, '@phosphor-icons/core/assets/duotone', `${name}-duotone.svg`);
  throw new Error(set);
};
const body = (svg) => svg.replace(/<!--[\s\S]*?-->/g, '').replace(/^[\s\S]*?<svg[^>]*>/, '').replace(/<\/svg>[\s\S]*$/, '')
  .replace(/<path stroke="none" d="M0 0h24v24H0z" fill="none"\s*\/>/g, '').replace(/\s+/g, ' ').trim();

// ---------- статичные: 4 стиля ----------
const STATIC = {};
const used = new Set();
const ALL = [...DICT.meanings, ...(DICT.extra || [])];     // extra — значки старого шаблона без Lottie (Конд v7)
for (const m of ALL) {
  STATIC[m.id] = {};
  for (const [sid, st] of Object.entries(DICT.styles)) {
    const own = st.set.startsWith('phosphor') ? m.phosphor : m[st.set];
    const set = own ? st.set : 'tabler';
    const name = own ?? m.tabler;
    const f = svgFile(set, name);
    if (!fs.existsSync(f)) throw new Error(`нет файла ${f}`);
    let b = body(fs.readFileSync(f, 'utf8'));
    if (set === 'phosphor-duotone') b = b.replace(/opacity="0\.2"/g, 'fill="__ACCENT__" opacity="0.4"');
    const mode = set.startsWith('phosphor') ? 'fill' : 'stroke';
    STATIC[m.id][sid] = { src: `${set}:${name}`, fill: own ? false : true, mode, vb: mode === 'fill' ? '0 0 256 256' : '0 0 24 24', body: b };
    used.add(set.split('-')[0]);
  }
}

// ---------- SVG-путь → кубические кривые (для своих Lottie) ----------
const tok = (d) => d.match(/[a-zA-Z]|-?(?:\d*\.\d+|\d+\.?)(?:e-?\d+)?/g);
function arcToCubics(x1, y1, rx, ry, phi, fa, fs_, x2, y2) {
  // SVG arc → кубические сегменты (W3C F.6.5), phi в градусах
  const rad = (phi * Math.PI) / 180, cos = Math.cos(rad), sin = Math.sin(rad);
  const dx = (x1 - x2) / 2, dy = (y1 - y2) / 2;
  const x1p = cos * dx + sin * dy, y1p = -sin * dx + cos * dy;
  rx = Math.abs(rx); ry = Math.abs(ry);
  const lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry);
  if (lam > 1) { rx *= Math.sqrt(lam); ry *= Math.sqrt(lam); }
  const num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p;
  const den = rx * rx * y1p * y1p + ry * ry * x1p * x1p;
  let co = Math.sqrt(Math.max(0, num / den)); if (fa === fs_) co = -co;
  const cxp = (co * rx * y1p) / ry, cyp = (-co * ry * x1p) / rx;
  const cx = cos * cxp - sin * cyp + (x1 + x2) / 2, cy = sin * cxp + cos * cyp + (y1 + y2) / 2;
  const ang = (ux, uy, vx, vy) => { const a = Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy); return a; };
  let t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry);
  let dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry);
  if (!fs_ && dt > 0) dt -= 2 * Math.PI; else if (fs_ && dt < 0) dt += 2 * Math.PI;
  const n = Math.ceil(Math.abs(dt) / (Math.PI / 2)), step = dt / n, k = (4 / 3) * Math.tan(step / 4);
  const pt = (t) => [cx + rx * Math.cos(t) * cos - ry * Math.sin(t) * sin, cy + rx * Math.cos(t) * sin + ry * Math.sin(t) * cos];
  const dp = (t) => [-rx * Math.sin(t) * cos - ry * Math.cos(t) * sin, -rx * Math.sin(t) * sin + ry * Math.cos(t) * cos];
  const out = [];
  for (let i = 0; i < n; i++) {
    const a = t1 + i * step, b = a + step, p0 = pt(a), p1 = pt(b), d0 = dp(a), d1 = dp(b);
    out.push([[p0[0] + k * d0[0], p0[1] + k * d0[1]], [p1[0] - k * d1[0], p1[1] - k * d1[1]], p1]);
  }
  return out;
}
// путь → подпути [{v:[[x,y]], i:[[dx,dy]], o:[[dx,dy]], c:bool}] в формате Lottie (касательные относительно вершины)
function pathToLottie(d) {
  const t = tok(d); let i = 0, cmd = '', x = 0, y = 0, sx = 0, sy = 0;
  const subs = []; let cur = null;
  const num = () => +t[i++];
  const start = (px, py) => { cur = { v: [[px, py]], i: [[0, 0]], o: [[0, 0]], c: false }; subs.push(cur); sx = px; sy = py; };
  const line = (px, py) => { cur.v.push([px, py]); cur.i.push([0, 0]); cur.o.push([0, 0]); };
  const cubic = (c1, c2, p) => { const L = cur.v.length - 1; cur.o[L] = [c1[0] - cur.v[L][0], c1[1] - cur.v[L][1]]; cur.v.push(p); cur.i.push([c2[0] - p[0], c2[1] - p[1]]); cur.o.push([0, 0]); };
  while (i < t.length) {
    if (/[a-zA-Z]/.test(t[i])) cmd = t[i++];
    const rel = cmd === cmd.toLowerCase(), C = cmd.toUpperCase();
    const ox = rel ? x : 0, oy = rel ? y : 0;
    if (C === 'M') { x = ox + num(); y = oy + num(); start(x, y); cmd = rel ? 'l' : 'L'; }
    else if (C === 'L') { x = ox + num(); y = oy + num(); line(x, y); }
    else if (C === 'H') { x = (rel ? x : 0) + num(); line(x, y); }
    else if (C === 'V') { y = (rel ? y : 0) + num(); line(x, y); }
    else if (C === 'C') { const c1 = [ox + num(), oy + num()], c2 = [ox + num(), oy + num()]; x = ox + num(); y = oy + num(); cubic(c1, c2, [x, y]); }
    else if (C === 'A') {
      const rx = num(), ry = num(), ph = num(), fa = num(), fsw = num(); const nx = ox + num(), ny = oy + num();
      for (const [c1, c2, p] of arcToCubics(x, y, rx, ry, ph, fa, fsw, nx, ny)) cubic(c1, c2, p);
      x = nx; y = ny;
    } else if (C === 'Z') {
      const L = cur.v.length - 1;
      if (Math.hypot(cur.v[L][0] - sx, cur.v[L][1] - sy) < 1e-6 && L > 0) { cur.i[0] = cur.i[L]; cur.v.pop(); cur.i.pop(); cur.o.pop(); }
      cur.c = true; x = sx; y = sy;
    } else throw new Error(`команда пути ${cmd} не поддержана: ${d}`);
  }
  return subs;
}
const r2 = (a) => a.map((p) => p.map((v) => +v.toFixed(3)));

// ---------- своя Lottie: штрих рисуется по очереди, потом движение по смыслу ----------
const FPS = 30;
const ease = { o: { x: [0.33], y: [0] }, i: { x: [0.2], y: [1] } };
const kf = (pairs) => ({ a: 1, k: pairs.map(([t, s], j) => (j < pairs.length - 1 ? { t, s: [].concat(s), ...ease } : { t, s: [].concat(s) })) });
const st0 = (v) => ({ a: 0, k: v });
function genLottie(name, motion) {
  const svg = fs.readFileSync(svgFile('tabler', name), 'utf8');
  const ds = [...body(svg).matchAll(/d="([^"]+)"/g)].map((m) => m[1]);
  const OP = 60;                                     // 2 с: рисование ~0,9 с, движение, покой
  const groups = ds.map((d, gi) => {
    const subs = pathToLottie(d);
    const t0 = 2 + gi * 5, t1 = t0 + 14;
    const tr = { ty: 'tr', p: st0([0, 0]), a: st0([0, 0]), s: st0([100, 100]), r: st0(0), o: st0(100), sk: st0(0), sa: st0(0) };
    const mv = motion?.[gi];
    if (mv) { tr.a = st0(mv.anchor); tr.p = st0(mv.anchor); tr.r = kf(mv.r); }
    return {
      ty: 'gr', nm: `p${gi}`, it: [
        ...subs.map((s, si) => ({ ty: 'sh', nm: `s${si}`, ks: st0({ c: s.c, v: r2(s.v), i: r2(s.i), o: r2(s.o) }) })),
        { ty: 'tm', nm: 'draw', s: st0(0), e: kf([[t0, 0], [t1, 100]]), o: st0(0), m: 1 },
        { ty: 'st', nm: 'ink', c: st0(INK), o: st0(100), w: st0(2), lc: 2, lj: 2, ml: 4 },
        tr,
      ],
    };
  });
  return {
    v: '5.7.0', fr: FPS, ip: 0, op: OP, w: 32, h: 32, nm: `chka-${name}`, ddd: 0, assets: [],
    meta: { g: 'chka.am build_icons.mjs', a: `paths: Tabler Icons (MIT) «${name}»` },
    layers: [{ ddd: 0, ind: 1, ty: 4, nm: name, sr: 1, ao: 0, bm: 0, ip: 0, op: OP, st: 0,
      ks: { o: st0(100), r: st0(0), p: st0([16, 16, 0]), a: st0([12, 12, 0]), s: st0([100, 100, 100]) }, shapes: groups }],
  };
}
// холст 32 с полем 4 и штрих 2 — как у useAnimations (иначе своя иконка крупнее и жирнее соседей)
// движение по смыслу: у крана качается крюк (путь 3) вокруг конца стрелы; у арки — без качания (спокойный «след»)
const MOTION = {
  crane: { 3: { anchor: [17, 9], r: [[28, 0], [36, 9], [44, -6], [51, 3], [57, 0]] } },
  'building-arch': null,
};

// ---------- Lottie: useAnimations (MIT) или своя ----------
const recolor = (o) => {
  if (Array.isArray(o)) { o.forEach(recolor); return; }
  if (!o || typeof o !== 'object') return;
  if ((o.ty === 'st' || o.ty === 'fl') && o.c && o.c.a === 0) o.c.k = INK;
  for (const v of Object.values(o)) recolor(v);
};
const LOTTIE = {};
const catalog = JSON.parse(fs.readFileSync(path.join(NM, 'react-useanimations/catalog.json'), 'utf8'));
fs.mkdirSync(path.join(HERE, 'lottie'), { recursive: true });
for (const m of DICT.meanings) {
  const [kind, name] = m.lottie.split(':');
  let anim, src;
  if (kind === 'ua') {
    const c = catalog.find((x) => x.name === name);
    if (!c) throw new Error(`useAnimations: нет ${name}`);
    anim = JSON.parse(JSON.stringify(require(path.join(NM, 'react-useanimations/lib', `${name}.js`)).default.animationData));
    recolor(anim);
    src = `useAnimations (MIT) «${name}», ${c.interaction}`;
  } else {
    anim = genLottie(name, MOTION[name]);
    src = `своя Lottie из пути Tabler (MIT) «${name}»`;
  }
  fs.writeFileSync(path.join(HERE, 'lottie', `${m.id}.json`), JSON.stringify(anim));
  LOTTIE[m.id] = { src, w: anim.w, h: anim.h, op: anim.op, fr: anim.fr };
}

// ---------- запись ----------
const head = '// СОБРАНО icons/build_icons.mjs из icons/dict.json — руками не править.\n';
fs.writeFileSync(path.join(HERE, 'static.ts'), head +
  'export type IconStyle = \'A\' | \'B\' | \'C\' | \'D\';\n' +
  'export type StaticIconData = { src: string; fill: boolean; mode: \'stroke\' | \'fill\'; vb: string; body: string };\n' +
  `export const STYLES = ${JSON.stringify(DICT.styles, null, 1)} as const;\n` +
  `export const MEANINGS = ${JSON.stringify(DICT.meanings.map((m) => ({ id: m.id, ru: m.ru, old: m.old })), null, 1)} as const;\n` +
  `export const EXTRA = ${JSON.stringify((DICT.extra || []).map((m) => ({ id: m.id, ru: m.ru, old: m.old })), null, 1)} as const;\n` +
  `export const STATIC: Record<string, Record<IconStyle, StaticIconData>> = ${JSON.stringify(STATIC, null, 1)};\n`);
fs.writeFileSync(path.join(HERE, 'lottie.ts'), head +
  DICT.meanings.map((m) => `import ${m.id} from './lottie/${m.id}.json';`).join('\n') + '\n' +
  `export const LOTTIE_META = ${JSON.stringify(LOTTIE, null, 1)};\n` +
  `export const LOTTIE: Record<string, any> = { ${DICT.meanings.map((m) => m.id).join(', ')} };\n`);
// лицензии — полный текст рядом с данными
const LIC = { 'LICENSE-lucide.txt': 'lucide-static/LICENSE', 'LICENSE-phosphor.txt': '@phosphor-icons/core/LICENSE', 'LICENSE-tabler.txt': '@tabler/icons/LICENSE', 'LICENSE-useanimations.txt': 'react-useanimations/LICENSE' };
fs.mkdirSync(path.join(HERE, 'licenses'), { recursive: true });
for (const [to, from] of Object.entries(LIC)) {
  const f = path.join(NM, from);
  if (!fs.existsSync(f)) throw new Error(`нет лицензии ${f}`);
  fs.copyFileSync(f, path.join(HERE, 'licenses', to));
}
console.log(JSON.stringify({ meanings: DICT.meanings.length, extra: (DICT.extra || []).length, styles: Object.keys(DICT.styles).length, lottie: LOTTIE }, null, 1));
