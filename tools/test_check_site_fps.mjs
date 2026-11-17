#!/usr/bin/env node
// Самопроверка правил fps защитной проверки (tools/check_site_fps.mjs) — без Chrome, на маленьких сайтах-подделках во временной папке.
// Запуск: node tools/test_check_site_fps.mjs   Код выхода 0 — всё как должно быть, 1 — красный случай.
// Зелёное: нетронутая страница (Кукурузник/Ленин при выкладке главной) не мерится; 30–48 fps без падения — только предупреждение;
// одно падение > 25% — второй прогон, а не стоп. Красное (проверка НЕ ослаблена): изменённый движок/кадр/страница — мерится;
// падение > 25% в двух прогонах подряд — стоп; сбой замера по-прежнему проблема (это check_site, проверяется по тексту ниже).
import fs from 'fs';
import os from 'os';
import path from 'path';
import { fileURLToPath } from 'url';
import { FPS_WARN, FPS_DROP, FPS_ROUNDS, pageDeps, viewerFingerprint, fpsToMeasure, judgeFps } from './check_site_fps.mjs';

const T = path.dirname(fileURLToPath(import.meta.url));
let bad = 0, n = 0;
const rec = (name, ok, extra = '') => { n++; if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${!ok && extra ? ' — ' + extra : ''}`); };

// --- сайт-подделка: главная, живое здание на engine-k, здание на engine/, бета-копия ---
function mkSite() {
  const r = fs.mkdtempSync(path.join(os.tmpdir(), 'chka-fps-test-'));
  const w = (f, s) => { fs.mkdirSync(path.dirname(path.join(r, f)), { recursive: true }); fs.writeFileSync(path.join(r, f), s); };
  w('index.html', '<html><link href="assets/hub.css"><a href="kuk/">k</a></html>');
  w('assets/hub.css', 'body{}');
  w('engine-k/viewer.js', 'import "./wall.js"; fetch("../engine-k/config.json");');
  w('engine-k/wall.js', 'var w=1;');
  w('engine-k/config.json', '{"a":1}');
  w('assets/favicon-32.png', 'ico'); w('assets/icon-180.png', 'ico');
  w('kuk/index.html', '<link rel="icon" href="../assets/favicon-32.png"><link rel="apple-touch-icon" href="../assets/icon-180.png"><div id="stage"></div><script src="../engine-k/viewer.js"></script><script src="https://static.example.com/beacon.min.js"></script><a href="about.html">О здании</a><script>var F=["frames/v_0.webp","frames/v_0_night.webp"];fetch("building.json")</script>');
  w('kuk/building.json', '{"title":"kuk"}');
  w('kuk/frames/v_0.webp', 'day0');
  w('kuk/frames/v_0_night.webp', 'night0');
  w('kuk/frames/v_1_sunset.webp', 'sunset1');   // адрес собирается в коде — в тексте его нет, но он в frames/
  w('kuk/card.webp', 'card');
  w('kuk/about.html', '<link href="../assets/hub.css"><p>about</p>');   // как на сайте: about тянет стили главной
  w('engine/viewer.js', 'var e=1;');
  w('pogos/index.html', '<div id="stage"></div><script src="/engine/viewer.js"></script><script>var F=["frames/a.webp"]</script>');
  w('pogos/frames/a.webp', 'a');
  return { r, w };
}
const kuk = { id: 'kuk', kind: 'viewer', url: '/kuk/' }, pogos = { id: 'pogos', kind: 'viewer', url: '/pogos/' };
const A = mkSite();
try {
  // 1. зависимости страницы
  const d = new Set(pageDeps(A.r, 'kuk/index.html'));
  rec('pageDeps: движок по ../ и его транзитивные файлы', ['engine-k/viewer.js', 'engine-k/wall.js', 'engine-k/config.json'].every((f) => d.has(f)), [...d].join(','));
  rec('pageDeps: кадры и building.json здания', d.has('kuk/frames/v_0.webp') && d.has('kuk/building.json'));
  rec('pageDeps: главная, about (ссылка) и её стили, внешний адрес — не зависимость', !d.has('index.html') && !d.has('kuk/about.html') && !d.has('assets/hub.css') && ![...d].some((f) => f.includes('beacon')), [...d].join(','));
  rec('pageDeps: адрес от корня (/engine/viewer.js)', new Set(pageDeps(A.r, 'pogos/index.html')).has('engine/viewer.js'));

  // 2. отпечатки: копия сайта с правками
  const B = mkSite();
  try {
    const fp = (root, t) => viewerFingerprint(root, t);
    rec('отпечаток: две одинаковые копии совпадают', fp(A.r, kuk) === fp(B.r, kuk) && fp(A.r, pogos) === fp(B.r, pogos));
    B.w('index.html', '<html>новая главная с кнопкой покупки</html>'); B.w('assets/hub.css', 'body{color:red}'); B.w('kuk/about.html', '<p>новый подвал</p>'); B.w('kuk/card.webp', 'card2');
    B.w('assets/favicon-32.png', 'ico2'); B.w('assets/icon-180.png', 'ico2');
    rec('выкладка главной (главная, стили, about, карточка, значки вкладки): отпечаток здания НЕ меняется', fp(A.r, kuk) === fp(B.r, kuk) && fp(A.r, pogos) === fp(B.r, pogos));
    const tB = [kuk, pogos], pairs = tB.map((t) => ({ bId: t.id, aId: t.id }));
    const fpA = Object.fromEntries(tB.map((t) => [t.id, fp(A.r, t)]));
    let fpB = Object.fromEntries(tB.map((t) => [t.id, fp(B.r, t)]));
    rec('выкладка главной: fps не мерится ни у кого', fpsToMeasure(pairs, fpA, fpB).length === 0);
    B.w('engine-k/wall.js', 'var w=2;');
    fpB = Object.fromEntries(tB.map((t) => [t.id, fp(B.r, t)]));
    rec('КРАСНЫЙ случай: движок здания изменён (транзитивный файл) → мерится только оно', JSON.stringify(fpsToMeasure(pairs, fpA, fpB).map((p) => p.bId)) === '["kuk"]');
    B.w('engine-k/wall.js', 'var w=1;'); B.w('kuk/frames/v_1_sunset.webp', 'sunset1-new');
    rec('КРАСНЫЙ случай: кадр, адрес которого собирается в коде, изменён → мерится', fp(B.r, kuk) !== fpA.kuk);
    B.w('kuk/frames/v_1_sunset.webp', 'sunset1'); B.w('kuk/frames/v_2.webp', 'new frame');
    rec('КРАСНЫЙ случай: новый файл в frames/ → мерится', fp(B.r, kuk) !== fpA.kuk);
    fs.rmSync(path.join(B.r, 'kuk/frames/v_2.webp'));
    B.w('pogos/index.html', fs.readFileSync(path.join(B.r, 'pogos/index.html'), 'utf8') + '<!-- e2 -->');
    rec('КРАСНЫЙ случай: сама страница просмотрщика изменена → мерится', fp(B.r, pogos) !== fpA.pogos && fp(B.r, kuk) === fpA.kuk);
    rec('новое здание (нет на сайте) → мерится', fpsToMeasure([{ bId: 'nik', aId: 'nik' }], fpA, { nik: 'x' }).length === 1);
    rec('эталон без отпечатков (fpA = null) → мерятся все', fpsToMeasure(pairs, null, fpB).length === 2);
  } finally { fs.rmSync(B.r, { recursive: true, force: true }); }
} finally { fs.rmSync(A.r, { recursive: true, force: true }); }

// 3. решение по замерам
const S = (day, night) => ({ 'день, кадр 1': { fps: day }, 'ночь, кадр 2': { fps: night } });
let j = judgeFps('kuk', [{ a: S(44, 38), b: S(36, 31) }]);   // Mac mini: 30–48, разброс ±20%
rec('ниже 50, падение ≤ 25% → только предупреждения, не стоп', j.fails.length === 0 && j.warns.length === 2 && !j.needAnotherRound, JSON.stringify(j));
j = judgeFps('kuk', [{ a: S(60, 60), b: S(45, 60) }]);
rec('ровно 25% → не стоп и без повтора (правило «больше чем на 25%»)', j.fails.length === 0 && !j.needAnotherRound);
j = judgeFps('kuk', [{ a: S(60, 60), b: S(40, 60) }]);
rec('одно падение > 25% → второй прогон, а не стоп', j.fails.length === 0 && j.needAnotherRound);
j = judgeFps('kuk', [{ a: S(60, 60), b: S(40, 60) }, { a: S(58, 60), b: S(52, 60) }]);
rec('повтор не подтвердил падение → зелёная', j.fails.length === 0 && j.rows['день, кадр 1'].b2 === 52 && j.rows['день, кадр 1'].a2 === 58);
j = judgeFps('kuk', [{ a: S(60, 60), b: S(40, 60) }, { a: S(60, 60), b: S(41, 60) }]);
rec('КРАСНЫЙ случай: падение > 25% в двух прогонах подряд → стоп своим сообщением', j.fails.length === 1 && /2 прогонах подряд/.test(j.fails[0]) && j.rows['день, кадр 1'].bad && !j.rows['ночь, кадр 2'].bad, JSON.stringify(j.fails));
j = judgeFps('kuk', [{ a: S(60, 60), b: S(40, 60) }, { a: S(60, 60), b: {} }]);
rec('повтор не дал числа → не стоп по fps (сбой замера краснеет отдельно как проблема)', j.fails.length === 0);
j = judgeFps('nik', [{ a: null, b: S(30, 30) }]);
rec('новое здание без «было»: 30 fps → предупреждение, не стоп', j.fails.length === 0 && j.warns.length === 2);
rec('константы: предупреждение 50, падение 25%, два прогона', FPS_WARN === 50 && FPS_DROP === 0.25 && FPS_ROUNDS === 2);

// 4. проводка в check_site.mjs: старое правило убрано, новое подключено, сбой повторного замера — проблема
const cs = fs.readFileSync(path.join(T, 'check_site.mjs'), 'utf8');
rec('check_site: старого FPS_MIN нет, правила из check_site_fps.mjs', !/FPS_MIN/.test(cs) && cs.includes("from './check_site_fps.mjs'") && cs.includes('judgeFps(') && cs.includes('fpsToMeasure('));
rec('check_site: замер только у fpsIds, второй прогон — fpsPass, сбой повтора — в проблемах', cs.includes('fpsIds.has(x.id)') && cs.includes('fpsPass(') && cs.includes("fpsRetryProblems[row.bId]") && cs.includes("type: 'сбой fps-замера'"));
const iB = cs.indexOf("const rb = await fpsPass('B'"), iA = cs.indexOf("const ra = aRoot ? await fpsPass('A'");
rec('check_site: второй прогон в обратном порядке (B, потом A) — дрейф машины не даёт два красных подряд', iB > 0 && iA > iB);
rec('check_site: пиксельное сравнение строгое, как было', cs.includes('const NOISE_PX = 200, NOISE_DELTA = 60, REGION_PAD = 6;') && cs.includes('if (a && T.changed) { if (allowed) T.status = \'changed\'; else { T.status = \'fail\';'));

console.log(`\n${bad ? 'КРАСНЫЙ' : 'ЗЕЛЁНЫЙ'}: ${n - bad}/${n}`);
process.exit(bad ? 1 : 0);
