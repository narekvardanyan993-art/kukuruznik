// Крючок 5 «По образцу»: устройство рилса-образца Нарека №2 на нашей истории и наших предметах.
// План 1 «Рукопись» (свет) — лист влетает, пилюля «Մոսկվա», штамп из угла бьёт «ԱՐԳԵԼԵՑԻՆ».
// План 2 «Афиша на красном» (свет, косые тени колонн) — афиша фиксируется с ударом, штамп тяжелее, большое «Պետերբուրգ» спереди.
// План 3 «Фонарь рампы» (тьма, план крепости 1827 как чертёж) — фонарь влетает наклоном, искра на «Իսկ», огонь на «Երևանում», стек слов.
// План 4 «Занавес» (свет) — половины сходятся и раскрываются на «խաղացին», афиша Еревана, пилюля «ԽԱՂԱՑԻՆ», две Г-выноски.
// Всё видимое — моушн-графика кодом (бумага, шрифты, фигуры) + план крепости 1827 (Commons, общественное достояние). Камера стоит: двигается предмет.
import React, { useEffect, useState } from 'react';
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, Img } from 'remotion';
import { C, clamp, lerp, seg, crit, fallEase, shadowAt, loadFonts } from '../karta/hook/common';
// @ts-ignore — общий модуль тактов (.mjs) читает и сборка
import { T, FPS, B } from './time.mjs';

const CX = 500; // центр окна смысла (x 120–880)
const A = (t: number, at: number, d: number) => crit(t - at, d); // приехало — встало (критическое затухание, без перелёта)
const sinBump = (x: number) => Math.sin(Math.PI * clamp(x));
const hash = (n: number) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const GOLD = 'linear-gradient(180deg, #fff1cf 0%, #ffd58a 45%, #e3a24a 100%)';

// маска окна смысла: линии и тени живут только внутри x 120–880, y 300–1240, к краю окна мягко гаснут (снаружи — спокойная бумага)
const WIN_MASK: React.CSSProperties = {
  WebkitMaskImage: 'linear-gradient(90deg, transparent 100px, #000 190px, #000 810px, transparent 900px), linear-gradient(180deg, transparent 280px, #000 380px, #000 1160px, transparent 1260px)',
  WebkitMaskComposite: 'source-in', maskComposite: 'intersect',
} as React.CSSProperties;

// ---------- фон «живой карты»: бумага, сетка, круги, зерно, свет ----------
const PaperBg: React.FC<{ warm?: number; circles?: boolean }> = ({ warm = 0, circles = true }) => (
  <AbsoluteFill style={{ background: `radial-gradient(90% 60% at 46% 45%, ${C.paper} 0%, ${C.paper2} 75%, #dccaa8 100%)` }}>
    <AbsoluteFill style={{ backgroundImage: 'linear-gradient(rgba(29,23,20,.06) 1.5px, transparent 1.5px), linear-gradient(90deg, rgba(29,23,20,.06) 1.5px, transparent 1.5px)', backgroundSize: '76px 76px', backgroundPosition: `${CX % 76}px 0`, ...WIN_MASK }} />
    {circles ? (
      <svg width={1080} height={1920} style={{ position: 'absolute' }}>
        <circle cx={CX} cy={860} r={370} fill="none" stroke="rgba(29,23,20,.10)" strokeWidth={2} />
        <circle cx={CX} cy={860} r={255} fill="none" stroke="rgba(29,23,20,.08)" strokeWidth={2} />
      </svg>
    ) : null}
    {warm > 0 ? (
      <>
        {/* сцена: зал вокруг темнеет, на афишу сверху падает тёплый конус света */}
        <AbsoluteFill style={{ background: `radial-gradient(60% 36% at 46% 44%, rgba(40,25,20,0) 40%, rgba(40,25,20,${0.42 * warm}) 100%)` }} />
        <AbsoluteFill style={{ ...WIN_MASK, background: `conic-gradient(from 166deg at 500px 300px, rgba(255,214,140,0) 0deg, rgba(255,214,140,${0.45 * warm}) 14deg, rgba(255,214,140,0) 28deg)`, mixBlendMode: 'screen', filter: 'blur(14px)' }} />
        <AbsoluteFill style={{ background: `radial-gradient(42% 30% at 46% 46%, rgba(255,214,140,${0.75 * warm}) 0%, rgba(255,190,110,${0.25 * warm}) 55%, rgba(0,0,0,0) 100%)`, mixBlendMode: 'screen' }} />
      </>
    ) : null}
  </AbsoluteFill>
);
const Finish: React.FC<{ dark?: boolean }> = ({ dark }) => (
  <>
    <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: dark ? 'screen' : 'multiply', opacity: dark ? 0.05 : 0.11 }} />
    <AbsoluteFill style={{ background: dark ? 'radial-gradient(130% 95% at 50% 45%, rgba(0,0,0,0) 50%, rgba(0,0,0,.45) 100%)' : 'radial-gradient(120% 80% at 30% 20%, rgba(255,250,235,0.20) 0%, rgba(255,250,235,0) 55%), radial-gradient(140% 100% at 50% 55%, rgba(0,0,0,0) 55%, rgba(60,40,20,0.22) 100%)' }} />
  </>
);

