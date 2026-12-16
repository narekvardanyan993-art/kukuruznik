import React from 'react';
import { Composition } from 'remotion';
import { IconsSheet, IconsAnim, SHEET_W, SHEET_H, ANIM_FPS, ANIM_SEC } from './Preview';

export const PreviewRoot: React.FC = () => (
  <>
    <Composition id="icons-sheet" component={IconsSheet} fps={30} width={SHEET_W} height={SHEET_H} durationInFrames={120} />
    <Composition id="icons-anim" component={IconsAnim} fps={ANIM_FPS} width={1080} height={1080} durationInFrames={ANIM_FPS * ANIM_SEC} />
  </>
);
