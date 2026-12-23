// Общие детали ролика «Крепость»: свет, бумага, субтитр, штамп, лампа, занавес, стул, осколки, крепость-макет.
// Штамп, лампа, занавес — из ../obrazec (там не экспортируются, поэтому копия). Настоящие здания показывают только снимок 1882 г., гравюра зала и старые планы.
import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { C, clamp, lerp, seg, crit, smoother, shadowAt, SHADOW_STACK, Pt } from '../karta/hook/common';
export { C, clamp, lerp, seg, crit, smoother, shadowAt, SHADOW_STACK };
export type { Pt };
// @ts-ignore
import { SUBS } from './time.mjs';

export const A = (t: number, at: number, d: number) => crit(t - at, d);
export const bump = (x: number) => Math.sin(Math.PI * clamp(x));
export const hash = (n: number) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
export const CX = 500;
export const GOLD = 'linear-gradient(180deg, #fff1cf 0%, #ffd58a 45%, #e3a24a 100%)';
export const WIN_MASK: React.CSSProperties = {
  WebkitMaskImage: 'linear-gradient(90deg, transparent 40px, #000 150px, #000 850px, transparent 1000px), linear-gradient(180deg, transparent 200px, #000 330px, #000 1220px, transparent 1420px)',
  WebkitMaskComposite: 'source-in', maskComposite: 'intersect',
} as React.CSSProperties;

export const Finish: React.FC<{ dark?: boolean }> = ({ dark }) => (
  <>
    <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: dark ? 'screen' : 'multiply', opacity: dark ? 0.05 : 0.11 }} />
    <AbsoluteFill style={{ background: dark ? 'radial-gradient(130% 95% at 46% 42%, rgba(0,0,0,0) 45%, rgba(0,0,0,.5) 100%)' : 'radial-gradient(120% 80% at 30% 20%, rgba(255,250,235,0.20) 0%, rgba(255,250,235,0) 55%), radial-gradient(140% 100% at 50% 50%, rgba(0,0,0,0) 55%, rgba(60,40,20,0.24) 100%)' }} />
  </>
);

// ---------- субтитр: тёмная плашка внизу окна, ключевое слово на красном ----------
export const Subs: React.FC<{ t: number; y?: number }> = ({ t, y = 1186 }) => {
  const s = SUBS.find((q: any) => t >= q.from && t < q.to);
  if (!s) return null;
  const k = crit(t - s.from, 0.16), o = 1 - seg(t, s.to - 0.07, s.to);
  const size = Math.min(58, 640 / (s.text.length * 0.6));
  const i = s.key ? s.text.indexOf(s.key) : -1;
  const box = (txt: string, red: boolean) => <span style={red ? { background: C.accent, borderRadius: 12, padding: '4px 13px 9px', margin: '0 -4px' } : undefined}>{txt}</span>;
  return (
    <div style={{ position: 'absolute', left: CX, top: y, transform: `translate(-50%, -50%) translateY(${(1 - k) * 14}px)`, opacity: clamp(k * 2) * o, background: C.ink, color: C.cream, borderRadius: 18,
      padding: '15px 26px 21px', fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: size, lineHeight: 1.12, whiteSpace: 'pre', boxShadow: '0 10px 26px rgba(15,8,4,.38)' }}>
      {i < 0 ? s.text : <>{s.text.slice(0, i)}{box(s.key, true)}{s.text.slice(i + s.key.length)}</>}
    </div>
  );
};

// ---------- бархат ----------
export const Velvet: React.FC<{ style: React.CSSProperties; fold?: number; light?: number; hem?: boolean }> = ({ style, fold = 86, light = 0, hem = true }) => (
  <div style={{ position: 'absolute', overflow: 'hidden', ...style }}>
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `repeating-linear-gradient(90deg, #4a0a0e 0px, #7d1418 ${fold * 0.22}px, #b52a24 ${fold * 0.45}px, #d44a36 ${fold * 0.52}px, #9a1c1d ${fold * 0.7}px, #4a0a0e ${fold}px)` }} />
    <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(180deg, rgba(20,5,5,.55) 0%, rgba(20,5,5,0) 28%, rgba(20,5,5,0) 70%, rgba(20,5,5,.35) 100%)' }} />
    <div style={{ position: 'absolute', inset: 0, background: `radial-gradient(90% 60% at 50% 96%, rgba(255,200,120,${0.6 * light}), rgba(255,200,120,0) 75%)`, mixBlendMode: 'screen' }} />
    {hem ? <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 34, backgroundImage: 'repeating-linear-gradient(90deg, #f4c66a 0 5px, #a8732a 5px 9px)', boxShadow: '0 -6px 12px rgba(0,0,0,.35)' }} /> : null}
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '400px 711px', mixBlendMode: 'overlay', opacity: 0.35 }} />
  </div>
);

