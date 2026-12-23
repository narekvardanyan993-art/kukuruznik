// Проба «живые съёмки»: первые 7 секунд. Огонь съёмочный (Mixkit, Free License), зал — гравюра Гагарина 1847; кодом только текст и свет.
import React, { useEffect, useState } from 'react';
import { AbsoluteFill, Composition, Img, OffthreadVideo, Sequence, continueRender, delayRender, registerRoot, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { clamp, crit, lerp, loadFonts, seg, smoother } from '../../karta/hook/common';
const F = { fontFamily: 'KArmBlack, KSerif', fontWeight: 900, whiteSpace: 'nowrap', lineHeight: 1, position: 'absolute', left: 500 } as React.CSSProperties;
const SH = '0 3px 3px rgba(0,0,0,.6), 0 10px 26px rgba(0,0,0,.75), 0 0 60px rgba(0,0,0,.5)';
const Word: React.FC<{ k: number; y: number; size: number; color?: string; gold?: boolean; children: React.ReactNode }> = ({ k, y, size, color = '#fff6e4', gold, children }) => k <= 0 ? null : (
  <div style={{ ...F, top: y, fontSize: size, transform: `translate(-50%, ${(1 - k) * 30}px)`, opacity: clamp(k * 2.2), color, textShadow: gold ? undefined : SH, filter: gold ? 'drop-shadow(0 8px 16px rgba(0,0,0,.7))' : undefined }}>
    {gold ? <span style={{ background: 'linear-gradient(180deg,#fff4d6 0%,#ffd58a 48%,#e39a3c 100%)', WebkitBackgroundClip: 'text', color: 'transparent', paddingBottom: 14, display: 'inline-block' }}>{children}</span> : children}
  </div>);
const Clip: React.FC<{ src: string; w: number; x: number; y: number; mask: string; filter?: string; blend?: any; op?: number }> = ({ src, w, x, y, mask, filter, blend, op = 1 }) => (
  <AbsoluteFill style={{ WebkitMaskImage: mask, mixBlendMode: blend, opacity: op }}><OffthreadVideo muted src={staticFile(src)} style={{ position: 'absolute', width: w, height: (w * 9) / 16, left: x - w / 2, top: y - (w * 9) / 32, maxWidth: 'none', filter }} /></AbsoluteFill>);
const M = "linear-gradient(180deg, transparent 58px, rgba(0,0,0,.5) 160px, #000 330px, #000 1080px, rgba(0,0,0,.4) 1300px, transparent 1460px)";
export const T = { b: 2.1, c: 4.02, d: 5.62 };
const V2: React.FC = () => {
  const { fps } = useVideoConfig(), f = useCurrentFrame(), t = f / fps, fr = (s: number) => Math.round(s * fps);
  const [h] = useState(() => delayRender('fonts')); useEffect(() => { loadFonts().then(() => continueRender(h)); }, [h]);
  const k = (at: number, d = 0.3) => crit(t - at, d);
  const lit = smoother(seg(t, T.d - 0.02, T.d + 0.75)), R = lerp(120, 980, lit);
  const fl = 0.93 + 0.05 * Math.sin(t * 11) + 0.03 * Math.sin(t * 17.3);
  return (
    <AbsoluteFill style={{ background: '#070504' }}>
      <Sequence durationInFrames={fr(T.b)} layout="none"><Clip src="kniga.mp4" w={2640} x={430} y={770} mask={M} /></Sequence>
      <Sequence from={fr(T.b)} durationInFrames={fr(T.c) - fr(T.b)} layout="none"><Clip src="pepel.mp4" w={2500} x={640} y={760} mask={M} filter="brightness(1.02) contrast(1.12) sepia(.25) saturate(1.7)" /></Sequence>
      <Sequence from={fr(T.c)} durationInFrames={fr(T.d) - fr(T.c)} layout="none"><Clip src="svechi.mp4" w={1720} x={500} y={760} mask="linear-gradient(180deg, transparent 290px, #000 420px, #000 1080px, transparent 1230px)" filter="contrast(1.05)" /></Sequence>
      {t < T.c ? <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(7,5,4,0) 640px, rgba(7,5,4,.25) 800px, rgba(7,5,4,.62) 960px, rgba(7,5,4,.7) 1120px, rgba(7,5,4,.4) 1300px, rgba(7,5,4,0) 1420px)' }} /> : null}
      {t < T.b ? <><Word k={k(0.6)} y={950} size={112}>ԱՐԳԵԼԵՑԻՆ</Word><Word k={k(1.15)} y={1090} size={68} color="#ffb65c">Մոսկվայում</Word></> : null}
      {t >= T.b && t < T.c ? <><Word k={k(2.4)} y={950} size={112}>ԱՐԳԵԼԵՑԻՆ</Word><Word k={k(3.08)} y={1090} size={68} color="#ffb65c">Պետերբուրգում</Word></> : null}
      {t >= T.c && t < T.d ? <Word k={k(4.55)} y={1080} size={86}>Իսկ Երևանում…</Word> : null}
      {t >= T.d ? <>
        {/* зал проступает от свечей снизу */}
        <AbsoluteFill style={{ WebkitMaskImage: `radial-gradient(${R}px ${R}px at 500px 1080px, #000 35%, rgba(0,0,0,.55) 70%, transparent 100%)` }}>
          <div style={{ position: 'absolute', left: 90, top: 440, width: 820, height: 654, WebkitMaskImage: 'linear-gradient(90deg, transparent, #000 9%, #000 91%, transparent), linear-gradient(180deg, transparent, #000 12%, #000 84%, transparent)', WebkitMaskComposite: 'source-in' } as any}>
            <Img src={staticFile('hall.jpg')} style={{ width: 820, height: 654, filter: `sepia(.55) saturate(1.35) contrast(1.08) brightness(${1.2 * fl})` }} />
            <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(90% 80% at 50% 105%, rgba(255,170,70,.42), rgba(255,150,50,.05) 70%)', mixBlendMode: 'screen' }} />
          </div>
        </AbsoluteFill>
        <Sequence from={fr(T.d)} layout="none"><AbsoluteFill><Clip src="svechi2.mp4" w={1300} x={440} y={1130} blend="screen" mask="linear-gradient(180deg, transparent 940px, #000 1060px, #000 1250px, transparent 1420px)" /></AbsoluteFill></Sequence>
        <Word k={k(5.7, 0.4)} y={318} size={128} gold>ԽԱՂԱՑԻՆ</Word>
      </> : null}
      <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'screen', opacity: 0.05 }} />
    </AbsoluteFill>);
};
// Проба 3 «чернила»: титул 1833 года, чернила (Mixkit, Free License), гравюра зала; фон собирает bg.py, здесь только слова
const V3: React.FC = () => {
  const { fps } = useVideoConfig(), t = useCurrentFrame() / fps;
  const [h] = useState(() => delayRender('fonts')); useEffect(() => { loadFonts().then(() => continueRender(h)); }, [h]);
  const k = (at: number, d = 0.28) => crit(t - at, d);
  const W2: React.FC<{ a: number; y: number; s: number; c?: string; out?: number; children: React.ReactNode }> = ({ a, y, s, c = '#fff8e8', out = 99, children }) => { const q = k(a), o = 1 - seg(t, out, out + 0.12); return q <= 0 || o <= 0 ? null : <div style={{ ...F, top: y, fontSize: s, color: c, opacity: clamp(q * 2.4) * o, transform: `translate(-50%, ${(1 - q) * 26}px)` }}>{children}</div>; };
  const y3 = k(4.8);
  return (
    <AbsoluteFill style={{ background: '#f6ecd6' }}>
      <OffthreadVideo muted src={staticFile('bg.mp4')} style={{ width: 1080, height: 1920 }} />
      {t < 2.42 ? <><W2 a={0.86} y={664} s={112}>ԱՐԳԵԼԵՑԻՆ</W2><W2 a={1.36} y={806} s={70} c="#ffcf7a">Մոսկվայում</W2></> : <><W2 a={2.86} y={664} s={106} out={4.5}>ԱՐԳԵԼԵՑԻՆ</W2><W2 a={3.42} y={800} s={64} c="#ffcf7a" out={4.5}>Պետերբուրգում</W2></>}
      {y3 > 0 && t < 5.62 ? <div style={{ ...F, top: 1010, fontSize: 84, padding: '20px 40px 30px', borderRadius: 22, background: '#c8412b', color: '#fff8e8', opacity: clamp(y3 * 2.4), transform: `translate(-50%, ${(1 - y3) * 26}px)`, boxShadow: '0 14px 30px rgba(80,40,10,.28)' }}>Իսկ Երևանում…</div> : null}
      <W2 a={5.86} y={306} s={136} c="#c8412b">ԽԱՂԱՑԻՆ</W2>
    </AbsoluteFill>);
};
registerRoot(() => <><Composition id="v2" component={V2} width={1080} height={1920} fps={60} durationInFrames={456} /><Composition id="v3" component={V3} width={1080} height={1920} fps={60} durationInFrames={456} /></>);
