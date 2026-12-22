// Крючок ролика «Крепость и „Горе от ума“» (фразы 1–3 голоса krepost-v1): такты, правка пауз голоса, звук. Общий для кадра и сборки.
// Паузы — по звуку (RMS, lessons §0 «стыки по паузам, а не по -words.json»): метки слов ElevenLabs здесь врут до 0,6 с.
export const FPS = 60;
export const W = 1080, H = 1920;
export const WIN = { x0: 120, x1: 880, y0: 300, y1: 1240, cx: 500, cy: 770 };

// Голос content/vo/krepost-v1.mp3: речь (по звуку) 0,05–0,78 «Այս պիեսն…» · 1,11–2,40 «արգելեցին Մոսկվայում» ·
// 3,12–3,85 «Արգելեցին…» · 4,56–5,26 «Պետերբուրգում» · 5,44–6,27 «Իսկ Երևանում՝» · 7,09–8,06 «խաղացին» · 8,43 — фраза 4.
// Режем только тишину (−87 dB): паузы 0,72 / 0,71 / 0,82 с → 0,40 / 0,47 / 0,50 с. Куски [от, до] исходника:
export const VO_KEEP = [[0.0, 2.62], [2.90, 4.10], [4.33, 6.50], [6.82, 8.36]];
export const VO_FILE = 'content/vo/krepost-v1.mp3';
// исходная секунда → секунда крючка
export function voT(src) {
  let acc = 0;
  for (const [a, b] of VO_KEEP) { if (src <= b) return acc + Math.max(0, src - a); acc += b - a; }
  return acc;
}
const VO_LEN = VO_KEEP.reduce((s, [a, b]) => s + b - a, 0); // 7,54 с

// Слова на шкале крючка (секунды)
export const B = {
  w1: voT(0.05),           // «Այս պիեսն…»
  ban1: voT(1.11),         // «արգելեցին»
  moscow: voT(1.57),       // «…Մոսկվայում» — удар 1 на ц/«Мо»
  ban2: voT(3.12),         // «Արգելեցին…»
  ban2End: voT(3.85),
  peter: voT(4.56),        // «Պետերբուրգում» — удар 2
  isk: voT(5.44),          // «Իսկ» — поворот
  yerevan: voT(5.62),      // «Երևանում»
  yerevanEnd: voT(6.27),
  played: voT(7.09),       // «խաղացին» — свет сцены
  playedEnd: voT(8.06),
  voEnd: VO_LEN,
};
export const DUR = Math.round((VO_LEN + 0.06) * FPS) / FPS; // ≈ 7,6 с: «խաղացին» дослушан + полсекунды света

// Звук: db — пик к 0 dBFS после выравнивания файла; lp — срез сверху (глухой удар, не режет ухо); at < 0 нельзя.
export function cues(hook) {
  const common = [
    { at: 0.0, file: 'amb_still-1', db: -29, len: B.played + 0.2, fadeIn: 0.08, fadeOut: 0.5, bed: true },
    // удар 1: глухой штемпель — низ от сердца, верх срезан
    { at: B.moscow - 0.30, file: 'whoosh_thin', db: -30, lp: 5000 },
    { at: B.moscow - 0.02, file: 'stamp_1', db: -15, lp: 1600 },
    { at: B.moscow - 0.01, file: 'heart_thump-1', db: -16, lp: 900 },
    // удар 2 — тот же, чуть ниже (второй раз тяжелее)
    { at: B.peter - 0.30, file: 'whoosh_thin', db: -30, lp: 5000 },
    { at: B.peter - 0.02, file: 'stamp_1', db: -14, lp: 1400, rate: 0.94 },
    { at: B.peter - 0.01, file: 'heart_thump-1', db: -15, lp: 800, rate: 0.92 },
    // поворот: линия летит
    { at: B.isk - 0.08, file: 'air_move-1', db: -19, lp: 7000 },
    { at: B.isk + 0.05, file: 'pencil_line-1', db: -22 },
    // свет сцены
    { at: B.played - 0.07, file: 'light_click-1', db: -18, lp: 4000 },
    { at: B.played - 0.02, file: 'soft_bloom-1', db: -17 },
    { at: B.played, file: 'amb_hall-1', db: -27, len: DUR - B.played, fadeIn: 0.35, fadeOut: 0.25, bed: true },
  ];
  if (hook === 1) return [
    { at: 0.0, file: 'soft_plate-1', db: -24, lp: 6000 },          // кадр 0: афиши ложатся
    ...common,
    { at: B.yerevan + 0.12, file: 'gal_dot-1', db: -20 },          // линия пришла в Ереван
    { at: B.yerevanEnd, file: 'soft_settle-1', db: -24 },          // ночь опускается
    { at: B.played + 0.18, file: 'gal_label-2', db: -21 },         // «ԽԱՂԱՑԻՆ»
  ];
  return [
    { at: 0.0, file: 'soft_plate-1', db: -24, lp: 6000 },          // кадр 0: табло
    ...common,
    { at: B.ban2 + 0.02, file: 'flap_board-1', db: -27, lp: 6000 },// строка 2 оживает
    { at: B.yerevan + 0.18, file: 'pin_drop-1', db: -19 },         // линия упала в квартал
    { at: B.yerevanEnd + 0.05, file: 'soft_settle-1', db: -24 },
    { at: B.played + 0.2, file: 'gal_label-2', db: -21 },          // «ԽԱՂԱՑԻՆ» в строке
  ];
}
