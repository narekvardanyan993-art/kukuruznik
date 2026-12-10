// Общее для pin_comment.mjs и pin_cleanup.mjs: прокрутка/раскрытие веток и поиск наших шаблонных комментариев на странице ролика (только чтение).
const sleep = ms => new Promise(r => setTimeout(r, ms));
const RE_MORE = /^(Посмотреть|Просмотреть|Показать|Смотреть)[^]{0,30}(ответ|комментар)|^\d+\s+(ответ|отв)|^Ещё \d+ ответ/i;

// Прокрутка до конца списка + раскрытие всех веток ответов
export async function loadAll(page, platform, rounds = 30) {
  let last = -1, stable = 0;
  for (let i = 0; i < rounds && stable < 3; i++) {
    const clicked = await page.evaluate(re => {
      const R = new RegExp(re.s, re.f); let n = 0;
      for (const b of document.querySelectorAll('button, [role=button], div[tabindex], span[role=button]')) {
        const t = (b.innerText || '').trim(); const r = b.getBoundingClientRect();
        if (t.length < 60 && R.test(t) && r.width > 0 && r.height > 0 && r.y > 0 && r.y < innerHeight) { b.click(); n++; }
      }
      return n;
    }, { s: RE_MORE.source, f: 'i' });
    await sleep(clicked ? 2500 : 1200);
    if (platform === 'youtube') await page.evaluate(() => window.scrollBy(0, 650));
    else { await page.mouse.move(1060, 560); await page.mouse.wheel(0, 700); }
    await sleep(1000);
    const cnt = await page.evaluate(() => (document.body.innerText.match(/Ответить/g) || []).length);
    if (cnt === last && !clicked) stable++; else stable = 0;
    last = cnt;
  }
}

// Находит все вхождения MARK; уровень — по отступу аватарки своей карточки (ближайшая выше в DOM) относительно самой левой аватарки комментариев:
// у ответов аватарка сдвинута вправо. (Кнопка «Ответить» и текст для этого не годятся: их x зависит от ширины даты/имени.)
export async function scanPage(page, mark) {
  return page.evaluate(mark => {
    const vis = r => r.width > 0 && r.height > 0;
    const avs = [...document.querySelectorAll('img, image, canvas')].filter(e => { const r = e.getBoundingClientRect(); return vis(r) && r.width >= 20 && r.width <= 60 && Math.abs(r.width - r.height) < 6; });
    const avOf = node => { let best = null; for (const a of avs) if (a.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING) { const r = a.getBoundingClientRect(); const nb = (node.nodeType === 3 ? node.parentElement : node).getBoundingClientRect(); if (r.y <= nb.y + 5 && nb.y - r.y < 400) best = a; } return best; };
    const replyBtns = [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && (e.textContent || '').trim() === 'Ответить' && vis(e.getBoundingClientRect()));
    const xs = replyBtns.map(b => avOf(b)).filter(Boolean).map(a => a.getBoundingClientRect().x);
    const base = Math.min(...xs);
    const levelOf = node => { const a = avOf(node); const ax = a ? a.getBoundingClientRect().x : base; return { ax, level: ax - base > 8 ? 'REPLY' : 'TOP' }; };
    const hits = [];
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      if (!n.textContent.includes(mark)) continue;
      const el = n.parentElement; const r = el.getBoundingClientRect();
      if (!vis(r)) continue;
      let row = el; for (let i = 0; i < 12 && row && !/Ответить/.test(row.innerText || ''); i++) row = row.parentElement;
      const rowText = (row?.innerText || '').replace(/\s+/g, ' ').slice(0, 160);
      const pinned = /Закреплен|Прикреплен|Pinned/i.test(row?.innerText || '') || !!row?.querySelector('ytd-pinned-comment-badge-renderer, svg[aria-label="Прикреплено"]');
      const lv = levelOf(n);
      if (el.closest('[data-e2e="comment-level-2"]')) lv.level = 'REPLY'; // TikTok: ответ — второй уровень
      if (el.closest('ytd-comment-thread-renderer')) lv.level = el.closest('ytd-comment-replies-renderer') ? 'REPLY' : 'TOP'; // YouTube: по DOM, аватарки там разного размера
      hits.push({ x: Math.round(r.x), ax: Math.round(lv.ax), y: Math.round(r.y + scrollY), level: lv.level, pinned, rowText });
    }
    // родитель ответа: ближайший выше по странице комментарий верхнего уровня (по «Ответить» его карточки)
    const tops = replyBtns.filter(e => levelOf(e).level === 'TOP').map(e => { let p = e; for (let i = 0; i < 12 && p && (p.innerText || '').length < 30; i++) p = p.parentElement; return { y: e.getBoundingClientRect().y + scrollY, t: (p?.innerText || '').replace(/\s+/g, ' ').slice(0, 70) }; });
    for (const h of hits) if (h.level === 'REPLY') { const above = tops.filter(t => t.y < h.y).sort((a, b) => b.y - a.y)[0]; h.parent = above ? above.t : '?'; }
    return { base, hits };
  }, mark);
}

