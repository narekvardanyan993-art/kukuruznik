#!/usr/bin/env node
// Самопроверка монтажа v3 (plans.mjs) и проверок R1–R23 (rhythm.mjs, docs/MOTION-V3.md §5, §9):
// эталон v3c-test зелёный (18.11 v3c); lenin-story-02 v3b — красный по R20 «проездов вбок» (контроль, отзыв Нарека на v3b); прошлый lenin-story-02 v3a (18.11 утро, «слишком быстро») краснеет по темпу R1/R2/R15;
// плохие случаи краснеют своим R; kuk-story-03 красный по R5 и R8; --draft не валит сборку.
//   node content/remotion/test_rhythm.mjs           (нужны node, python3 + numpy и ffmpeg в PATH — как у build_video.py)
// Плохие сценарии — в памяти, сборщику через stdin (--check --stdin): файлов не создаёт, ролики не режет.
// 18.11 (отзыв Нарека): эталон зелёного — lenin-story-02 (v3-test собран под старый быстрый темп и по новым R красный).
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { compilePlans } from './plans.mjs';
import { loadCatalog, pickMusic, resolveMusic } from './music_pick.mjs';
import { checkStyle, checkMusicChoice, checkMusic,checkMotionRules, checkPlanRules, checkSoftSounds, checkSoundRules, checkSoundScheme, checkVoiceEcho, checkVoiceRules, motionStats, phrasesOf, R } from './rhythm.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url)), REPO = path.resolve(HERE, '../..');
// CHKA_LAW_OK: тест проверяет сами проверки кадра/ритма на синтетических сценах (без сборки) — закон роликов (build_video.py) тестируется в tools/test_build_video_gate.py
const env = { ...process.env, CHKA_LAW_OK: '1', PATH: `${path.join(REPO, '_bin')}${path.delimiter}/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}` };
const load = (n) => JSON.parse(fs.readFileSync(path.join(REPO, 'content/scenes', `${n}.json`), 'utf8'));
const OLD = path.join(HERE, 'test/lenin-story-02-v3a.json');          // прошлый эталон v3a — копия сценария, как его смотрел Нарек
const build = (S, ...flags) => {
  const r = spawnSync('node', [path.join(HERE, 'build.mjs'), '--check', '--stdin', ...flags], { input: JSON.stringify(S), encoding: 'utf8', cwd: REPO, env });
  return { code: r.status, out: (r.stdout ?? '') + (r.stderr ?? '') };
};
const edit = (fn) => { const S = load('lenin-story-02'); fn(S); return S; };
const editC = (fn) => { const S = load('v3c-test'); fn(S); return S; };   // эталон v3c
const editD = (fn) => { const S = load('g-r7'); fn(S); return S; };   // эталон v3d (26.11: g-r7 — голос в своей скорости, планы по его паузам)
const plan = (S, k) => S.plans[k - 1];
const move = (S, k, dt) => { plan(S, k).dur += dt; plan(S, k + 1).dur -= dt; };   // сдвинуть стык k → k+1

let bad = 0, n = 0;
const say = (ok, what, line = '') => { n++; if (!ok) bad++; console.log(`${ok ? 'да ' : 'НЕТ'} | ${what}${line ? `\n      ${String(line).trim().slice(0, 230)}` : ''}`); };

