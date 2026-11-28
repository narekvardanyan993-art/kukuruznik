// Единый стиль роликов chka.am (монтаж v3, 18.11; docs/MOTION-V3.md §3 п. 4–6, §4).
// Один файл: палитра (бумага, тушь, ОДИН акцент), два шрифта с армянским, графика интерфейса —
// уголки рамки, номер плана, подчёркивание «от руки», стрелка, полоса и круг акцента, частицы-пылинки.
// Моушн-графика кодом разрешена (CLAUDE.md §4, «Ролики»); рисунок и фото здания кодом не дорисовываются —
// всё ниже лежит РЯДОМ с картинкой (рамка, подпись, декор), а не внутри неё.
import React from 'react';
import { IOS, OUT, clamp01, lerp, sh } from './ease';

// ---------- палитра: почти монохром + один акцент (реф 1–5: акцент повторяется формой и словом) ----------
export const BRAND = {
  paper: '#F3EAD8',      // бумага сайта (фон под всем)
  paper2: '#FBF6EA',     // светлая бумага плашек
  ink: '#2A2420',        // тушь: текст, контуры
  ink2: 'rgba(42, 36, 32, 0.55)',  // мелкий декор
  accent: '#8A2C33',     // ОДИН акцент на ролик (сценарий может заменить своим: "brand": {"accent": "#…"} — цвет из рисунка)
};
export type Brand = typeof BRAND;

// ---------- два шрифта с армянским (OFL): заголовки-удары — Sans Black, связующие и цифры — Serif сайта ----------
// Файлы: engine/fonts/NotoSerif*.woff2 (сайт) и content/remotion/fonts/NotoSansArmenian-*.woff2 (fonts/extract_fonts.py).
// У Noto Sans Armenian нет латиницы и цифр — они берутся из Chka Serif (тот же стек).
export const SERIF = '"Chka Serif", "Noto Serif", Georgia, serif';
export const SANS = '"Chka Sans", "Chka Serif", "Noto Sans", sans-serif';
export const TYPE = {
  small: { font: SERIF, weight: 700, size: 64 },     // связующие слова 56–72 px (§4 slam)
  big: { font: SANS, weight: 900, size: 230 },       // ключевое слово 160–260 px, до ширины зоны
  label: { font: SANS, weight: 700, size: 40 },      // мелкий декор: номер плана, год-бирка
  count: { font: SERIF, weight: 700, size: 300 },    // год-счётчик
};

/** Тень букв на бумаге (как softText, но и для крупных — шире). */
export const inkShadow = (k = 1) => `0 1px 0 rgba(255,253,246,0.8), 0 ${3 * k}px ${5 * k}px ${sh(0.14)}, 0 ${10 * k}px ${26 * k}px ${sh(0.2)}`;

// ---------- уголки рамки: 4 «L» вокруг прямоугольника, входят лесенкой (3–5 кадров), живут с параллаксом ----------
// ---------- рамка: единая геометрия (пункт 2 починки монтажа, 28.11; отзыв Нарека «рамки не сходятся, чёрные квадратные углы») ----------
// Рамка = паспарту светлой бумаги (поле mat) со скруглением FRAME_R; картинка внутри — скругление КОНЦЕНТРИЧНО (FRAME_R − mat),
// поле одинаково толстое на всей длине и в углах. Уголки-скобки лежат на расстоянии CORNER_GAP от края рамки и повторяют её
// скругление (дуга радиусом FRAME_R + CORNER_GAP), а не стоят «L» в воздухе (было: box ± 24 px, «дыхание» ±6 px у каждого угла
// по-своему, прямой угол). Проверка — по DOM в каждом кадре (parts/Audit.tsx).
export const FRAME_R = 22;
export const CORNER_GAP = 12;
export const innerR = (R: number, mat: number) => Math.max(3, R - mat);

