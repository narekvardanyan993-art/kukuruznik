// Сборка роликов нового вида: живые съёмки + старые снимки + живая карта + текст. План готовит plan.mjs (build.mjs кладёт его в inputProps).
// Проход 2: мир ролика — карта (Mir.tsx) под всеми планами. Камера летит к месту, снимок встаёт крупно у метки (под ним улицы и дома),
// «до → сегодня» — раскрытие от предмета на той же точке; живая съёмка full — на весь экран.
// Код только двигает, режет и смешивает настоящие снимки и съёмки; рисует кодом только карту, линии и текст.
import React, { useEffect, useState } from 'react';
import { AbsoluteFill, Easing, Img, OffthreadVideo, Sequence, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
import { Mir, Pin, camOf, projectOf, useMirData, crit } from './Mir';
import { Stages, stageK } from './Priemy';

type Pt = [number, number];
type Rect = { x: number; y: number; w: number; h: number };
type Move = { type: 'light' | 'outline' | 'push' | 'lines' | 'melt' | 'plaster'; amount?: number; strokes?: number; dark?: number; file?: string; rate?: number; len?: number; d?: number; at?: Pt; r?: number; zoom?: number; path?: Pt[]; lines?: number[][]; per?: number; t0?: number; toff?: number;
  sharp?: boolean; thin?: boolean; inside?: 'b'; dim?: number; draw?: number; ray?: { from: Pt; to: Pt; w?: number } };
type Zoom = { at: Pt; z: number; t0: number; t1: number; d: number };
type Piece = { r: [number, number, number, number]; poly?: number[]; t: number; wave: number; rot: number; vx: number; vy: number };
type Razbor = { pieces: Piece[]; big: Pt[]; small: Pt[]; outside: [number, number]; smallSwap: [number, number] };
type Tag = { text?: string; from?: number; to?: number; ton?: number; dur?: number; t0: number; unit?: string; big?: boolean };
type Step = { kind: string; t0: number; d: number };
type TLine = { t0: number; base: number; tm: number; d: number; from: number; year: number; label: string; view: [number, number]; prevView: [number, number]; first: boolean; quake?: number;
  span?: { t0: number; text: string } };
type Drawing = { s1: number; s2: number; c1: Pt; c2: Pt; small: Pt; big: Pt; inset: number; grow: number; zoom: number; ready: number; tBig: number | null; start_big: boolean;
  hidden?: boolean; dn?: { t0: number; d: number; turns: number } | null;
  morph: { t0: number; d: number; path: Pt[] } | null };
export type PlanItem = {
  tl?: TLine; drawing?: Drawing;
  id: string; i: number; kind: 'photo' | 'video' | 'map' | 'final' | 'line' | 'draw'; start: number; end: number; place?: string; full?: boolean;
  file?: string; rect?: Rect; move?: Move; matchC?: Pt; meaning: string; inn?: Step; out?: Step | null; arrival?: number;
  label?: { t0: number; t1: number; sub?: number }; plate?: { t0: number };
  snowFile?: string; snowT?: { t0: number; t1: number; rate: number };
  askT?: { t0: number; t1: number; words: { w: string; s: number; e?: number }[] };
  file2?: string; razbor?: Razbor; tag?: Tag; labelText?: { hy: string; sub?: string }; move2?: Move; zoomCard?: Zoom[]; big?: boolean; reveal_ring?: boolean;
};
type Sub = { s: number; e: number; size: number; pos?: 'top' | 'bottom'; y?: number; words: { w: string; s: number; e?: number }[] };
type Place = { key: string; x: number; y: number; r: number; label: { hy: string; sub?: string } };
export type SborPlan = {
  name: string; fps: number; w: number; h: number; dur: number; win: { x0: number; x1: number; y0: number; y1: number }; anchor: Pt;
  layout: any; tlGeo?: { y: number; x0: number; x1: number }; places: Place[]; cam: any; pins: { place: string; t: number }[]; pinHide?: { place: string; t0: number; t1: number }[]; rings: { place: string; t: number }[]; plans: PlanItem[]; subs: Sub[];
  cover?: { plan: string; t: number; title: string[]; card: { y0: number; y1: number }; title_box: { y0: number; y1: number; size: number }; pos?: Pt };
};
export type SborProps = { plan: SborPlan };

const C = { ink: '#1d1714', accent: '#c8412b', gold: '#f2c46d', cream: '#f8f1e3', plate: 'rgba(38,28,20,0.92)' };
const SHADOW = '0 1px 1px rgba(40,25,10,.22), 0 7px 8px rgba(40,25,10,.18), 0 26px 30px rgba(40,25,10,.22), 0 60px 70px rgba(40,25,10,.28)';

const FONTS: [string, string, string][] = [['SArmBlack', 'NotoSansArmenian-Black.woff2', '900'], ['SArmMed', 'NotoSansArmenian-Medium.woff2', '500'], ['SSerif', 'NotoSerif-latin-var.woff2', '100 900']];
let fontsReady: Promise<void> | null = null;
const loadFonts = () => (fontsReady ??= Promise.all(FONTS.map(async ([fam, file, w]) => {
  const f = new FontFace(fam, `url(${staticFile('fonts/' + file)})`, { weight: w }); await f.load(); (document.fonts as any).add(f);
})).then(() => undefined));

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const seg = (t: number, a: number, d: number) => clamp((t - a) / d);
// золото слова гаснет, когда слово отзвучало (e — конец звучания; у числа — конец последнего его слова), но не позже начала следующего
const goldOff = (ws: { s: number; e?: number }[], i: number) => Math.min(ws[i + 1] ? ws[i + 1].s - 0.04 : 1e9, (ws[i].e ?? ws[i].s + 0.6) + 0.04);
// быстрый старт, мягкая посадка (docs/VIDEO.md «Кривые»); переход — inOut студии
const land = Easing.bezier(0.2, 0.7, 0.15, 1);
const inOut = Easing.bezier(0.65, 0, 0.35, 1);

/** Гладкая замкнутая линия через точки (Катмулл — Ром, центростремительная → кривые Безье): обводка идёт по краю предмета без изломов. */
export function smoothPath(p: Pt[]): string {
  const n = p.length, P = (i: number) => p[(i + n) % n];
  const d = (a: Pt, b: Pt) => Math.pow(Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-6, 0.5);
  let s = `M${P(0)[0].toFixed(2)} ${P(0)[1].toFixed(2)}`;
  for (let i = 0; i < n; i++) {
    const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
    const d1 = d(p0, p1), d2 = d(p1, p2), d3 = d(p2, p3);
    const c1: Pt = [p1[0] + ((p2[0] - p0[0]) / (d1 + d2)) * d2 / 3 * 1, p1[1] + ((p2[1] - p0[1]) / (d1 + d2)) * d2 / 3];
    const c2: Pt = [p2[0] - ((p3[0] - p1[0]) / (d2 + d3)) * d2 / 3, p2[1] - ((p3[1] - p1[1]) / (d2 + d3)) * d2 / 3];
    s += `C${c1[0].toFixed(2)} ${c1[1].toFixed(2)} ${c2[0].toFixed(2)} ${c2[1].toFixed(2)} ${p2[0].toFixed(2)} ${p2[1].toFixed(2)}`;
  }
  return s + 'Z';
}

/** Насколько карточка плана стоит (0 — свёрнута в метку, 1 — стоит) и как вошла. */
function cardK(q: PlanItem, t: number) {
  const inn = q.inn!, out = q.out;
  const kin = inn.kind === 'rise' ? land(seg(t, inn.t0, inn.d)) : 1;
  const kout = out?.kind === 'fold' ? 1 - inOut(seg(t, out.t0, out.d)) : 1;
  const reveal = inn.kind === 'reveal' ? inOut(seg(t, inn.t0, inn.d)) : 1;
  const visible = t >= inn.t0 && (!out || t < out.t0 + out.d + 0.02);
  return { k: Math.min(kin, kout), reveal, visible };
}

const ptsOf = (P: Pt[]) => P.map((p) => `${p[0]},${p[1]}`).join(' ');
const gray = (v: number) => { const c = Math.round(clamp(v) * 255); return `rgb(${c},${c},${c})`; };
const FALL = 1.25, G = 2600;
// кусок разбора: ломаный край (кровля, небо) или прямоугольник по швам кладки
const PieceShape: React.FC<{ p: Piece } & React.SVGProps<SVGElement>> = ({ p, ...rest }) => {
  if (p.poly) { const a = p.poly, pts: string[] = []; for (let i = 0; i < a.length; i += 2) pts.push(`${a[i]},${a[i + 1]}`); return <polygon points={pts.join(' ')} {...(rest as any)} />; }
  return <rect x={p.r[0]} y={p.r[1]} width={p.r[2]} height={p.r[3]} {...(rest as any)} />;
};

/** Главный кадр (два настоящих снимка одной точки, B совмещён в кадр A): большая церковь уходит кусками по рядам кладки,
 *  под ними — второй снимок; маленькая стоит на месте. Куски — пиксели снимка A (только режутся и падают), ничего не дорисовано. */
const RazborImg: React.FC<{ q: PlanItem; t: number }> = ({ q, t }) => {
  const r = q.rect!, Z = q.razbor!, id = q.id.replace(/[^a-z0-9]/gi, '');
  const A = staticFile(q.file!), B = staticFile(q.file2!);
  const dO = smoother(seg(t, Z.outside[0], Math.max(0.01, Z.outside[1] - Z.outside[0])));
  const dS = smoother(seg(t, Z.smallSwap[0], Z.smallSwap[1]));
  const gone = Z.pieces.filter((p) => t >= p.t);
  const falling = gone.map((p, i) => ({ p, i })).filter(({ p }) => t < p.t + FALL);
  const full = { x: 0, y: 0, width: r.w, height: r.h };
  return (
    <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0 }}>
      <defs>
        <clipPath id={`big-${id}`}><polygon points={ptsOf(Z.big)} /></clipPath>
        <clipPath id={`sm-${id}`}><polygon points={ptsOf(Z.small)} /></clipPath>
        <filter id={`soft-${id}`} x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation={7} /></filter>
        <mask id={`mA-${id}`} maskUnits="userSpaceOnUse" {...full}>
          <rect {...full} fill={gray(1 - dO)} />
          {/* край силуэта большой — мягкий: снаружи небо и земля k1 медленно становятся k2, без черты по краю */}
          <polygon points={ptsOf(Z.big)} fill="#fff" filter={`url(#soft-${id})`} />
          <g clipPath={`url(#big-${id})`}>{gone.map((p, k) => <PieceShape key={k} p={p} fill="#000" stroke="#000" strokeWidth={1.6} />)}</g>
          <polygon points={ptsOf(Z.small)} fill={gray(1 - dS)} />
        </mask>
        {falling.map(({ p, i }) => (
          <mask key={i} id={`mp-${id}-${i}`} maskUnits="userSpaceOnUse" x={-r.w} y={-r.h} width={3 * r.w} height={3 * r.h}>
            <g clipPath={`url(#big-${id})`}><PieceShape p={p} fill="#fff" /></g>
            <polygon points={ptsOf(Z.small)} fill="#000" />
          </mask>
        ))}
      </defs>
      <image href={B} {...full} preserveAspectRatio="none" />
      <image href={A} {...full} preserveAspectRatio="none" mask={`url(#mA-${id})`} />
      {falling.map(({ p, i }) => {
        const u = t - p.t, dx = p.vx * u, dy = p.vy * u + 0.5 * G * u * u, rot = p.rot * u * 1.5;
        const cx = p.r[0] + p.r[2] / 2, cy = p.r[1] + p.r[3] / 2;
        return (
          <g key={i} transform={`translate(${dx.toFixed(2)} ${dy.toFixed(2)}) rotate(${rot.toFixed(3)} ${cx.toFixed(1)} ${cy.toFixed(1)})`} style={{ filter: 'drop-shadow(0 5px 5px rgba(25,12,4,.45))' }}>
            <image href={A} {...full} preserveAspectRatio="none" mask={`url(#mp-${id}-${i})`} />
          </g>
        );
      })}
      {/* маленькая — впереди: задняя стена большой падает за ней */}
      {falling.length ? (
        <g clipPath={`url(#sm-${id})`}>
          <image href={B} {...full} preserveAspectRatio="none" />
          <image href={A} {...full} preserveAspectRatio="none" opacity={1 - dS} />
        </g>
      ) : null}
    </svg>
  );
};

