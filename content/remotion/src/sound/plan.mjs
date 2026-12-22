// Монтажёр, шаг 2 (Duet B, 19.12): звуковой план ролика из board.json по карте events.json.
//   node content/remotion/src/sound/plan.mjs content/studio/ИМЯ/board.json [--json]   # код 1 — нарушение звуковых правил
// План — список звуков (время, событие, файл, высота, db от голоса) и уровень музыки по ролям истории. Его собирает сборка шага 3.
// Проверки: каждое событие озвучено (С31), один файл с одной высотой ≤ 2 раз (С16), удар на склейке ≤ 30 % склеек (С15),
// ≥ 2 J-cut (С14), звук не громче «голос − 9 dB» (С43), звуки не ближе minGap друг к другу (кроме J-cut на склейке).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { planBoard } from '../transitions/pairs.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const EV = JSON.parse(fs.readFileSync(path.join(HERE, 'events.json'), 'utf8'));
const STYLE_SRC = fs.readFileSync(path.join(HERE, '..', 'style', 'tokens.ts'), 'utf8');
export const STYLE = JSON.parse(STYLE_SRC.slice(STYLE_SRC.indexOf('// STYLE:begin') + 14, STYLE_SRC.indexOf('// STYLE:end')));

/** События сцены (с от её начала) по расписанию типа; scene.at сдвигает событие под слово голоса (имя или имя1 для серии). */
export const sceneEvents = (s, E = EV) => {
  const out = [];
  const p = s.p ?? {};
  const at0 = s.at ?? {};
  const AT = (name, t) => (typeof at0[name] === 'number' ? at0[name] : t);
  for (const [name, at, cat, ...opt] of E.schedule[s.type] ?? []) {
    const cond = opt.find((o) => o.startsWith('if:'));
    if (cond && !p[cond.slice(3)]) continue;
    const file = (opt.find((o) => o.startsWith('file:')) ?? '').slice(5) || null;   // «a|b» — по очереди
    if (at === 'marks') {
      const n = (p.marks ?? []).length;
      (p.marks ?? []).forEach((_, i) => out.push({ ev: `${name}${i + 1}`, at: AT(`${name}${i + 1}`, 0.55 + i * (0.9 / Math.max(1, n - 1))), cat, file }));
    } else if (at === 'marked') {
      (p.lines ?? []).filter((l) => l.mark).forEach((_, r) => out.push({ ev: `${name}${r + 1}`, at: AT(`${name}${r + 1}`, 0.75 + r * 0.35), cat, file }));
    } else out.push({ ev: name, at: AT(name, typeof at0[name + '1'] === 'number' ? at0[name + '1'] : at), cat, file });
  }
  return out.filter((e) => e.at < s.dur);
};

