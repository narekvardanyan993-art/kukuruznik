#!/usr/bin/env node
// Монтажёр шаг 3 (Duet A, 19.12): ЗВУК ролика — голос целиком + звуки событий + музыка по дуге → wav, и сборка mp4 с картинкой.
// План звуков — sound/plan.mjs Duet B (карта events.json + events_a.json), времена — с учётом scene.at (слова голоса).
// Уровни — style/tokens.ts: звук события = пик голоса + db из events.json (−18…−12, не громче −9), вход 20 мс, срез верха 6,5 кГц;
// музыка под голосом −8 dB × уровень роли; итог — громкость −14 LUFS, пик −1 dBTP. Голос не режется и не растягивается.
//   node content/remotion/src/scenes/mix.mjs content/studio/kukuruznik-test/board.json [--video draft.mp4] [--music content/music/x.mp3]
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { planSound, checkSound, setBoardPath, STYLE } from '../sound/plan.mjs';
import { EV } from './timing.mjs';
import { starts } from './grammar.mjs';
import { sceneTimes } from './check3.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../../../..');

/** План B + сдвиги scene.at: событие X ставится в at.X, нет его — в at.X1 (слово девиза и т. п.). J-cut не трогаем. */
export const planWithAt = (b) => {
  const plan = planSound(b, EV);
  const st = starts(b), byId = new Map(b.scenes.map((s, i) => [s.id, [s, st[i]]]));
  for (const q of plan.cues) {
    const hit = byId.get(q.scene);
    if (!hit || q.jcut) continue;
    const [s, t0] = hit, at = s.at ?? {};
    const v = typeof at[q.ev] === 'number' ? at[q.ev] : typeof at[q.ev + '1'] === 'number' ? at[q.ev + '1'] : null;
    if (v != null) q.t = +(t0 + v).toFixed(3);
  }
  // событие, которое план B отбросил (время по умолчанию за концом сцены, а слово голоса поставило его внутрь), — добавить
  b.scenes.forEach((s, i) => {
    for (const [name, at] of sceneTimes(s)) {
      if (at >= s.dur || plan.cues.some((q) => q.scene === s.id && (q.ev === name || q.ev + '1' === name))) continue;
      const row = (EV.schedule[s.type] ?? []).find((r) => r[0] === name);
      if (!row) continue;
      const want = ((row.slice(3).find((o) => o.startsWith('file:')) ?? '').slice(5).split('|')[0]) || EV.categories[row[2]].files[0];
      plan.cues.push({ t: +(st[i] + at).toFixed(3), scene: s.id, ev: name, cat: row[2], file: want, rate: 1, db: EV.db[row[2]], fade: STYLE.sound.sfxFadeIn, added: true });
    }
  });
  plan.cues.sort((a, z) => a.t - z.t);
  // нет файла в content/sfx (часть звуков карты B есть только на Маке) — другой файл той же категории; С71 (не тот же, что
  // соседний) и С16 (файл с одной высотой ≤ 2 раз) — перебор файлов × высот; категории без файлов (подъём) — пропуск, в отчёт
  const have = (f) => fs.existsSync(path.join(REPO, 'content/sfx', f + '.mp3'));
  const used = new Map(), key = (q) => `${q.file}@${q.rate}`;
  plan.dropped = [];
  const kept = [];
  for (const q of plan.cues) {
    const prev = kept.length ? kept[kept.length - 1].file : null;
    const ok = (f, r) => have(f) && f !== prev && (used.get(`${f}@${r}`) ?? 0) < EV.limits.sameMax;
    if (!ok(q.file, q.rate)) {
      const files = (EV.categories[q.cat]?.files ?? []).filter(have);
      const cand = [q.file, ...files].flatMap((f) => EV.limits.rates.map((r) => [f, r])).find(([f, r]) => ok(f, r));
      if (!cand) { plan.dropped.push(`${q.scene} ${q.ev} (${q.file})`); continue; }
      if (cand[0] !== q.file) q.swapped = q.file;
      [q.file, q.rate] = cand;
    }
    used.set(key(q), (used.get(key(q)) ?? 0) + 1);
    kept.push(q);
  }
  plan.cues = kept;
  return plan;
};

