// kit (A6): иконки тушью. Форма — Lucide (icons-data.ts, ISC), рисуются пером: штрих идёт по пути, край неровный
// (InkFilter), второй сухой проход кисти тоньше и бледнее; после рисования — движение по смыслу (0,6–1,2 с всего).
// <InkIcon name="hammer" x y size at dur color /> — x, y — центр иконки на экране; at — когда начать; dur — рисование + движение.
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { ICONS } from './icons-data';
import { INK, RUST, LOOK, InkFilter, clamp01, easeOut, easeInOut, prog, SfxEvent } from './core';

export type IconName = keyof typeof ICONS;
export const ICON_NAMES = Object.keys(ICONS) as IconName[];

type Props = { name: IconName; x: number; y: number; size?: number; at?: number; dur?: number; color?: string; width?: number; seed?: number; out?: number };

// какой путь двигается отдельно (индексы в ICONS[name].paths) и как
const MOVING: Record<string, number[]> = { crane: [4, 5], clock: [1], document: [2, 3, 4], eye: [1] };

export const InkIcon: React.FC<Props> = ({ name, x, y, size = 160, at = 0, dur = 1.0, color = INK, width = 2.6, seed = 7, out }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const D = Math.max(0.6, Math.min(1.2, dur));            // правило: 0,6–1,2 с
  const draw = easeOut(prog(t, at, D * 0.55));            // перо: первые 55 %
  const m = prog(t, at + D * 0.5, D * 0.5);               // движение по смыслу: вторая половина
  const fade = out !== undefined ? 1 - prog(t, out, 0.3) : 1;
  if (t < at || fade <= 0) return null;
  const data = ICONS[name];
  const mov = MOVING[name] || [];
  const s = size / 24;
  const fid = `ink-${name}-${seed}`;
  // движение всей иконки
  let tr = '';
  let extra: React.ReactNode = null;
  const bump = Math.sin(clamp01(m) * Math.PI);
  switch (name) {
    case 'hammer': { const a = m < 0.55 ? -32 * easeOut(m / 0.55) : -32 + 40 * easeOut((m - 0.55) / 0.2); tr = `rotate(${Math.min(8, a)} 4 20)`;
      if (m > 0.72) extra = <g opacity={1 - prog(m, 0.72, 0.28)}>{[0, 1, 2].map((k) => <line key={k} x1={18 + k * 1.6} y1={9 - k} x2={20.5 + k * 2} y2={7 - k * 1.8} stroke={color} strokeWidth={1.4} strokeLinecap="round" />)}</g>;
      break; }
    case 'stamp': { const d = m < 0.5 ? 3.2 * easeInOut(m / 0.5) : 3.2 * (1 - easeOut((m - 0.5) / 0.5)); tr = `translate(0 ${d})`;
      if (m > 0.45) extra = <rect x={4} y={22.6} width={16} height={1.6} rx={0.6} fill={RUST} opacity={0.85 * clamp01((m - 0.45) / 0.1)} />;
      break; }
    case 'pin': { const yy = -9 * (1 - easeOut(m)) + (m > 0.7 ? -1.2 * Math.sin(prog(m, 0.7, 0.3) * Math.PI) : 0); tr = `translate(0 ${draw < 1 ? -9 : yy})`;
      extra = <ellipse cx={12} cy={23} rx={4 * (0.4 + 0.6 * m)} ry={0.9} fill={color} opacity={0.25 * m} />; break; }
    case 'stone': { const yy = m < 0.6 ? -7 * (1 - easeInOut(m / 0.6) ) : 0; const sq = m >= 0.6 && m < 0.8 ? 0.08 * Math.sin(prog(m, 0.6, 0.2) * Math.PI) : 0;
      tr = `translate(0 ${yy}) translate(12 22) scale(${1 + sq} ${1 - sq}) translate(-12 -22)`; break; }
    case 'heart': { const b = Math.max(Math.sin(prog(m, 0, 0.35) * Math.PI), Math.sin(prog(m, 0.4, 0.35) * Math.PI) * 0.8); tr = `translate(12 12) scale(${1 + 0.13 * b}) translate(-12 -12)`; break; }
    case 'key': tr = `rotate(${-38 * bump} 15.5 7.5)`; break;
    case 'arrow': tr = `translate(${3 * easeOut(m)} 0)`; break;
    case 'bulldozer': tr = `translate(${4 * easeInOut(m)} ${-0.35 * Math.abs(Math.sin(m * 18))})`; break;
    case 'money': tr = `translate(${-1.5 * bump} 0) rotate(${-4 * bump} 12 12)`;
      extra = <g opacity={0.45 * m} transform={`translate(${2.2 * m} ${-2.2 * m})`}><rect x={2} y={6} width={20} height={12} rx={2} fill="none" stroke={color} strokeWidth={width * 0.6} /></g>; break;
    case 'document': tr = `rotate(${-3 * bump} 12 22)`; break;
    default: break;
  }
  const partTr = (i: number) => {
    if (!mov.includes(i)) return undefined;
    if (name === 'crane') return `translate(0 ${3.5 * easeInOut(m)}) rotate(${4 * Math.sin(m * 9) * (1 - m)} 18 4)`;
    if (name === 'clock') return `rotate(${360 * easeInOut(m)} 12 12)`;
    if (name === 'eye') return `translate(${2 * Math.sin(m * Math.PI * 2)} 0)`;
    return undefined;
  };
  // моргание глаза — сжатие по вертикали всей иконки на середине движения
  const blink = name === 'eye' ? 1 - 0.9 * Math.sin(prog(m, 0.35, 0.3) * Math.PI) : 1;
  const docLines = (i: number) => (name === 'document' && mov.includes(i) ? clamp01((m - (i - 2) * 0.2) / 0.3) : 1);
  return (
    <svg width={size * 1.6} height={size * 1.6} style={{ position: 'absolute', left: x - size * 0.8, top: y - size * 0.8, overflow: 'visible', opacity: fade, filter: color === INK ? undefined : 'drop-shadow(0 4px 14px rgba(0,0,0,0.45))' }}
      viewBox={`-7.2 -7.2 38.4 38.4`}>
      <defs><InkFilter id={fid} seed={seed} scale={0.9} freq={0.7} /></defs>
      <g filter={`url(#${fid})`} transform={`translate(12 12) scale(1 ${blink}) translate(-12 -12) ${tr}`} fill="none" strokeLinecap="round" strokeLinejoin="round">
        {data.paths.map((d, i) => {
          const k = clamp01(draw * data.paths.length - i * 0.6);     // пути рисуются по очереди, с нахлёстом
          const kk = Math.min(k, docLines(i));
          return (
            <g key={i} transform={partTr(i)}>
              <path d={d} stroke={color} strokeWidth={width * (LOOK.rough > 0 ? 1 : 0.62)} pathLength={1} strokeDasharray={`${kk} 1.02`} />
              {/* сухой второй проход кисти (только вариация 'ink', LOOK.rough > 0): тоньше, бледнее, чуть смещён */}
              {LOOK.rough > 0 && <path d={d} stroke={color} strokeWidth={width * 0.45} opacity={0.35} pathLength={1} strokeDasharray={`${kk * 0.97} 1.05`} transform="translate(0.35 -0.25)" />}
            </g>
          );
        })}
        {extra}
      </g>
    </svg>
  );
};

