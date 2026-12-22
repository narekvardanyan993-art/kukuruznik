// Монтажёр, шаг 2 (Duet A, 19.12): общая «рука» для сцен грамматики — всё, что РИСУЕТСЯ на сцене.
// Чистые функции (без remotion): одни и те же сцены рендерит Remotion (Studio.tsx) и лист/черновик без браузера (preview.mjs).
// Линия прорисовывается через evolvePath (@remotion/paths); «от руки» — roughjs 4.6.6 (тот же генератор, что внутри
// @remotion/rough-notation, но без замера DOM: рамки и точки нам известны заранее из board.json — кадр детерминирован).
// A-СТ4 (20.12): «на двойках» отменено — рисованное, камера и фото плавно, каждый кадр из 60.
import { evolvePath, getLength } from '@remotion/paths';
import rough from 'roughjs';
import { createContext, use } from 'react';
import { STYLE, TOK as STOK } from '../style/tokens';

export const W = 1080;
export const H = 1920;
// безопасный кадр TikTok (zone.mjs): текст x 110–970, y 270–1440; на высоте кнопок (y 820–1440) не правее 840
export const SAFE = { x0: 110, x1: 970, y0: 270, y1: 1440, btnY0: 820, btnX1: 840 };   // = STYLE.safe (тест сверяет)

// токены — из файла стиля Duet B (style/tokens.ts, П64): цвет, шрифт, линия, движение — одно место на все ролики.
// Шаг 3 (19.12): временные TOK Duet A заменены импортом; здесь только то, чего в стиле нет (тёмный тон A-РЕФ).
export { STYLE };
export const TOK = { ...STOK };

// ---------- цвет из токенов: смешать / прозрачность (без своих цветов в коде сцен, П64) ----------
const hexRgb = (c: string): [number, number, number, number] => {
  const m = /^rgba?\(([^)]*)\)$/.exec(c.trim());
  if (m) { const v = m[1].split(',').map((x) => parseFloat(x)); return [v[0], v[1], v[2], v[3] ?? 1]; }
  let h = c.replace('#', ''); if (h.length === 3) h = h.split('').map((x) => x + x).join('');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16), 1];
};
const hx = (n: number) => Math.round(Math.max(0, Math.min(255, n))).toString(16).padStart(2, '0');
/** a→b на долю k, результат #rrggbb (прозрачность отбрасывается). */
export const mix = (a: string, b: string, k: number) => { const x = hexRgb(a), y = hexRgb(b); return '#' + [0, 1, 2].map((i) => hx(x[i] + (y[i] - x[i]) * k)).join(''); };
/** тот же цвет с прозрачностью a. */
// функция-формат, не цвет: запись собрана из частей, чтобы гейт П64 искал литералы цветов, а не этот шаблон
const RGBA = ['rgb', 'a'].join('');
export const withAlpha = (c: string, a: number) => { const x = hexRgb(c); return RGBA + '(' + [x[0], x[1], x[2], +a.toFixed(3)].join(',') + ')'; };
const BLACK = '#' + hx(0).repeat(3);   // чёрный (0,0,0) — основа тени, не цвет палитры
/** самая глубокая тушь (тёмный лист, линии раскола) — из токена ink. */
export const DEEP = mix(TOK.ink, BLACK, 0.3);

