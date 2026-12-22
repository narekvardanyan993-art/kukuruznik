#!/usr/bin/env node
// A-СТ3.2 (Duet A, 19.12): самопроверка правок Gemini-зрителя (19.12 23:15), пункты 1–7 Duet A.
//   node content/remotion/src/scenes/test_st32.mjs        — код 1, если есть провал
// mp4-часть (нет сцены без движения > 0,5 с, удар с кадра 0) — still_gate.py по готовому ролику, не здесь.
import fs from 'node:fs';
import path from 'node:path';
import { build } from 'esbuild';
import os from 'node:os';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { MOTION, boardMotion, cutDir } from './motion3.mjs';
import { buildBoard, REPO } from './storyboard.mjs';
import { EV, evAt } from './timing.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
let ok = 0, all = 0;
const T = (name, cond) => { all++; if (cond) ok++; else console.log('ПРОВАЛ: ' + name); };
const rd = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const D = path.join(REPO, 'content/studio/kukuruznik-test');
const shots = rd(path.join(D, 'shots.json'));
const words = rd(path.join(REPO, shots.voice.words));
const { board: b, err } = buildBoard(shots, words);
T('доска собирается без ошибок слов', err.length === 0);

// п. 1 — удар с кадра 0
const m0 = boardMotion(b, 0, 0), m1 = boardMotion(b, 0, 0.1);
T('кадр 0: камера толкает (масштаб ≥ 1,12)', m0.scale >= 1.12);
T('к 0,1 с удар уже идёт (масштаб упал ≥ 0,05)', m0.scale - m1.scale >= 0.05);
T('к концу удара масштаб — только дрейф', Math.abs(boardMotion(b, 0, MOTION.punch.dur).scale - (1 + MOTION.drift.zoom * MOTION.punch.dur / b.scenes[0].dur)) < 1e-6);

// п. 2 — нет сцены без движения: дрейф идёт с постоянной скоростью всю сцену
for (const [i, s] of b.scenes.entries()) {
  const a = boardMotion(b, i, s.dur * 0.4), z = boardMotion(b, i, s.dur * 0.4 + 0.5);
  T(`${s.id}: за 0,5 с середины сцены масштаб меняется ≥ 0,4 %`, Math.abs(z.scale - a.scale) >= 0.004);
}

// п. 3 — инерция на склейке: скорость на шве совпадает (± 15 %), направление одно, под сценой бумага (без чёрного)
const I = MOTION.inertia, eps = 1 / 600;
const vOut = (2 * I.a) / I.out;
const ci = b.scenes.findIndex((s, i) => i > 0 && !s.fx?.snap);   // сцена с рывком (fx.snap) входит своим приёмом
const k0 = boardMotion(b, ci, 0), k1 = boardMotion(b, ci, eps);
const dir1 = cutDir(ci);
const vIn = Math.hypot(k1.dx - k0.dx - dir1[0] * 0, k1.dy - k0.dy) / eps;
T(`скорость ухода ${vOut.toFixed(0)} ≈ скорость входа ${vIn.toFixed(0)} px/с`, Math.abs(vIn - vOut) / vOut < 0.15);
const o = boardMotion(b, ci - 1, b.scenes[ci - 1].dur - 0.001), o0 = boardMotion(b, ci - 1, b.scenes[ci - 1].dur - I.out);
T('уходящая сцена в конце сдвинута по направлению склейки', (o.dx - o0.dx) * dir1[0] + (o.dy - o0.dy) * dir1[1] > 0.8 * I.a);
T('входящая приходит с другой стороны и едет туда же', (k0.dx * dir1[0] + k0.dy * dir1[1]) < 0 && ((k1.dx - k0.dx) * dir1[0] + (k1.dy - k0.dy) * dir1[1]) > 0);
T('направления склеек чередуются', cutDir(1).join() !== cutDir(2).join());
T('motion: false — доска стоит как раньше', boardMotion({ ...b, motion: false }, 0, 0).scale === 1);
T('нет тёмного листа (Gemini: провал в чёрный 00:14)', b.scenes.every((s) => s.fx?.tone !== 'dark'));

// п. 4 — графика опережает слово на 0,1–0,2 с
const st = []; { let a = 0; for (const s of b.scenes) { st.push(a); a += s.dur; } }
let early = 0, bound = 0;
for (const [i, sh] of shots.shots.entries()) for (const [k, v] of Object.entries(sh.at ?? {})) {
  if (typeof v !== 'object' || (v.plus ?? 0) > 0) continue;   // plus > 0 — следом за своим событием (подпись после обводки)
  bound++;
  const lead = words.words[v.word].start - (st[i] + b.scenes[i].at[k]);
  if (lead >= 0.1 - 1e-6 && lead <= 0.2 + 1e-6 || (b.scenes[i].at[k] === 0 && lead >= 0)) early++;
  else console.log(`  ${sh.id}.${k}: опережение ${lead.toFixed(3)} с`);
}
T(`все ${bound} событий на слове опережают слово на 0,1–0,2 с (или стоят на начале сцены)`, early === bound && bound > 10);
T('склейка тоже раньше слова (lead ≥ 0,1)', (shots.lead ?? 0) >= 0.1);

