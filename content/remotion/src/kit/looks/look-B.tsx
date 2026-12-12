// B8 (12.12) — вид B «Стекло». Как интерфейс iOS: фото на скруглённой карточке, плашки и субтитры — матовое стекло-капсулы, рубленый шрифт, мягкий синий акцент. Пружины быстрые и точные, едва заметный отскок; переход — карточки, как переключение приложений.
// Подключение одной правкой в kit/core.tsx: заменить блок `export const LOOK = {…}` на `import { LOOK } from './looks/look-B'; export { LOOK };`
// Полное описание вида — SPEC (палитра, шрифты, плашка, субтитры, пометки, переход, пружины, зум, звуки); демо — LookDemo.tsx, композиция look-B.
import { LookSpec } from './spec';

export const SPEC: LookSpec = {
  "id": "B",
  "scrim": 0.25,
  "name": "Стекло",
  "about": "Как интерфейс iOS: фото на скруглённой карточке, плашки и субтитры — матовое стекло-капсулы, рубленый шрифт, мягкий синий акцент. Пружины быстрые и точные, едва заметный отскок; переход — карточки, как переключение приложений.",
  "bg": {
    "mode": "blur",
    "dark": 0.55,
    "tint": [
      20,
      24,
      30
    ],
    "light": [
      0.5,
      0.0,
      0.45
    ]
  },
  "ink": "#FFFFFF",
  "muted": "rgba(255,255,255,0.72)",
  "accent": "#9CC8FF",
  "capFont": "sans",
  "capWeight": 500,
  "plateFont": "sans",
  "card": {
    "x": 72,
    "y": 160,
    "w": 936,
    "h": 1080,
    "radius": 46,
    "border": "rgba(255,255,255,0.22)",
    "grade": {
      "sat": 0.95,
      "bright": 1.0,
      "warm": -0.03
    }
  },
  "shadow": [
    [
      0,
      1,
      3,
      0.22
    ],
    [
      0,
      10,
      26,
      0.26
    ],
    [
      0,
      36,
      90,
      0.36
    ]
  ],
  "plate": "glass",
  "sub": "pill",
  "mark": "focus",
  "mark2": "pin",
  "transition": "stack",
  "tDur": 0.6,
  "spring": {
    "duration": 0.55,
    "bounce": 0.08
  },
  "enter": {
    "blur": 10,
    "scale": 0.96,
    "dy": 24
  },
  "exitK": 0.5,
  "zoom": {
    "a": 1.0,
    "b": 1.1,
    "parallax": 0.5
  },
  "sfx": "ios"
};

// LOOK — те же поля, что в kit/core.tsx: текущие элементы kit (плашка, выноска, субтитры, иконки) сразу берут новый вид
export const LOOK = {
  rough: 0,
  line: 0.6,
  glass: 'rgba(255,255,255,0.16)',
  glassBlur: 'blur(24px) saturate(1.4)',
  hairline: 'rgba(255,255,255,0.35)',
  shadow: '0px 1px 3px rgba(0,0,0,0.22), 0px 10px 26px rgba(0,0,0,0.26), 0px 36px 90px rgba(0,0,0,0.36)',
  textShadow: '0 1px 2px rgba(0,0,0,0.35), 0 8px 28px rgba(0,0,0,0.45)',
  white: '#FFFFFF',
  muted: 'rgba(255,255,255,0.72)',
  accent: '#9CC8FF',
};