/** Звуковой план доски. */
export const planSound = (b, E = EV) => {
  const cues = [], used = new Map();
  let last = null;   // С71: один и тот же звук два события подряд не идёт
  const pick = (cat, want) => {
    const wants = (want ?? '').split('|').filter(Boolean);
    const rest = E.categories[cat].files.filter((f) => !wants.includes(f));
    // нужные файлы — во всех высотах (С16 разрешает «rate»), потом остальные файлы категории
    const order = [...E.limits.rates.flatMap((r) => wants.map((f) => [f, r])), ...E.limits.rates.flatMap((r) => rest.map((f) => [f, r]))];
    for (const [f, rate] of order) {
      const k = `${f}@${rate}`;
      if ((used.get(k) ?? 0) < E.limits.sameMax && f !== last) { used.set(k, (used.get(k) ?? 0) + 1); last = f; return { file: f, rate }; }
    }
    return { file: order[0][0], rate: 1.0, over: true };
  };
  // сначала все запросы звука по времени, потом выбор файлов по порядку — так «не два раза подряд» (С71) считается по времени
  const req = [];
  let t0 = 0;
  const starts = [];
  for (const s of b.scenes ?? []) {
    starts.push(t0);
    for (const e of sceneEvents(s, E)) req.push({ t: +(t0 + e.at).toFixed(3), scene: s.id, ev: e.ev, cat: e.cat, want: e.file });
    t0 += s.dur;
  }
  // склейки: ink — свист вокруг склейки; рез — отдельный звук-ввод на jLead раньше склейки (J-cut, С14),
  // а звук самого события следующей сцены остаётся на его кадре (синхрон ±1 кадр, П60)
  const cuts = planBoard(b);
  for (const c of cuts) {
    const [how, lead] = E.transition[c.kind] ?? E.transition.cut;
    const cat = how === 'lead' ? 'paper' : how;
    req.push({ t: +(c.at + lead).toFixed(3), scene: `${c.from}>${c.to}`, ev: how === 'lead' ? 'lead-in' : 'trans-' + c.kind, cat,
      want: null, soft: true, ...(how === 'lead' ? { jcut: true } : {}) });
  }
  req.sort((a, z) => a.t - z.t);
  for (const r of req) {
    const { file, rate, over } = pick(r.cat, r.want);
    cues.push({ t: r.t, scene: r.scene, ev: r.ev, cat: r.cat, file, rate, db: E.db[r.cat], fade: STYLE.sound.sfxFadeIn, over: !!over,
      ...(r.jcut ? { jcut: true } : {}), ...(r.soft ? { soft: true } : {}) });
  }
  cues.sort((a, z) => a.t - z.t);
  // тесно: звук ближе minGap к предыдущему — на нижний край громкости (−18, С71) и отмечен; не выкидываем: событие озвучено (С31)
  for (let i = 1; i < cues.length; i++) if (cues[i].t - cues[i - 1].t < E.limits.minGap && !cues[i].jcut && !cues[i - 1].soft && !["final", "logo", "hit"].includes(cues[i].cat)) { cues[i].db = Math.min(cues[i].db, E.limits.dbRange[0]); cues[i].dense = true; }
  // музыка по ролям: время роли — начало первой сцены, где есть её фраза
  const story = b.story ? safeStory(b) : null;
  const roleAt = [];
  if (story) {
    const roleOf = new Map((story.beats ?? []).map((x) => [x.id, x.role]));
    (b.scenes ?? []).forEach((s, i) => (s.beats ?? []).forEach((bt, j) => {
      const r = roleOf.get(bt); const t = starts[i] + (j * s.dur) / (s.beats.length || 1);
      if (r && !roleAt.find((x) => x.role === r)) roleAt.push({ role: r, t: +t.toFixed(2), level: E.music.arc[r] ?? 0.6 });
    }));
  }
  // подъём: за 0,6 с до поворота и раскрытия — мягкий подъём (музыка по дуге, events.json music.riseBefore)
  for (const m of roleAt) if ((E.music.riseBefore ?? []).includes(m.role) && m.t >= 0.6) {
    const { file, rate } = pick('rise');
    cues.push({ t: +(m.t - 0.6).toFixed(3), scene: 'arc', ev: 'rise-' + m.role, cat: 'rise', file, rate, db: E.db.rise, fade: STYLE.sound.sfxFadeIn });
  }
  cues.sort((a, z) => a.t - z.t);
  return { cues, cuts, music: roleAt, total: +t0.toFixed(3) };
};

let _boardPath = null;
const safeStory = (b) => {
  try { return JSON.parse(fs.readFileSync(path.join(path.dirname(_boardPath ?? '.'), b.story), 'utf8')); } catch { return null; }
};
export const setBoardPath = (p) => { _boardPath = p; };

