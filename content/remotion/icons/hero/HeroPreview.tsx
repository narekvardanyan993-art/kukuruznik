// hero-icons: превью для выбора Нарека (в ролики не встроено).
// hero-anim — 11 с, 1080×1920: 4 стиля (2×2), в каждой клетке 6 смыслов по очереди, иконка 340 px = 31 % ширины кадра;
//             уход каждой иконки скручивается в точку, из неё рождается следующая. Кадр 0 — уже иконки + крючок-текст (С41).
// hero-sheet — лист: строка = стиль; сверху 6 смыслов «на месте», снизу фазы «потери» (как иконка живёт во времени).
import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { HeroIcon, HeroStyle, HERO_ICONS, HERO_ORDER, HERO_STYLES, EXIT_DUR } from '../HeroIcon';

const SANS = '"Helvetica Neue", Arial, sans-serif';
const SERIF = 'Georgia, "Times New Roman", serif';
const ACCENT = '#C4583F';
const LIGHT = { bg: '#EFEAE1', ink: '#1E1B18', muted: '#6E655B' };
const DARK = { bg: '#1F1B17', ink: '#F3EDE3', muted: '#B4AA9C' };
const SCHEME: Record<HeroStyle, typeof LIGHT> = { A: LIGHT, B: DARK, C: DARK, D: LIGHT };
const LOOKS: HeroStyle[] = ['A', 'B', 'C', 'D'];

export const ANIM_FPS = 30, ANIM_SEC = 11;
const STEP = 1.8, FIRST = -0.9;       // смена смысла каждые 1,8 с; первая иконка вошла за 0,9 с до кадра 0 — кадр 0 не пустой
const HEAD = 300, CELL_W = 540, CELL_H = (1920 - HEAD) / 2, ICON = 340;

