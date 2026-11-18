#!/usr/bin/env node
// Самопроверка монтажа v3 (plans.mjs) и проверок R1–R18 (rhythm.mjs, docs/MOTION-V3.md §5):
// эталон lenin-story-02 v3b зелёный; прошлый lenin-story-02 v3a (18.11 утро, «слишком быстро») краснеет по темпу R1/R2/R15;
// плохие случаи краснеют своим R; kuk-story-03 красный по R5 и R8; --draft не валит сборку.
//   node content/remotion/test_rhythm.mjs           (нужны node, python3 + numpy и ffmpeg в PATH — как у build_video.py)
// Плохие сценарии — в памяти, сборщику через stdin (--check --stdin): файлов не создаёт, ролики не режет.
// 18.11 (отзыв Нарека): эталон зелёного — lenin-story-02 (v3-test собран под старый быстрый темп и по новым R красный).
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { compilePlans } from './plans.mjs';
import { checkMotionRules, checkPlanRules, checkSoundRules, checkVoiceEcho, checkVoiceRules, motionStats, phrasesOf, R } from './rhythm.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = path.resolve(HERE, '../..');
const env = { ...process.env, PATH: `${path.join(REPO, '_bin')}${path.delimiter}/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}` };
const load = (n) => JSON.parse(fs.readFileSync(path.join(REPO, 'content/scenes', `${n}.json`), 'utf8'));
const OLD = path.join(HERE, 'test/lenin-story-02-v3a.json');          // прошлый эталон v3a — копия сценария, как его смотрел Нарек
const build = (S, ...flags) => {
  const r = spawnSync('node', [path.join(HERE, 'build.mjs'), '--check', '--stdin', ...flags], { input: JSON.stringify(S), encoding: 'utf8', cwd: REPO, env });
  return { code: r.status, out: (r.stdout ?? '') + (r.stderr ?? '') };
};
const edit = (fn) => { const S = load('lenin-story-02'); fn(S); return S; };
const plan = (S, k) => S.plans[k - 1];
const move = (S, k, dt) => { plan(S, k).dur += dt; plan(S, k + 1).dur -= dt; };   // сдвинуть стык k → k+1

let bad = 0, n = 0;
const say = (ok, what, line = '') => { n++; if (!ok) bad++; console.log(`${ok ? 'да ' : 'НЕТ'} | ${what}${line ? `\n      ${String(line).trim().slice(0, 230)}` : ''}`); };

