#!/usr/bin/env node
// Самопроверка A-РЕФ: приёмы-слои из эталонов Нарека (fx.tsx), гейты FX1–FX9, план звука J-cut, тон сцены.
//   node content/remotion/src/scenes/test_fx.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { checkBoard } from './board_check.mjs';
import { checkFx, fxCues, JCUT_LEAD, starts } from './grammar.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../../../..');
const D = path.join(REPO, 'content/studio/kukuruznik-test');
const rd = (n) => JSON.parse(fs.readFileSync(path.join(D, n), 'utf8'));
const base = rd('board-step2.json'), refs = rd('board-refs.json'), facts = rd('facts.json'), story = rd('story.json');
const cl = (b) => JSON.parse(JSON.stringify(b));
let ok = 0, bad = 0;
const T = (name, c) => { if (c) ok++; else { bad++; console.log('ПРОВАЛ:', name); } };
const reds = (b) => checkBoard(b, facts, story).filter((r) => r.lvl === 'red').map((r) => r.g);
const fxr = (b) => checkFx(b).filter((r) => r.lvl === 'red').map((r) => r.g);
const fxy = (b) => checkFx(b).filter((r) => r.lvl === 'yellow').map((r) => r.g);

T('доска с приёмами без красных', reds(refs).length === 0);
T('старая доска не задета приёмами (нет FX)', checkFx(base).length === 0);
T('старая доска: без fx нет плана звука', fxCues(base).length === 0);
{ const b = cl(refs); b.scenes[1].fx.zoom = 1; T('неизвестный приём — FX1', fxr(b).includes('FX1')); }
{ const b = cl(refs); b.scenes[0].fx.tone = 'dark'; T('тёмный тон на первой сцене — FX2', fxr(b).includes('FX2')); }
{ const b = cl(refs); b.scenes[2].fx.tone = 'dark'; T('две тёмные сцены — FX2', fxr(b).includes('FX2')); }
{ const b = cl(refs); b.scenes[5].fx.tone = 'dark'; T('тёмный финал — FX2', fxr(b).includes('FX2')); }
{ const b = cl(refs); b.scenes[2].fx.snap = true; b.scenes[3].fx.snap = true; T('3 рывка — FX5', fxr(b).includes('FX5')); }
{ const b = cl(refs); b.scenes[0].fx.jcut = true; T('J-cut у первой сцены — FX7', fxr(b).includes('FX7')); }
{ const b = cl(refs); b.scenes[1].fx.crack = { center: [500, 800] }; T('трещина не на фото — FX8', fxr(b).includes('FX8')); }
{ const b = cl(refs); b.scenes[0].fx.crack = { center: [600, 800] }; b.scenes[0].facts = []; T('трещина без факта — FX8', fxr(b).includes('FX8')); }
{ const b = cl(refs); b.scenes[4].fx.bokeh = { text: 'երկու բառ' }; T('боке из двух слов — FX4', fxr(b).includes('FX4')); }
{ const b = cl(refs); b.scenes[2].fx.ortho = { from: [500, 900], to: [1000, 900] }; T('Г-выноска за краем — FX6', fxr(b).includes('FX6')); }
{ const b = cl(refs); b.sound = 'none'; for (const s of b.scenes) s.fx = { ...(s.fx ?? {}), jcut: false }; T('без плана B: ни одного J-cut — жёлтый FX7 (С14 ≥ 2)', fxy(b).includes('FX7')); }
{ const b = cl(refs); for (const s of b.scenes) s.fx = { ...(s.fx ?? {}), jcut: false }; T('с планом B: С14 считает plan.mjs, FX7 молчит', !fxy(b).includes('FX7')); }
{ const b = cl(refs); b.scenes[1].fx.jcut = { file: 'content/sfx/gal_accent-1.mp3' }; T('два тяжёлых удара — жёлтый FX7', fxy(b).includes('FX7')); }
{ const b = cl(refs); for (const s of b.scenes) s.fx = { ...(s.fx ?? {}), grid: {} }; T('сетка везде — жёлтый FX3', fxy(b).includes('FX3')); }

