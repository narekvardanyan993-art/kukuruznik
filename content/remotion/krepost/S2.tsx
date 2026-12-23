// Сцена 2 (фразы 4–5): по старому плану пером обводится крепость → стены поднимаются макетом → сабля в ножны → из дворца поднимаются две театральные маски.
import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { A, C, CX, Finish, Fort, GOLD, bump, clamp, hash, lerp, projAt, seg, shadowAt, smoother } from './parts';
// @ts-ignore
import { V } from './time.mjs';

const T = { line0: 7.40, line1: 9.15, tilt0: 8.75, tilt1: 10.1, rise0: 9.0, rise1: 10.55, d1: V(8.46), d8: V(9.84), d27: V(10.22), dec: V(11.55), smoke0: 10.35, over: V(13.55), sab: V(12.83) - 0.12, click: V(13.75), sabOut: V(14.60) - 0.05, glow: V(14.62), mask: V(15.22), mask2: V(16.0) - 0.05 };
export const T2 = T;

export const Mask: React.FC<{ x: number; y: number; s: number; rot: number; sad?: boolean }> = ({ x, y, s, rot, sad }) => (
  <svg width={300} height={360} viewBox="0 0 300 360" style={{ position: 'absolute', left: x, top: y, overflow: 'visible', transform: `translate(-50%, -50%) rotate(${rot}deg) scale(${s})`, filter: 'drop-shadow(0 6px 5px rgba(40,20,8,.4)) drop-shadow(0 26px 26px rgba(40,20,8,.42))' }}>
    <defs>
      <radialGradient id={sad ? 'mk2' : 'mk1'} cx=".36" cy=".26" r=".95"><stop offset="0" stopColor={sad ? '#e9eef0' : '#fffaf0'} /><stop offset=".55" stopColor={sad ? '#b9c6cc' : '#f2dcb0'} /><stop offset="1" stopColor={sad ? '#64757f' : '#b98a4a'} /></radialGradient>
    </defs>
    {/* ленты */}
    <path d={sad ? 'M272 120 C 330 150 300 210 346 250 C 338 268 330 270 322 262 C 296 214 300 176 262 150 Z' : 'M28 120 C -30 150 0 210 -46 250 C -38 268 -30 270 -22 262 C 4 214 0 176 38 150 Z'} fill={C.accentD} />
    <path d="M150 14 C 236 10 286 48 284 132 C 282 226 228 344 150 346 C 72 344 18 226 16 132 C 14 48 64 10 150 14 Z" fill={`url(#${sad ? 'mk2' : 'mk1'})`} stroke="rgba(80,50,20,.5)" strokeWidth={2} />
    {/* брови, глаза, нос, рот — прорези с внутренней тенью */}
    <path d={sad ? 'M52 128 C 74 96 104 92 128 78 M248 128 C 226 96 196 92 172 78' : 'M50 104 C 70 74 106 72 126 94 M250 104 C 230 74 194 72 174 94'} fill="none" stroke="rgba(90,55,25,.65)" strokeWidth={9} strokeLinecap="round" />
    <path d={sad ? 'M58 158 C 76 138 108 136 126 152 C 110 172 76 176 58 158 Z M242 158 C 224 138 192 136 174 152 C 190 172 224 176 242 158 Z' : 'M56 152 C 72 118 110 118 126 152 C 108 140 74 140 56 152 Z M244 152 C 228 118 190 118 174 152 C 192 140 226 140 244 152 Z'} fill="#1b1210" stroke="rgba(255,255,255,.35)" strokeWidth={2} />
    <path d="M150 128 C 146 168 134 196 130 208 C 142 220 158 220 170 208 C 166 196 154 168 150 128 Z" fill="rgba(120,80,35,.22)" /><path d="M150 126 L 143 200" stroke="rgba(255,255,255,.6)" strokeWidth={5} strokeLinecap="round" />
    <path d={sad ? 'M90 288 C 104 232 196 232 210 288 C 190 262 110 262 90 288 Z' : 'M78 226 C 100 250 200 250 222 226 C 220 300 176 320 150 320 C 124 320 80 300 78 226 Z'} fill="#1b1210" stroke="rgba(255,255,255,.35)" strokeWidth={2} />
    {sad ? <path d="M84 180 C 74 200 74 212 84 216 C 94 212 94 200 84 180 Z" fill="#f7fbff" opacity={0.9} /> : <><circle cx={66} cy={206} r={20} fill="rgba(200,65,43,.22)" /><circle cx={234} cy={206} r={20} fill="rgba(200,65,43,.22)" /></>}
  </svg>
);