// ---------- индекс сверху: три города, точка краснеет при запрете, у Еревана загорается ----------
const Index: React.FC<{ t: number; dark?: boolean }> = ({ t, dark }) => {
  const items: [string, number, boolean][] = [['Մոսկվա', T.hitM, false], ['Պետերբուրգ', T.hitP, false], ['Երևան', T.light, true]];
  const cur = t < T.c1 ? 0 : t < T.c2 ? 1 : 2;
  const fg = dark ? C.cream : C.ink;
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: 312, display: 'flex', justifyContent: 'space-between' }}>
      {items.map(([name, at, good], i) => {
        const k = A(t, at, 0.18);
        const col = good ? '#e9a23b' : C.accent;
        return (
          <div key={name} style={{ width: 240, textAlign: 'center', fontFamily: 'KArmMed', fontSize: 31, color: fg, opacity: i === cur ? 0.95 : 0.4, letterSpacing: '0.04em' }}>
            {name}
            <div style={{ margin: '12px auto 0', width: 16, height: 16, borderRadius: 8, position: 'relative', background: dark ? 'rgba(251,245,233,.35)' : 'rgba(29,23,20,.28)' }}>
              <div style={{ position: 'absolute', inset: -4 * k, borderRadius: 12, background: col, transform: `scale(${k})`, boxShadow: good ? `0 0 ${24 * k}px ${8 * k}px rgba(255,200,110,.6)` : 'none' }} />
            </div>
          </div>
        );
      })}
    </div>
  );
};

// ---------- пилюля (растёт из центра или от края) ----------
const Pill: React.FC<{ k: number; text: string; x: number; y: number; from?: 'left' | 'center'; gold?: boolean; size?: number }> = ({ k, text, x, y, from = 'left', gold, size = 42 }) => (
  <div style={{ position: 'absolute', left: x, top: y, transform: from === 'center' ? 'translateX(-50%)' : undefined }}>
    <div style={{
      display: 'inline-block', padding: `${size * 0.28}px ${size * 0.7}px ${size * 0.34}px`, borderRadius: size, fontFamily: 'KArmBlack', fontSize: size, lineHeight: 1,
      color: gold ? C.ink : C.cream, background: gold ? 'linear-gradient(180deg, #ffe2a6 0%, #f2b45a 100%)' : `linear-gradient(180deg, #d9573f 0%, ${C.accent} 60%, ${C.accentD} 100%)`,
      boxShadow: shadowAt(0.15), clipPath: from === 'center' ? `inset(0 ${50 - 50 * k}% round ${size}px)` : `inset(0 ${100 - 100 * k}% 0 0 round ${size}px)`,
      whiteSpace: 'nowrap', letterSpacing: '0.03em',
    }}>
      <span style={{ opacity: clamp(k * 1.6 - 0.4) }}>{text}</span>
    </div>
  </div>
);

// ---------- слово с размытым входом ----------
const BlurWord: React.FC<{ k: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ k, children, style }) => (
  <span style={{ display: 'inline-block', opacity: clamp(k * 1.5), filter: `blur(${(1 - k) * 14}px)`, transform: `translateY(${(1 - k) * 18}px)`, ...style }}>{children}</span>
);