// п. 5 — коллаж: ≤ 3 кадра, поля ≥ 50 px, ничто не заходит за окно
import('./grammar.mjs');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'st32-'));
const entry = path.join(tmp, 'e.tsx');
fs.writeFileSync(entry, `export { gridGeom, GRID_WIN, schemeGeom } from ${JSON.stringify(path.join(HERE, 'scenes3.tsx'))};\nimport React from 'react';\nimport { renderToStaticMarkup } from 'react-dom/server';\nimport { BoardFrame } from ${JSON.stringify(path.join(HERE, 'scenes.tsx'))};\nexport const svg = (b, f) => renderToStaticMarkup(React.createElement(BoardFrame, { b, frame: f, img: (s) => s }));\n`);
await build({ entryPoints: [entry], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'e.mjs'), jsx: 'automatic', banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" }, define: { 'process.env.NODE_ENV': '"production"' }, nodePaths: [path.join(HERE, '../../node_modules')], logLevel: 'error' });
const M = await import(pathToFileURL(path.join(tmp, 'e.mjs')).href);
const grid = b.scenes.find((s) => s.type === 'grid');
const G = M.gridGeom(grid.p);
T('коллаж: не больше 3 кадров', G.length <= 3);
const inWin = G.every((c) => c.box[0] >= M.GRID_WIN[0] - 0.5 && c.box[2] <= M.GRID_WIN[2] + 0.5 && c.box[1] >= M.GRID_WIN[1] - 0.5 && c.box[3] <= M.GRID_WIN[3] + 0.5);
T('коллаж: все кадры в окне', inWin);
const gaps = [];
for (let i = 0; i < G.length; i++) for (let j = i + 1; j < G.length; j++) {
  const a = G[i].box, c = G[j].box;
  gaps.push(Math.max(c[0] - a[2], a[0] - c[2], c[1] - a[3], a[1] - c[3]));
}
T(`коллаж: воздух между кадрами ≥ 50 px (${Math.min(...gaps).toFixed(0)})`, Math.min(...gaps) >= 50);
T('коллаж: выбранный кадр крупнее остальных', G.every((c, i) => i === grid.p.pick || (c.box[2] - c.box[0]) * (c.box[3] - c.box[1]) < (G[grid.p.pick].box[2] - G[grid.p.pick].box[0]) * (G[grid.p.pick].box[3] - G[grid.p.pick].box[1])));
T('коллаж: растяжение пикселя ≤ 2', G.every((c) => c.up <= 2));

// п. 6 — обводки только по голосу: у схемы нет рамок, нет сетки-черновика
const sch = b.scenes.find((s) => s.type === 'scheme');
T('схема без рамок от руки (boxes: false)', sch.p.boxes === false);
T('схема без сетки-черновика', !sch.fx?.grid);
const stS = st[b.scenes.indexOf(sch)];
const svgS = M.svg(b, Math.round((stS + sch.dur - 0.3) * b.fps));
const svgS2 = M.svg({ ...b, scenes: b.scenes.map((s) => (s === sch ? { ...s, p: { ...s.p, boxes: true } } : s)) }, Math.round((stS + sch.dur - 0.3) * b.fps));
T('схема: рамок на кадре меньше, чем с boxes: true', (svgS.match(/<path/g) ?? []).length < (svgS2.match(/<path/g) ?? []).length);

// п. 7 — фирменный финал: обводка последнего слова + штамп адреса, у обоих есть звук
const fin = b.scenes.at(-1), stF = st.at(-1);
T('финал: обводка «կա» после подчёркивания', fin.at.ring > fin.at.underline);
T('финал: штамп адреса после обводки, до конца ролика ≥ 0,5 с', fin.at.stamp > fin.at.ring && fin.dur - fin.at.stamp >= 0.5);
T('финал: события ring и stamp в карте звука (A extra, B не переписан)', !!EV.schedule.final.find((r) => r[0] === 'ring') && !!EV.schedule.final.find((r) => r[0] === 'stamp') && EV.schedule.final[0][0] === 'lead');
T('evAt берёт ring из сцены', evAt('final', 'ring', 0, fin.at) === fin.at.ring);
const fA = M.svg(b, Math.round((stF + fin.at.stamp + 0.05) * b.fps)), fB = M.svg(b, Math.round((stF + fin.at.stamp + 0.4) * b.fps));
const sc = (sv) => +(/scale\(([0-9.]+)\) translate\([^)]*\)">chka\.am/.exec(sv)?.[1] ?? 0);
T('штамп: адрес встаёт с удара (масштаб падает к 1)', sc(fA) > sc(fB) && Math.abs(sc(fB) - 1) < 0.02);
T('кадр 0 и любой кадр — под сценой бумага', /<rect x="0" y="0" width="1080" height="1920" fill="#F3EAD8"/i.test(M.svg(b, 0)));

fs.rmSync(tmp, { recursive: true, force: true });
console.log(`test_st32: ${ok}/${all}`);
process.exit(ok === all ? 0 : 1);
