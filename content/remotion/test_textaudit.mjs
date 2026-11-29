#!/usr/bin/env node
// Самопроверка покадровой проверки текста (audit_text.mjs): зелёный ролик — зелёный, портчёный текст — красный.
//   node content/remotion/test_textaudit.mjs [.props/<имя>.json]   (по умолчанию g-r11; props собирает `python3 tools/build_video.py content/scenes/<имя>.json --dry`)
// Берёт каждый 6-й кадр — минуты, не десятки минут. «Портчёное»: 1) шрифт плашки ×2,6 — буквы не лезут в плашку/окно; 2) текст в окно
// выше безопасного кадра (tpos y 60–200) — вне зоны TikTok.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const propsFile = path.resolve(process.argv[2] ?? path.join(HERE, '.props/g-r11.json'));
if (!fs.existsSync(propsFile)) { console.log(`НЕТ | нет ${propsFile} — сначала: python3 tools/build_video.py content/scenes/<имя>.json --dry`); process.exit(1); }
const base = JSON.parse(fs.readFileSync(propsFile, 'utf8'));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'txaudit-'));
const run = (name, props) => {
  const f = path.join(tmp, `${name}.json`);
  fs.writeFileSync(f, JSON.stringify(props));
  const r = spawnSync('node', [path.join(HERE, 'audit_text.mjs'), f, '--every', '6', '--out', path.join(tmp, `${name}-out.json`)], { encoding: 'utf8', maxBuffer: 1 << 26 });
  try { return { code: r.status, res: JSON.parse(fs.readFileSync(path.join(tmp, `${name}-out.json`), 'utf8')) }; } catch { return { code: r.status, res: null, err: r.stderr.slice(-300) }; }
};
const withText = (fn) => { const p = JSON.parse(JSON.stringify(base)); p.plans.forEach((q) => { if (q.text) fn(q.text); }); return p; };
let fail = 0;
const t = (ok, msg, extra = '') => { console.log(`${ok ? 'да ' : 'НЕТ'} | ${msg}${extra ? `\n      ${extra}` : ''}`); if (!ok) fail++; };

