// Монтажёр, шаг 3 (Duet A, 19.12): остальные типы сцен грамматики — всё РИСУЕТСЯ на сцене (линии через evolvePath / roughjs,
// рисованное на двойках 12 поз/с, камера и фото — плавно). Времена событий — timing.mjs (sound/events.json + events_a.json),
// под слово голоса их двигает scene.at (storyboard.mjs). Ничего «под ролик» в коде: всё в board.json.
//   number  — ЧИСЛО: цифры крутятся и встают с ударом, вокруг рисуется круговая стрелка (spin: «вращался»), единица пишется.
//   wasis   — БЫЛО / СТАЛО: фото здания → линия от руки стирает его до бумаги → остаётся пунктирный «призрак» контура.
//   detail  — ДЕТАЛЬ КРУПНО: фото целиком сверху, лупа обводит деталь, круг-вставка с деталью вырастает вниз (апскейл ≤ ×2).
//   scheme  — СХЕМА: 2–3 блока от руки сверху вниз, стрелки между ними, блок можно зачеркнуть (cross).
//   type    — ТИПОГРАФИКА: 1–3 строки крупно, слово за словом по голосу, главное — акцентом и маркером.
//   grid    — СЕТКА: 3–4 карточки архива ложатся по очереди, одна обводится, остальные гаснут, подпись пишется.
// Плюс геометрия переходов «по парам» (exitD / entryD) для перехода ink (transitions/ink.mjs Duet B).
import React from 'react';
import { evFor } from './timing.mjs';
import { fitContain, photoGeom } from './grammar.mjs';
import {
  TOK, W, H, SAFE, prog, lerp, easeOut, easeInOut, twos, drawn, drawnSeq, roughEllipse, roughRect, roughArrow, roughLine,
  roughMarker, roughPoly, textW, writeK, projector, polyD, Stroke, clamp01, tk,
} from './draw';
import { Ghost } from './fx';
import type { SceneProps } from './scenes';

const Ink: React.FC<{ s: Stroke; color?: string; w?: number; op?: number; dashArr?: string }> = ({ s, color = tk().ink, w = TOK.hand, op = 1 }) =>
  s.offset >= s.len - 0.5 ? null : (
    <path d={s.d} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round"
      strokeDasharray={s.dash} strokeDashoffset={s.offset} opacity={op} />
  );
const Paper: React.FC = () => <rect x={0} y={0} width={W} height={H} fill={tk().paper} />;
const Written: React.FC<{ text: string; x: number; y: number; size: number; k: number; font?: string; weight?: number; color?: string; anchor?: 'start' | 'middle'; id: string }> =
  ({ text, x, y, size, k, font = TOK.sans, weight = 900, color = tk().ink, anchor = 'start', id }) => {
    if (k <= 0) return null;
    const w = textW(text, size) * 1.12 + 20;
    const x0 = anchor === 'middle' ? x - w / 2 : x - 10;
    return (
      <g>
        <clipPath id={id}><rect x={x0} y={y - size * 1.15} width={w * k} height={size * 1.6} /></clipPath>
        <text x={x} y={y} fontFamily={font} fontWeight={weight} fontSize={size} fill={color} textAnchor={anchor} clipPath={`url(#${id})`}>{text}</text>
      </g>
    );
  };
/** Подпись на плашке бумаги (контраст на фото), пишется слева направо. */
const Pill: React.FC<{ text: string; x: number; y: number; size: number; k: number; id: string; color?: string }> = ({ text, x, y, size, k, id, color }) => {
  if (k <= 0) return null;
  const lw = textW(text, size);
  return (
    <g>
      <rect x={x - 18} y={y - size * 0.95} width={(lw + 36) * k} height={size * 1.28} rx={10} fill={tk().paper2} opacity={0.94} />
      <Written id={id} text={text} x={x} y={y} size={size} k={k} color={color} />
    </g>
  );
};
export const ellD = (cx: number, cy: number, rx: number, ry: number) =>
  `M${(cx + rx).toFixed(1)} ${cy.toFixed(1)} A${rx.toFixed(1)} ${ry.toFixed(1)} 0 1 1 ${(cx - rx).toFixed(1)} ${cy.toFixed(1)} A${rx.toFixed(1)} ${ry.toFixed(1)} 0 1 1 ${(cx + rx).toFixed(1)} ${cy.toFixed(1)}`;