// ---------- штамп (вид 3/4): опорная точка — середина резины ----------
const StampObj: React.FC<{ x: number; y: number; rot: number; lift: number; squash?: number; s?: number }> = ({ x, y, rot, lift, squash = 1, s = 1 }) => {
  const w = 560 * s, h = 400 * s;
  return (
    <>
      {/* тень: на весу шире, мягче и сдвинута от света */}
      <div style={{ position: 'absolute', left: x, top: y, width: w * (1 + 0.3 * lift), height: 90 * s * (1 + lift), transform: `translate(-50%, -60%) translate(${lift * 60}px, ${lift * 50}px) rotate(${rot}deg)`, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(30,15,5,.55), rgba(30,15,5,0))', filter: `blur(${6 + 26 * lift}px)`, opacity: 0.85 - 0.45 * lift }} />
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
    </>
  );
};

// ---------- оттиск штампа: краска с зерном, чуть растекается при ударе ----------
const Imprint: React.FC<{ k: number; x: number; y: number; rot: number; size: number; text: string }> = ({ k, x, y, rot, size, text }) => {
  if (k <= 0) return null;
  const spread = 1 + 0.04 * (1 - seg(k, 0, 0.12));
  const ink = 1 - 0.12 * seg(k, 0, 0.6);
  return (
    <div style={{ position: 'absolute', left: x, top: y, transform: `translate(-50%, -50%) rotate(${rot}deg) scale(${spread})`, opacity: ink, mixBlendMode: 'multiply' }}>
      <div style={{ position: 'relative', padding: `${size * 0.16}px ${size * 0.3}px ${size * 0.2}px`, borderRadius: size * 0.14, border: `${size * 0.075}px solid ${C.accent}`, color: C.accent, fontFamily: 'KArmBlack', fontSize: size, lineHeight: 1, whiteSpace: 'nowrap', boxShadow: `inset 0 0 0 ${size * 0.05}px rgba(251,245,233,.0), inset 0 0 0 ${size * 0.1}px ${C.accent}` }}>
        {text}
        <div style={{ position: 'absolute', inset: -4, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '200px 356px', mixBlendMode: 'screen', opacity: 0.55 }} />
      </div>
    </div>
  );
};

// ---------- рукопись ----------
const scribble = (i: number, w: number) => { // строка «почерка»: волна из трёх синусов, слова с разрывами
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
const Manuscript: React.FC<{ t: number; x: number; y: number; rot: number; lift: number; write: number }> = ({ x, y, rot, lift, write }) => (
  <div style={{ position: 'absolute', left: x, top: y, width: 560, height: 640, transform: `translate(-50%, -50%) rotate(${rot}deg)`, borderRadius: 4, boxShadow: shadowAt(lift),
    background: 'radial-gradient(60% 40% at 78% 82%, rgba(176,132,74,.20), rgba(176,132,74,0) 70%), radial-gradient(50% 30% at 14% 12%, rgba(176,132,74,.14), rgba(176,132,74,0) 70%), linear-gradient(180deg, #f8efdc 0%, #f1e4c8 100%)' }}>
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '300px 533px', mixBlendMode: 'multiply', opacity: 0.18 }} />
    <div style={{ position: 'absolute', top: 62, width: '100%', textAlign: 'center', fontFamily: 'KArmSerif', fontWeight: 700, fontSize: 52, whiteSpace: 'nowrap', color: '#2a1d15', transform: 'skewX(-7deg)' }}>Խելքից պատուհաս</div>
    <div style={{ position: 'absolute', top: 140, width: '100%', textAlign: 'center', fontFamily: 'KArmSerif', fontWeight: 400, fontSize: 30, color: '#4a3526', transform: 'skewX(-7deg)' }}>կատակերգություն</div>
    <svg width={560} height={640} style={{ position: 'absolute', left: 0, top: 0 }}>
      <path d="M200 214 C 250 206, 310 222, 360 212" stroke="#3a2a1e" strokeWidth={2.5} fill="none" opacity={0.7} />
      {Array.from({ length: 9 }, (_, i) => {
        const k = clamp(write * 9 - i);
        return <path key={i} d={scribble(i, 440)} transform={`translate(${60 + (i === 0 ? 40 : 0)}, ${272 + i * 38})`} stroke="#3a2a1e" strokeOpacity={0.72} strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round" fill="none" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k} />;
      })}
    </svg>
  </div>
);

// ---------- афиша ----------
const Poster: React.FC<{ x: number; y: number; rot: number; lift: number; city: string; w?: number; h?: number }> = ({ x, y, rot, lift, city, w = 500, h = 680 }) => (
  <div style={{ position: 'absolute', left: x, top: y, width: w, height: h, transform: `translate(-50%, -50%) rotate(${rot}deg)`, boxShadow: shadowAt(lift), borderRadius: 3,
    background: 'radial-gradient(70% 50% at 70% 85%, rgba(176,132,74,.18), rgba(176,132,74,0) 70%), linear-gradient(180deg, #f7eedb 0%, #efe1c3 100%)' }}>
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '300px 533px', mixBlendMode: 'multiply', opacity: 0.2 }} />
    <div style={{ position: 'absolute', inset: 18, border: `3px solid ${C.ink}`, opacity: 0.85 }} />
    <div style={{ position: 'absolute', inset: 28, border: `1.5px solid ${C.ink}`, opacity: 0.6 }} />
    <div style={{ position: 'absolute', top: 70, width: '100%', textAlign: 'center', color: C.accent, fontFamily: 'KArmMed', fontSize: 26, letterSpacing: '0.32em' }}>✦ ԹԱՏՐՈՆ ✦</div>
    <div style={{ position: 'absolute', top: 128, width: '100%', textAlign: 'center', color: C.ink, fontFamily: 'KArmBlack', fontSize: 88, lineHeight: 1.04 }}>Խելքից<br /><span style={{ fontSize: 64 }}>պատուհաս</span></div>
    <div style={{ position: 'absolute', top: 340, left: 90, right: 90, height: 2, background: C.ink, opacity: 0.7 }} />
    <div style={{ position: 'absolute', top: 362, width: '100%', textAlign: 'center', color: '#4a3526', fontFamily: 'KArmSerif', fontWeight: 500, fontSize: 32, letterSpacing: '0.06em' }}>կատակերգություն</div>
    <div style={{ position: 'absolute', top: 422, left: 150, right: 150, height: 2, background: C.ink, opacity: 0.4 }} />
    <div style={{ position: 'absolute', bottom: 70, width: '100%', textAlign: 'center', color: C.ink, fontFamily: 'KArmSerif', fontWeight: 800, fontSize: 48 }}>{city}</div>
  </div>
);

