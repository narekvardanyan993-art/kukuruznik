// Приём «живая карта»: город сверху → подлёт к месту → квартал прорисовывается, метка → год крутится назад → из точки раскрывается старое фото.
// Всё видимое — моушн-графика кодом поверх свободных данных OpenStreetMap; здание не рисуется: его показывает только настоящее фото.
// Параметры места — places/<slug>.json (см. README.md рядом). Такты и звук — timeline.mjs.
import React, { useEffect, useMemo, useState } from 'react';
import { AbsoluteFill, Easing, Img, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
// @ts-ignore
import { FPS, WIN, timing } from './timeline.mjs';

type Pt = [number, number];
export type Place = {
  slug: string;
  label: { hy: string; sub?: string };
  city?: string;
  year_from: number;
  year_to: number;
  photo: { file: string; focus?: [number, number]; aspect?: number; credit?: string };
  camera?: { s0?: number; s1?: number; bearing0?: number; bearing1?: number; tilt0?: number; tilt1?: number; start_px?: Pt };
  site_radius_m?: number;
  timing?: Record<string, number>;
};
export type KartaProps = { place: Place };
type Data = {
  roads: { r: number; p: Pt[] }[]; water: { poly?: number; p: Pt[] }[]; parks: { p: Pt[] }[];
  streets: { r: number; n: string; p: Pt[] }[]; buildings: { lv: number; c: Pt; p: Pt[] }[]; near_m: number; attribution: string;
};

// ---------- шрифты (OFL, content/remotion/fonts) ----------
const FONTS: [string, string, string][] = [
  ['KArmBlack', 'NotoSansArmenian-Black.woff2', '900'],
  ['KArmMed', 'NotoSansArmenian-Medium.woff2', '500'],
  ['KSerif', 'NotoSerif-latin-var.woff2', '100 900'],
];
let fontsReady: Promise<void> | null = null;
function loadFonts() {
  if (!fontsReady) fontsReady = Promise.all(FONTS.map(async ([fam, file, w]) => {
    const f = new FontFace(fam, `url(${staticFile('fonts/' + file)})`, { weight: w });
    await f.load(); (document.fonts as any).add(f);
  })).then(() => undefined);
  return fontsReady;
}

// ---------- кривые ----------
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const seg = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
const smoother = (x: number) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
// пружина с критическим затуханием (без перелёта), к концу ровно 1
const CRIT_X = 7.4, CRIT_N = 1 - (1 + CRIT_X) * Math.exp(-CRIT_X);
const crit = (t: number, dur: number) => { if (t <= 0) return 0; if (t >= dur) return 1; const x = (t / dur) * CRIT_X; return (1 - (1 + x) * Math.exp(-x)) / CRIT_N; };
// v2: быстрый старт подлёта, мягкая посадка (было 0.6,0 — медленный разгон 0–1,2 с)
const flyEase = Easing.bezier(0.34, 0, 0.12, 1);
// монотонная кубическая (Фритч — Карлсон): через точки без перелёта и без скачка скорости
function monotone(xs: number[], ys: number[], x: number) {
  const n = xs.length; if (x <= xs[0]) return ys[0]; if (x >= xs[n - 1]) return ys[n - 1];
  const d = xs.map((_, i) => (i < n - 1 ? (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) : 0));
  const m = xs.map((_, i) => (i === 0 || i === n - 1 ? 0 : d[i - 1] * d[i] <= 0 ? 0 : (3 * (xs[i + 1] - xs[i - 1])) / ((2 * xs[i + 1] - xs[i] - xs[i - 1]) / d[i - 1] + (xs[i + 1] + xs[i] - 2 * xs[i - 1]) / d[i])));
  let k = 0; while (x > xs[k + 1]) k++;
  const h = xs[k + 1] - xs[k], u = (x - xs[k]) / h;
  return (2 * u ** 3 - 3 * u * u + 1) * ys[k] + (u ** 3 - 2 * u * u + u) * h * m[k] + (-2 * u ** 3 + 3 * u * u) * ys[k + 1] + (u ** 3 - u * u) * h * m[k + 1];
}
// путь года назад: если по дороге граница века (2000) — у неё «вдох»: разряды катятся медленно и читаются
export function yearPath(from: number, to: number): [number[], number[]] {
  const cent = Math.floor(from / 100) * 100;
  if (cent > to + 6 && cent < from - 6) return [[0, 0.3, 0.52, 0.8, 1], [from, cent + 3, cent - 3, to + (cent - 3 - to) * 0.25, to]];
  return [[0, 0.75, 1], [from, to + (from - to) * 0.12, to]];
}
const rot = (v: Pt, deg: number): Pt => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c]; };

