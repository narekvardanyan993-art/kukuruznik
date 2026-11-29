import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';

/** Дрейф листа от времени, не от номера кадра; без округления. */
export const paperDrift = (t: number) => ({
  dx: Math.sin(t * 0.21) * 14 + t * 3.2,
  dy: Math.cos(t * 0.17) * 10 + t * 2.1,
  rot: Math.sin(t * 0.11) * 0.35,
});

/** Бумага сайта (engine/paper) с медленным дрейфом — основа под любым фоном. */
export const PaperImg: React.FC<{ paper: string; t: number }> = ({ paper, t }) => {
  const { width, height } = useVideoConfig();
  const { dx, dy, rot } = paperDrift(t);
  return paper ? (
    <Img
      src={staticFile(paper)}
      style={{
        position: 'absolute', left: -80, top: -80, width: width + 160, height: height + 160,
        objectFit: 'cover', opacity: 0.85,
        transform: `translate(${dx * 0.6}px, ${dy * 0.6}px) scale(1.04) rotate(${rot}deg)`,
      }}
    />
  ) : null;
};

/** Тетрадная клетка: тонкая клетка + каждая пятая линия плотнее, красная линия полей. */
export const NotebookGrid: React.FC<{ grid: number; t: number }> = ({ grid: g, t }) => {
  const { width, height } = useVideoConfig();
  const { dx, dy, rot } = paperDrift(t);
  const minor = 'rgba(45, 63, 94, 0.13)';
  const major = 'rgba(45, 63, 94, 0.22)';
  return (
    <>
      <div
        style={{
          position: 'absolute', left: -2 * g * 5, top: -2 * g * 5, width: width + 4 * g * 5, height: height + 4 * g * 5,
          transform: `translate(${dx % (g * 5)}px, ${dy % (g * 5)}px) rotate(${rot}deg)`,
          backgroundImage: [
            `linear-gradient(${major} 2px, transparent 2px)`,
            `linear-gradient(90deg, ${major} 2px, transparent 2px)`,
            `linear-gradient(${minor} 1.2px, transparent 1.2px)`,
            `linear-gradient(90deg, ${minor} 1.2px, transparent 1.2px)`,
          ].join(','),
          backgroundSize: `${g * 5}px ${g * 5}px, ${g * 5}px ${g * 5}px, ${g}px ${g}px, ${g}px ${g}px`,
          mixBlendMode: 'multiply',
        }}
      />
      {/* поля тетради: красная линия слева */}
      <div style={{ position: 'absolute', top: 0, bottom: 0, left: 96 + Math.sin(t * 0.21) * 3, width: 2, background: 'rgba(138, 44, 51, 0.22)' }} />
    </>
  );
};

/** Виньетка и свет сверху — поверх любого фона, под картинками. */
export const Vignette: React.FC = () => (
  <>
    <AbsoluteFill
      style={{
        background: 'radial-gradient(ellipse 75% 62% at 50% 46%, rgba(0,0,0,0) 55%, rgba(60, 40, 22, 0.32) 100%)',
      }}
    />
    <AbsoluteFill style={{ background: `linear-gradient(180deg, rgba(255,250,236,0.25), rgba(255,250,236,0) 30%, rgba(42,36,32,0.06) 100%)` }} />
  </>
);

/** Лист бумаги в клетку: бумага сайта (engine/paper), тетрадная сетка, медленный дрейф, виньетка (один фон на весь ролик — сцены без частей фона). */
export const Paper: React.FC<{ paper: string; grid: number }> = ({ paper, grid }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  return (
    <AbsoluteFill style={{ background: '#efe2c6', overflow: 'hidden' }}>
      <PaperImg paper={paper} t={t} />
      <NotebookGrid grid={grid} t={t} />
      <Vignette />
    </AbsoluteFill>
  );
};
