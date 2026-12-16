#!/usr/bin/env node
// icons-1612: рендер превью библиотеки иконок — лист (jpg) и ролик 7 с (mp4).
//   node content/remotion/icons/render_preview.mjs [--out report/icons-1612]
// Своя точка входа icons/preview/index.ts и пустая public/ (не копирует ~1 ГБ public роликов); бандл убирается в любом исходе.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bundle } from '@remotion/bundler';
import { renderStill, renderMedia, selectComposition, openBrowser } from '@remotion/renderer';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../../..');
const argv = process.argv.slice(2);
const oi = argv.indexOf('--out');
const OUT = path.resolve(ROOT, oi >= 0 ? argv[oi + 1] : 'report/icons-1612');
fs.mkdirSync(OUT, { recursive: true });
const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'chka-icons-pub-'));
let serveUrl = null;
const cleanup = () => {
  try { if (serveUrl && serveUrl.includes('remotion-webpack-bundle-')) fs.rmSync(serveUrl, { recursive: true, force: true }); } catch { /* не критично */ }
  try { fs.rmSync(pub, { recursive: true, force: true }); } catch { /* не критично */ }
};
process.on('exit', cleanup);
serveUrl = await bundle({ entryPoint: path.join(HERE, 'preview/index.ts'), publicDir: pub });
const GL = process.env.CHKA_GL || (process.platform === 'darwin' ? 'angle' : 'swangle');
const browser = await openBrowser('chrome', { browserExecutable: process.env.REMOTION_CHROME ?? null, chromiumOptions: { gl: GL } });
const sheet = await selectComposition({ serveUrl, id: 'icons-sheet', inputProps: {}, puppeteerInstance: browser });
await renderStill({ composition: sheet, serveUrl, inputProps: {}, puppeteerInstance: browser, frame: 90, output: path.join(OUT, 'preview.jpg'), imageFormat: 'jpeg', jpegQuality: 90, overwrite: true });
const anim = await selectComposition({ serveUrl, id: 'icons-anim', inputProps: {}, puppeteerInstance: browser });
await renderMedia({ composition: anim, serveUrl, inputProps: {}, puppeteerInstance: browser, codec: 'h264', crf: 20, outputLocation: path.join(OUT, 'preview.mp4'), overwrite: true, concurrency: 2 });
await browser.close({ silent: true });
console.log(JSON.stringify({ jpg: path.join(OUT, 'preview.jpg'), mp4: path.join(OUT, 'preview.mp4') }));
