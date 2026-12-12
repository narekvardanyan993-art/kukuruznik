// B8 (12.12) — вид D «Ночь». Кино в темноте: фото в холодном пятне света, края уходят в черноту; рубленый шрифт капителью с разрядкой, тонкая холодная линия-акцент. Движение тяжёлое и медленное, переход — уход в темноту с расфокусом.
// Подключение одной правкой в kit/core.tsx: заменить блок `export const LOOK = {…}` на `import { LOOK } from './looks/look-D'; export { LOOK };`
// Полное описание вида — SPEC (палитра, шрифты, плашка, субтитры, пометки, переход, пружины, зум, звуки); демо — LookDemo.tsx, композиция look-D.
import { LookSpec } from './spec';

export const SPEC: LookSpec = {
  "id": "D",
  "scrim": 0.6,
  "name": "Ночь",
  "about": "Кино в темноте: фото в холодном пятне света, края уходят в черноту; рубленый шрифт капителью с разрядкой, тонкая холодная линия-акцент. Движение тяжёлое и медленное, переход — уход в темноту с расфокусом.",
  "bg": {
    "mode": "dark",
    "color": [
      7,
      8,
      11
    ],
    "light": [
      0.5,
      0.35,
      0.5
    ]
  },
  "ink": "#E9EEF2",
  "muted": "rgba(233,238,242,0.62)",
  "accent": "#9ED9E6",
  "capFont": "sans",
  "capWeight": 700,
  "plateFont": "sans",
  "card": {
    "x": 48,
    "y": 150,
    "w": 984,
    "h": 1110,
    "radius": 18,
    "border": "rgba(200,230,240,0.10)",
    "grade": {
      "sat": 0.62,
      "bright": 0.92,
      "warm": -0.08
    }
  },
  "shadow": [
    [
      0,
      2,
      4,
      0.55
    ],
    [
      0,
      16,
      36,
      0.5
    ],
    [
      0,
      60,
      130,
      0.7
    ]
  ],
  "plate": "caps",
  "sub": "underline",
  "mark": "corners",
  "mark2": "tick",
  "transition": "dark",
  "tDur": 0.8,
  "spring": {
    "duration": 1.1,
    "bounce": 0.0
  },
  "enter": {
    "blur": 18,
    "scale": 0.96,
    "dy": 0
  },
  "exitK": 0.55,
  "zoom": {
    "a": 1.0,
    "b": 1.12,
    "parallax": 0.6
  },
  "sfx": "drops"
};

// LOOK — те же поля, что в kit/core.tsx: текущие элементы kit (плашка, выноска, субтитры, иконки) сразу берут новый вид
export const LOOK = {
  rough: 0,
  line: 0.45,
  glass: 'rgba(6,8,12,0.55)',
  glassBlur: 'blur(20px) saturate(0.9)',
  hairline: 'rgba(200,230,240,0.18)',
  shadow: '0px 2px 4px rgba(0,0,0,0.55), 0px 16px 36px rgba(0,0,0,0.5), 0px 60px 130px rgba(0,0,0,0.7)',
  textShadow: '0 1px 2px rgba(0,0,0,0.35), 0 8px 28px rgba(0,0,0,0.45)',
  white: '#E9EEF2',
  muted: 'rgba(233,238,242,0.62)',
  accent: '#9ED9E6',
};