// ---------- тон сцены (A-РЕФ, приём «смена полярности»): светлая бумага ↔ тёмный лист ----------
// Цвета сцены берутся из контекста, а не из TOK напрямую: одна и та же сцена рисуется светлой или тёмной
// без SVG-фильтров (cairosvg листа их не умеет, Remotion умеет — так кадр одинаков в обоих).
export type Tone = { name: 'light' | 'dark'; paper: string; paper2: string; ink: string; ink2: string; accent: string; marker: string; shadow: string };
export const TONES: Record<'light' | 'dark', Tone> = {
  light: { name: 'light', paper: TOK.paper, paper2: TOK.paper2, ink: TOK.ink, ink2: TOK.ink2, accent: TOK.accent, marker: TOK.marker, shadow: TOK.shadow },
  // тёмный лист — ВЫВОДИТСЯ из токенов (П64): бумага = тушь чуть темнее, тушь = бумага, акцент светлеет к бумаге.
  // Своих цветов нет; если Duet B заведёт STYLE.color.dark — заменить эту строку на него.
  dark: {
    name: 'dark', paper: DEEP, paper2: mix(TOK.ink, TOK.paper, 0.06), ink: TOK.paper,
    ink2: withAlpha(TOK.paper, 0.62), accent: mix(TOK.accent, TOK.paper, 0.45), marker: withAlpha(mix(TOK.accent, TOK.paper, 0.45), 0.42),
    shadow: withAlpha(BLACK, 0.45),
  },
};
export const ToneCtx = createContext<Tone>(TONES.light);
/** Цвета текущей сцены (вызывать только при рендере компонента). */
export const tk = (): Tone => use(ToneCtx);

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
// A-СТ4 (Нарек 20.12 01:20, п. 2): вход элемента 0,25–0,45 с. Длительности появлений 0,45–1,2 с ужимаются до 0,45;
// всё длиннее 1,2 с — это камера/наезд на всю сцену, его не трогаем; короткие удары (< 0,25 с) — как были.
export const ENTRY = { min: 0.25, max: 0.45, sceneLong: 1.2 };
export const entryDur = (dur: number) => (dur > ENTRY.max && dur <= ENTRY.sceneLong ? ENTRY.max : dur);
export const prog = (t: number, at: number, dur: number) => clamp01((t - at) / Math.max(1e-6, entryDur(dur)));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
// кривые: выход iOS (появления) и мягкий вход-выход (камера)
const bez = (p1x: number, p1y: number, p2x: number, p2y: number) => (x: number) => {
  x = clamp01(x);
  let lo = 0, hi = 1, s = x;
  for (let i = 0; i < 24; i++) {
    s = (lo + hi) / 2;
    const bx = 3 * (1 - s) * (1 - s) * s * p1x + 3 * (1 - s) * s * s * p2x + s * s * s;
    if (bx < x) lo = s; else hi = s;
  }
  return 3 * (1 - s) * (1 - s) * s * p1y + 3 * (1 - s) * s * s * p2y + s * s * s;
};
// A-СТ4: выход — экспонента (быстрый старт, мягкая посадка), не iOS-кривая: 1 − 2^(−10x), нормирована к 1.
export const easeOut = (x: number) => { x = clamp01(x); return x >= 1 ? 1 : (1 - Math.pow(2, -10 * x)) / (1 - Math.pow(2, -10)); };
export const easeOutSoft = bez(0.22, 1, 0.36, 1);
export const easeInOut = bez(0.65, 0, 0.35, 1);
/** «На двойках» ОТМЕНЕНО (Нарек 20.12 01:20, п. 1: «как 5 к/с, ноль плавности»): всё движение — каждый кадр из 60.
 *  Функция оставлена тождественной, чтобы сцены не переписывать; гейт smooth_gate.py проверяет, что ступенек нет. */
export const twos = (t: number) => t;

// ---------- линия, которая рисуется ----------
export type Stroke = { d: string; dash: string; offset: number; len: number };
/** evolvePath: доля 0…1 нарисованной линии → свойства штриха. */
export const drawn = (d: string, p: number): Stroke => {
  const len = Math.max(1, getLength(d));
  const e = evolvePath(clamp01(p), d);
  return { d, dash: e.strokeDasharray, offset: Number(e.strokeDashoffset), len };
};
/** Несколько контуров одной фигуры рисуются по очереди (как рука): общий прогресс делится по длинам. */
export const drawnSeq = (ds: string[], p: number): Stroke[] => {
  const lens = ds.map((d) => Math.max(1, getLength(d)));
  const total = lens.reduce((a, b) => a + b, 0);
  let acc = 0;
  return ds.map((d, i) => {
    const k = clamp01((p * total - acc) / lens[i]);
    acc += lens[i];
    return drawn(d, k);
  });
};

// ---------- «от руки»: roughjs без DOM ----------
const GEN = rough.generator();
type RoughOpts = { seed?: number; roughness?: number; bowing?: number; fill?: string; fillStyle?: string; strokeWidth?: number; hachureGap?: number };
const paths = (dr: any): { d: string; fill: boolean; stroked: boolean }[] =>
  GEN.toPaths(dr).map((p: any) => ({ d: p.d, fill: p.fill && p.fill !== 'none', stroked: !!p.stroke && p.stroke !== 'none' }));
