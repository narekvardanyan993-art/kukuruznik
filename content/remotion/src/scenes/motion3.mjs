// Монтажёр A-СТ3.2 (Duet A, 19.12, правки Gemini-зрителя 23:15): ДВИЖЕНИЕ ДОСКИ — общее для всех сцен, без «под ролик».
// Чистые функции (без React): BoardFrame (Remotion и лист) и гейт берут одни и те же числа.
//   1) удар с кадра 0 — камера «толкает» ×1,16 → ×1 за 0,38 с, лёгкий доворот (п. 1: событие ≤ 0,1 с);
//   2) дрейф — каждая сцена всё время медленно наезжает и сдвигается (п. 2: нет сцены без движения > 0,5 с);
//   3) инерция на склейке — уходящая сцена разгоняется по направлению, входящая влетает с той же скоростью и гасит её
//      (п. 3: переход с инерцией, без чёрного; под ними всегда бумага). Скорость на шве совпадает: 2A/OUT = B·e'(0)/IN.
// A-СТ4 (Нарек 20.12 01:20, п. 1–2): смелее и заметнее — масштаб и сдвиги 10–30 %, склейка 0,3–0,5 с с инерцией,
// без следа-призрака (полупрозрачная копия сцены поверх текста — «текст покрывается чем-то невидимым»), вместо него
// настоящий motion blur на быстрых кадрах (preview.mjs: подкадры, затвор 180°). Скорость на шве совпадает: 2A/OUT = B·e'(0)/IN.
export const MOTION = {
  punch: { dur: 0.42, from: 1.28, rot: -2.5 },
  drift: { zoom: 0.10, shift: 80, c: [540, 900] },
  inertia: { out: 0.14, in: 0.28, a: 330, b: 190 },
  blur: { minPxPerFrame: 4, shutter: 0.5, sub: 6 },
};
const bez = (p1x, p1y, p2x, p2y) => (x) => {
  x = Math.max(0, Math.min(1, x));
  let lo = 0, hi = 1, s = x;
  for (let i = 0; i < 24; i++) {
    s = (lo + hi) / 2;
    const bx = 3 * (1 - s) * (1 - s) * s * p1x + 3 * (1 - s) * s * s * p2x + s * s * s;
    if (bx < x) lo = s; else hi = s;
  }
  return 3 * (1 - s) * (1 - s) * s * p1y + 3 * (1 - s) * s * s * p2y + s * s * s;
};
// экспонента, как в draw.ts (A-СТ4): быстрый старт, мягкая посадка
const easeOut = (x) => { x = Math.max(0, Math.min(1, x)); return x >= 1 ? 1 : (1 - Math.pow(2, -10 * x)) / (1 - Math.pow(2, -10)); };
/** направление инерции склейки i (1…): по очереди влево и вверх — как перелистывание и прокрутка. */
export const cutDir = (i) => (i % 2 === 1 ? [-1, 0] : [0, -1]);

/** Сдвиг и масштаб сцены idx в её местное время lt. b.motion === false — выключить (старые доски, тесты). */
export const boardMotion = (b, idx, lt) => {
  const s = b.scenes[idx], M = { ...MOTION, ...(b.motion ?? {}) };
  if (b.motion === false) return { dx: 0, dy: 0, scale: 1, rot: 0, trail: 0, tdx: 0, tdy: 0 };
  let dx = 0, dy = 0, scale = 1, rot = 0, trail = 0, tdx = 0, tdy = 0;
  // дрейф: линейно (постоянная скорость — глаз видит движение все время), знак сдвига — по очереди
  const u = Math.max(0, Math.min(1, lt / Math.max(0.01, s.dur)));
  // финал — широкий девиз до краёв безопасного кадра: наезд вдвое мягче, без сдвига (обводка «կա» не уходит за край)
  const fin = s.type === 'final';
  scale *= 1 + M.drift.zoom * (fin ? 0.3 : 1) * u;
  dx += fin ? 0 : (idx % 2 ? -1 : 1) * M.drift.shift * u;
  // удар с кадра 0
  if (idx === 0 && lt < M.punch.dur) {
    const k = easeOut(lt / M.punch.dur);
    scale *= M.punch.from + (1 - M.punch.from) * k;
    rot += M.punch.rot * (1 - k);
  }
  // инерция: уход (последние out с сцены, ускорение) и вход (первые in с, торможение)
  const I = M.inertia;
  if (idx < b.scenes.length - 1 && lt > s.dur - I.out) {
    const k = (lt - (s.dur - I.out)) / I.out, d = cutDir(idx + 1);
    dx += d[0] * I.a * k * k; dy += d[1] * I.a * k * k;
    
  }
  if (idx > 0 && lt < I.in && !(s.fx?.snap)) {
    const k = 1 - easeOut(lt / I.in), d = cutDir(idx);
    dx -= d[0] * I.b * k; dy -= d[1] * I.b * k;
    
  }
  return { dx, dy, scale, rot, trail, tdx, tdy };
};
/** SVG transform по состоянию движения (центр масштаба — drift.c). */
export const motionTransform = (m, extra = [0, 0]) => {
  const [cx, cy] = MOTION.drift.c;
  return `translate(${(m.dx + extra[0]).toFixed(2)} ${(m.dy + extra[1]).toFixed(2)}) rotate(${m.rot.toFixed(3)} ${cx} ${cy}) translate(${cx} ${cy}) scale(${m.scale.toFixed(5)}) translate(${-cx} ${-cy})`;
};

/** A-СТ4: скорость доски в px за кадр (для motion blur и гейта) — разность положения точки (центр + угол) за 1 кадр. */
export const boardSpeed = (b, t) => {
  const fps = b.fps ?? 60;
  const at = (tt) => { let acc = 0, i = 0; for (; i < b.scenes.length - 1; i++) { if (tt < acc + b.scenes[i].dur) break; acc += b.scenes[i].dur; } return [i, tt - acc]; };
  const [i0, l0] = at(t), [i1, l1] = at(t + 1 / fps);
  if (i0 !== i1) return 0;   // шов: две разные сцены, скорость считается по каждой отдельно
  const m0 = boardMotion(b, i0, l0), m1 = boardMotion(b, i1, l1), [cx, cy] = MOTION.drift.c;
  const pt = (m, x, y) => [m.dx + cx + (x - cx) * m.scale, m.dy + cy + (y - cy) * m.scale];
  let v = 0;
  for (const [x, y] of [[540, 960], [100, 300], [980, 1700]]) { const a = pt(m0, x, y), c = pt(m1, x, y); v = Math.max(v, Math.hypot(c[0] - a[0], c[1] - a[1])); }
  return v + Math.abs(m1.rot - m0.rot) * 15;
};
