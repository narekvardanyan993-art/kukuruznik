// A16 (12.12, решение Нарека 15:21): раскладки кадра на весь экран — «Стол» (table), «Кинетика» (kinetic), «Сплит» (split).
// Перенос эскизов B10 (Duet B, Python) в Remotion в «дорогом» качестве вида C «Галерея» (kit/looks/look-C): многослойные мягкие тени,
// пружины Apple (spec.ts appleSpring), шрифт проекта (Chka Sans / Chka Serif — армянский), палитра «Галереи», без пустых полей.
// Картинки — только настоящие (рисунки Gemini, архивные фото): код их кадрирует, двигает и режет буквами, но ничего не рисует.
// Сцена выбирает раскладку плана: {"layout": "table|kinetic|split", "dur", "props": {…}} — build_v2 рендерит композицию layout-<имя>.
// Звук на каждом появлении/переходе: времена событий считает tools/layouts.py (те же props) → "sfx" плана (docs/STUDIO.md §10).
// Старая раскладка «отпечаток сверху + пустая стена снизу» запрещена гейтом С29 (tools/studio_law.py).
import React from 'react';
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { SPEC } from '../kit/looks/look-C';
import { appleSpring, Shadow } from '../kit/looks/spec';
import { clamp01 } from '../kit/core';
export { useSPFonts as useLayoutFonts } from '../setpieces/common';
export type { SPProps } from '../setpieces/common';

export const W = 1080, H = 1920;
export const WALL_RGB = (SPEC.bg.color || [239, 236, 230]).join(',');
export const WALL = `rgb(${WALL_RGB})`;
export const INK = SPEC.ink;            // #1E1B18
export const MUTED = SPEC.muted;        // #655E56
export const ACC = SPEC.accent;         // #8E3B2E
export const CARD = '#FBFAF7';          // паспарту / карточка
export const LIGHT_INK = '#F7F3EA';     // текст поверх картинки
export const SERIF = '"Chka Serif", "Noto Serif Armenian", Georgia, serif';
export const SANS = '"Chka Sans", "Noto Sans Armenian", "Helvetica Neue", Arial, sans-serif';
// безопасная зона TikTok (kit/audit.tsx ZONE_V2): текст x 110–970, y 270–1440; на высотах 820–1440 — не правее 840
export const ZONE = { x0: 110, x1: 970, y0: 270, y1: 1440, btnY: 820, btnX: 840 };

// путь картинки: build_v2 кладёт её в public/ и пишет относительный путь; http(s) — как есть (только для пробных кадров)
export const pic = (s: string) => (/^(https?:|data:)/.test(s) ? s : staticFile(s));

// тень предмета: лежит (p = 1) — тень «Галереи» (контактная + средняя + длинная); в воздухе (p = 0) — выше, мягче, дальше
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const shadowAt = (p: number, layers: Shadow[] = SPEC.shadow, tint = '40,30,20') => {
  const k = clamp01(p);
  return layers.map(([x, y, b, a]) => `${x}px ${lerp(y * 2.6, y, k).toFixed(1)}px ${lerp(b * 2.2, b, k).toFixed(1)}px rgba(${tint},${lerp(a * 0.7, a, k).toFixed(3)})`).join(', ');
};
export const SHADOW = shadowAt(1);

// пружина появления: 0 до at, дальше 0→1 (bounce 0 — без отскока, как у вида C; предметам на столе — лёгкий отскок)
export const enter = (t: number, at: number, fps: number, bounce = SPEC.spring.bounce, k = 1) =>
  t < at ? 0 : appleSpring(Math.round((t - at) * fps), fps, { duration: SPEC.spring.duration, bounce }, k);
// плавная доля 0→1 за dur с от at
export const ramp = (t: number, at: number, dur: number) => clamp01((t - at) / Math.max(1e-6, dur));
export const smooth = (x: number) => { const k = clamp01(x); return k * k * (3 - 2 * k); };

// v4 Конд (15.12, эталоны Нарека report/refs/narek-README.md): тёмная поверхность для смены полярности (приём 2) — тот же свет «Галереи»,
// только тушь становится светом; акцент на тёмном — тёплая охра (у #8E3B2E на угле нет контраста)
export const DARK = '#16130F';
export const DARK_ACC = '#D9A46A';

