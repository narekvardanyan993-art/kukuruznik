// Сцена 1 «Перелёт»: крючок 3 (../karta/hook/Hook3.tsx) с тремя правками — деревянный штамп, название пьесы целиком внутри афиши, свет в Ереване даёт лампа рампы.
import React, { useEffect, useMemo, useState } from 'react';
import { AbsoluteFill, Easing, continueRender, delayRender, staticFile } from 'remotion';
import { StampObj, Imprint, Lamp, bump } from './parts';
// @ts-ignore
import { FPS, T3 as T3base } from '../karta/hook/hook3time.mjs';
import { C, Grain, Night, PaperLight, Plate, Pt, SHADOW_STACK, clamp, crit, fallEase, lerp, loadFonts, pathOf, seg, smoother, shadowAt } from '../karta/hook/common';
// последний кусок голоса здесь начинается на 6,82 с исходника, как в крючке; афиша встаёт раньше — кадр 0 не пустой
const T3 = { ...T3base, approach0: -0.5, landM: 0.8, posterM: -0.2 };

type City = { roads: { r: number; p: Pt[] }[]; water: { poly?: number; p: Pt[] }[]; parks: { p: Pt[] }[]; streets: { r: number; p: Pt[] }[] };
type Region = { land: Pt[][] };

// ---------- мир: км от крепости (та же синусоидальная проекция, что hook/prep.mjs) ----------
const O = { lat: 40.1762, lon: 44.4995 };
const km = (lat: number, lon: number): Pt => [(lon - O.lon) * 111.32 * Math.cos((lat * Math.PI) / 180), -(lat - O.lat) * 110.57];
// точки посадки = центры данных osm_fetch (там же стоит афиша)
const SITES = {
  m: { file: 'moskva-teatr.json', at: km(55.7601, 37.6186), city: 'Մոսկվա' },
  p: { file: 'peterburg-teatr.json', at: km(59.9256, 30.2966), city: 'Պետերբուրգ' },
  y: { file: 'krepost.json', at: km(40.1762, 44.4995), city: 'Երևան' },
};
type Key = keyof typeof SITES;

// ---------- камера ----------
const ANCHOR: Pt = [500, 760];          // центр камеры (до наклона); точка наклона плоскости
const PERSP = 1600;
const S_CITY = 420;                     // пикс/км в городе: окно ≈ 1,8 км по ширине у афиши
const S_START = 60;                     // кадр 0: Москва уже пятном улиц (круг 1: при 33 кадр 0 был почти пуст)
const WPX = 1000;                       // ширина вида для формулы зума
const D0 = 440;                         // место (афиша) ниже центра камеры: город — во весь верх окна
const TILT = 38;
const flyEase = Easing.bezier(0.34, 0, 0.12, 1); // как подлёт «живой карты» v2: быстрый старт, мягкая посадка
// круг 2: длинный пролёт — быстрый подъём, над Кавказом медленнее (оба моря в кадре дольше), быстрая посадка; концы — с нулевой скоростью
function monotone(xs: number[], ys: number[], x: number) { // Фритч — Карлсон, как в ../Karta.tsx
  const n = xs.length; if (x <= xs[0]) return ys[0]; if (x >= xs[n - 1]) return ys[n - 1];
  const d = xs.map((_, i) => (i < n - 1 ? (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) : 0));
  const m = xs.map((_, i) => (i === 0 || i === n - 1 ? 0 : d[i - 1] * d[i] <= 0 ? 0 : (3 * (xs[i + 1] - xs[i - 1])) / ((2 * xs[i + 1] - xs[i] - xs[i - 1]) / d[i - 1] + (xs[i + 1] + xs[i] - 2 * xs[i - 1]) / d[i])));
  let k = 0; while (x > xs[k + 1]) k++;
  const h = xs[k + 1] - xs[k], u = (x - xs[k]) / h;
  return (2 * u ** 3 - 3 * u * u + 1) * ys[k] + (u ** 3 - 2 * u * u + u) * h * m[k] + (-2 * u ** 3 + 3 * u * u) * ys[k + 1] + (u ** 3 - u * u) * h * m[k + 1];
}
const fly2Ease = (x: number) => monotone([0, 0.3, 0.68, 1], [0, 0.4, 0.62, 1], x);

