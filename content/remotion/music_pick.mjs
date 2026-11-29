// Выбор музыки из библиотеки по формату и настроению (пункт 6 починки монтажа, 29.11).
//   node content/remotion/music_pick.mjs content/scenes/<имя>.json           — что выберется (ничего не пишет)
//   node content/remotion/music_pick.mjs content/scenes/<имя>.json --write   — записать выбор в сценарий (поле "music"), с учётом прошлых роликов
// В сценарии: "music": "auto" | {"auto": true, "mood": "tense"} — сборка берёт трек сама (детерминированно: формат + настроение);
//             "music": "none" + "music_why": "<причина ≥ 3 слов>" — без музыки, только если формат это разрешает (catalog.json → formats[].music = optional).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const REPO = path.resolve(HERE, '../..');
export const CATALOG_FILE = path.join(REPO, 'content/music/catalog.json');
export const loadCatalog = () => JSON.parse(fs.readFileSync(CATALOG_FILE, 'utf8'));

export const isAuto = (m) => m === 'auto' || (m && typeof m === 'object' && m.auto === true);
export const isNone = (m) => m === 'none' || (m && typeof m === 'object' && m.none === true);
export const fileKey = (f) => String(f ?? '').replace(/^repo:/, '').replace(/^\.?\//, '');
export const trackOf = (cat, file) => Object.entries(cat.tracks).find(([, t]) => fileKey(t.file) === fileKey(file))?.[0] ?? null;

/** Лучший трек: только verified, без вокала, не короче ролика (если длина известна); по порядку настроений формата (или заданного mood), затем — не из avoid. */
export const pickMusic = ({ cat = loadCatalog(), format, mood = null, dur = 0, avoid = [] }) => {
  const want = mood ? [mood, ...(cat.formats[String(format)]?.moods ?? [])] : (cat.formats[String(format)]?.moods ?? []);
  const rows = Object.entries(cat.tracks)
    .filter(([, t]) => t.verified && t.vocals === false && (t.dur == null || t.dur >= dur - 1e-6))
    .map(([name, t]) => {
      const hit = want.map((w, i) => (t.moods.includes(w) ? i : null)).filter((x) => x !== null);
      return { name, t, score: hit.length ? Math.min(...hit) : 99, avoided: avoid.includes(name) ? 1 : 0 };
    })
    .filter((r) => r.score < 99)
    .sort((a, b) => a.avoided - b.avoided || a.score - b.score || a.name.localeCompare(b.name));
  return rows[0] ?? null;
};

/** Поле "music" сценария с подставленным треком (auto → файл и настройки по умолчанию из каталога). Остальное — как есть. */
export const resolveMusic = (S, cat = loadCatalog()) => {
  const m = S.music;
  if (isNone(m)) return null;
  if (!isAuto(m)) return m ?? null;
  const pick = pickMusic({ cat, format: S.meta?.format, mood: typeof m === 'object' ? m.mood : null, dur: S.dur ?? 0 });
  if (!pick) return undefined;   // нет подходящего трека — ошибка R29 скажет об этом
  const { file, beats, bpm } = pick.t;
  return { file: `repo:${file}`, ...cat.defaults, offset: 0, bpm, ...(beats ? { beats } : {}), ...(typeof m === 'object' ? Object.fromEntries(Object.entries(m).filter(([k]) => !['auto', 'mood'].includes(k))) : {}) };
};

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const f = process.argv[2];
  if (!f) { console.error('нужен сценарий: node content/remotion/music_pick.mjs content/scenes/<имя>.json [--write]'); process.exit(2); }
  const p = path.resolve(f), S = JSON.parse(fs.readFileSync(p, 'utf8')), cat = loadCatalog();
  // прошлый ролик по номеру релиза: его трек — в конец очереди (два ролика подряд на одной музыке — однотипность)
  const rel = (s) => +String(s.meta?.release ?? '').replace(/\D/g, '') || 0;
  const dir = path.dirname(p), mine = rel(S);
  const prev = fs.readdirSync(dir).filter((x) => x.endsWith('.json')).map((x) => { try { return JSON.parse(fs.readFileSync(path.join(dir, x), 'utf8')); } catch { return {}; } })
    .filter((s) => s.name !== S.name && rel(s) > 0 && rel(s) <= mine).sort((a, b) => rel(b) - rel(a))[0];
  const avoid = prev?.music && typeof prev.music !== 'string' ? [trackOf(cat, prev.music.file)].filter(Boolean) : typeof prev?.music === 'string' ? [trackOf(cat, prev.music)].filter(Boolean) : [];
  const pick = pickMusic({ cat, format: S.meta?.format, mood: typeof S.music === 'object' ? S.music.mood : null, avoid });
  if (!pick) { console.error(`нет подходящего verified-трека для формата ${S.meta?.format} — добавить в content/music/catalog.json (music_eleven.py)`); process.exit(1); }
  console.log(`формат ${S.meta?.format}: ${pick.name} (настроения ${pick.t.moods.join('/')}, ${pick.t.bpm} BPM)${pick.avoided ? ' — повтор прошлого ролика, другого нет' : ''}${avoid.length ? `; прошлый ролик ${prev.name}: ${avoid.join(', ')}` : ''}`);
  if (process.argv.includes('--write')) {
    S.music = { file: `repo:${pick.t.file}`, ...cat.defaults, offset: 0, bpm: pick.t.bpm, ...(pick.t.beats ? { beats: pick.t.beats } : {}) };
    fs.writeFileSync(p, JSON.stringify(S, null, 1) + '\n');
    console.log(`записано в ${path.relative(REPO, p)}`);
  }
}
