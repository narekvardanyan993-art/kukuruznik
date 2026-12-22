// Общее для двух крючков: мир «живой карты» (палитра, свет, тени, зерно, шрифты — как в ../Karta.tsx, сам он не трогается),
// кривые без перелёта, штемпель «ԱՐԳԵԼԵՑԻՆ», плашки. Всё видимое — моушн-графика поверх свободных данных карт.
import React from 'react';
import { AbsoluteFill, Easing, staticFile } from 'remotion';

export type Pt = [number, number];

// ---------- кривые ----------
export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const seg = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
export const smoother = (x: number) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
const CRIT_X = 7.4, CRIT_N = 1 - (1 + CRIT_X) * Math.exp(-CRIT_X);
export const crit = (t: number, dur: number) => { if (t <= 0) return 0; if (t >= dur) return 1; const x = (t / dur) * CRIT_X; return (1 - (1 + x) * Math.exp(-x)) / CRIT_N; };
export const outEase = Easing.bezier(0.16, 1, 0.3, 1);       // быстрый старт, мягкая посадка
export const fallEase = Easing.bezier(0.55, 0, 0.9, 0.45);    // падение штемпеля: разгон до удара
export const bigEase = Easing.bezier(0.45, 0, 0.12, 1);

// ---------- палитра «живой карты» + ночь и свет сцены ----------
export const C = {
  paper: '#efe5d1', paper2: '#e6d8bd', land: '#efe5d1', sea: '#a9c2c4', sea2: '#c3d4d3', coast: '#8fa9ab',
  casing: '#b89c72', road: '#fffaf0', major: '#f6d9a0', majorCase: '#b0844a', park: '#c7cf9f', water: '#93b2b8', water2: '#b7ccce',
  roof: '#fbf5e9', wallL: '#e0cca9', wallD: '#c4a97f',
  ink: '#1d1714', accent: '#c8412b', accentD: '#9e2c1c', cream: '#fbf5e9',
  night: 'rgba(24,18,30,', light: '#ffd58a', lightHot: '#fff1cf',
};
export const SHADOW_STACK = '0 1px 1px rgba(40,25,10,.20), 0 7px 8px rgba(40,25,10,.16), 0 26px 30px rgba(40,25,10,.20), 0 60px 70px rgba(40,25,10,.24)';
export const shadowAt = (lift: number) => // тень от высоты: на весу шире и мягче, на бумаге — плотная
  `0 ${1 + lift * 6}px ${1 + lift * 8}px rgba(40,25,10,${0.22 - lift * 0.08}), 0 ${7 + lift * 30}px ${8 + lift * 40}px rgba(40,25,10,${0.18 - lift * 0.06}), 0 ${26 + lift * 60}px ${30 + lift * 70}px rgba(40,25,10,${0.2 - lift * 0.08})`;

// ---------- шрифты (OFL, content/remotion/fonts) ----------
const FONTS: [string, string, string][] = [
  ['KArmBlack', 'NotoSansArmenian-Black.woff2', '900'],
  ['KArmMed', 'NotoSansArmenian-Medium.woff2', '500'],
  ['KArmSerif', 'NotoSerifArmenian-var.woff2', '100 900'],
  ['KSerif', 'NotoSerif-latin-var.woff2', '100 900'],
];
let fontsReady: Promise<void> | null = null;
export function loadFonts() {
  if (!fontsReady) fontsReady = Promise.all(FONTS.map(async ([fam, file, w]) => {
    const f = new FontFace(fam, `url(${staticFile('fonts/' + file)})`, { weight: w });
    await f.load(); (document.fonts as any).add(f);
  })).then(() => undefined);
  return fontsReady;
}

export const pathOf = (p: Pt[], close = false) => {
  let d = 'M' + p[0][0] + ' ' + p[0][1];
  for (let i = 1; i < p.length; i++) d += 'L' + p[i][0] + ' ' + p[i][1];
  return close ? d + 'Z' : d;
};

