// kit (A22): демо приёмов photomoves.tsx на свободном фото Commons (kit/oldnew.jpg) — для проверки сборки: npx remotion still src/index.ts photomoves-demo out.png --frame=N
import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { Spotlight, GhostOverlay, ColorReward, FilmDamage, DipBlack } from './photomoves';

export const PM_FPS = 30;
export const PM_SEC = 8;
const Photo: React.FC = () => <Img src={staticFile('kit/oldnew.jpg')} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />;

export const PhotoMovesDemo: React.FC = () => (
  <AbsoluteFill style={{ background: '#1f1813' }}>
    <ColorReward at={4}><FilmDamage seed={1}><Photo /></FilmDamage></ColorReward>
    <GhostOverlay at={1} hold={1}><Photo /></GhostOverlay>
    <Spotlight x={540} y={900} r={240} at={2} out={3.5} />
    <DipBlack at={6} />
  </AbsoluteFill>
);
