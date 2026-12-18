// Тест «начало роликов правильным числом» без браузера: разборы страниц (синтетические фикстуры той же формы, что у площадок),
// список TikTok (ложная «в списке время не …») и что в stats_collect нет формулы «3-секундные просмотры / просмотры».
//   node tools/test_stats_hook.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { parseTikTokInsight, parseYoutubeEngagement, parseMetaOverall, parseMetaTab, mmss } from './stats_hook.mjs';
import { whenFromLines } from './tiktok_list.mjs';

let n = 0;
const t = (name, fn) => { fn(); n++; console.log('ok', name); };
const ZW = '​';

t('TikTok: удержание на 3-й секунде берётся из кривой, не из первой точки', () => {
  const r = parseTikTokInsight([
    { video_per_duration_realtime: { value: { status: 0, value: 16.59 } } },
    { video_finish_rate_realtime: { value: { status: 0, value: 0.1047 } }, video_retention_rate_realtime: { value: { list: [
      { timestamp: '0', value: 1 }, { timestamp: '1000', value: 0.91 }, { timestamp: '2000', value: 0.75 }, { timestamp: '3000', value: 0.67 }, { timestamp: '4000', value: 0.6 }] } } },
  ]);
  assert.deepEqual(r, { ret3: 67, avgSec: 16.59, finish: 10.5, views: null });
});
t('TikTok: нет данных — null, не ноль и не догадка', () => {
  assert.deepEqual(parseTikTokInsight([{ photo_retention_percent: { status: 2, value: null } }, null]), { ret3: null, avgSec: null, finish: null, views: null });
  assert.equal(parseTikTokInsight([{ video_retention_rate_realtime: { value: { list: [{ timestamp: '0', value: 1 }, { timestamp: '1000', value: 0.9 }] } } }]).ret3, null);
  assert.equal(parseTikTokInsight([{ video_per_duration_realtime: { value: { status: 2, value: 0 } } }]).avgSec, null);
});
t('YouTube: продолжили / не стали смотреть и среднее время', () => {
  const text = ['Ключевые моменты для удержания аудитории', 'С момента публикации', '0:21', 'Средняя продолжительность просмотра', '69 %', 'Средний процент просмотра',
    'Топ по ремиксам', 'Реакция зрителей', `‎⁨Показы в ленте Shorts⁩ • ⁨С момента публикации⁩`, '64,1 %', 'Продолжили смотреть', '35,9 %', 'Не стали смотреть'].join('\n');
  assert.deepEqual(parseYoutubeEngagement(text), { stay: 64.1, swiped: 35.9, avg: '0:21', avgSec: 21, avgPct: 69 });
  assert.deepEqual(parseYoutubeEngagement('Нет данных'), { stay: null, swiped: null, avg: null, avgSec: null, avgPct: null });
});
t('Meta: просмотры раздельно по площадкам (с Facebook / из Instagram) и среднее время вкладки', () => {
  const overall = `Просмотры\n${ZW}\n11,1 тыс.\nПросмотры\n${ZW}\n11,1 тыс.\n6 186 с Facebook\n4 955 из Instagram\n`;
  assert.deepEqual(parseMetaOverall(overall), { fbViews: 6186, igViews: 4955 });
  assert.deepEqual(parseMetaOverall('ничего'), { fbViews: null, igViews: null });
  assert.equal(parseMetaTab('Время просмотра\nСреднее время просмотра\n18 с.\nВремя просмотра\n1 дн.').avgSec, 18);
  assert.equal(parseMetaTab('Среднее время просмотра\n1 мин. 5 с.\n').avgSec, 65);
  assert.equal(parseMetaTab('Среднее время просмотра\n20 ч. 7 мин.\n').avgSec, 20 * 3600 + 7 * 60);
  assert.equal(parseMetaTab('ничего').avgSec, null);
});
t('mmss', () => { assert.equal(mmss(16.59), '0:17'); assert.equal(mmss(65), '1:05'); assert.equal(mmss(null), null); });

// ложная ошибка TikTok «в списке время не …»: строка нового ролика уже есть, а времени в ней ещё нет, ниже — строка соседа с другим временем
const KEY = 'Գիտե՞ս էս կամարի էն կողմը';
t('TikTok-список: недогруженная строка → пусто (ждать), а не время соседа', () => {
  const lines = ['00:38', 'Գիտե՞ս էս կամարի էն կողմը հիմա ինչ կա։ Այս շենքը…', '00:31', 'Другой ролик', '12 дек, 20:00', 'Все', '61K'];
  assert.equal(whenFromLines(lines, KEY), '');
});
t('TikTok-список: догруженная строка → её время', () => {
  const lines = ['00:38', 'Գիտե՞ս էս կամարի էն կողմը հիմա ինչ կա։', 'Закреплено', '19 дек, 21:30', 'Все', '0', '00:31', 'Другой ролик', '12 дек, 20:00'];
  assert.match(whenFromLines(lines, KEY), /^19 дек, 21:30/);
  assert.equal(whenFromLines(lines, 'нет такого'), '');
});

t('stats_collect: формулы «3-секундные / просмотры» больше нет, поля начала добавлены', () => {
  const src = fs.readFileSync(new URL('./stats_collect.mjs', import.meta.url), 'utf8');
  assert.ok(!/views3\s*\/\s*r\.views|100 \* r\.views3|retention = `3 с/.test(src), 'остался неверный процент');
  assert.ok(!/r\.retention|x\.retention/.test(src), 'осталось поле retention');
  assert.ok(/hookTikTok/.test(src) && /hookYoutube/.test(src) && /hookMeta/.test(src), 'нет чтения страниц роликов');
  assert.ok(/hook-metrics\.md/.test(src), 'нет записи hook-metrics.md');
});

console.log(`${n}/${n} зелёных`);
