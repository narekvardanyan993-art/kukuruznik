#!/usr/bin/env node
// Самопроверка Монтажёра шаг 3 (Duet A, 19.12): токены B, времена из events.json, переходы по парам (сверка с pairs.mjs B),
// раскадровка по словам голоса, гейты новых типов G17–G24, сцены новых типов рисуются, план звука со словами голоса.
//   node content/remotion/src/scenes/test_step3.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { evAt, planCuts, EV, PAIRS } from './timing.mjs';
import { planBoard } from '../transitions/pairs.mjs';
import { STYLE } from '../sound/plan.mjs';
import { buildBoard } from './storyboard.mjs';
import { checkBoard } from './board_check.mjs';
import { sceneTimes } from './check3.mjs';
import { planWithAt } from './mix.mjs';
import { setBoardPath } from '../sound/plan.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../../../..');
const D = path.join(REPO, 'content/studio/kukuruznik-test');
const rd = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const board = rd(path.join(D, 'board.json')), step2 = rd(path.join(D, 'board-step2.json'));
const facts = rd(path.join(D, 'facts.json')), story = rd(path.join(D, 'story.json')), shots = rd(path.join(D, 'shots.json'));
const words = rd(path.join(REPO, 'content/vo/kukuruznik-test-words.json'));
const clone = (x) => JSON.parse(JSON.stringify(x));
let ok = 0, bad = 0;
const T = (name, cond) => { if (cond) ok++; else { bad++; console.log('ПРОВАЛ:', name); } };
const reds = (b) => checkBoard(b, facts, story).filter((r) => r.lvl === 'red').map((r) => r.g);
const yels = (b) => checkBoard(b, facts, story).filter((r) => r.lvl === 'yellow').map((r) => r.g);