const lineD = (a: number[], b: number[]) => `M${a[0].toFixed(1)} ${a[1].toFixed(1)} L${b[0].toFixed(1)} ${b[1].toFixed(1)}`;
const rnd = (i: number, seed: number) => { const r = Math.sin((i + 1) * 12.9898 * (seed + 1)) * 43758.5453; return r - Math.floor(r); };

// ===================================================== number =====================================================
export type NumberP = { value: number; from?: number; unit: string; caption?: string; spin?: boolean };
export const NUM_C = [540, 900];
export const NUM_R = 300;
export const NumberScene: React.FC<SceneProps<NumberP>> = ({ t, p, seed = 17, ev = evFor('number') }) => {
  const c = tk(), tt = twos(t);
  const tR = ev('roll', 0), tLand = ev('land', 0.9), tSpin = ev('spin', 1.05), tUnit = ev('unit', 1.25);
  const k = easeOut(prog(tt, tR, Math.max(0.2, tLand - tR)));
  const v = Math.round(lerp(p.from ?? 0, p.value, k));
  const land = prog(t, tLand, 0.14);
  const bump = 1 + 0.1 * Math.sin(Math.PI * land);
  const size = String(p.value).length > 3 ? 300 : 380;
  // круговая стрелка 300° от руки: рисуется, потом весь круг медленно поворачивается (на двойках) — «вращался»
  const arcPts: number[][] = [];
  for (let i = 0; i <= 40; i++) { const a = (-100 + (300 * i) / 40) * Math.PI / 180; arcPts.push([NUM_C[0] + NUM_R * Math.cos(a), NUM_C[1] - 20 + NUM_R * Math.sin(a)]); }
  const tip = arcPts[arcPts.length - 1], pre = arcPts[arcPts.length - 3];
  const arc = p.spin ? drawnSeq([...roughPoly(arcPts, { seed, roughness: 1.2, strokeWidth: 8 }), ...roughArrow(pre, tip, { seed: seed + 1, strokeWidth: 8 }).slice(1)], prog(tt, tSpin, 0.55)) : [];
  const rot = p.spin ? Math.max(0, tt - tSpin - 0.55) * 36 : 0;
  return (
    <g>
      <Paper />
      {p.caption && <Written id="nm-cap" text={p.caption} x={W / 2} y={470} size={60} k={writeK(t, ev('cap', 0), 0.45)} anchor="middle" weight={700} color={c.ink2} />}
      <g transform={`rotate(${rot.toFixed(2)} ${NUM_C[0]} ${NUM_C[1] - 20})`}>
        {arc.map((s, i) => <Ink key={'a' + i} s={s} color={c.accent} w={8} />)}
      </g>
      <g opacity={prog(t, tR, 0.12)} transform={`translate(${NUM_C[0]} ${NUM_C[1] + size * 0.33}) scale(${bump.toFixed(4)})`}>
        <text x={0} y={0} fontFamily={TOK.sans} fontWeight={900} fontSize={size} fill={c.ink} textAnchor="middle">{v}</text>
      </g>
      <Written id="nm-unit" text={p.unit} x={W / 2} y={1330} size={72} k={writeK(t, tUnit, 0.5)} anchor="middle" weight={700} color={c.accent} />
    </g>
  );
};

