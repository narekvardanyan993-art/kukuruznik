// fx/original.js — «Оригинал» (e2.0.29): архивное фото, по которому сделан рисунок кадра. Пункт меню (не на первом кадре, ничего не висит на экране):
// нажал → шторка меню уходит → по рисунку справа налево проходит карандашная линия, за ней проявляется старое фото НА СВОЁМ МЕСТЕ
// (место — effects.original.photo.fit, совмещение по контуру делает станок: stanok.py original). Линию двигает палец или мышь (и ← → на ПК):
// слева живой рисунок, справа фото на бумаге. Сверху — музейная табличка: «Оригинал · 1927», автор / архив, ссылка «источник».
// Закрыть — бирка меню (на это время она «Закрыть»), Esc, смена кадра. Выбор подачи — report/source-photo/compare.jpg (вариант 1 «шторка-карандаш»).
// Фото — DOM поверх сцены (это не часть рисунка, а документ рядом с ним): едет вместе с камерой по точкам кадра (view.project, глубина здания),
// грузится только по нажатию. Время — только E2.Clock (шторка идёт по часам движка: проверки с ?vt=1 видят тот же миг).
// e2.0.30 (отзыв Нарека на e2.0.29): шторка стартует ПО ЦЕНТРУ экрана, а фото стоит так, что его ТОЧКА ЦЕНТРА (effects.original.photo.center —
// то же место, что в середине рисунка) ровно под шторкой; фото не меньше, чем по контуру (fit), и закрывает экран по высоте и обе половины
// (не больше ×2,5 сверх этого — на ПК широкий экран), по вертикали точка — на высоте того же места рисунка. Раньше фото лежало строго по контуру
// и на части кадров уезжало к левому краю — увидеть его можно было, только утащив шторку до конца влево.
// Подпись авторства — мелко на самом фото (справа внизу, видна только на стороне фото), табличка — «Оригинал · год» и «источник».
// Красный случай гейта G20: ?break=orig-shift — точка центра фото сдвинута на четверть экрана (не под шторкой).
E2.Orig = (function () {
  var T = {
    title: { hy: 'Բնօրինակը', ru: 'Оригинал', en: 'Original' }, drawing: { hy: 'նկար', ru: 'рисунок', en: 'drawing' }, photo: { hy: 'լուսանկար', ru: 'фото', en: 'photo' },
    src: { hy: 'աղբյուրը ↗', ru: 'источник ↗', en: 'source ↗' }, approx: { hy: 'մոտ ', ru: 'около ', en: 'c. ' }, by: { hy: 'լուսանկարը՝ ', ru: 'фото: ', en: 'photo: ' },
    drag: { hy: 'Տեղաշարժեք գիծը', ru: 'Двигайте линию', en: 'Drag the line' }
  };
  var cfg = null, root = null, side = null, img = null, cred = null, line = null, knob = null, plate = null, pT = null, pC = null, pA = null, tagL = null, tagR = null;
  var on = false, fr = -1, cut = 1, target = 1, closing = false, drag = null, rect = null, t0 = 0, ready = false, OPEN_TO = 0.5;
  function tr(k) { return T[k][E2.lang()] || T[k].en; }
  function loc(v) { return v && typeof v === 'object' ? (v[E2.lang()] || v.en || '') : (v || ''); }
  function el(tag, cls, parent) { var e = document.createElement(tag); if (cls) e.className = cls; parent.appendChild(e); return e; }
  function photo(i) { var f = cfg.frames[i], o = f && f.effects && f.effects.original; return o && o.photo && f.files && f.files.photo ? o.photo : null; }
  function text() {
    var p = photo(fr); if (!p) return;
    pT.textContent = tr('title') + ' · ' + (p.approx ? tr('approx') : '') + p.year;
    pC.textContent = ''; pC.hidden = true;   // e2.0.30: автор — подписью на самом фото (cred)
    cred.textContent = tr('by') + loc(p.credit) + (p.license ? ' · ' + p.license : '');
    pA.hidden = !p.url; if (p.url) { pA.href = p.url; pA.textContent = tr('src'); }
    tagL.textContent = tr('drawing'); tagR.textContent = tr('photo');
    knob.setAttribute('aria-label', tr('drag'));
  }
  function setCut(x) { target = E2.clamp(x, 0, 1); }
  function fromClient(cx) { var r = root.getBoundingClientRect(); return (cx - r.left) / (r.width || 1); }
  function open() {
    var i = E2.Stage.frame(), p = photo(i), sh = E2.fxGet('show');
    if (!p || E2.Stage.fading() || (sh && sh.run)) return false;
    fr = i; on = true; closing = false; ready = false; cut = 1.02; target = OPEN_TO; t0 = E2.Clock.now(); rect = null;
    text();
    img.classList.remove('in');
    img.onload = function () { ready = true; img.classList.add('in'); };
    img.onerror = function () { E2.err('original', 'фото не загрузилось: ' + img.src); close(true); };
    var u = new URL(cfg.frames[i].files.photo, location.href).href;
    if (img.src !== u) img.src = u; else if (img.complete && img.naturalWidth) img.onload();
    root.hidden = false; document.body.classList.add('orig-on');
    root.classList.remove('shut'); void root.offsetWidth; root.classList.add('open');
    return true;
  }
  function close(now) {
    if (!on) return false;
    if (now) { on = false; closing = false; root.classList.remove('open'); root.hidden = true; document.body.classList.remove('orig-on'); return true; }
    closing = true; target = 1.04; root.classList.add('shut');
    return true;
  }
  // центр по умолчанию (старые записи без center): точка фото под серединой кадра по fit
  function centerOf(p) { var f = p.fit; return p.center || [E2.clamp((0.5 - f[0]) / ((f[2] - f[0]) || 1), 0.15, 0.85), E2.clamp((0.5 - f[1]) / ((f[3] - f[1]) || 1), 0.15, 0.85)]; }
  function place(S, view) {
    var p = photo(fr), css = view.css(), W = css[0], H = css[1], f = p.fit, d = (S.fa && S.fa.kd) ? S.fa.kd[1] : 0.5, c = centerOf(p);
    var a = view.project(f[0], f[1], d), b = view.project(f[2], f[3], d);
    var fx0 = a[0] * W, fy0 = a[1] * H, fw = (b[0] - a[0]) * W, fh = (b[1] - a[1]) * H;      // фото по контуру (fit) в пикселях экрана
    var asp = p.size ? p.size[0] / p.size[1] : (img.naturalWidth ? img.naturalWidth / img.naturalHeight : fw / (fh || 1));
    var k0 = Math.max(fh, H), k = k0;                                                            // высота фото: не меньше контура и экрана
    var half = Math.min(c[0], 1 - c[0]) * asp;                                                   // доля высоты фото до ближнего бока от точки центра
    if (half > 0 && k * half < W / 2) k = Math.min(W / 2 / half, k0 * 2.5);                      // обе половины экрана — фото (на ПК — не больше ×2,5)
    var pw = k * asp, ph = k, cx = W / 2 + (E2.brk('orig-shift') ? W / 4 : 0);
    var cy = fy0 + c[1] * fh;                                                                    // та же высота, что у этого места на рисунке
    var x0 = cx - c[0] * pw, y0 = E2.clamp(cy - c[1] * ph, H - ph, 0);
    rect = [x0, y0, x0 + pw, y0 + ph];
    img.style.left = x0.toFixed(1) + 'px'; img.style.top = y0.toFixed(1) + 'px';
    img.style.width = pw.toFixed(1) + 'px'; img.style.height = ph.toFixed(1) + 'px';
    // подпись — в правом нижнем углу видимой части фото
    cred.style.right = Math.max(8, W - Math.min(W, x0 + pw) + 8).toFixed(1) + 'px';
    cred.style.bottom = Math.max(72, H - Math.min(H, y0 + ph) + 8).toFixed(1) + 'px';   // выше бирки «Закрыть» внизу экрана
    return css;
  }
  function step(S, view) {
    if (!on) return;
    if (E2.Stage.frame() !== fr || E2.Stage.fading()) { close(true); return; }
    var css = place(S, view);
    // шторка: открытие — линия идёт от правого края к середине (пружина), дальше — за пальцем (мягко, без рывков); закрытие — уходит вправо
    var k = drag ? 0.45 : (E2.Clock.now() - t0 < 1400 && !closing ? 0.07 : 0.16);
    cut += (target - cut) * E2.lerpK(k, S.dt || 16.667);
    if (Math.abs(target - cut) < 0.0005) cut = target;
    if (closing && cut > 1.0) { close(true); return; }
    var x = cut * css[0];
    side.style.clipPath = side.style.webkitClipPath = 'inset(0 0 0 ' + x.toFixed(1) + 'px)';
    line.style.transform = knob.style.transform = 'translateX(' + x.toFixed(1) + 'px)';
    root.classList.toggle('edge-l', cut < 0.2); root.classList.toggle('edge-r', cut > 0.8);
  }
  function init(c) {
    cfg = c;
    if (!cfg.frames.some(function (f, i) { return !!photo(i); })) return;
    var stage = document.getElementById('stage');
    root = el('div', '', stage); root.id = 'orig'; root.hidden = true;
    side = el('div', 'og-side', root); el('div', 'og-paper', side);
    img = el('img', 'og-img', side); img.alt = ''; img.decoding = 'async'; img.draggable = false;
    cred = el('small', 'og-credit', side);
    line = el('div', 'og-line', root);
    line.innerHTML = '<svg viewBox="0 0 12 100" preserveAspectRatio="none" aria-hidden="true"><path class="l1" d="M6 0 Q4.6 22 6.4 46 T5.6 100"/><path class="l2" d="M7.6 0 Q6.4 26 8 50 T7.2 100"/></svg>';
    knob = el('button', 'og-knob', root); knob.type = 'button';
    knob.innerHTML = '<span class="og-tag og-l"></span><span class="og-dot"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M12.5 10.5 Q9 13.4 6.6 16 Q9 18.7 12.5 21.5 M19.5 10.5 Q23 13.4 25.4 16 Q23 18.7 19.5 21.5"/></svg></span><span class="og-tag og-r"></span>';
    tagL = knob.querySelector('.og-l'); tagR = knob.querySelector('.og-r');
    plate = el('div', 'og-plate', root); pT = el('b', '', plate); pC = el('span', '', plate); pA = el('a', '', plate); pA.target = '_blank'; pA.rel = 'noopener';
    // палец и мышь: линия идёт туда, где касание (и за протяжкой); касание не наклоняет сцену под фото
    root.addEventListener('pointerdown', function (e) {
      if (plate.contains(e.target)) { e.stopPropagation(); return; }
      e.stopPropagation(); e.preventDefault(); drag = e.pointerId; setCut(fromClient(e.clientX));
      if (root.setPointerCapture) try { root.setPointerCapture(e.pointerId); } catch (err) { /* без захвата протяжка живёт, пока палец над фото */ }
    });
    root.addEventListener('pointermove', function (e) { e.stopPropagation(); if (drag === e.pointerId) setCut(fromClient(e.clientX)); });
    var up = function (e) { if (drag === e.pointerId) drag = null; };
    root.addEventListener('pointerup', up); root.addEventListener('pointercancel', up);
    root.addEventListener('click', function (e) { e.stopPropagation(); });
    window.addEventListener('keydown', function (e) {     // раньше стрелок кадров (core/ui.js): пока открыт оригинал, ← → двигают линию
      if (!on) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.stopPropagation(); e.preventDefault(); setCut(target + (e.key === 'ArrowLeft' ? -0.1 : 0.1)); }
      if (e.key === 'Escape') { e.stopPropagation(); close(); }
    }, true);
  }
  return {
    init: init, step: step, open: open, close: function () { return close(false); },
    on: function () { return on; },
    has: function (i) { return !!cfg && !!photo(i === undefined ? E2.Stage.frame() : i); },
    any: function () { return !!root; },
    relang: function () { if (on) text(); },
    leave: function () { close(true); },
    // проверки (window.__e2.orig): поставить линию сразу (cut 0…1), где фото на экране и где должно быть по fit
    set: function (x) { if (!on) return false; target = cut = E2.clamp(x, 0, 1); return true; },
    state: function () {
      var p = on ? photo(fr) : null;
      return { on: on, frame: fr, cut: +cut.toFixed(4), ready: ready && !!img.naturalWidth, rect: rect, fit: p ? p.fit : null, center: p ? centerOf(p) : null,
        credit: on ? cred.textContent : '', creditBox: on ? cred.getBoundingClientRect().toJSON() : null,
        img: on ? img.getBoundingClientRect().toJSON() : null, plate: on ? plate.getBoundingClientRect().toJSON() : null, text: on ? plate.textContent : '' };
    }
  };
})();
E2.effect({
  name: 'original',
  low: 'on',
  init: function (cfg) { E2.Orig.init(cfg); },
  leave: function () { E2.Orig.leave(); },
  after: function (S, view) { E2.Orig.step(S, view); }
});