// ---------- бархат занавеса ----------
const Velvet: React.FC<{ style: React.CSSProperties; fold?: number; light?: number }> = ({ style, fold = 86, light = 0 }) => (
  <div style={{ position: 'absolute', overflow: 'hidden', ...style }}>
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `repeating-linear-gradient(90deg, #4a0a0e 0px, #7d1418 ${fold * 0.22}px, #b52a24 ${fold * 0.45}px, #d44a36 ${fold * 0.52}px, #9a1c1d ${fold * 0.7}px, #4a0a0e ${fold}px)` }} />
    <div style={{ position: 'absolute', inset: 0, background: `linear-gradient(180deg, rgba(20,5,5,.55) 0%, rgba(20,5,5,0) 28%, rgba(20,5,5,0) 70%, rgba(20,5,5,.35) 100%)` }} />
    <div style={{ position: 'absolute', inset: 0, background: `radial-gradient(80% 50% at 50% 70%, rgba(255,200,120,${0.35 * light}), rgba(255,200,120,0) 70%)`, mixBlendMode: 'screen' }} />
    <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 46, backgroundImage: 'repeating-linear-gradient(90deg, #f4c66a 0 5px, #a8732a 5px 9px)', boxShadow: '0 -6px 12px rgba(0,0,0,.35)' }} />
    <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '400px 711px', mixBlendMode: 'overlay', opacity: 0.35 }} />
  </div>
);

// ---------- фонарь рампы (масляный, с рефлектором): опора — середина основания ----------
const Lamp: React.FC<{ x: number; y: number; rot: number; scale: number; flame: number; spark: number; dim: number }> = ({ x, y, rot, scale, flame, spark, dim }) => {
  const fl = clamp(flame + spark * 0.5);
  const flick = 1 + 0.04 * Math.sin(x + flame * 37) * fl;
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: 380, height: 780, transformOrigin: '50% 100%', transform: `translate(-50%, -100%) rotate(${rot}deg) scale(${scale})` }}>
      {/* свечение огня */}
      <div style={{ position: 'absolute', left: 190 - 420, top: 470 - 420, width: 840, height: 840, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(255,214,140,.75), rgba(255,180,90,.28) 40%, rgba(255,170,90,0) 100%)', opacity: fl, mixBlendMode: 'screen' }} />
      <svg viewBox="0 0 380 780" width={380} height={780} style={{ position: 'absolute', filter: `brightness(${lerp(dim, 1.08, fl)})` }}>
        <defs>
          <linearGradient id="br" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#5a3d14" /><stop offset=".35" stopColor="#e2b45a" /><stop offset=".55" stopColor="#f6d98f" /><stop offset="1" stopColor="#5e4016" /></linearGradient>
          <radialGradient id="hood" cx=".5" cy=".75" r=".7"><stop offset="0" stopColor={`rgba(255,226,160,${0.25 + 0.7 * fl})`} /><stop offset=".6" stopColor="#8f7650" /><stop offset="1" stopColor="#3a2a14" /></radialGradient>
          <radialGradient id="fl" cx=".5" cy=".7" r=".6"><stop offset="0" stopColor="#ffffff" /><stop offset=".35" stopColor="#fff1cf" /><stop offset=".7" stopColor="#ffb34a" /><stop offset="1" stopColor="rgba(255,120,30,0)" /></radialGradient>
          <linearGradient id="gl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="rgba(255,255,255,.35)" /><stop offset=".25" stopColor="rgba(255,255,255,.06)" /><stop offset=".8" stopColor="rgba(255,255,255,.04)" /><stop offset="1" stopColor="rgba(255,255,255,.28)" /></linearGradient>
        </defs>
        <path d="M30 610 C 30 300, 350 300, 350 610 Z" fill="url(#hood)" stroke="#c9a25a" strokeWidth={6} />
        <path d="M52 600 C 60 360, 320 360, 328 600" fill="none" stroke="#f3d48e" strokeOpacity={0.35} strokeWidth={3} />
        <path d="M70 780 L310 780 L282 700 L98 700 Z" fill="url(#br)" />
        <rect x={60} y={768} width={260} height={12} rx={4} fill="#4a3210" />
        <ellipse cx={190} cy={640} rx={118} ry={72} fill="url(#br)" />
        <ellipse cx={190} cy={606} rx={86} ry={16} fill="#6b4a1a" />
        <rect x={146} y={548} width={88} height={60} rx={8} fill="url(#br)" />
        <g transform={`translate(190 ${540}) scale(${0.25 + 0.75 * fl * flick}) translate(-190 -540)`} opacity={fl}>
          <path d="M190 400 C 214 452, 226 492, 212 520 C 204 538, 176 538, 168 520 C 154 492, 166 452, 190 400 Z" fill="url(#fl)" />
          <path d="M190 470 C 198 490, 200 506, 194 518 C 190 524, 186 524, 184 518 C 180 506, 182 490, 190 470 Z" fill="#fff" opacity={0.9} />
        </g>
        <path d="M156 550 C 140 480, 132 430, 156 372 L 164 250 Q 190 232 216 250 L 224 372 C 248 430, 240 480, 224 550 Z" fill="url(#gl)" stroke="rgba(255,255,255,.4)" strokeWidth={2.5} />
      </svg>
    </div>
  );
};

