// Номера ролика r26 «Звартноц» (серия «Ինչը կքանդեն հաջորդը» №1). Только моушн-графика кодом (CLAUDE.md §4, исключение для роликов):
// табло, план-схема, талон. Само здание не рисуется — его показывают фото между номерами. Реестр — content/remotion/setpieces.json.
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { SPProps, useSPFonts, rnd, clamp01, ease, lerp } from './common';

const SANS = '"Chka Sans", "Noto Sans Armenian", sans-serif';

// ---------- 1. Табло вылетов с перекидными буквами (80-е) ----------
const GLYPHS = 'ԱԲԳԴԵԶԷԸԹԺԻԼԽԾԿՀՁՂՃՄՅՆՇՈՉՊՋՌՍՎՏՐՑՈՒՓՔՕՖ0123456789'.split('');
const OLD = [['06:10', 'ՏԱՇԿԵՆԴ'], ['06:35', 'ՔԻՇՆԵՎ'], ['06:55', 'ԽԱՐԿՈՎ'], ['07:05', 'ԱԴԼԵՐ'], ['07:20', 'ՍԱՄԱՐԱ'], ['07:30', 'ԿԱԶԱՆ'], ['07:35', 'ՄՈՒՐՄԱՆՍԿ'], ['07:50', 'ԱՆԱՊԱ']];
const NEW = [['07:40', 'ՄՈՍԿՎԱ'], ['08:15', 'ԼԵՆԻՆԳՐԱԴ'], ['08:50', 'ՍՈՉԻ'], ['09:30', 'ԿԻԵՎ'], ['10:05', 'ԹԲԻԼԻՍԻ'], ['10:45', 'ՕԴԵՍԱ'], ['11:20', 'ՌԻԳԱ'], ['12:00', 'ՄԻՆՍԿ']];
const ROW_Y0 = 500, ROW_H = 110, CITY_W = 9;   // ширина колонки города — 9 клеток у всех строк, как у настоящего табло

const Tile: React.FC<{ ch: string; next: string; phase: number; w: number; h: number; size: number; glow: number }> = ({ ch, next, phase, w, h, size, glow }) => {
  const face = (c: string, top: boolean, squish = 1, dark = 0) => (
    <div style={{ position: 'absolute', left: 0, width: w, top: top ? 0 : h / 2, height: h / 2, overflow: 'hidden',
      transformOrigin: top ? 'bottom' : 'top', transform: `scaleY(${squish})`,
      background: top ? 'linear-gradient(#2a2926,#201f1d)' : 'linear-gradient(#1b1a18,#141311)', filter: dark ? `brightness(${1 - dark})` : undefined }}>
      <div style={{ position: 'absolute', left: 0, width: w, top: top ? 0 : -h / 2, height: h, lineHeight: `${h}px`, textAlign: 'center',
        fontFamily: SANS, fontWeight: 700, fontSize: size, color: '#f1ece1' }}>{c === ' ' ? '' : c}</div>
    </div>
  );
  return (
    <div style={{ position: 'relative', width: w, height: h, borderRadius: 4, overflow: 'hidden',
      boxShadow: glow ? `0 0 ${18 * glow}px rgba(242,179,61,${0.75 * glow}), inset 0 0 0 2px rgba(242,179,61,${glow})` : 'inset 0 0 0 1px #000' }}>
      {face(ch, true)}
      {face(ch, false)}
      {phase > 0 ? face(next, true, 1 - phase, 0.45 * phase) : null}
      <div style={{ position: 'absolute', left: 0, right: 0, top: h / 2 - 1, height: 2, background: '#050505' }} />
    </div>
  );
};

const FlapText: React.FC<{ from: string; to: string; f: number; start: number; seed: number; w: number; h: number; size: number; gap: number; glow: number; cols?: number }> =
  ({ from, to, f, start, seed, w, h, size, gap, glow, cols = 0 }) => {
    const n = Math.max(from.length, to.length, cols);
    const cells = [];
    for (let c = 0; c < n; c++) {
      const a = from[c] ?? ' ', b = to[c] ?? ' ';
      const flips = a === b ? 0 : 5 + c + Math.floor(rnd(seed * 31 + c) * 4);
      const k = (f - start) / 2;                    // перекидка — 2 кадра (60 к/с): частый сухой треск
      let ch = a, next = a, phase = 0;
      if (k >= flips) ch = b;
      else if (k >= 0) {
        const i = Math.floor(k);
        ch = i === 0 ? a : GLYPHS[Math.floor(rnd(seed * 97 + c * 13 + i) * GLYPHS.length)];
        next = i + 1 >= flips ? b : GLYPHS[Math.floor(rnd(seed * 97 + c * 13 + i + 1) * GLYPHS.length)];
        phase = k - i;
      }
      cells.push(<div key={c} style={{ marginRight: gap }}><Tile ch={ch} next={next} phase={phase} w={w} h={h} size={size} glow={glow} /></div>);
    }
    return <div style={{ display: 'flex' }}>{cells}</div>;
  };

