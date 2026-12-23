// Мир ролика sbor — живая карта под всеми планами (как «живая карта» v2, content/remotion/karta): наклонная плоскость из данных OpenStreetMap,
// улицы, дома 2,5D со стенами по свету и тенью, кольца и метки мест. Камера (kamera.mjs) летит к месту, о котором говорит голос, и стоит.
// Здания мест не рисуются — их показывают только настоящие снимки на карточках.
import React, { useEffect, useMemo, useState } from 'react';
import { AbsoluteFill, continueRender, delayRender, staticFile } from 'remotion';
// @ts-ignore
import { ANCHOR, PERSP, camAt, project, horizonFade } from './kamera.mjs';

type Pt = [number, number];
type Cam = { x: number; y: number; s: number; b: number; tilt: number };
export type MirPlace = { key: string; x: number; y: number; r: number };
type Data = { roads: { r: number; p: Pt[] }[]; water: { poly?: number; p: Pt[] }[]; parks: { p: Pt[] }[]; streets: { r: number; p: Pt[] }[]; buildings: { lv: number; c: Pt; p: Pt[] }[] };

const C = {
  paper: '#efe5d1', park: '#c7cf9f', park2: '#b7c28c', water: '#93b2b8', water2: '#b7ccce',
  casing: '#b89c72', road: '#fffaf0', major: '#f6d9a0', majorCase: '#b0844a',
  roof: '#fbf5e9', wallL: '#e0cca9', wallD: '#c4a97f', accent: '#c8412b', accentD: '#9e2c1c', cream: '#fbf5e9',
};
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const seg = (t: number, a: number, d: number) => clamp((t - a) / d);
const smoother = (x: number) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
const CRIT_X = 7.4, CRIT_N = 1 - (1 + CRIT_X) * Math.exp(-CRIT_X);
const crit = (t: number, dur: number) => { if (t <= 0) return 0; if (t >= dur) return 1; const x = (t / dur) * CRIT_X; return (1 - (1 + x) * Math.exp(-x)) / CRIT_N; };
const rot = (v: Pt, deg: number): Pt => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c]; };
const pathOf = (p: Pt[], close = false) => { let d = 'M' + p[0][0] + ' ' + p[0][1]; for (let i = 1; i < p.length; i++) d += 'L' + p[i][0] + ' ' + p[i][1]; return close ? d + 'Z' : d; };

// плоскость карты больше кадра: при наклоне край не виден
export const PL = { left: -1100, top: -3000, w: 3280, h: 5200 };

export const useMirData = () => {
  const [data, setData] = useState<Data | null>(null);
  const [handle] = useState(() => delayRender('mir data'));
  useEffect(() => { fetch(staticFile('mir-data.json')).then((r) => r.json()).then((d) => { setData(d); continueRender(handle); }); }, [handle]);
  return data;
};

export const camOf = (cam: any, t: number): Cam => camAt(cam, t);
export const projectOf = (c: Cam, w: Pt): { x: number; y: number; f: number } => project(c, w);

/** Метка места (стоит вертикально над наклонной картой). */
export const Pin: React.FC<{ x: number; y: number; scale: number; drop: number; opacity: number }> = ({ x, y, scale, drop, opacity }) => {
  const PIN_W = 124, PIN_H = 172;
  return (
    <div style={{ position: 'absolute', left: x - PIN_W / 2, top: y - PIN_H + drop, width: PIN_W, height: PIN_H, transformOrigin: '50% 100%', transform: `scale(${scale.toFixed(4)})`, opacity,
      filter: 'drop-shadow(0 3px 2px rgba(40,20,10,.30)) drop-shadow(0 16px 18px rgba(60,30,10,.25))' }}>
      <svg width={PIN_W} height={PIN_H} viewBox="0 0 124 172">
        <defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#de5a3f" /><stop offset="1" stopColor={C.accentD} /></linearGradient></defs>
        <path d="M62 168 C44 134 10 104 10 62 A52 52 0 1 1 114 62 C114 104 80 134 62 168 Z" fill="url(#pg)" stroke={C.cream} strokeWidth={9} />
        <circle cx={62} cy={62} r={20} fill={C.cream} />
      </svg>
    </div>
  );
};

