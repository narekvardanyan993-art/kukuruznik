// Сцена 7 (фраза 13): снимок дворца осыпается → за ним зал: осколки падают → за ним крепость: стены уходят в линию плана, линия стирается.
import React, { useMemo } from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { Finish, Fort, hash, lerp, mirDefs, ptsOf, seg, smoother, starShards } from './parts';
import { PIC } from './S3';
// @ts-ignore
import { V } from './time.mjs';
export const T7 = { pal0: 40.42, pal1: V(43.45), hall0: V(43.62), hall1: V(44.35), sink0: V(44.80), sink1: V(45.65), er0: V(45.45), er1: V(46.35) };
const T = T7;
const PH = PIC;
const COLS = 10, ROWS = 10;
export const S7: React.FC<{ t: number }> = ({ t }) => {
  const sh = useMemo(() => starShards(PIC.w, PIC.h), []);
  const tw = PH.w / COLS, th = PH.h / ROWS;
  // плитки снимка: сначала откалываются редкие (с кадра 0), на «պալատը» — лавина сверху вниз
  const tileAt = (i: number, j: number) => { const h = hash(i * 7.7 + j * 13.3); const slow = h > 0.88; return slow ? T.pal0 + (h - 0.88) * 7 : lerp(V(42.55), T.pal1 - 0.25, 0.6 * (j / ROWS) + 0.4 * h); };
  const fall = (at: number, seed: number) => { const u = Math.max(0, t - at); return { x: (hash(seed) - 0.5) * 260 * u, y: 1500 * u * u + 40 * u, r: (hash(seed * 3) - 0.5) * 420 * u, o: 1 - seg(u, 0.32, 0.62), u }; };
  const frameFall = fall(T.hall1 - 0.1, 3.1);
  const rise = (u: number) => 1 - smoother(seg(t, T.sink0 + u * 0.35, T.sink0 + u * 0.35 + 0.5));
  const attached = sh.map((q) => T.hall0 + 0.08 + hash(q.i * 1.9) * (T.hall1 - T.hall0 - 0.15));
  const erase = seg(t, T.er0, T.er1);
  return (
    <AbsoluteFill style={{ background: 'radial-gradient(90% 60% at 46% 42%, #f3ead7 0%, #e9dcc0 70%, #dccaa6 100%)', overflow: 'hidden' }}>
      <Fort tilt={lerp(47, 12, smoother(seg(t, T.sink0 + 0.25, T.er0 + 0.35)))} line={1} erase={erase} rise={rise} houses={1 - smoother(seg(t, T.sink0, T.sink0 + 0.5))} planK={1 - 0.75 * smoother(seg(t, T.er0 + 0.2, T.er1))} />
      <AbsoluteFill style={{ background: 'rgba(60,38,20,.34)', opacity: 1 - seg(t, T.hall1 - 0.2, T.hall1 + 0.2) }} />
      {/* зал */}
      {t < T.hall1 + 0.95 ? <>
        <div style={{ position: 'absolute', inset: 0, transform: `translateY(${3200 * frameFall.u ** 2}px) rotate(${-frameFall.r * 0.12}deg)` }}>
          {/* пустая рама: четыре планки, сквозь неё видна крепость */}
          {[[PIC.x - 22, PIC.y - 22, PIC.w + 44, 22], [PIC.x - 22, PIC.y + PIC.h, PIC.w + 44, 22], [PIC.x - 22, PIC.y, 22, PIC.h], [PIC.x + PIC.w, PIC.y, 22, PIC.h]].map(([x, y, w, h], i) => <div key={i} style={{ position: 'absolute', left: x, top: y, width: w, height: h, background: i < 2 ? 'linear-gradient(90deg, #f6d98f, #a8742c 28%, #e8bd66 50%, #7d5218 74%, #f0cd80)' : 'linear-gradient(180deg, #f6d98f, #a8742c 40%, #f0cd80)', boxShadow: '0 16px 26px rgba(30,14,5,.4)' }} />)}
        </div>
        <svg width={PIC.w} height={PIC.h} style={{ position: 'absolute', left: PIC.x, top: PIC.y, overflow: 'visible' }}>
          {mirDefs}
          <defs><clipPath id="hall7">{sh.map((q, n) => t < attached[n] ? <polygon key={n} points={ptsOf(q.p)} /> : null)}</clipPath></defs>
          <image href={staticFile('hall.jpg')} width={PIC.w} height={PIC.h} preserveAspectRatio="xMidYMid slice" clipPath={t < T.hall0 + 0.08 ? undefined : 'url(#hall7)'} />
          {sh.map((q, n) => { const f = fall(attached[n], q.i + 40); if (t < attached[n] || f.o <= 0) return null; return <polygon key={n} points={ptsOf(q.p)} fill={`url(#mir${(q.i * 5) % 6})`} stroke="#c9a25a" strokeWidth={2} opacity={f.o} transform={`translate(${q.c[0] + f.x} ${q.c[1] + f.y}) rotate(${f.r}) scale(${Math.cos(f.u * 9) * 0.9 + 0.1} 1) translate(${-q.c[0]} ${-q.c[1]})`} />; })}
        </svg>
      </> : null}
      {/* снимок дворца */}
      {t < T.pal1 + 0.7 ? <>
        {Array.from({ length: COLS * ROWS }, (_, n) => { const i = n % COLS, j = Math.floor(n / COLS), at = tileAt(i, j), f = fall(at, n + 9); if (f.o <= 0) return null;
          return <div key={n} style={{ position: 'absolute', left: PH.x + i * tw, top: PH.y + j * th, width: tw + (f.u > 0 ? 0 : 0.6), height: th + (f.u > 0 ? 0 : 0.6), overflow: 'hidden', opacity: f.o, zIndex: f.u > 0 ? 2 : 1, transform: f.u > 0 ? `translate(${f.x}px, ${f.y}px) rotate(${f.r}deg)` : undefined, boxShadow: f.u > 0 ? '0 8px 14px rgba(30,14,5,.4)' : undefined }}>
            <Img src={staticFile('palace-mat.jpg')} style={{ position: 'absolute', left: -i * tw, top: -j * th, width: PH.w, height: PH.h, maxWidth: 'none' }} /></div>; })}
      </> : null}
      <Finish />
    </AbsoluteFill>
  );
};
