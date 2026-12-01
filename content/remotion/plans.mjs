// Монтаж v3 (18.11): сценарий "plans" → свойства для src/parts/Plans.tsx + звуки + «факты» для проверок R1–R15 (rhythm.mjs).
// Чертёж — docs/MOTION-V3.md §4 (азбука, значения по умолчанию), §5 (пороги), §7 (что сделать).
//
// План в сценарии (секунды):
//   { "key": "push", "dur": 0.9, "src": "repo:…", "text": "մեծ *բառ*", "tpos": "top", … параметры приёма }
//   at — не обязателен (планы идут подряд); если дан — обязан совпасть с концом прошлого.
//   src / src2 / cut / isrc — "repo:…" или {"file": "repo:…", "look": {"sepia": 0.6}}; srcs — список таких.
//   cam — [[t, cx, cy, z, кривая?], …] (t от начала плана) или from / to: [cx, cy, z].
//   box — [x0, y0, x1, y1] где лежит картинка ("bleed" — под обрез, весь кадр).
//   text — фраза плана: *слово* — акцент (одно на план, R14), [] — место картинки в строке (inline).
//   tpos — "top" | "mid" | "low" | [x0, y0, x1, y1] — где стоит текст (меняется хотя бы через план, R14).
//   in / out — переход: "cut" | "iris" | "slide" | "zoomin" | "fade" | "wipe" / "cut" | "zoom" | "squash" | "slide"
//              (строкой или {type, dur, at: [x, y], dir}); "tod": true — смена времени суток (растворение можно).
//   sfx — "none" (без звуков) или список [{at, type, gain}] вместо звуков по умолчанию; accent: true — глухой акцент (один на ролик).
//   label / num — мелкий декор (год, место / номер); corners, particles — false, чтобы убрать.
import { zoneOf } from './zone.mjs';
export const W = 1080, H = 1920;
const LABEL_H = 44;

// места текста внутри зоны TikTok (zone.mjs): x 110–970 (+отступ 13), y 270–1440, на высотах 820–1440 — не правее 840
export const TPOS = {
  top: [123, 290, 957, 650],
  mid: [123, 700, 827, 1100],
  low: [123, 1110, 827, 1425],
  high: [123, 290, 957, 520],
  left: [123, 290, 640, 580],
  right: [440, 290, 957, 580],
};
const FRAME = [190, 600, 890, 1300];      // картинка «на бумаге»: бока ≥ 145 px от края кадра с тенью и рамкой (zone.mjs, sliver; 150–930 краснело)
const TALL = [190, 560, 890, 1500];       // высокая карточка (статуя, рисунок 9:16) — тоже в рамке
const BLEED = [0, 0, W, H];
// ---------- 28.11, пункт 3 починки монтажа «пустота» (отзыв Нарека: «нормальные отступы, пустых мест много») ----------
// Сетка зон кадра (только сцены с "zone"): T — плашка текста (окно tpos), M — главная картинка, F — фишка-подпись.
// Карточка плана сама дорастает до зоны M: по бокам до безопасных полей (x 170–910: с «плаванием» поля ×1,04 и качанием 0,6° высокой карточки край ≥ crop + sliver, zone.mjs),
// по высоте — от плашки (+ GAP) до GRID.bottom, а если плашка внизу — от GRID.top до плашки. Фишка-подпись ("chip") в сетке
// стоит НАД рамкой слева, между плашкой и карточкой (под рамкой её место съедал безопасный кадр: рамка поджималась до y 1345).
// Не «всё на весь экран»: поля по бокам и снизу остаются, фото режется не больше чем до GRID.show своей ширины (cover).
// Только растёт (меньше, чем дал сценарий, не делает). Проверка — R27 (rhythm.mjs) по геометрии и пустота по готовому mp4 (build_video.py).
export const FIELD = [110, 285, 970, 1700];   // поле контента: = EMPTY_ZONE в tools/build_video.py (между полями TikTok, от плашки до низа обрезки 3:4)
// soft — сетка не растягивает фото сильнее ×soft (с зумом камеры), если сценарий сам не растянул сильнее (мыло: архив 898×660 в рамке 1000 px — ×1,76)
export const GRID = { x0: 170, x1: 910, top: 285, bottom: 1600, gap: 24, chipGap: 12, show: 0.5, showTilt: 0.4, soft: 1.6 };
// приёмы, у которых карточку растит сетка: у stack (карточки влетают снизу на 420 px с наклоном до 9° — R21), screen, orbit, count своя раскладка,
// у open — руки/газета/карта лежат по своей картинке
export const GRID_KEYS = new Set(['push', 'iris', 'match', 'panels', 'compare', 'loupe', 'cutout', 'ticker', 'tilt3d']);
const VIDEO_RE = /\.(mp4|mov|webm|m4v)$/i;
// 18.11 отзыв Нарека: «картинка без рамки на фоне при зуме и прокрутке — ужасно». Любая картинка (фото, рисунок, запись)
// лежит в паспарту MAT px светлой бумаги со скруглением и мягкой тенью — в покое, в зуме и в прокрутке; зум — ВНУТРИ рамки.
// Под обрез (box "bleed") и картинка фоном у slam / gather — запрещены (проверка R16).
export const MAT = 16, MAT_RADIUS = 22;

// ---------- v3c (18.11, отзыв Нарека на v3b): смысл приёма, проезд вбок, край в рамке, звук на каждом событии ----------
// why — «<смысл>: <причина>» у каждого плана (R22). Приём ставится только ради смысла: смысл → какие приёмы ему служат.
// Проезд вбок (картинка или карточка едет влево-вправо) — только у смысла «панорама», ≤ 1 на 10 с и не подряд (R20).
export const SENSE = {
  'вопрос':      { keys: ['slam', 'push', 'iris', 'gather', 'open'], what: 'загадка-крючок: глаз ищет ответ (open — первый кадр-вопрос, правило 7 календаря)' },
  'целое':       { keys: ['push', 'iris', 'cutout'], what: 'показать предмет целиком: «вот он»' },
  'деталь':      { keys: ['loupe', 'push', 'split'], what: 'материал, надпись, окно — часть крупно' },
  'части':       { keys: ['split'], what: 'из чего состоит: две части, у каждой подпись' },
  'до-после':    { keys: ['compare', 'match', 'cutout'], what: 'было и стало на одном месте' },
  'превращение': { keys: ['match'], what: 'тот же предмет в другом виде (фото → рисунок)' },
  'дата':        { keys: ['count', 'slam'], what: 'год или число — цифры' },
  'время':       { keys: ['panels', 'screen'], what: 'день / ночь / снег одного рисунка (screen + lock — обои листаются на экране блокировки, 19.11)' },
  'событие':     { keys: ['stack'], what: 'несколько снимков одного события' },
  'документ':    { keys: ['tilt3d'], what: 'марка, газета, бумага лежит на столе' },
  'место':       { keys: ['iris', 'loupe', 'screen'], what: 'где это: точка на рисунке или сайте (карта — только листом Gemini)' },
  'люди':        { keys: ['inline', 'loupe'], what: 'кто: толпа, герой — кружок в строке, лупа' },
  'слово':       { keys: ['slam', 'gather', 'ticker', 'type'], what: 'ключевая мысль словами, без картинки' },
  'сайт':        { keys: ['screen', 'type'], what: 'где посмотреть сейчас: запись chka.am, адрес' },
  'музей':       { keys: ['orbit'], what: 'несколько зданий музея' },
  'панорама':    { keys: ['tilt3d', 'push', 'iris', 'screen'], what: 'широкий предмет (площадь, улица, фасад) — единственный смысл для проезда вбок' },
};
export const parseWhy = (why) => {
  const m = /^\s*([^:：]+?)\s*[:：]\s*(.+?)\s*$/.exec(String(why ?? ''));
  return m ? { sense: m[1].toLowerCase(), reason: m[2] } : null;
};
// Звуковая схема v3c: у каждого появления, исчезновения и движения камеры — свой мягкий звук (R19); свист/whoosh — нельзя (R23).
// Тип = начало имени файла в content/sfx/ (с расширением — ровно этот файл). Под голосом каждый звук ещё на VO_DUCK dB тише.
export const SND = {
  in: ['pop_soft', 'pop_drop-2'],          // появление: мягкий поп / капля
  inner: ['tick_2', 'tick_1'],             // смена внутри плана (цифра, полоса, карточка, подпись)
  move: ['paper_'],                        // движение камеры, шторка, превращение: шелест бумаги
  out: ['out_pop.mp3'],                    // исчезновение
  key: ['key_1'], enter: ['key_enter'], tap: ['click_tap'], accent: ['stamp_1'],
};
export const SND_GAIN = { in: -24, inner: -26, move: -27, out: -26, key: -28, enter: -26, tap: -25, accent: -14 };
export const VO_DUCK = 3;
// поле плана плывёт (Plans.tsx, Body): только вверх и наезд — вбок не плывёт (18.11, отзыв на v3b: «проезд почти в каждом кадре»)
export const FLOAT = { dx: 0, dy: -30, zoom: 0.04 };

// значения по умолчанию из §4 (вход / уход / где картинка / какой режим слов)
export const KEYS = {
  slam:    { tin: 'cut', tout: 'squash', box: null, mode: 'slam', big: true, need: ['text'] },
  gather:  { tin: 'cut', tout: 'squash', box: null, mode: 'gather', big: false, need: ['text'] },
  ticker:  { tin: 'iris', tout: 'cut', box: FRAME, mode: 'line', need: ['cut', 'word'] },
  cutout:  { tin: 'cut', tout: 'cut', box: FRAME, mode: 'line', need: ['src', 'cut'] },
  iris:    { tin: 'iris', tout: 'cut', box: TALL, mode: 'line', need: ['src'] },
  push:    { tin: 'cut', tout: 'cut', box: TALL, mode: 'line', need: ['src'] },
  match:   { tin: 'cut', tout: 'cut', box: TALL, mode: 'line', need: ['src', 'src2'] },
  panels:  { tin: 'cut', tout: 'cut', box: TALL, mode: 'line', need: ['srcs2'] },
  stack:   { tin: 'cut', tout: 'cut', box: [190, 700, 890, 1170], mode: 'line', need: ['srcs2'] },
  tilt3d:  { tin: 'slide', tout: 'cut', box: [170, 640, 910, 1180], mode: 'line', need: ['src'] },
  screen:  { tin: 'slide', tout: 'cut', box: [270, 540, 810, 1560], mode: 'line', need: ['src'] },
  type:    { tin: 'cut', tout: 'cut', box: null, mode: 'line', need: ['typed'] },
  inline:  { tin: 'cut', tout: 'squash', box: null, mode: 'slam', big: false, need: ['text', 'isrc'] },
  count:   { tin: 'cut', tout: 'cut', box: null, mode: 'line', need: ['years'] },
  split:   { tin: 'cut', tout: 'cut', box: FRAME, mode: 'line', need: ['srcOrCut'] },
  compare: { tin: 'cut', tout: 'cut', box: FRAME, mode: 'line', need: ['src', 'src2'] },
  loupe:   { tin: 'cut', tout: 'cut', box: FRAME, mode: 'line', need: ['src'] },
  orbit:   { tin: 'cut', tout: 'cut', box: null, mode: 'line', need: ['srcs3'] },
  // 27.11: первые кадры без «плашка сверху + рисунок в рамке» — приём open с видом "open" (OPEN_KINDS); законом — openings.json + tools/build_video.py
  open:    { tin: 'cut', tout: 'cut', box: FRAME, mode: 'line', need: ['src', 'open'] },
};
// 01.12 (формат 09 «ответ на комментарий», решение Нарека 28.11): comment — наклейка с комментарием зрителя (как нативная «ответ на
// комментарий» TikTok) над фото в рамке; "comment": {"user", "source"} — настоящий комментарий (ссылка), {"user", "example": true} — образец
// (на наклейке «ՕՐԻՆԱԿ»); без source и без example — ошибка сборки: придуманный комментарий за настоящий не выдаётся.
export const OPEN_KINDS = ['photo-full', 'clipping', 'map', 'hands', 'comment'];
export const COMMENT = { head: 'Պատասխան մեկնաբանությանը', example: 'ՕՐԻՆԱԿ', headH: 56, headFont: 30, avatar: 40 };
export const commentErrors = (q, name) => {
  if (q.key !== 'open' || q.open !== 'comment') return [];
  const c = q.comment, err = [];
  if (!c || typeof c !== 'object' || !String(c.user ?? '').trim())
    err.push(`${name}: open «comment» — нужен "comment": {"user": "<ник автора>", "source": "<ссылка на настоящий комментарий>"} или для образца {"user": "…", "example": true}`);
  else if (c.example !== true && !String(c.source ?? '').trim())
    err.push(`${name}: комментарий «${c.user}» без "source" (ссылка на настоящий комментарий) — придуманный комментарий за настоящий не выдавать; образец — "example": true (на наклейке будет «${COMMENT.example}»)`);
  if (!String(q.text ?? '').trim()) err.push(`${name}: open «comment» — текст комментария в "text" (дословно, как написал зритель)`);
  return err;
};
export const KEY_NAMES = Object.keys(KEYS);
const TIN = { iris: 0.4, slide: 0.3, zoomin: 0.25, fade: 0.2, wipe: 0.3, cut: 0 };
const TOUT = { squash: 0.12, zoom: 0.3, slide: 0.15, cut: 0 };


