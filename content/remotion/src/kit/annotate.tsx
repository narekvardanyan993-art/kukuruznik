// kit (A6): пометки на фото — выноска с линией к точке, стрелка и обвод, которые «рисуются» пером.
// Координаты — пиксели экрана 1080×1920 (точку на фото даёт PhotoCamera.toScreen или задаётся руками по кадру).
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { SERIF, SANS, INK_LIGHT, ACCENT, LOOK, InkFilter, clamp01, easeOut, prog, noise1, SfxEvent } from './core';
import { fitText } from './fit';

type Pt = [number, number];

// Выноска: точка пульсирует → линия идёт от точки к ярлыку → ярлык-бумажка с текстом проявляется
export const Callout: React.FC<{ point: Pt; label: Pt; text: string; at?: number; out?: number; size?: number; color?: string; seed?: number }> =
  ({ point, label, text, at = 0, out, size = 44, color = ACCENT, seed = 11 }) => {
    const f = useCurrentFrame();
    const { fps } = useVideoConfig();
    const t = f / fps;
    if (t < at) return null;
    const fade = out !== undefined ? 1 - prog(t, out, 0.3) : 1;
    const dot = easeOut(prog(t, at, 0.2));
    const line = easeOut(prog(t, at + 0.12, 0.45));
    const tag = easeOut(prog(t, at + 0.45, 0.3));
    const r = 10 + 3 * Math.sin((t - at) * 6);
    const [px, py] = point, [lx, ly] = label;
    const mx = (px + lx) / 2 + (ly > py ? 40 : -40), my = (py + ly) / 2;
    return (
      <div style={{ position: 'absolute', inset: 0, opacity: fade }}>
        <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
          <defs><InkFilter id={`co-${seed}`} seed={seed} scale={2.2} freq={0.04} /></defs>
          <g filter={`url(#co-${seed})`}>
            <circle cx={px} cy={py} r={r * dot} fill="none" stroke={color} strokeWidth={1.6} opacity={0.9} />
            <circle cx={px} cy={py} r={4 * dot} fill={color} />
            <path d={`M${px} ${py} Q ${mx} ${my} ${lx} ${ly}`} fill="none" stroke={color} strokeWidth={1.6} strokeLinecap="round" pathLength={1} strokeDasharray={`${line} 1.02`} />
          </g>
        </svg>
        {(() => {
          // M2: ярлык меряется шрифтом (fitText): ≤ 2 строк в 560 px, кегль до 70 %; не влезло — data-fit-fail (аудит → красная сборка)
          const r = fitText(text, { family: SANS, weight: 600, size, minSize: Math.round(size * 0.7), maxW: 560, maxLines: 2 });
          const w = r.width + 56, h = r.lines.length * r.size * 1.2 + 30;
          const left = Math.max(110, Math.min(lx - w / 2, 840 - w));
          const top = ly > py ? ly + 6 : ly - h - 6;
          return (
            <div data-plate="14" data-fit-fail={r.ok ? undefined : text.slice(0, 40)} style={{ position: 'absolute', left, top, width: w, height: h, padding: '15px 28px',
              boxSizing: 'border-box', background: LOOK.glass, backdropFilter: LOOK.glassBlur, border: `1px solid ${LOOK.hairline}`, borderRadius: 14, boxShadow: LOOK.shadow,
              color: LOOK.white, fontFamily: SANS, fontWeight: 600, fontSize: r.size, lineHeight: 1.2, whiteSpace: 'pre', textAlign: 'center', opacity: tag,
              transform: `translateY(${(1 - tag) * 10}px)` }}>{r.lines.join('\n')}</div>
          );
        })()}
      </div>
    );
  };