/** Ярлык на карточке: год (1936) или счёт лет (1694 → 1936 на слове). Появляется плавно, стоит. */
const TagPlate: React.FC<{ tag: Tag & { settle?: number }; t: number; mat: number; w: number }> = ({ tag, t, mat, w }) => {
  const a = land(seg(t, tag.t0, 0.45));
  if (a <= 0) return null;
  const val = tag.from != null ? String(Math.round(lerp(tag.from, tag.to!, inOut(seg(t, tag.ton!, tag.dur ?? 1.5))))) : tag.text!;
  const arm = /[\u0530-\u058F]/.test(val);
  // счёт лет — событие: крупно посередине верха карточки, потом (на начале обводки) садится в угол
  const big = tag.from != null ? 1 - land(seg(t, tag.settle ?? 1e9, 0.5)) : 0;
  const fs0 = arm ? 46 : 64, fs = lerp(fs0, 132, big);
  // счёт — цифры одной ширины (плашка не прыгает), единица (տարի) мельче рядом; крупный счёт — по середине карточки
  const digits = tag.from != null ? String(tag.to).length : 0;
  const left = lerp(mat + 22, w / 2, big), top = lerp(mat + 22, mat + 40, big);
  return (
    <div style={{ position: 'absolute', left, top, padding: arm ? '10px 22px 14px' : '6px 22px 10px', borderRadius: lerp(16, 26, big), background: 'rgba(29,23,20,0.9)',
      color: '#f8efdc', fontFamily: arm ? 'SArmBlack' : 'SSerif', fontWeight: 700, fontSize: fs, lineHeight: 1.05, letterSpacing: arm ? 0 : 1, whiteSpace: 'nowrap',
      fontVariantNumeric: 'tabular-nums', boxShadow: '0 2px 3px rgba(20,10,5,.3), 0 12px 26px rgba(20,10,5,.3)', display: 'flex', alignItems: 'baseline', gap: fs * 0.22,
      opacity: clamp(a * 2), transform: `translateX(${(-50 * big).toFixed(3)}%) translateY(${((1 - a) * -18).toFixed(2)}px)` }}>
      <span style={{ display: 'inline-block', minWidth: digits ? `${digits * 0.62}em` : undefined, textAlign: 'right' }}>{val}</span>
      {tag.unit ? <span style={{ fontFamily: 'SArmBlack', fontSize: fs * 0.4, letterSpacing: 0 }}>{tag.unit}</span> : null}
    </div>
  );
};

/** Свет по строкам надписи: тёплая полоса идёт по каждой строке слева направо, прочитанное остаётся светлым, вокруг — тише. */
const Lines: React.FC<{ m: Move; t: number; r: Rect }> = ({ m, t, r }) => {
  const L = m.lines!, per = m.per ?? 0.9, t0 = m.t0 ?? 0;
  const dimK = land(seg(t, t0 - 0.2, 0.5));
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, background: 'rgba(28,18,10,0.42)', opacity: dimK }} />
      {L.map(([x0, y0, x1, y1], i) => {
        const u = inOut(seg(t, t0 + i * per, per)), X0 = x0 * r.w, X1 = x1 * r.w, Y0 = y0 * r.h, Y1 = y1 * r.h, hgt = Y1 - Y0;
        if (u <= 0) return null;
        const head = X0 + (X1 - X0) * u;
        return (
          <React.Fragment key={i}>
            <div style={{ position: 'absolute', left: X0 - hgt * 0.3, top: Y0 - hgt * 0.15, width: head - X0 + hgt * 0.3, height: hgt * 1.3, borderRadius: hgt * 0.5,
              background: 'rgba(255,232,190,0.30)', mixBlendMode: 'screen', boxShadow: `0 0 ${hgt * 0.6}px rgba(255,226,170,0.35)` }} />
            {u < 1 ? <div style={{ position: 'absolute', left: head - hgt, top: Y0 - hgt * 0.4, width: hgt * 2, height: hgt * 1.8, borderRadius: '50%',
              background: 'radial-gradient(closest-side, rgba(255,238,200,0.75), rgba(255,238,200,0))', mixBlendMode: 'screen' }} /> : null}
          </React.Fragment>
        );
      })}
    </>
  );
};

/** Деталь: наезд на часть снимка (точка at — к середине карточки, без пустых краёв), стоит, обратно к целому. Возвращает scale и origin (px). */
function zoomOf(zs: Zoom[] | undefined, t: number, r: Rect) {
  for (const z of zs ?? []) {
    const k = land(seg(t, z.t0, z.d)) * (1 - inOut(seg(t, z.t1, z.d)));
    if (k <= 0) continue;
    // конечное положение: X' = z·X + T, точка at → середина, края снимка не уходят внутрь карточки
    const T = [0, 1].map((i) => { const L = i ? r.h : r.w; return clamp(L / 2 - z.z * z.at[i] * L, L - z.z * L, 0); });
    const O = T.map((v) => v / (1 - z.z));
    return { s: 1 + (z.z - 1) * k, ox: O[0], oy: O[1] };
  }
  return { s: 1, ox: 0, oy: 0 };
}