// сабля: клинок приходит справа, ножны ждут слева; щёлк — лежат вместе
const Sabre: React.FC<{ t: number }> = ({ t }) => {
  const inn = A(t, T.sab, 0.42), sheath = smoother(seg(t, T.sab + 0.4, T.click)), out = seg(t, T.sabOut, T.sabOut + 0.42);
  if (t < T.sab || out >= 1) return null;
  const bx = lerp(lerp(560, 330, inn), 0, sheath);
  const jolt = t > T.click ? Math.exp(-(t - T.click) * 20) * Math.sin((t - T.click) * 80) * 5 : 0;
  return (
    <div style={{ position: 'absolute', inset: 0, opacity: clamp(inn * 3), transform: `translate(${out * out * -1000 + jolt}px, ${out * out * 160}px)` }}>
      <svg width={1080} height={1920} style={{ position: 'absolute', filter: 'drop-shadow(0 5px 4px rgba(30,15,5,.4)) drop-shadow(0 24px 20px rgba(30,15,5,.38))' }}>
        <defs>
          <linearGradient id="bl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8d9aa0" /><stop offset=".35" stopColor="#f7fbfc" /><stop offset=".55" stopColor="#c2ccd0" /><stop offset="1" stopColor="#5e6a70" /></linearGradient>
          <linearGradient id="sc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3a2620" /><stop offset=".4" stopColor="#80584a" /><stop offset="1" stopColor="#1f1310" /></linearGradient>
          <linearGradient id="br2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8a5f22" /><stop offset=".4" stopColor="#f6d98f" /><stop offset="1" stopColor="#6b4614" /></linearGradient>
          <clipPath id="shc"><path d={`M${640} 700 L2000 700 L2000 1300 L640 1300 Z`} /></clipPath>
        </defs>
        <g transform="translate(0 -10) rotate(-7 500 960)">
          <g clipPath="url(#shc)"><g transform={`translate(${bx} ${bx * 0.1})`}>
            <path d="M646 934 C 500 930 320 958 160 1016 C 310 984 500 966 646 968 Z" fill="url(#bl)" />
          </g></g>
          <g transform={`translate(${bx} ${bx * 0.1})`}>
            <path d="M652 902 C 664 930 664 972 650 1002 L 668 1006 C 684 972 684 930 670 898 Z" fill="url(#br2)" />
            <path d="M668 932 C 730 926 790 934 846 962 C 862 972 860 996 842 998 C 790 984 730 972 668 974 Z" fill="url(#sc)" stroke="#6b4614" strokeWidth={2} />
            {[0, 1, 2, 3, 4, 5].map((i) => <path key={i} d={`M${692 + i * 24} ${930 + i * 3} l -7 44`} stroke="#d9b068" strokeWidth={2.5} />)}
            <path d="M664 1000 C 730 1044 820 1040 856 990" fill="none" stroke="url(#br2)" strokeWidth={11} strokeLinecap="round" />
          </g>
          <g opacity={inn}>
            <path d="M648 922 C 500 918 310 948 138 1010 C 128 1022 134 1034 148 1032 C 310 992 500 976 648 980 Z" fill="url(#sc)" />
            <path d="M648 922 C 630 921 616 921 600 922 L 600 979 C 616 978 630 979 648 980 Z" fill="url(#br2)" />
            <path d="M420 939 L 452 934 L 454 988 L 424 994 Z M138 1010 L 190 990 L 196 1020 L 148 1032 Z" fill="url(#br2)" />
            <path d="M640 930 C 500 926 330 952 160 1010" fill="none" stroke="rgba(255,230,210,.35)" strokeWidth={4} />
          </g>
        </g>
      </svg>
    </div>
  );
};

