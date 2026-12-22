// Крючок 3 «Перелёт»: такты камеры и событий + звук. Голос, паузы и шкала слов — общие (hooktime.mjs, VO_KEEP не меняется).
// Удар 1 — на «արգելեցին» (начало по звуку 1,11 с, ударный слог 1,12–1,18) → штамп в Москве бьёт на 1,13 с.
import { B, DUR, FPS } from './hooktime.mjs';
export { B, DUR, FPS };

export const T3 = {
  approach0: -0.2,  // камера уже летит в кадре 0 (спуск на Москву начат за 0,2 с до него)
  landM: 0.85,      // Москва: камера встала
  posterM: 0.22,    // афиша поднимается с карты (0,5 с)
  stampM: 1.13,     // удар штампа «ԱՐԳԵԼԵՑԻՆ» — слово «արգելեցին»
  plateM: B.moscow, // плашка «Մոսկվա» на «…Մոսկվայում»
  fly1: 2.20, land1: 3.10,           // перелёт Москва → Петербург (после «Մոսկվայում», 2,40 — голос стих)
  posterP: 2.72,
  stampP: 3.36,     // удар 2 — внутри «Արգելեցին…» (2,84–3,57)
  plateP: B.peter,  // «Պետերբուրգ»
  fly2: 4.62, land2: 5.95,           // срыв на юг, пролёт над Кавказом, посадка у излучины Раздана («Իսկ» 4,93 — в полёте)
  posterY: 5.55,
  plateY: 5.70,     // «Երևան» — конец «Երևանում» (5,76)
  night0: 5.80, night1: B.played,    // темнеет до слова
  light: B.played - 0.06,            // тёплый свет — «խաղացին» (6,26)
  word: B.played + 0.06,             // «ԽԱՂԱՑԻՆ» на афише
};

// Звук: те же правила, что у крючков 1–2 (db — пик к 0 dBFS после выравнивания; lp — срез верха; at ≥ 0)
export function cues3() {
  const T = T3;
  const stamp = (at, k) => [
    { at: at - 0.30, file: 'whoosh_thin', db: -31, lp: 5000 },
    { at: at - 0.02, file: 'stamp_1', db: -15 + k, lp: 1600 - 200 * k, rate: k ? 0.94 : undefined },
    { at: at - 0.01, file: 'heart_thump-1', db: -16 + k, lp: 900 - 100 * k, rate: k ? 0.92 : undefined },
  ];
  return [
    { at: 0.0, file: 'amb_still-1', db: -29, len: B.played + 0.2, fadeIn: 0.08, fadeOut: 0.5, bed: true },
    { at: 0.0, file: 'air_move-1', db: -24, lp: 6000 },                 // спуск на Москву
    { at: 0.05, file: 'pencil_line-1', db: -27 },                       // улицы рисуются
    { at: T.posterM + 0.05, file: 'paper_card-1', db: -23, lp: 7000 },  // афиша встаёт
    ...stamp(T.stampM, 0),
    { at: T.plateM, file: 'soft_tap-1', db: -26 },                      // «Մոսկվա»
    { at: T.fly1 - 0.05, file: 'air_move-1', db: -19, lp: 7000 },       // перелёт 1
    { at: T.fly1 + 0.10, file: 'pencil_line-1', db: -24 },              // линия пути рисуется
    { at: T.posterP + 0.05, file: 'paper_card-1', db: -24, lp: 7000 },
    ...stamp(T.stampP, 1),
    { at: T.plateP, file: 'soft_tap-1', db: -26 },                      // «Պետերբուրգ»
    { at: T.fly2 - 0.05, file: 'air_move-1', db: -17, lp: 7000 },       // срыв на юг
    { at: T.fly2 + 0.35, file: 'whoosh_simple', db: -26, lp: 5000 },    // пролёт над Кавказом
    { at: T.fly2 + 0.10, file: 'pencil_line-1', db: -24 },
    { at: T.posterY + 0.05, file: 'paper_card-1', db: -24, lp: 7000 },
    { at: T.plateY, file: 'soft_tap-1', db: -26 },                      // «Երևան»
    { at: T.night0, file: 'soft_settle-1', db: -24 },                   // темнеет
    { at: T.light - 0.01, file: 'light_click-1', db: -18, lp: 4000 },   // свет
    { at: T.light + 0.04, file: 'soft_bloom-1', db: -17 },
    { at: B.played, file: 'amb_hall-1', db: -27, len: DUR - B.played, fadeIn: 0.35, fadeOut: 0.25, bed: true },
    { at: T.word + 0.12, file: 'gal_label-2', db: -21 },                // «ԽԱՂԱՑԻՆ»
  ];
}
