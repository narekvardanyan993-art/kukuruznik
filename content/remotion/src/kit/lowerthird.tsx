// kit (A6, M2): нижняя плашка «год · место». M2 (11.12): стекло с волосяной линией вместо полоски бумаги; год — светлым засечным
// с охрой, место — рубленым; ширина места меряется шрифтом (fitText) — перенос на вторую строку, кегль до 70 %, иначе data-fit-fail (красная сборка).
// Безопасная зона TikTok: по умолчанию x 110, y 1320; правый край плашки не дальше x 840.
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { SERIF, SANS, ACCENT, LOOK, easeOut, prog, SfxEvent } from './core';
import { fitText } from './fit';

type Props = { year: string; place: string; placeSize?: number; at?: number; out?: number; x?: number; y?: number; accent?: string };
const YEAR = 60, PAD_X = 28, PAD_Y = 18, GAP = 24, MAX_W = 840 - 110;

export const LowerThird: React.FC<Props> = ({ year, place, placeSize = 34, at = 0, out, x = 110, y = 1320, accent = ACCENT }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  if (t < at) return null;
  const fade = out !== undefined ? 1 - prog(t, out, 0.35) : 1;
  const slide = easeOut(prog(t, at, 0.5));
  const line = easeOut(prog(t, at + 0.25, 0.5));
  const txt = easeOut(prog(t, at + 0.2, 0.4));
  const yw = fitText(year, { family: SERIF, weight: 300, size: YEAR, maxW: 400, maxLines: 1 }).width;
  const pw = Math.min(MAX_W, 840 - x) - PAD_X * 2 - yw - GAP * 2 - 1 - 4;
  const r = fitText(place, { family: SANS, weight: 500, size: placeSize, minSize: Math.round(placeSize * 0.7), maxW: pw, maxLines: 2, letterSpacing: 0.5 });
  const w = PAD_X * 2 + yw + GAP * 2 + 1 + r.width + 4;
  return (
    <div data-plate="10" data-fit-fail={r.ok ? undefined : place.slice(0, 40)} style={{ position: 'absolute', left: x, top: y, width: w, display: 'flex', alignItems: 'center', gap: GAP,
      padding: `${PAD_Y}px ${PAD_X}px`, boxSizing: 'border-box', background: LOOK.glass, backdropFilter: LOOK.glassBlur, border: `1px solid ${LOOK.hairline}`,
      borderRadius: 16, boxShadow: LOOK.shadow, opacity: fade * slide, transform: `translateY(${(1 - slide) * 18}px)` }}>
      <span style={{ fontFamily: SERIF, fontWeight: 300, fontSize: YEAR, color: accent, lineHeight: 1, opacity: txt, whiteSpace: 'pre' }}>{year}</span>
      <span style={{ width: 1, alignSelf: 'stretch', background: LOOK.hairline, transform: `scaleY(${line})` }} />
      <span style={{ fontFamily: SANS, fontWeight: 500, fontSize: r.size, color: LOOK.white, letterSpacing: 0.5, lineHeight: 1.18, opacity: txt, whiteSpace: 'pre' }}>{r.lines.join('\n')}</span>
    </div>
  );
};

export const lowerThirdSfx = (at: number): SfxEvent[] => [{ event: 'lowerthird:in', file: 'content/sfx/paper_slide-1.mp3', at, db: -18 }];