// ---------- геометрия движения (повторяет Plans.tsx) — для R20 «проезд вбок» и R21 «край картинки в рамке» ----------
const lerp = (a, b, u) => a + (b - a) * u;
const cl01 = (x) => Math.max(0, Math.min(1, x));
const OUTc = (x) => 1 - Math.pow(1 - x, 3);
const INOUTc = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
// камера по ключам: линейная оценка между ключами (для замера хватает — смотрим размах, а не кривую)
export const camAtT = (keys, t) => {
  if (!keys?.length) return { cx: 0.5, cy: 0.5, z: 1 };
  const K = keys.map((k) => ({ t: +k[0], cx: +k[1], cy: +k[2], z: +k[3] }));
  if (t <= K[0].t) return K[0];
  for (let j = 1; j < K.length; j++) if (t <= K[j].t) { const u = (t - K[j - 1].t) / Math.max(1e-6, K[j].t - K[j - 1].t); return { cx: lerp(K[j - 1].cx, K[j].cx, u), cy: lerp(K[j - 1].cy, K[j].cy, u), z: lerp(K[j - 1].z, K[j].z, u) }; }
  return K[K.length - 1];
};
// где на картинке центр окна (доля ширины картинки) — как Pic (cover, сдвиг зажат краями картинки)
const viewX = (im, win, c) => {
  const bw = win[2] - win[0], bh = win[3] - win[1];
  if (!im?.w) return { u: c.cx, dw: bw * c.z };
  const s0 = Math.max(bw / im.w, bh / im.h), dw = im.w * s0 * c.z;
  const left = Math.min(0, Math.max(bw - dw, bw / 2 - c.cx * dw));
  return { u: (bw / 2 - left) / dw, dw };
};
// ---------- 29.11, пункт 4 починки монтажа: ДВИЖЕНИЕ ФОТО (отзыв Нарека: «зум архивных фото влево-вправо смотрится фигово, иногда слишком быстро») ----------
// Правило шаблона (tameCam, ниже) — для ЛЮБОГО стиля ролика, поверх сценария:
//  1) проезда вбок внутри рамки нет: камера тела плана (не пролёт) сдвигает картинку вбок не больше MOTION.panX px за отрезок;
//     сдвиг, который даёт сам наезд от точки внутри окна (деталь → целое), — не проезд и не режется;
//  2) камера не упирается в край картинки: ключи вписаны в допустимое поле (в Pic «зажим краем» давал излом — картинка шла и вдруг вставала);
//  3) медленные отрезки ('lin') рисуются кривой 'drift' — мягкий разгон и торможение (скорость на краях ½ средней, без «мёртвых» концов);
//  4) потолок скорости тела плана: наезд ≤ MOTION.zoom (доля в секунду, пик), вверх-вниз ≤ MOTION.panY px/с; быстрее — только пролёт
//     (первый отрезок ≤ MOTION.flyMax с, кривая не 'lin') — он получает размытие движения сам;
//  5) карточка-наклон tilt3d едет вбок не быстрее MOTION.card px/с; шторка «до/после» — не быстрее MOTION.wipe px/с.
// Проверка — покадровая, по DOM браузера (src/parts/Audit.tsx motionSample + audit_text.mjs): пороги CHECK (с запасом над правилом шаблона).
export const MOTION = { panX: 12, zoom: 0.17, panY: 55, card: 100, wipe: 950, flyMax: 0.6, anchor: 0.2, drift: 0.5 };
export const MOTION_CHECK = { panX: 20, panXsum: 30, zoom: 0.2, panY: 70, cardX: 120, cardY: 160, wipe: 1100, jerkPan: 25, jerkZoom: 0.06, jerkCard: 45, enter: 0.45 };
// кривые шаблона (= ease.ts / Card.tsx): cubic-bezier и 'drift'
const bez = (x1, y1, x2, y2) => (x) => {
  if (x <= 0) return 0; if (x >= 1) return 1;
  let lo = 0, hi = 1, s = x;
  for (let k = 0; k < 40; k++) { s = (lo + hi) / 2; const bx = 3 * (1 - s) * (1 - s) * s * x1 + 3 * (1 - s) * s * s * x2 + s * s * s; if (bx < x) lo = s; else hi = s; }
  return 3 * (1 - s) * (1 - s) * s * y1 + 3 * (1 - s) * s * s * y2 + s * s * s;
};
export const DRIFT = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x - (MOTION.drift / (2 * Math.PI)) * Math.sin(2 * Math.PI * x));
export const EASES = { inout: bez(0.45, 0.05, 0.25, 1), out: bez(0.16, 1, 0.3, 1), in: bez(0.4, 0, 0.9, 0.3), lin: (x) => x, drift: DRIFT, ios: bez(0.32, 0.72, 0, 1) };
// пиковая скорость кривой (производная на [0, 1]) — во сколько раз пик быстрее среднего
const peakOf = (() => { const memo = {}; return (name) => memo[name] ?? (memo[name] = (() => { const f = EASES[name] ?? EASES.inout; let m = 0; for (let k = 0; k < 400; k++) m = Math.max(m, (f((k + 1) / 400) - f(k / 400)) * 400); return m; })()); })();
export const easePeak = peakOf;
// допустимое поле центра камеры при приближении z (cover, окно bw×bh): картинка не отходит от края окна — Pic её не зажимает
const camRange = (im, win, z) => {
  const bw = win[2] - win[0], bh = win[3] - win[1];
  if (!im?.w || !im?.h) return { x: [0.5, 0.5], y: [0.5, 0.5], dw: bw * z, dh: bh * z };
  const s0 = Math.max(bw / im.w, bh / im.h), dw = im.w * s0 * z, dh = im.h * s0 * z;
  const hx = Math.min(0.5, bw / (2 * dw)), hy = Math.min(0.5, bh / (2 * dh));
  return { x: [hx, 1 - hx], y: [hy, 1 - hy], dw, dh };
};
const fitKey = (k, im, win) => {
  const r = camRange(im, win, Math.max(1, +k[3]));
  return [+k[0], Math.max(r.x[0], Math.min(r.x[1], +k[1])), Math.max(r.y[0], Math.min(r.y[1], +k[2])), Math.max(1, +k[3]), ...k.slice(4)];
};
// сдвиг картинки вбок (px окна) между ключами a → b, который НЕ объясняется наездом от точки внутри окна (поле anchor … 1 − anchor)
export const panBetween = (a, b, im, win, axis = 0) => {
  const bw = axis ? win[3] - win[1] : win[2] - win[0];
  const ra = camRange(im, win, +a[3]), rb = camRange(im, win, +b[3]);
  const da = axis ? ra.dh : ra.dw, db = axis ? rb.dh : rb.dw, ca = +a[1 + axis], cb = +b[1 + axis];
  const La = bw / 2 - ca * da, Lb = bw / 2 - cb * db;
  const d = (x) => Lb + ((x - La) / da) * db - x;   // куда уехала точка картинки, стоявшая в x окна
  const x0 = MOTION.anchor * bw, x1 = (1 - MOTION.anchor) * bw, d0 = d(x0), d1 = d(x1);
  return d0 * d1 <= 0 ? 0 : Math.abs(d0) < Math.abs(d1) ? d0 : d1;
};
/** Правило движения (пункт 4): камера плана → вписанная, без проезда вбок, с потолком скорости. Возвращает {cam, fly, notes}.
 *  cam — ключи [t, cx, cy, z, кривая]; im/win — картинка и её окно; blur — уже назначенные пролёты [[от, до]]. */
export const tameCam = (cam0, { im, win, blur = [] } = {}) => {
  const notes = [];
  if (!cam0?.length) return { cam: cam0, fly: null, notes };
  const cam = cam0.map((k) => fitKey(k, im, win));
  cam0.forEach((k, j) => { if (Math.abs(+k[1] - cam[j][1]) > 0.004 || Math.abs(+k[2] - cam[j][2]) > 0.004) notes.push(`ключ ${j + 1}: центр камеры вписан в картинку (${(+k[1]).toFixed(2)}, ${(+k[2]).toFixed(2)}) → (${cam[j][1].toFixed(2)}, ${cam[j][2].toFixed(2)}) — без упора в край`); });
  let fly = null;
  for (let j = 1; j < cam.length; j++) {
    const a = cam[j - 1], b = cam[j], dt = Math.max(1e-3, b[0] - a[0]);
    const ease = b[4] ?? 'inout';
    const isFly = j === 1 && a[0] <= 1e-6 && dt <= MOTION.flyMax + 1e-6 && ease !== 'lin' && ease !== 'drift';
    const blurred = blur.some(([s, e]) => s <= a[0] + 1e-6 && e >= b[0] - 1e-6);
    const zr = Math.abs(Math.log(b[3] / a[3])) / dt * peakOf(ease === 'lin' ? 'drift' : ease);
    const py = Math.abs(panBetween(a, b, im, win, 1)) / dt * peakOf(ease === 'lin' ? 'drift' : ease);
    if (isFly && (blurred || zr > MOTION.zoom || py > MOTION.panY)) { fly = [a[0], b[0]]; continue; }   // пролёт — с размытием, вбок не режется (деталь → целое)
    // 1) вбок: остаток сдвига, не объяснимый наездом, — не больше panX
    let px = panBetween(a, b, im, win, 0);
    if (Math.abs(px) > MOTION.panX) {
      const was = b[1];
      for (let it = 0; it < 30 && Math.abs(px) > MOTION.panX; it++) {
        const r = camRange(im, win, b[3]);
        b[1] = Math.max(r.x[0], Math.min(r.x[1], b[1] + (Math.abs(px) - MOTION.panX + 0.5) * Math.sign(px) / r.dw));
        px = panBetween(a, b, im, win, 0);
        if (Math.abs(px) > MOTION.panX && (b[1] <= r.x[0] + 1e-9 || b[1] >= r.x[1] - 1e-9)) b[3] = b[3] + (a[3] - b[3]) * 0.15;   // край картинки не пускает — наезд мягче
      }
      notes.push(`отрезок ${j}: проезд вбок убран (центр ${(+was).toFixed(2)} → ${b[1].toFixed(2)}${Math.abs(b[3] - cam0[j][3]) > 1e-3 ? `, приближение ×${(+cam0[j][3]).toFixed(2)} → ×${b[3].toFixed(2)}` : ''})`);
    }
    // 2) потолок скорости тела: наезд и вверх-вниз
    const pk = peakOf(ease === 'lin' ? 'drift' : ease);
    const zr2 = Math.abs(Math.log(b[3] / a[3])) / dt * pk;
    if (zr2 > MOTION.zoom) {
      const was = b[3];
      b[3] = a[3] * Math.exp(Math.sign(Math.log(b[3] / a[3])) * MOTION.zoom * dt / pk);
      const f = fitKey(b, im, win); b[1] = f[1]; b[2] = f[2];
      notes.push(`отрезок ${j}: наезд ×${(+was).toFixed(2)} за ${dt.toFixed(2)} с быстрее потолка ${MOTION.zoom}/с → ×${b[3].toFixed(2)}`);
    }
    let pyy = panBetween(a, b, im, win, 1);
    for (let it = 0; it < 30 && Math.abs(pyy) / dt * pk > MOTION.panY; it++) {
      const r = camRange(im, win, b[3]);
      b[2] = Math.max(r.y[0], Math.min(r.y[1], b[2] + (Math.abs(pyy) - MOTION.panY * dt / pk + 0.5) * Math.sign(pyy) / r.dh));
      const np = panBetween(a, b, im, win, 1);
      if (Math.abs(np) >= Math.abs(pyy) - 1e-6) { b[3] = b[3] + (a[3] - b[3]) * 0.15; }
      pyy = panBetween(a, b, im, win, 1);
      if (it === 29 || Math.abs(pyy) / dt * pk <= MOTION.panY) notes.push(`отрезок ${j}: вверх-вниз быстрее ${MOTION.panY} px/с — медленнее`);
    }
  }
  return { cam, fly, notes };
};
/** Карточка-наклон tilt3d: вбок не быстрее MOTION.card px/с в пике (кривая inout). */
export const tameSlide = (slide, dur) => Math.sign(slide) * Math.min(Math.abs(slide), (MOTION.card * dur) / peakOf('inout'));
/** Шторка «до/после»: ручка проходит span ширины окна bw не быстрее MOTION.wipe px/с в пике (кривая ios); не длиннее, чем позволяет план. */
export const WIPE_AT0 = 0.3;   // шторка не стартует раньше — план ещё входит
export const tameWipe =(d, span, bw, room) => Math.max(d, Math.min(room, (peakOf('ios') * Math.abs(span) * bw) / MOTION.wipe));

