// icons-1612: иконки роликов по смыслу — статичная (4 стиля на выбор Нарека) и анимированная (Lottie через @remotion/lottie).
// Данные собирает icons/build_icons.mjs из словаря icons/dict.json; цвет по умолчанию — вид C «Галерея» (ink #1E1B18, акцент #8E3B2E).
// В ролики НЕ встроено (ждёт выбора стиля): <StaticIcon id="place" look="A" size={96} />, <LottieIcon id="build" size={120} />.
import React, { useMemo } from 'react';
import { Lottie } from '@remotion/lottie';
import { STATIC, STYLES, IconStyle } from './static';
import { LOTTIE } from './lottie';

export const C_INK = '#1E1B18';
export const C_MUTED = '#655E56';
export const C_ACCENT = '#8E3B2E';
export const C_WALL = 'rgb(239, 236, 230)';

export type IconId = keyof typeof STATIC;

export const StaticIcon: React.FC<{ id: IconId; look?: IconStyle; size?: number; color?: string; accent?: string; style?: React.CSSProperties }> = ({
  id, look = 'A', size = 96, color = C_INK, accent = C_ACCENT, style,
}) => {
  const d = STATIC[id][look];
  const html = d.body.replace(/__ACCENT__/g, accent);
  const stroke = d.mode === 'stroke';
  return (
    <svg width={size} height={size} viewBox={d.vb} style={style}
      fill={stroke ? 'none' : color} stroke={stroke ? color : 'none'} strokeWidth={stroke ? STYLES[look].stroke : undefined}
      strokeLinecap="round" strokeLinejoin="round" dangerouslySetInnerHTML={{ __html: html }} />
  );
};

const hexToLottie = (hex: string) => {
  const n = parseInt(hex.replace('#', ''), 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255, 1];
};
const recolor = (o: any, c: number[]): void => {
  if (Array.isArray(o)) { o.forEach((x) => recolor(x, c)); return; }
  if (!o || typeof o !== 'object') return;
  if ((o.ty === 'st' || o.ty === 'fl') && o.c && o.c.a === 0) o.c.k = c;
  for (const v of Object.values(o)) recolor(v, c);
};

// Lottie играет от начала своей <Sequence>; loop=false — держит последний кадр.
export const LottieIcon: React.FC<{ id: IconId; size?: number; color?: string; loop?: boolean; playbackRate?: number; style?: React.CSSProperties }> = ({
  id, size = 120, color = C_INK, loop = false, playbackRate = 1, style,
}) => {
  const data = useMemo(() => {
    const a = JSON.parse(JSON.stringify(LOTTIE[id]));
    if (color.toUpperCase() !== C_INK) recolor(a, hexToLottie(color));
    return a;
  }, [id, color]);
  return <Lottie animationData={data} loop={loop} playbackRate={playbackRate} style={{ width: size, height: size, ...style }} />;
};
