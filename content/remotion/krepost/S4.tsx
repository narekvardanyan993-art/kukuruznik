// Сцена 4 (фразы 7–8): в тёмном зале рисуются ряды стульев, свет находит один — шляпа и рукопись. Рукопись поднимается к нам, пишется, стареет и получает два знакомых штампа.
import React, { useMemo } from 'react';
import { AbsoluteFill } from 'remotion';
import { A, C, Chair, Finish, Hat, Imprint, Manuscript, Quill, StampObj, WIN_MASK, bump, clamp, hash, lerp, mirDefs, ptsOf, seg, smoother, starShards } from './parts';
import { fallEase } from '../karta/hook/common';
// @ts-ignore
import { V } from './time.mjs';
export const T4 = { chairs: 20.22, light: V(22.40) - 0.1, hat: V(22.40) + 0.02, ms: V(22.40) + 0.24, up: V(23.30) - 0.08, write0: V(23.30) + 0.3, write1: V(25.5), old: V(24.95), st1: V(26.40), st2: V(27.40), back: V(28.30) + 0.02 };
const T = T4;
// зал: тёмный пол, над рядами — полоса зеркального потолка с искрами
export const HallRoom: React.FC<{ glints?: (i: number, x: number, y: number) => number; light?: number }> = ({ glints, light = 0 }) => {
  const sh = useMemo(() => starShards(1080, 400, 12, 1.05), []);
  return (
    <AbsoluteFill style={{ background: 'linear-gradient(180deg, #2a181c 0%, #2f1c1e 30%, #23151a 44%, #3a241c 45%, #1c1012 78%, #120a0d 100%)' }}>
      <AbsoluteFill style={WIN_MASK}>
        <svg width={1080} height={1920} style={{ position: 'absolute' }}>
          {mirDefs}
          <g transform="translate(-40 200)">{sh.map((q) => { const g = glints ? glints(q.i, q.c[0], q.c[1]) : 0; return <g key={q.i}><polygon points={ptsOf(q.p)} fill={`url(#mir${(q.i * 5) % 6})`} opacity={0.13 + 0.5 * g} stroke="#c9a25a" strokeOpacity={0.55} strokeWidth={1.6} />{g > 0.02 ? <polygon points={ptsOf(q.p)} fill="#ffdf9e" opacity={0.7 * g} /> : null}</g>; })}</g>
          <rect x={0} y={598} width={1080} height={14} fill="#7d5a2c" opacity={0.8} /><rect x={0} y={612} width={1080} height={4} fill="#e2b45a" opacity={0.45} />
          {/* пол: доски к точке схода */}
          {Array.from({ length: 19 }, (_, i) => <line key={i} x1={500 + (i - 9) * 26} y1={864} x2={500 + (i - 9) * 150} y2={1500} stroke="#000" strokeOpacity={0.28} strokeWidth={3} />)}
        </svg>
      </AbsoluteFill>
      {light > 0 ? <AbsoluteFill style={{ opacity: light, mixBlendMode: 'screen', background: 'radial-gradient(48% 22% at 46% 53%, rgba(255,200,120,.55), rgba(255,180,90,0))' }} /> : null}
    </AbsoluteFill>
  );
};
const ROWS = [{ y: 745, s: 0.42, gap: 158, off: 0.5, n: 6 }, { y: 825, s: 0.62, gap: 226, off: 0, n: 5 }, { y: 930, s: 0.92, gap: 330, off: 0.5, n: 4 }, { y: 1096, s: 1.42, gap: 478, off: 0, n: 3 }];
export const Rows: React.FC<{ t0?: number; t: number; dim: number; lit: number; skipFront?: boolean }> = ({ t, t0, dim, lit }) => (
  <AbsoluteFill style={WIN_MASK}>
    {ROWS.map((r, ri) => Array.from({ length: r.n }, (_, i) => {
      const u = i - (r.n - 1) / 2, x = 500 + u * r.gap, main = ri === 3 && u === 0;
      const at = t0 === undefined ? -99 : t0 + ri * 0.1 + Math.abs(u) * 0.03;
      const d = clamp((t - at) / 0.42), f = clamp((t - at - 0.22) / 0.3);
      return <Chair key={ri + '-' + i} x={x} y={r.y} s={r.s} draw={d} fill={f} lit={main ? lit : 0} dim={main ? dim * (1 - lit) : clamp(dim + 0.12 * (3 - ri))} />;
    }))}
  </AbsoluteFill>
);
export const Props: React.FC<{ t: number; hat: number; ms: number; lit: number }> = ({ hat, ms, lit }) => <>
  {ms > 0 ? <div style={{ filter: `brightness(${0.75 + 0.3 * lit})`, opacity: clamp(ms * 3) }}><Manuscript x={575} y={lerp(560, 742, ms)} rot={7} s={0.34} lift={0.1 + (1 - ms) * 0.6} write={1} old={0.5} /></div> : null}
  {hat > 0 ? <Hat x={440} y={lerp(600, 842, hat)} s={0.84} rot={lerp(-14, -4, hat)} op={clamp(hat * 3)} lit={lit} /> : null}
