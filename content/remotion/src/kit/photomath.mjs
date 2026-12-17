// kit (A22, 17.12): чистая математика приёмов «оживление фото / переход» — без React, чтобы тест мог её проверить в node
// (test_photomoves.mjs). Числа — из Duet A22.2/A22.3 (report/moves-library/a22-*.txt), помечены «реком.», не замер с ролика.
// Важно (отзыв Нарека 17.12 «размытие перекрывает фото»): ни один из приёмов здесь не размывает фото.
const c01 = (x) => Math.max(0, Math.min(1, x));
const p = (t, at, dur) => c01((t - at) / Math.max(1e-6, dur));
const eo = (x) => 1 - Math.pow(1 - c01(x), 3);                       // ease-out кубическая (≈ cubic-bezier 0.16,1,0.3,1 по духу)
const eio = (x) => { x = c01(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
export const rndf = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

// «Свет на деталь» (A22.2 №10): сила затемнения ВНЕШНЕЙ области 0…dim. Вход 0,6 с (≈18 к), держим до `out`, снимаем 0,33 с (10 к).
export const spotStrength = (t, at, out, { dim = 0.55, inDur = 0.6, outDur = 1 / 3 } = {}) =>
  dim * eo(p(t, at, inDur)) * (1 - eio(p(t, out, outDur)));

// «Призрак» (A22.2 №6): непрозрачность архива поверх сегодняшнего: 0 → peak за 20–30 к (0,8 с), держим, гасим 0,5 с.
export const ghostOpacity = (t, at, hold, { peak = 0.55, inDur = 0.8, outDur = 0.5 } = {}) =>
  peak * eo(p(t, at, inDur)) * (1 - eio(p(t, at + inDur + hold, outDur)));

// «Цвет как награда» (A22.2 №9): насыщенность 0 → 1 за 30 к (1 с), ease-in-out, держим до конца.
export const colorSat = (t, at, dur = 1) => eio(p(t, at, dur));

// «Плёнка» (A22.2 №8, только архив): дрожание ≤ 1 px по X, ≤ 0.5 px по Y; мерцание яркости ±3 %; царапина раз в ~2,5 с на 2 кадра.
// Всё от номера кадра (детерминированно — повторный рендер даёт тот же кадр).
export const filmJitter = (frame, seed = 0) => ({
  dx: (rndf(frame * 3.1 + seed) * 2 - 1) * 1.0,
  dy: (rndf(frame * 5.7 + seed + 9) * 2 - 1) * 0.5,
  flicker: 1 + (rndf(frame * 7.3 + seed + 4) * 2 - 1) * 0.03,
});
export const filmScratch = (frame, fps = 30, seed = 0, every = 2.5) => {
  const period = Math.round(fps * every), k = Math.floor(frame / period), f0 = Math.floor(rndf(k + seed * 13) * (period - 2));
  const f = frame - k * period;
  return f >= f0 && f < f0 + 2 ? { on: true, x: rndf(k * 2.3 + seed) } : { on: false, x: 0 };
};

// «Уход в чёрное с тишиной» (A22.3 №9): уход 12 к (0,4 с), чёрный держим `hold` (≥ 10 к = 0,33 с, ≤ 20 к = 0,67 с), выход 8 к (0,27 с).
// ОДИН раз за ролик — момент сноса. Музыка и звук уходят вместе с картинкой: окно тишины = [at+out, at+out+hold].
export const dipOpacity = (t, at, { out = 0.4, hold = 0.5, inn = 0.27 } = {}) =>
  eio(p(t, at, out)) * (1 - eio(p(t, at + out + hold, inn)));
export const dipWindow = (at, { out = 0.4, hold = 0.5, inn = 0.27 } = {}) => ({ silenceFrom: at + out, silenceTo: at + out + hold, end: at + out + hold + inn });
export const dipValid = ({ hold = 0.5 } = {}) => hold >= 10 / 30 - 1e-9 && hold <= 20 / 30 + 1e-9;

// «Ступенчатое движение» (Vox, A22.1 №4): время округляется вниз до сетки 12 к/с внутри ролика 30 к/с — «рисованное» движение.
export const stepTime = (t, stepFps = 12) => Math.floor(t * stepFps + 1e-9) / stepFps;
