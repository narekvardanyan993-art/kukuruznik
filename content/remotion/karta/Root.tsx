import React from 'react';
import { Composition } from 'remotion';
import { Karta, KartaProps } from './Karta';
// @ts-ignore — общий модуль тактов (.mjs) читает и сборка
import { FPS, W, H, timing } from './timeline.mjs';

const fallback: KartaProps = { place: { slug: 'demo', label: { hy: '' }, year_from: 2026, year_to: 1979, photo: { file: 'photo.jpg' } } as any };

export const KartaRoot: React.FC = () => (
  <Composition
    id="karta"
    component={Karta as any}
    width={W}
    height={H}
    fps={FPS}
    durationInFrames={600}
    defaultProps={fallback}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.round(timing((props as KartaProps).place).dur * FPS) })}
  />
);