const g = run('green', base);
t(g.res?.verdict === 'green' && g.code === 0, 'зелёный ролик — зелёная проверка', g.res?.groups?.map((x) => `${x.what} «${x.s}» ${x.from}–${x.to}`).join('; ') ?? g.err);
// раскладка сама ужимает шрифт, поэтому поломку вносим ПОСЛЕ неё: tx.fault раздувает шрифт в 2,6 раза — буквы обязаны вылезти за плашку
const bigWord = withText((tx) => { tx.fault = 2.6; });
const b = run('bigword', bigWord);
t(b.res?.verdict === 'red', 'шрифт раздут после раскладки — красная (плашка/рамка)', b.res ? `групп ${b.res.groups.length}` : b.err);
const high = withText((tx) => { tx.box = [123, 60, 957, 200]; });
const h = run('high', high);
t(h.res?.verdict === 'red' && h.res.groups.some((x) => x.k === 'zone'), 'текст выше безопасного кадра — красная (zone)', h.res ? h.res.groups.slice(0, 2).map((x) => `${x.what} «${x.s}»`).join('; ') : h.err);
// пункт 2 починки монтажа (28.11): рамки и уголки. Рычаг `frame_fault` у плана портит рамку ПОСЛЕ раскладки — каждая поломка обязана покраснеть своим пунктом
const withFrame = (fault) => { const p = JSON.parse(JSON.stringify(base)); p.plans.forEach((q) => { q.frame_fault = fault; }); return p; };
for (const [fault, k, what] of [['mat', 'frame-mat', 'поле рамки кривое (неравномерное паспарту)'], ['radius', 'frame-radius', 'квадратные углы у картинки в скруглённой рамке'],
  ['gap', 'frame-gap', 'щель между фото и рамкой'], ['corner', 'corner', 'уголок не по краю рамки']]) {
  const r = run(`frame-${fault}`, withFrame(fault));
  t(r.res?.verdict === 'red' && r.res.groups.some((x) => x.k === k), `${what} — красная (${k})`, r.res ? r.res.groups.slice(0, 2).map((x) => `${x.what} «${x.s}» ${x.from}–${x.to}`).join('; ') : r.err);
}
t(g.res?.frame_checked === 2, 'отчёт помечен frame_checked: 2 (publish-check у r11+ без метки — стоп)');
// пункт 4 починки монтажа (29.11): движение фото. Рычаг `motion_fault` портит камеру ПОСЛЕ правила шаблона (tameCam) — каждая поломка краснеет своим пунктом
const withMotion = (fault) => { const p = JSON.parse(JSON.stringify(base)); p.plans.forEach((q) => { q.motion_fault = fault; }); return p; };
for (const [fault, k, what] of [['pan', 'motion-pan-x', 'проезд вбок внутри рамки'], ['jerk', 'motion-jerk', 'рывок камеры в один кадр'], ['fast', 'motion-zoom', 'наезд быстрее потолка']]) {
  const r = run(`motion-${fault}`, withMotion(fault));
  t(r.res?.verdict === 'red' && r.res.groups.some((x) => x.k === k), `${what} — красная (${k})`, r.res ? r.res.groups.filter((x) => x.k.startsWith('motion')).slice(0, 2).map((x) => `${x.what} «${x.s}» ${x.from}–${x.to}`).join('; ') : r.err);
}
t(g.res?.motion_checked === 4, 'отчёт помечен motion_checked: 4 (publish-check у r11+ без метки — стоп)');
// пункт 7 починки монтажа (29.11): живой фон. Рычаг `fault` у частей фона: 'fast' — мотив ×5 быстрее, 'still' — мотив стоит;
// 'dark' — заливка тёмной бумагой: голый фон обязан перестать читаться проверкой пустоты как бумага (build_video.py paper_share)
if (base.backdrop?.parts?.length) {
  const withBg = (fn) => { const p = JSON.parse(JSON.stringify(base)); p.backdrop.parts.forEach(fn); return p; };
  for (const [fault, k, what] of [['fast', 'backdrop-fast', 'мотив фона ×5 быстрее потолка'], ['still', 'backdrop-still', 'фон стоит (мотивы без движения)']]) {
    const r = run(`bg-${fault}`, withBg((b) => { b.fault = fault; }));
    t(r.res?.verdict === 'red' && r.res.groups.some((x) => x.k === k), `${what} — красная (${k})`, r.res ? r.res.groups.filter((x) => x.k.startsWith('backdrop')).slice(0, 2).map((x) => `${x.what} «${x.s}» ${x.from}–${x.to}`).join('; ') : r.err);
  }
  t(g.res?.backdrop_checked === 7, 'отчёт помечен backdrop_checked: 7 (publish-check у r11+ без метки — стоп)');
  // «фон как бумага»: зелёный фон ≥ PAPER_MIN, тёмная заливка — ниже (тот же классификатор, что проверка пустоты по mp4)
  const share = (props, tag) => {
    const f = path.join(tmp, `${tag}.json`), dir = path.join(tmp, `${tag}-bg`);
    fs.writeFileSync(f, JSON.stringify(props));
    spawnSync('node', [path.join(HERE, 'audit_text.mjs'), f, '--every', '600', '--out', path.join(tmp, `${tag}-out.json`), '--bg-out', dir], { encoding: 'utf8', maxBuffer: 1 << 26 });
    const res = JSON.parse(fs.readFileSync(path.join(tmp, `${tag}-out.json`), 'utf8'));
    const py = `import sys,json;sys.path.insert(0,'tools');import build_video as bv;print(json.dumps([bv.paper_share(s['file']) for s in json.load(open(sys.argv[1]))['backdrop']['stills']]))`;
    const r = spawnSync('python3', ['-c', py, path.join(tmp, `${tag}-out.json`)], { encoding: 'utf8', cwd: path.resolve(HERE, '../..') });
    try { return { v: JSON.parse(r.stdout), n: res.backdrop.stills.length }; } catch { return { v: [], err: r.stderr.slice(-300) }; }
  };
  const PMIN = 0.9;   // = build_video.py PAPER_MIN
  const pg = share(base, 'paper-green');
  t(pg.v.length > 0 && pg.v.every((v) => v >= PMIN), `голый фон каждой части и стыка — бумага ≥ ${PMIN * 100} %`, pg.err ?? pg.v.map((v) => Math.round(v * 100)).join(', '));
  const pd = share(withBg((b) => { b.family = 'fill'; b.tint = '#B48A5A'; }), 'paper-dark');
  t(pd.v.length > 0 && pd.v.some((v) => v < PMIN), 'тёмная заливка фона — «бумага» ниже порога (проверка пустоты её бы не узнала)', pd.err ?? pd.v.map((v) => Math.round(v * 100)).join(', '));
}
console.log(fail ? `ПРОВАЛ: ${fail}` : 'все проверки текста, рамок, движения и живого фона: красные там, где надо, зелёные там, где надо');
fs.rmSync(tmp, { recursive: true, force: true });
process.exit(fail ? 1 : 0);
