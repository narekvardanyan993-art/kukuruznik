// Номера ролика r28 «Улица Арами» (серия «Ինչը կքանդեն հաջորդը» №3; сценарий Duet, content/scripts/duet/arami.md).
// Только моушн-графика кодом (CLAUDE.md §4, исключение для роликов): условная груда туфовых блоков в поле (не камни конкретного
// дома — какие именно камни лежат в Дзорахбюре, не подтверждено; «պայմանական պատկեր» в кадре), план квартала значками-участками,
// синяя табличка улицы, частицы пыли, текст. Дома и улицу показывают фото между номерами. Реестр — content/remotion/setpieces.json.
// Крючок «конец в начале»: камни за городом → чем они были; конец — рифма: та же груда, на неё падает табличка «Արամի փող.».
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { SPProps, useSPFonts, rnd, clamp01, ease, lerp } from './common';

const SANS = '"Chka Sans", "Noto Sans Armenian", "Helvetica Neue", Arial, sans-serif';
const GOLD = '#e7bf78', CREAM = '#f3ead9';
const TUFF = ['#3d3735', '#4a413d', '#2f2a29', '#7d5549', '#8c6153', '#6b4a40', '#55504b'];   // чёрный и розовый туф

const Text: React.FC<{ text: string; y: number; size: number; a: number; color?: string; weight?: number; spacing?: number; x?: number; w?: number; align?: 'center' | 'left' }> =
  ({ text, y, size, a, color = CREAM, weight = 700, spacing = 0, x = 110, w = 860, align = 'center' }) => (
    <div style={{ position: 'absolute', left: x, width: w, top: y, textAlign: align, fontFamily: SANS, fontWeight: weight, fontSize: size, lineHeight: 1.12,
      letterSpacing: spacing, color, opacity: a, transform: `translateY(${(1 - a) * 12}px)`, textShadow: '0 3px 16px rgba(0,0,0,0.75)' }}>{text}</div>
  );

// ---------- поле за городом и груда блоков (общие для первого и последнего номера — рифма начала и конца) ----------
const HORIZON = 1150;
type Block = { x: number; y: number; w: number; h: number; r: number; c: string; id: number };
const PILE: Block[] = (() => {
  const out: Block[] = [];
  // неровная груда: нижние ряды шире, верх съехал вправо; спереди — несколько блоков лежат отдельно, наискось
  const rows: [number, number, number][] = [[7, 1600, 0], [7, 1512, 14], [6, 1428, -8], [5, 1348, 26], [4, 1272, 40], [2, 1200, 70]];
  let id = 0;
  rows.forEach(([n, y, sh]) => {
    const step = 152;
    for (let k = 0; k < n; k++) {
      const w = 138 + rnd(id * 3.1) * 62, h = 74 + rnd(id * 5.7) * 26;
      const x = 540 - ((n - 1) * step) / 2 + k * step + sh + (rnd(id * 9.3) - 0.5) * 34;
      out.push({ x, y: y - (rnd(id * 2.2) - 0.5) * 16, w, h, r: (rnd(id * 4.4) - 0.5) * 14, c: TUFF[Math.floor(rnd(id * 7.7) * TUFF.length)], id });
      id++;
    }
  });
  [[150, 1690, 24], [330, 1712, -11], [800, 1700, 17], [960, 1668, -28]].forEach(([x, y, r]) => {
    out.push({ x, y, w: 150 + rnd(id) * 40, h: 80, r, c: TUFF[Math.floor(rnd(id * 7.7) * TUFF.length)], id });
    id++;
  });
  return out;
})();
const CRUMBLE_ID = 27;   // блок, который крошится в первом номере (в последнем его уже нет)

