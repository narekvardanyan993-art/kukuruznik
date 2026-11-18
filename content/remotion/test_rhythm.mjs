#!/usr/bin/env node
// Самопроверка монтажа v3 (plans.mjs) и проверок ритма R1–R15 (rhythm.mjs, docs/MOTION-V3.md §5):
// эталон v3-test зелёный, плохие случаи краснеют своим R, старый kuk-story-03 красный по R5 и R8, --draft не валит сборку.
//   node content/remotion/test_rhythm.mjs           (нужны node и ffmpeg в PATH — как у build_video.py)
// Плохие сценарии — в памяти, сборщику через stdin (--check --stdin): файлов не создаёт, ролики не режет.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { compilePlans } from './plans.mjs';
import { checkMotionRules, checkPlanRules, checkSoundRules, checkVoiceRules, motionStats, R } from './rhythm.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = path.resolve(HERE, '../..');
const env = { ...process.env, PATH: `${path.join(REPO, '_bin')}${path.delimiter}/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}` };
const load = (n) => JSON.parse(fs.readFileSync(path.join(REPO, 'content/scenes', `${n}.json`), 'utf8'));
const build = (S, ...flags) => {
  const r = spawnSync('node', [path.join(HERE, 'build.mjs'), '--check', '--stdin', ...flags], { input: JSON.stringify(S), encoding: 'utf8', cwd: REPO, env });
  return { code: r.status, out: (r.stdout ?? '') + (r.stderr ?? '') };
};
const edit = (fn) => { const S = load('v3-test'); fn(S); return S; };
const plan = (S, k) => S.plans[k - 1];

let bad = 0, n = 0;
const say = (ok, what, line = '') => { n++; if (!ok) bad++; console.log(`${ok ? 'да ' : 'НЕТ'} | ${what}${line ? `\n      ${String(line).trim().slice(0, 230)}` : ''}`); };

// ---------- 1. сборщик: --check по разметке планов ----------
// [что, сценарий, какое правило должно краснеть (null — зелёная), доп. флаги]
const cases = [
  ['эталон v3-test как есть', load('v3-test'), null],
  ['план 3 с в теле ролика (R1)', edit((S) => { plan(S, 3).dur = 3.0; S.story.steps[4].dur += 3.0 - 1.57; }), 'R1'],
  ['два одинаковых приёма подряд (R4)', edit((S) => { plan(S, 2).key = 'push'; plan(S, 2).dir = 'out'; }), 'R4'],
  ['«картинка в центре + зум» 1,9 с (R5)', edit((S) => { Object.assign(plan(S, 8), { key: 'iris', src: 'repo:tests/lenin/frames/lenin_1.webp', box: [190, 600, 890, 1400], text: undefined, typed: undefined, cam: [[0, 0.5, 0.5, 1], [1.934, 0.5, 0.5, 1.1, 'lin']] }); }), 'R5'],
  ['растворение 0,7 с (R7)', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; }), 'R7'],
  ['растворение 0,7 с при смене времени суток — можно', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; plan(S, 4).tod = true; }), null],
  ['первый текст на 0,6 с (R11)', edit((S) => { plan(S, 1).text_at = 0.6; }), 'R11'],
  ['два слова-акцента в плане (R14)', edit((S) => { plan(S, 4).text = '*Պատվանդանը*՝ *գրանիտից*'; }), 'R14'],
  ['текст три плана подряд на одном месте (R14)', edit((S) => { for (const k of [2, 3, 4, 5]) plan(S, k).tpos = 'top'; }), 'R14'],
  ['три приёма на весь ролик (R3)', edit((S) => { const ks = ['push', 'slam', 'iris', 'slam', 'iris', 'push', 'iris', 'slam']; S.plans.forEach((p, k) => { Object.assign(p, { key: ks[k], src: p.src ?? 'repo:tests/lenin/frames/lenin_1.webp', text: p.text ?? 'բառ *մեկ*' }); delete p.srcs; delete p.typed; }); }), 'R3'],
  ['нет такого приёма', edit((S) => { plan(S, 2).key = 'zoom'; }), 'нет такого приёма'],
  ['черновик (--draft): R7 предупреждением, сборка не красная', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; }), 'draft', ['--draft']],
];
for (const [what, S, want, flags = []] of cases) {
  const r = build(S, ...flags);
  let ok, line;
  if (want === null) { ok = r.code === 0 && !r.out.includes('ОШИБКА СБОРКИ'); line = r.out.split('\n').find((l) => l.includes('ритм R1–R15')); }
  else if (want === 'draft') { ok = r.code === 0 && /ВНИМАНИЕ[^\n]*R7/.test(r.out); line = r.out.split('\n').find((l) => l.includes('R7')); }
  else { ok = r.code === 1 && r.out.includes('ОШИБКА СБОРКИ') && (want.startsWith('R') ? new RegExp(`^- ${want} |\\(${want}\\)`, 'm').test(r.out) : r.out.includes(want)); line = r.out.split('\n').find((l) => l.startsWith(`- ${want} `) || l.includes(`(${want})`) || (!want.startsWith('R') && l.includes(want))); }
  say(ok, `${want === null ? 'зелёная ' : want === 'draft' ? 'черновик' : `краснеет ${want}`} | ${what}`, ok ? line : r.out.split('\n').slice(-6).join(' / '));
}

