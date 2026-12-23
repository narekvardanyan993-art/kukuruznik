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
import { buildPlan, soundEvents, moveStart, STAGE } from './plan.mjs';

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

// размер снимка или съёмки целиком (до кадрирования): кадрирование под карточку считает plan.mjs
function mediaSize(src) {
  const r = run(FP, ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'json', path.resolve(ROOT, src)]);
  const s = JSON.parse(r.stdout || '{}').streams?.[0];
  if (!s) { console.error(`не читается ${src}`); process.exit(3); }
  return [s.width, s.height];
}

/** Мир ролика: данные карты всех мест в одних координатах (метры от первого места). Широкие дороги, реки и парки — первого места; кварталы — каждого. */
function worldData(places) {
  const out = { roads: [], water: [], parks: [], streets: [], buildings: [] };
  const done = [];   // уже взятые кварталы: [x, y, радиус] — дома на пересечении не дублируются
  places.forEach((pl, i) => {
    const d = JSON.parse(fs.readFileSync(path.resolve(ROOT, pl.data), 'utf8'));
    // dox/doy — данные сняты вокруг соседней точки (place.data_origin): сдвиг к месту
    const ox = pl.x + (pl.dox ?? 0), oy = pl.y + (pl.doy ?? 0);
    const sh = (p) => p.map(([x, y]) => [+(x + ox).toFixed(1), +(y + oy).toFixed(1)]);
    const taken = (w) => done.some(([x, y, r]) => Math.hypot(w[0] - x, w[1] - y) < r);
    if (i === 0) { out.roads = d.roads.map((r) => ({ r: r.r, p: sh(r.p) })); out.water = d.water.map((w) => ({ ...w, p: sh(w.p) })); out.parks = d.parks.map((w) => ({ ...w, p: sh(w.p) })); }
    out.streets.push(...d.streets.filter((s) => s.r !== 9).map((s) => ({ r: s.r, p: sh(s.p) })).filter((s) => !s.p.every(taken)));
    out.buildings.push(...d.buildings.map((b) => ({ lv: b.lv, c: sh([b.c])[0], p: sh(b.p) })).filter((b) => !taken(b.c)));
    done.push([pl.x, pl.y, d.near_m ?? 650]);
  });
  return out;
}

function prepare() {
  fs.mkdirSync(path.join(pub, 'fonts'));
  for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RROOT, 'fonts', f), path.join(pub, 'fonts', f));
  fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), path.join(pub, 'grain.png'));
  for (const p of desc.plans) if ((p.kind === 'photo' || p.kind === 'video' || (STAGE.has(p.kind) && p.src)) && !p.same_as) p.size = mediaSize(p.src);
  for (const p of desc.plans) {
    if (p.kind === 'quiet' && p.live?.src) p.live.size = mediaSize(p.live.src);
    if (p.kind === 'desk') for (const it of p.items || []) it.size = mediaSize(it.src);
  }
}

