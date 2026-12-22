// Монтажёр шаг 3 (Duet A, 19.12): ВРЕМЕНА событий сцен — из sound/events.json (Duet B, единый источник звука и кадра).
// Сцены (scenes.tsx, scenes3.tsx), лист, гейты и звуковой план берут время события отсюда, а не числом в коде.
// Новые типы — events_a.json (пока B не перенёс к себе); сцена может сдвинуть событие под слово голоса: scene.at = { имя: с }.
// Переходы: transitions/pairs.json (B) + pairs_a.json (выход/вход новых типов). Без fs — модуль годится и для Remotion.
import EV_B from '../sound/events.json' with { type: 'json' };
import EV_A from './events_a.json' with { type: 'json' };
import PAIRS_B from '../transitions/pairs.json' with { type: 'json' };
import PAIRS_A from './pairs_a.json' with { type: 'json' };

/** Слитая карта событий: у B приоритет по типу сцены. */
// по типу у B приоритет; A-СТ3.2: строки A с НОВЫМ именем события (EV_A.extra) дописываются к строкам B того же типа
// (фирменный финал: ring, stamp) — одно имя события = одна строка, B не переписывается.
const mergeType = (t) => { const rows = [...(EV_B.schedule[t] ?? EV_A.schedule[t] ?? [])]; for (const r of EV_A.extra?.[t] ?? []) if (!rows.some((q) => q[0] === r[0])) rows.push(r); return rows; };
export const EV = { ...EV_B, schedule: Object.fromEntries([...new Set([...Object.keys(EV_A.schedule), ...Object.keys(EV_B.schedule), ...Object.keys(EV_A.extra ?? {})])].map((t) => [t, mergeType(t)])) };
/** Слитые пары переходов: у B приоритет. */
export const PAIRS = {
  ...PAIRS_B,
  exit: { ...PAIRS_A.exit, ...PAIRS_B.exit },
  entry: { ...PAIRS_A.entry, ...PAIRS_B.entry },
  lineEntries: [...new Set([...PAIRS_B.lineEntries, ...PAIRS_A.lineEntries])],
};

/** Время события name сцены типа type (с от начала сцены). at — сдвиги сцены (scene.at). Нет в карте — fallback. */
export const evAt = (type, name, fallback = 0, at = null) => {
  if (at && typeof at[name] === 'number') return at[name];
  const row = (EV.schedule[type] ?? []).find((r) => r[0] === name);
  return row && typeof row[1] === 'number' ? row[1] : fallback;
};
/** Функция времени для одной сцены: ev('dot') → с. */
export const evFor = (type, at = null) => (name, fallback = 0) => evAt(type, name, fallback, at);

// ---------- переходы по парам (то же правило, что transitions/pairs.mjs B; тест сверяет оба) ----------
export const transitionFor = (from, to, P = PAIRS) => {
  const key = `${from}>${to}`;
  if (P.override?.[key]) return { ...P.override[key], from, to, why: 'override' };
  const exit = P.exit[from], entry = P.entry[to];
  if (exit && P.lineEntries.includes(entry)) return { kind: 'ink', dur: P.kinds.ink.dur, from, to, exit, entry, why: `${exit} → ${entry}` };
  return { kind: 'cut', dur: 0, from, to, exit, entry, why: entry ? `входит предмет (${entry})` : 'нечем перетекать' };
};
export const planCuts = (b, P = PAIRS) => {
  const sc = b.scenes ?? [];
  let t = 0;
  const out = [];
  sc.forEach((s, i) => {
    t += s.dur;
    if (i === sc.length - 1) return;
    const nx = sc[i + 1];
    const base = transitionFor(s.type, nx.type, P);
    const tr = nx.trans ? { ...base, ...nx.trans, why: 'trans сцены ' + (nx.id ?? i + 1) } : base;
    out.push({ at: +t.toFixed(3), ...tr, from: s.id ?? i, to: nx.id ?? i + 1, fromType: s.type, toType: nx.type, idx: i + 1 });
  });
  return out;
};
