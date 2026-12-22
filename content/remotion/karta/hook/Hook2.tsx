// Крючок 2 «Табло и квартал»: сверху — табло одной пьесы на три города (город · что сделали), снизу — настоящий квартал крепости (OSM).
// Метка строки идёт за голосом: Москва — штемпель, Петербург — штемпель, Ереван — линия падает из строки в квартал,
// опускается ночь, в точке крепости загорается свет сцены: дома отбрасывают тени от него, в строке Еревана — «ԽԱՂԱՑԻՆ».
// Камера стоит: движутся метка строки, штемпели, линия, свет.
import React, { useEffect, useMemo, useState } from 'react';
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
// @ts-ignore
import { FPS, B } from './hooktime.mjs';
import { C, Grain, PaperLight, Pt, SHADOW_STACK, Stamp, bigEase, clamp, crit, lerp, loadFonts, outEase, pathOf, seg, shadowAt, smoother } from './common';

type Data = { roads: { r: number; p: Pt[] }[]; water: { poly?: number; p: Pt[] }[]; parks: { p: Pt[] }[]; streets: { r: number; p: Pt[] }[]; buildings: { lv: number; c: Pt; p: Pt[] }[] };

// карта квартала: метры от крепости, неподвижная камера с наклоном (как у «живой карты»)
const S = 0.92, BEAR = -8, TILT = 40, PERSP = 1600;
const SITE: Pt = [520, 1075];     // где точка крепости в кадре (до наклона = ANCHOR)
const PL = { left: -900, top: -2000, w: 2880, h: 4400 };
const rot = (v: Pt, deg: number): Pt => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c]; };
const pre = (w: Pt): Pt => { const v = rot([w[0] * S, w[1] * S], BEAR); return [SITE[0] + v[0], SITE[1] + v[1]]; };
const tr = (TILT * Math.PI) / 180;
const proj = (q: Pt) => { const dx = q[0] - SITE[0], dy = q[1] - SITE[1]; const f = PERSP / (PERSP - dy * Math.sin(tr)); return { x: SITE[0] + dx * f, y: SITE[1] + dy * Math.cos(tr) * f, f }; };

// табло
const TB = { x: 120, w: 760, top: 312, head: 118, row: 128, gap: 10, colCity: 330 };
const rowY = (i: number) => TB.top + TB.head + TB.gap + i * (TB.row + TB.gap); // верх строки i
const CITIES = ['Մոսկվա', 'Պետերբուրգ', 'Երևան'];