// ===================================================== wasis ======================================================
export type WasIsP = { src: string; iw: number; ih: number; subject: number[]; outline?: number[][]; wasLabel: string; isLabel: string; credit: string };
export const WASIS_WIN = [110, 330, 970, 1330];
export const wasisGeom = (p: WasIsP) => {
  const f = fitContain(p.iw, p.ih, WASIS_WIN);
  const toF = (x: number, y: number) => [f.x + x * f.s, f.y + y * f.s];
  const [a, b] = [toF(p.subject[0], p.subject[1]), toF(p.subject[2], p.subject[3])];
  return { f, toF, subj: [a[0], a[1], b[0], b[1]] };
};
export const WasIsScene: React.FC<SceneProps<WasIsP>> = ({ t, p, img, seed = 19, ev = evFor('wasis') }) => {
  const c = tk(), tt = twos(t);
  const g = wasisGeom(p);
  const tWipe = ev('wipe', 0.8), tGhost = ev('ghost', 1.1), tLab = ev('label', 1.45);
  const pin = easeOut(prog(t, ev('lands', 0), 0.28));
  const wkRaw = prog(t, tWipe, 0.5), wk = wkRaw >= 1 ? 1 : easeInOut(wkRaw);
  const x0 = g.f.x - 20, x1 = g.f.x + g.f.w + 20;
  const wx = lerp(x0, x1, wk);
  const ghostPts = p.outline ? [...p.outline, p.outline[0]].map((q) => g.toF(q[0], q[1])) : null;
  const ghost = drawnSeq(ghostPts ? roughPoly(ghostPts, { seed, roughness: 1.0, strokeWidth: 5 }) : roughRect(g.subj, { seed, roughness: 1.0, strokeWidth: 5 }), prog(tt, tGhost, 0.7));
  const ground = drawnSeq(roughLine([g.f.x + 10, g.subj[3] + 6], [g.f.x + g.f.w - 10, g.subj[3] + 2], { seed: seed + 3, strokeWidth: 5 }), prog(tt, tGhost - 0.1, 0.4));
  const wipeLine = wk > 0 && wk < 1 ? drawnSeq(roughLine([wx, g.f.y - 30], [wx + 6, g.f.y + g.f.h + 30], { seed: seed + Math.floor(tt * 12), strokeWidth: 7 }), 1) : [];
  const vw = [g.f.x, g.f.y, g.f.x + g.f.w, g.f.y + g.f.h];
  const subjC = [(g.subj[0] + g.subj[2]) / 2, g.subj[3]];
  const isY = Math.min(SAFE.y1 - 10, g.subj[3] + 100);
  return (
    <g>
      <Paper />
      <g transform={`translate(540 830) scale(${1 + 0.04 * (1 - pin)}) translate(-540 -830)`}>
        <clipPath id="wi-clip"><rect x={Math.max(vw[0], wx)} y={vw[1]} width={Math.max(0, vw[2] - Math.max(vw[0], wx))} height={vw[3] - vw[1]} rx={6} /></clipPath>
        {wk < 1 && <rect x={Math.max(vw[0], wx) + 8} y={vw[1] + 12} width={Math.max(0, vw[2] - Math.max(vw[0], wx))} height={vw[3] - vw[1]} rx={10} fill={c.shadow} />}
        <g clipPath="url(#wi-clip)"><image href={img(p.src)} x={g.f.x} y={g.f.y} width={g.f.w} height={g.f.h} preserveAspectRatio="none" /></g>
      </g>
      {wipeLine.map((s, i) => <Ink key={'w' + i} s={s} color={c.ink} w={7} />)}
      {ground.map((s, i) => <Ink key={'g' + i} s={s} color={c.ink2} w={5} />)}
      {/* призрак: пока рисуется — тонкая линия рукой, дорисован — пунктир (контура больше нет) */}
      {ghost.map((s, i) => s.offset >= s.len - 0.5 ? null : (s.offset > 0.5
        ? <Ink key={'gh' + i} s={s} color={c.ink2} w={5} />
        : <path key={'gh' + i} d={s.d} fill="none" stroke={c.ink2} strokeWidth={5} strokeLinecap="round" strokeDasharray="16 14" />))}
      {wk < 0.45 && <Pill id="wi-was" text={p.wasLabel} x={vw[0] + 30} y={vw[1] + 90} size={60} k={1} />}
      <Written id="wi-is" text={p.isLabel} x={subjC[0]} y={isY} size={72} k={writeK(t, tLab, 0.5)} anchor="middle" color={c.accent} />
    </g>
  );
};

