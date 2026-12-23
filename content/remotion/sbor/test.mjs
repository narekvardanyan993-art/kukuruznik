// Тест сборки sbor без рендера: node content/remotion/sbor/test.mjs  (код 1 — красное)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { buildPlan, soundEvents, moveStart, frameCard, LAYOUT, WIN, CHAR_W, inPoly, digitTokens, TL, subsVsVoice, splitWords, SUB_LEAD, SUB_FADE } from './plan.mjs';
import { camAt, project, ANCHOR, farEdgeY, horizonFade } from './kamera.mjs';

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

// 9. Катогике, проход 4 (23.12, голос v2): главный кадр-разбор, годы цифрами, линия времени между мыслями, чертёж, землетрясение 1679, финал
{
  const d = JSON.parse(fs.readFileSync(path.join(HERE, 'katogike.json'), 'utf8'));
  const SZ = { 'k1-do.png': [1686, 1086], 'k2-snos.png': [1664, 1118], 'k5-nadpisi.jpg': [2448, 3264], 'k4-segodnya.jpg': [3113, 2968], 'k6-vnutri.jpg': [2542, 1695] };
  for (const p of d.plans) if (p.src) p.size = SZ[path.basename(p.src)];
  const P = buildPlan(d);
  const W = (w, n = 1) => P.words.filter((x) => x.w === w)[n - 1];
  const byId = (id) => P.plans.find((q) => q.id === id);
  check('Катогике: план без красного', P.bad.length === 0, P.bad.join('; '));
  check('время слов — из words.json голоса v2', Math.abs(P.words[1].s - 0.74) < 1e-6 && P.words.length === 149, JSON.stringify(P.words[1]));
  const Pn = buildPlan({ ...d, voice: null });
  const w0 = Pn.words[1];
  // без голоса — только черновик темпа: слова и планы находятся; тайминговые правила прохода 5 (дыры, снег, пауза вопроса) судят по голосу
  check('темп 15 знаков/с (без голоса)', Pn.bad.every((x) => !/не найден|не в этом плане|нет слов/.test(x)) && Math.abs((w0.e - w0.s) - 'հազար'.length / 15) < 0.002, JSON.stringify(w0) + Pn.bad.join('; '));
  check('план на своём слове', Math.abs(byId('plan1').start - (W('Սկզբում', 2).s - 0.35)) < 0.002 && Math.abs(byId('240').start - (W('Փոքրը').s - 0.12)) < 0.002, byId('plan1').start);
  const subText = P.subs.map((x) => x.words.map((y) => y.w).join(' ')).join(' | ');
  check('годы цифрами: 1936, 240, 1264, 2008, 400', ['1936', '240', '1264', '2008', '400'].every((n) => subText.includes(n)) && !subText.includes('երեսունվեց') && !subText.includes('վաթսունչորս'), subText.slice(0, 200));
  check('число — со знаком после него', digitTokens(['կարդում', 'թիվը՝', 'հազար', 'երկու', 'հարյուր', 'վաթսունչորս։'], d.digits).pop().w === '1264։');
  // главный кадр (сердце ролика): с кадра 0, первый кусок в первую секунду, кусков много, маленькая стоит
  const R = P.plans[0];
  check('главный кадр с кадра 0', R.inn.kind === 'cold' && R.inn.t0 === 0 && R.tag.t0 < 0.3);
  check('первый кусок стены в первую секунду', R.razbor.pieces[0].t <= 1.0 && R.razbor.pieces[0].t > 0.2, R.razbor.pieces[0].t);
  check('стены уходят кусками (≥ 60)', R.razbor.pieces.length >= 60, R.razbor.pieces.length);
  check('куски в карточке', R.razbor.pieces.every((pc) => pc.r[0] + pc.r[2] > 0 && pc.r[0] < R.rect.w && pc.r[1] + pc.r[3] > 0 && pc.r[1] < R.rect.h));
  const partOut = (pc) => { for (let a = 0.1; a < 1; a += 0.2) for (let b = 0.15; b < 1; b += 0.35) { const x = [pc.r[0] + a * pc.r[2], pc.r[1] + b * pc.r[3]]; if (inPoly(x, R.razbor.big) && !inPoly(x, R.razbor.small)) return true; } return false; };
  check('у каждого куска есть часть большой вне маленькой', R.razbor.pieces.every(partOut));
  check('последний кусок уходит к «տեսնում»', Math.abs(Math.max(...R.razbor.pieces.map((pc) => pc.t)) - W('տեսնում').s) < 0.01);
  check('сначала одна стена («մի պատն»), потом другая («հետո՝»)', Math.max(...R.razbor.pieces.filter((pc) => pc.wave === 0).map((pc) => pc.t)) <= Math.min(...R.razbor.pieces.filter((pc) => pc.wave === 1).map((pc) => pc.t))
    && Math.abs(Math.min(...R.razbor.pieces.filter((pc) => pc.wave === 1).map((pc) => pc.t)) - W('հետո՝').s) < 0.01);
  const se = soundEvents(P, d);
  check('звук: камни у разбора и пыль после', se.filter((e) => e.what.startsWith('стена')).length >= 4 && se.some((e) => e.what.startsWith('пыль')));
  check('звук: снег под ногами в начале', se[0].sound === 'snow_steps-1' && se[0].t === 0);
  check('звук: тёплая нота внутри', se.some((e) => e.sound === 'warm_hum-1' && e.t >= byId('vnutri').start));
  // тишина после стен: после пыли и до линии времени — ни камня, ни карандаша
  const dust = se.find((e) => e.what.startsWith('пыль')), tl1 = byId('t1264');
  check('тишина после стен: после пыли камни не звучат', !se.some((e) => e.what.startsWith('стена') && e.t > dust.t) && !se.some((e) => /pencil/.test(e.sound) && e.t > dust.t && e.t < tl1.tl.t0 - 0.01));
  const qk = byId('ka');
  check('слово движения — внутри своего плана', moveStart(qk, P) >= qk.start, moveStart(qk, P));
  check('финал: «Մեծ եկեղեցին չկա» — кадр k1 разбора', qk.same_as === 'razbor' && JSON.stringify(qk.crop) === JSON.stringify(R.crop) && qk.big);
  check('первое слово и первое движение ≤ 0,3 с', P.words[0].s <= 0.3 && P.firstMotion <= 0.3, JSON.stringify([P.words[0].s, P.firstMotion]));
  check('главный кадр — на всё окно, субтитры внизу карточки', R.rect.h + 2 * LAYOUT.mat === 940 && P.subs[0].pos === 'bottom');
  check('детали: наезд на слове, стоит ≥ 0,6 с, обратно к целому', P.plans.filter((q) => q.zoomCard).length >= 2 && P.plans.flatMap((q) => q.zoomCard || []).every((z) => z.t1 - z.t0 >= z.d + 0.6 - 1e-6 && z.d >= 0.3 && z.d <= 0.6 && z.z <= 2.2));
  // проход 5: детали 1936 — каждая на своём слове: рабочие, лестница («մի պատն»), арка («մյուսը»), барабан («մի փոքր»)
  const zr = R.zoomCard;
  check('детали на словах: рабочие · лестница · арка · барабан', zr.length === 4 && Math.abs(zr[0].t0 - W('բանվորները').s) < 1e-6 && Math.abs(zr[1].t0 - (W('պատն').s - 0.16 - 0.1)) < 0.2
    && Math.abs(zr[2].t0 - W('մյուսը։').s) < 1e-6 && Math.abs(zr[3].t0 - (W('փոքր').s - 0.2 - 0.1)) < 0.2 && zr.every((z) => z.t1 + z.d <= R.out.t0 + 0.02), JSON.stringify(zr.map((z) => [z.t0, z.t1])));
  // «240»: тот же кадр k1, контур маленькой стоит с начала раскрытия (в него перетёк чертёж), внутри k2, гаснет на «սվաղում»; счёт до 240 на втором «երկու»
  const q2 = byId('240');
  check('240: тот же кадр до сноса со вторым снимком внутри контура', q2.same_as === 'razbor' && q2.move.type === 'outline' && q2.move.sharp && q2.move.inside === 'b' && q2.move.toff > moveStart(q2, P));
  check('240: контур стоит с начала раскрытия, гаснет на «սվաղում»', moveStart(q2, P) === q2.inn.t0 && q2.inn.kind === 'reveal' && Math.abs(q2.move.toff - W('սվաղում').s) < 1e-6);
  const qv5 = byId('veka');
  check('240 լет: счёт 0 → 240 на чертеже на «երկու հարյուր քառասուն» (не на «հազար երկու…»)', !q2.tag && qv5.kind === 'draw' && qv5.tag.from === 0 && qv5.tag.to === 240 && qv5.tag.unit === 'տարի' && Math.abs(qv5.tag.ton - W('երկու', 2).s) < 1e-6 && qv5.tag.t0 >= qv5.tag.ton - 0.41, JSON.stringify(qv5.tag));
  check('240 լет: за счётом день и ночь обходят план (≥ 0,45 с на круг), маленькая за штукатуркой', qv5.drawing.dn && Math.abs(qv5.drawing.dn.t0 - qv5.tag.ton) < 1e-6 && qv5.drawing.dn.d / qv5.drawing.dn.turns >= 0.45 && qv5.drawing.hidden && qv5.drawing.start_big);
  // проход 8: известь неподвижная (kadr wall), 4–5 мазков сверху вниз, маленькой не видно к «երևում»; шорох шпателя на каждый мазок
  const pl0 = moveStart(q2, P, q2.move2), plEv = soundEvents(P, d).filter((e) => /^шпатель /.test(e.what));
  check('штукатурка: неподвижная известь закрывает маленькую по контуру 4–5 мазками с «Պատերը», вся — до «երևում», стоит до ухода карточки', q2.move2.type === 'plaster' && JSON.stringify(q2.move2.path) === JSON.stringify(q2.move.path)
    && Math.abs(pl0 - W('Պատերը').s) < 1e-6 && q2.move2.strokes >= 4 && q2.move2.strokes <= 5 && pl0 + q2.move2.d <= W('երևում։').s - 0.1 && pl0 + q2.move2.d < q2.out.t0
    && q2.move2.len == null && q2.move2.rate == null, JSON.stringify({ pl0, d: q2.move2.d, n: q2.move2.strokes }));
  check('штукатурка: шорох шпателя на каждый мазок, тихо (≤ −14 dB)', plEv.length === q2.move2.strokes && plEv.every((e) => e.layers.every((L) => L.db <= -14)), JSON.stringify(plEv.map((e) => [e.t, e.what])));
  const svS = P.subs.filter((x) => x.words.some((w) => w.s >= byId('svechi').start - 0.15 && w.s < byId('svechi').end));
  check('свечи: субтитр не на пламени — своя строка внутри окна смысла', svS.length > 0 && svS.every((x) => x.y === 720 && x.y - 50 >= WIN.y0 && x.y + 50 <= WIN.y1), JSON.stringify(svS));
  const rowsY = new Set(d.plans[0].pair.rows);
  check('куски по швам кладки', R.razbor.pieces.every((pc) => { const y0 = pc.r[1] * R.crop[3] / R.rect.h + R.crop[1]; return [...rowsY].some((y) => Math.abs(y - y0) < 1); }));
  check('небо меняется один раз, ≤ 1,2 с', R.razbor.outside[1] - R.razbor.outside[0] <= 1.2);
  // проход 7 (Нарек 23.12 «иногда субтитры не совпадают»): субтитры = голос слово в слово, числа цифрами; программная сверка с текстом голоса
  const voiceText = fs.readFileSync(path.join(HERE, '../../..', d.text_file), 'utf8');
  const diff = subsVsVoice(P, splitWords(voiceText), d.digits);
  check('субтитры = текст голоса слово в слово (кроме чисел цифрами), расхождений 0', diff.length === 0 && !d.subs_lines, diff.join('; '));
  check('субтитры: слова голоса — «Ու», «Էդպես», «Էսօր», «հետո», «մինչև վերջ քանդում են», без «Եվ», «Այդպես», «անց», «և»',
    ['Ու', 'Էդպես', 'Էսօր', 'հետո', 'մի պատն'].every((w) => subText.includes(w)) && subText.includes('մինչև վերջ | քանդում են') && !/(^| )(Եվ|Այդպես|Այսօր|անց|և|Ինչպե՞ս)( |$)/.test(subText.replace(/ \| /g, ' ')), subText);
  check('субтитры: строка встаёт ≤ 0,15 с до голоса и уходит ≤ 0,4 с после конца фразы', P.subs.every((x) => {
    const ws = P.words.filter((w) => w && x.words.some((y) => Math.abs(y.s - w.s) < 0.02));
    const last = Math.max(...x.words.map((y) => y.e));
    return ws.length && ws[0].s - (x.s - SUB_LEAD) <= 0.15 + 1e-6 && x.e + SUB_FADE - last <= 0.4 + 1e-6; }));
  check('субтитры: у слова конец звучания (золото, пока звучит); у числа — конец последнего его слова', P.subs.every((x) => x.words.every((y) => y.e > y.s))
    && (() => { const y = P.subs.flatMap((x) => x.words).find((w) => w.w === '1264'); return Math.abs(y.e - W('վաթսունչորս').e) < 1e-6; })());
  // рычаги: литературный вариант и подменённое слово — красное
  check('рычаг: subs_lines — красное', buildPlan({ ...d, subs_lines: ['x'] }).bad.some((b) => b.includes('subs_lines')));
  const Pl = JSON.parse(JSON.stringify(P)); Pl.subs[3].words[0].w = 'Այսօր';
  check('рычаг: чужое слово в строке — расхождение', subsVsVoice(Pl, splitWords(voiceText), d.digits).length === 1);
  check('субтитры не висят > 2,2 с', P.bad.every((b) => !b.includes('висит')));
  const qa = byId('t1264');
  check('вопрос крупно словами голоса («Ո՞նց»), слова не дублируются субтитрами, после голоса стоит ≥ 0,6 с', qa.askT.words[0].w === 'Ո՞նց' && qa.askT.words.at(-1).w === 'մեջ։'
    && !P.subs.some((s) => s.words.some((w) => w.w === 'Ո՞նց')) && qa.askT.t1 - W('մեջ։').e >= 0.6, JSON.stringify(qa.askT));
  check('снег пошёл на «Ձմեռ» и идёт до конца первой сцены (съёмки хватает)', Math.abs(R.snowT.t0 - W('Ձմեռ').s) < 1e-6 && R.snowT.t1 >= R.out.t0 && (R.snowT.t1 - R.snowT.t0) * R.snowT.rate <= d.plans[0].snow.len + 0.05);
  check('археологи: вокруг темнеет, маленькая в свете — на «հնագետները»', byId('otstoyali').move.dark >= 0.8 && Math.abs(moveStart(byId('otstoyali'), P) - W('հնագետները').s) < 1e-6);
  const full = P.plans.filter((q) => q.full);
  // проход 7: часов на площади (erevan.mp4) нет — зритель принимал их за церковь; на «Էսօր» карта сразу летит к углу
  check('живая съёмка на весь экран — только свечи на «անցել ես», ≤ 2,5 с; города нет', full.map((q) => q.id).join() === 'svechi' && full.every((q) => q.out.t0 + q.out.d - q.inn.t0 <= 2.5 && q.len <= 2.5)
    && Math.abs(full[0].start - (W('անցել').s - 0.1)) < 1e-6 && !d.plans.some((p) => /erevan\.mp4/.test(p.src ?? '')), JSON.stringify(full.map((q) => [q.inn.t0, q.out.t0 + q.out.d])));
  const qu = byId('ugol'), qn = byId('tnow');
  check('«Էսօր»: после «Այսօր» на линии сразу карта к углу — перелёт на слове', P.plans[qu.i - 1] === qn && qn.tl.label === 'Այսօր' && Math.abs(qu.start - (W('Էսօր').s - 0.12)) < 0.13
    && P.cam.keys.some((k) => k.t0 >= qu.start - 0.05 && k.t0 <= W('Էսօր').s + 0.05 && k.to.s >= 2.5), JSON.stringify([qu.start, W('Էսօր').s]));
  check('двор: метка прячется на «թաքնվում», камера ближе на «ինստիտուտի», «մինչև 2008» на «մինչև»', P.pinHide.length === 1 && Math.abs(P.pinHide[0].t0 - W('թաքնվում՝').s) < 1e-6
    && P.cam.keys.some((k) => Math.abs(k.t0 - W('ինստիտուտի').s) < 1e-6) && Math.abs(byId('bak').label.sub - W('մինչև', 2).s) < 1e-6, JSON.stringify([P.pinHide, byId('bak').label]));
  check('«400 տարի» скобкой под линией на «տարի», после того как встал 1679', (() => { const q = byId('t1679'); return Math.abs(q.tl.span?.t0 - W('տարի').s) < 1e-6 && q.tl.span.t0 >= q.tl.tm + q.tl.d; })());
  check('нет дыр > 2,5 с без нового события (max_gap)', d.max_gap === 2.5 && P.holes.length === 0 && P.seen.length >= 60, JSON.stringify(P.holes));
  const dg = JSON.parse(JSON.stringify(d)); for (const p of dg.plans) if (p.src) p.size = SZ[path.basename(p.src)];
  delete dg.plans.find((p) => p.id === 'bak').cam2;
  check('рычаг: без «камера ближе» на дворе — дыра, красное', buildPlan(dg).bad.some((b) => b.startsWith('дыра')));
  check('финал: красной линии нет — большая тает вокруг маленькой и успевает до «Փոքրը»', qk.move.type === 'melt' && !qk.move2 && !P.plans.slice(-3).some((q) => q.move?.type === 'outline')
    && moveStart(qk, P) + qk.move.draw <= qk.out.t0 + 1e-6, JSON.stringify([moveStart(qk, P), qk.move.draw, qk.out]));
  const qk2 = byId('ka2'), cK = P.cuts.find((c) => Math.abs(c.at - qk2.start) < 1e-6);
  check('финал: «Փոքրը կա» — k4 раскрывается от маленькой на той же точке (≤ 40 px) на слове', cK.match && qk2.inn.kind === 'reveal' && (qk2.matchMiss ?? 99) <= 40
    && Math.abs(qk2.start - (W('Փոքրը', 2).s - 0.12)) < 1e-6 && JSON.stringify(qk2.rect) === JSON.stringify(qk.rect), JSON.stringify([qk2.matchMiss, qk2.rect]));
  check('финал: раскрытие k4 без красного кольца', qk2.reveal_ring === false);
  check('финал: k4 стоит ≥ 1,2 с до девиза', qk2.end - (qk2.inn.t0 + qk2.inn.d) >= 1.2, qk2.end);
  // тишина в голос: 0,5 с перед «Էսօր» (встаёт «Այսօր»), 0,35 с после «կողքով» (k6 ≥ 2 с); разрезы — во времени дубля, в паузах
  const kE = P.words.findIndex((x) => x.w === 'կողքով։'), qv = byId('vnutri');
  check('тишина в голос: два разреза в паузах дубля, слова после сдвинуты', P.voiceGaps.length === 2 && P.voiceGaps[0][0] > 51.36 && P.voiceGaps[0][0] < 52.14
    && P.voiceGaps[1][0] > 57.54 && P.voiceGaps[1][0] < 58.32 && Math.abs(P.words[kE + 1].s - (58.32 + 0.85)) < 1e-6, JSON.stringify(P.voiceGaps));
  // проход 5: «внутрь» — свечи (съёмка), потом k6; вместе ≥ 2 с, k6 стоит ≥ 0,9 с
  const qsv = byId('svechi');
  check('внутри: свечи, потом k6 — вместе ≥ 2 с, k6 ≥ 0,9 с', P.plans[qv.i - 1] === qsv && qv.out.t0 - qsv.inn.t0 >= 2.0 && qv.out.t0 - (qv.inn.t0 + qv.inn.d) >= 0.9, JSON.stringify([qsv.inn, qv.inn, qv.out]));
  check('субтитры внизу карточки во всех планах с карточкой, на карте — вверху', P.subs.every((x) => { const o = P.plans.find((q) => q.start <= x.words[0].s && x.words[0].s < q.end); return x.pos === (o?.rect ? 'bottom' : 'top'); }));
  check('строка субтитров внизу — внутри каждой карточки', P.plans.filter((q) => q.rect).every((q) => LAYOUT.sub.yBottom - 50 >= q.rect.y && LAYOUT.sub.yBottom + 50 <= q.rect.y + q.rect.h));
  const top240 = Math.min(...q2.move.path.map((p) => p[1])), fr = (y) => (y * R.crop[3]) / R.rect.h + R.crop[1];
  check('240: контур идёт по фасаду и барабану целиком', fr(top240 * R.rect.h) < 75 && q2.move.path.length >= 15, top240);
  const rough = R.razbor.pieces.filter((pc) => pc.poly);
  const off = (pc) => { let n = 0; for (let i = 0; i < pc.poly.length; i += 2) { const x = pc.poly[i], y = pc.poly[i + 1];
    if (Math.min(Math.abs(x - pc.r[0]), Math.abs(x - pc.r[0] - pc.r[2])) > 0.6 && Math.min(Math.abs(y - pc.r[1]), Math.abs(y - pc.r[1] - pc.r[3])) > 0.6) n++; } return n; };
  const bent = rough.filter((pc) => off(pc) >= 3);
  check('кровля и небо: куски с рваным краем, кладка ниже — по швам', rough.length === R.razbor.pieces.length && bent.length >= 15
    && bent.every((pc) => pc.r[1] < R.rect.h * 0.55) && R.razbor.pieces.filter((pc) => pc.r[1] > R.rect.h * 0.6).every((pc) => off(pc) === 0), [rough.length, bent.length]);
  const qb = byId('bak');
  const cb = camAt(P.cam, qb.end - 0.5), cs = camAt(P.cam, byId('segodnya').end - 0.3), ck = camAt(P.cam, byId('ka').start + 0.2);
  check('карта двора ближе; «сегодня» — нырок к углу, k4 встаёт там; потом обратно', cb.s > 2.5 && cs.s >= 2.9 && Math.abs(ck.s - 1.35) < 0.01, JSON.stringify([cb.s, cs.s, ck.s]));
  check('подпись карты своя («մինչև 2008»)', qb.labelText?.sub === 'մինչև 2008');
  const q5 = byId('1264');
  check('свет по строкам: строки в карточке', q5.move.lines.length === 3 && q5.move.lines.flat().every((v) => v > 0 && v < 1), JSON.stringify(q5.move.lines));
  check('всё в окне смысла (карточки)', P.plans.filter((q) => q.rect).every((q) => q.rect.x - LAYOUT.mat >= WIN.x0 && q.rect.y - LAYOUT.mat >= WIN.y0 && q.rect.y + q.rect.h + LAYOUT.mat <= WIN.y1));
  // А. линия времени: одна, от метки к метке, 5 раз, назад один раз (1936 → 1264), 0,5–0,7 с, каждый раз по-разному близко
  const L = P.plans.filter((q) => q.tl);
  check('линия времени: 1264 · 1679 · 1936 · 2008 · сегодня', JSON.stringify(L.map((q) => q.tl.year)) === '[1264,1679,1936,2008,2026]' && L[4].tl.label === 'Այսօր');
  check('линия: первый раз отматывается от 1936 к 1264, дальше только вперёд', L[0].tl.first && L[0].tl.from === 1936 && L.slice(1).every((q, i) => q.tl.from === L[i].tl.year && q.tl.year > q.tl.from));
  check('линия идёт 0,5–0,7 с', L.every((q) => q.tl.d >= 0.5 && q.tl.d <= 0.7));
  const span = (q) => q.tl.view[1] - q.tl.view[0];
  check('линия: каждый раз по-разному близко', L.every((q, i) => i === 0 || Math.abs(Math.log(span(q) / span(L[i - 1]))) >= 0.15) && new Set(L.map(span)).size === 5, JSON.stringify(L.map(span)));
  check('линия: метка года — в поле линии', L.every((q) => { const x = TL.x0 + (q.tl.year - q.tl.view[0]) / span(q) * (TL.x1 - TL.x0); return x >= TL.x0 && x <= TL.x1; }));
  check('линия встаёт после договорённой фразы и паузы', L.every((q) => { const k = P.words.findLastIndex((x) => x.e <= q.start + 1e-6 && x.e > q.start - 0.4); return k >= 0 && /[։.!?՞]$/.test(P.words[k].w) && q.tl.t0 >= P.words[k].e; }));
  check('следующая карточка встаёт после того, как встал год', L.every((q) => { const n = P.plans[q.i + 1]; return !n.inn || n.inn.t0 >= q.tl.tm + q.tl.d + 0.15; }));
  check('линия и подписи — в окне смысла', TL.x0 >= WIN.x0 && TL.x1 <= WIN.x1 && TL.y - 160 >= WIN.y0 && TL.y + 90 <= WIN.y1);
  check('звук: карандаш у линии и год встаёт', L.every((q) => se.some((e) => /pencil_map/.test(e.sound) && Math.abs(e.t - q.tl.t0) < 0.01) && se.some((e) => e.what.startsWith('год встаёт') && Math.abs(e.t - (q.tl.tm + q.tl.d)) < 0.01)));
  // В. землетрясение 1679: на слове «երկրաշարժ», один раз, низкий гул
  const t79 = byId('t1679');
  check('землетрясение на «երկրաշարժ», один раз, гул', t79.tl.quake === W('երկրաշարժ').s && L.filter((q) => q.tl.quake != null).length === 1 && se.some((e) => e.sound === 'eleven/quake_low-1' && Math.abs(e.t - t79.tl.quake) < 0.01));
  // Б. чертёж: маленькая 5,4 × 7,5 м, потом вокруг неё зал 14 × 19,3 м; контур маленькой перетекает в контур маленькой на k1
  const d1 = byId('plan1'), d2 = byId('plan2');
  check('чертёж: два плана, размеры по музею/Википедии', d1.kind === 'draw' && d2.kind === 'draw' && JSON.stringify(d1.drawing.small) === '[5.4,7.5]' && JSON.stringify(d1.drawing.big) === '[14,19.3]');
  check('чертёж 1: только маленькая; чертёж 2: большая вырастает на «մեծ»', d1.drawing.tBig == null && Math.abs(d2.drawing.tBig - W('մեծ', 2).s) < 1e-6, d2.drawing.tBig);
  check('чертёж → k1: та же карточка, раскрытие от маленькой, контур перетекает в контур «240»', JSON.stringify(d2.rect) === JSON.stringify(q2.rect)
    && d2.out.kind === 'covered' && JSON.stringify(d2.drawing.morph.path) === JSON.stringify(q2.move.path) && d2.drawing.morph.t0 + d2.drawing.morph.d <= q2.inn.t0 + 0.05);
  check('звук: карандаш на чертеже', [d1, d2].every((q) => se.some((e) => /pencil_map/.test(e.sound) && e.t >= q.start && e.t < q.end)));
  // красное: шестая линия, линия так же близко, линия не после конца мысли
  const d6 = JSON.parse(JSON.stringify(d)); for (const p of d6.plans) if (p.src) p.size = SZ[path.basename(p.src)];
  d6.plans.splice(16, 0, { id: 'x', kind: 'line', place: 'kat', after: 'կա։', year: 2030, view: [1000, 2100], meaning: 'лишняя' });
  check('шестая линия времени — красное', buildPlan(d6).bad.some((b) => b.includes('больше пяти')));
  const d7 = JSON.parse(JSON.stringify(d)); for (const p of d7.plans) if (p.src) p.size = SZ[path.basename(p.src)];
  d7.plans.find((p) => p.id === 't1679').view = [1180, 2070]; d7.plans.find((p) => p.id === 't1679').view = [1185, 2070];
  check('линия так же близко, как прошлый раз — красное', buildPlan(d7).bad.some((b) => b.includes('так же близко')));
  const d8 = JSON.parse(JSON.stringify(d)); for (const p of d8.plans) if (p.src) p.size = SZ[path.basename(p.src)];
  d8.plans.find((p) => p.id === 't1936').after = 'անցնում';
  check('линия посреди фразы — красное', buildPlan(d8).bad.some((b) => b.includes('не конец мысли')));
}
// 10. горизонт карты: дальний край плоскости (была черта y ≈ 272 при наклоне 46°) — под маской прозрачно, тает ниже
{
  const e = farEdgeY(46, -3000), hz = horizonFade(46, -3000);
  check('край плоскости карты — там, где была черта (≈ 272)', Math.abs(e - 272) < 6, e);
  const at = (y) => { const st = hz.stops; for (let i = 1; i < st.length; i++) if (y <= st[i][0]) return st[i - 1][1] + (st[i][1] - st[i - 1][1]) * (y - st[i - 1][0]) / (st[i][0] - st[i - 1][0]); return 1; };
  check('у края — прозрачно, без черты', at(e) === 0 && at(e + 4) === 0);
  check('тает плавно (шаг ≤ 1 % на пиксель)', Array.from({ length: 300 }, (_, i) => at(e + i + 1) - at(e + i)).every((v) => v >= 0 && v <= 0.01));
  check('и при наклоне 42 / 50', [42, 50].every((tl) => horizonFade(tl, -3000).stops[1][1] === 0));
}
// 11. приёмы 24.12 (priemy-demo.json): свои вход и выход, стык без карты, движения по словам, красное на слабом
{
  const dd = JSON.parse(fs.readFileSync(path.join(path.dirname(new URL(import.meta.url).pathname), 'priemy-demo.json'), 'utf8'));
  const prep = (x) => { for (const p of x.plans) { if (p.src) p.size = [1600, 1200]; if (p.live) p.live.size = [2732, 1440]; for (const it of p.items || []) it.size = [1000, 800]; } return x; };
  const P = buildPlan(prep(JSON.parse(JSON.stringify(dd))));
  const st = P.plans.filter((q) => q.stage);
  check('приёмы: демо зелёное', !P.bad.length, P.bad.join('; '));
  check('приёмы: сцена — всё окно смысла (760 × 940 с паспарту)', st.every((q) => q.stage.x - 14 === 120 && q.stage.x + q.stage.w + 14 === 880 && q.stage.y - 14 >= 300 && q.stage.y + q.stage.h + 14 <= 1240));
  check('приёмы: стык приём → приём 0,45 с, следующий стоит под уходящим (карта не видна)', st.slice(1).every((q) => q.inn.d === 0.45 && q.inn.under));
  check('приёмы: у каждого свой звук входа и выхода', st.slice(1).every((q) => P.events.some((e) => e.type === `${q.kind}_in`)) && st.filter((q) => q.out).every((q) => P.events.some((e) => e.type === `${q.kind}_out`)));
  const se = soundEvents(P, dd), W1 = (w) => P.words.find((x) => x && x.w === w);
  const sw = st.find((q) => q.kind === 'swap'), sk = st.find((q) => q.kind === 'sketch'), dk = st.find((q) => q.kind === 'desk'), qt = st.find((q) => q.kind === 'quiet');
  check('было — стало: граница идёт на слове, по контуру (≥ 6 точек)', sw.pr.swap.t0 === +W1('պատն').s.toFixed(3) && sw.contourC.length >= 6 && se.some((e) => e.sound === 'ink_bleed-1'));
  check('рисунок: линия → снимок на слове «հին»', sk.pr.fill.t0 === +W1('հին').s.toFixed(3) && sk.pr.draw.t0 < sk.pr.fill.t0);
  check('стол: вещи ложатся по одной со звуком, взгляд — на словах', dk.pr.land.length === 3 && se.filter((e) => /^на стол ложится/.test(e.what)).length === 3 && dk.pr.look.map((l) => l.k).join() === '0,2');
  check('тишина: слова крупно вместо субтитров, главное — «կա։»', qt.pr.words.some((w) => w.key && w.w === 'կա։') && !P.subs.some((s) => s.words.some((w) => w.s >= qt.start && w.s < qt.end)));
  check('субтитры = голос и с приёмами', !P.bad.some((b) => b.startsWith('субтитры')));
  const bad1 = prep(JSON.parse(JSON.stringify(dd))); bad1.plans.find((p) => p.kind === 'swap').contour = [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5]];
  check('было — стало без контура предмета (прямая шторка) — красное', buildPlan(bad1).bad.some((b) => b.includes('контур предмета')));
  const bad2 = prep(JSON.parse(JSON.stringify(dd))); bad2.plans.find((p) => p.kind === 'quiet').words = 'Սայաթ-Նովայի';
  check('тишина длиннее 6 слов — красное', buildPlan(bad2).bad.some((b) => b.includes('это уже не одно слово')));
  const bad3 = prep(JSON.parse(JSON.stringify(dd))); bad3.plans.find((p) => p.kind === 'desk').items[2].on = 'եղել։';
  check('стол: взгляд к вещи раньше, чем встал у прошлой — красное', buildPlan(bad3).bad.some((b) => b.includes('стоит < 0,5 с')));
}
console.log(`test sbor: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