const Cell: React.FC<{ look: HeroStyle; col: number; row: number }> = ({ look, col, row }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const c = SCHEME[look];
  const x0 = col * CELL_W, y0 = HEAD + row * CELL_H;
  const cx = x0 + CELL_W / 2, cy = y0 + CELL_H / 2 + 10;
  const cur = Math.max(0, Math.min(HERO_ORDER.length - 1, Math.floor((t - FIRST) / STEP)));
  const lt = t - FIRST - cur * STEP;
  const la = cur === HERO_ORDER.length - 1 ? interpolate(lt, [0.15, 0.4], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
    : interpolate(lt, [0.15, 0.4, STEP - EXIT_DUR - 0.1, STEP - EXIT_DUR + 0.1], [0, 1, 1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const labelA = cur === 0 && t < 0.5 ? 1 : la;
  return (
    <>
      <div style={{ position: 'absolute', left: x0, top: y0, width: CELL_W, height: CELL_H, background: c.bg }} />
      <div style={{ position: 'absolute', left: x0 + 34, top: y0 + 26, fontFamily: SERIF, fontSize: 70, fontWeight: 700, color: ACCENT, lineHeight: 1 }}>{look}</div>
      <div style={{ position: 'absolute', left: x0 + 100, top: y0 + 30, fontFamily: SANS, fontSize: 34, fontWeight: 700, color: c.ink }}>{HERO_STYLES[look].name}</div>
      <div style={{ position: 'absolute', left: x0 + 100, top: y0 + 72, fontFamily: SANS, fontSize: 22, color: c.muted, width: CELL_W - 130 }}>{HERO_STYLES[look].ru}</div>
      {HERO_ORDER.map((id, i) => (
        <HeroIcon key={id} id={id} look={look} x={cx} y={cy} size={ICON} at={FIRST + i * STEP}
          exitAt={i < HERO_ORDER.length - 1 ? STEP - EXIT_DUR : undefined} seed={i > 0}
          ink={c.ink} ground={c.bg} accent={ACCENT} />
      ))}
      <div style={{ position: 'absolute', left: x0, top: y0 + CELL_H - 92, width: CELL_W, textAlign: 'center', fontFamily: SANS, fontSize: 38, fontWeight: 600,
        color: c.ink, opacity: labelA, transform: `translateY(${(1 - labelA) * 12}px)` }}>{HERO_ICONS[HERO_ORDER[cur]].ru}</div>
    </>
  );
};

export const HeroAnim: React.FC = () => (
  <AbsoluteFill style={{ background: '#16130F' }}>
    <div style={{ position: 'absolute', left: 0, top: 0, width: 1080, height: HEAD, background: ACCENT }} />
    <div style={{ position: 'absolute', left: 60, top: 58, fontFamily: SERIF, fontSize: 92, fontWeight: 700, color: '#FFF8EE', lineHeight: 1 }}>Иконки-герои</div>
    <div style={{ position: 'absolute', left: 62, top: 178, fontFamily: SANS, fontSize: 42, fontWeight: 600, color: '#FFF8EE', opacity: 0.92 }}>4 стиля — выбери A, B, C или D</div>
    {LOOKS.map((l, i) => <Cell key={l} look={l} col={i % 2} row={Math.floor(i / 2)} />)}
  </AbsoluteFill>
);

// ---------- лист ----------
const S_LABEL = 330, S_COL = 300, S_BAND = 600, S_HEAD = 250;
export const SHEET_W = S_LABEL + S_COL * 6 + 40;
export const SHEET_H = S_HEAD + S_BAND * 4 + 70;
const PHASES = [0.12, 0.3, 0.55, 1.2, 1.55, 2.3];   // «потеря»: штрих → «тук» → удар сердца → трещина → распад → осколки

export const HeroSheet: React.FC = () => (
  <AbsoluteFill style={{ background: '#16130F', fontFamily: SANS }}>
    <div style={{ position: 'absolute', left: 0, top: 0, width: SHEET_W, height: S_HEAD, background: ACCENT }} />
    <div style={{ position: 'absolute', left: 50, top: 46, fontFamily: SERIF, fontSize: 66, fontWeight: 700, color: '#FFF8EE' }}>Иконки-герои — 4 стиля анимации</div>
    <div style={{ position: 'absolute', left: 52, top: 140, fontSize: 28, color: '#FFF8EE', opacity: 0.92, width: SHEET_W - 100 }}>
      Сверху в каждой строке — 6 смыслов в середине жизни (вторичное движение идёт). Снизу — «потеря» во времени: штрих → пружина → удар → трещина → распад.
      Пути Lucide (ISC) и Tabler (MIT), анимация — свой компонент HeroIcon (по кадру Remotion).
    </div>
    {LOOKS.map((look, r) => {
      const c = SCHEME[look];
      const y0 = S_HEAD + r * S_BAND;
      return (
        <React.Fragment key={look}>
          <div style={{ position: 'absolute', left: 0, top: y0, width: SHEET_W, height: S_BAND - 6, background: c.bg }} />
          <div style={{ position: 'absolute', left: 40, top: y0 + 40, fontFamily: SERIF, fontSize: 120, fontWeight: 700, color: ACCENT, lineHeight: 1 }}>{look}</div>
          <div style={{ position: 'absolute', left: 40, top: y0 + 180, fontSize: 42, fontWeight: 700, color: c.ink }}>{HERO_STYLES[look].name}</div>
          <div style={{ position: 'absolute', left: 40, top: y0 + 236, fontSize: 25, color: c.muted, width: S_LABEL - 60 }}>{HERO_STYLES[look].ru}</div>
          {HERO_ORDER.map((id, i) => {
            const cx = S_LABEL + S_COL * i + S_COL / 2;
            return (
              <React.Fragment key={id}>
                <HeroIcon id={id} look={look} x={cx} y={y0 + 165} size={175} time={1.45 + i * 0.13} ink={c.ink} ground={c.bg} accent={ACCENT} />
                <div style={{ position: 'absolute', left: cx - S_COL / 2, top: y0 + 300, width: S_COL, textAlign: 'center', fontSize: 26, fontWeight: 600, color: c.ink }}>{HERO_ICONS[id].ru}</div>
              </React.Fragment>
            );
          })}
          {PHASES.map((tm, i) => {
            const cx = S_LABEL + S_COL * i + S_COL / 2;
            return (
              <React.Fragment key={`ph${i}`}>
                <HeroIcon id="loss" look={look} x={cx} y={y0 + 448} size={105} time={tm} ink={c.ink} ground={c.bg} accent={ACCENT} />
                <div style={{ position: 'absolute', left: cx - S_COL / 2, top: y0 + 540, width: S_COL, textAlign: 'center', fontSize: 20, color: c.muted }}>{tm.toFixed(2).replace('.', ',')} с</div>
              </React.Fragment>
            );
          })}
        </React.Fragment>
      );
    })}
  </AbsoluteFill>
);