// Стрелка пером: кривая от from к to (bend — изгиб в пикселях), наконечник дорисовывается в конце
export const InkArrow: React.FC<{ from: Pt; to: Pt; at?: number; dur?: number; bend?: number; color?: string; width?: number; out?: number; seed?: number }> =
  ({ from, to, at = 0, dur = 0.6, bend = 80, color = INK_LIGHT, width = 6, out, seed = 5 }) => {
    width = width * LOOK.line;
    const f = useCurrentFrame();
    const { fps } = useVideoConfig();
    const t = f / fps;
    if (t < at) return null;
    const fade = out !== undefined ? 1 - prog(t, out, 0.3) : 1;
    const p = easeOut(prog(t, at, dur));
    const head = easeOut(prog(t, at + dur * 0.85, 0.18));
    const [x0, y0] = from, [x1, y1] = to;
    const dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy) || 1;
    const cx = (x0 + x1) / 2 - (dy / L) * bend, cy = (y0 + y1) / 2 + (dx / L) * bend;
    const ang = Math.atan2(y1 - cy, x1 - cx);
    const hl = 26;
    const h1: Pt = [x1 - hl * Math.cos(ang - 0.5), y1 - hl * Math.sin(ang - 0.5)];
    const h2: Pt = [x1 - hl * Math.cos(ang + 0.5), y1 - hl * Math.sin(ang + 0.5)];
    return (
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0, overflow: 'visible', opacity: fade, filter: 'drop-shadow(0 3px 10px rgba(0,0,0,0.45))' }}>
        <defs><InkFilter id={`ar-${seed}`} seed={seed} scale={3} freq={0.03} /></defs>
        <g filter={`url(#ar-${seed})`} fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round"
>
          <path d={`M${x0} ${y0} Q ${cx} ${cy} ${x1} ${y1}`} pathLength={1} strokeDasharray={`${p} 1.02`} />
          <path d={`M${h1[0]} ${h1[1]} L${x1} ${y1} L${h2[0]} ${h2[1]}`} pathLength={1} strokeDasharray={`${head} 1.02`} />
        </g>
      </svg>
    );
  };

// Обвод пером: неровный овал вокруг рамки box, с нахлёстом (1,08 оборота), как рукой на распечатке
export const InkCircle: React.FC<{ box: [number, number, number, number]; at?: number; dur?: number; color?: string; width?: number; out?: number; seed?: number }> =
  ({ box, at = 0, dur = 0.6, color = ACCENT, width = 5, out, seed = 9 }) => {
    width = width * LOOK.line;
    const f = useCurrentFrame();
    const { fps } = useVideoConfig();
    const t = f / fps;
    if (t < at) return null;
    const fade = out !== undefined ? 1 - prog(t, out, 0.3) : 1;
    const p = easeOut(prog(t, at, dur));
    const [x0, y0, x1, y1] = box;
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, rx = (x1 - x0) / 2 + 18, ry = (y1 - y0) / 2 + 18;
    const pts: string[] = [];
    const N = 90, turns = 1.08, a0 = -2.3;
    for (let k = 0; k <= N; k++) {
      const u = k / N, a = a0 + u * turns * Math.PI * 2;
      const w = 1 + 0.045 * LOOK.rough * noise1(u * 7, seed) + (LOOK.rough > 0 ? 0.05 : 0.03) * u;   // рука (вариация 'ink') / ровный овал с лёгким нахлёстом
      pts.push(`${(cx + Math.cos(a) * rx * w).toFixed(1)},${(cy + Math.sin(a) * ry * w).toFixed(1)}`);
    }
    return (
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0, overflow: 'visible', opacity: fade, filter: 'drop-shadow(0 2px 8px rgba(0,0,0,0.4))' }}>
        <defs><InkFilter id={`ci-${seed}`} seed={seed} scale={2.5} freq={0.035} /></defs>
        <polyline points={pts.join(' ')} fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round"
          filter={`url(#ci-${seed})`} pathLength={1} strokeDasharray={`${clamp01(p)} 1.02`} />
      </svg>
    );
  };

export const calloutSfx = (at: number): SfxEvent[] => [
  { event: 'callout:dot', file: 'content/sfx/pen_dot-1.mp3', at, db: -18 },
  { event: 'callout:line', file: 'content/sfx/pen_stroke-1.mp3', at: at + 0.12, db: -22 },
];
export const arrowSfx = (at: number): SfxEvent[] => [{ event: 'arrow:draw', file: 'content/sfx/pen_stroke-1.mp3', at, db: -20 }];
export const circleSfx = (at: number): SfxEvent[] => [{ event: 'circle:draw', file: 'content/sfx/pen_circle-1.mp3', at, db: -20 }];
