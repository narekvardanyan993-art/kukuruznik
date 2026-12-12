// B8 (12.12): демо вида — 5,6 с, 60 к/с, 1080×1920. Одна и та же сцена для всех 4 видов: фото в рамке с тенью, медленный зум
// с параллаксом, плашка «год · место», субтитры, пометка (обвод), переход, второе фото с пометкой (стрелка/указатель), звуки на
// каждом появлении, исчезновении и движении. Фото — свободные (Кукурузник, Karen Demirchyan Museum / Wikimedia Commons, CC BY-SA 4.0);
// фото не дорисовываются — только кадр, масштаб, сдвиг, цвет.
// Рендер: npx remotion render src/index.ts look-B ../../report/b8/look-B.mp4   (композиции look-A…look-D — в Root.tsx)
import React from 'react';
import { AbsoluteFill, Audio, Img, Sequence, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { useKitFonts, SERIF, SANS } from '../core';
import { LookSpec, appleSpring, cssShadow, camEase } from './spec';

export const LOOK_FPS = 60;
export const LOOK_SEC = 5.6;

type Shot = { src: string; w: number; h: number; u: number; v: number; mark: [number, number]; markR?: number };
export const SHOT1: Shot = { src: 'kukuruznik/gallery-source/hillview.jpg', w: 2178, h: 3186, u: 0.56, v: 0.42, mark: [0.59, 0.365], markR: 95 };
export const SHOT2: Shot = { src: 'kukuruznik/gallery-source/sculpture.jpg', w: 2162, h: 3228, u: 0.52, v: 0.40, mark: [0.55, 0.20] };
export const TXT = { year: '1979', place: 'Երիտասարդական պալատ', sub1: 'Կուկուռուզնիկը հիշո՞ւմ ես', key1: 'հիշո՞ւմ',
  mark1: 'Պտտվող հարկ', sub2: 'Սովետի առաջին դիսկոտեկը', key2: 'դիսկոտեկը', mark2: 'Քանդակ' };
export const T = { plateIn: 0.35, plateOut: 2.30, subIn: 0.70, subOut: 2.42, markIn: 1.20, markOut: 2.38, trans: 2.62, mark2In: 3.55, sub2In: 3.80, out2: 5.05 };

const font = (k: 'serif' | 'sans') => (k === 'serif' ? SERIF : SANS);

// появление пружиной (размытие + масштаб 0,96→1 + подъём) и исчезновение быстрее (exitK)
const useAppear = (L: LookSpec, at: number, out?: number) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pin = appleSpring(f - Math.round(at * fps), fps, L.spring);
  const pout = out === undefined ? 0 : appleSpring(f - Math.round(out * fps), fps, L.spring, L.exitK);
  const p = Math.max(0, pin - pout);
  const e = L.enter;
  const s = e.scale + (1 - e.scale) * p;
  return { p, style: { opacity: p, transform: `translateY(${(1 - pin) * e.dy - pout * e.dy * 0.5}px) scale(${s})`, filter: `blur(${(1 - p) * e.blur}px)` } as React.CSSProperties };
};

// геометрия фото внутри карточки: cover + зум; возвращает масштаб и сдвиг
const photoGeom = (sh: Shot, cw: number, ch: number, zoom: number, du = 0, dv = 0) => {
  const s = Math.max(cw / sh.w, ch / sh.h) * zoom;
  const pw = sh.w * s, ph = sh.h * s;
  let x = cw / 2 - (sh.u + du) * pw, y = ch / 2 - (sh.v + dv) * ph;
  x = Math.min(0, Math.max(cw - pw, x)); y = Math.min(0, Math.max(ch - ph, y));
  return { s, x, y };
};
const grade = (L: LookSpec) => `saturate(${L.card.grade.sat}) brightness(${L.card.grade.bright}) ${L.card.grade.warm > 0 ? `sepia(${L.card.grade.warm})` : `hue-rotate(${L.card.grade.warm * 60}deg)`}`;