// ---------- 2. старый ролик kuk-story-03 (отклонён Нареком 18.11): --rhythm по сценарию и готовому mp4 ----------
{
  const mp4 = path.join(REPO, 'content/out/kuk-story-03.mp4');
  if (!fs.existsSync(mp4)) say(false, 'kuk-story-03: нет content/out/kuk-story-03.mp4 — эталон красного не проверен');
  else {
    const r = spawnSync('node', [path.join(HERE, 'build.mjs'), path.join(REPO, 'content/scenes/kuk-story-03.json'), '--rhythm'], { encoding: 'utf8', cwd: REPO, env });
    const out = (r.stdout ?? '') + (r.stderr ?? '');
    const named = /ОШИБКА СБОРКИ[^:]*: (.*)/.exec(out)?.[1] ?? '';
    say(r.status === 1 && /\bR5\b/.test(named) && /\bR8\b/.test(named), 'краснеет R5 и R8 | kuk-story-03 «картинка в центре + зум» (--rhythm)', `названы: ${named}`);
  }
}

// ---------- 3. функции напрямую (без ffmpeg) ----------
// R8–R10: та же формула, что work/motion-ref/_tools/ours.py
{
  const flat = motionStats(Array(600).fill(0.9));                                  // kuk-story-03: 0,96, живых 0 %, мёртвых 63 %
  const rs = checkMotionRules(flat).map((e) => e.r);
  say(rs.includes('R8') && rs.includes('R9'), 'краснеет R8, R9 | ролик с разницей кадров 0,9 везде', rs.join(', '));
  const live = motionStats(Array.from({ length: 600 }, (_, k) => (k % 30 < 12 ? 9 : 1.6)));
  say(checkMotionRules(live).length === 0, 'зелёная | ролик с резкими сменами каждую секунду', JSON.stringify(live));
  const stop = motionStats(Array.from({ length: 600 }, (_, k) => (k >= 200 && k < 245 ? 0.05 : 6)));
  say(checkMotionRules(stop).some((e) => e.r === 'R10'), 'краснеет R10 | стоп-кадр 1,5 с в середине', checkMotionRules(stop).map((e) => e.m).join(' / '));
  const tail = motionStats(Array.from({ length: 600 }, (_, k) => (k >= 540 ? 0.05 : 6)));
  say(!checkMotionRules(tail).some((e) => e.m.includes('стоп-кадр 2')), 'зелёная по длине стоп-кадра | стоит только финальная заставка 2 с', '');
}
// R12 по -vo.json, R13 по -events.json
{
  const vo = { voice: ['x.mp3'], silences_inside: [{ at: 3.1, dur: 0.6 }], gaps: [] };
  say(checkVoiceRules(vo).length === 1, 'краснеет R12 | тишина 0,6 с внутри голоса', checkVoiceRules(vo)[0]?.m);
  say(checkVoiceRules({ voice: ['x.mp3'], silences_inside: [], gaps: [{ from: 1, to: 2, dur: 0.2 }] }).length === 0, 'зелёная R12 | паузы ≤ 0,3 с', '');
  const sparse = { events: Array.from({ length: 6 }, (_, k) => ({ t: k * 2, type: 'pop', file: 'pop.wav' })) };
  const e13 = checkSoundRules(sparse, null, 12);
  say(e13.some((e) => e.m.includes('событий')) && e13.some((e) => e.m.includes('тишина')), 'краснеет R13 | 6 звуков на 12 с, дыры по 2 с', e13.map((e) => e.m).join(' / '));
  const dense = { events: Array.from({ length: 24 }, (_, k) => ({ t: k * 0.5, type: k === 5 ? 'stamp_1' : 'pop', file: 'f.wav' })) };
  say(checkSoundRules(dense, null, 12).length === 0, 'зелёная R13 | 2 звука в секунду, один акцент', checkSoundRules(dense, null, 12).map((e) => e.m).join(' / '));
}
// plans.mjs: значения по умолчанию из §4 и факты для R
{
  const img = () => ({ kind: 'image', path: 'x.webp', w: 768, h: 1365 });
  const PL = compilePlans(load('v3-test'), { img, warn: () => {}, fps: 60, onsets: [] });
  say(PL.errors.length === 0 && PL.plans.length === 8, 'зелёная | v3-test компилируется: 8 планов, ошибок разметки нет', PL.errors.join(' / '));
  const tin = PL.plans.find((p) => p.key === 'cutout');
  say(PL.plans[0].blur.length > 0, 'по умолчанию | push «вылет» — с размытием движения на пролёте', JSON.stringify(PL.plans[0].blur));
  say(PL.plans.every((p) => p.tin.type !== 'fade'), 'по умолчанию | ни один план не входит растворением', PL.plans.map((p) => p.tin.type).join(', '));
  say(PL.plans.find((p) => p.key === 'slam')?.lane?.word === 'գրանիտից', 'по умолчанию | у slam лента огромного слова-акцента за текстом', JSON.stringify(PL.plans.find((p) => p.key === 'slam')?.lane));
  const rr = checkPlanRules({ facts: PL.facts, dur: PL.total, events: PL.events, voice: { has: true, first: 0.1, onsets: [] } });
  say(rr.length === 0, 'зелёная | R1–R7, R11, R14, R15 по фактам v3-test (стыки — на ударах звуков плана)', rr.map((e) => e.m).join(' / '));
  say(!!tin && R.R5.maxLen === 1.0 && R.R8.mean === 2.5 && R.R1.median === 1.6, 'пороги | R1 1,6 · R5 1,0 · R8 2,5 — ровно из MOTION-V3 §5', '');
}

console.log(bad ? `\nПРОВАЛ: ${bad} из ${n}` : `\nвсе ${n} случаев как ожидалось`);
process.exit(bad ? 1 : 0);
