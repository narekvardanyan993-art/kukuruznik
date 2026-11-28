// Место на диске и уборка за проверкой сайта (28.11.2026: диск Мака 256 ГБ переполнился, встали все агенты).
// Подключает tools/check_site.mjs. Удаляет ТОЛЬКО то, что проверка создала сама: папки прогонов с меткой .check_site,
// свои временные копии сайта chka-check-A-*/chka-check-B-* в системной temp и свой chka-check-retry-diff.png.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const MIN_FREE_GB = 10;   // меньше — тяжёлую работу не начинаем

// свободно на диске, куда пишем (ГБ); null — не удалось узнать (тогда не блокируем)
export function freeGb(dir) {
  try {
    let d = dir;
    while (!fs.existsSync(d) && path.dirname(d) !== d) d = path.dirname(d);
    const s = fs.statfsSync(d);
    return (s.bavail * s.bsize) / 1024 ** 3;
  } catch { return null; }
}

export function requireSpace(dir, minGb = MIN_FREE_GB) {
  const f = freeGb(dir);
  if (f !== null && f < minGb) {
    throw new Error(`мало места: свободно ${f.toFixed(1)} ГБ, нужно не меньше ${minGb} ГБ. СТОП до уборки диска (проверку не начинаю, чтобы не упасть посреди прогона).`);
  }
  return f;
}

// оставить `keep` последних прогонов (с меткой .check_site), остальные — удалить
export function pruneRuns(root, keep) {
  if (!fs.existsSync(root)) return [];
  let runs = fs.readdirSync(root).map((n) => path.join(root, n)).filter((d) => fs.existsSync(path.join(d, '.check_site'))).sort();
  // оборванный прогон (нет result.json, старше 3 ч — упал/убит) — мусор, в счёт «последних» не идёт
  const dead = runs.filter((d) => !fs.existsSync(path.join(d, 'result.json')) && Date.now() - fs.statSync(path.join(d, '.check_site')).mtimeMs > 3 * 3600e3);
  for (const d of dead) fs.rmSync(d, { recursive: true, force: true });
  runs = runs.filter((d) => !dead.includes(d));
  const gone = [...dead, ...runs.slice(0, Math.max(0, runs.length - keep))];
  for (const d of gone) fs.rmSync(d, { recursive: true, force: true });
  return gone;
}

// брошенные временные копии сайта прошлых прогонов (упали/убиты — finally не сработал); моложе maxAgeH часов не трогаем
export function sweepStaleTmp(maxAgeH = 3) {
  const t = os.tmpdir(), now = Date.now(), gone = [];
  let names = [];
  try { names = fs.readdirSync(t); } catch { return gone; }
  for (const n of names) {
    if (!/^chka-check-(A|B)-[A-Za-z0-9]+$/.test(n) && n !== 'chka-check-retry-diff.png') continue;
    const p = path.join(t, n);
    try {
      if (now - fs.statSync(p).mtimeMs < maxAgeH * 3600e3) continue;
      fs.rmSync(p, { recursive: true, force: true }); gone.push(p);
    } catch { /* занято или уже убрано */ }
  }
  return gone;
}

// после отчёта: совпавшие побайтно снимки не хранить. keepFiles — Set относительных путей 'A/…png' / 'B/…png', нужных отчёту.
// Всё остальное .png в A/ и B/ (совпавшие, варианты name~sha.png страниц, служебные) удаляем. diff/ не трогаем.
export function dropMatchedShots(out, keepFiles) {
  let n = 0, bytes = 0;
  const walk = (dir, rel) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name), r = rel + '/' + e.name;
      if (e.isDirectory()) walk(p, r);
      else if (e.name.endsWith('.png') && !keepFiles.has(r)) { bytes += fs.statSync(p).size; fs.rmSync(p, { force: true }); n++; }
    }
  };
  for (const side of ['A', 'B']) if (fs.existsSync(path.join(out, side))) walk(path.join(out, side), side);
  return { n, mb: Math.round(bytes / 1048576) };
}