// углы прямоугольника после «поле плана плывёт» (Body): (p − центр) × z + центр + (dx, dy)
const floatRect = (r, u, bleed) => {
  const z = (bleed ? 1.06 : 1) + FLOAT.zoom * u, dx = FLOAT.dx * (u - 0.5), dy = FLOAT.dy * u;
  const f = (x, y) => [(x - 540) * z + 540 + dx, (y - 960) * z + 960 + dy];
  const [a, b] = f(r[0], r[1]), [c, d] = f(r[2], r[3]);
  return [a, b, c, d];
};
// наклонная плоскость (Tilt3dK): rotateX(rx) rotateY(ry) translateX(s) translateZ(z), перспектива 1600 — рамка проекции
const tiltRect = (box, p, t, dur) => {
  const rx = ((p.rx ?? 28) * Math.PI) / 180, ry = ((p.ry ?? -12) * Math.PI) / 180, slide = p.slide ?? 0, u = cl01(t / dur);
  const s = lerp(slide / 2, -slide / 2, INOUTc(u)), tz = lerp(-60, 40, u);
  const [x0, y0, x1, y1] = box, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, ox = 540, oy = cy - 200, d = 1600;
  const pts = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([X, Y]) => {
    let x = X - cx + s, y = Y - cy, z = tz;
    [x, z] = [x * Math.cos(ry) + z * Math.sin(ry), -x * Math.sin(ry) + z * Math.cos(ry)];
    [y, z] = [y * Math.cos(rx) - z * Math.sin(rx), y * Math.sin(rx) + z * Math.cos(rx)];
    const k = d / (d - z);
    return [ox + (cx + x - ox) * k, oy + (cy + y - oy) * k];
  });
  return [Math.min(...pts.map((q) => q[0])), Math.min(...pts.map((q) => q[1])), Math.max(...pts.map((q) => q[0])), Math.max(...pts.map((q) => q[1]))];
};
/** Прямоугольники картинок плана (с рамкой) в момент t — то, что не должно уходить за край видимого кадра. */
export const picRects = (P, t) => {
  const q = P.p, box = P.box, R = [];
  switch (P.key) {
    case 'count': if (P.src) R.push(box); else return R; break;   // v3d: карточка года — рисунок в рамке над годом
    case 'slam': case 'gather': case 'type': case 'inline': return R;
    case 'tilt3d': R.push(tiltRect(box, q, t, P.dur)); break;
    case 'split': {
      const { g, yc } = splitAt(P, t);
      R.push([box[0], box[1] - g, box[2], yc - 6 - g], [box[0], yc + 6 + g, box[2], box[3] + g]); break;
    }
    case 'stack': {
      const S = (P.srcs ?? []).slice(0, 4), ladder = Array.isArray(q.boxes), tk = (k) => stackTime(P, k);
      S.forEach((_, k) => {
        const b = ladder ? q.boxes[k] ?? box : box, bw = b[2] - b[0], bh = b[3] - b[1];
        const u = t - tk(k); if (u < 0) return;
        const e = OUTc(cl01(u / 0.25)), above = stackAbove(S.length, k, t, tk);
        const sc = (ladder ? 1 : Math.pow(0.94, above)) * lerp(ladder ? 1.06 : 1.12, 1, e), rot = (Math.abs((ladder ? [-1.2, 1, -0.8, 1.1] : [-3, 2.4, -1.6, 3])[k]) * lerp(3, 1, e) + 0.4) * Math.PI / 180;
        const from = ladder ? [0, 120] : STACK_FROM[k % 2], dx = lerp(from[0], ladder ? 0 : [-24, 22, -12, 16][k] - above * 8, e), dy = lerp(from[1], ladder ? 0 : [-18, 12, 20, -8][k] - above * 26, e);
        const hw = (bw / 2) * sc, hh = (bh / 2) * sc, ex = hw * Math.cos(rot) + hh * Math.sin(rot), ey = hw * Math.sin(rot) + hh * Math.cos(rot);
        const cx = b[0] + bw / 2 + dx, cy = b[1] + bh / 2 + dy;
        R.push([cx - ex, cy - ey, cx + ex, cy + ey]);
      });
      break;
    }
    case 'orbit': {
      const S = (P.srcs ?? []).slice(0, 6), [cx, cy] = q.center ?? [540, 1000], r = q.radius ?? 300, d = (q.size ?? 190) / 2 + 6;
      R.push([cx - r - d, cy - r * 0.78 - d, cx + r + d, cy + r * 0.78 + d]);
      if (P.cut) R.push(box);
      break;
    }
    case 'loupe': {
      R.push(box);
      const [fx, fy] = q.point ?? [0.5, 0.4], dd = (q.size ?? 330) * 1.12 / 2 + 16, m = P.frame?.mat ?? 16;
      const ib = [box[0] + m, box[1] + m, box[2] - m, box[3] - m], c = camAtT(P.cam, t), im = P.src;
      const bw = ib[2] - ib[0], bh = ib[3] - ib[1], s0 = im?.w ? Math.max(bw / im.w, bh / im.h) : 1, dw = (im?.w ?? bw) * s0 * c.z, dh = (im?.h ?? bh) * s0 * c.z;
      const left = Math.min(0, Math.max(bw - dw, bw / 2 - c.cx * dw)), top = Math.min(0, Math.max(bh - dh, bh / 2 - c.cy * dh));
      const X = ib[0] + left + fx * dw, Y = ib[1] + top + fy * dh;
      R.push([X - dd, Y - dd, X + dd, Y + dd]); break;
    }
    case 'match': {
      R.push(box);
      const d = q.match_dur ?? 0.5, e = INOUTc(cl01(t / d)), [ax, ay] = q.a_at ?? [540, 960], [bx, by] = q.b_at ?? [540, 960], s = lerp(1, q.a_scale ?? 0.16, e);
      if (e < 0.999) { const f = (x, y) => [(x - ax) * s + ax + (bx - ax) * e, (y - ay) * s + ay + (by - ay) * e]; const [a, b] = f(box[0], box[1]), [c, dd] = f(box[2], box[3]); R.push([a, b, c, dd]); }
      break;
    }
    default: R.push(box);
  }
  return R.map((r) => floatRect(r, cl01(t / Math.max(0.3, P.dur)), P.bleed));
};
// вход карточек стопки (StackK): снизу и чуть вбок — край не уходит за кадр (было ±520 px вбок)
export const STACK_FROM = [[-60, 420], [60, 380]];
// когда ложится карточка k стопки: "times" (под слова голоса, 25.11) или k × step
export const stackTime = (P, k) => +(P.p.times?.[k] ?? k * (P.p.step ?? 0.6));
// 29.11, пункт 4: сколько карточек легло поверх карточки k — плавно (было целым числом: нижняя карточка в один кадр
// прыгала на 8/26 px и сжималась на 6 % — «дёргается»). Каждая новая карточка оседает за STACK_SETTLE с по кривой inout.
export const STACK_SETTLE = 0.6;
export const stackAbove = (n, k, t, tk) => { let s = 0; for (let j = k + 1; j < n; j++) s += EASES.inout(cl01((t - tk(j)) / STACK_SETTLE)); return s; };
// разрез (SplitK): насколько части разошлись (g) и линия реза (yc) в момент t плана
// 29.11 (r12, начало split под проверкой движения п.4): разъезд за 0,3 с кривой out давал 960 px/с и рывок с места —
// теперь части расходятся кривой drift за SPLIT.open с (пик 1,5 × среднего: gap 60 → 100 px/с = MOTION.card), потом дрейфуют
// ещё SPLIT.drift px до конца плана; подписи частей входят, когда щель уже открыта (SPLIT.chip доли разъезда).
// Съезд close_at — тоже drift за 0,6 с. SplitK рисует по этой же функции.
export const SPLIT = { open: 0.9, drift: 40, close: 0.6, chip: 0.8 };
export const splitAt = (P, t) => {
  const q = P.p, box = P.box, at = q.split_at ?? 0.15, gap = q.gap ?? 90;
  const end = q.close_at !== undefined ? q.close_at : P.dur, rest = Math.max(0.3, end - at - SPLIT.open);
  const e = DRIFT(cl01((t - at) / SPLIT.open)), e2 = DRIFT(cl01((t - at - SPLIT.open) / rest));
  const back = q.close_at !== undefined ? DRIFT(cl01((t - q.close_at) / SPLIT.close)) : 0;
  const g = (gap * e + SPLIT.drift * e2) * (1 - back);
  return { g, yc: box[1] + (box[3] - box[1]) * (q.cut_y ?? 0.5), at };
};
// 25.11 (лист r6): подписи частей разреза — бумажные фишки в щели между карточками (первая слева, вторая справа), не на фото.
// Возвращает [x0, y0, x1, y1] фишки k до «плавания» поля или null, пока её нет. Ширина — оценка по буквам (для проверки читаемости).
export const CHIP_FONT = 36;
export const splitChipAt = (P, k) => (P.p.split_at ?? 0.15) + SPLIT.open * SPLIT.chip + 0.08 * k;
export const splitChip = (P, t, k) => {
  const s = (P.p.labels ?? [])[k];
  const { yc, at } = splitAt(P, t);
  if (!s || t < splitChipAt(P, k)) return null;
  const h = CHIP_FONT + 22, w = String(s).length * CHIP_FONT * 0.62 + 40, box = P.box;
  return k ? [box[2] - 24 - w, yc - h / 2, box[2] - 24, yc + h / 2] : [box[0] + 24, yc - h / 2, box[0] + 24 + w, yc + h / 2];
};
// 26.11 (r7): фишка-подпись под рамкой у любого приёма ("chip": "02.03.1930 · նամակ") — бумажная, вне картинки; входит в chip_at.
// Место: под рамкой слева (chip_x / chip_y — свои). Возвращает [x0, y0, x1, y1] до «плавания» поля или null, пока её нет.
export const FRAME_CHIP_FONT = 30;
export const frameChip = (P, t) => {
  const s = P.p.chip;
  if (!s || t < (P.p.chip_at ?? 0.35)) return null;
  const h = FRAME_CHIP_FONT + 26, w = String(s).length * FRAME_CHIP_FONT * 0.6 + 48;
  const x0 = P.p.chip_x ?? P.box[0] + 20, y0 = P.p.chip_y ?? P.box[3] + 28;
  return [x0, y0, x0 + w, y0 + h];
};
// голые слова плана поверх кадра (без плашки), фишки и место текста — для проверки читаемости (build_video.py law_readable через rects.mjs)
export const textRects = (P, t) => {
  const out = [];
  if (P.text) out.push({ kind: 'text', r: P.text.box });
  if (P.key === 'split') (P.p.labels ?? []).forEach((_, k) => { const c = splitChip(P, t, k); if (c) out.push({ kind: 'chip', r: c }); });
  { const c = frameChip(P, t); if (c) out.push({ kind: 'chip', r: c }); }
  return out.map((o) => ({ ...o, r: floatRect(o.r, cl01(t / Math.max(0.3, P.dur)), P.bleed) }));
};