export const ZvartnotsFlapboard: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const checkin = Number(P.checkinAt ?? 2.5);
  const lamp = t < checkin ? 0 : 0.6 + 0.4 * Math.round((Math.sin((t - checkin) * Math.PI * 2 * 1.6) + 1) / 2);
  const T = P.durationInFrames / fps;
  const tilt = lerp(t, 0, T, 7, 2.5), zoom = lerp(t, 0, T, 1.0, 1.06);
  const sweep = (t / T) * 1.4 - 0.2;
  if (!ok) return <AbsoluteFill style={{ background: '#0d0a07' }} />;
  return (
    <AbsoluteFill style={{ background: 'radial-gradient(ellipse at 50% 35%, #3a2c1f 0%, #18120c 55%, #0b0806 100%)', overflow: 'hidden' }}>
      {/* свет зала сверху */}
      <div style={{ position: 'absolute', left: -200, right: -200, top: -400, height: 900, background: 'radial-gradient(ellipse at 50% 60%, rgba(255,214,150,0.18), rgba(0,0,0,0) 65%)' }} />
      <div style={{ position: 'absolute', inset: 0, perspective: 1500, perspectiveOrigin: '50% 30%' }}>
        <div style={{ position: 'absolute', inset: 0, transformOrigin: '50% 42%', transform: `rotateX(${tilt}deg) scale(${zoom})` }}>
          {/* корпус табло */}
          <div style={{ position: 'absolute', left: 96, top: 270, width: 888, height: 1170, borderRadius: 14,
            background: 'linear-gradient(#141414,#0b0b0b)', boxShadow: '0 30px 80px rgba(0,0,0,0.7), inset 0 0 0 3px #2b2b2b, inset 0 0 0 9px #0a0a0a' }} />
          {[[112, 286], [956, 286], [112, 1414], [956, 1414]].map(([x, y], i) => (
            <div key={i} style={{ position: 'absolute', left: x, top: y, width: 12, height: 12, borderRadius: 6, background: 'radial-gradient(#8a8a8a,#2a2a2a)' }} />
          ))}
          <div style={{ position: 'absolute', left: 134, top: 298, fontFamily: SANS, fontWeight: 900, fontSize: 88, letterSpacing: 8, color: '#f2b33d',
            textShadow: '0 0 24px rgba(242,179,61,0.35)' }}>ԶՎԱՐԹՆՈՑ</div>
          <div style={{ position: 'absolute', left: 138, top: 404, fontFamily: SANS, fontWeight: 700, fontSize: 40, letterSpacing: 6, color: '#d9d2c3' }}>ՄԵԿՆՈՒՄ</div>
          <div style={{ position: 'absolute', left: 716, top: 400, width: 238, height: 46, borderRadius: 6, border: `2px solid rgba(242,179,61,${0.35 + 0.65 * lamp})`,
            background: `rgba(242,179,61,${0.85 * lamp})`, color: lamp > 0.5 ? '#1a1208' : 'rgba(242,179,61,0.45)', fontFamily: SANS, fontWeight: 900, fontSize: 28,
            letterSpacing: 3, textAlign: 'center', lineHeight: '46px', boxShadow: lamp ? `0 0 ${30 * lamp}px rgba(242,179,61,0.6)` : undefined }}>ԳՐԱՆՑՈՒՄ</div>
          <div style={{ position: 'absolute', left: 118, top: 470, width: 844, height: 2, background: '#2c2c2c' }} />
          {NEW.map(([tm, city], r) => {
            const start = Math.round((0.2 + r * 0.11) * fps);
            const glow = r === 0 ? lamp : 0;
            return (
              <div key={r} style={{ position: 'absolute', left: 136, top: ROW_Y0 + r * ROW_H, display: 'flex' }}>
                <FlapText from={OLD[r][0]} to={tm} f={f} start={start} seed={r * 7 + 1} w={38} h={80} size={50} gap={3} glow={glow} />
                <div style={{ width: 22 }} />
                <FlapText from={OLD[r][1]} to={city} f={f} start={start + 4} seed={r * 7 + 3} w={48} h={80} size={54} gap={3} glow={glow} cols={CITY_W} />
              </div>
            );
          })}
          {/* блик по стеклу табло */}
          <div style={{ position: 'absolute', left: 96, top: 270, width: 888, height: 1170, borderRadius: 14, overflow: 'hidden', pointerEvents: 'none' }}>
            <div style={{ position: 'absolute', top: -200, height: 1500, width: 260, left: `${sweep * 100}%`, transform: 'rotate(18deg)',
              background: 'linear-gradient(90deg, rgba(255,255,255,0), rgba(255,240,210,0.07), rgba(255,255,255,0))' }} />
          </div>
        </div>
      </div>
      <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)' }} />
    </AbsoluteFill>
  );
};

