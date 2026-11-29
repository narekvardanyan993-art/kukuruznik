import React, { useEffect, useState } from 'react';
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
import { Paper } from './parts/Paper';
import { Backdrop, BgPart } from './parts/Backdrop';
import { CardP, CardSeq } from './parts/Card';
import { FontCtx, Item, ItemP } from './parts/Items';
import { PlanP, PlanView } from './parts/Plans';
import { TextAudit } from './parts/Audit';

export type PromoProps = {
  fps: number; width: number; height: number; durationInFrames: number;
  safe: [number, number, number];
  bg: { paper: string; grid: number };
  fonts: { family: string; path: string; range: string; weight?: string }[];
  cards: CardP[];
  items: ItemP[];
  plans?: PlanP[];         // монтаж v3 (plans.mjs): план = приём азбуки MOTION-V3 §4
  bgs?: { from: number; to: number; tint: string; first: boolean; last: boolean; fade: number }[];   // фон по частям (plans.mjs BG)
  backdrop?: { parts: BgPart[] };   // живой фон по смысловым частям (пункт 7 починки монтажа, plans.mjs planBackdrop)
  props?: ItemP[];          // вещички по словам голоса (пункт 7, plans.mjs planProp) — значки в бумажном кружке
  only?: 'backdrop';        // проверка фона: только бумага + живой фон, без картинок и текста (audit_text.mjs, paper-check)
  shakes: { t: number; amp: number }[];
  showSafe?: boolean;
  audit?: boolean;         // покадровая проверка текста (audit_text.mjs); в обычном рендере выключена
  // безопасный кадр TikTok (zone.mjs): видимая ширина на высоком экране, верх и низ интерфейса, колонка кнопок
  zone?: { crop: [number, number]; top: number; bottom: number; rail: { x: number; y0: number; y1: number }; pad: number };
};

/** Фильтры «карандаш» и «штемпельная краска» — один раз на весь кадр. */
const Defs: React.FC = () => (
  <svg width="0" height="0" style={{ position: 'absolute' }}>
    <defs>
      <filter id="pencil" x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="2" seed="3" result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale="4" xChannelSelector="R" yChannelSelector="G" />
      </filter>
      <filter id="pencil2" x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency="0.03" numOctaves="2" seed="11" result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale="6" xChannelSelector="G" yChannelSelector="R" />
      </filter>
      <filter id="pencilS" x="-20%" y="-20%" width="140%" height="140%">
        <feTurbulence type="fractalNoise" baseFrequency="0.6" numOctaves="1" seed="5" result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale="0.7" xChannelSelector="R" yChannelSelector="G" />
      </filter>
      <filter id="ink" x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" seed="7" result="g" />
        <feColorMatrix in="g" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.6 1.55" result="m" />
        <feComposite in="SourceGraphic" in2="m" operator="in" result="s" />
        <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="9" result="w" />
        <feDisplacementMap in="s" in2="w" scale="3" xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </defs>
  </svg>
);

const useFonts = (fonts: PromoProps['fonts']) => {
  const [h] = useState(() => delayRender('fonts'));
  const [ready, setReady] = useState(0);
  useEffect(() => {
    Promise.all(fonts.map(async (f) => {
      const ff = new FontFace(f.family, `url(${staticFile(f.path)}) format("woff2")`, { weight: f.weight ?? '100 900', unicodeRange: f.range });
      await ff.load();
      (document as any).fonts.add(ff);
    })).then(() => { setReady(1); continueRender(h); }).catch((e) => { console.error(e); setReady(1); continueRender(h); });
  }, [fonts, h]);
  return ready;
};