// ---------- 1. сборщик: --check по разметке планов ----------
// [что, сценарий, какое правило должно краснеть (null — зелёная), доп. флаги]
const cases = [
  ['эталон lenin-story-02 v3b как есть', load('lenin-story-02'), null],
  ['прошлый lenin-story-02 v3a: 22 плана по 0,8–1,8 с (R1)', JSON.parse(fs.readFileSync(OLD, 'utf8')), 'R1'],
  ['прошлый lenin-story-02 v3a: 6,9 плана на 10 с (R2)', JSON.parse(fs.readFileSync(OLD, 'utf8')), 'R2'],
  ['прошлый lenin-story-02 v3a: резы посреди слова (R15)', JSON.parse(fs.readFileSync(OLD, 'utf8')), 'R15'],
  ['план 1,6 с в теле ролика (R1)', edit((S) => { move(S, 7, -2.8); }), 'R1'],
  ['стык посреди фразы, у её края (R15)', edit((S) => { move(S, 2, 0.5); }), 'R15'],
  ['два одинаковых приёма подряд (R4)', edit((S) => { Object.assign(plan(S, 2), { key: 'push', dir: 'out' }); }), 'R4'],
  ['«картинка в центре + зум» 2,5 с (R5)', edit((S) => { delete plan(S, 8).text; plan(S, 8).cam = [[0, 0.5, 0.5, 1], [2.5, 0.5, 0.5, 1.1, 'lin']]; }), 'R5'],
  ['растворение 0,7 с (R7)', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; }), 'R7'],
  ['растворение 0,7 с при смене времени суток — можно', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; plan(S, 4).tod = true; }), null],
  ['первый текст на 0,6 с (R11)', edit((S) => { plan(S, 1).text_at = 0.6; }), 'R11'],
  ['два слова-акцента в плане (R14)', edit((S) => { plan(S, 3).text = '*Պղինձ* և *գրանիտ*'; }), 'R14'],
  ['три приёма на весь ролик (R3)', edit((S) => { const ks = ['push', 'iris', 'tilt3d', 'iris', 'push', 'iris', 'tilt3d', 'iris', 'push']; S.plans.forEach((p, k) => { Object.assign(p, { key: ks[k], src: typeof p.src === 'string' ? p.src : 'repo:tests/lenin/frames/lenin_1.webp', text: p.text ?? 'բառ *մեկ*' }); for (const f of ['srcs', 'typed', 'src2', 'dir']) delete p[f]; }); }), 'R3'],
  ['картинка под обрез (R16)', edit((S) => { plan(S, 8).box = 'bleed'; }), 'R16'],
  ['slam с картинкой фоном без рамки (R16)', edit((S) => { Object.assign(plan(S, 6), { key: 'slam', src: 'repo:tests/lenin/gallery-source/stamp-1978.jpg' }); delete plan(S, 6).typed; }), 'R16'],
  ['полосы через 0,2 с (R17)', edit((S) => { plan(S, 5).step = 0.2; }), 'R17'],
  ['три быстрых наезда в одном плане (R17)', edit((S) => { plan(S, 8).cam = [[0, 0.5, 0.5, 1], [0.4, 0.4, 0.3, 1.6, 'out'], [0.9, 0.6, 0.6, 1.2, 'out'], [1.4, 0.5, 0.5, 1.8, 'out']]; }), 'R17'],
  ['нет такого приёма', edit((S) => { plan(S, 2).key = 'zoom'; }), 'нет такого приёма'],
  ['черновик (--draft): R7 предупреждением, сборка не красная', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; }), 'draft', ['--draft']],
];
for (const [what, S, want, flags = []] of cases) {
  const r = build(S, ...flags);
  let ok, line;
  if (want === null) { ok = r.code === 0 && !r.out.includes('ОШИБКА СБОРКИ'); line = r.out.split('\n').find((l) => l.includes('ритм R1–R18')) ?? r.out.split('\n').slice(-4).join(' / '); }
  else if (want === 'draft') { ok = r.code === 0 && /ВНИМАНИЕ[^\n]*R7/.test(r.out); line = r.out.split('\n').find((l) => l.includes('R7')); }
  else { ok = r.code === 1 && r.out.includes('ОШИБКА СБОРКИ') && (want.startsWith('R') ? new RegExp(`^- ${want} |\\(${want}\\)`, 'm').test(r.out) : r.out.includes(want)); line = r.out.split('\n').find((l) => l.startsWith(`- ${want} `) || l.includes(`(${want})`) || (!want.startsWith('R') && l.includes(want))); }
  say(ok, `${want === null ? 'зелёная ' : want === 'draft' ? 'черновик' : `краснеет ${want}`} | ${what}`, ok ? line : r.out.split('\n').slice(-6).join(' / '));
}

// ---------- 2. готовые ролики: --rhythm по сценарию и mp4 ----------
const rhythm = (scene, mp4) => {
  const r = spawnSync('node', [path.join(HERE, 'build.mjs'), scene, '--rhythm', ...(mp4 ? ['--mp4', mp4] : [])], { encoding: 'utf8', cwd: REPO, env });
  const out = (r.stdout ?? '') + (r.stderr ?? '');
  return { code: r.status, out, named: /ОШИБКА СБОРКИ[^:]*: (.*)/.exec(out)?.[1] ?? '' };
};
{
  const mp4 = path.join(REPO, 'content/out/kuk-story-03.mp4');
  if (!fs.existsSync(mp4)) say(false, 'kuk-story-03: нет content/out/kuk-story-03.mp4 — эталон красного не проверен');
  else { const r = rhythm(path.join(REPO, 'content/scenes/kuk-story-03.json')); say(r.code === 1 && /\bR5\b/.test(r.named) && /\bR8\b/.test(r.named), 'краснеет R5 и R8 | kuk-story-03 «картинка в центре + зум» (--rhythm)', `названы: ${r.named}`); }
  const old = path.join(REPO, 'content/out/lenin-story-02_v3a/lenin-story-02.mp4');
  if (!fs.existsSync(old)) say(false, 'lenin-story-02 v3a: нет content/out/lenin-story-02_v3a/lenin-story-02.mp4');
  else { const r = rhythm(OLD, old); say(r.code === 1 && ['R1', 'R2', 'R15'].every((x) => new RegExp(`\\b${x}\\b`).test(r.named)) && !/\bR18\b/.test(r.named), 'краснеет R1, R2, R15 (темп), R18 зелёный | прошлый lenin-story-02 v3a (--rhythm --mp4)', `названы: ${r.named}`); }
  const cur = path.join(REPO, 'content/out/lenin-story-02.mp4');
  if (!fs.existsSync(cur)) say(false, 'lenin-story-02 v3b: нет content/out/lenin-story-02.mp4');
  else { const r = rhythm(path.join(REPO, 'content/scenes/lenin-story-02.json')); say(r.code === 0, 'зелёная R1–R18 | эталон lenin-story-02 v3b по готовому mp4 (--rhythm)', r.named || (r.out.split('\n').find((l) => l.includes('R18')) ?? '')); }
}