// приём 1 «чертёжная сетка»: тонкие направляющие 1 px (8–10 %), два концентрических круга вокруг центра слова, крестики-метки по углам,
// мелкий индекс по верхнему краю (декор, вне аудита текста). Это моушн-графика кадра, не рисунок здания (CLAUDE.md §4: ролики).
export const Grid: React.FC<{ dark?: boolean; index?: string; t?: number; cx?: number; cy?: number }> = ({ dark, index, t = 0, cx = W / 2, cy = 760 }) => {
  const c = dark ? '247,243,234' : '30,27,24';
  const a = dark ? 0.11 : 0.09;
  const xs = [110, 360, 540, 720, 970], ys = [270, 520, 760, 1000, 1240, 1440];
  const drift = Math.sin(t * 0.6) * 4;                  // сетка «дышит» на 4 px — фон не стоит (R30), но не отвлекает
  const cross = (x: number, y: number, k: number) => (
    <g key={k} stroke={`rgba(${c},${a * 2.4})`} strokeWidth={1.4}><line x1={x - 14} x2={x + 14} y1={y} y2={y} /><line x1={x} x2={x} y1={y - 14} y2={y + 14} /></g>
  );
  return (
    <AbsoluteFill data-noaudit="" style={{ pointerEvents: 'none' }}>
      <svg width={W} height={H} style={{ position: 'absolute', left: 0, top: 0 }}>
        <g transform={`translate(0 ${drift.toFixed(2)})`}>
          {xs.map((x) => <line key={'x' + x} x1={x} x2={x} y1={0} y2={H} stroke={`rgba(${c},${a})`} strokeWidth={1} />)}
          {ys.map((y) => <line key={'y' + y} x1={0} x2={W} y1={y} y2={y} stroke={`rgba(${c},${a})`} strokeWidth={1} />)}
          <circle cx={cx} cy={cy} r={330} fill="none" stroke={`rgba(${c},${a * 1.1})`} strokeWidth={1} />
          <circle cx={cx} cy={cy} r={470} fill="none" stroke={`rgba(${c},${a * 0.8})`} strokeWidth={1} strokeDasharray="4 10" />
          {[[110, 270], [970, 270], [110, 1440], [970, 1440]].map(([x, y], k) => cross(x, y, k))}
        </g>
      </svg>
      {index ? (
        <div style={{ position: 'absolute', left: 110, top: 214, width: 860, display: 'flex', justifyContent: 'space-between', fontFamily: SANS, fontWeight: 500,
          fontSize: 22, letterSpacing: 3, color: `rgba(${c},0.42)` }}>
          {index.split('|').map((x, i) => <span key={i}>{x.trim()}</span>)}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

// приём 5 «гобо»: на стену падает свет окна музея — четыре стекла переплёта, косо и мягко (размытие 18 px), едва качается;
// на тёмной стене — тёплый лунный отсвет. Декор вне аудита текста.
export const Gobo: React.FC<{ t?: number; dark?: boolean; x?: number; y?: number }> = ({ t = 0, dark, x = 560, y = 120 }) => {
  const sway = Math.sin(t * 0.7) * 12;
  const col = dark ? 'rgba(255,220,170,0.07)' : 'rgba(255,252,244,0.55)';
  const shade = dark ? 'rgba(0,0,0,0)' : 'rgba(60,45,30,0.05)';
  const pane = (px: number, py: number) => <div key={px + '-' + py} style={{ position: 'absolute', left: px, top: py, width: 190, height: 270, background: col }} />;
  return (
    <AbsoluteFill data-noaudit="" style={{ pointerEvents: 'none', background: shade }}>
      <div style={{ position: 'absolute', left: x, top: y, width: 420, height: 580, filter: 'blur(18px)',
        transform: `translateX(${sway.toFixed(1)}px) skewX(-18deg) rotate(-8deg)` }}>
        {pane(0, 0)}{pane(220, 0)}{pane(0, 300)}{pane(220, 300)}
      </div>
    </AbsoluteFill>
  );
};

// стена «Галереи»: свет сверху, тени по углам (как setpieces/kond.tsx Wall); tone — другой цвет поверхности (стол); dark — тёмная полярность
export const Wall: React.FC<{ tone?: string; dark?: boolean }> = ({ tone, dark }) => (
  <AbsoluteFill style={{ background: tone || (dark ? DARK : WALL) }}>
    <AbsoluteFill style={{ background: dark ? 'radial-gradient(ellipse 80% 55% at 50% -5%, rgba(255,214,150,0.10), rgba(255,214,150,0) 70%)'
      : 'radial-gradient(ellipse 80% 55% at 50% -5%, rgba(255,255,255,0.55), rgba(255,255,255,0) 70%)' }} />
    <AbsoluteFill style={{ background: `radial-gradient(ellipse 120% 90% at 50% 40%, rgba(0,0,0,0) 55%, rgba(${dark ? '0,0,0,0.5' : '40,30,20,0.22'}) 100%)` }} />
  </AbsoluteFill>
);

// настоящая картинка «cover» в рамке родителя; focus — точка картинки (доли), которая остаётся в кадре
export const Photo: React.FC<{ src: string; focus?: [number, number]; style?: React.CSSProperties; grade?: string }> = ({ src, focus = [0.5, 0.5], style, grade }) => (
  <Img src={pic(src)} style={{ position: 'absolute', left: 0, top: 0, width: '100%', height: '100%', objectFit: 'cover',
    objectPosition: `${(focus[0] * 100).toFixed(1)}% ${(focus[1] * 100).toFixed(1)}%`, filter: grade, ...style }} />
);

// полоса под субтитры kit (y по умолчанию 1150–1420): светлая подложка БЕЗ размытия (16.12, отзыв Нарека: размытие поверх фото закрывало кадр), чтобы тушь субтитров читалась
export const SubBand: React.FC<{ band?: [number, number] | false; a?: number }> = ({ band, a = 1 }) => {
  if (band === false) return null;
  const [y0, y1] = band || [1150, 1420];
  return (
    <div style={{ position: 'absolute', left: 0, top: y0, width: W, height: y1 - y0, opacity: a,
      background: `linear-gradient(rgba(${WALL_RGB},0) 0%, rgba(${WALL_RGB},0.84) 22%, rgba(${WALL_RGB},0.84) 78%, rgba(${WALL_RGB},0) 100%)` }} />
  );
};