// ===================================================== detail =====================================================
export type DetailP = { src: string; iw: number; ih: number; detail: number[]; label: string; credit: string };
export const DETAIL_WIN = [110, 290, 970, 780];
export const INSET = { c: [540, 1090], r: 290 };
export const detailGeom = (p: DetailP) => {
  const f = fitContain(p.iw, p.ih, DETAIL_WIN);
  const d = [f.x + p.detail[0] * f.s, f.y + p.detail[1] * f.s, f.x + p.detail[2] * f.s, f.y + p.detail[3] * f.s];
  const lc = [(d[0] + d[2]) / 2, (d[1] + d[3]) / 2], lr = Math.max(d[2] - d[0], d[3] - d[1]) / 2 + 16;
  const dw = Math.max(p.detail[2] - p.detail[0], p.detail[3] - p.detail[1]);
  const up = (2 * INSET.r) / dw;   // во сколько раз растянут пиксель фото во вставке (гейт ≤ 2)
  return { f, d, lc, lr, up };
};
export const DetailScene: React.FC<SceneProps<DetailP>> = ({ t, p, img, seed = 23, ev = evFor('detail') }) => {
  const c = tk(), tt = twos(t);
  const g = detailGeom(p);
  const tLoupe = ev('loupe', 0.35), tIn = ev('inset', 0.8), tLab = ev('label', 1.3);
  const pin = easeOut(prog(t, ev('lands', 0), 0.28));
  const loupe = drawnSeq(roughEllipse([g.lc[0] - g.lr, g.lc[1] - g.lr, g.lc[0] + g.lr, g.lc[1] + g.lr], 4, { seed, roughness: 1.2, strokeWidth: 6 }), prog(tt, tLoupe, 0.45));
  const ik = easeOut(prog(t, tIn, 0.45));
  const ic = [lerp(g.lc[0], INSET.c[0], ik), lerp(g.lc[1], INSET.c[1], ik)], ir = lerp(g.lr, INSET.r, ik);
  // фото во вставке: деталь фото (px) → круг вставки
  const dcx = (p.detail[0] + p.detail[2]) / 2, dcy = (p.detail[1] + p.detail[3]) / 2;
  const s = (2 * ir) / Math.max(p.detail[2] - p.detail[0], p.detail[3] - p.detail[1]);
  const tie = ik > 0.05 ? drawnSeq([...roughLine([g.lc[0] - g.lr, g.lc[1]], [ic[0] - ir, ic[1]], { seed: seed + 2, strokeWidth: 4 }), ...roughLine([g.lc[0] + g.lr, g.lc[1]], [ic[0] + ir, ic[1]], { seed: seed + 3, strokeWidth: 4 })], prog(tt, tIn, 0.4)) : [];
  const ring = drawnSeq(roughEllipse([ic[0] - ir, ic[1] - ir, ic[0] + ir, ic[1] + ir], 6, { seed: seed + 4, roughness: 1.1, strokeWidth: 8 }), ik >= 1 ? 1 : ik);
  return (
    <g>
      <Paper />
      <g transform={`translate(540 535) scale(${1 + 0.04 * (1 - pin)}) translate(-540 -535)`}>
        <rect x={g.f.x - 6} y={g.f.y - 2} width={g.f.w + 20} height={g.f.h + 20} rx={12} fill={c.shadow} />
        <image href={img(p.src)} x={g.f.x} y={g.f.y} width={g.f.w} height={g.f.h} preserveAspectRatio="none" />
      </g>
      {loupe.map((q, i) => <Ink key={'l' + i} s={q} color={c.accent} w={6} />)}
      {tie.map((q, i) => <Ink key={'t' + i} s={q} color={c.ink2} w={4} />)}
      {ik > 0 && (
        <g>
          <circle cx={ic[0] + 8} cy={ic[1] + 12} r={ir} fill={c.shadow} />
          <clipPath id="dt-clip"><circle cx={ic[0]} cy={ic[1]} r={ir} /></clipPath>
          <g clipPath="url(#dt-clip)">
            <rect x={ic[0] - ir} y={ic[1] - ir} width={2 * ir} height={2 * ir} fill={c.paper2} />
            <image href={img(p.src)} x={ic[0] - dcx * s} y={ic[1] - dcy * s} width={p.iw * s} height={p.ih * s} preserveAspectRatio="none" />
          </g>
          {ring.map((q, i) => <Ink key={'r' + i} s={q} color={c.accent} w={8} />)}
        </g>
      )}
      <Pill id="dt-lab" text={p.label} x={Math.max(SAFE.x0 + 18, Math.min(SAFE.btnX1 - textW(p.label, 64) - 18, INSET.c[0] - textW(p.label, 64) / 2))} y={INSET.c[1] + INSET.r + 30} size={64} k={writeK(t, tLab, 0.5)} />
    </g>
  );
};