const Stone: React.FC<{ b: Block; cut?: number }> = ({ b, cut = 1 }) => (
  <g transform={`translate(${b.x},${b.y}) rotate(${b.r})`}>
    <clipPath id={`c${b.id}`}><rect x={-b.w / 2} y={-b.h / 2} width={b.w * cut} height={b.h} /></clipPath>
    <g clipPath={`url(#c${b.id})`}>
      <rect x={-b.w / 2} y={-b.h / 2} width={b.w} height={b.h} rx={5} fill={b.c} />
      <rect x={-b.w / 2} y={-b.h / 2} width={b.w} height={9} fill="rgba(255,235,210,0.10)" />
      <rect x={-b.w / 2} y={b.h / 2 - 12} width={b.w} height={12} fill="rgba(0,0,0,0.28)" />
      {/* следы резца и поры туфа */}
      {Array.from({ length: 7 }, (_, k) => {
        const yy = -b.h / 2 + 12 + k * ((b.h - 24) / 6);
        return <line key={k} x1={-b.w / 2 + 8 + rnd(b.id + k) * 14} y1={yy} x2={b.w / 2 - 8 - rnd(b.id * 2 + k) * 20} y2={yy + (rnd(k + b.id) - 0.5) * 4}
          stroke="rgba(0,0,0,0.22)" strokeWidth={1.4} />;
      })}
      {Array.from({ length: 9 }, (_, k) => (
        <circle key={'p' + k} cx={-b.w / 2 + rnd(b.id * 11 + k) * b.w} cy={-b.h / 2 + rnd(b.id * 13 + k) * b.h} r={1.5 + rnd(k * 3 + b.id) * 2.2} fill="rgba(0,0,0,0.3)" />
      ))}
    </g>
    <rect x={-b.w / 2} y={-b.h / 2} width={b.w * cut} height={b.h} rx={5} fill="none" stroke="rgba(0,0,0,0.45)" strokeWidth={2} />
  </g>
);

const Field: React.FC<{ dusk: number }> = ({ dusk }) => (
  <>
    <div style={{ position: 'absolute', inset: 0, background: `linear-gradient(180deg, ${dusk > 0.5 ? '#1a1d2b' : '#2a2c3a'} 0%, ${dusk > 0.5 ? '#4b3a3f' : '#6e5a55'} 48%, #a7826a ${HORIZON / 19.2}%, #3b3028 ${HORIZON / 19.2 + 0.2}%, #1c1612 100%)` }} />
    <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
      {/* дальние холмы */}
      <path d={`M0 ${HORIZON} C 180 ${HORIZON - 60}, 330 ${HORIZON - 20}, 520 ${HORIZON - 70} S 880 ${HORIZON - 30}, 1080 ${HORIZON - 64} L1080 ${HORIZON} Z`} fill="rgba(40,32,34,0.55)" />
      {/* сухая трава */}
      {Array.from({ length: 70 }, (_, k) => {
        const x = rnd(k * 1.7) * 1080, y = HORIZON + 30 + rnd(k * 2.9) * 740, h = 10 + rnd(k * 4.1) * 26;
        return <line key={k} x1={x} y1={y} x2={x + (rnd(k) - 0.5) * 10} y2={y - h} stroke="rgba(190,160,110,0.22)" strokeWidth={2} />;
      })}
    </svg>
  </>
);

const Dust: React.FC<{ t: number; at: number; x: number; y: number; n?: number; spread?: number }> = ({ t, at, x, y, n = 22, spread = 160 }) => {
  if (t < at) return null;
  const q = t - at;
  return (
    <g>
      {Array.from({ length: n }, (_, k) => {
        const a = Math.PI + rnd(k * 3.3) * Math.PI, v = 60 + rnd(k * 5.1) * spread;
        const life = 0.9 + rnd(k) * 0.8;
        if (q > life) return null;
        const p = q / life;
        return <circle key={k} cx={x + Math.cos(a) * v * p} cy={y + Math.sin(a) * v * p * 0.5 - 30 * p} r={6 + 18 * p} fill="rgba(200,175,145,1)" opacity={0.28 * (1 - p)} />;
      })}
    </g>
  );
};