// box — ВНЕШНИЙ край рамки (паспарту), r — её скругление. Скобка входит снаружи (сдвиг 26 → 0 за 0,25 с) и садится ровно на CORNER_GAP;
// в покое не «дышит». Невидимый квадрат 1×1 `data-corner-pt` стоит в вершине скобки — по нему проверка меряет положение в кадре.
export const Corners: React.FC<{ box: number[]; t: number; color?: string; len?: number; w?: number; r?: number; gap?: number; tilted?: boolean }> = ({ box, t, color = BRAND.ink, len = 46, w = 5, r = FRAME_R, gap = CORNER_GAP, tilted }) => {
  const [x0, y0, x1, y1] = box;
  const pts: [number, number, number, number][] = [[x0, y0, 1, 1], [x1, y0, -1, 1], [x1, y1, -1, -1], [x0, y1, 1, -1]];
  return (
    <>
      {pts.map(([x, y, sx, sy], k) => {
        const p = OUT(clamp01((t - 0.05 - k * 0.06) / 0.25));
        if (p <= 0) return null;
        const b = gap + lerp(26, 0, p);                 // расстояние от края рамки: в покое ровно gap
        const rr = r + b, L = Math.max(len, rr + 12);   // дуга скобки концентрична рамке; ножки длиннее дуги
        const X = x - sx * b, Y = y - sy * b;
        const sweep = sx * sy > 0 ? 1 : 0;
        return (
          <svg key={k} data-corner={tilted ? 'tilted' : p >= 0.999 ? 'rest' : 'in'} data-gap={gap} style={{ position: 'absolute', left: 0, top: 0, width: 1, height: 1, overflow: 'visible', opacity: p }}>
            <path d={`M${X} ${Y + sy * L} L${X} ${Y + sy * rr} A${rr} ${rr} 0 0 ${sweep} ${X + sx * rr} ${Y} L${X + sx * L} ${Y}`} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />
            <rect data-corner-pt="1" x={X - 0.5} y={Y - 0.5} width={1} height={1} fill="none" />
          </svg>
        );
      })}
    </>
  );
};

// ---------- номер плана «03 / 08» и мелкая подпись (год, место) — мелкий декор интерфейса ----------
export const Label: React.FC<{ x: number; y: number; text: string; t: number; delay?: number; color?: string; size?: number; align?: 'left' | 'right' }> = ({ x, y, text, t, delay = 0.1, color = BRAND.ink2, size = TYPE.label.size, align = 'left' }) => {
  const p = OUT(clamp01((t - delay) / 0.28));
  if (p <= 0) return null;
  return (
    <div style={{
      position: 'absolute', left: align === 'left' ? x : undefined, right: align === 'right' ? 1080 - x : undefined, top: y,
      font: `${TYPE.label.weight} ${size}px/1 ${TYPE.label.font}`, letterSpacing: '0.14em', color, whiteSpace: 'nowrap',
      opacity: p, transform: `translateY(${lerp(16, 0, p) + 4 * Math.sin(t * 1.7)}px)`,
    }}>{text}</div>
  );
};

// ---------- подчёркивание «от руки»: рисуется слева направо (стрелки к ссылке — нельзя, §Г скилла) ----------
export const Underline: React.FC<{ x0: number; x1: number; y: number; t: number; at?: number; dur?: number; color?: string; w?: number }> = ({ x0, x1, y, t, at = 0, dur = 0.35, color = BRAND.accent, w = 9 }) => {
  const p = IOS(clamp01((t - at) / dur));
  if (p <= 0) return null;
  const L = x1 - x0;
  return (
    <svg style={{ position: 'absolute', left: x0, top: y - 14, width: L, height: 28, overflow: 'visible' }} viewBox={`0 0 ${L} 28`}>
      <path d={`M2 16 C ${L * 0.3} 9, ${L * 0.62} 22, ${L - 2} 11`} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round"
        pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - p} />
    </svg>
  );
};

