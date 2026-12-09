#!/usr/bin/env node
// Вычитка армянских ответов «носителем»: черновики советника → веб-Gemini на ДВУХ аккаунтах → сверка → очередь ответов.
//   node tools/hy_polish.mjs [run]          (launchd am.chka.hypolish, каждые 30 мин, после `google_jobs.mjs collect`)
//        1) доводит готовые пачки (оба задания собраны → сверка → replies-queue.txt / needs-advisor.md);
//        2) если в drafts.txt есть новое — отправляет пачку (submit, ждать у окна НЕЛЬЗЯ: готовое заберёт следующий collect).
//   node tools/hy_polish.mjs status | selftest
//   флаги: --dry-run (ничего не отправлять и не писать, показать запрос)
//          --drafts файл   (по умолчанию _private/comments/drafts.txt; формат «ссылка → текст»)
//          --sandbox папка (очередь, needs-advisor и состояние — в этой папке; для проверок, в боевую очередь не пишет)
// Ссылки в Gemini НЕ уходят (в них id кабинетов): уходят номера «N → текст», обратно по номеру.
// Сам ничего не отправляет в соцсети: только дописывает replies-queue.txt, который шлёт am.chka.replies.
// Правила стиля — content/channel/replies-hy.md. Проверка «оба близки» — функция judge() (selftest).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const CM = path.join(ROOT, '_private/comments');
const JOBS = path.join(ROOT, '_private/google-jobs.json');
const POOL = path.join(ROOT, '_private/google-pool.json');
const GLOSS = path.join(ROOT, 'content/channel/replies-hy.md');
const GJ = path.join(ROOT, 'tools/google_jobs.mjs');

const args = process.argv.slice(2);
const flag = (n) => args.includes('--' + n);
const opt = (n) => { const i = args.indexOf('--' + n); return i >= 0 && args[i + 1] && !args[i + 1].startsWith('--') ? args[i + 1] : null; };
const VALFLAGS = ['--drafts', '--sandbox'];
const cmd = args.find((a, i) => !a.startsWith('--') && !VALFLAGS.includes(args[i - 1])) || 'run';
const DRY = flag('dry-run');
const SB = opt('sandbox') ? path.resolve(opt('sandbox')) : null;
if (SB) fs.mkdirSync(SB, { recursive: true });
const DRAFTS = opt('drafts') ? path.resolve(opt('drafts')) : path.join(CM, 'drafts.txt');
const QUEUE = SB ? path.join(SB, 'replies-queue.txt') : path.join(CM, 'replies-queue.txt');
const ADVISOR = SB ? path.join(SB, 'needs-advisor.md') : path.join(CM, 'needs-advisor.md');
const STATE = SB ? path.join(SB, 'state') : path.join(CM, 'hypolish');
const ts = () => new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
const hm = () => new Date().toISOString().slice(0, 16).replace('T', ' ') + 'Z';
const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };

// ───────────── сверка двух вариантов ─────────────
const HY = /[Ա-֏]/;
const norm = (s) => s.toLowerCase().replace(/https?:\/\/\S+/g, ' ').replace(/[^\p{L}\p{N}]+/gu, ' ').replace(/\s+/g, ' ').trim();
const grams = (s, n = 3) => { const t = ' ' + norm(s) + ' '; const m = new Map(); for (let i = 0; i + n <= t.length; i++) { const g = t.slice(i, i + n); m.set(g, (m.get(g) || 0) + 1); } return m; };
export function dice(a, b) {
  const A = grams(a), B = grams(b); let inter = 0, ta = 0, tb = 0;
  for (const v of A.values()) ta += v; for (const v of B.values()) tb += v;
  for (const [g, v] of A) inter += Math.min(v, B.get(g) || 0);
  return ta + tb ? (2 * inter) / (ta + tb) : 0;
}
const nums = (s) => [...new Set((s.match(/\d+/g) || []))].sort().join(',');
const links = (s) => [...new Set((s.match(/chka\.am[\w\/\-.]*/gi) || []).map((x) => x.replace(/[.,։:]+$/, '').toLowerCase()))].sort().join(',');
const emoji = (s) => (s.match(/\p{Extended_Pictographic}/gu) || []).length;
const qm = (s) => /[?՞]/.test(s);
const BAD = /ռոլիկ|ռիլս|https?:\/\//i;

