import fs from 'fs'; import os from 'os'; import path from 'path'; import { createRequire } from 'module';
const HERE = path.dirname(new URL(import.meta.url).pathname), RR = path.resolve(HERE, '../..'), ROOT = path.resolve(RR, '../..'), req = createRequire(path.join(RR, 'package.json'));
const B = ['/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell'].find((f) => fs.existsSync(f));
const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'v2-')); fs.mkdirSync(pub + '/fonts');
for (const f of ['NotoSansArmenian-Black.woff2', 'NotoSansArmenian-Medium.woff2', 'NotoSerifArmenian-var.woff2', 'NotoSerif-latin-var.woff2']) fs.copyFileSync(path.join(RR, 'fonts', f), pub + '/fonts/' + f);
fs.copyFileSync(path.join(ROOT, 'content/look/grain.png'), pub + '/grain.png'); for (const f of fs.readdirSync(HERE + '/assets')) fs.copyFileSync(HERE + '/assets/' + f, pub + '/' + f);
const { bundle } = req('@remotion/bundler'), { selectComposition, renderMedia, renderStill } = req('@remotion/renderer');
const X = { chromiumOptions: { gl: 'swangle' }, browserExecutable: B, timeoutInMilliseconds: 120000 };
const url = await bundle({ entryPoint: HERE + '/V2.tsx', publicDir: pub }), comp = await selectComposition({ serveUrl: url, id: 'v3', inputProps: {}, ...X });
const st = process.argv[2];
if (st && st !== 'full') { for (const s of st.split(',')) await renderStill({ composition: comp, serveUrl: url, output: `/tmp/v2-${s}.jpg`, imageFormat: 'jpeg', scale: 0.5, frame: Math.round(+s * 60), inputProps: {}, ...X }); }
else await renderMedia({ composition: comp, serveUrl: url, codec: 'h264', outputLocation: '/tmp/v2.mp4', concurrency: 2, muted: true, crf: 16, pixelFormat: 'yuv420p', colorSpace: 'bt709', imageFormat: 'jpeg', jpegQuality: 93, inputProps: {}, ...X });
fs.rmSync(pub, { recursive: true, force: true }); fs.rmSync(url, { recursive: true, force: true }); process.exit(0);
