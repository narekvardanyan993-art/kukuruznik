// Сцена 5 (фразы 9–11): свечи люстр гаснут по одной → загорается рампа → занавес открывается → пустое кресло в свете сцены: «ԱՌԱՋԻՆ» … «ՎԵՐՋԻՆ».
import React from 'react';
import { AbsoluteFill } from 'remotion';
import { A, C, CX, Chair, Finish, GOLD, Lamp, Smoke, Velvet, WIN_MASK, clamp, hash, lerp, seg, smoother } from './parts';
import { Beam, HallRoom, Props, Rows } from './S4';
// @ts-ignore
import { V } from './time.mjs';
export const T5 = { c0: 27.22, c1: V(29.75), ramp: V(30.05), open0: V(30.30), open1: V(31.75), title: V(31.13), cut: V(32.92) - 0.1, first: V(35.28), firstOut: V(36.5), last: V(36.90), dark: V(38.1) };
const T = T5;
const CANDLES: [number, number][] = []; // две люстры по пять свечей
[290, 710].forEach((cx) => [-104, -52, 0, 52, 104].forEach((dx) => CANDLES.push([cx + dx, 452 + (Math.abs(dx) === 104 ? -14 : Math.abs(dx) === 52 ? 4 : 12)])));
const ORDER = [0, 9, 4, 5, 2, 7, 1, 8, 3, 6];
export const outAt = (i: number) => T.c0 + (ORDER.indexOf(i) / 9) * (T.c1 - T.c0);
const Chandelier: React.FC<{ x: number; t: number; i0: number }> = ({ x, t, i0 }) => (
  <>
    <svg width={1080} height={1920} style={{ position: 'absolute' }}>
      <line x1={x} y1={200} x2={x} y2={420} stroke="#a8742c" strokeWidth={5} />
      <circle cx={x} cy={424} r={13} fill="#e8bd66" /><path d={`M${x - 14} 436 Q ${x} 540 ${x + 14} 436 Z`} fill="#c9963f" /><circle cx={x} cy={528} r={9} fill="#f0cd80" />
      {[-104, -52, 52, 104].map((d) => <path key={d} d={`M${x} 500 C ${x + d * 0.5} 540 ${x + d} 530 ${x + d} 492`} fill="none" stroke="#c9963f" strokeWidth={6} />)}
      {[-104, -52, 0, 52, 104].map((d, j) => { const [cx, cy] = CANDLES[i0 + j]; return <g key={d}><rect x={cx - 15} y={cy + 32} width={30} height={7} rx={3} fill="#e8bd66" /><rect x={cx - 6} y={cy} width={12} height={33} rx={2} fill="#f7efdc" /></g>; })}
      {[-78, -26, 26, 78].map((d) => <path key={'p' + d} d={`M${x + d} 520 l 6 12 l -6 14 l -6 -14 Z`} fill="#dfe9ec" opacity={0.75} />)}
    </svg>
    {[0, 1, 2, 3, 4].map((j) => { const i = i0 + j, [cx, cy] = CANDLES[i], on = 1 - seg(t, outAt(i), outAt(i) + 0.12);
      return <React.Fragment key={j}>
        {on > 0 ? <>
          <div style={{ position: 'absolute', left: cx - 95, top: cy - 110, width: 190, height: 190, borderRadius: '50%', opacity: 0.6 * on, mixBlendMode: 'screen', background: 'radial-gradient(closest-side, rgba(255,214,140,.9), rgba(255,170,80,0))' }} />
          <svg width={24} height={44} style={{ position: 'absolute', left: cx - 12, top: cy - 38, transformOrigin: '50% 100%', transform: `scale(${on}, ${on * (1 + 0.07 * Math.sin(t * 13 + i * 2))})` }}><path d="M12 0 C 20 16 23 26 19 35 C 16 42 8 42 5 35 C 1 26 4 16 12 0 Z" fill="#ffc766" /><path d="M12 14 C 16 24 16 34 12 38 C 8 34 8 24 12 14 Z" fill="#fff6dc" /></svg>
        </> : null}
        <Smoke x={cx} y={cy - 6} k={seg(t, outAt(i) + 0.05, outAt(i) + 1.0)} s={0.8} />
      </React.Fragment>; })}
  </>
);
const Stage: React.FC<{ t: number }> = ({ t }) => {
  const candles = CANDLES.reduce((s, _, i) => s + 1 - seg(t, outAt(i), outAt(i) + 0.12), 0) / 10;
  const lamps = [0, 1, 2, 3, 4].map((i) => A(t, T.ramp + Math.abs(i - 2) * 0.09, 0.28));
  const ramp = lamps.reduce((a, b) => a + b, 0) / 5;
  const o = smoother(seg(t, T.open0, T.open1));
  const w1 = A(t, T.title, 0.45), w2 = A(t, T.title + 0.32, 0.45);
  const half = 420, w = lerp(half, 118, o);
  const dark = (1 - candles) * (1 - ramp);
  return (
    <AbsoluteFill style={{ background: 'linear-gradient(180deg, #2c181b 0%, #38201f 45%, #1c1012 100%)', overflow: 'hidden' }}>
      <AbsoluteFill style={WIN_MASK}>
        {/* сцена за занавесом: задник, кулисы, доски */}
        <div style={{ position: 'absolute', left: 90, top: 380, width: 820, height: 590, overflow: 'hidden', background: 'radial-gradient(70% 80% at 50% 70%, #f7c877 0%, #c77c36 45%, #5b2a1c 100%)' }}>
          {[0, 1, 2].map((j) => <React.Fragment key={j}><div style={{ position: 'absolute', left: -30 + j * 34, top: 0, width: 96, height: 470, background: `linear-gradient(90deg, #4b1512, ${['#7b2419', '#99381f', '#b85228'][j]})`, zIndex: 3 - j, boxShadow: '10px 0 18px rgba(40,10,5,.45)' }} /><div style={{ position: 'absolute', right: -30 + j * 34, top: 0, width: 96, height: 470, background: `linear-gradient(270deg, #4b1512, ${['#7b2419', '#99381f', '#b85228'][j]})`, zIndex: 3 - j, boxShadow: '-10px 0 18px rgba(40,10,5,.45)' }} /></React.Fragment>)}
          <svg width={820} height={590} style={{ position: 'absolute', zIndex: 4 }}><path d="M0 468 L820 468 L820 590 L0 590 Z" fill="#8a5228" />{Array.from({ length: 15 }, (_, i) => <line key={i} x1={410 + (i - 7) * 52} y1={468} x2={410 + (i - 7) * 92} y2={590} stroke="#4e2811" strokeWidth={3} />)}<rect x={0} y={466} width={820} height={5} fill="#f6cf8c" opacity={0.7} /></svg>
          <div style={{ position: 'absolute', zIndex: 5, left: 0, right: 0, top: 96, textAlign: 'center', fontFamily: 'KArmBlack, KSerif', fontWeight: 900, lineHeight: 1.12, color: '#fff3d4', textShadow: '0 4px 0 #8a3a16, 0 10px 18px rgba(70,20,5,.6), 0 0 44px rgba(255,225,150,.75)' }}>
            <div style={{ fontSize: 118, opacity: clamp(w1 * 2), transform: `translateY(${(1 - w1) * 70}px)` }}>Խելքից</div>
            <div style={{ fontSize: 100, opacity: clamp(w2 * 2), transform: `translateY(${(1 - w2) * 70}px)` }}>պատուհաս</div>
          </div>
        </div>
        {/* занавес */}
        <Velvet style={{ left: 80, top: 370, width: w, height: 600, boxShadow: '18px 0 40px rgba(20,5,5,.55)' }} fold={84 * w / half + 6} light={Math.max(ramp, 0.25 * candles)} />
        <Velvet style={{ left: 920 - w, top: 370, width: w, height: 600, boxShadow: '-18px 0 40px rgba(20,5,5,.55)' }} fold={84 * w / half + 6} light={Math.max(ramp, 0.25 * candles)} />
        {/* золотой портал и ламбрекен */}
        <div style={{ position: 'absolute', left: 60, top: 566 - 200, width: 26, height: 620, background: 'linear-gradient(90deg, #7d5218, #f0cd80 45%, #8a5f22)' }} /><div style={{ position: 'absolute', left: 914, top: 366, width: 26, height: 620, background: 'linear-gradient(90deg, #7d5218, #f0cd80 45%, #8a5f22)' }} />
        <Velvet style={{ left: 60, top: 250, width: 880, height: 150, clipPath: 'polygon(0 0,100% 0,100% 74%,87.5% 100%,75% 74%,62.5% 100%,50% 74%,37.5% 100%,25% 74%,12.5% 100%,0 74%)' }} fold={62} light={0.5 * ramp} hem={false} />
        <div style={{ position: 'absolute', left: 40, top: 966, width: 920, height: 34, background: 'linear-gradient(180deg, #f0cd80, #8a5f22 60%, #4d3210)', boxShadow: '0 18px 30px rgba(0,0,0,.5)' }} />
      </AbsoluteFill>
      {/* темнота, пока свечи гаснут */}
      <AbsoluteFill style={{ background: 'rgba(10,5,9,1)', opacity: 0.84 * dark + 0.12 * (1 - candles) * (1 - o) }} />
      <div style={{ filter: `brightness(${0.35 + 0.65 * Math.max(candles, 0.35 * o)})`, opacity: 1 - 0.9 * seg(t, T.open0, T.open0 + 0.6) }}><Chandelier x={290} t={t} i0={0} /><Chandelier x={710} t={t} i0={5} /></div>
      {[0, 1, 2, 3, 4].map((i) => <div key={i} style={{ opacity: lerp(0.6, 1, lamps[i]) }}><Lamp x={176 + i * 162} y={1004} scale={0.2} flame={lamps[i]} t={t + i} dim={0.35} glow={0.75} /></div>)}
      {/* спинки первого ряда — мы сидим в зале */}
      <AbsoluteFill style={WIN_MASK}>{[0, 1, 2, 3, 4].map((i) => <Chair key={i} x={108 + i * 196} y={1352} s={0.66} draw={1} fill={1} lit={0} dim={lerp(1.28, 0.95, Math.max(ramp, 0.7 * candles))} />)}</AbsoluteFill>
      <Finish dark />
    </AbsoluteFill>
  );
};
const Seat: React.FC<{ t: number }> = ({ t }) => {
  const open = smoother(seg(t, T.cut - 0.05, T.cut + 0.9));
  const close = smoother(seg(t, T.last - 0.12, T.dark)); // занавес закрывается — полоса света сужается
  const L = open * (1 - close);
  const beam = lerp(0.12, 1, open) * lerp(1, 0.18, close);
  const f = A(t, T.first - 0.04, 0.4), fo = seg(t, T.firstOut - 0.1, T.firstOut + 0.2), l = A(t, T.last, 0.5), lo = seg(t, T.dark - 0.05, T.dark + 0.18);
  const word = (txt: string, k: number, out: number, col: React.CSSProperties) => k <= 0 || out >= 1 ? null : (
    <div style={{ position: 'absolute', left: CX, top: 330, transform: `translate(-50%, ${(1 - k) * 44}px)`, opacity: clamp(k * 2.4) * (1 - out), textAlign: 'center', whiteSpace: 'nowrap', lineHeight: 1, filter: 'drop-shadow(0 8px 14px rgba(0,0,0,.65))' }}>
      <div style={{ fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 150, ...col }}>{txt}</div><div style={{ fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 62, marginTop: 4, letterSpacing: '0.12em', color: C.cream }}>ԱՆԳԱՄ</div>
    </div>);
  return (
    <AbsoluteFill style={{ background: '#1c1012', overflow: 'hidden' }}>
      <HallRoom light={L} glints={(i, x) => { const on = T.cut + 0.35 + hash(i * 1.7) * 1.3; return smoother(seg(t, on, on + 0.3)) * (1 - close) * (0.35 + 0.65 * hash(i * 5.1)) * (hash(i * 2.3) > 0.35 ? 1 : 0); }} />
      <Rows t={t} dim={0.78} lit={L} />
      <Beam k={Math.max(L, 0.16 * (1 - lo))} w={beam} />
      <Props t={t} hat={1} ms={1} lit={L} />
      <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(12,6,9,.72) 14%, rgba(12,6,9,0) 34%)', opacity: Math.max(f * (1 - fo), l) }} />
      <AbsoluteFill style={{ background: '#0d070a', opacity: 0.25 * close + 0.75 * lo }} />
      {word('ԱՌԱՋԻՆ', f, fo, { background: GOLD, WebkitBackgroundClip: 'text', color: 'transparent' })}
      {word('ՎԵՐՋԻՆ', l, lo, { color: '#d9573f' })}
      <Finish dark />
    </AbsoluteFill>
  );
};
export const S5: React.FC<{ t: number }> = ({ t }) => (t < T.cut ? <Stage t={t} /> : <Seat t={t} />);
