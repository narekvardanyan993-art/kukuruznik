// Сборка крючка 5 «По образцу»: node content/remotion/obrazec/render.mjs [--out content/out/krepost-hook-5.mp4] [--concurrency 4]
//   [--stills 0.3,1.2,3.4,5.4,6.9 --tag r1] (PNG + лист в report/obrazec/) [--audio-only] [--frames 0-120]
// Картинка — Remotion (2D: DOM/SVG), 60 к/с, 1080×1920; звук — голос krepost-v1 (паузы как у крючков karta/hook) + content/sfx,
// −14 LUFS, пик ≤ −1,5 dBTP. Временная public-папка (общий public/ ~1 ГБ не копируется) убирается за собой; < 10 ГБ — стоп.
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { createRequire } from 'module';
import { cues, FPS, DUR, VO_KEEP, VO_FILE, T } from './time.mjs';

const HERE = path.dirname(new URL(import.meta.url).pathname);
const RROOT = path.resolve(HERE, '..');      // content/remotion
const ROOT = path.resolve(RROOT, '../..');
const FF = path.join(ROOT, '_bin/ffmpeg');
const req = createRequire(path.join(RROOT, 'package.json'));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const out = path.resolve(ROOT, opt('--out', 'content/out/krepost-hook-5.mp4'));
const conc = Math.min(4, +opt('--concurrency', 4)); // не больше 4 процессов
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const ff = (a) => { const r = spawnSync(FF, ['-hide_banner', '-y', ...a], { encoding: 'utf8', maxBuffer: 1 << 26 }); if (r.status) { console.error(r.stderr.slice(-2000)); throw new Error('ffmpeg ' + r.status); } return r.stderr; };

const st = fs.statfsSync(ROOT); const freeGb = (st.bavail * st.bsize) / 1e9;
if (freeGb < 10) { console.error(`мало места: ${freeGb.toFixed(1)} ГБ (< 10)`); process.exit(8); }

const tmps = [];
const videoTmp = out.replace(/\.mp4$/, '.video.tmp.mp4');

async function bundleIt() {
  const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'obrazec-pub-')); tmps.push(pub);
  fs.mkdirSync(path.join(pub, 'fonts'));
  for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerifArmenian-var.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RROOT, 'fonts', f), path.join(pub, 'fonts', f));
  fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), path.join(pub, 'grain.png'));
  // план крепости 1827 (Commons, общественное достояние; 390×441) — увеличен ×3 lanczos с лёгкой резкостью, чтобы гравюра не мылилась
  ff(['-i', path.join(HERE, 'assets/plan1827.png'), '-vf', 'scale=iw*3:ih*3:flags=lanczos,unsharp=5:5:0.6', path.join(pub, 'plan1827.png')]);
  const { bundle } = req('@remotion/bundler');
  log('бандл…');
  const serveUrl = await bundle({ entryPoint: path.join(HERE, 'index.ts'), publicDir: pub });
  tmps.push(serveUrl);
  return serveUrl;
}

async function renderVideo() {
  const serveUrl = await bundleIt();
  const { selectComposition, renderMedia } = req('@remotion/renderer');
  const comp = await selectComposition({ serveUrl, id: 'obrazec' });
  const fr = opt('--frames'); const frameRange = fr ? fr.split('-').map(Number) : null;
  log(`рендер obrazec: ${comp.durationInFrames} кадров ${comp.width}×${comp.height} @${comp.fps}, процессов ${conc}`);
  let last = 0;
  await renderMedia({
    composition: comp, serveUrl, codec: 'h264', outputLocation: videoTmp, concurrency: conc, muted: true,
    crf: 15, pixelFormat: 'yuv420p', colorSpace: 'bt709', imageFormat: 'jpeg', jpegQuality: 94, x264Preset: 'slow',
    timeoutInMilliseconds: 120000, frameRange,
    onProgress: ({ progress }) => { const p = Math.floor(progress * 20); if (p > last) { last = p; log(`  ${p * 5}%`); } },
  });
}

async function stills(list) {
  const serveUrl = await bundleIt();
  const { selectComposition, renderStill } = req('@remotion/renderer');
  const comp = await selectComposition({ serveUrl, id: 'obrazec' });
  const dir = path.join(ROOT, 'report/obrazec'); fs.mkdirSync(dir, { recursive: true });
  const tag = opt('--tag', 'sheet');
  const files = [];
  for (const sec of list) {
    const f = Math.min(comp.durationInFrames - 1, Math.round(sec * FPS));
    const fn = path.join(dir, `h5-${tag}-${String(f).padStart(3, '0')}.png`); files.push(fn);
    await renderStill({ composition: comp, serveUrl, output: fn, frame: f, timeoutInMilliseconds: 120000 });
    log(`кадр ${f} (${sec} с)`);
  }
  const sheet = path.join(dir, `h5-${tag}.jpg`);
  const cols = Math.min(7, files.length), rows = Math.ceil(files.length / cols);
  const sc = files.map((_, i) => `[${i}]drawbox=x=120:y=300:w=760:h=940:color=0x00a0ff@0.5:t=3,scale=240:-1[s${i}]`).join(';');
  const pads = [];
  for (let i = files.length; i < cols * rows; i++) pads.push(`color=c=black:s=240x426:d=1[p${i}]`);
  const all = files.map((_, i) => `[s${i}]`).concat(pads.map((_, j) => `[p${files.length + j}]`)).join('');
  const fc = `${sc}${pads.length ? ';' + pads.join(';') : ''};${all}xstack=inputs=${cols * rows}:layout=${Array.from({ length: cols * rows }, (_, i) => `${(i % cols) * 240}_${Math.floor(i / cols) * 426}`).join('|')}`;
  ff([...files.flatMap((f) => ['-i', f]), '-filter_complex', files.length > 1 ? fc : sc.replace('[s0]', ''), '-frames:v', '1', '-q:v', '3', sheet]);
  log('лист', path.relative(ROOT, sheet));
}