// фон: размытое то же фото / стена музея со светом сверху / чернота с пятном света
const Background: React.FC<{ L: LookSpec; sh: Shot; k: number }> = ({ L, sh, k }) => {
  const [lx, ly, ls] = L.bg.light;
  const light = `radial-gradient(ellipse 90% 60% at ${lx * 100}% ${ly * 100}%, rgba(255,240,215,${ls * 0.35}), rgba(0,0,0,0) 70%)`;
  if (L.bg.mode === 'wall') {
    const [r, g, b] = L.bg.color!;
    return <AbsoluteFill style={{ background: `rgb(${r},${g},${b})` }}>
      <AbsoluteFill style={{ background: `radial-gradient(ellipse 80% 55% at 50% -5%, rgba(255,255,255,${ls}), rgba(255,255,255,0) 70%)` }} />
      <AbsoluteFill style={{ background: 'radial-gradient(ellipse 120% 90% at 50% 40%, rgba(0,0,0,0) 55%, rgba(40,30,20,0.22) 100%)' }} />
    </AbsoluteFill>;
  }
  if (L.bg.mode === 'dark') {
    const [r, g, b] = L.bg.color!;
    return <AbsoluteFill style={{ background: `rgb(${r},${g},${b})` }}>
      <AbsoluteFill style={{ background: `radial-gradient(ellipse 70% 45% at ${lx * 100}% ${ly * 100}%, rgba(150,190,210,${ls * 0.18}), rgba(0,0,0,0) 70%)` }} />
    </AbsoluteFill>;
  }
  const g = photoGeom(sh, 1080, 1920, 1.25 + 0.05 * k, -0.02 * L.zoom.parallax * k, 0);
  const [r, gg, b] = L.bg.tint!;
  return <AbsoluteFill style={{ background: `rgb(${r},${gg},${b})`, overflow: 'hidden' }}>
    <Img src={staticFile(sh.src)} style={{ position: 'absolute', width: sh.w, height: sh.h, transformOrigin: '0 0', transform: `translate(${g.x}px,${g.y}px) scale(${g.s})`,
      filter: `blur(46px) brightness(${L.bg.dark}) saturate(0.8)` }} />
    <AbsoluteFill style={{ background: light, mixBlendMode: 'screen' }} />
    <AbsoluteFill style={{ background: 'radial-gradient(ellipse 110% 80% at 50% 45%, rgba(0,0,0,0) 45%, rgba(0,0,0,0.55) 100%)' }} />
  </AbsoluteFill>;
};

// фото в рамке с тенью — рамка и тень остаются и во время зума
const PhotoCard: React.FC<{ L: LookSpec; sh: Shot; k: number; style?: React.CSSProperties; children?: React.ReactNode }> = ({ L, sh, k, style, children }) => {
  const c = L.card, mat = c.mat ?? 0;
  const iw = c.w - mat * 2, ih = c.h - mat * 2;
  const g = photoGeom(sh, iw, ih, L.zoom.a + (L.zoom.b - L.zoom.a) * camEase(k), 0.015 * L.zoom.parallax * (k - 0.5), -0.01 * L.zoom.parallax * (k - 0.5));
  const spot = L.bg.mode === 'dark' ? <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(ellipse 75% 60% at 50% 38%, rgba(0,0,0,0) 35%, rgba(4,6,9,0.78) 100%)' }} /> : null;
  return (
    <div style={{ position: 'absolute', left: c.x, top: c.y, width: c.w, height: c.h, borderRadius: c.radius, background: mat ? '#FBFAF7' : '#000',
      boxShadow: cssShadow(L.shadow, L.bg.mode === 'wall' ? '40,30,20' : '0,0,0'), ...style }}>
      <div style={{ position: 'absolute', left: mat, top: mat, width: iw, height: ih, overflow: 'hidden', borderRadius: Math.max(0, c.radius - mat) }}>
        <Img src={staticFile(sh.src)} style={{ position: 'absolute', left: 0, top: 0, width: sh.w, height: sh.h, transformOrigin: '0 0',
          transform: `translate(${g.x}px, ${g.y}px) scale(${g.s})`, filter: grade(L), willChange: 'transform' }} />
        {spot}
        {L.scrim > 0 && <div style={{ position: 'absolute', inset: 0, background: `linear-gradient(180deg, rgba(0,0,0,0) 55%, rgba(0,0,0,${L.scrim}) 100%)` }} />}
        {children}
      </div>
      <div style={{ position: 'absolute', inset: 0, borderRadius: c.radius, boxShadow: `inset 0 0 0 1px ${c.border}`, pointerEvents: 'none' }} />
    </div>
  );
};
// точка фото (u, v) → координаты внутри карточки
const inCard = (L: LookSpec, sh: Shot, k: number, u: number, v: number): [number, number] => {
  const c = L.card, mat = c.mat ?? 0;
  const g = photoGeom(sh, c.w - mat * 2, c.h - mat * 2, L.zoom.a + (L.zoom.b - L.zoom.a) * camEase(k), 0.015 * L.zoom.parallax * (k - 0.5), -0.01 * L.zoom.parallax * (k - 0.5));
  return [g.x + u * sh.w * g.s, g.y + v * sh.h * g.s];
};

