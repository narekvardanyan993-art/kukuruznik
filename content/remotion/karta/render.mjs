// Сборка приёма «живая карта»: node content/remotion/karta/render.mjs content/remotion/karta/places/<slug>.json [--out content/out/scena-karta.mp4]
//   [--concurrency 4] [--frames 0-119] [--audio-only]
// 1) временная public-папка (шрифты, зерно, фото, данные карты) — не копируем общий public/ (~1 ГБ, lessons §0)
// 2) Remotion рендерит картинку без звука, 60 к/с, 1080×1920
// 3) звук каждого движения из content/sfx по тактам timeline.mjs → сведение → −20 LUFS (без голоса), пик ≤ −1,5 dBTP
// 4) mp4 + <имя>-events.json (звуки с секундами). Временное убирается за собой; при < 10 ГБ свободно — стоп до работы.
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { createRequire } from 'module';
import { cues, timing, FPS } from './timeline.mjs';

const HERE = path.dirname(new URL(import.meta.url).pathname);
const RROOT = path.resolve(HERE, '..');          // content/remotion
const ROOT = path.resolve(RROOT, '../..');       // репозиторий
const FF = path.join(ROOT, '_bin/ffmpeg');
const req = createRequire(path.join(RROOT, 'package.json'));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const placeFile = args.find((a) => a.endsWith('.json'));
if (!placeFile) { console.error('нужен файл места: content/remotion/karta/places/<slug>.json'); process.exit(2); }
const place = JSON.parse(fs.readFileSync(path.resolve(ROOT, placeFile), 'utf8'));
const out = path.resolve(ROOT, opt('--out', 'content/out/scena-karta.mp4'));
const conc = Math.min(4, +opt('--concurrency', 4)); // Мак 8 ГБ: не больше 4 процессов
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const ff = (a) => { const r = spawnSync(FF, ['-hide_banner', '-y', ...a], { encoding: 'utf8', maxBuffer: 1 << 26 }); if (r.status) { console.error(r.stderr.slice(-2000)); throw new Error('ffmpeg ' + r.status); } return r.stderr; };

const free = fs.statfsSync(ROOT); const freeGb = (free.bavail * free.bsize) / 1e9;
if (freeGb < 10) { console.error(`мало места: ${freeGb.toFixed(1)} ГБ (< 10)`); process.exit(8); }

const T = timing(place);
const videoTmp = out.replace(/\.mp4$/, '.video.tmp.mp4');
const tmps = [];

async function renderVideo() {
  const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'karta-pub-')); tmps.push(pub);
  fs.mkdirSync(path.join(pub, 'fonts'));
  for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RROOT, 'fonts', f), path.join(pub, 'fonts', f));
  fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), path.join(pub, 'grain.png'));
  fs.copyFileSync(path.resolve(ROOT, place.photo.file), path.join(pub, 'photo.jpg'));
  fs.copyFileSync(path.resolve(ROOT, place.data || `content/remotion/karta/data/${place.slug}.json`), path.join(pub, 'karta-data.json'));
  const { bundle } = req('@remotion/bundler');
  const { selectComposition, renderMedia } = req('@remotion/renderer');
  log('бандл…');
  const serveUrl = await bundle({ entryPoint: path.join(HERE, 'index.ts'), publicDir: pub });
  tmps.push(serveUrl);
  const inputProps = { place };
  const comp = await selectComposition({ serveUrl, id: 'karta', inputProps });
  const fr = opt('--frames'); const frameRange = fr ? fr.split('-').map(Number) : null;
  log(`рендер ${comp.durationInFrames} кадров ${comp.width}×${comp.height} @${comp.fps}, процессов ${conc}`);
  let last = 0;
  await renderMedia({
    composition: comp, serveUrl, codec: 'h264', outputLocation: videoTmp, inputProps, concurrency: conc, muted: true,
    crf: 15, pixelFormat: 'yuv420p', colorSpace: 'bt709', imageFormat: 'jpeg', jpegQuality: 94, x264Preset: 'slow',
    frameRange: frameRange && frameRange.length === 2 ? frameRange : undefined,
    chromiumOptions: { gl: 'angle' },
    onProgress: ({ progress }) => { const p = Math.floor(progress * 10); if (p > last) { last = p; log(`  ${p * 10}%`); } },
  });
}

function peakDb(file) {
  const e = ff(['-i', file, '-af', 'volumedetect', '-f', 'null', '-']);
  const m = /max_volume: (-?[\d.]+) dB/.exec(e); return m ? +m[1] : -6;
}

