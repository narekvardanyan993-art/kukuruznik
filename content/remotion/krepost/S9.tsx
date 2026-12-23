// Сцена 9 (фраза 16): лампа гаснет — «Չկա,», загорается снова — «բայց կա». Адрес сайта.
import React from 'react';
import { AbsoluteFill } from 'remotion';
import { A, C, CX, Finish, GOLD, Lamp, Smoke, clamp, lerp, seg } from './parts';
// @ts-ignore
import { V } from './time.mjs';
export const T9 = { off: 55.14, no: V(56.47), on: V(57.23) - 0.04, url: V(57.23) + 0.62 };
const T = T9;
export const S9: React.FC<{ t: number }> = ({ t }) => {
  const off = seg(t, T.off, T.off + 0.18), on = A(t, T.on, 0.35);
  const fl = t < T.on ? 1 - off : on;
  const a = A(t, T.no, 0.3), b = A(t, T.on + 0.04, 0.4), u = A(t, T.url, 0.4);
  return (
    <AbsoluteFill style={{ background: 'radial-gradient(80% 55% at 46% 38%, #2f2129 0%, #1a1218 58%, #0f0a0e 100%)', overflow: 'hidden' }}>
      <AbsoluteFill style={{ opacity: 0.8 * fl, mixBlendMode: 'screen', background: 'radial-gradient(52% 34% at 46% 36%, rgba(255,190,105,.5), rgba(255,150,70,.14) 60%, rgba(255,150,70,0))' }} />
      <Lamp x={CX} y={948} scale={0.86} flame={fl} t={t} dim={0.42} />
      <Smoke x={CX} y={722} k={seg(t, T.off + 0.12, T.off + 1.25)} s={1.7} />
      <div style={{ position: 'absolute', left: CX, top: 972, transform: 'translateX(-50%)', whiteSpace: 'nowrap', fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 98, lineHeight: 1.1 }}>
        <span style={{ display: 'inline-block', color: '#cfc3b2', opacity: clamp(a * 2), transform: `translateY(${(1 - a) * 26}px)` }}>Չկա,</span>{' '}
        <span style={{ display: 'inline-block', paddingBottom: 22, background: GOLD, WebkitBackgroundClip: 'text', color: 'transparent', opacity: clamp(b * 2), transform: `translateY(${(1 - b) * 26}px)`, filter: `drop-shadow(0 0 ${22 * b}px rgba(255,180,90,.55))` }}>բայց կա</span>
      </div>
      <div style={{ position: 'absolute', left: CX, top: 1122, transform: `translate(-50%, ${(1 - u) * 20}px)`, opacity: clamp(u * 2), fontFamily: 'KSerif', fontWeight: 700, fontSize: 68, lineHeight: 1, color: C.cream, letterSpacing: '0.03em' }}>chka.am</div>
      <Finish dark />
    </AbsoluteFill>
  );
};
