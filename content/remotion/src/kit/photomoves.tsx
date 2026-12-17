// kit (A22, 17.12): приёмы оживления фото и перехода из Duet A22.2/A22.3 — готовые компоненты. Математика — photomath.mjs (тест node).
// Закон проекта: фото не размываем (отзыв Нарека 17.12), здание кодом не дорисовываем — здесь только свет, маска, цвет, зерно, чёрное.
//   <Spotlight x y r at out/>        свет на деталь: всё темнеет, круг на детали светлый (вместо размытия)       move a22-spot-detail
//   <GhostOverlay at hold>архив</>   призрак: архив полупрозрачно поверх сегодняшнего фото (та же точка съёмки)  move a22-ghost-overlay
//   <ColorReward at>фото</>          ч/б → цвет один раз, на развязке                                            move a22-color-reward
//   <FilmDamage>архив</>             плёнка: зерно, дрожание ≤ 1 px, мерцание ±3 %, царапина (ТОЛЬКО на архив)     move a22-film-archive
//   <DipBlack at/>                   уход в чёрное с тишиной: один раз за ролик (снос); окно тишины — dipWindow  move a22-dip-black-silence
import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { spotStrength, ghostOpacity, colorSat, filmJitter, filmScratch, dipOpacity, dipWindow, stepTime } from './photomath.mjs';

export { dipWindow, stepTime };

export const Spotlight: React.FC<{ x: number; y: number; r?: number; at: number; out: number; dim?: number; soft?: number }> = ({ x, y, r = 260, at, out, dim = 0.55, soft = 70 }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const a = spotStrength(f / fps, at, out, { dim });
  if (a <= 0.001) return null;
  return <AbsoluteFill data-spotlight="1" style={{ pointerEvents: 'none', background: `radial-gradient(circle ${r + soft}px at ${x}px ${y}px, rgba(0,0,0,0) ${r}px, rgba(0,0,0,${a.toFixed(3)}) ${r + soft}px)` }} />;
};

export const GhostOverlay: React.FC<{ at: number; hold?: number; peak?: number; clip?: string; children: React.ReactNode }> = ({ at, hold = 1.5, peak = 0.55, clip, children }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const o = ghostOpacity(f / fps, at, hold, { peak });
  if (o <= 0.001) return null;
  return <AbsoluteFill data-ghost="1" style={{ opacity: o, filter: 'grayscale(1)', clipPath: clip, pointerEvents: 'none' }}>{children}</AbsoluteFill>;
};

export const ColorReward: React.FC<{ at: number; dur?: number; children: React.ReactNode }> = ({ at, dur = 1, children }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const s = colorSat(f / fps, at, dur);
  return <AbsoluteFill data-color-reward={s.toFixed(2)} style={{ filter: `grayscale(${(1 - s).toFixed(3)}) saturate(${s.toFixed(3)})` }}>{children}</AbsoluteFill>;
};

export const FilmDamage: React.FC<{ seed?: number; grain?: number; children: React.ReactNode }> = ({ seed = 0, grain = 0.1, children }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const j = filmJitter(f, seed), sc = filmScratch(f, fps, seed);
  const id = `film-grain-${seed}`;
  return (
    <AbsoluteFill data-film="1">
      <AbsoluteFill style={{ transform: `translate(${j.dx.toFixed(2)}px, ${j.dy.toFixed(2)}px) scale(1.015)`, filter: `brightness(${j.flicker.toFixed(3)})` }}>{children}</AbsoluteFill>
      <svg width="100%" height="100%" viewBox="0 0 1080 1920" style={{ position: 'absolute', inset: 0, mixBlendMode: 'overlay', opacity: grain, pointerEvents: 'none' }}>
        <filter id={id}><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={(f + seed * 7) % 997} /><feColorMatrix type="saturate" values="0" /></filter>
        <rect width="1080" height="1920" filter={`url(#${id})`} />
      </svg>
      {sc.on ? <div style={{ position: 'absolute', top: 0, bottom: 0, left: `${(sc.x * 100).toFixed(1)}%`, width: 1.5, background: 'rgba(255,255,255,0.35)', pointerEvents: 'none' }} /> : null}
    </AbsoluteFill>
  );
};

export const DipBlack: React.FC<{ at: number; out?: number; hold?: number; inn?: number }> = ({ at, out = 0.4, hold = 0.5, inn = 0.27 }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const o = dipOpacity(f / fps, at, { out, hold, inn });
  if (o <= 0.001) return null;
  return <AbsoluteFill data-dip="1" style={{ background: '#000', opacity: o, pointerEvents: 'none' }} />;
};
