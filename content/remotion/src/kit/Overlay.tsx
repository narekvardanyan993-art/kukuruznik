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
import { HeroIcon, HeroId, EXIT_DUR } from '../../icons/HeroIcon';

// Подложка иконки-героя (Нарек 17.12 04:02: «иконки на картинках иногда не видны»): мягкий стеклянный круг в палитре вида C
// (тушь #1E1B18 как стекло, светлая линия иконки). Числа — те же, что в tools/studio_law.py HERO_PLATE_* (гейт С42: контраст линии
// к фону под ней ≥ 4,5:1 считается по этим цифрам; тест test_studio_law следит, чтобы они совпадали).
export const HERO_PLATE = { r: 30, g: 27, b: 24, a: 0.72, scale: 1.2 };
export const HeroPlate: React.FC<{ x: number; y: number; size: number; at: number; exitAt?: number }> = ({ x, y, size, at, exitAt }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps - at;
  if (t < 0) return null;
  const tin = Math.min(1, t / 0.28);
  const te = exitAt !== undefined ? Math.min(1, Math.max(0, (t - exitAt) / EXIT_DUR)) : 0;
  const k = (1 - Math.pow(1 - tin, 3)) * (1 - te);
  const d = size * HERO_PLATE.scale;
  const { r, g, b, a } = HERO_PLATE;
  return (
    <div style={{ position: 'absolute', left: x - d / 2, top: y - d / 2, width: d, height: d, borderRadius: '50%', opacity: k,
      transform: `scale(${0.86 + 0.14 * k})`,
      background: `radial-gradient(circle at 32% 24%, rgba(255,248,232,0.17), rgba(255,248,232,0) 58%), rgba(${r},${g},${b},${a})`,
      border: '1.5px solid rgba(244,236,220,0.30)', boxShadow: '0 10px 30px rgba(0,0,0,0.34), inset 0 1px 0 rgba(255,255,255,0.14)' }} />
  );
};

type Pt = [number, number];
export type KitItem =
  | { el: 'circle'; box: [number, number, number, number]; at: number; dur?: number; out?: number; color?: string }
  | { el: 'arrow'; from: Pt; to: Pt; at: number; dur?: number; bend?: number; out?: number; color?: string }
  | { el: 'callout'; point: Pt; label: Pt; text: string; at: number; out?: number; size?: number }
  | { el: 'icon'; name: string; x: number; y: number; size?: number; at: number; dur?: number; out?: number; color?: string }
  | { el: 'hero'; id: HeroId; x: number; y: number; size?: number; at: number; out?: number; color?: string; accent?: string; seed?: boolean; plate?: boolean }   // иконка-герой (plate: false — без подложки, только на ровном спокойном фоне; гейт С42), стиль A «Перо» (Нарек 17.12)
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
              {x.plate !== false && <HeroPlate x={x.x} y={x.y} size={x.size ?? 340} at={x.at} exitAt={x.out !== undefined ? Math.max(0.6, x.out - x.at - 0.1) : undefined} />}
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
