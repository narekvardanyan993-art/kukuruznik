// Проверки ритма R1–R15 (docs/MOTION-V3.md §5) — монтаж v3, 18.11.
// R1–R7, R11, R14, R15 — по разметке планов (plans.mjs → facts; у старых сценариев планы выводятся из карточек);
// R8–R10 — по готовому mp4 (та же формула, что work/motion-ref/_tools/ours.py: YAVG разности соседних кадров,
//          320 px, 30 к/с, серое); R12 — по -vo.json; R13 — по -events.json (+ речь из -vo.json).
// Пороги — ровно из §5; не ослаблять под результат (CLAUDE.md §4). Невыполнимый порог — писать в отчёт.
import { spawnSync } from 'node:child_process';
import { SENSE } from './plans.mjs';

// 18.11 отзыв Нарека на lenin-story-02 v3 («слишком быстро: кадр меняется почти под каждым словом»): темп — по kuk-story-01
// (7000+ просмотров): 9 картинок за 31,7 с (2,84 на 10 с), медиана 3,6 с, самая короткая 2,55 с; картинка меняется на паузе
// между фразами (за 0,25–0,5 с до новой фразы), внутри длинной фразы — не больше одной смены. Разнообразие приёмов (R3/R4) — прежнее.
export const R = {
  R1: { min: 2.0, first: 1.5, medianMin: 2.6, median: 4.2, body: 5.0, last: 5.0, screen: 6.0 },
  R2: { per10: 2.2, per10max: 4.0 },
  R3: { keys: 7 },
  R4: { maxPerKey: 3, slamGather: 6 },
  R5: { share: 0.10, maxLen: 1.0, zoom: 0.15 },
  R6: { layers: 3, share: 0.70 },
  R7: { fade: 0.25, inMin: 0.2, inMax: 0.4, outMin: 0.1, outMax: 0.2, zoomMin: 0.25, zoomMax: 0.35 },
  // 18.11 (отзыв Нарека): R8 2,5 и «живых ≥ 15 %» — числа быстрых студийных рефов; при темпе kuk-story-01 (у него 1,31 и 0 %) их добирают
  // только частыми резкими зумами — тем, на что Нарек и жаловался. Новые: R8 ≥ 2,0 (в 1,5 раза живее kuk-story-01), живых ≥ 5 %;
  // защита от «мёртвого» ролика — прежняя: мёртвых ≤ 35 %, стоп-кадров ≤ 20 % (R10). Карточки старого шаблона (kuk-story-03, 0,96) — красные.
  R8: { mean: 2.0 },
  R9: { live: 0.05, dead: 0.35, liveAt: 5, deadAt: 1 },
  R10: { share: 0.20, still: 0.15, maxRun: 1.0, tail: 2.5 },
  // 26.11 (решение советника): первый план — до конца фразы-вопроса + qTail, но не дольше qMax (естественный вопрос 2,8–3,2 с не влезал в 2,5);
  // не короче прежних 2,5 с (порог не ужесточается); внутри длинного первого плана движение с кадра 0 обязательно (камера / шторка / размытие входа).
  R11: { text: 0.3, firstCut: 2.5, voice: 0.3, qTail: 0.3, qMax: 3.5 },
  // 26.11 (r6, «голос ускоряется»): было 0,3 с — под него паузы голоса резали, речь слипалась. Паузы теперь свои, как записал
  // генератор; красное — только робот-пауза > 0,9 с (eleven_v3 + [pause] давал 2,3 с): переозвучить, а не резать.
  R12: { gap: 0.9 },
  // 18.11: звук — на смену картинки и внутреннее событие плана, не на каждую полудолю (kuk-story-01 — 0,35/с); дыры закрывает голос, тишина ≤ 1,2 с — прежняя
  R13: { min: 0.6, max: 3.0, gap: 1.2, accents: 1 },
  R14: { share: 0.80, accents: 1, samePlace: 120 },
  // стык — на границе фразы: в паузе между фразами (± pause), или один раз внутри длинной фразы (≥ long с) на паузе между словами
  // (± word), не ближе edge с к началу и концу фразы; шаг сюжета обязан начинаться на паузе голоса (± stepTol); каждая граница фраз — смена плана
  R15: { pause: 0.12, word: 0.08, long: 3.0, edge: 1.2, innerPerPhrase: 1, stepTol: 0.35 },
  R16: { mat: 16 },
  R17: { moves: 1, innerGap: 0.5, innerMax: 3 },
  R18: { overlap: 0.02, echo: 0.6, echoLag: 0.06 },
  // v3c (18.11, отзыв Нарека на v3b «уже получше»): звук на каждом событии, проездов вбок мало, край картинки в кадре,
  // у каждого приёма — смысл, звуки мягкие (без свиста / whoosh)
  R19: { tol: 0.12 },                                   // событие картинки ↔ звук не дальше 0,12 с
  R20: { perSec: 10, minN: 1 },                          // проездов вбок ≤ max(1, round(длина / 10 с)), не в соседних планах
  R21: { zmin: 1.0 },                                    // рамка картинки целиком в видимом кадре (TikTok: x 97–983), картинка не меньше окна
  R22: { reasonWords: 3 },                               // why: «<смысл>: <причина ≥ 3 слов>»
  // R23 attack 0,15 с: замер sfx_check.py — капли/попы/щелчки 0–0,07 с, whoosh_thin 0,18, paper_card-2 (шуршит-свистит) 0,25
  R23: { gain: -22, gainVoice: -25, attack: 0.15, hiss: 0.5, hissLen: 0.3, ban: /whoosh|swoosh|swish|whistle|свист/i },
  // v3d (18.11 22:33, отзыв Нарека на выложенный lenin-story-02: «хаотично, не по смыслу; голова Ленина отдельно; музыки не слышно»).
  // Включаются полем сценария "template": "v3d" (все новые ролики); старые эталоны собраны до правила.
  R24: { ban: ['split'] },                               // приём режет предмет на части (голова отдельно) — нельзя; вырезка (cut) не уезжает внутри рамки
  // R25: музыка обязательна и слышна весь ролик: громкость дорожки музыки в готовом звуке (ebur128, окно 3 с) не ниже floor LUFS
  // вне входа/ухода; под голосом голос громче музыки на ≥ under LU (музыка под голосом, а не вместо него)
  R25: { floor: -33, under: 6, edge: 1.5 },
  // R26: у плана "word" — слово голоса, на которое он появляется; слово есть во фразе шага и звучит внутри плана (по доле букв фразы)
  R26: { early: 0.35 },
  // R27 (28.11, пункт 3 починки монтажа «пустота», отзыв Нарека «пустых мест много»): картинки плана закрывают в среднем
  // не меньше min поля контента (plans.mjs FIELD = EMPTY_ZONE сборки). До сетки зон g-r11 давал 41–52 %, после — 58–73 %.
  // Только сцены с "zone" (у них сетка GRID в plans.mjs); экран телефона, кружки orbit и последний план (chka.am) — своя раскладка.
  R27: { min: 0.55 },
  // R28 (29.11, пункт 5 починки монтажа «темп», отзыв Нарека «иногда слишком быстро, но не всё медленно»): длина плана — от слов на экране
  // и смысла, а не «примерно 3 секунды». Время прочитать = base + perWord × слов (текст плана + фишка; число «18 000» — одно слово) + accent, если в плане слово-акцент
  // (главная мысль — ей нужна задержка). Профиль темпа — по формату ролика (content/formats/README.md, колонка «Темп»): быстрый / средний / медленный
  // (окно медианы и числа планов на 10 с); внутри любого профиля — не метроном (разброс длин ≥ spread) и не «всё медленно» (долгих ≥ long с не больше longShare).
  // Работает у сцен с meta.format и meta.release ≥ from (r11+): как остальные новые проверки, старые ролики не краснеют задним числом.
  // R29 (29.11, пункт 6 починки монтажа «звук»): музыка — из каталога content/music/catalog.json (verified, без вокала), настроение трека
  // совпадает с настроением формата; без музыки — только если формат это разрешает (music: optional) и в сценарии есть "music_why" (≥ 3 слов).
  // Звуки событий (капли, щелчки, бумага) — R19/R23 (v3c): на каждое появление/уход/движение, мягкие, тише голоса. Громкость ролика — −14 LUFS (build.mjs).
  // Работает у сцен с meta.format и meta.release ≥ from (r11+).
  R29: { from: 11, whyWords: 3 },
  // R30 (29.11, пункт 7 починки монтажа «живой фон», отзыв Нарека «фон иногда меняется и на нём что-то движется»): ролик делится на смысловые
  // части (plans.mjs planBackdrop), у части — семья фона и мотив движения (src/parts/Backdrop.tsx). Частей ≥ parts (ролик ≥ long с — partsLong),
  // семей ≥ families (≥ long с — familiesLong), одна семья ≤ maxShare длины, соседние части — разные семья и мотив, часть ≥ minPart с (без мелькания).
  // R31: вещички по словам — значок на слово голоса из словаря props.json, ≥ 1 на perSec с речи (без голоса — на perSecMute с ролика), вне плашки текста.
  // Покадрово (audit_text.mjs): мотив не быстрее BACKDROP.driftMax px/с и фон не стоит дольше 3 с; по пикселям — голый фон читается как бумага.
  // Работают у сцен с "zone" и meta.release ≥ from (r11+); "backdrop": false у них запрещён.
  R30: { from: 11, parts: 3, partsLong: 4, families: 2, familiesLong: 3, long: 20, maxShare: 0.5, minPart: 2.0 },
  R31: { from: 11, perSec: 6, perSecMute: 8 },
  // R32 (29.11, пункт 8 починки монтажа «разнообразие и начало»; Нарек: «однотипность — проблема №1»): стиль ролика (styles.json, выбирает и
  // сверяет с прошлыми роликами tools/build_video.py law_style) обязан быть ВИДЕН в кадре, а не только записан: набор фонов — ≥ backdropShare
  // длительности живого фона в семьях набора; набор переходов — маска стиля у ≥ transMin планов с картинкой в рамке (если таких планов хватает);
  // набор звуков — ≥ sfxShare звуков событий (не своих списков "sfx") из набора стиля.
  R32: { from: 11, backdropShare: 0.6, transMin: 2, sfxShare: 0.9 },
  R28: {
    base: 0.6, perWord: 0.28, accent: 0.3, from: 11, minPlans: 6,
    profiles: {
      fast: { median: [2.6, 3.2], per10: [3.2, 4.0], spread: 0.8, long: 3.5, longShare: 0.3 },
      mid: { median: [2.8, 4.0], per10: [2.6, 3.8], spread: 1.0, long: 3.5, longShare: 0.45 },
      slow: { median: [3.0, 4.2], per10: [2.2, 3.5], spread: 1.0, long: 3.5, longShare: 0.6 },
    },
    // колонка «Темп» из content/formats/README.md
    formats: { '01': 'fast', '02': 'fast', '03': 'slow', '04': 'mid', '05': 'mid', '06': 'fast', '07': 'slow', '08': 'slow', '09': 'fast', '10': 'mid' },
  },
};
export const TEMPO_NAMES = { fast: 'быстрый', mid: 'средний', slow: 'медленный' };
/** Минимальная длина плана, с: время прочитать текст и фишку плана */
export const readTime = (words, accent = false) => +(R.R28.base + R.R28.perWord * words + (accent ? R.R28.accent : 0)).toFixed(3);
export const RULE_NAMES = {
  R1: 'длина плана', R2: 'планов на 10 с', R3: 'разных приёмов', R4: 'приём подряд', R5: 'одна статичная картинка по центру', R6: 'слои',
  R7: 'переходы (растворения)', R8: 'средняя разница кадров', R9: 'живые / мёртвые полсекунды', R10: 'стоп-кадр', R11: 'крючок',
  R12: 'паузы голоса', R13: 'звук', R14: 'текст', R15: 'стык на границе фразы', R16: 'рамка и тень у картинки', R17: 'одно движение в плане',
  R18: 'голос не звучит сам с собой', R19: 'звук на каждом появлении, исчезновении и движении', R20: 'проезд вбок',
  R21: 'край картинки в кадре', R22: 'смысл приёма (why)', R23: 'мягкий звук (без свиста)',
  R24: 'предмет целиком (не режется маской)', R25: 'музыка слышна весь ролик', R26: 'план привязан к слову голоса',
  R27: 'кадр заполнен (картинка крупно)', R28: 'темп (время прочитать, профиль формата)', R29: 'музыка из каталога или осознанно без неё',
  R30: 'живой фон (части, семьи, мотивы)', R31: 'вещички по словам', R32: 'стиль ролика виден в кадре',
};
const normW = (s) => String(s ?? '').toLowerCase().replace(/[*«»"“”՝,։.!?՞՛:;()\-–—]/g, ' ').replace(/\s+/g, ' ').trim();

// ---------- v3d: R24 предмет целиком, R26 слово-якорь (по разметке) ----------
export const checkV3dRules = ({ facts, voice = null, steps = [] }) => {
  const e = [];
  const add = (r, m) => e.push({ r, m: `${r} ${RULE_NAMES[r]}: ${m}` });
  const P = facts.filter((p) => p.v3);
  for (const p of P) {
    if (R.R24.ban.includes(p.key) && (!p.src2 || p.src === p.src2)) add('R24', `план ${p.i + 1} (${p.key}): приём режет картинку поперёк предмета — части разъезжаются («голова отдельно», отзыв 18.11 22:33); взять loupe / push / count`);
    if (p.cutLayer && p.key === 'cutout') add('R24', `план ${p.i + 1} (cutout): вырезка здания плывёт внутри рамки и режется её краем — предмет показывать целиком (iris / compare / match)`);
  }
  const PH = voice?.speech?.length ? phrasesOf(voice, steps) : null;
  for (const p of P) {
    if (PH && p.at >= PH.end - 0.05) continue;   // после окончания голоса — свободно
    const nm = `план ${p.i + 1} (${p.key}, ${f2(p.at)}–${f2(p.end)} с)`;
    if (!p.word) { add('R26', `${nm}: нет "word" — на какое слово голоса появляется план`); continue; }
    const k = steps.reduce((best, s, j) => (s.at <= p.at + 0.4 ? j : best), 0);
    const s = steps[k];
    const say = normW(s?.vo_say ?? s?.vo), w = normW(p.word);
    const pos = say.indexOf(w);
    if (!s || pos < 0) { add('R26', `${nm}: слова «${p.word}» нет во фразе шага ${k + 1} «${s?.vo ?? ''}» — план не по голосу`); continue; }
    if (!PH || PH.phrases.length !== steps.length) continue;   // без голоса время слова не оценить (R11/R12 и так красные)
    const q = PH.phrases[k], tw = q.from + ((pos + w.length / 2) / Math.max(1, say.length)) * (q.to - q.from);
    if (tw < p.at - R.R26.early - 1e-6 || tw > p.end + 1e-6) add('R26', `${nm}: слово «${p.word}» звучит ≈ ${f2(tw)} с — вне плана`);
  }
  return e;
};

/** R29: выбор музыки в сценарии. music — уже подставленное поле (resolveMusic: auto → объект, "none" → null, нет трека → undefined),
 *  raw — как записано в сценарии, cat — content/music/catalog.json, meta — S.meta + S.music_why. Возвращает { err, noneOk }. */
export const checkMusicChoice = ({ raw, music, cat, meta = {}, why = '' }) => {
  const err = [];
  const rel = +String(meta.release ?? '').replace(/\D/g, '');
  if (meta.format === undefined || !(rel >= R.R29.from) || !cat) return { err, noneOk: false };
  const add = (s) => err.push({ r: 'R29', m: `R29 ${RULE_NAMES.R29}: ${s}` });
  const pol = cat.formats?.[String(meta.format)];
  if (!pol) { add(`формата ${meta.format} нет в content/music/catalog.json (formats)`); return { err, noneOk: false }; }
  const none = raw === 'none' || (raw && typeof raw === 'object' && raw.none === true);
  if (none) {
    const w = String(why || (typeof raw === 'object' ? raw.why : '') || '').trim().split(/\s+/).filter(Boolean).length;
    if (pol.music !== 'optional') add(`формат ${meta.format} требует музыку (catalog.json: ${pol.music}) — без неё нельзя`);
    else if (w < R.R29.whyWords) add(`ролик без музыки — "music_why": причина ≥ ${R.R29.whyWords} слов (почему тишина лучше музыки)`);
    return { err, noneOk: pol.music === 'optional' && w >= R.R29.whyWords };
  }
  if (music === undefined) { add(`"music": "auto" — в каталоге нет verified-трека под настроения формата ${meta.format} (${pol.moods.join('/')}): добавить трек (music_eleven.py) и записать в catalog.json`); return { err, noneOk: false }; }
  if (!music?.file) return { err, noneOk: false };   // нет музыки вообще — скажет R25
  const key = Object.entries(cat.tracks).find(([, t]) => String(t.file) === String(music.file).replace(/^repo:/, ''))?.[0];
  if (!key) { add(`трек ${music.file} не в каталоге content/music/catalog.json — записать (настроение, BPM, вокала нет, лицензия)`); return { err, noneOk: false }; }
  const t = cat.tracks[key];
  if (!t.verified) add(`трек ${key} не отмечен verified (не прослушан/замерен) — для роликов только verified`);
  if (t.vocals !== false) add(`трек ${key}: вокал не исключён (vocals ≠ false) — музыка только без голоса`);
  if (!t.moods.some((x) => pol.moods.includes(x))) add(`трек ${key} (${t.moods.join('/') || 'без настроения'}) не подходит формату ${meta.format} (${pol.moods.join('/')}): взять node content/remotion/music_pick.mjs`);
  return { err, noneOk: false };
};

/** R25 по замеру дорожки музыки (build.mjs: music → ebur128 short-term, голос → тоже). m = {has, S: [[t, lufs]], V: [[t, lufs]], dur, fi, fo} */
export const checkMusic = (m, { noneOk = false } = {}) => {
  const e = [];
  const add = (s) => e.push({ r: 'R25', m: `R25 ${RULE_NAMES.R25}: ${s}` });
  if (noneOk && m && !m.has) return e;   // R29: формат разрешает ролик без музыки, причина записана в сценарии
  if (!m || !m.has) { add('музыки нет — "music" в сценарии обязателен (100–120 BPM, без вокала; отзыв 18.11 22:33: «музыки почти не было слышно»)'); return e; }
  // окно short-term ebur128 — 3 с: до 3-й секунды оно не наполнено и даёт −120 LUFS (замер, не тишина)
  const a = Math.max((m.fi ?? 1) + R.R25.edge, 3.0), b = m.dur - (m.fo ?? 2) - R.R25.edge;
  const low = m.S.filter(([t, l]) => t >= a && t <= b && !(l >= R.R25.floor));
  if (low.length) add(`музыка тише ${R.R25.floor} LUFS (окно 3 с) ${f2(low.length / 10)} с, самая тихая ${Math.min(...low.map((x) => x[1] === null ? -99 : x[1])).toFixed(1)} LUFS на ${f2(low[0][0])} с — поднять "db"`);
  const vi = new Map((m.V ?? []).map(([t, l]) => [t.toFixed(1), l]));
  const over = m.S.filter(([t, l]) => t >= a && t <= b && vi.get(t.toFixed(1)) > -40 && vi.get(t.toFixed(1)) - l < R.R25.under);
  if (over.length) add(`под голосом музыка ближе ${R.R25.under} LU к голосу ${f2(over.length / 10)} с (с ${f2(over[0][0])} с) — голос тонет`);
  return e;
};

/** Фразы голоса по шагам сюжета: граница шага = пауза между кусками речи рядом с step.at. */
export const phrasesOf = (voice, steps = []) => {
  const sp = [...(voice?.speech ?? [])].sort((a, b) => a[0] - b[0]);
  if (!sp.length) return null;
  const gaps = [];
  for (let k = 1; k < sp.length; k++) gaps.push({ a: sp[k - 1][1], b: sp[k][0] });
  const bounds = [], bad = [];
  steps.slice(1).forEach((s, k) => {
    // пауза между фразами — самая длинная из пауз рядом с началом шага (короткие паузы внутри слова — не граница)
    const d = (q) => Math.abs((q.a + q.b) / 2 - s.at);
    const near = gaps.filter((q) => d(q) <= R.R15.stepTol);
    const g = near.length ? near.reduce((best, q) => (q.b - q.a > best.b - best.a + 1e-3 || (Math.abs(q.b - q.a - (best.b - best.a)) <= 1e-3 && d(q) < d(best)) ? q : best))
      : gaps.reduce((best, q) => (!best || d(q) < d(best) ? q : best), null);
    if (!near.length) bad.push({ step: k + 2, at: s.at, near: g });
    else if (!bounds.includes(g)) bounds.push(g);
  });
  bounds.sort((p, q) => p.a - q.a);
  const start = sp[0][0], end = sp[sp.length - 1][1];
  const phrases = [];
  let a = start;
  for (const g of bounds) { phrases.push({ from: a, to: g.a }); a = g.b; }
  phrases.push({ from: a, to: end });
  return { phrases, bounds, gaps, bad, start, end };
};
const f2 = (x) => String(+(+x).toFixed(2)).replace('.', ',');
const median = (a) => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : 0; };

// ---------- старые сценарии: планы из карточек (карточка = план «card») ----------
export const legacyFacts = (cards, items, dur) => {
  const cs = [...cards].sort((a, b) => a.at - b.at);
  const caps = items.filter((i) => i.kind === 'caption');
  return cs.map((c, k) => {
    const at = Math.max(0, c.at), end = k + 1 < cs.length ? Math.max(at, cs[k + 1].at) : Math.min(dur, c.at + c.dur);
    const keyZ = (c.cam?.keys ?? []).map((q) => +q[3]);
    const zs = [c.cam?.from?.[2] ?? 1, c.cam?.to?.[2] ?? 1.06, ...keyZ];
    const zoomRange = Math.max(...zs) / Math.min(...zs) - 1;
    const pan = Math.max(Math.abs((c.cam?.from?.[0] ?? 0.5) - (c.cam?.to?.[0] ?? 0.5)), Math.abs((c.cam?.from?.[1] ?? 0.5) - (c.cam?.to?.[1] ?? 0.5)));
    const over = items.filter((i) => !['sfx', 'caption'].includes(i.kind) && i.at < end && (i.dur ? i.at + i.dur : dur) > at);
    const moving = over.filter((i) => ['tag', 'icon', 'loupe', 'tap', 'dot', 'ruler', 'stamp'].includes(i.kind));
    const layers = ['бумага', ...(zoomRange > 0.01 || c.keys?.length || c.float ? ['карточка'] : []), ...(c.compare ? ['ручка шторки'] : []), ...new Set(moving.map((i) => i.kind))];
    const centered = Math.abs((c.x ?? 540) - 540) < 60;
    const fade = (type, d) => ({ type, dur: d });
    const tin = c.at + c.enterDur <= 0.001 ? fade('cut', 0) : c.enter === 'soft' ? fade('fade', c.enterDur) : c.enter === 'depth' ? fade('zoomin', c.enterDur) : fade('slide', c.enterDur);
    const tout = c.exit === 'soft' || c.exit === 'into' || c.exit === 'depth' ? fade('fade', c.exitDur) : c.exit === 'none' ? fade('cut', 0) : fade('slide', c.exitDur);
    const cap = caps.filter((q) => q.at < end && q.at + q.dur > at);
    const tags = over.filter((i) => ['tag', 'chip', 'counter'].includes(i.kind));
    const tx = [...cap, ...tags];
    return {
      i: k, key: 'card', at, dur: +(end - at).toFixed(3), end, tin, tout, tod: false, layers,
      static: centered && !c.compare && !c.keys?.length && zoomRange <= R.R5.zoom && pan <= 0.15 && moving.length === 0,
      text: tx.length ? { from: Math.min(...tx.map((q) => q.at)), to: Math.max(...tx.map((q) => q.at + (q.dur || dur))), box: cap[0]?.box ?? [0, 0, 0, 0], accents: Math.max(0, ...cap.map((q) => (String(q.text).match(/\*[^*]+\*/g) ?? []).length)) } : null,
      legacy: true,
    };
  });
};

// ---------- R1–R7, R11, R14, R15 по планам ----------
export const checkPlanRules = ({ facts, dur, events = [], voice = null, steps = [], noVoice = false, tempo = null }) => {
  const e = [];
  const add = (r, m) => e.push({ r, m: `${r} ${RULE_NAMES[r]}: ${m}` });
  const P = facts, n = P.length;
  if (!n) { add('R1', 'планов нет'); return e; }
  const durs = P.map((p) => p.dur);
  // R1 (18.11: темп kuk-story-01 — медиана 2,6–4,2 с, план не короче 2,0 с, первый — 1,5 с)
  const md = median(durs);
  if (md > R.R1.median + 1e-6) add('R1', `медиана ${f2(md)} с > ${f2(R.R1.median)} с`);
  if (md < R.R1.medianMin - 1e-6) add('R1', `медиана ${f2(md)} с < ${f2(R.R1.medianMin)} с — слишком часто (эталон темпа kuk-story-01: 3,6 с)`);
  P.forEach((p, k) => {
    const last = k === n - 1;
    const lim = last ? R.R1.last : p.screenCam || p.key === 'compare' ? R.R1.screen : R.R1.body;
    if (p.dur > lim + 1e-6) add('R1', `план ${k + 1} (${p.key}, ${f2(p.at)}–${f2(p.end)} с) длится ${f2(p.dur)} с > ${f2(lim)} с${last ? ' (финальный)' : ''}`);
    const lo = k === 0 ? R.R1.first : R.R1.min;
    if (p.dur < lo - 1e-6) add('R1', `план ${k + 1} (${p.key}, ${f2(p.at)}–${f2(p.end)} с) длится ${f2(p.dur)} с < ${f2(lo)} с — не успеть понять`);
  });
  // R2
  const per10 = (n / dur) * 10;
  if (per10 < R.R2.per10 - 1e-6) add('R2', `${f2(per10)} плана на 10 с < ${R.R2.per10} (${n} планов за ${f2(dur)} с)`);
  if (per10 > R.R2.per10max + 1e-6) add('R2', `${f2(per10)} плана на 10 с > ${f2(R.R2.per10max)} — слишком часто (${n} планов за ${f2(dur)} с; kuk-story-01 — 2,84)`);
  // R3
  const keys = [...new Set(P.map((p) => p.key))];
  // порог ≥ 7 — для роликов 20–30 с; короче 20 с (по R1 там ≤ 9 планов) — каждый план своим приёмом
  const need3 = dur < 20 ? Math.min(R.R3.keys, n) : R.R3.keys;
  if (keys.length < need3) add('R3', `приёмов ${keys.length} (${keys.join(', ')}) < ${need3}${dur < 20 ? ' (ролик короче 20 с: каждый план — свой приём)' : ''}`);
  // R4
  for (let k = 1; k < n; k++) if (P[k].key === P[k - 1].key) add('R4', `планы ${k} и ${k + 1} — один приём «${P[k].key}» подряд`);
  const cnt = {}; for (const p of P) cnt[p.key] = (cnt[p.key] ?? 0) + 1;
  for (const [k, v] of Object.entries(cnt)) if (v > R.R4.maxPerKey) add('R4', `«${k}» ${v} раз > ${R.R4.maxPerKey}`);
  if ((cnt.slam ?? 0) + (cnt.gather ?? 0) > R.R4.slamGather) add('R4', `slam + gather ${(cnt.slam ?? 0) + (cnt.gather ?? 0)} > ${R.R4.slamGather}`);
  // R5
  const st = P.filter((p) => p.static);
  const stLen = st.reduce((a, p) => a + p.dur, 0);
  if (stLen / dur > R.R5.share + 1e-6) add('R5', `«картинка в центре + зум» ${Math.round((stLen / dur) * 100)} % ролика (${f2(stLen)} с) > ${Math.round(R.R5.share * 100)} % — планы ${st.map((p) => p.i + 1).join(', ')}`);
  for (const p of st) if (p.dur > R.R5.maxLen + 1e-6) add('R5', `план ${p.i + 1} (${f2(p.at)}–${f2(p.end)} с): одна картинка по центру, движение только зум ≤ 15 %, ${f2(p.dur)} с > ${f2(R.R5.maxLen)} с`);
  // R6
  const rich = P.filter((p) => p.layers.length >= R.R6.layers).length;
  if (rich / n < R.R6.share - 1e-6) add('R6', `≥ ${R.R6.layers} движущихся слоёв у ${rich} из ${n} планов (${Math.round((rich / n) * 100)} % < ${Math.round(R.R6.share * 100)} %); бедные: ${P.filter((p) => p.layers.length < R.R6.layers).map((p) => `${p.i + 1} [${p.layers.join(', ')}]`).join('; ')}`);
  // R7
  P.forEach((p, k) => {
    const nm = `план ${k + 1} (${p.key})`;
    for (const [side, tr] of [['вход', p.tin], ['уход', p.tout]]) {
      if (!tr || tr.type === 'cut') continue;
      if (tr.type === 'fade' && tr.dur > R.R7.fade + 1e-6 && !p.tod) add('R7', `${nm}: ${side} растворением ${f2(tr.dur)} с > ${f2(R.R7.fade)} с (можно только при смене времени суток, "tod": true)`);
      else if (side === 'вход' && tr.type !== 'fade' && (tr.dur < R.R7.inMin - 1e-6 || tr.dur > R.R7.inMax + 1e-6)) add('R7', `${nm}: вход «${tr.type}» ${f2(tr.dur)} с — нужно ${f2(R.R7.inMin)}–${f2(R.R7.inMax)} с`);
      else if (side === 'уход' && tr.type === 'zoom' && (tr.dur < R.R7.zoomMin - 1e-6 || tr.dur > R.R7.zoomMax + 1e-6)) add('R7', `${nm}: пролёт ${f2(tr.dur)} с — нужно ${f2(R.R7.zoomMin)}–${f2(R.R7.zoomMax)} с`);
      else if (side === 'уход' && tr.type !== 'zoom' && tr.type !== 'fade' && (tr.dur < R.R7.outMin - 1e-6 || tr.dur > R.R7.outMax + 1e-6)) add('R7', `${nm}: уход «${tr.type}» ${f2(tr.dur)} с — нужно ${f2(R.R7.outMin)}–${f2(R.R7.outMax)} с`);
    }
  });
  // R11
  if (P[0].at > 0.011) add('R11', `первый план начинается на ${f2(P[0].at)} с — кадр 0 пустой`);
  if (P[0].tin?.type === 'fade') add('R11', 'кадр 0 проявляется растворением — кадр 0 должен уже двигаться');
  const t0 = Math.min(...P.filter((p) => p.text).map((p) => p.text.from));
  if (!(t0 <= R.R11.text + 1e-6)) add('R11', `первый текст на ${Number.isFinite(t0) ? f2(t0) : '—'} с > ${f2(R.R11.text)} с`);
  if (n > 1) {
    const isQ = /[՞?]/.test(steps[0]?.vo ?? steps[0]?.caption ?? '');
    // конец вопроса — по словам ElevenLabs (words.json), нет их — по паузам mp3
    const qEnd = !isQ ? null : voice?.phraseEnds?.[0] ?? (voice?.speech?.length ? phrasesOf(voice, steps)?.phrases[0].to : null) ?? null;
    const PH1 = qEnd === null ? null : { phrases: [{ to: qEnd }] };
    const lim = PH1 ? Math.min(R.R11.qMax, Math.max(R.R11.firstCut, qEnd + R.R11.qTail)) : R.R11.firstCut;
    if (P[1].at > lim + 1e-6) add('R11', `первая смена плана на ${f2(P[1].at)} с > ${f2(lim)} с${PH1 ? ` (конец вопроса ${f2(PH1.phrases[0].to)} с + ${f2(R.R11.qTail)} с, не дольше ${f2(R.R11.qMax)} с)` : ''}`);
    else if (P[1].at > R.R11.firstCut + 1e-6 && P[0].live0 === false) add('R11', `первый план ${f2(P[1].at)} с > ${f2(R.R11.firstCut)} с без движения с кадра 0 — камера или шторка должны идти сразу`);
  }
  if (n === 1) add('R11', 'план один — смены нет');
  // "voice": "none" (ролик без голоса, Нарек 28.11 23:07): крючок несёт текст — он уже проверен выше (≤ 0,3 с), первое слово голоса не меряется
  if (!voice?.has) { if (!noVoice) add('R11', 'голоса нет — первое слово ≤ 0,3 с не проверить (ролик без голоса к посту не готов)'); }
  else if (voice.first > R.R11.voice + 1e-6) add('R11', `первое слово голоса на ${f2(voice.first)} с > ${f2(R.R11.voice)} с`);
  // R14
  const iv = P.filter((p) => p.text).map((p) => [Math.max(0, p.text.from), Math.min(dur, p.text.to)]).sort((a, b) => a[0] - b[0]);
  let cov = 0, c0 = -1, c1 = -1;
  for (const [a, b] of iv) { if (a > c1) { if (c1 > c0) cov += c1 - c0; c0 = a; c1 = b; } else c1 = Math.max(c1, b); }
  if (c1 > c0) cov += c1 - c0;
  if (cov / dur < R.R14.share - 1e-6) add('R14', `текст на экране ${Math.round((cov / dur) * 100)} % времени < ${Math.round(R.R14.share * 100)} %`);
  for (const p of P) if (p.text && p.text.accents > R.R14.accents) add('R14', `план ${p.i + 1}: слов-акцентов ${p.text.accents} > ${R.R14.accents}`);
  const cen = (b) => [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
  const T = P.filter((p) => p.text);
  for (let k = 2; k < T.length; k++) {
    const [a, b, c] = [T[k - 2], T[k - 1], T[k]].map((p) => cen(p.text.box));
    const same = (u, v) => Math.abs(u[0] - v[0]) < R.R14.samePlace && Math.abs(u[1] - v[1]) < R.R14.samePlace;
    if (same(a, b) && same(b, c)) add('R14', `текст планов ${T[k - 2].i + 1}, ${T[k - 1].i + 1}, ${T[k].i + 1} стоит на одном месте — менять место хотя бы через план`);
  }
  // R15 (18.11): смена плана — на границе фразы голоса, не на слове и не на доле музыки
  const PH = voice?.speech?.length ? phrasesOf(voice, steps) : null;
  if (PH) {
    for (const b of PH.bad) add('R15', `шаг ${b.step} (${f2(b.at)} с) начинается не на паузе голоса${b.near ? ` (ближайшая пауза ${f2(b.near.a)}–${f2(b.near.b)} с)` : ''} — сдвинуть шаг на паузу между фразами`);
    const inner = PH.phrases.map(() => 0);
    const covered = PH.bounds.map(() => false);
    for (let k = 1; k < n; k++) {
      const c = P[k].at, nm = `смена плана ${k} → ${k + 1} на ${f2(c)} с`;
      if (c >= PH.end - 0.05 || c <= PH.start + 0.05) continue;   // до первого слова и после последнего — свободно
      const bi = PH.bounds.findIndex((g) => c >= g.a - R.R15.pause - 1e-6 && c <= g.b + R.R15.pause + 1e-6);
      if (bi >= 0) { covered[bi] = true; continue; }
      const pi = PH.phrases.findIndex((q) => c > q.from && c < q.to);
      if (pi < 0) { add('R15', `${nm}: не на границе фразы`); continue; }
      const q = PH.phrases[pi], len = q.to - q.from;
      const onGap = PH.gaps.some((g) => g.a > q.from && g.b < q.to && c >= g.a - R.R15.word - 1e-6 && c <= g.b + R.R15.word + 1e-6);
      if (len < R.R15.long - 1e-6) add('R15', `${nm}: внутри фразы ${f2(q.from)}–${f2(q.to)} с (${f2(len)} с < ${f2(R.R15.long)} с — короткую фразу не резать)`);
      else if (c - q.from < R.R15.edge - 1e-6 || q.to - c < R.R15.edge - 1e-6) add('R15', `${nm}: ближе ${f2(R.R15.edge)} с к краю фразы ${f2(q.from)}–${f2(q.to)} с`);
      else if (!onGap) add('R15', `${nm}: посреди слова (внутри фразы рез только на паузе между словами ±${f2(R.R15.word)} с)`);
      else if (++inner[pi] > R.R15.innerPerPhrase) add('R15', `фраза ${pi + 1} (${f2(q.from)}–${f2(q.to)} с): смен внутри ${inner[pi]} > ${R.R15.innerPerPhrase}`);
    }
    covered.forEach((ok, k) => { if (!ok) add('R15', `граница фраз ${k + 1} → ${k + 2} (пауза ${f2(PH.bounds[k].a)}–${f2(PH.bounds[k].b)} с) без смены плана — новая мысль, новая картинка`); });
  }
  // R16 (18.11): картинка на фоне — всегда в паспарту и с тенью (под обрез и размытым фоном — нельзя)
  for (const p of P) {
    if (p.framed === undefined) continue;   // старые сценарии: рамку рисует карточка
    // 28.11: начало photo-full (первый план, правило 7) — фото на весь экран по замыслу, без рамки; R21 проверяет, что оно закрывает кадр целиком
    if (p.bleed && p.openFull) continue;
    if (p.bleed) add('R16', `план ${p.i + 1} (${p.key}): картинка под обрез, без рамки и тени`);
    else if (p.picOnBg) add('R16', `план ${p.i + 1} (${p.key}): картинка фоном без рамки (убрать src или взять приём с карточкой)`);
    else if (!p.framed) add('R16', `план ${p.i + 1} (${p.key}): рамка уже ${R.R16.mat} px`);
  }
  // R17 (18.11): внутри плана — одно движение камеры; смены картинки внутри плана не чаще раза в 0,5 с и не больше трёх
  for (const p of P) {
    if (p.moves !== undefined && p.moves > R.R17.moves) add('R17', `план ${p.i + 1} (${p.key}): быстрых движений камеры ${p.moves} > ${R.R17.moves}`);
    const t = [0, ...(p.inner ?? [])];
    for (let k = 1; k < t.length; k++) if (t[k] - t[k - 1] < R.R17.innerGap - 1e-6) { add('R17', `план ${p.i + 1} (${p.key}): смена картинки внутри через ${f2(t[k] - t[k - 1])} с < ${f2(R.R17.innerGap)} с`); break; }
    if ((p.inner ?? []).length > R.R17.innerMax) add('R17', `план ${p.i + 1} (${p.key}): смен картинки внутри ${p.inner.length} > ${R.R17.innerMax}`);
  }
  // ---------- v3c ----------
  const V3 = P.filter((p) => p.v3);
  if (V3.length) {
    // R20: проезд вбок — редко (≈ 1 на 10 с) и не в соседних планах; только у смысла «панорама» (R22)
    const pans = V3.filter((p) => p.pan?.on);
    const N = Math.max(R.R20.minN, Math.round(dur / R.R20.perSec));
    const desc = (p) => `${p.i + 1} (${p.key}${p.pan.px ? `, картинка едет ${p.pan.px} px` : ''}${p.pan.card >= 30 ? `, карточка ${p.pan.card} px` : ''})`;
    if (pans.length > N) add('R20', `проездов вбок ${pans.length} > ${N} (≈ 1 на ${R.R20.perSec} с ролика ${f2(dur)} с): планы ${pans.map(desc).join(', ')}`);
    for (let k = 1; k < pans.length; k++) if (pans[k].i === pans[k - 1].i + 1) add('R20', `проезд вбок в соседних планах ${pans[k - 1].i + 1} и ${pans[k].i + 1}`);
    // R21: рамка картинки целиком в видимом кадре при любом движении; картинка в окне не меньше окна (иначе пусто у края)
    for (const p of V3) {
      if (p.edge) add('R21', `план ${p.i + 1} (${p.key}): на ${f2(p.edge.t)} с плана картинка с рамкой уходит за край кадра — ${p.edge.side}`);
      if (p.zmin !== null && p.zmin < R.R21.zmin - 1e-6) add('R21', `план ${p.i + 1} (${p.key}): камера ×${f2(p.zmin)} < ×1 — картинка меньше своего окна, край виден`);
    }
    // R22: у каждого плана — смысл из таблицы MOTION-V3 §9, приём служит этому смыслу; проезд — только у «панорамы»
    for (const p of V3) {
      const nm = `план ${p.i + 1} (${p.key})`;
      if (!p.why) { add('R22', `${nm}: нет "why" — зачем этот приём («<смысл>: <причина>»)`); continue; }
      if (!p.whyP) { add('R22', `${nm}: why «${p.why}» — нужно «<смысл>: <причина>»`); continue; }
      const S = SENSE[p.whyP.sense];
      if (!S) { add('R22', `${nm}: смысл «${p.whyP.sense}» не из таблицы (${Object.keys(SENSE).join(', ')})`); continue; }
      if (!S.keys.includes(p.key)) add('R22', `${nm}: приём не служит смыслу «${p.whyP.sense}» — ему подходят ${S.keys.join(', ')}`);
      if (p.whyP.reason.split(/\s+/).filter(Boolean).length < R.R22.reasonWords) add('R22', `${nm}: причина «${p.whyP.reason}» — меньше ${R.R22.reasonWords} слов`);
      if (p.pan?.on && p.whyP.sense !== 'панорама') add('R22', `${nm}: проезд вбок без смысла «панорама» (смысл «${p.whyP.sense}»)`);
    }
    // R27: кадр заполнен — картинка крупно, без «всё на весь экран» (под обрез — R16)
    for (const p of V3) {
      if (p.fill === null || p.fill === undefined) continue;
      if (p.fill < R.R27.min - 1e-6) add('R27', `план ${p.i + 1} (${p.key}): картинка закрывает ${Math.round(p.fill * 100)} % поля кадра < ${Math.round(R.R27.min * 100)} % — крупнее: сетка зон (plans.mjs GRID) растит карточку сама, если плашка над или под картинкой, а не посреди неё; у stack / open / count — дать "box" крупнее; под обрез — нельзя (R16)`);
    }
  }
  // R28: темп — время прочитать и профиль формата
  if (tempo?.format !== undefined && tempo.release >= R.R28.from) {
    const prof = R.R28.profiles[R.R28.formats[String(tempo.format)] ?? 'mid'], pn = TEMPO_NAMES[R.R28.formats[String(tempo.format)] ?? 'mid'];
    for (const p of P) {
      const w = p.read?.words ?? 0;
      if (!w) continue;
      const need = readTime(w, p.read.accent);
      if (p.dur < need - 1e-6) add('R28', `план ${p.i + 1} (${p.key}): на экране ${w} слов${p.read.accent ? ' и слово-акцент' : ''} — читать ${f2(need)} с (${R.R28.base} + ${R.R28.perWord} × слов${p.read.accent ? ` + ${R.R28.accent}` : ''}), а план ${f2(p.dur)} с — удлинить план или сократить текст`);
    }
    if (n >= R.R28.minPlans) {
      if (md < prof.median[0] - 1e-6 || md > prof.median[1] + 1e-6) add('R28', `формат ${tempo.format} — темп «${pn}»: медиана плана ${f2(md)} с вне ${f2(prof.median[0])}–${f2(prof.median[1])} с`);
      if (per10 < prof.per10[0] - 1e-6 || per10 > prof.per10[1] + 1e-6) add('R28', `формат ${tempo.format} — темп «${pn}»: ${f2(per10)} плана на 10 с вне ${prof.per10[0]}–${prof.per10[1]}`);
      const sp = Math.max(...durs) - Math.min(...durs);
      if (sp < prof.spread - 1e-6) add('R28', `планы почти одной длины (разброс ${f2(sp)} с < ${prof.spread} с) — метроном: короткие и долгие планы чередовать по смыслу`);
      const lg = P.filter((p) => p.dur >= prof.long - 1e-6).length;
      if (lg / n > prof.longShare + 1e-6) add('R28', `долгих планов (≥ ${prof.long} с) ${lg} из ${n} = ${Math.round((lg / n) * 100)} % > ${Math.round(prof.longShare * 100)} % для темпа «${pn}» — всё медленно`);
    }
  }
  return e;
};

// ---------- R19: у каждого события картинки (появление, исчезновение, движение, смена внутри) — свой звук ----------
export const checkSoundScheme = (facts, events) => {
  const e = [];
  const add = (m) => e.push({ r: 'R19', m: `R19 ${RULE_NAMES.R19}: ${m}` });
  const ev = (events ?? []).filter((x) => x.file);
  for (const p of facts.filter((q) => q.v3)) for (const v of p.vis ?? []) {
    if (!ev.some((x) => Math.abs(x.t - v.t) <= R.R19.tol + 1e-6)) add(`план ${p.i + 1} (${p.key}): ${v.what} на ${f2(v.t)} с — без звука${(events ?? []).some((x) => Math.abs(x.t - v.t) <= R.R19.tol && !x.file) ? ' (файла звука этого типа нет в content/sfx/)' : ''}`);
  }
  return e;
};

// ---------- R23: звуки мягкие — без свиста/whoosh (по имени и по звуку), тихие, под голосом ещё тише ----------
// probe — ответ sfx_check.py: {файл: {attack, hiss, loud}}
export const checkSoftSounds = (events, probe) => {
  const e = [];
  const add = (m) => e.push({ r: 'R23', m: `R23 ${RULE_NAMES.R23}: ${m}` });
  const ev = (events ?? []).filter((x) => x.v3 && x.file);
  const seen = new Set();
  for (const x of ev) {
    const nm = `${f2(x.t)} с «${x.what}» (${x.file})`;
    if (R.R23.ban.test(String(x.type)) || R.R23.ban.test(String(x.file))) add(`${nm}: свист/whoosh запрещён — мягкий звук своей роли (капля, поп, щелчок, шелест бумаги)`);
    if (!x.accent && x.gain_db > R.R23.gain + 1e-6) add(`${nm}: громкость ${x.gain_db} dB > ${R.R23.gain} dB`);
    if (!x.accent && x.under_voice && x.gain_db > R.R23.gainVoice + 1e-6) add(`${nm}: под голосом ${x.gain_db} dB > ${R.R23.gainVoice} dB`);
    if (seen.has(x.file)) continue;
    seen.add(x.file);
    const pr = probe?.[x.file];
    if (!probe) { add('замер звуков не запустился (python3 + numpy, content/remotion/sfx_check.py)'); return e; }
    if (!pr) { add(`${x.file}: нет замера`); continue; }
    if (pr.attack > R.R23.attack + 1e-6) add(`${x.file}: нарастает ${f2(pr.attack)} с до пика (> ${f2(R.R23.attack)} с) — это свист/whoosh или звук опаздывает от события`);
    if (pr.hiss > R.R23.hiss && pr.loud > R.R23.hissLen) add(`${x.file}: шипит/свистит — выше 4 кГц ${Math.round(pr.hiss * 100)} % звука ${f2(pr.loud)} с`);
  }
  return e;
};

// ---------- R12 по -vo.json ----------
// noVoice — сцена объявила "voice": "none" (ролик без голоса, решение Нарека 28.11 23:07): проверять нечего, кроме того, что голоса и нет.
export const checkVoiceRules = (vo, { noVoice = false } = {}) => {
  const e = [];
  const add = (m) => e.push({ r: 'R12', m: `R12 ${RULE_NAMES.R12}: ${m}` });
  if (noVoice) { if (vo?.voice?.length) add(`сцена объявила "voice": "none", а голос лежит (${vo.voice.join(', ')}) — убрать файл или поле`); return e; }
  if (!vo || !vo.voice) { add('голоса нет (content/vo/<имя>.mp3) — ролик без голоса к посту не готов'); return e; }
  for (const s of vo.silences_inside ?? []) if (s.dur > R.R12.gap + 1e-6) add(`тишина внутри голоса ${f2(s.dur)} с на ${f2(s.at)} с ролика > ${f2(R.R12.gap)} с (silencedetect −35 dB) — дубль с робот-паузой: переозвучить (резать паузы нельзя)`);
  for (const g of vo.gaps ?? []) if (g.dur > R.R12.gap + 1e-6) add(`между фразами ${g.from} и ${g.to} — ${f2(g.dur)} с тишины > ${f2(R.R12.gap)} с`);
  // R18 (18.11, «два голоса одновременно»): куски голоса на шкале ролика не налезают друг на друга; один файл/кусок файла — один раз
  const r18 = (m) => e.push({ r: 'R18', m: `R18 ${RULE_NAMES.R18}: ${m}` });
  const ph = (vo.phrases ?? []).map((p, k) => ({ k: k + 1, a: p.at, b: p.at + p.len / (p.tempo || 1), f: `${(vo.voice ?? [])[0] ?? ''}`, from: p.file_from, to: p.file_to }));
  for (let i = 0; i < ph.length; i++) for (let j = i + 1; j < ph.length; j++) {
    const o = Math.min(ph[i].b, ph[j].b) - Math.max(ph[i].a, ph[j].a);
    if (o > R.R18.overlap) r18(`фразы ${ph[i].k} (${f2(ph[i].a)}–${f2(ph[i].b)} с) и ${ph[j].k} (${f2(ph[j].a)}–${f2(ph[j].b)} с) звучат разом ${f2(o)} с`);
    const fo = Math.min(ph[i].to, ph[j].to) - Math.max(ph[i].from, ph[j].from);
    if ((vo.voice ?? []).length === 1 && fo > R.R18.overlap) r18(`фразы ${ph[i].k} и ${ph[j].k} берут один и тот же кусок записи (${f2(Math.max(ph[i].from, ph[j].from))}–${f2(Math.min(ph[i].to, ph[j].to))} с) — голос повторится`);
  }
  return e;
};

/** R18 по готовому звуку: voice_check.py — каждый кусок голоса (0,5 с) найден в звуке ролика ровно в одном месте. */
export const checkVoiceEcho = (res) => {
  const e = [];
  const add = (m) => e.push({ r: 'R18', m: `R18 ${RULE_NAMES.R18}: ${m}` });
  if (!res) { add('проверка звука не запустилась (python3 + numpy, content/remotion/voice_check.py)'); return e; }
  if (res.error) { add(`проверка звука: ${res.error}`); return e; }
  for (const d of res.echo ?? []) add(`кусок голоса ${f2(d.t)} с звучит ещё раз на ${f2(d.at)} с (r ${f2(d.r)} ≥ ${f2(R.R18.echo)}) — два голоса разом`);
  for (const d of res.shifted ?? []) add(`кусок голоса ${f2(d.t)} с стоит в ролике на ${f2(d.at)} с (сдвиг ${f2(d.at - d.t)} с)`);
  return e;
};

// ---------- R13 по -events.json (+ речь) ----------
export const checkSoundRules = (evj, vo, dur) => {
  const e = [];
  const add = (m) => e.push({ r: 'R13', m: `R13 ${RULE_NAMES.R13}: ${m}` });
  const ev = (evj?.events ?? []).filter((x) => x.file !== null).sort((a, b) => a.t - b.t);
  const per = ev.length / dur;
  if (per < R.R13.min - 1e-6 || per > R.R13.max + 1e-6) add(`${f2(per)} событий в с (${ev.length} за ${f2(dur)} с) — нужно ${f2(R.R13.min)}–${f2(R.R13.max)}`);
  // тишина: события + речь голоса + длинные звуки закрывают время
  const cover = [...ev.map((x) => [x.t, x.t + Math.max(0.05, x.len ? x.len - (x.fade ?? 0.3) : 0.05)]), ...(vo?.speech ?? [])].sort((a, b) => a[0] - b[0]);
  let cur = 0, worst = { g: 0, at: 0 };
  for (const [a, b] of cover) { if (a - cur > worst.g) worst = { g: a - cur, at: cur }; cur = Math.max(cur, b); }
  if (dur - cur > worst.g) worst = { g: dur - cur, at: cur };
  if (worst.g > R.R13.gap + 1e-6) add(`тишина ${f2(worst.g)} с с ${f2(worst.at)} с > ${f2(R.R13.gap)} с (голос считается звуком)`);
  const acc = ev.filter((x) => x.accent || /^stamp/.test(String(x.type))).length;
  if (acc > R.R13.accents) add(`акцентов ${acc} > ${R.R13.accents}`);
  return e;
};

// ---------- R8–R10 по mp4 (ours.py) ----------
export const measureMotion = (mp4, ff = 'ffmpeg') => {
  const r = spawnSync(ff, ['-hide_banner', '-i', mp4, '-an', '-vf', 'fps=30,scale=320:-2,format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG', '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 1 << 28 });
  const d = [...String(r.stderr).matchAll(/YAVG=([\d.]+)/g)].map((m) => +m[1]);
  return motionStats(d);
};
export const motionStats = (d, fps = 30) => {
  const n = d.length;
  if (!n) return null;
  const dur = n / fps;
  const mean = d.reduce((a, x) => a + x, 0) / n;
  const still = d.filter((x) => x < R.R10.still).length / n;
  const half = [];
  for (let s = 0; s + 15 <= n; s += 15) half.push(d.slice(s, s + 15).reduce((a, x) => a + x, 0) / 15);
  const live = half.filter((h) => h > R.R9.liveAt).length / Math.max(1, half.length), dead = half.filter((h) => h < R.R9.deadAt).length / Math.max(1, half.length);
  let run = 0, maxRun = 0, maxAt = 0;
  const tailFrom = Math.max(0, n - Math.round(R.R10.tail * fps));
  for (let k = 0; k < tailFrom; k++) { if (d[k] < R.R10.still) { run++; if (run > maxRun) { maxRun = run; maxAt = (k - run + 1) / fps; } } else run = 0; }
  return { frames: n, dur: +dur.toFixed(2), mean: +mean.toFixed(2), still: +still.toFixed(3), live: +live.toFixed(2), dead: +dead.toFixed(2), max_half: +Math.max(...half).toFixed(1), still_run: +(maxRun / fps).toFixed(2), still_run_at: +maxAt.toFixed(2) };
};
export const checkMotionRules = (m) => {
  const e = [];
  const add = (r, s) => e.push({ r, m: `${r} ${RULE_NAMES[r]}: ${s}` });
  if (!m) { add('R8', 'замер не удался (нет кадров)'); return e; }
  if (m.mean < R.R8.mean - 1e-9) add('R8', `${f2(m.mean)} < ${f2(R.R8.mean)} (YAVG, 320 px, 30 к/с)`);
  if (m.live < R.R9.live - 1e-9) add('R9', `живых полсекунд (> ${R.R9.liveAt}) ${Math.round(m.live * 100)} % < ${Math.round(R.R9.live * 100)} %`);
  if (m.dead > R.R9.dead + 1e-9) add('R9', `мёртвых полсекунд (< ${R.R9.deadAt}) ${Math.round(m.dead * 100)} % > ${Math.round(R.R9.dead * 100)} %`);
  if (m.still > R.R10.share + 1e-9) add('R10', `стоп-кадров ${Math.round(m.still * 100)} % > ${Math.round(R.R10.share * 100)} %`);
  if (m.still_run > R.R10.maxRun + 1e-9) add('R10', `стоп-кадр ${f2(m.still_run)} с с ${f2(m.still_run_at)} с (вне последних ${f2(R.R10.tail)} с) > ${f2(R.R10.maxRun)} с`);
  return e;
};

/** Сводка: список ошибок → строки, сгруппированные по правилу; и список названных R. */
export const summary = (errs) => {
  const rs = [...new Set(errs.map((x) => x.r))].sort((a, b) => +a.slice(1) - +b.slice(1));
  return { rules: rs, lines: errs.map((x) => x.m) };
};

// ---------- R30 / R31 (пункт 7 починки монтажа, 29.11): живой фон и вещички по словам ----------
// live: {release, zone, optOut, backdrop: PL.backdrop | null}; facts — планы (prop, propWhy, text); voice — разбор голоса (speech).
export const checkBackdrop = ({ live, facts, dur, voice = null }) => {
  const e = [];
  if (!live || !live.zone || !(live.release >= R.R30.from)) return e;
  const add = (r, m) => e.push({ r, m: `${r} ${RULE_NAMES[r]}: ${m}` });
  if (live.optOut) { add('R30', '"backdrop": false — с r11 фон обязан жить (части, семьи, мотивы); убрать ключ'); return e; }
  const B = live.backdrop;
  if (!B) { add('R30', 'живого фона нет (plans.mjs planBackdrop не включился)'); return e; }
  const P = B.parts ?? [], C = R.R30, long = dur >= C.long;
  const needP = long ? C.partsLong : C.parts, needF = long ? C.familiesLong : C.families;
  if (P.length < needP) add('R30', `частей фона ${P.length} < ${needP}${long ? ` (ролик ≥ ${C.long} с)` : ''} — фон должен меняться по смыслу (story.steps или "parts")`);
  const fams = [...new Set(P.map((p) => p.family))];
  if (fams.length < needF) add('R30', `семей фона ${fams.length} (${fams.join(', ')}) < ${needF}`);
  const share = {};
  for (const p of P) share[p.family] = (share[p.family] ?? 0) + (p.to - p.from);
  for (const [f, v] of Object.entries(share)) if (v > C.maxShare * dur + 0.05) add('R30', `семья «${f}» — ${f2(v)} с из ${f2(dur)} (> ${Math.round(C.maxShare * 100)} %)`);
  P.forEach((p, k) => {
    const nm = `часть ${k + 1} (планы ${p.plans?.join('–')}, ${f2(p.from)}–${f2(p.to)} с, ${p.family}/${p.motif})`;
    if (!p.motif) add('R30', `${nm}: нет мотива движения`);
    if (['map', 'news', 'blur'].includes(p.family) && !p.src) add('R30', `${nm}: у семьи ${p.family} нет картинки`);
    if (p.to - p.from < C.minPart - 1e-6) add('R30', `${nm}: короче ${f2(C.minPart)} с — мелькание`);
    if (k && P[k - 1].family === p.family) add('R30', `${nm}: та же семья, что у части ${k} — это не смена фона`);
    if (k && P[k - 1].motif === p.motif) add('R30', `${nm}: тот же мотив, что у части ${k}`);
  });
  // R31
  const props = facts.filter((f) => f.prop);
  const sp = voice?.speech ?? [];
  const talk = sp.length ? sp[sp.length - 1][1] - sp[0][0] : 0;
  const need = talk > 0 ? Math.ceil(talk / R.R31.perSec) : Math.ceil(dur / R.R31.perSecMute);
  if (props.length < need) {
    const why = facts.filter((f) => !f.prop && f.propWhy).map((f) => `план ${f.i + 1} (${f.key}): ${f.propWhy}`).join('; ');
    add('R31', `вещичек ${props.length} < ${need} (${talk > 0 ? `≥ 1 на ${R.R31.perSec} с речи, речи ${f2(talk)} с` : `без голоса ≥ 1 на ${R.R31.perSecMute} с`}) — слово из content/remotion/props.json в плане с рамкой или "prop": {"icon", "word"}${why ? `; без вещички: ${why}` : ''}`);
  }
  for (const f of props) {
    const p = f.prop, nm = `план ${f.i + 1} (${f.key}): вещичка «${p.icon}» на «${p.word}»`;
    if (p.t < f.at - 1e-6 || p.t > f.end + 1e-6) add('R31', `${nm} на ${f2(p.t)} с — вне плана ${f2(f.at)}–${f2(f.end)} с`);
    const tb = f.text?.box;
    if (tb && p.rect && p.rect[0] < tb[2] && p.rect[2] > tb[0] && p.rect[1] < tb[3] && p.rect[3] > tb[1]) add('R31', `${nm}: лежит на плашке текста`);
  }
  return e;
};

// ---------- R32 (пункт 8 починки монтажа, 29.11): стиль ролика виден в кадре ----------
// style: S.style (build.mjs из content/out/<имя>-style.json: оси + tables) | null; release — номер ролика; facts — планы; backdrop — PL.backdrop; events — звуки
export const checkStyle = ({ style, release, facts, backdrop = null, events = [] }) => {
  const e = [];
  if (!(release >= R.R32.from) || !facts?.length) return e;
  const add = (m) => e.push({ r: 'R32', m: `R32 ${RULE_NAMES.R32}: ${m}` });
  const T = style?.tables;
  if (!T) { add('стиля нет — content/out/<имя>-style.json пишет закон tools/build_video.py (оси: начало, фоны, палитра, переходы, звуки)'); return e; }
  // фоны
  const set = T.backdrop?.families ?? [];
  const parts = backdrop?.parts ?? [];
  if (set.length && parts.length) {
    const all = parts.reduce((a, p) => a + (p.to - p.from), 0) || 1;
    const own = parts.filter((p) => set.includes(p.family)).reduce((a, p) => a + (p.to - p.from), 0);
    if (own / all < R.R32.backdropShare - 1e-6) add(`набор фонов «${style.backdrop}» (${set.join(', ')}) — ${Math.round((own / all) * 100)} % фона < ${Math.round(R.R32.backdropShare * 100)} %: части ${parts.map((p) => p.family).join(' → ')}`);
  }
  // переходы
  const tr = T.transitions;
  if (tr && tr.in && tr.in !== 'cut') {
    const n = facts.length;
    const cand = facts.filter((f) => f.i > 0 && f.i < n - 1 && (tr.keys ?? []).includes(f.key) && !f.bleed);
    const styled = cand.filter((f) => f.tin?.style && f.tin.type === tr.in);
    const need = Math.min(R.R32.transMin, cand.length);
    if (styled.length < need) add(`набор переходов «${style.transitions}» (вход ${tr.in}) — у ${styled.length} планов из ${cand.length} подходящих < ${need}: свой "in" у плана перебивает стиль — убрать или сменить meta.style.transitions`);
  }
  // звуки
  const sx = T.sfx;
  if (sx) {
    const auto = events.filter((x) => x.auto && x.v3 && sx[x.role]);
    const ok = auto.filter((x) => sx[x.role].includes(x.type));
    if (auto.length && ok.length / auto.length < R.R32.sfxShare - 1e-6) add(`набор звуков «${style.sfx}» — ${ok.length} из ${auto.length} звуков событий из набора (< ${Math.round(R.R32.sfxShare * 100)} %)`);
  }
  return e;
};
