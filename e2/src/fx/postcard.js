// fx/postcard.js — открытка «в сторис» 1080×1920 (перенос e1.62: viewer.js «открытка», postcard.js). Рисует открытку библиотека
// e2/lib/postcard.js — копия postcard.js e1.62 байт в байт (табличка, штемпель «Երևան», старая бумага, оборот); она выходит рядом с движком
// (e/<версия>/postcard.js) и грузится в простое, когда все кадры загружены, вместе со шрифтами и бумагой. Здесь — только снимок сцены
// (E2.Stage.snap), карта слоя здания (табличка и штемпель обходят здание), окно и отдача файла.
// Поток — как у e1.62 (уроки §11): нажатие «Открытка» → снимок, обе стороны собраны и закодированы СРАЗУ (до нажатия «Сохранить»);
// «Сохранить» на телефоне — один share с двумя файлами (лицо, оборот) или с одним лицом; share с двумя отклонён → плашка «Открытка готова»
// → лицо, потом «Сохранить оборот». Компьютер — скачивание лица и через 0,4 с оборота. Время — только E2.Clock. Без шейдера, cost 0.
// «Во время праздника» (e1.31/e1.35, postcard.show): шоу ТЕКУЩЕГО кадра встаёт стоп-кадром на замеренной секунде (postcard.show.frames[<кадр>].t,
// ночью — .night), снимок, шоу обрывается; штемпель и табличка обходят то, что шоу изменило в кадре (карта keep — как showMaskOf e1.62).
// Ещё нет (как у e1.62): «Момент» (ползунок суток и погоды — на e2 открытка берёт время и погоду сцены из меню), «Мой год», своя строка и «Кому».
E2.Card = (function () {
  var cfg = null, P = null, lib = 'idle', fontsDone = false, paper = { front: null, back: null, p: null }, bld = {}, cur = null, step2 = false, toastF = null;
  var FONT = '"Chka Serif", "Noto Serif", serif', W = 1080, H = 1920;
  var SAMPLE = { hy: 'Երևան Պողոս-Պետրոս 0123', ru: 'Ереван Погос-Петрос 0123', en: 'Yerevan Poghos-Petros 0123' };
  var T = {
    btn: { hy: 'Բացիկ', ru: 'Открытка', en: 'Postcard' }, save: { hy: 'Պահպանել բացիկը', ru: 'Сохранить открытку', en: 'Save postcard' },
    saveBack: { hy: 'Պահպանել հետնակողմը', ru: 'Сохранить оборот', en: 'Save the back side' }, back: { hy: 'Ավելացնել հետնակողմը', ru: 'Добавить оборот', en: 'Add the back side' },
    ready: { hy: 'Բացիկը պատրաստ է․ սեղմեք՝ պահպանելու համար', ru: 'Открытка готова — нажмите, чтобы сохранить', en: 'Postcard ready — tap to save' },
    close: { hy: 'Փակել', ru: 'Закрыть', en: 'Close' }, exhibit: { hy: 'Ցուցանմուշ', ru: 'Экспонат', en: 'Exhibit' }, rare: { hy: 'Հազվագյուտ', ru: 'Редкая', en: 'Rare' },
    fest: { hy: 'Այս պահը', ru: 'Этот миг', en: 'This moment' }     // e2.0.80 (Нарек 08.12): было «Во время праздника»; hy — вычитать
  };
  var IOS = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var TOUCH = IOS || /Android/i.test(navigator.userAgent) || (window.matchMedia && window.matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0);
  function $(id) { return document.getElementById(id); }
  function tr(k) { return T[k][E2.lang()] || T[k].en; }
  function tx(v) { return v && typeof v === 'object' ? (v[E2.lang()] || v.en || '') : (v || ''); }
  function base(name) { return cfg.engine.base + name + '?v=' + cfg.engine.version; }
  function free(c) { if (c) { c.width = 0; c.height = 0; } }
  function fontsReady() {
    if (fontsDone || !document.fonts || !document.fonts.check) return true;
    try { var s = SAMPLE[E2.lang()]; return document.fonts.check('700 40px ' + FONT, s) && document.fonts.check('400 40px ' + FONT, s); } catch (e) { return true; }
  }
  function loadAll() {   // в простое, когда кадры загружены: библиотека, шрифты трёх письменностей, бумага, слои зданий для карты
    lib = 'loading';
    var sc = document.createElement('script');
    sc.src = base('postcard.js');
    sc.onload = function () { lib = window.ChkaPostcard ? 'ok' : 'fail'; $('cardBtn').hidden = lib !== 'ok'; };
    sc.onerror = function () { lib = 'fail'; E2.err('postcard', 'postcard.js не загрузился'); };
    document.head.appendChild(sc);
    var all = [];
    if (document.fonts && document.fonts.load) {
      Object.keys(SAMPLE).forEach(function (l) { ['400', '700'].forEach(function (w) { all.push(document.fonts.load(w + ' 40px ' + FONT, SAMPLE[l]).catch(function () {})); }); all.push(document.fonts.load('italic 400 40px ' + FONT, SAMPLE[l]).catch(function () {})); });
    }
    Promise.all(all).then(function () { fontsDone = true; });   // document.fonts.check на iOS может и после загрузки отвечать false (e1.36)
    paper.p = Promise.all([['old-paper-1.webp', 'front'], ['old-paper-2.webp', 'back']].map(function (q) {
      return new Promise(function (res) {
        var im = new Image(); im.decoding = 'async';
        im.onload = function () { var d = function () { paper[q[1]] = im; res(); }; if (im.decode) im.decode().then(d, d); else d(); };
        im.onerror = function () { res(); }; im.src = base('paper/' + q[0]);
      });
    }));
    cfg.frames.forEach(function (f, i) { bldLoad(i); });
  }
  function bldLoad(i) {   // альфа слоя здания кадра, 144 px по ширине (тот же файл, что у движка — из кэша)
    var u = (cfg.frames[i].files || {}).building;
    if (i in bld || !u) return;
    bld[i] = 'loading';
    var im = new Image();
    im.onload = function () { try { var c = document.createElement('canvas'); c.width = 144; c.height = Math.max(1, Math.round(144 * im.naturalHeight / im.naturalWidth)); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); bld[i] = c; } catch (e) { bld[i] = null; } };
    im.onerror = function () { bld[i] = null; };
    im.src = u;
  }
  function mask() {   // карта «здание» 108×192 в координатах открытки: тот же «cover»-вырез экрана, что у снимка (e1.62 cardBuildingMask)
    var i = E2.Stage.frame(), m = bld[i], f = E2.Frames.get(i), view = E2.Stage.view();
    bldLoad(i);
    if (!m || m === 'loading' || !f) return null;
    var css = view.css(), cw = css[0], ch = css[1], MW = 108, MH = 192, s = Math.max(W / cw, H / ch), sx = (cw - W / s) / 2, sy = (ch - H / s) / 2;
    var d = f.kd ? f.kd[1] : 0.5, p0 = view.project(0, 0, d), p1 = view.project(1, 1, d);
    var cv = document.createElement('canvas'); cv.width = MW; cv.height = MH;
    var x = cv.getContext('2d', { willReadFrequently: true }), out = new Uint8Array(MW * MH), any = false;
    x.drawImage(m, (p0[0] * cw - sx) * s * MW / W, (p0[1] * ch - sy) * s * MH / H, (p1[0] - p0[0]) * cw * s * MW / W, (p1[1] - p0[1]) * ch * s * MH / H);
    var a = x.getImageData(0, 0, MW, MH).data;
    for (var k = 0; k < out.length; k++) if (a[k * 4 + 3] > 0) { out[k] = a[k * 4 + 3]; any = true; }
    free(cv);
    return any ? out : null;
  }
  function moment() {   // время суток и погода сцены: часы на штемпеле (как «Момент» e1.62: день 13:00, закат 19:20, ночь 23:30) и «редкая»
    var td = E2.fxGet('tod'), wx = E2.fxGet('weather'), n = td && td.state ? td.state.name : 'day', k = wx && wx.state ? wx.state.kind : 'none';
    return { time: { day: '13:00', sunset: '19:20', night: '23:30' }[n] || '13:00', special: n !== 'day' && (k === 'snow' || k === 'rain') };
  }
  // секунда праздника для текущего кадра (как cardShowCfg e1.35) или null — у здания нет праздника, у кадра нет шоу, «уменьшить движение»
  var SHOW_T_DEFAULT = 15;
  function festT() {
    var S = P && P.show, sh = E2.fxGet('show'), i = E2.Stage.frame(), td = E2.fxGet('tod');
    if (!S || !sh || !sh.has(i) || E2.off('show') || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) return null;
    var night = !!(td && td.state && td.state.p > 1.6), m = S.frames && S.frames[String(i)], t = null;
    if (m) t = night && m.night != null ? m.night : m.t;
    else if (S.frame === i) t = night && S.night && S.night.frame === i ? S.night.t : S.t;
    var dur = sh.B.frames[i].effects.show.dur;
    return Math.min(t != null ? t : SHOW_T_DEFAULT, dur - 0.5);
  }
  function festOn() { var b = $('cardFest'); return !!b && !b.hidden && b.getAttribute('aria-pressed') === 'true'; }
  function keepOf(a, b) {   // что шоу изменило в кадре (снимок с шоу минус без него), 108×192, края +1 ячейка — табличка и штемпель туда не ложатся
    var MW = 108, MH = 192, ca = document.createElement('canvas'), cb = document.createElement('canvas'); ca.width = cb.width = MW; ca.height = cb.height = MH;
    var xa = ca.getContext('2d', { willReadFrequently: true }), xb = cb.getContext('2d', { willReadFrequently: true });
    xa.drawImage(a, 0, 0, MW, MH); xb.drawImage(b, 0, 0, MW, MH);
    var A = xa.getImageData(0, 0, MW, MH).data, B = xb.getImageData(0, 0, MW, MH).data, m = new Uint8Array(MW * MH), out = new Uint8Array(MW * MH), i, x, y, dx, dy;
    for (i = 0; i < m.length; i++) if (Math.abs(A[i * 4] - B[i * 4]) + Math.abs(A[i * 4 + 1] - B[i * 4 + 1]) + Math.abs(A[i * 4 + 2] - B[i * 4 + 2]) > 45) m[i] = 1;
    for (y = 0; y < MH; y++) for (x = 0; x < MW; x++) {
      if (!m[y * MW + x]) continue;
      for (dy = -1; dy <= 1; dy++) for (dx = -1; dx <= 1; dx++) { var xx = x + dx, yy = y + dy; if (xx >= 0 && yy >= 0 && xx < MW && yy < MH) out[yy * MW + xx] = 255; }
    }
    free(ca); free(cb);
    return out;
  }
  function fileOf(cv, back) {   // синхронно (toDataURL): между нажатием и share не должно быть ожиданий (iOS, уроки §11); цель ≤ ~1 МБ
    var q = 0.9, u = cv.toDataURL('image/jpeg', q);
    while (u.length * 0.75 > 1024 * 1024 && q > 0.6) { q -= 0.1; u = cv.toDataURL('image/jpeg', q); }
    var bin = atob(u.split(',')[1]), b = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
    var nm = String(cfg.postcardFile || cfg.id + '.png').replace(/\.png$/i, '') + (back ? '-back' : '-front') + '.jpg';   // как e1.62 cardName: у каждой стороны своё имя (e1.36)
    return new File([b], nm, { type: 'image/jpeg' });
  }
  // Табличка e1.62 (e2/lib/postcard.js, копия живого файла, G5 сверяет байты — править её нельзя) переносит и сжимает название, но строку лет рисует одной строкой без
  // подгона: «V–VI դդ. – 1930–1931» вылезала за рамку (Нарек 08.12). На время compose подменяем fillText: строка лет, не влезающая в поле таблички, рисуется мельче —
  // ровно во всю ширину поля (поле — по размеру лет: full 44 → 656, compact 36 → 556, mini 32 → 282 px, как V.maxW − 2·V.pad в библиотеке). Остальные тексты не трогаем.
  var YEARS_INNER = { 44: 656, 36: 556, 32: 282 }, fitLog = null;
  function withFit(years, fn) {
    var proto = window.CanvasRenderingContext2D && window.CanvasRenderingContext2D.prototype;
    if (!proto) return fn();
    var ft = proto.fillText, sr = proto.strokeRect;
    fitLog = { plaque: null, texts: [] };
    function plain(c, t) {     // ширина строки без интервала между буквами (интервал — px·0,08 на букву, как в библиотеке)
      var l0 = c.letterSpacing; try { c.letterSpacing = '0px'; } catch (e) { /* без интервала */ }
      var q = c.measureText(t).width; try { c.letterSpacing = l0; } catch (e) { /* — */ }
      return q;
    }
    proto.fillText = function (t, x, y, mw) {
      var m = /(\d+(?:\.\d+)?)px/.exec(this.font), px = m ? +m[1] : 0, f0 = this.font, ls0 = this.letterSpacing, sp = 'letterSpacing' in this;
      if (years && t === years && YEARS_INNER[px]) {
        var full = plain(this, t) + (sp ? Math.round(px * 0.08) * t.length : 0), np = px;
        if (full > YEARS_INNER[px]) {
          np = Math.max(10,Math.floor(px * YEARS_INNER[px] / full));
          this.font = f0.replace(/(\d+(?:\.\d+)?)px/, np + 'px'); if (sp) this.letterSpacing = Math.round(np * 0.08) + 'px';
          full = plain(this, t) + (sp ? Math.round(np * 0.08) * t.length : 0);
          ft.call(this, t, x, y + (px - np) * 0.1, mw);
          this.font = f0; if (sp) this.letterSpacing = ls0;
          fitLog.texts.push({ t: t, x: x, w: full, px: np, was: px, years: true });
          return;
        }
        fitLog.texts.push({ t: t, x: x, w: full, px: px, was: px, years: true });
      } else if (px >= 20 && px <= 80 && this.textAlign === 'left' && /^(650|700|400)\b/.test(f0)) fitLog.texts.push({ t: t, x: x, w: this.measureText(t).width, px: px, was: px });
      return ft.call(this, t, x, y, mw);
    };
    proto.strokeRect = function (x, y, w, h) { if (String(this.strokeStyle).replace(/\s/g, '') === 'rgba(43,38,34,0.28)' && this.lineWidth === 1 && !fitLog.plaque) fitLog.plaque = { x: x - 0.5, y: y - 0.5, w: w + 1, h: h + 1 }; return sr.call(this, x, y, w, h); };
    try { return fn(); } finally { proto.fillText = ft; proto.strokeRect = sr; }
  }
  function make(src, keep) {   // снимок → лицо и оборот (холсты + файлы) — всё сразу; src, keep — снимок праздника и его карта (иначе — снимок сцены сейчас)
    if (lib !== 'ok') return null;
    var fest = !!src;
    src = src || E2.Stage.snap(W, H);
    if (!src) return null;
    var C = window.ChkaPostcard, lang = E2.lang(), seed = C.seed(), mo = moment(), no = Math.round(+P.no || 0);
    var o = { lang: lang, name: tx(P.name), years: tx(P.years), url: P.url || 'chka.am', line: '', to: '', film: false, paper: paper.front, paperBack: paper.back, font: FONT,
      mask: mask(), keep: keep || null, no: no > 0 ? (no < 10 ? '00' : no < 100 ? '0' : '') + no : '', noLabel: tr('exhibit'), rare: mo.special || fest || C.luck(seed), rareLabel: tr('rare'),
      year: null, seed: seed, code: C.code(seed), time: mo.time, fact: P.fact || null };
    var front, back; withFit(o.years, function () { front = C.compose(src, o); }); back = C.composeBack(src, o);
    free(src);
    return { front: front, back: back, f: fileOf(front, false), b: fileOf(back, true) };
  }
  function preview(id, c) { var p = $(id), dp = Math.min(2, window.devicePixelRatio || 1); p.width = Math.round(180 * dp); p.height = Math.round(320 * dp); p.getContext('2d').drawImage(c, 0, 0, p.width, p.height); }
  function prevSync(busy) {   // живой предпросмотр (e2.0.80): показано то, что сохранится — лицо; оборот только если выбран «Добавить оборот»; пока открытка пересобирается — приглушено
    var pv = document.querySelector('#cardCfg .cc-prev'); if (!pv) return;
    pv.classList.toggle('two', withBack()); pv.classList.toggle('busy', !!busy);
  }
  function put(c) {
    if (cur) { free(cur.front); free(cur.back); }
    cur = c;
    preview('cardPrev', cur.front); preview('cardPrevB', cur.back); prevSync(false);
    step2 = false; toastF = null; $('cardGo').classList.remove('cc-go2'); $('cardGo').textContent = tr('save'); $('cardToast').classList.remove('on');
  }
  // праздник: шоу кадра стоп-кадром на секунде t → ждём, пока ролик встанет на кадр и картинки шоу загрузятся (pending = 0, не меньше 4 тиков,
  // не дольше 6 с) → снимок → шоу обрывается (время суток плавно возвращается само). Пока снимается — «Сохранить» недоступна.
  var festBusy = false;
  function festMake(done) {
    var sh = E2.fxGet('show'), i = E2.Stage.frame(), t = festT(), go = $('cardGo');
    if (t == null || festBusy) { done(null); return; }
    var plain = E2.Stage.snap(W, H);
    if (!plain) { done(null); return; }
    festBusy = true; go.disabled = true;
    sh.run = null;
    if (!sh.start(i)) { festBusy = false; go.disabled = false; free(plain); done(null); return; }
    sh.freeze(t);
    var n = 0, U = window.__e2;
    (function wait() {
      n++;
      if (n < 4 || (n < 60 && U && U.pending && U.pending() > 0)) { E2.Clock.after(100, wait); return; }
      var src = sh.run && sh.run.fr === i && E2.Stage.frame() === i ? E2.Stage.snap(W, H) : null, c = null;
      if (src) c = make(src, keepOf(plain, src));
      sh.run = null; free(plain);
      festBusy = false; go.disabled = false;
      done(c);
    })();
  }
  function openCard() {
    var fb = $('cardFest'), can = festT() != null;
    fb.hidden = !can;
    if (can && festOn()) {
      document.body.classList.add('card-open');
      prevSync(true); festMake(function (c) { c = c || make(); if (c) put(c); else prevSync(false); });
      return true;
    }
    var c = make();
    if (!c) return false;
    put(c);
    document.body.classList.add('card-open');
    return true;
  }
  function closeCard() { document.body.classList.remove('card-open'); $('cardToast').classList.remove('on'); }
  function withBack() { return $('cardBack').getAttribute('aria-pressed') === 'true'; }
  // компьютер — card-front.jpg / card-back.jpg, как e1.62
  function dl(f, name) { var a = document.createElement('a'); a.href = URL.createObjectURL(f); a.download = name || f.name; document.body.appendChild(a); a.click(); a.remove(); }
  function go() {
    if (!cur) return;
    var share = !!(navigator.share && navigator.canShare) && TOUCH, gb = $('cardGo');
    if (!share) { dl(cur.f, 'card-front.jpg'); if (withBack()) { var b = cur.b; E2.Clock.after(400, function () { dl(b, 'card-back.jpg'); }); } return; }
    if (festBusy) return;
    if (step2) { step2 = false; gb.classList.remove('cc-go2'); gb.textContent = tr('save'); navigator.share({ files: [cur.b] }).catch(function () {}); return; }
    if (withBack()) {
      var f = cur.f;
      navigator.share({ files: [cur.f, cur.b] }).catch(function (e) {   // отменил сам — ничего; не умеет два файла — запасной путь
        if (e && e.name === 'AbortError') return;
        toastF = f; $('cardToast').classList.add('on');
      });
      return;
    }
    navigator.share({ files: [cur.f] }).catch(function () {});
  }
  function ui() {
    var b = document.createElement('button'); b.type = 'button'; b.id = 'cardBtn'; b.hidden = true; b.textContent = tr('btn');
    b.addEventListener('click', function (e) { e.stopPropagation(); openCard(); });
    document.body.appendChild(b);
    var s = document.createElement('div'); s.id = 'cardCfg';
    s.setAttribute('role', 'dialog');   // окно «Стекло» (page.html): заголовок группы, превью лица и оборота (подпись при касании), ячейки-«таблетки»
    s.innerHTML = '<h3 class="cc-h" id="cardTitle"></h3><div class="cc-prev"><canvas id="cardPrev" width="1" height="1" data-tip="cardFront"></canvas><canvas id="cardPrevB" width="1" height="1" data-tip="cardBackSide"></canvas></div>' +
      '<button type="button" id="cardBack" aria-pressed="false"></button><button type="button" id="cardFest" aria-pressed="false" hidden></button><button type="button" id="cardGo"></button>' +
      '<button type="button" id="cardCfgClose"></button><div id="cardToast"><span></span></div>';
    Array.prototype.forEach.call(s.children, function (c, i) { c.style.setProperty('--ci', i); });
    document.body.appendChild(s);
    $('cardTitle').textContent = tr('btn'); s.setAttribute('aria-label', tr('btn'));
    $('cardBack').textContent = tr('back'); $('cardFest').textContent = tr('fest'); $('cardGo').textContent = tr('save'); $('cardCfgClose').textContent = tr('close'); $('cardToast').firstChild.textContent = tr('ready');
    $('cardFest').addEventListener('click', function () {   // праздник вкл/выкл — открытка пересобирается сразу
      if (festBusy) return;
      var on = !festOn(); this.setAttribute('aria-pressed', on ? 'true' : 'false');
      if (on) { prevSync(true); festMake(function (c) { if (c) put(c); else prevSync(false); }); } else { var c = make(); if (c) put(c); }
    });
    $('cardBack').addEventListener('click', function () { this.setAttribute('aria-pressed', withBack() ? 'false' : 'true'); prevSync(false); });
    $('cardGo').addEventListener('click', go);
    $('cardCfgClose').addEventListener('click', closeCard);
    $('cardToast').addEventListener('click', function () {
      if (!toastF) return;
      $('cardToast').classList.remove('on'); navigator.share({ files: [toastF] }).catch(function () {}); toastF = null;
      step2 = true; $('cardGo').classList.add('cc-go2'); $('cardGo').textContent = tr('saveBack');
    });
  }
  return {
    init: function (c) {
      cfg = c; P = c.postcard || null;
      if (!P) return;
      ui();
      window.__card = { fontsReady: function () { return fontsReady(); }, paperReady: function () { return !!(paper.front && paper.back); },
        bldLoad: function () {   // слои всех кадров для карты здания: дождаться, пока ни один не «грузится» (не дольше ~10 с по часам движка)
          cfg.frames.forEach(function (f, i) { bldLoad(i); });
          return new Promise(function (res) { (function w(n) { if (n > 100 || E2.Clock.virtual || !Object.keys(bld).some(function (k) { return bld[k] === 'loading'; })) res(); else E2.Clock.after(100, function () { w(n + 1); }); })(0); });
        },
        lib: function () { return lib; }, make: function () { return openCard(); }, mask: function () { return mask(); },
        fitLog: function () { return fitLog; },
        probe: function (name, years) {     // проверка: табличка с заданными строками → {plaque, texts}; открытка не сохраняется и не показывается
          var sv = [P.name, P.years]; P.name = name; P.years = years;
          try { var c = make(); if (c) { free(c.front); free(c.back); } } finally { P.name = sv[0]; P.years = sv[1]; }
          return fitLog;
        },
        festT: function () { return festT(); }, fest: function (on) { var b = $('cardFest'); if (b) b.setAttribute('aria-pressed', on ? 'true' : 'false'); return !!b && !b.hidden; },   // проверки: праздник на открытке
        state: function () { return { open: document.body.classList.contains('card-open'), fest: festOn(), festHidden: !$('cardFest') || $('cardFest').hidden, busy: festBusy, ready: !!cur }; } };
    },
    label: function () { return P ? tr('btn') : ''; },   // подпись кнопки в меню (core/ui.js ставит её внутрь значка)
    relang: function () {   // зритель сменил язык в меню: подписи кнопки и окна открытки — на новом
      if (!P) return;
      var b = $('cardBtn'), sp = b && b.querySelector('span'); if (sp) sp.textContent = tr('btn'); else if (b) b.textContent = tr('btn');
      $('cardTitle').textContent = tr('btn'); $('cardCfg').setAttribute('aria-label', tr('btn'));
      $('cardBack').textContent = tr('back'); $('cardFest').textContent = tr('fest'); $('cardCfgClose').textContent = tr('close'); $('cardToast').firstChild.textContent = tr('ready');
      $('cardGo').textContent = tr(step2 ? 'saveBack' : 'save');
      if (document.body.classList.contains('card-open') && !festBusy && lib === 'ok') {     // окно открыто: предпросмотр пересобирается на новом языке (табличка и штемпель — на нём)
        if (festOn()) { prevSync(true); festMake(function (c) { if (c) put(c); else prevSync(false); }); } else { var c = make(); if (c) put(c); }
      }
    },
    after: function () { if (P && lib === 'idle' && document.documentElement.getAttribute('data-e2') === 'all') loadAll(); }
  };
})();
E2.effect({
  name: 'postcard',
  low: 'on',
  init: function (cfg) { E2.Card.init(cfg); },
  after: function () { E2.Card.after(); }
});