// ---------- 2. Круглый зал сверху: план рисуется линией и гаснет по секторам ----------
const CX = 540, CY = 980;
const R_TOWER = 80, R_IN = 212, R_OUT = 378, R_ROAD = 468;
const SECT = 16;

const arcPath = (r0: number, r1: number, a0: number, a1: number) => {
  const p = (r: number, a: number) => `${CX + r * Math.cos(a)} ${CY + r * Math.sin(a)}`;
  return `M ${p(r0, a0)} L ${p(r1, a0)} A ${r1} ${r1} 0 0 1 ${p(r1, a1)} L ${p(r0, a1)} A ${r0} ${r0} 0 0 0 ${p(r0, a0)} Z`;
};

export const ZvartnotsPlan: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const darkFrom = Number(P.darkFrom ?? 2.8), darkStep = Number(P.darkStep ?? 0.42);
  const roadOff = Number(P.roadOffAt ?? 1.9), yearAt = Number(P.yearAt ?? 2.6);
  const draw = (a: number, b: number) => clamp01((t - a) / (b - a));
  const circ = (r: number) => 2 * Math.PI * r;
  const ink = '#3a2d22';
  const rot = lerp(t, 0, T, -4, 6), zoom = lerp(t, 0, T, 0.97, 1.05);
  const lit = ease(draw(1.5, 1.9));
  const roadLeft = 1 - ease(draw(roadOff, roadOff + 0.9));      // эстакада стирается — её разобрали
  const year = ease(draw(yearAt, yearAt + 0.35));
  if (!ok) return <AbsoluteFill style={{ background: '#ece3cf' }} />;
  // сектора гаснут четвертями: 4 щелчка рубильника (звуки в сцене — по тем же временам)
  const sectorOff = (i: number) => clamp01((t - (darkFrom + Math.floor(i / 4) * darkStep)) / 0.12);
  return (
    <AbsoluteFill style={{ background: '#ece3cf', overflow: 'hidden' }}>
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M 40 0 L 0 0 0 40" fill="none" stroke="#d6caae" strokeWidth="1" /></pattern>
          <radialGradient id="vig" cx="50%" cy="47%" r="65%"><stop offset="60%" stopColor="#000" stopOpacity="0" /><stop offset="100%" stopColor="#3a2a18" stopOpacity="0.35" /></radialGradient>
        </defs>
        <rect width="1080" height="1920" fill="url(#grid)" />
        <g transform={`rotate(${rot} ${CX} ${CY}) translate(${CX} ${CY}) scale(${zoom}) translate(${-CX} ${-CY})`}>
          {/* сектора зала: свет и как он гаснет */}
          {Array.from({ length: SECT }).map((_, i) => {
            const a0 = (i / SECT) * Math.PI * 2 - Math.PI / 2, a1 = ((i + 1) / SECT) * Math.PI * 2 - Math.PI / 2;
            const off = sectorOff(i);
            const op = lit * (0.62 * (1 - off)) ;
            return (
              <g key={i}>
                <path d={arcPath(R_IN, R_OUT, a0, a1)} fill="#f2c063" opacity={op} />
                <path d={arcPath(R_IN, R_OUT, a0, a1)} fill="#2a2018" opacity={0.22 * off} />
              </g>
            );
          })}
          {/* эстакада — кольцо дороги вокруг */}
          <circle cx={CX} cy={CY} r={R_ROAD} fill="none" stroke={ink} strokeWidth={10} strokeOpacity={0.18}
            strokeDasharray={`${circ(R_ROAD) * draw(1.1, 2.0) * roadLeft} ${circ(R_ROAD)}`} transform={`rotate(-90 ${CX} ${CY})`} />
          <circle cx={CX} cy={CY} r={R_ROAD} fill="none" stroke={ink} strokeWidth={2} strokeDasharray="14 12" opacity={draw(1.1, 2.0) * roadLeft} />
          {/* стены зала */}
          <circle cx={CX} cy={CY} r={R_OUT} fill="none" stroke={ink} strokeWidth={5}
            strokeDasharray={`${circ(R_OUT) * ease(draw(0.25, 1.1))} ${circ(R_OUT)}`} transform={`rotate(-90 ${CX} ${CY})`} />
          <circle cx={CX} cy={CY} r={R_IN} fill="none" stroke={ink} strokeWidth={3}
            strokeDasharray={`${circ(R_IN) * ease(draw(0.6, 1.3))} ${circ(R_IN)}`} transform={`rotate(-90 ${CX} ${CY})`} />
          {/* башня в центре */}
          <circle cx={CX} cy={CY} r={R_TOWER} fill="none" stroke={ink} strokeWidth={5}
            strokeDasharray={`${circ(R_TOWER) * ease(draw(0, 0.5))} ${circ(R_TOWER)}`} transform={`rotate(-90 ${CX} ${CY})`} />
          <circle cx={CX} cy={CY} r={R_TOWER - 22} fill={ink} opacity={0.85 * ease(draw(0.35, 0.7))} />
          {/* лучи конструкции */}
          {Array.from({ length: SECT }).map((_, i) => {
            const a = (i / SECT) * Math.PI * 2 - Math.PI / 2;
            const k = ease(draw(0.9 + i * 0.03, 1.3 + i * 0.03));
            return <line key={i} x1={CX + R_IN * Math.cos(a)} y1={CY + R_IN * Math.sin(a)} x2={CX + (R_IN + (R_OUT - R_IN) * k) * Math.cos(a)} y2={CY + (R_IN + (R_OUT - R_IN) * k) * Math.sin(a)}
              stroke={ink} strokeWidth={1.6} opacity={0.75} />;
          })}
          {/* выходы на перрон */}
          {Array.from({ length: 8 }).map((_, i) => {
            const a = (i / 8) * Math.PI * 2 + Math.PI / 8;
            const k = ease(draw(1.2 + i * 0.05, 1.6 + i * 0.05));
            const len = 84 * k;
            const x = CX + R_OUT * Math.cos(a), y = CY + R_OUT * Math.sin(a);
            return <rect key={i} x={x} y={y - 11} width={len} height={22} fill="none" stroke={ink} strokeWidth={2.4}
              transform={`rotate(${(a * 180) / Math.PI} ${x} ${y})`} opacity={k ? 1 : 0} />;
          })}
        </g>
        <rect width="1080" height="1920" fill="url(#vig)" />
      </svg>
      <div style={{ position: 'absolute', left: 0, right: 0, top: 300, textAlign: 'center', fontFamily: SANS, fontWeight: 900, fontSize: 120,
        color: '#3a2d22', opacity: year, transform: `translateY(${(1 - year) * 18}px)`, letterSpacing: 4 }}>2011</div>
    </AbsoluteFill>
  );
};

