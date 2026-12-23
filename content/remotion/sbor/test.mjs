// Тест сборки sbor без рендера: node content/remotion/sbor/test.mjs  (код 1 — красное)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { buildPlan, soundEvents, moveStart, frameCard, LAYOUT, WIN, CHAR_W } from './plan.mjs';
import { camAt, project, ANCHOR } from './kamera.mjs';

const HERE = path.dirname(new URL(import.meta.url).pathname);
let ok = 0, bad = 0;
const check = (name, cond, info = '') => { if (cond) ok++; else { bad++; console.log('ПРОВАЛ:', name, info); } };
const SIZES = { segodnya: [2400, 1600], 1927: [1064, 1630], kuk: [2178, 3186], full: [1600, 2844] };
const load = (f) => {
  const d = JSON.parse(fs.readFileSync(path.join(HERE, f), 'utf8'));
  for (const p of d.plans) if (SIZES[p.id]) p.size = SIZES[p.id];
  return d;
};
const demo = () => load('sbor-demo.json');
const outer = (q) => ({ x0: q.rect.x - LAYOUT.mat, x1: q.rect.x + q.rect.w + LAYOUT.mat, y0: q.rect.y - LAYOUT.mat, y1: q.rect.y + q.rect.h + LAYOUT.mat });

