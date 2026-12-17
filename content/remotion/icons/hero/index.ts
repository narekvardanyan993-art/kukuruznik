// hero-icons: своя точка входа превью иконок-героев (не трогает src/Root.tsx роликов).
import React from 'react';
import { Composition, registerRoot } from 'remotion';
import { HeroSound, SOUND_FPS, SOUND_SEC } from './HeroSound';
import { HeroAnim, HeroSheet, ANIM_FPS, ANIM_SEC, SHEET_W, SHEET_H } from './HeroPreview';

const HeroRoot: React.FC = () =>
  React.createElement(React.Fragment, null,
    React.createElement(Composition, { id: 'hero-anim', component: HeroAnim, fps: ANIM_FPS, width: 1080, height: 1920, durationInFrames: ANIM_FPS * ANIM_SEC }),
    React.createElement(Composition, { id: 'hero-sound', component: HeroSound, fps: SOUND_FPS, width: 1080, height: 1920, durationInFrames: Math.round(SOUND_FPS * SOUND_SEC) }),
    React.createElement(Composition, { id: 'hero-sheet', component: HeroSheet, fps: 30, width: SHEET_W, height: SHEET_H, durationInFrames: 30 }));

registerRoot(HeroRoot);
