import React, { useEffect, useState } from 'react';
import { AbsoluteFill, Composition, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { loadFonts } from '../karta/hook/common';
import { Subs } from './parts';
import { S1 } from './S1'; import { S2 } from './S2'; import { S3 } from './S3'; import { S4 } from './S4'; import { S5 } from './S5'; import { S6 } from './S6'; import { S7 } from './S7'; import { S8 } from './S8'; import { S9 } from './S9';
import { Cover } from './Cover';
// @ts-ignore
import { SCENES } from './time.mjs';
const MAP: Record<string, React.FC<any>> = { s1: S1, s2: S2, s3: S3, s4: S4, s5: S5, s6: S6, s7: S7, s8: S8, s9: S9 };
const Scene: React.FC<{ id: string; from: number }> = ({ id, from }) => {
  const { fps } = useVideoConfig(); const t = from + useCurrentFrame() / fps;
  const [d, setD] = useState<any>(null); const [h] = useState(() => delayRender('data'));
  useEffect(() => { const j = (f: string) => fetch(staticFile(f)).then((r) => r.json());
    Promise.all([loadFonts(), id === 's6' ? j('region.json') : null, id === 's8' ? j('krepost.json') : null]).then(([, region, city]) => { setD({ region, city }); }); }, []);
  useEffect(() => { if (d) continueRender(h); }, [d]);
  if (!d) return <AbsoluteFill style={{ background: '#1d1714' }} />;
  const S = MAP[id];
  return <AbsoluteFill><S t={t} {...d} /><Subs t={t} /></AbsoluteFill>;
};
export const Root: React.FC = () => <>
  {SCENES.map((s: any) => <Composition key={s.id} id={s.id} component={Scene as any} width={1080} height={1920} fps={60} durationInFrames={Math.round((s.to - s.from) * 60)}
    defaultProps={{ id: s.id, from: s.from, fps: 60 } as any} calculateMetadata={({ props }: any) => ({ fps: props.fps, durationInFrames: Math.round((s.to - s.from) * props.fps) })} />)}
  <Composition id="cover" component={Cover} width={1080} height={1920} fps={60} durationInFrames={1} />
</>;