export const Mir: React.FC<{ t: number; cam: Cam; data: Data; places: MirPlace[]; rings: { place: string; t: number }[]; origin: Pt; dim: number }> = ({ t, cam, data, places, rings, origin, dim }) => {
  const geo = useMemo(() => {
    const by = (f: (r: number) => boolean) => data.roads.filter((x) => f(x.r) && x.p.length > 1).map((x) => pathOf(x.p)).join('');
    return {
      major: by((r) => r <= 2), mid: by((r) => r === 3 || r === 4), minor: by((r) => r >= 5),
      riverLines: data.water.filter((w) => !w.poly).map((w) => pathOf(w.p)).join(''),
      waterPolys: data.water.filter((w) => w.poly && w.p.length > 3).map((w) => pathOf(w.p, true)).join(''),
      parks: data.parks.filter((p) => p.p.length > 3).map((p) => pathOf(p.p, true)).join(''),
      nearMajor: data.streets.filter((x) => x.r !== 9 && x.r <= 2 && x.p.length > 1).map((x) => pathOf(x.p)).join(''),
      nearMinor: data.streets.filter((x) => x.r !== 9 && x.r > 2 && x.p.length > 1).map((x) => pathOf(x.p)).join(''),
      blds: data.buildings.filter((b) => b.p.length > 3).map((b) => ({ p: b.p.slice(0, -1), c: b.c, h: Math.max(b.lv, 1.6) * 3.4 }))
        // на самих местах сейчас стоящее не поднимаем: там стоит снимок
        .filter((b) => places.every((q) => Math.hypot(b.c[0] - q.x, b.c[1] - q.y) > q.r * 0.8)),
    };
  }, [data, places]);

  const s = cam.s, W2 = (px: number) => px / s, zoomW = Math.pow(s / 0.5, 0.42);
  const tr = `translate(${ANCHOR[0] - PL.left} ${ANCHOR[1] - PL.top}) rotate(${cam.b}) scale(${s}) translate(${-cam.x} ${-cam.y})`;
  const rsh = rot([5 / s, 6 / s], -cam.b);
  // город рисуется от первого места с кадра 0 (в кадре 0 квартал уже есть и ведёт взгляд в кольцо), к 1,1 с — весь
  const devK = smoother(seg(t, -0.2, 1.3));
  const devR = 3200 + 9000 * devK * devK;
  const upW = rot([0, -1], -cam.b), lightW = rot([-0.55, -0.83], -cam.b), shadowW = rot([0.6, 0.8], -cam.b);
  // дома: только те, что в кадре; стены вверх по кадру, тень вниз-вправо слоями
  const pre = (w: Pt): Pt => { const v = rot([(w[0] - cam.x) * s, (w[1] - cam.y) * s], cam.b); return [ANCHOR[0] + v[0], ANCHOR[1] + v[1]]; };
  let wallsL = '', wallsD = '', roofs = '', shades = '';
  const hs: { y: number; wl: string; wd: string; rf: string; sh: string }[] = [];
  for (const b of geo.blds) {
    const q = pre(b.c);
    if (q[0] < PL.left - 100 || q[0] > PL.left + PL.w + 100 || q[1] < PL.top || q[1] > PL.top + PL.h) continue;
    // только то, что в кадре (с запасом на высоту дома)
    const sp = project(cam, b.c);
    if (sp.x < -160 || sp.x > 1240 || sp.y < -160 || sp.y > 2080) continue;
    const dO = Math.hypot(b.c[0] - origin[0], b.c[1] - origin[1]);
    if (dO > devR) continue;
    const hm = b.h * 0.75 + 3 / s;
    const o: Pt = [upW[0] * hm, upW[1] * hm];
    let wl = '', wd = '';
    const n = b.p.length;
    for (let i = 0; i < n; i++) {
      const A = b.p[i], B = b.p[(i + 1) % n];
      let nx = B[1] - A[1], ny = -(B[0] - A[0]);
      const mx = (A[0] + B[0]) / 2 - b.c[0], my = (A[1] + B[1]) / 2 - b.c[1];
      if (nx * mx + ny * my < 0) { nx = -nx; ny = -ny; }
      if (nx * o[0] + ny * o[1] >= 0) continue;
      const quad = `M${A[0]} ${A[1]}L${B[0]} ${B[1]}L${B[0] + o[0]} ${B[1] + o[1]}L${A[0] + o[0]} ${A[1] + o[1]}Z`;
      if (nx * lightW[0] + ny * lightW[1] > 0) wl += quad; else wd += quad;
    }
    let sh = '';
    for (const k of [0.35, 0.7, 1.1]) sh += pathOf(b.p.map((p) => [p[0] + shadowW[0] * hm * k, p[1] + shadowW[1] * hm * k] as Pt), true);
    hs.push({ y: b.c[0] * -upW[0] + b.c[1] * -upW[1], wl, wd, rf: pathOf(b.p.map((p) => [p[0] + o[0], p[1] + o[1]] as Pt), true), sh });
  }
  hs.sort((p, q) => p.y - q.y);
  shades = hs.map((h) => h.sh).join(''); wallsL = ''; wallsD = ''; roofs = '';

  const plane = (
    <div style={{ position: 'absolute', left: PL.left, top: PL.top, width: PL.w, height: PL.h,
      transformOrigin: `${ANCHOR[0] - PL.left}px ${ANCHOR[1] - PL.top}px`, transform: `perspective(${PERSP}px) rotateX(${cam.tilt.toFixed(4)}deg)` }}>
      <svg width={PL.w} height={PL.h} style={{ display: 'block' }}>
        <rect width={PL.w} height={PL.h} fill={C.paper} />
        <defs>
          <radialGradient id="dev" gradientUnits="userSpaceOnUse" cx={origin[0]} cy={origin[1]} r={devR}><stop offset="0.7" stopColor="#fff" /><stop offset="1" stopColor="#000" /></radialGradient>
          <mask id="devm" maskUnits="userSpaceOnUse" x={-30000} y={-30000} width={60000} height={60000}><circle cx={origin[0]} cy={origin[1]} r={devR} fill="url(#dev)" /></mask>
        </defs>
        <g transform={tr} strokeLinecap="round" strokeLinejoin="round">
          <g mask={devK < 1 ? 'url(#devm)' : undefined}>
            <path d={geo.parks} fill={C.park} opacity={0.85} />
            <path d={geo.parks} fill="none" stroke={C.park2} strokeWidth={W2(10)} opacity={0.55} />
            <path d={geo.waterPolys} fill={C.water} />
            <path d={geo.riverLines} fill="none" stroke={C.water} strokeWidth={W2(16 * zoomW)} />
            <path d={geo.riverLines} fill="none" stroke={C.water2} strokeWidth={W2(6 * zoomW)} />
            <g transform={`translate(${rsh[0]} ${rsh[1]})`} fill="none">
              <path d={geo.major} stroke="rgba(80,50,20,0.10)" strokeWidth={W2(17 * zoomW + 10)} />
              <path d={geo.major} stroke="rgba(80,50,20,0.14)" strokeWidth={W2(17 * zoomW + 3)} />
              <path d={geo.mid} stroke="rgba(80,50,20,0.10)" strokeWidth={W2(10 * zoomW + 3)} />
            </g>
            <path d={geo.mid} fill="none" stroke={C.casing} strokeWidth={W2(10 * zoomW)} opacity={0.75} />
            <path d={geo.minor} fill="none" stroke={C.casing} strokeWidth={W2(8 * zoomW)} opacity={0.5} />
            <path d={geo.major} fill="none" stroke={C.majorCase} strokeWidth={W2(17 * zoomW)} />
            <path d={geo.mid} fill="none" stroke={C.road} strokeWidth={W2(6.5 * zoomW)} />
            <path d={geo.minor} fill="none" stroke={C.road} strokeWidth={W2(4.5 * zoomW)} opacity={0.8} />
            <path d={geo.major} fill="none" stroke={C.major} strokeWidth={W2(11 * zoomW)} />
            {/* кварталы мест: улицы шириной в метрах (на отлёте тоньше, вблизи — как настоящие) */}
            <path d={geo.nearMinor} fill="none" stroke={C.casing} strokeWidth={14} />
            <path d={geo.nearMajor} fill="none" stroke={C.majorCase} strokeWidth={20} />
            <path d={geo.nearMinor} fill="none" stroke={C.road} strokeWidth={9} />
            <path d={geo.nearMajor} fill="none" stroke={C.major} strokeWidth={14} />
            {/* дома */}
            <path d={shades} fill="rgba(70,45,20,0.075)" />
            {hs.map((h, i) => (
              <g key={i}><path d={h.wd} fill={C.wallD} /><path d={h.wl} fill={C.wallL} /><path d={h.rf} fill={C.roof} /></g>
            ))}
          </g>
          {/* места: мягкое пятно и толстое кольцо — рисуется, когда камера к месту летит */}
          {places.map((p) => {
            const r = rings.find((x) => x.place === p.key);
            if (!r) return null;
            const k = smoother(seg(t, r.t, 0.6));
            if (k <= 0) return null;
            const R = Math.max(p.r, 46 / s);
            return (
              <g key={p.key} transform={`translate(${p.x} ${p.y})`}>
                <circle r={p.r} fill={C.accent} opacity={0.16 * k} />
                <circle r={R} fill="none" stroke="rgba(80,30,10,0.22)" strokeWidth={W2(14)} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k} transform={`translate(${rsh[0] * 0.6} ${rsh[1] * 0.6}) rotate(-90)`} />
                <circle r={R} fill="none" stroke={C.accent} strokeWidth={W2(12)} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k} opacity={0.92} transform="rotate(-90)" />
              </g>
            );
          })}
        </g>
      </svg>
      {/* фактура бумаги лежит на самой плоскости — уходит в перспективу вместе с картой */}
      <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.2 }} />
    </div>
  );
  // дальний край плоскости карты (верх PL при наклоне) — на экране ровная черта (y ≈ 270 при наклоне 46°): плоскость тает в бумагу раньше края
  const hz = horizonFade(cam.tilt, PL.top);
  const fade = `linear-gradient(180deg, ${hz.stops.map(([y, a]) => `rgba(0,0,0,${a}) ${y.toFixed(1)}px`).join(', ')})`;
  return (
    <AbsoluteFill style={{ background: C.paper, overflow: 'hidden' }}>
      <AbsoluteFill style={{ WebkitMaskImage: fade, maskImage: fade }}>{plane}</AbsoluteFill>
      {/* дымка к горизонту — глубина; свет сверху-слева, низ теплее и темнее */}
      <AbsoluteFill style={{ background: `linear-gradient(180deg, ${C.paper} 0%, rgba(239,229,209,0.85) 5%, rgba(239,229,209,0.35) 11%, rgba(239,229,209,0) 17%)` }} />
      <AbsoluteFill style={{ background: 'radial-gradient(110% 70% at 28% 22%, rgba(255,247,225,0.30) 0%, rgba(255,247,225,0) 58%), linear-gradient(180deg, rgba(60,40,20,0) 55%, rgba(60,40,20,0.12) 100%), radial-gradient(140% 100% at 50% 52%, rgba(0,0,0,0) 50%, rgba(55,35,15,0.30) 100%)' }} />
      {dim > 0.002 ? <AbsoluteFill style={{ background: `rgba(42,28,16,${dim.toFixed(4)})` }} /> : null}
    </AbsoluteFill>
  );
};

export { crit, smoother, seg, clamp };
