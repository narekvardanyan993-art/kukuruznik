#!/usr/bin/env node
// Монтажёр, шаг 2: лист кадров и черновой ролик доски БЕЗ браузера (те же функции сцен, что рендерит Remotion).
// SVG кадра — react-dom/server; растр — cairosvg (pip); склейка — ffmpeg. Дёшево смотреть раскадровку до рендера.
//   node content/remotion/src/scenes/preview.mjs content/studio/kukuruznik-test/board.json [--sheet] [--mp4] [--fps 30] [--jobs 4]
// Выход: content/out/studio/<имя>/<имя>-sheet.jpg (12 точек), <имя>-draft.mp4 (немой), frames/*.png.
// Отличия от Remotion: шрифты — системные (fontconfig: Noto Sans/Serif Armenian), картинки — уменьшенные копии (≤ 1400 px).
import { build } from 'esbuild';
import { spawnSync, spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../../../..');
const argv = process.argv.slice(2);
const opt = (n, d) => { const i = argv.indexOf(n); return i >= 0 ? argv[i + 1] : d; };
const boardPath = path.resolve(argv.find((a) => a.endsWith('.json')));
const board = JSON.parse(fs.readFileSync(boardPath, 'utf8'));
const OUT = path.join(REPO, 'content/out/studio', board.name);
fs.mkdirSync(path.join(OUT, 'frames'), { recursive: true });

// 1) бандл сцен для node
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'studio-'));
const entry = path.join(tmp, 'entry.tsx');
fs.writeFileSync(entry, `import React from 'react';\nimport { renderToStaticMarkup } from 'react-dom/server';\nimport { BoardFrame, boardFrames } from ${JSON.stringify(path.join(HERE, 'scenes.tsx'))};\nexport { boardSpeed, MOTION } from ${JSON.stringify(path.join(HERE, 'motion3.mjs'))};\nexport const svg = (b, f, img) => renderToStaticMarkup(React.createElement(BoardFrame, { b, frame: f, img }));\nexport { boardFrames };\n`);
await build({ entryPoints: [entry], bundle: true, platform: 'node', format: 'esm', outfile: path.join(tmp, 'b.mjs'), jsx: 'automatic', banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" }, define: { 'process.env.NODE_ENV': '"production"' }, nodePaths: [path.join(HERE, '../../node_modules')], logLevel: 'error' });
const mod = await import(pathToFileURL(path.join(tmp, 'b.mjs')).href);

// 2) уменьшенные копии картинок
const cache = path.join(REPO, 'content/out/studio/_img');
fs.mkdirSync(cache, { recursive: true });
const imgs = new Map();
const img = (src) => {
  const rel = src.replace(/^repo:/, '');
  if (!imgs.has(rel)) {
    const dst = path.join(cache, rel.replace(/[\/]/g, '__').replace(/\.\w+$/, '.jpg'));
    if (!fs.existsSync(dst)) spawnSync('python3', ['-I', '-c', 'import sys;from PIL import Image;im=Image.open(sys.argv[1]).convert("RGB");im.thumbnail((1400,1400));im.save(sys.argv[2],quality=90)', path.join(REPO, rel), dst]);
    imgs.set(rel, pathToFileURL(dst).href);
  }
  return imgs.get(rel);
};

// у Noto Sans/Serif Armenian нет цифр и латиницы; Chrome берёт их из следующего шрифта стека, cairosvg — нет: заворачиваем такие куски в tspan
// для Sans (чаще всего текст по центру, где tspan у cairosvg съезжает) — склеенный шрифт «Chka Preview Sans»
// (Noto Sans Armenian + цифры и латиница Liberation Sans Bold, OFL/SIL), собирается один раз в ~/.fonts.
const PF = path.join(os.homedir(), '.fonts');
if (!fs.existsSync(path.join(PF, 'ChkaPreviewSans-Black.ttf'))) {
  fs.mkdirSync(PF, { recursive: true });
  spawnSync('python3', ['-I', '-c', `import sys,os
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.merge import Merger
fd,pf=sys.argv[1],sys.argv[2]
lib=TTFont('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'); scale_upem(lib,1000); lib.save(pf+'/_lib1000.ttf')
for w in ['Black','Bold','Medium']:
  a=TTFont(fd+'/NotoSansArmenian-'+w+'.woff2'); a.flavor=None; a.save(pf+'/_a.ttf')
  m=Merger().merge([pf+'/_a.ttf',pf+'/_lib1000.ttf'])
  for r in m['name'].names:
    if r.nameID in (1,16): r.string='Chka Preview Sans'
    if r.nameID==4: r.string='Chka Preview Sans '+w
    if r.nameID==6: r.string='ChkaPreviewSans-'+w
  m.save(pf+'/ChkaPreviewSans-'+w+'.ttf')
for f in ['_a.ttf','_lib1000.ttf']: os.remove(pf+'/'+f)`, path.join(HERE, '../../fonts'), PF], { stdio: 'inherit' });
  spawnSync('fc-cache', ['-f']);
}
const latinRuns = (svg) => svg.replace(/&quot;Noto Sans Armenian&quot;/g, '&quot;Chka Preview Sans&quot;').replace(/(<text[^>]*font-family="([^"]*)"[^>]*>)([^<]*)(<\/text>)/g, (m, open, fam, txt, close) => {
  if (!/Serif/.test(fam)) return m;
  const lat = 'Noto Serif';
  return open + txt.replace(/([0-9A-Za-z©][0-9A-Za-z©.,:\/·@%+\-]*(?: [0-9A-Za-z©][0-9A-Za-z©.,:\/·@%+\-]*)*)/g, `<tspan font-family="${lat}">$1</tspan>`) + close;
});