// плавный зум-панорама (van Wijk & Nuij 2003): путь по высоте и вдоль, без рывка скорости
function vanWijk(d: number, w0: number, w1: number, rho: number) {
  const b0 = (w1 * w1 - w0 * w0 + rho ** 4 * d * d) / (2 * w0 * rho * rho * d);
  const b1 = (w1 * w1 - w0 * w0 - rho ** 4 * d * d) / (2 * w1 * rho * rho * d);
  const r0 = Math.log(-b0 + Math.sqrt(b0 * b0 + 1)), r1 = Math.log(-b1 + Math.sqrt(b1 * b1 + 1));
  const S = (r1 - r0) / rho;
  return (p: number) => {
    const sg = S * p;
    return { u: (w0 / rho / rho) * Math.cosh(r0) * Math.tanh(rho * sg + r0) - (w0 / rho / rho) * Math.sinh(r0), w: (w0 * Math.cosh(r0)) / Math.cosh(rho * sg + r0) };
  };
}
const dist = (a: Pt, b: Pt) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const FLY = [
  { a: SITES.m.at, b: SITES.p.at, t0: T3.fly1, t1: T3.land1, rho: 1.1 },
  { a: SITES.p.at, b: SITES.y.at, t0: T3.fly2, t1: T3.land2, rho: 1.42 }, // круг 1: при 1,0 моря у Кавказа не входили в кадр
].map((f) => ({ ...f, d: dist(f.a, f.b), vw: vanWijk(dist(f.a, f.b), WPX / S_CITY, WPX / S_CITY, f.rho) }));

type Cam = { h: Pt; s: number; D: number; tilt: number; fly: number; p: number };
function camAt(t: number): Cam {
  if (t < T3.landM) { // спуск на Москву — уже идёт в кадре 0
    const k = seg(t, T3.approach0, T3.landM), e = flyEase(k);
    return { h: SITES.m.at, s: Math.exp(lerp(Math.log(S_START), Math.log(S_CITY), e)), D: D0, tilt: lerp(26, TILT, smoother(k)), fly: 0, p: e };
  }
  for (let i = 0; i < FLY.length; i++) {
    const f = FLY[i];
    if (t >= f.t0 && t < f.t1) {
      const p = (i === 1 ? fly2Ease : flyEase)(seg(t, f.t0, f.t1));
      const { u, w } = f.vw(p);
      const bump = Math.sin(Math.PI * p) ** 2;
      const k = u / f.d;
      return { h: [lerp(f.a[0], f.b[0], k), lerp(f.a[1], f.b[1], k)], s: WPX / w, D: D0 * (1 - bump), tilt: TILT - 22 * bump, fly: i + 1, p };
    }
  }
  const at = t < T3.fly1 ? SITES.m.at : t < T3.fly2 ? SITES.p.at : SITES.y.at;
  return { h: at, s: S_CITY, D: D0, tilt: TILT, fly: 0, p: 0 };
}
// когда город начинает рисоваться: камера на подлёте прошла 10 пикс/км (для Москвы — до кадра 0)
const DEV0: Record<Key, number> = (() => {
  const first = (t0: number, t1: number) => { for (let t = t0; t < t1; t += 1 / FPS) if (camAt(t).s >= 10) return t - 0.1; return t1; };
  return { m: -0.9, p: T3.fly1 - 0.15, y: T3.fly2 + 0.15 };
})();

// ---------- плоскость ----------
const PL = { left: -700, top: -1100, w: 2480, h: 3000 };
// сетка градусов (каждые 5°), как в крючке 1 — бумага на высоте не пустая
const GRID = (() => {
  let d = '';
  for (let lat = 25; lat <= 75; lat += 5) { const p: Pt[] = []; for (let lon = 0; lon <= 80; lon += 2) p.push(km(lat, lon)); d += pathOf(p); }
  for (let lon = 0; lon <= 80; lon += 5) { const p: Pt[] = []; for (let lat = 25; lat <= 75; lat += 2) p.push(km(lat, lon)); d += pathOf(p); }
  return d;
})();

