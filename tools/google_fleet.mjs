#!/usr/bin/env node
// «Флот Google»: бэклог → задания по бесплатным аккаунтам карусели → приём. Без ИИ, в браузер ходит google_jobs.mjs.
//   node tools/google_fleet.mjs dispatch [--dry-run] [--max N] [--wait] [--only bNN] [--cap бакет=N …]   ⬜ → ⏳ (submit и выйти)
//   node tools/google_fleet.mjs collect                                                       google_jobs collect → ⏳ → 🟡 / ⬜ / ❌ → review
//   node tools/google_fleet.mjs review                                                        report/google-fleet/today.md
//   node tools/google_fleet.mjs accept bNN | reject bNN причина                              🟡 → ✅ / ❌ (после проверки «C»)
// Бэклог — _private/google-backlog.md; запросы — _private/google-requests/<bNN>.md; учёт — _private/google-pool-ledger.json,
// google-jobs.json, google-fleet-state.json (всё вне git). Адреса аккаунтов не печатаются: только №.
// Запреты: #1 (never) не выдаётся, «трейдинг» не трогается, вход/пароли/покупки/публикации — нет.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const P = (f) => path.join(ROOT, f);
const BACKLOG = P('_private/google-backlog.md');
const REQ_DIR = P('_private/google-requests');
const POOL = P('_private/google-pool.json');
const LEDGER = P('_private/google-pool-ledger.json');
const JOBS = P('_private/google-jobs.json');
const STATE = P('_private/google-fleet-state.json');
const REVIEW = P('report/google-fleet/today.md');

// тип строки бэклога → корзина лимита → служба google_jobs
const TYPES = {
  text: { bucket: 'gemini', service: 'gemini', want: 'text' },
  'video-analysis': { bucket: 'gemini', service: 'gemini', want: 'text' },
  image: { bucket: 'image', service: 'gemini', want: 'image' },
  research: { bucket: 'task', service: 'task', want: 'text' },
  veo: { bucket: 'flow', service: 'flow', want: 'video' },
  notebook: { bucket: 'notebook', service: 'notebook', want: 'text' },
};
const LOCAL_TYPES = new Set(['code']); // делает «C», не Google
// заданий на аккаунт и корзину в день (бесплатные тарифы: счётчика у Gemini нет, берём с запасом; Flow — ещё и по кредитам)
const CAPS = { gemini: 6, image: 4, task: 2, flow: 5, notebook: 3 };
const FLOW_COST = 10; // Veo 3.1 Lite, 8 с
const MAX_TRIES = 2;  // после стольких сбоев строка уходит в ❌
const GENERIC = 'Отвечай по-русски. Не выдумывай факты, цифры и ссылки: если не уверен или не нашёл — так и напиши. Ссылки давай только те, что реально открывал. Без вступлений и вопросов в конце.';

const today = () => new Date(Date.now() + 4 * 3600e3).toISOString().slice(0, 10);
const rj = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const wj = (f, o) => fs.writeFileSync(f, JSON.stringify(o, null, 1));
const rel = (p) => path.relative(ROOT, p);
const pool = () => rj(POOL, []).filter((p) => p.role !== 'never');
const jobsDb = () => rj(JOBS, { seq: 0, jobs: [] });
const state = () => rj(STATE, { tries: {}, blocked: {} });

// ---------- бэклог ----------
const ST = { todo: '⬜', wait: '⏳', ready: '🟡', ok: '✅', bad: '❌' };
const LINE = /^- (⬜|⏳|🟡|✅|❌) (\[([\w-]+)\])\s*(\{(b\d+)\}\s*)?(.*)$/u;

function readBacklog() {
  const lines = fs.readFileSync(BACKLOG, 'utf8').split('\n');
  let seq = 0;
  for (const l of lines) { const m = l.match(/\{b(\d+)\}/); if (m) seq = Math.max(seq, Number(m[1])); }
  const items = [];
  lines.forEach((l, i) => {
    const m = l.match(LINE);
    if (!m) return;
    let id = m[5];
    if (!id) { id = 'b' + String(++seq).padStart(2, '0'); }
    let rest = m[6];
    let mark = '';
    const t = rest.match(/\s*⟨([^⟩]*)⟩\s*$/u);
    if (t) { mark = t[1]; rest = rest.slice(0, t.index); }
    items.push({ i, status: m[1], type: m[3], id, text: rest.trim(), mark });
  });
  return { lines, items };
}
function writeLine(db, it) {
  db.lines[it.i] = `- ${it.status} [${it.type}] {${it.id}} ${it.text}${it.mark ? ' ⟨' + it.mark + '⟩' : ''}`;
}
const saveBacklog = (db) => fs.writeFileSync(BACKLOG, db.lines.join('\n'));
function normalizeIds(db) { for (const it of db.items) writeLine(db, it); }