// ============================================================================
export const Obrazec: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const [h] = useState(() => delayRender('fonts'));
  useEffect(() => { loadFonts().then(() => continueRender(h)); }, [h]);

  // склейка 1: план 1 уходит вверх-влево, план 2 въезжает снизу-справа (8 кадров), смаз по ходу
  const k1 = clamp(seg(t, T.c1, T.c1e));
  const k1e = k1 < 0.5 ? 2 * k1 * k1 : 1 - Math.pow(-2 * k1 + 2, 2) / 2;
  const slideBlur = 16 * sinBump(k1);

  return (
    <AbsoluteFill style={{ background: C.paper, overflow: 'hidden' }}>
      {t < T.c1e ? <Plan1 t={t} style={{ transform: `translate(${-k1e * 620}px, ${-k1e * 1100}px)`, filter: slideBlur ? `blur(${slideBlur}px)` : undefined }} /> : null}
      {t >= T.c1 && t < T.c2 ? <Plan2 t={t} style={{ transform: `translate(${(1 - k1e) * 620}px, ${(1 - k1e) * 1100}px)`, filter: t < T.c1e && slideBlur ? `blur(${slideBlur}px)` : undefined }} /> : null}
      {t >= T.c2 && t < T.c3 ? <Plan3 t={t} /> : null}
      {t >= T.c3 ? <Plan4 t={t} /> : null}
      {t >= T.shut0 ? <Curtain t={t} /> : null}
    </AbsoluteFill>
  );
};

// ---------- план 1 «Рукопись» ----------
const Plan1: React.FC<{ t: number; style?: React.CSSProperties }> = ({ t, style }) => {
  const sIn = A(t, T.sheetIn, 0.34);
  // штамп: въехал в угол к 0,3 с и стоит; поднялся и полетел к листу; удар; ушёл обратно за край
  // в покое штамп стоит внутри окна справа сверху (s 0,56), к удару вырастает до s 1 (ближе к нам) — снаружи окна предметов нет
  const rest = { x: 720, y: 588, rot: 12, s: 0.56 };
  const hit = { x: 480, y: 1030, rot: -6 };
  let sx = rest.x, sy = rest.y, srot = rest.rot, lift = 0, squash = 1, ss = rest.s;
  const inK = A(t, 0, 0.32);
  sx = lerp(1250, rest.x, inK); sy = lerp(150, rest.y, inK); lift = 1 - inK;
  if (t >= T.stampUp && t < T.hitM) {
    const tr = seg(t, T.stampUp, T.hitM - 0.08);
    const e = tr < 0.5 ? 2 * tr * tr : 1 - Math.pow(-2 * tr + 2, 2) / 2;
    sx = lerp(rest.x, hit.x, e); sy = lerp(rest.y, hit.y, e); srot = lerp(rest.rot, hit.rot, e); ss = lerp(rest.s, 1, e);
    const fall = fallEase(seg(t, T.hitM - 0.2, T.hitM));
    lift = Math.min(seg(t, T.stampUp, T.stampUp + 0.14), 1) * (1 - fall);
  } else if (t >= T.hitM && t < T.stampOut) {
    sx = hit.x; sy = hit.y; srot = hit.rot; lift = 0; ss = 1;
    squash = 1 - 0.05 * sinBump(seg(t, T.hitM, T.hitM + 0.1));
  } else if (t >= T.stampOut) {
    const o = A(t, T.stampOut, 0.42); ss = 1;
    lift = Math.min(1, seg(t, T.stampOut, T.stampOut + 0.12));
    sx = lerp(hit.x, 1400, o); sy = lerp(hit.y, -200, o); srot = lerp(hit.rot, 24, o);
  }
  const shake = t >= T.hitM ? Math.exp(-(t - T.hitM) * 22) * Math.sin((t - T.hitM) * 90) * 5 : 0; // лист вздрогнул от удара
  const words = ['Այս', 'պիեսն…'];
  return (
    <AbsoluteFill style={style}>
      <PaperBg />
      <Index t={t} />
      <Pill k={A(t, T.pillM, 0.22)} text="Մոսկվա" x={150} y={398} />
      <div style={{ position: 'absolute', left: 150, top: 470, fontFamily: 'KArmSerif', fontWeight: 600, fontSize: 74, color: C.ink, whiteSpace: 'nowrap' }}>
        {words.map((w, i) => <React.Fragment key={i}><BlurWord k={A(t, T.headM + i * 0.22, 0.2)}>{w}</BlurWord>{' '}</React.Fragment>)}
      </div>
      <div style={{ position: 'absolute', inset: 0, transform: `translate(${shake * 0.4}px, ${shake}px)` }}>
        <Manuscript t={t} x={480} y={lerp(1500, 915, sIn)} rot={lerp(6, -2.5, sIn)} lift={1 - sIn} write={seg(t, 0.28, 0.95)} />
        <Imprint k={t >= T.hitM ? t - T.hitM : 0} x={hit.x} y={hit.y - 84} rot={hit.rot} size={70} text="ԱՐԳԵԼԵՑԻՆ" />
      </div>
      <StampObj x={sx} y={sy} rot={srot} lift={lift} squash={squash} s={ss} />
      <Finish />
    </AbsoluteFill>
  );
};

