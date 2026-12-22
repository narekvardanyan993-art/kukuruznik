// Монтажёр, A-РЕФ (Duet A, 19.12): приёмы из эталонов Нарека (narek-1, narek-2 от @marvix.motion; t1–t3) — слоями поверх ЛЮБОЙ сцены.
// Это не шаблон ролика: доска включает приём строкой в scene.fx (board.json), код один для всех роликов.
// Без SVG-фильтров: размытие — «призраки» (копии со сдвигом по кругу), поэтому лист без браузера (cairosvg) и Remotion рисуют одно и то же.
//   grid    — чертёжная сетка и музейная метка на стене (приём 1)
//   tone    — «dark»: смена полярности на повороте истории (приём 2; цвета — ToneCtx в draw.ts)
//   gobo    — тень оконного переплёта на стене, покачивается (приём 5б)
//   bokeh   — огромное размытое слово у нижнего края, ближе камеры, плывёт ×1,6 (приём 5а)
//   select  — пунктирная рамка выделения с 8 ручками вокруг детали (приём 7а)
//   ortho   — Г-выноска: прямые углы, точки на концах, подпись пишется (приём 7б)
//   crack   — трещины расходятся по фото на слове «снесли» (t2 «quiebra» → у нас снос)
//   snap    — вход рывком 0,18 с: поворот 6° → 0, ×1,08 → 1, след (приём 8) — вместо мягкой склейки 0,12 с
//   jcut    — звук-удар за 0,12 с ДО склейки (приём 10): только план звука, кадр не меняет (fxCues в grammar.mjs)
import React from 'react';
import { W, H, SAFE, TOK, prog, lerp, easeOut, twos, drawn, drawnSeq, roughLine, textW, writeK, clamp01, tk, withAlpha, DEEP } from './draw';
import { PHOTO_WIN, FX } from './grammar.mjs';

export type FxSpec = {
  grid?: { kind?: 'draft' | 'plate'; label?: string };
  tone?: 'light' | 'dark';
  gobo?: { angle?: number };
  bokeh?: { text: string };
  select?: { box: number[]; at?: number };
  ortho?: { from: number[]; to: number[]; label?: string; at?: number; pill?: boolean; size?: number };
  crack?: { center: number[]; at?: number; len?: number };
  snap?: boolean;
  jcut?: boolean | { file?: string; db?: number };
};
export { FX };

/** Размытие без фильтра: n копий по кругу радиуса r + резкая копия. a — доля резкости 0…1. */
export const Ghost: React.FC<{ r: number; n?: number; op?: number; children: React.ReactNode }> = ({ r, n = 8, op = 1, children }) => {
  if (r < 0.6) return <g opacity={op}>{children}</g>;
  const cps = [];
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    cps.push(<g key={i} transform={`translate(${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)})`} opacity={(1.6 / n).toFixed(3)}>{children}</g>);
  }
  return <g opacity={op}>{cps}</g>;
};

/** Прямоугольник с «дыркой» — чтобы сетка и тень были на стене, но не на фото. */
const holePath = (hole?: number[]) =>
  `M0 0 H${W} V${H} H0 Z` + (hole ? ` M${hole[0]} ${hole[1]} V${hole[3]} H${hole[2]} V${hole[1]} Z` : '');

// ---------------------------------------------------------------- grid
export const GridFx: React.FC<{ t: number; p: NonNullable<FxSpec['grid']>; hole?: number[]; id: string }> = ({ t, p, hole, id }) => {
  const c = tk();
  const k = easeOut(prog(twos(t), 0, 0.45));   // линии чертятся за 0,45 с — первое событие сцены
  const lines: string[] = [];
  for (const x of [270, 540, 810]) lines.push(`M${x} 0 V${H}`);
  for (const y of [330, 610, 890, 1170, 1450]) lines.push(`M0 ${y} H${W}`);
  const circ = p.kind === 'plate' ? [180, 300] : [300, 430];
  const cross = [[SAFE.x0, SAFE.y0], [SAFE.x1, SAFE.y0], [SAFE.x0, 1600], [SAFE.x1, 1600]];
  return (
    <g opacity={0.11 * (c.name === 'dark' ? 1.4 : 1)}>
      <clipPath id={id}><path d={holePath(hole)} clipRule="evenodd" fillRule="evenodd" /></clipPath>
      <g clipPath={`url(#${id})`}>
        {lines.map((d, i) => { const s = drawn(d, clamp01(k * 1.3 - i * 0.04)); return <path key={i} d={d} stroke={c.ink} strokeWidth={1.6} fill="none" strokeDasharray={s.dash} strokeDashoffset={s.offset} />; })}
        {circ.map((r, i) => <circle key={'c' + i} cx={540} cy={890} r={r * lerp(0.92, 1, k)} fill="none" stroke={c.ink} strokeWidth={1.6} opacity={k} />)}
        {cross.map(([x, y], i) => <path key={'x' + i} d={`M${x - 14} ${y} H${x + 14} M${x} ${y - 14} V${y + 14}`} stroke={c.ink} strokeWidth={2.4} opacity={k} />)}
      </g>
      {p.label && <text x={SAFE.x0} y={232} fontFamily={TOK.sans} fontWeight={700} fontSize={24} letterSpacing={3} fill={c.ink} opacity={4 * k}>{p.label}</text>}
    </g>
  );
};