// ---------- штемпель: падает с высоты (тень сжимается), удар — короткое сжатие, потом стоит ----------
// k — время от удара (с): < 0 падение (от −0,28), ≥ 0 удар и покой
export const Stamp: React.FC<{ k: number; x: number; y: number; rot: number; text: string; size?: number; sub?: string }> = ({ k, x, y, rot, text, size = 92, sub }) => {
  if (k < -0.28) return null;
  const fall = k < 0 ? fallEase(seg(k, -0.28, 0)) : 1;
  const lift = 1 - fall;
  const squash = k >= 0 ? 1 - 0.035 * Math.sin(Math.PI * seg(k, 0, 0.12)) : 1; // удар: на 0,12 с вдавился и встал
  const sc = lerp(1.55, 1, fall) * squash;
  const ink = k >= 0 ? 1 - 0.1 * seg(k, 0, 0.5) : 1; // краска чуть впиталась в бумагу
  return (
    <div style={{ position: 'absolute', left: x, top: y, transform: `translate(-50%, -50%) rotate(${rot}deg) scale(${sc})`, opacity: clamp(fall * 4) }}>
      <div style={{
        position: 'relative', padding: `${size * 0.16}px ${size * 0.34}px ${size * 0.22}px`, borderRadius: size * 0.16,
        border: `${size * 0.075}px solid ${C.accent}`, color: C.accent, fontFamily: 'KArmBlack', fontSize: size, lineHeight: 1, whiteSpace: 'nowrap',
        background: `rgba(251,245,233,${0.55 * ink})`, opacity: ink,
        boxShadow: `inset 0 0 0 ${size * 0.05}px rgba(251,245,233,.6), inset 0 0 0 ${size * 0.11}px ${C.accent}, ${shadowAt(lift)}`,
        textShadow: '0 1px 0 rgba(120,20,10,.25)',
      }}>
        {text}
        {sub ? <div style={{ fontFamily: 'KArmMed', fontSize: size * 0.36, marginTop: size * 0.08, textAlign: 'center', letterSpacing: '0.04em' }}>{sub}</div> : null}
        {/* фактура краски: зерно режет заливку */}
        <div style={{ position: 'absolute', inset: 0, borderRadius: size * 0.16, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '270px 480px', mixBlendMode: 'screen', opacity: 0.35 }} />
      </div>
    </div>
  );
};

// ---------- плашка (тёмная, кремовый текст — как подписи «живой карты») ----------
export const Plate: React.FC<{ style?: React.CSSProperties; children: React.ReactNode }> = ({ style, children }) => (
  <div style={{ position: 'absolute', background: C.ink, color: C.cream, borderRadius: 18, boxShadow: SHADOW_STACK, fontFamily: 'KArmBlack', lineHeight: 1, whiteSpace: 'nowrap', ...style }}>{children}</div>
);

// ---------- свет и бумага поверх всего (как у «живой карты») ----------
export const PaperLight: React.FC = () => (
  <AbsoluteFill style={{ background: 'radial-gradient(120% 80% at 30% 20%, rgba(255,250,235,0.22) 0%, rgba(255,250,235,0) 55%), radial-gradient(140% 100% at 50% 55%, rgba(0,0,0,0) 55%, rgba(60,40,20,0.22) 100%)' }} />
);
export const Grain: React.FC = () => (
  <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.1 }} />
);
// ночь с окном света: вокруг точки (x, y) темнота не ложится; k — сила ночи, r — радиус окна
export const Night: React.FC<{ k: number; x: number; y: number; r: number; light: number }> = ({ k, x, y, r, light }) => ( // слой есть всегда (с нулевой силой): появление слоя посреди ролика сдвигает цвета всего кадра на 1 уровень — линейка видит рывок
  <>
    {/* до света сцены темно везде (и в Ереване): окно открывает только свет — иначе «свет» виден раньше слова */}
    <AbsoluteFill style={{ background: `radial-gradient(${r}px ${r * 0.8}px at ${x}px ${y}px, ${C.night}${0.6 * k * (1 - light)}) 0%, ${C.night}${k * (0.66 - 0.41 * light)}) 45%, ${C.night}${0.72 * k}) 100%)` }} />
    {true ? (
      <AbsoluteFill style={{ mixBlendMode: 'screen', opacity: light, background: `radial-gradient(${r * 0.9}px ${r * 0.66}px at ${x}px ${y}px, rgba(255,214,140,.95) 0%, rgba(255,190,110,.45) 32%, rgba(255,170,90,.12) 62%, rgba(255,170,90,0) 100%)` }} />
    ) : null}
  </>
);
