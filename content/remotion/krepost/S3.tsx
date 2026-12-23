// Сцена 3 (фраза 6): настоящий снимок дворца (1882) → по одному прилетают зеркальные осколки и складываются в потолок → блик → осколки переворачиваются настоящей гравюрой зала.
import React, { useMemo } from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { A, C, CX, Finish, Frame, bump, clamp, hash, lerp, mirDefs, ptsOf, seg, shadowAt, smoother, starShards } from './parts';
// @ts-ignore
import { V } from './time.mjs';
export const PIC = { x: 130, y: 440, w: 740, h: 590 };
const T = { card: 15.95, sh0: V(18.84) - 0.32, sh1: V(19.74) - 0.24, glint: V(19.74) - 0.16, flip0: V(19.74) + 0.06, flip1: V(19.74) + 0.42 };
export const T3s = T;
export const DarkHall: React.FC = () => <AbsoluteFill style={{ background: 'radial-gradient(80% 50% at 46% 38%, #43282a 0%, #271619 55%, #150c10 100%)' }} />;
export const Hall: React.FC = () => <Img src={staticFile('hall.jpg')} style={{ position: 'absolute', left: 0, top: 0, width: PIC.w, height: PIC.h, objectFit: 'cover' }} />;

export const S3: React.FC<{ t: number }> = ({ t }) => {
  const sh = useMemo(() => starShards(PIC.w, PIC.h), []);
  const N = sh.length;
  const card = A(t, T.card - 0.1, 0.36);
  const fy = PIC.y, fh = PIC.h;
  const flipAt = (r: number) => T.flip0 + (r / 460) * (T.flip1 - T.flip0);
  const gx = lerp(-300, 1100, seg(t, T.glint, T.glint + 0.55));
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <DarkHall />
      {/* свет из рамы на стену */}
      <AbsoluteFill style={{ opacity: 0.5 * seg(t, T.sh0, T.flip1), background: 'radial-gradient(56% 34% at 46% 38%, rgba(255,214,150,.6), rgba(255,190,110,0))', mixBlendMode: 'screen' }} />
      <div style={{ position: 'absolute', inset: 0, transform: `translateY(${(1 - card) * -120}px) scale(${lerp(1.12, 1, card)})`, transformOrigin: '500px 740px', opacity: clamp(card * 2.5) }}>
        <Frame x={PIC.x} y={fy} w={PIC.w} h={fh} b={22}>
          <Img src={staticFile('palace-mat.jpg')} style={{ opacity: t > T.sh1 + 0.3 ? 0 : 1, position: 'absolute', left: 0, top: 0, width: PIC.w, height: PIC.h }} />
        </Frame>
      </div>
      {/* осколки и гравюра */}
      <svg width={PIC.w} height={PIC.h} viewBox={`0 0 ${PIC.w} ${PIC.h}`} style={{ position: 'absolute', left: PIC.x, top: PIC.y, overflow: 'visible' }}>
        {mirDefs}
        <defs><clipPath id="hallc">{sh.map((q) => { const f = seg(t, flipAt(q.r), flipAt(q.r) + 0.2); return f > 0.5 ? <polygon key={q.i} points={ptsOf(q.p)} transform={f < 1 ? `translate(${q.c[0]} ${q.c[1]}) scale(${(f - 0.5) * 2} 1) translate(${-q.c[0]} ${-q.c[1]})` : undefined} /> : null; })}</clipPath></defs>
        {sh.map((q) => {
          const at = T.sh0 + (q.i / N) * (T.sh1 - T.sh0), k = A(t, at, 0.34);
          if (k <= 0) return null;
          const f = seg(t, flipAt(q.r), flipAt(q.r) + 0.2); if (f >= 0.5) return null;
          const a = q.a + (hash(q.i) - 0.5) * 1.2, D = 430 * (1 - k);
          const land = seg(t, at + 0.2, at + 0.42), fx = 1 - f * 2;
          return <g key={q.i} transform={`translate(${q.c[0] + Math.cos(a) * D} ${q.c[1] + Math.sin(a) * D}) rotate(${(1 - k) * (hash(q.i * 3) - 0.5) * 260}) scale(${(1 + (1 - k) * 0.9) * fx} ${1 + (1 - k) * 0.9}) translate(${-q.c[0]} ${-q.c[1]})`} opacity={clamp(k * 4)}>
            <polygon points={ptsOf(q.p)} fill={`url(#mir${(q.i * 5) % 6})`} stroke="#c9a25a" strokeWidth={2.4} strokeLinejoin="round" />
            {land > 0 && land < 1 ? <polygon points={ptsOf(q.p)} fill="#fff" opacity={0.75 * bump(land)} /> : null}
          </g>;
        })}
        <image href={staticFile('hall.jpg')} width={PIC.w} height={PIC.h} preserveAspectRatio="xMidYMid slice" clipPath={t > T.flip1 + 0.42 ? undefined : 'url(#hallc)'} />
        {/* блик бежит по зеркалам: загораются те осколки, над которыми он проходит */}
        {t > T.glint && t < T.flip1 + 0.25 ? sh.map((q) => { const d = Math.abs(q.c[0] + (q.c[1] - 250) * 0.5 - gx); const o = clamp(1 - d / 130); return o > 0 ? <polygon key={'g' + q.i} points={ptsOf(q.p)} fill="#fffdf2" opacity={0.8 * o * o} /> : null; }) : null}
      </svg>
      <Finish dark />
    </AbsoluteFill>
  );
};
