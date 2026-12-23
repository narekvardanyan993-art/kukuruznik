// Тест сборки sbor без рендера: node content/remotion/sbor/test.mjs  (код 1 — красное)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { buildPlan, soundEvents, moveStart, LAYOUT, WIN } from './plan.mjs';

const HERE = path.dirname(new URL(import.meta.url).pathname);
let ok = 0, bad = 0;
const check = (name, cond, info = '') => { if (cond) ok++; else { bad++; console.log('ПРОВАЛ:', name, info); } };
const demo = () => {
  const d = JSON.parse(fs.readFileSync(path.join(HERE, 'sbor-demo.json'), 'utf8'));
  const sizes = { segodnya: [2400, 1600], 1927: [1064, 1590], kuk: [2178, 3186] };
  for (const p of d.plans) if (sizes[p.id]) p.size = sizes[p.id];
  return d;
};

// 1. образец зелёный: планы, переходы студии 0,3–0,5 с, последний — девиз
{
  const P = buildPlan(demo());
  check('образец без красного', P.bad.length === 0, P.bad.join('; '));
  check('длина 12–15 с', P.dur >= 12 && P.dur <= 15, P.dur);
  check('переходы 0,3–0,5 с', P.cuts.every((c) => c.dur >= 0.3 && c.dur <= 0.5), JSON.stringify(P.cuts.map((c) => c.dur)));
  check('виды переходов из студии', P.cuts.every((c) => ['push', 'ink'].includes(c.kind)));
  check('до → сегодня: совпадение точки', P.cuts[0].match === true && P.plans[1].matchMiss <= 4, JSON.stringify(P.plans[1]));
  const a = P.plans[0], b = P.plans[1];
  const pa = [a.rect.x + a.match[0] * a.rect.w, a.rect.y + a.match[1] * a.rect.h], pb = [b.rect.x + b.match[0] * b.rect.w, b.rect.y + b.match[1] * b.rect.h];
  check('точка на экране та же (±4 px)', Math.hypot(pa[0] - pb[0], pa[1] - pb[1]) <= 4, JSON.stringify([pa, pb]));
  check('последний — final', P.plans[P.plans.length - 1].kind === 'final');
  check('карточки в окне смысла', P.plans.filter((q) => q.rect).every((q) => q.rect.x - LAYOUT.mat >= WIN.x0 && q.rect.x + q.rect.w + LAYOUT.mat <= WIN.x1 && q.rect.y - LAYOUT.mat >= WIN.y0 && q.rect.y + q.rect.h + LAYOUT.mat <= WIN.y1));
  check('субтитры в окне', LAYOUT.sub.x0 >= WIN.x0 && LAYOUT.sub.x1 <= WIN.x1 && LAYOUT.sub.y + 50 <= WIN.y1);
  check('субтитры по ≤ 3 слова', P.subs.every((s) => s.words.length <= 3));
  check('субтитры по словам: время растёт', P.subs.every((s) => s.words.every((w, i) => i === 0 || w.s > s.words[i - 1].s)));
  check('на карте субтитры вверху', P.subs.filter((s) => P.plans.find((q) => q.kind === 'map' && q.start <= s.s && s.s < q.end)).every((s) => s.pos === 'top'));
  check('каждый план со смыслом', P.plans.every((q) => q.meaning));
  // движение одно и со смыслом: обводка начинается на своём слове
  const o = P.plans.find((q) => q.move?.type === 'outline');
  const t0 = moveStart(o, P), w = P.words.find((x) => x?.w === 'ամենահին');
  check('обводка на слове голоса', Math.abs(t0 - w.s) < 1e-9, [t0, w.s]);
  // звук: у каждого перехода и движения, у финала — chka.am
  const ev = soundEvents(P, demo());
  check('звук у каждой склейки', P.cuts.every((c) => ev.some((e) => Math.abs(e.t - (c.at - c.dur / 2 + 0.02)) < 0.01)));
  check('звук у движения', P.plans.filter((q) => q.move).every((q) => ev.some((e) => e.what.startsWith(q.move.type + ' ' + q.id))));
  check('звук у chka.am', ev.some((e) => e.what === 'chka.am'));
  check('без порога LRA в рецепте', !JSON.stringify(ev).includes('lra'));
}
// 2. красное: нет слов, нет смысла, нет финала, подъезд слишком сильный, движение «для живости»
{
  const d = demo(); delete d.plans[2].words; delete d.plans[3].meaning;
  const P = buildPlan(d);
  check('нет слов — красное', P.bad.some((b) => b.includes('karta') && b.includes('words')), P.bad.join('; '));
  check('нет смысла — красное', P.bad.some((b) => b.includes('kuk') && b.includes('meaning')));
  const d2 = demo(); d2.plans.pop(); d2.plans[3].move = { type: 'push', zoom: 1.8 }; d2.plans[0].move = { type: 'drift' };
  const P2 = buildPlan(d2);
  check('нет девиза — красное', P2.bad.some((b) => b.includes('final')));
  check('подъезд ×1,8 — красное', P2.bad.some((b) => b.includes('×1.8')));
  check('дрейф — красное', P2.bad.some((b) => b.includes('drift')));
  const d3 = demo(); d3.plans[1].words = 'нет таких слов';
  check('слова не из текста — красное', buildPlan(d3).bad.some((b) => b.includes('не найдены')));
}
// 3. с голосом: план начинается на своём слове (метки words.json), переход вне 0,3–0,5 — красное
{
  const d = demo();
  const words = d.text.split(/\s+/);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sbor-test-'));
  const wf = path.join(tmp, 'w.json');
  fs.writeFileSync(wf, JSON.stringify({ words: words.map((w, i) => ({ w, s: 0.2 + i * 0.5, e: 0.2 + i * 0.5 + 0.4 })) }));
  d.voice = { file: 'x.mp3', words: wf, text: d.text };
  const P = buildPlan(d);
  const k = words.indexOf('Այստեղ');
  check('с голосом: план на своём слове', Math.abs(P.plans[1].start - (0.2 + k * 0.5 - 0.12)) < 1e-6, P.plans[1].start);
  check('с голосом: время слов из метки', P.words[k].s === 0.2 + k * 0.5);
  d.plans[3].trans = { dur: 0.8 };
  check('переход 0,8 с — красное', buildPlan(d).bad.some((b) => b.includes('0,3–0,5')));
  fs.rmSync(tmp, { recursive: true, force: true });
}
console.log(`test sbor: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