// ---------------------------------------------------------------- gobo
export const GoboFx: React.FC<{ t: number; p: NonNullable<FxSpec['gobo']>; id: string }> = ({ t, p, id }) => {
  const c = tk();
  const sway = Math.sin(t * 0.8) * 14;
  const ang = p.angle ?? -24;
  const col = c.name === 'dark' ? withAlpha(TOK.paper2, 0.06) : withAlpha(TOK.ink, 0.055);
  const bands = [-260, 40, 340, 640];   // переплёт: 4 полосы окна
  return (
    <g transform={`translate(${sway} 0) rotate(${ang} 540 960)`} opacity={easeOut(prog(t, 0, 0.5))}>
      <defs>
        <linearGradient id={id} x1="0" x2="1" y1="0" y2="0">
          <stop offset="0" stopColor={col} stopOpacity={0} /><stop offset="0.25" stopColor={col} />
          <stop offset="0.75" stopColor={col} /><stop offset="1" stopColor={col} stopOpacity={0} />
        </linearGradient>
      </defs>
      {bands.map((x, i) => <rect key={i} x={x} y={-600} width={240} height={3200} fill={`url(#${id})`} />)}
    </g>
  );
};

// ---------------------------------------------------------------- bokeh
export const BokehFx: React.FC<{ t: number; p: NonNullable<FxSpec['bokeh']> }> = ({ t, p }) => {
  const c = tk();
  const size = 300;
  const x = 600 - 96 * t;                      // ×1,6 быстрее камеры сцены (≈60 px/с): «ближе к объективу»
  return (
    <g opacity={0.33 * easeOut(prog(t, 0, 0.4))}>
      <Ghost r={16} n={10}>
        <text x={x} y={1880} fontFamily={TOK.sans} fontWeight={900} fontSize={size} fill={c.accent} textAnchor="middle">{p.text}</text>
      </Ghost>
    </g>
  );
};

// ---------------------------------------------------------------- select
export const SelectFx: React.FC<{ t: number; p: NonNullable<FxSpec['select']> }> = ({ t, p }) => {
  const c = tk();
  const at = p.at ?? 0.4;
  const k = prog(t, at, 0.25);
  if (k <= 0) return null;
  const [x0, y0, x1, y1] = p.box;
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const s = lerp(1.08, 1, easeOut(k));
  const hs = 14;
  const hd = [[x0, y0], [cx, y0], [x1, y0], [x1, cy], [x1, y1], [cx, y1], [x0, y1], [x0, cy]];
  return (
    <g transform={`translate(${cx} ${cy}) scale(${s}) translate(${-cx} ${-cy})`} opacity={easeOut(k)}>
      <rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} fill="none" stroke={c.accent} strokeWidth={3} strokeDasharray="10 8" />
      {hd.map(([x, y], i) => <rect key={i} x={x - hs / 2} y={y - hs / 2} width={hs} height={hs} fill={c.paper2} stroke={c.accent} strokeWidth={3} />)}
    </g>
  );
};

// ---------------------------------------------------------------- ortho
export const orthoD = (a: number[], b: number[]) => `M${a[0]} ${a[1]} L${a[0]} ${b[1]} L${b[0]} ${b[1]}`;
export const OrthoFx: React.FC<{ t: number; p: NonNullable<FxSpec['ortho']>; id: string }> = ({ t, p, id }) => {
  const c = tk();
  const at = p.at ?? 0.5;
  const d = orthoD(p.from, p.to);
  const s = drawn(d, easeOut(prog(twos(t), at, 0.35)));
  const dot0 = prog(t, at, 0.08), dot1 = prog(t, at + 0.33, 0.08);
  const right = p.to[0] >= p.from[0];
  const size = p.size ?? 44;
  const k = writeK(t, at + 0.38, 0.4);
  const lx = right ? p.to[0] + 22 : p.to[0] - 22;
  const lw = p.label ? textW(p.label, size) * 1.12 + 20 : 0;
  return (
    <g>
      <path d={d} fill="none" stroke={c.ink} strokeWidth={3.5} strokeDasharray={s.dash} strokeDashoffset={s.offset} strokeLinejoin="miter" />
      {dot0 > 0 && <circle cx={p.from[0]} cy={p.from[1]} r={8 * dot0} fill={c.accent} />}
      {dot1 > 0 && <circle cx={p.to[0]} cy={p.to[1]} r={8 * dot1} fill={c.accent} />}
      {p.label && k > 0 && (
        <g>
          {p.pill && <rect x={(right ? lx - 10 : lx - lw) - 8} y={p.to[1] - size * 0.72} width={(lw + 16) * k} height={size * 1.3} rx={10} fill={c.paper2} opacity={0.94} />}
          <clipPath id={id}><rect x={right ? lx - 10 : lx - lw} y={p.to[1] - size} width={lw * k} height={size * 1.6} /></clipPath>
          <text x={lx} y={p.to[1] + size * 0.36} fontFamily={TOK.sans} fontWeight={700} fontSize={size} fill={c.ink} textAnchor={right ? 'start' : 'end'} clipPath={`url(#${id})`}>{p.label}</text>
        </g>
      )}
    </g>
  );
};

