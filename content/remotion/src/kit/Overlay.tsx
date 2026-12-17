// kit (M1, r28+): слой kit поверх всего ролика V2 — прозрачная композиция «kit-overlay». build_v2.py (kit_overlay) считает экранные
// координаты по камере планов и время от начала ролика, рендерит этот слой с альфой (ProRes 4444) и кладёт поверх склейки.
// Элементы: субтитры в такт голосу (words.json), обвод, стрелка, выноска, иконка, плашка год·место, засвет (burnCut без второго плана).
import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { useKitFonts, prog } from './core';
import { Subtitles, Word, SubStyle } from './subtitles';
import { LineIcon } from './lineicon';     // Конд v7: стиль A (Lucide-линия + Lottie); InkIcon (icons.tsx, тушь) больше не используется
import { Callout, InkArrow, InkCircle } from './annotate';
import { LowerThird } from './lowerthird';
import { HeroIcon, HeroId } from '../../icons/HeroIcon';

type Pt = [number, number];
export type KitItem =
  | { el: 'circle'; box: [number, number, number, number]; at: number; dur?: number; out?: number; color?: string }
  | { el: 'arrow'; from: Pt; to: Pt; at: number; dur?: number; bend?: number; out?: number; color?: string }
  | { el: 'callout'; point: Pt; label: Pt; text: string; at: number; out?: number; size?: number }
  | { el: 'icon'; name: string; x: number; y: number; size?: number; at: number; dur?: number; out?: number; color?: string }
  | { el: 'hero'; id: HeroId; x: number; y: number; size?: number; at: number; out?: number; color?: string; accent?: string; seed?: boolean }   // иконка-герой, стиль A «Перо» (Нарек 17.12)
  | { el: 'lowerthird'; year: string; place: string; placeSize?: number; at: number; out?: number; y?: number }
  | { el: 'flash'; at: number; dur?: number };

export type KitOverlayProps = {
  durationInFrames: number; fps: number;
  words: Word[]; voAt: number; keywords: string[];
  subs: { from: number; to: number; y: number; style?: SubStyle; color?: string; accent?: string; backing?: string; shadow?: string }[];
  subStyle?: SubStyle;
  items: KitItem[];
};

const Flash: React.FC<{ at: number; dur: number }> = ({ at, dur }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const k = prog(f / fps, at, dur);
  if (k <= 0 || k >= 1) return null;
  const fl = Math.sin(k * Math.PI);
  return (
    <AbsoluteFill>
      {/* M2: мягкий засвет (свет из линзы), без бумаги на весь кадр */}
      <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 42%, rgba(255,246,228,${0.75 * fl}), rgba(255,236,205,${0.35 * fl}) 45%, rgba(0,0,0,0) 80%)` }} />
    </AbsoluteFill>
  );
};

export const KitOverlay: React.FC<KitOverlayProps> = ({ words, voAt, keywords, subs, items, subStyle = 'light' }) => {
  useKitFonts();
  return (
    <AbsoluteFill style={{ background: 'transparent' }}>
      {items.map((x, i) => {
        switch (x.el) {
          case 'circle': return <InkCircle key={i} box={x.box} at={x.at} dur={x.dur ?? 0.55} out={x.out} color={x.color} seed={i + 3} />;
          case 'arrow': return <InkArrow key={i} from={x.from} to={x.to} at={x.at} dur={x.dur ?? 0.5} bend={x.bend ?? 60} out={x.out} color={x.color} seed={i + 3} />;
          case 'callout': return <Callout key={i} point={x.point} label={x.label} text={x.text} at={x.at} out={x.out} size={x.size} seed={i + 3} />;
          case 'icon': return <LineIcon key={i} name={x.name} x={x.x} y={x.y} size={x.size ?? 150} at={x.at} dur={x.dur ?? 1.0} out={x.out} color={x.color ?? '#f4ecdc'} />;
          case 'hero': return (
            <div key={i} style={{ position: 'absolute', inset: 0, filter: 'drop-shadow(0 4px 14px rgba(0,0,0,0.5))' }}>
              <HeroIcon id={x.id} look="A" x={x.x} y={x.y} size={x.size ?? 340} at={x.at} exitAt={x.out !== undefined ? Math.max(0.6, x.out - x.at - 0.1) : undefined}
                ink={x.color ?? '#F4ECDC'} accent={x.accent ?? '#E8B57A'} seed={x.seed} />
            </div>
          );
          case 'lowerthird': return <LowerThird key={i} year={x.year} place={x.place} placeSize={x.placeSize} at={x.at} out={x.out} y={x.y} />;
          case 'flash': return <Flash key={i} at={x.at} dur={x.dur ?? 0.4} />;
          default: return null;
        }
      })}
      {subs.map((s, i) => (
        <Subtitles key={`s${i}`} words={words} offset={voAt} keywords={keywords} y={s.y} from={s.from} to={s.to} style={s.style ?? subStyle}
          color={s.color} accent={s.accent} backing={s.backing} shadow={s.shadow} />
      ))}
    </AbsoluteFill>
  );
};