// ---------- 3. функции напрямую (без ffmpeg) ----------
// R8–R10: та же формула, что work/motion-ref/_tools/ours.py
{
  const flat = motionStats(Array(600).fill(0.9));                                  // kuk-story-03: 0,96, живых 0 %, мёртвых 63 %
  const rs = checkMotionRules(flat).map((e) => e.r);
  say(rs.includes('R8') && rs.includes('R9'), 'краснеет R8, R9 | ролик с разницей кадров 0,9 везде', rs.join(', '));
  const live = motionStats(Array.from({ length: 600 }, (_, k) => (k % 30 < 12 ? 9 : 1.6)));   // резкая смена каждую секунду — тоже зелёная (R8/R9 — нижние пороги)
  say(checkMotionRules(live).length === 0, 'зелёная | ролик с резкими сменами каждую секунду', JSON.stringify(live));
  const stop = motionStats(Array.from({ length: 600 }, (_, k) => (k >= 200 && k < 245 ? 0.05 : 6)));
  say(checkMotionRules(stop).some((e) => e.r === 'R10'), 'краснеет R10 | стоп-кадр 1,5 с в середине', checkMotionRules(stop).map((e) => e.m).join(' / '));
  const tail = motionStats(Array.from({ length: 600 }, (_, k) => (k >= 540 ? 0.05 : 6)));
  say(!checkMotionRules(tail).some((e) => e.m.includes('стоп-кадр 2')), 'зелёная по длине стоп-кадра | стоит только финальная заставка 2 с', '');
}
// R12, R18 по -vo.json; R18 по ответу voice_check.py; R13 по -events.json
{
  const vo = { voice: ['x.mp3'], silences_inside: [{ at: 3.1, dur: 0.6 }], gaps: [] };
  say(checkVoiceRules(vo).filter((e) => e.r === 'R12').length === 1, 'краснеет R12 | тишина 0,6 с внутри голоса', checkVoiceRules(vo)[0]?.m);
  say(checkVoiceRules({ voice: ['x.mp3'], silences_inside: [], gaps: [{ from: 1, to: 2, dur: 0.2 }] }).length === 0, 'зелёная R12 | паузы ≤ 0,3 с', '');
  const two = { voice: ['x.mp3'], silences_inside: [], gaps: [], phrases: [{ at: 0.25, len: 3.0, tempo: 1, file_from: 0, file_to: 3 }, { at: 2.9, len: 2.0, tempo: 1, file_from: 3.3, file_to: 5.3 }] };
  say(checkVoiceRules(two).some((e) => e.r === 'R18' && e.m.includes('разом')), 'краснеет R18 | фраза 2 стартует, пока звучит фраза 1 (0,35 с разом)', checkVoiceRules(two).map((e) => e.m).join(' / '));
  const rep = { voice: ['x.mp3'], silences_inside: [], gaps: [], phrases: [{ at: 0.25, len: 2.0, tempo: 1, file_from: 0, file_to: 2 }, { at: 3, len: 2.0, tempo: 1, file_from: 1, file_to: 3 }] };
  say(checkVoiceRules(rep).some((e) => e.r === 'R18' && e.m.includes('один и тот же кусок')), 'краснеет R18 | две фразы берут один кусок записи (повтор)', '');
  say(checkVoiceEcho({ chunks: 50, echo: [{ t: 12.5, at: 12.9, r: 0.82 }], shifted: [], max_second: 0.82 }).length === 1, 'краснеет R18 | кусок голоса звучит ещё раз через 0,4 с (эхо-дубль)', checkVoiceEcho({ chunks: 50, echo: [{ t: 12.5, at: 12.9, r: 0.82 }], shifted: [] })[0]?.m);
  say(checkVoiceEcho(null).length === 1, 'краснеет R18 | проверка звука не запустилась — не молчит', '');
  say(checkVoiceEcho({ chunks: 50, echo: [], shifted: [], max_second: 0.5 }).length === 0, 'зелёная R18 | каждый кусок голоса — в одном месте', '');
  const sparse = { events: Array.from({ length: 4 }, (_, k) => ({ t: k * 3, type: 'pop', file: 'pop.wav' })) };
  const e13 = checkSoundRules(sparse, null, 12);
  say(e13.some((e) => e.m.includes('событий')) && e13.some((e) => e.m.includes('тишина')), 'краснеет R13 | 4 звука на 12 с, дыры по 3 с', e13.map((e) => e.m).join(' / '));
  const dense = { events: Array.from({ length: 24 }, (_, k) => ({ t: k * 0.5, type: k === 5 ? 'stamp_1' : 'pop', file: 'f.wav' })) };
  say(checkSoundRules(dense, null, 12).length === 0, 'зелёная R13 | 2 звука в секунду, один акцент', checkSoundRules(dense, null, 12).map((e) => e.m).join(' / '));
}
// R15: фразы по шагам и паузам голоса
{
  const voice = { speech: [[0.1, 1.9], [2.15, 4.0], [4.06, 6.4], [6.65, 9.5]] };
  const PH = phrasesOf(voice, [{ at: 0 }, { at: 2.0 }, { at: 6.55 }]);
  say(PH.phrases.length === 3 && Math.abs(PH.phrases[1].from - 2.15) < 1e-6 && Math.abs(PH.phrases[1].to - 6.4) < 1e-6, 'фразы | шаги 2,0 и 6,55 с → границы на паузах 1,9–2,15 и 6,4–6,65 с', JSON.stringify(PH.phrases));
  const f = (ats) => ats.map((at, i) => ({ i, key: 'iris', at, dur: (ats[i + 1] ?? 9.6) - at, end: ats[i + 1] ?? 9.6, layers: ['a', 'b', 'c'], text: { from: at + 0.06, to: ats[i + 1] ?? 9.6, box: [0, 0, 0, 0], accents: 1 }, tin: { type: 'cut', dur: 0 }, tout: { type: 'cut', dur: 0 } }));
  const r15 = (ats) => checkPlanRules({ facts: f(ats), dur: 9.6, voice: { has: true, first: 0.1, ...voice }, steps: [{ at: 0 }, { at: 2.0 }, { at: 6.55 }] }).filter((e) => e.r === 'R15');
  say(r15([0, 2.05, 6.5]).length === 0, 'зелёная R15 | смены на паузах между фразами', r15([0, 2.05, 6.5]).map((e) => e.m).join(' / '));
  say(r15([0, 2.05, 4.03, 6.5]).length === 0, 'зелёная R15 | одна смена внутри длинной фразы — на паузе между словами', r15([0, 2.05, 4.03, 6.5]).map((e) => e.m).join(' / '));
  say(r15([0, 2.05, 5.0, 6.5]).length === 1 && r15([0, 2.05, 5.0, 6.5])[0].m.includes('посреди слова'), 'краснеет R15 | смена посреди слова', r15([0, 2.05, 5.0, 6.5]).map((e) => e.m).join(' / '));
  say(r15([0, 2.05]).some((e) => e.m.includes('без смены')), 'краснеет R15 | граница фраз без смены плана', r15([0, 2.05]).map((e) => e.m).join(' / '));
}
// plans.mjs: значения по умолчанию и факты для R
{
  const img = () => ({ kind: 'image', path: 'x.webp', w: 768, h: 1365 });
  const PL = compilePlans(load('lenin-story-02'), { img, warn: () => {}, fps: 60, onsets: [] });
  say(PL.errors.length === 0 && PL.plans.length === 9, 'зелёная | lenin-story-02 компилируется: 9 планов, ошибок разметки нет', PL.errors.join(' / '));
  say(PL.plans[0].blur.length > 0, 'по умолчанию | push «вылет» — с размытием движения на пролёте', JSON.stringify(PL.plans[0].blur));
  say(PL.plans.every((p) => p.tin.type !== 'fade'), 'по умолчанию | ни один план не входит растворением', PL.plans.map((p) => p.tin.type).join(', '));
  say(PL.plans.every((p) => !p.bleed) && PL.facts.every((p) => p.framed), 'по умолчанию | каждая картинка — в рамке (паспарту + тень), под обрез нет', PL.facts.map((p) => `${p.key}:${p.framed}`).join(', '));
  const S2 = load('lenin-story-02'); delete S2.plans[7].box;
  const P2 = compilePlans(S2, { img, warn: () => {}, fps: 60, onsets: [] });
  say(!P2.plans[7].bleed, 'по умолчанию | iris без box — карточка в рамке, не под обрез', JSON.stringify(P2.plans[7].box));
  say(R.R1.min === 2.0 && R.R1.median === 4.2 && R.R2.per10max === 4.0 && R.R5.maxLen === 1.0 && R.R8.mean === 2.0 && R.R9.live === 0.05 && R.R9.dead === 0.35, 'пороги | R1 ≥ 2,0 с, медиана ≤ 4,2 · R2 ≤ 4 на 10 с · R5 1,0 · R8 2,0 · R9 живых 5 % / мёртвых 35 % — MOTION-V3 §5 (18.11)', '');
}

console.log(bad ? `\nПРОВАЛ: ${bad} из ${n}` : `\nвсе ${n} случаев как ожидалось`);
process.exit(bad ? 1 : 0);
