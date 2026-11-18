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
export const W = 1080, H = 1920;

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
// 18.11 отзыв Нарека: «картинка без рамки на фоне при зуме и прокрутке — ужасно». Любая картинка (фото, рисунок, запись)
// лежит в паспарту MAT px светлой бумаги со скруглением и мягкой тенью — в покое, в зуме и в прокрутке; зум — ВНУТРИ рамки.
// Под обрез (box "bleed") и картинка фоном у slam / gather — запрещены (проверка R16).
export const MAT = 16, MAT_RADIUS = 22;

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
};
export const KEY_NAMES = Object.keys(KEYS);
const TIN = { iris: 0.4, slide: 0.3, zoomin: 0.25, fade: 0.2, wipe: 0.3, cut: 0 };
const TOUT = { squash: 0.12, zoom: 0.3, slide: 0.15, cut: 0 };

// звуки: тихие (−22…−28 dB), один глухой акцент; тип = начало имени файла в content/sfx/
const G = { whoosh: -24, pop: -23, click: -25, tick: -25, key: -28, stamp: -14 };

const words = (text) => String(text ?? '').split(/\s+/).filter(Boolean);
const accentsOf = (text) => (String(text ?? '').match(/\*[^*]+\*/g) ?? []).length;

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
    const box = q.box === 'bleed' ? BLEED : Array.isArray(q.box) ? q.box : (K.box ?? FRAME);
    P.box = box;
    P.bleed = box[0] <= 0 && box[2] >= W && box[1] <= 0 && box[3] >= H;
    // рамка и тень (R16): у каждой картинки плана — паспарту и мягкая тень; "mat" можно сделать шире, но не убрать
    const pics = ['src', 'src2', 'cut', 'isrc'].filter((f) => P[f]).length + (P.srcs?.length ?? 0);
    const picOnBg = (q.key === 'slam' || q.key === 'gather') && !!P.src;   // размытая картинка фоном — без рамки
    P.frame = { mat: Math.max(MAT, +(q.mat ?? MAT)), radius: MAT_RADIUS };
    // смены картинки ВНУТРИ плана (полосы, карточки стопки, годы счётчика) — не чаще раза в 0,6 с по умолчанию (R17, 18.11)
    const innerStep = +(q.step ?? q.per ?? 0.6);
    if (q.key === 'panels' || q.key === 'stack') P.p.step = innerStep;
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
    if (!cam) { const s = i % 2 ? -1 : 1; cam = [[0, 0.5 - 0.1 * s, 0.47, 1.1], [q.dur, 0.5 + 0.1 * s, 0.53, 1.2, 'lin']]; }   // это НЕ «движение плана» для R5
    P.cam = cam;
    // переходы
    const tr = (v, def, table) => {
      const o = typeof v === 'string' ? { type: v } : { ...(v ?? {}) };
      o.type = o.type ?? def;
      o.dur = o.dur ?? table[o.type] ?? 0;
      if (o.at) { o.cx = o.at[0]; o.cy = o.at[1]; }
      return o;
    };
    P.tin = tr(q.in, i === 0 && K.tin === 'slide' ? 'cut' : K.tin, TIN);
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
    const laneDef = q.key === 'slam' || q.key === 'gather' ? accWord : q.key === 'count' ? String((q.years ?? []).slice(-1)[0] ?? '') : '';
    const laneWord = q.lane === false ? '' : typeof q.lane === 'string' ? q.lane : laneDef;
    if (laneWord) P.lane = { word: laneWord, y: q.lane_y ?? (q.key === 'count' ? 1330 : 1250), size: q.lane_size ?? 340, speed: q.lane_speed ?? 330, o: q.lane_o ?? 0.13, dir: i % 2 ? 1 : -1 };
    if (q.key === 'type') zoneItems.push({ kind: 'caption', id: `${P.id}-field`, at: q.at, text: q.typed, box: q.field ?? [150, 860, 930, 1000] });
    if (q.key === 'count') zoneItems.push({ kind: 'caption', id: `${P.id}-year`, at: q.at, text: String(q.years), box: q.box_year ?? [123, 820, 827, 1180] });
    if (q.key === 'count' && q.box_year) P.p.box = q.box_year;
    // декор
    const framed = !P.bleed && (P.src || P.srcs || P.cut);
    P.decor = {
      corners: q.corners === false || !framed || q.key === 'stack' || q.key === 'screen' ? undefined : [box[0] - 24, box[1] - 24, box[2] + 24, box[3] + 24],
      label: q.label, num: q.num,
      particles: q.particles ?? (!P.bleed),
    };
    if (q.label) zoneItems.push({ kind: 'caption', id: `${P.id}-label`, at: q.at, text: q.label, box: [150, 300, 150 + String(q.label).length * 32 + 40, 345] });
    // чёткость: источник растянут сильнее ×1,15 там, где картинка СТОИТ (на пролёте мыло не видно, §4 push)
    const holdZ = Math.max(...cam.filter((k, j) => !(q.key === 'push' && (q.dir ?? 'out') === 'out' && j === 0)).map((k) => +k[3]));
    for (const [f, I] of [['src', P.src], ['src2', P.src2]]) if (I && I.w && !(f === 'src' && (q.key === 'slam' || q.key === 'gather'))) {   // фон slam / gather размыт — мыло не видно
      const bw = box[2] - box[0], bh = box[3] - box[1];
      const up = Math.max(bw / I.w, bh / I.h) * holdZ;
      if (up > 1.15) ctx.warn(`${name}: ${f} ${I.w}×${I.h} растянут ×${up.toFixed(2)} — мыло (картинку меньше, приближение слабее или источник крупнее)`);
    }

    // ---------- звуки плана (секунды плана) ----------
    const ev = [];
    const at = (dt, type, what, gain) => ev.push({ dt, type, what, gain });
    switch (q.key) {
      case 'slam': at(0, 'whoosh_thin', 'удар слова', G.whoosh); if (txt) { const a = txt.words.find((w) => w.acc); if (a && a.at > 0.15) at(a.at, 'pop_soft', `слово «${a.s}»`, G.pop - 2); } break;
      case 'gather': at(0, 'whoosh_simple', 'слова слетаются', G.whoosh); at(0.32, 'pop_soft', 'строка собралась', G.pop - 3); break;
      case 'ticker': at(0, 'whoosh_page', 'лента слова', G.whoosh); break;
      case 'cutout': at(0, 'pop_drop', 'окно', G.pop); at(0.3, 'pop_soft', 'вырезка встала', G.pop - 3); break;
      case 'iris': at(0, 'pop_drop', 'круговая шторка', G.pop); break;
      case 'push': at((q.dir ?? 'out') === 'in' ? 0 : 0, 'whoosh_thin', 'пролёт', G.whoosh); if ((q.dir ?? 'out') === 'in') at(q.dur - P.tout.dur, 'whoosh_thin', 'влёт в деталь', G.whoosh); break;
      case 'match': at(0, 'whoosh_simple', 'превращение', G.whoosh); break;
      case 'panels': (q.srcs ?? []).forEach((_, k) => at(k * innerStep, 'click_tap', `полоса ${k + 1}`, G.click)); break;
      case 'stack': (q.srcs ?? []).slice(0, 4).forEach((_, k) => at(k * innerStep, k % 2 ? 'click_tap' : 'pop_drop', `карточка ${k + 1}`, k % 2 ? G.click : G.pop)); break;
      case 'tilt3d': at(0, 'whoosh_page', 'плоскость', G.whoosh); break;
      case 'screen': at(0, 'whoosh_page', 'сайт', G.whoosh); if (q.tap) at(q.tap[0], 'click_tap', 'тап', G.click + 4); break;
      case 'type': { const s = String(q.typed ?? ''), per = q.per ?? 0.05, t0 = q.type_at ?? 0.12; at(0, 'pop_soft', 'поле', G.pop - 2); for (let k = 1; k < s.length; k += 3) at(t0 + k * per, 'key_1', `буква ${k + 1}`, G.key); at(t0 + s.length * per + 0.12, 'key_enter', 'нажатие', G.key + 2); break; }
      case 'inline': at(0, 'whoosh_thin', 'фраза', G.whoosh); { const w = txt?.words.find((x) => x.img); if (w) at(w.at, 'pop_drop', 'картинка в строке', G.pop); } break;
      case 'count': { const ys = q.years ?? []; at(0, 'tick', 'год', G.tick); for (let k = 1; k < ys.length; k++) at((q.count_at ?? 0.05) + k * innerStep, 'tick', `год ${ys[k]}`, G.tick); break; }
      case 'split': at(0, 'click_tap', 'разрез', G.click); at((q.split_at ?? 0.15) + 0.3, 'tick', 'части разъехались', G.tick); break;
      case 'compare': at(0, 'tick', 'шторка: старт', G.tick); at((q.wipe_at ?? 0.1) + (q.wipe ?? 0.6), 'tick', 'шторка: финиш', G.tick); break;
      case 'loupe': at(0, 'whoosh_page', 'рисунок', G.whoosh); at(q.loupe_at ?? 0.12, 'pop_drop', 'лупа', G.pop); break;
      case 'orbit': (q.srcs ?? []).slice(0, 6).forEach((_, k) => k % 2 === 0 && at(k * 0.09, 'pop_soft', `кружок ${k + 1}`, G.pop - 2)); break;
    }
    const list = q.sfx === 'none' ? [] : Array.isArray(q.sfx) ? q.sfx.map((e) => ({ dt: e.at ?? 0, type: e.type, what: e.what ?? `звук ${e.type}`, gain: e.gain ?? -24 })) : ev;
    for (const e of list) if (e.dt < q.dur + 1e-6) events.push({ t: +(q.at + e.dt).toFixed(3), type: e.type, what: `${name}: ${e.what}`, gain_db: e.gain, plan: i + 1 });
    if (q.accent) events.push({ t: +(q.at + (q.accent_at ?? 0)).toFixed(3), type: 'stamp_1', what: `${name}: глухой акцент`, gain_db: G.stamp, plan: i + 1, accent: true });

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
    // R17: быстрых движений камеры внутри плана (отрезок ключей не «lin», зум ≥ 5 % или сдвиг ≥ 0,05) — одно
    let moves = 0;
    for (let j = 1; j < cam.length; j++) {
      const a = cam[j - 1], b = cam[j];
      const big = Math.abs(+b[3] / +a[3] - 1) >= 0.05 || Math.abs(+b[1] - +a[1]) >= 0.05 || Math.abs(+b[2] - +a[2]) >= 0.05;
      if (big && b[4] !== 'lin') moves++;
    }
    // смены картинки внутри плана (секунды плана): полосы, карточки, годы, превращение, окно
    const nIn = q.key === 'panels' ? (q.srcs?.length ?? 0) : q.key === 'stack' ? Math.min(4, q.srcs?.length ?? 0) : q.key === 'count' ? (q.years?.length ?? 0) : 0;
    const inner = Array.from({ length: Math.max(0, nIn - 1) }, (_, k) => +((k + 1) * innerStep).toFixed(3));
    if (q.key === 'match') inner.push(+(q.match_dur ?? 0.5).toFixed(3));
    facts.push({
      i, key: q.key, at: q.at, dur: q.dur, end: q.at + q.dur, tin: P.tin, tout: P.tout, tod: !!q.tod, layers, static: staticCenter,
      pics, framed: pics === 0 || (!P.bleed && !picOnBg && P.frame.mat >= MAT), bleed: P.bleed && pics > 0, picOnBg, moves, inner,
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
  return { plans, events, facts, zoneItems, zoneCards, errors, total };
};