// плашка «год · место»
const Plate: React.FC<{ L: LookSpec }> = ({ L }) => {
  const a = useAppear(L, T.plateIn, T.plateOut);
  const c = L.card;
  const yearF = font(L.plateFont);
  if (L.plate === 'hairline') return (
    <div style={{ position: 'absolute', left: c.x + 44, top: c.y + c.h - 150, display: 'flex', alignItems: 'center', gap: 26, padding: '20px 30px',
      border: `1px solid ${L.muted}`, ...a.style }}>
      <span style={{ fontFamily: yearF, fontWeight: 300, fontSize: 64, color: L.accent, lineHeight: 1 }}>{TXT.year}</span>
      <span style={{ width: 1, height: 52, background: L.muted }} />
      <span style={{ fontFamily: SANS, fontWeight: 500, fontSize: 32, color: L.ink, letterSpacing: 1.5 }}>{TXT.place}</span>
    </div>);
  if (L.plate === 'glass') return (
    <div style={{ position: 'absolute', left: c.x + 36, top: c.y + c.h - 140, display: 'flex', alignItems: 'center', gap: 22, padding: '18px 34px 18px 20px',
      borderRadius: 999, background: 'rgba(255,255,255,0.16)', backdropFilter: 'blur(24px) saturate(1.4)', boxShadow: `inset 0 0 0 1px rgba(255,255,255,0.35), ${cssShadow(L.shadow)}`, ...a.style }}>
      <span style={{ fontFamily: SANS, fontWeight: 700, fontSize: 40, color: '#0E1116', background: '#fff', borderRadius: 999, padding: '8px 20px' }}>{TXT.year}</span>
      <span style={{ fontFamily: SANS, fontWeight: 500, fontSize: 34, color: L.ink }}>{TXT.place}</span>
    </div>);
  if (L.plate === 'label') return (
    <div style={{ position: 'absolute', left: c.x, top: c.y + c.h + 34, width: 520, padding: '22px 28px', background: '#FFFFFF',
      boxShadow: cssShadow([[0, 1, 2, 0.12], [0, 8, 20, 0.10]], '40,30,20'), ...a.style }}>
      <div style={{ fontFamily: SERIF, fontWeight: 600, fontSize: 46, color: L.ink, lineHeight: 1 }}>{TXT.year}</div>
      <div style={{ height: 1, background: 'rgba(0,0,0,0.15)', margin: '14px 0' }} />
      <div style={{ fontFamily: SANS, fontWeight: 500, fontSize: 28, color: L.muted }}>{TXT.place}</div>
    </div>);
  // caps: без коробки — крупный год, холодная линия, место капителью с разрядкой
  return (
    <div style={{ position: 'absolute', left: c.x + 56, top: c.y + c.h - 230, ...a.style }}>
      <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 96, letterSpacing: 6, color: L.ink, lineHeight: 1 }}>{TXT.year}</div>
      <div style={{ width: 260 * a.p, height: 2, background: L.accent, margin: '18px 0 16px' }} />
      <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 26, letterSpacing: 6, color: L.muted, textTransform: 'uppercase' }}>{TXT.place}</div>
    </div>);
};

