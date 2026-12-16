#!/usr/bin/env node
// M2 (11.12): покадровая проверка текста номера V2 или слоя kit — каждый кадр, настоящий DOM браузера Remotion (src/kit/audit.tsx).
//   node content/remotion/v2/text_audit.mjs <composition-id> <props.json> [--out <json>] [--every N]
// stdout — последняя строка JSON {verdict, frames, measured, groups: [{k, what, s, from, to, over, r}]}; код 0 зелёный, 1 красный, 2 не запустилось.
// measured — сколько кадров реально прислали замер (KITAUDIT): 0 при ненулевой длине — проверка не сработала (красный, не «зелёный по ошибке»).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bundle } from '@remotion/bundler';
import { renderFrames, selectComposition, openBrowser } from '@remotion/renderer';
import { auditKey } from '../src/kit/auditgeom.mjs';

const HERE = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const argv = process.argv.slice(2);
const opt = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d; };
const [id, propsFile] = argv.filter((a, i) => !a.startsWith('--') && !(argv[i - 1] || '').startsWith('--'));
if (!id || !propsFile) { console.error('нужно: <composition-id> <props.json>'); process.exit(2); }
const props = { ...JSON.parse(fs.readFileSync(path.resolve(propsFile), 'utf8')), audit: true };
const every = Math.max(1, +opt('--every', 1));
const WHAT = { plate: 'вылезает за свою рамку', zone: 'вне безопасного кадра TikTok', buttons: 'под кнопками TikTok (правее 840)', fit: 'не уместился даже мелким кеглем — сократить текст', overlap: 'налезает на другой текст' };
const hits = [];
const seen = new Set();
let serveUrl = null;
// bundle() копирует public/ во временную папку системы и не убирает её (урок 28.11: диск Мака) — своя папка убирается в любом исходе
const cleanup = () => { try { if (serveUrl && serveUrl.includes('remotion-webpack-bundle-')) fs.rmSync(serveUrl, { recursive: true, force: true }); } catch { /* не критично */ } };
process.on('exit', cleanup);
try {
  serveUrl = await bundle({ entryPoint: path.join(HERE, 'src/index.ts'), publicDir: path.join(HERE, 'public') });
  // 15.12: на Маке — GPU (angle/Metal): размытия раскладок в программном swangle шли ~3 с/кадр; CHKA_GL=swangle — как раньше (VM/облако)
  const GL = process.env.CHKA_GL || (process.platform === 'darwin' ? 'angle' : 'swangle');
  const browser = await openBrowser('chrome', { browserExecutable: opt('--browser', process.env.REMOTION_CHROME) ?? null, chromiumOptions: { gl: GL } });
  const comp = await selectComposition({ serveUrl, id, inputProps: props, puppeteerInstance: browser });
  await renderFrames({
    composition: comp, serveUrl, inputProps: props, puppeteerInstance: browser, imageFormat: 'none', outputDir: null, onStart: () => {},
    onFrameUpdate: () => {}, concurrency: 2, timeoutInMilliseconds: 120000, frameRange: null, everyNthFrame: every,
    onBrowserLog: (l) => {
      const t = l.text ?? '';
      if (!t.startsWith('KITAUDIT ')) return;
      try { const j = JSON.parse(t.slice(9)); seen.add(j.f); for (const h of j.hits) hits.push({ f: j.f, ...h }); } catch { /* чужая строка */ }
    },
  });
  await browser.close({ silent: true });
  const fps = comp.fps;
  const open = new Map(), groups = [];
  for (const h of hits.sort((a, b) => a.f - b.f)) {
    const key = auditKey(h.k, h.s), g = open.get(key);   // 16.12: кадры одного счётчика (1 → 17) — одна запись, не 17
    if (g && h.f - g.last <= every * 2) { g.last = h.f; g.over = Math.max(g.over, h.over); continue; }
    const n = { k: h.k, s: h.s, first: h.f, last: h.f, over: h.over, r: h.r };
    open.set(key, n); groups.push(n);
  }
  for (let i = 0; i < groups.length; i++) { const x = groups[i]; groups[i] = { k: x.k, what: WHAT[x.k], s: x.s, from: +(x.first / fps).toFixed(2), to: +(x.last / fps).toFixed(2), over: x.over, r: x.r }; }
  groups.sort((a, b) => a.from - b.from);
  const need = Math.ceil(comp.durationInFrames / every);
  const measured = seen.size;
  const broken = measured < need * 0.95;
  const res = { verdict: groups.length || broken ? 'red' : 'green', composition: id, frames: comp.durationInFrames, every, measured, groups };
  if (broken) res.groups.unshift({ k: 'audit', what: `проверка не сработала: замер прислали ${measured} кадров из ${need}`, s: id, from: 0, to: 0, over: 0, r: [] });
  if (opt('--out')) fs.writeFileSync(path.resolve(opt('--out')), JSON.stringify(res, null, 1));
  for (const g of res.groups) console.error(`[text_audit] ${id}: ${g.what}: «${g.s}» ${g.from}–${g.to} с, ${g.over} px`);
  console.log(JSON.stringify(res));
  process.exit(res.verdict === 'green' ? 0 : 1);
} catch (e) {
  console.error('text_audit: ' + (e?.stack ?? e));
  process.exit(2);
}
