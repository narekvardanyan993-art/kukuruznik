import React from 'react';
import { Composition } from 'remotion';
import { Hook1 } from './Hook1';
import { Hook2 } from './Hook2';
import { Hook3 } from './Hook3';
// @ts-ignore — общий модуль тактов (.mjs) читает и сборка
import { FPS, W, H, DUR } from './hooktime.mjs';

const n = Math.round(DUR * FPS);
export const HookRoot: React.FC = () => (
  <>
    <Composition id="hook1" component={Hook1} width={W} height={H} fps={FPS} durationInFrames={n} />
    <Composition id="hook2" component={Hook2} width={W} height={H} fps={FPS} durationInFrames={n} />
    <Composition id="hook3" component={Hook3} width={W} height={H} fps={FPS} durationInFrames={n} />
  </>
);
