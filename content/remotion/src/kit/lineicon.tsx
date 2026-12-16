// Конд v7 (выбор Нарека 16.12 18:40): иконка слоя kit — стиль A (Lucide-линия) из библиотеки content/remotion/icons/.
// Заменяет InkIcon (icons.tsx: «тушь», кран и бульдозер нарисованы вручную) — он лежит как был, но в ролики больше не идёт.
// Смысл с анимацией (useAnimations MIT / своя «рисуется штрихом» по путям Tabler) — Lottie играет с момента at;
// смысл без Lottie — статичная линия рисуется штрихом. Имя — смысл словаря (place, year, family, house, build, question, time,
// photo, arch, arrow, shock) или старое имя kit (pin, clock, document, crane, hammer, bulldozer, key, eye, heart, stamp → icons/dict.json kit_alias).
// <LineIcon name="place" x y size at dur out color /> — x, y — центр; size — размер линии иконки (сетка 24), как было у InkIcon.
import React from 'react';
import { Sequence, useCurrentFrame, useVideoConfig } from 'remotion';
import { DrawnIcon, LottieIcon, iconId, hasLottie, LOOK_DEFAULT } from '../../icons/ChkaIcon';
import { easeOut, prog } from './core';

type Props = { name: string; x: number; y: number; size?: number; at?: number; dur?: number; out?: number; color?: string };

const isLight = (c: string) => {
  const m = /^#?([0-9a-f]{6})$/i.exec(c.trim());
  if (!m) return false;
  const n = parseInt(m[1], 16);
  return 0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255) > 150;
};

export const LineIcon: React.FC<Props> = ({ name, x, y, size = 150, at = 0, dur = 1.0, out, color = '#1E1B18' }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const id = iconId(name, 'kit');
  const fade = out !== undefined ? 1 - prog(t, out, 0.3) : 1;
  if (!id || t < at || fade <= 0) return null;
  const D = Math.max(0.6, Math.min(1.2, dur));
  const pop = easeOut(prog(t, at, 0.32));                       // заметное проявление: масштаб 0,6→1 за 0,32 с, без пружины (16.12, отзыв Нарека: иконки были почти не видны)
  const box = size * 32 / 24;                                   // холст Lottie 32 с полем 4 — линия того же размера, что сетка 24
  const shadow = isLight(color) ? 'drop-shadow(0 3px 10px rgba(0,0,0,0.45))' : undefined;
  const wrap: React.CSSProperties = {
    position: 'absolute', left: x - box / 2, top: y - box / 2, width: box, height: box, opacity: fade * pop,
    transform: `scale(${(0.6 + 0.4 * pop) * (0.94 + 0.06 * fade)})`, transformOrigin: '50% 50%', filter: shadow,
  };
  if (hasLottie(id)) {
    return (
      <div style={wrap} data-icon={id}>
        <Sequence from={Math.round(at * fps)} layout="none">
          <LottieIcon id={id} size={box} color={color} />
        </Sequence>
      </div>
    );
  }
  const k = easeOut(prog(t, at, D * 0.6));
  return (
    <div style={{ ...wrap, display: 'flex', alignItems: 'center', justifyContent: 'center' }} data-icon={id}>
      <DrawnIcon id={id} k={k} look={LOOK_DEFAULT} size={size} color={color} />
    </div>
  );
};