export const Hook2: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const [data, setData] = useState<Data | null>(null);
  const [handle] = useState(() => delayRender('krepost + fonts'));
  useEffect(() => { Promise.all([fetch(staticFile('krepost.json')).then((r) => r.json()), loadFonts()]).then(([d]) => { setData(d); continueRender(handle); }); }, [handle]);

  const geo = useMemo(() => {
    if (!data) return null;
    const by = (f: (r: number) => boolean) => data.roads.filter((x) => f(x.r) && x.p.length > 1).map((x) => pathOf(x.p)).join('');
    const near = data.streets.filter((x) => x.r !== 9 && x.p.length > 1).map((x) => pathOf(x.p)).join('');
    const blds = data.buildings.filter((b) => b.p.length > 3 && Math.hypot(b.c[0], b.c[1]) < 1500).map((b) => ({ p: b.p.slice(0, -1), c: b.c, h: Math.max(b.lv, 1.6) * 3.4, d: Math.hypot(b.c[0], b.c[1]) }));
    return {
      major: by((r) => r <= 2), mid: by((r) => r === 3 || r === 4), minor: by((r) => r >= 5), near,
      rivers: data.water.filter((w) => !w.poly).map((w) => pathOf(w.p)).join(''),
      waterP: data.water.filter((w) => w.poly && w.p.length > 3).map((w) => pathOf(w.p, true)).join(''),
      parks: data.parks.filter((p) => p.p.length > 3).map((p) => pathOf(p.p, true)).join(''),
      blds,
    };
  }, [data]);
  if (!data || !geo) return <AbsoluteFill style={{ background: C.paper }} />;

  // ---------- такты ----------
  const enter = crit(t, 0.3);
  const kM = t - B.moscow, kP = t - B.peter;
  // метка текущей строки: 0 (Москва) → 1 (Петербург) на «Արգելեցին…» → 2 (Ереван) на «Իսկ»
  const mark = bigEase(seg(t, B.ban2 - 0.04, B.ban2 + 0.36)) + bigEase(seg(t, B.isk - 0.06, B.isk + 0.34));
  const lineK0 = bigEase(seg(t, B.isk + 0.1, B.yerevan + 0.3)), lineK = lineK0 > 0.995 ? 1 : lineK0; // хвост кривой меньше 0,5 процента — сразу 1, иначе субпиксельный рывок кадра
  const arriveK = crit(t - (B.yerevan + 0.3), 0.55);
  const nightK = smoother(seg(t, B.yerevanEnd - 0.3, B.played + 0.05));
  const lightK = smoother(seg(t, B.played - 0.06, B.played + 0.42));
  const wordK = crit(t - (B.played + 0.12), 0.5);
  const dimRows = smoother(seg(t, B.isk, B.isk + 0.5));
  const grow = smoother(seg(t, B.played + 0.02, B.played + 0.52)); // строка Еревана становится главной
  const ulK = outEase(seg(t, B.w1 + 0.05, B.w1 + 0.6));            // «Այս պիեսն…» — черта под названием
  const ROW3 = TB.row + 72 * grow;

  // ---------- карта ----------
  const W2 = (px: number) => px / S;
  const upW = rot([0, -1], -BEAR), shadowW = rot([0.6, 0.8], -BEAR);
  const LH = 46; // высота «софита» над точкой крепости, м — тени от света сцены расходятся лучами
  const houses = geo.blds.map((b) => {
    const hm = b.h * 0.8;
    const o: Pt = [upW[0] * hm, upW[1] * hm];
    const roof = pathOf(b.p.map((p) => [p[0] + o[0], p[1] + o[1]] as Pt), true);
    const wall = b.p.map((A, i) => { const Bp = b.p[(i + 1) % b.p.length]; return `M${A[0]} ${A[1]}L${Bp[0]} ${Bp[1]}L${Bp[0] + o[0]} ${Bp[1] + o[1]}L${A[0] + o[0]} ${A[1] + o[1]}Z`; }).join('');
    let sun = ''; for (const k of [0.35, 0.7, 1.1]) sun += pathOf(b.p.map((p) => [p[0] + shadowW[0] * hm * k, p[1] + shadowW[1] * hm * k] as Pt), true);
    // тень от света сцены: каждая точка уходит от крепости, тем дальше, чем ближе дом к свету (точечный источник на высоте LH)
    const f = LH / Math.max(4, LH - hm);
    const far = b.p.map((p) => [p[0] * f, p[1] * f] as Pt);
    let lamp = pathOf(far, true);
    for (let i = 0; i < b.p.length; i++) { const A = b.p[i], Bp = b.p[(i + 1) % b.p.length], A2 = far[i], B2 = far[(i + 1) % b.p.length]; lamp += `M${A[0]} ${A[1]}L${Bp[0]} ${Bp[1]}L${B2[0]} ${B2[1]}L${A2[0]} ${A2[1]}Z`; }
    return { roof, wall, sun, lamp, d: b.d, y: b.c[0] * -upW[0] + b.c[1] * -upW[1] };
  }).sort((a, b) => a.y - b.y);

  const nightFill = (base: string) => base; // цвет дня; ночь кладётся слоем сверху
  const plane = (
    <div style={{ position: 'absolute', left: PL.left, top: PL.top, width: PL.w, height: PL.h, transformOrigin: `${SITE[0] - PL.left}px ${SITE[1] - PL.top}px`, transform: `perspective(${PERSP}px) rotateX(${TILT}deg)` }}>
      <svg width={PL.w} height={PL.h} style={{ display: 'block' }}>
        <rect width={PL.w} height={PL.h} fill={C.paper} />
        <defs>
          <radialGradient id="lamp" gradientUnits="userSpaceOnUse" cx={0} cy={0} r={520}>
            <stop offset="0" stopColor="#fff3d6" stopOpacity={0.95} /><stop offset="0.35" stopColor="#ffd890" stopOpacity={0.55} /><stop offset="1" stopColor="#ffc070" stopOpacity={0} />
          </radialGradient>
        </defs>
        <g transform={`translate(${SITE[0] - PL.left} ${SITE[1] - PL.top}) rotate(${BEAR}) scale(${S})`} strokeLinecap="round" strokeLinejoin="round">
          <path d={geo.parks} fill={C.park} opacity={0.85} />
          <path d={geo.waterP} fill={C.water} />
          <path d={geo.rivers} fill="none" stroke={C.water} strokeWidth={W2(22)} />
          <path d={geo.rivers} fill="none" stroke={C.water2} strokeWidth={W2(8)} />
          <path d={geo.mid} fill="none" stroke={C.casing} strokeWidth={W2(12)} opacity={0.75} />
          <path d={geo.minor} fill="none" stroke={C.casing} strokeWidth={W2(9)} opacity={0.5} />
          <path d={geo.near} fill="none" stroke={C.casing} strokeWidth={W2(15)} opacity={0.8} />
          <path d={geo.major} fill="none" stroke={C.majorCase} strokeWidth={W2(19)} />
          <path d={geo.mid} fill="none" stroke={C.road} strokeWidth={W2(7)} />
          <path d={geo.minor} fill="none" stroke={C.road} strokeWidth={W2(5)} opacity={0.8} />
          <path d={geo.near} fill="none" stroke={C.road} strokeWidth={W2(9)} />
          <path d={geo.major} fill="none" stroke={C.major} strokeWidth={W2(12)} />
          {/* свет сцены на земле (под домами) */}
          {lightK > 0 ? <circle r={520} fill="url(#lamp)" opacity={lightK} /> : null}
          {/* тени: днём — вниз-вправо, со светом сцены — лучами от крепости */}
          {houses.map((h, i) => <path key={'s' + i} d={h.sun} fill="rgba(70,45,20,0.075)" opacity={1 - lightK} />)}
          {lightK > 0 ? houses.map((h, i) => h.d < 700 ? <path key={'l' + i} d={h.lamp} fill="rgba(20,12,30,0.5)" opacity={lightK * clamp(1.2 - h.d / 700)} /> : null) : null}
          {houses.map((h, i) => <g key={i}><path d={h.wall} fill={C.wallD} /><path d={h.roof} fill={nightFill(C.roof)} /></g>)}
          {/* свет сцены ложится и на крыши */}
          {lightK > 0 ? <circle r={430} fill="url(#lamp)" style={{ mixBlendMode: 'screen' }} opacity={0.55 * lightK} /> : null}
          {/* место: кольцо */}
          <circle r={70} fill={C.accent} opacity={0.14 + 0.1 * arriveK} />
          <circle r={70} fill="none" stroke={C.accent} strokeWidth={W2(12)} opacity={0.85} />
        </g>
      </svg>
    </div>
  );

  const site = proj(pre([0, 0]));
  // ночь — экранный слой с окном света вокруг крепости (эллипс — как наклон карты)
  const night = ( // слой ночи есть всегда: появление слоя сдвигает цвета кадра (рывок на линейке)
    <>
      {/* до света сцены темно и в крепости: окно открывает только свет */}
      <AbsoluteFill style={{ background: `radial-gradient(${420}px ${300}px at ${site.x}px ${site.y}px, ${C.night}${nightK * (0.62 - 0.57 * lightK)}) 0%, ${C.night}${nightK * (0.68 - 0.33 * lightK)}) 50%, ${C.night}${0.74 * nightK}) 100%)` }} />
      {true ? <AbsoluteFill style={{ mixBlendMode: 'screen', opacity: lightK * 0.85, background: `radial-gradient(360px 250px at ${site.x}px ${site.y}px, rgba(255,214,140,.7) 0%, rgba(255,190,110,.28) 40%, rgba(255,170,90,0) 100%)` }} /> : null}
    </>
  );

  // ---------- линия: из ячейки «Ереван» вниз, в крепость ----------
  const r3 = rowY(2);
  const A: Pt = [TB.x + TB.colCity + 40, r3 + ROW3 - 6], Z: Pt = [site.x, site.y - 10];
  const Q: Pt = [A[0] + 10, lerp(A[1], Z[1], 0.75)];
  const bez = (u: number): Pt => [(1 - u) ** 2 * A[0] + 2 * (1 - u) * u * Q[0] + u * u * Z[0], (1 - u) ** 2 * A[1] + 2 * (1 - u) * u * Q[1] + u * u * Z[1]];
  const pts: Pt[] = []; for (let i = 0; i <= 40; i++) pts.push(bez((i / 40) * lineK));
  const head = bez(lineK);

  // ---------- табло ----------
  const mY = rowY(0) + mark * (TB.row + TB.gap);
  const board = (
    <div style={{ position: 'absolute', left: TB.x, top: TB.top, width: TB.w, transform: `scale(${lerp(1.03, 1, enter)})`, transformOrigin: '50% 0' }}>
      {/* шапка — название пьесы */}
      <div style={{ height: TB.head, background: C.ink, color: C.cream, borderRadius: 22, boxShadow: SHADOW_STACK, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ fontFamily: 'KArmMed', fontSize: 24, letterSpacing: '0.08em', opacity: 0.75 }}>ՊԻԵՍ</div>
        <div style={{ position: 'relative', fontFamily: 'KArmSerif', fontWeight: 800, fontSize: 56, lineHeight: 1.05 }}>«Խելքից պատուհաս»
          <div style={{ position: 'absolute', left: 0, bottom: -6, height: 6, borderRadius: 3, width: `${100 * ulK}%`, background: C.accent }} />
        </div>
      </div>
    </div>
  );
  const rows = CITIES.map((c, i) => {
    const y = rowY(i);
    const dim = i < 2 ? 0.45 * dimRows : 0;
    const nightDim = i < 2 ? 0.35 * nightK : 0;
    return (
      <div key={i} style={{ position: 'absolute', left: TB.x, top: y, width: TB.w, height: i === 2 ? ROW3 : TB.row, background: i === 2 && lightK > 0 ? `linear-gradient(90deg, ${C.cream}, rgba(255,230,170,${0.9 * lightK + 0.1}))` : C.cream, borderRadius: 18, boxShadow: SHADOW_STACK,
        filter: `brightness(${1 - dim * 0.5 - nightDim})`, transform: `scale(${lerp(1.03, 1, enter)})` }}>
        <div style={{ position: 'absolute', left: 34, top: 0, height: i === 2 ? ROW3 : TB.row, display: 'flex', alignItems: 'center', fontFamily: 'KArmBlack', fontSize: 46, color: C.ink, whiteSpace: 'nowrap' }}>{c}</div>
        {/* пустая ячейка — пунктир и «?»: что сделали с пьесой здесь? (уходит под штемпелем / светом) */}
        <div style={{ position: 'absolute', left: TB.colCity, top: 26, width: TB.w - TB.colCity - 26, height: (i === 2 ? ROW3 : TB.row) - 52, borderRadius: 12, border: `4px dashed rgba(29,23,20,${0.22 * (1 - (i === 2 ? grow : 0))})`,
          display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'KArmBlack', fontSize: 62, color: 'rgba(29,23,20,.38)' }}>
          <span style={{ opacity: 1 - (i === 0 ? seg(t - B.moscow, -0.12, 0) : i === 1 ? seg(t - B.peter, -0.12, 0) : grow) }}>?</span>
        </div>
      </div>
    );
  });
  // метка текущей строки — красная полоса слева
  const marker = (
    <div style={{ position: 'absolute', left: TB.x - 4, top: mY + 18, width: 14, height: TB.row - 36, borderRadius: 7, background: C.accent, boxShadow: '0 2px 4px rgba(120,20,10,.35)',
      opacity: 1 - 0.0 * nightK }} />
  );

  return (
    <AbsoluteFill style={{ background: C.paper, overflow: 'hidden' }}>
      {plane}
      <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.paper} 0%, rgba(239,229,209,0.9) 12%, rgba(239,229,209,0.35) 30%, rgba(239,229,209,0) 45%)` }} />
      <PaperLight />
      {night}
      {/* линия падает в квартал, кольцо на месте */}
      <svg width={1080} height={1920} style={{ position: 'absolute', left: 0, top: 0 }}>
        {lineK > 0 ? <>
          <path d={pathOf(pts.map(([x, y]) => [x + 4, y + 8] as Pt))} fill="none" stroke="rgba(30,20,10,.25)" strokeWidth={13} strokeLinecap="round" />
          <path d={pathOf(pts)} fill="none" stroke={C.accent} strokeWidth={11} strokeLinecap="round" />
          <path d={pathOf(pts)} fill="none" stroke={C.cream} strokeWidth={3} strokeDasharray="14 16" strokeLinecap="round" opacity={0.85} />
        </> : null}
        {arriveK > 0 && arriveK < 1 ? <ellipse cx={site.x} cy={site.y} rx={lerp(30, 150, arriveK)} ry={lerp(20, 100, arriveK)} fill="none" stroke={C.accent} strokeWidth={lerp(10, 2, arriveK)} opacity={1 - arriveK} /> : null}
      </svg>
      {lineK > 0 && lineK < 1 ? <div style={{ position: 'absolute', left: head[0] - 15, top: head[1] - 15, width: 30, height: 30, borderRadius: 15, background: C.accent, border: `5px solid ${C.cream}`, boxSizing: 'border-box', boxShadow: shadowAt(0.4) }} /> : null}

      {board}
      {rows}
      {marker}
      <Stamp k={kM} x={TB.x + (TB.colCity + TB.w) / 2 + 2} y={rowY(0) + TB.row / 2} rot={-4} text="ԱՐԳԵԼԵՑԻՆ" size={52} />
      <Stamp k={kP} x={TB.x + (TB.colCity + TB.w) / 2 + 2} y={rowY(1) + TB.row / 2} rot={3} text="ԱՐԳԵԼԵՑԻՆ" size={52} />
      {/* «ԽԱՂԱՑԻՆ» — в ячейке Еревана, тёплым светом */}
      {wordK > 0 ? (
        <div style={{ position: 'absolute', left: TB.x + (TB.colCity + TB.w) / 2 - 8, top: rowY(2) + ROW3 / 2, transform: `translate(-50%, -50%) translateY(${lerp(18, 0, wordK)}px) scale(${lerp(0.94, 1, wordK)})`, opacity: clamp(wordK * 2.5),
          fontFamily: 'KArmBlack', fontSize: lerp(66, 84, grow), lineHeight: 1, color: '#8a4a0c', whiteSpace: 'nowrap', textShadow: '0 0 22px rgba(255,200,110,.9), 0 2px 0 rgba(255,240,210,.8)' }}>ԽԱՂԱՑԻՆ</div>
      ) : null}
      <Grain />
      <div style={{ position: 'absolute', left: 0, right: 0, bottom: 40, textAlign: 'center', fontFamily: 'KArmMed', fontSize: 19, color: 'rgba(29,23,20,.5)' }}>© OpenStreetMap</div>
    </AbsoluteFill>
  );
};