// ---------- 1. «Камни за городом»: груда старых туфовых блоков в поле; один блок крошится; пометка «со слов застройщика» ----------
export const AramiStones: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const crumbleAt = Number(P.crumbleAt ?? 2.4);
  const homeAt = Number(P.homeAt ?? 99);
  const pan = lerp(t, 0, T, 34, -34), zoom = lerp(t, 0, T, 1.0, 1.07);
  const shake = t > crumbleAt - 0.35 && t < crumbleAt ? Math.sin(t * 90) * 3 : 0;
  const cb = PILE.find((b) => b.id === CRUMBLE_ID)!;
  const cut = 1 - 0.55 * ease((t - crumbleAt) / 0.5);
  if (!ok) return <AbsoluteFill style={{ background: '#1c1612' }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#1c1612' }}>
      <div style={{ position: 'absolute', inset: 0, transform: `translateX(${pan}px) scale(${zoom})`, transformOrigin: '540px 1400px' }}>
        <Field dusk={0} />
        <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
          <ellipse cx={540} cy={1610} rx={560} ry={60} fill="rgba(0,0,0,0.4)" />
          {PILE.map((b) => (b.id === CRUMBLE_ID ? null : <Stone key={b.id} b={b} />))}
          <g transform={`translate(${shake},0)`}><Stone b={cb} cut={cut} /></g>
          {/* крошки: правая часть блока осыпается вниз по груде */}
          {t >= crumbleAt && Array.from({ length: 34 }, (_, k) => {
            const q = t - crumbleAt - rnd(k * 2.7) * 0.35;
            if (q < 0) return null;
            const x0 = cb.x + cb.w * (-0.05 + rnd(k * 1.9) * 0.55), y0 = cb.y + (rnd(k * 6.1) - 0.5) * cb.h;
            const vx = (rnd(k * 8.3) - 0.3) * 120, g = 900;
            const y = Math.min(1610, y0 + 40 * q + 0.5 * g * q * q);
            const s = 4 + rnd(k * 4.7) * 11;
            return <rect key={k} x={x0 + vx * q} y={y} width={s} height={s * 0.8} transform={`rotate(${q * 300 * (rnd(k) - 0.5)} ${x0 + vx * q} ${y})`}
              fill={cb.c} opacity={clamp01(1.6 - q)} />;
          })}
          <Dust t={t} at={crumbleAt + 0.05} x={cb.x + cb.w * 0.2} y={cb.y} />
          {/* «чем они были»: тонкие золотые нити от камней вверх, к строке */}
          {t >= homeAt && [3, 9, 15, 21, 26].map((id, k) => {
            const b = PILE[id];
            const p = ease((t - homeAt - k * 0.06) / 0.6);
            return <line key={id} x1={b.x} y1={b.y - b.h / 2} x2={b.x + (540 - b.x) * p} y2={b.y - b.h / 2 + (700 - b.y + b.h / 2) * p}
              stroke={GOLD} strokeWidth={2.4} opacity={0.85} />;
          })}
        </svg>
      </div>
      <Text text="Ձորաղբյուր" y={300} size={104} a={lerp(t, 0, 0.3, 0.6, 1)} weight={900} spacing={2} />
      <Text text="կառուցապատողի խոսքով" y={424} size={42} a={lerp(t, 0.35, 0.7, 0, 1)} color={GOLD} weight={500} />
      <Text text="Մի մասը փշրվում է" y={520} size={52} a={lerp(t, crumbleAt + 0.15, crumbleAt + 0.45, 0, 1) * (t >= homeAt ? clamp01(1 - (t - homeAt) / 0.25) : 1)} weight={700} />
      <Text text="Երևանի կենտրոնի տներ էին" y={620} size={54} a={lerp(t, homeAt + 0.3, homeAt + 0.6, 0, 1)} color={GOLD} weight={700} />
      <Text text="պայմանական պատկեր" y={1030} size={28} a={0.7} x={110} w={520} align="left" weight={500} color="rgba(243,234,217,0.8)" />
    </AbsoluteFill>
  );
};

