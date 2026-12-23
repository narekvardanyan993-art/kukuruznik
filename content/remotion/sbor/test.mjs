// Тест сборки sbor без рендера: node content/remotion/sbor/test.mjs  (код 1 — красное)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { buildPlan, soundEvents, moveStart, frameCard, LAYOUT, WIN, CHAR_W, inPoly, digitTokens } from './plan.mjs';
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

// 9. Катогике (23.12): главный кадр-разбор, темп 15 знаков/с без голоса, годы цифрами, ярлык и счёт, карта двора, горизонт без черты
{
  const d = JSON.parse(fs.readFileSync(path.join(HERE, 'katogike.json'), 'utf8'));
  const SZ = { 'k1-do.png': [1686, 1086], 'k2-snos.png': [1664, 1118], 'k5-nadpisi.jpg': [2448, 3264], 'k4-segodnya.jpg': [3113, 2968], 'k6-vnutri.jpg': [2542, 1695] };
  for (const p of d.plans) if (p.src) p.size = SZ[path.basename(p.src)];
  const P = buildPlan(d);
  check('Катогике: план без красного', P.bad.length === 0, P.bad.join('; '));
  // темп: слово звучит (знаков / 15) с; план начинается на своём слове (как с голосом — после голоса меняется только время)
  // голос записан (23.12): время слов — из words.json дубля; без голоса — темп 15 зн/с (тот же план)
  check('время слов — из words.json голоса', Math.abs(P.words[1].s - 0.78) < 1e-6 && P.words.length === 109, JSON.stringify(P.words[1]));
  const Pn = buildPlan({ ...d, voice: null });
  const w0 = Pn.words[1];
  check('темп 15 знаков/с (без голоса)', Pn.bad.length === 0 && Math.abs((w0.e - w0.s) - 'հազար'.length / 15) < 0.002, JSON.stringify(w0) + Pn.bad.join('; '));
  const k240 = P.words.findIndex((x) => x.w === 'Պարզվում');
  check('план на своём слове (темп)', Math.abs(P.plans[1].start - (P.words[k240].s - 0.12)) < 0.002, P.plans[1].start);
  // годы и числа на экране цифрами
  const subText = P.subs.map((x) => x.words.map((y) => y.w).join(' ')).join(' | ');
  check('годы цифрами: 1936, 240, 1264, 2008', ['1936', '240', '1264', '2008'].every((n) => subText.includes(n)) && !subText.includes('երեսունվեց') && !subText.includes('վաթսունչորս'), subText.slice(0, 200));
  check('число — со знаком после него', digitTokens(['կարդում', 'թիվը՝', 'հազար', 'երկու', 'հարյուր', 'վաթսունչորս։'], d.digits).pop().w === '1264։');
  // главный кадр: с кадра 0, первый кусок стены — в первую секунду, кусков много, все в карточке, ни один целиком не в маленькой
  const R = P.plans[0];
  check('главный кадр с кадра 0', R.inn.kind === 'cold' && R.inn.t0 === 0 && R.tag.t0 < 0.3);
  check('первый кусок стены в первую секунду', R.razbor.pieces[0].t <= 1.0 && R.razbor.pieces[0].t > 0.2, R.razbor.pieces[0].t);
  check('стены уходят кусками (≥ 60)', R.razbor.pieces.length >= 60, R.razbor.pieces.length);
  check('куски в карточке', R.razbor.pieces.every((pc) => pc.r[0] + pc.r[2] > 0 && pc.r[0] < R.rect.w && pc.r[1] + pc.r[3] > 0 && pc.r[1] < R.rect.h));
  const partOut = (pc) => { for (let a = 0.1; a < 1; a += 0.2) for (let b = 0.15; b < 1; b += 0.35) { const x = [pc.r[0] + a * pc.r[2], pc.r[1] + b * pc.r[3]]; if (inPoly(x, R.razbor.big) && !inPoly(x, R.razbor.small)) return true; } return false; };
  check('у каждого куска есть часть большой вне маленькой', R.razbor.pieces.every(partOut));
  const wB = P.words.find((x) => x.w === 'տեսնում').s;
  check('последний кусок уходит к «տեսնում»', Math.abs(Math.max(...R.razbor.pieces.map((pc) => pc.t)) - wB) < 0.01);
  check('сначала одна стена, потом другая', Math.max(...R.razbor.pieces.filter((pc) => pc.wave === 0).map((pc) => pc.t)) <= Math.min(...R.razbor.pieces.filter((pc) => pc.wave === 1).map((pc) => pc.t)));
  const se = soundEvents(P, d);
  check('звук: камни у разбора и пыль после', se.filter((e) => e.what.startsWith('стена')).length >= 4 && se.some((e) => e.what.startsWith('пыль')));
  check('звук: снег под ногами в начале', se[0].sound === 'snow_steps-1' && se[0].t === 0);
  check('звук: тёплая нота внутри', se.some((e) => e.sound === 'warm_hum-1' && e.t >= P.plans.find((q) => q.id === 'vnutri').start));
  // «240 лет»: раскрытие от окна маленькой (та же точка), счёт на слове «երկու»
  const q2 = P.plans[1];
  check('240: раскрытие от предмета на той же точке', P.cuts[0].match && q2.inn.kind === 'reveal' && (q2.matchMiss ?? 0) <= 4, q2.matchMiss);
  check('счёт 1694 → 1936 на слове', q2.tag.from === 1694 && q2.tag.to === 1936 && Math.abs(q2.tag.ton - P.words.find((x) => x.w === 'երկու').s) < 1e-6);
  // свет на слове ищется с начала плана (то же слово раньше в тексте — не его)
  const qk = P.plans.find((q) => q.id === 'ka');
  check('слово движения — внутри своего плана', moveStart(qk, P) >= qk.start, moveStart(qk, P));
  const qs = P.plans.find((q) => q.id === 'segodnya');
  // проход 3: «Մեծը չկա» — тот же кадр k1, что разбор; «Փոքրը կա» — k4 раскрывается от маленькой на той же точке
  const qk2 = P.plans.find((q) => q.id === 'ka2');
  check('финал: «Մեծը չկա» — кадр k1 разбора', qk.same_as === 'razbor' && JSON.stringify(qk.crop) === JSON.stringify(R.crop) && qk.big);
  // проход 2 (23.12): первое слово и движение ≤ 0,3 с; смены крупности; «240 лет» — три события; разбор по швам; небо один раз; субтитры не висят
  check('первое слово и первое движение ≤ 0,3 с', P.words[0].s <= 0.3 && P.firstMotion <= 0.3, JSON.stringify([P.words[0].s, P.firstMotion]));
  check('главный кадр — на всё окно, субтитры внизу карточки', R.rect.h + 2 * LAYOUT.mat === 940 && P.subs[0].pos === 'bottom');
  check('детали: наезд на слове, стоит ≥ 0,6 с, обратно к целому', P.plans.filter((q) => q.zoomCard).length >= 2 && P.plans.flatMap((q) => q.zoomCard || []).every((z) => z.t1 - z.t0 >= 1.15 && z.z <= 2.2));
  check('240: тот же кадр до сноса со вторым снимком внутри контура', q2.same_as === 'razbor' && q2.move.type === 'outline' && q2.move.sharp && q2.move.inside === 'b' && q2.move.toff > moveStart(q2, P));
  check('240: счёт раньше контура, контур гаснет на «սվաղել»', q2.tag.ton < moveStart(q2, P) && Math.abs(q2.move.toff - P.words.find((x) => x.w === 'սվաղել').s) < 1e-6);
  const rowsY = new Set(d.plans[0].pair.rows);
  check('куски по швам кладки', R.razbor.pieces.length >= 60 && R.razbor.pieces.every((pc) => { const y0 = pc.r[1] * R.crop[3] / R.rect.h + R.crop[1]; return [...rowsY].some((y) => Math.abs(y - y0) < 1); }));
  check('небо меняется один раз, ≤ 1,2 с', R.razbor.outside[1] - R.razbor.outside[0] <= 1.2);
  check('субтитры литературные и не висят > 2,2 с', P.subs.some((s) => s.words.some((w) => w.w === 'թվականի')) && P.bad.every((b) => !b.includes('висит')));
  check('финал: красной линии нет — большая тает вокруг маленькой и успевает до «Փոքրը»', qk.move.type === 'melt' && !qk.move2 && !P.plans.slice(-3).some((q) => q.move?.type === 'outline')
    && moveStart(qk, P) + qk.move.draw <= qk.out.t0 + 1e-6, JSON.stringify([moveStart(qk, P), qk.move.draw, qk.out]));
  const cK = P.cuts.find((c) => Math.abs(c.at - qk2.start) < 1e-6);
  check('финал: «Փոքրը կա» — k4 раскрывается от маленькой на той же точке (≤ 40 px) на слове', cK.match && qk2.inn.kind === 'reveal' && (qk2.matchMiss ?? 99) <= 40
    && Math.abs(qk2.start - (P.words.find((x) => x.w === 'Փոքրը').s - 0.12)) < 1e-6 && JSON.stringify(qk2.rect) === JSON.stringify(qk.rect), JSON.stringify([qk2.matchMiss, qk2.rect]));
  check('финал: раскрытие k4 без красного кольца', qk2.reveal_ring === false);
  check('финал: k4 стоит ≥ 1,2 с до девиза', qk2.end - (qk2.inn.t0 + qk2.inn.d) >= 1.2, qk2.end);
  // 0,7 с тишины после «անցել ես» (дубль не перезаписан), k6 стоит ≥ 2 с
  const kE = P.words.findIndex((x) => x.w === 'ես։'), qv = P.plans.find((q) => q.id === 'vnutri');
  check('тишина 0,7 с после «անցել ես»: слова после сдвинуты, разрез в паузе', P.voiceGaps.length === 1 && P.voiceGaps[0][1] === 0.7
    && Math.abs(P.words[kE + 1].s - (43.44 + 0.7)) < 1e-6 && P.voiceGaps[0][0] > P.words[kE].e && P.voiceGaps[0][0] < 43.44, JSON.stringify(P.voiceGaps));
  check('k6 стоит ≥ 2 с', qv.out.t0 - (qv.inn.t0 + qv.inn.d) >= 2.0, JSON.stringify([qv.inn, qv.out]));
  // субтитры на одном месте у всех карточек — внизу карточки; на карте — вверху
  check('субтитры внизу карточки во всех планах с карточкой', P.subs.every((x) => { const o = P.plans.find((q) => q.start <= x.words[0].s && x.words[0].s < q.end); return x.pos === (o?.rect ? 'bottom' : 'top'); })
    && P.subs.filter((x) => x.pos === 'bottom').length > P.subs.length / 2);
  check('строка субтитров внизу — внутри каждой карточки', P.plans.filter((q) => q.rect).every((q) => LAYOUT.sub.yBottom - 50 >= q.rect.y && LAYOUT.sub.yBottom + 50 <= q.rect.y + q.rect.h));
  // «240»: контур — фасад и барабан (на k2 барабан стоит с маленькой)
  const top240 = Math.min(...q2.move.path.map((p) => p[1])), fr = (y) => (y * R.crop[3]) / R.rect.h + R.crop[1];
  check('240: контур идёт по фасаду и барабану целиком (верх — зубцы барабана)', fr(top240 * R.rect.h) < 75 && q2.move.path.length >= 15, top240);
  // рваный край кусков в кровле и небе; у соседей швы общие (без щелей)
  const rough = R.razbor.pieces.filter((pc) => pc.poly), plain = R.razbor.pieces.filter((pc) => !pc.poly);
  // кусок «рваный», если ≥ 3 точек его края не лежат на прямоугольнике по швам
  const off = (pc) => { let n = 0; for (let i = 0; i < pc.poly.length; i += 2) { const x = pc.poly[i], y = pc.poly[i + 1];
    if (Math.min(Math.abs(x - pc.r[0]), Math.abs(x - pc.r[0] - pc.r[2])) > 0.6 && Math.min(Math.abs(y - pc.r[1]), Math.abs(y - pc.r[1] - pc.r[3])) > 0.6) n++; } return n; };
  const bent = rough.filter((pc) => off(pc) >= 3);
  check('кровля и небо: куски с рваным краем, кладка ниже — по швам', rough.length === R.razbor.pieces.length && plain.length === 0 && bent.length >= 15
    && bent.every((pc) => pc.r[1] < R.rect.h * 0.55) && R.razbor.pieces.filter((pc) => pc.r[1] > R.rect.h * 0.6).every((pc) => off(pc) === 0), [rough.length, bent.length]);
  const key = (x, y) => `${Math.round(x * 2)},${Math.round(y * 2)}`;
  const corners = new Map();
  for (const pc of R.razbor.pieces) for (let i = 0; i < pc.poly.length; i += 2) corners.set(key(pc.poly[i], pc.poly[i + 1]), (corners.get(key(pc.poly[i], pc.poly[i + 1])) ?? 0) + 1);
  const shared = [...corners.values()].filter((n) => n >= 2).length;
  check('швы общие у соседей (точки шва совпадают)', shared >= R.razbor.pieces.length, shared);
  // карта двора: камера опускается к месту и потом возвращается к виду места
  const qb = P.plans.find((q) => q.id === 'bak');
  const cb = camAt(P.cam, qb.end - 0.5), cs = camAt(P.cam, P.plans.find((q) => q.id === 'segodnya').end - 0.3);
  check('карта двора ближе, потом обратно', cb.s > 2.5 && Math.abs(cs.s - 1.35) < 0.01, JSON.stringify([cb.s, cs.s]));
  check('подпись карты своя («մինչև 2008»)', qb.labelText?.sub === 'մինչև 2008');
  // свет по строкам: строки в карточке
  const q5 = P.plans.find((q) => q.id === '1264');
  check('свет по строкам: строки в карточке', q5.move.lines.length === 3 && q5.move.lines.flat().every((v) => v > 0 && v < 1), JSON.stringify(q5.move.lines));
  check('всё в окне смысла (карточки)', P.plans.filter((q) => q.rect).every((q) => q.rect.x - LAYOUT.mat >= WIN.x0 && q.rect.y - LAYOUT.mat >= WIN.y0 && q.rect.y + q.rect.h + LAYOUT.mat <= WIN.y1));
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
console.log(`test sbor: ${ok}/${ok + bad}`);
process.exit(bad ? 1 : 0);