// субтитры: по словам, ключевое слово — акцентом
const Sub: React.FC<{ L: LookSpec; text: string; key1: string; at: number; out: number }> = ({ L, text, key1, at, out }) => {
  const words = text.split(' ');
  const c = L.card;
  const top = L.sub === 'wall' ? c.y + c.h + 210 : c.y + c.h + 40;
  const base: React.CSSProperties = { position: 'absolute', left: 60, right: 60, top, display: 'flex', flexWrap: 'wrap', justifyContent: L.sub === 'wall' ? 'flex-start' : 'center', gap: '0 16px',
    paddingLeft: L.sub === 'wall' ? c.x - 60 : 0 };
  return <div style={base}>{words.map((w, i) => <Word key={i} L={L} w={w} isKey={w === key1} at={at + i * 0.08} out={out} />)}</div>;
};
const Word: React.FC<{ L: LookSpec; w: string; isKey: boolean; at: number; out: number }> = ({ L, w, isKey, at, out }) => {
  const a = useAppear(L, at, out);
  const color = isKey ? L.accent : L.ink;
  const ff = L.sub === 'serif' || L.sub === 'wall' ? SERIF : SANS;
  const shadowTxt = L.bg.mode === 'wall' ? 'none' : '0 1px 2px rgba(0,0,0,0.35), 0 8px 28px rgba(0,0,0,0.45)';
  if (L.sub === 'pill') return <span style={{ ...a.style, fontFamily: SANS, fontWeight: 500, fontSize: 50, color, padding: '6px 16px', margin: '4px 0', borderRadius: 18,
    background: 'rgba(255,255,255,0.14)', backdropFilter: 'blur(20px)', boxShadow: 'inset 0 0 0 1px rgba(255,255,255,0.25)' }}>{w}</span>;
  return <span style={{ ...a.style, position: 'relative', fontFamily: ff, fontWeight: L.sub === 'underline' ? 500 : 400, fontSize: L.sub === 'wall' ? 48 : 56, color, textShadow: shadowTxt, lineHeight: 1.35 }}>
    {w}{isKey && L.sub === 'underline' && <span style={{ position: 'absolute', left: 0, bottom: 2, height: 2, width: `${a.p * 100}%`, background: L.accent }} />}
  </span>;
};

