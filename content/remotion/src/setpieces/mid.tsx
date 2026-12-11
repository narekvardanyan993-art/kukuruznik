// Номера ролика r27 «МИД» — «Меня так и не достроили» (серия «Ինչը կքանդեն հաջորդը» №2; сценарий Duet, content/scripts/duet/mid.md).
// Только моушн-графика кодом (CLAUDE.md §4, исключение для роликов): золотая линия орнамента (условный узор, не фриз здания),
// план площади сверху условными линиями, стеклянные блоки-объёмы, штамп, текст. Само здание показывают фото между номерами.
// Реестр — content/remotion/setpieces.json (гейт law_setpieces). Начало и конец ролика — рифма: узор обрывается → досказан и осыпается.
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { SPProps, useSPFonts, rnd, clamp01, ease, lerp } from './common';

const SANS = '"Chka Sans", "Noto Sans Armenian", sans-serif';
const GOLD = '#e6b863', GOLD_HI = '#ffe1a0', PENCIL = 'rgba(214,200,176,0.32)';
const INK_BG = 'radial-gradient(ellipse at 28% 22%, #3b2c22 0%, #1d1611 52%, #0d0a08 100%)';

// ---------- общий условный узор: две переплетённые ленты, розетки в петлях, кромки сверху и снизу ----------
const X0 = 120, X1 = 960, YC = 980, AMP = 92, PER = 210, EDGE = 132;
type Pt = [number, number];
const strand = (sign: number): Pt[] => {
  const out: Pt[] = [];
  for (let x = X0; x <= X1; x += 4) out.push([x, YC + sign * AMP * Math.sin(((x - X0) / PER) * Math.PI * 2)]);
  return out;
};
const STRANDS = [strand(1), strand(-1)];
const ROSETTES = Array.from({ length: Math.floor((X1 - X0) / (PER / 2)) }, (_, i) => X0 + PER / 4 + (i * PER) / 2).filter((x) => x < X1 - 20);
const upTo = (pts: Pt[], front: number) => pts.filter((p) => p[0] <= front);
const poly = (pts: Pt[]) => pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ');

const Rosette: React.FC<{ cx: number; s: number; col: string; w: number }> = ({ cx, s, col, w }) => (
  <g transform={`translate(${cx},${YC}) scale(${s})`}>
    <circle r={34} fill="none" stroke={col} strokeWidth={w} />
    {Array.from({ length: 8 }, (_, k) => (
      <ellipse key={k} rx={9} ry={26} cy={-2} fill="none" stroke={col} strokeWidth={w * 0.8} transform={`rotate(${k * 45}) translate(0,-14)`} />
    ))}
    <circle r={6} fill={col} />
  </g>
);

const Band: React.FC<{ front: number; col: string; glow: number; w?: number }> = ({ front, col, glow, w = 7 }) => (
  <g style={{ filter: glow ? `drop-shadow(0 0 ${10 * glow}px rgba(255,200,110,${0.7 * glow}))` : undefined }}>
    {[YC - EDGE, YC + EDGE].map((y) => <line key={y} x1={X0} y1={y} x2={Math.max(X0, front)} y2={y} stroke={col} strokeWidth={w * 0.7} strokeLinecap="round" />)}
    {STRANDS.map((s, i) => <polyline key={i} points={poly(upTo(s, front))} fill="none" stroke={col} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />)}
    {ROSETTES.map((cx, i) => (cx < front - 10 ? <Rosette key={i} cx={cx} s={ease((front - cx) / 60)} col={col} w={w * 0.55} /> : null))}
  </g>
);

const Pencil: React.FC<{ a: number }> = ({ a }) => (
  <g opacity={a}>
    {[YC - EDGE, YC + EDGE].map((y) => <line key={y} x1={X0} y1={y} x2={X1} y2={y} stroke={PENCIL} strokeWidth={2} strokeDasharray="7 9" />)}
    {STRANDS.map((s, i) => <polyline key={i} points={poly(s)} fill="none" stroke={PENCIL} strokeWidth={2} strokeDasharray="7 9" />)}
    {ROSETTES.map((cx, i) => <Rosette key={i} cx={cx} s={1} col={PENCIL} w={1.6} />)}
  </g>
);

const Caption: React.FC<{ text: string; y: number; size: number; a: number; color?: string; weight?: number; spacing?: number }> = ({ text, y, size, a, color = '#f6efe2', weight = 700, spacing = 0 }) => (
  <div style={{ position: 'absolute', left: 110, width: 860, top: y, textAlign: 'center', fontFamily: SANS, fontWeight: weight, fontSize: size,
    letterSpacing: spacing, color, opacity: a, transform: `translateY(${(1 - a) * 14}px)`, textShadow: '0 3px 18px rgba(0,0,0,0.7)' }}>{text}</div>
);

