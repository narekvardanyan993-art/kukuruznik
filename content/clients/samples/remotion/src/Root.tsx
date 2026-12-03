import React from 'react';
import { Composition } from 'remotion';
import { Ad, AdProps } from './Ad';

const empty: AdProps = { fps: 60, dur: 1, brand: { cream: '#f4ede3', ink: '#2a1e17', accent: '#e07b39' }, layers: [] };

export const Root: React.FC = () => (
  <Composition
    id="ad"
    component={Ad as any}
    defaultProps={empty as any}
    fps={60}
    width={1080}
    height={1920}
    durationInFrames={60}
    calculateMetadata={({ props }: any) => ({
      durationInFrames: Math.round(props.dur * props.fps),
      fps: props.fps,
    })}
  />
);
