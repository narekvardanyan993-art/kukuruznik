#!/usr/bin/env node
// A-СТ4 (Duet A, 20.12): самопроверка «ПРАВКИ НАРЕКА (20.12 01:20)» п. 1–5 (часть Duet A).
//   node content/remotion/src/scenes/test_st4.mjs   — код 1, если есть провал
// mp4-часть (реальная плавность, скорость против рилсов Нарека) — ruler_a.py по готовому ролику.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { build } from 'esbuild';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { MOTION, boardMotion, boardSpeed } from './motion3.mjs';
import { buildBoard, buildSubs, splitThought, wrap, REPO } from './storyboard.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
let ok = 0, all = 0;
const T = (name, cond) => { all++; if (cond) ok++; else console.log('ПРОВАЛ: ' + name); };
const rd = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const D = path.join(REPO, 'content/studio/kukuruznik-test');
const shots = rd(path.join(D, 'shots.json'));
const words = rd(path.join(REPO, shots.voice.words));
const { board: b, err } = buildBoard(shots, words);
T('доска собирается', err.length === 0);

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'st4-'));
const entry = path.join(tmp, 'e.tsx');
fs.writeFileSync(entry, `import React from 'react';\nimport { renderToStaticMarkup } from 'react-dom/server';\nimport { BoardFrame } from ${JSON.stringify(path.join(HERE, 'scenes.tsx'))};\nexport { twos, writeK, prog, easeOut, entryDur, ENTRY } from ${JSON.stringify(path.join(HERE, 'draw.ts'))};\nexport const svg = (b, f) => renderToStaticMarkup(React.createElement(BoardFrame, { b, frame: f, img: (s) => s }));\n`);
await build({ entryPoints: [entry], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'e.mjs'), jsx: 'automatic', banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" }, define: { 'process.env.NODE_ENV': '"production"' }, nodePaths: [path.join(HERE, '../../node_modules')], logLevel: 'error' });
const M = await import(pathToFileURL(path.join(tmp, 'e.mjs')).href);

// п. 1 — без «на двойках»: время рисованного = время кадра, письмо меняется каждый кадр
T('twos отменено (тождество)', [0.013, 0.5, 1.2345].every((t) => M.twos(t) === t));
{ const a = M.writeK(1 / 60 * 3, 0, 0.4), c = M.writeK(1 / 60 * 4, 0, 0.4); T('письмо меняется на соседних кадрах', c > a); }
{ let same = 0; for (let f = 0; f < 24; f++) if (M.prog(M.twos(f / 60), 0, 0.4) === M.prog(M.twos((f + 1) / 60), 0, 0.4)) same++; T('вход 0,4 с: нет повторов позы', same === 0); }
T('в сценах нет twosFps / пятикадровых поз', !/twosFps/.test(fs.readFileSync(path.join(HERE, 'scenes.tsx'), 'utf8') + fs.readFileSync(path.join(HERE, 'scenes3.tsx'), 'utf8') + fs.readFileSync(path.join(HERE, 'fx.tsx'), 'utf8')));
T('preview: последовательность кадров без concat-пересчёта (баг ≈ 24 к/с)', /framerate/.test(fs.readFileSync(path.join(HERE, 'preview.mjs'), 'utf8')));

// п. 2 — быстрее и смелее
T('вход элемента 0,6 с → 0,45', M.entryDur(0.6) === 0.45 && M.entryDur(1.0) === 0.45);
T('камера на всю сцену не ужимается', M.entryDur(2.5) === 2.5);
T('короткий удар не растягивается', M.entryDur(0.12) === 0.12);
T('экспонента: к 30 % времени пройдено ≥ 85 %', M.easeOut(0.3) >= 0.85);
T('мягкая посадка: к 90 % — < 100 %', M.easeOut(0.9) < 1);
const I = MOTION.inertia;
T('склейка 0,3–0,5 с', I.out + I.in >= 0.3 && I.out + I.in <= 0.5);
T('сдвиг склейки ≥ 10 % ширины', I.a >= 108 && I.b >= 108);
T('сдвиг склейки ≤ 30 % ширины', I.a <= 330 && I.b <= 330);
T('скорость на шве совпадает (2A/OUT ≈ 10·ln2·B/IN·…)', Math.abs((2 * I.a / I.out) / ((I.b * 10 * Math.LN2 / (1 - Math.pow(2, -10))) / I.in) - 1) < 0.35);
T('удар с кадра 0 ≥ 20 %', MOTION.punch.from >= 1.2);
T('дрейф ≥ 10 % масштаба', MOTION.drift.zoom >= 0.1);
T('след-призрак убран (trail = 0 на склейке)', boardMotion(b, 0, b.scenes[0].dur - 0.02).trail === 0 && boardMotion(b, 1, 0.02).trail === 0);
{ const v = boardSpeed(b, b.scenes[0].dur - 0.03); T('на уходе со сцены доска быстрая → motion blur', v >= MOTION.blur.minPxPerFrame); }
{ const v = boardSpeed(b, b.scenes[0].dur * 0.6); T('в середине сцены — без размытия', v < MOTION.blur.minPxPerFrame); }

// п. 3 — субтитры целыми мыслями
T('субтитры есть', Array.isArray(b.subs) && b.subs.length >= 6);
T('каждая плашка ≤ 3 строк', b.subs.every((s) => wrap(s.text).length <= 3));
T('плашка не короче 1 с (не мелькает)', b.subs.every((s) => s.end - s.start >= 1.0));
T('плашки по порядку, без нахлёста', b.subs.every((s, i) => i === 0 || s.start >= b.subs[i - 1].end - 1e-6));
T('текст плашек = фразы display подряд', b.subs.map((s) => s.text).join(' ').replace(/\s+/g, ' ') === shots.display.filter((_, i) => !shots.subsSkip.includes(i)).join(' ').replace(/\s+/g, ' '));
T('длинная фраза без паузы-смысла не рвётся пополам', splitThought('Աբովյանի 58 մետրանոց աշտարակը պահածոյի կափարիչներից սկսվեց։').length === 1);
{ const long = 'Իսկական մակետի համար փող չկար, ու նախագիծը հաստատեցին այդ մակետի նկարով, իսկ հետո այն երկար տարիներ կանգնած էր Աբովյանի վրա ու պտտվում էր ժամում մեկ անգամ։'; const p = splitThought(long); T('очень длинная — делится на смысловой паузе', p.length === 2 && /[,՝]$|^(ու|և|բայց|իսկ)\b/.test(p[0].trim().slice(-1) === ',' ? ',' : p[1].split(' ')[0])); }
T('девиз финала не дублируется плашкой', !b.subs.some((s) => /Չկա, բայց կա/.test(s.text)));

// п. 4 — субтитры — самый верхний слой
{ const s = b.subs[2], f = Math.round(((s.start + s.end) / 2) * b.fps), svg = M.svg(b, f);
  const i = svg.indexOf('id="subs"'); T('плашка в кадре', i > 0);
  T('после субтитров в SVG ничего не рисуется', i > 0 && (() => { const r = svg.slice(svg.lastIndexOf('<g', i)).replace('</svg>', '').replace(/<\/?(g|text|rect|tspan)[^>]*>|[^<]+/g, '').replace('</svg>', ''); if (r) console.log('  остаток:', r.slice(0, 200)); return r === ''; })());
  T('плашка непрозрачная (≥ 0,95)', /id="subs"[^]*?<rect[^>]*opacity="0\.9[5-9]/.test(svg.slice(i)));
}
// п. 5 — подписей авторов в кадре нет
{ let bad = 0; for (let f = 0; f < 25 * 60; f += 30) if (/Լուսանկար|CC BY|Wikimedia/.test(M.svg(b, f))) bad++; T('ни в одном кадре нет «Լուսանկար…/CC BY/Wikimedia»', bad === 0); }
T('авторы остались в данных для подписи поста', (b.credits ?? []).some((c) => /CC BY-SA/.test(c)));

fs.rmSync(tmp, { recursive: true, force: true });
console.log(`test_st4: ${ok}/${all}`);
process.exit(ok === all ? 0 : 1);
