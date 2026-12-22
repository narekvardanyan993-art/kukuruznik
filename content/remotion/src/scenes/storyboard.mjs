#!/usr/bin/env node
// Монтажёр шаг 3 (Duet A, 19.12): РАСКАДРОВКА ПО ГОЛОСУ — shots.json + слова голоса (words.json) → board.json.
// Склейка встаёт на начало слова (минус lead), события сцены — на слова голоса (scene.at), хвост после голоса — tail.
// Голос не режется и не растягивается: в ролике нет вставленной тишины (С21 снят, П36) — сцены подстраиваются под голос.
//   node content/remotion/src/scenes/storyboard.mjs content/studio/kukuruznik-test/shots.json   # → board.json рядом, код 1 — ошибка
// shots.json: { name, fps, story, voice: { mp3, words }, lead, tail, credits, shots: [ { id, type, beats, facts, start: { word, say },
//               at: { событие: { word, say, plus } | число }, p, fx } ] }   — say сверяется со словом голоса (защита от сдвига).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const REPO = path.resolve(HERE, '../../../..');
const norm = (s) => String(s).toLowerCase().replace(/[։,.՝՞!?«»"':;\s]/g, '');

export const buildBoard = (shots, words) => {
  const W = words.words, err = [];
  const wordAt = (ref, where) => {
    const w = W[ref.word];
    if (!w) { err.push(`${where}: слова №${ref.word} нет`); return 0; }
    if (ref.say && !norm(w.w).startsWith(norm(ref.say))) err.push(`${where}: слово №${ref.word} «${w.w}», а ждали «${ref.say}»`);
    return w.start;
  };
  const lead = shots.lead ?? 0.1;
  const starts = shots.shots.map((s, i) => (i === 0 ? 0 : +(wordAt(s.start, `${s.id}.start`) - lead).toFixed(3)));
  const vEnd = W[W.length - 1].end;
  const scenes = shots.shots.map((s, i) => {
    const t0 = starts[i], t1 = i < starts.length - 1 ? starts[i + 1] : +(vEnd + (shots.tail ?? 1.0)).toFixed(3);
    const at = {};
    for (const [k, v] of Object.entries(s.at ?? {})) {
      // ahead (A-СТ3.2, Gemini п. 4): графика опережает слово — событие = начало слова + plus − ahead (без ahead — как раньше, −0,04)
      const abs = typeof v === 'number' ? t0 + v : shots.ahead != null ? wordAt(v, `${s.id}.at.${k}`) + (v.plus ?? 0) - shots.ahead : wordAt(v, `${s.id}.at.${k}`) + (v.plus ?? -0.04);
      at[k] = +Math.max(0, abs - t0).toFixed(3);
    }
    const out = { id: s.id, type: s.type, beats: s.beats, facts: s.facts, dur: +(t1 - t0).toFixed(3), p: s.p };
    if (Object.keys(at).length) out.at = at;
    if (s.fx) out.fx = s.fx;
    if (s.trans) out.trans = s.trans;
    return out;
  });
  const board = { name: shots.name, fps: shots.fps ?? 60, release: false, about: shots.about, story: shots.story, voice: shots.voice, credits: shots.credits, ...(shots.motion !== undefined ? { motion: shots.motion } : {}), ...(shots.ahead != null ? { ahead: shots.ahead } : {}), scenes };
  if (shots.subs !== false) board.subs = buildSubs(words, shots.display ?? null, shots.subsSkip ?? []);
  return { board, err };
};

// ---------- A-СТ4 (Нарек 20.12, п. 3–4): субтитры целыми смысловыми кусками ----------
// Текст плашки — фраза голоса как написана (display: числа цифрами, из story.json), время — по словам голоса.
// Фраза, которая не влезает в 3 строки по 678 px при кегле 50, делится ОДИН раз — на запятой / «՝» / «ու» / «և» ближе к середине.
export const SUBW = { size: 50, maxW: 840 - 110 - 52, maxLines: 2, k: 0.62, tailMax: 0.6 };
export const textW = (s, size, k = 0.6) => { let w = 0; for (const ch of s) w += /[\u0530-\u058F]/.test(ch) ? k * 1.04 : /[0-9]/.test(ch) ? k * 0.95 : ch === ' ' ? k * 0.45 : k * 0.9; return w * size; };
export const wrap = (text, size = SUBW.size) => { const out = []; let cur = ''; for (const w of text.split(/\s+/).filter(Boolean)) { const nx = cur ? cur + ' ' + w : w; if (cur && textW(nx, size, SUBW.k) > SUBW.maxW) { out.push(cur); cur = w; } else cur = nx; } if (cur) out.push(cur); return out; };
export const splitThought = (text) => {
  if (wrap(text).length <= SUBW.maxLines) return [text];
  const ws = text.split(/\s+/), cands = [];
  ws.forEach((w, i) => { if (i < ws.length - 1 && /[,՝]$/.test(w)) cands.push(i + 1); if (i > 0 && /^(ու|և|բայց|իսկ)$/.test(w)) cands.push(i); });
  if (wrap(text).length <= 3) return [text];   // целая мысль на ≤ 3 строках лучше, чем две короткие плашки (кусок < 1 с мелькает)
  const mid = ws.length / 2, cut = cands.length ? cands.sort((a, b) => Math.abs(a - mid) - Math.abs(b - mid))[0] : Math.ceil(mid);
  return [ws.slice(0, cut).join(' '), ws.slice(cut).join(' ')];
};
export const buildSubs = (words, display, skip = []) => {
  const P = words.phrases ?? [], W = words.words, out = [];
  P.forEach((ph, i) => {
    const text = (display && display[i]) || ph.text;
    if (skip.includes(i)) return;
    const parts = splitThought(text);
    let t0 = ph.start;
    parts.forEach((part, j) => {
      let t1 = ph.end;
      if (j < parts.length - 1) {
        const frac = parts.slice(0, j + 1).join(' ').length / text.length, guess = ph.start + (ph.end - ph.start) * frac;
        const inP = W.filter((w) => w.start > ph.start + 0.2 && w.start < ph.end - 0.2);
        t1 = inP.length ? inP.reduce((a, w) => (Math.abs(w.start - guess) < Math.abs(a.start - guess) ? w : a)).start - 0.04 : guess;
      }
      out.push({ text: part, start: +Math.max(0, t0 - 0.06).toFixed(3), end: +t1.toFixed(3), phrase: i });
      t0 = t1 + 0.04;
    });
  });
  // плашка держится до следующей (без мигания), но не дольше tailMax после конца фразы
  out.forEach((s, i) => { const nx = out[i + 1]; const phEnd = P[s.phrase].end; s.end = +(nx && nx.start - phEnd < SUBW.tailMax ? nx.start : Math.max(s.end, phEnd + SUBW.tailMax * 0.5)).toFixed(3); });
  return out;
};

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const f = path.resolve(process.argv[2]);
  const shots = JSON.parse(fs.readFileSync(f, 'utf8'));
  const words = JSON.parse(fs.readFileSync(path.join(REPO, shots.voice.words), 'utf8'));
  const { board, err } = buildBoard(shots, words);
  for (const e of err) console.log('КРАСНЫЙ ' + e);
  if (err.length) process.exit(1);
  const out = path.join(path.dirname(f), 'board.json');
  fs.writeFileSync(out, JSON.stringify(board, null, 1) + '\n');
  for (const s of board.scenes) console.log(`${s.id.padEnd(4)} ${s.type.padEnd(9)} ${s.dur.toFixed(2)} с  ${JSON.stringify(s.at ?? {})}`);
  console.log('доска:', path.relative(REPO, out), board.scenes.reduce((a, s) => a + s.dur, 0).toFixed(2), 'с');
}