function peakDb(file) { const e = ff(['-i', file, '-af', 'volumedetect', '-f', 'null', '-']); const m = /max_volume: (-?[\d.]+) dB/.exec(e); return m ? +m[1] : -6; }

function voice(wav) {
  const src = path.join(ROOT, VO_FILE);
  const parts = VO_KEEP.map(([a, b], i) => `[0:a]atrim=${a}:${b},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.015,afade=t=out:st=${(b - a - 0.015).toFixed(3)}:d=0.015[v${i}]`);
  ff(['-i', src, '-filter_complex', `${parts.join(';')};${VO_KEEP.map((_, i) => `[v${i}]`).join('')}concat=n=${VO_KEEP.length}:v=0:a=1[vo]`, '-map', '[vo]', '-ar', '48000', wav]);
}

function renderAudio(wav) {
  const vo = wav.replace(/\.wav$/, '.vo.wav'); voice(vo); tmps.push(vo);
  const list = cues();
  const ins = ['-i', vo], fl = [`[0:a]volume=${(-3 - peakDb(vo)).toFixed(2)}dB[a0]`];
  list.forEach((c, j) => {
    const i = j + 1;
    const file = path.join(ROOT, 'content/sfx', c.file + '.mp3');
    if (!fs.existsSync(file)) throw new Error('нет звука ' + c.file);
    ins.push('-i', file);
    const gain = c.db - peakDb(file);
    const delayMs = Math.max(0, Math.round(c.at * 1000));
    let ch = `[${i}:a]aresample=48000,aformat=channel_layouts=stereo`;
    if (c.rate) ch += `,asetrate=${Math.round(48000 * c.rate)},aresample=48000`;
    if (c.lp) ch += `,lowpass=f=${c.lp},lowpass=f=${c.lp}`;
    if (c.len) ch += `,atrim=0:${c.len.toFixed(3)}`;
    if (c.fadeIn) ch += `,afade=t=in:d=${c.fadeIn}`;
    if (c.fadeOut && c.len) ch += `,afade=t=out:st=${(c.len - c.fadeOut).toFixed(3)}:d=${c.fadeOut}`;
    ch += `,afade=t=in:d=0.02,volume=${gain.toFixed(2)}dB,adelay=${delayMs}|${delayMs}[a${i}]`;
    fl.push(ch);
  });
  const n = list.length + 1;
  fl.push(`${Array.from({ length: n }, (_, i) => `[a${i}]`).join('')}amix=inputs=${n}:normalize=0:dropout_transition=0,lowpass=f=12000,atrim=0:${DUR},apad=whole_dur=${DUR},afade=t=out:st=${(DUR - 0.12).toFixed(3)}:d=0.12[mix]`);
  const mix = wav.replace(/\.wav$/, '.mix.wav'); tmps.push(mix);
  ff([...ins, '-filter_complex', fl.join(';'), '-map', '[mix]', '-ar', '48000', mix]);
  const m1 = ff(['-i', mix, '-af', 'loudnorm=I=-14:TP=-1.8:LRA=11:print_format=json', '-f', 'null', '-']);
  const j = JSON.parse(m1.slice(m1.lastIndexOf('{'), m1.lastIndexOf('}') + 1));
  ff(['-i', mix, '-af', `loudnorm=I=-14:TP=-1.8:LRA=11:linear=true:measured_I=${j.input_i}:measured_TP=${j.input_tp}:measured_LRA=${j.input_lra}:measured_thresh=${j.input_thresh}:offset=${j.target_offset}`, '-ar', '48000', wav]);
  return list;
}

async function full() {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  if (!args.includes('--audio-only')) await renderVideo();
  else if (!fs.existsSync(videoTmp)) ff(['-i', out, '-an', '-c:v', 'copy', videoTmp]);
  if (opt('--frames')) { fs.renameSync(videoTmp, out); log('кусок без звука:', path.relative(ROOT, out)); return; }
  const wav = path.join(os.tmpdir(), `obrazec-${process.pid}.wav`); tmps.push(wav);
  log('звук…');
  const list = renderAudio(wav);
  ff(['-i', videoTmp, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out]);
  tmps.push(videoTmp);
  fs.writeFileSync(out.replace(/\.mp4$/, '-events.json'), JSON.stringify({ hook: 5, fps: FPS, dur: DUR, events: T, vo_keep: VO_KEEP, sfx: list }, null, 1));
  const meas = ff(['-i', out, '-af', 'ebur128=peak=true', '-f', 'null', '-']);
  const s = meas.slice(meas.lastIndexOf('Summary'));
  log(`готово: ${path.relative(ROOT, out)} · ${(/I:\s+(-?[\d.]+) LUFS/.exec(s) || [])[1]} LUFS, пик ${(/Peak:\s+(-?[\d.]+) dBFS/.exec(s) || [])[1]} dBFS`);
}

try {
  if (opt('--stills')) await stills(opt('--stills').split(',').map(Number));
  else await full();
} catch (e) { console.error('ОШИБКА', e.stack || e.message); process.exitCode = 1; }
finally { for (const p of tmps) { try { fs.rmSync(p, { recursive: true, force: true }); } catch {} } }