// ---------- 1. сборщик: --check по разметке планов ----------
// [что, сценарий, какое правило должно краснеть (null — зелёная), доп. флаги]
const cases = [
  ['эталон v3c-test как есть', load('v3c-test'), null],
  ['lenin-story-02 v3b: проездов вбок 5 на 31 с, подряд (R20, отзыв на v3b)', load('lenin-story-02'), 'R20'],
  ['lenin-story-02 v3b: у планов нет "why" (R22)', load('lenin-story-02'), 'R22'],
  ['lenin-story-02 v3b: whoosh_page на записи сайта (R23)', load('lenin-story-02'), 'R23'],
  ['v3c: план без звуков — уход вырезки и наезд молчат (R19)', editC((S) => { plan(S, 4).sfx = 'none'; }), 'R19'],
  ['v3c: проезд вбок в двух соседних планах (R20)', editC((S) => { plan(S, 1).cam = [[0, 0.3, 0.5, 1.3], [plan(S, 1).dur, 0.7, 0.5, 1.3, 'lin']]; plan(S, 2).cam = [[0, 0.3, 0.5, 1.3], [plan(S, 2).dur, 0.7, 0.5, 1.3, 'lin']]; plan(S, 1).why = 'панорама: фасад целиком — едем вдоль стены'; plan(S, 2).why = 'панорама: стена длинная — едем вдоль кладки'; }), 'R20'],
  ['v3c: один проезд «панорама» на 13 с — можно', editC((S) => { plan(S, 1).cam = [[0, 0.3, 0.5, 1.3], [plan(S, 1).dur, 0.7, 0.5, 1.3, 'lin']]; plan(S, 1).why = 'панорама: фасад целиком — едем вдоль стены'; }), null],
  ['v3c: проезд вбок без смысла «панорама» (R22)', editC((S) => { plan(S, 1).cam = [[0, 0.3, 0.5, 1.3], [plan(S, 1).dur, 0.7, 0.5, 1.3, 'lin']]; }), 'R22'],
  ['v3c: стопка 700 px — карточка влетает с наклоном и уходит за край кадра (R21)', editC((S) => { plan(S, 3).box = [190, 700, 890, 1170]; }), 'R21'],
  ['v3c: камера ×0,9 — картинка меньше окна (R21)', editC((S) => { plan(S, 1).cam = [[0, 0.5, 0.5, 0.9], [plan(S, 1).dur, 0.5, 0.5, 0.95, 'lin']]; }), 'R21'],
  ['v3c: план без why (R22)', editC((S) => { delete plan(S, 2).why; }), 'R22'],
  ['v3c: смысл не служит приёму — «дата» у лупы (R22)', editC((S) => { plan(S, 2).why = 'дата: тысяча девятьсот тридцатый год'; }), 'R22'],
  ['v3c: смысл не из таблицы (R22)', editC((S) => { plan(S, 2).why = 'красиво: так эффектнее и больше движения'; }), 'R22'],
  ['v3c: причина из одного слова (R22)', editC((S) => { plan(S, 2).why = 'деталь: кладка'; }), 'R22'],
  ['v3c: свист whoosh на смене (R23)', editC((S) => { plan(S, 3).sfx = [{ at: 0, type: 'whoosh_thin', role: 'in', gain: -26 }]; }), 'R23'],
  ['v3c: звук громче −22 dB (R23)', editC((S) => { plan(S, 3).sfx = [{ at: 0, type: 'pop_soft', role: 'in', gain: -12 }]; }), 'R23'],
  ['прошлый lenin-story-02 v3a: 22 плана по 0,8–1,8 с (R1)', JSON.parse(fs.readFileSync(OLD, 'utf8')), 'R1'],
  ['прошлый lenin-story-02 v3a: 6,9 плана на 10 с (R2)', JSON.parse(fs.readFileSync(OLD, 'utf8')), 'R2'],
  ['прошлый lenin-story-02 v3a: резы посреди слова (R15)', JSON.parse(fs.readFileSync(OLD, 'utf8')), 'R15'],
  ['план 1,6 с в теле ролика (R1)', edit((S) => { move(S, 7, -2.8); }), 'R1'],
  ['стык посреди фразы, у её края (R15)', edit((S) => { move(S, 2, 0.5); }), 'R15'],
  ['два одинаковых приёма подряд (R4)', edit((S) => { Object.assign(plan(S, 2), { key: 'push', dir: 'out' }); }), 'R4'],
  ['«картинка в центре + зум» 2,5 с (R5)', edit((S) => { delete plan(S, 8).text; plan(S, 8).cam = [[0, 0.5, 0.5, 1], [2.5, 0.5, 0.5, 1.1, 'lin']]; }), 'R5'],
  ['растворение 0,7 с (R7)', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; }), 'R7'],
  ['растворение 0,7 с при смене времени суток — можно', editC((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; plan(S, 4).tod = true; }), null],
  ['первый текст на 0,6 с (R11)', edit((S) => { plan(S, 1).text_at = 0.6; }), 'R11'],
  // 26.11 (решение советника): первый план = конец вопроса + ≤ 0,3 с, не дольше 3,5 с; внутри — движение с кадра 0
  ['R11: первый план 2,87 с под вопрос 2,8 с, камера идёт с кадра 0 — зелёный (g-r7)', editD((S) => {}), null],
  ['R11: первый план 3,6 с > 3,5 с (вопрос не оправдывает)', editD((S) => { move(S, 1, 0.73); }), 'R11'],
  ['R11: первый план 2,87 с без движения с кадра 0', editD((S) => { plan(S, 1).cam = [[0, 0.5, 0.5, 1], [plan(S, 1).dur, 0.5, 0.5, 1, 'lin']]; }), 'R11'],
  ['R11: первая фраза не вопрос — прежний порог 2,5 с', editD((S) => { S.story.steps[0].vo = S.story.steps[0].vo.replace('՞', ''); }), 'R11'],
  ['два слова-акцента в плане (R14)', edit((S) => { plan(S, 3).text = '*Պղինձ* և *գրանիտ*'; }), 'R14'],
  ['три приёма на весь ролик (R3)', edit((S) => { const ks = ['push', 'iris', 'tilt3d', 'iris', 'push', 'iris', 'tilt3d', 'iris', 'push']; S.plans.forEach((p, k) => { Object.assign(p, { key: ks[k], src: typeof p.src === 'string' ? p.src : 'repo:tests/lenin/frames/lenin_1.webp', text: p.text ?? 'բառ *մեկ*' }); for (const f of ['srcs', 'typed', 'src2', 'dir']) delete p[f]; }); }), 'R3'],
  ['картинка под обрез (R16)', edit((S) => { plan(S, 8).box = 'bleed'; }), 'R16'],
  ['slam с картинкой фоном без рамки (R16)', edit((S) => { Object.assign(plan(S, 6), { key: 'slam', src: 'repo:tests/lenin/gallery-source/stamp-1978.jpg' }); delete plan(S, 6).typed; }), 'R16'],
  ['полосы через 0,2 с (R17)', edit((S) => { plan(S, 5).step = 0.2; }), 'R17'],
  ['три быстрых наезда в одном плане (R17)', edit((S) => { plan(S, 8).cam = [[0, 0.5, 0.5, 1], [0.4, 0.4, 0.3, 1.6, 'out'], [0.9, 0.6, 0.6, 1.2, 'out'], [1.4, 0.5, 0.5, 1.8, 'out']]; }), 'R17'],
  ['нет такого приёма', edit((S) => { plan(S, 2).key = 'zoom'; }), 'нет такого приёма'],
  // v3d (18.11 22:33, отзыв на выложенный lenin-story-02): эталон pogos-story-07 зелёный по разметке; R24 / R26 краснеют
  ['эталон v3d g-r7 как есть (голос не ужат, стыки на его паузах)', load('g-r7'), null],
  // 26.11: pogos-story-07 ставили по ужатому голосу (паузы резались до 0,25 с) — на голосе как есть стык шага 8 не на паузе
  ['pogos-story-07: планы стояли на ужатом голосе (R15)', load('pogos-story-07'), 'R15'],
  ['v3d: разрез split — предмет на части, «голова отдельно» (R24)', editD((S) => { Object.assign(plan(S, 2), { key: 'split', why: 'части: стена и крыша — у каждой части своя подпись', cut_y: 0.4, labels: ['ա', 'բ'] }); }), 'R24'],
  ['v3d: план без "word" (R26)', editD((S) => { delete plan(S, 3).word; }), 'R26'],
  ['v3d: слова нет во фразе шага (R26)', editD((S) => { plan(S, 3).word = 'կինոթատրոնը'; }), 'R26'],
  ['v3d: план начался через 1 с после своего слова (R26)', editD((S) => { plan(S, 2).word = 'Այստեղ'; move(S, 1, 1.0); }), 'R26'],
  // 28.11, пункт 3 починки монтажа «пустота»: сетка зон растит карточку (g-r11 58–72 % поля), без сетки — 47 %: R27 краснеет
  ['R27: g-r11 по сетке зон — кадр заполнен', load('g-r11'), null],
  ['R27: g-r11, план 2 без сетки (grid: false) — карточка 47 % поля', (() => { const S = load('g-r11'); plan(S, 2).grid = false; return S; })(), 'R27'],
  // 29.11, пункт 5 починки монтажа «темп»: время прочитать + профиль формата + не метроном / не всё медленно (R28)
  ['R28: g-r11 (формат 03, «медленный») — темп по смыслу зелёный', load('g-r11'), null],
  ['R28: g-r11, план 3 — 11 слов на экране за 2,1 с, не прочитать', (() => { const S = load('g-r11'); plan(S, 3).text = 'Հենց այստեղ՝ 2010 թվականին կանգնեցրին նոր *եկեղեցի* երբեք չկառուցված շինության տեղում'; return S; })(), 'R28'],
  ['R28: g-r11 как формат 06 («быстрый») — медиана 3,27 с > 3,2 с, слишком медленно', (() => { const S = load('g-r11'); S.meta.format = '06'; return S; })(), 'R28'],
  ['R28: g-r11 (формат 04) — все планы по 2,97 с, метроном', (() => { const S = load('g-r11'); S.meta.format = '04'; const t = S.plans.reduce((a, p) => a + p.dur, 0); S.plans.forEach((p) => { p.dur = +(t / S.plans.length).toFixed(3); }); return S; })(), 'R28'],
  ['R28: g-r11 без meta.release — старый ролик, правило не действует (пункт 5 не краснит задним числом)', (() => { const S = load('g-r11'); S.meta.release = 'old'; plan(S, 3).text = 'Հենց այստեղ՝ 2010 թվականին կանգնեցրին նոր *եկեղեցի* երբեք չկառուցված շինության տեղում'; return S; })(), null],
  ['R27: g-r11, план 7 — маленькая рамка своя, текст посреди неё (сетка не растит)', (() => { const S = load('g-r11'); Object.assign(plan(S, 7), { box: [300, 700, 780, 1300], tpos: [123, 900, 827, 1060] }); return S; })(), 'R27'],
  ['черновик (--draft): R7 предупреждением, сборка не красная', edit((S) => { plan(S, 4).in = { type: 'fade', dur: 0.7 }; }), 'draft', ['--draft']],
];
for (const [what, S, want, flags = []] of cases) {
  const r = build(S, ...flags);
  let ok, line;
  if (want === null) { ok = r.code === 0 && !r.out.includes('ОШИБКА СБОРКИ'); line = r.out.split('\n').find((l) => l.includes('ритм R1–R23')) ?? r.out.split('\n').slice(-4).join(' / '); }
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
  else { const tmpOld = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'v3a-')), 'lenin-story-02.mp4'); fs.copyFileSync(old, tmpOld); const r = rhythm(OLD, tmpOld);   // копия: -rhythm.json не пишется в content/out/lenin-story-02_v3a/
    // 26.11: в старом mp4 голос ужат (паузы вырезаны), сверка с голосом как есть — R18 «сдвинут» красный, и это правда
    say(r.code === 1 && ['R1', 'R2', 'R15', 'R18'].every((x) => new RegExp(`\\b${x}\\b`).test(r.named)), 'краснеет R1, R2, R15 (темп), R18 (голос в старом ролике ужат) | прошлый lenin-story-02 v3a (--rhythm --mp4)', `названы: ${r.named}`); }
  // lenin-story-02 v3b выложен — его файлы не трогаем: --rhythm --mp4 пишет -rhythm.json рядом с mp4 → проверяем копию во временной папке
  const cur = path.join(REPO, 'content/out/lenin-story-02.mp4');
  if (!fs.existsSync(cur)) say(false, 'lenin-story-02 v3b: нет content/out/lenin-story-02.mp4');
  else {
    const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'v3c-')), 'lenin-story-02.mp4'); fs.copyFileSync(cur, tmp);
    const r = rhythm(path.join(REPO, 'content/scenes/lenin-story-02.json'), tmp);
    // 26.11: голос v3b ужат — R18 (сдвиг) и R15 (стыки стояли на ужатых паузах) теперь красные, и это правда
    say(r.code === 1 && /\bR20\b/.test(r.named) && /\bR18\b/.test(r.named) && !/\bR(1|2|8|9|16|17)\b/.test(r.named), 'краснеет R20 (проезды) и R18 (голос ужат), темп/рамка зелёные | lenin-story-02 v3b по готовому mp4 (--rhythm --mp4 копии)', `названы: ${r.named}`);
  }
  const c3 = path.join(REPO, 'content/out/v3c-test.mp4');
  if (!fs.existsSync(c3)) say(false, 'v3c-test: нет content/out/v3c-test.mp4');
  else { const r = rhythm(path.join(REPO, 'content/scenes/v3c-test.json')); say(r.code === 0, 'зелёная R1–R23 | эталон v3c-test по готовому mp4 (--rhythm)', r.named || (r.out.split('\n').find((l) => l.includes('R1–R23')) ?? '')); }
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
  // 26.11: паузы голоса свои (0,4–0,55 с), красное — только робот-пауза > 0,9 с
  const vo = { voice: ['x.mp3'], silences_inside: [{ at: 3.1, dur: 1.1 }], gaps: [] };
  say(checkVoiceRules(vo).filter((e) => e.r === 'R12').length === 1, 'краснеет R12 | робот-пауза 1,1 с внутри голоса', checkVoiceRules(vo)[0]?.m);
  say(checkVoiceRules({ voice: ['x.mp3'], silences_inside: [{ at: 2, dur: 0.55 }], gaps: [{ from: 1, to: 2, dur: 0.5 }] }).length === 0, 'зелёная R12 | живые паузы 0,5–0,55 с', '');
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
// R19, R23 напрямую
{
  const facts = [{ v3: true, i: 0, key: 'iris', vis: [{ t: 0, role: 'in', what: 'появление плана' }, { t: 1.2, role: 'move', what: 'камера 1' }] }];
  say(checkSoundScheme(facts, [{ t: 0.02, file: 'a.mp3' }, { t: 1.25, file: 'b.mp3' }]).length === 0, 'зелёная R19 | звук у появления и у движения (±0,12 с)', '');
  say(checkSoundScheme(facts, [{ t: 0.02, file: 'a.mp3' }, { t: 1.25, file: null }]).some((e) => e.m.includes('файла звука')), 'краснеет R19 | тип звука есть, файла в content/sfx/ нет', '');
  const ev = [{ t: 1, v3: true, file: 'content/sfx/x.mp3', type: 'x', what: 'w', gain_db: -26 }];
  say(checkSoftSounds(ev, { 'content/sfx/x.mp3': { attack: 0.3, hiss: 0.1, loud: 0.4 } }).length === 1, 'краснеет R23 | звук нарастает 0,3 с (свист по звуку, не по имени)', checkSoftSounds(ev, { 'content/sfx/x.mp3': { attack: 0.3, hiss: 0.1, loud: 0.4 } })[0]?.m);
  say(checkSoftSounds(ev, { 'content/sfx/x.mp3': { attack: 0.02, hiss: 0.8, loud: 0.5 } }).length === 1, 'краснеет R23 | шипит выше 4 кГц полсекунды', '');
  say(checkSoftSounds(ev, null).length === 1, 'краснеет R23 | замер звуков не запустился — не молчит', '');
  say(checkSoftSounds(ev, { 'content/sfx/x.mp3': { attack: 0.03, hiss: 0.1, loud: 0.1 } }).length === 0, 'зелёная R23 | капля: 0,03 с до пика, без шипения', '');
}
// R25 напрямую: музыка есть и слышна, под голосом голос громче
{
  const S = Array.from({ length: 200 }, (_, k) => [k / 10, -24]), V = Array.from({ length: 200 }, (_, k) => [k / 10, -16]);
  say(checkMusic({ has: true, dur: 20, fi: 1, fo: 2, S, V }).length === 0, 'зелёная R25 | музыка −24 LUFS весь ролик, голос −16', '');
  say(checkMusic(null).length === 1 && checkMusic({ has: false, dur: 20 }).length === 1, 'краснеет R25 | музыки нет', checkMusic(null)[0]?.m);
  say(checkMusic({ has: true, dur: 20, fi: 1, fo: 2, S: S.map(([t, l]) => [t, t > 8 && t < 12 ? -40 : l]), V }).some((e) => e.m.includes('тише')), 'краснеет R25 | музыка почти не слышна 4 с (−40 LUFS)', '');
  say(checkMusic({ has: true, dur: 20, fi: 1, fo: 2, S: S.map(([t]) => [t, -19]), V }).some((e) => e.m.includes('голос тонет')), 'краснеет R25 | музыка в 3 LU от голоса — голос тонет', '');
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

// 28.11: приём open (начало, правило 7): photo-full — фото на весь экран по замыслу; R16/R21/R22 для остальных приёмов прежние
{
  const img = () => ({ kind: 'image', path: 'x.webp', w: 1364, h: 2210 });
  const card = { key: 'push', dur: 3, src: 'b', why: 'целое: фасад церкви видно целиком' };
  const open = (o = {}) => ({ key: 'open', open: 'photo-full', dur: 3, src: 'a', text: 'Q?', tpos: [123, 285, 957, 465], why: 'вопрос: улица старого Еревана у церкви', cam: [[0, 0.5, 0.5, 1.0], [3, 0.5, 0.45, 1.1, 'lin']], ...o });
  const rs = (plans) => { const PL = compilePlans({ template: 'v3d', plans }, { img, warn: () => {}, fps: 60, onsets: [], crop: [97, 983] }); return checkPlanRules({ facts: PL.facts, dur: 6, voice: { has: false }, steps: [] }).filter((e) => ['R16', 'R21', 'R22'].includes(e.r)); };
  const g = rs([open(), card]);
  say(g.length === 0, 'зелёная R16/R21/R22 | первый план open photo-full: фото на весь экран, смысл «вопрос»', g.map((e) => `${e.r} ${e.m}`).join(' / '));
  const b2 = rs([card, open()]);
  say(b2.some((e) => e.r === 'R16'), 'краснеет R16 | photo-full не первым планом — под обрез, как раньше', b2.map((e) => `${e.r} ${e.m}`).join(' / '));
  const z = rs([open({ cam: [[0, 0.5, 0.5, 0.9], [3, 0.5, 0.5, 0.92, 'lin']] }), card]);
  say(z.some((e) => e.r === 'R21'), 'краснеет R21 | photo-full с камерой ×0,9 — фото меньше кадра, край пустой', z.map((e) => `${e.r} ${e.m}`).join(' / '));
  const box = rs([open({ box: [140, 0, 940, 1920] }), card]);
  say(box.some((e) => e.r === 'R21' || e.r === 'R16'), 'краснеет | open «photo-full» в узкой рамке — не на весь экран', box.map((e) => `${e.r} ${e.m}`).join(' / '));
  const w = rs([open({ why: 'дата: тысяча девятьсот пятнадцатый год' }), card]);
  say(w.some((e) => e.r === 'R22'), 'краснеет R22 | open со смыслом «дата» — не служит', w.map((e) => `${e.r} ${e.m}`).join(' / '));
  const bl = rs([open(), { ...card, box: 'bleed' }]);
  say(bl.some((e) => e.r === 'R16'), 'краснеет R16 | push под обрез после open — как раньше', bl.map((e) => `${e.r} ${e.m}`).join(' / '));
}

// 29.11 (zagadka-01): ролик без голоса — "voice": "none" (Нарек 28.11 23:07); фон по частям "bg" — не слепит проверку пустоты
{
  const img = () => ({ kind: 'image', path: 'x.webp', w: 1364, h: 2210 });
  const plans = (bg5) => [
    { key: 'tilt3d', dur: 2.5, src: 'a', text: '*Գիտե՞ս*՝ ինչ', tpos: [123, 285, 957, 465], why: 'панорама: площадь сегодня целиком' },
    { key: 'iris', dur: 3, src: 'b', bg: 'cool', text: 'Հուշում *1*', why: 'вопрос: кусок купола проступает из круга' },
    { key: 'gather', dur: 3, bg: bg5, text: 'Գրիր *մեկնաբանություններում*', why: 'слово: призыв ответить в комментариях' },
  ];
  const run = (S) => { const PL = compilePlans({ template: 'v3d', ...S }, { img, warn: () => {}, fps: 60, onsets: [], crop: [97, 983] }); return { PL, e: [...checkPlanRules({ facts: PL.facts, dur: PL.total, voice: null, steps: [], noVoice: S.voice === 'none' }), ...checkVoiceRules(null, { noVoice: S.voice === 'none' })] }; };
  const nv = run({ voice: 'none', plans: plans('ink') }).e.filter((x) => x.r === 'R12' || (x.r === 'R11' && /голоса нет/.test(x.m)));
  say(nv.length === 0, 'зелёная R11/R12 | "voice": "none" — голоса нет по замыслу, крючок несёт текст', nv.map((x) => x.m).join(' / '));
  const wv = run({ plans: plans('ink') }).e.filter((x) => x.r === 'R12' || (x.r === 'R11' && /голоса нет/.test(x.m)));
  say(wv.length >= 2, 'краснеет R11+R12 | без "voice": "none" ролик без голоса — как раньше', wv.map((x) => x.m).join(' / '));
  const both = checkVoiceRules({ voice: ['content/vo/x.mp3'] }, { noVoice: true });
  say(both.some((x) => x.r === 'R12'), 'краснеет R12 | "voice": "none", а файл голоса лежит', both.map((x) => x.m).join(' / '));
  const ok = run({ voice: 'none', plans: plans('ink') }).PL;
  say(!ok.errors.length && ok.bgs.length === 2 && ok.bgs[1].last, 'фон | cool у середины и ink у последнего плана — без ошибок, два слоя фона', JSON.stringify(ok.bgs));
  const dark = compilePlans({ plans: [{ ...plans()[0], bg: 'ink' }, plans()[1], plans()[2]] }, { img, warn: () => {}, fps: 60, onsets: [] });
  say(dark.errors.some((m) => /проверка пустоты/.test(m)), 'краснеет | тёмный фон ink не у последнего плана — проверка пустоты его не узнала бы', dark.errors.join(' / '));
}

// R29 (пункт 6, 29.11): музыка из каталога по формату; без музыки — только где формат разрешает, с причиной
{
  const cat = loadCatalog(), M = (raw, meta, why) => checkMusicChoice({ raw, music: resolveMusic({ music: raw, meta }, cat), cat, meta, why });
  const m11 = (format) => ({ release: 'r11', format });
  const pg = { file: 'repo:content/music/pogos-walk-110.mp3', db: -9 };
  say(M(pg, m11('03')).err.length === 0, 'зелёная R29 | формат 03 (герой, тёплый) на pogos-walk-110', M(pg, m11('03')).err.map((e) => e.m).join(' / '));
  say(M(pg, m11('09')).err.some((e) => e.r === 'R29' && /не подходит формату/.test(e.m)), 'краснеет R29 | формат 09 (карусель, драйв) на тёплой музыке', '');
  say(M({ file: 'repo:content/music/stone-memory.mp3' }, m11('03')).err.some((e) => /verified/.test(e.m)), 'краснеет R29 | трек без verified', '');
  say(M({ file: 'repo:content/music/nope.mp3' }, m11('03')).err.some((e) => /не в каталоге/.test(e.m)), 'краснеет R29 | трека нет в каталоге', '');
  say(M('none', m11('01'), 'тишина лучше музыки здесь').err.some((e) => /требует музыку/.test(e.m)), 'краснеет R29 | формат 01 без музыки', '');
  say(M('none', m11('03'), '').err.some((e) => /music_why/.test(e.m)), 'краснеет R29 | без музыки и без причины', '');
  const nn = M('none', m11('03'), 'шум комнаты вместо музыки');
  say(nn.err.length === 0 && nn.noneOk, 'зелёная R29 | формат 03 без музыки с причиной', nn.err.map((e) => e.m).join(' / '));
  say(checkMusic({ has: false, dur: 10 }, { noneOk: nn.noneOk }).length === 0 && checkMusic({ has: false, dur: 10 }).length === 1, 'R25 | «музыки нет» молчит только при разрешённом "none"', '');
  say(M('auto', m11('09')).music === undefined || resolveMusic({ music: 'auto', meta: m11('09') }, cat).file.includes('lenin-pulse'), 'зелёная R29 | auto на формат 09 берёт драйв (lenin-pulse)', '');
  say(M(pg, { release: 'r10', format: '09' }).err.length === 0, 'зелёная | до r11 R29 не краснит старые ролики', '');
  say(pickMusic({ cat, format: '03', avoid: ['pogos-walk-110'] })?.avoided === 1 || pickMusic({ cat, format: '03', avoid: ['pogos-walk-110'] }) === null, 'выбор | трек прошлого ролика уходит в конец очереди', '');
  say(pickMusic({ cat, format: '03' })?.t.verified === true && pickMusic({ cat, format: '07' })?.name === 'pogos-walk-110', 'выбор | только verified; формат 07 (спокойный) → pogos-walk-110', '');
}

// R30 / R31 (пункт 7, 29.11): живой фон по смысловым частям и вещички по словам — рычаги на контрольном g-r11 (сборщик --check)
{
  const g11 = (fn) => { const S = load('g-r11'); fn(S); return S; };
  const has = (o, r) => new RegExp(`\\b${r}\\b`).test(o.out);
  const ok = build(load('g-r11'));
  say(!has(ok, 'R30') && !has(ok, 'R31') && /\[живой фон\] части: .*→.*→/.test(ok.out), 'зелёная R30/R31 | g-r11 как есть: части фона меняются, вещички по словам', (ok.out.match(/\[живой фон\].*/g) ?? []).join(' / '));
  const off = build(g11((S) => { S.backdrop = false; }));
  say(has(off, 'R30'), 'краснеет R30 | "backdrop": false у r11+ — фон один лист на весь ролик', (off.out.match(/R30.*/) ?? [''])[0]);
  const same = build(g11((S) => { S.parts = [{ from_plan: 1, family: 'paper', motif: 'light' }, { from_plan: 5, family: 'paper', motif: 'light' }]; }));
  say(has(same, 'R30') && /та же семья|семей фона|частей фона/.test(same.out), 'краснеет R30 | две части одной семьи и мотива (смены фона нет)', (same.out.match(/R30.*/) ?? [''])[0]);
  const noProp = build(g11((S) => { S.plans.forEach((q) => { q.prop = false; }); }));
  say(has(noProp, 'R31'), 'краснеет R31 | вещички выключены у всех планов', (noProp.out.match(/R31.*/) ?? [''])[0]);
  const old = build(g11((S) => { S.meta.release = 'r10'; S.backdrop = false; }));
  say(!has(old, 'R30') && !has(old, 'R31'), 'зелёная | до r11 R30/R31 не краснят старые ролики', '');
}

// R32 (пункт 8, 29.11): стиль ролика виден в кадре — фоны из набора, маска входа стиля, звуки набора; рычаги на g-r11 (стиль — content/out/g-r11-style.json)
{
  const g11 = (fn) => { const S = load('g-r11'); fn(S); return S; };
  const has = (o, r) => new RegExp(`\\b${r}\\b`).test(o.out);
  const STY = JSON.parse(fs.readFileSync(path.join(HERE, 'styles.json'), 'utf8'));
  const tables = (b, t, s) => ({ backdrop: STY.backdrop[b], palette: STY.palette.teal, transitions: STY.transitions[t], sfx: STY.sfx[s] });
  const mem = (b, t, s) => ({ opening: 'hands', backdrop: b, palette: 'teal', transitions: t, sfx: s, tables: tables(b, t, s) });
  const ok = build(load('g-r11'));
  say(!has(ok, 'R32'), 'зелёная R32 | g-r11 со своим стилем: фоны набора, маска входа, звуки набора', (ok.out.match(/R32.*/) ?? [''])[0]);
  const nos = build(g11((S) => { S.name = 'g-r11-no-style-test'; }));
  say(has(nos, 'R32') && /стиля нет/.test(nos.out), 'краснеет R32 | r11+ без файла стиля (шаблон не знает стиль)', (nos.out.match(/R32.*/) ?? [''])[0]);
  const own = build(g11((S) => { S.style = mem('soft', 'iris', 'clicks'); S.plans.forEach((q, k) => { if (k) q.in = 'cut'; }); }));
  say(has(own, 'R32') && /набор переходов/.test(own.out), 'краснеет R32 | свой "in" у всех планов перебил маску стиля', (own.out.match(/R32.*/) ?? [''])[0]);
  const fam = build(g11((S) => { S.style = mem('archive', 'iris', 'clicks'); S.parts = [{ from_plan: 1, family: 'map' }, { from_plan: 3, family: 'fill' }, { from_plan: 6, family: 'map' }, { from_plan: 9, family: 'grid' }]; }));
  say(has(fam, 'R32') && /набор фонов/.test(fam.out), 'краснеет R32 | части фона руками мимо набора «archive»', (fam.out.match(/R32.*/) ?? [''])[0]);
  const mi = build(g11((S) => { S.style = mem('city', 'iris', 'clicks'); }));
  say(!has(mi, 'R32') && !has(mi, 'R7') && !has(mi, 'R30'), 'зелёная | другой стиль в памяти (city / iris / clicks) — шаблон собирает его без красного', (mi.out.match(/R\d+ .*/) ?? [''])[0]);
  const old = build(g11((S) => { S.meta.release = 'r10'; S.name = 'g-r11-no-style-test'; }));
  say(!has(old, 'R32'), 'зелёная | до r11 R32 не краснит старые ролики', '');
  // звуки: события не из набора (шаблон взял старые капли вместо набора стиля) — проверка по фактам, без сборки
  const ev = [{ t: 1, role: 'in', type: 'pop_soft', auto: true, v3: true }, { t: 2, role: 'in', type: 'pop_drop-2', auto: true, v3: true }];
  const cs = checkStyle({ style: { sfx: 'paper', tables: { sfx: STY.sfx.paper } }, release: 11, facts: [{ i: 0, key: 'open' }], events: ev });
  say(cs.some((e) => /набор звуков/.test(e.m)), 'краснеет R32 | звуки событий не из набора стиля «paper»', cs.map((e) => e.m).join(' / '));
  const cs2 = checkStyle({ style: { sfx: 'drops', tables: { sfx: STY.sfx.drops } }, release: 11, facts: [{ i: 0, key: 'open' }], events: ev });
  say(!cs2.length, 'зелёная R32 | те же звуки при наборе «drops»', '');
}

console.log(bad ? `\nПРОВАЛ: ${bad} из ${n}` : `\nвсе ${n} случаев как ожидалось`);
process.exit(bad ? 1 : 0);
