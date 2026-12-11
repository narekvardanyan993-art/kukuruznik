// kit (A6) — ядро библиотеки моушн-элементов chka.am: шрифты, цвета, плавности, фильтр пера.
// Стиль с M2 (11.12, отзыв Нарека «текстура древняя»): «дорогой» и чистый — стекло и волосяные линии поверх фото, мягкий свет и тени,
// много воздуха; тушь и бумага — только акцент (одно слово, одна линия), не фон. Шероховатость пера — LOOK.rough (0 = чистая линия). Всё видимое здесь — графика кодом (CLAUDE.md §4, исключение для роликов);
// здания и фото кодом не дорисовываются — их показывает PhotoCamera (camera.tsx) как есть.
import React, { useEffect, useState } from 'react';
import { continueRender, delayRender, staticFile, Easing } from 'remotion';

export const SERIF = '"Chka Serif", "Noto Serif Armenian", Georgia, serif';
export const SANS = '"Chka Sans", "Noto Sans Armenian", "Helvetica Neue", Arial, sans-serif';

// палитра: тушь на бумаге и «светлая тушь» поверх тёмных фото
export const INK = '#1f1813';          // тушь
export const INK_LIGHT = '#f4ecdc';    // светлая тушь / мел — поверх фото
export const PAPER = '#efe5d0';        // музейная бумага
export const PAPER_DARK = '#d9ccb0';
export const ACCENT = '#c9973f';       // охра — ключевое слово, акцент (одна на ролик)
export const RUST = '#9c3b26';         // киноварь — печать, «стоп», тревога

// M2: «чистый» вид. Стекло — тёмная полупрозрачная плашка с размытием фона; волосяная линия по краю; мягкая тень.
export const LOOK = {
  rough: 0,                                   // 0 — линия без рваного края (было 1 — «перо по бумаге», вариация 'ink')
  line: 0.5,                                  // множитель толщины линий пометок (обвод, стрелка, иконки)
  glass: 'rgba(16,14,12,0.46)',
  glassBlur: 'blur(18px) saturate(1.1)',
  hairline: 'rgba(255,250,240,0.28)',
  shadow: '0 18px 48px rgba(0,0,0,0.28)',
  textShadow: '0 1px 2px rgba(0,0,0,0.35), 0 6px 24px rgba(0,0,0,0.35)',
  white: '#f7f3ec',
  muted: 'rgba(247,243,236,0.72)',
};

const FONTS = [
  { family: 'Chka Serif', weight: '100 900', file: 'NotoSerifArmenian-var.woff2' },
  { family: 'Chka Serif', weight: '100 900', file: 'NotoSerif-latin-var.woff2' },
  { family: 'Chka Sans', weight: '500', file: 'NotoSansArmenian-Medium.woff2' },
  { family: 'Chka Sans', weight: '700', file: 'NotoSansArmenian-Bold.woff2' },
];

export const useKitFonts = () => {
  const [h] = useState(() => delayRender('kit-fonts'));
  const [ok, setOk] = useState(false);
  useEffect(() => {
    Promise.all(FONTS.map(async (f) => {
      const ff = new FontFace(f.family, `url(${staticFile('content/remotion/fonts/' + f.file)}) format("woff2")`, { weight: f.weight });
      await ff.load();
      (document as any).fonts.add(ff);
    })).then(() => { setOk(true); continueRender(h); }).catch(() => { setOk(true); continueRender(h); });
  }, [h]);
  return ok;
};

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const easeOut = (x: number) => Easing.bezier(0.22, 1, 0.36, 1)(clamp01(x));       // мягкий выход — появление
export const easeInOut = (x: number) => Easing.bezier(0.65, 0, 0.35, 1)(clamp01(x));     // камера, переходы — без рывка
export const easeIn = (x: number) => Easing.bezier(0.55, 0, 1, 0.45)(clamp01(x));
export const prog = (t: number, at: number, dur: number) => clamp01((t - at) / Math.max(1e-6, dur));
// детерминированный «случай»: кадр при повторном рендере всегда тот же
export const rnd = (n: number) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
// гладкий шум 1D (для дрожания руки и рваных краёв): значения −1…1
export const noise1 = (x: number, seed = 0) => {
  const i = Math.floor(x), f = x - i;
  const a = rnd(i + seed * 101.3) * 2 - 1, b = rnd(i + 1 + seed * 101.3) * 2 - 1;
  const u = f * f * (3 - 2 * f);
  return a + (b - a) * u;
};

// «Перо»: неровный край линии — турбулентность + смещение. Масштаб в пикселях экрана (фильтр ставится на группу на экране).
export const InkFilter: React.FC<{ id: string; seed?: number; scale?: number; freq?: number }> = ({ id, seed = 3, scale = 2.4, freq = 0.035 }) => (LOOK.rough <= 0 ? (
  <filter id={id}><feOffset dx={0} dy={0} /></filter>
) : (
  <filter id={id} x="-10%" y="-10%" width="120%" height="120%">
    <feTurbulence type="fractalNoise" baseFrequency={freq} numOctaves={2} seed={seed} result="n" />
    <feDisplacementMap in="SourceGraphic" in2="n" scale={scale * LOOK.rough} xChannelSelector="R" yChannelSelector="G" />
  </filter>
));

// звук-событие элемента (A7 — карта звуков; файлы — content/sfx/, db — относительно голоса 0 dB)
export type SfxEvent = { event: string; file: string; at: number; db: number };
