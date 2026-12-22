// Крючок 1 «Три афиши на карте»: карта стоит целиком с кадра 0 — Петербург, Москва, Ереван, у каждого одна и та же афиша.
// Удар 1 — штемпель на Москву, удар 2 — на Петербург, поворот — линия летит в Ереван, опускается ночь, загорается свет сцены.
// Камера не двигается вовсе: движется только то, о чём говорит голос (штемпель, линия, свет).
import React, { useEffect, useMemo, useState } from 'react';
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
// @ts-ignore
import { FPS, B } from './hooktime.mjs';
import { C, Grain, Night, PaperLight, Plate, Pt, SHADOW_STACK, Stamp, clamp, crit, lerp, loadFonts, outEase, pathOf, seg, smoother, shadowAt, bigEase } from './common';

type Region = { land: Pt[][]; cities: Record<string, Pt> };

// камера (неподвижна): мир км → поворот (цепочка Петербург → Ереван ложится по диагонали окна) → наклон плоскости (как у «живой карты»)
const S = 0.41;                    // пикс/км
const BEAR = -14.5;                // поворот карты, °
const WC: Pt = [-395.5, -1092.5];  // середина Петербург — Ереван …
const ANCHOR: Pt = [492, 760];     // … встаёт сюда
const TILT = 12, PERSP = 1600;
const rot = (v: Pt, deg: number): Pt => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c]; };
const pre = (w: Pt): Pt => { const v = rot([(w[0] - WC[0]) * S, (w[1] - WC[1]) * S], BEAR); return [ANCHOR[0] + v[0], ANCHOR[1] + v[1]]; };
const tr = (TILT * Math.PI) / 180;
const proj = (q: Pt) => { const dx = q[0] - ANCHOR[0], dy = q[1] - ANCHOR[1]; const f = PERSP / (PERSP - dy * Math.sin(tr)); return { x: ANCHOR[0] + dx * f, y: ANCHOR[1] + dy * Math.cos(tr) * f, f }; };
const PL = { left: -900, top: -1100, w: 2880, h: 4000 };
// сетка градусов (каждые 5°) — бумага карты не пустая; та же проекция, что в prep.mjs
const O = { lat: 40.1762, lon: 44.4995 };
const km = (lat: number, lon: number): Pt => [(lon - O.lon) * 111.32 * Math.cos((lat * Math.PI) / 180), -(lat - O.lat) * 110.57];
const GRID = (() => {
  let d = '';
  for (let lat = 25; lat <= 75; lat += 5) { const p: Pt[] = []; for (let lon = 0; lon <= 80; lon += 2) p.push(km(lat, lon)); d += pathOf(p); }
  for (let lon = 0; lon <= 80; lon += 5) { const p: Pt[] = []; for (let lat = 25; lat <= 75; lat += 2) p.push(km(lat, lon)); d += pathOf(p); }
  return d;
})();

const TITLE = ['Խելքից', 'պատուհաս'];

// афиша: шапка с городом, название пьесы; lit — свет сцены (0..1), dim — погашена ночью
const Afisha: React.FC<{ x: number; y: number; city: string; rot: number; lit?: number; dim?: number; enter: number }> = ({ x, y, city, rot, lit = 0, dim = 0, enter }) => (
  <div style={{ position: 'absolute', left: x, top: y, width: 272, transform: `translate(-50%, -50%) rotate(${rot}deg) scale(${lerp(1.04, 1, enter)})`,
    filter: `brightness(${1 - 0.35 * dim})` }}>
    <div style={{ background: C.cream, borderRadius: 14, boxShadow: lit > 0 ? `${SHADOW_STACK}, 0 0 ${60 * lit}px ${16 * lit}px rgba(255,200,110,${0.55 * lit})` : SHADOW_STACK, overflow: 'hidden' }}>
      <div style={{ background: C.ink, color: C.cream, fontFamily: 'KArmBlack', fontSize: 36, lineHeight: 1, padding: '11px 0 15px', textAlign: 'center' }}>{city}</div>
      <div style={{ padding: '14px 0 18px', textAlign: 'center', color: C.ink, fontFamily: 'KArmSerif', fontWeight: 800, fontSize: 36, lineHeight: 1.08,
        background: lit > 0 ? `linear-gradient(180deg, rgba(255,226,160,${0.55 * lit}), rgba(255,236,190,${0.25 * lit}))` : undefined }}>
        <div style={{ fontFamily: 'KArmMed', fontWeight: 500, fontSize: 22, letterSpacing: '0.06em', opacity: 0.7, marginBottom: 6 }}>— ՊԻԵՍ —</div>
        «{TITLE[0]}<br />{TITLE[1]}»
      </div>
    </div>
  </div>
);