// 1. образец зелёный: планы, переходы студии 0,3–0,5 с, последний — девиз
{
  const P = buildPlan(demo());
  check('образец без красного', P.bad.length === 0, P.bad.join('; '));
  check('длина 12–16 с', P.dur >= 12 && P.dur <= 16, P.dur);
  check('переходы 0,3–0,5 с', P.cuts.every((c) => c.dur >= 0.3 && c.dur <= 0.5), JSON.stringify(P.cuts.map((c) => c.dur)));
  check('виды переходов из студии', P.cuts.every((c) => ['push', 'ink'].includes(c.kind)));
  check('последний — final', P.plans[P.plans.length - 1].kind === 'final');
  check('каждый план со смыслом', P.plans.every((q) => q.meaning));
  // снимок крупный: ширина окна 760, высота 800–940, в окне смысла
  const cards = P.plans.filter((q) => q.rect);
  check('три карточки', cards.length === 3);
  check('карточка на всю ширину окна (760)', cards.every((q) => { const r = outer(q); return r.x0 === WIN.x0 && r.x1 === WIN.x1; }), JSON.stringify(cards.map(outer)));
  check('высота карточки 800–940', cards.every((q) => { const r = outer(q); return r.y1 - r.y0 >= 800 && r.y1 - r.y0 <= 940; }));
  check('карточки в окне смысла', cards.every((q) => { const r = outer(q); return r.y0 >= WIN.y0 && r.y1 <= WIN.y1; }));
  // горизонтальный снимок режется под вертикаль вокруг focus (а не уменьшается целиком)
  const s = P.plans[0];
  check('горизонтальный снимок — кадр под вертикаль', s.crop[3] === 1600 && Math.abs(s.crop[2] / s.crop[3] - s.rect.w / s.rect.h) < 0.01, JSON.stringify(s.crop));
  check('кадр вокруг focus', Math.abs((s.crop[0] + s.crop[2] / 2) / 2400 - 0.458) < 0.01);
  check('kadr получает обрез в долях', s.kadrTrim.length === 4 && s.kadrTrim.every((v) => v >= 0 && v < 1));
  // до → сегодня: та же карточка на той же точке карты, точка предмета на экране та же, раскрытие от предмета
  const a = P.plans[0], b = P.plans[1];
  check('до → сегодня: одно место карты', a.place === b.place && JSON.stringify(a.rect) === JSON.stringify(b.rect));
  const pa = [a.rect.x + a.matchC[0] * a.rect.w, a.rect.y + a.matchC[1] * a.rect.h], pb = [b.rect.x + b.matchC[0] * b.rect.w, b.rect.y + b.matchC[1] * b.rect.h];
  check('точка предмета на экране та же (±4 px)', Math.hypot(pa[0] - pb[0], pa[1] - pb[1]) <= 4, JSON.stringify([pa, pb]));
  check('раскрытие от предмета, без пустого кадра', P.cuts[0].match && b.inn.kind === 'reveal' && a.out.kind === 'covered' && b.inn.t0 === a.out.t0);
  // мир — карта: камера летит к новому месту, карточка встаёт у метки после прилёта; следующий план начинается с того же места
  const k = P.plans.find((q) => q.id === 'kuk'), m = P.plans.find((q) => q.kind === 'map');
  check('у каждого плана место на карте', P.plans.filter((q) => q.kind !== 'final').every((q) => q.place));
  check('перелёт к новому месту на карте', P.cam.keys.some((x) => Math.abs(x.to.x - P.places[1].x) < 1 && x.t0 >= P.plans[1].end - 0.5 && x.t1 <= m.end));
  check('метка нового места — после прилёта', P.pins.find((x) => x.place === 'kuk').t <= m.arrival && P.pins.find((x) => x.place === 'kuk').t > P.plans[1].end - 0.3);
  check('карточка встаёт из метки', P.plans[0].inn.kind === 'rise' && k.inn.kind === 'rise' && k.place === m.place);
  check('название уходит раньше, чем встаёт карточка', m.label.t1 + 0.3 <= k.inn.t0 + 1e-9, JSON.stringify([m.label, k.inn]));
  const end = camAt(P.cam, P.plans[1].end - 0.4), sp = project(end, [P.places[0].x, P.places[0].y]);
  check('место — у подножия карточки (метка под окном)', Math.abs(sp.x - ANCHOR[0]) < 1 && Math.abs(sp.y - ANCHOR[1]) < 1 && ANCHOR[1] > outer(a).y1);
  const fin = camAt(P.cam, P.dur - 0.05);
  check('в финале видно оба места', P.places.every((p) => { const q = project(fin, [p.x, p.y]); return q.x > 100 && q.x < 980 && q.y > 300 && q.y < 1850; }));
  // обводка — гладкая линия по точкам края предмета (≥ 6 точек), начинается на своём слове
  const o = P.plans.find((q) => q.move?.type === 'outline');
  check('обводка: точки по краю, внутри снимка', o.move.path.length >= 12 && o.move.path.every(([x, y]) => x > 0 && x < 1 && y > 0 && y < 1));
  const t0 = moveStart(o, P), w = P.words.find((x) => x?.w === 'ամենահին');
  check('обводка на слове голоса', Math.abs(t0 - w.s) < 1e-9, [t0, w.s]);
  // субтитры: один кегль во всех планах, вверху окна, строка не шире окна, без пустых плашек
  check('субтитры одного кегля', new Set(P.subs.map((x) => x.size)).size === 1);
  check('субтитры вверху окна', P.subs.every((x) => x.pos === 'top') && LAYOUT.sub.y - 50 >= WIN.y0 && LAYOUT.sub.y + 50 <= P.plans[0].rect.y - LAYOUT.mat);
  check('строка субтитров не шире окна', P.subs.every((x) => x.words.reduce((n, y) => n + y.w.length, 0) * CHAR_W * x.size + 0.3 * x.size * (x.words.length - 1) + 2 * LAYOUT.sub.pad <= LAYOUT.sub.maxW));
  check('пустых плашек нет', P.subs.every((x) => x.words.length > 0 && x.e > x.s));
  check('субтитры по ≤ 3 слова', P.subs.every((x) => x.words.length <= 3));
  check('субтитры по словам: время растёт', P.subs.every((x) => x.words.every((y, i) => i === 0 || y.s > x.words[i - 1].s)));
  // звук: у каждой склейки, движения, перелёта, метки, chka.am
  const ev = soundEvents(P, demo());
  check('звук у каждой склейки', P.cuts.every((c) => ev.some((e) => Math.abs(e.t - (c.at - c.dur / 2 + 0.02)) < 0.01)));
  check('звук у движения', P.plans.filter((q) => q.move).every((q) => ev.some((e) => e.what.startsWith(q.move.type + ' ' + q.id))));
  check('звук у перелёта и метки', ev.some((e) => e.what.startsWith('перелёт')) && ev.some((e) => e.what.startsWith('метка kuk')));
  check('звук у chka.am', ev.some((e) => e.what === 'chka.am'));
  check('без порога LRA в рецепте', !JSON.stringify(ev).includes('lra'));
}
// 2. кадрирование: снимок целиком — на всю ширину окна; слишком высокий целиком — красное
{
  const f = frameCard({ size: [2400, 1600], whole: true });
  check('целиком: ширина окна', f.rect.w + 2 * LAYOUT.mat === 760 && f.rect.y + f.rect.h + LAYOUT.mat === LAYOUT.card.y1, JSON.stringify(f.rect));
  check('целиком: без обреза', f.kadrTrim.every((v) => v === 0));
  const d = demo(); d.plans[2 - 1].whole = true;
  check('высокий снимок целиком — красное', buildPlan(d).bad.some((b) => b.includes('целиком выше окна')));
  const v = frameCard({ size: [1064, 1630], trim: [0, 0, 0, 0.024] }, { pt: [0.5, 0.4], at: [0.5, 0.5] });
  check('совпадение точки: точка ложится в заданное место', Math.abs(v.toCard([0.5, 0.4])[1] - 0.5) < 0.002);
}
// 3. красное: нет слов, нет смысла, нет финала, подъезд слишком сильный, движение «для живости», обводка по 3 точкам, место не из мира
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
  const d4 = demo(); d4.plans[1].move.path = [[0.5, 0.1], [0.6, 0.4], [0.4, 0.4]];
  check('обводка по 3 точкам — красное', buildPlan(d4).bad.some((b) => b.includes('обводка')));
  const d5 = demo(); d5.plans[3].place = 'нет';
  check('место не из мира — красное', buildPlan(d5).bad.some((b) => b.includes('world.places')));
}
// 4. живая съёмка на весь экран (проверочный клип, не сток): без карточки, въезд и уход push
{
  const P = buildPlan(load('sbor-full-check.json'));
  const f = P.plans.find((q) => q.full);
  check('full: план без красного', P.bad.length === 0, P.bad.join('; '));
  check('full: на весь экран, без карточки', f && !f.rect && f.inn.kind === 'push' && f.out.kind === 'push');
}
// 5. с голосом: план начинается на своём слове (метки words.json), переход вне 0,3–0,5 — красное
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
  fs.renameSync(wf, path.join(tmp, 'w.done.json'));
}
console.log(`test sbor: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
