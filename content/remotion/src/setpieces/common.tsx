// Общее для «номеров» (set pieces, docs/VIDEO-V2.md §10): шрифты, сид, плавности. Сами номера — по файлу на ролик,
// придуманы под одну историю и больше нигде не повторяются (реестр content/remotion/setpieces.json, гейт law_setpieces).
import { useEffect, useState } from 'react';
import { continueRender, delayRender, staticFile, Easing, interpolate } from 'remotion';

export type SPProps = { durationInFrames: number; fps: number; width: number; height: number; [k: string]: any };

const FONTS = [
  { family: 'Chka Sans', weight: '500', file: 'NotoSansArmenian-Medium.woff2' },
  { family: 'Chka Sans', weight: '700', file: 'NotoSansArmenian-Bold.woff2' },
  { family: 'Chka Sans', weight: '900', file: 'NotoSansArmenian-Black.woff2' },
  // M2 (11.12): засечный переменный — заголовки номеров в «чистом» виде (тонкий, светлый)
  { family: 'Chka Serif', weight: '100 900', file: 'NotoSerifArmenian-var.woff2' },
  { family: 'Chka Serif', weight: '100 900', file: 'NotoSerif-latin-var.woff2' },
];

export const useSPFonts = () => {
  const [h] = useState(() => delayRender('sp-fonts'));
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

// детерминированный «случай» — кадр всегда один и тот же при повторном рендере
export const rnd = (n: number) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const ease = (x: number) => Easing.bezier(0.33, 0, 0.2, 1)(clamp01(x));
export const lerp = (f: number, a: number, b: number, v0: number, v1: number) =>
  interpolate(f, [a, b], [v0, v1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.bezier(0.33, 0, 0.2, 1) });
