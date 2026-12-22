#!/usr/bin/env node
// Монтажёр, шаг 2: гейты доски (board.json) ДО рендера — секунды, без браузера. Красное = код 1.
//   node content/remotion/src/scenes/board_check.mjs content/studio/kukuruznik-test/board.json [--json]
// Номера G* — временные, до книги правил Duet B (docs/STUDIO-RULES.md + studio_gates): там им дадут общие номера.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { TYPES, FIRST_EVENT, photoGeom, checkFx, PHOTO_TYPES, DRAWN_SCHEMES } from './grammar.mjs';
import { checkStep3 } from './check3.mjs';

const RED = 'red', YEL = 'yellow';

/** Проверить доску. facts — content/studio/ИМЯ/facts.json (или null), story — story.json (или null). */
export const checkBoard = (b, facts = null, story = null) => {
  const out = [];
  const add = (lvl, g, msg) => out.push({ lvl, g, msg });
  const sc = b.scenes ?? [];
  const total = sc.reduce((a, s) => a + s.dur, 0);
  if (!sc.length) { add(RED, 'G0', 'в доске нет сцен'); return out; }
  const fnums = new Map();   // id факта → числа/годы
  for (const f of facts?.facts ?? []) fnums.set(f.id, [...(f.numbers ?? []), ...(f.years ?? []).map((y) => parseInt(y, 10)).filter((x) => !isNaN(x))]);
  const allNums = new Set([...fnums.values()].flat());
  sc.forEach((s, i) => {
    const at = `${s.id ?? i} (${s.type})`;
    if (!TYPES.includes(s.type)) add(RED, 'G1', `${at}: тип не из грамматики (${TYPES.join(', ')})`);
    if (i && sc[i - 1].type === s.type) add(RED, 'G2', `${at}: тот же тип, что у предыдущей сцены`);
    if (s.dur < 2.0 || s.dur > 6.0) add(RED, 'G4', `${at}: длина ${s.dur} с вне 2,0–6,0`);
    if ((FIRST_EVENT[s.type] ?? 1) > 0.3) add(RED, 'G5', `${at}: первое событие позже 0,3 с`);
    if (s.type !== 'final' && !(s.facts ?? []).length) add(RED, 'G9', `${at}: у сцены нет фактов (facts)`);
    for (const id of s.facts ?? []) if (facts && !fnums.has(id)) add(RED, 'G9', `${at}: факта ${id} нет в facts.json`);
    const p = s.p ?? {};
    if (PHOTO_TYPES.includes(s.type) && s.type !== 'photo' && (!p.credit || !/CC|PD|общественн|public domain/i.test(p.credit) || p.credit.length < 12)) add(RED, 'G6', `${at}: нет подписи автора и лицензии`);
    if (s.type === 'photo') {
      if (!p.credit || !/CC|PD|общественн|public domain/i.test(p.credit) || p.credit.length < 12) add(RED, 'G6', `${at}: нет подписи автора и лицензии`);
      const [x0, y0, x1, y1] = p.subject ?? [];
      if (!(x0 >= 0 && y0 >= 0 && x1 <= p.iw && y1 <= p.ih && x1 > x0 && y1 > y0)) add(RED, 'G7', `${at}: рамка предмета вне фото`);
      else {
        const g = photoGeom(p);
        if (g.zMax < (p.zoom ?? 1.3) - 1e-6) add(YEL, 'G7', `${at}: наезд урезан до ×${g.zMax.toFixed(2)} (×${p.zoom ?? 1.3} обрезал бы предмет)`);
        const dIn = p.detail && p.detail[0] >= x0 - 1 && p.detail[1] >= y0 - 1 && p.detail[2] <= x1 + 1 && p.detail[3] <= y1 + 1;
        if (!dIn) add(YEL, 'G7', `${at}: деталь не внутри предмета`);
        const ph = g.f.h * g.f.w / (1080 * 1920);
        if (ph < 0.18) add(YEL, 'G7', `${at}: фото занимает ${(ph * 100).toFixed(0)} % кадра`);
      }
      if ((p.label ?? '').length > 18) add(YEL, 'G10', `${at}: подпись детали длиннее 18 знаков`);
    }
    if (s.type === 'map') {
      if (p.source === 'osm') { if (!/OpenStreetMap/.test(p.credit ?? '© OpenStreetMap')) add(RED, 'G8', `${at}: карта OSM без «© OpenStreetMap»`); }
      else add(b.release ? RED : YEL, 'G8', `${at}: карта — заглушка (source ${p.source ?? '?'}), нужен osm.json`);
      if (!p.target?.label) add(RED, 'G8', `${at}: у точки нет подписи`);
    }
    if (s.type === 'timeline') {
      const own = new Set((s.facts ?? []).flatMap((id) => fnums.get(id) ?? []));
      for (const m of p.marks ?? []) if (facts && !own.has(m.year)) add(RED, 'G11', `${at}: год ${m.year} не из фактов сцены`);
      for (const y of p.span ?? []) if (facts && !own.has(y) && !allNums.has(y)) add(RED, 'G11', `${at}: год отрезка ${y} не из фактов`);
      if (p.counter) {
        const diff = p.span ? p.span[1] - p.span[0] : null;
        if (p.counter.to !== diff && !allNums.has(p.counter.to)) add(RED, 'G11', `${at}: счётчик ${p.counter.to} не из фактов и не разность отрезка`);
      }
      if (p.cross != null && !(p.marks ?? []).some((m) => m.year === p.cross)) add(RED, 'G11', `${at}: зачёркнут год без отметки`);
    }
    if (s.type === 'document') {
      if (!p.source) add(RED, 'G12', `${at}: у документа нет источника`);
      if (!(p.lines ?? []).some((l) => l.mark)) add(RED, 'G12', `${at}: нет слов под маркер`);
      if ((p.lines ?? []).length > 7) add(YEL, 'G12', `${at}: больше 7 строк`);
    }
    if (s.type === 'final' && (p.motto ?? '').split(/\s+/).length > 5) add(RED, 'G10', `${at}: финал длиннее 5 слов`);
  });
  const photo = sc.filter((s) => s.type === 'photo').reduce((a, s) => a + s.dur, 0);
  if (photo / total > 0.25 + 1e-9) add(RED, 'G3', `фото ${(photo / total * 100).toFixed(1)} % времени (> 25 %)`);
  if (!sc.some((s) => DRAWN_SCHEMES.includes(s.type))) add(RED, 'G13', 'нет ни одной рисованной схемы (карта, линия времени, документ, схема, число)');
  if (sc[0].type !== 'photo') add(YEL, 'G14', 'кадр 0 — не здание целиком (нижняя планка r12)');
  if (sc[sc.length - 1].type !== 'final') add(RED, 'G14', 'последняя сцена — не финал');
  if (story) {
    const [lo, hi] = story.target_sec ?? [20, 35];
    if (total < lo - 0.5 || total > hi + 0.5) add(YEL, 'G15', `длина ${total.toFixed(1)} с вне цели ${lo}–${hi} с`);
    const covered = new Set(sc.flatMap((s) => s.beats ?? []));
    for (const bt of story.beats ?? []) if (!covered.has(bt.id)) add(RED, 'G16', `фраза ${bt.id} без сцены`);
    const order = sc.flatMap((s) => s.beats ?? []).map((id) => (story.beats ?? []).findIndex((x) => x.id === id));
    if (order.some((v, i) => i && v < order[i - 1])) add(RED, 'G16', 'сцены идут не по порядку фраз');
  }
  out.push(...checkStep3(b, facts));
  out.push(...checkFx(b, (f) => fs.existsSync(path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..', f))));
  return out;
};

if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
  const f = path.resolve(process.argv.slice(2).find((a) => a.endsWith('.json')));
  const b = JSON.parse(fs.readFileSync(f, 'utf8'));
  const dir = path.dirname(f);
  const rd = (n) => (fs.existsSync(path.join(dir, n)) ? JSON.parse(fs.readFileSync(path.join(dir, n), 'utf8')) : null);
  const res = checkBoard(b, rd('facts.json'), rd(b.story ?? 'story.json'));
  if (process.argv.includes('--json')) console.log(JSON.stringify(res, null, 1));
  else {
    const total = b.scenes.reduce((a, s) => a + s.dur, 0);
    console.log(`${b.name}: ${b.scenes.length} сцен, ${total.toFixed(1)} с; красных ${res.filter((r) => r.lvl === RED).length}, жёлтых ${res.filter((r) => r.lvl === YEL).length}`);
    for (const r of res) console.log(`${r.lvl === RED ? 'КРАСНЫЙ' : 'жёлтый '} ${r.g}: ${r.msg}`);
  }
  process.exit(res.some((r) => r.lvl === RED) ? 1 : 0);
}
