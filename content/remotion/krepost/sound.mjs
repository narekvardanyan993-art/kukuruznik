// Звук ролика «Крепость» → sound.json (рецепт tools/sound_system.py recipe). node content/remotion/krepost/sound.mjs <video.mp4> <out.mp4>
// Правила рецепта: тишина перед ударом, под словом звук уступает голосу только в полосе речи; голос ровный (порог LRA снят по задаче 160).
import fs from 'fs'; import path from 'path';
import { V, KEEP, DUR, sceneOf } from './time.mjs';
const HERE = path.dirname(new URL(import.meta.url).pathname), ROOT = path.resolve(HERE, '../../..');
const [video, out] = process.argv.slice(2);
const PK = { 'eleven/pencil_map-1': 0.3, 'eleven/wood_stamp_heavy-1': 0.012, 'eleven/ink_stamp_peel-1': 0.24, 'eleven/map_flutter-1': 0.19, 'eleven/mirror_shimmer-1': 0.5, 'eleven/wall_crumble_soft-1': 0.4, stamp_1: 0.13, 'paper_card-1': 0.09, 'paper_turn-1': 0.34, 'paper_slide-1': 0.13, 'paper_slide-2': 0.29, 'air_move-1': 0.25, 'whoosh_page': 0.05, 'pen_sign-1': 0.3, 'soft/soft_land-1': 0.1, 'soft/soft_enter-1': 0.21, 'gal_card-1': 0.19, 'gal_card-2': 0.02, 'pin_drop-1': 0.23, 'curtain_rise-1': 0.15, 'brush_swipe-1': 0.25, 'hero_loss-2': 0.2, 'soft/soft_swish-2': 0.17, 'stone_crumble-1': 0.33, 'soft/stone_lift-1': 0.06, 'soft/crane_chain-1': 0.08, 'split_slide-1': 0.12, 'soft/key_turn-1': 0.09, 'pop_soft-ui': 0.12, 'soft_drop-1': 0.07 };
const L = (file, db0, o = {}, db = db0 < -7.5 ? db0 + 2.5 : db0) => ({ file, sync: Math.max(0, (o.sync ?? PK[file] ?? 0.02) - (o.from ?? 0)), db, ...o, ...(o.sync !== undefined ? { sync: o.sync - (o.from ?? 0) } : {}) });
const ev = [], E = (t, what, layers, o = {}) => ev.push({ t: +t.toFixed(3), what, sound: '', layers: layers.map((l) => ({ ...l, sync: +l.sync.toFixed(3) })), ...o });
// ---------- 1 крючок: рецепт v2 крючка 3, штампы — дерево ----------
const h = JSON.parse(fs.readFileSync(path.join(ROOT, 'content/remotion/karta/hook/hook3-sound-v2.json'), 'utf8'));
for (const e of h.events) {
  if (/штамп/.test(e.what)) { const p = /Петер/.test(e.what); E(e.t, e.what, [L('eleven/wood_stamp_heavy-1', p ? -2 : -3, { rate: p ? 0.92 : 1, fade_out: 0.15 }), L('stamp_1', p ? -5 : -6, { from: 0.08, len: 0.12, fade_out: 0.05 })], { hush_before: 0.2 }); E(e.t + 0.2, e.what + ' — отлип', [L('eleven/ink_stamp_peel-1', -13, { len: 0.4 })]); continue; }
  if (e.t > 7.2) continue;
  ev.push({ ...e, layers: e.layers.map((l) => ({ ...l, ...(e.t + (l.len ?? 1) > 7.4 ? { len: Math.max(0.2, 7.4 - e.t), fade_out: 0.25 } : {}) })) });
}
// ---------- 2 крепость ----------
E(7.42, 'лист плана', [L('whoosh_page', -9)]);
[['1', V(8.46)], ['8', V(9.84)], ['2', V(10.22)], ['7', V(10.22) + 0.12]].forEach(([d, t]) => E(t + 0.05, 'цифра ' + d, [L('soft/key_1', -8, { rate: 0.8 + (d === '7' ? 0.05 : 0) })]));
E(7.75, 'перо ведёт контур', [L('eleven/pencil_map-1', -9, { from: 0, sync: 0.2, len: 1.35, fade_in: 0.1, fade_out: 0.3 })]);
[0, 0.42, 0.85].forEach((d, i) => E(9.25 + d, 'стены встают', [L('soft/stone_lift-1', -6 + i, { rate: 0.92 + i * 0.07 }), L('stone_crumble-1', -15, { len: 0.5, sync: 0.1 })]));
E(V(11.55) + 0.05, 'декабрь', [L('brush_swipe-1', -11)]);
E(10.38, 'дальний выстрел', [L('heart_thump-1', -5, { rate: 0.75 }), L('eleven/dome_collapse-1', -15, { len: 1.1, fade_out: 0.6 })]);
E(10.72, 'второй', [L('heart_thump-1', -8, { rate: 0.68 })]);
E(V(12.83) + 0.4, 'сабля в ножны', [L('split_slide-1', -9, { rate: 1.25, fade_in: 0.05 })]);
E(V(13.75), 'щёлк ножен', [L('soft/sign_clang-1', -9, { len: 0.5, sync: 0.07 }), L('box_thud-1', -8)]);
E(V(14.60) + 0.1, 'саблю убрали', [L('soft/soft_swish-2', -9)]);
E(V(14.70), 'дворец засветился', [L('soft/soft_glow-1', -10, { sync: 0.06, fade_out: 0.5 })]);
E(V(15.22) + 0.1, 'маска', [L('soft/soft_enter-1', -5)]);
E(V(16.0) + 0.05, 'вторая маска', [L('soft/soft_enter-1', -6, { rate: 0.88 })]);
// ---------- 3 зеркала ----------
E(16.0, 'снимок дворца встал', [L('gal_card-2', -4), L('paper_card-1', -8)]);
{ const a = V(18.84) - 0.32, b = V(19.74) - 0.24; for (let i = 0; i < 9; i++) { const u = i / 8; E(a + 0.18 + (b - a) * u, 'осколок ' + (i + 1), [L('hero_place-1', -11 + 3 * u, { sync: 0.08, rate: 0.85 + 0.3 * ((i * 5) % 9) / 9, len: 0.3 })]); } }
E(V(19.74) - 0.06, 'блик по зеркалам', [L('eleven/mirror_shimmer-1', -8, { from: 0.25, len: 1.5, sync: 0.45, fade_out: 0.6 })]);
E(V(19.74) + 0.2, 'осколки перевернулись', [L('eleven/map_flutter-1', -12, { rate: 1.2 })]);
// ---------- 4 зал ----------
[0, 0.13, 0.26, 0.39].forEach((d, i) => E(20.38 + d, 'ряд стульев', [L('pen_sign-1', -12 + i, { from: 0.15, len: 0.35, rate: 1.1 - i * 0.05 }), L('soft_drop-1', -11 + i, { rate: 0.8 })]));
E(V(22.40) - 0.06, 'свет на кресло', [L('soft/breaker_clunk-1', -6, { len: 0.4, fade_out: 0.2 }), L('soft_bloom-1', -11, { fade_out: 0.6 })]);
E(V(22.40) + 0.2, 'цилиндр лёг', [L('soft/soft_land-1', -7)]);
E(V(22.40) + 0.42, 'рукопись легла', [L('paper_card-1', -7)]);
E(V(23.30) + 0.05, 'рукопись поднялась', [L('paper_turn-1', -7)]);
E(V(23.30) + 0.45, 'перо пишет', [L('eleven/pencil_map-1', -12, { from: 0, sync: 0.15, len: 1.4, fade_in: 0.08, fade_out: 0.25 })]);
[0, 0.16, 0.32].forEach((d, i) => E(V(24.95) + d, 'лист в стопку', [L('paper_slide-1', -8, { rate: 0.95 + i * 0.06 })]));
[[26.40, 1], [27.40, 0.9]].forEach(([s, r], i) => { E(V(s), 'штамп ' + (i + 1), [L('eleven/wood_stamp_heavy-1', -3 + i, { rate: r, fade_out: 0.15 }), L('stamp_1', -7, { from: 0.08, len: 0.12, fade_out: 0.05 })], { hush_before: 0.12 }); E(V(s) + 0.2, 'отлип', [L('eleven/ink_stamp_peel-1', -14, { len: 0.4 })]); });
E(V(28.30) + 0.2, 'рукопись обратно', [L('paper_slide-2', -9)]);
// ---------- 5 спектакль ----------
E(27.17, 'гул зала', [L('eleven/theatre_murmur-1', -8, { from: 0.6, len: 1.3, sync: 0.6, fade_in: 0.15, fade_out: 0.55 })]);
{ const a = 27.22, b = V(29.75); for (let i = 0; i < 10; i++) if (i % 2 === 0 || i === 9) E(a + (b - a) * i / 9 + 0.03, 'свеча погасла', [L('soft/cafe_steam-1', -14, { len: 0.22, sync: 0.02, fade_out: 0.14 })]); }
E(V(29.86), 'зал затих', [L('eleven/theatre_hush-1', -11, { from: 0.7, len: 0.4, sync: 0.97, fade_in: 0.05, fade_out: 0.2 })]);
[0, 0.09, 0.18].forEach((d, i) => E(V(30.05) + d + 0.03, 'рампа', [L('light_click-1', -12, { lp: 4000, rate: 0.9 + i * 0.06 })]));
E(V(30.42), 'занавес', [L('curtain_rise-1', -4, { len: 1.2, fade_out: 0.3 }), L('soft/crane_chain-1', -15, { len: 0.7, fade_out: 0.3 })]);
E(V(31.13) + 0.05, 'название', [L('final_chord-2', -7, { fade_out: 0.6 })]);
E(V(31.13) + 0.36, 'название, вторая строка', [L('soft/soft_land-1', -9)]);
E(V(32.92) - 0.02, 'свет сцены на кресле', [L('soft/soft_glow-1', -9, { sync: 0.06, fade_out: 0.5 })]);
E(V(32.92) + 0.75, 'зеркала ловят свет', [L('eleven/mirror_shimmer-1', -13, { from: 0.25, len: 1.3, sync: 0.45, fade_out: 0.6 })]);
E(V(35.28), '«первый»', [L('gal_accent-2', -6, { fade_out: 0.7 })]);
E(V(36.90) + 0.02, '«последний»', [L('hero_loss-2', -5)], { hush_before: 0.25 });
E(V(38.1), 'свет ушёл', [L('soft/switch_off-1', -7)]);
// ---------- 6 Тегеран ----------
E(37.3, 'линия пошла', [L('eleven/pencil_map-1', -13, { from: 0, sync: 0.1, len: 1.4, rate: 0.85, fade_in: 0.1, fade_out: 0.4 })]);
E(V(40.52) + 0.4, 'огонёк погас', [L('soft/cafe_steam-1', -9, { len: 0.7, sync: 0.02, fade_out: 0.4 }), L('hero_loss-1', -6)]);
// ---------- 7 исчезло ----------
E(40.45, 'первый кусок откололся', [L('eleven/crack_stone-1', -8)]);
E(41.0, 'ещё', [L('eleven/crack_stone-1', -11, { rate: 0.85 })]);
E(V(42.62), 'снимок осыпается', [L('eleven/wall_crumble_soft-1', -5, { from: 0.1, sync: 0.4, len: 1.4, fade_out: 0.5 })]);
E(V(43.72), 'зеркала падают', [L('eleven/mirror_shimmer-1', -6, { from: 0.3, len: 1.1, sync: 0.4, rate: 0.9, fade_out: 0.4 }), L('hero_place-1', -8, { sync: 0.08, rate: 0.8 })]);
E(V(44.86), 'стены садятся', [L('eleven/stones_scatter-1', -6, { sync: 0.12, rate: 0.85, fade_out: 0.3 }), L('hero_loss-1', -6)]);
E(V(45.5), 'линия стирается', [L('eleven/pencil_map-1', -10, { from: 0, sync: 0.1, len: 0.9, rate: 0.8, fade_in: 0.05, fade_out: 0.3 })]);
// ---------- 8 сегодня ----------
E(45.2, 'город вырос', [L('eleven/map_flutter-1', -8)]);
E(V(47.30), 'метка', [L('pin_drop-1', -5), L('soft_tap-1', -8)]);
[0, 0.14, 0.3].forEach((d, i) => E(V(48.59) - 0.04 + d, 'камни стены', [L('soft/stone_lift-1', -7 + i, { rate: 1.1 - i * 0.08 })]));
E(V(49.47), 'табличка', [L('hammer_hit-1', -9, { lp: 2500, len: 0.35, sync: 0.004, fade_out: 0.2 })]);
for (let i = 0; i < 9; i++) E(V(51.01) - 0.3 + i * 0.36, 'шаг', [L('soft_tap-1', -15 + (i % 2) * 2, { rate: i % 2 ? 0.72 : 0.66, lp: 1800 })]);
E(V(53.4) + 0.3, 'свет в швах', [L('soft/soft_glow-1', -8, { sync: 0.06, fade_out: 0.6 }), L('eleven/theatre_murmur-1', -13, { from: 0.9, len: 1.9, sync: 0.9, rate: 0.92, lp: 1200, fade_in: 0.6, fade_out: 0.6 })]);
E(V(54.55), 'остановился', [L('soft_tap-1', -10, { rate: 0.62, lp: 1800 })]);
// ---------- 9 девиз ----------
E(55.2, 'лампа гаснет', [L('soft/cafe_steam-1', -8, { len: 0.4, sync: 0.02, fade_out: 0.25 })]);
E(V(57.23) - 0.03, 'лампа горит', [L('light_click-1', -8, { lp: 4000 }), L('final_chord-1', -6, { fade_out: 0.8 })], { hush_before: 0.1 });
const R = { name: 'krepost-v1', note: 'собирает sound.mjs', video, out, dur: DUR, voice: { file: 'content/vo/krepost-v1.mp3', keep: KEEP, peak_db: -3 }, params: { lra_min: 0 }, hush: [[5.76, 6.17]], events: ev.sort((a, b) => a.t - b.t) };
fs.writeFileSync(path.join(HERE, 'sound.json'), JSON.stringify(R, null, 1)); console.log('событий', ev.length);