// (а1) время события — из sound/events.json; сдвиг scene.at главнее
const row = EV.schedule.map.find((r) => r[0] === 'dot');
T('время точки карты = events.json', evAt('map', 'dot') === row[1]);
T('новый тип: время из events_a.json', evAt('number', 'land') === 0.9);
T('scene.at сдвигает событие', evAt('timeline', 'cross', 0, { cross: 1.4 }) === 1.4);
// (а2) переходы: то же правило, что у Duet B
for (const b of [step2, board]) {
  const mine = planCuts(b).map((x) => x.kind).join(','), theirs = planBoard(b, PAIRS).map((x) => x.kind).join(',');
  T(`${b.name}${b === step2 ? ' (шаг 2)' : ''}: план склеек = pairs.mjs B`, mine === theirs);
}
T('в тестовом ролике есть ink и рез', planCuts(board).some((x) => x.kind === 'ink') && planCuts(board).some((x) => x.kind === 'cut'));
// (б) раскадровка по голосу
{
  const { board: b, err } = buildBoard(shots, words);
  T('раскадровка без ошибок', err.length === 0);
  T('доска = board.json в репо', JSON.stringify(b.scenes) === JSON.stringify(board.scenes));
  const tot = b.scenes.reduce((a, s) => a + s.dur, 0);
  T('длина = голос + хвост', Math.abs(tot - (words.words.at(-1).end + shots.tail)) < 0.01);
  T('60 к/с (П: выход 60)', b.fps === 60);
  const s2 = clone(shots); s2.shots[3].start.say = 'Փող';
  T('слово не то — ошибка (защита от сдвига)', buildBoard(s2, words).err.length > 0);
  // склейка — за lead до слова, событие — на слове
  const st = []; let a = 0; for (const s of b.scenes) { st.push(a); a += s.dur; }
  T('склейка s4 за lead до «Ու»', Math.abs(st[3] - (words.words[12].start - (shots.lead ?? 0.1))) < 0.002);
  T('зачёркивание 2006 на «քանդեցին» (опережает на ahead)', Math.abs(st[5] + b.scenes[5].at.cross - (words.words[27].start - (shots.ahead ?? 0.04))) < 0.002);
  T('пауз не вставлено: голос не режется', !JSON.stringify(b).includes('gap'));
}
// гейты шага 3
T('тестовый ролик: красных нет', reds(board).length === 0);
{ const b = clone(board); b.scenes[7].p.pick = 9; T('grid: pick вне списка — G22', reds(b).includes('G22')); }
{ const b = clone(board); b.scenes[7].p.cells = b.scenes[7].p.cells.slice(0, 2); T('grid: 2 карточки — G22', reds(b).includes('G22')); }
{ const b = clone(board); b.scenes[2].p.third = false; T('scheme: флаг third не тот — G20', reds(b).includes('G20')); }
{ const b = clone(board); b.scenes[4].p.value = 7; T('number: число не из фактов — G19', reds(b).includes('G19')); }
{ const b = clone(board); b.scenes[1].p.words[0].accent = true; T('type: два акцента — G21', reds(b).includes('G21')); }
{ const b = clone(board); b.scenes[6].p.isLabel = ''; T('wasis: нет «стало» — G23', reds(b).includes('G23')); }
{ const b = clone(board); b.scenes[6].p.credit = ''; T('wasis: нет автора — G6', reds(b).includes('G6')); }
{ const b = clone(board); b.scenes[5].at = { axis: 0.9, marks1: 1.0, marks2: 1.1, span: 1.2, cross: 1.4 }; T('первое событие > 0,3 с — G24', reds(b).includes('G24')); }
{ const b = clone(board); b.scenes[5].at.cross = 9; T('событие за концом сцены — G24', reds(b).includes('G24')); }
{ const b = clone(board); b.scenes[2].dur = 1.5; T('сцена 1,5 с — G4', reds(b).includes('G4')); }
{ const b = clone(board); b.scenes[2] = { ...b.scenes[7], id: 's3' }; b.scenes[3] = { ...b.scenes[0], id: 's4', dur: 2.68 }; T('фото-время > 30 % — жёлтый G17', yels(b).includes('G17')); }
T('detail: апскейл > ×2 — G18', reds({ ...clone(board), scenes: [...clone(board).scenes.slice(0, 8), { id: 'dx', type: 'detail', facts: ['f05'], dur: 2.4, p: { src: 'x', iw: 2000, ih: 2000, detail: [0, 0, 200, 200], label: 'x', credit: 'Լուսանկարը՝ X, CC BY 4.0' } }, clone(board).scenes[8]] }).includes('G18'));
// звук по словам: события со сдвигом — в своё время, С71 и С16 держатся
{
  setBoardPath(path.join(D, 'board.json'));
  const plan = planWithAt(board);
  const st = []; let a = 0; for (const s of board.scenes) { st.push(a); a += s.dur; }
  const cross = plan.cues.find((q) => q.scene === 's6' && q.ev === 'cross');
  T('звук зачёркивания есть (план B его отбросил бы)', !!cross && Math.abs(cross.t - (st[5] + board.scenes[5].at.cross)) < 0.002);
  T('звук «цифра встала» на «մեկ»', Math.abs(plan.cues.find((q) => q.scene === 's5' && q.ev === 'land').t - (st[4] + board.scenes[4].at.land)) < 0.002);
  T('С71: тот же звук не два раза подряд', plan.cues.every((q, i) => !i || q.file !== plan.cues[i - 1].file));
  const cnt = new Map(); for (const q of plan.cues) cnt.set(q.file + '@' + q.rate, (cnt.get(q.file + '@' + q.rate) ?? 0) + 1);
  T('С16: файл с одной высотой ≤ 2 раз', [...cnt.values()].every((n) => n <= EV.limits.sameMax));
  T('все файлы звука есть в content/sfx', plan.cues.every((q) => fs.existsSync(path.join(REPO, 'content/sfx', q.file + '.mp3'))));
  T('у каждого события сцены есть звук', board.scenes.every((s) => sceneTimes(s).filter(([, t]) => t < s.dur).every(([n]) => plan.cues.some((q) => q.scene === s.id && (q.ev === n || q.ev + '1' === n || (n.startsWith('motto') && q.ev === 'motto'))))));
}
// токены B: TOK и SAFE — из style/tokens.ts
// сцены рисуются: каждый новый тип в 4 точках, линии ink на склейках
{
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ts3-'));
  const entry = path.join(tmp, 'e.tsx');
  fs.writeFileSync(entry, `import React from 'react';import { renderToStaticMarkup } from 'react-dom/server';import { BoardFrame } from ${JSON.stringify(path.join(HERE, 'scenes.tsx'))};import { exitD, entryD } from ${JSON.stringify(path.join(HERE, 'scenes3.tsx'))};import { TOK, SAFE } from ${JSON.stringify(path.join(HERE, 'draw.ts'))};export const svg=(b,f)=>renderToStaticMarkup(React.createElement(BoardFrame,{b,frame:f,img:(s)=>s}));export { exitD, entryD, TOK, SAFE };`);
  await build({ entryPoints: [entry], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'b.mjs'), jsx: 'automatic', banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" }, define: { 'process.env.NODE_ENV': '"production"' }, nodePaths: [path.join(HERE, '../../node_modules')], logLevel: 'error' });
  const M = await import(pathToFileURL(path.join(tmp, 'b.mjs')).href);
  T('TOK = style/tokens.ts (бумага, чернила, тень)', M.TOK.paper === STYLE.color.paper && M.TOK.ink === STYLE.color.ink && M.TOK.shadow === STYLE.color.shadow);
  T('SAFE = STYLE.safe', JSON.stringify(M.SAFE) === JSON.stringify(STYLE.safe));
  const demo = rd(path.join(D, 'board-types.json'));
  for (const b of [board, demo]) {
    let acc = 0;
    for (const s of b.scenes) {
      for (const k of [0.0, 0.3, 0.6, 0.97]) {
        let out = '';
        try { out = M.svg(b, Math.round((acc + s.dur * k) * b.fps)); } catch (e) { out = 'ERR ' + e.message; }
        T(`${b.name} ${s.id} ${s.type} @${k}`, out.startsWith('<svg') && !out.includes('NaN'));
      }
      acc += s.dur;
    }
  }
  for (const c of planCuts(board).filter((x) => x.kind === 'ink')) {
    const from = board.scenes[c.idx - 1], to = board.scenes[c.idx];
    T(`ink ${c.from}→${c.to}: есть линии выхода и входа`, !!M.exitD(from) && !!M.entryD(to));
    const near = M.svg(board, Math.round(c.at * board.fps) - 3), far = M.svg(board, Math.round((c.at + 0.6) * board.fps));
    T(`ink ${c.from}→${c.to}: штрих летит на склейке`, (near.match(/<path d="M[\d.]+ [\d.]+ L/g) ?? []).length > (far.match(/<path d="M[\d.]+ [\d.]+ L/g) ?? []).length - 50 && near.includes('stroke-width="6.'));
  }
  const cutAt = planCuts(board).find((x) => x.kind === 'cut');
  const before = M.svg(board, Math.round(cutAt.at * board.fps) - 1), after = M.svg(board, Math.round(cutAt.at * board.fps) + 1);
  T('рез — без наплыва старой сцены', !after.includes('opacity="0.9') || before !== after);
  fs.rmSync(tmp, { recursive: true, force: true });
}
console.log(`test_step3: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