/** Снимки и съёмки → kadr.py (вид content/look/kadr.json): карточка — whole с кадрированием plan.mjs под её размер; full — one (1080×1920 вокруг poi). */
function kadrAll(plan) {
  let prev = null;
  const credits = [];
  for (const q of plan.plans) {
    if (!(q.kind === 'photo' || q.kind === 'video') || q.same_as) continue;
    const ext = q.kind === 'video' ? 'mp4' : 'png';
    const o = path.join(pub, `p-${q.id}.${ext}`);
    let a;
    if (q.full) a = ['tools/kadr.py', 'one', path.resolve(ROOT, q.src), '--out', o, '--poi', (q.poi || [0.5, 0.5]).join(','), '--start', String(q.start_s ?? q.from ?? 0), '--len', String(q.len ?? q.dur ?? 2.5)];
    else {
      a = ['tools/kadr.py', 'whole', path.resolve(ROOT, q.src), '--out', o, '--trim', q.kadrTrim.join(','), '--box', `${q.rect.w},${q.rect.h}`];
      if (q.kind === 'video') a.push('--start', String(q.from ?? 0), '--len', String(q.len ?? q.dur ?? 2.5));
    }
    if (prev) a.push('--prev', prev);
    const r = run('python3', a, { cwd: ROOT });
    process.stdout.write(r.stdout);
    if (fs.existsSync(o + '.json')) fs.copyFileSync(o + '.json', path.join(rep, 'kadr', `${q.id}.json`));
    if (r.status) { console.error(`kadr отказал план ${q.id}:`, (r.stdout + r.stderr).slice(-600)); process.exit(3); }
    q.file = path.basename(o); prev = o + '.json';
    if (q.credit) credits.push(q.credit);
    if (q.pair) {
      // главный кадр: снимок B (во время сноса) кладётся в кадр A по маленькой церкви (tools/align_pair.py, промах главной точки ≤ 0,25 % ширины),
      // потом kadr с тем же обрезом и подгонкой к A — оба снимка одного вида, точка в точку
      const al = path.join(pub, `al-${q.id}.png`);
      const ra = run('python3', ['tools/align_pair.py', path.resolve(ROOT, q.src), path.resolve(ROOT, q.pair.src), '--pts', path.resolve(ROOT, q.pair.align), '--out', al,
        '--check', path.join(rep, 'kadr', `${q.id}-align.jpg`)], { cwd: ROOT });
      process.stdout.write(ra.stdout);
      if (fs.existsSync(al + '.json')) fs.copyFileSync(al + '.json', path.join(rep, 'kadr', `${q.id}-align.json`));
      if (ra.status) { console.error(`совмещение отказало план ${q.id}:`, (ra.stdout + ra.stderr).slice(-600)); process.exit(3); }
      const o2 = path.join(pub, `p-${q.id}-b.png`);
      const rb = run('python3', ['tools/kadr.py', 'whole', al, '--out', o2, '--trim', q.kadrTrim.join(','), '--box', `${q.rect.w},${q.rect.h}`, '--prev', o + '.json'], { cwd: ROOT });
      process.stdout.write(rb.stdout);
      if (rb.status) { console.error(`kadr отказал второй снимок плана ${q.id}:`, (rb.stdout + rb.stderr).slice(-600)); process.exit(3); }
      q.file2 = path.basename(o2);
      if (q.pair.credit) credits.push(q.pair.credit);
    }
  }
  // снег поверх снимка — только снежинки съёмки (kadr flakes, без фона); штукатурка — съёмка целиком под карточку (kadr whole, вид как у снимка)
  for (const q of plan.plans) {
    if (q.snow && q.rect) {
      const o = path.join(pub, `snow-${q.id}.mp4`);
      const r = run('python3', ['tools/kadr.py', 'flakes', path.resolve(ROOT, q.snow.src), '--out', o, '--start', String(q.snow.from ?? 0), '--len', String(q.snow.len ?? 8),
        '--box', `${q.rect.w},${q.rect.h}`], { cwd: ROOT });
      process.stdout.write(r.stdout);
      if (fs.existsSync(o + '.json')) fs.copyFileSync(o + '.json', path.join(rep, 'kadr', `${q.id}-snow.json`));
      if (r.status) { console.error(`kadr отказал снег плана ${q.id}:`, (r.stdout + r.stderr).slice(-600)); process.exit(3); }
      q.snowFile = path.basename(o);
      if (q.snow.credit) credits.push(q.snow.credit);
    }
    for (const key of ['move', 'move2']) {
      const m = q[key];
      if (m?.type !== 'plaster' || !q.rect) continue;
      // неподвижная известь (проход 8): мелкая фактура одного кадра съёмки на светлом тоне снимка карточки + его зерно (kadr wall)
      const o = path.join(pub, `plaster-${q.id}.png`), pj = path.join(pub, `plaster-${q.id}-path.json`);
      fs.writeFileSync(pj, JSON.stringify(m.path));
      const args2 = ['tools/kadr.py', 'wall', path.resolve(ROOT, m.src), '--out', o, '--at', String(m.from ?? 0),
        '--photo', path.join(pub, `p-${q.same_as ?? q.id}.png`), '--path', pj, '--box', `${q.rect.w},${q.rect.h}`];
      const r = run('python3', args2, { cwd: ROOT });
      process.stdout.write(r.stdout);
      if (fs.existsSync(o + '.json')) fs.copyFileSync(o + '.json', path.join(rep, 'kadr', `${q.id}-plaster.json`));
      if (r.status) { console.error(`kadr отказал штукатурку плана ${q.id}:`, (r.stdout + r.stderr).slice(-600)); process.exit(3); }
      q[key] = { ...m, file: path.basename(o) };
      if (m.credit) credits.push(m.credit);
    }
  }
  for (const q of plan.plans) {
    if (!q.same_as) continue;
    const o = plan.plans.find((x) => x.id === q.same_as);
    q.file = q.layer === 'b' ? o.file2 : o.file;
    if (o.file2) q.file2 = o.file2;   // второй снимок пары — для «проступает изнутри» (outline.inside)
  }
  prepStages(plan, credits);
  for (const p of plan.places) if (p.post_credit && !credits.includes(p.post_credit)) credits.push(p.post_credit);
  fs.writeFileSync(path.join(pub, 'mir-data.json'), JSON.stringify(worldData(plan.places)));
  return credits;
}

