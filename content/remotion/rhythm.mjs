// Проверки ритма R1–R15 (docs/MOTION-V3.md §5) — монтаж v3, 18.11.
// R1–R7, R11, R14, R15 — по разметке планов (plans.mjs → facts; у старых сценариев планы выводятся из карточек);
// R8–R10 — по готовому mp4 (та же формула, что work/motion-ref/_tools/ours.py: YAVG разности соседних кадров,
//          320 px, 30 к/с, серое); R12 — по -vo.json; R13 — по -events.json (+ речь из -vo.json).
// Пороги — ровно из §5; не ослаблять под результат (CLAUDE.md §4). Невыполнимый порог — писать в отчёт.
import { spawnSync } from 'node:child_process';

export const R = {
  R1: { median: 1.6, body: 2.5, last: 2.5, screen: 3.0 },
  R2: { per10: 6 },
  R3: { keys: 7 },
  R4: { maxPerKey: 3, slamGather: 6 },
  R5: { share: 0.10, maxLen: 1.0, zoom: 0.15 },
  R6: { layers: 3, share: 0.70 },
  R7: { fade: 0.25, inMin: 0.2, inMax: 0.4, outMin: 0.1, outMax: 0.2, zoomMin: 0.25, zoomMax: 0.35 },
  R8: { mean: 2.5 },
  R9: { live: 0.15, dead: 0.35, liveAt: 5, deadAt: 1 },
  R10: { share: 0.20, still: 0.15, maxRun: 1.0, tail: 2.5 },
  R11: { text: 0.3, firstCut: 1.0, voice: 0.3 },
  R12: { gap: 0.3 },
  R13: { min: 1.5, max: 3.0, gap: 1.2, accents: 1 },
  R14: { share: 0.80, accents: 1, samePlace: 120 },
  R15: { tol: 0.05 },
};
export const RULE_NAMES = {
  R1: 'длина плана', R2: 'планов на 10 с', R3: 'разных приёмов', R4: 'приём подряд', R5: 'одна статичная картинка по центру', R6: 'слои',
  R7: 'переходы (растворения)', R8: 'средняя разница кадров', R9: 'живые / мёртвые полсекунды', R10: 'стоп-кадр', R11: 'крючок',
  R12: 'паузы голоса', R13: 'звук', R14: 'текст', R15: 'стык в такт',
};
const f2 = (x) => String(+(+x).toFixed(2)).replace('.', ',');
const median = (a) => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : 0; };

// ---------- старые сценарии: планы из карточек (карточка = план «card») ----------
export const legacyFacts = (cards, items, dur) => {
  const cs = [...cards].sort((a, b) => a.at - b.at);
  const caps = items.filter((i) => i.kind === 'caption');
  return cs.map((c, k) => {
    const at = Math.max(0, c.at), end = k + 1 < cs.length ? Math.max(at, cs[k + 1].at) : Math.min(dur, c.at + c.dur);
    const keyZ = (c.cam?.keys ?? []).map((q) => +q[3]);
    const zs = [c.cam?.from?.[2] ?? 1, c.cam?.to?.[2] ?? 1.06, ...keyZ];
    const zoomRange = Math.max(...zs) / Math.min(...zs) - 1;
    const pan = Math.max(Math.abs((c.cam?.from?.[0] ?? 0.5) - (c.cam?.to?.[0] ?? 0.5)), Math.abs((c.cam?.from?.[1] ?? 0.5) - (c.cam?.to?.[1] ?? 0.5)));
    const over = items.filter((i) => !['sfx', 'caption'].includes(i.kind) && i.at < end && (i.dur ? i.at + i.dur : dur) > at);
    const moving = over.filter((i) => ['tag', 'icon', 'loupe', 'tap', 'dot', 'ruler', 'stamp'].includes(i.kind));
    const layers = ['бумага', ...(zoomRange > 0.01 || c.keys?.length || c.float ? ['карточка'] : []), ...(c.compare ? ['ручка шторки'] : []), ...new Set(moving.map((i) => i.kind))];
    const centered = Math.abs((c.x ?? 540) - 540) < 60;
    const fade = (type, d) => ({ type, dur: d });
    const tin = c.at + c.enterDur <= 0.001 ? fade('cut', 0) : c.enter === 'soft' ? fade('fade', c.enterDur) : c.enter === 'depth' ? fade('zoomin', c.enterDur) : fade('slide', c.enterDur);
    const tout = c.exit === 'soft' || c.exit === 'into' || c.exit === 'depth' ? fade('fade', c.exitDur) : c.exit === 'none' ? fade('cut', 0) : fade('slide', c.exitDur);
    const cap = caps.filter((q) => q.at < end && q.at + q.dur > at);
    const tags = over.filter((i) => ['tag', 'chip', 'counter'].includes(i.kind));
    const tx = [...cap, ...tags];
    return {
      i: k, key: 'card', at, dur: +(end - at).toFixed(3), end, tin, tout, tod: false, layers,
      static: centered && !c.compare && !c.keys?.length && zoomRange <= R.R5.zoom && pan <= 0.15 && moving.length === 0,
      text: tx.length ? { from: Math.min(...tx.map((q) => q.at)), to: Math.max(...tx.map((q) => q.at + (q.dur || dur))), box: cap[0]?.box ?? [0, 0, 0, 0], accents: Math.max(0, ...cap.map((q) => (String(q.text).match(/\*[^*]+\*/g) ?? []).length)) } : null,
      legacy: true,
    };
  });
};

