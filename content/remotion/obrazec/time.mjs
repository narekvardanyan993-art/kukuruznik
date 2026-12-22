// Крючок 5 «По образцу» (ролик «Крепость», фразы 1–3 голоса krepost-v1): такты планов и событий + звук. Общий для кадра и сборки.
// Устройство взято у образца Нарека №2 (report/refs/narek-2.md): 4 плана, свет → свет → тьма → свет, удар баса на фиксации предмета,
// J-cut щелчок за ~0,12 с до склейки, вход слайдом вверх-влево, вход наклоном (whip-tilt), два предмета с боков + Г-выноски + пилюля.
// Голос, паузы и шкала слов — из ../karta/hook/hooktime.mjs (читаем, не правим).
// @ts-ignore
import { B, DUR, FPS, W, H, WIN, VO_KEEP, VO_FILE } from '../karta/hook/hooktime.mjs';
export { B, DUR, FPS, W, H, WIN, VO_KEEP, VO_FILE };

// Слова на шкале крючка (с): «Այս պիեսն…» 0,05 · «արգելեցին» 1,11 · «Մոսկվայում» 1,57–2,40 · «Արգելեցին» 2,84–3,57 ·
// «Պետերբուրգում» 4,05–4,75 · «Իսկ» 4,93 · «Երևանում» 5,11–5,76 · «խաղացին» 6,26–7,23 · конец 7,6.
export const T = {
  // план 1 «Рукопись» (0 – 2,63): лист влетает с кадра 0, пилюля «Մոսկվա», заголовок по слову, штамп из угла бьёт на «արգելեցին»
  sheetIn: 0.0, pillM: 0.06, headM: 0.10,
  stampUp: 0.74, hitM: 1.13, stampOut: 1.36,
  // склейка 1: слайд вверх-влево 8 кадров (как у образца 4 кадра при 30 к/с)
  c1: 2.50, c1e: 2.633,
  // план 2 «Афиша на красном» (2,5 – 4,84): фиксация с ударом, штамп ниже и тяжелее, на «Պետերբուրգում» пилюля и большое слово спереди
  fixP: 2.633, stampInP: 3.02, hitP: 3.36, stampOutP: 3.56, pillP: B.peter, bigWord: B.peter - 0.06,
  // склейка 2: смена полярности, фонарь рампы влетает наклоном 35° → 0
  c2: 4.84, tiltE: 5.02,
  spark: B.isk, isk: B.isk, flame: B.yerevan, yWord: B.yerevan + 0.02, caption: 5.42,
  // склейка 3: занавес сходится с боков поверх тьмы, на «խաղացին» раскрывается
  shut0: 6.04, c3: 6.18, open0: 6.24, open1: 6.80, light: B.played - 0.02, pill4: 6.36, call1: 6.62, call2: 6.86,
};

// Звук: db — пик к 0 dBFS после выравнивания файла; lp — срез верха; at ≥ 0. Удары глухие (низ от сердца, верх срезан).
export function cues() {
  const bass = (at, db = -15, rate) => ({ at: at - 0.01, file: 'heart_thump-1', db, lp: 800, rate });
  const stamp = (at, k) => [
    { at: at - 0.30, file: 'whoosh_thin', db: -31, lp: 5000 },
    { at: at - 0.02, file: 'stamp_1', db: -15 + k, lp: 1600 - 250 * k, rate: k ? 0.92 : undefined },
    { at: at - 0.01, file: 'box_thud-1', db: -16 + k, lp: 1600 - 250 * k, rate: k ? 0.9 : undefined },
    bass(at, -16 + k, k ? 0.9 : undefined),
  ];
  return [
    { at: 0.0, file: 'amb_still-1', db: -31, len: T.c3, fadeIn: 0.05, fadeOut: 0.3, bed: true },
    // план 1: макет собрался — бас + щелчок + картон
    bass(0.0, -15),
    { at: 0.0, file: 'soft_plate-1', db: -27, lp: 6000 },
    { at: 0.02, file: 'paper_card-1', db: -23, lp: 7000 },
    { at: T.pillM + 0.04, file: 'soft_tap-1', db: -27 },
    { at: 0.30, file: 'pen_stroke-1', db: -31, len: 0.6, fadeOut: 0.15 },
    { at: T.stampUp, file: 'air_move-1', db: -31, lp: 5000, len: 0.35, fadeOut: 0.1 },
    ...stamp(T.hitM, 0),
    { at: T.hitM + 0.10, file: 'print_dot-1', db: -30 },                 // точка «Մոսկվա» в индексе краснеет
    { at: T.stampOut, file: 'air_move-1', db: -30, lp: 4500, len: 0.4, fadeOut: 0.12 },
    // склейка 1: J-cut щелчок до стыка + слайд
    { at: T.c1 - 0.10, file: 'click_tap', db: -28 },
    { at: T.c1 - 0.04, file: 'whoosh_page', db: -25, lp: 7000 },
    // план 2: фиксация афиши — тяжёлый бас
    bass(T.fixP, -13),
    { at: T.fixP, file: 'paper_card-1', db: -23, lp: 6500, rate: 0.95 },
    ...stamp(T.hitP, 1),
    { at: T.hitP + 0.10, file: 'print_dot-1', db: -30, rate: 0.95 },
    { at: T.stampOutP, file: 'air_move-1', db: -30, lp: 4500, len: 0.4, fadeOut: 0.12 },
    { at: T.bigWord, file: 'whoosh_simple', db: -28, lp: 5000 },          // большое слово проезжает спереди
    { at: T.pillP + 0.04, file: 'soft_tap-1', db: -26 },
    // склейка 2: J-cut + смена полярности, фонарь влетает наклоном — бас + высокий транзиент
    { at: T.c2 - 0.12, file: 'click_tap', db: -27 },
    bass(T.c2 + 0.02, -15),
    { at: T.c2, file: 'whoosh_thin', db: -27, lp: 9000 },
    { at: T.spark, file: 'light_click-1', db: -25, lp: 4000 },          // искра на «Իսկ»
    { at: T.isk + 0.06, file: 'tick_1', db: -31 },                      // цифры «1827» перебором
    { at: T.isk + 0.14, file: 'tick_2', db: -32 },
    { at: T.flame - 0.01, file: 'light_click-1', db: -22, lp: 5000, rate: 0.9 }, // фитиль занялся
    bass(T.yWord + 0.06, -17, 0.95),                                     // второй бас — «ԵՐԵՎԱՆՈՒՄ» встаёт
    { at: T.caption, file: 'soft_tick-1', db: -31 },
    // склейка 3: занавес сходится (J-cut — глухой стык половин до смены)
    { at: T.shut0 - 0.02, file: 'curtain_drop-1', db: -24, lp: 3200, len: 0.3, fadeOut: 0.1 },
    bass(T.c3 - 0.03, -17, 0.92),
    // план 4: «խաղացին» — занавес раскрывается, тёплый свет, самый сильный бас
    { at: T.open0 - 0.02, file: 'curtain_rise-1', db: -21, lp: 3600, len: 0.75, fadeOut: 0.25 },
    bass(T.light + 0.01, -13),
    { at: T.light, file: 'soft_bloom-1', db: -17 },
    { at: T.light, file: 'amb_hall-1', db: -27, len: DUR - T.light, fadeIn: 0.35, fadeOut: 0.25, bed: true },
    { at: T.pill4 + 0.06, file: 'gal_label-2', db: -22 },
    { at: T.call1, file: 'pen_dot-1', db: -29 },
    { at: T.call2, file: 'pen_dot-1', db: -29, rate: 0.94 },
  ];
}