// «задача → куда результат → как принять»
function parts(it) {
  const seg = it.text.split(' → ').map((s) => s.trim());
  const cand = seg[1] || '';
  const outRaw = cand.replace(/\s*\(.*$/, '').trim();
  const out = /\//.test(outRaw) && !/[<>]/.test(outRaw) && !/\s/.test(outRaw) ? outRaw : null;
  return { task: seg[0], out, accept: seg.slice(out ? 2 : 1).join(' → ') };
}
function outFor(it) { // файл с расширением — как есть; каталог — <каталог>/<bNN> (расширение допишет collect)
  const { out } = parts(it);
  if (!out) return null;
  return path.extname(out) ? out : path.join(out, it.id);
}

// ---------- запросы ----------
function expand(text) { // {{file:путь}} — подставить файл (до 40 КБ)
  return text.replace(/\{\{file:([^}]+)\}\}/g, (_, f) => {
    const b = fs.readFileSync(P(f.trim()), 'utf8');
    if (b.length > 40000) throw new Error('include слишком большой: ' + f);
    return '\n' + b + '\n';
  });
}
function loadRequest(it) {
  const f = path.join(REQ_DIR, it.id + '.md');
  const T = TYPES[it.type];
  if (!fs.existsSync(f)) return { skip: 'нет файла запроса _private/google-requests/' + it.id + '.md' };
  const raw = fs.readFileSync(f, 'utf8');
  const h = {}; let bodyText = raw;
  const m = raw.match(/^((?:[a-z]+:[^\n]*\n)+)---\n/);
  if (m) { for (const l of m[1].trim().split('\n')) { const k = l.indexOf(':'); h[l.slice(0, k).trim()] = l.slice(k + 1).trim(); } bodyText = raw.slice(m[0].length); }
  if (h.skip) return { skip: h.skip };
  let prompt;
  try { prompt = expand(bodyText).trim(); } catch (e) { return { skip: e.message }; }
  if (h.preamble !== 'no') prompt = GENERIC + '\n\n' + prompt;
  return { prompt, service: h.service || T.service, want: h.want || T.want, expect: h.expect, image: h.image, notebook: h.notebook, model: h.model, bucket: bucketFor(h.service || T.service, h.want || T.want) };
}

// ---------- лимиты и выбор аккаунта ----------
function loadCtx() {
  const led = rj(LEDGER, { days: {} });
  const d = today();
  const jobs = jobsDb().jobs.filter((j) => j.submittedAt && new Date(Date.parse(j.submittedAt) + 4 * 3600e3).toISOString().slice(0, 10) === d); // «день» — по Еревану, как в учёте
  const st = state();
  return { led, jobs, st };
}
const bucketFor = (service, want) => (service === 'gemini' ? (want === 'image' ? 'image' : 'gemini') : service === 'task' ? 'task' : service === 'flow' ? 'flow' : 'notebook');
const bucketOf = (j) => bucketFor(j.service, j.want);
function flowCredits(led, n) { // последний известный остаток (кредиты) минус сегодняшние траты — по учёту
  const days = Object.keys(led.days).sort();
  const dd = led.days[today()]?.flow?.[n];
  if (dd?.blocked) return 0;
  let cr = null;
  for (const k of days.reverse()) { const e = led.days[k]?.flow?.[n]; if (e?.blocked) return 0; if (e && e.credits != null) { cr = e.credits; if (k !== today()) return cr; break; } }
  if (cr == null) return 0;
  return Math.max(0, cr - (dd?.spent || 0));
}
function eligible(ctx, p, bucket, caps) {
  if (ctx.st.blocked?.[bucket]?.[p.num] === today()) return false;
  const gl = ctx.led.days[today()]?.gemini?.[p.num]?.limit;
  if (gl && ['gemini', 'image', 'task'].includes(bucket)) return false;
  const used = ctx.jobs.filter((j) => j.account === p.num && bucketOf(j) === bucket && j.status !== 'failed').length;
  if (used >= (caps[bucket] ?? 3)) return false;
  if (bucket === 'flow') {
    const cr = flowCredits(ctx.led, p.num);
    const spent = ctx.jobs.filter((j) => j.account === p.num && j.service === 'flow' && j.status !== 'failed').length * FLOW_COST;
    if (cr - spent < FLOW_COST) return false;
  }
  return true;
}
function pickAccount(ctx, bucket, caps, exclude) {
  const load = (n) => ctx.jobs.filter((j) => j.account === n && j.status !== 'failed').length;
  return pool().filter((p) => !exclude.has(p.num) && eligible(ctx, p, bucket, caps)).sort((a, b) => load(a.num) - load(b.num) || a.num.localeCompare(b.num))[0] || null;
}