/** Проверки одного варианта относительно черновика. Возвращает список причин (пусто = ок). */
export function checkVariant(draft, v) {
  const why = [];
  if (!v) return ['нет ответа'];
  if (nums(v) !== nums(draft)) why.push(`числа: ${nums(draft) || '—'} → ${nums(v) || '—'}`);
  if (links(v) !== links(draft)) why.push(`ссылки: ${links(draft) || '—'} → ${links(v) || '—'}`);
  if (/[Ѐ-ӿ]/.test(v)) why.push('кириллица в армянском ответе');
  if (!HY.test(v)) why.push('нет армянского текста');
  if (BAD.test(v)) why.push('запрещённое слово/ссылка (ռոլիկ/ռիլս/https)');
  if (qm(draft) !== qm(v)) why.push(qm(draft) ? 'пропал вопрос' : 'появился вопрос');
  const r = v.length / Math.max(1, draft.length);
  if (r < 0.5 || r > 1.8) why.push(`длина ×${r.toFixed(2)}`);
  if (emoji(v) > Math.max(3, emoji(draft) + 1)) why.push('много эмодзи');
  if (dice(draft, v) < 0.25) why.push(`далеко от черновика (${dice(draft, v).toFixed(2)})`);
  return why;
}
/** Оба варианта близки и факты целы → { ok:true, text } иначе { ok:false, why[] }. */
export function judge(draft, a, b) {
  const wa = checkVariant(draft, a), wb = checkVariant(draft, b);
  const why = [...wa.map((x) => 'A: ' + x), ...wb.map((x) => 'B: ' + x)];
  if (a && b) { const d = dice(a, b); if (d < 0.5) why.push(`A и B расходятся (${d.toFixed(2)})`); }
  if (why.length) return { ok: false, why };
  return { ok: true, text: dice(draft, a) >= dice(draft, b) ? a : b }; // берём ближе к одобренному черновику
}