// ---------- 1. «Резец остановился»: узор режется золотой линией слева направо и встаёт на середине; дальше — только карандаш замысла ----------
export const MidUnfinished: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const stop = Number(P.stopFrac ?? 0.52);
  const drawFrom = Number(P.drawFrom ?? 0.15), drawTo = Number(P.drawTo ?? 2.3);
  const front = X0 + (X1 - X0) * stop * ease((t - drawFrom) / (drawTo - drawFrom));
  const stopped = t >= drawTo;
  // резец у края: искры на ходу, после остановки — дрожит и гаснет
  const tipA = stopped ? clamp01(1 - (t - drawTo) / 1.6) : clamp01((t - drawFrom) / 0.2);
  const jitter = stopped ? Math.sin(t * 40) * 2.2 * tipA : 0;
  const zoom = lerp(t, 0, T, 1.0, 1.07);
  if (!ok) return <AbsoluteFill style={{ background: '#0d0a08' }} />;
  return (
    <AbsoluteFill style={{ background: INK_BG, overflow: 'hidden' }}>
      {/* косой свет слева сверху */}
      <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(115deg, rgba(255,214,160,0.14) 0%, rgba(0,0,0,0) 46%)' }} />
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0, transformOrigin: `${front}px ${YC}px`, transform: `scale(${zoom})` }}>
        <Pencil a={lerp(t, 0, 0.6, 0.65, 1)} />
        <Band front={front} col={GOLD} glow={0.55} />
        {/* граница: где резец встал — вертикальная волосяная линия */}
        <line x1={front} y1={YC - EDGE - 46} x2={front} y2={YC + EDGE + 46} stroke="rgba(255,225,160,0.55)" strokeWidth={1.5}
          strokeDasharray="4 6" opacity={stopped ? clamp01((t - drawTo) / 0.4) : 0} />
        <g transform={`translate(${front + jitter},${YC + Math.sin(((front - X0) / PER) * Math.PI * 2) * AMP})`} opacity={tipA}>
          <circle r={9} fill={GOLD_HI} style={{ filter: 'drop-shadow(0 0 14px rgba(255,210,120,0.95))' }} />
          {!stopped && Array.from({ length: 7 }, (_, k) => {
            const ph = (t * 3.1 + rnd(k + 3)) % 1;
            const a = rnd(k * 7 + 1) * Math.PI * 2;
            return <circle key={k} cx={Math.cos(a) * ph * 46} cy={Math.sin(a) * ph * 46 + ph * ph * 30} r={2.4 * (1 - ph)} fill={GOLD_HI} opacity={1 - ph} />;
          })}
        </g>
      </svg>
      <Caption text="Կառավարության երկրորդ տուն · 1955" y={300} size={40} a={lerp(t, 0, 0.4, 0.75, 1)} color="#e9d8b6" weight={500} />
      <Caption text="Կիսատ" y={1196} size={104} a={lerp(t, Number(P.titleAt ?? 3.4), Number(P.titleAt ?? 3.4) + 0.35, 0, 1)} color={GOLD_HI} weight={900} spacing={6} />
    </AbsoluteFill>
  );
};

// ---------- 2. «Объёмы прилипают»: план площади сверху, штамп «утверждено», стеклянные блоки подползают и липнут к контуру; цитата без имени ----------
const OV = { cx: 630, cy: 1070, rx: 250, ry: 350 };   // овал правее и ниже: дуга с объёмами — в кадре и не под цитатой
const onOval = (deg: number, off: number): Pt => {
  const a = (deg * Math.PI) / 180;
  return [OV.cx + Math.cos(a) * (OV.rx + off), OV.cy + Math.sin(a) * (OV.ry + off)];
};
const ARC_FROM = 188, ARC_TO = 262;                   // дуга здания на северо-западе овала (условно)
const arcPath = (off: number, a0 = ARC_FROM, a1 = ARC_TO) => {
  const pts: Pt[] = [];
  for (let d = a0; d <= a1; d += 2) pts.push(onOval(d, off));
  return pts;
};
const BLOCKS = [   // где блок прилипает (градус дуги), откуда едет (dx, dy), размер
  { deg: 200, from: [-420, 120], w: 120, h: 170 },
  { deg: 228, from: [-380, -300], w: 150, h: 130 },
  { deg: 253, from: [120, -460], w: 130, h: 150 },
];

