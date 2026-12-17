// hero-sound (Нарек 17.12 04:01–04:02): превью «иконка + подложка + звук». 6 иконок-героев по 2 с поверх тёмного фото, светлого фото и пёстрой
// акварели (report/hero-icons/bg/*.jpg → public через hero_render.mjs --sound). Звук подмешивает tools/hero_sound_mix.py по ICON_SOUND (layouts.py).
import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { HeroIcon, HERO_ICONS, HeroId, EXIT_DUR } from '../HeroIcon';
import { HeroPlate } from '../../src/kit/Overlay';

export const SOUND_FPS = 30, SOUND_STEP = 2.0;
export const SOUND_ORDER: HeroId[] = ['family', 'house', 'build', 'question', 'time', 'loss'];
const BGS = ['dark', 'light', 'color', 'light', 'color', 'dark'];
const BG_RU: Record<string, string> = { dark: 'тёмное фото', light: 'светлое фото', color: 'пёстрая акварель' };
export const SOUND_SEC = SOUND_ORDER.length * SOUND_STEP;
const X = 540, Y = 760, SIZE = 340;

export const HeroSound: React.FC = () => {
  const t = useCurrentFrame() / SOUND_FPS;
  const i = Math.min(SOUND_ORDER.length - 1, Math.floor(t / SOUND_STEP));
  const id = SOUND_ORDER[i];
  const at = i * SOUND_STEP;
  const exitAt = SOUND_STEP - EXIT_DUR - 0.12;
  return (
    <AbsoluteFill style={{ background: '#111' }}>
      <Img src={staticFile(`${BGS[i]}.jpg`)} style={{ position: 'absolute', inset: 0, width: 1080, height: 1920, objectFit: 'cover' }} />
      <div style={{ position: 'absolute', inset: 0, filter: 'drop-shadow(0 4px 14px rgba(0,0,0,0.5))' }}>
        <HeroPlate x={X} y={Y} size={SIZE} at={at} exitAt={exitAt} />
        <HeroIcon id={id} look="A" x={X} y={Y} size={SIZE} at={at} exitAt={exitAt} ink="#F4ECDC" accent="#E8B57A" />
      </div>
      <div style={{ position: 'absolute', left: 0, width: 1080, top: 1250, textAlign: 'center', fontFamily: 'Helvetica Neue, Arial, sans-serif',
        fontSize: 44, fontWeight: 700, color: '#fff', textShadow: '0 2px 12px rgba(0,0,0,0.8)' }}>
        {HERO_ICONS[id].ru} · {BG_RU[BGS[i]]}
      </div>
    </AbsoluteFill>
  );
};