// ---------- масляная лампа рампы: опора — середина основания ----------
export const Lamp: React.FC<{ x: number; y: number; scale: number; flame: number; dim?: number; t?: number; glow?: number }> = ({ x, y, scale, flame, dim = 0.5, t = 0, glow = 1 }) => {
  const fl = clamp(flame);
  const flick = 1 + (0.035 * Math.sin(t * 9.1 + x) + 0.025 * Math.sin(t * 15.7 + x * 2)) * fl; // живой огонь: дрожит только пламя
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: 380, height: 780, transformOrigin: '50% 100%', transform: `translate(-50%, -100%) scale(${scale})` }}>
      <div style={{ position: 'absolute', left: 190 - 420, top: 470 - 420, width: 840, height: 840, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(255,214,140,.75), rgba(255,180,90,.28) 40%, rgba(255,170,90,0) 100%)', opacity: fl * glow * (0.95 + 0.6 * (flick - 1)), mixBlendMode: 'screen' }} />
      <svg viewBox="0 0 380 780" width={380} height={780} style={{ position: 'absolute', filter: `brightness(${lerp(dim, 1.08, fl)})` }}>
        <defs>
          <linearGradient id="br" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#5a3d14" /><stop offset=".35" stopColor="#e2b45a" /><stop offset=".55" stopColor="#f6d98f" /><stop offset="1" stopColor="#5e4016" /></linearGradient>
          <radialGradient id={`hood${Math.round(x)}`} cx=".5" cy=".75" r=".7"><stop offset="0" stopColor={`rgba(255,226,160,${0.25 + 0.7 * fl})`} /><stop offset=".6" stopColor="#8f7650" /><stop offset="1" stopColor="#3a2a14" /></radialGradient>
          <radialGradient id="fl" cx=".5" cy=".7" r=".6"><stop offset="0" stopColor="#ffffff" /><stop offset=".35" stopColor="#fff1cf" /><stop offset=".7" stopColor="#ffb34a" /><stop offset="1" stopColor="rgba(255,120,30,0)" /></radialGradient>
          <linearGradient id="gl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="rgba(255,255,255,.35)" /><stop offset=".25" stopColor="rgba(255,255,255,.06)" /><stop offset=".8" stopColor="rgba(255,255,255,.04)" /><stop offset="1" stopColor="rgba(255,255,255,.28)" /></linearGradient>
        </defs>
        <path d="M30 610 C 30 300, 350 300, 350 610 Z" fill={`url(#hood${Math.round(x)})`} stroke="#c9a25a" strokeWidth={6} />
        <path d="M52 600 C 60 360, 320 360, 328 600" fill="none" stroke="#f3d48e" strokeOpacity={0.35} strokeWidth={3} />
        <path d="M70 780 L310 780 L282 700 L98 700 Z" fill="url(#br)" />
        <rect x={60} y={768} width={260} height={12} rx={4} fill="#4a3210" />
        <ellipse cx={190} cy={640} rx={118} ry={72} fill="url(#br)" />
        <ellipse cx={190} cy={606} rx={86} ry={16} fill="#6b4a1a" />
        <rect x={146} y={548} width={88} height={60} rx={8} fill="url(#br)" />
        <g transform={`translate(190 540) scale(${0.25 + 0.75 * fl} ${(0.25 + 0.75 * fl) * flick}) translate(-190 -540)`} opacity={fl}>
          <path d="M190 400 C 214 452, 226 492, 212 520 C 204 538, 176 538, 168 520 C 154 492, 166 452, 190 400 Z" fill="url(#fl)" />
          <path d="M190 470 C 198 490, 200 506, 194 518 C 190 524, 186 524, 184 518 C 180 506, 182 490, 190 470 Z" fill="#fff" opacity={0.9} />
        </g>
        <path d="M156 550 C 140 480, 132 430, 156 372 L 164 250 Q 190 232 216 250 L 224 372 C 248 430, 240 480, 224 550 Z" fill="url(#gl)" stroke="rgba(255,255,255,.4)" strokeWidth={2.5} />
      </svg>
    </div>
  );
};
// дымок погасшего огня: поднимается и тает (k 0–1)
export const Smoke: React.FC<{ x: number; y: number; k: number; s?: number }> = ({ x, y, k, s = 1 }) => {
  if (k <= 0 || k >= 1) return null;
  const h = 190 * s * k;
  return <svg width={1080} height={1920} style={{ position: 'absolute', left: 0, top: 0 }}>
    <path d={`M${x} ${y} C ${x + 26 * s} ${y - h * 0.3}, ${x - 30 * s} ${y - h * 0.62}, ${x + 14 * s} ${y - h}`} fill="none" stroke="#d9cbb8" strokeWidth={lerp(5, 15, k) * s} strokeLinecap="round" opacity={0.34 * bump(k) } style={{ filter: `blur(${3 + 4 * k}px)` }} />
  </svg>;
};