/** Приёмы 24.12: материал каждой сцены — настоящий снимок через kadr (тот же вид), потом tools/priemy.py режет его (слои глубины,
 *  поле контура, линии карандаша, дома OSM с годами). Ничего не дорисовывается; отказ любого шага — сборка стоп. */
function prepStages(plan, credits) {
  const py = (a, what, q) => {
    const r = run('python3', ['-W', 'ignore', ...a], { cwd: ROOT });
    process.stdout.write(r.stdout);
    if (r.status) { console.error(`${what} отказал план ${q.id}:`, (r.stdout + r.stderr).slice(-600)); process.exit(3); }
    return r.stdout;
  };
  const kadr = (q, src, o, trim, box, extra = []) => {
    py(['tools/kadr.py', 'whole', path.resolve(ROOT, src), '--out', o, '--trim', trim.join(','), '--box', box.join(','), ...extra], 'kadr', q);
    if (fs.existsSync(o + '.json')) fs.copyFileSync(o + '.json', path.join(rep, 'kadr', `${path.basename(o)}.json`));
  };
  for (const q of plan.plans) {
    if (!STAGE.has(q.kind)) continue;
    const box = [q.stage.w, q.stage.h], B = box.join(','), P = (n) => path.join(pub, n), f = {};
    if (q.credit) credits.push(q.credit);
    if (q.src) kadr(q, q.src, P(`p-${q.id}.png`), q.kadrTrim, box);
    if (q.kind === 'depth') {
      py(['tools/priemy.py', 'depth', P(`p-${q.id}.png`), '--out', P(`d-${q.id}`), '--box', B], 'слои глубины', q);
      Object.assign(f, { far: `d-${q.id}-far.png`, mid: `d-${q.id}-mid.png`, mid2: `d-${q.id}-mid2.png`, near: `d-${q.id}-near.png` });
      fs.copyFileSync(P(`d-${q.id}-depth.png`), path.join(rep, 'kadr', `${q.id}-depth.png`));
    }
    if (q.kind === 'swap') {
      const al = P(`al-${q.id}.png`);
      py(['tools/align_pair.py', path.resolve(ROOT, q.src), path.resolve(ROOT, q.pair.src), '--pts', path.resolve(ROOT, q.pair.align), '--out', al,
        '--check', path.join(rep, 'kadr', `${q.id}-align.jpg`)], 'совмещение', q);
      kadr(q, al, P(`p-${q.id}-b.png`), q.kadrTrim, box, ['--prev', P(`p-${q.id}.png`) + '.json']);
      const pj = P(`c-${q.id}.json`); fs.writeFileSync(pj, JSON.stringify(q.contourC));
      py(['tools/priemy.py', 'field', P(`p-${q.id}.png`), '--out', P(`f-${q.id}.png`), '--box', B, '--poly', pj], 'поле контура', q);
      Object.assign(f, { a: `p-${q.id}.png`, b: `p-${q.id}-b.png`, field: `f-${q.id}.png` });
      if (q.pair.credit) credits.push(q.pair.credit);
    }
    if (q.kind === 'sketch') {
      py(['tools/priemy.py', 'lines', P(`p-${q.id}.png`), '--out', P(`s-${q.id}`), '--box', B, ...(q.sigma ? ['--sigma', String(q.sigma)] : [])], 'линии', q);
      Object.assign(f, { lines: `s-${q.id}-lines.png`, tline: `s-${q.id}-tline.png`, tfill: `s-${q.id}-tfill.png`, photo: `s-${q.id}-photo.png` });
      fs.copyFileSync(P(`s-${q.id}-lines.png`), path.join(rep, 'kadr', `${q.id}-lines.png`));
    }
    if (q.kind === 'desk') {
      f.items = q.items.map((it, k) => {
        const o = P(`i-${q.id}-${k}.png`);
        kadr(q, it.src, o, it.trim || [0, 0, 0, 0], [900, 900]);
        if (it.credit) credits.push(it.credit);
        const [w, h] = it.size, tr = it.trim || [0, 0, 0, 0];
        return { file: path.basename(o), ar: +((w * (1 - tr[0] - tr[2])) / (h * (1 - tr[1] - tr[3]))).toFixed(4) };
      });
    }
    if (q.kind === 'grow') {
      const o = P(`g-${q.id}.json`);
      py(['tools/priemy.py', 'grow', path.resolve(ROOT, q.data), '--out', o, '--box', B, '--r', String(q.r ?? 600), ...(q.anchor ? ['--anchor', q.anchor.join(',')] : [])], 'дома OSM', q);
      const g = JSON.parse(fs.readFileSync(o, 'utf8'));
      fs.copyFileSync(o, path.join(rep, 'kadr', `${q.id}-grow.json`));
      if (g.anchor == null) { console.error(`город растёт: место, которое стоит, не найдено среди домов OSM (план ${q.id})`); process.exit(3); }
      // дом с годом встаёт тёмным, когда счёт дошёл до его года (год — только из тегов OSM); звук — не чаще раза в 0,3 с
      const c = q.pr.count; let last = -9;
      // приём читается, только когда годов хватает: в Ереване OSM знает год у ≈ 0,5 % домов (24.12: 4 дома за 1693–1936 в 1 км от Катогике)
      const nd = g.buildings.filter((b) => b.y && b.y >= c.from && b.y <= c.to).length;
      if (nd < (q.min_dated ?? 8)) { console.error(`город растёт: домов с годом в кадре за ${c.from}–${c.to} — ${nd} (< ${q.min_dated ?? 8}): приём не читается, взять другой (план ${q.id})`); process.exit(3); }
      for (const b of [...g.buildings].filter((b) => b.y && b.y >= c.from && b.y <= c.to).sort((x, y) => x.y - y.y)) {
        const t = c.t0 + ((b.y - c.from) / (c.to - c.from)) * c.d;
        if (t - last >= 0.3) { plan.events.push({ t: +t.toFixed(3), type: 'grow_year', what: `дом ${b.y} года (${q.id})` }); last = t; }
      }
      plan.events.sort((x, y) => x.t - y.t);
      q.growStats = g.stats;
      f.grow = path.basename(o);
    }
    if (q.kind === 'quiet') {
      const o = P(`v-${q.id}.mp4`);
      kadr(q, q.live.src, o, q.liveTrim, q.liveBox, ['--start', String(q.live.from ?? 0), '--len', String(q.live.len ?? (q.end - q.start + 1))]);
      if (q.live.credit) credits.push(q.live.credit);
      f.live = path.basename(o);
    }
    q.files = f;
  }
}