// 28.11, пункт 3: рамка карточки по сетке зон (GRID). Возвращает {box, chip: [x, y] | null} или null (текст посреди карточки — сетка не трогает).
export const gridBox = (q, P, ZN) => {
  const b = P.box, cy = (b[1] + b[3]) / 2;
  const tb = q.text ? (Array.isArray(q.tpos) ? q.tpos : TPOS[q.tpos ?? 'top'] ?? TPOS.top) : null;
  let y0 = GRID.top, y1 = GRID.bottom;
  if (tb) {
    if (tb[3] <= cy) y0 = Math.max(y0, tb[3] + GRID.gap);        // плашка над карточкой
    else if (tb[1] >= cy) y1 = Math.min(y1, tb[1] - GRID.gap);   // плашка под карточкой
    else return null;
  }
  const chipH = FRAME_CHIP_FONT + 26, textLow = !!tb && tb[1] >= cy;
  // фишка над рамкой слева: место под неё — между плашкой (или верхом сетки) и карточкой
  const chipUp = q.chip ? chipH + GRID.chipGap + 2 : 0;
  if (q.chip) y0 += (textLow ? 0 : GRID.chipGap - GRID.gap) + chipUp;
  // tilt3d сам раздувает картинку наклоном (~12 %, R21) — сетка его не расширяет, только по высоте
  const x0 = q.key === 'tilt3d' ? b[0] : Math.min(b[0], GRID.x0), x1 = q.key === 'tilt3d' ? b[2] : Math.max(b[2], GRID.x1);
  // высота, которую карточка из сценария получила бы на деле: фишка под рамкой поджимает её до безопасного кадра (старое правило ниже)
  const lim = ZN.bottom - ZN.pad - 2;
  const realH = q.chip && (q.chip_y ?? b[3] + 28) + chipH > lim ? lim - chipH - (q.key === 'tilt3d' ? 48 : 24) - b[1] : b[3] - b[1];
  // фото режется (cover) не больше чем до GRID.show своей ширины — у широкого фото карточка ниже
  const I = q.key === 'match' ? P.src2 ?? P.src : q.key === 'panels' ? null : P.src;
  // только картинка (у видео в rects.mjs размера нет — геометрия сборки и проверок закона обязана совпасть)
  const ar = I?.w && I?.h && I.kind !== 'seq' && !VIDEO_RE.test(I.path ?? '') ? I.w / I.h : null;
  let h = y1 - y0;
  if (ar) {
    // tilt3d: плоскость на столе едет по картинке (slide / камера) — режем до GRID.showTilt ширины (g-r11 план 3: фото 2012 16:9 при 0,5 — 35 % пустоты)
    h = Math.min(h, (x1 - x0) / (ar * (q.key === 'tilt3d' ? GRID.showTilt : GRID.show)));
    // мыло: окно картинки (минус поле рамки) × зум камеры не больше ×soft от источника — или не больше, чем уже было в рамке сценария
    const m = MAT, zs = (q.cam ?? []).map((k) => +k[3]).filter((z, j) => !(q.key === 'push' && (q.dir ?? 'out') === 'out' && j === 0 && (q.cam ?? []).length > 2));
    const zmax = zs.length ? Math.max(...zs) : 1.12;
    const was = Math.max((b[2] - b[0] - 2 * m) / I.w, (b[3] - b[1] - 2 * m) / I.h) * zmax;
    const lim = Math.max(GRID.soft, was) / zmax;
    if ((x1 - x0 - 2 * m) / I.w < lim) h = Math.min(h, I.h * lim + 2 * m);
  }
  if (q.key === 'tilt3d') h = Math.min(h, (x1 - x0) * 1.4);       // плоскость лежит на столе — не выше 1,4 ширины
  if (h <= realH + 1) {
    // только растёт: выше не вышло (мыло / пропорции / фишка) — карточка хотя бы шире до полей сетки, если это не добавляет мыла
    // (при cover-обрезе по высоте ширина источник не растягивает)
    if (q.chip || (x0 >= b[0] && x1 <= b[2])) return null;
    const ws = I?.w ? (x1 - x0 - 2 * MAT) / I.w : 0, hs = I?.h ? (b[3] - b[1] - 2 * MAT) / I.h : 0;
    if (ar && ws > hs + 1e-6 && ws * 1.12 > GRID.soft) return null;
    return { box: [x0, b[1], x1, b[3]].map(Math.round), chip: null };
  }
  const top = textLow ? y1 - h : y0;
  const box = [x0, top, x1, top + h];
  if (q.key === 'tilt3d') {
    // проекция наклона (ry, slide) смещена вбок от рамки — сдвинуть рамку так, чтобы проекция в середине плана стояла по центру кадра;
    // край рамки не ближе GRID.x0 − 5 к краю (проверка безопасных полей zone.mjs по рамке)
    // (весь ход плана: плоскость едет на slide и растёт к зрителю — центруется размах проекции, а не один момент)
    // чем выше плоскость, тем шире её низ у зрителя: размах проекции × «плавание» 1,04 не шире видимого кадра TikTok минус 2×12 px (R21)
    const span = () => { const rs = Array.from({ length: 11 }, (_, k) => tiltRect(box, { ...q, slide: q.slide ?? 0 }, (P.dur * k) / 10, P.dur)); return { rs, w: Math.max(...rs.map((r) => r[2])) - Math.min(...rs.map((r) => r[0])) }; };
    const vis = (ZN.crop[1] - ZN.crop[0] - 24) / (1 + FLOAT.zoom);
    while (span().w > vis && box[2] - box[0] > 480) { box[0] += 5; box[2] -= 5; }   // уже — не ниже: высота даёт заполнение, ширину съедает перспектива
    if (span().w > vis) return null;
    const { rs } = span();
    const want = W / 2 - (Math.min(...rs.map((r) => r[0])) + Math.max(...rs.map((r) => r[2]))) / 2;
    const dx = Math.max(GRID.x0 - 5 - box[0], Math.min(W - GRID.x0 + 5 - box[2], want));
    box[0] += dx; box[2] += dx;
  }
  return { box: box.map(Math.round), chip: q.chip ? [GRID.x0 + 20, Math.round(top - chipUp)] : null };
};

const words = (text) => String(text ?? '').split(/\s+/).filter(Boolean);
/** R28: слов на экране для чтения: «*акцент*», знаки без букв и «[]» не считаются; число с тысячами («18 000») — одно слово */
export const readWords = (s) => String(s ?? '').replace(/\*/g, ' ').replace(/(\d)\s+(?=\d{3}(\D|$))/g, '$1').split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w) && w !== '[]').length;
const accentsOf = (text) => (String(text ?? '').match(/\*[^*]+\*/g) ?? []).length;

// ---------- фон по частям ролика (29.11, ролик zagadka-01; отзыв Нарека 28.11: «фон иногда меняется») ----------
// У плана "bg": имя из BG — бумага сайта под цветным налётом (multiply), смена с растворением BG_FADE на стыке планов.
// Проверка пустоты по mp4 (tools/build_video.py, empty_profile) узнаёт бумагу по цвету (±45 к PAPER_RGB): фон, который она
// не узнает, ослепил бы её. Поэтому у всех планов, кроме последнего (экран финала проверка пустоты и так не меряет),
// налёт обязан оставить бумагу в пределах BG_TOL — иначе ошибка сборки. Тёмные фоны ("ink") — только у последнего плана.
export const PAPER_RGB = [239, 226, 198];
export const BG = {
  paper: null,                       // как было: бумага сайта без налёта
  cool: '#E6EAEA',                   // холодная серо-голубая бумага (архивная папка)
  sand: '#F2E6D2',                   // тёплый песок
  ink: '#3A3029',                    // тёмная тушь — только финал
};
export const BG_TOL = 40, BG_FADE = 0.35;
const hexRgb = (h) => [1, 3, 5].map((k) => parseInt(String(h).slice(k, k + 2), 16));
export const bgShift = (tint) => (tint ? Math.max(...hexRgb(tint).map((c, k) => Math.abs(PAPER_RGB[k] * c / 255 - PAPER_RGB[k]))) : 0);
const planBackgrounds = (raw, errors) => {
  const out = [];
  raw.forEach((p, i) => {
    if (p.bg === undefined) return;
    if (!(p.bg in BG)) { errors.push(`план ${i + 1} (${p.key}): фон «${p.bg}» — есть: ${Object.keys(BG).join(', ')}`); return; }
    const tint = BG[p.bg];
    if (i < raw.length - 1 && bgShift(tint) >= BG_TOL) errors.push(`план ${i + 1} (${p.key}): фон «${p.bg}» уводит бумагу на ${Math.round(bgShift(tint))} > ${BG_TOL} — проверка пустоты его не узнает; такой фон — только у последнего плана`);
    const prev = out[out.length - 1];
    if (tint && prev && prev.tint === tint && Math.abs(prev.to - p.at) < 0.011) { prev.to = p.at + p.dur; prev.last = i === raw.length - 1; }
    else if (tint) out.push({ from: p.at, to: p.at + p.dur, tint, first: i === 0, last: i === raw.length - 1, fade: BG_FADE });
  });
  return out;
};

// ---------- 29.11, пункт 7 починки монтажа «живой фон» (отзыв Нарека: «фон иногда меняется и на нём что-то движется;
// появляются вещички, знаки, значки») ----------
// 1) Ролик делится на смысловые части (по шагам story.steps: начало — своя часть, финал — своя, середина — куски ≥ partMin с;
//    или руками: "parts": [{"from_plan": 1, "family": "map", "motif": "route"}, …]). У части — семья фона и мотив движения
//    (src/parts/Backdrop.tsx). Семья — по смыслу первого плана части (SENSE → FAMILY_BY_SENSE), не как у соседа, одна семья ≤ maxShare ролика.
//    Смена — растворение fade на стыке планов (стык уже со своим звуком плана).
// 2) Вещички по словам: в плане с картинкой в рамке значок (Items.tsx ICONS) встаёт в момент слова голоса из словаря
//    content/remotion/props.json (без голоса — слова текста плана), на угол рамки, вне плашки, фишки и подписей, в безопасном кадре.
//    "prop": false — без вещички; "prop": {"icon": "pen", "word": "ստորագրեց"} — своя.
// Проверки: R30 / R31 (rhythm.mjs) по разметке; покадрово — скорость мотивов и «фон не стоит» (audit_text.mjs, data-drift);
// по пикселям — голый фон каждой части читается проверкой пустоты как бумага (audit_text.mjs paper-check → build_video.py --paper-check).
// Включено у сцен с "zone" и meta.release ≥ r11 (или с "parts"); "backdrop": false — старый один лист.
export const BACKDROP = {
  from: 11, partMin: 4.5, fade: 0.5, maxShare: 0.5, driftMax: 30,
  families: ['paper', 'grid', 'map', 'news', 'blur', 'fill'],
  motifs: ['light', 'marks', 'route', 'lines', 'signs'],
  motifOf: { paper: 'signs', grid: 'lines', map: 'route', news: 'light', blur: 'light', fill: 'marks' },
  src: { map: ['repo:content/remotion/assets/openings/map-yerevan-center.png'], news: ['repo:content/remotion/assets/openings/newspaper-1930s.png', 'repo:content/remotion/assets/openings/newspaper-1920s.png'] },
  tints: ['#F8EFE0', '#EDF0EE'],   // светлые: голый фон обязан читаться проверкой пустоты как бумага (build_video.py PAPER_MIN)
};
export const FAMILY_BY_SENSE = {
  'вопрос': ['blur', 'map', 'fill'], 'целое': ['grid', 'blur', 'paper'], 'деталь': ['grid', 'fill'], 'части': ['grid', 'fill'],
  'до-после': ['map', 'news', 'grid'], 'превращение': ['grid', 'blur'], 'дата': ['news', 'fill'], 'время': ['fill', 'blur'],
  'событие': ['news', 'blur'], 'документ': ['news', 'grid'], 'место': ['map', 'grid'], 'люди': ['blur', 'fill'],
  'слово': ['fill', 'paper'], 'сайт': ['paper', 'grid'], 'музей': ['paper', 'map'], 'панорама': ['map', 'blur'],
};
export const PROP = { size: 120, inset: 34, early: 0.35, tail: 1.0, keys: new Set(['push', 'iris', 'match', 'panels', 'compare', 'loupe', 'cutout', 'split', 'ticker']) };
// словарь читает build.mjs (plans.mjs идёт и в бандл Remotion — файловой системы тут нет): setPropDict(JSON props.json)
let PROP_DICT = [];
export const setPropDict = (J) => { PROP_DICT = Object.entries(J?.icons ?? {}).map(([icon, stems]) => ({ icon, stems: stems.map((s) => String(s).toLowerCase()) })); };
export const propDict = () => PROP_DICT;
const normWord = (w) => String(w ?? '').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
/** значок слова по словарю (первый по приоритету) или null */
export const iconOf = (w) => { const s = normWord(w); if (!s) return null; return propDict().find((d) => d.stems.some((st) => s.startsWith(st)))?.icon ?? null; };
export const releaseNum = (S) => { const m = /^r(\d+)$/i.exec(String(S.meta?.release ?? '')); return m ? +m[1] : 0; };
export const backdropOn = (S, ZN) => S.backdrop !== false && !!ZN && (Array.isArray(S.parts) || releaseNum(S) >= BACKDROP.from);
const hit = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