const linePath = (p: Pt[]) => 'M' + p.map((q) => `${q[0].toFixed(2)} ${q[1].toFixed(2)}`).join(' L') + ' Z';

/** Движение со смыслом поверх снимка: свет, луч из окна, обводка (точная по контуру; внутри может проступать второй снимок), свет по строкам. */
const MoveLayer: React.FC<{ q: PlanItem; m: Move; t: number }> = ({ q, m, t }) => {
  const r = q.rect!;
  const draw = m.draw ?? (m.type === 'outline' ? (m.thin ? 1.3 : 0.9) : 0.7);
  const k = m.t0 != null ? seg(t, m.t0, draw) : 0;
  const off = m.toff != null ? smoother(seg(t, m.toff, 0.9)) : 0;
  const at = m.at ?? [0.5, 0.5];
  const pts = (m.path ?? []).map(([x, y]) => [x * r.w, y * r.h] as Pt);
  if (m.type === 'lines') return <Lines m={m} t={t} r={r} />;
  if (m.type === 'light' && m.ray) {
    // луч из окна: мягкая полоса света от окна к тому, что он освещает (настоящий свет снимка — ярче), стоит
    const fx = m.ray.from[0] * r.w, fy = m.ray.from[1] * r.h, tx = m.ray.to[0] * r.w, ty = m.ray.to[1] * r.h;
    const ang = Math.atan2(ty - fy, tx - fx), len = Math.hypot(tx - fx, ty - fy) * 1.1, w = (m.ray.w ?? 0.16) * r.w;
    const a = land(k) * (1 - off), grow = len * land(seg(t, m.t0 ?? 0, 1.1));
    return (
      <>
        <div style={{ position: 'absolute', inset: 0, background: 'rgba(28,18,10,0.28)', opacity: a }} />
        <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0, mixBlendMode: 'screen', opacity: a }}>
          <defs>
            <linearGradient id={`ray-${q.id}`} x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="rgb(255,240,205)" stopOpacity="0.85" /><stop offset="1" stopColor="rgb(255,226,170)" stopOpacity="0" /></linearGradient>
            <filter id={`rayb-${q.id}`} x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation={w * 0.18} /></filter>
            <radialGradient id={`win-${q.id}`}><stop offset="0" stopColor="rgb(255,246,220)" stopOpacity="0.8" /><stop offset="1" stopColor="rgb(255,236,200)" stopOpacity="0" /></radialGradient>
          </defs>
          <g transform={`translate(${fx.toFixed(1)} ${fy.toFixed(1)}) rotate(${((ang * 180) / Math.PI).toFixed(2)})`} filter={`url(#rayb-${q.id})`}>
            <polygon points={`0,${-w * 0.18} ${grow},${-w / 2} ${grow},${w / 2} 0,${w * 0.18}`} fill={`url(#ray-${q.id})`} />
          </g>
          <circle cx={fx} cy={fy} r={w * 0.9} fill={`url(#win-${q.id})`} />
        </svg>
      </>
    );
  }
  if (m.type === 'light') {
    // dark — «всё вокруг темнеет, маленькая остаётся в тёплом свете» (археологи): вокруг почти ночь, в круге — тёплый свет
    const R = (m.r ?? 0.2) * r.w, dk = m.dark ?? 0.6, warmIn = m.dark != null ? 'rgba(255,214,150,0.26)' : 'rgba(255,236,200,0.14)';
    return <div style={{ position: 'absolute', inset: 0, opacity: land(k) * (1 - off),
      background: `radial-gradient(circle at ${at[0] * 100}% ${at[1] * 100}%, ${warmIn} 0px, rgba(255,226,170,0) ${R}px, rgba(22,14,8,${dk}) ${R * (m.dark != null ? 1.55 : 1.9)}px)` }} />;
  }
  if (m.type === 'plaster' && m.file && pts.length > 2) {
    // штукатурка: неподвижная известь (мелкая фактура съёмки на тоне снимка, kadr wall) закрывает предмет по контуру
    // strokes мазками шпателя сверху вниз; мазок идёт поперёк (через раз слева / справа), край неровный, соседние заходят друг на друга
    if (t < (m.t0 ?? 0)) return null;
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const x0 = Math.min(...xs) - 14, x1 = Math.max(...xs) + 14, y0 = Math.min(...ys) - 10, y1 = Math.max(...ys) + 10;
    const n = m.strokes ?? 5, D = m.d ?? 1.8, sd = D / (0.75 * (n - 1) + 1), bh = (y1 - y0) / n, lap = bh * 0.22;
    const jit = (i: number, j: number) => { const v = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return v - Math.floor(v) - 0.5; };
    const edgeY = (i: number, x: number) => {   // неровный край между мазками i-1 и i
      const j = Math.floor((x - x0) / 26), f = (x - x0) / 26 - j;
      return y0 + i * bh + lerp(jit(i, j), jit(i, j + 1), f) * 9;
    };
    const XS = Array.from({ length: Math.ceil((x1 - x0) / 13) + 1 }, (_, j) => x0 + j * 13);
    const strokes = Array.from({ length: n }, (_, i) => {
      const u = inOut(seg(t, (m.t0 ?? 0) + i * sd * 0.75, sd));
      if (u <= 0) return null;
      const ltr = i % 2 === 0, head = ltr ? lerp(x0 - 40, x1 + 40, u) : lerp(x1 + 40, x0 - 40, u);
      const top = XS.map((x) => [x, i === 0 ? y0 - 12 : edgeY(i, x) - lap] as Pt);
      const bot = XS.map((x) => [x, i === n - 1 ? y1 + 12 : edgeY(i + 1, x) + lap * 0.35] as Pt).reverse();
      const sh = 1 + (i % 2 ? 0.012 : -0.008);   // мазки чуть разные по свету — видно, что их клали по одному
      const g = ltr ? [head - 34, head] : [head + 34, head];
      return (
        <g key={i} filter={`url(#pl-sh-${q.id})`}>
          <defs>
            <linearGradient id={`pl-g-${q.id}-${i}`} gradientUnits="userSpaceOnUse" x1={g[0]} x2={g[1]} y1={0} y2={0}>
              <stop offset="0" stopColor="#fff" /><stop offset="1" stopColor="#fff" stopOpacity="0" />
            </linearGradient>
            <mask id={`pl-m-${q.id}-${i}`} maskUnits="userSpaceOnUse" x={0} y={0} width={r.w} height={r.h}><polygon points={ptsOf([...top, ...bot])} fill={`url(#pl-g-${q.id}-${i})`} /></mask>
          </defs>
          <image href={staticFile(m.file)} x={0} y={0} width={r.w} height={r.h} preserveAspectRatio="none" mask={`url(#pl-m-${q.id}-${i})`}
            style={{ filter: `brightness(${sh})` }} />
        </g>
      );
    });
    return (
      <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <clipPath id={`pl-c-${q.id}`}><path d={linePath(pts)} /></clipPath>
          <filter id={`pl-sh-${q.id}`} x="-5%" y="-5%" width="110%" height="110%"><feDropShadow dx="0" dy="1.5" stdDeviation="1.4" floodColor="rgb(60,40,20)" floodOpacity="0.28" /></filter>
        </defs>
        <g clipPath={`url(#pl-c-${q.id})`}>{strokes}</g>
      </svg>
    );
  }
  if (m.type === 'melt' && pts.length > 2) {
    // «большой нет»: всё вокруг того, что остаётся (контур path), тает в бумагу карточки, мягким краем; остающееся стоит
    const a = smoother(seg(t, m.t0 ?? 0, m.draw ?? 0.7)) * (m.amount ?? 0.82);
    return (
      <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0 }}>
        <defs><filter id={`melt-${q.id}`} x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation={5} /></filter></defs>
        <path d={`M-30 -30 H${r.w + 30} V${r.h + 30} H-30 Z ` + linePath(pts)} fillRule="evenodd" fill={C.cream} opacity={a} filter={`url(#melt-${q.id})`} />
      </svg>
    );
  }
  if (m.type === 'outline' && pts.length > 2) {
    const d = m.sharp ? linePath(pts) : smoothPath(pts);
    const inK = land(seg(t, (m.t0 ?? 0) + draw * 0.6, 0.9)) * (1 - off);
    const id = `ol-${q.id}`;
    return (
      <>
        {m.inside && q.file2 ? (
          <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0 }}>
            <defs><clipPath id={id}><path d={d} /></clipPath></defs>
            {/* вокруг контура — темнее; внутри проступает второй снимок той же точки (маленькая без штукатурки большой) */}
            <path d={`M0 0 H${r.w} V${r.h} H0 Z ` + d} fillRule="evenodd" fill={`rgba(22,14,8,${m.dim ?? 0.5})`} opacity={inK} />
            <image href={staticFile(q.file2)} x={0} y={0} width={r.w} height={r.h} preserveAspectRatio="none" clipPath={`url(#${id})`} opacity={inK} />
          </svg>
        ) : null}
        <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0, overflow: 'visible', filter: m.thin ? 'drop-shadow(0 0 2px rgba(255,248,232,.95)) drop-shadow(0 0 5px rgba(255,248,232,.7))' : 'drop-shadow(0 2px 3px rgba(30,15,5,.45))', opacity: 1 - off }}>
          <path d={d} pathLength={1} fill="none" stroke={C.accent} strokeWidth={m.thin ? 3.6 : 6} strokeLinejoin={m.sharp ? 'miter' : 'round'} strokeLinecap="round"
            strokeDasharray="1 1" strokeDashoffset={1 - inOut(k)} vectorEffect="non-scaling-stroke" />
        </svg>
      </>
    );
  }
  return null;
};

