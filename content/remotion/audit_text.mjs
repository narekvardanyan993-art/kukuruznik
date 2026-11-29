#!/usr/bin/env node
// Покадровая проверка текста (пункт 1 починки монтажа, 28.11). Закон: в КАЖДОМ кадре ролика (появление, удержание, исчезание)
// ни одна видимая буква не вылезает за плашку (data-plate, отступ AUDIT_PAD), за рамку-обрезку (overflow: hidden)
// и — вне переходов плана — за безопасный кадр TikTok (zone: x 97+pad…983−pad, y 270…1440).
// Меряется настоящий DOM браузера Remotion, каждый кадр (src/parts/Audit.tsx пишет `TXAUDIT` в консоль страницы).
// Пункт 2 (28.11) — рамки и уголки тем же проходом; пункт 4 (29.11) — движение фото: строки `TXMOTION` → motion_audit.mjs (проезд вбок, потолок скорости, рывки).
//
//   node content/remotion/audit_text.mjs <props.json> [--out <json>] [--browser <путь>] [--every N]
// props.json — тот же файл, что собирает build.mjs для рендера (content/remotion/.props/<имя>.json; картинки уже в public/).
// stdout — последняя строка JSON {verdict, frames, groups: [{k, s, from, to, over, r}]}; код 0 — зелёный, 1 — красный, 2 — не запустилось.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bundle } from '@remotion/bundler';
import { renderFrames, selectComposition, openBrowser } from '@remotion/renderer';
import { motionGroups, MOTION_ROWS } from './motion_audit.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const opt = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d; };
const propsFile = argv.find((a) => a.endsWith('.json') && !argv[argv.indexOf(a) - 1]?.startsWith('--'));
if (!propsFile) { console.error('нужен props.json'); process.exit(2); }
const props = { ...JSON.parse(fs.readFileSync(path.resolve(propsFile), 'utf8')), audit: true };
const every = Math.max(1, +opt('--every', 1));
const browserExecutable = opt('--browser', process.env.REMOTION_CHROME) ?? null;

const ROWS = {
  plate: 'вылезает за плашку', clip: 'обрезан рамкой', zone: 'вне безопасного кадра TikTok',
  // пункт 2 починки монтажа (28.11): рамки и уголки (src/parts/Audit.tsx, frameHits)
  'frame-mat': 'рамка: поле паспарту неравномерное', 'frame-radius': 'рамка: скругление картинки не концентрично', 'frame-gap': 'рамка: щель между фото и рамкой', corner: 'уголок не по краю рамки',
  // пункт 4 починки монтажа (29.11): движение фото (src/parts/Audit.tsx motionSample → motion_audit.mjs)
  ...MOTION_ROWS,
};
const hits = [];                       // {f, k, s, over, r}
const moves = [];                      // {f, m} — замер движения фото в кадре (пункт 4)
const log = (m) => console.error(`[audit_text] ${m}`);
// bundle() копирует public/ целиком (~1 ГБ) во временную папку системы и сам её не убирает: 28.11 шесть запусков забили диск Мака до 117 МБ.
// Поэтому свою временную папку проверка убирает сама, в любом исходе (это её собственный бандл, не файлы репозитория).
let serveUrl = null;
const cleanup = () => { try { if (serveUrl && serveUrl.includes('remotion-webpack-bundle-')) fs.rmSync(serveUrl, { recursive: true, force: true }); } catch { /* не критично */ } };
process.on('exit', cleanup);
try {
  serveUrl = await bundle({ entryPoint: path.join(HERE, 'src/index.ts'), publicDir: path.join(HERE, 'public') });
  const browser = await openBrowser('chrome', { browserExecutable, chromiumOptions: { gl: 'swangle' } });
  const comp = await selectComposition({ serveUrl, id: 'promo', inputProps: props, puppeteerInstance: browser });
  const frames = [];
  for (let f = 0; f < comp.durationInFrames; f += every) frames.push(f);
  await renderFrames({
    composition: comp, serveUrl, inputProps: props, puppeteerInstance: browser, imageFormat: 'none', outputDir: null, onStart: () => {},
    onFrameUpdate: () => {}, concurrency: 2, timeoutInMilliseconds: 120000, frameRange: null, everyNthFrame: every,
    onBrowserLog: (l) => {
      const t = l.text ?? '';
      if (t.startsWith('TXMOTION ')) { try { moves.push(JSON.parse(t.slice(9))); } catch { /* чужая строка */ } return; }
      if (!t.startsWith('TXAUDIT ')) return;
      try { const j = JSON.parse(t.slice(8)); for (const h of j.hits) hits.push({ f: j.f, ...h }); } catch { /* чужая строка */ }
    },
  });
  await browser.close({ silent: true });
  // группы: один и тот же текст с одним нарушением в подряд идущих кадрах → один пункт «с … по … с»
  const fps = props.fps, step = every;
  const by = new Map();
  for (const h of hits.sort((a, b) => a.f - b.f)) {
    const key = `${h.k}|${h.s}`, g = by.get(key);
    if (g && h.f - g.last <= step * 2) { g.last = h.f; g.over = Math.max(g.over, h.over); }
    else { const n = { k: h.k, s: h.s, first: h.f, last: h.f, over: h.over, r: h.r }; by.set(key + '|' + h.f, n); by.set(key, n); }
  }
  const groups = [...new Set(by.values())].map((g) => ({ k: g.k, what: ROWS[g.k], s: g.s, from: +(g.first / fps).toFixed(2), to: +(g.last / fps).toFixed(2), over: +g.over.toFixed(1), r: g.r }))
    .sort((a, b) => a.from - b.from);
  // пункт 4: движение фото — по тем же кадрам; группы движения идут тем же отчётом (k = motion-*), r — [пик, превышение]
  const mo = motionGroups(moves, fps, step);
  for (const g of mo.groups) groups.push({ k: g.k, what: g.what, s: g.s, from: g.from, to: g.to, over: g.over, r: [g.peak, g.over] });
  groups.sort((a, b) => a.from - b.from);
  // метка ставится, только если замерены настоящие окна фото (не одни ручки шторки): 29.11 Remotion <Img> съедал data-img — замер был пуст, а проверка «зелёная»
  const measured = Object.keys(mo.stats).some((k) => !k.includes('|wipe-'));
  if (!measured) log('движение: окон фото не замерено (нет data-mo с картинкой) — метки motion_checked нет');
  // frame_checked: версия проверки рамок (2 = пункт 2 починки); motion_checked: версия проверки движения (4 = пункт 4); --publish-check у r11+ без них — стоп
  const res = { verdict: groups.length ? 'red' : 'green', frames: comp.durationInFrames, every, frame_checked: 2, motion_checked: measured ? 4 : 0, motion: mo.stats, groups };
  if (opt('--out')) fs.writeFileSync(path.resolve(opt('--out')), JSON.stringify(res, null, 1));
  log(`кадров ${comp.durationInFrames}, ${groups.length ? `нарушений ${groups.length}` : 'зелёная'}`);
  for (const g of groups) log(`${g.what}: «${g.s}» с ${g.from} по ${g.to} с, на ${g.over} px (${g.r.join(',')})`);
  console.log(JSON.stringify(res));
  process.exit(groups.length ? 1 : 0);
} catch (e) {
  console.error('audit_text: ' + (e?.stack ?? e));
  process.exit(2);
}
