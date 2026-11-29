// Пункт 7 починки монтажа (29.11, отзыв Нарека «фон иногда меняется и на нём что-то движется»): ЖИВОЙ ФОН.
// Ролик делится на смысловые части (plans.mjs planBackdrop), у каждой — своя семья фона и свой мотив движения:
//   семьи  — paper (тетрадная клетка), grid (миллиметровка), map (карта центра, лист Gemini), news (газета), blur (размытое фото части), fill (цветная бумага);
//   мотивы — light (полоса света), marks (штемпели и марки), route (пунктир маршрута рисуется), lines (линейки-штрихи), signs (стрелки и знаки).
// Всё — моушн-графика кодом поверх бумаги сайта, тихая (проверка пустоты по mp4 обязана читать голый фон как бумагу — audit_text.mjs, paper-check),
// здание не рисуется. Смена части — растворение fade на стыке планов. Скорость мотива ≤ DRIFT_MAX px/с (plans.mjs BACKDROP), мерится покадрово (data-drift).
import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { NotebookGrid, PaperImg, Vignette, paperDrift } from './Paper';

export type BgPart = {
  from: number; to: number; family: 'paper' | 'grid' | 'map' | 'news' | 'blur' | 'fill'; motif: 'light' | 'marks' | 'route' | 'lines' | 'signs';
  src?: string; tint?: string; fade: number; first: boolean; last: boolean; seed: number;
  fault?: 'fast' | 'still';   // ТОЛЬКО для test_textaudit.mjs (пункт 7): мотив ×5 быстрее / стоит — проверка фона обязана покраснеть
};