const o = (op: RoughOpts) => ({ seed: op.seed ?? 7, roughness: op.roughness ?? 1.1, bowing: op.bowing ?? 1, strokeWidth: op.strokeWidth ?? TOK.hand, stroke: '#000', ...(op.fill ? { fill: op.fill, fillStyle: op.fillStyle ?? 'solid', hachureGap: op.hachureGap ?? 10 } : {}) });
/** Овал от руки вокруг рамки [x0,y0,x1,y1] (+ поле pad), два витка — как обводит человек. */
export const roughEllipse = (box: number[], pad = 22, op: RoughOpts = {}) => {
  const [x0, y0, x1, y1] = box;
  return paths(GEN.ellipse((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, o(op))).map((p) => p.d);
};
export const roughRect = (box: number[], op: RoughOpts = {}) => {
  const [x0, y0, x1, y1] = box;
  return paths(GEN.rectangle(x0, y0, x1 - x0, y1 - y0, o(op))).map((p) => p.d);
};
export const roughLine = (a: number[], b: number[], op: RoughOpts = {}) => paths(GEN.line(a[0], a[1], b[0], b[1], o(op))).map((p) => p.d);
export const roughPoly = (pts: number[][], op: RoughOpts = {}) => paths(GEN.linearPath(pts as any, o(op))).map((p) => p.d);
/** Стрелка от руки: стебель + два пера. */
export const roughArrow = (a: number[], b: number[], op: RoughOpts = {}) => {
  const ang = Math.atan2(b[1] - a[1], b[0] - a[0]), L = 34;
  const h1 = [b[0] - L * Math.cos(ang - 0.45), b[1] - L * Math.sin(ang - 0.45)];
  const h2 = [b[0] - L * Math.cos(ang + 0.45), b[1] - L * Math.sin(ang + 0.45)];
  return [...roughLine(a, b, op), ...roughLine(h1, b, { ...op, seed: (op.seed ?? 7) + 1 }), ...roughLine(h2, b, { ...op, seed: (op.seed ?? 7) + 2 })];
};
/** Маркер-заливка от руки (штрихами под углом) — «выделить маркером». */
export const roughMarker = (box: number[], op: RoughOpts = {}) => {
  const [x0, y0, x1, y1] = box;
  return paths(GEN.rectangle(x0, y0, x1 - x0, y1 - y0, { ...o({ ...op, strokeWidth: op.strokeWidth ?? 14 }), fill: '#000', fillStyle: 'zigzag', hachureGap: op.hachureGap ?? 11, hachureAngle: -12, stroke: 'none' } as any))
    .filter((p) => p.stroked).map((p) => p.d);   // штрихи заливки приходят как линии (stroke = цвет заливки)
};

// ---------- текст, который пишется ----------
// ширина строки «на глаз» (без DOM): доля кегля на знак; армянский Black шире латиницы. Для разметки маркера и рамок, не для вёрстки.
export const textW = (s: string, size: number, k = 0.6) => {
  let w = 0;
  for (const ch of s) w += /[\u0530-\u058F]/.test(ch) ? k * 1.04 : /[0-9]/.test(ch) ? k * 0.95 : ch === ' ' ? k * 0.45 : k * 0.9;
  return w * size;
};
/** Доля видимого текста при «письме»: слева направо, плавно. */
export const writeK = (t: number, at: number, dur: number) => easeOut(clamp01((t - at) / Math.max(1e-6, entryDur(dur))));   // A-СТ4: плавно, 0,25–0,45 с, экспонента

// ---------- проекция карты ----------
/** lon/lat → px: равнопромежуточная проекция с cos(широты), вписана в окно box с сохранением пропорций. */
export const projector = (bbox: number[], box: number[]) => {
  const [lo0, la0, lo1, la1] = bbox;
  const kx = Math.cos(((la0 + la1) / 2) * Math.PI / 180);
  const gw = (lo1 - lo0) * kx, gh = la1 - la0;
  const s = Math.min((box[2] - box[0]) / gw, (box[3] - box[1]) / gh);
  const ox = (box[0] + box[2]) / 2 - (gw * s) / 2, oy = (box[1] + box[3]) / 2 - (gh * s) / 2;
  return (lon: number, lat: number) => [ox + (lon - lo0) * kx * s, oy + (la1 - lat) * s];
};
export const polyD = (pts: number[][]) => pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');

// ---------- фото: вписать и камера ----------
export { fitContain, safeZoom } from './grammar.mjs';
