// Монтажёр, шаг 2: общие числа и геометрия грамматики — одни и те же для сцен (scenes.tsx), листа (preview.mjs) и гейтов (board_check.mjs).
export const TYPES = ['map', 'timeline', 'photo', 'document', 'final', 'number', 'wasis', 'detail', 'scheme', 'type', 'grid'];   // шаг 3: +6 типов (scenes3.tsx)
// первое событие сцены, с от её начала (архитектура §3 п. 4: каждая сцена начинается с события ≤ 0,3 с)
export const FIRST_EVENT = { map: 0.0, timeline: 0.0, photo: 0.0, document: 0.0, final: 0.0, number: 0.0, wasis: 0.0, detail: 0.0, scheme: 0.0, type: 0.0, grid: 0.0 };
export const PHOTO_TYPES = ['photo', 'wasis', 'detail', 'grid'];   // сцены с фото: подпись автора и лицензия обязательны (G6)
export const DRAWN_SCHEMES = ['map', 'timeline', 'document', 'scheme', 'number'];   // рисованная схема (G13)
export const PHOTO_WIN = [96, 290, 984, 1450];   // окно фото на кадре (поля TikTok + строка автора)

/** Вписать фото (iw×ih) целиком в окно win; вернуть рамку на кадре и масштаб. */
export const fitContain = (iw, ih, win) => {
  const s = Math.min((win[2] - win[0]) / iw, (win[3] - win[1]) / ih);
  const w = iw * s, h = ih * s;
  const x = (win[0] + win[2]) / 2 - w / 2, y = (win[1] + win[3]) / 2 - h / 2;
  return { x, y, w, h, s };
};
/** Наибольший наезд к точке c, при котором рамка keep (предмет фото, px кадра) остаётся целиком в окне view. */
export const safeZoom = (keep, c, view, want) => {
  let z = want;
  for (let i = 0; i < 40; i++) {
    const m = (x, y) => [c[0] + (x - c[0]) * z, c[1] + (y - c[1]) * z];
    const a = m(keep[0], keep[1]), b = m(keep[2], keep[3]);
    if (a[0] >= view[0] - 0.5 && a[1] >= view[1] - 0.5 && b[0] <= view[2] + 0.5 && b[1] <= view[3] + 0.5) return z;
    z = 1 + (z - 1) * 0.85;
  }
  return 1;
};
/** Геометрия сцены photo: фото на кадре, предмет и деталь в px кадра, допустимый наезд. */
export const photoGeom = (p) => {
  const f = fitContain(p.iw, p.ih, PHOTO_WIN);
  const toF = (b) => [f.x + b[0] * f.s, f.y + b[1] * f.s, f.x + b[2] * f.s, f.y + b[3] * f.s];
  const subj = toF(p.subject), det = toF(p.detail);
  const c = [(det[0] + det[2]) / 2, (det[1] + det[3]) / 2];
  const view = [Math.max(PHOTO_WIN[0], f.x), Math.max(PHOTO_WIN[1], f.y), Math.min(PHOTO_WIN[2], f.x + f.w), Math.min(PHOTO_WIN[3], f.y + f.h)];
  const zMax = safeZoom(subj, c, view, p.zoom ?? 1.3);
  return { f, subj, det, c, view, zMax };
};

// ---------- A-РЕФ (19.12): приёмы-слои из эталонов Нарека (fx.tsx) ----------
export const FX = ['grid', 'tone', 'gobo', 'bokeh', 'select', 'ortho', 'crack', 'snap', 'jcut'];
export const JCUT_LEAD = 0.12;          // удар за 0,12 с ДО склейки (narek-1: 0,05–0,15 с перед каждым резом)
export const JCUT_DEFAULT = { file: 'content/sfx/soft_tick-1.mp3', db: -16 };   // мягкий по умолчанию; тяжёлый удар — только явно, один на ролик (С15)
export const HEAVY = /gal_accent|impact|bass_hit|soft_bloom/;
export const VACUUM = { fade: 0.15, keep: 'content/sfx/amb_room-1.mp3', keep_db: -30 };   // «тихий вакуум» перед финалом без цифровой тишины (С18)
const SAFE_BOX = { x0: 110, x1: 970, y0: 270, y1: 1440, btnY0: 820, btnX1: 840 };

/** Начало каждой сцены, с. */
export const starts = (b) => { let a = 0; return b.scenes.map((s) => { const v = a; a += s.dur; return v; }); };

/** План звука приёмов: J-cut (удар за 0,12 с до склейки) и вакуум перед финалом. Только список — сводит звук сборка (Duet B / sound_system). */
export const fxCues = (b) => {
  const st = starts(b), out = [];
  b.scenes.forEach((s, i) => {
    const j = s.fx?.jcut;
    if (i && j) {
      const o = typeof j === 'object' ? j : {};
      out.push({ kind: 'jcut', scene: s.id, at: +(st[i] - JCUT_LEAD).toFixed(3), file: o.file ?? JCUT_DEFAULT.file, db: o.db ?? JCUT_DEFAULT.db });
    }
  });
  const fi = b.scenes.findIndex((s) => s.type === 'final');
  if (fi > 0 && b.scenes.some((s) => s.fx)) out.push({ kind: 'vacuum', scene: b.scenes[fi].id, at: +(st[fi] - VACUUM.fade).toFixed(3), fade: VACUUM.fade, keep: VACUUM.keep, keep_db: VACUUM.keep_db });
  return out;
};