export const MidVolumes: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const stampAt = Number(P.stampAt ?? 1.5);
  const docks: number[] = P.docks ?? [2.6, 3.3, 4.0];
  const quoteAt = Number(P.quoteAt ?? 4.6);
  const draw = ease(t / 1.1);
  const outer = arcPath(120), inner = arcPath(30);
  const bandPts = [...inner, ...outer.slice().reverse()];
  // толчок контура в момент, когда блок прилип
  const kick = docks.reduce((s, d) => s + (t >= d && t < d + 0.25 ? Math.sin(((t - d) / 0.25) * Math.PI) * (1 - (t - d) / 0.25) : 0), 0);
  const stampK = ease((t - stampAt) / 0.18);
  const qa = lerp(t, quoteAt, quoteAt + 0.3, 0, 1);
  const quote = 'Սա արդեն հերթական աննորմալությունը կլինի';
  const chars = Math.floor(clamp01((t - quoteAt) / 1.1) * quote.length);
  if (!ok) return <AbsoluteFill style={{ background: '#141c24' }} />;
  return (
    <AbsoluteFill style={{ background: 'radial-gradient(ellipse at 50% 45%, #22303b 0%, #141c24 60%, #0b1015 100%)', overflow: 'hidden' }}>
      {/* калька: тонкая сетка */}
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
        {Array.from({ length: 28 }, (_, i) => <line key={'v' + i} x1={i * 40} y1={0} x2={i * 40} y2={1920} stroke="rgba(170,205,230,0.05)" strokeWidth={1} />)}
        {Array.from({ length: 49 }, (_, i) => <line key={'h' + i} x1={0} y1={i * 40} x2={1080} y2={i * 40} stroke="rgba(170,205,230,0.05)" strokeWidth={1} />)}
        <g transform={`translate(${kick * 5},${kick * -3})`}>
          {/* овал площади */}
          <ellipse cx={OV.cx} cy={OV.cy} rx={OV.rx} ry={OV.ry} fill="none" stroke="rgba(215,232,245,0.75)" strokeWidth={3}
            pathLength={1} strokeDasharray={`${draw} 1`} />
          <ellipse cx={OV.cx} cy={OV.cy} rx={OV.rx - 70} ry={OV.ry - 90} fill="none" stroke="rgba(215,232,245,0.25)" strokeWidth={1.5}
            strokeDasharray="6 10" opacity={draw} />
          {/* контур здания — условная дуга (не рисунок здания) */}
          <polygon points={poly(bandPts)} fill={`rgba(230,184,99,${0.16 * draw})`} stroke={GOLD} strokeWidth={4} strokeLinejoin="round"
            pathLength={1} strokeDasharray={`${draw} 1`} />
          {/* стеклянные объёмы */}
          {BLOCKS.map((b, i) => {
            const k = ease((t - (docks[i] - 0.75)) / 0.75);
            const over = t > docks[i] ? Math.sin(clamp01((t - docks[i]) / 0.3) * Math.PI) * 0.04 : 0;
            const [ax, ay] = onOval(b.deg, 120 + b.h / 2 - 6);
            const rot = b.deg + 90;
            const x = ax + b.from[0] * (1 - k), y = ay + b.from[1] * (1 - k);
            const glow = t >= docks[i] ? clamp01(1 - (t - docks[i]) / 0.6) : 0;
            return (
              <g key={i} transform={`translate(${x},${y}) rotate(${rot}) scale(${1 + over})`} opacity={clamp01((t - (docks[i] - 0.8)) / 0.2)}>
                <rect x={-b.w / 2} y={-b.h / 2} width={b.w} height={b.h} rx={6} fill="rgba(150,205,245,0.22)" stroke="rgba(205,236,255,0.9)" strokeWidth={2.5} />
                <rect x={-b.w / 2 + 8} y={-b.h / 2 + 8} width={b.w * 0.35} height={b.h - 16} rx={4} fill="rgba(255,255,255,0.10)" />
                <line x1={-b.w / 2} y1={b.h / 2} x2={b.w / 2} y2={b.h / 2} stroke={`rgba(255,230,170,${0.3 + 0.7 * glow})`} strokeWidth={4 + 6 * glow} />
              </g>
            );
          })}
        </g>
      </svg>
      {/* штамп «утверждено» */}
      <div style={{ position: 'absolute', left: 190, top: 1150, width: 640, padding: '18px 10px', textAlign: 'center', border: '6px double rgba(214,88,62,0.92)',
        borderRadius: 10, color: 'rgba(226,96,70,0.95)', fontFamily: SANS, fontWeight: 900, fontSize: 46, letterSpacing: 2,
        opacity: stampK, transform: `rotate(-7deg) scale(${1.5 - 0.5 * stampK})`, mixBlendMode: 'screen' }}>
        ՀԱՅԵՑԱԿԱՐԳԸ ՀԱՍՏԱՏՎԱԾ Է
        <div style={{ fontSize: 30, fontWeight: 700, letterSpacing: 4, marginTop: 6 }}>30.09.2026</div>
      </div>
      {/* цитата архитектора — без имени (правило 16) */}
      <div style={{ position: 'absolute', left: 0, right: 0, top: 250, height: 300, background: 'linear-gradient(rgba(8,11,14,0.78), rgba(8,11,14,0))', opacity: qa }} />
      <div style={{ position: 'absolute', left: 120, width: 840, top: 300, textAlign: 'center', fontFamily: SANS, fontWeight: 700, fontSize: 50, lineHeight: 1.25,
        color: '#f4ecdf', opacity: qa, textShadow: '0 3px 16px rgba(0,0,0,0.8)' }}>
        «{quote.slice(0, chars)}<span style={{ opacity: chars < quote.length ? 1 : 0 }}>|</span>{chars >= quote.length ? '»' : ''}
      </div>
      <Caption text="— ճարտարապետ, 2026" y={445} size={34} a={lerp(t, quoteAt + 1.15, quoteAt + 1.45, 0, 1)} color="#bcd0de" weight={500} />
    </AbsoluteFill>
  );
};