const TITLE = ['Խելքից', 'պատուհաս'];
const PW = 430, PH = 600;

// афиша пьесы: стоит на месте, встаёт с карты (поворот вокруг нижнего края); штамп и слово — на ней
const Poster: React.FC<{ x: number; y: number; sc: number; rise: number; stampK?: number; lit?: number; dim?: number; wordK?: number; rot: number }> = ({ x, y, sc, rise, stampK, lit = 0, dim = 0, wordK = 0, rot }) => {
  if (rise <= 0) return null;
  const up = lerp(84, 0, rise);
  return (
    <>
      {/* тень на земле: растёт, когда афиша встаёт */}
      <div style={{ position: 'absolute', left: x, top: y, width: PW * 1.15, height: 70, transform: `translate(-50%, -50%) scale(${sc})`, borderRadius: '50%',
        background: 'radial-gradient(closest-side, rgba(50,30,12,.42), rgba(50,30,12,0))', opacity: clamp(rise * 1.4) * (1 - 0.4 * dim) }} />
      <div style={{ position: 'absolute', left: x, top: y, width: PW, height: PH, transformOrigin: '50% 100%',
        transform: `translate(-50%, -100%) scale(${sc}) perspective(1500px) rotateX(${up}deg) rotateZ(${rot}deg)`, opacity: clamp(rise * 5),
        filter: dim > 0 ? `brightness(${1 - 0.5 * dim})` : undefined }}>
        <div style={{ position: 'absolute', inset: 0, background: C.cream, borderRadius: 14, overflow: 'hidden',
          boxShadow: lit > 0 ? `${SHADOW_STACK}, 0 0 ${90 * lit}px ${26 * lit}px rgba(255,200,110,${0.6 * lit})` : SHADOW_STACK }}>
          {/* поля и двойная рамка — типографика афиши */}
          <div style={{ position: 'absolute', inset: 18, border: `3px solid ${C.ink}`, borderRadius: 6 }} />
          <div style={{ position: 'absolute', inset: 27, border: `1.5px solid ${C.ink}`, borderRadius: 3, opacity: 0.7 }} />
          <div style={{ position: 'absolute', left: 0, right: 0, top: 70, textAlign: 'center', fontFamily: 'KArmMed', fontSize: 34, letterSpacing: '0.22em', color: C.accentD }}>ՊԻԵՍ</div>
          <div style={{ position: 'absolute', left: 70, right: 70, top: 128, height: 3, background: C.ink, opacity: 0.8 }} />
          <div style={{ position: 'absolute', left: 0, right: 0, top: 168, textAlign: 'center', fontFamily: 'KArmSerif', fontWeight: 800, fontSize: 54, lineHeight: 1.2, color: C.ink, letterSpacing: '-0.01em' }}>
            «{TITLE[0]}<br />{TITLE[1]}»
          </div>
          <div style={{ position: 'absolute', left: 70, right: 70, top: 356, height: 3, background: C.ink, opacity: 0.8 }} />
          <div style={{ position: 'absolute', left: 150, right: 150, top: 366, height: 1.5, background: C.ink, opacity: 0.6 }} />
          {/* свет сцены на бумаге */}
          {lit > 0 ? <div style={{ position: 'absolute', inset: 0, background: `radial-gradient(90% 70% at 50% 85%, rgba(255,214,140,${0.6 * lit}), rgba(255,226,170,${0.22 * lit}) 60%, rgba(255,226,170,0))` }} /> : null}
          <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '270px 480px', mixBlendMode: 'multiply', opacity: 0.22 }} />
        </div>
        {stampK !== undefined ? <Imprint k={stampK} x={PW / 2} y={PH * 0.76} rot={-9} text="ԱՐԳԵԼԵՑԻՆ" size={56} /> : null}
        {wordK > 0 ? (
          <div style={{ position: 'absolute', left: PW / 2, top: PH * 0.76, transform: `translate(-50%, -50%) translateY(${lerp(24, 0, wordK)}px)`, opacity: clamp(wordK * 2.5),
            fontFamily: 'KArmBlack', fontSize: 61, lineHeight: 1, color: '#c23a1c', whiteSpace: 'nowrap',
            textShadow: '0 0 22px rgba(255,220,150,.9)' }}>ԽԱՂԱՑԻՆ</div>
        ) : null}
      </div>
    </>
  );
};

