// Монтажёр шаг 3 (Duet A, 19.12): гейты новых типов сцен и переходов — G17–G24 (временные номера до общей книги Duet B).
//   G17 фото-время: photo + detail + grid целиком, wasis — до конца стирания; > 30 % ролика — жёлтый (G3 считает только photo)
//   G18 апскейл ≤ ×2 (вставка detail, карточки grid, фото wasis)   G19 number: число из фактов сцены
//   G20 scheme: 2–3 блока, текст ≤ 22 знаков   G21 type: 1–3 строки, ≤ 1 акцент, строка ≤ 16 знаков
//   G22 grid: 3–4 карточки, pick в списке, подпись ≤ 18 знаков   G23 wasis: подписи было/стало, предмет в фото
//   G24 переходы: план по парам — кроме реза один вид, ≤ 0,8 с; у ink есть линии выхода и входа (иначе молча станет резом)
import { PHOTO_TYPES } from './grammar.mjs';
import { planCuts, evAt, EV } from './timing.mjs';

/** Времена событий сцены с учётом if: и scene.at (как их озвучит sound/plan.mjs). */
export const sceneTimes = (s) => {
  const p = s.p ?? {}, out = [];
  for (const [name, at, , ...opt] of EV.schedule[s.type] ?? []) {
    const c = opt.find((o) => o.startsWith('if:'));
    if (c && !p[c.slice(3)]) continue;
    if (typeof at === 'number') out.push([name, evAt(s.type, name, at, s.at)]);
  }
  for (const [k, v] of Object.entries(s.at ?? {})) if (!out.some((x) => x[0] === k)) out.push([k, v]);
  return out;
};

export const PHOTO_SHARE_MAX = 0.30;
export const UPSCALE_MAX = 2.0;
const fitS = (iw, ih, win) => Math.min((win[2] - win[0]) / iw, (win[3] - win[1]) / ih);

export const checkStep3 = (b, facts = null) => {
  const out = [], add = (lvl, g, msg) => out.push({ lvl, g, msg });
  const sc = b.scenes ?? [];
  const total = sc.reduce((a, s) => a + s.dur, 0) || 1;
  const fnums = new Map();
  for (const f of facts?.facts ?? []) fnums.set(f.id, [...(f.numbers ?? []), ...(f.years ?? []).map((y) => parseInt(y, 10)).filter((x) => !isNaN(x))]);
  let photoT = 0;
  sc.forEach((s, i) => {
    const at = `${s.id ?? i} (${s.type})`, p = s.p ?? {};
    if (['photo', 'detail', 'grid'].includes(s.type)) photoT += s.dur;
    if (s.type === 'wasis') photoT += Math.min(s.dur, evAt('wasis', 'wipe', 0.8, s.at) + 0.5);
    if (s.type === 'detail') {
      const up = 580 / Math.max(p.detail[2] - p.detail[0], p.detail[3] - p.detail[1]);
      if (up > UPSCALE_MAX + 1e-9) add('red', 'G18', `${at}: вставка тянет фото ×${up.toFixed(2)} > ×2`);
    }
    if (s.type === 'grid') {
      const n = (p.cells ?? []).length;
      if (n < 3 || n > 4) add('red', 'G22', `${at}: карточек ${n} (нужно 3–4)`);
      if (!(p.pick >= 0 && p.pick < n)) add('red', 'G22', `${at}: pick вне списка`);
      if ((p.label ?? '').length > 18) add('yellow', 'G22', `${at}: подпись длиннее 18 знаков`);
      for (const c of p.cells ?? []) { const up = Math.max(400 / c.iw, 430 / c.ih); if (up > UPSCALE_MAX) add('red', 'G18', `${at}: карточка ${c.src} тянется ×${up.toFixed(2)}`); }
    }
    if (s.type === 'wasis') {
      if (!p.wasLabel || !p.isLabel) add('red', 'G23', `${at}: нет подписи «было» или «стало»`);
      const [x0, y0, x1, y1] = p.subject ?? [];
      if (!(x0 >= 0 && y0 >= 0 && x1 <= p.iw && y1 <= p.ih && x1 > x0)) add('red', 'G23', `${at}: предмет вне фото`);
      if (fitS(p.iw, p.ih, [110, 330, 970, 1330]) > UPSCALE_MAX) add('red', 'G18', `${at}: фото тянется ×${fitS(p.iw, p.ih, [110, 330, 970, 1330]).toFixed(2)}`);
    }
    if (s.type === 'number') {
      const own = new Set((s.facts ?? []).flatMap((id) => fnums.get(id) ?? []));
      if (facts && !own.has(p.value)) add('red', 'G19', `${at}: число ${p.value} не из фактов сцены`);
      if (!p.unit) add('red', 'G19', `${at}: у числа нет единицы`);
    }
    if (s.type === 'scheme') {
      const n = (p.nodes ?? []).length;
      if (n < 2 || n > 3) add('red', 'G20', `${at}: блоков ${n} (нужно 2–3)`);
      for (const nd of p.nodes ?? []) if (nd.text.length > 22) add('yellow', 'G20', `${at}: блок «${nd.text}» длиннее 22 знаков`);
      if (!!p.third !== (n === 3)) add('red', 'G20', `${at}: флаг third не совпадает с числом блоков (звук третьего блока)`);
      if (!!p.cross !== (p.nodes ?? []).some((x) => x.cross)) add('red', 'G20', `${at}: флаг cross не совпадает с блоками`);
    }
    if (s.type === 'type') {
      const w = p.words ?? [];
      if (w.length < 1 || w.length > 3) add('red', 'G21', `${at}: строк ${w.length} (нужно 1–3)`);
      if (w.filter((x) => x.accent).length > 1) add('red', 'G21', `${at}: акцентов больше одного`);
      for (const x of w) if (x.w.length > 16) add('yellow', 'G21', `${at}: строка «${x.w}» длиннее 16 знаков`);
      if (!!p.w2 !== (w.length >= 2) || !!p.w3 !== (w.length >= 3) || !!p.accent !== w.some((x) => x.accent)) add('red', 'G21', `${at}: флаги w2/w3/accent не совпадают со строками (звук)`);
    }
    for (const [k, v] of Object.entries(s.at ?? {})) if (!(v >= 0 && v < s.dur)) add('red', 'G24', `${at}: событие ${k} в ${v} с вне сцены`);
    const first = Math.min(...sceneTimes(s).map((x) => x[1]));
    if (first > 0.3 + 1e-9) add('red', 'G24', `${at}: первое событие в ${first.toFixed(2)} с > 0,3 с (П: событие в начале сцены)`);
  });
  if (photoT / total > PHOTO_SHARE_MAX + 1e-9) add('yellow', 'G17', `фото-время ${(photoT / total * 100).toFixed(0)} % > ${PHOTO_SHARE_MAX * 100} %`);
  const plan = planCuts(b);
  const kinds = new Set(plan.filter((x) => x.kind !== 'cut').map((x) => x.kind));
  if (kinds.size > 1) add('red', 'G24', `кроме реза ${kinds.size} вида перехода`);
  for (const x of plan) if (x.dur > 0.8 + 1e-9) add('red', 'G24', `${x.from}→${x.to}: переход ${x.dur} с > 0,8 с`);
  return out;
};
export { PHOTO_TYPES };