// ---------- палитра (тёплая бумага, один акцент) ----------
const C = {
  paper: '#efe5d1', paper2: '#e6d8bd', park: '#c7cf9f', park2: '#b7c28c', water: '#93b2b8', water2: '#b7ccce',
  casing: '#b89c72', road: '#fffaf0', major: '#f6d9a0', majorCase: '#b0844a',
  roof: '#fbf5e9', wallL: '#e0cca9', wallD: '#c4a97f', ink: '#1d1714', accent: '#c8412b', accentD: '#9e2c1c', cream: '#fbf5e9',
};
const SHADOW_STACK = '0 1px 1px rgba(40,25,10,.20), 0 7px 8px rgba(40,25,10,.16), 0 26px 30px rgba(40,25,10,.20), 0 60px 70px rgba(40,25,10,.24)';

const pathOf = (p: Pt[], close = false) => {
  let d = 'M' + p[0][0] + ' ' + p[0][1];
  for (let i = 1; i < p.length; i++) d += 'L' + p[i][0] + ' ' + p[i][1];
  return close ? d + 'Z' : d;
};

// плоскость карты: больше кадра, чтобы при наклоне край не был виден
const PL = { left: -900, top: -2700, w: 2880, h: 4800 };
const ANCHOR: Pt = [WIN.cx, 900]; // куда в итоге встаёт место (до наклона)
const PERSP = 1600;