// звук каждой иконки (карта звуков A7 — docs/SOUND.md): рисование пером + удар движения
export const ICON_SFX: Record<string, { file: string; at: number; db: number } | null> = {
  crane: { file: 'content/sfx/crane_chain-1.mp3', at: 0.55, db: -16 },
  bulldozer: { file: 'content/sfx/bulldozer_rumble-1.mp3', at: 0.5, db: -18 },
  stone: { file: 'content/sfx/stone_settle-1.mp3', at: 0.8, db: -12 },
  key: { file: 'content/sfx/key_turn-1.mp3', at: 0.6, db: -14 },
  stamp: { file: 'content/sfx/stamp_1.mp3', at: 0.72, db: -10 },
  document: { file: 'content/sfx/paper_card-1.mp3', at: 0.55, db: -14 },
  clock: { file: 'content/sfx/tick_1.mp3', at: 0.6, db: -16 },
  money: { file: 'content/sfx/banknote-1.mp3', at: 0.55, db: -14 },
  eye: null,                                                     // тишина — взгляд не звучит
  heart: { file: 'content/sfx/heart_thump-1.mp3', at: 0.5, db: -12 },
  arrow: { file: 'content/sfx/pen_stroke-1.mp3', at: 0.0, db: -20 },
  pin: { file: 'content/sfx/pin_drop-1.mp3', at: 0.82, db: -12 },
  hammer: { file: 'content/sfx/hammer_hit-1.mp3', at: 0.8, db: -10 },
};
export const iconSfx = (name: string, at: number, dur = 1.0): SfxEvent[] => {
  const D = Math.max(0.6, Math.min(1.2, dur));
  const out: SfxEvent[] = [{ event: `icon:${name}:draw`, file: 'content/sfx/pen_stroke-1.mp3', at, db: -22 }];
  const e = ICON_SFX[name];
  if (e && name !== 'arrow') out.push({ event: `icon:${name}:move`, file: e.file, at: at + e.at * D, db: e.db });
  return out;
};