// ===================================================== scheme =====================================================
export type SchemeP = { nodes: { text: string; cross?: boolean }[]; third?: boolean; cross?: boolean; boxes?: boolean };   // boxes: false — без рамок от руки (A-СТ3.2: обводить только то, о чём голос)
export const schemeGeom = (p: SchemeP) => {
  const n = p.nodes.length;
  const ys = n === 3 ? [560, 900, 1240] : [650, 1130];
  const size = 76;
  return p.nodes.map((nd, i) => {
    const w = Math.min(840, textW(nd.text, size) * 1.08 + 110), h = 150;
    return { ...nd, box: [W / 2 - w / 2, ys[i] - h / 2, W / 2 + w / 2, ys[i] + h / 2], y: ys[i], size };
  });
};
export const SchemeScene: React.FC<SceneProps<SchemeP>> = ({ t, p, seed = 29, ev = evFor('scheme') }) => {
  const c = tk(), tt = twos(t);
  const G = schemeGeom(p);
  const nAt = (i: number) => ev('n' + (i + 1), [0, 0.85, 1.75][i]);
  const aAt = (i: number) => ev('a' + (i + 1), [0.55, 1.45][i]);
  return (
    <g>
      <Paper />
      {G.map((nd, i) => {
        const k = prog(tt, nAt(i), 0.45);
        if (k <= 0) return null;
        const box = drawnSeq(roughRect(nd.box, { seed: seed + i, roughness: 1.3, strokeWidth: 6 }), k);
        const crossed = nd.cross ? drawnSeq([...roughLine([nd.box[0] - 10, nd.box[1] - 10], [nd.box[2] + 10, nd.box[3] + 10], { seed: seed + 9, strokeWidth: 9 }), ...roughLine([nd.box[2] + 10, nd.box[1] - 10], [nd.box[0] - 10, nd.box[3] + 10], { seed: seed + 10, strokeWidth: 9 })], prog(tt, ev('cross', 1.25), 0.4)) : [];
        const dim = nd.cross ? lerp(1, 0.45, prog(t, ev('cross', 1.25) + 0.2, 0.3)) : 1;
        return (
          <g key={'n' + i}>
            <g opacity={dim}>
              <rect x={nd.box[0]} y={nd.box[1]} width={nd.box[2] - nd.box[0]} height={nd.box[3] - nd.box[1]} rx={8} fill={c.paper2} opacity={easeOut(k)} />
              {p.boxes !== false && box.map((s, j) => <Ink key={'b' + j} s={s} w={6} />)}
              <Written id={'sc-t' + i} text={nd.text} x={W / 2} y={nd.y + nd.size * 0.35} size={nd.size} k={writeK(t, nAt(i) + 0.15, 0.45)} anchor="middle" />
            </g>
            {crossed.map((s, j) => <Ink key={'x' + j} s={s} color={c.accent} w={9} />)}
          </g>
        );
      })}
      {G.slice(1).map((nd, i) => {
        const a = [W / 2, G[i].box[3] + 18], b = [W / 2 + 4, nd.box[1] - 18];
        return drawnSeq(roughArrow(a, b, { seed: seed + 20 + i, strokeWidth: 7 }), prog(tt, aAt(i), 0.3)).map((s, j) => <Ink key={`a${i}-${j}`} s={s} color={c.accent} w={7} />);
      })}
    </g>
  );
};