export const Karta: React.FC<KartaProps> = ({ place }) => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const T = timing(place);
  const [data, setData] = useState<Data | null>(null);
  const [handle] = useState(() => delayRender('karta data + fonts'));
  useEffect(() => {
    Promise.all([fetch(staticFile('karta-data.json')).then((r) => r.json()), loadFonts()])
      .then(([d]) => { setData(d); continueRender(handle); });
  }, [handle]);

  const cam = place.camera || {};
  const s0 = cam.s0 ?? 0.22, s1 = cam.s1 ?? 1.6;
  const b0 = cam.bearing0 ?? 14, b1 = cam.bearing1 ?? -12;
  const tilt0 = cam.tilt0 ?? 30, tilt1 = cam.tilt1 ?? 48;
  const start: Pt = cam.start_px ?? [600, 560];
  const NEAR = data?.near_m ?? 650;
  const siteR = place.site_radius_m ?? 62;

  // ---------- камера ----------
  const e = flyEase(seg(t, T.fly, T.flyEnd));
  // v2 (правило 22.12): камера движется только в подлёте — до него город рисуется, после — стоит; дрейфа и качания нет
  const s = Math.exp(lerp(Math.log(s0), Math.log(s1), e));
  const bearing = lerp(b0, b1, e);
  const tilt = lerp(tilt0, tilt1, smoother(seg(t, T.fly, T.flyEnd + 0.3)));
  // смещение центра: место стартует в точке start (кадр до наклона) и приходит в ANCHOR
  const off0 = rot([(ANCHOR[0] - start[0]) / s0, (ANCHOR[1] - start[1]) / s0], -b0);
  const camC: Pt = [off0[0] * (1 - e), off0[1] * (1 - e)];
  // мир (м) → кадр до наклона
  const pre = (w: Pt): Pt => { const v = rot([(w[0] - camC[0]) * s, (w[1] - camC[1]) * s], bearing); return [ANCHOR[0] + v[0], ANCHOR[1] + v[1]]; };
  // кадр до наклона → настоящий кадр (тот же наклон, что CSS у плоскости)
  const tiltRad = (tilt * Math.PI) / 180;
  const proj = (q: Pt): { x: number; y: number; f: number } => {
    const dx = q[0] - ANCHOR[0], dy = q[1] - ANCHOR[1];
    const f = PERSP / (PERSP - dy * Math.sin(tiltRad));
    return { x: ANCHOR[0] + dx * f, y: ANCHOR[1] + dy * Math.cos(tiltRad) * f, f };
  };

  const geo = useMemo(() => {
    if (!data) return null;
    const by = (f: (r: number) => boolean) => data.roads.filter((x) => f(x.r) && x.p.length > 1).map((x) => pathOf(x.p)).join('');
    const near = data.streets.filter((x) => x.r !== 9 && x.p.length > 1).map((x) => ({
      d: pathOf(x.p), r: x.r, dmin: Math.min(...x.p.map((q) => Math.hypot(q[0], q[1]))),
    }));
    const blds = data.buildings.filter((b) => b.p.length > 3).map((b) => {
      const p = b.p.slice(0, -1); // без повтора первой точки
      const dist = Math.hypot(b.c[0], b.c[1]);
      return { p, c: b.c, h: Math.max(b.lv, 1.6) * 3.4, dist };
    }).filter((b) => b.dist > (place.site_radius_m ?? 62) * 0.6); // на самом месте сейчас стоящее не поднимаем
    return {
      major: by((r) => r <= 2), mid: by((r) => r === 3 || r === 4), minor: by((r) => r >= 5),
      riverLines: data.water.filter((w) => !w.poly).map((w) => pathOf(w.p)).join(''),
      waterPolys: data.water.filter((w) => w.poly && w.p.length > 3).map((w) => pathOf(w.p, true)).join(''),
      parks: data.parks.filter((p) => p.p.length > 3).map((p) => pathOf(p.p, true)).join(''),
      near, blds,
    };
  }, [data]);

  if (!data || !geo) return <AbsoluteFill style={{ background: C.paper }} />;

  // ---------- такты ----------
  const kStreet = (x: { dmin: number }) => smoother(seg(t, T.streets + 0.85 * (x.dmin / NEAR), T.streets + 0.85 * (x.dmin / NEAR) + 0.55));
  // v2: чистый обратный отсчёт — на плашке всегда целый год (без барабанов и размытия, глифы не наезжают);
  // медленно в начале (2026, 2025 читаются), быстро в середине, медленно к концу; счёт кончается до удара-печати
  const countEnd = T.rollEnd - 0.22;
  const yearK = seg(t, T.roll, countEnd);
  const yearNow = Math.round(lerp(place.year_from, place.year_to, Easing.bezier(0.55, 0, 0.3, 1)(yearK)));
  const pastK = smoother(seg(t, T.roll, T.rollEnd)); // карта «стареет» вместе с годом
  // круг 3: большие перелёты — одна мягкая кривая (у пружины разгон за 0,08 с — линейка видит «резкое ускорение»)
  const bigEase = Easing.bezier(0.45, 0, 0.12, 1);
  const photoK = bigEase(seg(t, T.photo, T.photoEnd));
  const pinK = crit(t - T.pin, 0.5);

  // ---------- плоскость карты (SVG; координаты мира в метрах, трансформ камеры на группе) ----------
  const W2 = (px: number) => px / s; // толщина в пикселях → метры
  const zoomW = Math.pow(s / s0, 0.42);
  const nearVis = smoother(seg(s, s1 * 0.3, s1 * 0.7));
  // тень дорог: сдвиг вниз-вправо в пикселях кадра → метры мира (рельеф бумаги, глубина с кадра 0)
  const rsh = rot([5 / s, 6 / s], -bearing);
  const tr = `translate(${ANCHOR[0] - PL.left} ${ANCHOR[1] - PL.top}) rotate(${bearing}) scale(${s}) translate(${-camC[0]} ${-camC[1]})`;

  // дома: стены вверх по кадру (2,5D), тень вниз-вправо слоями
  const upW = rot([0, -1], -bearing); // «вверх по кадру» в мире
  const lightW = rot([-0.55, -0.83], -bearing);
  const shadowW = rot([0.6, 0.8], -bearing);
  const houses: { y: number; walls: string; wallsD: string; roof: string; sh: string; o: number }[] = [];
  if (t >= T.houses - 0.05) {
    for (const b of geo.blds) {
      const delay = T.houses + 0.8 * (b.dist / NEAR);
      const a = seg(t, delay, delay + 0.12);
      if (a <= 0) continue;
      const hk = crit(t - delay, 0.6);
      const q = pre(b.c);
      if (q[0] < PL.left - 200 || q[0] > PL.left + PL.w + 200 || q[1] < PL.top || q[1] > PL.top + PL.h) continue;
      const hm = (b.h * 0.75 + 3 / s) * hk; // высота в метрах мира, чуть преувеличена на отлёте
      const o: Pt = [upW[0] * hm, upW[1] * hm];
      const cx = b.c[0], cy = b.c[1];
      let walls = '', wallsD = '';
      const n = b.p.length;
      for (let i = 0; i < n; i++) {
        const A = b.p[i], B = b.p[(i + 1) % n];
        let nx = B[1] - A[1], ny = -(B[0] - A[0]);
        const mx = (A[0] + B[0]) / 2 - cx, my = (A[1] + B[1]) / 2 - cy;
        if (nx * mx + ny * my < 0) { nx = -nx; ny = -ny; }
        if (nx * o[0] + ny * o[1] >= 0) continue; // стена смотрит вверх — её закроет крыша
        const quad = `M${A[0]} ${A[1]}L${B[0]} ${B[1]}L${B[0] + o[0]} ${B[1] + o[1]}L${A[0] + o[0]} ${A[1] + o[1]}Z`;
        if (nx * lightW[0] + ny * lightW[1] > 0) walls += quad; else wallsD += quad;
      }
      const roof = pathOf(b.p.map((p) => [p[0] + o[0], p[1] + o[1]] as Pt), true);
      let sh = '';
      for (const k of [0.35, 0.7, 1.1]) sh += pathOf(b.p.map((p) => [p[0] + shadowW[0] * hm * k, p[1] + shadowW[1] * hm * k] as Pt), true);
      houses.push({ y: b.c[0] * -upW[0] + b.c[1] * -upW[1], walls, wallsD, roof, sh, o: a });
    }
    houses.sort((p, q) => p.y - q.y); // дальние (выше по кадру) раньше
  }

  // место: кольцо рисуется с кадра 0 (ведёт взгляд, в него летим), на отлёте держит ~70 px кадра, к посадке — радиус места
  const ringK = smoother(seg(t, -0.25, 0.45));
  const ringR = Math.max(siteR, 70 / s);
  const spotK = smoother(seg(t, T.pin + 0.05, T.pin + 0.65));
  const pulses = [0, 0.55].map((d) => seg(t, T.pin + 0.3 + d, T.pin + 1.6 + d));

  const sepia = 0.55 * pastK + 0.25 * photoK;
  // v2: город рисуется от места наружу с кадра 0 (в кадре 0 — пятно вокруг кольца), к 1,0 с — весь
  const devK = smoother(seg(t, -0.25, 1.0));
  const devR = lerp(1300, 9000, devK);
  const plane = (
    <div style={{
      position: 'absolute', left: PL.left, top: PL.top, width: PL.w, height: PL.h,
      transformOrigin: `${ANCHOR[0] - PL.left}px ${ANCHOR[1] - PL.top}px`,
      transform: `perspective(${PERSP}px) rotateX(${tilt}deg)`,
      filter: sepia > 0.002 ? `sepia(${sepia}) saturate(${1 - 0.25 * pastK})` : undefined,
    }}>
      <svg width={PL.w} height={PL.h} style={{ display: 'block' }}>
        <rect width={PL.w} height={PL.h} fill={C.paper} />
        <defs>
          <radialGradient id="dev" gradientUnits="userSpaceOnUse" cx={0} cy={0} r={devR}>
            <stop offset="0.78" stopColor="#fff" /><stop offset="1" stopColor="#000" />
          </radialGradient>
          <mask id="devm" maskUnits="userSpaceOnUse" x={-20000} y={-20000} width={40000} height={40000}><circle r={devR} fill="url(#dev)" /></mask>
        </defs>
        <g transform={tr} strokeLinecap="round" strokeLinejoin="round">
         <g mask={devK < 1 ? 'url(#devm)' : undefined}>
          <path d={geo.parks} fill={C.park} opacity={0.85} />
          <path d={geo.parks} fill="none" stroke={C.park2} strokeWidth={W2(10)} opacity={0.55} />
          <path d={geo.waterPolys} fill={C.water} />
          <path d={geo.riverLines} fill="none" stroke={C.water} strokeWidth={W2(16 * zoomW)} />
          <path d={geo.riverLines} fill="none" stroke={C.water2} strokeWidth={W2(6 * zoomW)} />
          {/* v2: мягкая тень дорог (два слоя) — дороги лежат на бумаге, не нарисованы плоско */}
          <g transform={`translate(${rsh[0]} ${rsh[1]})`} fill="none">
            <path d={geo.major} stroke="rgba(80,50,20,0.10)" strokeWidth={W2(17 * zoomW + 10)} />
            <path d={geo.major} stroke="rgba(80,50,20,0.14)" strokeWidth={W2(17 * zoomW + 3)} />
            <path d={geo.mid} stroke="rgba(80,50,20,0.10)" strokeWidth={W2(10 * zoomW + 3)} />
          </g>
          {/* город: улицы второго ряда, потом главные — с кантом */}
          <path d={geo.mid} fill="none" stroke={C.casing} strokeWidth={W2(10 * zoomW)} opacity={0.75} />
          <path d={geo.minor} fill="none" stroke={C.casing} strokeWidth={W2(8 * zoomW)} opacity={0.5} />
          <path d={geo.major} fill="none" stroke={C.majorCase} strokeWidth={W2(17 * zoomW)} />
          <path d={geo.mid} fill="none" stroke={C.road} strokeWidth={W2(6.5 * zoomW)} />
          <path d={geo.minor} fill="none" stroke={C.road} strokeWidth={W2(4.5 * zoomW)} opacity={0.8} />
          <path d={geo.major} fill="none" stroke={C.major} strokeWidth={W2(11 * zoomW)} />
         </g>
          {/* квартал: улицы прорисовываются от места наружу */}
          <g opacity={nearVis}>
            {geo.near.map((x, i) => { const k = kStreet(x); return k <= 0 ? null : (
              <path key={'c' + i} d={x.d} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k} fill="none" stroke={x.r <= 2 ? C.majorCase : C.casing} strokeWidth={W2(x.r <= 2 ? 30 : 24)} />); })}
            {geo.near.map((x, i) => { const k = kStreet(x); return k <= 0 ? null : (
              <path key={'f' + i} d={x.d} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k} fill="none" stroke={x.r <= 2 ? C.major : C.road} strokeWidth={W2(x.r <= 2 ? 21 : 16)} />); })}
          </g>
          {/* место: мягкое пятно и толстое кольцо */}
          <circle r={siteR} fill={C.accent} opacity={0.16 * spotK} />
          <circle r={ringR} fill="none" stroke="rgba(80,30,10,0.22)" strokeWidth={W2(14)} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - ringK} transform={`translate(${rsh[0] * 0.6} ${rsh[1] * 0.6}) rotate(-90)`} />
          <circle r={ringR} fill="none" stroke={C.accent} strokeWidth={W2(lerp(10, 16, spotK))} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - ringK} opacity={0.92} transform="rotate(-90)" />
          {pulses.map((k, i) => k > 0 && k < 1 ? <circle key={i} r={siteR * (1 + 1.6 * smoother(k))} fill="none" stroke={C.accent} strokeWidth={W2(14 * (1 - k * 0.6))} opacity={0.5 * (1 - k)} /> : null)}
          {/* дома */}
          {houses.map((h, i) => (
            <g key={i} opacity={h.o}>
              <path d={h.sh} fill="rgba(70,45,20,0.075)" />
              <path d={h.wallsD} fill={C.wallD} />
              <path d={h.walls} fill={C.wallL} />
              <path d={h.roof} fill={C.roof} />
            </g>
          ))}
          {/* тень метки на земле */}
          {pinK > 0 && photoK < 1 ? <ellipse rx={W2(34 * (0.4 + 0.6 * pinK))} ry={W2(22 * (0.4 + 0.6 * pinK))} fill="rgba(60,30,10,0.28)" opacity={pinK * (1 - photoK)} /> : null}
        </g>
      </svg>
      {/* v2: фактура бумаги лежит на самой плоскости — уходит в перспективу вместе с картой */}
      <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.2 }} />
    </div>
  );

  // ---------- метка (стоит вертикально над наклонной картой) ----------
  const siteP = proj(pre([0, 0]));
  const pinScale = siteP.f * 0.95 * (1 - smoother(seg(t, T.photo, T.photo + 0.3)) * 0.9); // v2: без «дыхания» — метка села и стоит
  const pinDrop = (1 - pinK) * -340;
  const pinVis = pinK > 0 && t < T.photo + 0.36;
  const pinFade = 1 - smoother(seg(t, T.photo - 0.02, T.photo + 0.34));
  const PIN_W = 124, PIN_H = 172;
  const pinHead = { x: siteP.x, y: siteP.y + pinDrop * siteP.f - (PIN_H - 62) * pinScale };

  // ---------- плашки ----------
  const cityIn = 0.7 + 0.3 * crit(t + 0.05, 0.35), cityOut = smoother(seg(t, T.fly + 0.1, T.fly + 0.5));
  // v2: название и подпись по очереди: плашка целиком поднимается и проявляется (без обрезки), подпись — после неё
  const labelIn = crit(t - T.label, 0.45), labelOut = smoother(seg(t, T.photo - 0.05, T.photo + 0.3));
  const subIn = crit(t - (T.sub ?? T.label + 0.5), 0.45);
  const yearIn = crit(t - T.yearIn, 0.5);
  const toCorner = bigEase(seg(t, T.toCorner ?? T.photo + 0.3, T.toCornerEnd ?? T.photo + 1.05));

  // удар-печать: плашка чуть приподнимается (тень шире), падает с разгоном и садится с лёгким прижимом — один раз
  const lift = smoother(seg(t, T.rollEnd - 0.2, T.rollEnd - 0.07));
  const fall = seg(t, T.rollEnd - 0.07, T.rollEnd);
  const press = crit(t - T.rollEnd, 0.26);
  const stampS = t < T.rollEnd - 0.07 ? 1 + 0.05 * lift : t < T.rollEnd ? lerp(1.05, 0.985, fall * fall) : lerp(0.985, 1, press);
  const stampH = t < T.rollEnd ? lift * (1 - fall * fall) : 0; // 0 — лежит, 1 — поднята
  const hit = t >= T.rollEnd ? 1 - smoother(seg(t, T.rollEnd, T.rollEnd + 0.5)) : 0; // след удара: на миг темнее тень у края
  const DIG_H = 250;

  // ---------- фото ----------
  const ph = place.photo;
  const aspect = ph.aspect ?? 0.76;
  const cardInnerH = 895, cardInnerW = Math.round(cardInnerH * aspect), MAT = 14;
  const cardW = cardInnerW + 2 * MAT, cardH = cardInnerH + 2 * MAT;
  const fin: Pt = [WIN.cx, WIN.cy];
  const cx = lerp(pinHead.x, fin[0], photoK), cy = lerp(pinHead.y, fin[1], photoK);
  const cScale = lerp(0.12, 1, photoK);
  const side = Math.min(cardW, cardH);
  const insX = (1 - photoK) * (cardW - side) / 2, insY = (1 - photoK) * (cardH - side) / 2;
  const rad = lerp(side / 2, 22, smoother(photoK));
  const cardRot = lerp(-7, -1.6, photoK); // v2: легло — стоит (без доворота и «плавания»)
  const focus = ph.focus ?? [0.5, 0.5];
  const dim = 0.4 * smoother(seg(t, T.photo - 0.2, T.photoEnd + 0.1));

  const plate = (extra: React.CSSProperties, children: React.ReactNode) => (
    <div style={{ position: 'absolute', background: C.ink, color: C.cream, borderRadius: 20, boxShadow: SHADOW_STACK, ...extra }}>{children}</div>
  );

  return (
    <AbsoluteFill style={{ background: C.paper, overflow: 'hidden' }}>
      {plane}
      {/* дымка к горизонту — глубина */}
      <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.paper} 0%, rgba(239,229,209,0.92) 9%, rgba(239,229,209,0.45) 22%, rgba(239,229,209,0) 38%)` }} />
      {/* свет сверху-слева и виньетка */}
      {/* v2: свет сильнее и тёплый, низ кадра темнее — глубина с первого кадра */}
      <AbsoluteFill style={{ background: 'radial-gradient(110% 70% at 28% 22%, rgba(255,247,225,0.34) 0%, rgba(255,247,225,0) 58%), linear-gradient(180deg, rgba(60,40,20,0) 55%, rgba(60,40,20,0.12) 100%), radial-gradient(140% 100% at 50% 52%, rgba(0,0,0,0) 50%, rgba(55,35,15,0.30) 100%)' }} />
      {dim > 0 ? <AbsoluteFill style={{ background: `rgba(42,28,16,${dim})` }} /> : null}

      {/* город — подпись в начале */}
      {cityOut < 1 ? plate({ left: WIN.cx, top: 330, transform: `translate(-50%, ${-40 * cityOut}px) scale(${lerp(0.94, 1, cityIn)})`, opacity: (cityIn) * (1 - cityOut), padding: '18px 40px 24px', fontFamily: 'KArmBlack', fontSize: 76, lineHeight: 1 },
        place.city ?? 'Երևան') : null}

      {/* метка */}
      {pinVis ? (
        <div style={{ position: 'absolute', left: siteP.x - PIN_W / 2, top: siteP.y + pinDrop * siteP.f - PIN_H, width: PIN_W, height: PIN_H,
          transformOrigin: '50% 100%', transform: `scale(${pinScale})`, opacity: clamp(pinK * 4) * pinFade,
          filter: 'drop-shadow(0 3px 2px rgba(40,20,10,.30)) drop-shadow(0 16px 18px rgba(60,30,10,.25))' }}>
          <svg width={PIN_W} height={PIN_H} viewBox="0 0 124 172">
            <defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#de5a3f" /><stop offset="1" stopColor={C.accentD} /></linearGradient></defs>
            <path d="M62 168 C44 134 10 104 10 62 A52 52 0 1 1 114 62 C114 104 80 134 62 168 Z" fill="url(#pg)" stroke={C.cream} strokeWidth={9} />
            <circle cx={62} cy={62} r={20} fill={C.cream} />
          </svg>
        </div>
      ) : null}

      {/* название места */}
      {labelIn > 0 && labelOut < 1 ? (
        <div style={{ position: 'absolute', left: WIN.cx, top: 1010, transform: `translate(-50%, ${60 * labelOut}px)`, opacity: (1 - labelOut), textAlign: 'center' }}>
          {plate({ position: 'relative', display: 'inline-block', padding: '16px 34px 22px', fontFamily: 'KArmBlack', fontSize: 66, lineHeight: 1.05, whiteSpace: 'nowrap',
            opacity: clamp(labelIn * 2.2), transform: `translateY(${lerp(30, 0, labelIn)}px) scale(${lerp(0.94, 1, labelIn)})` }, place.label.hy)}
          {place.label.sub ? <div style={{ marginTop: 14, fontFamily: 'KArmMed', fontSize: 36, color: C.ink, opacity: subIn, transform: `translateY(${lerp(16, 0, subIn)}px)`,
            textShadow: '0 1px 0 rgba(255,250,240,.9), 0 0 12px rgba(255,250,240,.95)' }}>{place.label.sub}</div> : null}
        </div>
      ) : null}

      {/* фото раскрывается из точки */}
      {photoK > 0 ? (
        <div style={{ position: 'absolute', left: 0, top: 0, width: cardW, height: cardH,
          // круг 2: 3D-наклон ≥ 1,2° и сдвиг в transform — в движении Chrome не прилипает к целому пикселю; v2: легло — стоит, качания нет
          transform: `translate3d(${cx - cardW / 2}px, ${cy - cardH / 2}px, 0) perspective(1800px) rotateX(${lerp(24, 1.2, photoK)}deg) rotateZ(${cardRot}deg) scale(${cScale})`,
          opacity: clamp(photoK * 6), filter: `drop-shadow(0 ${lerp(4, 18, photoK)}px ${lerp(6, 22, photoK)}px rgba(40,25,10,.28)) drop-shadow(0 ${lerp(10, 60, photoK)}px ${lerp(14, 70, photoK)}px rgba(40,25,10,.30))` }}>
          <div style={{ position: 'absolute', inset: 0, background: C.cream, clipPath: `inset(${insY}px ${insX}px round ${rad}px)` }}>
            <div style={{ position: 'absolute', left: MAT, top: MAT, width: cardInnerW, height: cardInnerH, overflow: 'hidden', borderRadius: Math.max(8, rad - MAT) }}>
              <Img src={staticFile('photo.jpg')} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: `${focus[0] * 100}% ${focus[1] * 100}%` }} />
              <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(125deg, rgba(255,255,255,.16) 0%, rgba(255,255,255,0) 38%, rgba(0,0,0,0) 70%, rgba(0,0,0,.10) 100%)' }} />
            </div>
          </div>
        </div>
      ) : null}

      {/* год крутится назад, потом ложится печатью на угол фото */}
      {yearIn > 0 ? (() => {
        const sc = lerp(1, 0.44, toCorner);
        const x = lerp(WIN.cx, fin[0] - cardW / 2 + 150, toCorner), y = lerp(470, fin[1] - cardH / 2 + 70, toCorner);
        return (
          <div style={{ position: 'absolute', left: x, top: y, transform: `translate(-50%, -50%) perspective(1400px) rotateX(${lerp(22, 0, yearIn)}deg) translateY(${lerp(70, 0, yearIn)}px) rotateZ(${lerp(0, -4, toCorner)}deg) scale(${lerp(1.08, 1, yearIn) * sc * stampS})`,
            opacity: clamp(yearIn * 3) }}>
            <div style={{ position: 'relative', background: C.cream, borderRadius: 26, padding: '22px 46px 34px',
              boxShadow: `0 ${1 + 3 * stampH}px ${1 + 4 * stampH}px rgba(40,25,10,${0.2 + 0.12 * hit}), 0 ${7 + 10 * stampH}px ${8 + 14 * stampH}px rgba(40,25,10,.16), 0 ${26 + 24 * stampH}px ${30 + 30 * stampH}px rgba(40,25,10,${0.2 - 0.06 * stampH}), 0 ${60 + 30 * stampH}px ${70 + 30 * stampH}px rgba(40,25,10,${0.24 - 0.08 * stampH})` }}>
              {/* целый год, разряды фиксированной ширины — ничего не наезжает */}
              <div style={{ display: 'flex', height: DIG_H, fontFamily: 'KSerif', fontWeight: 800, fontSize: DIG_H * 0.86, lineHeight: `${DIG_H}px`, color: C.ink }}>
                {String(yearNow).split('').map((ch, i) => (
                  <div key={i} style={{ width: DIG_H * 0.6, height: DIG_H, textAlign: 'center' }}>{ch}</div>
                ))}
              </div>
              {/* полоса «назад во времени» — толстая, растёт с годом */}
              <div style={{ position: 'absolute', left: 46, bottom: 16, height: 14, borderRadius: 7, width: `calc((100% - 92px) * ${smoother(yearK)})`, background: C.accent }} />
            </div>
          </div>
        );
      })() : null}

      {/* v2: авторов фото и «© OpenStreetMap» в кадре нет — они в post_credit файла места (одна строка в подпись поста) */}

      {/* зерно бумаги */}
      <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.1 }} />
    </AbsoluteFill>
  );
};
