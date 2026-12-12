// Номера ролика r28 «Мечеть в Конде» (сцена content/scenes/g-kond.json, задача A9 → M3; форма рассказа «через один предмет» — окно в арке).
// Только моушн-графика кодом (CLAUDE.md §4, исключение для роликов): свет окна, волосяная линия условной арки, огни, листы проекта, текст.
// Мечеть, окно и Конд показывают настоящие фото между номерами; здесь ничего из них не дорисовано — арка и окно условные
// («պայմանական պատկեր» в кадре). Вид — M2 (VIDEO-V2 §14): тёмный ровный градиент, один тёплый источник света, волосяные линии,
// мягкие тени, без травы, пор и зерна; текст — FitBlock (замер шрифта, рамка data-plate), всё в зоне TikTok (x 110–970, y 270–1440).
// Крючок «тишина и слово»: первые 0,8 с голоса нет, на экране загорается окно и проявляется «Մի պատուհան» (hook_words в реестре).
// Реестр — content/remotion/setpieces.json.
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { SPProps, useSPFonts, rnd, clamp01, ease, lerp } from './common';
import { FitBlock } from '../kit/fit';
import { SERIF, SANS, LOOK, ACCENT, la } from '../kit/core';

// вид — только из kit LOOK (core.ts): фон, тёплый свет, листы; здесь цветов нет
const WARM = LOOK.warm;
const WARM_DEEP = LOOK.warmDeep;
const NIGHT = LOOK.night;

// ---------- общие части номеров Конда ----------
// окно: прямоугольник света с тёплым краем; занавески — две мягкие вертикальные тени внутри (как на фото 13)
const WIN = { x: 540, y: 1120, w: 210, h: 290 };

const WindowLight: React.FC<{ k: number; flicker?: number }> = ({ k, flicker = 0 }) => {
  const a = clamp01(k) * (1 - flicker * 0.18);
  const { x, y, w, h } = WIN;
  return (
    <>
      {/* дальний свет в ночи: мягкое пятно вокруг окна и отблеск на земле */}
      <div style={{ position: 'absolute', left: x - 520, top: y - 520, width: 1040, height: 1040, borderRadius: '50%',
        background: `radial-gradient(circle, ${la(LOOK.glow, 0.22 * a)} 0%, ${la(LOOK.glowDeep, 0.08 * a)} 38%, rgba(0,0,0,0) 70%)` }} />
      <div style={{ position: 'absolute', left: x - 300, top: y + h / 2 + 40, width: 600, height: 120, borderRadius: '50%',
        background: `radial-gradient(ellipse, ${la(LOOK.glow, 0.16 * a)} 0%, rgba(0,0,0,0) 70%)` }} />
      {/* само окно */}
      <div style={{ position: 'absolute', left: x - w / 2, top: y - h / 2, width: w, height: h, borderRadius: 6, overflow: 'hidden',
        background: `linear-gradient(180deg, ${WARM} 0%, ${WARM_DEEP} 100%)`, opacity: a,
        boxShadow: `0 0 ${60 * a}px ${la(LOOK.glow, 0.55 * a)}, 0 0 ${160 * a}px ${la(LOOK.glowDeep, 0.25 * a)}` }}>
        <div style={{ position: 'absolute', left: 0, top: 0, width: '34%', height: '100%', background: `linear-gradient(90deg, ${la(LOOK.shade, 0.35)}, ${la(LOOK.shade, 0)})` }} />
        <div style={{ position: 'absolute', right: 0, top: 0, width: '34%', height: '100%', background: `linear-gradient(270deg, ${la(LOOK.shade, 0.35)}, ${la(LOOK.shade, 0)})` }} />
        {/* переплёт рамы — тонкая тёмная линия */}
        <div style={{ position: 'absolute', left: w / 2 - 2, top: 0, width: 4, height: h, background: LOOK.frame }} />
        <div style={{ position: 'absolute', left: 0, top: h * 0.42 - 2, width: w, height: 4, background: LOOK.frame }} />
      </div>
    </>
  );
};