const rnd = (s: number) => { const x = Math.sin(s * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const INKA = (a: number) => `rgba(42, 36, 32, ${a})`;

/** Прозрачность части: растворение на стыке (половина до, половина после) — как фон по частям BG. */
export const partOpacity = (b: BgPart, T: number) => {
  const h = b.fade / 2;
  const a = b.first ? 1 : Math.min(1, Math.max(0, (T - (b.from - h)) / b.fade));
  const z = b.last ? 1 : Math.min(1, Math.max(0, ((b.to + h) - T) / b.fade));
  return Math.min(a, z);
};

const Mill: React.FC<{ t: number }> = ({ t }) => {
  const { width, height } = useVideoConfig();
  const g = 24, G = g * 5, { dx, dy } = paperDrift(t);
  const minor = 'rgba(40, 96, 104, 0.10)', major = 'rgba(40, 96, 104, 0.19)';
  return (
    <div style={{
      position: 'absolute', left: -2 * G, top: -2 * G, width: width + 4 * G, height: height + 4 * G,
      transform: `translate(${(dx * 0.5) % G}px, ${(dy * 0.5) % G}px)`,
      backgroundImage: [`linear-gradient(${major} 1.6px, transparent 1.6px)`, `linear-gradient(90deg, ${major} 1.6px, transparent 1.6px)`,
        `linear-gradient(${minor} 1px, transparent 1px)`, `linear-gradient(90deg, ${minor} 1px, transparent 1px)`].join(','),
      backgroundSize: `${G}px ${G}px, ${G}px ${G}px, ${g}px ${g}px, ${g}px ${g}px`, mixBlendMode: 'multiply',
    }} />
  );
};

const Family: React.FC<{ b: BgPart; T: number }> = ({ b, T }) => {
  const { width, height } = useVideoConfig();
  const tp = T - b.from, len = Math.max(0.5, b.to - b.from);
  const full = { position: 'absolute' as const, left: -60, top: -60, width: width + 120, height: height + 120, objectFit: 'cover' as const, mixBlendMode: 'multiply' as const };
  switch (b.family) {
    case 'paper': return <NotebookGrid grid={60} t={T} />;
    case 'grid': return <Mill t={T} />;
    case 'map': {
      const z = 1 + 0.06 * Math.min(1, Math.max(0, tp / len));   // медленный наезд 1,00 → 1,06 за часть
      return b.src ? <Img src={staticFile(b.src)} style={{ ...full, opacity: 0.17, filter: 'grayscale(0.55) sepia(0.35) blur(1.4px) contrast(0.8)', transform: `scale(${z})` }} /> : null;
    }
    case 'news':
      return b.src ? <Img src={staticFile(b.src)} style={{ ...full, opacity: 0.13, filter: 'grayscale(1) blur(1.1px) contrast(0.75)', transform: `translateY(${-6 * tp}px) rotate(-1.2deg) scale(1.08)` }} /> : null;
    case 'blur':
      return b.src ? <Img src={staticFile(b.src)} style={{ ...full, opacity: 0.2, filter: 'blur(42px) grayscale(1) sepia(0.6) contrast(0.45) brightness(1.5)', transform: `scale(${1.15 + 0.03 * tp / len})` }} /> : null;
    case 'fill': return <AbsoluteFill style={{ background: b.tint ?? '#F2E6D2', mixBlendMode: 'multiply' }} />;
  }
  return null;
};

const Mark: React.FC<{ k: number }> = ({ k }) => (k % 2
  ? (<svg width="150" height="150" viewBox="0 0 150 150" style={{ overflow: 'visible' }}>
    <circle cx="75" cy="75" r="58" fill="none" stroke={INKA(0.2)} strokeWidth="3" />
    <circle cx="75" cy="75" r="44" fill="none" stroke={INKA(0.14)} strokeWidth="2" />
    {[0, 1, 2, 3].map((j) => <path key={j} d={`M${135} ${52 + j * 14} q 22 -8 44 0 t 44 0`} fill="none" stroke={INKA(0.16)} strokeWidth="2.4" />)}
  </svg>)
  : (<svg width="120" height="150" viewBox="0 0 120 150">
    <rect x="6" y="6" width="108" height="138" rx="3" fill="rgba(255,250,236,0.35)" stroke={INKA(0.18)} strokeWidth="2.4" strokeDasharray="5 6" />
    <rect x="20" y="20" width="80" height="96" fill="none" stroke={INKA(0.13)} strokeWidth="2" />
  </svg>));

const SIGN = ['M0 0 H70 M52 -16 L70 0 L52 16', 'M-30 -30 L30 30 M30 -30 L-30 30', 'M0 -34 V34 M-34 0 H34 M-24 -24 L24 24 M24 -24 L-24 24', 'M-30 4 L-8 26 L32 -24', 'M0 0 m-30 0 a30 30 0 1 0 60 0 a30 30 0 1 0 -60 0'];

/** Мотив движения части: всё медленно (≤ DRIFT_MAX px/с), тихо, за картинками и плашками; data-drift — точка замера скорости (Audit.tsx). */
const Motif: React.FC<{ b: BgPart; T: number; k: number }> = ({ b, T, k }) => {
  const { width: W, height: H } = useVideoConfig();
  const tp = b.fault === 'still' ? 0 : (T - b.from) * (b.fault === 'fast' ? 5 : 1), s = b.seed * 13 + 1;
  const dot = (key: string, x: number, y: number) => <div data-drift={`${k}|${b.motif}|${key}`} style={{ position: 'absolute', left: x - 1, top: y - 1, width: 2, height: 2 }} />;
  if (b.motif === 'light') {
    const x = -420 + 900 * rnd(s) * 0.4 + 22 * tp;   // полоса света идёт вправо 22 px/с
    return (
      <>
        <div style={{ position: 'absolute', left: x - 330, top: -500, width: 660, height: H + 1000, transform: 'rotate(22deg)', background: 'linear-gradient(90deg, rgba(255,249,232,0) 0%, rgba(255,249,232,0.34) 50%, rgba(255,249,232,0) 100%)', mixBlendMode: 'screen' }} />
        {dot('band', x, H / 2)}
      </>
    );
  }
  if (b.motif === 'marks' || b.motif === 'signs') {
    const n = b.motif === 'marks' ? 5 : 7;
    return (
      <>
        {Array.from({ length: n }, (_, j) => {
          const r0 = rnd(s + j * 7), r1 = rnd(s + j * 11), r2 = rnd(s + j * 3);
          const vx = (r2 - 0.5) * 16, vy = -6 - 8 * r1;                 // ≤ 14 px/с
          const x = 60 + (W - 120) * r0 + vx * tp, y = 120 + (H - 240) * r1 + vy * tp;
          const rot = (r2 - 0.5) * 40 + (j % 2 ? 1 : -1) * 2.2 * tp;
          return (
            <div key={j} style={{ position: 'absolute', left: x, top: y, transform: `translate(-50%, -50%) rotate(${rot}deg)` }}>
              {b.motif === 'marks' ? <Mark k={j} /> : (
                <svg width="90" height="90" viewBox="-45 -45 90 90" style={{ overflow: 'visible' }}>
                  <path d={SIGN[j % SIGN.length]} fill="none" stroke={j % 3 ? INKA(0.2) : 'rgba(138, 44, 51, 0.22)'} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
                </svg>)}
              {dot(String(j), 0, 0)}
            </div>
          );
        })}
      </>
    );
  }
  if (b.motif === 'route') {
    // пунктир маршрута рисуется по ломаной 26 px/с, кончик — кружок; вся ломаная ещё чуть плывёт вверх
    const r0 = rnd(s), y0 = 380 + 300 * r0;
    const pts = [[80, y0], [420, y0 + 260], [300, y0 + 620], [760, y0 + 820], [640, y0 + 1180], [1000, y0 + 1380]];
    const seg = pts.slice(1).map((p, j) => Math.hypot(p[0] - pts[j][0], p[1] - pts[j][1]));
    let L = 120 + 26 * Math.max(0, tp);
    const out = [pts[0]];
    for (let j = 0; j < seg.length && L > 0; j++) {
      const f = Math.min(1, L / seg[j]); L -= seg[j];
      out.push([pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f]);
    }
    const tip = out[out.length - 1], dy = -4 * tp;
    return (
      <div style={{ position: 'absolute', inset: 0, transform: `translateY(${dy}px)` }}>
        <svg width={W} height={H} style={{ position: 'absolute', left: 0, top: 0 }}>
          <polyline points={out.map((p) => p.join(',')).join(' ')} fill="none" stroke="rgba(138, 44, 51, 0.24)" strokeWidth="5" strokeDasharray="16 14" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx={tip[0]} cy={tip[1]} r="11" fill="rgba(138, 44, 51, 0.2)" />
          <circle cx={pts[0][0]} cy={pts[0][1]} r="14" fill="none" stroke="rgba(138, 44, 51, 0.22)" strokeWidth="4" />
        </svg>
        {dot('tip', tip[0], tip[1])}
      </div>
    );
  }
  // lines: три линейки-штриха с делениями едут вдоль себя
  return (
    <>
      {[0, 1, 2].map((j) => {
        const r0 = rnd(s + j * 5), y = 300 + j * 520 + 160 * r0, ang = (r0 - 0.5) * 16, v = (j % 2 ? 1 : -1) * (12 + 6 * r0);
        const x = -200 + v * tp;
        return (
          <div key={j} style={{ position: 'absolute', left: x, top: y, width: W + 400, height: 26, transform: `rotate(${ang}deg)`,
            borderTop: `2px solid ${INKA(0.2)}`,
            backgroundImage: `repeating-linear-gradient(90deg, ${INKA(0.2)} 0 2px, transparent 2px 24px)`, backgroundSize: '24px 14px', backgroundRepeat: 'repeat-x' }}>
            {dot(String(j), (W + 400) / 2, 0)}
          </div>
        );
      })}
    </>
  );
};

/** Живой фон: бумага сайта + часть ролика (семья + мотив) с растворением на стыках + виньетка. only — для проверки фона без картинок. */
export const Backdrop: React.FC<{ paper: string; parts: BgPart[] }> = ({ paper, parts }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const T = f / fps;
  return (
    <AbsoluteFill style={{ background: '#efe2c6', overflow: 'hidden' }}>
      <PaperImg paper={paper} t={T} />
      {parts.map((b, k) => {
        const o = partOpacity(b, T);
        return o > 0 ? (
          <AbsoluteFill key={k} data-bg-part={`${k}|${b.family}|${b.motif}`} style={{ opacity: o }}>
            <Family b={b} T={T} />
            <Motif b={b} T={T} k={k} />
          </AbsoluteFill>
        ) : null;
      })}
      <Vignette />
    </AbsoluteFill>
  );
};