// ---------- план 2 «Афиша на красном» ----------
const Plan2: React.FC<{ t: number; style?: React.CSSProperties }> = ({ t, style }) => {
  const hit = { x: 520, y: 1000, rot: 7 };
  let sx = 760, sy = -320, srot = 18, lift = 1, squash = 1;
  if (t >= T.stampInP && t < T.hitP) {
    const tr = seg(t, T.stampInP, T.hitP - 0.07);
    const e = 1 - Math.pow(1 - tr, 3);
    sx = lerp(820, hit.x, e); sy = lerp(-260, hit.y, e); srot = lerp(22, hit.rot, e);
    lift = 1 - fallEase(seg(t, T.hitP - 0.2, T.hitP));
  } else if (t >= T.hitP && t < T.stampOutP) {
    sx = hit.x; sy = hit.y; srot = hit.rot; lift = 0; squash = 1 - 0.06 * sinBump(seg(t, T.hitP, T.hitP + 0.11));
  } else if (t >= T.stampOutP) {
    const o = A(t, T.stampOutP, 0.4);
    lift = Math.min(1, seg(t, T.stampOutP, T.stampOutP + 0.12));
    sx = lerp(hit.x, 900, o); sy = lerp(hit.y, -480, o); srot = lerp(hit.rot, -10, o);
  }
  const shake = t >= T.hitP ? Math.exp(-(t - T.hitP) * 18) * Math.sin((t - T.hitP) * 80) * 8 : 0;
  const big = A(t, T.bigWord, 0.5);
  return (
    <AbsoluteFill style={style}>
      <PaperBg circles={false} />
      {/* косые мягкие тени колоннады (свет из окна театра) */}
      <AbsoluteFill style={WIN_MASK}>
        <AbsoluteFill style={{ backgroundImage: 'repeating-linear-gradient(118deg, rgba(60,35,15,0) 0px, rgba(60,35,15,0) 150px, rgba(60,35,15,.12) 210px, rgba(60,35,15,.12) 270px, rgba(60,35,15,0) 330px)', filter: 'blur(18px)' }} />
      </AbsoluteFill>
      <svg width={1080} height={1920} style={{ position: 'absolute' }}>
        <rect x={150} y={392} width={700} height={842} rx={350} fill="none" stroke="rgba(29,23,20,.13)" strokeWidth={2} />
        <line x1={130} x2={870} y1={900} y2={900} stroke="rgba(29,23,20,.18)" strokeWidth={2} />
        <line x1={130} x2={870} y1={910} y2={910} stroke="rgba(29,23,20,.12)" strokeWidth={2} />
      </svg>
      <Index t={t} />
      <div style={{ position: 'absolute', inset: 0, transform: `translate(${shake * 0.3}px, ${shake}px)` }}>
        {/* красный прямоугольник с тонкой двойной рамкой */}
        <div style={{ position: 'absolute', left: 330, top: 540, width: 470, height: 640, background: `linear-gradient(160deg, #db6548 0%, ${C.accent} 55%, #a8301e 100%)`, boxShadow: shadowAt(0.1) }}>
          <div style={{ position: 'absolute', inset: 14, border: '2px solid rgba(251,245,233,.75)' }} />
          <div style={{ position: 'absolute', inset: -16, border: '1.5px solid rgba(29,23,20,.35)' }} />
        </div>
        <Poster x={480} y={895} rot={-2} lift={0.05} city="Պետերբուրգ" />
        <Imprint k={t >= T.hitP ? t - T.hitP : 0} x={hit.x - 30} y={hit.y - 86} rot={hit.rot} size={74} text="ԱՐԳԵԼԵՑԻՆ" />
      </div>
      <StampObj x={sx} y={sy} rot={srot} lift={lift} squash={squash} />
      <Pill k={A(t, T.pillP, 0.22)} text="Պետերբուրգ" x={150} y={432} />
      {/* большое слово спереди (Z+1): сильно размыто, въезжает справа и встаёт поверх низа афиши; живёт только в окне */}
      <AbsoluteFill style={WIN_MASK}>
        <div style={{ position: 'absolute', left: lerp(1100, 130, big), top: 1060, fontFamily: 'KArmBlack', fontSize: 230, lineHeight: 1, color: C.accent, opacity: 0.8 * clamp(big * 3), filter: 'blur(8px)', whiteSpace: 'nowrap' }}>Պետերբուրգ</div>
      </AbsoluteFill>
      <Finish />
    </AbsoluteFill>
  );
};