const peakDb = (f) => {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', f, '-af', 'volumedetect', '-f', 'null', '-'], { encoding: 'utf8' });
  const m = /max_volume: ([-\d.]+) dB/.exec(r.stderr), n = /mean_volume: ([-\d.]+) dB/.exec(r.stderr);
  return { peak: m ? +m[1] : 0, mean: n ? +n[1] : -20 };
};

export const mix = (boardPath, opts = {}) => {
  const b = JSON.parse(fs.readFileSync(boardPath, 'utf8'));
  setBoardPath(boardPath);
  const plan = planWithAt(b);
  const bad = checkSound(b, plan, EV);
  // длина звука = длина картинки: сумма сцен, но не короче видео (кадры округляются вверх) — иначе хвост добивается нулём (П44)
  const total = Math.max(b.scenes.reduce((a, s) => a + s.dur, 0), opts.minTotal ?? 0);
  const voice = path.join(REPO, b.voice.mp3);
  const V = peakDb(voice);
  const inputs = ['-i', voice], fl = [];
  // +1,5 с запаса: loudnorm не отдаёт последние ~0,6 с буфера — режем по total уже после него, тогда в конце нет нуля (П44)
  fl.push(`[0:a]aresample=48000,apad=whole_dur=${(total + 1.5).toFixed(3)}[v]`);
  const files = [...new Set(plan.cues.map((q) => q.file))], idx = new Map();
  files.forEach((f, i) => { inputs.push('-i', path.join(REPO, 'content/sfx', f + '.mp3')); idx.set(f, i + 1); });
  const P = new Map(files.map((f) => [f, peakDb(path.join(REPO, 'content/sfx', f + '.mp3'))]));
  const labels = [];
  plan.cues.forEach((q, i) => {
    const g = V.peak + q.db - P.get(q.file).peak;   // пик звука = пик голоса + db
    const rate = q.rate ?? 1;
    fl.push(`[${idx.get(q.file)}:a]aresample=48000,asetrate=${Math.round(48000 * rate)},aresample=48000,afade=t=in:d=${STYLE.sound.sfxFadeIn},lowpass=f=${STYLE.sound.sfxLowpass},volume=${g.toFixed(2)}dB,adelay=${Math.max(0, Math.round(q.t * 1000))}:all=1[q${i}]`);
    labels.push(`[q${i}]`);
  });
  const music = opts.music ?? 'content/music/stone-and-light.mp3';
  let mus = '';
  if (music && fs.existsSync(path.join(REPO, music))) {
    const M = peakDb(path.join(REPO, music));
    inputs.push('-i', path.join(REPO, music));
    const base = V.mean + STYLE.sound.musicUnderVoiceDb - M.mean;
    const arc = plan.music.length ? plan.music : [{ t: 0, level: 0.6 }];
    // уровень роли держится до следующей роли; на склейке ролей — плавно 0,4 с
    let expr = `${arc[0].level}`;
    for (let k = 1; k < arc.length; k++) expr = `if(lt(t,${arc[k].t - 0.2}),${expr},if(lt(t,${arc[k].t + 0.2}),${arc[k - 1].level}+(${arc[k].level}-${arc[k - 1].level})*(t-${arc[k].t - 0.2})/0.4,${arc[k].level}))`;
    fl.push(`[${files.length + 1}:a]aresample=48000,atrim=0:${(total + 1.5).toFixed(3)},volume=${base.toFixed(2)}dB,volume='${expr}':eval=frame,afade=t=in:d=0.4,afade=t=out:st=${(total - 1.0).toFixed(3)}:d=1.25[m]`);  // П44: музыка не доходит до нуля в последнем кадре (иначе цифровая тишина ≥ 2 кадров)
    mus = '[m]';
  }
  fl.push(`[v]${labels.join('')}${mus}amix=inputs=${1 + labels.length + (mus ? 1 : 0)}:normalize=0:duration=first,loudnorm=I=${STYLE.sound.voiceLufs}:TP=${STYLE.sound.truePeak}:LRA=11,aresample=48000[out]`);
  const out = opts.out ?? boardPath.replace(/board\.json$/, '') + 'mix.wav';
  const ff = fs.mkdtempSync('/tmp/mix-');
  fs.writeFileSync(path.join(ff, 'f.txt'), fl.join(';\n'));
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...inputs, '-filter_complex_script', path.join(ff, 'f.txt'), '-map', '[out]', '-ar', '48000', out], { stdio: 'inherit' });
  // однопроходный loudnorm недобирает громкость на коротком ролике: замер → добор усилением с лимитером (пик ≤ −1,2 dBFS)
  let loud = null;
  if (r.status === 0) {
    const m = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', out, '-af', 'ebur128=peak=true', '-f', 'null', '-'], { encoding: 'utf8' }).stderr;
    const I = +(/I:\s+([-\d.]+) LUFS/.exec(m.slice(m.lastIndexOf('Summary')))?.[1] ?? STYLE.sound.voiceLufs);
    const gain = STYLE.sound.voiceLufs - I;
    // второй проход всегда: добор громкости (если нужен) и точная длина = total (в одном проходе с loudnorm -t режет короче, П44)
    const tmp = out.replace(/\.wav$/, '.pre.wav');
    fs.renameSync(out, tmp);
    const af = gain > 0.3 ? `volume=${gain.toFixed(2)}dB,alimiter=limit=0.87:attack=2:release=60:level=disabled` : 'anull';
    spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', tmp, '-af', af, '-ar', '48000', '-t', total.toFixed(3), out]);
    fs.rmSync(tmp);
    loud = { before: I, gain: +gain.toFixed(2) };
  }
  return { plan, bad, out, ok: r.status === 0, total, loud };
};

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const argv = process.argv.slice(2), opt = (n) => { const i = argv.indexOf(n); return i >= 0 ? argv[i + 1] : undefined; };
  const bp = path.resolve(argv.find((a) => a.endsWith('board.json')));
  const b = JSON.parse(fs.readFileSync(bp, 'utf8'));
  const OUT = path.join(REPO, 'content/out/studio', b.name);
  fs.mkdirSync(OUT, { recursive: true });
  const vid = opt('--video');
  const vdur = vid ? +spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path.resolve(vid)], { encoding: 'utf8' }).stdout.trim() || 0 : 0;
  const res = mix(bp, { out: path.join(OUT, `${b.name}-mix.wav`), music: opt('--music'), minTotal: vdur });
  for (const q of res.plan.cues) console.log(`${q.t.toFixed(2).padStart(6)} с  ${String(q.scene).padEnd(6)} ${q.ev.padEnd(12)} ${q.file}${q.rate !== 1 ? ' ×' + q.rate : ''} ${q.db} dB${q.jcut ? ' J-cut' : ''}`);
  for (const m of res.bad) console.log('КРАСНЫЙ ' + m);
  for (const m of res.plan.dropped ?? []) console.log('без звука (нет файла категории): ' + m);
  const video = opt('--video');
  if (res.ok && video) {
    const mp4 = path.join(OUT, `${b.name}.mp4`);
    spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', path.resolve(video), '-i', res.out, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-af', 'apad', '-t', res.total.toFixed(3), '-movflags', '+faststart', mp4], { stdio: 'inherit' });
    console.log('ролик:', path.relative(REPO, mp4));
  }
  process.exit(res.ok && !res.bad.length ? 0 : 1);
}