export const Promo: React.FC<PromoProps> = (P) => {
  const fontsReady = useFonts(P.fonts);
  const g = useCurrentFrame();
  const T = g / P.fps;
  const shakeAt = (frame: number) => {
    const t = frame / P.fps;
    let x = 0, y = 0;
    for (const s of P.shakes) {
      const d = t - s.t;
      if (d < 0 || d > 0.5) continue;
      const e = s.amp * Math.exp(-d * 9);
      x += e * Math.sin(d * 2 * Math.PI * 17);
      y += e * 0.7 * Math.cos(d * 2 * Math.PI * 13);
    }
    return { x, y };
  };
  const sh = shakeAt(g);
  const free = P.items.filter((i) => !i.on && i.kind !== 'sfx');
  return (
    <AbsoluteFill data-root="1" style={{ overflow: 'hidden' }}>
      {P.audit && fontsReady ? <TextAudit frame={g} zone={P.zone} /> : null}
      <Defs />
      {P.backdrop?.parts?.length ? <Backdrop paper={P.bg.paper} parts={P.backdrop.parts} /> : <Paper paper={P.bg.paper} grid={P.bg.grid} />}
      {(P.bgs ?? []).map((b, k) => {
        // фон части ролика (plans.mjs BG): налёт на бумагу, растворение на стыке планов (половина до, половина после)
        const h = b.fade / 2;
        const a = b.first ? 1 : Math.min(1, Math.max(0, (T - (b.from - h)) / b.fade));
        const z = b.last ? 1 : Math.min(1, Math.max(0, ((b.to + h) - T) / b.fade));
        const o = Math.min(a, z);
        return o > 0 ? <AbsoluteFill key={`bg${k}`} style={{ background: b.tint, mixBlendMode: 'multiply', opacity: o }} /> : null;
      })}
      {P.only === 'backdrop' ? null : <>
      {P.plans?.length ? (
        <FontCtx.Provider value={fontsReady}>{P.plans.map((p) => <PlanView key={p.id} P={p} T={T} fps={P.fps} />)}</FontCtx.Provider>
      ) : null}
      {P.cards.map((c) => {
        const own = P.items.filter((i) => i.on === c.id && i.kind !== 'sfx');
        return <CardSeq key={c.id} c={c} shake={shakeAt} items={own} />;
      })}
      <AbsoluteFill style={{ transform: `translate(${sh.x * 0.5}px, ${sh.y * 0.5}px)` }}>
        <FontCtx.Provider value={fontsReady}>{free.map((i) => <Item key={i.id} it={i} T={T} fps={P.fps} />)}</FontCtx.Provider>
      </AbsoluteFill>
      {(P.props ?? []).map((i) => <Item key={i.id} it={i} T={T} fps={P.fps} />)}
      </>}
      {P.showSafe && P.zone ? (() => {
        // рамка зоны: красное — срежет высокий экран или закроет интерфейс TikTok; зелёная линия — где можно ставить текст
        const Z = P.zone!, red = 'rgba(255,0,0,0.22)', x0 = Z.crop[0] + Z.pad, x1 = Z.crop[1] - Z.pad;
        const box = (l: number, t: number, w: number, h: number, bg = red) => <div style={{ position: 'absolute', left: l, top: t, width: w, height: h, background: bg }} />;
        return (
          <AbsoluteFill style={{ pointerEvents: 'none' }}>
            {box(0, 0, Z.crop[0], P.height, 'rgba(255,0,0,0.4)')}{box(Z.crop[1], 0, P.width - Z.crop[1], P.height, 'rgba(255,0,0,0.4)')}
            {box(Z.crop[0], 0, Z.crop[1] - Z.crop[0], Z.top)}{box(Z.crop[0], Z.bottom, Z.crop[1] - Z.crop[0], P.height - Z.bottom)}
            {box(Z.rail.x, Z.rail.y0, Z.crop[1] - Z.rail.x, Z.rail.y1 - Z.rail.y0)}
            <svg width={P.width} height={P.height} style={{ position: 'absolute', inset: 0 }}>
              <path d={`M${x0} ${Z.top} H${x1} V${Z.rail.y0} H${Z.rail.x} V${Z.bottom} H${x0} Z`} fill="none" stroke="#19a04b" strokeWidth={4} strokeDasharray="18 10" />
            </svg>
          </AbsoluteFill>
        );
      })() : P.showSafe ? (
        <AbsoluteFill style={{ pointerEvents: 'none' }}>
          <div style={{ position: 'absolute', left: 0, right: 0, top: 0, height: P.safe[0], background: 'rgba(255,0,0,0.22)' }} />
          <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: P.safe[1], background: 'rgba(255,0,0,0.22)' }} />
          <div style={{ position: 'absolute', top: 0, bottom: 0, right: 0, width: P.safe[2], background: 'rgba(255,0,0,0.22)' }} />
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