// ---------- 2. «Квартал по слоям»: план сверху, 21 участок-памятник; 14 отрываются и улетают за кадр, остаются пунктирные пустые места ----------
const LOTS: { x: number; y: number; w: number; h: number }[] = (() => {
  const out: { x: number; y: number; w: number; h: number }[] = [];
  const cols = [190, 330, 470, 610, 750, 890];
  for (let r = 0; r < 4; r++)
    for (let c = 0; c < 6; c++) {
      if (out.length >= 21) break;
      if ((r === 1 && c === 2) || (r === 2 && c === 4) || (r === 3 && c === 0)) continue;   // дворы и проходы
      out.push({ x: cols[c] + (rnd(r * 7 + c) - 0.5) * 18, y: 880 + r * 150 + (rnd(r * 3 + c * 5) - 0.5) * 16, w: 96 + rnd(r + c * 2) * 26, h: 92 + rnd(r * 5 + c) * 22 });
    }
  return out.slice(0, 21);
})();
// какие 14 улетают и в каком порядке (остаются 7 — по словам автора проекта: 7 на месте, 14 перенесены)
const FLY = [3, 11, 7, 16, 0, 19, 9, 14, 5, 20, 12, 1, 17, 8];

export const AramiQuarter: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const liftFrom = Number(P.liftFrom ?? 1.2), liftStep = Number(P.liftStep ?? 0.16);
  const draw = ease(t / 0.8);
  const gone = FLY.filter((_, k) => t >= liftFrom + k * liftStep + 0.35).length;
  const done = t >= liftFrom + (FLY.length - 1) * liftStep + 0.6;
  if (!ok) return <AbsoluteFill style={{ background: '#1b1915' }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: 'radial-gradient(ellipse at 50% 55%, #2c2822 0%, #1b1915 60%, #0e0c0a 100%)' }}>
      <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
        {/* улицы квартала — условно */}
        <rect x={110} y={790} width={860} height={640} rx={8} fill="none" stroke="rgba(243,234,217,0.55)" strokeWidth={3} pathLength={1} strokeDasharray={`${draw} 1`} />
        <rect x={70} y={750} width={940} height={720} rx={14} fill="none" stroke="rgba(243,234,217,0.18)" strokeWidth={2} strokeDasharray="10 12" opacity={draw} />
        {LOTS.map((L, i) => {
          const k = FLY.indexOf(i);
          const t0 = k >= 0 ? liftFrom + k * liftStep : 1e9;
          const up = ease((t - t0) / 0.3);                 // отрыв: тень растёт, участок приподнимается
          const fly = ease((t - t0 - 0.25) / 0.55);        // улетает вверх и вправо за кадр
          const x = L.x + fly * (700 + rnd(i) * 300), y = L.y - up * 26 - fly * (900 + rnd(i * 3) * 400);
          const rot = fly * (rnd(i * 5) - 0.3) * 50;
          const appear = ease((t - 0.25 - i * 0.025) / 0.35);
          return (
            <g key={i}>
              {/* место, где стоял дом: пунктир остаётся */}
              {k >= 0 && t > t0 && <rect x={L.x - L.w / 2} y={L.y - L.h / 2} width={L.w} height={L.h} rx={4} fill="none" stroke="rgba(231,191,120,0.6)" strokeWidth={2} strokeDasharray="6 7" />}
              <g transform={`translate(${x},${y}) rotate(${rot}) scale(${appear * (1 + up * 0.12)})`} opacity={1 - clamp01((fly - 0.75) / 0.25)}>
                <rect x={-L.w / 2 + up * 10} y={-L.h / 2 + up * 22} width={L.w} height={L.h} rx={4} fill="rgba(0,0,0,0.45)" />
                <rect x={-L.w / 2} y={-L.h / 2} width={L.w} height={L.h} rx={4} fill={TUFF[i % TUFF.length]} stroke="rgba(243,234,217,0.7)" strokeWidth={2} />
                {/* штриховка крыши-участка */}
                {Array.from({ length: 5 }, (_, s) => (
                  <line key={s} x1={-L.w / 2 + 8} y1={-L.h / 2 + 12 + s * ((L.h - 24) / 4)} x2={L.w / 2 - 8} y2={-L.h / 2 + 12 + s * ((L.h - 24) / 4)} stroke="rgba(243,234,217,0.16)" strokeWidth={2} />
                ))}
              </g>
            </g>
          );
        })}
      </svg>
      <Text text="«Հին Երևան» · 2005" y={300} size={64} a={lerp(t, 0, 0.3, 0.4, 1)} weight={900} />
      <Text text={`${21 - gone}`} y={400} size={150} a={lerp(t, 0.3, 0.6, 0, 1)} color={GOLD} weight={900} />
      <Text text={done ? 'մնաց տեղում' : 'հուշարձան տուն'} y={575} size={46} a={lerp(t, 0.5, 0.8, 0, 1)} weight={500} />
      <Text text="նախագծի հեղինակի խոսքով" y={1398} size={30} a={lerp(t, 0.8, 1.1, 0, 0.75)} weight={500} x={110} w={600} align="left" />
    </AbsoluteFill>
  );
};