export const S2: React.FC<{ t: number }> = ({ t }) => {
  const tiltK = smoother(seg(t, T.tilt0, T.tilt1));
  const tilt = lerp(8, 47, tiltK);
  const rise = (u: number) => A(t, T.rise0 + u * (T.rise1 - T.rise0 - 0.45), 0.55);
  const pr = projAt(tilt);
  const num = A(t, T.d1 - 0.05, 0.22), numOut = seg(t, T.sabOut - 0.1, T.sabOut + 0.25);
  const digits: [string, number][] = [['1', T.d1], ['8', T.d8], ['2', T.d27], ['7', T.d27 + 0.12]];
  const glow = A(t, T.glow, 0.5);
  const m1 = A(t, T.mask, 0.5), m2 = A(t, T.mask2, 0.5);
  const from = pr(-180, -150, 46);
  // дым у стен: стоит, пока шли бои; на «ավարտվել» тает
  const puffs = [[-250, -290], [60, -400], [330, -150], [345, 120], [40, 400], [-200, 330]];
  return (
    <AbsoluteFill style={{ background: 'radial-gradient(90% 60% at 46% 42%, #f3ead7 0%, #e9dcc0 70%, #dccaa6 100%)', overflow: 'hidden' }}>
      <Fort tilt={tilt} line={clamp(seg(t, T.line0 - 0.12, T.line1))} rise={rise} houses={A(t, T.rise1 - 0.35, 0.6)} palace={glow * (0.85 + 0.15 * Math.sin(t * 9) * 0.3)} />
      {puffs.map(([x, y], i) => {
        const at = T.smoke0 + i * 0.11, k = A(t, at, 0.35), gone = smoother(seg(t, T.over + i * 0.07, T.over + 0.75 + i * 0.07));
        if (k <= 0 || gone >= 1) return null;
        const p = pr(x, y, 20), fl = t - at < 0.12 ? 1 - (t - at) / 0.12 : 0;
        return <React.Fragment key={i}>
          {[0, 1, 2].map((j) => { const w = (190 + 60 * hash(i * 9 + j)) * (0.45 + 0.55 * k) * (1 + gone * 0.55); return <Img key={j} src={staticFile('smoke.png')} style={{ position: 'absolute', left: p[0] - w / 2 + (hash(i + j * 3.3) - 0.5) * 90 * k, top: p[1] - w * 0.6 - j * 34 * k - gone * 80, width: w, height: w, opacity: clamp(k * 1.6) * (1 - gone) * 0.95, transform: `rotate(${(hash(i * 4 + j) - 0.5) * 80}deg) scaleX(${j % 2 ? -1 : 1})` }} />; })}
          {fl > 0 ? <div style={{ position: 'absolute', left: p[0] - 70, top: p[1] - 80, width: 140, height: 140, borderRadius: '50%', opacity: fl, background: 'radial-gradient(closest-side, #fff4cf, #ff9a3d 45%, rgba(255,120,30,0))' }} /> : null}
        </React.Fragment>;
      })}
      {/* год печатается вместе с голосом */}
      <div style={{ position: 'absolute', left: CX, top: 306 - numOut * 60, transform: 'translateX(-50%)', opacity: 1 - numOut, textAlign: 'center', whiteSpace: 'nowrap' }}>
        <div style={{ fontFamily: 'KSerif', fontWeight: 800, fontSize: 184, lineHeight: 1, color: C.ink, letterSpacing: '0.02em', opacity: num, textShadow: '0 2px 0 rgba(255,250,238,.7), 0 12px 22px rgba(60,35,12,.25)' }}>
          {digits.map(([d, at], i) => { const k = A(t, at - 0.04, 0.24); return <span key={i} style={{ display: 'inline-block', opacity: clamp(k * 3), transform: `translateY(${(1 - k) * -46}px)`, color: t < at - 0.04 ? 'transparent' : undefined }}>{d}</span>; })}
        </div>
        {(() => { const k = A(t, T.dec, 0.3); return <div style={{ display: 'inline-block', marginTop: 4, padding: '8px 26px 13px', borderRadius: 14, background: C.accent, color: C.cream, fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 50, lineHeight: 1, boxShadow: shadowAt(0.1), clipPath: `inset(-40px ${100 - 104 * k}% -60px 0)` }}>դեկտեմբեր</div>; })()}
      </div>
      <Sabre t={t} />
      {/* дворец засветился → из него поднимаются маски: здесь будут играть */}
      {glow > 0 ? <div style={{ position: 'absolute', left: from[0] - 380, top: from[1] - 420, width: 760, height: 760, borderRadius: '50%', opacity: glow, mixBlendMode: 'multiply', background: 'radial-gradient(closest-side, rgba(255,190,90,.95), rgba(255,205,130,.55) 40%, rgba(255,220,160,0))' }} /> : null}
      {m2 > 0 ? <div style={{ opacity: clamp(m2 * 4) }}><Mask sad x={lerp(from[0], 660, m2)} y={lerp(from[1], 560, m2)} s={lerp(0.12, 0.98, m2)} rot={lerp(-30, 13, m2)} /></div> : null}
      {m1 > 0 ? <div style={{ opacity: clamp(m1 * 4) }}><Mask x={lerp(from[0], 372, m1)} y={lerp(from[1], 610, m1)} s={lerp(0.12, 1.12, m1)} rot={lerp(30, -9, m1)} /></div> : null}
      <Finish />
    </AbsoluteFill>
  );
};