/** Содержимое карточки: снимок или съёмка; деталь (наезд на часть того же снимка); движения со смыслом (свет, обводка, подъезд). */
const Photo: React.FC<{ q: PlanItem; t: number }> = ({ q, t }) => {
  const r = q.rect!, m = q.move;
  const k = m && m.t0 != null && m.type === 'push' ? seg(t, m.t0, 0.9) : 0;
  const at = m?.at ?? [0.5, 0.5];
  const zoom = m?.type === 'push' ? 1 + ((m.zoom ?? 1.3) - 1) * land(k) : 1;
  const Z = zoomOf(q.zoomCard, t, r);
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, transform: Z.s !== 1 ? `scale(${Z.s.toFixed(5)})` : undefined, transformOrigin: `${Z.ox.toFixed(2)}px ${Z.oy.toFixed(2)}px` }}>
        <div style={{ position: 'absolute', inset: 0, transform: `scale(${zoom.toFixed(5)})`, transformOrigin: `${at[0] * 100}% ${at[1] * 100}%` }}>
          {q.razbor ? <RazborImg q={q} t={t} />
            : q.kind === 'video'
            ? <OffthreadVideo src={staticFile(q.file!)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
            : <Img src={staticFile(q.file!)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />}
        </div>
        {m ? <MoveLayer q={q} m={m} t={t} /> : null}
        {q.move2 ? <MoveLayer q={q} m={q.move2} t={t} /> : null}
      </div>
      {/* снег: снежинки настоящей съёмки (без её фона) поверх снимка, screen; не увеличиваются вместе с деталью */}
      {q.snowFile && q.snowT && t >= q.snowT.t0 ? (
        <div style={{ position: 'absolute', inset: 0, mixBlendMode: 'screen', opacity: 0.85 * smoother(seg(t, q.snowT.t0, 0.8)), pointerEvents: 'none' }}>
          <Sequence from={Math.round(q.snowT.t0 * 60)} layout="none">
            <OffthreadVideo src={staticFile(q.snowFile)} muted playbackRate={q.snowT.rate} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' }} />
          </Sequence>
        </div>
      ) : null}
      <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(40,25,10,.18), inset 0 0 24px rgba(40,25,10,.16)' }} />
    </>
  );
};

/** Замкнутая ломаная → N точек на равном шаге по длине, от первой точки (для перетекания одного контура в другой). */
function resample(p: Pt[], N: number): Pt[] {
  const segs = p.map((a, i) => { const b = p[(i + 1) % p.length]; return { a, b, l: Math.hypot(b[0] - a[0], b[1] - a[1]) }; });
  const L = segs.reduce((s, x) => s + x.l, 0), out: Pt[] = [];
  let j = 0, acc = 0;
  for (let k = 0; k < N; k++) {
    const d = (k / N) * L;
    while (j < segs.length - 1 && acc + segs[j].l < d) { acc += segs[j].l; j++; }
    const u = segs[j].l ? (d - acc) / segs[j].l : 0;
    out.push([lerp(segs[j].a[0], segs[j].b[0], u), lerp(segs[j].a[1], segs[j].b[1], u)]);
  }
  return out;
}

const INK = '#2b231d', DIMC = '#5d4c3d';
/** Размерная линия чертежа: выносные, черта с засечками, подпись по середине (вертикальная — повёрнута). k — сколько нарисовано. */
const Dim: React.FC<{ a: Pt; b: Pt; off: number; label: string; k: number; o: number }> = ({ a, b, off, label, k, o }) => {
  if (k <= 0 || o <= 0) return null;
  const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
  const A: Pt = [a[0] + nx * off, a[1] + ny * off], B: Pt = [b[0] + nx * off, b[1] + ny * off];
  const tick = (p: Pt) => `M${p[0] - 9} ${p[1] + 9} L${p[0] + 9} ${p[1] - 9}`;
  const sg = Math.sign(off) || 1;   // подпись — снаружи размерной черты, не на ней
  const mid: Pt = [(A[0] + B[0]) / 2 + nx * 30 * sg, (A[1] + B[1]) / 2 + ny * 30 * sg];
  const vert = Math.abs(dy) > Math.abs(dx);
  return (
    <g opacity={o}>
      <path d={`M${a[0] + nx * 8} ${a[1] + ny * 8} L${A[0] + nx * 10} ${A[1] + ny * 10} M${b[0] + nx * 8} ${b[1] + ny * 8} L${B[0] + nx * 10} ${B[1] + ny * 10}`} stroke={DIMC} strokeWidth={2} opacity={clamp(k * 3)} />
      <path d={`M${A[0]} ${A[1]} L${B[0]} ${B[1]}`} stroke={DIMC} strokeWidth={2.6} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - inOut(k)} />
      <path d={tick(A) + tick(B)} stroke={DIMC} strokeWidth={2.6} opacity={clamp(k * 2 - 1)} />
      <text x={mid[0]} y={mid[1]} transform={vert ? `rotate(-90 ${mid[0]} ${mid[1]})` : undefined} textAnchor="middle" dominantBaseline="central"
        fontFamily="SArmMed" fontSize={36} fill="#3a2e26" opacity={smoother(seg(k, 0.6, 0.4))}>{label}</text>
    </g>
  );
};

/** Чертёж (схема, точного обмера нет): линиями на бумаге карточки, как рисуется карта. Маленькая (5,4 × 7,5 м) рисуется, внутри тёплый свет;
 *  на слове вокруг неё вырастает зал большой (14 × 19,3 м), вид отъезжает; в конце контур маленькой перетекает в контур маленькой на снимке. */
