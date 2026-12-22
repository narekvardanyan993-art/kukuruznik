import React from 'react';
import { Composition } from 'remotion';
import { Teatr, SAMPLES } from './Teatr';
// @ts-ignore — общий модуль тактов (.mjs) читает и сборка
import { FPS, W, H, DUR } from './time.mjs';

const n = Math.round(DUR * FPS);
export const TeatrRoot: React.FC = () => (
  <Composition id="teatr" component={Teatr} width={W} height={H} fps={FPS} durationInFrames={n} defaultProps={{ samples: SAMPLES }} />
);
