import React from 'react';
import { Composition } from 'remotion';
import { Obrazec } from './Obrazec';
// @ts-ignore — общий модуль тактов (.mjs) читает и сборка
import { FPS, W, H, DUR } from './time.mjs';

export const ObrazecRoot: React.FC = () => (
  <Composition id="obrazec" component={Obrazec} width={W} height={H} fps={FPS} durationInFrames={Math.round(DUR * FPS)} />
);