// ---------- штамп (вид 3/4): опора — середина резины ----------
export const StampObj: React.FC<{ x: number; y: number; rot: number; lift: number; squash?: number; s?: number; op?: number }> = ({ x, y, rot, lift, squash = 1, s = 1, op = 1 }) => {
  const w = 560 * s, h = 400 * s;
  return (
    <div style={{ position: 'absolute', inset: 0, opacity: op }}>
      <div style={{ position: 'absolute', left: x, top: y, width: w * (1 + 0.3 * lift), height: 90 * s * (1 + lift), transform: `translate(-50%, -60%) translate(${lift * 60}px, ${lift * 50}px) rotate(${rot}deg)`, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(30,15,5,.55), rgba(30,15,5,0))', opacity: 0.85 - 0.45 * lift }} />
      <div style={{ position: 'absolute', left: x, top: y, width: w, height: h, transformOrigin: '50% 100%', transform: `translate(-50%, -98%) rotate(${rot}deg) translateY(${-lift * 190 * s}px) scale(${(1 + 0.16 * lift) * squash}, ${(1 + 0.16 * lift) * (2 - squash)})` }}>
        <svg viewBox="0 0 560 400" width={w} height={h}>
          <defs>
            <linearGradient id="sw_top" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#bb8656" /><stop offset="1" stopColor="#8e5e39" /></linearGradient>
            <linearGradient id="sw_front" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#4f2f19" /><stop offset=".45" stopColor="#7a4b2b" /><stop offset="1" stopColor="#4a2b16" /></linearGradient>
            <linearGradient id="sw_neck" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#4d2e18" /><stop offset=".4" stopColor="#b98654" /><stop offset="1" stopColor="#4d2e18" /></linearGradient>
            <radialGradient id="sw_knob" cx=".36" cy=".3" r=".75"><stop offset="0" stopColor="#e2ad78" /><stop offset=".45" stopColor="#9c6438" /><stop offset="1" stopColor="#3f2412" /></radialGradient>
          </defs>
          <rect x={10} y={244} width={540} height={96} rx={18} fill="url(#sw_top)" />
          {[0, 1, 2, 3, 4].map((i) => <path key={i} d={`M${30 + i * 10} ${258 + i * 15} C 180 ${250 + i * 17}, 360 ${268 + i * 13}, ${530 - i * 6} ${256 + i * 16}`} stroke="#5a361d" strokeOpacity={0.22} strokeWidth={2} fill="none" />)}
          <rect x={10} y={318} width={540} height={52} rx={10} fill="url(#sw_front)" />
          <rect x={20} y={366} width={520} height={28} rx={6} fill="#6e1a12" />
          <rect x={20} y={366} width={520} height={5} fill={C.accent} opacity={0.85} />
          <ellipse cx={280} cy={262} rx={96} ry={24} fill="#4d2e18" />
          <rect x={236} y={118} width={88} height={146} fill="url(#sw_neck)" />
          <ellipse cx={280} cy={98} rx={122} ry={96} fill="url(#sw_knob)" />
          <ellipse cx={236} cy={58} rx={44} ry={22} fill="#fff" opacity={0.22} />
        </svg>
      </div>
    </div>
  );
};
// краска легла не везде: мелкие просветы маской
const dot = (x: number, y: number, r: number) => `radial-gradient(circle at ${x}% ${y}%, rgba(0,0,0,.42) ${r}px, #000 ${r + 1.6}px)`;
const INK: React.CSSProperties = { WebkitMaskImage: [dot(30, 40, 2.6), dot(70, 20, 4), dot(50, 70, 1.6)].join(','), WebkitMaskSize: '71px 59px, 113px 97px, 41px 47px', WebkitMaskComposite: 'source-in', maskComposite: 'intersect' } as React.CSSProperties;
export const Imprint: React.FC<{ k: number; x: number; y: number; rot: number; size: number; text: string; sub?: string }> = ({ k, x, y, rot, size, text, sub }) => {
  if (k <= 0) return null;
  const ink = 1 - 0.1 * seg(k, 0, 0.6);
  return (
    <div style={{ position: 'absolute', left: x, top: y, transform: `translate(-50%, -50%) rotate(${rot}deg) scale(${1 + 0.04 * (1 - seg(k, 0, 0.12))})`, opacity: ink, mixBlendMode: 'multiply' }}>
      <div style={{ position: 'relative', textAlign: 'center', ...INK, padding: `${size * 0.16}px ${size * 0.3}px ${size * 0.2}px`, borderRadius: size * 0.14, border: `${size * 0.075}px solid ${C.accent}`, color: C.accent, fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: size, lineHeight: 1, whiteSpace: 'nowrap', boxShadow: `inset 0 0 0 ${size * 0.05}px rgba(251,245,233,0), inset 0 0 0 ${size * 0.1}px ${C.accent}` }}>
        {text}
        {sub ? <div style={{ fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: size * 0.5, marginTop: size * 0.08 }}>{sub}</div> : null}
      </div>
    </div>
  );
};

// ---------- стул спереди (опора — середина между ножками, низ); draw — контур рисуется, fill — цвет, lit — свет ----------
export const Chair: React.FC<{ x: number; y: number; s: number; draw: number; fill: number; lit?: number; dim?: number }> = ({ x, y, s, draw, fill, lit = 0, dim = 0 }) => {
  if (draw <= 0) return null;
  const ln = (d: string, w = 5, c = '#e9c98d') => <path d={d} fill="none" stroke={c} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - draw} />;
  const back = 'M66 236 C 48 160 54 70 90 44 C 120 22 180 22 210 44 C 246 70 252 160 234 236 Z', pad = 'M88 214 C 76 150 80 88 106 68 C 128 52 172 52 194 68 C 220 88 224 150 212 214 Z';
  const seat = 'M52 262 Q 150 232 248 262 L 270 306 Q 150 336 30 306 Z', apron = 'M30 306 Q 150 336 270 306 L 268 332 Q 150 362 32 332 Z';
  const legL = 'M38 334 L 60 340 C 56 380 48 420 34 462 L 22 462 C 34 420 40 380 38 334 Z', legR = 'M262 334 L 240 340 C 244 380 252 420 266 462 L 278 462 C 266 420 260 380 262 334 Z';
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: 300, height: 470, transformOrigin: '50% 100%', transform: `translate(-50%, -100%) scale(${s})` }}>
      <div style={{ position: 'absolute', left: -10, top: 440, width: 320, height: 46, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(0,0,0,.6), rgba(0,0,0,0))', opacity: fill }} />
      <svg width={300} height={470} style={{ position: 'absolute', overflow: 'visible', filter: `brightness(${lerp(1 - 0.62 * dim, 1.12, lit)})` }}>
        <defs>
          <linearGradient id="chw" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#5b3a1a" /><stop offset=".35" stopColor="#c99a52" /><stop offset=".6" stopColor="#8a5f2c" /><stop offset="1" stopColor="#4a2e14" /></linearGradient>
          <radialGradient id="chp" cx=".42" cy=".3" r=".85"><stop offset="0" stopColor="#c2403a" /><stop offset=".6" stopColor="#8a1d20" /><stop offset="1" stopColor="#4d0d12" /></radialGradient>
          <linearGradient id="chs" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#6e1418" /><stop offset="1" stopColor="#c2403a" /></linearGradient>
        </defs>
        <g opacity={fill}>
          <path d={legL} fill="url(#chw)" /><path d={legR} fill="url(#chw)" />
          <path d={back} fill="url(#chw)" /><path d={pad} fill="url(#chp)" />
          {[0, 1, 2].map((r) => [0, 1, 2].map((q) => <circle key={r * 3 + q} cx={118 + q * 32 + (r % 2 ? 0 : 0)} cy={92 + r * 40} r={3.4} fill="#3d090d" />))}
          <path d="M112 34 C 130 8 170 8 188 34 C 170 26 130 26 112 34 Z" fill="#e2b45a" />
          <path d={seat} fill="url(#chs)" /><path d={apron} fill="url(#chw)" />
          <path d="M62 266 Q 150 242 238 266" fill="none" stroke="rgba(255,220,180,.35)" strokeWidth={3} />
        </g>
        <g opacity={lerp(1, 0.35 + 0.4 * lit, fill)}>{ln(back)}{ln(pad, 3.5)}{ln(seat)}{ln(apron, 3.5)}{ln(legL, 3.5)}{ln(legR, 3.5)}</g>
      </svg>
    </div>
  );
};
// цилиндр 1820-х: опора — середина полей
export const Hat: React.FC<{ x: number; y: number; s: number; rot?: number; op?: number; lit?: number }> = ({ x, y, s, rot = 0, op = 1, lit = 0 }) => (
  <svg width={260} height={230} viewBox="0 0 260 230" style={{ position: 'absolute', left: x, top: y, transformOrigin: '50% 86%', transform: `translate(-50%, -86%) rotate(${rot}deg) scale(${s})`, opacity: op, overflow: 'visible', filter: `brightness(${1 + 0.35 * lit})` }}>
    <defs>
      <linearGradient id="hat" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#15110f" /><stop offset=".28" stopColor="#6d5d50" /><stop offset=".42" stopColor="#362c26" /><stop offset="1" stopColor="#0d0a09" /></linearGradient>
    </defs>
    <ellipse cx={130} cy={206} rx={122} ry={20} fill="rgba(0,0,0,.45)" />
    <path d="M8 192 C 20 214 240 214 252 192 C 236 178 24 178 8 192 Z" fill="url(#hat)" stroke="#8a7461" strokeWidth={2} />
    <path d="M66 190 C 70 130 62 80 48 34 L 212 34 C 198 80 190 130 194 190 C 170 200 90 200 66 190 Z" fill="url(#hat)" />
    <ellipse cx={130} cy={34} rx={82} ry={15} fill="#51453c" /><ellipse cx={130} cy={34} rx={74} ry={11} fill="#2a221d" />
    <path d="M65 168 C 90 180 170 180 195 168 L 194 190 C 170 200 90 200 66 190 Z" fill="#7a1a1c" />
  </svg>
);