// условная стрельчатая арка вокруг окна — одна волосяная линия, рисуется по длине (draw 0…1)
const ARCH_D = (() => {
  const { x, y, w, h } = WIN;
  const l = x - w / 2 - 70, r = x + w / 2 + 70, b = y + h / 2 + 60, s = y - h / 2 - 30, top = s - 210;
  return `M ${l} ${b} L ${l} ${s} Q ${l} ${top + 60} ${x} ${top} Q ${r} ${top + 60} ${r} ${s} L ${r} ${b}`;
})();

const ArchLine: React.FC<{ draw: number; alpha?: number; fill?: number }> = ({ draw, alpha = 1, fill = 0 }) => (
  <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
    <defs>
      <radialGradient id="kondHome" cx="50%" cy="60%" r="60%">
        <stop offset="0%" stopColor={`${la(LOOK.glow, 0.55)}`} />
        <stop offset="100%" stopColor={`${la(LOOK.glowDeep, 0)}`} />
      </radialGradient>
    </defs>
    {fill > 0 && <path d={ARCH_D + ' Z'} fill="url(#kondHome)" opacity={fill} />}
    <path d={ARCH_D} fill="none" stroke={LOOK.hairline} strokeWidth={2} pathLength={1} strokeDasharray={`${clamp01(draw)} 1`} opacity={alpha} />
  </svg>
);

const Conditional: React.FC<{ a: number }> = ({ a }) => (
  <FitBlock text="պայմանական պատկեր" x={110} y={1372} w={420} family={SANS} size={26} weight={500} align="left" color={LOOK.muted} maxLines={1}
    style={{ opacity: a }} />
);

// ---------- 1. «Մի պատուհան»: тьма, тишина, загорается одно тёплое окно; вокруг проступает волосяная линия арки ----------
export const KondLight: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const lightAt = Number(P.lightAt ?? 0.3), titleAt = Number(P.titleAt ?? 0.5), archAt = Number(P.archAt ?? 1.6);
  // окно загорается не сразу: короткое неровное «включение», потом ровный свет
  const on = ease((t - lightAt) / 0.7);
  const flick = t > lightAt && t < lightAt + 0.45 ? (rnd(Math.floor(t * 24)) > 0.55 ? 1 : 0) : 0;
  const zoom = lerp(t, 0, T, 1.0, 1.045);
  if (!ok) return <AbsoluteFill style={{ background: LOOK.nightBase }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: NIGHT }}>
      <div style={{ position: 'absolute', inset: 0, transform: `scale(${zoom})`, transformOrigin: `${WIN.x}px ${WIN.y}px` }}>
        <WindowLight k={on} flicker={flick} />
        <ArchLine draw={ease((t - archAt) / 1.1)} alpha={0.9} />
      </div>
      <FitBlock text="Մի պատուհան" x={110} y={300} w={860} family={SERIF} size={104} weight={300} color={LOOK.white} maxLines={1} letterSpacing={1}
        style={{ opacity: lerp(t, titleAt, titleAt + 0.5, 0, 1), transform: `translateY(${(1 - lerp(t, titleAt, titleAt + 0.5, 0, 1)) * 10}px)`,
          textShadow: LOOK.textShadow }} />
      <Conditional a={lerp(t, archAt, archAt + 0.5, 0, 0.8)} />
    </AbsoluteFill>
  );
};

// ---------- 2. «1915 · 17 ընտանիք»: в темноте один за другим загораются 17 огней; на «тուն» они собираются под одну арку, она теплеет ----------
const LIGHTS = Array.from({ length: 17 }, (_, i) => {
  // разбросаны по ночи (ниже текста, выше подписи аккаунта); у каждого — своё место «в доме» под аркой
  const x = 190 + rnd(i * 3.7 + 1) * 700, y = 700 + rnd(i * 5.3 + 2) * 620;
  const col = i % 4, row = Math.floor(i / 4);
  const hx = WIN.x - 135 + col * 90 + (row === 4 ? 135 : 0), hy = WIN.y - 150 + row * 78;
  return { x, y, hx, hy, r: 9 + rnd(i * 2.1) * 6 };
});