// ---------- 3. Посадочный талон: печатается и рвётся ----------
const PASS_W = 640, PASS_H = 900, PASS_X = (1080 - 640) / 2, SLOT_Y = 406;
const ZIG = Array.from({ length: 19 }).map((_, i) => [50 + (i % 2 ? 2.2 : -2.2) + (rnd(i + 5) - 0.5) * 2.6, (i / 18) * 100]);

const PassFace: React.FC = () => (
  <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(#f3eddf,#ebe3d1)', borderRadius: 10, overflow: 'hidden', fontFamily: SANS }}>
    <div style={{ height: 104, background: '#2f4a7a', color: '#f3eddf', fontWeight: 900, fontSize: 46, letterSpacing: 7, lineHeight: '104px', paddingLeft: 40 }}>ՆՍՏԵԼԱՏՈՄՍ</div>
    {[['ՈՐՏԵՂԻՑ', 'ԵՐԵՎԱՆ · ԶՎԱՐԹՆՈՑ'], ['ՈՒՐ', '— — —'], ['ՉՎԵՐԹ', '—'], ['ՆՍՏԱՏԵՂ', '—']].map(([k, v], i) => (
      <div key={i} style={{ marginLeft: 40, marginTop: i ? 34 : 44 }}>
        <div style={{ fontWeight: 700, fontSize: 26, letterSpacing: 4, color: '#7a6f5d' }}>{k}</div>
        <div style={{ fontWeight: 700, fontSize: i ? 54 : 44, letterSpacing: 3, color: '#2b2a5e', marginTop: 4 }}>{v}</div>
      </div>
    ))}
    <div style={{ position: 'absolute', left: 40, right: 40, bottom: 48, height: 96, display: 'flex', gap: 3 }}>
      {Array.from({ length: 60 }).map((_, i) => <div key={i} style={{ width: 2 + Math.floor(rnd(i * 3.3) * 5), height: '100%', background: '#2a2622', opacity: rnd(i * 1.7) > 0.25 ? 1 : 0 }} />)}
    </div>
    {/* точки матричного принтера — бумага с еле видной перфорацией по краю */}
    {Array.from({ length: 31 }).map((_, i) => <div key={i} style={{ position: 'absolute', left: 10, top: 110 + i * 25, width: 8, height: 8, borderRadius: 4, background: '#d9cfba' }} />)}
    {Array.from({ length: 31 }).map((_, i) => <div key={'r' + i} style={{ position: 'absolute', right: 10, top: 110 + i * 25, width: 8, height: 8, borderRadius: 4, background: '#d9cfba' }} />)}
  </div>
);

export const ZvartnotsBoardingPass: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const p0 = Number(P.printFrom ?? 0.25), p1 = Number(P.printTo ?? 2.1), tear = Number(P.tearAt ?? 2.7);
  // бумага идёт рывками, как у матричного принтера: строка — пауза — строка
  const raw = clamp01((t - p0) / (p1 - p0));
  const steps = 14;
  const jerky = (Math.floor(raw * steps) + ease((raw * steps) % 1)) / steps;
  const out = PASS_H * Math.min(1, jerky);
  const k = ease(clamp01((t - tear) / 0.55));
  const fall = clamp01((t - tear - 0.35) / 1.4);
  const dim = 1 - 0.35 * ease(clamp01((t - tear - 0.4) / 1.2));
  const led = Math.floor(t * 6) % 2 && t < p1 ? 1 : 0.25;
  if (!ok) return <AbsoluteFill style={{ background: '#17130f' }} />;
  const half = (left: boolean) => {
    const poly = left ? [[0, 0], ...ZIG.map(([x, y]) => [x, y]), [0, 100]] : [[100, 0], ...ZIG.map(([x, y]) => [x, y]), [100, 100]];
    const dx = (left ? -1 : 1) * (70 * k + 40 * fall), rot = (left ? -1 : 1) * (5 * k + 6 * fall), dy = 120 * fall * fall;
    return (
      <div style={{ position: 'absolute', inset: 0, clipPath: `polygon(${poly.map(([x, y]) => `${x}% ${y}%`).join(',')})`,
        transform: `translate(${dx}px, ${dy}px) rotate(${rot}deg)`, transformOrigin: left ? '20% 10%' : '80% 10%', filter: `drop-shadow(0 18px 24px rgba(0,0,0,${0.45 * k}))` }}>
        <PassFace />
      </div>
    );
  };
  return (
    <AbsoluteFill style={{ background: 'radial-gradient(ellipse at 50% 25%, #3b2d20 0%, #17130f 60%, #0c0a08 100%)', overflow: 'hidden', filter: `brightness(${dim})` }}>
      {/* талон под щелью: виден только вышедший кусок */}
      <div style={{ position: 'absolute', left: 0, right: 0, top: SLOT_Y, height: 1920 - SLOT_Y, overflow: k > 0 ? 'visible' : 'hidden' }}>
        <div style={{ position: 'absolute', left: PASS_X, top: out - PASS_H, width: PASS_W, height: PASS_H, filter: 'drop-shadow(0 20px 30px rgba(0,0,0,0.5))' }}>
          {k > 0 ? <>{half(true)}{half(false)}</> : <PassFace />}
        </div>
      </div>
      {/* принтер */}
      <div style={{ position: 'absolute', left: 160, top: 320, width: 760, height: 96, borderRadius: 16, background: 'linear-gradient(#3a3631,#24211e)',
        boxShadow: '0 16px 40px rgba(0,0,0,0.6), inset 0 2px 0 rgba(255,255,255,0.08)' }} />
      <div style={{ position: 'absolute', left: PASS_X - 20, top: SLOT_Y - 8, width: PASS_W + 40, height: 10, borderRadius: 5, background: '#050505' }} />
      <div style={{ position: 'absolute', left: 866, top: 352, width: 14, height: 14, borderRadius: 7, background: `rgba(120,230,140,${led})`, boxShadow: `0 0 12px rgba(120,230,140,${led * 0.8})` }} />
    </AbsoluteFill>
  );
};
