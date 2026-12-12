// B8 (12.12) — вид A «Луч». Тёмный музейный зал и тёплый луч: фото-карточка в темноте, свет падает сверху слева; засечный шрифт тонкий, плашка — только волосяная рамка, акцент шампань. Движение медленное, без отскока.
// Подключение одной правкой в kit/core.tsx: заменить блок `export const LOOK = {…}` на `import { LOOK } from './looks/look-A'; export { LOOK };`
// Полное описание вида — SPEC (палитра, шрифты, плашка, субтитры, пометки, переход, пружины, зум, звуки); демо — LookDemo.tsx, композиция look-A.
import { LookSpec } from './spec';

export const SPEC: LookSpec = {
  "id": "A",
  "scrim": 0.55,
  "name": "Луч",
  "about": "Тёмный музейный зал и тёплый луч: фото-карточка в темноте, свет падает сверху слева; засечный шрифт тонкий, плашка — только волосяная рамка, акцент шампань. Движение медленное, без отскока.",
  "bg": {
    "mode": "blur",
    "dark": 0.3,
    "tint": [
      18,
      14,
      10
    ],
    "light": [
      0.18,
      0.05,
      0.85
    ]
  },
  "ink": "#F5EFE6",
  "muted": "rgba(245,239,230,0.68)",
  "accent": "#E3C28B",
  "capFont": "serif",
  "capWeight": 300,
  "plateFont": "serif",
  "card": {
    "x": 64,
    "y": 150,
    "w": 952,
    "h": 1100,
    "radius": 6,
    "border": "rgba(255,240,220,0.18)",
    "grade": {
      "sat": 0.86,
      "bright": 0.96,
      "warm": 0.06
    }
  },
  "shadow": [
    [
      0,
      2,
      4,
      0.4
    ],
    [
      0,
      14,
      30,
      0.38
    ],
    [
      0,
      48,
      110,
      0.55
    ]
  ],
  "plate": "hairline",
  "sub": "serif",
  "mark": "circle",
  "mark2": "line",
  "transition": "light",
  "tDur": 0.7,
  "spring": {
    "duration": 0.9,
    "bounce": 0.0
  },
  "enter": {
    "blur": 14,
    "scale": 0.96,
    "dy": 14
  },
  "exitK": 0.55,
  "zoom": {
    "a": 1.0,
    "b": 1.08,
    "parallax": 0.35
  },
  "sfx": "glass"
};

// LOOK — те же поля, что в kit/core.tsx: текущие элементы kit (плашка, выноска, субтитры, иконки) сразу берут новый вид
export const LOOK = {
  rough: 0,
  line: 0.45,
  glass: 'rgba(12,10,8,0.38)',
  glassBlur: 'blur(16px) saturate(1.05)',
  hairline: 'rgba(255,240,220,0.30)',
  shadow: '0px 2px 4px rgba(0,0,0,0.4), 0px 14px 30px rgba(0,0,0,0.38), 0px 48px 110px rgba(0,0,0,0.55)',
  textShadow: '0 1px 2px rgba(0,0,0,0.35), 0 8px 28px rgba(0,0,0,0.45)',
  white: '#F5EFE6',
  muted: 'rgba(245,239,230,0.68)',
  accent: '#E3C28B',
};
