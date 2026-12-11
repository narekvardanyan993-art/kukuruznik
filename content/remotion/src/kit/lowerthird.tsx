// kit (A6): нижняя плашка «год · место» — полоска бумаги выезжает слева, линия тушью рисуется под ней, год крупно, место мельче.
// Безопасная зона TikTok: по умолчанию x 110, y 1320 (над подписью аккаунта; справа не дальше x 840).
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { SERIF, SANS, INK, PAPER, RUST, easeOut, prog, SfxEvent } from './core';

type Props = { year: string; place: string; placeSize?: number; at?: number; out?: number; x?: number; y?: number; color?: string; paper?: string; accent?: string };

export const LowerThird: React.FC<Props> = ({ year, place, placeSize = 36, at = 0, out, x = 110, y = 1320, color = INK, paper = PAPER, accent = RUST }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  if (t < at) return null;
  const fade = out !== undefined ? 1 - prog(t, out, 0.35) : 1;
  const slide = easeOut(prog(t, at, 0.45));
  const line = easeOut(prog(t, at + 0.2, 0.45));
  const txt = easeOut(prog(t, at + 0.3, 0.35));
  return (
    <div style={{ position: 'absolute', left: x, top: y, opacity: fade, transform: `translateX(${(1 - slide) * -60}px)` }}>
      <div style={{ position: 'relative', display: 'inline-flex', alignItems: 'baseline', gap: 22, padding: '14px 30px 18px 26px', background: paper,
        clipPath: `inset(0 ${100 - slide * 100}% 0 0)`, boxShadow: '0 10px 26px rgba(0,0,0,0.35)', maxWidth: 730 }}>
        <span style={{ fontFamily: SERIF, fontWeight: 800, fontSize: 64, color: accent, lineHeight: 1, opacity: txt }}>{year}</span>
        <span style={{ fontFamily: SANS, fontWeight: 500, fontSize: placeSize, color, letterSpacing: 1, opacity: txt }}>{place}</span>
        <svg style={{ position: 'absolute', left: 18, right: 18, bottom: 8, width: 'calc(100% - 36px)', height: 8, overflow: 'visible' }} viewBox="0 0 100 8" preserveAspectRatio="none">
          <path d="M0 4 C 25 2, 60 6, 100 3.5" fill="none" stroke={color} strokeWidth={0.9} pathLength={1} strokeDasharray={`${line} 1.02`} />
        </svg>
      </div>
    </div>
  );
};

export const lowerThirdSfx = (at: number): SfxEvent[] => [{ event: 'lowerthird:in', file: 'content/sfx/paper_slide-1.mp3', at, db: -18 }];
