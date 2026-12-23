import React from 'react';
import { Composition } from 'remotion';
import { Sbor, SborProps } from './Sbor';

const fallback: SborProps = { plan: { name: 'demo', fps: 60, w: 1080, h: 1920, dur: 2, win: { x0: 120, x1: 880, y0: 300, y1: 1240 }, anchor: [500, 1290],
  layout: { mat: 14, sub: { y: 358 }, final: { x0: 120, x1: 880, y0: 560, y1: 1000 } }, places: [], cam: { init: { x: 0, y: 0, s: 1, b: 0, tilt: 40 }, keys: [] }, pins: [], rings: [], plans: [], subs: [] } };

export const SborRoot: React.FC = () => (
  <Composition
    id="sbor"
    component={Sbor as any}
    width={1080}
    height={1920}
    fps={60}
    durationInFrames={120}
    defaultProps={fallback}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.round((props as SborProps).plan.dur * 60) })}
  />
);
