// Крючок 4 «Три театра» (ролик «Крепость», фразы 1–3 голоса krepost-v1): такты событий и звук. Общий для кадра и сборки.
// Голос, паузы и шкала слов — из крючков karta/hook (hooktime.mjs читаем, не правим).
// @ts-ignore
import { B, DUR, FPS, W, H, WIN, VO_KEEP, VO_FILE } from '../karta/hook/hooktime.mjs';
export { B, DUR, FPS, W, H, WIN, VO_KEEP, VO_FILE };

// Шкала крючка (с). Слова: «արգելեցին» 1,11 · «Մոսկվայում» 1,57–2,40 · «Արգելեցին» 2,84–3,57 · «Պետերբուրգում» 4,05–4,75 ·
// «Իսկ» 4,93 · «Երևանում» 5,11–5,76 · «խաղացին» 6,26–7,23.
export const T = {
  // Москва: занавес уже ползёт вверх в кадре 0
  mRise0: -0.35, mRise1: 1.02, mOpen: 0.34,         // до 34 % высоты
  mStampIn: 0.62, mHit: 1.13,                        // удар — «արգելեցին»
  mFall0: 1.20, mFall1: 1.46,                        // занавес рухнул
  mBulbs: [1.52, 1.68, 1.84, 2.00, 2.16, 2.34],      // гаснут по одной слева направо, на «Մոսկվայում»
  // фокус и свет переходят на Петербург
  focusMP0: 2.30, focusMP1: 2.70,
  // Петербург: открылся больше и дольше
  pRise0: 2.40, pRise1: 3.26, pOpen: 0.56,
  pStampIn: 2.92, pHit: 3.36,                        // удар — внутри «Արգելեցին»
  pHang: 3.50, pFall1: 3.80, pFall2: 3.98,           // занавес зацепился и рухнул вторым рывком
  pBulbsPop: 3.40,                                   // три лампы лопнули сразу
  pFlick0: 3.55, pFlick1: 4.42,                      // последние мигают и гаснут
  // темнота и переезд к Еревану
  dark0: 4.30, dark1: 4.80,
  move0: 4.42, move1: 5.20,
  // Ереван
  yBlink1: 4.93, yBlink2: 5.11,                      // «Իսկ», «Երևանում»
  yBulbs0: 5.30, yBulbs1: 5.62,
  yShadow0: 5.28, yShadow1: 5.62, yShadow2: 5.90,    // тень штампа наползла — и ушла: штамп не падает
  yRise0: 5.78, yRise1: 6.56,                        // занавес целиком
  yLight: 6.20,                                      // тёплый свет — «խաղացին» 6,26
  yWord: 6.34,                                       // «ԽԱՂԱՑԻՆ»
};

// Звук: db — пик к 0 dBFS после выравнивания файла; lp — срез верха; at ≥ 0.
export function cues() {
  const thud = (at, k) => [
    { at: at - 0.26, file: 'whoosh_thin', db: -31, lp: 3500 },
    { at: at - 0.01, file: 'box_thud-1', db: -13 + k, lp: 1800 - 300 * k, rate: k ? 0.93 : undefined },
    { at: at - 0.01, file: 'heart_thump-1', db: -18 + k, lp: 700, rate: k ? 0.9 : undefined },
  ];
  return [
    { at: 0.0, file: 'amb_still-1', db: -30, len: T.yLight + 0.2, fadeIn: 0.08, fadeOut: 0.5, bed: true },
    { at: 0.0, file: 'curtain_rise-1', db: -25, lp: 3200, len: 1.1, fadeOut: 0.12 },          // Москва: занавес ползёт
    ...thud(T.mHit, 0),
    { at: T.mFall0 - 0.02, file: 'curtain_drop-1', db: -22, lp: 3000 },                       // рухнул
    ...T.mBulbs.map((t, i) => ({ at: t, file: 'switch_off-1', db: -31 - i * 0.6, lp: 2600, rate: 1 + i * 0.015 })),
    { at: T.pRise0, file: 'curtain_rise-1', db: -24, lp: 3200, len: T.pRise1 - T.pRise0 + 0.1, fadeOut: 0.1 },
    ...thud(T.pHit, 1),
    { at: T.pHit + 0.04, file: 'switch_off-1', db: -27, lp: 2400, rate: 0.9 },                 // три лампы разом
    { at: T.pHang - 0.04, file: 'curtain_drop-1', db: -26, lp: 2600, len: 0.3, fadeOut: 0.1 }, // зацепился
    { at: T.pFall2 - 0.16, file: 'curtain_drop-1', db: -22, lp: 2800, rate: 0.95 },           // и рухнул
    { at: 4.18, file: 'switch_off-1', db: -32, lp: 2400 },
    { at: T.pFlick1 - 0.02, file: 'switch_off-1', db: -30, lp: 2400, rate: 0.96 },
    { at: T.move0, file: 'air_move-1', db: -30, lp: 2500 },                                   // переезд в темноте
    { at: T.yBlink1, file: 'light_click-1', db: -27, lp: 3000 },                              // лампочка моргнула
    { at: T.yBlink2, file: 'light_click-1', db: -25, lp: 3200 },
    { at: T.yBulbs0 + 0.05, file: 'soft_tick-1', db: -30, lp: 3500 },
    { at: T.yRise0, file: 'curtain_rise-1', db: -21, lp: 3600, len: T.yRise1 - T.yRise0 + 0.25, fadeOut: 0.2 },
    { at: T.yLight - 0.02, file: 'soft_bloom-1', db: -18 },
    { at: T.yLight, file: 'amb_hall-1', db: -27, len: DUR - T.yLight, fadeIn: 0.35, fadeOut: 0.25, bed: true },
    { at: T.yWord + 0.1, file: 'gal_label-2', db: -22 },
  ];
}
