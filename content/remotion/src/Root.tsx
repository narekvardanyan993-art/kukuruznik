import React from 'react';
import { Composition } from 'remotion';
import { Promo, PromoProps } from './Promo';
import { ZvartnotsFlapboard, ZvartnotsPlan, ZvartnotsBoardingPass } from './setpieces/zvartnots';
import { MidUnfinished, MidVolumes, MidFinishCrumble } from './setpieces/mid';
import { AramiStones, AramiQuarter, AramiSignDrop } from './setpieces/arami';
import { KondLight, Kond17, KondSheets, KondNight, KondHome } from './setpieces/kond';
import { MarketBreak, MarketLetter, MarketPrice } from './setpieces/market';
import { KitDemo, KIT_DEMO_FPS, KIT_DEMO_SEC } from './kit/KitDemo';
import { KitOverlay } from './kit/Overlay';
import { PhotoMovesDemo, PM_FPS, PM_SEC } from './kit/PhotoMovesDemo';
import { withKitAudit } from './kit/audit';
import { LookDemo, LOOK_FPS, LOOK_SEC } from './kit/looks/LookDemo';
import { SPEC as LOOK_A } from './kit/looks/look-A';
import { SPEC as LOOK_B } from './kit/looks/look-B';
import { SPEC as LOOK_C } from './kit/looks/look-C';
import { SPEC as LOOK_D } from './kit/looks/look-D';
import { Table, Kinetic, Split } from './layouts';
import { StudioBoard, studioMeta } from './scenes/Studio';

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
  ['sp-kond-light', KondLight],
  ['sp-kond-17', Kond17],
  ['sp-kond-sheets', KondSheets],
  ['sp-kond-night', KondNight],
  ['sp-kond-home', KondHome],
  ['sp-market-break', MarketBreak],
  ['sp-market-letter', MarketLetter],
  ['sp-market-price', MarketPrice],
];

// M2: каждый номер и слой kit проверяется покадрово (props.audit → src/kit/audit.tsx, v2/text_audit.mjs)
// A16 (12.12): раскладки кадра на весь экран — план сцены {"layout": "table|kinetic|split", "props": {…}} (build_v2 render_layout)
const LAYOUTS: [string, React.FC<any>][] = [
  ['layout-table', Table],
  ['layout-kinetic', Kinetic],
  ['layout-split', Split],
];
const AUDITED: [string, React.FC<any>][] = [...SETPIECES, ...LAYOUTS].map(([id, C]) => [id, withKitAudit(C)]);
const KitOverlayA = withKitAudit(KitOverlay as any);

export const Root: React.FC = () => (
  <>
  {AUDITED.map(([id, C]) => (
    <Composition key={id} id={id} component={C} defaultProps={spDefault as any} fps={60} width={1080} height={1920} durationInFrames={270}
      calculateMetadata={spMeta} />
  ))}
  <Composition id="kit-overlay" component={KitOverlayA as any} defaultProps={{ durationInFrames: 60, fps: 30, words: [], voAt: 0, keywords: [], subs: [], items: [] } as any}
    fps={30} width={1080} height={1920} durationInFrames={60} calculateMetadata={spMeta} />
    {/* B8: 4 вида «нового вида» — демо 5,6 с, 60 к/с */}
    {[LOOK_A, LOOK_B, LOOK_C, LOOK_D].map((L) => <Composition key={L.id} id={`look-${L.id}`} component={LookDemo as any} defaultProps={{ spec: L } as any} fps={LOOK_FPS} width={1080} height={1920} durationInFrames={Math.round(LOOK_FPS * LOOK_SEC)} />)}
  {/* Монтажёр шаг 2 (19.12): доска сцен грамматики — props.board = content/studio/ИМЯ/board.json */}
  <Composition id="studio" component={StudioBoard as any} defaultProps={{ board: { name: 'empty', fps: 30, scenes: [] } } as any}
    fps={30} width={1080} height={1920} durationInFrames={30} calculateMetadata={studioMeta} />
  <Composition id="photomoves-demo" component={PhotoMovesDemo as any} fps={PM_FPS} width={1080} height={1920} durationInFrames={PM_FPS * PM_SEC} />
  <Composition id="kit-demo"component={withKitAudit(KitDemo as any) as any} defaultProps={{ sound: 'good' }} fps={KIT_DEMO_FPS} width={1080} height={1920} durationInFrames={KIT_DEMO_FPS * KIT_DEMO_SEC} />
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