export const Kond17: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const lightsFrom = Number(P.lightsFrom ?? 0.5), lightsStep = Number(P.lightsStep ?? 0.13), homeAt = Number(P.homeAt ?? 3.8);
  const lit = LIGHTS.filter((_, i) => t >= lightsFrom + i * lightsStep).length;
  const go = ease((t - homeAt) / 0.9);                 // огни сходятся под арку
  const home = ease((t - homeAt - 0.4) / 1.0);         // арка наполняется светом
  if (!ok) return <AbsoluteFill style={{ background: LOOK.nightBase }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: NIGHT }}>
      <ArchLine draw={ease((t - 0.1) / 1.2)} alpha={0.35 + 0.55 * home} fill={home} />
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <radialGradient id="kondLamp">
            <stop offset="0%" stopColor={LOOK.warmCore} />
            <stop offset="35%" stopColor={WARM} />
            <stop offset="100%" stopColor={`${la(LOOK.glowDeep, 0)}`} />
          </radialGradient>
        </defs>
        {LIGHTS.map((L, i) => {
          const t0 = lightsFrom + i * lightsStep;
          const a = ease((t - t0) / 0.35);
          if (a <= 0) return null;
          const x = L.x + (L.hx - L.x) * go, y = L.y + (L.hy - L.y) * go;
          const breathe = 1 + Math.sin(t * 2.2 + i) * 0.06;
          return (
            <g key={i} opacity={a}>
              <circle cx={x} cy={y} r={L.r * 5 * breathe} fill="url(#kondLamp)" opacity={0.35} />
              <circle cx={x} cy={y} r={L.r * (0.6 + 0.4 * a)} fill={LOOK.warmDot} />
            </g>
          );
        })}
      </svg>
      {/* «1915 · 17 ընտանիք»: год тонким засечным, число огней считается вместе с огнями */}
      <FitBlock text="1915" x={110} y={292} w={860} family={SERIF} size={92} weight={300} color={LOOK.white} maxLines={1} letterSpacing={2}
        style={{ opacity: lerp(t, 0.25, 0.6, 0, 1), textShadow: LOOK.textShadow }} />
      <FitBlock text={`${Math.max(1, lit)} ընտանիք`} x={110} y={416} w={860} family={SANS} size={58} weight={500} color={ACCENT} maxLines={1}
        style={{ opacity: lerp(t, lightsFrom, lightsFrom + 0.3, 0, 1), textShadow: LOOK.textShadow }} />
      <Conditional a={lerp(t, 0.6, 1.0, 0, 0.8)} />
    </AbsoluteFill>
  );
};

// ---------- 3. «Վերակառուցում»: на окно один за другим ложатся листы проекта; свет окна виден сквозь них; финал тихий — «Դեռ կա» ----------
const SHEETS = [
  { x: 500, y: 1090, r: -5, dx: -60 },
  { x: 585, y: 1150, r: 4, dx: 50 },
  { x: 530, y: 1060, r: -2, dx: -30 },
  { x: 560, y: 1120, r: 6, dx: 40 },
];
const SW = 520, SH = 660;

const Sheet: React.FC<{ k: number; i: number }> = ({ k, i }) => {
  const s = SHEETS[i];
  const y = s.y - (1 - k) * 900, x = s.x + (1 - k) * s.dx;
  const settle = clamp01((k - 0.85) / 0.15);
  return (
    <div style={{ position: 'absolute', left: x - SW / 2, top: y - SH / 2, width: SW, height: SH, transform: `rotate(${s.r * (0.6 + 0.4 * k)}deg)`,
      opacity: clamp01(k * 1.4), borderRadius: 4, background: LOOK.sheet, backdropFilter: 'blur(2px)',
      border: `1px solid ${la(LOOK.sheetEdge, 0.35 + 0.1 * settle)}`, boxShadow: `0 ${14 + 30 * (1 - k)}px ${40 + 40 * (1 - k)}px rgba(0,0,0,${0.35 - 0.1 * settle})` }}>
      <svg width={SW} height={SH} style={{ position: 'absolute', inset: 0 }}>
        {/* сетка и условные линии плана — без надписей и без настоящих контуров (проект не показан, он условный) */}
        {Array.from({ length: 12 }, (_, g) => (
          <line key={'v' + g} x1={(g + 1) * (SW / 13)} y1={0} x2={(g + 1) * (SW / 13)} y2={SH} stroke={`${la(LOOK.sheetLine, 0.10)}`} strokeWidth={1} />
        ))}
        {Array.from({ length: 15 }, (_, g) => (
          <line key={'h' + g} x1={0} y1={(g + 1) * (SH / 16)} x2={SW} y2={(g + 1) * (SH / 16)} stroke={`${la(LOOK.sheetLine, 0.10)}`} strokeWidth={1} />
        ))}
        {Array.from({ length: 4 }, (_, q) => {
          const bx = 40 + rnd(i * 7 + q) * (SW - 220), by = 60 + rnd(i * 11 + q * 3) * (SH - 260);
          return <rect key={'b' + q} x={bx} y={by} width={120 + rnd(q + i) * 60} height={140 + rnd(q * 2 + i) * 80} fill="none" stroke={`${la(LOOK.sheetLine, 0.32)}`} strokeWidth={1.5} />;
        })}
      </svg>
    </div>
  );
};

