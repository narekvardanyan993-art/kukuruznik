// Ролик «Крепость»: node content/remotion/krepost/render.mjs [--draft] [--scenes s1,s4] [--no-video] | --stills 1.1,8.2 --tag r1 [--scale 0.5] | --cover
// Каждая сцена — отдельный файл в report/studio/krepost/<draft|full>/, потом склейка без пересжатия и звук по sound.json (tools/sound_system.py recipe).
import fs from 'fs'; import os from 'os'; import path from 'path'; import { spawnSync } from 'child_process'; import { createRequire } from 'module';
import { SCENES, DUR, KEEP } from './time.mjs';
const HERE = path.dirname(new URL(import.meta.url).pathname), RR = path.resolve(HERE, '..'), ROOT = path.resolve(RR, '../..'), FF = path.join(ROOT, '_bin/ffmpeg');
const req = createRequire(path.join(RR, 'package.json')); const args = process.argv.slice(2); const has = (k) => args.includes(k), opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const draft = has('--draft'), W = path.join(ROOT, 'report/studio/krepost', draft ? 'draft' : 'full'); fs.mkdirSync(W, { recursive: true });
const B = opt('--browser-executable', ['/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell'].find((f) => fs.existsSync(f)));
const conc = +opt('--concurrency', 2), log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const ff = (a) => { const r = spawnSync(FF, ['-hide_banner', '-y', ...a], { encoding: 'utf8', maxBuffer: 1 << 26 }); if (r.status) throw new Error(r.stderr.slice(-1500)); return r.stderr; };
const tmps = [];
async function bundleIt() {
  const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'kr-pub-')); tmps.push(pub); fs.mkdirSync(path.join(pub, 'fonts'));
  for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerifArmenian-var.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RR, 'fonts', f), path.join(pub, 'fonts', f));
  fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), path.join(pub, 'grain.png'));
  for (const f of ['krepost.json', 'moskva-teatr.json', 'peterburg-teatr.json']) fs.copyFileSync(path.join(RR, 'karta/data', f), path.join(pub, f));
  fs.copyFileSync(path.join(RR, 'karta/hook/data/region.json'), path.join(pub, 'region.json'));
  for (const f of fs.readdirSync(path.join(HERE, 'assets'))) fs.copyFileSync(path.join(HERE, 'assets', f), path.join(pub, f));
  const { bundle } = req('@remotion/bundler'); const url = await bundle({ entryPoint: path.join(HERE, 'index.ts'), publicDir: pub }); tmps.push(url); return url;
}
const X = { chromiumOptions: { gl: 'swangle' }, browserExecutable: B, timeoutInMilliseconds: 120000 };
async function main() {
  const { selectComposition, renderMedia, renderStill, openBrowser } = req('@remotion/renderer');
  if (opt('--stills')) {
    const url = await bundleIt(), tag = opt('--tag', 'st'), sc = +opt('--scale', 0.5), dir = path.join(ROOT, 'report/studio/krepost/stills'); fs.mkdirSync(dir, { recursive: true });
    const br = await openBrowser('chrome', { browserExecutable: B, chromiumOptions: X.chromiumOptions }); const files = [];
    for (const s of opt('--stills').split(',').map(Number)) { const c = SCENES.find((q) => s >= q.from && s < q.to) || SCENES.at(-1); const inputProps = { id: c.id, from: c.from, fps: 60 };
      const comp = await selectComposition({ serveUrl: url, id: c.id, inputProps, puppeteerInstance: br, ...X }); const f = path.join(dir, `${tag}-${s.toFixed(2)}.jpg`);
      await renderStill({ composition: comp, serveUrl: url, output: f, imageFormat: 'jpeg', jpegQuality: 88, scale: sc, frame: Math.min(comp.durationInFrames - 1, Math.round((s - c.from) * 60)), inputProps, puppeteerInstance: br, ...X }); files.push(f); }
    await br.close({ silent: true });
    const n = files.length, cols = Math.min(n, +opt('--cols', 4));
    ff([...files.flatMap((f) => ['-i', f]), '-filter_complex', files.map((_, i) => `[${i}]scale=${opt('--w', 480)}:-2,drawbox=x=iw*0.111:y=ih*0.156:w=iw*0.704:h=ih*0.49:color=0x00a0ff@0.35:t=1[s${i}]`).join(';') + ';' + (n > 1 ? files.map((_, i) => `[s${i}]`).join('') + `xstack=inputs=${n}:fill=black:layout=${files.map((_, i) => `${i % cols ? Array(i % cols).fill('w0').join('+') : 0}_${Math.floor(i / cols) ? Array(Math.floor(i / cols)).fill('h0').join('+') : 0}`).join('|')}[o]` : '[s0]null[o]'), '-map', '[o]', '-q:v', '3', path.join(dir, `${tag}-sheet.jpg`)]);
    return log('лист', path.join(dir, `${tag}-sheet.jpg`));
  }
  if (has('--cover')) { const url = await bundleIt(); const comp = await selectComposition({ serveUrl: url, id: 'cover', inputProps: {}, ...X }); await renderStill({ composition: comp, serveUrl: url, output: path.join(ROOT, 'content/out/krepost-v1-cover.jpg'), imageFormat: 'jpeg', jpegQuality: 92, frame: 0, inputProps: {}, ...X }); return log('обложка'); }
  if (!has('--no-video')) {
    const list = opt('--scenes') ? opt('--scenes').split(',') : SCENES.map((s) => s.id); const url = await bundleIt();
    for (const id of list) { const c = SCENES.find((s) => s.id === id), inputProps = { id, from: c.from, fps: draft ? 30 : 60 }; const t0 = Date.now();
      const comp = await selectComposition({ serveUrl: url, id, inputProps, ...X });
      await renderMedia({ composition: comp, serveUrl: url, codec: 'h264', outputLocation: path.join(W, id + '.mp4'), inputProps, concurrency: conc, muted: true, scale: draft ? 0.5 : 1, crf: draft ? 24 : 16, pixelFormat: 'yuv420p', colorSpace: 'bt709', imageFormat: 'jpeg', jpegQuality: draft ? 80 : 93, x264Preset: draft ? 'veryfast' : 'medium', ...X });
      log(id, comp.durationInFrames, 'кадров,', ((Date.now() - t0) / 1000).toFixed(0), 'с'); }
  }
  if (SCENES.every((s) => fs.existsSync(path.join(W, s.id + '.mp4'))) && !has('--no-join')) {
    fs.writeFileSync(path.join(W, 'list.txt'), SCENES.map((s) => `file '${s.id}.mp4'`).join('\n')); ff(['-f', 'concat', '-safe', '0', '-i', path.join(W, 'list.txt'), '-c', 'copy', path.join(W, 'video.mp4')]); log('склейка', path.join(W, 'video.mp4'));
  }
}
main().catch((e) => { console.error('ОШИБКА', e.stack || e); process.exitCode = 1; }).finally(() => { for (const p of tmps) fs.rmSync(p, { recursive: true, force: true }); process.exit(); });