const Chertezh: React.FC<{ q: PlanItem; t: number }> = ({ q, t }) => {
  const D = q.drawing!, r = q.rect!, id = q.id.replace(/[^a-z0-9]/gi, '');
  const [sw, sh] = D.small, [bw, bh] = D.big;
  const ws: Pt = [0, -bh / 2 + D.inset + sh / 2];   // маленькая — у восточной стены зала (вверху), по оси
  const z = D.tBig != null ? inOut(seg(t, D.tBig, D.zoom)) : 0;
  const s = Math.exp(lerp(Math.log(D.s1), Math.log(D.s2), z));
  const P: Pt = [lerp(ws[0], 0, z), lerp(ws[1], 0, z)], Cc: Pt = [lerp(D.c1[0], D.c2[0], z), lerp(D.c1[1], D.c2[1], z)];
  const sc = (p: Pt): Pt => [Cc[0] + s * (p[0] - P[0]), Cc[1] + s * (p[1] - P[1])];
  const rectW = (c: Pt, w: number, h: number): Pt[] => [[c[0] - w / 2, c[1] + h / 2], [c[0] - w / 2, c[1] - h / 2], [c[0] + w / 2, c[1] - h / 2], [c[0] + w / 2, c[1] + h / 2]];
  const small = rectW(ws, sw, sh).map(sc);
  const first = D.tBig == null && !D.start_big;
  const wallK = first ? seg(t, D.ready + 0.05, 0.7) : 1;
  const fillK = first ? smoother(seg(t, D.ready + 0.4, 0.5)) : 1;
  const sDimK = first ? seg(t, D.ready + 0.6, 0.38) : 1;
  const sDimO = D.tBig != null ? 1 - smoother(seg(t, D.tBig, 0.3)) : 1;
  const g = D.tBig != null ? land(seg(t, D.tBig + 0.1, D.grow)) : 0;
  const bigR = rectW([lerp(ws[0], 0, g), lerp(ws[1], 0, g)], lerp(sw, bw, g), lerp(sh, bh, g)).map(sc);
  const bDimK = D.tBig != null ? seg(t, D.tBig + 0.1 + D.grow - 0.15, 0.45) : 0;
  const mk = D.morph ? inOut(seg(t, D.morph.t0, D.morph.d)) : 0;
  const rest = 1 - smoother(seg(t, D.morph?.t0 ?? 1e9, D.morph ? D.morph.d * 0.8 : 1));
  // контур маленькой: прямоугольник чертежа → (перетекание) контур маленькой на снимке, та же карточка
  let smallPath = linePath(small);
  if (mk > 0 && D.morph) {
    const N = 96, A = resample(small, N), B = resample(D.morph.path.map(([x, y]) => [x * r.w, y * r.h] as Pt), N);
    smallPath = linePath(A.map((p, i) => [lerp(p[0], B[i][0], mk), lerp(p[1], B[i][1], mk)] as Pt));
  }
  const cx = (small[0][0] + small[2][0]) / 2, cy = (small[0][1] + small[2][1]) / 2;
  const glow = D.hidden ? 0 : (0.75 + 0.25 * g) * fillK * (1 - 0.6 * mk);
  // день и ночь (счёт лет): свет обходит план по кругу — солнце у края листа, тень зала — от него; между — ночь
  let dayNight: React.ReactNode = null;
  if (D.dn && t >= D.dn.t0 - 0.05) {
    const u = inOut(seg(t, D.dn.t0, D.dn.d)), a = 2 * Math.PI * D.dn.turns * u - Math.PI / 2;
    const night = (1 - Math.cos(2 * Math.PI * D.dn.turns * u)) / 2;
    const hx = (bigR[0][0] + bigR[2][0]) / 2, hy = (bigR[0][1] + bigR[2][1]) / 2, R = Math.hypot(r.w, r.h) * 0.42;
    const sx = hx + R * Math.cos(a), sy = hy + R * Math.sin(a);
    const L = Math.hypot(bigR[2][0] - bigR[0][0], bigR[0][1] - bigR[2][1]) * 0.18, sdx = (hx - sx) / R * L, sdy = (hy - sy) / R * L;
    dayNight = (
      <>
        {/* тень зала от солнца — сам контур зала, сдвинутый от света */}
        <path d={linePath(bigR.map(([x, y]) => [x + sdx, y + sdy] as Pt))} fill="rgba(40,28,18,0.16)" opacity={(1 - night) * clamp((t - D.dn.t0) * 4)} filter={`url(#gl-${id})`} />
        <rect x={0} y={0} width={r.w} height={r.h} fill="rgb(24,28,48)" opacity={0.36 * night} />
        <circle cx={sx} cy={sy} r={R * 0.75} fill={`url(#sun-${id})`} opacity={(1 - night) * 0.9} />
      </>
    );
  }
  const grid: string[] = [];
  for (let x = 30; x < r.w; x += 40) grid.push(`M${x} 0 V${r.h}`);
  for (let y = 26; y < r.h; y += 40) grid.push(`M0 ${y} H${r.w}`);
  return (
    <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0 }}>
      <defs>
        <radialGradient id={`warm-${id}`} cx={cx} cy={cy} r={Math.max(small[2][0] - small[0][0], small[0][1] - small[2][1]) * 0.75} gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="rgb(255,226,150)" stopOpacity="0.95" /><stop offset="0.6" stopColor="rgb(246,196,100)" stopOpacity="0.7" /><stop offset="1" stopColor="rgb(236,170,80)" stopOpacity="0.45" />
        </radialGradient>
        <filter id={`gl-${id}`} x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation={18} /></filter>
        <filter id={`sh-${id}`} x="-10%" y="-10%" width="120%" height="120%"><feDropShadow dx="0" dy="2" stdDeviation="1.6" floodColor="rgb(40,25,10)" floodOpacity="0.35" /></filter>
        <radialGradient id={`sun-${id}`}><stop offset="0" stopColor="rgb(255,232,170)" stopOpacity="0.75" /><stop offset="1" stopColor="rgb(255,222,150)" stopOpacity="0" /></radialGradient>
      </defs>
      {/* бумага чертежа: тонкая сетка */}
      <path d={grid.join('')} stroke="rgba(120,90,60,0.10)" strokeWidth={1.2} opacity={rest} />
      {/* зал большой — вырастает вокруг маленькой */}
      {g > 0 ? <path d={linePath(bigR)} fill="rgba(90,70,50,0.05)" stroke={INK} strokeWidth={7} strokeLinejoin="miter" opacity={clamp(g * 4) * rest} filter={`url(#sh-${id})`} /> : null}
      <Dim a={bigR[1]} b={bigR[2]} off={-34} label={`${String(bw).replace('.', ',')} մ`} k={bDimK} o={rest} />
      <Dim a={bigR[0]} b={bigR[1]} off={-34} label={`${String(bh).replace('.', ',')} մ`} k={bDimK} o={rest} />
      {dayNight}
      {/* маленькая: тёплая, залита светом */}
      {/* свет внутри идёт за контуром и при перетекании (не остаётся квадратом) */}
      <path d={smallPath} fill={`url(#warm-${id})`} opacity={glow} filter={`url(#gl-${id})`} />
      <path d={smallPath} fill={`url(#warm-${id})`} opacity={glow} />
      {D.hidden
        ? <path d={smallPath} fill="none" stroke={C.accent} strokeWidth={5} strokeLinejoin="miter" strokeDasharray="14 12" opacity={0.85} />   // за штукатуркой — пунктир
        : <path d={smallPath} fill="none" stroke={C.accent} strokeWidth={6} strokeLinejoin="miter" pathLength={mk > 0 ? undefined : 1}
        strokeDasharray={mk > 0 ? undefined : '1 1'} strokeDashoffset={mk > 0 ? undefined : 1 - inOut(wallK)} filter={`url(#sh-${id})`} />}
      <Dim a={small[1]} b={small[2]} off={-30} label={`${String(sw).replace('.', ',')} մ`} k={sDimK} o={sDimO * rest} />
      <Dim a={small[2]} b={small[3]} off={-30} label={`${String(sh).replace('.', ',')} մ`} k={sDimK} o={sDimO * rest} />
      <text x={r.w - 26} y={40} textAnchor="end" fontFamily="SArmMed" fontSize={30} fill="#5d4c3d" opacity={0.75 * rest}>սխեմա</text>
    </svg>
  );
};

/** Линия времени поверх карты (переход между мыслями): одна и та же линия, голова идёт от метки к метке (0,5–0,7 с), год встаёт;
 *  первый раз ось рисуется и голова отматывается назад; на землетрясении линия вздрагивает, как запись сейсмографа, и снова ровная. */
