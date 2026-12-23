// Сцена 8 (фразы 14–15): сегодняшняя карта того же места, метка на заводе → каменная стена, маленькая табличка → тени прохожих; за стеной проступает свет того вечера, одна тень останавливается.
import React, { useMemo } from 'react';
import { AbsoluteFill, staticFile } from 'remotion';
import { A, C, Finish, WIN_MASK, clamp, hash, lerp, projAt, seg, shadowAt, smoother, Pt } from './parts';
// @ts-ignore
import { V } from './time.mjs';
export const T8 = { map: 45.1, pin: V(47.30), cut: V(48.59) - 0.1, plaque: V(49.47) - 0.05, walk: V(51.01) - 0.55, glow: V(53.4), stop: V(54.55) };
const T = T8;
const SITE: Pt = [147, 355]; // цех завода у ул. Аргишти, 9 (OSM; м от 40,1762 / 44,4995)
const Map: React.FC<{ t: number; city: any }> = ({ t, city }) => {
  const pr = projAt(47), K = 1.32, m = (p: Pt): Pt => [(p[0] - SITE[0]) * K, (p[1] - SITE[1]) * K];
  const g = useMemo(() => {
    const line = (p: Pt[], close = false) => 'M' + p.map((q) => pr(...m(q)).map((v) => v.toFixed(1)).join(' ')).join('L') + (close ? 'Z' : '');
    const near = (p: Pt[], R: number) => p.some((q) => Math.hypot(q[0] - SITE[0], q[1] - SITE[1]) < R);
    // дальние точки за плоскостью камеры выбрасываем
    const ok = (p: Pt[]) => p.filter((q) => Math.abs(q[0] - SITE[0]) < 1500 && q[1] - SITE[1] < 800 && q[1] - SITE[1] > -2600);
    const roads = [...city.roads, ...city.streets].filter((x: any) => near(x.p, 1500)).map((x: any) => ({ r: x.r, p: ok(x.p) })).filter((x: any) => x.p.length > 1);
    const by = (f: (r: number) => boolean) => roads.filter((x: any) => f(x.r)).map((x: any) => line(x.p)).join('');
    return {
      major: by((r) => r <= 2), mid: by((r) => r > 2 && r < 5), minor: by((r) => r >= 5 && r !== 9),
      water: city.water.filter((w: any) => !w.poly && near(w.p, 1500)).map((w: any) => ok(w.p)).filter((p: Pt[]) => p.length > 1).map((p: Pt[]) => line(p)).join(''),
      parks: city.parks.filter((w: any) => near(w.p, 1200)).map((w: any) => ok(w.p)).filter((p: Pt[]) => p.length > 3).map((p: Pt[]) => line(p, true)).join(''),
      b: city.buildings.filter((b: any) => Math.abs(b.c[0] - SITE[0]) < 430 && b.c[1] - SITE[1] < 330 && b.c[1] - SITE[1] > -900).map((b: any) => ({ p: b.p.map(m), h: Math.min(16, Math.max(2, b.lv)) * 6.5, y: b.c[1], d: Math.hypot(b.c[0] - SITE[0], b.c[1] - SITE[1]), site: Math.hypot(b.c[0] - SITE[0], b.c[1] - SITE[1]) < 6 })).sort((a: any, b: any) => a.y - b.y),
    };
  }, [city]);
  const pin = A(t, T.pin - 0.22, 0.26), hot = A(t, T.pin, 0.4), sc = pr(0, 0, 40);
  const ring = clamp((t - T.pin) / 0.7);
  return (
    <AbsoluteFill style={{ background: C.paper }}>
      <AbsoluteFill style={{ transform: 'translateY(96px)' }}>
      <svg width={1080} height={1920} style={{ position: 'absolute', overflow: 'visible' }}>
        <path d={g.parks} fill={C.park} opacity={0.85} />
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path d={g.water} stroke={C.water} strokeWidth={34} /><path d={g.water} stroke={C.water2} strokeWidth={14} />
          <path d={g.minor} stroke={C.casing} strokeWidth={7} opacity={0.6} /><path d={g.mid} stroke={C.casing} strokeWidth={13} /><path d={g.major} stroke={C.majorCase} strokeWidth={20} />
          <path d={g.minor} stroke={C.road} strokeWidth={4.5} /><path d={g.mid} stroke={C.road} strokeWidth={9} /><path d={g.major} stroke={C.major} strokeWidth={14} />
        </g>
        {g.b.map((b: any, i: number) => {
          const k = A(t, T.map - 0.12 + (b.d / 760) * 0.8, 0.5); if (k <= 0.01) return null;
          const h = b.h * k * (b.site ? 1.5 : 1), top = b.p.map((q: Pt) => pr(q[0], q[1], h)), base = b.p.map((q: Pt) => pr(q[0], q[1]));
          const sh = b.p.map((q: Pt) => pr(q[0] + h * 0.5, q[1] + h * 0.22));
          const P = (a: Pt[]) => a.map((q) => q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('L');
          let walls = '', wallsL = '';
          for (let j = 0; j < top.length - 1; j++) { const dx = b.p[j + 1][0] - b.p[j][0], d = `M${P([base[j], base[j + 1], top[j + 1], top[j]])}Z`; if (Math.abs(dx) > Math.abs(b.p[j + 1][1] - b.p[j][1])) wallsL += d; else walls += d; }
          const red = b.site ? hot : 0;
          return <g key={i} opacity={clamp(k * 3)}>
            <path d={`M${P(sh)}Z`} fill="rgba(60,35,12,.16)" />
            <path d={walls} fill={b.site ? '#8a2a1a' : C.wallD} /><path d={wallsL} fill={b.site ? '#a83a24' : C.wallL} />
            <path d={`M${P(top)}Z`} fill={b.site ? '#dc5a3e' : C.roof} stroke={b.site ? '#fbf5e9' : '#b89c72'} strokeWidth={b.site ? 2 + red : 1.3} />
          </g>;
        })}
        {ring > 0 && ring < 1 ? <ellipse cx={sc[0]} cy={sc[1]} rx={60 + 190 * ring} ry={(60 + 190 * ring) * 0.66} fill="none" stroke={C.accent} strokeWidth={9 * (1 - ring)} opacity={1 - ring} /> : null}
      </svg>
      <div style={{ position: 'absolute', left: sc[0], top: sc[1] - (1 - pin) * 420, width: 150, height: 200, transform: 'translate(-50%, -100%)', opacity: clamp(pin * 4), filter: 'drop-shadow(0 10px 8px rgba(40,18,6,.45)) drop-shadow(0 30px 24px rgba(40,18,6,.3))' }}>
        <svg viewBox="0 0 150 200" width={150} height={200}><path d="M75 198 C 60 150 8 122 8 72 C 8 32 38 4 75 4 C 112 4 142 32 142 72 C 142 122 90 150 75 198 Z" fill={C.accent} stroke={C.cream} strokeWidth={6} /><circle cx={75} cy={72} r={36} fill={C.cream} />
          {/* бокал */}<path d="M57 50 L93 50 C 94 72 88 80 78 82 L78 96 L88 99 L88 102 L62 102 L62 99 L72 96 L72 82 C 62 80 56 72 57 50 Z" fill={C.ink} /><path d="M59 62 L91 62 C 90 73 85 78 75 78 C 65 78 60 73 59 62 Z" fill="#d9882e" /></svg>
      </div>
      </AbsoluteFill>
      <Finish />
    </AbsoluteFill>
  );
};
// прохожий-тень: шаг — два маятника ног и рук; stand — остановился
const Walker: React.FC<{ x: number; h: number; dir: number; ph: number; stand?: number; kind?: number; op?: number }> = ({ x, h, dir, ph, stand = 0, kind = 0, op = 1 }) => {
  const w = 1 - stand, a = Math.sin(ph) * 0.46 * w, b = -a, bob = Math.abs(Math.cos(ph)) * 8 * w;
  const hip: Pt = [0, 330], leg = (an: number, back: number) => { const kn: Pt = [hip[0] + Math.sin(an) * 128, hip[1] + Math.cos(an) * 128]; const an2 = an - Math.max(0, back) * 0.85; return `M${hip[0]} ${hip[1]} L${kn[0]} ${kn[1]} L${kn[0] + Math.sin(an2) * 136} ${kn[1] + Math.cos(an2) * 136} l 26 5`; };
  const arm = (an: number) => `M0 146 L${Math.sin(an) * 84} ${146 + Math.cos(an) * 84} L${Math.sin(an + 0.35) * 84 + Math.sin(an) * 76} ${146 + Math.cos(an) * 84 + Math.cos(an + 0.35) * 70}`;
  const sp = stand > 0 ? 0.07 * stand : 0;
  return <g transform={`translate(${x} ${1262 - h - bob}) scale(${(h / 610) * dir} ${h / 610})`} opacity={op} fill="#1d0f12" stroke="#1d0f12" strokeLinecap="round" strokeLinejoin="round">
    <path d={leg(a + sp, -Math.cos(ph) * w)} fill="none" strokeWidth={44} /><path d={leg(b - sp, Math.cos(ph) * w)} fill="none" strokeWidth={44} />
    <path d={kind === 1 ? 'M-46 132 C -30 112 34 112 48 134 C 60 210 74 300 96 420 L-92 420 C -72 300 -58 210 -46 132 Z' : 'M-50 134 C -34 112 34 112 50 134 C 62 200 56 290 50 352 L-48 352 C -56 290 -62 200 -50 134 Z'} strokeWidth={8} />
    <path d={arm(b * 0.9)} fill="none" strokeWidth={30} /><path d={arm(a * 0.9)} fill="none" strokeWidth={30} />
    <rect x={-15} y={86} width={30} height={40} />
    <g transform={`rotate(${-9 * stand} 0 96)`}><ellipse cx={5} cy={52} rx={39} ry={48} /><path d="M38 48 L 52 64 L 38 70 Z" />{kind === 1 ? <path d="M-34 40 C -64 60 -52 120 -40 130 L -10 96 Z" /> : null}{kind === 2 ? <path d="M-40 34 C -40 -6 48 -6 48 32 L 70 38 L 46 44 L-40 42 Z" /> : null}</g>
    {kind === 3 ? <path d="M-58 150 C -98 160 -98 262 -56 262 Z" strokeWidth={6} /> : null}
  </g>;
};
const RH = 122;
const BLOCKS = (() => { const o: { x: number; y: number; w: number; h: number; s: number }[] = []; for (let r = -1; r < 17; r++) { let x = -120 - (r % 2 ? 90 : 0) - hash(r * 3.1) * 60; let j = 0; while (x < 1200) { const w = 180 + hash(r * 17 + j * 5.3) * 120; o.push({ x, y: r * RH, w, h: RH, s: r * 31 + j }); x += w; j++; } } return o; })();
const TUFF = ['#c98f6b', '#bd8160', '#d19a76', '#b87a5e', '#c78a72', '#d6a483', '#ad7156'];
const Wall: React.FC<{ t: number }> = ({ t }) => {
  const pl = A(t, T.plaque - 0.14, 0.3), hit = t > T.plaque ? Math.exp(-(t - T.plaque) * 22) * Math.sin((t - T.plaque) * 90) * 4 : 0;
  const g = smoother(seg(t, T.glow, T.glow + 1.1));
  const walkers = [
    { t0: T.walk, dir: 1, h: 640, v: 520, kind: 0 }, { t0: T.walk + 0.75, dir: -1, h: 590, v: 480, kind: 1 }, { t0: T.walk + 1.35, dir: 1, h: 430, v: 560, kind: 3 }, { t0: T.walk + 1.55, dir: 1, h: 630, v: 540, kind: 2 },
    { t0: T.walk + 1.95, dir: -1, h: 600, v: 640, kind: 3 },
  ];
  const sx0 = -160, sx1 = 236, sk = seg(t, T.stop - 1.5, T.stop), sx = lerp(sx0, sx1, 1 - (1 - sk) ** 1.6), stand = smoother(seg(t, T.stop - 0.35, T.stop + 0.05));
  const PX = 500, PY = 650;
  return (
    <AbsoluteFill style={{ background: '#6d4434', overflow: 'hidden' }}>
      <svg width={1080} height={1920} style={{ position: 'absolute' }}>
        <defs>
          <radialGradient id="wg" gradientUnits="userSpaceOnUse" cx={PX} cy={PY + 130} r={620}><stop offset="0" stopColor="#fff0c4" /><stop offset=".4" stopColor="#ffb851" /><stop offset=".8" stopColor="#a4501f" stopOpacity=".5" /><stop offset="1" stopColor="#6a3018" stopOpacity="0" /></radialGradient>
          <linearGradient id="bk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fff" stopOpacity=".2" /><stop offset=".2" stopColor="#fff" stopOpacity="0" /><stop offset=".85" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".22" /></linearGradient>
        </defs>
        <rect width={1080} height={1920} fill="#5d382b" />
        {g > 0 ? <rect width={1080} height={1920} fill="url(#wg)" opacity={g} /> : null}
        {BLOCKS.map((b, i) => { const gap = 4; const c = TUFF[Math.floor(hash(b.s * 1.3) * 7)]; const k = t > T.cut + 0.9 ? 1 : A(t, T.cut - 0.06 + (16 - b.y / RH) * 0.021 + hash(b.s * 2.9) * 0.1, 0.26); return k <= 0 ? null : <g key={i} opacity={clamp(k * 3)} transform={k < 1 ? `translate(0 ${-46 * (1 - k)})` : undefined}><rect x={b.x + gap} y={b.y + gap} width={b.w - 2 * gap} height={b.h - 2 * gap} rx={9} fill={c} /><rect x={b.x + gap} y={b.y + gap} width={b.w - 2 * gap} height={b.h - 2 * gap} rx={9} fill="url(#bk)" />
          {[0, 1, 2, 3, 4].map((q) => <ellipse key={q} cx={b.x + 20 + hash(b.s * 3 + q) * (b.w - 40)} cy={b.y + 18 + hash(b.s * 5 + q * 2) * (RH - 36)} rx={3 + 9 * hash(q + b.s)} ry={2 + 4 * hash(q * 2 + b.s)} fill="#5d2f1f" opacity={0.2} />)}</g>; })}
      </svg>
      <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '360px 640px', mixBlendMode: 'multiply', opacity: 0.4 }} />
      {/* день → сумерки, чтобы свет из швов был виден */}
      <AbsoluteFill style={{ background: 'linear-gradient(118deg, rgba(255,236,200,.34) 0%, rgba(255,236,200,0) 46%, rgba(40,18,14,.34) 100%)', opacity: 1 - g }} />
      <AbsoluteFill style={{ background: 'radial-gradient(75% 48% at 46% 40%, rgba(38,16,22,.38), rgba(22,9,16,.8))', opacity: g, mixBlendMode: 'multiply' }} />
      {/* свет в швах — поверх сумерек */}
      {g > 0 ? <svg width={1080} height={1920} style={{ position: 'absolute', opacity: g, mixBlendMode: 'screen' }}>
        <defs><mask id="seam" maskUnits="userSpaceOnUse" x={0} y={0} width={1080} height={1920}><rect width={1080} height={1920} fill="#fff" />{BLOCKS.map((b, i) => <rect key={i} x={b.x + 4} y={b.y + 4} width={b.w - 8} height={b.h - 8} rx={9} fill="#000" />)}</mask></defs>
        <g mask="url(#seam)"><rect width={1080} height={1920} fill="url(#wg)" /></g>
        <g style={{ filter: 'blur(13px)' }} opacity={0.85}><g mask="url(#seam)"><rect width={1080} height={1920} fill="url(#wg)" /></g></g>
      </svg> : null}
      {/* табличка */}
      {pl > 0 ? <div style={{ position: 'absolute', left: PX - 150, top: PY - 96 + hit, width: 300, height: 192, transform: `scale(${lerp(1.5, 1, pl)})`, opacity: clamp(pl * 3), borderRadius: 7, boxShadow: `${shadowAt((1 - pl) * 0.9)}, 0 0 ${60 * g}px ${14 * g}px rgba(255,196,106,${0.75 * g})`, background: 'radial-gradient(60% 70% at 30% 26%, #ffffff, rgba(255,255,255,0)), linear-gradient(150deg, #f3efe8 0%, #d9d2c6 60%, #efeae1 100%)' }}>
        <svg width={300} height={192} style={{ position: 'absolute' }}><path d="M0 120 C 70 96 110 140 180 104 S 280 60 300 74" fill="none" stroke="#a9a096" strokeWidth={3} opacity={0.45} /><path d="M40 0 C 60 40 40 80 96 110" fill="none" stroke="#a9a096" strokeWidth={2} opacity={0.35} /><rect x={11} y={11} width={278} height={170} rx={4} fill="none" stroke="#a5874f" strokeWidth={2.5} />
          {[[22, 22], [278, 22], [22, 170], [278, 170]].map(([x, y], i) => <circle key={i} cx={x} cy={y} r={6} fill="#c79a4a" stroke="#6b4a1a" strokeWidth={1.5} />)}</svg>
        <div style={{ position: 'absolute', left: 0, right: 0, top: 30, textAlign: 'center', fontFamily: 'KSerif', fontWeight: 800, fontSize: 64, lineHeight: 1, color: '#4a3a28' }}>1827</div>
        <div style={{ position: 'absolute', left: 0, right: 0, top: 106, textAlign: 'center', fontFamily: 'KArmSerif', fontWeight: 700, fontSize: 27, lineHeight: 1.25, color: '#4a3a28' }}>«Խելքից<br />պատուհաս»</div>
      </div> : null}
      {/* тени прохожих */}
      <svg width={1080} height={1920} style={{ position: 'absolute', filter: 'blur(5px)', opacity: 0.66, mixBlendMode: 'multiply' }}>
        {walkers.map((w, i) => { const d = (t - w.t0) * w.v; if (d < 0 || d > 1500) return null; return <Walker key={i} x={w.dir > 0 ? -190 + d : 1270 - d} h={w.h} dir={w.dir} ph={d / (w.h * 0.128) + i} kind={w.kind} op={i % 2 ? 0.85 : 1} />; })}
        {t > T.stop - 1.5 ? <Walker x={sx} h={650} dir={1} ph={(sx - sx1) / 80} stand={stand} kind={0} /> : null}
      </svg>
      <Finish />
    </AbsoluteFill>
  );
};
export const S8: React.FC<{ t: number; city: any }> = ({ t, city }) => (t < T.cut ? <Map t={t} city={city} /> : <Wall t={t} />);
