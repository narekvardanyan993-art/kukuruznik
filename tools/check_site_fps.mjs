// Правила fps для tools/check_site.mjs (18.11.2026) — чистая логика без Chrome, её проверяет tools/test_check_site_fps.mjs.
//
// Почему так: Mac mini M2 в headless Chrome даёт 30–48 fps на страницах, которые выкладка НЕ меняла (Кукурузник, Ленин),
// и значения прыгают ±20% от прогона к прогону. Старое правило «ниже 50 или хуже прежнего больше чем на 10%» краснело всегда.
//   1. fps мерится только у просмотрщиков, чьи файлы (страница + движок + кадры — всё, от чего она зависит) в кандидате
//      отличаются от «как на сайте». Нетронутая страница доказана побайтно — замер ничего не добавляет, кроме шума.
//   2. Абсолютный порог FPS_WARN (50) — предупреждение в отчёте и выводе, не стоп.
//   3. Стоп — только если fps сценария упал больше чем на FPS_DROP (25%) против «как на сайте» в ДВУХ прогонах подряд
//      (второй прогон заново мерит обе копии в ОБРАТНОМ порядке — B, потом A, чтобы просадка машины по ходу прогона не топила
//      кандидата оба раза; первый зелёный — второго нет).
// Пиксели, ошибки, 404, шапка, сбой самого замера — не затронуты: они краснеют как раньше.
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';

export const FPS_WARN = 50;     // ниже — предупреждение (не стоп)
export const FPS_DROP = 0.25;   // падение против «как на сайте» больше этой доли…
export const FPS_ROUNDS = 2;    // …в стольких прогонах подряд — стоп

// Разбор как в build_pages.page_deps (publish_engine и publish_hub доверяют ему «нетронутость» страниц):
// все строки, похожие на путь к файлу известного типа, считаются от папки файла-владельца и от папки страницы; обход транзитивный.
const DEP_TOKEN = /[A-Za-z0-9_./~%@+-]+\.(?:html|js|mjs|css|json|webp|png|jpe?g|svg|gif|ico|woff2?|ttf|mp3|ogg|wav|m4a|mp4|webm|txt|webmanifest)\b/g;
const DEP_TEXT = new Set(['.html', '.js', '.mjs', '.css', '.json', '.webmanifest']);
const isFile = (f) => { try { return fs.statSync(f).isFile(); } catch { return false; } };