</>;
export const Beam: React.FC<{ k: number; w?: number }> = ({ k, w = 1 }) => k <= 0 ? null : (
  <AbsoluteFill style={{ opacity: k, mixBlendMode: 'screen' }}>
    <svg width={1080} height={1920} style={{ position: 'absolute' }}><defs><linearGradient id="bm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ffe2a6" stopOpacity="0" /><stop offset=".35" stopColor="#ffd995" stopOpacity=".34" /><stop offset="1" stopColor="#ffd08a" stopOpacity=".1" /></linearGradient></defs>
      <path d={`M${500 - 46 * w} 270 L${500 + 46 * w} 270 L${500 + 285 * w} 1096 L${500 - 285 * w} 1096 Z`} fill="url(#bm)" style={{ filter: 'blur(12px)' }} />
      <ellipse cx={500} cy={1090} rx={300 * w} ry={52} fill="#ffcf86" opacity={0.42} style={{ filter: 'blur(14px)' }} /></svg>
  </AbsoluteFill>
);
export const S4: React.FC<{ t: number }> = ({ t }) => {
  const lit = smoother(seg(t, T.light, T.light + 0.35));
  const up = smoother(seg(t, T.up, T.up + 0.48)), back = smoother(seg(t, T.back, T.back + 0.42));
  const lift = up * (1 - back);
  const mx = lerp(575, 500, lift), my = lerp(742, 716, lift), ms = lerp(0.34, 1.02, lift), mr = lerp(7, -2, lift);
  const wr = seg(t, T.write0, T.write1), old = lerp(0, 1, smoother(seg(t, T.old, T.old + 0.6)));
  const stamp = (at: number, hx: number, hy: number, rot: number, side: number) => {
    const k = t - at; if (k < -0.4 || k > 0.6) return null;
    const inn = 1 - Math.pow(1 - seg(k, -0.4, -0.06), 3), oe = seg(k, 0.15, 0.58) ** 2;
    return <StampObj x={k < 0 ? lerp(500 + side * 620, hx, inn) : lerp(hx, 500 + side * 760, oe)} y={k < 0 ? lerp(150, hy, inn) : lerp(hy, 60, oe)} rot={k < 0 ? lerp(side * 18, rot, inn) : lerp(rot, side * 14, oe)} lift={k < 0 ? 1 - fallEase(seg(k, -0.2, 0)) : Math.min(1, seg(k, 0.13, 0.3))} squash={k >= 0 ? 1 - 0.05 * bump(seg(k, 0, 0.1)) : 1} s={0.86} />;
  };
  const sh = (at: number) => t >= at ? Math.exp(-(t - at) * 20) * Math.sin((t - at) * 85) * 7 : 0;
  const qi = Math.min(7, Math.floor(wr * 8)), qk = clamp(wr * 8 - qi);
  const s0 = Math.min(1, seg(t, T.write0 - 0.2, T.write0));
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#1c1012' }}>
      <HallRoom light={lit * (1 - 0.7 * lift)} />
      <Rows t={t} t0={T.chairs} dim={0.12 + 0.62 * lit} lit={lit * (1 - 0.6 * lift)} />
      <Beam k={lit * (1 - 0.8 * lift)} />
      <Props t={t} hat={A(t, T.hat, 0.32)} ms={t < T.up || back >= 1 ? A(t, T.ms, 0.32) : 0} lit={lit} />
      <AbsoluteFill style={{ background: 'radial-gradient(70% 45% at 46% 38%, rgba(18,9,12,.5), rgba(12,6,9,.82))', opacity: lift }} />
      {t >= T.up && back < 1 ? <div style={{ position: 'absolute', inset: 0, transform: `translateY(${sh(T.st1) + sh(T.st2)}px)` }}>
        {/* листы копятся стопкой: годы идут */}
        {[3, 2, 1].map((j) => { const k = A(t, T.old - 0.15 + (3 - j) * 0.16, 0.34) * (1 - back); return k > 0 ? <div key={j} style={{ opacity: clamp(k * 3) }}><Manuscript x={mx + j * 13 * k + (1 - k) * 420} y={my + j * 9} rot={mr + (hash(j) - 0.35) * 9} s={ms} lift={0.05} write={1} old={old} title={false} seed={j} /></div> : null; })}
        <Manuscript x={mx} y={my} rot={mr} s={ms} lift={0.12 + 0.4 * bump(up)} write={wr} old={old} />
        <div style={{ position: 'absolute', inset: 0, transformOrigin: `${mx}px ${my}px`, transform: `scale(${lerp(0.34, 1, lift)})`, opacity: clamp(lift * 4) }}>
          <Imprint k={t - T.st1} x={455} y={690} rot={-9} size={62} text="ԱՐԳԵԼԵՑԻՆ" sub="Մոսկվա" />
          <Imprint k={t - T.st2} x={545} y={890} rot={6} size={62} text="ԱՐԳԵԼԵՑԻՆ" sub="Պետերբուրգ" />
        </div>
      </div> : null}
      {wr > 0 && t < T.write1 + 0.3 ? <div style={{ opacity: s0 }}><Quill x={lerp(275 + 40, 690, t > T.write1 ? 1 : qk) + 260 * seg(t, T.write1, T.write1 + 0.3)} y={(t > T.write1 ? 940 : 632 + qi * 44) + 5 * Math.sin(t * 46) - 260 * seg(t, T.write1, T.write1 + 0.3)} s={0.92} /></div> : null}
      {stamp(T.st1, 455, 758, -9, 1)}
      {stamp(T.st2, 545, 958, 6, -1)}
      <Finish dark />
    </AbsoluteFill>
  );
};