// ---------- рукопись ----------
export const scribble = (i: number, w: number) => {
  let d = ''; const n = 60; let pen = false;
  for (let j = 0; j <= n; j++) {
    const x = (j / n) * w * (0.82 + 0.18 * hash(i * 7.1));
    const gap = Math.sin(j * 0.9 + i * 3.3) > 0.82;
    const y = Math.sin(j * 1.7 + i) * 7 + Math.sin(j * 3.9 + i * 2) * 4 + Math.sin(j * 0.35 + i) * 3;
    if (gap) { pen = false; continue; }
    d += (pen ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1); pen = true;
  }
  return d;
};
export const Manuscript: React.FC<{ x: number; y: number; rot: number; s?: number; lift: number; write: number; old?: number; lines?: number; seed?: number; title?: boolean }> = ({ x, y, rot, s = 1, lift, write, old = 0, lines = 8, seed = 0, title = true }) => (
  <div style={{ position: 'absolute', left: x, top: y, width: 560, height: 640, transform: `translate(-50%, -50%) rotate(${rot}deg) scale(${s})`, borderRadius: 4, boxShadow: shadowAt(lift),
    background: 'radial-gradient(60% 40% at 78% 82%, rgba(176,132,74,.20), rgba(176,132,74,0) 70%), radial-gradient(50% 30% at 14% 12%, rgba(176,132,74,.14), rgba(176,132,74,0) 70%), linear-gradient(180deg, #f8efdc 0%, #f1e4c8 100%)' }}>
    <div style={{ position: 'absolute', inset: 0, opacity: old, background: 'radial-gradient(80% 70% at 50% 46%, rgba(190,140,70,.12), rgba(150,98,40,.5) 100%)' }} />
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '300px 533px', mixBlendMode: 'multiply', opacity: 0.18 }} />
    {title ? <>
      <div style={{ position: 'absolute', top: 54, width: '100%', textAlign: 'center', fontFamily: 'KArmSerif', fontWeight: 700, fontSize: 53, whiteSpace: 'nowrap', color: '#2a1d15', transform: 'skewX(-7deg)' }}>Խելքից պատուհաս</div>
      <div style={{ position: 'absolute', top: 134, width: '100%', textAlign: 'center', fontFamily: 'KArmSerif', fontWeight: 400, fontSize: 32, color: '#4a3526', transform: 'skewX(-7deg)' }}>կատակերգություն</div>
    </> : null}
    <svg width={560} height={640} style={{ position: 'absolute', left: 0, top: 0 }}>
      {Array.from({ length: title ? lines : lines + 4 }, (_, i) => {
        const n = title ? lines : lines + 4, k = clamp(write * n - i);
        return k <= 0 ? null : <path key={i} d={scribble(i + seed * 13, 440)} transform={`translate(${60 + (i === 0 ? 40 : 0)}, ${(title ? 236 : 76) + i * 44})`} stroke="#3a2a1e" strokeOpacity={0.75} strokeWidth={2.8} strokeLinecap="round" strokeLinejoin="round" fill="none" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k} />;
      })}
    </svg>
  </div>
);

