import React from 'react';
import { Composition } from 'remotion';
import { Promo, PromoProps } from './Promo';
import { ZvartnotsFlapboard, ZvartnotsPlan, ZvartnotsBoardingPass } from './setpieces/zvartnots';
import { MidUnfinished, MidVolumes, MidFinishCrumble } from './setpieces/mid';
import { AramiStones, AramiQuarter, AramiSignDrop } from './setpieces/arami';
import { KitDemo, KIT_DEMO_FPS, KIT_DEMO_SEC } from './kit/KitDemo';
import { KitOverlay } from './kit/Overlay';
import { withKitAudit } from './kit/audit';

const empty: PromoProps = {
  fps: 30, width: 1080, height: 1920, durationInFrames: 30, safe: [250, 600, 160],
  bg: { paper: '', grid: 60 }, fonts: [], cards: [], items: [], shakes: [],
};

// номера роликов V2 (docs/VIDEO-V2.md §10, реестр content/remotion/setpieces.json): длина и время событий — из props сцены
const spMeta = ({ props }: any) => ({ durationInFrames: props.durationInFrames, fps: props.fps, width: 1080, height: 1920 });
const spDefault = { durationInFrames: 270, fps: 60, width: 1080, height: 1920 };
const SETPIECES: [string, React.FC<any>][] = [
  ['sp-zvartnots-flapboard', ZvartnotsFlapboard],
  ['sp-zvartnots-plan', ZvartnotsPlan],
  ['sp-zvartnots-boardingpass', ZvartnotsBoardingPass],
  ['sp-mid-unfinished', MidUnfinished],
  ['sp-mid-volumes', MidVolumes],
  ['sp-mid-finish-crumble', MidFinishCrumble],
  ['sp-arami-stones', AramiStones],
  ['sp-arami-quarter', AramiQuarter],
  ['sp-arami-signdrop', AramiSignDrop],
];

// M2: каждый номер и слой kit проверяется покадрово (props.audit → src/kit/audit.tsx, v2/text_audit.mjs)
const AUDITED: [string, React.FC<any>][] = SETPIECES.map(([id, C]) => [id, withKitAudit(C)]);
const KitOverlayA = withKitAudit(KitOverlay as any);

export const Root: React.FC = () => (
  <>
  {AUDITED.map(([id, C]) => (
    <Composition key={id} id={id} component={C} defaultProps={spDefault as any} fps={60} width={1080} height={1920} durationInFrames={270}
      calculateMetadata={spMeta} />
  ))}
  <Composition id="kit-overlay" component={KitOverlayA as any} defaultProps={{ durationInFrames: 60, fps: 30, words: [], voAt: 0, keywords: [], subs: [], items: [] } as any}
    fps={30} width={1080} height={1920} durationInFrames={60} calculateMetadata={spMeta} />
  <Composition id="kit-demo" component={withKitAudit(KitDemo as any) as any} defaultProps={{ sound: 'good' }} fps={KIT_DEMO_FPS} width={1080} height={1920} durationInFrames={KIT_DEMO_FPS * KIT_DEMO_SEC} />
  <Composition
    id="promo"
    component={Promo as any}
    defaultProps={empty as any}
    fps={30}
    width={1080}
    height={1920}
    durationInFrames={30}
    calculateMetadata={({ props }: any) => ({
      durationInFrames: props.durationInFrames,
      fps: props.fps,
      width: props.width,
      height: props.height,
    })}
  />
  </>
);