// ---------- dispatch ----------
function argvo() {
  const a = process.argv.slice(3); const o = { caps: {} }; const pos = [];
  for (let i = 0; i < a.length; i++) {
    if (a[i] === '--dry-run') o.dry = true;
    else if (a[i] === '--max') o.max = Number(a[++i]);
    else if (a[i] === '--wait') o.wait = true;
    else if (a[i] === '--only') o.only = a[++i];
    else if (a[i] === '--cap') { const [k, v] = String(a[++i]).split('='); o.caps[k] = Number(v); } else pos.push(a[i]);
  }
  o.pos = pos; return o;
}
function setBlocked(bucket, num) {
  const st = state(); (st.blocked[bucket] ||= {})[num] = today(); wj(STATE, st);
}

function submitOne(it, req, acc, outFile) {
  const tmp = path.join(REQ_DIR, '.sent-' + it.id + '.txt');
  fs.writeFileSync(tmp, (req.notebook && req.service === 'notebook' ? `notebook: ${req.notebook}\n` : '') + req.prompt);
  const args = [P('tools/google_jobs.mjs'), 'submit', req.service, acc.num, tmp, '--want', req.want, '--tag', it.id];
  if (outFile) args.push('--out', outFile);
  if (req.expect) args.push('--expect', req.expect);
  if (req.image) args.push('--image', req.image);
  if (req.model) args.push('--model', req.model);
  const r = spawnSync(process.execPath, args, { encoding: 'utf8', cwd: ROOT, timeout: 240000 });
  const out = (r.stdout || '') + (r.stderr || '');
  const m = out.match(/\b(j\d{3})\b/);
  return { ok: r.status === 0 && !!m, id: m?.[1], out: out.trim().split('\n').slice(-3).join(' | ').slice(0, 240) };
}