// ---------- осколки: прямоугольник w×h, разрезанный звездой (кольца треугольников от центра) ----------
export type Shard = { p: Pt[]; c: Pt; r: number; a: number; i: number };
const clipRect = (p: Pt[], x0: number, y0: number, x1: number, y1: number): Pt[] => {
  const cut = (q: Pt[], inside: (a: Pt) => boolean, cross: (a: Pt, b: Pt) => Pt) => {
    const out: Pt[] = [];
    q.forEach((b, i) => { const a = q[(i + q.length - 1) % q.length]; const ia = inside(a), ib = inside(b); if (ia !== ib) out.push(cross(a, b)); if (ib) out.push(b); });
    return out;
  };
  const X = (x: number) => (a: Pt, b: Pt): Pt => [x, a[1] + ((b[1] - a[1]) * (x - a[0])) / (b[0] - a[0])], Y = (y: number) => (a: Pt, b: Pt): Pt => [a[0] + ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]), y];
  let q = cut(p, (a) => a[0] >= x0, X(x0)); q = cut(q, (a) => a[0] <= x1, X(x1)); q = cut(q, (a) => a[1] >= y0, Y(y0)); return cut(q, (a) => a[1] <= y1, Y(y1));
};
export function starShards(w: number, h: number, n = 12, cy = 0.42): Shard[] {
  const c: Pt = [w / 2, h * cy], R = [0, 74, 150, 236, 340, 470, 640];
  const v = (k: number, j: number): Pt => { const a = ((j + (k % 2 ? 0.5 : 0)) / n) * Math.PI * 2 - Math.PI / 2; return [c[0] + R[k] * Math.cos(a), c[1] + R[k] * Math.sin(a)]; };
  const tri: Pt[][] = [];
  for (let j = 0; j < n; j++) tri.push([c, v(1, j), v(1, j + 1)]);
  for (let k = 1; k < R.length - 1; k++) for (let j = 0; j < n; j++) {
    if (k % 2) { tri.push([v(k, j), v(k, j + 1), v(k + 1, j + 1)]); tri.push([v(k, j), v(k + 1, j), v(k + 1, j + 1)]); }
    else { tri.push([v(k, j), v(k, j + 1), v(k + 1, j)]); tri.push([v(k, j + 1), v(k + 1, j), v(k + 1, j + 1)]); }
  }
  const out: Shard[] = [];
  tri.forEach((q) => { const p = clipRect(q, 0, 0, w, h); if (p.length < 3) return; const g: Pt = [p.reduce((s, a) => s + a[0], 0) / p.length, p.reduce((s, a) => s + a[1], 0) / p.length];
    out.push({ p, c: g, r: Math.hypot(g[0] - c[0], g[1] - c[1]), a: Math.atan2(g[1] - c[1], g[0] - c[0]), i: out.length }); });
  return out.sort((a, b) => a.r - b.r + (a.a - b.a) * 6).map((s, i) => ({ ...s, i }));
}
const MIR = [['#f4f1ea', '#8fa3ad'], ['#d9e2e4', '#6c808c'], ['#fff3d8', '#a78d62'], ['#c3d0d6', '#4f626e'], ['#ffffff', '#9fb1b8'], ['#e8d3a8', '#7a6340']];
export const mirDefs = <defs>{MIR.map(([a, b], i) => <linearGradient key={i} id={'mir' + i} x1={i % 2 ? 0 : 1} y1={0} x2={i % 3 ? 1 : 0} y2={1}><stop offset="0" stopColor={a} /><stop offset="0.48" stopColor={b} /><stop offset="0.52" stopColor={a} stopOpacity={0.9} /><stop offset="1" stopColor={b} /></linearGradient>)}</defs>;
export const ptsOf = (p: Pt[]) => p.map((q) => q[0].toFixed(1) + ',' + q[1].toFixed(1)).join(' ');

