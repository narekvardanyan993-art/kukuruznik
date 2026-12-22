// Приём «живая карта»: такты сцены (секунды) и звук каждого движения. Общий для кадра (Karta.tsx) и сборки (render.mjs).
// Место, год, фото — параметры (places/<slug>.json); такты можно переопределить ключом "timing" там же.
export const FPS = 60;
export const W = 1080, H = 1920;
// окно смысла (CLAUDE.md «РАЗМЕРЫ»): всё важное в x 120–880, y 300–1240
export const WIN = { x0: 120, x1: 880, y0: 300, y1: 1240, cx: 500, cy: 770 };

export const DEFAULT_TIMING = {
  dur: 10.0,
  city: 0.0,        // город сверху, медленный дрейф
  fly: 1.25,        // начало подлёта
  flyEnd: 3.35,     // конец подлёта
  streets: 2.55,    // улицы квартала начинают прорисовываться (ещё в подлёте)
  houses: 2.95,     // дома встают
  pin: 3.55,        // метка падает
  label: 3.95,      // плашка с названием
  yearIn: 4.75,     // плашка года влетает
  roll: 4.95,       // год крутится назад (круг 2: 2,0 с вместо 1,7 — ниже пик скорости)
  rollEnd: 6.95,    // год сел
  photo: 7.15,      // фото раскрывается из точки
  photoEnd: 7.95,   // фото легло
  credit: 8.4,     // подпись автора фото
};

export function timing(place) { return { ...DEFAULT_TIMING, ...(place.timing || {}) }; }

// Звук на каждое движение (файлы content/sfx). db — пик к 0 dBFS после выравнивания файла к −6 dB.
// at — секунда события; отрицательный lead — звук входит раньше картинки (J-cut).
export function cues(place) {
  const t = timing(place);
  return [
    { at: 0.0, file: 'amb_still-1', db: -27, len: t.dur, fadeIn: 0.25, fadeOut: 0.6, bed: true },
    { at: 0.02, file: 'gal_pan-1', db: -21 },                     // кадр 0: карта уже плывёт
    { at: t.fly - 0.12, file: 'air_move-1', db: -15 },            // подлёт (чуть раньше картинки)
    { at: t.fly + 0.1, file: 'brush_swipe-1', db: -25 },          // подпись города уходит
    { at: t.fly + 0.85, file: 'whoosh_simple', db: -24, rate: 0.9 }, // середина подлёта — второй слой воздуха
    { at: t.streets, file: 'pencil_line-1', db: -19 },            // улицы рисуются
    { at: t.streets + 0.45, file: 'pen_stroke-1', db: -22 },
    { at: t.houses, file: 'soft_settle-1', db: -20 },             // дома встают
    { at: t.houses + 0.35, file: 'stone_settle-1', db: -27 },
    { at: t.pin - 0.04, file: 'pin_drop-1', db: -15 },            // метка
    { at: t.pin + 0.32, file: 'gal_dot-1', db: -21 },             // кольцо от метки
    { at: t.label, file: 'gal_label-2', db: -18 },                // плашка названия
    { at: t.yearIn - 0.06, file: 'soft_plate-1', db: -17 },       // плашка года
    { at: t.roll, file: 'counter_roll-1', db: -16 },              // год крутится
    { at: t.roll + 0.36 * (t.rollEnd - t.roll), file: 'flap_board-1', db: -23 }, // «20 → 19» — вдох на границе века
    { at: t.rollEnd - 0.03, file: 'mark_snap-1', db: -17 },       // год сел
    { at: t.photo - 0.1, file: 'soft_bloom-1', db: -17 },         // фото раскрывается
    { at: t.photo + 0.12, file: 'paper_slide-2', db: -20 },
    { at: t.photoEnd - 0.05, file: 'paper_card-1', db: -17 },     // фото легло
    { at: t.photo + 0.98, file: 'soft_tick-1', db: -22 },         // год-печать лёг в угол
    { at: t.credit, file: 'tick_2', db: -27 },                    // подпись автора
  ];
}