/** вещичка плана: {item, fact} или {why} — почему нет */
const planProp = (q, P, i, n, ctx, ZN, txtBox, takenIcon) => {
  if (q.prop === false) return { why: 'prop: false' };
  if (i === 0 || i === n - 1) return { why: 'первый / последний план' };
  if (!PROP.keys.has(q.key) || P.bleed || !(P.src || P.srcs || P.cut)) return { why: `приём ${q.key} без рамки` };
  const lo = q.at + PROP.early, hi = q.at + q.dur - PROP.tail;
  if (hi <= lo) return { why: 'план короткий' };
  const ws = (ctx.words?.length ? ctx.words : words(q.text).map((w, k) => ({ w, t: q.at + 0.06 + k * 0.12 }))).filter((w) => w.t >= lo && w.t <= hi);
  const want = typeof q.prop === 'object' ? q.prop : null;
  let best = null;
  for (const w of ws) {
    const icon = want?.icon ? ((!want.word || normWord(w.w) === normWord(want.word)) && (want.word || iconOf(w.w)) ? want.icon : null) : iconOf(w.w);
    if (!icon || (!want && icon === takenIcon)) continue;
    if (!want && icon === 'calendar' && /\d/.test(String(q.chip ?? ''))) continue;   // год уже на фишке
    const rank = want ? 0 : propDict().findIndex((d) => d.icon === icon);
    if (!best || rank < best.rank) best = { icon, w, rank };
  }
  if (!best) return { why: 'в плане нет слова из словаря props.json' };
  // место: угол рамки (значок лежит на углу фото), вне плашки текста, фишки и подписей, целиком в безопасном кадре
  const b = P.box, R = PROP.size / 2, d = PROP.inset;
  const x0 = ZN.crop[0] + ZN.pad, x1 = ZN.crop[1] - ZN.pad;
  const avoid = [];
  if (txtBox) avoid.push([txtBox[0] - 12, txtBox[1] - 12, txtBox[2] + 12, txtBox[3] + 12]);
  const ch = frameChip(P, 99); if (ch) avoid.push([ch[0] - 12, ch[1] - 12, ch[2] + 12, ch[3] + 12]);
  if (q.key === 'compare' && q.labels) avoid.push(P.p.labels_in ? [b[0], b[1], b[2], b[1] + 90] : [b[0], b[3], b[2], b[3] + 90]);
  if (q.key === 'split' && q.labels) avoid.push([b[0], b[1], b[2], b[3]]);
  const cand = [[b[2] - d, b[1] + d], [b[0] + d, b[3] - d], [b[2] - d, b[3] - d], [b[0] + d, b[1] + d]];
  for (const [cx, cy0] of cand) for (let dy = 0; dy <= 240; dy += 20) {
    const cy = cy0 < (b[1] + b[3]) / 2 ? cy0 + dy : cy0 - dy;
    const r = [cx - R, cy - R, cx + R, cy + R];
    const right = r[3] > ZN.rail.y0 && r[1] < ZN.rail.y1 ? Math.min(x1, ZN.rail.x) : x1;
    if (r[0] < x0 || r[2] > right || r[1] < ZN.top || r[3] > ZN.bottom || avoid.some((a) => hit(a, r))) continue;
    const t = +best.w.t.toFixed(3);
    const item = { kind: 'icon', id: `${P.id}-prop`, at: t, dur: +(q.at + q.dur - t - 0.02).toFixed(3), x: cx, y: cy, rot: i % 2 ? 8 : -8, size: PROP.size, name: best.icon };
    return { item, fact: { icon: best.icon, word: best.w.w, t, rect: r.map(Math.round), own: !!want } };
  }
  return { why: `значку «${best.icon}» нет места у углов рамки` };
};

/** части фона по плану ролика: [{from, to, family, motif, src, tint, fade, first, last, seed, plans: [a, b]}] */
const planBackdrop = (S, raw, plans, ctx, errors) => {
  const n = raw.length, rel = releaseNum(S);
  if (!n) return [];
  const end = (k) => raw[k].at + raw[k].dur;
  let cuts;   // индексы первых планов частей
  if (Array.isArray(S.parts)) {
    cuts = S.parts.map((p) => (p.from_plan ?? 1) - 1);
    if (cuts[0] !== 0 || cuts.some((c, k) => k && c <= cuts[k - 1]) || cuts.some((c) => c >= n)) { errors.push(`parts: from_plan — по возрастанию, первая часть с плана 1, планов ${n}`); cuts = [0]; }
  } else {
    const steps = S.story?.steps ?? [];
    const stepOf = (k) => { const t = raw[k].at + 0.05; const j = steps.findIndex((s) => t >= s.at && t < s.at + s.dur); return j < 0 ? k : j; };
    const seg = [];
    for (let k = 0; k < n; k++) if (!k || stepOf(k) !== stepOf(k - 1) || !steps.length) seg.push(k);
    cuts = [0];
    const lastSeg = seg.length > 1 ? seg[seg.length - 1] : n;
    let start = seg.length > 1 ? seg[1] : n;
    for (const s of seg.slice(2)) {
      if (s > lastSeg) break;
      if (raw[s].at - raw[start].at >= BACKDROP.partMin) { cuts.push(start); start = s; }
    }
    if (start < n && start < lastSeg) {
      if (raw[lastSeg - 1] && end(lastSeg - 1) - raw[start].at >= BACKDROP.partMin * 0.6 || cuts.length === 1) cuts.push(start);
    }
    if (lastSeg < n) cuts.push(lastSeg);
    cuts = [...new Set(cuts)].sort((a, b) => a - b);
  }
  const total = end(n - 1), used = {};
  const rot = BACKDROP.families.map((_, k) => BACKDROP.families[(k + rel) % BACKDROP.families.length]);
  // пункт 8: набор фонов стиля ролика (styles.json backdrop) — семьи берутся сначала из набора, по смыслу плана; чужие — только когда в наборе места нет
  const SET = (S.style?.tables?.backdrop?.families ?? []).filter((f) => BACKDROP.families.includes(f));
  const inSet = (L) => (SET.length ? [...L.filter((f) => SET.includes(f)), ...SET, ...L] : L);
  const out = [];
  cuts.forEach((a, k) => {
    const b = (cuts[k + 1] ?? n) - 1, from = raw[a].at, to = end(b), len = to - from;
    const own = Array.isArray(S.parts) ? S.parts[k] : null;
    const prev = out[out.length - 1];
    const photo = plans.slice(a, b + 1).map((P) => P && (P.src?.kind === 'image' ? P.src : P.srcs?.find((x) => x?.kind === 'image'))).find(Boolean);
    const ok = (f) => f && BACKDROP.families.includes(f) && f !== prev?.family && (f !== 'blur' || !!photo) && ((used[f] ?? 0) + len) <= BACKDROP.maxShare * total + 1e-6;
    let fam = own?.family;
    if (fam !== undefined && !BACKDROP.families.includes(fam)) { errors.push(`parts ${k + 1}: семья «${fam}» — есть: ${BACKDROP.families.join(', ')}`); fam = undefined; }
    if (fam === 'blur' && !photo) { errors.push(`parts ${k + 1}: семья blur — в части нет фото (картинки) для размытия`); fam = undefined; }
    if (!fam) {
      const sense = parseWhy(raw[a].why)?.sense;
      fam = [...inSet(FAMILY_BY_SENSE[sense] ?? []), ...inSet(rot)].find(ok) ?? rot.find((f) => f !== prev?.family && f !== 'blur') ?? 'paper';
    }
    used[fam] = (used[fam] ?? 0) + len;
    let motif = own?.motif;
    if (motif !== undefined && !BACKDROP.motifs.includes(motif)) { errors.push(`parts ${k + 1}: мотив «${motif}» — есть: ${BACKDROP.motifs.join(', ')}`); motif = undefined; }
    if (!motif) { motif = BACKDROP.motifOf[fam]; if (motif === prev?.motif) motif = BACKDROP.motifs[(BACKDROP.motifs.indexOf(motif) + 1) % BACKDROP.motifs.length]; }
    const srcList = BACKDROP.src[fam];
    const img = fam === 'blur' ? photo : srcList ? ctx.img(srcList[out.filter((p) => p.family === fam).length % srcList.length]) : null;
    out.push({ from: +from.toFixed(4), to: +to.toFixed(4), family: fam, motif, src: img?.path, tint: fam === 'fill' ? BACKDROP.tints[out.filter((p) => p.family === 'fill').length % 2] : undefined,
      fade: BACKDROP.fade, first: k === 0, last: k === cuts.length - 1, seed: rel * 7 + k + 1, plans: [a + 1, b + 1] });
  });
  return out;
};

/**
 * @param S сценарий; ctx: {img(spec) → {path,w,h,kind,frames,fps,look}, warn(msg), fps, onsets?: [t…] (слова голоса, для «snap»)}
 * @returns {plans, events, facts, zoneItems, zoneCards, errors}
 */