// пометка 1 (обвод) — на фото 1
const Mark1: React.FC<{ L: LookSpec; k: number }> = ({ L, k }) => {
  const a = useAppear(L, T.markIn, T.markOut);
  const [x, y] = inCard(L, SHOT1, k, SHOT1.mark[0], SHOT1.mark[1]);
  const r = (SHOT1.markR ?? 90);
  const lbl = <div style={{ position: 'absolute', ...(L.mark === 'dot' ? { right: 1080 - (x - 38) } : { left: x + r + 26 }), top: y - 26, fontFamily: SANS, fontWeight: 500, fontSize: 30, color: L.bg.mode === 'wall' ? '#fff' : L.ink, whiteSpace: 'nowrap',
    textShadow: '0 1px 2px rgba(0,0,0,0.5), 0 6px 20px rgba(0,0,0,0.5)' }}>{TXT.mark1}</div>;
  const wrap: React.CSSProperties = { position: 'absolute', inset: 0, ...a.style, transformOrigin: `${x}px ${y}px` };
  if (L.mark === 'circle') return <div style={wrap}><svg width="100%" height="100%" style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
    <circle cx={x} cy={y} r={r} fill="none" stroke={L.accent} strokeWidth={1.6} pathLength={1} strokeDasharray={`${a.p} 1`} style={{ filter: `drop-shadow(0 0 8px ${L.accent})` }} /></svg>{lbl}</div>;
  if (L.mark === 'focus') return <div style={wrap}><div style={{ position: 'absolute', left: x - r, top: y - r, width: r * 2, height: r * 2, borderRadius: 30, border: '2.5px solid #fff',
    boxShadow: '0 4px 18px rgba(0,0,0,0.35)' }} />{lbl}</div>;
  if (L.mark === 'dot') return <div style={wrap}>
    <div style={{ position: 'absolute', left: x - 22, top: y - 22, width: 44, height: 44, borderRadius: 999, background: L.accent, color: '#fff', fontFamily: SANS, fontWeight: 700, fontSize: 24,
      display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 2px 4px rgba(0,0,0,0.3), 0 10px 24px rgba(0,0,0,0.3)' }}>1</div>
    <div style={{ position: 'absolute', left: x - 22 - 16 * a.p, top: y - 22 - 16 * a.p, width: 44 + 32 * a.p, height: 44 + 32 * a.p, borderRadius: 999, border: `1.5px solid rgba(255,255,255,${0.8 * (1 - a.p) + 0.3})` }} />
    {lbl}</div>;
  // corners: видоискатель — 4 уголка сходятся к объекту
  const d = r * (1.5 - 0.5 * a.p), L2 = 34;
  const corner = (sx: number, sy: number) => <div style={{ position: 'absolute', left: x + sx * d - (sx > 0 ? L2 : 0), top: y + sy * d - (sy > 0 ? L2 : 0), width: L2, height: L2,
    borderTop: sy < 0 ? `2px solid ${L.accent}` : undefined, borderBottom: sy > 0 ? `2px solid ${L.accent}` : undefined,
    borderLeft: sx < 0 ? `2px solid ${L.accent}` : undefined, borderRight: sx > 0 ? `2px solid ${L.accent}` : undefined }} />;
  return <div style={wrap}>{corner(-1, -1)}{corner(1, -1)}{corner(-1, 1)}{corner(1, 1)}{lbl}</div>;
};

// пометка 2 (стрелка / указатель) — на фото 2
const Mark2: React.FC<{ L: LookSpec; k: number }> = ({ L, k }) => {
  const a = useAppear(L, T.mark2In, T.out2);
  const [x, y] = inCard(L, SHOT2, k, SHOT2.mark[0], SHOT2.mark[1]);
  const tx = x + 230, ty = y + 170;
  const col = L.mark2 === 'leader' ? '#fff' : L.accent;
  const label = <div style={{ position: 'absolute', left: tx + 14, top: ty - 4, fontFamily: L.mark2 === 'tick' ? SANS : font(L.capFont), fontWeight: L.mark2 === 'tick' ? 700 : 500,
    letterSpacing: L.mark2 === 'tick' ? 5 : 0.5, textTransform: L.mark2 === 'tick' ? 'uppercase' : 'none', fontSize: 32, color: L.bg.mode === 'wall' ? '#fff' : L.ink,
    textShadow: '0 1px 2px rgba(0,0,0,0.5), 0 6px 20px rgba(0,0,0,0.5)' }}>{TXT.mark2}</div>;
  return <div style={{ position: 'absolute', inset: 0, ...a.style, transformOrigin: `${x}px ${y}px` }}>
    <svg width="100%" height="100%" style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
      <path d={`M ${tx} ${ty} L ${x + 18} ${y + 14}`} stroke={col} strokeWidth={L.mark2 === 'pin' ? 2.5 : 1.6} fill="none" pathLength={1} strokeDasharray={`${a.p} 1`} />
      {L.mark2 === 'pin' && <circle cx={x} cy={y} r={14} fill="#fff" />}
      {L.mark2 === 'leader' && <circle cx={x} cy={y} r={8} fill={L.accent} stroke="#fff" strokeWidth={2} />}
      {(L.mark2 === 'line' || L.mark2 === 'tick') && <circle cx={x} cy={y} r={6} fill={col} />}
    </svg>{label}</div>;
};

// звуки: файлы набора content/sfx/looks/<набор>-<событие>.wav (тихие «тапы», капли, щелчки, стекло; без whoosh)
type Ev = { at: number; ev: string; db: number };
export const lookSfx = (L: LookSpec): Ev[] => [
  { at: 0.02, ev: 'card', db: -26 }, { at: T.plateIn, ev: 'in', db: -22 }, ...TXT.sub1.split(' ').map((_, i) => ({ at: T.subIn + i * 0.08, ev: 'tick', db: -32 })),
  { at: T.markIn, ev: 'mark', db: -22 }, { at: T.plateOut, ev: 'out', db: -28 }, { at: T.trans, ev: 'trans', db: -22 }, { at: T.trans + L.tDur * 0.7, ev: 'card', db: -26 },
  { at: T.mark2In, ev: 'mark', db: -22 }, ...TXT.sub2.split(' ').map((_, i) => ({ at: T.sub2In + i * 0.08, ev: 'tick', db: -32 })), { at: T.out2, ev: 'out', db: -28 },
];
const Sfx: React.FC<{ L: LookSpec }> = ({ L }) => {
  const { fps } = useVideoConfig();
  return <>{lookSfx(L).map((e, i) => <Sequence key={i} from={Math.round(e.at * fps)} layout="none">
    <Audio src={staticFile(`content/sfx/looks/${L.sfx}-${e.ev}.wav`)} volume={Math.pow(10, (e.db + 12) / 20)} /></Sequence>)}</>;
};

// сцена с переходом по виду
export const LookDemo: React.FC<{ spec: LookSpec }> = ({ spec: L }) => {
  useKitFonts();
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const t0 = T.trans, td = L.tDur;
  const q = Math.max(0, Math.min(1, (t - t0) / td));        // ход перехода 0…1
  const qe = camEase(q);
  const k1 = Math.min(1, t / (t0 + td)), k2 = Math.max(0, (t - t0) / (LOOK_SEC - t0));
  const s2in = appleSpring(f - Math.round((t0 + td * 0.25) * fps), fps, L.spring);
  let st1: React.CSSProperties = {}, st2: React.CSSProperties = {}, over: React.ReactNode = null, bgSh = q < 0.5 ? SHOT1 : SHOT2, show1 = q < 1, show2 = q > 0;
  if (L.transition === 'light') {       // тёплый луч проходит по кадру, под ним фото сменяется
    st1 = { opacity: 1 }; st2 = { opacity: qe };
    const bx = -400 + 1900 * qe;
    over = <AbsoluteFill style={{ background: `linear-gradient(100deg, rgba(255,230,190,0) ${bx - 380}px, rgba(255,232,196,${0.55 * Math.sin(Math.PI * q)}) ${bx}px, rgba(255,230,190,0) ${bx + 380}px)`, mixBlendMode: 'screen' }} />;
  } else if (L.transition === 'stack') { // карточки: первая уходит вглубь и вверх, вторая поднимается снизу пружиной
    st1 = { transform: `translateY(${-90 * qe}px) scale(${1 - 0.1 * qe})`, opacity: 1 - qe, filter: `blur(${10 * qe}px)` };
    st2 = { transform: `translateY(${(1 - s2in) * 1300}px) scale(${0.96 + 0.04 * s2in})` };
  } else if (L.transition === 'pan') {   // камера едет вдоль стены: отпечатки уезжают влево
    st1 = { transform: `translateX(${-1080 * qe}px)` }; st2 = { transform: `translateX(${1080 * (1 - qe)}px)` };
  } else {                               // dark: уход в темноту с расфокусом и обратно
    const d = Math.sin(Math.PI * q);
    st1 = { opacity: q < 0.5 ? 1 : 0, filter: `blur(${24 * d}px) brightness(${1 - d})` }; st2 = { opacity: q >= 0.5 ? 1 : 0, filter: `blur(${24 * d}px) brightness(${1 - d})` };
  }
  return (
    <AbsoluteFill style={{ background: '#000' }}>
      <Background L={L} sh={bgSh} k={bgSh === SHOT1 ? k1 : k2} />
      {show1 && <AbsoluteFill style={st1}>
        <PhotoCard L={L} sh={SHOT1} k={k1} />
        <Mark1 L={L} k={k1} />
      </AbsoluteFill>}
      {show2 && <AbsoluteFill style={st2}>
        <PhotoCard L={L} sh={SHOT2} k={k2} />
        <Mark2 L={L} k={k2} />
      </AbsoluteFill>}
      {over}
      <Plate L={L} />
      <Sub L={L} text={TXT.sub1} key1={TXT.key1} at={T.subIn} out={T.subOut} />
      <Sub L={L} text={TXT.sub2} key1={TXT.key2} at={T.sub2In} out={T.out2} />
      <Sfx L={L} />
    </AbsoluteFill>
  );
};