export const Hook1: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const [data, setData] = useState<Region | null>(null);
  const [handle] = useState(() => delayRender('region + fonts'));
  useEffect(() => { Promise.all([fetch(staticFile('region.json')).then((r) => r.json()), loadFonts()]).then(([d]) => { setData(d); continueRender(handle); }); }, [handle]);
  const land = useMemo(() => (data ? data.land.map((r) => pathOf(r, true)).join('') : ''), [data]);
  if (!data) return <AbsoluteFill style={{ background: C.sea }} />;

  const city = (k: string) => proj(pre(data.cities[k]));
  const P = city('petersburg'), M = city('moscow'), Y = city('yerevan');

  // ---------- такты ----------
  const enter = crit(t, 0.3);                               // кадр 0 полон: афиши лишь «садятся» на 4 %
  const kM = t - B.moscow, kP = t - B.peter;                // штемпели (время от удара)
  const lineK0 = bigEase(seg(t, B.isk, B.yerevan + 0.22)), lineK = lineK0 > 0.995 ? 1 : lineK0; // хвост кривой меньше 0,5 процента — сразу 1, иначе субпиксельный рывок кадра   // линия Москва → Ереван
  const arriveK = crit(t - (B.yerevan + 0.22), 0.5);       // кольцо у Еревана
  const nightK = smoother(seg(t, B.yerevanEnd - 0.25, B.played + 0.05));
  const lightK = smoother(seg(t, B.played - 0.06, B.played + 0.42));
  const wordK = crit(t - (B.played + 0.1), 0.55);

  // линия: дуга Москва → Ереван, прогибом на восток (мимо афиш), голова — точка
  const A: Pt = [M.x, M.y], Z: Pt = [Y.x, Y.y], Q: Pt = [lerp(A[0], Z[0], 0.5) + 170, lerp(A[1], Z[1], 0.5) - 80];
  const bez = (u: number): Pt => [(1 - u) ** 2 * A[0] + 2 * (1 - u) * u * Q[0] + u * u * Z[0], (1 - u) ** 2 * A[1] + 2 * (1 - u) * u * Q[1] + u * u * Z[1]];
  const N = 48, pts: Pt[] = []; for (let i = 0; i <= N; i++) pts.push(bez((i / N) * lineK));
  const head = bez(lineK);

  // плоскость карты (суша — бумага, море — серо-голубое, берег — двойная линия)
  const plane = (
    <div style={{ position: 'absolute', left: PL.left, top: PL.top, width: PL.w, height: PL.h, transformOrigin: `${ANCHOR[0] - PL.left}px ${ANCHOR[1] - PL.top}px`, transform: `perspective(${PERSP}px) rotateX(${TILT}deg)` }}>
      <svg width={PL.w} height={PL.h} style={{ display: 'block' }}>
        <rect width={PL.w} height={PL.h} fill={C.sea} />
        <g transform={`translate(${ANCHOR[0] - PL.left} ${ANCHOR[1] - PL.top}) rotate(${BEAR}) scale(${S}) translate(${-WC[0]} ${-WC[1]})`} strokeLinejoin="round">
          <path d={land} fill="none" stroke={C.sea2} strokeWidth={30 / S} />
          <path d={land} fill="none" stroke={C.coast} strokeWidth={5 / S} opacity={0.7} />
          <path d={land} fill={C.land} fillRule="evenodd" />
          <path d={land} fill="none" stroke={C.casing} strokeWidth={2.2 / S} opacity={0.55} />
          <path d={GRID} fill="none" stroke={C.casing} strokeWidth={2.4 / S} strokeDasharray={`${3 / S} ${10 / S}`} strokeLinecap="round" opacity={0.55} />
        </g>
      </svg>
    </div>
  );

  const dot = (c: { x: number; y: number }, red: number, key: string) => (
    <div key={key} style={{ position: 'absolute', left: c.x - 17, top: c.y - 17, width: 34, height: 34, borderRadius: 17, background: red > 0 ? C.accent : C.ink,
      border: `6px solid ${C.cream}`, boxShadow: '0 2px 2px rgba(40,25,10,.3), 0 8px 12px rgba(40,25,10,.25)', boxSizing: 'border-box' }} />
  );

  // где стоят афиши (центр) — рядом с точкой города, внутри окна смысла
  const aP: Pt = [P.x + 162, P.y + 16], aM: Pt = [M.x - 130, M.y + 128], aY: Pt = [Y.x - 335, Y.y - 225];

  return (
    <AbsoluteFill style={{ background: C.sea, overflow: 'hidden' }}>
      {plane}
      <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.sea} 0%, rgba(169,194,196,0.85) 8%, rgba(169,194,196,0) 24%)` }} />
      <PaperLight />

      {/* выноски от точки к афише */}
      <svg width={1080} height={1920} style={{ position: 'absolute', left: 0, top: 0 }}>
        {[[P, aP], [M, aM], [Y, aY]].map(([c, a]: any, i) => <path key={i} d={`M${c.x} ${c.y}L${a[0]} ${a[1]}`} stroke={C.ink} strokeWidth={3} strokeDasharray="2 9" strokeLinecap="round" opacity={0.55} />)}
        {/* линия в Ереван: тень, тело, пунктир по телу */}
        {lineK > 0 ? <>
          <path d={pathOf(pts.map(([x, y]) => [x + 3, y + 7] as Pt))} fill="none" stroke="rgba(40,25,10,.22)" strokeWidth={13} strokeLinecap="round" />
          <path d={pathOf(pts)} fill="none" stroke={C.accent} strokeWidth={11} strokeLinecap="round" />
          <path d={pathOf(pts)} fill="none" stroke={C.cream} strokeWidth={3} strokeDasharray="14 16" strokeLinecap="round" opacity={0.85} />
        </> : null}
        {arriveK > 0 ? <circle cx={Y.x} cy={Y.y} r={lerp(20, 62, arriveK)} fill="none" stroke={C.accent} strokeWidth={lerp(10, 3, arriveK)} opacity={1 - 0.6 * arriveK} /> : null}
      </svg>

      {dot(P, kP >= 0 ? 1 : 0, 'p')}{dot(M, kM >= 0 ? 1 : 0, 'm')}{dot(Y, 0, 'y')}
      {lineK > 0 && lineK < 1 ? <div style={{ position: 'absolute', left: head[0] - 15, top: head[1] - 15, width: 30, height: 30, borderRadius: 15, background: C.accent, border: `5px solid ${C.cream}`, boxSizing: 'border-box', boxShadow: shadowAt(0.4) }} /> : null}

      <Afisha x={aP[0]} y={aP[1]} city="Պետերբուրգ" rot={-2.5} enter={enter} dim={nightK} />
      <Afisha x={aM[0]} y={aM[1]} city="Մոսկվա" rot={2} enter={enter} dim={nightK} />

      <Stamp k={kM} x={aM[0] + 62} y={aM[1] + 26} rot={-8} text="ԱՐԳԵԼԵՑԻՆ" size={62} />
      <Stamp k={kP} x={aP[0] + 14} y={aP[1] + 26} rot={6} text="ԱՐԳԵԼԵՑԻՆ" size={62} />

      <Night k={nightK} x={lerp(aY[0], Y.x, 0.35)} y={lerp(aY[1], Y.y, 0.45)} r={500} light={lightK} />
      {/* афиша Еревана — над ночью: на ней свет сцены */}
      <Afisha x={aY[0]} y={aY[1]} city="Երևան" rot={-1.5} enter={enter} lit={lightK} />

      {/* «ԽԱՂԱՑԻՆ» — под афишей Еревана, крупно, тёплым светом */}
      {wordK > 0 ? (
        <div style={{ position: 'absolute', left: aY[0] - 10, top: aY[1] + 205, transform: `translate(-50%, -50%) translateY(${lerp(26, 0, wordK)}px)`, opacity: clamp(wordK * 2.5),
          fontFamily: 'KArmBlack', fontSize: 112, lineHeight: 1, color: C.lightHot, whiteSpace: 'nowrap',
          textShadow: '0 0 28px rgba(255,190,100,.75), 0 0 70px rgba(255,170,80,.45), 0 4px 6px rgba(20,10,0,.45)' }}>ԽԱՂԱՑԻՆ</div>
      ) : null}

      <Grain />
    </AbsoluteFill>
  );
};
