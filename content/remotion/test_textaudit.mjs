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
console.log(fail ? `ПРОВАЛ: ${fail}` : 'все проверки текста, рамок и движения: красные там, где надо, зелёные там, где надо');
fs.rmSync(tmp, { recursive: true, force: true });
process.exit(fail ? 1 : 0);
