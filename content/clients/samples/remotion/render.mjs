// Рендер ролика-образца: node render.mjs <props.json> <out.mp4> [--concurrency N] [--frames a-b]
//                         node render.mjs <props.json> --still <сек> <out.jpg>   (один кадр)
// Пакеты Remotion берутся из content/remotion/node_modules (одна установка на репозиторий; своей копии нет).
import { createRequire } from 'node:module';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REMO = path.resolve(HERE, '../../../remotion');
const NM = path.join(REMO, 'node_modules');
const req = createRequire(path.join(REMO, 'package.json'));
const { bundle } = req('@remotion/bundler');
const { renderMedia, renderStill, selectComposition } = req('@remotion/renderer');

const a = process.argv.slice(2);
const opt = (k, d) => { const i = a.indexOf(k); return i >= 0 ? a[i + 1] : d; };
const props = JSON.parse(fs.readFileSync(a[0], 'utf8'));

const serveUrl = await bundle({
  entryPoint: path.join(HERE, 'src/index.ts'),
  publicDir: path.join(HERE, 'public'),
  webpackOverride: (c) => ({
    ...c,
    resolve: { ...c.resolve, modules: [NM, 'node_modules'] },
    resolveLoader: { ...(c.resolveLoader || {}), modules: [NM, 'node_modules'] },
  }),
});
const comp = await selectComposition({ serveUrl, id: 'ad', inputProps: props });

if (a.includes('--stills')) {           // --stills 0.5,1.2,3 <папка> — несколько кадров за один бандл
  const ts = opt('--stills').split(',').map(Number);
  const dir = a[a.indexOf('--stills') + 2];
  fs.mkdirSync(dir, { recursive: true });
  for (const t of ts) {
    const out = path.join(dir, `t${t.toFixed(2).padStart(6, '0')}.jpg`);
    await renderStill({ serveUrl, composition: comp, inputProps: props, output: out, frame: Math.min(comp.durationInFrames - 1, Math.round(t * comp.fps)), imageFormat: 'jpeg', jpegQuality: 90 });
  }
  console.log('кадров', ts.length, dir);
} else if (a.includes('--still')) {
  const t = parseFloat(opt('--still'));
  const out = a[a.indexOf('--still') + 2];
  await renderStill({ serveUrl, composition: comp, inputProps: props, output: out, frame: Math.min(comp.durationInFrames - 1, Math.round(t * comp.fps)), imageFormat: 'jpeg', jpegQuality: 92 });
  console.log('кадр', out);
} else {
  const out = a[1];
  const fr = opt('--frames');
  let last = -1;
  await renderMedia({
    serveUrl, composition: comp, inputProps: props, codec: 'h264', outputLocation: out,
    crf: parseInt(opt('--crf', '16'), 10), pixelFormat: 'yuv420p', colorSpace: 'bt709', imageFormat: 'jpeg', jpegQuality: 94, muted: true,
    concurrency: parseInt(opt('--concurrency', String(Math.max(2, Math.floor(os.cpus().length * 0.75)))), 10),
    ...(fr ? { frameRange: fr.split('-').map(Number) } : {}),
    onProgress: ({ progress }) => { const p = Math.floor(progress * 10); if (p !== last) { last = p; console.log(`рендер ${p * 10}%`); } },
  });
  console.log('видео', out, comp.durationInFrames, 'кадров', comp.fps, 'к/с');
}
