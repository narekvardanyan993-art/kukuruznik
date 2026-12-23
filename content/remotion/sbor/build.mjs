// Одна команда сборки ролика нового вида (живые съёмки + старые снимки + карта + текст):
//   node content/remotion/sbor/build.mjs content/remotion/sbor/<ролик>.json [--stills 0.5,3.2] [--concurrency 4] [--force]
// 1) каждый снимок и съёмка → tools/kadr.py whole (целиком, один вид, 60 к/с; отказ kadr — сборка стоп)
// 2) plan.mjs: время планов по словам голоса, переходы студии (pairs.json) 0,3–0,5 с, раскладка в окне смысла, субтитры по словам; красное — стоп
// 3) Remotion рендерит картинку без звука (≤ 4 процессов), 1080×1920, 60 к/с
// 4) звук — рецепт tools/sound_system.py (каждое появление и уход — мягкий звук; голос ровный) → mp4 + -events.json
// 5) проверка выхода: 1080×1920, 60 к/с, длина; лист 12 кадров report/sbor/<имя>/sheet.jpg; авторы снимков — <имя>-credits.txt (в кадр не идут)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { buildPlan, soundEvents, moveStart } from './plan.mjs';

const HERE = path.dirname(new URL(import.meta.url).pathname);
const RROOT = path.resolve(HERE, '..');
const ROOT = path.resolve(RROOT, '../..');
const FF = path.join(ROOT, '_bin/ffmpeg'), FP = path.join(ROOT, '_bin/ffprobe');
const req = createRequire(path.join(RROOT, 'package.json'));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const descFile = args.find((a) => a.endsWith('.json'));
if (!descFile) { console.error('нужен файл описания ролика: content/remotion/sbor/<ролик>.json'); process.exit(2); }
const desc = JSON.parse(fs.readFileSync(path.resolve(ROOT, descFile), 'utf8'));
const out = path.resolve(ROOT, desc.out || `content/out/${desc.name}.mp4`);
const rep = path.join(ROOT, 'report/sbor', desc.name);
const conc = Math.min(4, +opt('--concurrency', 4)); // Мак 8 ГБ: не больше 4 процессов
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const run = (cmd, a, o = {}) => { const r = spawnSync(cmd, a, { encoding: 'utf8', maxBuffer: 1 << 26, ...o }); return r; };

const freeGb = (() => { const f = fs.statfsSync(ROOT); return (f.bavail * f.bsize) / 1e9; })();
if (freeGb < 10) { console.error(`мало места: ${freeGb.toFixed(1)} ГБ (< 10)`); process.exit(8); }

const tmps = [];
const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'sbor-pub-')); tmps.push(pub);
fs.mkdirSync(path.join(rep, 'kadr'), { recursive: true });

function prepare() {
  fs.mkdirSync(path.join(pub, 'fonts'));
  for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RROOT, 'fonts', f), path.join(pub, 'fonts', f));
  fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), path.join(pub, 'grain.png'));
  let prev = null;
  const credits = [];
  for (const p of desc.plans) {
    if (p.kind === 'photo' || p.kind === 'video') {
      const ext = p.kind === 'video' ? 'mp4' : 'png';
      const o = path.join(pub, `p-${p.id}.${ext}`);
      const a = ['tools/kadr.py', 'whole', path.resolve(ROOT, p.src), '--out', o, '--trim', (p.trim || [0, 0, 0, 0]).join(',')];
      if (p.kind === 'video') a.push('--start', String(p.start ?? 0), '--len', String(p.len ?? p.dur ?? 2.5));
      if (prev) a.push('--prev', prev);
      const r = run('python3', a, { cwd: ROOT });
      process.stdout.write(r.stdout);
      fs.copyFileSync(o + '.json', path.join(rep, 'kadr', `${p.id}.json`));
      if (r.status) { console.error(`kadr отказал план ${p.id}:`, r.stderr.slice(-600)); process.exit(3); }
      const k = JSON.parse(fs.readFileSync(o + '.json', 'utf8'));
      p.size = k.trimmed; p.file = path.basename(o); prev = o + '.json';
      if (p.credit) credits.push(p.credit);
    }
    if (p.kind === 'map') {
      const pl = JSON.parse(fs.readFileSync(path.resolve(ROOT, p.place), 'utf8'));
      fs.copyFileSync(path.resolve(ROOT, pl.data || `content/remotion/karta/data/${pl.slug}.json`), path.join(pub, 'karta-data.json'));
      fs.copyFileSync(path.resolve(ROOT, pl.photo.file), path.join(pub, 'photo.jpg'));
      p.placeObj = { ...pl, timing: { ...(pl.timing || {}), ...(p.timing || {}) } };
      if (pl.post_credit) credits.push(pl.post_credit);
    }
  }
  return credits;
}

