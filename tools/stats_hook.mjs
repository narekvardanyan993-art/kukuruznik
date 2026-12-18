// Начало ролика — настоящие цифры по площадкам (читает tools/stats_collect.mjs, тест — tools/test_stats_hook.mjs).
// Почему не «3-секундные просмотры / просмотры» из Meta: «Просмотры» там — воспроизведения И показы, с повторами и обоими
// площадками кросспоста (IG + FB), а «3-секундные просмотры» — метрика Facebook без повторов. Это не доля людей, см. docs/BROWSER-C.md.
// Что берём вместо:
//   TikTok  — «Коэффициент удержания» на 3-й секунде (video_retention_rate_realtime, ответ самой страницы TikTok Studio), среднее время, «просмотрели полностью».
//   YouTube — «Реакция зрителей»: продолжили смотреть / не стали смотреть (просмотрели / пролистали), средняя продолжительность.
//   Meta    — среднее время и просмотры отдельно по Instagram и по Facebook; доли пропусков в Meta Business Suite и на instagram.com нет (только в приложении) → «нет данных».
// Только чтение: переходы по адресам, чтение текста и ответов, которые страница сама запросила.

const NBSP = /[  ​‎‏⁨⁩]/g;
export const norm = s => (s || '').replace(NBSP, ' ').replace(/[ \t]+/g, ' ').trim();
const pct = s => (s == null ? null : +String(s).replace(',', '.'));
export const mmss = sec => (sec == null ? null : `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, '0')}`);
const clock = s => { const m = /^(\d+):(\d\d)$/.exec(s || ''); return m ? +m[1] * 60 + +m[2] : null; };

// ---------- TikTok: ответы /aweme/v2/data/insight/ (массив разобранных JSON) → поля ----------
// video_retention_rate_realtime.value.list = [{timestamp: мс, value: 0..1}], video_per_duration_realtime — среднее время, с,
// video_finish_rate_realtime — доля досмотревших. Чего нет в ответах — null (не считаем сами).
export function parseTikTokInsight(bodies) {
  const out = { ret3: null, avgSec: null, finish: null, views: null };
  for (const d of bodies || []) {
    if (!d || typeof d !== 'object') continue;
    const list = d.video_retention_rate_realtime?.value?.list;
    if (Array.isArray(list)) {
      const p = list.find(x => String(x.timestamp) === '3000');
      if (p && typeof p.value === 'number') out.ret3 = Math.round(p.value * 1000) / 10;
    }
    const avg = d.video_per_duration_realtime?.value;
    if (avg && avg.status === 0 && typeof avg.value === 'number') out.avgSec = avg.value;
    const fin = d.video_finish_rate_realtime?.value;
    if (fin && fin.status === 0 && typeof fin.value === 'number') out.finish = Math.round(fin.value * 1000) / 10;
  }
  return out;
}

// ---------- YouTube Studio: /video/<id>/analytics/hub_engagement (innerText) ----------
export function parseYoutubeEngagement(text) {
  const t = (text || '').replace(NBSP, ' ');
  const out = { stay: null, swiped: null, avg: null, avgSec: null, avgPct: null };
  let m = /([\d.,]+) ?%\s*\n\s*Продолжили смотреть\s*\n\s*([\d.,]+) ?%\s*\n\s*Не стали смотреть/.exec(t);
  if (m) { out.stay = pct(m[1]); out.swiped = pct(m[2]); }
  m = /(\d+:\d\d)\s*\n\s*Средняя продолжительность просмотра\s*\n\s*([\d.,]+) ?%\s*\n\s*Средний процент просмотра/.exec(t);
  if (m) { out.avg = m[1]; out.avgSec = clock(m[1]); out.avgPct = pct(m[2]); }
  return out;
}

// ---------- Meta Business Suite: страница одного ролика /latest/insights/object_insights/ ----------
// Общая вкладка: «Просмотры 11,1 тыс.» и «6 186 с Facebook» / «4 955 из Instagram». Вкладка площадки: «Среднее время просмотра 18 с.».
const intOf = s => { const d = String(s).replace(/\D/g, ''); return d ? +d : null; };
export function parseMetaOverall(text) {
  const t = (text || '').replace(NBSP, ' ');
  const fb = /([\d ]+) с Facebook/.exec(t), ig = /([\d ]+) из Instagram/.exec(t);
  return { fbViews: fb ? intOf(fb[1]) : null, igViews: ig ? intOf(ig[1]) : null };
}
export function parseMetaTab(text) {
  const t = (text || '').replace(NBSP, ' ');
  const out = { avgSec: null };
  const m = /Среднее время просмотра\s*\n\s*(?:(\d+) ч\. ?)?(?:(\d+) мин\. ?)?(?:(\d+) с\.)?/.exec(t);
  if (m && (m[1] || m[2] || m[3])) out.avgSec = (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0);
  return out;
}

// ---------- чтение страниц (Playwright) ----------
const pause = (page, a = 3000, b = 8000) => page.waitForTimeout(a + Math.random() * (b - a)); // §8: пауза 3–8 с между переходами
export { pause };

export async function hookTikTok(page, videoId) {
  const bodies = [];
  const on = async r => {
    if (!/\/aweme\/v2\/data\/insight\//.test(r.url())) return;
    try { bodies.push(JSON.parse(await r.text())); } catch { /* не JSON — пропускаем */ }
  };
  page.on('response', on);
  try {
    await page.goto('https://www.tiktok.com/tiktokstudio/analytics/' + videoId, { waitUntil: 'domcontentloaded' });
    if (/\/login/.test(page.url())) throw new Error('вход в TikTok потерян — пароли не вводим');
    for (let i = 0; i < 12; i++) { // ответ приходит с задержкой; ждём, пока в нём появится кривая удержания
      await page.waitForTimeout(1500);
      if (parseTikTokInsight(bodies).ret3 != null) break;
    }
    return parseTikTokInsight(bodies);
  } finally { page.off('response', on); }
}

export async function hookYoutube(page, ytId) {
  await page.goto(`https://studio.youtube.com/video/${ytId}/analytics/hub_engagement`, { waitUntil: 'domcontentloaded' });
  if (/accounts\.google\.com/.test(page.url())) throw new Error('вход в YouTube потерян — пароли не вводим');
  let r = {};
  for (let i = 0; i < 10; i++) {
    await page.waitForTimeout(1500);
    r = parseYoutubeEngagement(await page.evaluate(() => document.body.innerText));
    if (r.stay != null && r.avg != null) break;
  }
  return r;
}

// Instagram и Facebook одного ролика: две вкладки страницы статистики. Нет вкладки — null.
export async function hookMeta(page, base, contentId) {
  await page.goto(`https://business.facebook.com/latest/insights/object_insights/?${base}&content_id=${contentId}`, { waitUntil: 'domcontentloaded' });
  if (/\/login|loginpage/.test(page.url())) throw new Error('вход в Meta потерян — пароли не вводим');
  await page.getByText('Просмотры').first().waitFor({ timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(4000);
  const out = { ig: null, fb: null };
  Object.assign(out, parseMetaOverall(await page.evaluate(() => document.body.innerText)));
  for (const [key, name] of [['ig', 'Instagram'], ['fb', 'Facebook']]) {
    const tab = page.getByRole('tab', { name }).first();
    if (!(await tab.count())) continue;
    await pause(page, 3000, 6000);
    await tab.click();
    await page.waitForTimeout(5000);
    out[key] = parseMetaTab(await page.evaluate(() => document.body.innerText));
  }
  return out;
}
