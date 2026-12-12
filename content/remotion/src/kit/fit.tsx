// kit (M2): вёрстка, при которой текст физически не выходит за свою рамку. Ширина строки меряется настоящим шрифтом
// (canvas measureText тем же семейством, весом и кеглем, что рисует браузер), строки переносятся по словам, кегль уменьшается
// до minSize; не влезло и на minSize — блок помечается data-fit-fail (покадровый аудит audit.tsx → красная сборка: текст надо сократить).
import React from 'react';

export type FitOpts = { family: string; weight?: number; size: number; minSize?: number; maxW: number; maxLines?: number; letterSpacing?: number; step?: number };
export type FitResult = { size: number; lines: string[]; ok: boolean; width: number };

let _ctx: CanvasRenderingContext2D | null = null;
const ctx = () => {
  if (!_ctx) _ctx = document.createElement('canvas').getContext('2d');
  return _ctx as CanvasRenderingContext2D;
};
// семейство из CSS-стека: canvas понимает тот же стек
export const measure = (s: string, family: string, weight: number, size: number, letterSpacing = 0) => {
  const c = ctx();
  c.font = `${weight} ${size}px ${family}`;
  return c.measureText(s).width + letterSpacing * Math.max(0, [...s].length - 1);
};

const wrap = (words: string[], o: Required<Omit<FitOpts, 'step'>>, size: number) => {
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const t = cur ? cur + ' ' + w : w;
    if (!cur || measure(t, o.family, o.weight, size, o.letterSpacing) <= o.maxW) cur = t;
    else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  return lines;
};

export const fitText = (text: string, opts: FitOpts): FitResult => {
  // M5: поле, переданное как undefined (FitBlock без minSize), не должно затирать умолчание — иначе кегль undefined и текст мелкий (баг M2)
  const given = Object.fromEntries(Object.entries(opts).filter(([, v]) => v !== undefined)) as FitOpts;
  const o = { weight: 600, minSize: Math.round(opts.size * 0.7), maxLines: 2, letterSpacing: 0, ...given } as Required<FitOpts>;
  const words = text.split(/\s+/).filter(Boolean);
  for (let size = o.size; size >= o.minSize; size -= o.step || 2) {
    const lines = wrap(words, o, size);
    const width = Math.max(0, ...lines.map((l) => measure(l, o.family, o.weight, size, o.letterSpacing)));
    if (lines.length <= o.maxLines && width <= o.maxW) return { size, lines, ok: true, width };
  }
  const lines = wrap(words, o, o.minSize);
  return { size: o.minSize, lines, ok: false, width: Math.max(0, ...lines.map((l) => measure(l, o.family, o.weight, o.minSize, o.letterSpacing))) };
};

// Блок текста в рамке: x/y — левый верх рамки, w — ширина рамки; строки уже разбиты, white-space: pre — браузер их не переносит сам.
export const FitBlock: React.FC<{
  text: string; x: number; y: number; w: number; family: string; size: number; minSize?: number; maxLines?: number; weight?: number;
  align?: 'left' | 'center' | 'right'; color?: string; lineHeight?: number; letterSpacing?: number; style?: React.CSSProperties; plate?: boolean;
}> = ({ text, x, y, w, family, size, minSize, maxLines = 2, weight = 600, align = 'center', color, lineHeight = 1.18, letterSpacing = 0, style, plate = true }) => {
  const r = fitText(text, { family, weight, size, minSize, maxW: w, maxLines, letterSpacing });
  return (
    <div data-plate={plate ? '' : undefined} data-fit={r.ok ? 'ok' : undefined} data-fit-fail={r.ok ? undefined : text.slice(0, 40)}
      style={{ position: 'absolute', left: x, top: y, width: w, textAlign: align, fontFamily: family, fontWeight: weight, fontSize: r.size,
        lineHeight, letterSpacing, color, whiteSpace: 'pre', ...style }}>
      {r.lines.join('\n')}
    </div>
  );
};