// 3) кадры
const N = mod.boardFrames(board), fps = board.fps;
const step = Math.max(1, Math.round(fps / Number(opt('--fps', fps))));
const want = new Set();
if (argv.includes('--mp4')) for (let f = 0; f < N; f += step) want.add(f);
// лист: 12 фиксированных точек (архитектура §7 п. 3) — по 2 на сцену + начало и конец
const sheetF = [];
{ let acc = 0; for (const s of board.scenes) { sheetF.push(Math.round((acc + Math.min(0.5, s.dur * 0.2)) * fps), Math.round((acc + s.dur * 0.85) * fps)); acc += s.dur; } }
// сцен больше 5 — по одной точке на сцену (конец сцены, всё нарисовано) + кадр 0 + середина первой половины, до 12
const sheet = 2 * board.scenes.length + 1 <= 12 ? [0, ...sheetF] : (() => {
  const out = [0]; let acc = 0;
  for (const s of board.scenes) { out.push(Math.round((acc + s.dur * 0.92) * fps)); acc += s.dur; }
  return out.slice(0, 12);
})();
if (argv.includes('--sheet')) sheet.forEach((f) => want.add(Math.min(N - 1, f)));
const list = [...want].sort((a, b) => a - b);
const fixSvg = (x) => latinRuns(x.replace(/&quot;Chka (Sans|Serif)&quot;, /g, ''));   // cairosvg берёт первое имя шрифта и не ищет замену знака
// A-СТ4 (Нарек 20.12, п. 1): motion blur — кадр, где доска движется быстрее blur.minPxPerFrame, собирается из sub подкадров
// в пределах затвора (0,5 кадра = 180°) и усредняется. Без --no-blur. Подкадры — те же функции сцены в дробное время.
const BL = mod.MOTION.blur, blurOn = !argv.includes('--no-blur');
const blurred = new Map();
for (const f of list) {
  const name = String(f).padStart(5, '0');
  const v = blurOn ? mod.boardSpeed(board, f / fps) : 0;
  if (v >= BL.minPxPerFrame) {
    const n = Math.min(12, Math.max(3, Math.round(BL.sub * Math.min(2, v / 20))));
    const subs = [];
    for (let i = 0; i < n; i++) { const ff = f + (i / (n - 1) - 0.5) * BL.shutter; const nm = `${name}_s${i}`; fs.writeFileSync(path.join(OUT, 'frames', nm + '.svg'), fixSvg(mod.svg(board, Math.max(0, Math.min(N - 1, ff)), img))); subs.push(nm); }
    blurred.set(name, subs);
  } else fs.writeFileSync(path.join(OUT, 'frames', name + '.svg'), fixSvg(mod.svg(board, f, img)));
}
const rasterNames = list.flatMap((f) => { const nm = String(f).padStart(5, '0'); return blurred.get(nm) ?? [nm]; });
// растр параллельно
const jobs = Number(opt('--jobs', 4));
const chunks = Array.from({ length: jobs }, (_, j) => rasterNames.filter((_, i) => i % jobs === j));
const py = 'import sys,cairosvg\nfor p in sys.argv[1:]:\n  cairosvg.svg2png(url=p, write_to=p[:-4]+".png", output_width=1080, output_height=1920, unsafe=True)\n';
await Promise.all(chunks.filter((c) => c.length).map((c) => new Promise((res) => {
  const pr = spawn('python3', ['-I', '-c', py, ...c.map((nm) => path.join(OUT, 'frames', `${nm}.svg`))], { stdio: 'inherit' });
  pr.on('close', res);
})));
for (const nm of rasterNames) fs.rmSync(path.join(OUT, 'frames', `${nm}.svg`));
if (blurred.size) {
  // усреднить подкадры в линейном свете (гамма 2,2), удалить подкадры
  const job = path.join(OUT, 'blur.json'); fs.writeFileSync(job, JSON.stringify([...blurred].map(([k, v]) => [path.join(OUT, 'frames', k + '.png'), v.map((x) => path.join(OUT, 'frames', x + '.png'))])));
  spawnSync('python3', ['-I', '-c', `import sys,json,os
import numpy as np
from PIL import Image
for dst,subs in json.load(open(sys.argv[1])):
  acc=None
  for p in subs:
    a=(np.asarray(Image.open(p).convert('RGB'),dtype=np.float32)/255.0)**2.2
    acc=a if acc is None else acc+a
  out=((acc/len(subs))**(1/2.2)*255+0.5).clip(0,255).astype(np.uint8)
  Image.fromarray(out).save(dst)
  for p in subs: os.remove(p)`, job], { stdio: 'inherit' });
  fs.rmSync(job);
  console.log('motion blur:', blurred.size, 'кадров');
}
if (argv.includes('--sheet')) {
  const files = sheet.map((f) => path.join(OUT, 'frames', `${String(Math.min(N - 1, f)).padStart(5, '0')}.png`));
  spawnSync('python3', ['-I', '-c', `import sys
from PIL import Image, ImageDraw
fs=sys.argv[2:]; w,h=270,480; cols=6; rows=(len(fs)+cols-1)//cols
S=Image.new('RGB',(cols*w+(cols+1)*8,rows*(h+30)+8),'white'); d=ImageDraw.Draw(S)
for i,f in enumerate(fs):
  im=Image.open(f).convert('RGB').resize((w,h)); x=8+(i%cols)*(w+8); y=8+(i//cols)*(h+30); S.paste(im,(x,y)); d.text((x,y+h+6),f.split('/')[-1][:-4],fill='black')
S.save(sys.argv[1],quality=88)`, path.join(OUT, `${board.name}-sheet.jpg`), ...files]);
  console.log('лист:', path.relative(REPO, path.join(OUT, `${board.name}-sheet.jpg`)));
}
if (argv.includes('--mp4')) {
  const lst = path.join(OUT, 'frames.txt');
  fs.writeFileSync(lst, list.map((f) => `file '${path.join(OUT, 'frames', String(f).padStart(5, '0') + '.png')}'\nduration ${(step / fps).toFixed(5)}`).join('\n') + `\nfile '${path.join(OUT, 'frames', String(list[list.length - 1]).padStart(5, '0') + '.png')}'\n`);   // concat берёт длительность последнего кадра только с повтором
  const mp4 = path.join(OUT, `${board.name}-draft.mp4`);
  // A-СТ4: БАГ до 3.2 — concat с duration 0,01667 + fps=60 давал на выходе ≈ 24 разных кадра в секунду (повторы 2–3 кадра):
  // часть «как 5 к/с» у Нарека. Каждый кадр подряд → последовательность картинок с точной частотой, без пересчёта.
  const seq = step === 1 && list.length === N;
  const inp = seq ? ['-framerate', String(fps), '-start_number', '0', '-i', path.join(OUT, 'frames', '%05d.png')] : ['-f', 'concat', '-safe', '0', '-i', lst];
  spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...inp, '-vf', seq ? 'format=yuv420p' : `fps=${fps},format=yuv420p`, '-frames:v', String(seq ? N : Math.ceil(N / step)), '-r', String(seq ? fps : fps), '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4], { stdio: 'inherit' });
  console.log('черновик:', path.relative(REPO, mp4), `${(N / fps).toFixed(2)} с`);
}
fs.rmSync(tmp, { recursive: true, force: true });