// ---------- план 3 «Фонарь рампы» (тьма) ----------
const Plan3: React.FC<{ t: number }> = ({ t }) => {
  const tilt = A(t, T.c2, T.tiltE - T.c2);
  const spark = t >= T.spark ? Math.exp(-(t - T.spark) * 9) : 0;
  const flame = A(t, T.flame, 0.3);
  const glow = flame;
  const num = t < T.isk + 0.04 ? '' : t < T.isk + 0.22 ? String(1000 + Math.floor(hash(Math.floor(t * 30)) * 8999)) : '1827';
  const yk = A(t, T.yWord, 0.32);
  return (
    <AbsoluteFill style={{ background: '#16111a' }}>
      <AbsoluteFill style={{ background: 'radial-gradient(80% 60% at 40% 45%, #2a2128 0%, #16111a 60%, #0d0a10 100%)' }} />
      {/* чертёж: план крепости 1827, негатив, едва виден; под огнём проступает */}
      <AbsoluteFill style={{ ...WIN_MASK, mixBlendMode: 'screen' }}>
        <Img src={staticFile('plan1827.png')} style={{ position: 'absolute', left: 0, top: 250, width: 1000, filter: 'grayscale(1) invert(1) contrast(1.4) brightness(1.1)', mixBlendMode: 'screen', opacity: 0.13 }} />
        <Img src={staticFile('plan1827.png')} style={{ position: 'absolute', left: 0, top: 250, width: 1000, filter: 'sepia(1) saturate(2.2) hue-rotate(-12deg) invert(1) contrast(1.5) brightness(1.15)', mixBlendMode: 'screen', opacity: 0.34 * glow,
          WebkitMaskImage: 'radial-gradient(520px 460px at 320px 420px, #000 0%, rgba(0,0,0,.4) 55%, rgba(0,0,0,0) 100%)' }} />
      </AbsoluteFill>
      <Index t={t} dark />
      <Lamp x={318} y={1225} rot={lerp(-35, 0, tilt)} scale={lerp(1.42, 1.32, tilt)} flame={flame} spark={spark} dim={0.55} />
      {/* типографский стек справа */}
      <div style={{ position: 'absolute', right: 1080 - 880, top: 470, width: 400, textAlign: 'right' }}>
        <div style={{ fontFamily: 'KSerif', fontSize: 40, color: 'rgba(251,245,233,.7)', letterSpacing: '0.28em', fontVariantNumeric: 'tabular-nums', height: 50 }}>{num}</div>
        <div style={{ marginTop: 10, fontFamily: 'KArmBlack', fontSize: 128, lineHeight: 1, color: C.cream, opacity: clamp((t - T.isk) * 10), filter: `blur(${(1 - A(t, T.isk, 0.14)) * 12}px)`, letterSpacing: '0.04em' }}>ԻՍԿ</div>
        <div style={{ marginTop: 6, height: 230, overflow: 'hidden', position: 'relative' }}>
          <div style={{ position: 'absolute', right: 0, top: 0, transformOrigin: '100% 0', transform: `translateY(${(1 - yk) * 230}px) scale(0.43, 1)`, fontFamily: 'KArmBlack', fontSize: 196, lineHeight: 1.1, whiteSpace: 'nowrap', background: GOLD, WebkitBackgroundClip: 'text', color: 'transparent', filter: 'drop-shadow(0 6px 18px rgba(255,170,80,.35))' }}>ԵՐԵՎԱՆ</div>
        </div>
        <div style={{ marginTop: 18, fontFamily: 'KArmMed', fontSize: 28, color: 'rgba(251,245,233,.75)', opacity: A(t, T.caption, 0.25), letterSpacing: '0.04em' }}>Երևանի բերդ · 1827</div>
      </div>
      <Finish dark />
    </AbsoluteFill>
  );
};