// золочёная рама вокруг картинки
export const Frame: React.FC<{ x: number; y: number; w: number; h: number; b?: number; children?: React.ReactNode; style?: React.CSSProperties }> = ({ x, y, w, h, b = 20, children, style }) => (
  <div style={{ position: 'absolute', left: x - b, top: y - b, width: w + 2 * b, height: h + 2 * b, background: 'linear-gradient(135deg, #f6d98f 0%, #a8742c 28%, #e8bd66 50%, #7d5218 74%, #f0cd80 100%)', borderRadius: 5, boxShadow: '0 2px 2px rgba(0,0,0,.4), 0 22px 40px rgba(0,0,0,.5), 0 50px 90px rgba(0,0,0,.45)', ...style }}>
    <div style={{ position: 'absolute', inset: b * 0.32, border: '2px solid rgba(70,40,10,.55)' }} />
    <div style={{ position: 'absolute', inset: b, overflow: 'hidden', background: '#1a1416', boxShadow: 'inset 0 0 14px rgba(0,0,0,.7)' }}>{children}</div>
  </div>
);

// ---------- крепость: старый план на столе, контур пером, стены поднимаются как макет ----------
// точки сняты с плана (лист «Эривань», вырезка 1160×1360) → плоскость ролика
const F = (p: number[][]): Pt[] => p.map(([x, y]) => [(x - 600) * 0.8, (y - 700) * 0.8]);
export const INNER = F([[245, 398], [335, 360], [440, 332], [545, 305], [600, 325], [635, 350], [680, 345], [705, 335], [765, 370], [825, 400], [885, 430], [880, 545], [865, 640], [925, 655], [930, 730], [928, 800], [925, 865], [870, 885], [872, 980], [862, 1082], [765, 1105], [700, 1112], [630, 1085], [510, 1052], [430, 1030], [380, 1018], [310, 1006]]);
export const OUTER = F([[190, 370], [295, 335], [395, 310], [490, 280], [598, 268], [655, 296], [720, 300], [825, 352], [932, 415], [917, 535], [912, 612], [970, 624], [966, 755], [962, 895], [903, 905], [900, 1010], [895, 1130], [750, 1157], [685, 1135], [600, 1112], [550, 1100], [425, 1075], [325, 1052], [298, 1012]]);
const CLIFF = F([[310, 1006], [345, 940], [385, 870], [432, 830], [418, 735], [425, 660], [400, 590], [370, 582], [305, 490], [262, 440], [245, 398]]); // край обрыва: дворец и дома вместо стены
const PALACE = F([[343, 442], [420, 540], [375, 578], [300, 492]]);
const HOUSES = [[[450, 400], [490, 400], [490, 472], [575, 472], [575, 506], [440, 500]], [[395, 690], [428, 690], [428, 760], [400, 770]], [[410, 795], [440, 800], [410, 850], [385, 868]], [[345, 895], [380, 895], [350, 955], [325, 940]], [[700, 712], [745, 712], [745, 765], [700, 765]], [[752, 575], [785, 575], [785, 615], [752, 615]], [[582, 870], [622, 872], [624, 915], [580, 915]], [[505, 720], [545, 740], [530, 755], [505, 740]]].map(F);
export const FORT_AT: Pt = [500, 770];
export const projAt = (tilt: number, scale = 1) => {
  const tr = (tilt * Math.PI) / 180, P = 1700;
  return (x: number, y: number, z = 0): Pt => { const X = x * scale, Y = y * scale, Z = z * scale; const yy = Y * Math.cos(tr) - Z * Math.sin(tr), zz = Y * Math.sin(tr) + Z * Math.cos(tr); const f = P / (P - zz); return [FORT_AT[0] + X * f, FORT_AT[1] + yy * f]; };
};
const pathLen = (p: Pt[]) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0);
export const Fort: React.FC<{ tilt: number; line: number; erase?: number; rise: (u: number) => number; houses: number; planK?: number; palace?: number; scale?: number; night?: number }> = ({ tilt, line, erase = 0, rise, houses, planK = 1, palace = 0, scale = 1, night = 0 }) => {
  const pr = projAt(tilt, scale);
  const items: { y: number; el: React.ReactNode }[] = [];
  const wall = (ring: Pt[], H: number, id: string, th: number, tower: number) => {
    const L = pathLen(ring); let acc = 0;
    ring.forEach((a, i) => {
      const u = acc / L, h = H * rise(u);
      if (h > 0.6 && tower) {
        const b = pr(a[0], a[1]), tp = pr(a[0], a[1], h * 1.22), r = tower * scale, f = Math.cos((tilt * Math.PI) / 180);
        items.push({ y: a[1] + 3, el: <g key={id + 't' + i}>
          <path d={`M${b[0] - r} ${b[1]} L${tp[0] - r} ${tp[1]} L${tp[0] + r} ${tp[1]} L${b[0] + r} ${b[1]} A ${r} ${r * f} 0 0 1 ${b[0] - r} ${b[1]} Z`} fill="url(#twr)" stroke="rgba(70,40,15,.45)" strokeWidth={1} />
          <ellipse cx={tp[0]} cy={tp[1]} rx={r} ry={r * f} fill="#fbf0da" stroke="#a98455" strokeWidth={2} />
          <ellipse cx={tp[0]} cy={tp[1]} rx={r * 0.55} ry={r * f * 0.55} fill="#c9a878" />
        </g> });
      }
      const b = ring[i + 1]; if (!b) return;
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]); acc += len;
      const hb = H * rise(acc / L); if (h < 0.6 && hb < 0.6) return;
      const p0 = pr(a[0], a[1]), p1 = pr(b[0], b[1]), q0 = pr(a[0], a[1], h), q1 = pr(b[0], b[1], hb);
      const nx = (b[1] - a[1]) / len, shade = clamp(0.5 + 0.5 * -nx * 0.9 + 0.08); // свет слева
      const col = `rgb(${lerp(176, 236, shade)},${lerp(136, 205, shade)},${lerp(92, 160, shade)})`;
      const cren = Math.max(1, Math.round(len / 13));
      items.push({ y: (a[1] + b[1]) / 2, el: <g key={id + i}>
        <path d={`M${p0[0]} ${p0[1]}L${p1[0]} ${p1[1]}L${q1[0]} ${q1[1]}L${q0[0]} ${q0[1]}Z`} fill={col} stroke="rgba(70,40,15,.35)" strokeWidth={1} />
        <path d={`M${lerp(p0[0], q0[0], 0.55)} ${lerp(p0[1], q0[1], 0.55)}L${lerp(p1[0], q1[0], 0.55)} ${lerp(p1[1], q1[1], 0.55)}`} stroke="rgba(90,55,25,.22)" strokeWidth={2} />
        <path d={`M${q0[0]} ${q0[1]}L${q1[0]} ${q1[1]}`} stroke="#fbf0da" strokeWidth={th} strokeLinecap="round" />
        <path d={`M${q0[0]} ${q0[1] - th * 0.55}L${q1[0]} ${q1[1] - th * 0.55}`} stroke="#fff8e8" strokeWidth={th * 0.7} strokeDasharray={`${len / cren * 0.55} ${len / cren * 0.45}`} />
      </g> });
    });
  };
  wall(OUTER, 40, 'o', 7, 11); wall(INNER, 74, 'i', 9, 14);
  const box = (poly: Pt[], h: number, id: string, roof: string, side: string, glow = 0) => {
    if (h < 0.6) return;
    const top = poly.map((q) => pr(q[0], q[1], h));
    const faces = poly.map((a, i) => { const b = poly[(i + 1) % poly.length]; return { y: Math.max(a[1], b[1]), d: [pr(a[0], a[1]), pr(b[0], b[1]), pr(b[0], b[1], h), pr(a[0], a[1], h)], s: Math.abs(b[0] - a[0]) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1) }; }).sort((a, b) => a.y - b.y);
    items.push({ y: poly.reduce((s, q) => s + q[1], 0) / poly.length, el: <g key={id}>
      {faces.map((f, i) => <polygon key={i} points={ptsOf(f.d)} fill={side} stroke="rgba(60,30,12,.4)" strokeWidth={1} style={{ filter: undefined }} opacity={1} />)}
      <polygon points={ptsOf(top)} fill={roof} stroke="rgba(80,45,20,.6)" strokeWidth={1.6} />
      {glow > 0 ? <polygon points={ptsOf(top)} fill="#ffd58a" opacity={glow} style={{ filter: `drop-shadow(0 0 ${18 * glow}px #ffb74d) drop-shadow(0 0 ${40 * glow}px #ff9d2e)` }} /> : null}
    </g> });
  };
  HOUSES.forEach((h, i) => box(h, 24 * clamp(houses * 1.6 - i * 0.08), 'h' + i, '#e9c9a0', '#b98a5b'));
  box(PALACE, 46 * clamp(houses * 1.3), 'pal', '#f2cf95', '#c0854a', palace);
  items.sort((a, b) => a.y - b.y);
  const ground = (p: Pt[], close = false) => 'M' + p.map((q) => pr(q[0], q[1]).map((v) => v.toFixed(1)).join(' ')).join('L') + (close ? 'Z' : '');
  const ring = [...INNER, ...CLIFF.slice(1)];
  const shK = rise(0.5);
  const W = 2560, H = 2240; // plan-erivan.jpg: лист x 880–2480, y 480–1880 скана ×1,6; центр крепости (1680, 1190)
  const ox = (1680 - 880) * 1.6, oy = (1190 - 480) * 1.6;
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ opacity: planK, WebkitMaskImage: 'radial-gradient(500px 640px at 500px 770px, #000 45%, rgba(0,0,0,.55) 72%, transparent 100%)' }}>
        <Img src={staticFile('plan-erivan.jpg')} style={{ position: 'absolute', left: FORT_AT[0] - ox, top: FORT_AT[1] - oy, width: W, height: H, maxWidth: 'none', transformOrigin: `${ox}px ${oy}px`, transform: `perspective(1700px) rotateX(${tilt}deg) scale(${scale})`, filter: `saturate(${lerp(1, 0.75, shK)})` }} />
      </AbsoluteFill>
      <svg width={1080} height={1920} style={{ position: 'absolute' }}>
        <defs><linearGradient id="twr" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#f3dcb2" /><stop offset=".45" stopColor="#dcb986" /><stop offset="1" stopColor="#9a7143" /></linearGradient></defs>
        {shK > 0 ? <g opacity={0.3 * shK} transform="translate(16 14)" style={{ filter: 'blur(7px)' }}><path d={ground(OUTER)} fill="none" stroke="#3a2412" strokeWidth={22} /><path d={ground(INNER)} fill="none" stroke="#3a2412" strokeWidth={26} /></g> : null}
        {line > 0 && erase < 1 ? <>
          <path d={ground(ring, true)} fill={C.accent} opacity={0.10 * line * (1 - erase)} />
          {[{ d: ground(ring, true), w: 9 }, { d: ground(OUTER), w: 5 }].map((q, i) => <path key={i} d={q.d} fill="none" stroke={C.accent} strokeWidth={q.w} strokeLinejoin="round" strokeLinecap="round" pathLength={1} strokeDasharray={`${Math.max(0, line - erase)} 2`} strokeDashoffset={-erase} />)}
        </> : null}
        {items.map((q) => q.el)}
      </svg>
      {/* кончик пера/резинки ведёт взгляд */}
      {line > 0 && line < 1 ? (() => { const L = pathLen([...ring, ring[0]]) * line; let a = 0; const cl = [...ring, ring[0]]; for (let i = 0; i < cl.length - 1; i++) { const d = Math.hypot(cl[i + 1][0] - cl[i][0], cl[i + 1][1] - cl[i][1]); if (a + d >= L) { const k = (L - a) / d; const q = pr(lerp(cl[i][0], cl[i + 1][0], k), lerp(cl[i][1], cl[i + 1][1], k)); return <Quill x={q[0]} y={q[1]} s={1} />; } a += d; } return null; })() : null}
    </AbsoluteFill>
  );
};
// гусиное перо: опора — остриё
export const Quill: React.FC<{ x: number; y: number; s?: number; rot?: number }> = ({ x, y, s = 1, rot = 0 }) => (
  <svg width={260} height={320} viewBox="0 0 260 320" style={{ position: 'absolute', left: x, top: y - 320 * s, width: 260 * s, height: 320 * s, overflow: 'visible', transformOrigin: '0% 100%', transform: `rotate(${rot}deg)`, filter: 'drop-shadow(10px 14px 9px rgba(40,20,8,.35))' }}>
    <defs><linearGradient id="qf" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stopColor="#d9c9ac" /><stop offset=".5" stopColor="#fffaf0" /><stop offset="1" stopColor="#c9b592" /></linearGradient></defs>
    <path d="M0 320 L 10 296 L 60 222 L 68 228 L 18 302 Z" fill="#c79a55" stroke="#6b4a1f" strokeWidth={1.5} /><path d="M0 320 L 10 296 L 18 302 Z" fill="#1d1714" />
    <path d="M52 236 C 40 170 90 80 238 8 C 236 70 200 170 92 236 L 76 226 L 82 244 C 72 248 62 246 52 236 Z" fill="url(#qf)" stroke="rgba(120,90,50,.5)" strokeWidth={1.5} />
    <path d="M62 226 C 110 150 160 84 232 14" fill="none" stroke="#b08a52" strokeWidth={3} />
    {[0, 1, 2, 3, 4, 5, 6].map((i) => <path key={i} d={`M${84 + i * 20} ${196 - i * 25} l ${30 + i * 2} ${6 - i * 3}`} stroke="rgba(140,110,70,.45)" strokeWidth={1.6} />)}
  </svg>
);