// ====================================================== type ======================================================
export type TypeP = { words: { w: string; accent?: boolean }[]; w2?: boolean; w3?: boolean; accent?: boolean };
export const typeGeom = (p: TypeP) => {
  const n = p.words.length;
  const size = Math.min(170, ...p.words.map((x) => Math.floor(840 / (textW(x.w, 1) * 1.05))));
  const lh = size * 1.3;
  const y0 = 880 - ((n - 1) * lh) / 2 + size * 0.35;
  return p.words.map((x, i) => ({ ...x, y: y0 + i * lh, size, w: x.w, width: textW(x.w, size) * 1.05 }));
};
export const TypeScene: React.FC<SceneProps<TypeP>> = ({ t, p, seed = 31, ev = evFor('type') }) => {
  const c = tk(), tt = twos(t);
  const G = typeGeom(p);
  const tA = ev('accent', 1.5);
  return (
    <g>
      <Paper />
      {G.map((x, i) => {
        const at = ev('w' + (i + 1), [0, 0.6, 1.2][i] ?? 1.2);
        const a = easeOut(prog(t, at, 0.22));
        if (a <= 0) return null;
        const mk = x.accent ? roughMarker([W / 2 - x.width / 2 - 10, x.y - x.size * 0.3, W / 2 - x.width / 2 - 10 + (x.width + 20) * easeOut(prog(tt, tA, 0.45)), x.y + x.size * 0.12], { seed: seed + i, strokeWidth: 22, hachureGap: 15 }) : [];
        return (
          <g key={i}>
            {prog(tt, tA, 0.45) > 0.02 && mk.map((d, j) => <path key={j} d={d} fill="none" stroke={c.marker} strokeWidth={22} strokeLinecap="round" />)}
            <Ghost r={(1 - a) * 12} op={a}>
              <g transform={`translate(0 ${((1 - a) * 30).toFixed(1)})`}>
                <text x={W / 2} y={x.y} fontFamily={TOK.sans} fontWeight={900} fontSize={x.size} fill={x.accent ? c.accent : c.ink} textAnchor="middle">{x.w}</text>
              </g>
            </Ghost>
          </g>
        );
      })}
    </g>
  );
};