// ---------- 3. «Вместо окончания»: узор досказан золотом до конца, держится миг и осыпается песком; финальная строка ----------
const GRAINS = (() => {
  const g: { x: number; y: number; s: number; d: number }[] = [];
  let n = 0;
  for (const s of STRANDS) for (let i = 0; i < s.length; i += 2) g.push({ x: s[i][0], y: s[i][1], s: 2.6 + rnd(n) * 2.4, d: rnd(n++ * 3 + 1) });
  for (const y of [YC - EDGE, YC + EDGE]) for (let x = X0; x <= X1; x += 9) g.push({ x, y, s: 2.2 + rnd(n) * 2, d: rnd(n++ * 3 + 1) });
  for (const cx of ROSETTES) for (let k = 0; k < 36; k++) {
    const a = (k / 36) * Math.PI * 2;
    g.push({ x: cx + Math.cos(a) * 34, y: YC + Math.sin(a) * 34, s: 2.4 + rnd(n) * 2, d: rnd(n++ * 3 + 1) });
  }
  return g;
})();

export const MidFinishCrumble: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const stop = Number(P.stopFrac ?? 0.52);
  const finishTo = Number(P.finishTo ?? 0.55), crumbleAt = Number(P.crumbleAt ?? 0.95), textAt = Number(P.textAt ?? 1.05);
  const front = X0 + (X1 - X0) * (stop + (1 - stop) * ease(t / finishTo));
  const solid = t < crumbleAt;
  const glow = solid ? 0.55 + 0.45 * Math.sin(clamp01((t - finishTo) / (crumbleAt - finishTo)) * Math.PI) : 0;
  if (!ok) return <AbsoluteFill style={{ background: '#0d0a08' }} />;
  return (
    <AbsoluteFill style={{ background: INK_BG, overflow: 'hidden' }}>
      <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(115deg, rgba(255,214,160,0.14) 0%, rgba(0,0,0,0) 46%)' }} />
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
        {solid ? <Band front={front} col={t > 0.05 ? GOLD_HI : GOLD} glow={glow} /> : GRAINS.map((g, i) => {
          const tt = t - crumbleAt - g.d * 0.35;                  // песчинки срываются не разом
          if (tt < 0) return <circle key={i} cx={g.x} cy={g.y} r={g.s * 0.9} fill={GOLD_HI} />;
          const y = g.y + 30 * tt + 900 * tt * tt;
          const x = g.x + (rnd(i * 5 + 2) - 0.5) * 70 * tt;
          return <circle key={i} cx={x} cy={y} r={g.s * (1 - 0.4 * clamp01(tt))} fill={GOLD} opacity={clamp01(1 - tt / 0.9)} />;
        })}
      </svg>
      <Caption text="Ավարտի փոխարեն՝" y={300} size={56} a={lerp(t, textAt, textAt + 0.35, 0, 1)} color="#f6efe2" weight={900} />
      <Caption text="վերափոխում" y={378} size={56} a={lerp(t, textAt + 0.12, textAt + 0.47, 0, 1)} color="#f6efe2" weight={900} />
      <Caption text="chka.am" y={480} size={46} a={lerp(t, textAt + 0.35, textAt + 0.65, 0, 1)} color={GOLD_HI} weight={700} spacing={3} />
    </AbsoluteFill>
  );
};
