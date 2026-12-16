// hero-icons (Нарек 17.12 02:28 на «Крытый рынок»: «иконки вставленные, а не анимированные; древние; очень маленькие;
// моушн-графики не заметно»). HeroIcon — иконка-герой кадра, а не значок:
//   • размер 25–40 % ширины кадра (size — сторона сетки 24; 270–430 px на кадре 1080);
//   • рисуется линией (stroke-draw по путям Lucide ISC / Tabler MIT, pathLength = 1);
//   • пружина с перелётом (remotion spring, damping < 12);
//   • вторичное движение со своим характером у каждого смысла: семья кивает по очереди, из дома идёт дымок и светится дверь,
//     крюк крана качается маятником, вопрос «думает» и шлёт волны, песочные часы переворачиваются и сыплют песок,
//     сердце бьётся, трескается и распадается на половины с осколками;
//   • уход — не исчезновение: линии втягиваются, иконка скручивается в акцентную точку, из этой точки рождается следующая.
// 4 стиля: A «Перо» (рисуется штрихом), B «Пружина» (диск + всплеск), C «Двухтон» (смещённая печать + заливка-волна),
//          D «Сборка» (части вылетают из точки и встают на место).
// Всё по кадру (useCurrentFrame), без времени браузера — детерминированно для Remotion. В ролики пока не встроено (выбор Нарека).
import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';

export type HeroStyle = 'A' | 'B' | 'C' | 'D';
export type HeroId = 'family' | 'house' | 'build' | 'question' | 'time' | 'loss';

export const HERO_STYLES: Record<HeroStyle, { name: string; ru: string }> = {
  A: { name: 'Перо', ru: 'рисуется линией, «тук» пружиной' },
  B: { name: 'Пружина', ru: 'диск с перелётом и всплеском' },
  C: { name: 'Двухтон', ru: 'смещённая печать + заливка' },
  D: { name: 'Сборка', ru: 'части вылетают из точки' },
};

type Part = { d?: string; c?: [number, number, number]; g: string; fill?: boolean; late?: boolean };
type Def = { ru: string; src: string; parts: Part[] };

