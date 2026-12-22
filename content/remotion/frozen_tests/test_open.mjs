// Приём open (27.11): виды первого кадра компилируются; чужой вид и план без "open" — ошибка.
// 01.12: comment (формат 09 «ответ») — без comment.source и без comment.example — ошибка (придуманный комментарий за настоящий не выдаётся).
// Запуск: node content/remotion/test_open.mjs. Типы начала и закон — openings.json + tools/build_video.py (tools/test_build_video_gate.py).
import fs from 'node:fs';
import { compilePlans, OPEN_KINDS } from './plans.mjs';

const img = () => ({ path: 'x.jpg', w: 1200, h: 1600 });
const run = (plan) => compilePlans({ plans: [{ key: 'open', dur: 3, src: 'a', text: 'Q?', tpos: 'high', ...plan }] }, { img, warn() {}, fps: 60 });
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('НЕТ |', m); } else console.log('да  |', m); };

const J = JSON.parse(fs.readFileSync(new URL('./openings.json', import.meta.url), 'utf8'));
const viaOpen = Object.values(J.types).filter((d) => d.key === 'open').map((d) => d.open).sort().join();
ok(viaOpen === [...OPEN_KINDS].sort().join(), 'виды open в openings.json = OPEN_KINDS шаблона');
ok(Object.keys(J.types).length >= 6, 'типов первого кадра ≥ 6');
const EX = { comment: { user: 'օրինակ', example: true } };
for (const o of OPEN_KINDS) ok(run({ open: o, ...(o === 'comment' ? { comment: EX.comment } : {}) }).errors.length === 0, `open «${o}» компилируется`);
ok(run({ open: 'comment' }).errors.some((e) => e.includes('нужен "comment"')), 'comment без "comment" — ошибка');
ok(run({ open: 'comment', comment: { user: '@someone' } }).errors.some((e) => e.includes('без "source"')), 'comment без source и без example — ошибка (не выдаём придуманный за настоящий)');
ok(run({ open: 'comment', comment: { user: '@someone', source: 'https://www.tiktok.com/@chka.am/video/1' } }).errors.length === 0, 'comment с source — компилируется');
ok(run({ open: 'comment', comment: { user: 'x', example: true }, text: '' }).errors.some((e) => e.includes('текст комментария')), 'comment без текста — ошибка');
ok(run({ open: 'photo-full' }).plans[0].bleed === true, 'photo-full — под обрез, без рамки');
ok(run({ open: 'рамка' }).errors.some((e) => e.includes('есть: photo-full')), 'чужой вид — ошибка');
ok(run({ open: undefined }).errors.some((e) => e.includes('нужен «open»')), 'без "open" — ошибка');
console.log(bad ? `\nПРОВАЛ: ${bad}` : '\nвсе случаи как ожидалось');
process.exit(bad ? 1 : 0);
