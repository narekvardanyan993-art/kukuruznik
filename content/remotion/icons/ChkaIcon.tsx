// icons-1612: иконки роликов по смыслу — статичная (4 стиля на выбор Нарека) и анимированная (Lottie через @remotion/lottie).
// Данные собирает icons/build_icons.mjs из словаря icons/dict.json; цвет по умолчанию — вид C «Галерея» (ink #1E1B18, акцент #8E3B2E).
// Конд v7 (выбор Нарека 16.12 18:40 — стиль A, Lucide-линия): встроено в kit (src/kit/lineicon.tsx, el: "icon") и в старый шаблон (parts/Items.tsx).
// <StaticIcon id="place" look="A" size={96} />, <DrawnIcon id="pen" k={0.5} />, <LottieIcon id="build" size={120} />; старое имя → смысл — iconId().
import React, { useMemo } from 'react';
import { Lottie } from '@remotion/lottie';
import { STATIC, STYLES, IconStyle } from './static';
import { LOTTIE } from './lottie';
import DICT from './dict.json';

export const LOOK_DEFAULT: IconStyle = 'A';          // выбор Нарека 16.12 18:40
// имя значка (смысл словаря или старое имя kit / старого шаблона) → id словаря; нет смысла — null
export const iconId = (name: string, from: 'kit' | 'items' = 'kit'): IconId | null => {
  if (name in STATIC) return name as IconId;
  const al = (from === 'kit' ? (DICT as any).kit_alias : (DICT as any).items_alias) as Record<string, string>;
  const id = al?.[name];
  return id && id in STATIC ? (id as IconId) : null;
};
export const hasLottie = (id: IconId) => Boolean((LOTTIE as any)[id]);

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

// Конд v7: та же статичная иконка, но «рисуется штрихом» — k 0…1 (каждый элемент пути с нахлёстом, как перо по линии).
// Только линейные стили (A, C); у заливочных (B, D) — просто проявление.
export const DrawnIcon: React.FC<{ id: IconId; k: number; look?: IconStyle; size?: number; color?: string; accent?: string; style?: React.CSSProperties }> = ({
  id, k, look = 'A', size = 96, color = C_INK, accent = C_ACCENT, style,
}) => {
  const d = STATIC[id][look];
  if (d.mode !== 'stroke') return <div style={{ opacity: Math.max(0, Math.min(1, k)) }}><StaticIcon id={id} look={look} size={size} color={color} accent={accent} style={style} /></div>;
  const parts = d.body.match(/<(path|circle|rect|line|polyline|polygon|ellipse)\b/g) || [];
  const n = Math.max(1, parts.length);
  let j = 0;
  const html = d.body.replace(/<(path|circle|rect|line|polyline|polygon|ellipse)\b/g, (_m, tag) => {
    const kk = Math.max(0, Math.min(1, k * (n * 0.6 + 0.4) - j * 0.6));   // элементы по очереди, нахлёст 40 %
    j += 1;
    return `<${tag} pathLength="1" stroke-dasharray="${kk.toFixed(4)} 1.02"`;
  });
  return (
    <svg width={size} height={size} viewBox={d.vb} style={style} fill="none" stroke={color} strokeWidth={STYLES[look].stroke}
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