const cues = fxCues(refs), st = starts(refs);
const j = cues.filter((c) => c.kind === 'jcut');
T('J-cut: 5 ударов на 5 склейках', j.length === 5);
T('J-cut: каждый за 0,12 с до склейки', j.every((c) => { const i = refs.scenes.findIndex((s) => s.id === c.scene); return Math.abs(st[i] - c.at - JCUT_LEAD) < 1e-6; }));
T('J-cut: один тяжёлый (поворот s5)', j.filter((c) => /gal_accent/.test(c.file)).map((c) => c.scene).join() === 's5');
const v = cues.find((c) => c.kind === 'vacuum');
T('вакуум перед финалом: 0,15 с, тон зала −30 dB (не цифровая тишина)', v && Math.abs(v.at - (st[5] - 0.15)) < 1e-6 && v.keep_db === -30);

// кадры: приёмы рисуются, без NaN; тёмный тон меняет бумагу; рывок крутит кадр; финал-стопка
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fx-'));
const entry = path.join(tmp, 'e.tsx');
fs.writeFileSync(entry, `import React from 'react';import { renderToStaticMarkup } from 'react-dom/server';import { BoardFrame } from ${JSON.stringify(path.join(HERE, 'scenes.tsx'))};import { crackPaths, snapState } from ${JSON.stringify(path.join(HERE, 'fx.tsx'))};export { TONES } from ${JSON.stringify(path.join(HERE, 'draw.ts'))};export const svg=(b,f)=>renderToStaticMarkup(React.createElement(BoardFrame,{b,frame:f,img:(s)=>s}));export { crackPaths, snapState };`);
await build({ entryPoints: [entry], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'b.mjs'), jsx: 'automatic', banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" }, define: { 'process.env.NODE_ENV': '"production"' }, nodePaths: [path.join(HERE, '../../node_modules')], logLevel: 'error' });
const M = await import(pathToFileURL(path.join(tmp, 'b.mjs')).href);
const fr = (t) => Math.round(t * refs.fps);
let allOk = true;
for (let f = 0; f < fr(23); f += 7) { const s = M.svg(refs, f); if (!s.startsWith('<svg') || s.includes('NaN')) { allOk = false; break; } }
T('все кадры доски с приёмами рисуются без NaN', allOk);
const dark = M.svg(refs, fr(st[4] + 1.0)), light = M.svg(refs, fr(st[2] + 1.0));
// цвета тона — из токенов (П64): сверяем с TONES, а не с литералами
const DK = M.TONES.dark.paper, LT = M.TONES.light.paper;
T('тёмная сцена: тёмная бумага', dark.includes(DK) && !light.includes(DK));
T('светлая сцена: светлая бумага', light.includes(LT));
T('тёмный лист выведен из токенов (не свой цвет)', /^#[0-9a-f]{6}$/.test(DK) && DK !== LT && M.TONES.dark.ink === LT);
T('рывок: в начале сцены кадр повёрнут', /translate\(540 [0-9.]+\) rotate\((?!0\.00)[0-9.]+\)/.test(M.svg(refs, fr(st[1]) + 1)));
T('рывок: к 0,2 с поворот ушёл', !/translate\(540 [0-9.]+\) rotate\(/.test(M.svg(refs, fr(st[1] + 0.2))));
T('сетка: метка музея на стене', M.svg(refs, fr(1.0)).includes('ԱՐԽԻՎ'));
const ph = M.svg(refs, fr(st[3] + 1.6));
T('фото select: 8 ручек рамки', (ph.match(/width="14" height="14"/g) ?? []).length === 8);
T('фото select: овала от руки нет', !ph.includes('stroke-width="7"'));
T('боке: слово 2006 у нижнего края', /y="1880"[^>]*>2006/.test(dark));
const fin = M.svg(refs, fr(st[5] + 3.0));
T('финал-стопка: адрес курсивом', /font-style="italic"[^>]*>chka\.am/.test(fin));
T('трещина детерминирована (тот же сид — те же линии)', JSON.stringify(M.crackPaths([500, 800])) === JSON.stringify(M.crackPaths([500, 800])) && M.crackPaths([500, 800]).length === 5);
T('рывок: 6° → 0 за 0,18 с', Math.abs(M.snapState(0).rot - 6) < 1e-3 && M.snapState(0.18).rot === 0);

console.log(`test_fx: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