// ---------- 3. «Табличка на камнях»: та же груда (уже без раскрошенного блока), сумерки; синяя табличка улицы падает на неё ----------
const Sign: React.FC = () => (
  <g>
    <rect x={-230} y={-62} width={460} height={124} rx={10} fill="#1f4fa8" stroke="#f4f6fb" strokeWidth={7} />
    <text x={-30} y={18} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={62} fill="#f4f6fb" letterSpacing={3}>ԱՐԱՄԻ</text>
    <text x={150} y={16} textAnchor="middle" fontFamily={SANS} fontWeight={500} fontSize={34} fill="#f4f6fb">փող.</text>
  </g>
);

export const AramiSignDrop: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const dropAt = Number(P.dropAt ?? 1.0), textAt = Number(P.textAt ?? 1.6);
  const rest = { x: 610, y: 1128, r: -7 };
  // падение: сверху за кадром → удар о груду, маленький отскок, качнулась и легла
  const fall = clamp01((t - (dropAt - 0.55)) / 0.55);
  const yFall = -200 + (rest.y + 200) * fall * fall;
  const after = Math.max(0, t - dropAt);
  const bounce = t >= dropAt ? Math.abs(Math.sin(after * 11)) * 30 * Math.exp(-after * 7) : 0;
  const rot = t < dropAt ? 18 - 14 * fall : rest.r + Math.sin(after * 9) * 6 * Math.exp(-after * 5);
  const y = t < dropAt ? yFall : rest.y - bounce;
  const zoom = lerp(t, 0, T, 1.04, 1.0);
  if (!ok) return <AbsoluteFill style={{ background: '#1c1612' }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#1c1612' }}>
      <div style={{ position: 'absolute', inset: 0, transform: `scale(${zoom})`, transformOrigin: '540px 1400px' }}>
        <Field dusk={1} />
        <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
          <ellipse cx={540} cy={1610} rx={560} ry={60} fill="rgba(0,0,0,0.45)" />
          {PILE.map((b) => (b.id === CRUMBLE_ID ? <Stone key={b.id} b={b} cut={0.45} /> : <Stone key={b.id} b={b} />))}
          <g transform={`translate(${rest.x},${y}) rotate(${rot})`} opacity={t < dropAt - 0.55 ? 0 : 1}><Sign /></g>
          <Dust t={t} at={dropAt} x={rest.x} y={rest.y + 60} n={30} spread={260} />
        </svg>
        <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(180deg, rgba(10,8,12,0.35) 0%, rgba(0,0,0,0) 40%)' }} />
      </div>
      <Text text="Քարերը սպասում են" y={320} size={70} a={lerp(t, textAt, textAt + 0.35, 0, 1)} weight={900} />
      <Text text="Ձորաղբյուր" y={440} size={44} a={lerp(t, textAt + 0.25, textAt + 0.55, 0, 1)} color={GOLD} weight={500} />
      <Text text="chka.am" y={540} size={46} a={lerp(t, textAt + 0.6, textAt + 0.9, 0, 1)} weight={700} spacing={2} />
    </AbsoluteFill>
  );
};