// ---------- R1–R7, R11, R14, R15 по планам ----------
export const checkPlanRules = ({ facts, dur, events = [], voice = null }) => {
  const e = [];
  const add = (r, m) => e.push({ r, m: `${r} ${RULE_NAMES[r]}: ${m}` });
  const P = facts, n = P.length;
  if (!n) { add('R1', 'планов нет'); return e; }
  const durs = P.map((p) => p.dur);
  // R1
  const md = median(durs);
  if (md > R.R1.median + 1e-6) add('R1', `медиана ${f2(md)} с > ${f2(R.R1.median)} с`);
  P.forEach((p, k) => {
    const last = k === n - 1;
    const lim = last ? R.R1.last : p.screenCam ? R.R1.screen : R.R1.body;
    if (p.dur > lim + 1e-6) add('R1', `план ${k + 1} (${p.key}, ${f2(p.at)}–${f2(p.end)} с) длится ${f2(p.dur)} с > ${f2(lim)} с${last ? ' (финальный)' : ''}`);
  });
  // R2
  const per10 = (n / dur) * 10;
  if (per10 < R.R2.per10 - 1e-6) add('R2', `${f2(per10)} плана на 10 с < ${R.R2.per10} (${n} планов за ${f2(dur)} с)`);
  // R3
  const keys = [...new Set(P.map((p) => p.key))];
  if (keys.length < R.R3.keys) add('R3', `приёмов ${keys.length} (${keys.join(', ')}) < ${R.R3.keys}`);
  // R4
  for (let k = 1; k < n; k++) if (P[k].key === P[k - 1].key) add('R4', `планы ${k} и ${k + 1} — один приём «${P[k].key}» подряд`);
  const cnt = {}; for (const p of P) cnt[p.key] = (cnt[p.key] ?? 0) + 1;
  for (const [k, v] of Object.entries(cnt)) if (v > R.R4.maxPerKey) add('R4', `«${k}» ${v} раз > ${R.R4.maxPerKey}`);
  if ((cnt.slam ?? 0) + (cnt.gather ?? 0) > R.R4.slamGather) add('R4', `slam + gather ${(cnt.slam ?? 0) + (cnt.gather ?? 0)} > ${R.R4.slamGather}`);
  // R5
  const st = P.filter((p) => p.static);
  const stLen = st.reduce((a, p) => a + p.dur, 0);
  if (stLen / dur > R.R5.share + 1e-6) add('R5', `«картинка в центре + зум» ${Math.round((stLen / dur) * 100)} % ролика (${f2(stLen)} с) > ${Math.round(R.R5.share * 100)} % — планы ${st.map((p) => p.i + 1).join(', ')}`);
  for (const p of st) if (p.dur > R.R5.maxLen + 1e-6) add('R5', `план ${p.i + 1} (${f2(p.at)}–${f2(p.end)} с): одна картинка по центру, движение только зум ≤ 15 %, ${f2(p.dur)} с > ${f2(R.R5.maxLen)} с`);
  // R6
  const rich = P.filter((p) => p.layers.length >= R.R6.layers).length;
  if (rich / n < R.R6.share - 1e-6) add('R6', `≥ ${R.R6.layers} движущихся слоёв у ${rich} из ${n} планов (${Math.round((rich / n) * 100)} % < ${Math.round(R.R6.share * 100)} %); бедные: ${P.filter((p) => p.layers.length < R.R6.layers).map((p) => `${p.i + 1} [${p.layers.join(', ')}]`).join('; ')}`);
  // R7
  P.forEach((p, k) => {
    const nm = `план ${k + 1} (${p.key})`;
    for (const [side, tr] of [['вход', p.tin], ['уход', p.tout]]) {
      if (!tr || tr.type === 'cut') continue;
      if (tr.type === 'fade' && tr.dur > R.R7.fade + 1e-6 && !p.tod) add('R7', `${nm}: ${side} растворением ${f2(tr.dur)} с > ${f2(R.R7.fade)} с (можно только при смене времени суток, "tod": true)`);
      else if (side === 'вход' && tr.type !== 'fade' && (tr.dur < R.R7.inMin - 1e-6 || tr.dur > R.R7.inMax + 1e-6)) add('R7', `${nm}: вход «${tr.type}» ${f2(tr.dur)} с — нужно ${f2(R.R7.inMin)}–${f2(R.R7.inMax)} с`);
      else if (side === 'уход' && tr.type === 'zoom' && (tr.dur < R.R7.zoomMin - 1e-6 || tr.dur > R.R7.zoomMax + 1e-6)) add('R7', `${nm}: пролёт ${f2(tr.dur)} с — нужно ${f2(R.R7.zoomMin)}–${f2(R.R7.zoomMax)} с`);
      else if (side === 'уход' && tr.type !== 'zoom' && tr.type !== 'fade' && (tr.dur < R.R7.outMin - 1e-6 || tr.dur > R.R7.outMax + 1e-6)) add('R7', `${nm}: уход «${tr.type}» ${f2(tr.dur)} с — нужно ${f2(R.R7.outMin)}–${f2(R.R7.outMax)} с`);
    }
  });
  // R11
  if (P[0].at > 0.011) add('R11', `первый план начинается на ${f2(P[0].at)} с — кадр 0 пустой`);
  if (P[0].tin?.type === 'fade') add('R11', 'кадр 0 проявляется растворением — кадр 0 должен уже двигаться');
  const t0 = Math.min(...P.filter((p) => p.text).map((p) => p.text.from));
  if (!(t0 <= R.R11.text + 1e-6)) add('R11', `первый текст на ${Number.isFinite(t0) ? f2(t0) : '—'} с > ${f2(R.R11.text)} с`);
  if (n > 1 && P[1].at > R.R11.firstCut + 1e-6) add('R11', `первая смена плана на ${f2(P[1].at)} с > ${f2(R.R11.firstCut)} с`);
  if (n === 1) add('R11', 'план один — смены нет');
  if (!voice?.has) add('R11', 'голоса нет — первое слово ≤ 0,3 с не проверить (ролик без голоса к посту не готов)');
  else if (voice.first > R.R11.voice + 1e-6) add('R11', `первое слово голоса на ${f2(voice.first)} с > ${f2(R.R11.voice)} с`);
  // R14
  const iv = P.filter((p) => p.text).map((p) => [Math.max(0, p.text.from), Math.min(dur, p.text.to)]).sort((a, b) => a[0] - b[0]);
  let cov = 0, c0 = -1, c1 = -1;
  for (const [a, b] of iv) { if (a > c1) { if (c1 > c0) cov += c1 - c0; c0 = a; c1 = b; } else c1 = Math.max(c1, b); }
  if (c1 > c0) cov += c1 - c0;
  if (cov / dur < R.R14.share - 1e-6) add('R14', `текст на экране ${Math.round((cov / dur) * 100)} % времени < ${Math.round(R.R14.share * 100)} %`);
  for (const p of P) if (p.text && p.text.accents > R.R14.accents) add('R14', `план ${p.i + 1}: слов-акцентов ${p.text.accents} > ${R.R14.accents}`);
  const cen = (b) => [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
  const T = P.filter((p) => p.text);
  for (let k = 2; k < T.length; k++) {
    const [a, b, c] = [T[k - 2], T[k - 1], T[k]].map((p) => cen(p.text.box));
    const same = (u, v) => Math.abs(u[0] - v[0]) < R.R14.samePlace && Math.abs(u[1] - v[1]) < R.R14.samePlace;
    if (same(a, b) && same(b, c)) add('R14', `текст планов ${T[k - 2].i + 1}, ${T[k - 1].i + 1}, ${T[k].i + 1} стоит на одном месте — менять место хотя бы через план`);
  }
  // R15
  const beats = [...events.filter((x) => x.file !== null).map((x) => x.t), ...(voice?.onsets ?? [])];
  for (let k = 1; k < n; k++) {
    const b = P[k].at;
    const near = beats.reduce((a, x) => (Math.abs(x - b) < Math.abs(a - b) ? x : a), Infinity);
    if (!(Math.abs(near - b) <= R.R15.tol + 1e-6)) add('R15', `смена плана ${k} → ${k + 1} на ${f2(b)} с: ближайший удар звука / слог голоса ${Number.isFinite(near) ? `на ${f2(near)} с (${f2(Math.abs(near - b))} с)` : 'нет'} — нужно ±${f2(R.R15.tol)} с`);
  }
  return e;
};

// ---------- R12 по -vo.json ----------
export const checkVoiceRules = (vo) => {
  const e = [];
  const add = (m) => e.push({ r: 'R12', m: `R12 ${RULE_NAMES.R12}: ${m}` });
  if (!vo || !vo.voice) { add('голоса нет (content/vo/<имя>.mp3) — ролик без голоса к посту не готов'); return e; }
  for (const s of vo.silences_inside ?? []) add(`тишина внутри голоса ${f2(s.dur)} с на ${f2(s.at)} с ролика > ${f2(R.R12.gap)} с (silencedetect −35 dB)`);
  for (const g of vo.gaps ?? []) if (g.dur > R.R12.gap + 1e-6) add(`между фразами ${g.from} и ${g.to} — ${f2(g.dur)} с тишины > ${f2(R.R12.gap)} с`);
  return e;
};

// ---------- R13 по -events.json (+ речь) ----------
export const checkSoundRules = (evj, vo, dur) => {
  const e = [];
  const add = (m) => e.push({ r: 'R13', m: `R13 ${RULE_NAMES.R13}: ${m}` });
  const ev = (evj?.events ?? []).filter((x) => x.file !== null).sort((a, b) => a.t - b.t);
  const per = ev.length / dur;
  if (per < R.R13.min - 1e-6 || per > R.R13.max + 1e-6) add(`${f2(per)} событий в с (${ev.length} за ${f2(dur)} с) — нужно ${f2(R.R13.min)}–${f2(R.R13.max)}`);
  // тишина: события + речь голоса + длинные звуки закрывают время
  const cover = [...ev.map((x) => [x.t, x.t + Math.max(0.05, x.len ? x.len - (x.fade ?? 0.3) : 0.05)]), ...(vo?.speech ?? [])].sort((a, b) => a[0] - b[0]);
  let cur = 0, worst = { g: 0, at: 0 };
  for (const [a, b] of cover) { if (a - cur > worst.g) worst = { g: a - cur, at: cur }; cur = Math.max(cur, b); }
  if (dur - cur > worst.g) worst = { g: dur - cur, at: cur };
  if (worst.g > R.R13.gap + 1e-6) add(`тишина ${f2(worst.g)} с с ${f2(worst.at)} с > ${f2(R.R13.gap)} с (голос считается звуком)`);
  const acc = ev.filter((x) => x.accent || /^stamp/.test(String(x.type))).length;
  if (acc > R.R13.accents) add(`акцентов ${acc} > ${R.R13.accents}`);
  return e;
};

// ---------- R8–R10 по mp4 (ours.py) ----------
export const measureMotion = (mp4, ff = 'ffmpeg') => {
  const r = spawnSync(ff, ['-hide_banner', '-i', mp4, '-an', '-vf', 'fps=30,scale=320:-2,format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG', '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 1 << 28 });
  const d = [...String(r.stderr).matchAll(/YAVG=([\d.]+)/g)].map((m) => +m[1]);
  return motionStats(d);
};
export const motionStats = (d, fps = 30) => {
  const n = d.length;
  if (!n) return null;
  const dur = n / fps;
  const mean = d.reduce((a, x) => a + x, 0) / n;
  const still = d.filter((x) => x < R.R10.still).length / n;
  const half = [];
  for (let s = 0; s + 15 <= n; s += 15) half.push(d.slice(s, s + 15).reduce((a, x) => a + x, 0) / 15);
  const live = half.filter((h) => h > R.R9.liveAt).length / Math.max(1, half.length), dead = half.filter((h) => h < R.R9.deadAt).length / Math.max(1, half.length);
  let run = 0, maxRun = 0, maxAt = 0;
  const tailFrom = Math.max(0, n - Math.round(R.R10.tail * fps));
  for (let k = 0; k < tailFrom; k++) { if (d[k] < R.R10.still) { run++; if (run > maxRun) { maxRun = run; maxAt = (k - run + 1) / fps; } } else run = 0; }
  return { frames: n, dur: +dur.toFixed(2), mean: +mean.toFixed(2), still: +still.toFixed(3), live: +live.toFixed(2), dead: +dead.toFixed(2), max_half: +Math.max(...half).toFixed(1), still_run: +(maxRun / fps).toFixed(2), still_run_at: +maxAt.toFixed(2) };
};
export const checkMotionRules = (m) => {
  const e = [];
  const add = (r, s) => e.push({ r, m: `${r} ${RULE_NAMES[r]}: ${s}` });
  if (!m) { add('R8', 'замер не удался (нет кадров)'); return e; }
  if (m.mean < R.R8.mean - 1e-9) add('R8', `${f2(m.mean)} < ${f2(R.R8.mean)} (YAVG, 320 px, 30 к/с)`);
  if (m.live < R.R9.live - 1e-9) add('R9', `живых полсекунд (> ${R.R9.liveAt}) ${Math.round(m.live * 100)} % < ${Math.round(R.R9.live * 100)} %`);
  if (m.dead > R.R9.dead + 1e-9) add('R9', `мёртвых полсекунд (< ${R.R9.deadAt}) ${Math.round(m.dead * 100)} % > ${Math.round(R.R9.dead * 100)} %`);
  if (m.still > R.R10.share + 1e-9) add('R10', `стоп-кадров ${Math.round(m.still * 100)} % > ${Math.round(R.R10.share * 100)} %`);
  if (m.still_run > R.R10.maxRun + 1e-9) add('R10', `стоп-кадр ${f2(m.still_run)} с с ${f2(m.still_run_at)} с (вне последних ${f2(R.R10.tail)} с) > ${f2(R.R10.maxRun)} с`);
  return e;
};

/** Сводка: список ошибок → строки, сгруппированные по правилу; и список названных R. */
export const summary = (errs) => {
  const rs = [...new Set(errs.map((x) => x.r))].sort((a, b) => +a.slice(1) - +b.slice(1));
  return { rules: rs, lines: errs.map((x) => x.m) };
};
