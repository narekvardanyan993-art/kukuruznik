// Ролики-образцы для заведений (content/clients/samples). НЕ музей: свой вид — кремовый фон, фото в карточках
// с мягкой тенью, слова всплывают из размытия, переходы «карточка поднимается / прошлая оседает в глубину».
// Всё время и место каждого слоя считает tools/compile.py (сцена → слои с абсолютными секундами);
// здесь только рисование. Тот же список слоёв даёт звуки (tools/build.py) — одна правда для картинки и звука.
import React from 'react';
import { AbsoluteFill, Easing, Img, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';

// ---------- кривые (как у iOS: быстрый старт, длинное мягкое торможение, без отскока) ----------
const IOS = Easing.bezier(0.32, 0.72, 0, 1);
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const INOUT = Easing.bezier(0.45, 0.05, 0.25, 1);
const DRIFT = Easing.bezier(0.37, 0, 0.63, 1);
const EXIT = Easing.bezier(0.5, 0, 0.75, 0);
const EASE_IN = Easing.bezier(0.4, 0, 1, 1);   // мягкий разгон и до конца с постоянной скоростью — последний кадр не замирает
const c01 = (x: number) => Math.max(0, Math.min(1, x));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const seg = (T: number, t0: number, d: number, e = OUT) => e(c01((T - t0) / Math.max(d, 1e-6)));
/** мягкая пружина без видимого отскока: перелёт ≤ 2 % */
const soft = (x: number) => {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const a = OUT(x);
  return a + Math.sin(Math.PI * x) * 0.02 * (1 - x);
};

// ---------- шрифты: Noto Serif Armenian / Noto Serif (латиница) и Noto Sans Armenian — OFL ----------
const FONTS: [string, string, string][] = [
  ['Brand Serif', 'fonts/NotoSerifArmenian-armenian.woff2', '400 700'],
  ['Brand Serif', 'fonts/NotoSerif-latin.woff2', '400 700'],
  ['Brand Sans', 'fonts/NotoSansArmenian-Medium.woff2', '500'],
  ['Brand Sans', 'fonts/NotoSansArmenian-Bold.woff2', '700'],
];
const RANGES: Record<string, string> = {
  'fonts/NotoSerifArmenian-armenian.woff2': 'U+0308, U+0530-058F, U+2010, U+2024, U+25CC, U+FB13-FB17',
  'fonts/NotoSerif-latin.woff2': 'U+0000-00FF, U+2000-206F, U+20AC, U+2122, U+2212',
};
let fontsAsked = false;
const loadFonts = () => {
  if (fontsAsked || typeof document === 'undefined') return;
  fontsAsked = true;
  const h = delayRender('fonts');
  Promise.all(FONTS.map(([fam, file, w]) => {
    const f = new FontFace(fam, `url(${staticFile(file)}) format("woff2")`, { weight: w, ...(RANGES[file] ? { unicodeRange: RANGES[file] } : {}) });
    return f.load().then((ff) => { (document as any).fonts.add(ff); });
  })).then(() => continueRender(h)).catch((e) => { console.error(e); continueRender(h); });
};
const SERIF = '"Brand Serif", "Noto Serif", serif';
const SANS = '"Brand Sans", "Helvetica Neue", Helvetica, Arial, sans-serif';

// ---------- типы слоёв (их пишет tools/compile.py) ----------
type Rect = [number, number, number, number];
type Base = { id: string; t: number; out?: number | null; dx?: number };
type Pic = Base & {
  type: 'pic'; src: string; rect: Rect; r: number; focus: [number, number]; zk: [number, number, string?][];
  enter: 'none' | 'fade' | 'rise' | 'pop' | 'morph'; from?: [number, number, number, number, number]; md?: number;
  exit: 'sink' | 'fade' | 'cut'; rot?: number; rot0?: number; shadow?: boolean; shade?: 'top' | 'bottom' | 'both' | null;
  float?: number; shade_t?: number;
};
type Txt = Base & {
  type: 'text'; x: number; y: number; w: number; align: 'left' | 'center'; size: number; lh?: number; weight?: number;
  font: 'serif' | 'sans'; color: string; track?: number; lines: string[]; stagger?: number; on?: 'photo' | 'cream';
};
type Chip = Base & { type: 'chip'; x: number; y: number; text: string; align?: 'left' | 'center'; size?: number; tone?: 'glass' | 'accent' | 'ink' };
type Row = Base & { type: 'row'; x: number; y: number; icon: 'pin' | 'clock' | 'phone' | 'at' | 'cal'; text: string; size?: number; color?: string; align?: 'left' | 'center' };
type Badge = Base & { type: 'badge'; cx: number; cy: number; d: number; big: string; small?: string; rot?: number };
type Cta = Base & { type: 'cta'; cx: number; cy: number; w: number; h: number; text: string; tap: number };
type Logo = Base & { type: 'logo'; cx: number; cy: number; s?: number; hy: string; lat: string; kind: string };
type Sheet = Base & { type: 'sheet'; color?: string; dur?: number };
type Rule = Base & { type: 'rule'; x: number; y: number; w: number; color?: string };
type Layer = Pic | Txt | Chip | Row | Badge | Cta | Logo | Sheet | Rule;
export type AdProps = {
  fps: number; dur: number; audit?: boolean; push?: { t0: number; t1: number; s: number; cx: number; cy: number };
  brand: { cream: string; ink: string; accent: string; accent2?: string; leaf?: string };
  layers: Layer[];
};

// ---------- общая мягкая тень (цвет — тёплая тушь бренда, не чёрный) ----------
const sh = (a: number) => `rgba(52, 33, 20, ${a})`;
const shadow = (lift = 0, k = 1) => [
  `0 ${1 + 2 * lift}px ${2 + 3 * lift}px ${sh(0.10 * k)}`,
  `0 ${10 + 12 * lift}px ${28 + 22 * lift}px ${sh(0.16 * k)}`,
  `0 ${34 + 40 * lift}px ${80 + 60 * lift}px -12px ${sh(0.22 * k)}`,
].join(', ');

const AUDIT_INK = '#000';

const exitOf = (L: Base, T: number, d = 0.42) => (L.out == null ? 0 : seg(T, L.out, L.dx ?? d, EXIT));
const alive = (L: Base, T: number, d = 0.42) => T >= L.t - 1e-6 && (L.out == null || T < L.out + (L.dx ?? d));

// ---------- фото в карточке ----------
const zoomAt = (zk: Pic['zk'], T: number) => {
  if (!zk.length) return 1;
  if (T <= zk[0][0]) return zk[0][1];
  for (let i = 1; i < zk.length; i++) {
    const [t1, z1, e] = zk[i];
    const [t0, z0] = zk[i - 1];
    if (T <= t1) {
      const ez = e === 'out' ? OUT : e === 'lin' ? (x: number) => x : e === 'io' ? INOUT : DRIFT;
      return lerp(z0, z1, ez(c01((T - t0) / Math.max(1e-6, t1 - t0))));
    }
  }
  return zk[zk.length - 1][1];
};

const PicL: React.FC<{ L: Pic; T: number; audit?: boolean }> = ({ L, T, audit }) => {
  if (audit) return null;
  let [x, y, w, h] = L.rect;
  let r = L.r;
  let ty = 0, sc = 1, op = 1, bl = 0, rot = L.rot ?? 0, lift = 0;
  const e = L.t;
  if (L.enter === 'fade') { const p = seg(T, e, 0.5); op = p; }
  if (L.enter === 'rise') {
    const p = seg(T, e, 0.85, IOS);
    ty = (1 - p) * 170; sc = lerp(0.93, 1, p); op = c01((T - e) / 0.28); bl = (1 - p) * 16; lift = 1 - p;
  }
  if (L.enter === 'pop') {
    const p = soft(c01((T - e) / 0.75));
    ty = (1 - p) * 140; sc = lerp(0.84, 1, p); op = c01((T - e) / 0.22); bl = (1 - c01((T - e) / 0.45)) * 12;
    rot = lerp(L.rot0 ?? (rot + 9), rot, p); lift = 1 - p;
  }
  if (L.enter === 'morph' && L.from) {
    const p = seg(T, e, L.md ?? 0.9, IOS);
    x = lerp(L.from[0], x, p); y = lerp(L.from[1], y, p); w = lerp(L.from[2], w, p); h = lerp(L.from[3], h, p);
    r = lerp(L.from[4], r, p); lift = 0.6 * (1 - Math.abs(2 * p - 1)) + (1 - p) * 0;
  }
  if (L.float) { ty += Math.sin(T * 1.3 + x * 0.01) * L.float; rot += Math.sin(T * 0.9 + y * 0.01) * 0.15; }
  const xo = exitOf(L, T, L.exit === 'cut' ? 0.0001 : 0.5);
  if (L.out != null && T >= L.out) {
    if (L.exit === 'cut') return null;
    if (L.exit === 'sink' && L.rect[2] >= 1079 && L.rect[3] >= 1919) { sc *= lerp(1, 1.06, xo); bl += 16 * xo; op *= 1 - INOUT(xo); }   // фото во весь кадр растворяется в крем
    else if (L.exit === 'sink') { sc *= lerp(1, 0.9, xo); ty += lerp(0, -70, xo); bl += 10 * xo; op *= 1 - xo; }
    if (L.exit === 'fade') { op *= 1 - xo; }
  }
  const z = zoomAt(L.zk, T);
  const [fx, fy] = L.focus;
  const full = w >= 1079 && h >= 1919 && r < 0.5;
  return (
    <div style={{
      position: 'absolute', left: x, top: y, width: w, height: h, borderRadius: r, overflow: 'hidden',
      transform: `translateY(${ty}px) scale(${sc}) rotate(${rot}deg)`, opacity: op,
      filter: bl > 0.05 ? `blur(${bl}px)` : undefined,
      boxShadow: L.shadow === false || full ? undefined : shadow(lift),
      backgroundColor: '#3a2a20',
    }}>
      <Img src={staticFile(L.src)} style={{
        position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover',
        objectPosition: `${fx * 100}% ${fy * 100}%`, transformOrigin: `${fx * 100}% ${fy * 100}%`, transform: `scale(${z})`,
      }} />
      {L.shade && (L.shade_t == null || T < L.shade_t + 0.7) ? <div style={{
        position: 'absolute', inset: 0, opacity: L.shade_t == null ? 1 : 1 - seg(T, L.shade_t, 0.7, INOUT),
        background: L.shade === 'top'
          ? 'linear-gradient(180deg, rgba(22,13,8,0.70) 0%, rgba(22,13,8,0.38) 26%, rgba(22,13,8,0) 50%)'
          : L.shade === 'bottom'
            ? 'linear-gradient(0deg, rgba(22,13,8,0.72) 0%, rgba(22,13,8,0.30) 30%, rgba(22,13,8,0) 55%)'
            : 'linear-gradient(180deg, rgba(22,13,8,0.62) 0%, rgba(22,13,8,0) 36%, rgba(22,13,8,0) 62%, rgba(22,13,8,0.6) 100%)',
      }} /> : null}
      {full ? null : <div style={{ position: 'absolute', inset: 0, borderRadius: r, boxShadow: 'inset 0 0 0 1.5px rgba(255,248,238,0.22)' }} />}
    </div>
  );
};

// ---------- слова всплывают из размытия ----------
const renderWord = (w: string, accent: string, base: string) => {
  if (w.startsWith('*') && w.endsWith('*') && w.length > 2) return <span style={{ color: accent }}>{w.slice(1, -1)}</span>;
  return <span style={{ color: base }}>{w}</span>;
};

const TxtL: React.FC<{ L: Txt; T: number; audit?: boolean; accent: string }> = ({ L, T, audit, accent }) => {
  const xo = exitOf(L, T, 0.36);
  const st = L.stagger ?? 0.075;
  let k = 0;
  const color = audit ? AUDIT_INK : L.color;
  const acc = audit ? AUDIT_INK : accent;
  const lh = L.lh ?? 1.12;
  const tshadow = audit ? undefined : L.on === 'photo'
    ? '0 2px 6px rgba(20,10,4,0.35), 0 10px 34px rgba(20,10,4,0.45)'
    : '0 1px 0 rgba(255,252,246,0.7)';
  return (
    <div data-text={L.id} style={{
      position: 'absolute', left: L.x, top: L.y, width: L.w, textAlign: L.align,
      fontFamily: L.font === 'serif' ? SERIF : SANS, fontSize: L.size, fontWeight: L.weight ?? (L.font === 'serif' ? 600 : 500),
      lineHeight: lh, letterSpacing: `${L.track ?? 0}em`, color,
      opacity: 1 - xo, transform: `translateY(${-26 * xo}px)`, filter: xo > 0.01 ? `blur(${7 * xo}px)` : undefined,
      textShadow: tshadow, fontFeatureSettings: '"kern" 1',
    }}>
      {L.lines.map((line, li) => (
        <div key={li} style={{ whiteSpace: 'nowrap', padding: '0.06em 0 0.14em' }}>
          {line.split(' ').map((w, wi) => {
            const s = L.t + (k++) * st;
            const p = seg(T, s, 0.62, OUT);
            const o = c01((T - s) / 0.3);
            return (
              <span key={wi} style={{
                display: 'inline-block', opacity: o, transform: `translateY(${(1 - p) * 0.46}em)`,
                filter: p < 0.995 ? `blur(${(1 - p) * 9}px)` : undefined,
                marginRight: wi < line.split(' ').length - 1 ? '0.26em' : 0,
              }}>{renderWord(w, acc, color)}</span>
            );
          })}
        </div>
      ))}
    </div>
  );
};

// ---------- фишка, строка с иконкой, ценник, кнопка, лого ----------
const ICON: Record<Row['icon'], (c: string) => React.ReactNode> = {
  pin: (c) => <path d="M12 2.5c-3.9 0-7 3-7 6.9 0 5 7 12.1 7 12.1s7-7.1 7-12.1c0-3.9-3.1-6.9-7-6.9zm0 9.6a2.7 2.7 0 1 1 0-5.4 2.7 2.7 0 0 1 0 5.4z" fill={c} />,
  clock: (c) => <g fill="none" stroke={c} strokeWidth={2.2} strokeLinecap="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5.2l3.4 2" /></g>,
  phone: (c) => <path d="M6.6 3.5h2.6l1.4 4.1-1.9 1.4a11 11 0 0 0 5.3 5.3l1.4-1.9 4.1 1.4v2.6c0 1.2-1 2.1-2.2 2.1A15.6 15.6 0 0 1 4.5 5.7c0-1.2.9-2.2 2.1-2.2z" fill={c} />,
  at: (c) => <g fill="none" stroke={c} strokeWidth={2.1} strokeLinecap="round"><rect x="3" y="3" width="18" height="18" rx="5.5" /><circle cx="12" cy="12" r="4.2" /><circle cx="17.3" cy="6.7" r="0.6" fill={c} /></g>,
  cal: (c) => <g fill="none" stroke={c} strokeWidth={2.1} strokeLinecap="round"><rect x="3.5" y="5" width="17" height="15.5" rx="3.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /></g>,
};

const appear = (T: number, t: number, d = 0.55) => {
  const p = seg(T, t, d, OUT);
  return { p, o: c01((T - t) / 0.25), b: (1 - p) * 8 };
};

const ChipL: React.FC<{ L: Chip; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  const { p, o, b } = appear(T, L.t);
  const xo = exitOf(L, T, 0.32);
  const size = L.size ?? 30;
  const tone = L.tone ?? 'glass';
  const bg = audit ? 'transparent' : tone === 'accent' ? B.accent : tone === 'ink' ? B.ink : 'rgba(255,250,243,0.92)';
  const fg = audit ? AUDIT_INK : tone === 'glass' ? B.ink : B.cream;
  return (
    <div data-text={L.id} style={{
      position: 'absolute', left: L.x, top: L.y, transform: `translate(${L.align === 'center' ? '-50%' : '0'}, ${(1 - p) * 22 - 14 * xo}px) scale(${lerp(0.9, 1, p)})`,
      transformOrigin: 'left center', opacity: o * (1 - xo), filter: b + 6 * xo > 0.05 ? `blur(${b + 6 * xo}px)` : undefined,
      padding: `${size * 0.42}px ${size * 0.85}px ${size * 0.46}px`, borderRadius: 999, background: bg,
      boxShadow: audit || tone !== 'glass' ? (audit ? undefined : shadow(0.2, 0.7)) : shadow(0.2, 0.7),
      fontFamily: SANS, fontWeight: 700, fontSize: size, letterSpacing: '0.12em', color: fg, whiteSpace: 'nowrap', lineHeight: 1.1,
    }}>{L.text}</div>
  );
};

const RowL: React.FC<{ L: Row; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  const { p, o, b } = appear(T, L.t, 0.6);
  const xo = exitOf(L, T, 0.32);
  const size = L.size ?? 40;
  const c = audit ? AUDIT_INK : L.color ?? B.ink;
  return (
    <div data-text={L.id} style={{
      position: 'absolute', left: L.x, top: L.y, display: 'flex', alignItems: 'center', gap: size * 0.45,
      transform: `translate(${L.align === 'center' ? '-50%' : '0'}, ${(1 - p) * 26 - 14 * xo}px)`, opacity: o * (1 - xo), filter: b + 6 * xo > 0.05 ? `blur(${b + 6 * xo}px)` : undefined,
      fontFamily: SANS, fontWeight: 500, fontSize: size, color: c, whiteSpace: 'nowrap', lineHeight: 1.15,
    }}>
      <div style={{ width: size * 1.5, height: size * 1.5, borderRadius: 999, background: audit ? 'transparent' : 'rgba(224,123,57,0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <svg width={size * 0.9} height={size * 0.9} viewBox="0 0 24 24">{ICON[L.icon](audit ? AUDIT_INK : B.accent)}</svg>
      </div>
      <span>{L.text}</span>
    </div>
  );
};

const BadgeL: React.FC<{ L: Badge; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  const q = c01((T - L.t) / 0.7);
  const p = soft(q);
  const xo = exitOf(L, T, 0.32);
  const s = lerp(0.35, 1, p) * (1 - 0.2 * xo);
  const rot = lerp(-28, L.rot ?? -7, p);
  return (
    <div data-text={L.id} style={{
      position: 'absolute', left: L.cx - L.d / 2, top: L.cy - L.d / 2, width: L.d, height: L.d, borderRadius: 999,
      background: audit ? 'transparent' : `radial-gradient(circle at 32% 28%, #f2a066 0%, ${B.accent} 55%, #c4612a 100%)`,
      boxShadow: audit ? undefined : shadow(1 - p, 0.9),
      transform: `scale(${s}) rotate(${rot}deg)`, opacity: c01((T - L.t) / 0.15) * (1 - xo),
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: audit ? AUDIT_INK : B.cream,
    }}>
      <div style={{ fontFamily: SERIF, fontWeight: 700, fontSize: L.d * 0.25, lineHeight: 1, whiteSpace: 'nowrap' }}>{L.big}</div>
      {L.small ? <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: L.d * 0.095, letterSpacing: '0.1em', marginTop: L.d * 0.05, whiteSpace: 'nowrap' }}>{L.small}</div> : null}
    </div>
  );
};

const CtaL: React.FC<{ L: Cta; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  const p = seg(T, L.t, 0.8, IOS);
  const o = c01((T - L.t) / 0.25);
  // нажатие: 0,12 с вниз до 0,955, 0,35 с назад; круг от пальца
  const dn = seg(T, L.tap, 0.12, INOUT), up = seg(T, L.tap + 0.12, 0.35, OUT);
  const press = T < L.tap ? 1 : T < L.tap + 0.12 ? lerp(1, 0.955, dn) : lerp(0.955, 1, up);
  const rp = c01((T - L.tap) / 0.75);
  const tx = L.w * 0.22;
  const arrow = seg(T, L.t + 0.35, 0.5, OUT);
  return (
    <div data-text={L.id} style={{
      position: 'absolute', left: L.cx - L.w / 2, top: L.cy - L.h / 2, width: L.w, height: L.h, borderRadius: 999,
      background: audit ? 'transparent' : B.ink, overflow: 'hidden',
      boxShadow: audit ? undefined : shadow(lerp(1, 0.25, p) * press, 1),
      transform: `translateY(${(1 - p) * 120}px) scale(${lerp(0.94, 1, p) * press})`, opacity: o, filter: p < 0.99 ? `blur(${(1 - p) * 10}px)` : undefined,
      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 26,
      fontFamily: SANS, fontWeight: 700, fontSize: L.h * 0.33, color: audit ? AUDIT_INK : B.cream, whiteSpace: 'nowrap',
    }}>
      <span>{L.text}</span>
      <div style={{ width: L.h * 0.56, height: L.h * 0.56, borderRadius: 999, background: audit ? 'transparent' : B.accent, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `translateX(${(1 - arrow) * -16}px)`, opacity: arrow }}>
        <svg width={L.h * 0.3} height={L.h * 0.3} viewBox="0 0 24 24"><path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke={audit ? AUDIT_INK : B.cream} strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round" /></svg>
      </div>
      {!audit && T >= L.tap && rp < 1 ? <div style={{
        position: 'absolute', left: L.w / 2 + tx - 300, top: L.h / 2 - 300, width: 600, height: 600, borderRadius: 999,
        background: 'rgba(255,240,225,0.28)', transform: `scale(${lerp(0.05, 1, OUT(rp))})`, opacity: 1 - rp,
      }} /> : null}
    </div>
  );
};

// касание пальцем (кружок, как запись экрана iPhone) — поверх кнопки
const TouchL: React.FC<{ L: Cta; T: number }> = ({ L, T }) => {
  const a = c01((T - (L.tap - 0.18)) / 0.18), b = c01((T - (L.tap + 0.25)) / 0.3);
  if (a <= 0 || b >= 1) return null;
  const s = lerp(1.25, 1, OUT(a)) * lerp(1, 0.85, b);
  return <div style={{
    position: 'absolute', left: L.cx + L.w * 0.22 - 44, top: L.cy - 44, width: 88, height: 88, borderRadius: 999,
    background: 'rgba(255,255,255,0.55)', border: '2px solid rgba(255,255,255,0.8)', boxShadow: shadow(0.3, 0.6),
    transform: `scale(${s})`, opacity: a * (1 - b),
  }} />;
};

const LogoL: React.FC<{ L: Logo; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  const s = L.s ?? 1;
  const m = soft(c01((T - L.t) / 0.8));
  const leaf = seg(T, L.t + 0.25, 0.7, OUT);
  const xo = exitOf(L, T, 0.4);
  const D = 132 * s;
  const ink = audit ? AUDIT_INK : B.ink;
  const letters = Array.from(L.hy);
  return (
    <div data-text={L.id} style={{
      position: 'absolute', left: L.cx - 450, top: L.cy - 150 * s, width: 900, display: 'flex', flexDirection: 'column', alignItems: 'center',
      opacity: 1 - xo, transform: `translateY(${-20 * xo}px)`,
    }}>
      <div style={{ position: 'relative', width: D, height: D, transform: `scale(${lerp(0.5, 1, m)})`, opacity: c01((T - L.t) / 0.2) }}>
        {audit ? <div style={{ position: 'absolute', inset: 0, borderRadius: 999, background: '#000' }} /> : <>
          <div style={{ position: 'absolute', inset: 0, borderRadius: 999, background: `radial-gradient(circle at 34% 30%, #f6b47a 0%, ${B.accent} 56%, #b8551f 100%)`, boxShadow: shadow(1 - m, 0.8) }} />
          <div style={{ position: 'absolute', left: D * 0.49, top: D * 0.2, width: 3 * s, height: D * 0.6, borderRadius: 3, background: 'rgba(120,45,10,0.35)', transform: 'rotate(8deg)' }} />
          <svg style={{ position: 'absolute', left: D * 0.46, top: -D * 0.28, overflow: 'visible', transformOrigin: '6px 44px', transform: `rotate(${lerp(-40, 0, leaf)}deg) scale(${leaf})` }} width={D * 0.5} height={D * 0.45} viewBox="0 0 60 50">
            <path d="M6 44 C 10 18, 30 4, 56 6 C 52 30, 32 44, 6 44 Z" fill={B.leaf ?? '#55673a'} />
            <path d="M8 42 C 22 30, 36 18, 50 10" stroke="rgba(255,255,255,0.35)" strokeWidth={1.6} fill="none" />
          </svg>
        </>}
      </div>
      <div style={{ marginTop: 34 * s, fontFamily: SERIF, fontWeight: 600, fontSize: 112 * s, lineHeight: 1.12, color: ink, whiteSpace: 'nowrap', letterSpacing: '0.005em' }}>
        {letters.map((ch, i) => {
          const st = L.t + 0.3 + i * 0.035;
          const p = seg(T, st, 0.6, OUT);
          return <span key={i} style={{ display: 'inline-block', opacity: c01((T - st) / 0.25), transform: `translateY(${(1 - p) * 0.35}em)`, filter: p < 0.99 ? `blur(${(1 - p) * 8}px)` : undefined }}>{ch}</span>;
        })}
      </div>
      <div style={{
        marginTop: 14 * s, display: 'flex', alignItems: 'center', gap: 22 * s, fontFamily: SANS, fontWeight: 500, fontSize: 28 * s,
        letterSpacing: '0.42em', color: audit ? AUDIT_INK : B.accent, opacity: c01((T - L.t - 0.75) / 0.4),
        transform: `translateY(${(1 - seg(T, L.t + 0.75, 0.6)) * 14}px)`, whiteSpace: 'nowrap',
      }}>
        <div style={{ width: 54 * s * seg(T, L.t + 0.8, 0.7, IOS), height: 2, background: audit ? 'transparent' : B.accent, opacity: 0.6 }} />
        <span style={{ marginRight: '-0.42em' }}>{L.lat}</span>
        <div style={{ width: 54 * s * seg(T, L.t + 0.8, 0.7, IOS), height: 2, background: audit ? 'transparent' : B.accent, opacity: 0.6 }} />
      </div>
      <div style={{ marginTop: 12 * s, fontFamily: SANS, fontWeight: 500, fontSize: 30 * s, letterSpacing: '0.08em', color: audit ? AUDIT_INK : 'rgba(42,30,23,0.62)', opacity: c01((T - L.t - 0.95) / 0.4), whiteSpace: 'nowrap' }}>{L.kind}</div>
    </div>
  );
};

const SheetL: React.FC<{ L: Sheet; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  if (audit) return null;
  const p = seg(T, L.t, L.dur ?? 0.8, IOS);
  return <div style={{
    position: 'absolute', left: 0, top: lerp(1920, 0, p), width: 1080, height: 1920 + 80, background: L.color ?? B.cream,
    borderTopLeftRadius: lerp(70, 0, p), borderTopRightRadius: lerp(70, 0, p), boxShadow: `0 -30px 90px ${sh(0.28 * (1 - p))}`,
  }} />;
};

const RuleL: React.FC<{ L: Rule; T: number; audit?: boolean; B: AdProps['brand'] }> = ({ L, T, audit, B }) => {
  if (audit) return null;
  const p = seg(T, L.t, 0.7, IOS);
  const xo = exitOf(L, T, 0.3);
  return <div style={{ position: 'absolute', left: L.x, top: L.y, width: L.w * p, height: 3, borderRadius: 3, background: L.color ?? B.accent, opacity: 1 - xo }} />;
};

// ---------- фон: тёплый крем и два мягких пятна света, медленно плывут (кадр никогда не «мёртвый») ----------
const Backdrop: React.FC<{ T: number; B: AdProps['brand'] }> = ({ T, B }) => {
  const ax = 300 + Math.sin(T * 0.21) * 120, ay = 420 + Math.cos(T * 0.17) * 140;
  const bx = 820 + Math.cos(T * 0.19) * 110, by = 1500 + Math.sin(T * 0.23) * 130;
  return (
    <AbsoluteFill style={{ background: B.cream }}>
      <AbsoluteFill style={{ background: `radial-gradient(900px 900px at ${ax}px ${ay}px, rgba(240,160,100,0.30), rgba(240,160,100,0) 70%)` }} />
      <AbsoluteFill style={{ background: `radial-gradient(1000px 1000px at ${bx}px ${by}px, rgba(214,150,130,0.22), rgba(214,150,130,0) 70%)` }} />
      <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(255,255,255,0.35) 0%, rgba(255,255,255,0) 40%, rgba(60,35,20,0.05) 100%)' }} />
    </AbsoluteFill>
  );
};