// ====================================================== grid ======================================================
export type GridP = { cells: { src: string; iw: number; ih: number }[]; pick: number; label: string; credit: string };
export const GRID_WIN = [120, 320, 960, 1240];
export const gridGeom = (p: GridP) => {
  const n = p.cells.length, cols = 2, rows = Math.ceil(n / cols), gap = 40;
  const cw = (GRID_WIN[2] - GRID_WIN[0] - gap) / cols, ch = (GRID_WIN[3] - GRID_WIN[1] - gap * (rows - 1)) / rows;
  if (n === 3) {   // A-СТ3.2: 3 кадра с воздухом — выбранный большой сверху, два снизу (Gemini: 4 зажатых кадра)
    const g3 = 56, hTop = (GRID_WIN[3] - GRID_WIN[1] - g3) * 0.56, wB = (GRID_WIN[2] - GRID_WIN[0] - g3) / 2;
    const others = [0, 1, 2].filter((i) => i !== p.pick);
    return p.cells.map((cell, i) => {
      const box = i === p.pick ? [GRID_WIN[0], GRID_WIN[1], GRID_WIN[2], GRID_WIN[1] + hTop]
        : ((j) => [GRID_WIN[0] + j * (wB + g3), GRID_WIN[1] + hTop + g3, GRID_WIN[0] + j * (wB + g3) + wB, GRID_WIN[3]])(others.indexOf(i));
      return { ...cell, box, up: Math.max((box[2] - box[0]) / cell.iw, (box[3] - box[1]) / cell.ih) };
    });
  }
  return p.cells.map((cell, i) => {
    const x = GRID_WIN[0] + (i % cols) * (cw + gap), y = GRID_WIN[1] + Math.floor(i / cols) * (ch + gap);
    const up = Math.max(cw / cell.iw, ch / cell.ih);   // cover: растяжение пикселя (гейт ≤ 2)
    return { ...cell, box: [x, y, x + cw, y + ch], up };
  });
};
export const GridScene: React.FC<SceneProps<GridP>> = ({ t, p, img, seed = 37, ev = evFor('grid') }) => {
  const c = tk(), tt = twos(t);
  const G = gridGeom(p);
  const tC = ev('cards', 0), tP = ev('pick', 1.2), tL = ev('label', 1.6);
  const pk = G[p.pick].box;
  const ring = drawnSeq(roughEllipse(pk, 18, { seed, roughness: 1.3, strokeWidth: 8 }), prog(tt, tP, 0.5));
  const dim = lerp(1, 0.32, easeOut(prog(t, tP + 0.15, 0.3)));
  return (
    <g>
      <Paper />
      {G.map((cell, i) => {
        const a = easeOut(prog(t, tC + i * 0.09, 0.3));
        if (a <= 0) return null;
        const [x0, y0, x1, y1] = cell.box, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
        const rot = (rnd(i, seed) - 0.5) * 5 * (1 - 0.6 * a) + (1 - a) * 8;
        const lift = i === p.pick ? 1 + 0.04 * easeOut(prog(t, tP, 0.3)) : 1;
        return (
          <g key={i} opacity={i === p.pick ? 1 : dim} transform={`translate(${cx} ${cy - (1 - a) * 60}) rotate(${rot.toFixed(2)}) scale(${((1.08 - 0.08 * a) * lift).toFixed(4)}) translate(${-cx} ${-cy})`}>
            <rect x={x0 - 12 + 8} y={y0 - 12 + 12} width={x1 - x0 + 24} height={y1 - y0 + 24} rx={12} fill={c.shadow} />
            <rect x={x0 - 12} y={y0 - 12} width={x1 - x0 + 24} height={y1 - y0 + 24} rx={12} fill={c.paper2} />
            <clipPath id={'gr' + i}><rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} rx={4} /></clipPath>
            <image href={img(cell.src)} x={x0} y={y0} width={x1 - x0} height={y1 - y0} preserveAspectRatio="xMidYMid slice" clipPath={`url(#gr${i})`} />
          </g>
        );
      })}
      {ring.map((s, i) => <Ink key={'r' + i} s={s} color={c.accent} w={8} />)}
      <Pill id="gr-lab" text={p.label} x={Math.max(SAFE.x0 + 18, Math.min(SAFE.btnX1 - textW(p.label, 72) - 18, W / 2 - textW(p.label, 72) / 2))} y={1320} size={72} k={writeK(t, tL, 0.45)} color={c.accent} />
    </g>
  );
};

export const SCENES3 = { number: NumberScene, wasis: WasIsScene, detail: DetailScene, scheme: SchemeScene, type: TypeScene, grid: GridScene };

