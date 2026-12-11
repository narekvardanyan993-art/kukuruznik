// kit (A6): 4 перехода между планами в стиле «тушь и бумага». Каждый — обёртка над двумя планами A → B на отрезке [at, at+dur].
//   inkWipe   — по кадру проходит мазок кисти (рваный край), за ним открывается B;
//   paperTurn — лист A уходит вбок, как страница архива (с тенью), под ним B;
//   inkBleed  — тушь растекается пятном из точки, пятно становится окном в B;
//   burnCut   — короткая вспышка бумаги / «засвет» и мягкая склейка (для удара).
// <KitTransition kind="inkWipe" at={2} dur={0.6} a={<A/>} b={<B/>} />
import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { INK, PAPER, InkFilter, easeInOut, easeOut, prog, noise1, SfxEvent } from './core';

export type TransitionKind = 'inkWipe' | 'paperTurn' | 'inkBleed' | 'burnCut';
type Props = { kind: TransitionKind; at: number; dur?: number; a: React.ReactNode; b: React.ReactNode; origin?: [number, number]; seed?: number };

const W = 1080, H = 1920;

// рваный край мазка: многоугольник, левая граница идёт по шуму
const wipePoly = (k: number, seed: number) => {
  const pts: string[] = [];
  const edge = -260 + (W + 520) * k;           // позиция края
  const N = 96;
  for (let i = 0; i <= N; i++) {
    const y = (i / N) * H;
    const off = 34 * noise1(i * 0.22, seed) + 9 * noise1(i * 1.7, seed + 3) + (y / H) * 160;   // наклон мазка + щетина
    pts.push(`${(edge - off).toFixed(1)},${y.toFixed(1)}`);
  }
  return `0,0 ${pts.join(' ')} 0,${H}`;
};
// пятно туши: радиус гуляет по углу
const blobPath = (cx: number, cy: number, r: number, seed: number) => {
  const N = 64;
  let d = '';
  for (let i = 0; i <= N; i++) {
    const a = (i / N) * Math.PI * 2;
    const rr = r * (1 + 0.16 * noise1(i * 0.5, seed) + 0.06 * noise1(i * 2.3, seed + 9));
    d += `${i ? 'L' : 'M'}${(cx + Math.cos(a) * rr).toFixed(1)} ${(cy + Math.sin(a) * rr).toFixed(1)}`;
  }
  return d + 'Z';
};

export const KitTransition: React.FC<Props> = ({ kind, at, dur = 0.6, a, b, origin = [540, 900], seed = 4 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  if (t < at) return <AbsoluteFill>{a}</AbsoluteFill>;
  if (t >= at + dur) return <AbsoluteFill>{b}</AbsoluteFill>;
  const k = prog(t, at, dur);
  const id = `tr-${kind}-${seed}`;
  if (kind === 'inkWipe') {
    const kk = easeInOut(k);
    return (
      <AbsoluteFill>
        <AbsoluteFill>{a}</AbsoluteFill>
        <AbsoluteFill style={{ clipPath: `url(#${id})` }}>{b}</AbsoluteFill>
        <svg width={W} height={H} style={{ position: 'absolute', inset: 0 }}>
          <defs><clipPath id={id}><polygon points={wipePoly(kk, seed)} /></clipPath><InkFilter id={`${id}-f`} seed={seed} scale={10} freq={0.02} /></defs>
          {/* сам мазок: тёмная полоса туши вдоль края, сухая кисть */}
          <polygon points={wipePoly(kk, seed)} fill="none" stroke={INK} strokeWidth={26} opacity={0.8 * Math.sin(k * Math.PI)} strokeLinejoin="round" filter={`url(#${id}-f)`} />
          <polygon points={wipePoly(kk - 0.012, seed + 1)} fill="none" stroke={INK} strokeWidth={6} opacity={0.45 * Math.sin(k * Math.PI)} strokeDasharray="40 14 8 22" />
        </svg>
      </AbsoluteFill>
    );
  }
  if (kind === 'paperTurn') {
    const kk = easeInOut(k);
    return (
      <AbsoluteFill style={{ perspective: 2200 }}>
        <AbsoluteFill>{b}</AbsoluteFill>
        <AbsoluteFill style={{ background: `rgba(0,0,0,${0.45 * (1 - kk)})` }} />
        <AbsoluteFill style={{ transformOrigin: '0% 50%', transform: `rotateY(${-100 * kk}deg)`, boxShadow: `${30 * kk}px 0 80px rgba(0,0,0,${0.5 * kk})`, backfaceVisibility: 'hidden', overflow: 'hidden' }}>
          {a}
          <AbsoluteFill style={{ background: `linear-gradient(90deg, rgba(239,229,208,0) 40%, rgba(239,229,208,${0.5 * kk}))` }} />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }
  if (kind === 'inkBleed') {
    const r = 30 + 1500 * easeOut(Math.pow(k, 1.25));
    const ring = Math.min(1, k * 3) * (1 - k);
    return (
      <AbsoluteFill>
        <AbsoluteFill>{a}</AbsoluteFill>
        <AbsoluteFill style={{ clipPath: `url(#${id})` }}>{b}</AbsoluteFill>
        <svg width={W} height={H} style={{ position: 'absolute', inset: 0 }}>
          <defs><clipPath id={id}><path d={blobPath(origin[0], origin[1], r, seed)} /></clipPath></defs>
          <path d={blobPath(origin[0], origin[1], r * 1.02, seed)} fill="none" stroke={INK} strokeWidth={26} opacity={0.9 * ring} />
        </svg>
      </AbsoluteFill>
    );
  }
  // burnCut: A засвечивается в бумагу, склейка в середине, B проявляется из бумаги
  const flash = Math.sin(k * Math.PI);
  return (
    <AbsoluteFill>
      <AbsoluteFill>{k < 0.5 ? a : b}</AbsoluteFill>
      <AbsoluteFill style={{ background: PAPER, opacity: 0.92 * flash, mixBlendMode: 'screen' }} />
      <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 45%, rgba(255,240,210,${0.6 * flash}), rgba(0,0,0,0) 70%)` }} />
    </AbsoluteFill>
  );
};

// звук переходов (карта звуков A7): кисть / бумага / мягкое «вдыхание» туши / удар
export const TRANSITION_SFX: Record<TransitionKind, { file: string; db: number; lead: number }> = {
  inkWipe: { file: 'content/sfx/brush_swipe-1.mp3', db: -16, lead: 0.05 },
  paperTurn: { file: 'content/sfx/paper_turn-1.mp3', db: -14, lead: 0.0 },
  inkBleed: { file: 'content/sfx/ink_bleed-1.mp3', db: -20, lead: 0.0 },
  burnCut: { file: 'content/sfx/impact_soft-1.mp3', db: -10, lead: 0.0 },
};
export const transitionSfx = (kind: TransitionKind, at: number, dur = 0.6): SfxEvent[] => {
  const e = TRANSITION_SFX[kind];
  return [{ event: `transition:${kind}`, file: e.file, at: Math.max(0, at - e.lead + (kind === 'burnCut' ? dur / 2 - 0.03 : 0)), db: e.db }];
};