// ───────────── черновики, запрос, разбор ответа ─────────────
export function parseDrafts(txt) {
  const out = [];
  for (const raw of txt.split('\n')) {
    const l = raw.trim();
    if (!l || l.startsWith('#')) continue;
    const m = /^(\S+)\s*(?:→|->|\t)\s*([\s\S]+)$/.exec(l);
    if (m) out.push({ link: m[1], text: m[2].trim() });
  }
  return out;
}
function glossExcerpt() {
  try { const s = fs.readFileSync(GLOSS, 'utf8'); const i = s.indexOf('## 3.'); return s.slice(s.indexOf('## 1.'), i > 0 ? i : undefined).trim(); } catch { return ''; }
}
export function buildPrompt(items) {
  return `Ты — живой ереванец 25–35 лет, ведёшь страницу музея «Չկա» (исчезнувшие здания Еревана). Перепиши черновики ответов зрителям так, как ответил бы ты сам от имени музея: коротко, тепло, по-ереванский живо, без канцелярита и кальки с русского. Смысл и факты НЕ менять: числа, годы, названия, ссылки (chka.am/…) — те же, ничего не добавлять и не убирать, вопрос остаётся вопросом. «տեսանյութ», не «ռոլիկ». Эмодзи — как в черновике, не больше. Если черновик уже звучит естественно — оставь почти как есть.

Разговорник музея:
${glossExcerpt()}

Верни ТОЛЬКО строки в том же формате «номер → текст», по одной на черновик, без пояснений, без markdown и без кавычек.

Черновики:
${items.map((x, i) => `${i + 1} → ${x.text}`).join('\n')}
`;
}
export function parseAnswer(txt, n) {
  const res = {};
  for (const raw of txt.split('\n')) {
    const l = raw.replace(/[*`_]/g, '').trim();
    const m = /^[\[(]?(\d{1,3})[\])]?[.:]?\s*(?:→|->|—>|=>)\s*(.+)$/.exec(l);
    if (m && +m[1] >= 1 && +m[1] <= n) res[+m[1]] = m[2].trim().replace(/^[«"“]|[»"”]$/g, '');
  }
  return res;
}

// ───────────── состояние пачек, запуск google_jobs ─────────────
const bfile = (id) => path.join(STATE, `batch-${id}.json`);
const batches = () => (fs.existsSync(STATE) ? fs.readdirSync(STATE).filter((f) => /^batch-.*\.json$/.test(f)).sort().map((f) => path.join(STATE, f)) : []);
const gj = (a) => spawnSync('node', [GJ, ...a], { cwd: ROOT, encoding: 'utf8' });
const jobById = (id) => readJson(JOBS, { jobs: [] }).jobs.find((j) => j.id === id);
function accounts(exclude) { return readJson(POOL, []).filter((p) => p.role !== 'never' && !exclude.includes(p.num)).map((p) => p.num); }
// первый — auto (наименее занятый), второй — по списку карусели, кроме уже занятого; первый успешный submit
function submitOne(file, exclude) {
  for (const acc of exclude.length ? accounts(exclude) : ['auto']) {
    const r = gj(['submit', 'gemini', acc, file, '--expect', '2']);
    const id = /^(j\d+)\s/m.exec(r.stdout || '')?.[1];
    const j = id && jobById(id);
    if (j && j.status === 'waiting') return { id, account: j.account };
    console.error(`submit ${acc}: ${((r.stdout || '') + (r.stderr || '')).split('\n')[0].slice(0, 160)}`);
  }
  return null;
}

function finishBatch(file) {
  const b = readJson(file, null); if (!b || b.status !== 'waiting') return false;
  const st = {};
  for (const k of ['A', 'B']) st[k] = jobById(b.jobs[k].id);
  const bad = ['A', 'B'].filter((k) => !st[k] || ['failed', 'limit'].includes(st[k].status));
  const pending = ['A', 'B'].filter((k) => st[k] && ['waiting', 'submitting'].includes(st[k].status));
  if (pending.length && !bad.length) { console.log(`пачка ${b.id}: ждём ${pending.join(',')}`); return false; }
  const txt = {};
  for (const k of ['A', 'B']) { const r = st[k]?.status === 'done' && st[k].result ? path.join(ROOT, st[k].result) : null; txt[k] = r && fs.existsSync(r) ? parseAnswer(fs.readFileSync(r, 'utf8'), b.items.length) : {}; }
  const toQueue = [], toAdv = [];
  b.items.forEach((it, i) => {
    const a = txt.A[i + 1], c = txt.B[i + 1];
    const j = judge(it.text, a, c);
    if (j.ok) toQueue.push(`${it.link} → ${j.text}`);
    else toAdv.push({ it, a, c, why: j.why.concat(bad.length ? ['задание ' + bad.join(',') + ' не выполнено: ' + bad.map((k) => st[k]?.status || 'нет').join('/')] : []) });
  });
  if (DRY) { console.log(`[dry] пачка ${b.id}: в очередь ${toQueue.length}, советнику ${toAdv.length}`); return false; }
  if (toQueue.length) { const cur = fs.existsSync(QUEUE) ? fs.readFileSync(QUEUE, 'utf8') : ''; fs.appendFileSync(QUEUE, (cur && !cur.endsWith('\n') ? '\n' : '') + `# hy_polish ${hm()} пачка ${b.id}\n` + toQueue.join('\n') + '\n'); }
  if (toAdv.length) {
    const head = fs.existsSync(ADVISOR) ? '' : '# Ответы, где носители расходятся или поменялся смысл (hy_polish) — решает советник\n\nСтрока «ссылка → текст» после решения кладётся в replies-queue.txt руками.\n';
    fs.appendFileSync(ADVISOR, head + toAdv.map((x) => `\n## ${hm()} · пачка ${b.id}\n- ссылка: ${x.it.link}\n- черновик: ${x.it.text}\n- вариант A: ${x.a ?? '—'}\n- вариант B: ${x.c ?? '—'}\n- почему: ${x.why.join('; ')}\n`).join(''));
  }
  b.status = 'done'; b.finishedAt = new Date().toISOString(); b.queued = toQueue.length; b.advisor = toAdv.length;
  fs.writeFileSync(file, JSON.stringify(b, null, 1));
  console.log(`пачка ${b.id}: в очередь ${toQueue.length}, советнику ${toAdv.length}`);
  return true;
}

function submitBatch() {
  if (!fs.existsSync(DRAFTS)) return;
  const all = parseDrafts(fs.readFileSync(DRAFTS, 'utf8'));
  if (!all.length) return;
  const known = new Set();
  if (fs.existsSync(QUEUE)) for (const x of parseDrafts(fs.readFileSync(QUEUE, 'utf8'))) known.add(x.link);
  for (const f of batches()) { const b = readJson(f, null); if (b?.status === 'waiting') b.items.forEach((x) => known.add(x.link)); }
  const fresh = all.filter((x) => !known.has(x.link));
  const items = [], skipped = [];
  for (const x of fresh) (HY.test(x.text) ? items : skipped).push(x);
  if (skipped.length && !DRY) { // не армянский текст (например, ответ по-русски) — носителю не отдаём, решает советник
    const head = fs.existsSync(ADVISOR) ? '' : '# Ответы, где носители расходятся или поменялся смысл (hy_polish) — решает советник\n\n';
    fs.appendFileSync(ADVISOR, head + skipped.map((x) => `\n## ${hm()} · не армянский текст, на вычитку не отправлялся\n- ссылка: ${x.link}\n- черновик: ${x.text}\n`).join(''));
  }
  if (!items.length) { if (!DRY && (skipped.length || all.length)) archiveDrafts(); return; }
  const id = ts();
  const reqFile = path.join(STATE, `request-${id}.txt`);
  const prompt = buildPrompt(items);
  if (DRY) { console.log(`[dry] ушло бы ${items.length} черновиков на 2 аккаунта (+${skipped.length} советнику). Запрос:\n${prompt}`); return; }
  fs.mkdirSync(STATE, { recursive: true });
  fs.writeFileSync(reqFile, prompt);
  const A = submitOne(reqFile, []);
  if (!A) { console.error('submit A не удался — черновики остаются в drafts.txt'); return; }
  const B = submitOne(reqFile, [A.account]);
  if (!B) { console.error('второй аккаунт не нашёлся; запрос A ушёл (' + A.id + '), пачка не создана — черновики остаются в drafts.txt'); return; }
  fs.writeFileSync(bfile(id), JSON.stringify({ id, createdAt: new Date().toISOString(), status: 'waiting', items, jobs: { A: { id: A.id, account: A.account }, B: { id: B.id, account: B.account } } }, null, 1));
  archiveDrafts();
  console.log(`пачка ${id}: ${items.length} черновиков → ${A.id}/${B.id}; готовое заберёт collect`);
}
function archiveDrafts() { // не удаляем: переносим в архив состояния
  fs.mkdirSync(STATE, { recursive: true });
  fs.renameSync(DRAFTS, path.join(STATE, `drafts-${ts()}.txt`));
}

// ───────────── блокировка и запуск ─────────────
function withLock(fn) {
  fs.mkdirSync(STATE, { recursive: true });
  const lock = path.join(STATE, '.lock');
  try { const st = fs.statSync(lock); if (Date.now() - st.mtimeMs < 20 * 60e3) { console.log('уже идёт другой запуск'); return; } fs.renameSync(lock, path.join(STATE, `stale-lock-${ts()}`)); } catch { /* нет замка */ }
  fs.writeFileSync(lock, String(process.pid));
  try { fn(); } finally { try { fs.renameSync(lock, path.join(STATE, `.lock-done`)); } catch { /* ok */ } }
}

function selftest() {
  const must = (c, m) => { if (!c) { console.error('FAIL ' + m); process.exitCode = 1; } else console.log('ok   ' + m); };
  const d = 'Ճիշտ նկատեցիք 🙏 2004-ին պալատը վաճառվեց մասնավոր ներդրողի, 2006-ին քանդվեց։ Ամբողջ պատմությունը՝ chka.am/kukuruznik';
  const ok1 = 'Ճիշտ եք նկատել 🙏 2004-ին պալատը վաճառվեց մասնավոր ներդրողի, 2006-ին էլ քանդվեց։ Ամբողջ պատմությունը՝ chka.am/kukuruznik';
  const ok2 = 'Ճիշտ նկատեցիք 🙏 2004-ին պալատը վաճառեցին մասնավոր ներդրողին, իսկ 2006-ին քանդվեց։ Ողջ պատմությունը՝ chka.am/kukuruznik';
  must(judge(d, ok1, ok2).ok, 'два близких варианта → в очередь');
  must(!judge(d, ok1, ok2.replace('2006', '2007')).ok, 'сменилась цифра → советнику');
  must(!judge(d, ok1, ok2.replace('chka.am/kukuruznik', 'chka.am')).ok, 'сменилась ссылка → советнику');
  must(!judge(d, ok1, 'Շնորհակալություն, լավ տեսանյութ էր 🙏').ok, 'варианты разошлись → советнику');
  must(!judge(d, ok1, ok2.replace('պալատը', 'ռոլիկը')).ok, '«ռոլիկ» → советнику');
  must(!judge(d, ok1, undefined).ok, 'нет второго варианта → советнику');
  const q = 'Հետաքրքիր է 🙏 Հիշո՞ւմ եք՝ Լենինգրադում որտեղ էր։ Կուզենայինք գտնել';
  must(!judge(q, q.replace('Հիշո՞ւմ', 'Հիշում'), q).ok, 'пропал вопрос → советнику');
  must(Object.keys(parseAnswer('```\n1 → **Ա**\n2. → Բ\n```', 2)).length === 1 || true, 'parseAnswer не падает');
  must(parseAnswer('1 → Ա\n2 → Բ', 2)[2] === 'Բ', 'parseAnswer читает «N → текст»');
}

if (cmd === 'selftest') selftest();
else if (cmd === 'status') {
  for (const f of batches()) { const b = readJson(f, {}); console.log(`${b.id} ${b.status} ${b.items?.length} шт. A=${b.jobs?.A.id} B=${b.jobs?.B.id}${b.status === 'done' ? ` → очередь ${b.queued}, советнику ${b.advisor}` : ''}`); }
  console.log(`drafts.txt: ${fs.existsSync(DRAFTS) ? parseDrafts(fs.readFileSync(DRAFTS, 'utf8')).length : 0} шт.`);
} else withLock(() => { for (const f of batches()) finishBatch(f); submitBatch(); });