// Пути — дословно из lucide-static@1.93.0 (ISC) и @tabler/icons@3.59.0 (MIT, кран). g — группа для вторичного движения.
export const HERO_ICONS: Record<HeroId, Def> = {
  family: { ru: 'семья', src: 'Lucide users', parts: [
    { c: [9, 7, 4], g: 'a', fill: true },
    { d: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2', g: 'a' },
    { d: 'M16 3.128a4 4 0 0 1 0 7.744', g: 'b' },
    { d: 'M22 21v-2a4 4 0 0 0-3-3.87', g: 'b' },
  ] },
  house: { ru: 'дом', src: 'Lucide house', parts: [
    { d: 'M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z', g: 'walls', fill: true },
    { d: 'M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8', g: 'door' },
  ] },
  build: { ru: 'стройка', src: 'Tabler crane', parts: [
    { d: 'M6 21h6', g: 'base' },
    { d: 'M9 21v-18l-6 6h18', g: 'mast' },
    { d: 'M9 3l10 6', g: 'mast' },
    { d: 'M17 9v4a2 2 0 1 1 -2 2', g: 'hook' },
  ] },
  question: { ru: 'вопрос', src: 'Lucide circle-question-mark', parts: [
    { c: [12, 12, 10], g: 'ring', fill: true },
    { d: 'M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5', g: 'mark' },
    { d: 'M12 17h.01', g: 'dot' },
  ] },
  time: { ru: 'время', src: 'Lucide hourglass', parts: [
    { d: 'M5 2h14', g: 'glass' },
    { d: 'M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2', g: 'glass', fill: true },
    { d: 'M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22', g: 'glass', fill: true },
    { d: 'M5 22h14', g: 'glass' },
  ] },
  loss: { ru: 'потеря', src: 'Lucide heart-crack', parts: [
    { d: 'M13.508 20.313a2 2 0 0 1-3 .019L5 15c-1.5-1.5-3-3.2-3-5.5a5.5 5.5 0 0 1 9.591-3.677.6.6 0 0 0 .818.001A5.5 5.5 0 0 1 22 9.5c0 2.29-1.5 4-3 5.5z', g: 'heart', fill: true },
    { d: 'M12.409 5.824c-.702.792-1.15 1.496-1.415 2.166l2.153 2.156a.5.5 0 0 1 0 .707l-2.293 2.293a.5.5 0 0 0 0 .707L12 15', g: 'heart', late: true },
  ] },
};
export const HERO_ORDER: HeroId[] = ['family', 'house', 'build', 'question', 'time', 'loss'];

// ---------- математика ----------
const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const ramp = (t: number, a: number, d: number) => clamp((t - a) / d);
const easeOut = (x: number) => 1 - Math.pow(1 - x, 3);
const easeInOut = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const rnd = (i: number) => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const sp = (t: number, fps: number, damping = 9, stiffness = 170, mass = 0.8) =>
  t <= 0 ? 0 : spring({ frame: t * fps, fps, config: { damping, stiffness, mass } });

export const EXIT_DUR = 0.38;   // уход: втянуться в точку
const SEED_R = 1.5;             // точка-семя (единицы сетки 24) — общая у ухода и следующего входа

type Props = {
  id: HeroId; look: HeroStyle;
  x: number; y: number; size: number;          // центр и сторона сетки 24, px
  at?: number;                                 // секунда входа
  exitAt?: number;                             // секунда начала ухода (от at); нет — не уходит
  time?: number;                               // локальное время вместо кадра (для листа)
  ink?: string; accent?: string; ground?: string;  // линия, акцент (один на ролик, С38), цвет под иконкой (для «дырки» в диске)
  seed?: boolean;                              // вход начинается из точки-семени прошлой иконки
};

export const HeroIcon: React.FC<Props> = ({ id, look, x, y, size, at = 0, exitAt, time, ink = '#1E1B18', accent = '#C4583F', ground = '#EFEAE1', seed = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = time !== undefined ? time : frame / fps - at;
  if (t < 0) return null;
  const def = HERO_ICONS[id];
  const te = exitAt !== undefined ? t - exitAt : -1;            // время ухода
  const ex = te > 0 ? easeInOut(ramp(te, 0, EXIT_DUR)) : 0;      // 0 → 1: втягивание
  const gone = te >= EXIT_DUR;
  if (gone) return null;                                         // дальше точку-семя держит следующая иконка (seed)
  const S = size / 24;                                           // px на единицу сетки
  const box = size * 1.75;                                       // поле под перелёт и частицы
  const vb = `${12 - 21} ${12 - 21} 42 42`;
  const sw = look === 'B' ? 1.7 : 1.55;

  // --- вход: общие величины ---
  const N = def.parts.length;
  const stag = look === 'A' ? 0.16 : look === 'D' ? 0.09 : 0.07;
  const drawDur = look === 'A' ? 0.5 : 0.32;
  const start = look === 'B' ? 0.16 : look === 'C' ? 0.05 : 0.08;
  const drawEnd = start + (N - 1) * stag + drawDur;
  const thunk = sp(t - drawEnd + 0.12, fps, 7, 210, 0.7);       // «тук» после последнего штриха
  const pop = sp(t, fps, 11, 170, 0.9);                           // B: диск (перелёт ≈ 10 %)
  let gScale = 1, gRot = 0;
  if (look === 'A') gScale = 0.9 + 0.1 * thunk;
  if (look === 'B') gScale = 0.7 + 0.3 * sp(t - 0.08, fps, 9, 200, 0.8);
  if (look === 'C') gScale = 0.82 + 0.18 * sp(t, fps, 9, 160, 0.9);
  if (look === 'D') gScale = 1;
  gScale *= 1 - 0.78 * ex;
  gRot = -110 * ex;
  const settle = clamp((t - drawEnd) / 0.25);                     // вторичное движение плавно включается после входа
  const T2 = Math.max(0, t - drawEnd);                            // время вторичного движения
  const amp = settle * (1 - ex);

  // --- вторичное движение по смыслу (трансформ групп + частицы) ---
  const pc = look === 'B' ? ink : accent;                        // B: линии вырезаны в диске, частицы — цветом линии (видны и на диске, и на фоне)
  const G: Record<string, string> = {};
  const parts2: React.ReactNode[] = [];
  let heartSplit = 0, crackK = 1, beat = 1, flip = 0, doorGlow = 0;
  if (id === 'family') {
    const ba = Math.abs(Math.sin(T2 * Math.PI * 1.6)) * -0.9 * amp;
    const bb = Math.abs(Math.sin(T2 * Math.PI * 1.6 + 1.3)) * -0.9 * amp;
    G.a = `translate(0 ${ba}) rotate(${Math.sin(T2 * 3) * 3 * amp} 9 14)`;
    G.b = `translate(0 ${bb}) rotate(${Math.sin(T2 * 3 + 1.2) * 4 * amp} 18 14)`;
    for (let i = 0; i < 4; i++) {                                 // тепло: искры поднимаются между головами
      const ph = ((T2 * 0.7 + i / 4) % 1);
      if (T2 <= 0) break;
      parts2.push(<circle key={`f${i}`} cx={13.2 + Math.sin(ph * 6 + i) * 1.2} cy={6 - ph * 8} r={0.55 * (1 - ph)} fill={pc} opacity={amp * (1 - ph)} />);
    }
  }
  if (id === 'house') {
    doorGlow = amp * (0.55 + 0.45 * Math.sin(T2 * 5.2) * Math.sin(T2 * 2.3));
    G.walls = `translate(0 ${(1 - sp(T2, fps, 6, 260, 0.6)) * 0.6 * settle}) `;
    G.door = G.walls;
    for (let i = 0; i < 5; i++) {                                 // дымок с крыши
      const ph = ((T2 * 0.55 + i / 5) % 1);
      if (T2 <= 0) break;
      parts2.push(<circle key={`s${i}`} cx={17 + Math.sin(ph * 5 + i) * 1.4 + ph * 2.5} cy={4.6 - ph * 9} r={0.5 + ph * 1.6} fill="none" stroke={pc} strokeWidth={0.45}
        opacity={amp * 0.8 * (1 - ph) * ramp(ph, 0, 0.1)} />);
    }
  }
  if (id === 'build') {
    const swing = Math.sin(T2 * 3.1) * 16 * amp + (1 - settle) * 0;
    G.hook = `rotate(${swing} 17 9)`;
    G.mast = `rotate(${Math.sin(T2 * 1.55) * 1.6 * amp} 9 21)`;
    G.hook = `${G.mast} ${G.hook}`;
    for (let i = 0; i < 6; i++) {                                 // пыль у основания
      const ph = ((T2 * 0.8 + i / 6) % 1);
      if (T2 <= 0) break;
      const dir = i % 2 ? 1 : -1;
      parts2.push(<circle key={`d${i}`} cx={9 + dir * (1 + ph * 5)} cy={21.2 - Math.sin(ph * Math.PI) * 1.6} r={0.35 * (1 - ph) + 0.1} fill={pc} opacity={amp * 0.8 * (1 - ph)} />);
    }
  }
  if (id === 'question') {
    const think = Math.sin(T2 * 2.4);
    G.mark = `rotate(${think * 13 * amp} 12 13)`;
    G.dot = `translate(0 ${-Math.abs(Math.sin(T2 * 4.8)) * 1.4 * amp}) ${G.mark}`;
    for (let i = 0; i < 2; i++) {                                 // волны «зов»
      const ph = ((T2 * 0.6 + i / 2) % 1);
      if (T2 <= 0) break;
      parts2.push(<circle key={`w${i}`} cx={12} cy={12} r={10 + ph * 6} fill="none" stroke={pc} strokeWidth={0.6 * (1 - ph) + 0.1} opacity={amp * (1 - ph) * 0.9} />);
    }
  }
  if (id === 'time') {
    const fl = sp(T2 - 0.55, fps, 8, 140, 1.0);                   // переворот с перелётом
    const fl2 = sp(T2 - 2.4, fps, 8, 140, 1.0);
    flip = 180 * (fl + fl2) * (1 - ex);
    G.glass = `rotate(${flip} 12 12)`;
    for (let i = 0; i < 7; i++) {                                 // песок течёт через горло
      const ph = ((T2 * 1.3 + i / 7) % 1);
      if (T2 <= 0) break;
      const between = Math.abs(Math.sin((flip / 180) * Math.PI)) < 0.35;   // сыплется, когда часы стоят
      parts2.push(<circle key={`g${i}`} cx={12 + (rnd(i) - 0.5) * 0.5} cy={12.4 + ph * 7.5} r={0.42} fill={pc} opacity={between ? amp * (1 - ph * 0.6) : 0} />);
    }
    parts2.push(<path key="pile" d={`M${12 - 3.4 * settle} 21.2 Q12 ${21.2 - 2.6 * settle} ${12 + 3.4 * settle} 21.2Z`} fill={pc} opacity={amp * 0.85} />);
  }
  if (id === 'loss') {
    const b1 = Math.exp(-Math.pow((T2 - 0.15) / 0.07, 2)), b2 = Math.exp(-Math.pow((T2 - 0.42) / 0.07, 2));
    beat = 1 + 0.09 * (b1 + 0.7 * b2) * amp;
    crackK = look === 'A' || look === 'C' ? ramp(T2, 0.6, 0.35) : look === 'B' ? ramp(T2, 0.55, 0.2) : ramp(T2, 0.6, 0.25);
    heartSplit = sp(T2 - 1.05, fps, 10, 120, 1.0) * amp;
    for (let i = 0; i < 6; i++) {                                 // осколки падают из трещины
      const tt = T2 - 1.05 - i * 0.05;
      if (tt <= 0) continue;
      const gx = 12 + (rnd(i + 3) - 0.5) * 3, vx = (rnd(i + 9) - 0.5) * 6;
      parts2.push(<rect key={`k${i}`} x={gx + vx * tt - 0.35} y={10 + 7 * tt + 9 * tt * tt - 0.35} width={0.7} height={0.7} fill={pc}
        transform={`rotate(${tt * 400 * (i % 2 ? 1 : -1)} ${gx + vx * tt} ${10 + 7 * tt + 9 * tt * tt})`} opacity={amp * clamp(1 - tt / 1.4)} />);
    }
  }

  // --- одна часть: штрих + входной трансформ стиля ---
  const partK = (i: number, p: Part) => {
    if (p.late) return crackK;
    const a = start + i * stag;
    return look === 'D' ? 1 : easeOut(ramp(t, a, drawDur));
  };
  const partTf = (i: number) => {
    if (look !== 'D') return '';
    const k = sp(t - i * stag, fps, 10, 180, 0.8);                // D: из точки-семени на место (перелёт ≈ 12 %)
    const ang = (rnd(i + 1) - 0.5) * 140 * (1 - k);
    const s = k;
    return `translate(${12 * (1 - s)} ${12 * (1 - s)}) scale(${s}) rotate(${ang} 12 12)`;
  };
  const shape = (p: Part, extra: React.SVGProps<SVGPathElement>, key: string) =>
    p.c ? <circle key={key} cx={p.c[0]} cy={p.c[1]} r={p.c[2]} pathLength={1} {...(extra as any)} />
        : <path key={key} d={p.d} pathLength={1} {...extra} />;

  const lineLayer = (color: string, keyp: string, offset = 0, strokeW = sw) => def.parts.map((p, i) => {
    const k = partK(i, p);
    const keep = (1 - ex);
    const dash = Math.max(0, k * keep);
    const stroke: React.SVGProps<SVGPathElement> = {
      fill: 'none', stroke: color, strokeWidth: strokeW, strokeLinecap: 'round', strokeLinejoin: 'round',
      strokeDasharray: `${dash.toFixed(4)} 2`, strokeDashoffset: (-ex * k).toFixed(4),
      opacity: dash <= 0.001 ? 0 : 1,
    };
    const g = G[p.g] || '';
    return (
      <g key={`${keyp}${i}`} transform={`${offset ? `translate(${offset} ${offset}) ` : ''}${partTf(i)} ${g}`}>
        {shape(p, stroke, 's')}
      </g>
    );
  });

  // C: заливка-волна по замкнутым частям (поднимается снизу), смещённая печать
  const washK = look === 'C' ? easeInOut(ramp(t, drawEnd - 0.15, 0.55)) * (1 - ex) : look === 'A' ? 0 : 0;
  const misreg = look === 'C' ? 1.1 * (1 - sp(t - 0.1, fps, 7, 120, 1)) + 0.75 : 0;   // смещение второго цвета — сходится с перелётом
  const clipId = `hw-${id}-${look}-${Math.round(x)}-${Math.round(y)}`;
  const halfL = `hl-${clipId}`, halfR = `hr-${clipId}`;

  // B: диск-герой
  const discR = look === 'B' ? (seed && t < 0.2 ? SEED_R + (13.5 - SEED_R) * pop : 13.5 * pop) * (1 - ex) + ex * SEED_R : 0;
  const ringK = look === 'B' ? ramp(t, 0.2, 0.55) : 0;

  // всплеск частиц при «посадке» (A, B, D)
  const burst: React.ReactNode[] = [];
  const landAt = look === 'A' ? drawEnd - 0.1 : look === 'B' ? 0.22 : look === 'D' ? start + (N - 1) * stag + 0.18 : 99;
  const bt = t - landAt;
  if (bt > 0 && bt < 0.6 && ex === 0) {
    for (let i = 0; i < 10; i++) {
      const a = (i / 10) * Math.PI * 2 + 0.3;
      const r0 = look === 'B' ? 14.5 : 12.5, r = r0 + easeOut(bt / 0.6) * 5.5;
      burst.push(<line key={`b${i}`} x1={12 + Math.cos(a) * r} y1={12 + Math.sin(a) * r} x2={12 + Math.cos(a) * (r + 1.6 * (1 - bt / 0.6))} y2={12 + Math.sin(a) * (r + 1.6 * (1 - bt / 0.6))}
        stroke={accent} strokeWidth={0.7} strokeLinecap="round" opacity={1 - bt / 0.6} />);
    }
  }

  // точка-семя: вход из неё (seed) и уход в неё
  const seedIn = seed && t < 0.25 ? 1 - easeOut(ramp(t, 0, 0.25)) : 0;
  const seedOut = ex > 0 ? easeOut(ramp(te, EXIT_DUR * 0.35, EXIT_DUR * 0.65)) : 0;
  const seedR = SEED_R * Math.max(seedIn, gone ? 1 : seedOut);

  const lineColor = look === 'B' ? ground : ink;
  const heartTf = (side: number) => (id === 'loss' ? `translate(${side * 1.6 * heartSplit} ${0.8 * heartSplit}) rotate(${side * 9 * heartSplit} 12 21)` : '');
  const body = (color: string, keyp: string, off = 0) => (
    id === 'loss' && heartSplit > 0.001 ? (
      <>
        <g clipPath={`url(#${halfL})`} transform={heartTf(-1)}>{lineLayer(color, keyp + 'L', off)}</g>
        <g clipPath={`url(#${halfR})`} transform={heartTf(1)}>{lineLayer(color, keyp + 'R', off)}</g>
      </>
    ) : <>{lineLayer(color, keyp, off)}</>
  );

  return (
    <div style={{ position: 'absolute', left: x - box / 2, top: y - box / 2, width: box, height: box }} data-hero={id} data-look={look}>
      <svg width={box} height={box} viewBox={vb} style={{ overflow: 'visible' }}>
        <defs>
          <clipPath id={clipId}><rect x={-9} y={-9 + 42 * (1 - washK)} width={42} height={42} /></clipPath>
          <clipPath id={halfL}><polygon points="-9,-9 12.4,-9 12.409,5.824 10.994,7.99 13.147,10.146 10.854,12.439 12,15 12,33 -9,33" /></clipPath>
          <clipPath id={halfR}><polygon points="12.4,-9 33,-9 33,33 12,33 12,15 10.854,12.439 13.147,10.146 10.994,7.99 12.409,5.824" /></clipPath>
        </defs>
        {!gone ? (
          <g transform={`translate(12 12) rotate(${gRot}) scale(${gScale * beat}) translate(-12 -12)`}>
            {look === 'B' ? (
              <>
                <circle cx={12} cy={12} r={discR} fill={accent} />
                <circle cx={12} cy={12} r={discR + 1.2 + ringK * 4} fill="none" stroke={accent} strokeWidth={0.5} opacity={(1 - ringK) * (1 - ex)} />
              </>
            ) : null}
            {look === 'C' ? (
              <g clipPath={`url(#${clipId})`} opacity={0.38}>
                {def.parts.filter((p) => p.fill).map((p, i) => (
                  <g key={`w${i}`} transform={`${G[p.g] || ''}`}>
                    {p.c ? <circle cx={p.c[0]} cy={p.c[1]} r={p.c[2]} fill={accent} /> : <path d={p.d} fill={accent} />}
                  </g>
                ))}
              </g>
            ) : null}
            {look === 'C' ? body(accent, 'm', misreg) : null}
            {id === 'house' && doorGlow > 0 ? <rect x={10} y={13} width={4} height={7.6} rx={0.4} fill={look === 'B' ? ink : accent} opacity={doorGlow * (look === 'B' ? 0.9 : 0.75)} transform={G.door} /> : null}
            {body(lineColor, 'l')}
            {parts2}
          </g>
        ) : null}
        {burst}
        {seedR > 0.01 ? <circle cx={12} cy={12} r={seedR} fill={accent} /> : null}
      </svg>
    </div>
  );
};