const inSafe = (x, y) => x >= SAFE_BOX.x0 && x <= SAFE_BOX.x1 && y >= SAFE_BOX.y0 && y <= SAFE_BOX.y1 && !(y >= SAFE_BOX.btnY0 && x > SAFE_BOX.btnX1);

/** Гейты приёмов FX1–FX9 (свои номера, чтобы не путать с G* доски и G* станка сайта). → [{lvl, g, msg}] */
export const checkFx = (b, repoHas = null) => {
  const out = [], add = (lvl, g, msg) => out.push({ lvl, g, msg });
  const sc = b.scenes ?? [];
  sc.forEach((s, i) => {
    const fx = s.fx ?? {}, at = `${s.id ?? i} (${s.type})`, p = s.p ?? {};
    for (const k of Object.keys(fx)) if (!FX.includes(k)) add('red', 'FX1', `${at}: приём «${k}» не из списка (${FX.join(', ')})`);
    if (fx.tone && !['light', 'dark'].includes(fx.tone)) add('red', 'FX1', `${at}: tone только light / dark`);
    if (fx.tone === 'dark' && (i === 0 || s.type === 'final')) add('red', 'FX2', `${at}: тёмный тон не на первой сцене и не на финале (поворот — в середине)`);
    if (fx.snap && i === 0) add('yellow', 'FX5', `${at}: рывок на первой сцене — входить не из чего`);
    if (fx.jcut && i === 0) add('red', 'FX7', `${at}: J-cut у первой сцены — склейки нет`);
    if (fx.select) {
      const [x0, y0, x1, y1] = fx.select.box ?? [];
      if (!(x1 > x0 && y1 > y0)) add('red', 'FX6', `${at}: рамка выделения пустая`);
      else if (!(inSafe(x0, y0) && inSafe(x1, y0) && inSafe(x0, y1) && inSafe(x1 > 840 && y1 > 820 ? 840 : x1, y1))) add('yellow', 'FX6', `${at}: рамка выделения выходит из безопасного кадра`);
    }
    if (fx.ortho) {
      const { from, to, label } = fx.ortho;
      if (!from || !to) add('red', 'FX6', `${at}: у Г-выноски нет from / to`);
      else {
        if (!inSafe(to[0], to[1])) add('red', 'FX6', `${at}: конец Г-выноски вне безопасного кадра`);
        if (label && (label.length > 16)) add('yellow', 'FX6', `${at}: подпись выноски длиннее 16 знаков`);
        if (label && to[0] >= from[0] && to[0] + 22 + label.length * 44 * 0.66 > SAFE_BOX.x1) add('yellow', 'FX6', `${at}: подпись выноски может уйти за край`);
      }
    }
    if (fx.crack && s.type !== 'photo') add('red', 'FX8', `${at}: трещина только по фото (снос показываем на самом здании)`);
    if (fx.crack && !(s.facts ?? []).length) add('red', 'FX8', `${at}: трещина без факта о сносе`);
    if (fx.bokeh) {
      const w = String(fx.bokeh.text ?? '');
      if (!w || w.split(/\s+/).length > 1) add('red', 'FX4', `${at}: боке — одно слово`);
    }
    if (fx.grid?.label && fx.grid.label.length > 28) add('yellow', 'FX3', `${at}: метка сетки длиннее 28 знаков`);
  });
  const dark = sc.filter((s) => s.fx?.tone === 'dark');
  if (dark.length > 1) add('red', 'FX2', `тёмных сцен ${dark.length} — смена полярности работает один раз за ролик`);
  const snaps = sc.filter((s) => s.fx?.snap).length;
  if (snaps > 2) add('red', 'FX5', `рывков ${snaps} — не больше 2 на ролик (иначе это не акцент, а дёрганье)`);
  const grids = sc.filter((s) => s.fx?.grid).length;
  if (grids && grids > Math.ceil(sc.length / 2)) add('yellow', 'FX3', `сетка на ${grids} из ${sc.length} сцен — фон станет шумом`);
  const bok = sc.filter((s) => s.fx?.bokeh).length;
  if (bok > 2) add('yellow', 'FX4', `боке на ${bok} сценах — приём заметят`);
  const cues = fxCues(b), j = cues.filter((c) => c.kind === 'jcut');
  // С14 (J-cut ≥ 2) считает звуковой план Duet B (sound/plan.mjs checkSound) — он сам ставит J-cut на склейки.
  // Здесь считаем только доску без плана B (sound: "none"), чтобы одно правило не проверялось дважды по-разному.
  if (b.sound === 'none' && sc.some((s) => s.fx) && j.length < 2) add('yellow', 'FX7', `J-cut ${j.length} — закон студии С14 просит ≥ 2`);
  const heavy = j.filter((c) => HEAVY.test(c.file));
  if (heavy.length > 1) add('yellow', 'FX7', `тяжёлых ударов J-cut ${heavy.length} — один, на главном повороте (С15)`);
  if (repoHas) {
    const miss = [...new Set(cues.map((c) => c.file ?? c.keep).filter((f) => f && !repoHas(f)))];
    if (miss.length) add('yellow', 'FX9', `звуков нет в репозитории (они в паке звуков на Маке): ${miss.join(', ')}`);
  }
  return out;
};