export const KondSheets: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const sheetsAt = Number(P.sheetsAt ?? 1.2), sheetStep = Number(P.sheetStep ?? 0.32), finalAt = Number(P.finalAt ?? 3.3);
  const glow = 0.85 + 0.15 * ease((t - finalAt) / 1.2);       // в финале свет окна чуть теплеет — сквозь листы
  const zoom = lerp(t, 0, T, 1.03, 1.0);
  const fin = lerp(t, finalAt + 0.6, finalAt + 1.1, 0, 1);
  if (!ok) return <AbsoluteFill style={{ background: LOOK.nightBase }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: NIGHT }}>
      <div style={{ position: 'absolute', inset: 0, transform: `scale(${zoom})`, transformOrigin: `${WIN.x}px ${WIN.y}px` }}>
        <WindowLight k={glow} />
        <ArchLine draw={1} alpha={0.6} />
        {SHEETS.map((_, i) => {
          const k = ease((t - sheetsAt - i * sheetStep) / 0.7);
          return k > 0 ? <Sheet key={i} k={k} i={i} /> : null;
        })}
        {/* свет окна поверх листов — «виден сквозь них» (экран, не ярче самого окна) */}
        <div style={{ position: 'absolute', left: WIN.x - WIN.w / 2 - 10, top: WIN.y - WIN.h / 2 - 10, width: WIN.w + 20, height: WIN.h + 20, borderRadius: 10,
          background: `radial-gradient(ellipse, ${la(LOOK.glow, 0.42 * glow)} 0%, ${la(LOOK.glowDeep, 0.18 * glow)} 55%, rgba(0,0,0,0) 100%)`,
          mixBlendMode: (LOOK.glowBlend || 'screen') as any, opacity: ease((t - sheetsAt) / 0.8) }} />
      </div>
      <FitBlock text="Վերակառուցում" x={110} y={300} w={860} family={SANS} size={50} weight={500} color={LOOK.muted} maxLines={1} letterSpacing={3}
        style={{ opacity: lerp(t, sheetsAt + 0.2, sheetsAt + 0.6, 0, 1) * lerp(t, finalAt + 0.15, finalAt + 0.5, 1, 0), textShadow: LOOK.textShadow }} />  {/* уходит до «Դեռ կա» — не налезают (гейт текста M2) */}
      <FitBlock text="Դեռ կա" x={110} y={300} w={860} family={SERIF} size={110} weight={300} color={LOOK.white} maxLines={1} letterSpacing={1}
        style={{ opacity: fin, transform: `translateY(${(1 - fin) * 10}px)`, textShadow: LOOK.textShadow }} />
      <FitBlock text="chka.am" x={110} y={446} w={860} family={SERIF} size={44} weight={400} color={ACCENT} maxLines={1} letterSpacing={2}
        style={{ opacity: lerp(t, finalAt + 1.0, finalAt + 1.4, 0, 1), textShadow: LOOK.textShadow }} />
      <Conditional a={lerp(t, sheetsAt, sheetsAt + 0.5, 0, 0.8)} />
    </AbsoluteFill>
  );
};