function renderAudio(wav) {
  const list = cues(place);
  const ins = [], fl = [];
  list.forEach((c, i) => {
    const file = path.join(ROOT, 'content/sfx', c.file + '.mp3');
    if (!fs.existsSync(file)) throw new Error('нет звука ' + c.file);
    ins.push('-i', file);
    const gain = c.db - peakDb(file); // пик файла → заданный уровень
    const delayMs = Math.max(0, Math.round(c.at * 1000));
    let chain = `[${i}:a]aresample=48000,aformat=channel_layouts=stereo`;
    if (c.rate) chain += `,asetrate=${Math.round(48000 * c.rate)},aresample=48000`;
    if (c.len) chain += `,atrim=0:${c.len}`;
    if (c.fadeIn) chain += `,afade=t=in:d=${c.fadeIn}`;
    if (c.fadeOut && c.len) chain += `,afade=t=out:st=${(c.len - c.fadeOut).toFixed(3)}:d=${c.fadeOut}`;
    if (c.lp) chain += `,lowpass=f=${c.lp}:p=2,lowpass=f=${c.lp}:p=2`; // мягкий звук: срез верха (без резкого транзиента)
    // вход 20 мс — без щелчка (STUDIO §4б); мягкий звук — свой вход (attack)
    chain += `,afade=t=in:d=${c.attack ?? 0.02},volume=${gain.toFixed(2)}dB,adelay=${delayMs}|${delayMs}[a${i}]`;
    fl.push(chain);
  });
  // v2: в конце звук плавно гаснет (последние OUT с), а не обрывается
  const OUT = 0.9;
  fl.push(`${list.map((_, i) => `[a${i}]`).join('')}amix=inputs=${list.length}:normalize=0:dropout_transition=0,lowpass=f=12000,atrim=0:${T.dur},apad=whole_dur=${T.dur},afade=t=out:st=${(T.dur - OUT).toFixed(3)}:d=${OUT}:curve=qsin[mix]`);
  const mixWav = wav.replace(/\.wav$/, '.mix.wav');
  ff([...ins, '-filter_complex', fl.join(';'), '-map', '[mix]', '-ar', '48000', mixWav]);
  // громкость в два прохода, линейно: −20 LUFS (сцена без голоса), пик ≤ −1,5 dBTP
  const m1 = ff(['-i', mixWav, '-af', 'loudnorm=I=-20:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-']);
  const j = JSON.parse(m1.slice(m1.lastIndexOf('{'), m1.lastIndexOf('}') + 1));
  ff(['-i', mixWav, '-af', `loudnorm=I=-20:TP=-1.5:LRA=11:linear=true:measured_I=${j.input_i}:measured_TP=${j.input_tp}:measured_LRA=${j.input_lra}:measured_thresh=${j.input_thresh}:offset=${j.target_offset}`, '-ar', '48000', wav]);
  tmps.push(mixWav);
  return list;
}

// --stills 0,2.5,5 — только кадры PNG в report/studio/scena-karta/ (проба вида без рендера ролика)
async function stills(list) {
  const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'karta-pub-')); tmps.push(pub);
  fs.mkdirSync(path.join(pub, 'fonts'));
  for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RROOT, 'fonts', f), path.join(pub, 'fonts', f));
  fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), path.join(pub, 'grain.png'));
  fs.copyFileSync(path.resolve(ROOT, place.photo.file), path.join(pub, 'photo.jpg'));
  fs.copyFileSync(path.resolve(ROOT, place.data || `content/remotion/karta/data/${place.slug}.json`), path.join(pub, 'karta-data.json'));
  const { bundle } = req('@remotion/bundler');
  const { selectComposition, renderStill } = req('@remotion/renderer');
  const serveUrl = await bundle({ entryPoint: path.join(HERE, 'index.ts'), publicDir: pub }); tmps.push(serveUrl);
  const comp = await selectComposition({ serveUrl, id: 'karta', inputProps: { place } });
  const dir = path.join(ROOT, 'report/studio/scena-karta'); fs.mkdirSync(dir, { recursive: true });
  for (const sec of list) {
    const f = Math.min(comp.durationInFrames - 1, Math.round(sec * FPS));
    const t0 = Date.now();
    await renderStill({ composition: comp, serveUrl, output: path.join(dir, `still-${String(f).padStart(3, '0')}.png`), frame: f, inputProps: { place }, chromiumOptions: { gl: 'angle' } });
    log(`кадр ${f} (${sec} с) за ${Date.now() - t0} мс`);
  }
}

try {
  if (opt('--stills')) await stills(opt('--stills').split(',').map(Number));
  else await full();
} catch (e) { console.error('ОШИБКА', e.stack || e.message); process.exitCode = 1; }
finally { for (const p of tmps) { try { fs.rmSync(p, { recursive: true, force: true }); } catch {} } }

async function full() {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  if (!args.includes('--audio-only')) await renderVideo();
  else if (!fs.existsSync(videoTmp)) {
    // только звук: картинку берём из готового ролика
    ff(['-i', out, '-an', '-c:v', 'copy', videoTmp]);
  }
  const wav = path.join(os.tmpdir(), `karta-${process.pid}.wav`); tmps.push(wav);
  log('звук…');
  const list = renderAudio(wav);
  ff(['-i', videoTmp, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out]);
  tmps.push(videoTmp); // временная картинка без звука
  fs.writeFileSync(out.replace(/\.mp4$/, '-events.json'), JSON.stringify({ place: place.slug, fps: FPS, timing: T, sfx: list, post_credit: place.post_credit || null }, null, 1));
  // авторы фото и карты в кадре не стоят — одной строкой в подпись поста (поле post_credit файла места)
  if (place.post_credit) fs.writeFileSync(out.replace(/\.mp4$/, '-credits.txt'), place.post_credit + '\n');
  else console.warn('ВНИМАНИЕ: в файле места нет post_credit — подписи авторов для поста нет');
  const meas = ff(['-i', out, '-af', 'ebur128=peak=true', '-f', 'null', '-']);
  const I = /I:\s+(-?[\d.]+) LUFS/.exec(meas.slice(meas.lastIndexOf('Summary'))), P = /Peak:\s+(-?[\d.]+) dBFS/.exec(meas.slice(meas.lastIndexOf('Summary')));
  log(`готово: ${path.relative(ROOT, out)} · громкость ${I ? I[1] : '?'} LUFS, пик ${P ? P[1] : '?'} dBFS`);
}
