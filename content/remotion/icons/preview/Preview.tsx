// icons-1612: превью библиотеки иконок для выбора Нарека (в ролики не встроено).
// icons-sheet — лист «старые vs новые»: строка — смысл, столбцы — старая иконка kit (тушь), стили A–D, Lottie.
// icons-anim — 7 с: 4 анимированные иконки (Lottie) на стене вида C, каждая играет дважды.
import React from 'react';
import { AbsoluteFill, Freeze, Sequence, useCurrentFrame, useVideoConfig } from 'remotion';
import { StaticIcon, LottieIcon, C_INK, C_MUTED, C_ACCENT, C_WALL, IconId } from '../ChkaIcon';
import { STYLES, MEANINGS, STATIC, IconStyle } from '../static';
import { LOTTIE_META } from '../lottie';
import { InkIcon, IconName } from '../../src/kit/icons';

const SANS = '"Helvetica Neue", Arial, sans-serif';
const SERIF = 'Georgia, "Times New Roman", serif';
const wall: React.CSSProperties = { background: `radial-gradient(ellipse at 50% -10%, #f7f5f0 0%, ${C_WALL} 55%, #e4e0d8 100%)` };

const LABEL_W = 300, COL_W = 190, ROW_H = 150, HEAD = 250, PAD = 60, ICON = 84;
export const SHEET_W = PAD * 2 + LABEL_W + COL_W * 6;
export const SHEET_H = HEAD + ROW_H * MEANINGS.length + 150;
const LOOKS: IconStyle[] = ['A', 'B', 'C', 'D'];

const Cell: React.FC<{ x: number; y: number; children: React.ReactNode }> = ({ x, y, children }) => (
  <div style={{ position: 'absolute', left: x, top: y, width: COL_W, height: ROW_H, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>{children}</div>
);

export const IconsSheet: React.FC = () => {
  const cols = ['Сейчас (kit, тушь)', ...LOOKS.map((l) => `${l} · ${STYLES[l].name}`), 'Lottie (анимация)'];
  return (
    <AbsoluteFill style={{ ...wall, fontFamily: SANS, color: C_INK }}>
      <div style={{ position: 'absolute', left: PAD, top: 48, fontFamily: SERIF, fontSize: 52, fontWeight: 600 }}>Иконки роликов — старые и новые</div>
      <div style={{ position: 'absolute', left: PAD, top: 120, fontSize: 24, color: C_MUTED, width: SHEET_W - PAD * 2 }}>
        Палитра вида C «Галерея». Новые — Lucide (ISC), Phosphor (MIT), Tabler (MIT), анимации useAnimations (MIT) и свои «рисуется штрихом» по путям Tabler. Бледная рамка — в наборе нет, взято из Tabler.
      </div>
      {cols.map((c, i) => (
        <div key={c} style={{ position: 'absolute', left: PAD + LABEL_W + i * COL_W, top: HEAD - 64, width: COL_W, textAlign: 'center', fontSize: 19, fontWeight: 600, color: i === 0 ? C_ACCENT : C_INK, lineHeight: 1.2 }}>{c}</div>
      ))}
      {MEANINGS.map((m, r) => {
        const y = HEAD + r * ROW_H;
        const meta = (LOTTIE_META as any)[m.id];
        const gen = String(meta.src).startsWith('своя');
        return (
          <React.Fragment key={m.id}>
            <div style={{ position: 'absolute', left: PAD, top: y, width: SHEET_W - PAD * 2, height: ROW_H, borderTop: '1px solid rgba(30,27,24,0.12)' }} />
            <div style={{ position: 'absolute', left: PAD, top: y + 48, width: LABEL_W - 20, fontFamily: SERIF, fontSize: 30 }}>{m.ru}</div>
            <div style={{ position: 'absolute', left: PAD, top: y + 90, fontSize: 16, color: C_MUTED }}>{m.id}</div>
            <Cell x={PAD + LABEL_W} y={y}>
              {m.old ? (
                <div style={{ position: 'relative', width: ICON, height: ICON }}>
                  <InkIcon name={m.old as IconName} x={ICON / 2} y={ICON / 2} size={ICON / 1.15} at={0} dur={1.0} seed={r + 2} />
                </div>
              ) : <span style={{ fontSize: 18, color: C_MUTED }}>— нет</span>}
            </Cell>
            {LOOKS.map((l, i) => (
              <Cell key={l} x={PAD + LABEL_W + (i + 1) * COL_W} y={y}>
                <div style={{ padding: 10, borderRadius: 14, outline: STATIC[m.id][l].fill ? '2px dashed rgba(142,59,46,0.35)' : 'none' }}>
                  <StaticIcon id={m.id as IconId} look={l} size={ICON} />
                </div>
              </Cell>
            ))}
            <Cell x={PAD + LABEL_W + 5 * COL_W} y={y}>
              <Freeze frame={gen ? meta.op - 1 : 0}><LottieIcon id={m.id as IconId} size={ICON + 16} /></Freeze>
            </Cell>
          </React.Fragment>
        );
      })}
      <div style={{ position: 'absolute', left: PAD, top: SHEET_H - 110, fontSize: 21, color: C_MUTED, width: SHEET_W - PAD * 2, lineHeight: 1.4 }}>
        Выбор: одна буква A / B / C / D. Анимация (Lottie) — общая для всех стилей; играет в preview.mp4. В ролики пока не встроено.
      </div>
    </AbsoluteFill>
  );
};

export const ANIM_FPS = 30;
export const ANIM_SEC = 7;
const ANIM: { id: IconId; ru: string }[] = [
  { id: 'place', ru: 'место' }, { id: 'build', ru: 'стройка' }, { id: 'time', ru: 'время' }, { id: 'shock', ru: 'внимание' },
];
export const IconsAnim: React.FC = () => {
  const { fps } = useVideoConfig();
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ ...wall, fontFamily: SANS, color: C_INK }}>
      <div style={{ position: 'absolute', top: 70, width: '100%', textAlign: 'center', fontFamily: SERIF, fontSize: 46, fontWeight: 600 }}>Анимированные иконки · Lottie</div>
      {ANIM.map((a, i) => {
        const cx = 270 + (i % 2) * 540, cy = 380 + Math.floor(i / 2) * 430;
        const first = Math.round((0.4 + i * 0.35) * fps), second = Math.round((3.8 + i * 0.35) * fps);
        return (
          <React.Fragment key={a.id}>
            <div style={{ position: 'absolute', left: cx - 170, top: cy - 170, width: 340, height: 340, borderRadius: 28, background: 'rgba(255,255,255,0.45)', boxShadow: '0 1px 2px rgba(0,0,0,0.12), 0 18px 40px rgba(0,0,0,0.10)' }} />
            {f < first && (
              <Freeze frame={0}><div style={{ position: 'absolute', left: cx - 110, top: cy - 130 }}><LottieIcon id={a.id} size={220} /></div></Freeze>
            )}
            <Sequence from={first} durationInFrames={second - first} layout="none">
              <div style={{ position: 'absolute', left: cx - 110, top: cy - 130 }}><LottieIcon id={a.id} size={220} /></div>
            </Sequence>
            <Sequence from={second} layout="none">
              <div style={{ position: 'absolute', left: cx - 110, top: cy - 130 }}><LottieIcon id={a.id} size={220} /></div>
            </Sequence>
            <div style={{ position: 'absolute', left: cx - 170, top: cy + 105, width: 340, textAlign: 'center', fontSize: 30, color: C_MUTED }}>{a.ru}</div>
          </React.Fragment>
        );
      })}
    </AbsoluteFill>
  );
};