// ---------------------------------------------------------------- crack
/** Детерминированная ломаная трещина: ветки от центра, каждая — 5–7 изломов. */
export const crackPaths = (center: number[], len = 260, seed = 7) => {
  let r = seed * 9301 + 49297;
  const rnd = () => ((r = (r * 9301 + 49297) % 233280) / 233280);
  const out: string[] = [];
  const nb = 5;
  for (let b = 0; b < nb; b++) {
    let a = (b / nb) * Math.PI * 2 + rnd() * 0.6;
    let [x, y] = center;
    const pts = [[x, y]];
    const steps = 5 + Math.floor(rnd() * 3);
    const L = len * (0.55 + rnd() * 0.6);
    for (let i = 0; i < steps; i++) {
      a += (rnd() - 0.5) * 0.9;
      x += Math.cos(a) * (L / steps); y += Math.sin(a) * (L / steps);
      pts.push([x, y]);
    }
    out.push(pts.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(' '));
  }
  return out;
};
export const CrackFx: React.FC<{ t: number; p: NonNullable<FxSpec['crack']> }> = ({ t, p }) => {
  const at = p.at ?? 1.0;
  const k = easeOut(prog(t, at, 0.22));      // раскол резкий (0,22 с), дальше стоит
  if (k <= 0) return null;
  const ds = crackPaths(p.center, p.len ?? 260);
  return (
    <g>
      {ds.map((d, i) => { const s = drawn(d, k); return <path key={'h' + i} d={d} transform="translate(2 2)" fill="none" stroke={withAlpha(TOK.paper2, 0.7)} strokeWidth={3} strokeDasharray={s.dash} strokeDashoffset={s.offset} />; })}
      {ds.map((d, i) => { const s = drawn(d, k); return <path key={'c' + i} d={d} fill="none" stroke={withAlpha(DEEP, 0.9)} strokeWidth={4} strokeLinejoin="bevel" strokeDasharray={s.dash} strokeDashoffset={s.offset} />; })}
    </g>
  );
};

// ---------------------------------------------------------------- snap
export const SNAP_DUR = 0.18;
/** Вход рывком: доля 0…1 первых 0,18 с сцены → поворот, масштаб, сила следа. */
export const snapState = (t: number) => {
  const k = easeOut(clamp01(t / SNAP_DUR));
  if (t >= SNAP_DUR) return { rot: 0, scale: 1, trail: 0 };
  return { rot: lerp(6, 0, k), scale: lerp(1.08, 1, k), trail: 1 - k };
};

/** Все слои-приёмы одной сцены поверх неё. hole — окно фото (сетка и тень его не трогают). */
export const FxLayers: React.FC<{ t: number; fx?: FxSpec; type: string; sid: string }> = ({ t, fx, type, sid }) => {
  if (!fx) return null;
  const hole = type === 'photo' ? PHOTO_WIN : undefined;
  return (
    <g>
      {fx.gobo && <g><clipPath id={`gc-${sid}`}><path d={holePath(hole)} clipRule="evenodd" fillRule="evenodd" /></clipPath><g clipPath={`url(#gc-${sid})`}><GoboFx t={t} p={fx.gobo} id={`gg-${sid}`} /></g></g>}
      {fx.grid && <GridFx t={t} p={fx.grid} hole={hole} id={`gr-${sid}`} />}
      {fx.crack && <CrackFx t={t} p={fx.crack} />}
      {fx.select && <SelectFx t={t} p={fx.select} />}
      {fx.ortho && <OrthoFx t={t} p={fx.ortho} id={`or-${sid}`} />}
      {fx.bokeh && <BokehFx t={t} p={fx.bokeh} />}
    </g>
  );
};