// Отличие от page_deps: другие .html (ссылки <a href="about.html">) — не зависимость и не обходятся: просмотрщик их не грузит, а через них
// в отпечаток попали бы стили главной и подвал about/history — и выкладка главной снова мерила бы fps Кукурузника и Ленина.
export function pageDeps(root, pageRel) {
  root = path.resolve(root);
  const page = path.resolve(root, pageRel);
  const seen = new Set(), todo = [page];
  while (todo.length) {
    const f = todo.pop();
    if (seen.has(f) || !isFile(f)) continue;
    if (f !== page && path.extname(f).toLowerCase() === '.html') continue;
    seen.add(f);
    if (!DEP_TEXT.has(path.extname(f).toLowerCase())) continue;
    const text = fs.readFileSync(f, 'utf8');
    for (const m of text.matchAll(DEP_TOKEN)) {
      const tok = m[0];
      if (/https?:\/\/[^\s"'()<>]*$/.test(text.slice(Math.max(0, m.index - 300), m.index + tok.length))) continue;   // внешний адрес
      const clean = tok.split('?')[0];
      const bases = tok.startsWith('/') ? [root] : [path.dirname(f), path.dirname(page)];
      for (const base of bases) {
        const c = path.resolve(base, clean.replace(/^\/+/, ''));
        if (c.startsWith(root + path.sep) && isFile(c)) todo.push(c);
      }
    }
  }
  return [...seen].map((f) => path.relative(root, f).split(path.sep).join('/'));
}

// Отпечаток просмотрщика: страница, всё, от чего она зависит, и (на случай адресов, собранных в коде) все файлы папки frames/ здания.
// Пути — относительно папки здания для её собственных файлов, иначе от корня: пара beta/kukuruznik ⇄ kukuruznik сравнима.
const ICON_RE = /(^|\/)(favicon[^/]*|apple-touch-icon[^/]*|icon-\d+[^/]*|icons\/[^/]+)\.(png|ico|svg|webp)$/i;
// 28.11: счётчик assets/chka-count.js подключён и у живых зданий, а едет с выкладкой главной; под navigator.webdriver (check_site)
// он не грузится вовсе — на fps не влияет, значит, и в отпечаток не входит.
const COUNTER_RE = /(^|\/)assets\/chka-count\.js$/;
export function viewerFingerprint(root, target) {
  root = path.resolve(root);
  const dir = target.url.replace(/^\/+|\/+$/g, '');
  const page = dir ? `${dir}/index.html` : 'index.html';
  if (!isFile(path.join(root, page))) return null;
  // значки вкладки и «на экран Домой» (favicon, icon-180, icons/…) на кадр не влияют, а едут с выкладкой главной — не в отпечаток
  const files = new Set(pageDeps(root, page).filter((f) => !ICON_RE.test(f) && !COUNTER_RE.test(f)));
  const walk = (d) => { let es; try { es = fs.readdirSync(path.join(root, d), { withFileTypes: true }); } catch { return; }
    for (const e of es) { const r = `${d}/${e.name}`; if (e.isDirectory()) walk(r); else if (e.isFile()) files.add(r); } };
  walk(dir ? `${dir}/frames` : 'frames');
  const h = crypto.createHash('sha256');
  for (const f of [...files].sort()) {
    const key = dir && f.startsWith(dir + '/') ? '@/' + f.slice(dir.length + 1) : f;
    h.update(key + '\0'); h.update(fs.readFileSync(path.join(root, f))); h.update('\0');
  }
  return h.digest('hex');
}

// Какие пары «кандидат ⇄ как на сайте» мерить. pairs: [{ aId, bId }]; fpA/fpB — отпечатки (id → hex|null); fpA = null — «как на сайте» не
// с чем сверить (старый эталон без отпечатков) → мерить всё. Новое здание (нет aId в fpA) — мерить (только предупреждение по порогу).
export function fpsToMeasure(pairs, fpA, fpB) {
  return pairs.filter(({ aId, bId }) => {
    if (!fpA) return true;
    if (!(aId in fpA)) return true;
    return !fpA[aId] || !fpB[bId] || fpA[aId] !== fpB[bId];
  });
}

// Решение по одной цели. rounds: [{ a: {сценарий: {fps}}|null, b: {сценарий: {fps}} }, …] — прогоны подряд (первый — основной).
// Возвращает { rows: {сценарий: { a, b, drop, warn, bad }}, fails: [текст], warns: [текст], needAnotherRound }.
export function judgeFps(id, rounds) {
  const rows = {}, fails = [], warns = [];
  const first = rounds[0];
  const dropOf = (r, k) => { const av = r.a && r.a[k] ? r.a[k].fps : null, bv = r.b && r.b[k] ? r.b[k].fps : null;
    return av != null && bv != null && av > 0 ? (av - bv) / av : null; };
  let needAnotherRound = false;
  for (const [k, v] of Object.entries(first.b || {})) {
    const av = first.a && first.a[k] ? first.a[k].fps : null;
    const drops = rounds.map((r) => dropOf(r, k));
    const allDropped = drops.length >= FPS_ROUNDS && drops.slice(0, FPS_ROUNDS).every((d) => d != null && d > FPS_DROP);
    const warn = v.fps < FPS_WARN;
    rows[k] = { a: av, b: v.fps, drops, warn, bad: allDropped, b2: rounds[1] && rounds[1].b && rounds[1].b[k] ? rounds[1].b[k].fps : null, a2: rounds[1] && rounds[1].a && rounds[1].a[k] ? rounds[1].a[k].fps : null };
    if (warn) warns.push(`${id}: fps «${k}» ${v.fps} — ниже ${FPS_WARN} (предупреждение, не стоп)`);
    if (allDropped) fails.push(`${id}: fps «${k}» упал больше чем на ${FPS_DROP * 100}% в ${FPS_ROUNDS} прогонах подряд: ` + rounds.slice(0, FPS_ROUNDS).map((r) => `${r.b[k].fps} (было ${r.a[k].fps})`).join(', '));
    if (rounds.length < FPS_ROUNDS && drops[0] != null && drops[0] > FPS_DROP) needAnotherRound = true;
  }
  return { rows, fails, warns, needAnotherRound };
}
