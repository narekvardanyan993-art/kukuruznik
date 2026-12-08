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
    cfg.frames.forEach(function (f, i) { bldLoad(i); if (VAR === 'P4') photoLoad(i); });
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
  // ===== Открытки P1–P4 (e2.0.82; Нарек 08.12: «цвета нравятся, но крайне старо» — штемпель, волны, бумажная этикетка) =====
  // ?card=P1..P4 — новые лица в стиле «Луч / Стекло» (docs/ANIMATION.md «Открытка P1–P4»); без параметра — прежняя открытка e1.62 (e2/lib).
  // Видимое здание — только снимок сцены (E2.Stage.snap) и архивное фото кадра; код кладёт стекло, свет, тень и текст. Подпись всегда влезает:
  // перенос по словам до N строк, иначе мельче (fit). Каждая строка пишется в журнал plog (рамка строки и её поле) — проверка stanok_menu «cards».
  // P1 «Табличка» — рисунок на весь кадр, внизу (или вверху, где меньше здания по карте слоя) стеклянная плашка. P2 «Паспарту» — рисунок в светлом
  // поле, подпись под ним, как в галерее. P3 «Луч» — края в мягкой тени, диагональный свет, подпись проявлена в свете. P4 «До и после» —
  // сверху архивное фото кадра, тонкая светлая линия, снизу рисунок; у кадра без фото — только рисунок. Девиз «Չկա, բայց կա» — во всех, по-армянски.
  var VAR = null, photos = {}, plog = null;
  var PLACE = { hy: 'Երևան', ru: 'Ереван', en: 'Yerevan' }, MOTTO = 'Չկա, բայց կա';
  var MON = { hy: ['հունվարի', 'փետրվարի', 'մարտի', 'ապրիլի', 'մայիսի', 'հունիսի', 'հուլիսի', 'օգոստոսի', 'սեպտեմբերի', 'հոկտեմբերի', 'նոյեմբերի', 'դեկտեմբերի'],
    ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
    en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };
  var TP = { photo: { hy: 'լուսանկար', ru: 'фото', en: 'photo' }, drawing: { hy: 'նկար', ru: 'рисунок', en: 'drawing' }, approx: { hy: 'մոտ ', ru: 'ок. ', en: 'c. ' }, by: { hy: 'լուսանկարը՝ ', ru: 'фото: ', en: 'photo: ' } };
  var INK = '#2b2620', INK2 = 'rgba(43, 38, 32, 0.6)', INK3 = 'rgba(43, 38, 32, 0.42)', RED = '#8a2c33', LIGHT = '#fff8ec', LIGHT2 = 'rgba(255, 248, 236, 0.74)';
  function trP(k) { return TP[k][E2.lang()] || TP[k].en; }
  function dateStr(l) { var d = new Date(), m = (MON[l] || MON.en)[d.getMonth()]; return d.getDate() + ' ' + m + ' ' + d.getFullYear(); }
  function setF(x, px, ls) { x.font = '400 ' + px + 'px ' + FONT; try { x.letterSpacing = (ls ? Math.round(px * ls * 10) / 10 : 0) + 'px'; } catch (e) { /* без разрядки */ } }
  function tw(x, s) { return x.measureText(s).width; }
  function wrapL(x, s, mw) { var out = [], cur = ''; String(s).split(/\s+/).filter(Boolean).forEach(function (q) { var t = cur ? cur + ' ' + q : q; if (!cur || tw(x, t) <= mw) cur = t; else { out.push(cur); cur = q; } }); if (cur) out.push(cur); return out; }
  function fit(x, s, mw, max, px, ls, lh) {   // не больше max строк и каждая ≤ mw; иначе на 1 px мельче — до 12 px
    for (var p = px; p >= 12; p--) { setF(x, p, ls); var L = wrapL(x, s, mw); if (L.length <= max && L.every(function (l) { return tw(x, l) <= mw; })) return { L: L, px: p, ls: ls || 0, lh: Math.round(p * (lh || 1.2)) }; }
    return { L: [String(s)], px: 12, ls: ls || 0, lh: 15 };
  }
  function hOf(F) { return F ? F.L.length * F.lh : 0; }
  function line1(x, s, ax, y, al, box, col) {   // строка по базовой линии y (al: l | c | r) + запись в журнал проверки
    var m = x.measureText(s), w = m.width, x0 = al === 'c' ? ax - w / 2 : al === 'r' ? ax - w : ax;
    x.textAlign = 'left'; x.textBaseline = 'alphabetic'; x.fillStyle = col; x.fillText(s, x0, y);
    plog.texts.push({ t: s, x0: +x0.toFixed(1), x1: +(x0 + w).toFixed(1), y0: +(y - (m.actualBoundingBoxAscent || 0)).toFixed(1), y1: +(y + (m.actualBoundingBoxDescent || 0)).toFixed(1), box: box });
  }
  function block(x, F, ax, top, al, box, col) {   // абзац fit-строк сверху вниз от top; возвращает низ
    if (!F) return top;
    setF(x, F.px, F.ls);
    F.L.forEach(function (l, i) { line1(x, l, ax, top + i * F.lh + Math.round(F.px * 0.92), al, box, col); });
    return top + hOf(F);
  }
  function rr(x, l, t, w, h, r) { x.beginPath(); x.moveTo(l + r, t); x.arcTo(l + w, t, l + w, t + h, r); x.arcTo(l + w, t + h, l, t + h, r); x.arcTo(l, t + h, l, t, r); x.arcTo(l, t, l + w, t, r); x.closePath(); }
  function frosted(src) {   // матовое стекло без ctx.filter (Safari его не умеет): снимок вниз в 1/16 и обратно ступенями ×4 — мягкое размытие
    var a = document.createElement('canvas'), b = document.createElement('canvas');
    a.width = W / 16; a.height = H / 16; var xa = a.getContext('2d'); xa.imageSmoothingQuality = 'high'; xa.drawImage(src, 0, 0, a.width, a.height);
    b.width = W / 4; b.height = H / 4; var xb = b.getContext('2d'); xb.imageSmoothingQuality = 'high'; xb.drawImage(a, 0, 0, b.width, b.height);
    free(a); return b;
  }
  function bldRows(mk) { if (!mk) return null; var a = 999, b = -1; for (var k = 0; k < mk.length; k++) if (mk[k] > 40) { var r = (k / 108) | 0; if (r < a) a = r; if (r > b) b = r; } return b < 0 ? null : [a * 10, (b + 1) * 10]; }
  function cropY(mk, h) {   // вырез высотой h из снимка 1080×1920: здание по центру; высокое здание — от верха (шпиль не режем)
    var r = bldRows(mk), y = r ? (r[1] - r[0] <= h * 0.92 ? (r[0] + r[1]) / 2 - h / 2 : r[0] - h * 0.04) : (H - h) / 2;
    return Math.round(E2.clamp(y, 0, H - h));
  }
  function cover(mk, t, b) { if (!mk) return 0; var s = 0, n = 0, r0 = Math.max(0, Math.floor(t / 10)), r1 = Math.min(192, Math.ceil(b / 10)); for (var r = r0; r < r1; r++) for (var c = 0; c < 108; c++) { s += mk[r * 108 + c]; n++; } return n ? s / (n * 255) : 0; }
  function footM(x, iw, lang, two) {   // подвал: «chka.am · Չկա, բայց կա» и «Ереван · дата»; в одну строку, если влезает (two — всегда в две)
    var A = fit(x, 'chka.am  ·  ' + MOTTO, iw, 1, 26, 0.02, 1.3), B = fit(x, PLACE[lang] + ' · ' + dateStr(lang), iw, 1, 23, 0.02, 1.3);
    setF(x, A.px, A.ls); var wa = tw(x, A.L[0]); setF(x, B.px, B.ls); var wb = tw(x, B.L[0]);
    var one = !two && wa + 40 + wb <= iw;
    return { A: A, B: B, one: one, h: one ? A.lh : A.lh + B.lh + 4 };
  }
  function footD(x, Fo, l, top, iw, al, box, cols) {   // cols: [chka.am, девиз, место и дата]
    var A = Fo.A, B = Fo.B, base = top + Math.round(A.px * 0.92), ax = al === 'c' ? l + iw / 2 : l;
    setF(x, A.px, A.ls);
    var s1 = 'chka.am', s2 = '  ·  ', w1 = tw(x, s1), w2 = tw(x, s2), w3 = tw(x, MOTTO), x0 = al === 'c' ? ax - (w1 + w2 + w3) / 2 : ax;
    line1(x, s1, x0, base, 'l', box, cols[0]); x.fillStyle = cols[2]; x.fillText(s2, x0 + w1, base); line1(x, MOTTO, x0 + w1 + w2, base, 'l', box, cols[1]);
    setF(x, B.px, B.ls);
    if (Fo.one) line1(x, B.L[0], l + iw, base, 'r', box, cols[2]);
    else line1(x, B.L[0], al === 'c' ? ax : l, top + A.lh + 4 + Math.round(B.px * 0.92), al === 'c' ? 'c' : 'l', box, cols[2]);
    return top + Fo.h;
  }
  function shelf(x, l, y, w, col) { var g = x.createLinearGradient(l, 0, l + w, 0); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.12, col); g.addColorStop(0.88, col); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(l, y, w, 1.5); }
  function labelOf(o) { return (o.noLabel + (o.no ? ' ' + o.no : '')).toUpperCase(); }
  function p1(x, src, o) {   // «Табличка»: рисунок на весь кадр + стеклянная плашка
    x.drawImage(src, 0, 0, W, H);
    var M = 40, pad = 46, pw = W - 2 * M, iw = pw - 2 * pad;
    var Fl = fit(x, labelOf(o), iw, 1, 21, 0.16, 1.3), Fn = fit(x, o.name, iw, 2, 66, 0, 1.12), Fy = o.years ? fit(x, o.years, iw, 2, 32, 0.01, 1.3) : null, Fo = footM(x, iw, o.lang);
    var ph = pad + hOf(Fl) + 10 + hOf(Fn) + (Fy ? 8 + hOf(Fy) : 0) + 30 + 30 + Fo.h + pad - 6;
    var tB = H - M - 16 - ph, tT = M + 16, top = cover(o.mask, tB, tB + ph) <= cover(o.mask, tT, tT + ph) + 0.02 ? tB : tT;
    plog.panel = [M, top, M + pw, top + ph]; plog.place = top === tB ? 'низ' : 'верх'; plog.cover = +cover(o.mask, top, top + ph).toFixed(3);
    x.save(); x.shadowColor = 'rgba(34, 22, 8, 0.34)'; x.shadowBlur = 60; x.shadowOffsetY = 22; rr(x, M, top, pw, ph, 40); x.fillStyle = 'rgba(248, 242, 230, 1)'; x.fill(); x.restore();
    x.save(); rr(x, M, top, pw, ph, 40); x.clip();
    var fr = frosted(src); x.drawImage(fr, 0, 0, W, H); free(fr);
    var g = x.createLinearGradient(0, top, 0, top + ph); g.addColorStop(0, 'rgba(255, 252, 246, 0.8)'); g.addColorStop(1, 'rgba(250, 244, 232, 0.7)'); x.fillStyle = g; x.fillRect(M, top, pw, ph);
    x.restore();
    rr(x, M + 1, top + 1, pw - 2, ph - 2, 39); x.lineWidth = 1.5; x.strokeStyle = 'rgba(255, 255, 255, 0.75)'; x.stroke();
    rr(x, M - 0.5, top - 0.5, pw + 1, ph + 1, 40.5); x.lineWidth = 1; x.strokeStyle = 'rgba(43, 38, 32, 0.16)'; x.stroke();
    var l = M + pad, box = [l, top + pad - 8, l + iw, top + ph - pad + 8], y = top + pad;
    y = block(x, Fl, l, y, 'l', box, INK3) + 10;
    y = block(x, Fn, l, y, 'l', box, INK);
    if (Fy) y = block(x, Fy, l, y + 8, 'l', box, INK2);
    y += 30; shelf(x, l, y - 1, iw, 'rgba(43, 38, 32, 0.15)'); y += 30;
    footD(x, Fo, l, y, iw, 'l', box, [INK, RED, INK2]);
  }
  function p2(x, src, o) {   // «Паспарту»: рисунок в светлом поле, подпись под ним
    var g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#fffcf6'); g.addColorStop(0.55, '#f8f2e6'); g.addColorStop(1, '#f2e8d6'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    var M = 96, iw = W - 2 * M, ih = Math.round(iw * 1.25), it = 214, s = iw / W, ch = Math.round(ih / s), cy = cropY(o.mask, ch);
    var Fl = fit(x, labelOf(o), iw, 1, 21, 0.18, 1.3);
    block(x, Fl, W / 2, 120, 'c', [M, 100, W - M, 200], INK3);
    x.save(); x.shadowColor = 'rgba(34, 22, 8, 0.3)'; x.shadowBlur = 64; x.shadowOffsetY = 30; x.fillStyle = '#fff'; x.fillRect(M, it, iw, ih); x.restore();
    x.drawImage(src, 0, cy, W, ch, M, it, iw, ih);
    x.lineWidth = 1; x.strokeStyle = 'rgba(43, 38, 32, 0.14)'; x.strokeRect(M - 0.5, it - 0.5, iw + 1, ih + 1);
    plog.panel = [M, it, M + iw, it + ih]; plog.crop = [0, cy, W, ch];
    var cw = iw - 40, Fn = fit(x, o.name, cw, 2, 60, 0.01, 1.14), Fy = o.years ? fit(x, o.years, cw, 2, 30, 0.02, 1.3) : null, Fo = footM(x, cw, o.lang, true);
    var fTop = H - 96 - Fo.h, capTop = it + ih + 70, box = [M + 20, capTop - 8, W - M - 20, H - 80];
    var y = block(x, Fn, W / 2, capTop, 'c', box, INK);
    if (Fy) y = block(x, Fy, W / 2, y + 10, 'c', box, INK2);
    shelf(x, W / 2 - 50, Math.min(y + 34, fTop - 36), 100, 'rgba(43, 38, 32, 0.3)');
    footD(x, Fo, M + 20, Math.max(fTop, y + 64), cw, 'c', box, [INK, RED, INK2]);
  }
  function p3(x, src, o) {   // «Луч»: края в мягкой тени, диагональный свет, подпись проявлена в свете
    x.drawImage(src, 0, 0, W, H);
    var g = x.createRadialGradient(W / 2, H * 0.4, 380, W / 2, H * 0.45, 1250); g.addColorStop(0, 'rgba(14, 10, 6, 0)'); g.addColorStop(1, 'rgba(14, 10, 6, 0.62)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    g = x.createLinearGradient(0, H * 0.56, 0, H); g.addColorStop(0, 'rgba(14, 10, 6, 0)'); g.addColorStop(0.45, 'rgba(14, 10, 6, 0.5)'); g.addColorStop(1, 'rgba(14, 10, 6, 0.8)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    var iw = W - 2 * 110, Fn = fit(x, o.name, iw, 2, 68, 0.01, 1.12), Fy = o.years ? fit(x, o.years, iw, 2, 31, 0.03, 1.3) : null, Fo = footM(x, iw, o.lang, true);
    var capH = hOf(Fn) + (Fy ? 14 + hOf(Fy) : 0), fTop = H - 104 - Fo.h, capTop = fTop - 70 - capH, cy = capTop + capH / 2;
    x.save(); x.globalCompositeOperation = 'soft-light';     // луч: наклонная полоса мягкого тёплого света сверху справа через подпись (soft-light — светлее без молочной дымки)
    x.translate(W / 2 + 40, cy); x.rotate(0.42);
    g = x.createLinearGradient(-330, 0, 330, 0); g.addColorStop(0, 'rgba(255, 238, 208, 0)'); g.addColorStop(0.5, 'rgba(255, 236, 200, 0.7)'); g.addColorStop(1, 'rgba(255, 238, 208, 0)');
    x.fillStyle = g; x.fillRect(-330, -2600, 660, 4000); x.restore();
    x.save(); x.globalCompositeOperation = 'soft-light';
    g = x.createRadialGradient(W / 2, cy, 0, W / 2, cy, 520); g.addColorStop(0, 'rgba(255, 240, 214, 0.55)'); g.addColorStop(1, 'rgba(255, 240, 214, 0)'); x.fillStyle = g; x.fillRect(0, 0, W, H); x.restore();
    plog.panel = [110, capTop, W - 110, fTop + Fo.h];
    var box = [100, capTop - 10, W - 100, H - 80];
    x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.6)'; x.shadowBlur = 22;
    var y = block(x, Fn, W / 2, capTop, 'c', box, LIGHT);
    if (Fy) block(x, Fy, W / 2, y + 14, 'c', box, LIGHT2);
    x.restore();
    shelf(x, W / 2 - 50, fTop - 36, 100, 'rgba(255, 248, 236, 0.45)');
    x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.55)'; x.shadowBlur = 16;
    footD(x, Fo, 110, fTop, iw, 'c', box, [LIGHT, '#f2d39a', LIGHT2]);
    x.restore();
  }
  function chip(x, s, l, t, box) {   // бирка «фото / рисунок»: стеклянная таблетка
    setF(x, 24, 0.06); var w = tw(x, s) + 36, h = 46;
    x.save(); x.shadowColor = 'rgba(34, 22, 8, 0.28)'; x.shadowBlur = 18; x.shadowOffsetY = 6; rr(x, l, t, w, h, 23); x.fillStyle = 'rgba(255, 252, 246, 0.82)'; x.fill(); x.restore();
    rr(x, l + 0.75, t + 0.75, w - 1.5, h - 1.5, 22.5); x.lineWidth = 1.5; x.strokeStyle = 'rgba(255, 255, 255, 0.8)'; x.stroke();
    line1(x, s, l + 18, t + 31, 'l', box || [l, t, l + w, t + h], INK);
  }
  function p4(x, src, o, ph) {   // «До и после»: архивное фото сверху, линия, рисунок снизу, подпись на светлой полосе
    var M = 56, iw = W - 2 * M, Fn = fit(x, o.name, iw, 2, 56, 0, 1.12), Fy = o.years ? fit(x, o.years, iw, 2, 28, 0.01, 1.3) : null, Fo = footM(x, iw, o.lang);
    var bandH = 52 + hOf(Fn) + (Fy ? 6 + hOf(Fy) : 0) + 26 + 26 + Fo.h + 56, bandT = H - bandH, im = ph && ph.img;
    var g = x.createLinearGradient(0, bandT, 0, H); g.addColorStop(0, '#fffcf6'); g.addColorStop(1, '#f2e8d6'); x.fillStyle = g; x.fillRect(0, bandT, W, bandH);
    var pH = 0;
    if (im) {
      var asp = im.naturalWidth / im.naturalHeight; pH = Math.round(E2.clamp(W / asp, 560, Math.min(760, bandT - 700)));
      var s = Math.max(W / im.naturalWidth, pH / im.naturalHeight), sw = W / s, sh = pH / s;
      x.drawImage(im, (im.naturalWidth - sw) / 2, (im.naturalHeight - sh) / 2, sw, sh, 0, 0, W, pH);
    }
    // рисунок: высокое здание, которое не влезает по высоте, — мельче (не меньше ×0,78), по бокам тот же рисунок размытым стеклом (код ничего не дорисовывает)
    var dH = bandT - pH, rb = bldRows(o.mask), k = rb ? E2.clamp(dH / ((rb[1] - rb[0]) * 1.08), 0.78, 1) : 1, chH = Math.min(H, Math.round(dH / k)), dw = Math.round(W * k), dx = Math.round((W - dw) / 2), cy = cropY(o.mask, chH);
    if (k < 1) {
      var fr = frosted(src); x.drawImage(fr, 0, cy / 4, W / 4, chH / 4, -dx, pH, W + 2 * dx, dH); free(fr);
      x.fillStyle = 'rgba(248, 242, 230, 0.35)'; x.fillRect(0, pH, W, dH);
      x.save(); x.shadowColor = 'rgba(34, 22, 8, 0.35)'; x.shadowBlur = 40; x.fillStyle = '#fff'; x.fillRect(dx, pH, dw, dH); x.restore();
    }
    x.drawImage(src, 0, cy, W, chH, dx, pH, dw, dH);
    plog.panel = [0, bandT, W, H]; plog.photo = im ? [0, 0, W, pH] : null; plog.crop = [0, cy, W, chH]; plog.k = +k.toFixed(3);
    if (im) {
      x.save(); x.shadowColor = 'rgba(255, 250, 240, 0.9)'; x.shadowBlur = 18; x.fillStyle = 'rgba(255, 252, 246, 0.95)'; x.fillRect(0, pH - 1.5, W, 3); x.restore();
      var P0 = ph.p, yr = P0.year ? (P0.approx ? trP('approx') : '') + P0.year : '';
      chip(x, trP('photo') + (yr ? ' · ' + yr : ''), 40, pH - 46 - 30);
      chip(x, trP('drawing'), 40, pH + 30);
      var cr = tx(P0.credit); if (cr) {
        var Fc = fit(x, trP('by') + cr + (P0.license ? ' · ' + P0.license : ''), W / 2, 1, 18, 0.02, 1.2);
        x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.7)'; x.shadowBlur = 8; block(x, Fc, W - 40, pH - 30 - Fc.lh, 'r', [W / 2 - 50, 0, W - 30, pH], 'rgba(255, 252, 246, 0.86)'); x.restore();
      }
    }
    var box = [M, bandT + 30, W - M, H - 30], y = bandT + 52;
    y = block(x, Fn, M, y, 'l', box, INK);
    if (Fy) y = block(x, Fy, M, y + 6, 'l', box, INK2);
    y += 26; shelf(x, M, y - 1, iw, 'rgba(43, 38, 32, 0.15)'); y += 26;
    footD(x, Fo, M, y, iw, 'l', box, [INK, RED, INK2]);
  }
  function photoOf(i) { var f = cfg.frames[i], p = f && f.effects && f.effects.original && f.effects.original.photo; return p && f.files && f.files.photo ? p : null; }
  function photoLoad(i) {   // архивное фото кадра для P4 — заранее, в простое (открытка собирается синхронно в жесте, уроки §11)
    if (i in photos || !photoOf(i)) return;
    photos[i] = 'loading';
    var im = new Image(); im.decoding = 'async';
    im.onload = function () { var d = function () { photos[i] = im; }; if (im.decode) im.decode().then(d, d); else d(); };
    im.onerror = function () { photos[i] = null; };
    im.src = cfg.frames[i].files.photo;
  }
  function composeP(src, o) {
    var c = document.createElement('canvas'); c.width = W; c.height = H;
    var x = c.getContext('2d'); x.imageSmoothingQuality = 'high';
    plog = { v: VAR, lang: o.lang, texts: [] };
    if (VAR === 'P1') p1(x, src, o); else if (VAR === 'P2') p2(x, src, o); else if (VAR === 'P3') p3(x, src, o);
    else { var i = E2.Stage.frame(), im = photos[i]; photoLoad(i); plog.hasPhoto = !!photoOf(i); plog.photoReady = !!(im && im.naturalWidth); p4(x, src, o, plog.photoReady ? { img: im, p: photoOf(i) } : null); }
    try { x.letterSpacing = '0px'; } catch (e) { /* — */ }
    return c;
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
    var front, back; if (VAR) front = composeP(src, o); else withFit(o.years, function () { front = C.compose(src, o); }); back = C.composeBack(src, o);   // оборот у P1–P4 — прежний (e1.62)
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
      VAR = (function (q) { q = String(q || '').toUpperCase(); return /^P[1-4]$/.test(q) ? q : null; })(E2.query('card'));
      ui();
      window.__card = { fontsReady: function () { return fontsReady(); }, paperReady: function () { return !!(paper.front && paper.back); },
        bldLoad: function () {   // слои всех кадров для карты здания: дождаться, пока ни один не «грузится» (не дольше ~10 с по часам движка)
          cfg.frames.forEach(function (f, i) { bldLoad(i); });
          return new Promise(function (res) { (function w(n) { if (n > 100 || E2.Clock.virtual || !Object.keys(bld).some(function (k) { return bld[k] === 'loading'; })) res(); else E2.Clock.after(100, function () { w(n + 1); }); })(0); });
        },
        lib: function () { return lib; }, make: function () { return openCard(); }, mask: function () { return mask(); },
        fitLog: function () { return fitLog; }, variant: function () { return VAR; }, plog: function () { return plog; },
        photosReady: function () {   // P4: архивные фото всех кадров загружены (или их нет)
          cfg.frames.forEach(function (f, i) { photoLoad(i); });
          return !Object.keys(photos).some(function (k) { return photos[k] === 'loading'; });
        },
        front: function (q, name, years) { var sv = [P.name, P.years]; if (name) { P.name = name; P.years = years; } var c, u; try { c = make(); } finally { P.name = sv[0]; P.years = sv[1]; } if (!c) return null; u = c.front.toDataURL('image/jpeg', q || 0.9); free(c.front); free(c.back); return { url: u, log: plog }; },   // проверка «cards»: лицо как сохранится
        probe: function (name, years) {     // проверка: табличка с заданными строками → {plaque, texts}; открытка не сохраняется и не показывается
          var sv = [P.name, P.years]; P.name = name; P.years = years;
          try { var c = make(); if (c) { free(c.front); free(c.back); } } finally { P.name = sv[0]; P.years = sv[1]; }
          return VAR ? plog : fitLog;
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