// ---------- план 4 «Сыграли» ----------
const Plan4: React.FC<{ t: number }> = ({ t }) => {
  const light = A(t, T.light, 0.4);
  const pk = A(t, T.pill4, 0.3);
  const rise = A(t, T.open0, 0.5);
  const c1 = A(t, T.call1, 0.24), c2 = A(t, T.call2, 0.24);
  const typed = (s: string, k: number) => Array.from(s).slice(0, Math.round(Array.from(s).length * k)).join('');
  const l1 = clamp((t - T.call1 - 0.14) / 0.3), l2 = clamp((t - T.call2 - 0.14) / 0.3);
  return (
    <AbsoluteFill>
      <PaperBg warm={light} circles={false} />
      {/* четырёхлучевая звезда-водяной знак за афишей */}
      <svg width={1080} height={1920} style={{ position: 'absolute', opacity: 0.08 }}>
        <path d={`M${CX} 520 Q ${CX + 34} ${816}, ${CX + 340} 850 Q ${CX + 34} 884, ${CX} 1180 Q ${CX - 34} 884, ${CX - 340} 850 Q ${CX - 34} 816, ${CX} 520 Z`} fill={C.ink} />
      </svg>
      <Index t={t} />
      <div style={{ filter: `brightness(${lerp(0.75, 1, light)})` }}>
        <Poster x={500} y={lerp(870, 850, rise)} rot={-1} lift={0.05} city="Երևան" w={500} h={640} />
      </div>
      <Pill k={pk} text="ԽԱՂԱՑԻՆ" x={CX} y={404} from="center" gold size={52} />
      {/* Г-выноски: точка на афише → линия → подпись печатается */}
      <svg width={1080} height={1920} style={{ position: 'absolute' }}>
        <g opacity={c1 > 0 ? 1 : 0}>
          <circle cx={700} cy={640} r={8 * c1} fill={C.ink} />
          <path d="M700 640 L700 560 L868 560" fill="none" stroke={C.ink} strokeWidth={3} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - clamp((t - T.call1) / 0.2)} />
        </g>
        <g opacity={c2 > 0 ? 1 : 0}>
          <circle cx={300} cy={1080} r={8 * c2} fill={C.accent} />
          <path d="M300 1080 L300 1226 L132 1226" fill="none" stroke={C.accent} strokeWidth={3} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - clamp((t - T.call2) / 0.2)} />
        </g>
      </svg>
      <div style={{ position: 'absolute', right: 1080 - 868, top: 506, fontFamily: 'KArmMed', fontSize: 36, color: C.ink, whiteSpace: 'nowrap' }}>{typed('1827, դեկտեմբեր', l1)}</div>
      <div style={{ position: 'absolute', left: 132, top: 1180, fontFamily: 'KArmMed', fontSize: 36, color: C.accent, whiteSpace: 'nowrap' }}>{typed('Սարդարի պալատ', l2)}</div>
      <Finish />
    </AbsoluteFill>
  );
};

// ---------- занавес: половины сходятся с боков поверх тьмы и раскрываются на «խաղացին» ----------
const Curtain: React.FC<{ t: number }> = ({ t }) => {
  const shut = A(t, T.shut0, T.c3 - T.shut0 - 0.01);
  const open = t >= T.open0 ? A(t, T.open0, T.open1 - T.open0) : 0;
  // половины 560 px (в середине нахлёст 40 px); раскрываясь, собираются в складки и уходят за край целиком — снаружи окна потом только бумага
  const halfW = 560;
  const w = lerp(halfW, 300, open);
  const light = A(t, T.light, 0.4);
  const leftX = open > 0 ? lerp(0, -w - 90, open) : lerp(-halfW - 90, 0, shut);
  const rightX = open > 0 ? lerp(1080 - w, 1080 + 90, open) : lerp(1080 + 90, 1080 - halfW, shut);
  if (open >= 0.999) return null;
  return (
    <>
      <Velvet style={{ left: leftX, top: -20, width: w, height: 1960, boxShadow: '24px 0 50px rgba(20,5,5,.45)' }} fold={86 * w / halfW} light={light} />
      <Velvet style={{ left: rightX, top: -20, width: w, height: 1960, boxShadow: '-24px 0 50px rgba(20,5,5,.45)' }} fold={86 * w / halfW} light={light} />
      {/* ламбрекен сверху — опускается с занавесом и уходит вверх вместе с ним */}
      <Velvet style={{ left: -20, top: lerp(-300, -60, shut) - 260 * open, width: 1120, height: 230, boxShadow: '0 18px 40px rgba(20,5,5,.45)' }} fold={120} light={light} />
    </>
  );
};