const Timeline: React.FC<{ plan: SborPlan; t: number; vis: number }> = ({ plan, t, vis }) => {
  const L = plan.plans.filter((q) => q.tl).map((q) => q.tl!);
  const G = plan.tlGeo ?? { y: 760, x0: 150, x1: 850 };
  const ci = L.map((x) => x.t0 <= t).lastIndexOf(true);
  if (ci < 0 || vis <= 0.002) return null;
  const cur = L[ci];
  const e = inOut(seg(t, cur.tm, cur.d));
  const head = lerp(cur.from, cur.year, e);
  const v0 = lerp(cur.prevView[0], cur.view[0], e), v1 = lerp(cur.prevView[1], cur.view[1], e);
  const X = (yr: number) => G.x0 + ((yr - v0) / (v1 - v0)) * (G.x1 - G.x0);
  const marks = [...new Set([L[0].from, ...L.map((x) => x.year)])].sort((a, b) => a - b);
  const startYr = L[0].year;   // жизнь маленькой — от первой метки (1264)
  const baseK = L[0].first ? inOut(seg(t, L[0].t0, L[0].base)) : 1;
  const bx0 = X(marks[0]) - 80, bx1 = X(marks[marks.length - 1]) + 80;
  // сейсмограф: волна у года землетрясения, затухает за ~1,1 с; голова на этом году — как перо самописца
  const qk = L.find((x) => x.quake != null && t >= x.quake && t < x.quake + 1.3);
  const wig = (x: number) => {
    if (!qk) return 0;
    const u = t - qk.quake!, xq = X(qk.year), A = 30 * Math.exp(-3.2 * u) * clamp(u / 0.05) * (1 - smoother(seg(u, 0.9, 0.35)));
    return A * Math.sin((2 * Math.PI * (x - xq)) / 18 - 2 * Math.PI * 12 * u) * Math.exp(-Math.pow((x - xq) / 70, 2));
  };
  const showBold = !(ci === 0 && cur.first && t < cur.tm + cur.d);
  const hx = X(head);
  let bold = '';
  if (showBold) { const a = X(startYr); for (let x = a; x <= hx; x += 3) bold += `${x === a ? 'M' : 'L'}${x.toFixed(1)} ${(G.y + wig(x)).toFixed(2)}`; bold += `L${hx.toFixed(1)} ${(G.y + wig(hx)).toFixed(2)}`; }
  // подписи: текущий год — плашка над осью; прошлые — мелко под осью
  type Lab = { year: number; text: string; tBig: number; tSmall: number; tEnd?: number };
  const labs: Lab[] = [];
  L.forEach((x, i) => {
    if (x.first) labs.push({ year: x.from, text: String(x.from), tBig: x.t0 + x.base * 0.6, tSmall: x.tm });
    labs.push({ year: x.year, text: x.label, tBig: x.tm + x.d, tSmall: L[i + 1]?.t0 ?? 1e9 });
  });
  // тот же год снова стал текущим (1936 второй раз) — прежняя мелкая подпись уходит, когда встаёт новая плашка
  labs.forEach((l, i) => { const again = labs.slice(i + 1).find((o) => o.year === l.year); if (again) l.tEnd = again.tBig - 0.3; });
  const headIn = L[0].first ? smoother(seg(t, L[0].t0 + L[0].base * 0.5, 0.3)) : 1;
  const fadeX = `linear-gradient(90deg, rgba(0,0,0,0) 110px, #000 150px, #000 850px, rgba(0,0,0,0) 890px)`;
  return (
    <AbsoluteFill style={{ opacity: vis, pointerEvents: 'none' }}>
      {/* спокойная бумага под линией — читается поверх улиц */}
      <div style={{ position: 'absolute', left: 60, top: G.y - 190, width: 880, height: 340, background: 'radial-gradient(closest-side, rgba(251,245,233,0.92) 0%, rgba(251,245,233,0.75) 55%, rgba(251,245,233,0) 100%)' }} />
      <div style={{ position: 'absolute', inset: 0, WebkitMaskImage: fadeX, maskImage: fadeX }}>
        <svg width={plan.w} height={plan.h} style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
          <defs><filter id="tlsh" x="-5%" y="-50%" width="110%" height="200%"><feDropShadow dx="0" dy="3" stdDeviation="2.5" floodColor="rgb(40,25,10)" floodOpacity="0.35" /></filter></defs>
          <path d={`M${bx0} ${G.y} L${bx1} ${G.y}`} stroke="#7a6654" strokeWidth={4.5} strokeLinecap="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - baseK} opacity={0.75} />
          {marks.map((m) => { const x = X(m), reached = labs.some((l) => l.year === m && t >= l.tBig);
            return <path key={m} d={`M${x} ${G.y - 18} L${x} ${G.y + 18}`} stroke={reached ? INK : '#8a7562'} strokeWidth={reached ? 5.5 : 4} strokeLinecap="round" opacity={(reached ? 1 : 0.7) * clamp(baseK * 2 - (x - bx0) / (bx1 - bx0))} />; })}
          {bold ? <path d={bold} fill="none" stroke={INK} strokeWidth={11} strokeLinecap="round" strokeLinejoin="round" filter="url(#tlsh)" /> : null}
          <g opacity={headIn} filter="url(#tlsh)"><circle cx={hx} cy={G.y + wig(hx)} r={17} fill={C.accent} stroke={C.cream} strokeWidth={6} /></g>
        </svg>
      </div>
      {/* скобка под линией: сколько прошло между прошлым годом и этим («400 տարի») — рисуется на слове и стоит */}
      {cur.span && t >= cur.span.t0 ? (() => {
        const sk = inOut(seg(t, cur.span!.t0, 0.45)), a = X(cur.from), b = X(cur.year), y = G.y + 96;
        return (
          <>
            <svg width={plan.w} height={plan.h} style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
              <path d={`M${a} ${y - 16} L${a} ${y} L${b} ${y} L${b} ${y - 16}`} fill="none" stroke={C.accent} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - sk} />
            </svg>
            <div style={{ position: 'absolute', left: (a + b) / 2, top: y + 14, transform: `translateX(-50%) translateY(${((1 - sk) * 10).toFixed(2)}px)`, fontFamily: 'SArmBlack', fontSize: 46, color: C.accent,
              opacity: smoother(seg(t, cur.span!.t0 + 0.2, 0.3)), whiteSpace: 'nowrap', textShadow: '0 0 10px rgba(251,245,233,1), 0 0 4px rgba(251,245,233,1)' }}>{cur.span.text}</div>
          </>
        );
      })() : null}
      {/* подписи — над маской краёв: плашка у края поля не режется, а встаёт внутрь окна */}
      <div style={{ position: 'absolute', inset: 0 }}>
        {labs.map((l, i) => {
          if (t < l.tBig - 0.01) return null;
          const big = land(seg(t, l.tBig, 0.38)) * (1 - inOut(seg(t, l.tSmall, 0.35))), small = inOut(seg(t, l.tSmall, 0.35)) * (1 - smoother(seg(t, l.tEnd ?? 1e9, 0.3)));
          const xr = X(l.year), arm = /[԰-֏]/.test(l.text);
          if (small > 0.002 && big <= 0.002 && (xr < 125 || xr > 875)) return null;   // прошлый год ушёл за край поля
          const x = big > 0.002 ? clamp(xr, 215, 785) : xr;
          return (
            <React.Fragment key={i}>
              {big > 0.002 ? <div style={{ position: 'absolute', left: x, top: G.y - 58, transform: `translate(-50%, -100%) translateY(${((1 - big) * 22).toFixed(2)}px) scale(${lerp(0.85, 1, big).toFixed(4)})`,
                ...plateStyle, borderRadius: 18, padding: arm ? '8px 24px 14px' : '4px 24px 10px', fontFamily: arm ? 'SArmBlack' : 'SSerif', fontWeight: 700, fontSize: arm ? 56 : 72, lineHeight: 1.05,
                whiteSpace: 'nowrap', opacity: clamp(big * 1.6) }}>{l.text}</div> : null}
              {small > 0.002 ? <div style={{ position: 'absolute', left: x, top: G.y + 32, transform: 'translateX(-50%)', fontFamily: arm ? 'SArmBlack' : 'SSerif', fontWeight: 700, fontSize: 42,
                color: '#3a2e26', opacity: small * 0.9, whiteSpace: 'nowrap', textShadow: '0 0 8px rgba(251,245,233,1), 0 0 3px rgba(251,245,233,1)' }}>{l.text}</div> : null}
            </React.Fragment>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** Землетрясение: карта коротко качнулась и встала (≈ 0,7 с, затухает). */
function quakeShake(plan: SborPlan, t: number): Pt {
  for (const q of plan.plans) {
    const tq = q.tl?.quake; if (tq == null) continue;
    const u = t - tq; if (u < 0 || u > 0.75) continue;
    const a = Math.exp(-5 * u) * (1 - smoother(seg(u, 0.55, 0.2)));
    return [12 * a * Math.sin(2 * Math.PI * 8 * u), 7 * a * Math.sin(2 * Math.PI * 11 * u + 0.7)];
  }
  return [0, 0];
}

/** Карточка на карте: встаёт из метки (круг → карточка), стоит, уходит обратно в метку; при «до → сегодня» — раскрытие от предмета. */
const Card: React.FC<{ q: PlanItem; t: number; mat: number; anchor: Pt }> = ({ q, t, mat, anchor }) => {
  const { k, reveal } = cardK(q, t);
  const r = q.rect!;
  const cw = r.w + 2 * mat, ch = r.h + 2 * mat, cx = r.x - mat, cy = r.y - mat;
  const side = Math.min(cw, ch);
  const insX = (1 - k) * (cw - side) / 2, insY = (1 - k) * (ch - side) / 2, rad = lerp(side / 2, 8, smoother(k));
  const ox = anchor[0] - cx, oy = anchor[1] - cy;
  // раскрытие: круг от предмета (точка совпадения) до дальнего угла, по краю — линия
  let clip: string | undefined, ring: React.ReactNode = null;
  if (q.inn!.kind === 'reveal' && reveal < 1) {
    // reveal_ring: false — раскрытие без линии по краю (на сегодняшнем снимке линий нет)
    const m = q.matchC ?? [0.5, 0.5], px = m[0] * r.w, py = m[1] * r.h;
    const R = Math.max(...[[0, 0], [r.w, 0], [0, r.h], [r.w, r.h]].map(([x, y]) => Math.hypot(x - px, y - py))) * reveal;
    clip = `circle(${R.toFixed(2)}px at ${px.toFixed(2)}px ${py.toFixed(2)}px)`;
    ring = q.reveal_ring === false ? null : (
      <svg width={r.w} height={r.h} style={{ position: 'absolute', left: mat, top: mat, overflow: 'hidden' }}>
        <circle cx={px} cy={py} r={R} fill="none" stroke={C.accent} strokeWidth={8} opacity={1 - smoother(seg(reveal, 0.75, 0.25))} />
      </svg>
    );
  }
  return (
    <div style={{ position: 'absolute', left: cx, top: cy, width: cw, height: ch, transformOrigin: `${ox}px ${oy}px`,
      transform: k < 1 ? `perspective(1800px) rotateX(${lerp(22, 0, k).toFixed(3)}deg) scale(${lerp(0.1, 1, k).toFixed(4)})` : undefined,
      opacity: clamp(k * 5), filter: `drop-shadow(0 ${lerp(4, 16, k)}px ${lerp(6, 20, k)}px rgba(40,25,10,.30)) drop-shadow(0 ${lerp(10, 54, k)}px ${lerp(14, 64, k)}px rgba(40,25,10,.30))` }}>
      {/* носик карточки к метке: карточка стоит на своём месте карты */}
      <svg width={cw} height={ch + 60} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', opacity: smoother(seg(k, 0.6, 0.4)) }}>
        <path d={`M${ox - 30} ${ch - 4} Q${ox - 8} ${ch + 18} ${ox} ${oy - 8} Q${ox + 8} ${ch + 18} ${ox + 30} ${ch - 4} Z`} fill={C.cream} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, clipPath: `inset(${insY.toFixed(2)}px ${insX.toFixed(2)}px round ${rad.toFixed(2)}px)` }}>
        <div style={{ position: 'absolute', inset: 0, background: C.cream, borderRadius: 8, clipPath: clip }}>
          <div style={{ position: 'absolute', left: mat, top: mat, width: r.w, height: r.h, overflow: 'hidden', borderRadius: 3 }}>{q.drawing ? <Chertezh q={q} t={t} /> : <Photo q={q} t={t} />}</div>
          {q.tag ? <TagPlate tag={{ ...q.tag, settle: q.tag.big ? (q.tag.ton ?? 0) + (q.tag.dur ?? 1.5) + 1.0 : q.move?.type === 'outline' ? q.move.t0 : undefined }} t={t} mat={mat} w={r.w + 2 * mat} /> : null}
        </div>
        {ring}
      </div>
    </div>
  );
};
const smoother = (x: number) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };

/** Живая съёмка на весь экран (full): въезжает снизу с инерцией и уходит вверх (push студии). */
const Full: React.FC<{ q: PlanItem; t: number; H: number }> = ({ q, t, H }) => {
  const inn = q.inn!, out = q.out;
  const ty = (1 - land(seg(t, inn.t0, inn.d))) * H - (out ? land(seg(t, out.t0, out.d)) * H : 0);
  return (
    <AbsoluteFill style={{ transform: `translateY(${ty.toFixed(2)}px)`, boxShadow: '0 -30px 60px rgba(30,20,10,.35)' }}>
      <OffthreadVideo src={staticFile(q.file!)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
    </AbsoluteFill>
  );
};

const plateStyle: React.CSSProperties = { background: '#1d1714', color: '#fbf5e9', borderRadius: 20, boxShadow: SHADOW };

/** Название места на карте (после перелёта): плашка над меткой, подпись под ней. */
const Label: React.FC<{ q: PlanItem; place: Place; t: number }> = ({ q, place, t }) => {
  const L = q.label!, a = crit(t - L.t0, 0.45), b = crit(t - (L.sub ?? L.t0 + 0.4), 0.45), o = smoother(seg(t, L.t1, 0.3));
  if (a <= 0 || o >= 1) return null;
  const lab = q.labelText ?? place.label;
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: 880, textAlign: 'center', opacity: 1 - o, transform: `translateY(${(40 * o).toFixed(2)}px)` }}>
      <div style={{ ...plateStyle, display: 'inline-block', padding: '16px 34px 22px', fontFamily: 'SArmBlack', fontSize: 66, lineHeight: 1.05, whiteSpace: 'nowrap',
        opacity: clamp(a * 2.2), transform: `translateY(${lerp(30, 0, a).toFixed(2)}px) scale(${lerp(0.94, 1, a).toFixed(4)})` }}>{lab.hy}</div>
      {lab.sub ? <div style={{ marginTop: 12, fontFamily: 'SArmBlack, SSerif', fontWeight: 900, fontSize: 44, color: C.ink, opacity: b, transform: `translateY(${lerp(16, 0, b).toFixed(2)}px)`,
        textShadow: '0 1px 0 rgba(255,250,240,.95), 0 0 14px rgba(255,250,240,1), 0 0 4px rgba(255,250,240,1)' }}>{lab.sub}</div> : null}
    </div>
  );
};

