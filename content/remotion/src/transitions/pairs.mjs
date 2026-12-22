// Монтажёр, шаг 2 (Duet B, 19.12): переходы по парам «откуда → куда» — данные в pairs.json, здесь правило выбора и план ролика.
//   node content/remotion/src/transitions/pairs.mjs content/studio/ИМЯ/board.json [--json]   # план склеек; код 1 — неизвестный вид, переход вне 0,3–0,5 с или чёрный
// Правило пары (прямого реза нет с 20.12 — всё въезжает с инерцией): если сцена входит ЛИНИЕЙ (улица карты, ось времени, подчёркивание финала), а уходящая сцена кончается штрихом
// (обвод, ось, маркер), — ink: штрих перетекает в линию. Если входит ПРЕДМЕТ (фото, полоса документа) — push: предмет въезжает
// с инерцией 0,35 с, звук въезда — свист вокруг склейки.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const PAIRS = JSON.parse(fs.readFileSync(path.join(HERE, 'pairs.json'), 'utf8'));
export const TYPES = Object.keys(PAIRS.entry);

/** Переход между типами сцен: { kind, dur, from, to, exit, entry, why }. */
export const transitionFor = (from, to, P = PAIRS) => {
  const key = `${from}>${to}`;
  if (P.override[key]) return { ...P.override[key], from, to, why: 'override' };
  const exit = P.exit[from], entry = P.entry[to];
  if (exit && P.lineEntries.includes(entry)) return { kind: 'ink', dur: P.kinds.ink.dur, from, to, exit, entry, why: `${exit} → ${entry}` };
  return { kind: 'push', dur: P.kinds.push.dur, from, to, exit, entry, why: entry ? `входит предмет (${entry}) — въезжает с инерцией` : 'нечем перетекать — въезд с инерцией' };
};

/** Все пары разных типов (одинаковые подряд запрещены П21). */
export const allPairs = (P = PAIRS) => {
  const T = Object.keys(P.entry), out = [];
  for (const a of T) for (const b of T) if (a !== b && a !== 'final') out.push(transitionFor(a, b, P));
  return out;
};

/** План склеек доски: время склейки (с), пара, вид, длина; сцена может задать "trans": {"kind","dur","breath"}. */
export const planBoard = (b, P = PAIRS) => {
  const sc = b.scenes ?? [];
  let t = 0;
  const out = [];
  sc.forEach((s, i) => {
    t += s.dur;
    if (i === sc.length - 1) return;
    const nx = sc[i + 1];
    const base = transitionFor(s.type, nx.type, P);
    const tr = nx.trans ? { ...base, ...nx.trans, why: 'trans сцены ' + (nx.id ?? i + 1) } : base;
    out.push({ at: +t.toFixed(3), ...tr, from: s.id ?? i, to: nx.id ?? i + 1, fromType: s.type, toType: nx.type });
  });
  return out;
};

/** Нарушения: вид из pairs.json, переход 0,3–0,5 с (Нарек 20.12), без затемнения и чёрного (П71). С11 и С12 сняты советником 19.12. */
export const checkPlan = (plan, P = PAIRS) => {
  const bad = [];
  for (const x of plan) {
    if (!P.kinds[x.kind]) bad.push(`${x.from}→${x.to}: вида «${x.kind}» нет в pairs.json`);
    if ((x.dur < 0.3 - 1e-9 || x.dur > 0.5 + 1e-9) && !x.breath) bad.push(`${x.from}→${x.to}: переход ${x.dur} с вне 0,3–0,5 с`);
    if (/dark|black|fade|dip/.test(x.kind) || x.darken) bad.push(`${x.from}→${x.to}: затемнение или чёрный кадр (П71)`);
  }
  return bad;
};

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const f = process.argv[2];
  if (!f) { console.log('node pairs.mjs board.json [--json] | --table'); process.exit(0); }
  if (f === '--table') { for (const x of allPairs()) console.log(`${x.from} → ${x.to}: ${x.kind}${x.dur ? ' ' + x.dur + ' с' : ''} (${x.why})`); process.exit(0); }
  const b = JSON.parse(fs.readFileSync(f, 'utf8'));
  const plan = planBoard(b), bad = checkPlan(plan);
  if (process.argv.includes('--json')) console.log(JSON.stringify({ plan, bad }, null, 1));
  else { for (const x of plan) console.log(`${x.at.toFixed(2)} с  ${x.from} → ${x.to} (${x.fromType} → ${x.toType}): ${x.kind} (${x.why})`); for (const m of bad) console.log('КРАСНЫЙ ' + m); }
  process.exit(bad.length ? 1 : 0);
}