// деревянный штамп: прилетел сверху справа, удар, поднялся и ушёл
const Hit: React.FC<{ q: { x: number; y: number; sc: number }; k: number }> = ({ q, k }) => {
  if (k < -0.42 || k > 0.62) return null;
  const hx = q.x, hy = q.y - PH * 0.24 * q.sc + 62;
  const inn = 1 - Math.pow(1 - seg(k, -0.42, -0.06), 3), out = seg(k, 0.16, 0.6), oe = out * out;
  const lift = k < 0 ? 1 - fallEase(seg(k, -0.2, 0)) : Math.min(1, seg(k, 0.14, 0.3));
  return <StampObj x={k < 0 ? lerp(1000, hx, inn) : lerp(hx, 1150, oe)} y={k < 0 ? lerp(120, hy, inn) : lerp(hy, 60, oe)} rot={k < 0 ? lerp(18, -9, inn) : lerp(-9, 14, oe)} lift={lift} squash={k >= 0 ? 1 - 0.05 * bump(seg(k, 0, 0.1)) : 1} s={0.86} />;
};

export const S1: React.FC<{ t: number }> = ({ t }) => {
  const [data, setData] = useState<{ region: Region; cities: Record<Key, City> } | null>(null);
  const [handle] = useState(() => delayRender('hook3 data + fonts'));
  useEffect(() => {
    const keys = Object.keys(SITES) as Key[];
    Promise.all([fetch(staticFile('region.json')).then((r) => r.json()), ...keys.map((k) => fetch(staticFile(SITES[k].file)).then((r) => r.json())), loadFonts()])
      .then(([region, ...rest]) => { const cities: any = {}; keys.forEach((k, i) => (cities[k] = rest[i])); setData({ region, cities }); continueRender(handle); });
  }, [handle]);

  const geo = useMemo(() => {
    if (!data) return null;
    const land = data.region.land.map((r) => pathOf(r, true)).join('');
    const cities = Object.fromEntries((Object.keys(SITES) as Key[]).map((k) => {
      const d = data.cities[k];
      const by = (f: (r: number) => boolean) => d.roads.filter((x) => f(x.r) && x.p.length > 1).map((x) => pathOf(x.p)).join('');
      const near = d.streets.filter((x) => x.r !== 9 && x.p.length > 1).map((x) => ({ d: pathOf(x.p), r: x.r, dmin: Math.min(...x.p.map((q) => Math.hypot(q[0], q[1]))) }));
      return [k, {
        major: by((r) => r <= 2), mid: by((r) => r === 3 || r === 4), minor: by((r) => r >= 5),
        riverLines: d.water.filter((w) => !w.poly).map((w) => pathOf(w.p)).join(''),
        waterPolys: d.water.filter((w) => w.poly && w.p.length > 3).map((w) => pathOf(w.p, true)).join(''),
        parks: d.parks.filter((p) => p.p.length > 3).map((p) => pathOf(p.p, true)).join(''),
        near, nearAll: near.map((x) => x.d).join(''), nearMajor: near.filter((x) => x.r <= 2).map((x) => x.d).join(''),
      }];
    }));
    return { land, cities: cities as Record<Key, any> };
  }, [data]);

  if (!data || !geo) return <AbsoluteFill style={{ background: C.paper }} />;

  // ---------- камера этого кадра ----------
  const cam = camAt(t);
  const { s, tilt } = cam;
  const c: Pt = [cam.h[0], cam.h[1] - cam.D / s]; // мир (км) в центре камеры
  const pre = (w: Pt): Pt => [ANCHOR[0] + (w[0] - c[0]) * s, ANCHOR[1] + (w[1] - c[1]) * s];
  const tr = (tilt * Math.PI) / 180;
  const proj = (q: Pt) => { const dx = q[0] - ANCHOR[0], dy = q[1] - ANCHOR[1]; const f = PERSP / (PERSP - dy * Math.sin(tr)); return { x: ANCHOR[0] + dx * f, y: ANCHOR[1] + dy * Math.cos(tr) * f, f }; };
  // группа слоя: начало слоя o (км мира), единица u (км на единицу данных) — сдвиг считается здесь в double, у Chrome в матрице малые числа
  const layerTr = (o: Pt, u: number) => { const q = pre(o); return `translate(${q[0] - PL.left} ${q[1] - PL.top}) scale(${s * u})`; };

  const ls = Math.log(s);
  const regionVis = 1 - smoother(seg(ls, Math.log(30), Math.log(90)));   // берега и сетка — на высоте
  const cityVis = smoother(seg(ls, Math.log(3), Math.log(12)));          // улицы — у земли
  const zoomW = Math.pow(clamp(s / S_CITY, 0.02, 1), 0.42);

  // ---------- город (метры от места) ----------
  const cityLayer = (k: Key) => {
    const g = geo.cities[k];
    const ds = DEV0[k];
    if (t < ds) return null;
    const q = pre(SITES[k].at);
    if (Math.hypot(q[0] - ANCHOR[0], q[1] - ANCHOR[1]) > 9000 * s / 1000 + 3000) return null; // далеко за кадром
    const devK = smoother(seg(t, ds, ds + 1.25));
    const devR = lerp(1500, 9000, devK);
    const kS = (x: { dmin: number }) => smoother(seg(t, ds + 0.15 + 0.9 * (x.dmin / 1500), ds + 0.15 + 0.9 * (x.dmin / 1500) + 0.5));
    const allDone = t > ds + 0.15 + 0.9 * 1.4 + 0.55;
    const W2 = (px: number) => (px / s) * 1000;
    const id = 'dev' + k;
    const sh = [W2(5), W2(6)];
    return (
      <g key={k} transform={layerTr(SITES[k].at, 0.001)} strokeLinecap="round" strokeLinejoin="round" opacity={cityVis}>
        <defs>
          <radialGradient id={id + 'g'} gradientUnits="userSpaceOnUse" cx={0} cy={0} r={devR}><stop offset="0.78" stopColor="#fff" /><stop offset="1" stopColor="#000" /></radialGradient>
          <mask id={id} maskUnits="userSpaceOnUse" x={-20000} y={-20000} width={40000} height={40000}><circle r={devR} fill={`url(#${id}g)`} /></mask>
        </defs>
        <g mask={devK < 1 ? `url(#${id})` : undefined}>
          <path d={g.parks} fill={C.park} opacity={0.85} />
          <path d={g.waterPolys} fill={C.water} />
          <path d={g.riverLines} fill="none" stroke={C.water} strokeWidth={W2(22 * zoomW)} />
          <path d={g.riverLines} fill="none" stroke={C.water2} strokeWidth={W2(8 * zoomW)} />
          <g transform={`translate(${sh[0]} ${sh[1]})`} fill="none">
            <path d={g.major} stroke="rgba(80,50,20,0.10)" strokeWidth={W2(17 * zoomW + 10)} />
            <path d={g.major} stroke="rgba(80,50,20,0.14)" strokeWidth={W2(17 * zoomW + 3)} />
            <path d={g.mid} stroke="rgba(80,50,20,0.10)" strokeWidth={W2(10 * zoomW + 3)} />
          </g>
          <path d={g.mid} fill="none" stroke={C.casing} strokeWidth={W2(10 * zoomW)} opacity={0.75} />
          <path d={g.minor} fill="none" stroke={C.casing} strokeWidth={W2(8 * zoomW)} opacity={0.5} />
          <path d={g.major} fill="none" stroke={C.majorCase} strokeWidth={W2(17 * zoomW)} />
          <path d={g.mid} fill="none" stroke={C.road} strokeWidth={W2(6.5 * zoomW)} />
          <path d={g.minor} fill="none" stroke={C.road} strokeWidth={W2(4.5 * zoomW)} opacity={0.8} />
          <path d={g.major} fill="none" stroke={C.major} strokeWidth={W2(11 * zoomW)} />
        </g>
        {/* квартал у места: улицы прорисовываются от афиши наружу (как в «живой карте») */}
        {allDone ? <>
          <path d={g.nearAll} fill="none" stroke={C.casing} strokeWidth={W2(9)} />
          <path d={g.nearMajor} fill="none" stroke={C.majorCase} strokeWidth={W2(12)} />
          <path d={g.nearAll} fill="none" stroke={C.road} strokeWidth={W2(5.5)} />
          <path d={g.nearMajor} fill="none" stroke={C.major} strokeWidth={W2(8)} />
        </> : <>
          {g.near.map((x: any, i: number) => { const kk = kS(x); return kk <= 0 ? null : <path key={'c' + i} d={x.d} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - kk} fill="none" stroke={x.r <= 2 ? C.majorCase : C.casing} strokeWidth={W2(x.r <= 2 ? 12 : 9)} />; })}
          {g.near.map((x: any, i: number) => { const kk = kS(x); return kk <= 0 ? null : <path key={'f' + i} d={x.d} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - kk} fill="none" stroke={x.r <= 2 ? C.major : C.road} strokeWidth={W2(x.r <= 2 ? 8 : 5.5)} />; })}
        </>}
        {/* место: мягкое пятно под афишей */}
        <circle r={95} fill={C.accent} opacity={0.14 * devK} />
      </g>
    );
  };

  // ---------- линия пути: рисуется за камерой (голова = место под камерой) ----------
  const lines: { a: Pt; b: Pt }[] = [];
  if (t >= FLY[0].t0) lines.push({ a: FLY[0].a, b: t < FLY[0].t1 ? cam.h : FLY[0].b });
  if (t >= FLY[1].t0) lines.push({ a: FLY[1].a, b: t < FLY[1].t1 ? cam.h : FLY[1].b });
  const lineEl = lines.map((L, i) => {
    const v: Pt = [L.b[0] - L.a[0], L.b[1] - L.a[1]];
    const d = `M0 0L${v[0]} ${v[1]}`;
    const W = (px: number) => px / s;
    return (
      <g key={i} transform={layerTr(L.a, 1)} fill="none" strokeLinecap="round">
        <path d={d} stroke="rgba(40,25,10,.22)" strokeWidth={W(15)} transform={`translate(${W(3)} ${W(7)})`} />
        <path d={d} stroke={C.accent} strokeWidth={W(12)} />
        <path d={d} stroke={C.cream} strokeWidth={W(3.2)} strokeDasharray={`${W(14)} ${W(16)}`} opacity={0.85} />
      </g>
    );
  });

  const plane = (
    <div style={{ position: 'absolute', left: PL.left, top: PL.top, width: PL.w, height: PL.h, transformOrigin: `${ANCHOR[0] - PL.left}px ${ANCHOR[1] - PL.top}px`, transform: `perspective(${PERSP}px) rotateX(${tilt}deg)` }}>
      <svg width={PL.w} height={PL.h} style={{ display: 'block' }}>
        <rect width={PL.w} height={PL.h} fill={C.paper} />
        {regionVis > 0 ? (
          <g opacity={regionVis}>
            <rect width={PL.w} height={PL.h} fill={C.sea} />
            <g transform={layerTr([0, 0], 1)} strokeLinejoin="round">
              <path d={geo.land} fill="none" stroke={C.sea2} strokeWidth={30 / s} />
              <path d={geo.land} fill="none" stroke={C.coast} strokeWidth={5 / s} opacity={0.7} />
              <path d={geo.land} fill={C.land} fillRule="evenodd" />
              <path d={geo.land} fill="none" stroke={C.casing} strokeWidth={2.2 / s} opacity={0.55} />
              <path d={GRID} fill="none" stroke={C.majorCase} strokeWidth={3.4 / s} strokeDasharray={`${4 / s} ${11 / s}`} strokeLinecap="round" opacity={0.7} />
            </g>
          </g>
        ) : null}
        {(['m', 'p', 'y'] as Key[]).map(cityLayer)}
        {lineEl}
      </svg>
      <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.2 }} />
    </div>
  );

  // ---------- афиши (стоят над наклонной картой; масштаб — вместе с картой, на высоте не меньше метки) ----------
  const site = (k: Key) => proj(pre(SITES[k].at));
  const pSc = (k: Key) => { const q = site(k); return { ...q, sc: q.f * Math.max(s / S_CITY, 0.13) }; };
  const vis = (q: { x: number; y: number }) => q.x > -600 && q.x < 1680 && q.y > -400 && q.y < 2700;
  const riseOf = (t0: number) => crit(t - t0, 0.5);
  const nightK = smoother(seg(t, T3.night0, T3.night1));
  const lightK = smoother(seg(t, T3.light, T3.light + 0.42));
  const wordK = crit(t - T3.word, 0.55);

  const mQ = pSc('m'), pQ = pSc('p'), yQ = pSc('y');
  const head = proj(pre(cam.h));

  // плашки городов (тёмная, кремовый текст — как «живая карта»): на слово — вверх окна; на взлёт — уходят
  const plate = (text: string, tin: number, tout: number) => {
    const kin = crit(t - tin, 0.45), kout = smoother(seg(t, tout, tout + 0.3));
    if (kin <= 0 || kout >= 1) return null;
    return <Plate key={text} style={{ left: 500, top: 322, transform: `translate(-50%, ${lerp(26, 0, kin) - 40 * kout}px) scale(${lerp(0.94, 1, kin)})`, opacity: clamp(kin * 2.2) * (1 - kout), padding: '18px 40px 24px', fontSize: 74 }}>{text}</Plate>;
  };

  return (
    <AbsoluteFill style={{ background: C.paper, overflow: 'hidden' }}>
      {plane}
      {/* дымка к горизонту — глубина (цвет — моря на высоте, бумаги у земли) */}
      <AbsoluteFill style={{ background: `linear-gradient(180deg, rgba(${[lerp(239, 169, regionVis), lerp(229, 194, regionVis), lerp(209, 196, regionVis)].map((v) => v.toFixed(1)).join(',')},0.95) 0%, rgba(239,229,209,0.5) 9%, rgba(239,229,209,0) 24%)` }} />
      <PaperLight />
      <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(60,40,20,0) 60%, rgba(60,40,20,0.12) 100%)' }} />

      {vis(mQ) ? <Poster x={mQ.x} y={mQ.y} sc={mQ.sc} rise={riseOf(T3.posterM)} stampK={t - T3.stampM} rot={1.2} /> : null}
      {vis(pQ) ? <Poster x={pQ.x} y={pQ.y} sc={pQ.sc} rise={riseOf(T3.posterP)} stampK={t - T3.stampP} rot={-1.2} /> : null}

      {vis(mQ) ? <Hit q={mQ} k={t - T3.stampM} /> : null}
      {vis(pQ) ? <Hit q={pQ} k={t - T3.stampP} /> : null}

      {cam.fly > 0 ? <div style={{ position: 'absolute', left: head.x - 16, top: head.y - 16, width: 32, height: 32, borderRadius: 16, background: C.accent, border: `5px solid ${C.cream}`, boxSizing: 'border-box', boxShadow: shadowAt(0.4) }} /> : null}

      <Night k={nightK} x={yQ.x} y={yQ.y - PH * 0.5 * yQ.sc} r={560} light={lightK} />
      {vis(yQ) ? <Poster x={yQ.x} y={yQ.y} sc={yQ.sc} rise={riseOf(T3.posterY)} rot={0.6} lit={lightK} dim={nightK * (1 - lightK)} wordK={wordK} /> : null}

      {nightK > 0 && cam.fly === 0 ? <div style={{ opacity: clamp(nightK * 3) }}><Lamp x={204} y={yQ.y + 52} scale={0.62} flame={lightK} t={t} dim={0.75} /></div> : null}
      {plate('Մոսկվա', T3.plateM, T3.fly1)}
      {plate('Պետերբուրգ', T3.plateP, T3.fly2)}
      {plate('Երևան', T3.plateY, 99)}

      <Grain />
    </AbsoluteFill>
  );
};