function dispatch(o) {
  const db = readBacklog(); normalizeIds(db);
  const cu = state().captchaUntil;
  if (o.wait && cu && Date.now() < cu) { console.log('жду конца паузы капчи до ' + new Date(cu).toISOString().slice(11, 16) + 'Z'); while (Date.now() < cu) spawnSync('sleep', ['30']); }
  if (!o.dry && cu && Date.now() < cu) { console.log('dispatch: капча Google была недавно — пауза до ' + new Date(cu).toISOString().slice(11, 16) + 'Z'); return; }
  const caps = { ...CAPS, ...o.caps };
  const ctx = loadCtx();
  fs.mkdirSync(REQ_DIR, { recursive: true });
  const report = { sent: [], skipped: [], nolimit: [] };
  let n = 0, hardFails = 0, stop = false;
  for (const it of db.items) {
    if (it.status !== ST.todo) continue;
    if (o.only && it.id !== o.only) continue;
    if (LOCAL_TYPES.has(it.type)) { report.skipped.push(`${it.id} [${it.type}] не Google — делает «C»`); continue; }
    if (/идёт задачей \d+/.test(it.text)) { report.skipped.push(`${it.id} занято другой задачей: ${it.text.match(/идёт задачей \d+/)[0]}`); continue; }
    if (!TYPES[it.type]) { report.skipped.push(`${it.id} неизвестный тип [${it.type}]`); continue; }
    if (state().tries[it.id] >= MAX_TRIES) { it.status = ST.bad; it.mark = 'сбой ×' + MAX_TRIES; writeLine(db, it); continue; }
    if (stop || (o.max && n >= o.max)) break;
    const req = loadRequest(it);
    if (req.skip) { report.skipped.push(`${it.id} [${it.type}] ${req.skip}`); continue; }
    const outFile = outFor(it);
    const tried = new Set();
    let done = false;
    while (!done) {
      const acc = pickAccount(ctx, req.bucket, caps, tried);
      if (!acc) { report.nolimit.push(`${it.id} [${it.type}] нет аккаунта с остатком (${req.bucket})`); break; }
      tried.add(acc.num);
      if (o.dry) { report.sent.push(`${it.id} [${it.type}] → ${req.service} ${acc.num} (dry-run) → ${outFile || 'report/google-pool/async/'}`); ctx.jobs.push({ account: acc.num, service: req.service, want: req.want, status: 'waiting', submittedAt: new Date().toISOString() }); n++; done = true; break; }
      if (n > 0) spawnSync('sleep', ['40']); // не частить: Google ловит поток как робота
      const r = submitOne(it, req, acc, outFile);
      if (r.ok) {
        it.status = ST.wait; it.mark = `${r.id} ${acc.num} ${today()}`; writeLine(db, it); saveBacklog(db);
        ctx.jobs.push({ account: acc.num, service: req.service, want: req.want, status: 'waiting', submittedAt: new Date().toISOString() });
        report.sent.push(`${it.id} [${it.type}] → ${r.id} ${req.service} ${acc.num}`);
        n++; hardFails = 0; done = true;
      } else {
        if (/CAPTCHA/.test(r.out)) { const st0 = state(); st0.captchaUntil = Date.now() + 90 * 60e3; wj(STATE, st0); report.skipped.push(`${it.id} ${acc.num}: КАПЧА Google (/sorry) — флот остановлен на 90 мин, не решать`); stop = true; break; }
        const limit = /limit|лимит/i.test(r.out);
        setBlocked(req.bucket, acc.num); ctx.st = state();
        report.skipped.push(`${it.id} ${acc.num}: ${limit ? 'лимит' : 'сбой'} — ${r.out}`);
        if (!limit && ++hardFails >= 4) { console.log('4 сбоя подряд — Chrome/вход? останавливаюсь'); done = true; o.max = n; }
      }
    }
  }
  saveBacklog(db);
  console.log(`dispatch${o.dry ? ' (dry-run)' : ''}: отправлено ${report.sent.length}`);
  for (const s of report.sent) console.log('  + ' + s);
  for (const s of report.nolimit) console.log('  ! ' + s);
  for (const s of report.skipped) console.log('  - ' + s);
}

// ---------- collect → бэклог ----------
function syncBacklog() {
  const db = readBacklog(); const jobs = jobsDb().jobs; const st = state();
  let ch = 0;
  for (const it of db.items) {
    if (it.status !== ST.wait) continue;
    const jid = (it.mark.match(/\bj\d{3}\b/) || [])[0];
    const j = jobs.find((x) => x.id === jid);
    if (!j) continue;
    if (j.status === 'done') { it.status = ST.ready; it.mark = `ждёт приёма: ${j.result} · ${j.id} ${j.account} ${(j.finishedAt || '').slice(0, 10)}`; ch++; }
    else if (j.status === 'limit' || j.status === 'failed') {
      st.tries[it.id] = (st.tries[it.id] || 0) + (j.status === 'failed' ? 1 : 0);
      if (st.blocked) (st.blocked[TYPES[it.type].bucket] ||= {})[j.account] = today();
      it.status = st.tries[it.id] >= MAX_TRIES ? ST.bad : ST.todo;
      it.mark = `${j.status === 'limit' ? 'лимит' : 'сбой'} ${j.id} ${j.account}: ${(j.note || '').slice(0, 90)}`; ch++;
    }
    writeLine(db, it);
  }
  saveBacklog(db); wj(STATE, st);
  return ch;
}
function collect() {
  const r = spawnSync(process.execPath, [P('tools/google_jobs.mjs'), 'collect'], { stdio: 'inherit', cwd: ROOT });
  const ch = syncBacklog();
  console.log(`бэклог: изменено строк ${ch}`);
  review();
  process.exit(r.status ?? 0);
}

