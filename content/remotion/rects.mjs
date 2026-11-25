#!/usr/bin/env node
// Геометрия кадра по времени — для закона роликов в tools/build_video.py (читаемость и пустота, 25.11).
// stdin: {"scene": {…сцена…}, "sizes": {"repo:…webp": [w, h], …}, "fps": 4}
// stdout: {"dur": …, "frames": [{"t": с, "plan": № с 1, "key": приём, "pics": [[x0, y0, x1, y1], …], "texts": [{"kind": "text"|"chip", "r": […]}]}]}
// Прямоугольники — те же, что рисует Plans.tsx (picRects / textRects в plans.mjs), уже с «плаванием» поля плана.
import { compilePlans, picRects, textRects } from './plans.mjs';

const read = async () => { let s = ''; for await (const c of process.stdin) s += c; return JSON.parse(s); };
const { scene, sizes = {}, fps = 4 } = await read();
const keyOf = (spec) => (typeof spec === 'string' ? spec : spec?.file ?? spec?.src ?? spec?.path ?? '');
const img = (spec) => {
  const k = keyOf(spec), wh = sizes[k] ?? [0, 0];
  return { path: k, w: wh[0], h: wh[1], kind: 'image', ...(typeof spec === 'object' && spec ? { look: spec.look } : {}) };
};
const PL = compilePlans(scene, { img, warn: () => {}, fps: 60, onsets: [] });
const plans = PL.plans;
const dur = plans.length ? plans[plans.length - 1].at + plans[plans.length - 1].dur : 0;
const frames = [];
for (let i = 0; i / fps < dur - 1e-6; i++) {
  const T = i / fps;
  const k = plans.findIndex((P) => T >= P.at && T < P.at + P.dur);
  if (k < 0) continue;
  const P = plans[k], t = T - P.at;
  frames.push({ t: +T.toFixed(3), plan: P.i + 1, key: P.key, pics: picRects(P, t), texts: textRects(P, t) });
}
process.stdout.write(JSON.stringify({ dur, frames, errors: PL.errors }));
