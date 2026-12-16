// kit (A6): демо 15 с — все элементы вместе на свободных фото Commons (Арами / Бюзанд, CC BY-SA, авторы — в report/kit/README.md).
// Рендер: npx remotion render src/index.ts kit-demo ../../report/kit/kit-demo.mp4 (звук сводит tools/kit_demo_sound.py — A7).
import React from 'react';
import { AbsoluteFill, Sequence, useCurrentFrame, useVideoConfig } from 'remotion';
import { useKitFonts, PAPER, INK, INK_LIGHT, SERIF, SANS, ACCENT, easeOut, prog, SfxEvent } from './core';
import { PhotoCamera, Parallax, CamKey, toScreen, cameraSfx } from './camera';
import { Subtitles, Word, SubStyle } from './subtitles';
import { ICON_NAMES, iconSfx } from './icons';
import { LineIcon } from './lineicon';      // Конд v7: стиль A вместо InkIcon
import { MEANINGS } from '../../icons/static';
import { Callout, InkArrow, InkCircle, calloutSfx, arrowSfx, circleSfx } from './annotate';
import { KitTransition, transitionSfx } from './transitions';
import { LowerThird, lowerThirdSfx } from './lowerthird';
import { SfxTrack, MusicBed } from './sound';

export const KIT_DEMO_FPS = 30;
export const KIT_DEMO_SEC = 15;

const A = { src: 'kit/oldnew.jpg', w: 2600, h: 1844 };
const B = { src: 'kit/roofless.jpg', w: 1500, h: 1000 };
const C = { src: 'kit/tree.jpg', w: 2600, h: 1461 };
const KA: CamKey[] = [{ t: 0, u: 0.5, v: 0.6, zoom: 1.0 }, { t: 4.6, u: 0.42, v: 0.62, zoom: 1.22 }];
const KB: CamKey[] = [{ t: 0, u: 0.5, v: 0.5, zoom: 1.0 }, { t: 4.4, u: 0.47, v: 0.36, zoom: 1.3 }];

// субтитры демо: тайминги «как от голоса» (в ролике — content/vo/<имя>-words.json)
const mk = (s: string, t0: number, per = 0.34): Word[] => s.split(' ').map((w, i) => ({ w, start: t0 + i * per, end: t0 + i * per + per * 0.85 }));
const WORDS: Word[] = [
  ...mk('Հին տունը մնաց նոր աշտարակների ստվերում։', 0.5),
  ...mk('Արամի իննում տանիք չկա։', 4.9),
  ...mk('Ներսում ծառեր են աճել։', 8.7),
];

// звук-события демо (для сведения): каждое — свой файл из карты звуков A7
export const KIT_DEMO_SFX: SfxEvent[] = [
  ...lowerThirdSfx(0.3), ...cameraSfx(0, 4.6), ...iconSfx('crane', 1.5, 1.1), ...calloutSfx(2.4),
  ...transitionSfx('inkWipe', 4.1, 0.6), ...circleSfx(5.4), ...arrowSfx(6.6), ...iconSfx('hammer', 6.9, 1.0),
  ...transitionSfx('paperTurn', 8.1, 0.7), ...lowerThirdSfx(8.6), ...iconSfx('eye', 9.4, 0.9),
  ...transitionSfx('inkBleed', 11.1, 0.7),
  ...ICON_NAMES.flatMap((n, i) => (i % 3 === 0 ? iconSfx(n, 11.4 + i * 0.12, 0.9).slice(1) : [])),
  ...transitionSfx('burnCut', 13.75, 0.4),
];

