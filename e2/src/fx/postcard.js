// fx/postcard.js — открытка «в сторис» 1080×1920 (перенос e1.62: viewer.js «открытка», postcard.js). Рисует открытку библиотека
// e2/lib/postcard.js — копия postcard.js e1.62 байт в байт (табличка, штемпель «Երևան», старая бумага, оборот); она выходит рядом с движком
// (e/<версия>/postcard.js) и грузится в простое, когда все кадры загружены, вместе со шрифтами и бумагой. Здесь — только снимок сцены
// (E2.Stage.snap), карта слоя здания (табличка и штемпель обходят здание), окно и отдача файла.
// Поток — как у e1.62 (уроки §11): нажатие «Открытка» → снимок, обе стороны собраны и закодированы СРАЗУ (до нажатия «Сохранить»);
// «Сохранить» на телефоне — один share с двумя файлами (лицо, оборот) или с одним лицом; share с двумя отклонён → плашка «Открытка готова»
// → лицо, потом «Сохранить оборот». Компьютер — скачивание лица и через 0,4 с оборота. Время — только E2.Clock. Без шейдера, cost 0.
// Ещё нет (как у e1.62): «Момент» (время суток и погода на открытке), «Мой год», своя строка и «Кому», «Во время праздника» (postcard.show).
E2.Card = (function () {
  var cfg = null, P = null, lib = 'idle', fontsDone = false, paper = { front: null, back: null, p: null }, bld = {}, cur = null, step2 = false, toastF = null;
  var FONT = '"Chka Serif", "Noto Serif", serif', W = 1080, H = 1920;
  var SAMPLE = { hy: 'Երևան Պողոս-Պետրոս 0123', ru: 'Ереван Погос-Петрос 0123', en: 'Yerevan Poghos-Petros 0123' };
  var T = {
    btn: { hy: 'Բացիկ', ru: 'Открытка', en: 'Postcard' }, save: { hy: 'Պահպանել բացիկը', ru: 'Сохранить открытку', en: 'Save postcard' },
    saveBack: { hy: 'Պահպանել հետնակողմը', ru: 'Сохранить оборот', en: 'Save the back side' }, back: { hy: 'Ավելացնել հետնակողմը', ru: 'Добавить оборот', en: 'Add the back side' },
    ready: { hy: 'Բացիկը պատրաստ է․ սեղմեք՝ պահպանելու համար', ru: 'Открытка готова — нажмите, чтобы сохранить', en: 'Postcard ready — tap to save' },
    close: { hy: 'Փակել', ru: 'Закрыть', en: 'Close' }, exhibit: { hy: 'Ցուցանմուշ', ru: 'Экспонат', en: 'Exhibit' }, rare: { hy: 'Հազվագյուտ', ru: 'Редкая', en: 'Rare' }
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
  function fileOf(cv, back) {   // синхронно (toDataURL): между нажатием и share не должно быть ожиданий (iOS, уроки §11); цель ≤ ~1 МБ
    var q = 0.9, u = cv.toDataURL('image/jpeg', q);
    while (u.length * 0.75 > 1024 * 1024 && q > 0.6) { q -= 0.1; u = cv.toDataURL('image/jpeg', q); }
    var bin = atob(u.split(',')[1]), b = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
    var nm = String(cfg.postcardFile || cfg.id + '.png').replace(/\.png$/i, '') + (back ? '-back' : '-front') + '.jpg';   // как e1.62 cardName: у каждой стороны своё имя (e1.36)
    return new File([b], nm, { type: 'image/jpeg' });
  }
  function make() {   // снимок → лицо и оборот (холсты + файлы) — всё сразу
    if (lib !== 'ok') return null;
    var src = E2.Stage.snap(W, H);
    if (!src) return null;
    var C = window.ChkaPostcard, lang = E2.lang(), seed = C.seed(), mo = moment(), no = Math.round(+P.no || 0);
    var o = { lang: lang, name: tx(P.name), years: tx(P.years), url: P.url || 'chka.am', line: '', to: '', film: false, paper: paper.front, paperBack: paper.back, font: FONT,
      mask: mask(), keep: null, no: no > 0 ? (no < 10 ? '00' : no < 100 ? '0' : '') + no : '', noLabel: tr('exhibit'), rare: mo.special || C.luck(seed), rareLabel: tr('rare'),
      year: null, seed: seed, code: C.code(seed), time: mo.time, fact: P.fact || null };
    var front = C.compose(src, o), back = C.composeBack(src, o);
    free(src);
    return { front: front, back: back, f: fileOf(front, false), b: fileOf(back, true) };
  }
  function preview(id, c) { var p = $(id), dp = Math.min(2, window.devicePixelRatio || 1); p.width = Math.round(180 * dp); p.height = Math.round(320 * dp); p.getContext('2d').drawImage(c, 0, 0, p.width, p.height); }
  function openCard() {
    if (cur) { free(cur.front); free(cur.back); }
    cur = make();
    if (!cur) return false;
    preview('cardPrev', cur.front); preview('cardPrevB', cur.back);
    step2 = false; toastF = null; $('cardGo').classList.remove('cc-go2'); $('cardGo').textContent = tr('save'); $('cardToast').classList.remove('on');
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
    s.innerHTML = '<div class="cc-prev"><canvas id="cardPrev" width="1" height="1"></canvas><canvas id="cardPrevB" width="1" height="1"></canvas></div>' +
      '<button type="button" id="cardBack" aria-pressed="false"></button><button type="button" id="cardGo"></button>' +
      '<button type="button" id="cardCfgClose"></button><div id="cardToast"><span></span></div>';
    document.body.appendChild(s);
    $('cardBack').textContent = tr('back'); $('cardGo').textContent = tr('save'); $('cardCfgClose').textContent = tr('close'); $('cardToast').firstChild.textContent = tr('ready');
    $('cardBack').addEventListener('click', function () { this.setAttribute('aria-pressed', withBack() ? 'false' : 'true'); });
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
        lib: function () { return lib; }, make: function () { return openCard(); }, mask: function () { return mask(); } };
    },
    label: function () { return P ? tr('btn') : ''; },   // подпись кнопки в меню (core/ui.js ставит её внутрь значка)
    relang: function () {   // зритель сменил язык в меню: подписи кнопки и окна открытки — на новом
      if (!P) return;
      var b = $('cardBtn'), sp = b && b.querySelector('span'); if (sp) sp.textContent = tr('btn'); else if (b) b.textContent = tr('btn');
      $('cardBack').textContent = tr('back'); $('cardCfgClose').textContent = tr('close'); $('cardToast').firstChild.textContent = tr('ready');
      $('cardGo').textContent = tr(step2 ? 'saveBack' : 'save');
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
