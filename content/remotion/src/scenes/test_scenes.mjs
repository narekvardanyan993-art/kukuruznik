#!/usr/bin/env node
// Самопроверка Монтажёра шаг 2: гейты доски, геометрия фото, OSM → улицы, сцены рисуются (SVG без браузера).
//   node content/remotion/src/scenes/test_scenes.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { checkBoard } from './board_check.mjs';
import { photoGeom } from './grammar.mjs';
import { osmToStreets } from './osm_streets.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../../../..');
const D = path.join(REPO, 'content/studio/kukuruznik-test');
const board = JSON.parse(fs.readFileSync(path.join(D, 'board-step2.json'), 'utf8'));   // доска шага 2 (4 типа, без голоса): тесты по её индексам; шаг 3 — test_step3.mjs
const facts = JSON.parse(fs.readFileSync(path.join(D, 'facts.json'), 'utf8'));
const story = JSON.parse(fs.readFileSync(path.join(D, 'story.json'), 'utf8'));
const clone = () => JSON.parse(JSON.stringify(board));
let ok = 0, bad = 0;
const T = (name, cond) => { if (cond) ok++; else { bad++; console.log('ПРОВАЛ:', name); } };
const reds = (b) => checkBoard(b, facts, story).filter((r) => r.lvl === 'red').map((r) => r.g);

T('эталон без красных', reds(board).length === 0);
T('эталон: заглушка карты — жёлтая', checkBoard(board, facts, story).some((r) => r.g === 'G8' && r.lvl === 'yellow'));
{ const b = clone(); b.release = true; T('к выпуску с заглушкой карты — красный G8', reds(b).includes('G8')); }
{ const b = clone(); b.scenes.splice(2, 0, { ...b.scenes[1], id: 'dup' }); T('два одинаковых типа подряд — G2', reds(b).includes('G2')); }
{ const b = clone(); b.scenes[3].dur = 4.0; T('фото > 25 % — G3', reds(b).includes('G3')); }
{ const b = clone(); b.scenes[0].dur = 7; T('сцена 7 с — G4', reds(b).includes('G4')); }
{ const b = clone(); b.scenes[0].p.credit = ''; T('фото без автора — G6', reds(b).includes('G6')); }
{ const b = clone(); b.scenes[0].p.subject = [0, 0, 5000, 100]; T('предмет вне фото — G7', reds(b).includes('G7')); }
{ const b = clone(); b.scenes[4].p.marks[0].year = 1980; T('год не из фактов — G11', reds(b).includes('G11')); }
{ const b = clone(); b.scenes[4].p.counter.to = 30; T('счётчик «на глаз» — G11', reds(b).includes('G11')); }
{ const b = clone(); b.scenes[2].p.lines.forEach((l) => delete l.mark); T('документ без маркера — G12', reds(b).includes('G12')); }
{ const b = clone(); b.scenes[2].p.source = ''; T('документ без источника — G12', reds(b).includes('G12')); }
{ const b = clone(); b.scenes[2].facts = ['f99']; T('несуществующий факт — G9', reds(b).includes('G9')); }
{ const b = clone(); b.scenes[5].p.motto = 'один два три четыре пять шесть'; T('финал > 5 слов — G10', reds(b).includes('G10')); }
{ const b = clone(); b.scenes[5].beats = ['b7']; T('фраза без сцены — G16', reds(b).includes('G16')); }
{ const b = clone(); b.scenes = [b.scenes[0], b.scenes[5]]; T('без рисованной схемы — G13', reds(b).includes('G13')); }
{ const b = clone(); b.scenes[1].type = 'slideshow'; T('тип не из грамматики — G1', reds(b).includes('G1')); }
// геометрия фото: при любом наезде предмет целиком в окне
for (const s of board.scenes.filter((x) => x.type === 'photo')) {
  const g = photoGeom(s.p), z = g.zMax, c = g.c;
  const m = (x, y) => [c[0] + (x - c[0]) * z, c[1] + (y - c[1]) * z];
  const a = m(g.subj[0], g.subj[1]), b2 = m(g.subj[2], g.subj[3]);
  T(`${s.id}: предмет в окне при ×${z.toFixed(2)}`, a[0] >= g.view[0] - 0.6 && a[1] >= g.view[1] - 0.6 && b2[0] <= g.view[2] + 0.6 && b2[1] <= g.view[3] + 0.6);
}
// OSM: две половины одной улицы склеиваются, главные первыми
{
  const osm = { elements: [
    { type: 'way', tags: { highway: 'residential', name: 'Сайат-Нова' }, geometry: [{ lon: 44.51, lat: 40.18 }, { lon: 44.52, lat: 40.181 }] },
    { type: 'way', tags: { highway: 'primary', name: 'Abovyan', 'name:hy': 'Աբովյան' }, geometry: [{ lon: 44.50, lat: 40.17 }, { lon: 44.51, lat: 40.175 }] },
    { type: 'way', tags: { highway: 'primary', name: 'Abovyan', 'name:hy': 'Աբովյան' }, geometry: [{ lon: 44.51, lat: 40.175 }, { lon: 44.52, lat: 40.18 }] },
    { type: 'node', lat: 1, lon: 1 },
  ] };
  const r = osmToStreets(osm);
  T('OSM: склейка кусков улицы', r.streets.length === 2 && r.streets[0].pts.length === 3);
  T('OSM: главные первыми, имя по-армянски', r.streets[0].kind === 'major' && r.streets[0].name === 'Աբովյան');
  T('OSM: bbox по точкам', r.bbox[0] === 44.5 && r.bbox[3] === 40.181);
}
// сцены рисуются: SVG каждого типа в 3 точках времени, без исключений; первое событие видно на кадре 0 у фото
{
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'tsc-'));
  const entry = path.join(tmp, 'e.tsx');
  fs.writeFileSync(entry, `import React from 'react';import { renderToStaticMarkup } from 'react-dom/server';import { BoardFrame } from ${JSON.stringify(path.join(HERE, 'scenes.tsx'))};export const svg=(b,f)=>renderToStaticMarkup(React.createElement(BoardFrame,{b,frame:f,img:(s)=>s}));`);
  await build({ entryPoints: [entry], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'b.mjs'), jsx: 'automatic', banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" }, define: { 'process.env.NODE_ENV': '"production"' }, nodePaths: [path.join(HERE, '../../node_modules')], logLevel: 'error' });
  const { svg } = await import(pathToFileURL(path.join(tmp, 'b.mjs')).href);
  let acc = 0;
  for (const s of board.scenes) {
    for (const k of [0.02, 0.5, 0.97]) {
      const f = Math.round((acc + s.dur * k) * board.fps);
      let out = '';
      try { out = svg(board, f); } catch (e) { out = 'ERR ' + e.message; }
      T(`${s.id} ${s.type} @${k}: svg`, out.startsWith('<svg') && !out.includes('NaN'));
    }
    acc += s.dur;
  }
  T('кадр 0: фото уже на месте (крючок с кадра 0)', svg(board, 0).includes('<image'));
  const mid = svg(board, Math.round((board.scenes[0].dur + board.scenes[1].dur + 2.5) * board.fps));
  T('документ: маркер нарисован', (mid.match(/rgba\(233,196,92/g) ?? []).length >= 3);
  fs.rmSync(tmp, { recursive: true, force: true });
}
console.log(`test_scenes: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