// ---------- стрелка-указатель (к предмету на рисунке, НЕ к адресу сайта) ----------
export const Arrow: React.FC<{ x0: number; y0: number; x1: number; y1: number; t: number; at?: number; color?: string }> = ({ x0, y0, x1, y1, t, at = 0, color = BRAND.ink }) => {
  const p = IOS(clamp01((t - at) / 0.3));
  if (p <= 0) return null;
  const mx = (x0 + x1) / 2 + (y1 - y0) * 0.18, my = (y0 + y1) / 2 - (x1 - x0) * 0.18;
  const a = Math.atan2(y1 - my, x1 - mx), h = 26;
  return (
    <svg style={{ position: 'absolute', left: 0, top: 0, width: 1, height: 1, overflow: 'visible' }}>
      <path d={`M${x0} ${y0} Q${mx} ${my} ${x1} ${y1}`} fill="none" stroke={color} strokeWidth={6} strokeLinecap="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - p} />
      {p > 0.9 ? <path d={`M${x1 - h * Math.cos(a - 0.5)} ${y1 - h * Math.sin(a - 0.5)} L${x1} ${y1} L${x1 - h * Math.cos(a + 0.5)} ${y1 - h * Math.sin(a + 0.5)}`} fill="none" stroke={color} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" /> : null}
    </svg>
  );
};

// ---------- акцент формой: круг или полоса цвета акцента (реф 2: вырезка на красном круге) ----------
export const AccentDisc: React.FC<{ x: number; y: number; r: number; t: number; at?: number; color?: string; o?: number }> = ({ x, y, r, t, at = 0, color = BRAND.accent, o = 1 }) => {
  const p = IOS(clamp01((t - at) / 0.35));
  if (p <= 0) return null;
  const R = r * p * (1 + 0.03 * Math.sin(t * 1.9));   // круг «дышит» — тоже живой слой
  return <div style={{ position: 'absolute', left: x - R, top: y - R, width: 2 * R, height: 2 * R, borderRadius: '50%', background: color, opacity: o }} />;
};
export const AccentBar: React.FC<{ x0: number; x1: number; y: number; h: number; t: number; at?: number; color?: string; o?: number }> = ({ x0, x1, y, h, t, at = 0, color = BRAND.accent, o = 1 }) => {
  const p = IOS(clamp01((t - at) / 0.3));
  if (p <= 0) return null;
  return <div style={{ position: 'absolute', left: x0, top: y - h / 2, width: (x1 - x0) * p, height: h, background: color, opacity: o, transform: `translateX(${6 * Math.sin(t * 1.4)}px)` }} />;
};

// ---------- частицы-пылинки: медленно плывут над бумагой (не над рисунком — фигур в рисунке не рисуем) ----------
const rnd = (s: number) => { const x = Math.sin(s * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
export const Particles: React.FC<{ t: number; n?: number; seed?: number; color?: string; area?: number[] }> = ({ t, n = 14, seed = 1, color = BRAND.ink, area = [110, 270, 970, 1440] }) => (
  <>
    {Array.from({ length: n }, (_, k) => {
      const r0 = rnd(seed * 31 + k), r1 = rnd(seed * 17 + k * 3), r2 = rnd(seed * 7 + k * 11);
      const x = lerp(area[0], area[2], r0) + 40 * Math.sin(t * (0.6 + r2) + k);
      const y = lerp(area[3], area[1], (r1 + t * (0.05 + 0.06 * r2)) % 1);
      const d = 4 + 7 * r2;
      return <div key={k} style={{ position: 'absolute', left: x, top: y, width: d, height: d, borderRadius: '50%', background: color, opacity: 0.12 + 0.12 * r1 }} />;
    })}
  </>
);

// ---------- плашка-рамка вокруг картинки: бумажный край + мягкая тень (как карточки шаблона) ----------
export const frameShadow = (lift = 0) => `0 ${2 + 3 * lift}px ${4 + 4 * lift}px ${sh(0.16)}, 0 ${10 + 12 * lift}px ${28 + 24 * lift}px ${sh(0.26)}, 0 ${30 + 30 * lift}px ${70 + 40 * lift}px -12px ${sh(0.22)}`;
