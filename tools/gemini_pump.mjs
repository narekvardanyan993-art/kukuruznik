#!/usr/bin/env node
// «Насос веб-Gemini» БЕЗ ИИ (Нарек одобрил 16.12 02:10). Запускает tools/gemini_pump.sh каждые 10 мин (launchd am.chka.geminipump).
// Очередь: _private/gemini-in/*.md, первая строка «TYPE=gemini|flow|task; IMAGE=путь(опц.); OUT=путь-результата(опц.); WANT=text|image|video(опц.)».
// Ответы — _private/gemini-out/<имя> (или OUT); обработанный запрос → gemini-in/done/ (mv), упавший 3 раза → gemini-in/failed/.
// Аккаунты крутит google_jobs (auto: #1 «never» — личный Нарека — не выдаётся никогда). Берёжно (CLAUDE.md §8):
// не чаще 1 запроса в 10 мин, не больше 40 в сутки; капча / «подтвердите, что вы человек» → стоп на 6 ч + строка в _private/narek.md.
// Выключатель: файл _private/gemini-pump.off. Лог: _private/runs/gemini-pump.log.   Аргументы: --dry-run (ничего не запускать), --force (без паузы 10 мин)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const P = (...a) => path.join(ROOT, ...a);
const IN = P('_private/gemini-in'), DONE = P('_private/gemini-in/done'), FAILED = P('_private/gemini-in/failed'), WORK = P('_private/gemini-in/.work');
const OUTDIR = P('_private/gemini-out');
const JOBS = P('_private/google-jobs.json');
const OFF = P('_private/gemini-pump.off'), STOP = P('_private/gemini-pump.stop-until'), LOCK = P('_private/gemini-pump.lock');
const LOGF = P('_private/runs/gemini-pump.log'), NAREK = P('_private/narek.md');
const MIN_GAP_MIN = 9, MAX_DAY = 40, STOP_H = 6, MAX_TRIES = 3;
const CAPTCHA_RE = /captcha|google\.com\/sorry|подтвердите,? что вы (не робот|человек)|verify (that )?you('| a)re (not a robot|human)|unusual traffic|подозрительный трафик/i;
const DRY = process.argv.includes('--dry-run'), FORCE = process.argv.includes('--force');

const stamp = () => new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Yerevan' });
const log = (s) => { fs.mkdirSync(path.dirname(LOGF), { recursive: true }); fs.appendFileSync(LOGF, `${stamp()} ${s}\n`); console.log(s); };
const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const yDay = (t) => new Date(t + 4 * 3600e3).toISOString().slice(0, 10);
const rel = (p) => path.relative(ROOT, p);

fs.mkdirSync(DONE, { recursive: true }); fs.mkdirSync(FAILED, { recursive: true }); fs.mkdirSync(WORK, { recursive: true }); fs.mkdirSync(OUTDIR, { recursive: true });

if (fs.existsSync(OFF)) process.exit(0); // выключатель: ничего не делаем, даже в лог не пишем
try { const until = Number(fs.readFileSync(STOP, 'utf8')); if (Date.now() < until) { process.exit(0); } } catch {}
try { // замок от наложения запусков (запуск дольше 10 мин)
  const st = fs.statSync(LOCK); if (Date.now() - st.mtimeMs < 20 * 60e3) process.exit(0);
} catch {}
if (!DRY) fs.writeFileSync(LOCK, String(process.pid));
process.on('exit', () => { try { fs.unlinkSync(LOCK); } catch {} });

const queue = () => fs.readdirSync(IN).filter((f) => f.endsWith('.md') && fs.statSync(path.join(IN, f)).isFile()).sort();
const jobsOf = (name) => readJson(JOBS, { jobs: [] }).jobs.filter((j) => j.request === rel(path.join(WORK, name)));
const isCaptchaJob = (j) => CAPTCHA_RE.test(j.note || '');
const touch = (f) => { const t = new Date(); fs.utimesSync(f, t, t); };

function bell(why) {
  fs.writeFileSync(STOP, String(Date.now() + STOP_H * 3600e3));
  fs.appendFileSync(NAREK, `\n- ${stamp()} насос Gemini: капча/«подтвердите, что вы человек» (${why}) — насос на паузе ${STOP_H} ч; капчу не решали. Выключатель: _private/gemini-pump.off\n`);
  log(`КАПЧА → стоп насоса на ${STOP_H} ч (${why})`);
}

function node(args) {
  const r = spawnSync('node', [P('tools/google_jobs.mjs'), ...args], { cwd: ROOT, encoding: 'utf8', timeout: 12 * 60e3 });
  const out = (r.stdout || '') + (r.stderr || '');
  for (const l of out.split('\n').filter(Boolean)) log('  ' + l.slice(0, 300));
  return { code: r.status, out };
}

// 1) разобрать готовое: запросы с готовым заданием → done/, упавшие → повтор или failed/
function reap() {
  for (const f of queue()) {
    const js = jobsOf(f); if (!js.length) continue;
    const last = js[js.length - 1];
    if (last.status === 'done') {
      fs.renameSync(path.join(IN, f), path.join(DONE, f)); touch(path.join(DONE, f));
      log(`готово: ${f} → ${last.result || '(без файла)'}; запрос в done/`);
    } else if (last.status === 'failed' || last.status === 'limit') {
      const tries = js.filter((j) => (j.status === 'failed' || j.status === 'limit') && !isCaptchaJob(j)).length;
      if (tries >= MAX_TRIES) { fs.renameSync(path.join(IN, f), path.join(FAILED, f)); touch(path.join(FAILED, f)); log(`сдались: ${f} (${tries} попытки) → failed/: ${last.note || ''}`); }
    }
  }
}

// 2) следующий запрос: без ждущего задания
function nextRequest() {
  for (const f of queue()) {
    const js = jobsOf(f); const last = js[js.length - 1];
    if (!last || last.status === 'failed' || last.status === 'limit') return f; // ждущие и готовые пропускаем
  }
  return null;
}

function parseReq(f) {
  const raw = fs.readFileSync(path.join(IN, f), 'utf8');
  const nl = raw.indexOf('\n'); const first = (nl < 0 ? raw : raw.slice(0, nl)).trim();
  const h = {}; let body = raw;
  if (/^TYPE\s*=/i.test(first)) {
    for (const part of first.split(';')) { const m = part.match(/^\s*([A-Za-z]+)\s*=\s*(.*?)\s*$/); if (m) h[m[1].toUpperCase()] = m[2]; }
    body = nl < 0 ? '' : raw.slice(nl + 1);
  }
  return { type: (h.TYPE || 'gemini').toLowerCase(), image: h.IMAGE || '', out: h.OUT || '', want: (h.WANT || '').toLowerCase(), body: body.trim() };
}

const sinceMs = (j) => Date.parse(j.submittedAt);
function pumpJobs() { return readJson(JOBS, { jobs: [] }).jobs.filter((j) => (j.request || '').startsWith(rel(WORK) + '/')); }

async function main() {
  const waiting = pumpJobs().filter((j) => j.status === 'waiting').length;
  const q = queue();
  if (!waiting && !q.length) return; // пусто: Chrome не трогаем
  log(`старт: в очереди ${q.length}, ждут ответа ${waiting}${DRY ? ' [dry-run]' : ''}`);
  if (DRY) { const n = nextRequest(); log('следующий: ' + (n || '—')); return; }

  if (waiting) { // collect без ИИ: сам берёт те, у кого подошло время
    const r = node(['collect']);
    if (CAPTCHA_RE.test(r.out)) return bell('collect');
  }
  reap();

  const jobs = pumpJobs();
  const today = yDay(Date.now());
  const perDay = jobs.filter((j) => yDay(sinceMs(j)) === today).length;
  const lastAt = jobs.length ? Math.max(...jobs.map(sinceMs)) : 0;
  if (perDay >= MAX_DAY) return log(`лимит насоса ${MAX_DAY}/сутки достигнут — новых запросов нет`);
  if (!FORCE && Date.now() - lastAt < MIN_GAP_MIN * 60e3) return log('пауза между запросами (<10 мин) — следующий в другой раз');
  const f = nextRequest(); if (!f) return;

  const rq = parseReq(f);
  if (!['gemini', 'flow', 'task'].includes(rq.type)) { fs.renameSync(path.join(IN, f), path.join(FAILED, f)); return log(`${f}: TYPE=${rq.type} не поддерживается → failed/`); }
  if (!rq.body) { fs.renameSync(path.join(IN, f), path.join(FAILED, f)); return log(`${f}: пустой запрос → failed/`); }
  if (rq.image && !fs.existsSync(path.resolve(ROOT, rq.image))) { fs.renameSync(path.join(IN, f), path.join(FAILED, f)); return log(`${f}: нет файла IMAGE=${rq.image} → failed/`); }
  const bodyFile = path.join(WORK, f); fs.writeFileSync(bodyFile, rq.body + '\n');
  const out = rq.out || rel(path.join(OUTDIR, f.replace(/\.md$/, ''))); // без расширения — google_jobs допишет по факту
  const args = ['submit', rq.type, 'auto', rel(bodyFile), '--out', out];
  if (rq.image) args.push('--image', rq.image);
  if (rq.want) args.push('--want', rq.want);
  log(`отправляю ${f} (${rq.type}${rq.image ? ', +вложение' : ''}) → ${out}`);
  const r = node(args);
  const j = jobsOf(f).pop();
  if (CAPTCHA_RE.test(r.out) || (j && isCaptchaJob(j))) bell('submit ' + f);
}

main().catch((e) => { log('ОШИБКА: ' + String(e.message).slice(0, 300)); process.exitCode = 1; });