// ---------- review ----------
function review() {
  const db = readBacklog(); const jobs = jobsDb().jobs; const led = rj(LEDGER, { days: {} });
  const by = (s) => db.items.filter((x) => x.status === s);
  const L = [];
  L.push(`# Флот Google — ${today()} (${new Date().toISOString().slice(11, 16)}Z)`, '', 'Читает советник / «C» при приёме. Приём = проверить файл, перенести в место, отметить: `node tools/google_fleet.mjs accept bNN` | `reject bNN причина`. Здания рисует только Gemini/Veo (CLAUDE.md §4); ссылки и лицензии из результата — открыть и сверить, на веру не брать.', '');
  L.push(`## 🟡 Ждёт приёма (${by(ST.ready).length})`);
  for (const it of by(ST.ready)) {
    const f = (it.mark.match(/ждёт приёма: (\S+)/) || [])[1];
    const abs = f && P(f); let info = '';
    if (abs && fs.existsSync(abs)) {
      const sz = fs.statSync(abs).size;
      info = `${(sz / 1024).toFixed(1)} КБ`;
      if (/\.(txt|md)$/.test(abs)) { const t = fs.readFileSync(abs, 'utf8'); info += `, ${t.length} зн.; начало: «${t.slice(0, 160).replace(/\s+/g, ' ')}»`; }
    } else info = 'ФАЙЛА НЕТ';
    const p = parts(it);
    L.push(`- **${it.id}** [${it.type}] ${p.task}`, `  - лежит: \`${f}\` (${info})`, `  - принять: ${p.accept || 'прочитать, сверить факты/ссылки'}`, `  - ${it.mark.replace(/^ждёт приёма: \S+ · /, 'задание ')}`);
  }
  L.push('', `## ⏳ В пути (${by(ST.wait).length})`);
  for (const it of by(ST.wait)) { const j = jobs.find((x) => it.mark.includes(x.id)); L.push(`- ${it.id} [${it.type}] ${parts(it).task.slice(0, 80)} · ${it.mark}${j ? ` · готово ~${(j.readyAt || '').slice(11, 16)}Z` : ''}`); }
  L.push('', `## ⬜ Не ушло / в очереди (${by(ST.todo).length})`);
  for (const it of by(ST.todo)) L.push(`- ${it.id} [${it.type}] ${parts(it).task.slice(0, 80)}${it.mark ? ' · ' + it.mark : ''}`);
  L.push('', `## ❌ Брак/сбой (${by(ST.bad).length})`);
  for (const it of by(ST.bad)) L.push(`- ${it.id} [${it.type}] ${parts(it).task.slice(0, 80)} · ${it.mark}`);
  const d = led.days[today()] || {};
  L.push('', '## Аккаунты (сегодня)', '| № | gemini/image | задача | flow | notebook | лимит |', '|---|---|---|---|---|---|');
  const jt = jobs.filter((j) => (j.submittedAt || '').slice(0, 10) >= new Date(Date.now() - 86400e3).toISOString().slice(0, 10));
  const st = state();
  for (const p of pool()) {
    const c = (b) => jt.filter((j) => j.account === p.num && bucketOf(j) === b && j.status !== 'failed').length;
    const blocked = Object.entries(st.blocked || {}).filter(([, m]) => m[p.num] === today()).map(([b]) => b);
    L.push(`| ${p.num} | ${c('gemini')}/${c('image')} | ${c('task')} | ${c('flow')} (кредитов ~${flowCredits(led, p.num)}) | ${c('notebook')} | ${d.gemini?.[p.num]?.limit ? 'gemini до завтра' : ''}${blocked.length ? ' блок: ' + blocked.join(',') : ''} |`);
  }
  fs.mkdirSync(path.dirname(REVIEW), { recursive: true });
  fs.writeFileSync(REVIEW, L.join('\n') + '\n');
  console.log('review → ' + rel(REVIEW));
}

function mark(id, status, note) {
  const db = readBacklog(); const it = db.items.find((x) => x.id === id);
  if (!it) { console.error('нет строки ' + id); process.exit(2); }
  it.status = status; it.mark = note; writeLine(db, it); saveBacklog(db); review();
  console.log(`${id} → ${status}`);
}

const cmd = process.argv[2]; const o = argvo();
if (cmd === 'dispatch') dispatch(o);
else if (cmd === 'collect') collect();
else if (cmd === 'review') { syncBacklog(); review(); }
else if (cmd === 'accept' && o.pos[0]) mark(o.pos[0], ST.ok, 'принято ' + today());
else if (cmd === 'reject' && o.pos[0]) mark(o.pos[0], ST.bad, 'брак: ' + o.pos.slice(1).join(' '));
else { console.error('dispatch [--dry-run] [--max N] [--wait] [--only bNN] [--cap бакет=N] | collect | review | accept bNN | reject bNN причина'); process.exit(2); }