/** Финал на карте: плашка девиза встаёт над городом, черта под девизом, chka.am. */
const Final: React.FC<{ t: number; q: PlanItem; box: { x0: number; x1: number; y0: number; y1: number } }> = ({ t, q, box }) => {
  const t0 = q.plate!.t0;
  const p = land(seg(t, t0, 0.45)), u = inOut(seg(t, t0 + 0.35, 0.5)), c = land(seg(t, t0 + 0.75, 0.4));
  const w = box.x1 - box.x0, h = box.y1 - box.y0;
  return (
    <div style={{ position: 'absolute', left: box.x0, top: box.y0, width: w, height: h, background: C.cream, borderRadius: 26, boxShadow: SHADOW,
      opacity: clamp(p * 3), transform: `translateY(${((1 - p) * 60).toFixed(2)}px) scale(${lerp(0.94, 1, p).toFixed(4)})` }}>
      <div style={{ position: 'absolute', inset: 0, borderRadius: 26, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.25 }} />
      <div style={{ position: 'absolute', left: 0, width: w, top: 70, textAlign: 'center', whiteSpace: 'nowrap', fontFamily: 'SArmBlack', fontSize: 96, color: C.ink }}>Չկա, բայց կա</div>
      <svg width={w} height={40} style={{ position: 'absolute', left: 0, top: 208 }}>
        <path d={`M${w / 2 - 220} 22 C ${w / 2 - 80} 12, ${w / 2 + 80} 30, ${w / 2 + 220} 16`} fill="none" stroke={C.accent} strokeWidth={9} strokeLinecap="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - u} />
      </svg>
      <div style={{ position: 'absolute', left: 0, width: w, top: 280, textAlign: 'center', fontFamily: 'SSerif', fontWeight: 600, fontSize: 76, color: C.ink, opacity: c, transform: `translateY(${((1 - c) * 22).toFixed(2)}px)` }}>chka.am</div>
    </div>
  );
};

/** Субтитры по словам — верхний слой, вверху окна, один кегль во всех планах: кусок до 3 слов, слово появляется на своём времени, текущее — золотое. */
const Subs: React.FC<{ subs: Sub[]; t: number; y: number; yBottom: number }> = ({ subs, t, y: yTop, yBottom }) => {
  const s = subs.find((x) => x.s - 0.12 <= t && t < x.e + 0.15);
  if (!s) return null;
  const y = s.y ?? (s.pos === 'bottom' ? yBottom : yTop);   // subs_y плана — своя строка (свечи: ниже пламени); снимок на всё окно — субтитры внизу карточки (над снегом), не на куполе
  const inK = land(seg(t, s.s - 0.12, 0.15)), outK = seg(t, s.e, 0.15);
  const size = s.size;
  const goldK = (i: number) => clamp(seg(t, s.words[i].s - 0.04, 0.12) - seg(t, goldOff(s.words, i), 0.12));
  const mix = (k: number) => `rgb(${[[248, 242], [241, 196], [227, 109]].map(([a, b]) => Math.round(a + (b - a) * k)).join(',')})`;
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: y, transform: 'translateY(-50%)', display: 'flex', justifyContent: 'center' }}>
      <div style={{ background: C.plate, borderRadius: 22, padding: '12px 28px 16px', boxShadow: '0 2px 3px rgba(20,10,5,.3), 0 14px 30px rgba(20,10,5,.28)', whiteSpace: 'nowrap',
        opacity: inK * (1 - outK), transform: `scale(${(0.96 + 0.04 * inK).toFixed(4)})`, display: 'flex', gap: size * 0.3, fontFamily: 'SArmBlack, SSerif', fontWeight: 900, fontSize: size, lineHeight: 1.15 }}>
        {s.words.map((w, i) => {
          const k = land(seg(t, w.s - 0.04, 0.16));
          return <span key={i} style={{ color: mix(goldK(i)), opacity: 0.38 + 0.62 * k, transform: `translateY(${((1 - k) * -3).toFixed(2)}px)`, display: 'inline-block' }}>{w.w}</span>;
        })}
      </div>
    </div>
  );
};