/** Проверки плана. */
export const checkSound = (b, plan, E = EV) => {
  const bad = [];
  for (const s of b.scenes ?? []) for (const e of sceneEvents(s, E)) {
    if (!plan.cues.some((q) => q.scene === s.id && q.ev === e.ev)) bad.push(`${s.id}: событие ${e.ev} без звука (С31)`);
  }
  const cnt = new Map();
  for (const q of plan.cues) cnt.set(`${q.file}@${q.rate}`, (cnt.get(`${q.file}@${q.rate}`) ?? 0) + 1);
  for (const [k, n] of cnt) if (n > E.limits.sameMax) bad.push(`звук ${k} ${n} раз > ${E.limits.sameMax} (С16)`);
  const hits = plan.cuts.filter((c) => plan.cues.some((q) => q.cat === 'hit' && Math.abs(q.t - c.at) <= 0.1));
  if (plan.cuts.length && hits.length / plan.cuts.length > E.limits.hitShare + 1e-9) bad.push(`удар на ${hits.length} из ${plan.cuts.length} склеек > 30 % (С15)`);
  const fps = b.fps ?? STYLE.motion.fps, tol = (E.limits.sync ?? 1) / fps + 1e-6;
  let t0 = 0;
  for (const s of b.scenes ?? []) {
    for (const e of sceneEvents(s, E)) {
      const q = plan.cues.find((x) => x.scene === s.id && x.ev === e.ev);
      if (q && Math.abs(q.t - (t0 + e.at)) > tol) bad.push(`${s.id} ${e.ev}: звук на ${q.t} с, кадр на ${(t0 + e.at).toFixed(3)} с — дальше ±${E.limits.sync ?? 1} кадра (П60)`);
    }
    t0 += s.dur;
  }
  const j = plan.cues.filter((q) => q.jcut).length;
  if (plan.cuts.length >= E.limits.jcutMin && j < E.limits.jcutMin) bad.push(`J-cut ${j} < ${E.limits.jcutMin} (С14)`);
  for (const q of plan.cues) if (q.db > -STYLE.sound.sfxUnderVoiceDb) bad.push(`${q.scene} ${q.ev}: ${q.db} dB громче «голос − ${STYLE.sound.sfxUnderVoiceDb}» (С43)`);
  for (const q of plan.cues) if (q.db < E.limits.dbRange[0] || q.db > E.limits.dbRange[1]) bad.push(`${q.scene} ${q.ev}: ${q.db} dB вне ${E.limits.dbRange.join('…')} к голосу (С71)`);
  plan.cues.forEach((q, i) => { if (i && q.file === plan.cues[i - 1].file) bad.push(`${q.scene} ${q.ev}: тот же звук ${q.file}, что у события перед ним (С71)`); });
  for (const q of plan.cues) if (!fs.existsSync(path.join(HERE, '..', '..', '..', 'sfx', q.file + '.mp3')) && !KNOWN.has(q.file)) bad.push(`файла ${q.file} нет в content/sfx/SOURCES.md`);
  return bad;
};
const SRC = (() => { try { return fs.readFileSync(path.join(HERE, '..', '..', '..', 'sfx', 'SOURCES.md'), 'utf8'); } catch { return ''; } })();
const KNOWN = new Set([...SRC.matchAll(/\b([a-z_]+(?:\/[a-z_]+)?-\d)\b/g)].map((m) => m[1]));

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const f = process.argv[2];
  if (!f) { console.log('node plan.mjs board.json [--json]'); process.exit(0); }
  setBoardPath(path.resolve(f));
  const b = JSON.parse(fs.readFileSync(f, 'utf8'));
  const plan = planSound(b), bad = checkSound(b, plan);
  if (process.argv.includes('--json')) console.log(JSON.stringify({ ...plan, bad }, null, 1));
  else {
    for (const q of plan.cues) console.log(`${q.t.toFixed(2).padStart(6)} с  ${String(q.scene).padEnd(6)} ${q.ev.padEnd(12)} ${q.cat.padEnd(6)} ${q.file}${q.rate !== 1 ? ' ×' + q.rate : ''} ${q.db} dB${q.jcut ? ' J-cut' : ''}${q.dense ? ' (тесно)' : ''}`);
    console.log('музыка:', plan.music.map((m) => `${m.role} ${m.t} с → ${m.level}`).join(', ') || 'нет story.json');
    for (const m of bad) console.log('КРАСНЫЙ ' + m);
    console.log(`звуков ${plan.cues.length}, склеек ${plan.cuts.length}, ${(plan.cues.length / plan.total).toFixed(2)} в секунду`);
  }
  process.exit(bad.length ? 1 : 0);
}