export const compilePlans = (S, ctx) => {
  const errors = [];
  const src = S.plans ?? [];
  // 1. время: подряд, с шага (at) или от 0
  let t = 0;
  const raw = src.map((p, i) => {
    if (p.at !== undefined && Math.abs(p.at - t) > 0.011) errors.push(`план ${i + 1} (${p.key}): начинается на ${p.at} с, прошлый кончился на ${+t.toFixed(3)} с — планы идут подряд`);
    const at = t; t = +(t + (p.dur ?? 0)).toFixed(4);
    return { ...p, at, dur: p.dur ?? 0 };
  });
  // 2. стык в такт голосу (R15): границы планов притягиваются к ближайшему началу слова в пределах snap (с)
  const snap = S.v3?.snap ?? 0;
  if (snap > 0 && ctx.onsets?.length) {
    for (let k = 1; k < raw.length; k++) {
      const b = raw[k].at;
      const near = ctx.onsets.reduce((a, o) => (Math.abs(o - b) < Math.abs(a - b) ? o : a), Infinity);
      if (Math.abs(near - b) <= snap && near - raw[k - 1].at >= 0.4 && raw[k].at + raw[k].dur - near >= 0.4) {
        raw[k - 1].dur = +(near - raw[k - 1].at).toFixed(4);
        raw[k].dur = +(raw[k].at + raw[k].dur - near).toFixed(4);
        raw[k].at = +near.toFixed(4);
      }
    }
  }
  const total = raw.length ? raw[raw.length - 1].at + raw[raw.length - 1].dur : 0;
  const accent = S.brand?.accent ?? '#8A2C33';
  const n = raw.length;

  const plans = [], events = [], facts = [], zoneItems = [], zoneCards = [];
  const bgs = planBackgrounds(raw, errors);
  const ZN = (() => { try { return zoneOf(S); } catch { return null; } })();
  const SNDS = { ...SND, ...(S.style?.tables?.sfx ?? {}) };   // пункт 8: звуки событий из набора стиля ролика (styles.json sfx)
  const LIVE = backdropOn(S, ZN), props = [];   // пункт 7: живой фон и вещички по словам
  let lastIcon = null;
  raw.forEach((q, i) => {
    const K = KEYS[q.key];
    const name = `план ${i + 1} (${q.key})`;
    if (!K) { errors.push(`${name}: нет такого приёма — есть: ${KEY_NAMES.join(', ')}`); return; }
    if (!(q.dur > 0)) errors.push(`${name}: нет длины (dur)`);
    // материалы
    const im = (x) => (x ? ctx.img(x) : undefined);
    const P = { id: `plan${i + 1}`, key: q.key, i, n, at: q.at, dur: q.dur, accent, p: { ...q }, blur: [] };
    for (const f of ['src', 'src2', 'cut', 'isrc']) if (q[f]) P[f] = im(q[f]);
    if (q.srcs) P.srcs = q.srcs.map(im);
    if (q.logo) P.p.logo = im(q.logo);   // знак музея (Plans.tsx Logo) — не картинка плана: рамки и сетки не получает
    for (const nd of K.need) {
      const ok = nd === 'srcs2' ? (q.srcs?.length ?? 0) >= 2 : nd === 'srcs3' ? (q.srcs?.length ?? 0) >= 3 : nd === 'srcOrCut' ? !!(q.src || q.cut) : q[nd] !== undefined && q[nd] !== '';
      if (!ok) errors.push(`${name}: нужен «${nd.replace(/\d$/, '')}» (${nd === 'srcs2' ? '≥ 2 картинок' : nd === 'srcs3' ? '3–6 картинок' : nd === 'srcOrCut' ? 'src или cut' : 'поле'}) — §4 MOTION-V3`);
    }
    if (q.key === 'panels' && (q.srcs?.length ?? 0) > 4) errors.push(`${name}: полос ${q.srcs.length} — 2–4`);
    if (q.key === 'stack' && (q.srcs?.length ?? 0) > 4) errors.push(`${name}: карточек ${q.srcs.length} — ≤ 4`);
    if (Array.isArray(q.at)) errors.push(`${name}: "at" — время начала плана (число); точка детали у лупы — "point"`);
    if (q.key === 'type' && String(q.typed ?? '').length > 20) errors.push(`${name}: набор ${String(q.typed).length} букв — ≤ 20`);
    if (q.key === 'gather' && words(q.text).length > 6) errors.push(`${name}: слов ${words(q.text).length} — слетаются не больше 6`);
    if (q.key === 'slam' && String(q.text ?? '').match(/\*[^*]+\*/)?.[0]?.split(/\s+/).length > 3) errors.push(`${name}: крупно больше 3 слов`);
    // место картинки
    if (q.key === 'open' && !OPEN_KINDS.includes(q.open)) errors.push(`${name}: open «${q.open}» — есть: ${OPEN_KINDS.join(', ')}`);
    errors.push(...commentErrors(q, name));
    let box = q.box === 'bleed' || (q.key === 'open' && q.open === 'photo-full' && !q.box) ? BLEED : Array.isArray(q.box) ? q.box : (K.box ?? FRAME);
    P.box = box;
    P.bleed = box[0] <= 0 && box[2] >= W && box[1] <= 0 && box[3] >= H;
    // 28.11, пункт 1 починки монтажа: подпись под рамкой (фишка, «до / после») лежит в безопасном кадре TikTok (низ ≤ zone.bottom).
    // Ниже 1440 её закрывает интерфейс (имя, описание, звук). Фишка подтягивается вверх; не помещается под рамкой — рамка поджимается
    // снизу (она и так «под обрез» в кадре, ей не важна высота); подписи «до / после» — не помещаются под рамкой, ложатся на её верхние углы.
    // 28.11, пункт 3: сетка зон — карточка дорастает до зоны M (GRID), фишка — над рамкой
    // наклейка-комментарий (open «comment») — над карточкой, как плашка: карточку растит та же сетка зон (пункт 3)
    if (ZN && !P.bleed && (P.src || P.srcs || P.cut) && (GRID_KEYS.has(q.key) || (q.key === 'open' && q.open === 'comment')) && q.grid !== false) {
      const g = gridBox(q, P, ZN);
      if (g) { P.box = g.box; P.p.grid = true; if (g.chip) { P.p.chip_x = g.chip[0]; P.p.chip_y = g.chip[1]; P.p.chip_above = true; } }
    }
    if (ZN && !P.bleed && (P.src || P.srcs || P.cut) && !P.p.chip_above) {
      // фишка/подпись под рамкой — в безопасном кадре (≤ lim). Не помещается — chip_y подтягивается вверх, рамка поджимается снизу;
      // чтобы кадр не пустел (правило «пустота», порог 1/3), поджатая рамка расширяется вбок с сохранением площади — до безопасных полей
      if (q.chip) {
        const h = FRAME_CHIP_FONT + 26, lim = ZN.bottom - ZN.pad - 2;
        const y = q.chip_y ?? P.box[3] + 28;
        if (y + h > lim) {
          if (q.chip_y !== undefined) P.p.chip_y = lim - h;
          const nb = lim - h - (q.key === 'tilt3d' ? 48 : 24);   // низ рамки: фишка под ней; tilt3d качается — запас 48, у остальных 24 (читаемость: фишка не наезжает на фото)
          if (nb < P.box[1] + 400) errors.push(`план ${i + 1} (${q.key}): фишка «${q.chip}» не лезет в безопасный кадр (низ ${lim}) — рамка стала бы ниже 400 px`);
          else if (nb < P.box[3]) {
            const [bx0, by0, bx1, by1] = P.box, area = (bx1 - bx0) * (by1 - by0), nh = nb - by0;
            const xmin = ZN.crop[0] + (ZN.sliver ?? 48) + 25, xmax = ZN.crop[1] - (ZN.sliver ?? 48) - 25;   // боковые карточки зоны: край ≥ crop + sliver (zone.mjs)
            const cx = (bx0 + bx1) / 2;
            const nw = q.key === 'tilt3d' ? bx1 - bx0 : Math.min(xmax - xmin, area / nh);   // tilt3d сам раздувает картинку на ~12 % (R21) — не расширять   // рамка только растёт: прежние края остаются, где они уже шире безопасных
            P.box = [Math.round(Math.min(bx0, Math.max(xmin, cx - nw / 2))), by0, Math.round(Math.max(bx1, Math.min(xmax, cx + nw / 2))), nb];
            P.p.box_squeezed = true;
            ctx.warn?.(`план ${i + 1} (${q.key}): фишка «${q.chip}» в безопасном кадре — рамка поджата до y ${nb}, шире до ${P.box[2] - P.box[0]} px (площадь сохранена)`);
          }
        }
      }
    }
    if (ZN && !P.bleed && q.key === 'compare' && q.labels) {
      if (P.box[3] + 14 + LABEL_H > ZN.bottom - ZN.pad - 2) P.p.labels_in = true;   // подписи — на верхние углы рамки (Plans.tsx CompareK)
    }
    box = P.box;
    // рамка и тень (R16): у каждой картинки плана — паспарту и мягкая тень; "mat" можно сделать шире, но не убрать
    const pics = ['src', 'src2', 'cut', 'isrc'].filter((f) => P[f]).length + (P.srcs?.length ?? 0);
    const picOnBg = (q.key === 'slam' || q.key === 'gather') && !!P.src;   // размытая картинка фоном — без рамки
    P.frame = { mat: Math.max(MAT, +(q.mat ?? MAT)), radius: MAT_RADIUS };
    // смены картинки ВНУТРИ плана (полосы, карточки стопки, годы счётчика) — не чаще раза в 0,6 с по умолчанию (R17, 18.11)
    const innerStep = +(q.step ?? q.per ?? 0.6);
    if (q.key === 'panels' || q.key === 'stack' || q.key === 'screen') P.p.step = innerStep;
    if (q.key === 'count') P.p.per = innerStep;
    if (!P.bleed && (P.src || P.srcs || P.cut) && q.key !== 'orbit') zoneCards.push({ id: P.id, x: (box[0] + box[2]) / 2, y: (box[1] + box[3]) / 2, w: box[2] - box[0], h: box[3] - box[1], rot: 0 });
    // камера главной картинки
    let cam = q.cam;
    const fly = q.fly ?? 0.3;
    if (!cam && q.key === 'push') {
      const dir = q.dir ?? 'out';
      const det = q.focus ?? [0.5, 0.35, 3], whole = q.whole ?? [0.5, 0.5, 1.0];
      if (dir === 'out') { cam = [[0, ...det], [fly, ...whole, 'out'], [q.dur, whole[0], whole[1] + 0.04, whole[2] * 1.12, 'lin']]; P.blur.push([0, fly]); }
      else cam = [[0, ...whole], [q.dur, whole[0], whole[1] - 0.04, whole[2] * 1.15, 'lin']];
    }
    if (!cam && (q.from || q.to)) cam = [[0, ...(q.from ?? [0.5, 0.5, 1])], [q.dur, ...(q.to ?? [0.5, 0.5, 1.08]), 'lin']];
    // по умолчанию камера СКОЛЬЗИТ (реф 1: «всё поле плывёт по диагонали»): ×1,10 → ×1,20 и проезд вбок, направление через план.
    // Замер v3-test 18.11: при зуме 1,00 → 1,08 удержание плана давало разницу кадров ≈ 0,5 (R9 «мёртвые полсекунды»).
    // 18.11 v3c (отзыв на v3b: «проезд влево-вправо почти в каждом кадре»): по умолчанию — медленный наезд по центру, вбок не едет
    if (!cam) cam = [[0, 0.5, 0.5, 1.04], [q.dur, 0.5, 0.48, 1.12, 'lin']];   // это НЕ «движение плана» для R5
    // 29.11, пункт 4: правило движения (tameCam) — вписать, убрать проезд вбок, потолок скорости; медленные отрезки — кривая 'drift'
    // camQ — камера СЦЕНАРИЯ: по ней старые R20 (проезд вбок) и R21 (камера < ×1) судят сценарий, как до правила (иначе правило шаблона прятало бы плохой сценарий)
    const camQ = cam;
    {
      const cIm = q.key === 'match' ? P.src2 : q.key === 'panels' ? P.srcs?.[0] : P.src;
      const cm = P.frame.mat, cWin = q.key === 'screen' ? [box[0] + 22, box[1] + 22, box[2] - 22, box[3] - 22] : [box[0] + cm, box[1] + cm, box[2] - cm, box[3] - cm];
      if (!['slam', 'gather', 'type', 'count', 'inline', 'orbit', 'stack'].includes(q.key) && q.motion !== 'raw') {
        const tm = tameCam(cam, { im: cIm, win: cWin, blur: P.blur });
        cam = tm.cam;
        if (tm.fly && !P.blur.some(([s, e]) => s <= tm.fly[0] + 1e-6 && e >= tm.fly[1] - 1e-6)) P.blur.push(tm.fly);
        for (const nt of tm.notes) ctx.warn?.(`${name}: движение — ${nt}`);
      }
    }
    P.cam = cam.map((k) => (k[4] === 'lin' ? [...k.slice(0, 4), 'drift'] : k));
    const why = parseWhy(q.why);
    // наклонная плоскость едет вбок только у панорамы; иначе стоит и медленно приближается. 29.11, пункт 4: не быстрее MOTION.card px/с
    if (q.key === 'tilt3d') {
      const sl = q.slide ?? (why?.sense === 'панорама' ? 320 : 0);
      P.p.slide = tameSlide(sl, q.dur);
      if (Math.abs(P.p.slide - sl) > 0.5) ctx.warn?.(`${name}: движение — карточка едет вбок ${sl} px за ${q.dur} с быстрее ${MOTION.card} px/с → ${Math.round(P.p.slide)} px`);
    }
    // шторка «до/после»: не быстрее MOTION.wipe px/с (пункт 4)
    // план короче медленной шторки (g-r11 план 4: 3,3 с, нужно 2,6 с хода, а с 0,6 с старта влезало 2,45 → 1140 px/с):
    // сначала шторка стартует раньше (не раньше WIPE_AT0 — после входа плана), потом проходит меньшую долю окна — но не быстрее потолка
    if (q.key === 'compare') {
      const at0 = q.wipe_at ?? 0.1, d0 = q.wipe ?? 0.6, ibw = (q.axis === 'up' ? box[3] - box[1] : box[2] - box[0]) - 2 * P.frame.mat;
      const from = q.from ?? 0.04, to0 = q.to ?? 0.96, end = q.dur - 0.25;
      const need = tameWipe(d0, to0 - from, ibw, Infinity);
      let at = at0, to = to0, d = need;
      if (at + d > end) at = Math.min(at0, Math.max(WIPE_AT0, end - d));
      if (at + d > end) { d = Math.max(d0, end - at); to = from + Math.sign(to0 - from) * Math.min(Math.abs(to0 - from), (MOTION.wipe * d) / (easePeak('ios') * ibw)); }
      if (Math.abs(d - d0) > 1e-3 || Math.abs(at - at0) > 1e-3 || Math.abs(to - to0) > 1e-3) {
        P.p.wipe = +d.toFixed(3); P.p.wipe_at = +at.toFixed(3); P.p.to = +to.toFixed(3);
        ctx.warn?.(`${name}: движение — шторка ${from}→${to0} за ${d0} с с ${at0} с быстрее ${MOTION.wipe} px/с → ${from}→${to.toFixed(2)} за ${d.toFixed(2)} с с ${at.toFixed(2)} с`);
      }
    }
    // переходы
    const tr = (v, def, table) => {
      const o = typeof v === 'string' ? { type: v } : { ...(v ?? {}) };
      o.type = o.type ?? def;
      o.dur = o.dur ?? table[o.type] ?? 0;
      if (o.at) { o.cx = o.at[0]; o.cy = o.at[1]; }
      return o;
    };
    // пункт 8 (29.11): набор переходов стиля ролика (styles.json transitions) — вход резом у плана с картинкой в рамке без своего "in"
    // меняется на маску стиля (iris / wipe: содержимое не едет и не растёт — текст не вылезает за рамку); первый и последний план — как были
    const TS = S.style?.tables?.transitions;
    const styleIn = TS && TS.in !== 'cut' && q.in === undefined && K.tin === 'cut' && i > 0 && i < n - 1 && (TS.keys ?? []).includes(q.key) && !P.bleed;
    P.tin = styleIn ? { type: TS.in, dur: TS.dur ?? TIN[TS.in] ?? 0, style: true } : tr(q.in, i === 0 && K.tin === 'slide' ? 'cut' : K.tin, TIN);
    if (styleIn && TS.in === 'iris' && P.box) { P.tin.cx = Math.round((P.box[0] + P.box[2]) / 2); P.tin.cy = Math.round((P.box[1] + P.box[3]) / 2); }
    if (P.tin.type === 'iris' && P.tin.cx === undefined) { const a = q.iris_at ?? [540, 900]; P.tin.cx = a[0]; P.tin.cy = a[1]; }
    const defOut = q.key === 'push' && (q.dir ?? 'out') === 'in' ? 'zoom' : K.tout;
    P.tout = tr(q.out, defOut, TOUT);
    if (P.tout.type === 'zoom') {
      const f = q.focus_px ?? [540, 900];
      P.tout.cx = P.tout.cx ?? f[0]; P.tout.cy = P.tout.cy ?? f[1];
      P.blur.push([q.dur - P.tout.dur, q.dur]);
    }
    if (P.tin.type === 'slide' || P.tin.type === 'zoomin') P.blur.push([0, P.tin.dur]);
    // текст
    let txt = null;
    if (q.text) {
      const tb = Array.isArray(q.tpos) ? q.tpos : TPOS[q.tpos ?? (q.key === 'slam' || q.key === 'gather' ? 'mid' : 'top')] ?? TPOS.top;
      const big = q.big ?? K.big ?? false;
      const step = q.wstep ?? 0.12, t0 = q.text_at ?? 0.06;
      let acc = false;
      const ws = words(q.text).map((w, k) => {
        const on = acc || w.startsWith('*'); acc = on && !w.endsWith('*');
        const s = w.replace(/\*/g, '');
        return { s, acc: on, big: big && on, img: s === '[]', at: +(t0 + k * step).toFixed(3) };
      });
      txt = { words: ws, box: tb, mode: q.mode ?? K.mode, size: q.size ?? 64, big: q.big_size ?? 230, color: q.color };
      zoneItems.push({ kind: 'caption', id: P.id, at: q.at, text: q.text, box: tb });
      if (accentsOf(q.text) > 1) errors.push(`${name}: слов-акцентов ${accentsOf(q.text)} — одно на план (R14)`);
    }
    P.text = txt ?? undefined;
    // лента огромного слова за текстовым планом (реф 2: «SKILL» едет линейно под всем): у slam / gather — слово-акцент,
    // у count — последний год; у остальных — только если дан "lane": "слово". "lane": false — убрать.
    const accWord = txt?.words.filter((w) => w.acc).map((w) => w.s).join(' ');
    // 18.11 v3c: лента — только по просьбе сценария ("lane": "слово" или true = слово-акцент), не по умолчанию («эффект по кайфу»)
    const laneDef = q.key === 'slam' || q.key === 'gather' ? accWord : q.key === 'count' ? String((q.years ?? []).slice(-1)[0] ?? '') : '';
    const laneWord = typeof q.lane === 'string' ? q.lane : q.lane === true ? laneDef : '';
    if (laneWord) P.lane = { word: laneWord, y: q.lane_y ?? (q.key === 'count' ? 1330 : 1250), size: q.lane_size ?? 340, speed: q.lane_speed ?? 330, o: q.lane_o ?? 0.13, dir: i % 2 ? 1 : -1 };
    if (q.key === 'type') zoneItems.push({ kind: 'caption', id: `${P.id}-field`, at: q.at, text: q.typed, box: q.field ?? [150, 860, 930, 1000] });
    if (q.key === 'count') zoneItems.push({ kind: 'caption', id: `${P.id}-year`, at: q.at, text: String(q.years), box: q.box_year ?? [123, 820, 827, 1180] });
    if (q.key === 'count' && q.box_year) P.p.box = q.box_year;
    // декор
    const framed = !P.bleed && (P.src || P.srcs || P.cut);
    // 28.11, пункт 2 починки монтажа: уголки садятся ровно на внешний край рамки (box = рамка, отступ CORNER_GAP и дуга — в brand.tsx Corners);
    // у карточек, которые наклонены или качаются (stack, tilt3d, open/hands), уголков нет — прямые скобки не сходятся с наклонным краем.
    // 29.11 (r12): у split две половины расходятся — общие уголки по box с ними не сходятся (проверка п.2 краснела на 104 px).
    const tiltedFrame = q.key === 'stack' || q.key === 'tilt3d' || q.key === 'split' || (q.key === 'open' && q.open === 'hands');
    P.decor = {
      corners: q.corners === false || !framed || tiltedFrame || q.key === 'screen' ? undefined : [box[0], box[1], box[2], box[3]],
      tiltCorners: q.key === 'tilt3d' && q.corners !== false && framed ? true : undefined,   // уголки tilt3d наклонены вместе с карточкой (внутри 3D-контейнера)
      label: q.label, num: q.num,
      particles: q.particles ?? (!P.bleed),
    };
    if (q.label) zoneItems.push({ kind: 'caption', id: `${P.id}-label`, at: q.at, text: q.label, box: [150, 300, 150 + String(q.label).length * 32 + 40, 345] });
    // пункт 7: вещичка по слову (planProp)
    let propFact = null, propWhy = null;
    if (LIVE) {
      const pr = planProp(q, P, i, n, ctx, ZN, txt?.box, lastIcon);
      if (pr.item) { props.push(pr.item); zoneItems.push(pr.item); propFact = pr.fact; lastIcon = pr.fact.icon; } else propWhy = pr.why;
    }
    // чёткость: источник растянут сильнее ×1,15 там, где картинка СТОИТ (на пролёте мыло не видно, §4 push)
    const holdZ = Math.max(...cam.filter((k, j) => !(q.key === 'push' && (q.dir ?? 'out') === 'out' && j === 0)).map((k) => +k[3]));
    for (const [f, I] of [['src', P.src], ['src2', P.src2]]) if (I && I.w && !(f === 'src' && (q.key === 'slam' || q.key === 'gather'))) {   // фон slam / gather размыт — мыло не видно
      const bw = box[2] - box[0], bh = box[3] - box[1];
      const up = Math.max(bw / I.w, bh / I.h) * holdZ;
      if (up > 1.15) ctx.warn(`${name}: ${f} ${I.w}×${I.h} растянут ×${up.toFixed(2)} — мыло (картинку меньше, приближение слабее или источник крупнее)`);
    }

    // ---------- события картинки и их звуки (секунды плана) — v3c, R19 ----------
    // vis — что глаз видит: появление (in), смена внутри (inner), движение камеры/шторка/превращение (move), исчезновение (out),
    // буква/нажатие/тап. На каждое — мягкий звук своей роли (SND); события ближе 0,12 с друг к другу — один звук.
    const vis = [];
    const V = (dt, role, what) => { if (dt >= -1e-6 && dt < q.dur - 0.02) vis.push({ dt: +Math.max(0, dt).toFixed(3), role, what }); };
    V(0, 'in', 'появление плана');
    for (let j = 1; j < cam.length; j++) {
      const a = cam[j - 1], b = cam[j];
      const big = Math.abs(+b[3] / +a[3] - 1) >= 0.05 || Math.abs(+b[1] - +a[1]) >= 0.05 || Math.abs(+b[2] - +a[2]) >= 0.05;
      if (big && b[4] !== 'lin') V(+a[0], 'move', `камера ${j}: ×${+a[3]} → ×${+b[3]}`);
    }
    if (P.tout.type !== 'cut') V(q.dur - P.tout.dur, P.tout.type === 'zoom' ? 'move' : 'out', `уход «${P.tout.type}»`);
    if (q.chip) V(q.chip_at ?? 0.35, 'in', 'фишка-подпись');
    if (propFact) V(propFact.t - q.at, 'in', `вещичка «${propFact.icon}» на слово «${propFact.word}»`);
    if (q.logo) V(q.logo_at ?? 0.5, 'in', 'знак музея');
    switch (q.key) {
      case 'slam': if (txt) { const a = txt.words.find((w) => w.acc); if (a && a.at > 0.15) V(a.at, 'inner', `слово «${a.s}»`); } break;
      case 'gather': V(0.32, 'inner', 'строка собралась'); break;
      case 'cutout': if (q.cut_out !== undefined) V(q.cut_out, 'out', 'вырезка уходит'); break;
      case 'match': V(0, 'move', 'превращение'); V((q.match_dur ?? 0.5) * 0.45, 'in', 'кадр B раскрывается'); break;
      case 'panels': (q.srcs ?? []).forEach((_, k) => k && V(k * innerStep, 'inner', `полоса ${k + 1}`)); break;
      case 'stack': (q.srcs ?? []).slice(0, 4).forEach((_, k) => k && V(+(q.times?.[k] ?? k * innerStep), 'in', `карточка ${k + 1}`)); break;
      case 'screen': if (q.tap) V(q.tap[0], 'tap', 'тап'); (q.srcs ?? []).forEach((_, k) => k && V(k * innerStep, 'inner', `обои ${k + 1}`)); break;
      case 'type': { const s = String(q.typed ?? ''), per = q.per ?? 0.05, t0 = q.type_at ?? 0.12; for (let k = 1; k < s.length; k += 3) V(t0 + k * per, 'key', `буква ${k + 1}`); V(t0 + s.length * per + 0.12, 'enter', 'нажатие'); break; }
      case 'inline': { const w = txt?.words.find((x) => x.img); if (w) V(w.at, 'in', 'картинка в строке'); } break;
      case 'count': { const ys = q.years ?? []; for (let k = 1; k < ys.length; k++) V((q.count_at ?? 0.05) + k * innerStep, 'inner', `год ${ys[k]}`); break; }
      case 'split': V(q.split_at ?? 0.15, 'move', 'части разъезжаются'); if (q.labels) V((q.split_at ?? 0.15) + SPLIT.open * SPLIT.chip, 'inner', 'подписи частей'); if (q.close_at !== undefined) V(q.close_at, 'move', 'части съехались'); break;
      case 'compare': V(P.p.wipe_at ?? q.wipe_at ?? 0.1, 'move', 'шторка поехала'); V((P.p.wipe_at ?? q.wipe_at ?? 0.1) + (P.p.wipe ?? 0.6), 'inner', 'шторка встала'); break;
      case 'loupe': V(q.loupe_at ?? 0.12, 'in', 'лупа'); break;
      case 'orbit': (q.srcs ?? []).slice(0, 6).forEach((_, k) => k && k % 2 === 0 && V(k * 0.09, 'in', `кружок ${k + 1}`)); break;
    }
    vis.sort((a, b) => a.dt - b.dt);
    const PRI = ['in', 'out', 'enter', 'tap', 'move', 'inner', 'key'];
    const snd = [];
    for (const v of vis) {
      const near = snd.find((x) => Math.abs(x.dt - v.dt) <= 0.12);
      if (near) { if (PRI.indexOf(v.role) < PRI.indexOf(near.role)) near.role = v.role; near.what += ` + ${v.what}`; continue; }
      snd.push({ dt: v.dt, role: v.role, what: v.what });
    }
    const pick = (role, k) => { const L = SNDS[role] ?? SNDS.in; return L[k % L.length]; };   // SNDS — набор звуков стиля (пункт 8)
    const ev = snd.map((x, k) => ({ dt: x.dt, role: x.role, type: pick(x.role, i + k), what: x.what, gain: SND_GAIN[x.role] ?? -26, auto: true }));
    const list = q.sfx === 'none' ? [] : Array.isArray(q.sfx) ? q.sfx.map((e) => ({ dt: e.at ?? 0, role: e.role, type: e.type, what: e.what ?? `звук ${e.type}`, gain: e.gain ?? -24 })) : ev;
    const underVoice = (t) => (ctx.speech ?? []).some(([a, b]) => t >= a - 0.05 && t <= b + 0.05);
    for (const e of list) if (e.dt < q.dur + 1e-6) {
      const t = +(q.at + e.dt).toFixed(3), uv = underVoice(t);
      events.push({ t, type: e.type, role: e.role, what: `${name}: ${e.what}`, gain_db: +(e.gain - (uv ? VO_DUCK : 0)).toFixed(1), under_voice: uv, plan: i + 1, v3: true, ...(e.auto ? { auto: true } : {}) });
    }
    if (q.accent) events.push({ t: +(q.at + (q.accent_at ?? 0)).toFixed(3), type: SND.accent[0], role: 'accent', what: `${name}: глухой акцент`, gain_db: SND_GAIN.accent, plan: i + 1, accent: true, v3: true });

    // ---------- факты для проверок (rhythm.mjs) ----------
    const zs = cam.map((k) => +k[3]), cxs = cam.map((k) => +k[1]), cys = cam.map((k) => +k[2]);
    // проезд камеры по картинке на экране: доля окна ≈ сдвиг центра × (приближение − 1) — у картинки «в обрез» больше ехать некуда
    const zoomRange = Math.max(...zs) / Math.min(...zs) - 1, pan = Math.max(Math.max(...cxs) - Math.min(...cxs), Math.max(...cys) - Math.min(...cys)) * Math.max(0, Math.max(...zs) - 1);
    const layers = [];
    if (!P.bleed || q.key === 'slam' || q.key === 'gather' || q.key === 'type' || q.key === 'count' || q.key === 'inline' || q.key === 'orbit' || q.key === 'match') layers.push('бумага');
    if (P.src && q.key !== 'match') layers.push(q.key === 'slam' || q.key === 'gather' ? 'фон-картинка' : 'картинка');
    const extra = { slam: ['полоса акцента'], ticker: ['лента слова', 'вырезка'], cutout: ['окно', 'вырезка', 'круг акцента'], match: ['предмет A', 'кадр B'],
      panels: ['полосы'], stack: ['карточки'], tilt3d: ['плоскость'], screen: ['телефон'], type: ['поле', 'буквы'], inline: ['кружок фото'],
      count: ['разряды', 'полоса акцента'], split: ['верх', 'низ'], compare: ['ручка', 'вторая картинка'], loupe: ['лупа'], orbit: ['кружки'], iris: [], push: [], gather: [] }[q.key] ?? [];
    layers.push(...extra);
    if (P.lane && q.key !== 'ticker') layers.push('лента слова');
    if (txt) layers.push('текст');
    if (P.decor.corners || P.decor.label || P.decor.num || P.decor.particles) layers.push('декор');
    // R5: «одна картинка + зум/дрейф ≤ 15 %, других движущихся слоёв нет». Шторка входа (iris), уголки и пылинки — не слой
    // приёма: голая картинка после круговой шторки — та же «картинка в центре». Пролёт с размытием (push) — движение.
    const keyMotion = extra.length > 0 || P.blur.length > 0;
    const staticCenter = !!P.src && !keyMotion && !txt && !P.lane && zoomRange <= 0.15 && pan <= 0.15;
    const firstWord = txt ? txt.words[0].at : null;
    // R11: движение с кадра 0 — первый отрезок камеры меняет сдвиг/зум, либо вход шторкой/сдвигом, либо размытие с 0
    const live0 = (cam.length > 1 && [1, 2, 3].some((j) => Math.abs(+cam[1][j] - +cam[0][j]) >= 0.005)) || P.tin.type !== 'cut' || P.blur.some((b) => b[0] === 0);
    // R17: быстрых движений камеры внутри плана (отрезок ключей не «lin», зум ≥ 5 % или сдвиг ≥ 0,05) — одно
    let moves = 0;
    for (let j = 1; j < cam.length; j++) {
      const a = cam[j - 1], b = cam[j];
      const big = Math.abs(+b[3] / +a[3] - 1) >= 0.05 || Math.abs(+b[1] - +a[1]) >= 0.05 || Math.abs(+b[2] - +a[2]) >= 0.05;
      if (big && b[4] !== 'lin') moves++;
    }
    // смены картинки внутри плана (секунды плана): полосы, карточки, годы, превращение, окно
    const nIn = q.key === 'panels' || q.key === 'screen' ? (q.srcs?.length ?? 0) : q.key === 'stack' ? Math.min(4, q.srcs?.length ?? 0) : q.key === 'count' ? (q.years?.length ?? 0) : 0;
    const inner = Array.from({ length: Math.max(0, nIn - 1) }, (_, k) => +((q.key === 'stack' && q.times?.[k + 1] !== undefined ? +q.times[k + 1] : (k + 1) * innerStep)).toFixed(3));
    if (q.key === 'match') inner.push(+(q.match_dur ?? 0.5).toFixed(3));
    // ---------- R20 проезд вбок, R21 край картинки (тело плана: после входа и до ухода — переходы не считаются) ----------
    const b0 = P.tin.type === 'cut' ? 0 : P.tin.dur, b1 = q.dur - (P.tout.type === 'cut' ? 0 : P.tout.dur);
    const ts = Array.from({ length: 31 }, (_, k) => b0 + ((b1 - b0) * k) / 30);
    const NOCAM = new Set(['slam', 'gather', 'type', 'count', 'inline', 'orbit', 'stack']);
    const camIm = q.key === 'match' ? P.src2 : q.key === 'panels' ? P.srcs?.[0] : q.key === 'cutout' ? P.src : P.src;
    const m = P.frame.mat, win = q.key === 'screen' ? [box[0] + 22, box[1] + 22, box[2] - 22, box[3] - 22] : [box[0] + m, box[1] + m, box[2] - m, box[3] - m];
    let panPx = 0, cardPx = 0, zmin = Infinity;
    if (!NOCAM.has(q.key) && camIm) {
      const us = ts.map((t) => viewX(camIm, win, camAtT(camQ, t)));   // камера сценария (до правила движения, пункт 4) — R20 судит замысел
      panPx = (Math.max(...us.map((v) => v.u)) - Math.min(...us.map((v) => v.u))) * (us.reduce((a, v) => a + v.dw, 0) / us.length);
      zmin = Math.min(...camQ.map((k) => +k[3]));
    }
    const rectsT = ts.map((t) => ({ t, r: picRects(P, t) }));
    const cxs0 = rectsT.filter((x) => x.r.length).map((x) => (x.r[0][0] + x.r[0][2]) / 2);
    if (cxs0.length && q.key !== 'stack' && q.key !== 'match') cardPx = Math.max(...cxs0) - Math.min(...cxs0);
    const crop = ctx.crop ?? [0, W];
    let edge = null;
    // 28.11: начало «архивное фото на весь экран» (правило 7 календаря, только первый план) — рамки у него нет по замыслу,
    // край кадра — это край фото. Проверка та же по смыслу «пустого края не видно», но наоборот: фото обязано
    // закрывать ВЕСЬ кадр (0–1080 × 0–1920) в каждый момент плана; не закрывает — красное R21.
    const openFull = i === 0 && q.key === 'open' && q.open === 'photo-full' && P.bleed;
    for (const { t, r } of rectsT) for (const x of r) {
      const side = openFull
        ? (x[0] > 0.5 ? `фото на весь экран: слева пусто x ${Math.round(x[0])} > 0` : x[2] < W - 0.5 ? `фото на весь экран: справа пусто x ${Math.round(x[2])} < ${W}` : x[1] > 0.5 ? `фото на весь экран: сверху пусто y ${Math.round(x[1])}` : x[3] < H - 0.5 ? `фото на весь экран: снизу пусто y ${Math.round(x[3])} < ${H}` : null)
        : x[0] < crop[0] - 0.5 ? `слева x ${Math.round(x[0])} < ${crop[0]}` : x[2] > crop[1] + 0.5 ? `справа x ${Math.round(x[2])} > ${crop[1]}` : x[1] < -0.5 ? `сверху y ${Math.round(x[1])}` : x[3] > H + 0.5 ? `снизу y ${Math.round(x[3])} > ${H}` : null;
      if (side && !edge) edge = { t: +t.toFixed(2), side };
    }
    // R27 (28.11, пункт 3 «пустота»): доля поля контента (FIELD — то же поле, что мерит пустоту build_video.py), закрытая картинками плана,
    // в среднем по телу плана. Только сцены с "zone", план с картинкой в рамке; экран телефона (screen), кружки (orbit) и последний план (chka.am) — своя раскладка;
    // стопка stack (влёт снизу на 420 px с наклоном — шире 600 px и выше нельзя, R21) — её меряет только пустота по готовому mp4 (build_video.py, порог 1/4).
    // tilt3d меряется по проекции наклона (picRects → tiltRect).
    let fill = null;
    if (ZN && pics > 0 && !P.bleed && !picOnBg && !['screen', 'orbit', 'stack'].includes(q.key) && i < n - 1) {
      const [fx0, fy0, fx1, fy1] = FIELD, st = 20;
      let s = 0, c = 0;
      for (const { r } of rectsT.filter((_, k) => k % 3 === 0)) {
        for (let y = fy0 + st / 2; y < fy1; y += st) for (let x = fx0 + st / 2; x < fx1; x += st) { c++; if (r.some((a) => x >= a[0] && x <= a[2] && y >= a[1] && y <= a[3])) s++; }
      }
      fill = c ? +(s / c).toFixed(3) : null;
    }
    const panW = win[2] - win[0];
    const panFact = { px: +panPx.toFixed(0), card: +cardPx.toFixed(0), on: panPx >= 0.05 * panW || cardPx >= 30 };
    facts.push({
      v3: true, why: q.why ?? null, whyP: why, word: q.word ?? null, cutLayer: !!P.cut, pan: panFact, edge, zmin: Number.isFinite(zmin) ? zmin : null, vis: vis.map((v) => ({ ...v, t: +(q.at + v.dt).toFixed(3) })),
      fill, live0, i, key: q.key, at: q.at, dur: q.dur, end: q.at + q.dur, tin: P.tin, tout: P.tout, tod: !!q.tod, layers, static: staticCenter,
      pics, framed: pics === 0 || (!P.bleed && !picOnBg && P.frame.mat >= MAT), bleed: P.bleed && pics > 0, picOnBg, moves, inner, openFull,
      src: q.src ?? null, src2: q.src2 ?? null, prop: propFact, propWhy,
      // R28 (пункт 5): что читать на экране — текст плана (у type — набираемое) и фишка; слово-акцент задерживает план
      read: { words: readWords(q.text ?? '') + readWords(q.chip ?? '') + (q.key === 'type' ? readWords(q.typed ?? '') : 0), accent: !!txt && accentsOf(q.text) > 0 },
      screenCam: q.key === 'screen' && pan + zoomRange > 0.02,
      text: txt ? { from: q.at + firstWord, to: q.at + q.dur, box: txt.box, accents: accentsOf(q.text) } : (q.key === 'type' || q.key === 'count') ? { from: q.at + 0.12, to: q.at + q.dur, box: q.field ?? q.box_year ?? [123, 820, 827, 1180], accents: q.key === 'count' ? 1 : 0 } : null,
    });
    plans.push(P);
  });
  // окно видимости: план живёт, пока следующий не закончил вход (шторка, сдвиг) — без растворения
  plans.forEach((P, k) => {
    const nx = plans[k + 1];
    P.vis = nx ? +(nx.at + (nx.tin.type === 'cut' ? 0 : nx.tin.dur) + 0.001).toFixed(4) : total + 1;
  });
  const backdrop = LIVE ? { parts: planBackdrop(S, raw, raw.map((_, k) => plans.find((P) => P.i === k)), ctx, errors), props, release: releaseNum(S), words: (ctx.words ?? []).length } : null;
  return { plans, events, facts, zoneItems, zoneCards, errors, total, bgs, backdrop, props };
};
