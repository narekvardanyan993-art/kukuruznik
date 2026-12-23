// Сцена 6 (фраза 12): ночная карта, огонёк рампы уходит из Еревана вниз по линии — в Тегеране гаснет.
import React from 'react';
import { AbsoluteFill } from 'remotion';
import { A, C, Finish, Smoke, clamp, lerp, seg, smoother, Pt } from './parts';
// @ts-ignore
import { V } from './time.mjs';
export const T6 = { go: 37.2, arr: V(40.52) + 0.1, out: V(40.52) + 0.38, plate: V(40.52) - 0.02 };
const T = T6;
const O = { lat: 40.1762, lon: 44.4995 };
const km = (lat: number, lon: number): Pt => [(lon - O.lon) * 111.32 * Math.cos((lat * Math.PI) / 180), -(lat - O.lat) * 110.57];
const TEH = km(35.69, 51.39), S = 0.80, Y0: Pt = [262, 520];
const P = (q: Pt): Pt => [Y0[0] + q[0] * S, Y0[1] + q[1] * S];
let GRID = '';
for (let la = 25; la <= 50; la += 2.5) for (let lo = 30; lo < 65; lo += 1) { const a = P(km(la, lo)), b = P(km(la, lo + 1)); GRID += `M${a[0]} ${a[1]}L${b[0]} ${b[1]}`; }
for (let lo = 30; lo <= 65; lo += 2.5) for (let la = 25; la < 50; la += 1) { const a = P(km(la, lo)), b = P(km(la + 1, lo)); GRID += `M${a[0]} ${a[1]}L${b[0]} ${b[1]}`; }
export const S6: React.FC<{ t: number; region: any }> = ({ t, region }) => {
  const land = React.useMemo(() => region.land.filter((r: Pt[]) => r.some((q) => Math.abs(q[0]) < 3000 && Math.abs(q[1]) < 3000)).map((r: Pt[]) => 'M' + r.map((q) => { const p = P(q); return p[0].toFixed(1) + ' ' + p[1].toFixed(1); }).join('L') + 'Z').join(''), [region]);
  const a = P([0, 0]), b = P(TEH), c: Pt = [a[0] + 120, b[1] - 60]; // мягкая дуга вниз
  const k = smoother(seg(t, T.go - 0.25, T.arr));
  const q = (u: number): Pt => [(1 - u) ** 2 * a[0] + 2 * u * (1 - u) * c[0] + u * u * b[0], (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * c[1] + u * u * b[1]];
  const h = q(k), out = smoother(seg(t, T.out, T.out + 0.4)), dim = out;
  const pts = Array.from({ length: 61 }, (_, i) => q((i / 60) * k));
  const path = 'M' + pts.map((p) => p.map((v) => v.toFixed(1)).join(' ')).join('L');
  const lab = (txt: string, x: number, y: number, kk: number, col = C.cream) => <div style={{ position: 'absolute', left: x, top: y, transform: `translate(-50%, ${(1 - kk) * 18}px)`, opacity: clamp(kk * 2), padding: '11px 28px 17px', borderRadius: 14, background: 'rgba(12,8,12,.9)', border: '2px solid rgba(255,213,138,.4)', color: col, fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 58, lineHeight: 1, whiteSpace: 'nowrap' }}>{txt}</div>;
  return (
    <AbsoluteFill style={{ background: '#141c26', overflow: 'hidden' }}>
      <svg width={1080} height={1920} style={{ position: 'absolute' }}>
        <defs>
          <radialGradient id="ng" gradientUnits="userSpaceOnUse" cx={h[0]} cy={h[1]} r={470}><stop offset="0" stopColor="#ffca7a" stopOpacity={0.55 * (1 - out)} /><stop offset=".4" stopColor="#d98a45" stopOpacity={0.24 * (1 - out)} /><stop offset="1" stopColor="#d98a45" stopOpacity="0" /></radialGradient>
        </defs>
        <path d={land} fill="none" stroke="#24384a" strokeWidth={40} strokeLinejoin="round" />
        <path d={land} fill="none" stroke="#2f4a5e" strokeWidth={16} strokeLinejoin="round" />
        <path d={land} fill="#3b2d33" fillRule="evenodd" stroke="#8a7468" strokeWidth={3} strokeLinejoin="round" />
        <path d={GRID} fill="none" stroke="#c9a27a" strokeOpacity={0.17} strokeWidth={2} strokeDasharray="3 9" />
        <rect width={1080} height={1920} fill="url(#ng)" />
        <path d={path} fill="none" stroke="rgba(0,0,0,.5)" strokeWidth={15} strokeLinecap="round" transform="translate(4 9)" />
        <path d={path} fill="none" stroke={C.accent} strokeWidth={11} strokeLinecap="round" />
        <path d={path} fill="none" stroke={C.cream} strokeWidth={3} strokeDasharray="13 15" strokeLinecap="round" opacity={0.8} />
        <circle cx={a[0]} cy={a[1]} r={15} fill={C.accent} stroke={C.cream} strokeWidth={5} />
        {k > 0.93 ? <circle cx={b[0]} cy={b[1]} r={15 * seg(k, 0.93, 1)} fill="#1a1116" stroke={C.cream} strokeWidth={5} /> : null}
      </svg>
      {/* огонёк: ядро и ореол */}
      <div style={{ position: 'absolute', left: h[0] - 150, top: h[1] - 150, width: 300, height: 300, borderRadius: '50%', opacity: 1 - out, mixBlendMode: 'screen', background: 'radial-gradient(closest-side, #fff6dc 0%, #ffd58a 12%, rgba(255,170,80,.5) 34%, rgba(255,150,60,0) 100%)' }} />
      {out < 1 ? <svg width={60} height={96} viewBox="0 0 24 44" style={{ position: 'absolute', left: h[0] - 30, top: h[1] - 76, transformOrigin: '50% 86%', transform: `scale(${1 - out}, ${(1 - out) * (1 + 0.08 * Math.sin(t * 17))})` }}><path d="M12 0 C 20 16 23 26 19 35 C 16 42 8 42 5 35 C 1 26 4 16 12 0 Z" fill="#ffb84d" /><path d="M12 14 C 16 24 16 34 12 38 C 8 34 8 24 12 14 Z" fill="#fff6dc" /></svg> : null}
      <AbsoluteFill style={{ background: '#0b070a', opacity: 0.62 * dim }} />
      <Smoke x={b[0]} y={b[1] - 20} k={seg(t, T.out + 0.1, T.out + 1.3)} s={1.6} />
      <div style={{ opacity: 1 - 0.5 * dim }}>{lab('Երևան', a[0] + 10, a[1] - 116, A(t, T.go - 0.3, 0.3))}</div>
      {lab('Թեհրան', b[0] - 44, b[1] + 40, A(t, T.plate, 0.35), '#ffd58a')}
      <Finish dark />
    </AbsoluteFill>
  );
};