async function renderVideo(plan, file) {
  const { bundle } = req('@remotion/bundler');
  const { selectComposition, renderMedia, renderStill } = req('@remotion/renderer');
  log('бандл…');
  const serveUrl = await bundle({ entryPoint: path.join(HERE, 'index.ts'), publicDir: pub }); tmps.push(serveUrl);
  const inputProps = { plan };
  const comp = await selectComposition({ serveUrl, id: 'sbor', inputProps });
  if (opt('--stills')) {
    for (const sec of opt('--stills').split(',').map(Number)) {
      const f = Math.min(comp.durationInFrames - 1, Math.round(sec * 60));
      const o = path.join(rep, `still-${String(f).padStart(4, '0')}.png`);
      await renderStill({ composition: comp, serveUrl, output: o, frame: f, inputProps, chromiumOptions: { gl: 'angle' } });
      log('кадр', path.relative(ROOT, o));
    }
    return false;
  }
  log(`рендер ${comp.durationInFrames} кадров ${comp.width}×${comp.height} @${comp.fps}, процессов ${conc}`);
  let last = 0;
  await renderMedia({
    composition: comp, serveUrl, codec: 'h264', outputLocation: file, inputProps, concurrency: conc, muted: true,
    crf: 15, pixelFormat: 'yuv420p', colorSpace: 'bt709', imageFormat: 'jpeg', jpegQuality: 94, x264Preset: 'slow',
    chromiumOptions: { gl: 'angle' },
    onProgress: ({ progress }) => { const p = Math.floor(progress * 10); if (p > last) { last = p; log(`  ${p * 10}%`); } },
  });
  return true;
}

function sound(plan, video) {
  const S = desc.sound || {};
  const recipe = {
    name: desc.name, video, out: path.relative(ROOT, out), dur: plan.dur,
    voice: desc.voice?.file ? { file: desc.voice.file, peak_db: -3 } : null,
    params: { ...(S.target_lufs != null ? { target_lufs: S.target_lufs } : {}), ...(S.ref_dbfs != null ? { ref_dbfs: S.ref_dbfs } : {}) },
    events: soundEvents(plan, desc),
  };
  const rf = path.join(rep, 'sound.json');
  fs.writeFileSync(rf, JSON.stringify(recipe, null, 1));
  log('звук: рецепт', path.relative(ROOT, rf), `(${recipe.events.length} событий)`);
  const r = run('python3', ['tools/sound_system.py', 'recipe', rf], { cwd: ROOT });
  process.stdout.write(r.stdout); if (r.status) process.stderr.write(r.stderr.slice(-1500));
  return r.status;
}

function verify(plan) {
  const r = run(FP, ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration', '-of', 'json', out]);
  const j = JSON.parse(r.stdout), s = j.streams[0];
  const [n, d] = s.r_frame_rate.split('/').map(Number), fps = n / d, len = +j.format.duration;
  const bad = [];
  if (s.width !== 1080 || s.height !== 1920) bad.push(`размер ${s.width}×${s.height}`);
  if (Math.abs(fps - 60) > 0.01) bad.push(`${fps} к/с`);
  if (Math.abs(len - plan.dur) > 0.1) bad.push(`длина ${len} при плане ${plan.dur}`);
  const F = Math.round(plan.dur * 60), step = Math.max(1, Math.floor(F / 12));
  run(FF, ['-v', 'error', '-y', '-i', out, '-vf', `select='not(mod(n\\,${step}))',scale=270:-2,tile=6x2:padding=6:color=white`, '-frames:v', '1', path.join(rep, 'sheet.jpg')]);
  log(`выход: ${s.width}×${s.height}, ${fps} к/с, ${len.toFixed(2)} с; лист ${path.relative(ROOT, path.join(rep, 'sheet.jpg'))}`);
  return bad;
}

try {
  const credits = prepare();
  const plan = buildPlan(desc);
  for (const q of plan.plans) if (q.move) q.move = { ...q.move, t0: moveStart(q, plan) };
  for (const w of plan.warn) log('внимание:', w);
  for (const c of plan.cuts) log(`склейка ${c.at} ${c.from} → ${c.to}: ${c.kind} ${c.dur} с — ${c.why}`);
  if (plan.bad.length && !args.includes('--force')) { console.error('КРАСНОЕ плана:\n  ' + plan.bad.join('\n  ')); process.exit(1); }
  fs.writeFileSync(path.join(rep, 'plan.json'), JSON.stringify(plan, null, 1));
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const vtmp = path.join(os.tmpdir(), `sbor-${process.pid}.video.mp4`); tmps.push(vtmp);
  if (await renderVideo(plan, vtmp)) {
    const st = sound(plan, vtmp);
    const bad = verify(plan);
    fs.writeFileSync(out.replace(/\.mp4$/, '-credits.txt'), credits.join('\n') + '\n');
    if (st || bad.length) { console.error('КРАСНОЕ:', bad.join('; ') || 'звук (см. -events.json)'); process.exitCode = 1; }
    else log(`готово: ${path.relative(ROOT, out)}`);
  }
} catch (e) { console.error('ОШИБКА', e.stack || e.message); process.exitCode = 1; }
finally { for (const p of tmps) { try { fs.rmSync(p, { recursive: true, force: true }); } catch {} } }