// =========================================== переход ink: линии выхода и входа ===========================================
// Путь последнего штриха уходящей сцены (в её последнем кадре) и первого штриха входящей (в её первом кадре), px кадра.
// Нет линии (вход предметом) — null: тогда переход по парам — прямой рез (transitions/pairs.json + pairs_a.json).
const DOC_K = 0.66;
export const exitD = (s: { type: string; dur: number; p: any }): string | null => {
  const p = s.p ?? {};
  switch (s.type) {
    case 'map': {
      const pr = projector(p.bbox, [90, 330, 990, 1330]);
      const [tx, ty] = pr(p.target.lon, p.target.lat), r = 56 * (p.zoom ?? 1.22);
      return ellD(tx, ty, r, r);
    }
    case 'timeline': return lineD([120, 1010], [960, 1010]);
    case 'photo': {
      const g = photoGeom(p), z = g.zMax;
      const w = (g.det[2] - g.det[0]) * z / 2 + 26, h = (g.det[3] - g.det[1]) * z / 2 + 26;
      return ellD(g.c[0], g.c[1], w, h);
    }
    case 'document': {
      const x0 = 120, x1 = 960;
      const size = Math.min(p.size ?? 64, Math.floor((x1 - x0 - 110) / Math.max(...p.lines.map((l: any) => textW(l.text, 1, DOC_K)))));
      const lh = size * 1.55, iL = p.lines.map((l: any) => !!l.mark).lastIndexOf(true);
      const y = 560 + (iL + (p.heading ? 1 : 0)) * lh - size * 0.3;
      const ln = p.lines[iL];
      return lineD([x0 + 50, y], [x0 + 50 + (ln.w ?? textW(ln.text, size, DOC_K)) + 24, y]);
    }
    case 'number': return ellD(NUM_C[0], NUM_C[1] - 20, NUM_R, NUM_R);
    case 'wasis': { const g = wasisGeom(p); return ellD((g.subj[0] + g.subj[2]) / 2, (g.subj[1] + g.subj[3]) / 2, (g.subj[2] - g.subj[0]) / 2 + 30, (g.subj[3] - g.subj[1]) / 2 + 30); }
    case 'detail': return ellD(INSET.c[0], INSET.c[1], INSET.r + 6, INSET.r + 6);
    case 'scheme': { const G = schemeGeom(p), b = G[G.length - 1].box; return lineD([b[0], b[3] + 20], [b[2], b[3] + 20]); }
    case 'type': { const G = typeGeom(p), x = G.find((q) => q.accent) ?? G[G.length - 1]; return lineD([W / 2 - x.width / 2, x.y + x.size * 0.24], [W / 2 + x.width / 2, x.y + x.size * 0.24]); }   // под строкой, не по буквам
    case 'grid': { const b = gridGeom(p)[p.pick].box; return ellD((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, (b[2] - b[0]) / 2 + 18, (b[3] - b[1]) / 2 + 18); }
    default: return null;
  }
};
export const entryD = (s: { type: string; p: any }): string | null => {
  const p = s.p ?? {};
  switch (s.type) {
    case 'map': {
      const pr = projector(p.bbox, [90, 330, 990, 1330]);
      const st = (p.streets ?? []).find((q: any) => q.kind !== 'minor');
      return st ? polyD(st.pts.map((q: number[]) => pr(q[0], q[1]))) : null;
    }
    case 'timeline': return lineD([120, 1010], [960, 1010]);
    case 'final': {
      if (p.stack) {
        const big = Math.min(150, Math.floor(860 / (textW(p.motto, 1) * 1.04)));
        const uw = Math.min(880, textW(p.motto, big) * 1.04);
        return lineD([W / 2 - uw / 2, 1040], [W / 2 + uw / 2, 1030]);
      }
      const uw = Math.min(860, textW(p.motto, 104) * 0.95);
      return lineD([W / 2 - uw / 2, 1010], [W / 2 + uw / 2, 1000]);
    }
    case 'scheme': { const b = schemeGeom(p)[0].box; return `M${b[0]} ${b[1]} L${b[2]} ${b[1]} L${b[2]} ${b[3]} L${b[0]} ${b[3]} Z`; }
    default: return null;
  }
};