/** Вопрос крупно (ask у линии времени): слова встают, как звучат (текущее — золотое), после голоса вопрос стоит — пауза-загадка. Над линией времени. */
const Ask: React.FC<{ a: NonNullable<PlanItem['askT']>; t: number }> = ({ a, t }) => {
  const k = land(seg(t, a.t0, 0.4)), o = smoother(seg(t, a.t1 - 0.3, 0.3));
  if (k <= 0 || o >= 1) return null;
  // строки по ширине: буква Noto Armenian Black ≈ 0,62 кегля
  const FS = 60, maxW = 700, lines: { w: string; s: number; i: number }[][] = [[]];
  let wcur = 0;
  a.words.forEach((x, i) => { const ww = x.w.length * 0.64 * FS + FS * 0.3; if (wcur + ww > maxW && lines[lines.length - 1].length) { lines.push([]); wcur = 0; } lines[lines.length - 1].push({ ...x, i }); wcur += ww; });
  const goldK = (i: number) => clamp(seg(t, a.words[i].s - 0.04, 0.12) - seg(t, goldOff(a.words, i), 0.12));
  const mix = (g: number) => `rgb(${[[248, 242], [241, 196], [227, 109]].map(([p, q]) => Math.round(p + (q - p) * g)).join(',')})`;
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: 330, display: 'flex', justifyContent: 'center', opacity: clamp(k * 2) * (1 - o),
      transform: `translateY(${((1 - k) * -24).toFixed(2)}px)` }}>
      <div style={{ ...plateStyle, borderRadius: 26, padding: '18px 34px 26px', textAlign: 'center' }}>
        {lines.map((ln, li) => (
          <div key={li} style={{ display: 'flex', justifyContent: 'center', gap: FS * 0.3, fontFamily: 'SArmBlack', fontSize: FS, lineHeight: 1.18, whiteSpace: 'nowrap' }}>
            {ln.map((x) => { const wk = land(seg(t, x.s - 0.05, 0.2));
              return <span key={x.i} style={{ color: mix(goldK(x.i)), opacity: 0.22 + 0.78 * wk, display: 'inline-block', transform: `translateY(${((1 - wk) * 8).toFixed(2)}px)` }}>{x.w}</span>; })}
          </div>
        ))}
      </div>
    </div>
  );
};

/** Обложка: снимок плана cover.plan крупно на карте места, крупный заголовок на сплошной плашке (без полупрозрачных), всё в окне смысла. */
const Cover: React.FC<{ plan: SborPlan; data: any }> = ({ plan, data }) => {
  const cv = plan.cover!, q = plan.plans.find((x) => x.id === cv.plan)!, mat = plan.layout.mat;
  const cam = camOf(plan.cam, cv.t);
  const origin: Pt = [plan.places[0]?.x ?? 0, plan.places[0]?.y ?? 0];
  const x0 = 120, w = 760, h = cv.card.y1 - cv.card.y0, tb = cv.title_box, pos = cv.pos ?? [0.5, 0.5];
  return (
    <AbsoluteFill style={{ background: '#efe5d1' }}>
      <Mir t={cv.t} cam={cam} data={data} places={plan.places} rings={[]} origin={origin} dim={0.1} />
      <div style={{ position: 'absolute', left: x0, top: cv.card.y0, width: w, height: h, background: C.cream, borderRadius: 8, boxShadow: SHADOW }}>
        <div style={{ position: 'absolute', left: mat, top: mat, width: w - 2 * mat, height: h - 2 * mat, overflow: 'hidden', borderRadius: 3 }}>
          <Img src={staticFile(q.file!)} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: `${pos[0] * 100}% ${pos[1] * 100}%` }} />
          <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(40,25,10,.18), inset 0 0 24px rgba(40,25,10,.16)' }} />
        </div>
      </div>
      <div style={{ position: 'absolute', left: x0, top: tb.y0, width: w, height: tb.y1 - tb.y0, ...plateStyle, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
        {cv.title.map((l, i) => <div key={i} style={{ fontFamily: 'SArmBlack', fontSize: tb.size, lineHeight: 1.12, color: i ? C.gold : '#fbf5e9', whiteSpace: 'nowrap' }}>{l}</div>)}
      </div>
      <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.08, pointerEvents: 'none' }} />
    </AbsoluteFill>
  );
};

export const Sbor: React.FC<SborProps> = ({ plan }) => {
  const frame = useCurrentFrame();
  const t = frame / plan.fps;
  const [handle] = useState(() => delayRender('sbor fonts'));
  useEffect(() => { loadFonts().then(() => continueRender(handle)); }, [handle]);
  const data = useMirData();
  const mat = plan.layout.mat, anchor = plan.anchor;
  const cam = camOf(plan.cam, t);
  const byKey = Object.fromEntries(plan.places.map((p) => [p.key, p]));
  const cards = plan.plans.filter((q) => q.rect && q.inn);
  const up = (key: string) => Math.max(0, ...cards.filter((q) => q.place === key).map((q) => { const c = cardK(q, t); return c.visible ? c.k : 0; }));
  const dim = 0.1 * Math.max(stageK(plan.plans, t), ...cards.map((q) => { const c = cardK(q, t); return c.visible ? c.k : 0; }));
  if (!data) return <AbsoluteFill style={{ background: '#efe5d1' }} />;
  if (plan.cover) return <Cover plan={plan} data={data} />;
  const origin: Pt = [plan.places[0]?.x ?? 0, plan.places[0]?.y ?? 0];
  const [qx, qy] = quakeShake(plan, t);
  // линия времени видна, пока карточки опущены; в финале уходит под плашку девиза
  const kUp = Math.max(stageK(plan.plans, t), ...cards.map((q) => { const c = cardK(q, t); return c.visible ? c.k : 0; }));
  const fin = plan.plans.find((q) => q.kind === 'final')?.plate;
  const tlVis = (1 - kUp) * (fin ? 1 - smoother(seg(t, fin.t0 - 0.1, 0.35)) : 1);
  return (
    <AbsoluteFill style={{ background: '#efe5d1' }}>
      <AbsoluteFill style={{ transform: qx || qy ? `translate(${qx.toFixed(2)}px, ${qy.toFixed(2)}px)` : undefined }}>
        <Mir t={t} cam={cam} data={data} places={plan.places} rings={plan.rings} origin={origin} dim={dim} />
      </AbsoluteFill>
      {/* метки мест: падают, когда камера прилетела; под стоящей карточкой прячутся (карточка встала из метки) */}
      {plan.pins.map((p) => {
        const pl = byKey[p.place]; if (!pl) return null;
        const pk = crit(t - p.t, 0.5); if (pk <= 0) return null;
        const sp = projectOf(cam, [pl.x, pl.y]);
        // метка прячется в карту («маленькая снова прячется») и встаёт обратно в конце плана
        const ph = (plan.pinHide ?? []).filter((h) => h.place === p.place).map((h) => smoother(seg(t, h.t0, 0.45)) * (1 - smoother(seg(t, h.t1, 0.45))));
        const hide = Math.max(up(p.place), ...ph);
        return <Pin key={p.place} x={sp.x} y={sp.y} scale={sp.f * 0.95 * lerp(1, 0.4, hide)} drop={(1 - pk) * -340 * sp.f} opacity={clamp(pk * 4) * (1 - hide)} />;
      })}
      {plan.plans.map((q) => (q.kind === 'map' && q.label ? <Label key={q.id} q={q} place={byKey[q.place!]} t={t} /> : null))}
      <Timeline plan={plan} t={t} vis={tlVis} />
      {plan.plans.map((q) => (q.askT ? <Ask key={`ask-${q.id}`} a={q.askT} t={t} /> : null))}
      {cards.map((q) => {
        const c = cardK(q, t);
        return c.visible ? <Card key={q.id} q={q} t={t} mat={mat} anchor={anchor} /> : null;
      })}
      {plan.plans.filter((q) => q.full && q.inn).map((q) => {
        const from = Math.max(0, Math.round(q.inn!.t0 * plan.fps)), to = Math.round(((q.out ? q.out.t0 + q.out.d : plan.dur) + 0.05) * plan.fps);
        return <Sequence key={q.id} from={from} durationInFrames={Math.max(1, to - from)} layout="none"><Full q={q} t={t} H={plan.h} /></Sequence>;
      })}
      <Stages plans={plan.plans} t={t} fps={plan.fps} />
      {plan.plans.map((q) => (q.kind === 'final' && q.plate && t >= q.plate.t0 ? <Final key={q.id} t={t} q={q} box={plan.layout.final} /> : null))}
      <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.08, pointerEvents: 'none' }} />
      <Subs subs={plan.subs} t={t} y={plan.layout.sub.y} yBottom={plan.layout.sub.yBottom} />
    </AbsoluteFill>
  );
};