const ShotA: React.FC = () => {
  const ruin = toScreen(KA, 2.4, A.w, A.h, 0.35, 0.63);
  return (
    <PhotoCamera src={A.src} w={A.w} h={A.h} keys={KA}>
      <LineIcon name="build" x={860} y={360} size={150} at={1.5} dur={1.1} color={INK_LIGHT} />
      <Callout point={ruin} label={[470, 760]} text="Հին տուն · XIX դ." at={2.4} out={3.9} />
      <LowerThird year="2017" place="Բյուզանդի փողոց" at={0.3} out={3.8} />
    </PhotoCamera>
  );
};
const ShotB: React.FC<{ t0: number }> = ({ t0 }) => {
  const keys = KB.map((k) => ({ ...k, t: k.t + t0 }));
  const p0 = toScreen(keys, 5.4, B.w, B.h, 0.3, 0.31), p1 = toScreen(keys, 5.4, B.w, B.h, 0.64, 0.5);
  const sky = toScreen(keys, 6.6, B.w, B.h, 0.47, 0.37);
  return (
    <PhotoCamera src={B.src} w={B.w} h={B.h} keys={keys}>
      <InkCircle box={[p0[0], p0[1], p1[0], p1[1]]} at={5.4} dur={0.65} />
      <InkArrow from={[300, 280]} to={[sky[0] - 20, sky[1] - 40]} at={6.6} dur={0.55} bend={-70} />
      <LineIcon name="build" x={790} y={1060} size={140} at={6.9} dur={1.0} color={INK_LIGHT} />
    </PhotoCamera>
  );
};
const ShotC: React.FC = () => (
  <AbsoluteFill>
    <Parallax back={C.src} w={C.w} h={C.h} dur={3.4} dx={50} />
    <LineIcon name="shock" x={250} y={470} size={130} at={1.3} dur={0.9} color={INK_LIGHT} />
    <LowerThird year="2015" place="Արամի 9" at={0.5} />
  </AbsoluteFill>
);
const IconSheet: React.FC = () => (
  <AbsoluteFill style={{ background: PAPER }}>
    <div style={{ position: 'absolute', top: 300, width: '100%', textAlign: 'center', fontFamily: SERIF, fontWeight: 700, fontSize: 56, color: INK }}>
      11 նշան
    </div>
    {MEANINGS.map((m, i) => (
      <LineIcon key={m.id} name={m.id} x={250 + (i % 3) * 290} y={560 + Math.floor(i / 3) * 230} size={130} at={0.3 + i * 0.12} dur={1.0} color={INK} />
    ))}
  </AbsoluteFill>
);
const EndCard: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const a = easeOut(prog(f / fps, 0.1, 0.5));
  return (
    <AbsoluteFill style={{ background: PAPER, alignItems: 'center', justifyContent: 'center' }}>
      <div style={{ fontFamily: SERIF, fontWeight: 800, fontSize: 120, color: INK, opacity: a, transform: `translateY(${(1 - a) * 20}px)` }}>Չկա</div>
      <div style={{ fontFamily: SANS, fontWeight: 500, fontSize: 40, color: ACCENT, opacity: a, marginTop: 10 }}>chka.am · kit</div>
    </AbsoluteFill>
  );
};

// «плохой звук» (A7, учебный пример): один и тот же whoosh на каждое событие, громко; музыка громкая и без приглушения
const BAD_SFX: SfxEvent[] = KIT_DEMO_SFX.map((e) => ({ ...e, file: 'content/sfx/whoosh_thin.mp3', db: -3 }));
// «голос» демо: отрезки фраз субтитров — под ними музыка уходит на −8 dB (как sidechain в build_v2)
const VOICE: [number, number][] = [[0.5, 2.9], [4.9, 6.6], [8.7, 10.4]];

export const KitDemo: React.FC<{ sound?: 'good' | 'bad' | 'none'; subStyle?: SubStyle }> = ({ sound = 'good', subStyle = 'light' }) => {
  useKitFonts();
  const s = (sec: number) => Math.round(sec * KIT_DEMO_FPS);
  // планы как «слои с временем»: каждый живёт в своём Sequence, переходы склеивают соседей
  return (
    <AbsoluteFill style={{ background: '#000' }}>
      <KitTransition kind="inkWipe" at={4.1} dur={0.6}
        a={<ShotA />}
        b={<KitTransition kind="paperTurn" at={8.1} dur={0.7}
          a={<ShotB t0={4.1} />}
          b={<KitTransition kind="inkBleed" at={11.1} dur={0.7} origin={[540, 1000]}
            a={<Sequence from={s(8.1)} layout="none"><ShotC /></Sequence>}
            b={<KitTransition kind="burnCut" at={13.75} dur={0.4}
              a={<Sequence from={s(11.1)} layout="none"><IconSheet /></Sequence>}
              b={<Sequence from={s(13.95)} layout="none"><EndCard /></Sequence>} />} />} />} />
      {sound === 'good' && <><SfxTrack events={KIT_DEMO_SFX} /><MusicBed file="content/music/arami-stones-72.mp3" db={-20} voice={VOICE} total={KIT_DEMO_SEC} /></>}
      {sound === 'bad' && <><SfxTrack events={BAD_SFX} /><MusicBed file="content/music/arami-stones-72.mp3" db={-4} duckDb={0} total={KIT_DEMO_SEC} /></>}
      <Subtitles words={WORDS} keywords={['ստվերում', 'տանիք', 'ծառեր']} y={1150} to={11} style={subStyle} />
    </AbsoluteFill>
  );
};