async function renderVideo(plan, file) {
  const { bundle } = req('@remotion/bundler');
  const { selectComposition, renderMedia, renderStill } = req('@remotion/renderer');
  log('бандл…');
  const serveUrl = await bundle({ entryPoint: path.join(HERE, 'index.ts'), publicDir: pub }); tmps.push(serveUrl);
  const inputProps = { plan };
  const comp = await selectComposition({ serveUrl, id: 'sbor', inputProps });
  if (desc.cover && !opt('--stills')) {
    // обложка — отдельный файл (не лист кадров): снимок плана cover.plan крупно + заголовок; композиция выбирается заново с её props
    const cp = { plan: { ...plan, dur: 1 / 60, cover: desc.cover } };
    const cc = await selectComposition({ serveUrl, id: 'sbor', inputProps: cp });
    const co = path.resolve(ROOT, desc.cover.out);
    await renderStill({ composition: cc, serveUrl, output: co, frame: 0, inputProps: cp, imageFormat: 'jpeg', jpegQuality: 92, chromiumOptions: { gl: 'angle' } });
    log('обложка', path.relative(ROOT, co));
    if (args.includes('--cover-only')) return false;
  }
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
    // gaps — тишина, вставленная в голос (voice.gaps описания; дубль не перезаписывается, время слов в плане уже сдвинуто)
    voice: desc.voice?.file ? { file: desc.voice.file, peak_db: -3, ...(plan.voiceGaps?.length ? { gaps: plan.voiceGaps } : {}) } : null,
    params: { ...(S.target_lufs != null ? { target_lufs: S.target_lufs } : {}), ...(S.ref_dbfs != null ? { ref_dbfs: S.ref_dbfs } : {}) },
    events: soundEvents(plan, desc),
  };
  const rf = path.join(rep, 'sound.json');
  // с голосом: уровни звуков подгоняются по замеру рецепта (пороги рецепта не меняются): под словом — в полосе 1–4 кГц к голосу −12 dB
  // (окно −14…−10), в паузе — над тишиной ≥ 20 dB; до 4 проходов, сдвиг одного звука ≤ +14 / −10 dB; журнал — sound-fit.json
  const fit = [];
  let r;
  for (let pass = 0; pass < (recipe.voice ? 5 : 1); pass++) {
    fs.writeFileSync(rf, JSON.stringify(recipe, null, 1));
    log('звук: рецепт', path.relative(ROOT, rf), `(${recipe.events.length} событий)${pass ? `, подгонка ${pass}` : ''}`);
    r = run('python3', ['tools/sound_system.py', 'recipe', rf], { cwd: ROOT });
    if (!r.status || !recipe.voice) break;
    const ej = JSON.parse(fs.readFileSync(out.replace(/\.mp4$/, '-events.json'), 'utf8'));
    let moved = 0;
    ej.events.forEach((e, i) => {
      const ev = recipe.events[i];
      let d = 0;
      if (e.where === 'слово' && e.band_vs_voice_db != null && (e.band_vs_voice_db > -10 || (e.band_vs_voice_db < -14 && (e.band_share ?? 0) >= 0.05))) d = -12 - e.band_vs_voice_db;
      if (e.where === 'пауза' && e.over_floor_db < 20) d = 21.5 - e.over_floor_db;
      if (!d) return;
      const was = ev.fit ?? 0, now = Math.max(-10, Math.min(14, was + d));
      if (Math.abs(now - was) < 0.05) return;
      ev.layers = ev.layers.map((L) => ({ ...L, db: +(L.db + now - was).toFixed(2) }));
      ev.fit = +now.toFixed(2); moved++;
      fit.push({ pass, t: ev.t, what: ev.what, db: +(now - was).toFixed(2) });
    });
    if (!moved) break;
  }
  fs.writeFileSync(path.join(rep, 'sound-fit.json'), JSON.stringify(fit, null, 1));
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
  prepare();
  const plan = buildPlan(desc);
  for (const q of plan.plans) for (const key of ['move', 'move2']) if (q[key]) q[key] = { ...q[key], t0: moveStart(q, plan, q[key]) };
  for (const w of plan.warn) log('внимание:', w);
  for (const c of plan.cuts) log(`склейка ${c.at} ${c.from} → ${c.to}: ${c.kind} ${c.dur} с — ${c.why}`);
  if (plan.bad.length && !args.includes('--force')) { console.error('КРАСНОЕ плана:\n  ' + plan.bad.join('\n  ')); process.exit(1); }
  const credits = kadrAll(plan);
  fs.writeFileSync(path.join(rep, 'plan.json'), JSON.stringify(plan, null, 1));
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const vtmp = path.join(os.tmpdir(), `sbor-${process.pid}.video.mp4`); tmps.push(vtmp);
  if (await renderVideo(plan, vtmp)) {
    const st = sound(plan, vtmp);
    const bad = verify(plan);
    fs.writeFileSync(out.replace(/\.mp4$/, '-credits.txt'), credits.join('\n') + '\n');
    if (st || bad.length) { console.error('КРАСНОЕ:', bad.join('; ') || 'звук (см. -events.json)'); process.exitCode = 1; }
    else log(`готово: ${path.relative(ROOT, out)}`);
    if (desc.start_clip && !st && !bad.length) {
      // первые секунды отдельным файлом (крючок смотрят отдельно): тот же ролик со звуком, перекодирован точно по кадру
      const so = path.resolve(ROOT, desc.start_clip.out), len = desc.start_clip.len ?? 6;
      const r = run(FF, ['-v', 'error', '-y', '-i', out, '-t', String(len), '-c:v', 'libx264', '-crf', '15', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-r', '60',
        '-af', `afade=t=out:st=${len - 0.25}:d=0.25`, '-c:a', 'aac', '-b:a', '192k', so]);
      if (r.status) { console.error('начало отдельно: ошибка', r.stderr.slice(-400)); process.exitCode = 1; }
      else log(`начало ${len} с: ${path.relative(ROOT, so)}`);
    }
  }
} catch (e) { console.error('ОШИБКА', e.stack || e.message); process.exitCode = 1; }
finally { for (const p of tmps) { try { fs.rmSync(p, { recursive: true, force: true }); } catch {} } }
