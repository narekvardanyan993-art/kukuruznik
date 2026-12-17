#!/usr/bin/env node
// hero-icons: рендер превью иконок-героев — лист (sheet.jpg) и ролик 11 с (preview.mp4), вертикаль 1080×1920.
//   node content/remotion/icons/hero_render.mjs [--out report/hero-icons] [--stills 0,15,40] [--no-mp4]
// --stills: кадры ролика картинками (frame-<N>.jpg) — посмотреть движение без mp4.
// Своя точка входа icons/hero/index.ts и пустая public/ (не копирует ~1 ГБ public роликов); бандл убирается в любом исходе.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bundle } from '@remotion/bundler';
import { renderStill, renderMedia, selectComposition, openBrowser } from '@remotion/renderer';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../../..');
const argv = process.argv.slice(2);
const opt = (k) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : null; };
const OUT = path.resolve(ROOT, opt('--out') || 'report/hero-icons');
const stills = (opt('--stills') || '').split(',').filter(Boolean).map(Number);
const noMp4 = argv.includes('--no-mp4');
const sound = argv.includes('--sound');      // превью со звуком: только hero-sound → <out>/sound-preview-silent.mp4 (звук — tools/hero_sound_mix.py)
fs.mkdirSync(OUT, { recursive: true });
const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'chka-hero-pub-'));
if (sound) for (const k of ['dark', 'light', 'color']) fs.copyFileSync(path.join(ROOT, 'report/hero-icons/bg', k + '.jpg'), path.join(pub, k + '.jpg'));
let serveUrl = null;
const cleanup = () => {
  try { if (serveUrl && serveUrl.includes('remotion-webpack-bundle-')) fs.rmSync(serveUrl, { recursive: true, force: true }); } catch { /* не критично */ }
  try { fs.rmSync(pub, { recursive: true, force: true }); } catch { /* не критично */ }
};
process.on('exit', cleanup);
serveUrl = await bundle({ entryPoint: path.join(HERE, 'hero/index.ts'), publicDir: pub });
const GL = process.env.CHKA_GL || (process.platform === 'darwin' ? 'angle' : 'swangle');
const browser = await openBrowser('chrome', { browserExecutable: process.env.REMOTION_CHROME ?? null, chromiumOptions: { gl: GL } });
const out = {};
if (sound) {
  const comp = await selectComposition({ serveUrl, id: 'hero-sound', inputProps: {}, puppeteerInstance: browser });
  await renderMedia({ composition: comp, serveUrl, inputProps: {}, puppeteerInstance: browser, codec: 'h264', crf: 18, outputLocation: path.join(OUT, 'sound-preview-silent.mp4'), overwrite: true, concurrency: 2 });
  await browser.close({ silent: true });
  console.log(JSON.stringify({ mp4: path.join(OUT, 'sound-preview-silent.mp4') }));
  process.exit(0);
}
const sheet = await selectComposition({ serveUrl, id: 'hero-sheet', inputProps: {}, puppeteerInstance: browser });
await renderStill({ composition: sheet, serveUrl, inputProps: {}, puppeteerInstance: browser, frame: 0, output: path.join(OUT, 'sheet.jpg'), imageFormat: 'jpeg', jpegQuality: 90, overwrite: true });
out.sheet = path.join(OUT, 'sheet.jpg');
const anim = await selectComposition({ serveUrl, id: 'hero-anim', inputProps: {}, puppeteerInstance: browser });
for (const fr of stills) {
  const p = path.join(OUT, `frame-${fr}.jpg`);
  await renderStill({ composition: anim, serveUrl, inputProps: {}, puppeteerInstance: browser, frame: fr, output: p, imageFormat: 'jpeg', jpegQuality: 85, overwrite: true });
  (out.stills ||= []).push(p);
}
if (!noMp4) {
  await renderMedia({ composition: anim, serveUrl, inputProps: {}, puppeteerInstance: browser, codec: 'h264', crf: 18, outputLocation: path.join(OUT, 'preview.mp4'), overwrite: true, concurrency: 2 });
  out.mp4 = path.join(OUT, 'preview.mp4');
}
await browser.close({ silent: true });
console.log(JSON.stringify(out));