export const Ad: React.FC<AdProps> = (P) => {
  loadFonts();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const T = frame / fps;
  const B = P.brand;
  return (
    <AbsoluteFill style={{ background: P.audit ? '#fff' : B.cream, overflow: 'hidden' }}>
      {P.audit ? null : <Backdrop T={T} B={B} />}
      <AbsoluteFill style={P.push && T > P.push.t0 ? {
        // финал не стоит: весь лист очень медленно наезжает (кадр живой до последнего кадра, без повторяющихся «вдохов»)
        transform: `scale(${lerp(1, P.push.s, EASE_IN(c01((T - P.push.t0) / (P.push.t1 - P.push.t0))))})`,
        transformOrigin: `${P.push.cx}px ${P.push.cy}px`,
      } : undefined}>
      {P.layers.map((L) => {
        if (!alive(L, T, L.type === 'pic' ? 0.5 : 0.42)) return null;
        switch (L.type) {
          case 'pic': return <PicL key={L.id} L={L} T={T} audit={P.audit} />;
          case 'text': return <TxtL key={L.id} L={L} T={T} audit={P.audit} accent={B.accent} />;
          case 'chip': return <ChipL key={L.id} L={L} T={T} audit={P.audit} B={B} />;
          case 'row': return <RowL key={L.id} L={L} T={T} audit={P.audit} B={B} />;
          case 'badge': return <BadgeL key={L.id} L={L} T={T} audit={P.audit} B={B} />;
          case 'cta': return <React.Fragment key={L.id}><CtaL L={L} T={T} audit={P.audit} B={B} />{P.audit ? null : <TouchL L={L} T={T} />}</React.Fragment>;
          case 'logo': return <LogoL key={L.id} L={L} T={T} audit={P.audit} B={B} />;
          case 'sheet': return <SheetL key={L.id} L={L} T={T} audit={P.audit} B={B} />;
          case 'rule': return <RuleL key={L.id} L={L} T={T} audit={P.audit} B={B} />;
          default: return null;
        }
      })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
