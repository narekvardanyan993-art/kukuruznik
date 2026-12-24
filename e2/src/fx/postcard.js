// fx/postcard.js — открытка «в сторис» 1080×1920, лицо и оборот в языке «Луч» (e2.0.87, выбор Нарека 08.12 20:30: P3 «Луч» — единственная; docs/ANIMATION.md «Открытка»).
// Видимое здание — только снимок сцены (E2.Stage.snap); код кладёт тень, свет, рамку и текст (кодом из рисунка не рисуется ничего).
// Поток (уроки §11): нажатие «Открытка» → снимок, обе стороны собраны и закодированы СРАЗУ (до нажатия «Сохранить»); «Сохранить» на телефоне —
// один share с двумя файлами (лицо, оборот) или с одним лицом; share с двумя отклонён → плашка «Открытка готова» → лицо, потом «Сохранить оборот».
// Компьютер — скачивание лица и через 0,4 с оборота. Время — только E2.Clock. Без шейдера, cost 0.
// Кнопка «Открытка» стоит в меню с первого кадра вместе с остальными значками (e2.0.87: раньше ждала библиотеку e1.62 и появлялась через пару секунд);
// библиотека e1.62 (e2/lib/postcard.js, копия живого файла, G5) открытке e2 больше не нужна. Шрифты трёх письменностей и слои зданий (карта для марки
// оборота) грузятся в простое; открыли окно раньше, чем шрифт пришёл, — открытка пересобирается, когда он придёт.
E2.Card = (function () {
  var cfg = null, P = null, fontsDone = false, fontsP = null, bld = {}, cur = null, step2 = false, toastF = null;
  var FONT = '"Chka Serif", "Noto Serif", serif', W = 1080, H = 1920;
  var SAMPLE = { hy: 'Երևան Պողոս-Պետրոս 0123', ru: 'Ереван Погос-Петрос 0123', en: 'Yerevan Poghos-Petros 0123' };
  var T = {
    btn: { hy: 'Բացիկ', ru: 'Открытка', en: 'Postcard' }, save: { hy: 'Պահպանել բացիկը', ru: 'Сохранить открытку', en: 'Save postcard' },
    saveBack: { hy: 'Պահպանել հետնակողմը', ru: 'Сохранить оборот', en: 'Save the back side' }, back: { hy: 'Ավելացնել հետնակողմը', ru: 'Добавить оборот', en: 'Add the back side' },
    ready: { hy: 'Բացիկը պատրաստ է․ սեղմեք՝ պահպանելու համար', ru: 'Открытка готова — нажмите, чтобы сохранить', en: 'Postcard ready — tap to save' },
    close: { hy: 'Փակել', ru: 'Закрыть', en: 'Close' }, exhibit: { hy: 'Ցուցանմուշ', ru: 'Экспонат', en: 'Exhibit' },
    // оборот — те же слова, что у оборота e1.62 (BACK_T в e2/lib/postcard.js)
    to: { hy: 'Ում', ru: 'Кому', en: 'To' }, hi: { hy: 'Ջերմ բարևներ Երևանից', ru: 'Привет из Еревана!', en: 'Greetings from Yerevan!' },
    card: { hy: 'Բացիկ', ru: 'Открытка', en: 'Postcard' }, fact: { hy: 'Փաստ', ru: 'Факт', en: 'Fact' }
  };
  var IOS = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var TOUCH = IOS || /Android/i.test(navigator.userAgent) || (window.matchMedia && window.matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0);
  function $(id) { return document.getElementById(id); }
  function tr(k) { return T[k][E2.lang()] || T[k].en; }
  function trL(k, l) { return T[k][l] || T[k].en; }
  function tx(v) { return v && typeof v === 'object' ? (v[E2.lang()] || v.en || '') : (v || ''); }
  function free(c) { if (c) { c.width = 0; c.height = 0; } }
  function fontsReady() {
    if (fontsDone || !document.fonts || !document.fonts.check) return true;
    try { var s = SAMPLE[E2.lang()]; return document.fonts.check('400 40px ' + FONT, s); } catch (e) { return true; }
  }
  function fontsLoad() {   // шрифт музея трёх письменностей (вес 400 — открытка без жирного); один раз
    if (fontsP) return fontsP;
    var all = [];
    if (document.fonts && document.fonts.load) Object.keys(SAMPLE).forEach(function (l) { all.push(document.fonts.load('400 40px ' + FONT, SAMPLE[l]).catch(function () {})); });
    fontsP = Promise.all(all).then(function () { fontsDone = true; });   // document.fonts.check на iOS может и после загрузки отвечать false (e1.36)
    return fontsP;
  }
  // A19 (G12 «длинные задачи loadAll под ×4»): маски зданий — не разом и не во время плашки: после её ухода (≥ 4,5 с часов движка), по одной через 250 мс
  // e2.0.110: при ленивой загрузке (core/frames.js) заранее — только кадры, которые уже загружены; остальные — при открытии открытки (стр. ниже)
  // и сама маска кадра на экране (mask). До e2.0.110 на 15-й секунде качались слои здания всех кадров (~1 МБ у Погоса).
  function loadAll() { fontsLoad(); cfg.frames.forEach(function (f, i) { if (E2.Frames.lazy() && !E2.Frames.get(i)) return; E2.Clock.after(250 * i, function () { bldLoad(i); }); }); }
  function bldLoad(i) {   // альфа слоя здания кадра, 144 px по ширине (тот же файл, что у движка — из кэша)
    var u = (cfg.frames[i].files || {}).building;
    if (i in bld || !u) return;
    bld[i] = 'loading';
    function viaImg() {   // запасной путь (нет createImageBitmap с resize): декод в главном потоке
      var im = new Image();
      im.onload = function () { try { var c = document.createElement('canvas'); c.width = 144; c.height = Math.max(1, Math.round(144 * im.naturalHeight / im.naturalWidth)); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); bld[i] = c; } catch (e) { bld[i] = null; } };
      im.onerror = function () { bld[i] = null; };
      im.src = u;
    }
    if (!window.createImageBitmap || !window.fetch) { viaImg(); return; }
    // A19: декод и уменьшение до 144 px вне главного потока (как миниатюры меню) — полный слой здания в главном потоке давал длинные задачи под ×4
    // e2.0.110: тот же Blob, что у подготовки кадра (общий кэш страницы page.html E2_blob)
    (window.E2_blob ? window.E2_blob(u) : fetch(u).then(function (r) { return r.blob(); })).then(function (b) { return createImageBitmap(b, { resizeWidth: 144, resizeQuality: 'medium' }); })
      .then(function (bm) { var c = document.createElement('canvas'); c.width = bm.width; c.height = bm.height; c.getContext('2d').drawImage(bm, 0, 0); if (bm.close) bm.close(); bld[i] = c; })
      .catch(viaImg);
  }
  var MW = 108, MH = 192;
  function mask() {   // карта «здание» 108×192 в координатах открытки: тот же «cover»-вырез экрана, что у снимка
    var i = E2.Stage.frame(), m = bld[i], f = E2.Frames.get(i), view = E2.Stage.view();
    bldLoad(i);
    if (!m || m === 'loading' || !f) return null;
    var css = view.css(), cw = css[0], ch = css[1], s = Math.max(W / cw, H / ch), sx = (cw - W / s) / 2, sy = (ch - H / s) / 2;
    var d = f.kd ? f.kd[1] : 0.5, p0 = view.project(0, 0, d), p1 = view.project(1, 1, d);
    var cv = document.createElement('canvas'); cv.width = MW; cv.height = MH;
    var x = cv.getContext('2d', { willReadFrequently: true }), out = new Uint8Array(MW * MH), any = false;
    x.drawImage(m, (p0[0] * cw - sx) * s * MW / W, (p0[1] * ch - sy) * s * MH / H, (p1[0] - p0[0]) * cw * s * MW / W, (p1[1] - p0[1]) * ch * s * MH / H);
    var a = x.getImageData(0, 0, MW, MH).data;
    for (var k = 0; k < out.length; k++) if (a[k * 4 + 3] > 0) { out[k] = a[k * 4 + 3]; any = true; }
    free(cv);
    return any ? out : null;
  }
  function moment() {   // время суток и погода сцены: часы на штемпеле оборота (день 13:00, закат 19:20, ночь 23:30) и «редкая» (особая погода не днём)
    var td = E2.fxGet('tod'), wx = E2.fxGet('weather'), n = td && td.state ? td.state.name : 'day', k = wx && wx.state ? wx.state.kind : 'none';
    return { time: { day: '13:00', sunset: '19:20', night: '23:30' }[n] || '13:00', special: n !== 'day' && (k === 'snow' || k === 'rain') };
  }
  // зерно открытки (как e1.62): время + случайность; из него личный номер «4F2K» и «повезло» — редкая 1 из 15
  function rng(seed) { var a = (seed >>> 0) || 1; return function () { a = (a + 0x6D2B79F5) | 0; var t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function newSeed() { return E2.Clock.seed(); }   // часы и случайность — только core/clock.js (G6а)
  var CODE_A = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ';   // без 0/O, 1/I — номер читается однозначно
  function code(seed) { var r = rng(((seed >>> 0) ^ 0xc0de) >>> 0), s = ''; for (var i = 0; i < 4; i++) s += CODE_A[Math.floor(r() * 32)]; return s; }
  function luck(seed) { var r = rng(((seed >>> 0) ^ 0x9e3779b9) >>> 0); r(); return r() < 1 / 15; }
  function fileOf(cv, back) {   // синхронно (toDataURL): между нажатием и share не должно быть ожиданий (iOS, уроки §11); цель ≤ ~1 МБ
    var q = 0.9, u = cv.toDataURL('image/jpeg', q);
    while (u.length * 0.75 > 1024 * 1024 && q > 0.6) { q -= 0.1; u = cv.toDataURL('image/jpeg', q); }
    var bin = atob(u.split(',')[1]), b = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
    var nm = String(cfg.postcardFile || cfg.id + '.png').replace(/\.png$/i, '') + (back ? '-back' : '-front') + '.jpg';   // у каждой стороны своё имя (e1.36)
    return new File([b], nm, { type: 'image/jpeg' });
  }
  // ===== Рисование «Луча» =====
  // Лицо: рисунок на весь кадр, края в мягкой тени, низ темнее; наклонный тёплый луч и световое пятно (soft-light) проходят через подпись; подпись светлым
  // #fff8ec с мягкой тенью — «проявлена в свете», как точки «Луч»; девиз «Չկա, բայց կա» тёплым #f2d39a, chka.am, место и дата.
  // Оборот: прежняя расстановка оборота e1.62 (марка справа вверху, штемпель на её нижнем левом углу, привет под маркой, факт под полкой, «Кому» с линией,
  // строка выходных данных) — в том же свете: тот же рисунок матовым стеклом в глубокой тени, тот же луч, волосяная светлая рамка, тексты светлым.
  // Подпись всегда влезает: перенос по словам до N строк, иначе мельче (fit). Каждая строка пишется в журнал (рамка строки и её поле) — проверка stanok_menu «cards».
  var plog = null, LOG = null;
  var PLACE = { hy: 'Երևան', ru: 'Ереван', en: 'Yerevan' }, MOTTO = 'Չկա, բայց կա';
  var MON = { hy: ['հունվարի', 'փետրվարի', 'մարտի', 'ապրիլի', 'մայիսի', 'հունիսի', 'հուլիսի', 'օգոստոսի', 'սեպտեմբերի', 'հոկտեմբերի', 'նոյեմբերի', 'դեկտեմբերի'],
    ru: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
    en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };
  var LIGHT = '#fff8ec', LIGHT2 = 'rgba(255, 248, 236, 0.74)', LIGHT3 = 'rgba(255, 248, 236, 0.56)', GLOW = '#f2d39a', SHADE = 'rgba(14, 10, 6, ';
  function dateStr(l) { var d = E2.Clock.date(), m = (MON[l] || MON.en)[d.getMonth()]; return d.getDate() + ' ' + m + ' ' + d.getFullYear(); }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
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
    LOG.texts.push({ t: s, x0: +x0.toFixed(1), x1: +(x0 + w).toFixed(1), y0: +(y - (m.actualBoundingBoxAscent || 0)).toFixed(1), y1: +(y + (m.actualBoundingBoxDescent || 0)).toFixed(1), box: box });
  }
  function block(x, F, ax, top, al, box, col) {   // абзац fit-строк сверху вниз от top; возвращает низ
    if (!F) return top;
    setF(x, F.px, F.ls);
    F.L.forEach(function (l, i) { line1(x, l, ax, top + i * F.lh + Math.round(F.px * 0.92), al, box, col); });
    return top + hOf(F);
  }
  function rr(x, l, t, w, h, r) { x.beginPath(); x.moveTo(l + r, t); x.arcTo(l + w, t, l + w, t + h, r); x.arcTo(l + w, t + h, l, t + h, r); x.arcTo(l, t + h, l, t, r); x.arcTo(l, t, l + w, t, r); x.closePath(); }
  function frosted(src) {   // матовое стекло без ctx.filter (Safari его не умеет): снимок вниз в 1/16 и обратно ступенями ×2 до 1/2 — мягкое размытие без «кубиков» (уроки §11)
    var c = null, k, steps = [2, 4, 8, 16, 32, 16, 8, 4, 2];     // вниз ступенями (без мерцания пропущенных точек), потом вверх
    for (var i = 0; i < steps.length; i++) {
      k = steps[i];
      var n = document.createElement('canvas'); n.width = W / k; n.height = H / k;
      var xn = n.getContext('2d'); xn.imageSmoothingQuality = 'high'; xn.drawImage(c || src, 0, 0, n.width, n.height);
      free(c); c = n;
    }
    return c;
  }
  function footM(x, iw, lang, pa) {   // подвал: «chka.am · Չկա, բայց կա» и под ним «Ереван · дата» (pa — размер первой строки; оборот e2.0.88 — 30)
    var A = fit(x, 'chka.am  ·  ' + MOTTO, iw, 1, pa || 26, 0.02, 1.3), B = fit(x, PLACE[lang] + ' · ' + dateStr(lang), iw, 1, 23, 0.02, 1.3);
    return { A: A, B: B, h: A.lh + B.lh + 4 };
  }
  function footD(x, Fo, l, top, iw, al, box) {   // al: c | l; chka.am светлым, девиз тёплым, место и дата приглушённо
    var A = Fo.A, B = Fo.B, base = top + Math.round(A.px * 0.92), ax = al === 'c' ? l + iw / 2 : l;
    setF(x, A.px, A.ls);
    var s1 = 'chka.am', s2 = '  ·  ', w1 = tw(x, s1), w2 = tw(x, s2), w3 = tw(x, MOTTO), x0 = al === 'c' ? ax - (w1 + w2 + w3) / 2 : ax;
    line1(x, s1, x0, base, 'l', box, LIGHT); x.fillStyle = LIGHT2; x.fillText(s2, x0 + w1, base); line1(x, MOTTO, x0 + w1 + w2, base, 'l', box, GLOW);
    if (B) { setF(x, B.px, B.ls); line1(x, B.L[0], al === 'c' ? ax : l, top + A.lh + 4 + Math.round(B.px * 0.92), al === 'c' ? 'c' : 'l', box, LIGHT2); }
    return top + Fo.h;
  }
  function shelf(x, l, y, w, col) { var g = x.createLinearGradient(l, 0, l + w, 0); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.12, col); g.addColorStop(0.88, col); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(l, y, w, 1.5); }
  function vignette(x, k) {   // края в мягкой тени (k — сила; у оборота глубже)
    var g = x.createRadialGradient(W / 2, H * 0.4, 380, W / 2, H * 0.45, 1250); g.addColorStop(0, SHADE + '0)'); g.addColorStop(1, SHADE + (0.62 * k).toFixed(3) + ')'); x.fillStyle = g; x.fillRect(0, 0, W, H);
  }
  function ray(x, cx, cy) {   // луч: наклонная полоса мягкого тёплого света сверху справа + световое пятно (soft-light — светлее без молочной дымки)
    x.save(); x.globalCompositeOperation = 'soft-light';
    x.translate(cx + 40, cy); x.rotate(0.42);
    var g = x.createLinearGradient(-330, 0, 330, 0); g.addColorStop(0, 'rgba(255, 238, 208, 0)'); g.addColorStop(0.5, 'rgba(255, 236, 200, 0.7)'); g.addColorStop(1, 'rgba(255, 238, 208, 0)');
    x.fillStyle = g; x.fillRect(-330, -2600, 660, 4000); x.restore();
    x.save(); x.globalCompositeOperation = 'soft-light';
    g = x.createRadialGradient(cx, cy, 0, cx, cy, 520); g.addColorStop(0, 'rgba(255, 240, 214, 0.55)'); g.addColorStop(1, 'rgba(255, 240, 214, 0)'); x.fillStyle = g; x.fillRect(0, 0, W, H); x.restore();
  }
  // e2.0.88 (Нарек 09.12 03:11: открытка — для сторис): безопасная зона Instagram/TikTok Stories — сверху 14 %, снизу 20 %, по бокам 6 % заняты панелями;
  // весь текст лица и оборота и марка — внутри (проверка stanok_menu --mode cards, рамка на листе postcard.jpg)
  var SL = Math.round(W * 0.06), ST = Math.round(H * 0.14), SR = Math.round(W * 0.94), SB = Math.round(H * 0.8);
  function shadeUnder(x, l, t, r, b, a) {   // затемнение под текстом в стиле «Луча»: мягкое тёмное пятно без краёв (тень прямоугольника, сам он за кадром — Safari умеет)
    x.save(); x.shadowColor = SHADE + a + ')'; x.shadowBlur = 90; x.shadowOffsetX = 4 * W; x.fillStyle = '#000'; x.fillRect(l - 4 * W, t, r - l, b - t); x.restore();
  }
  function face(x, src, o) {   // лицо «Луч»
    x.drawImage(src, 0, 0, W, H);
    vignette(x, 1);
    var iw = W - 2 * 110, Fn = fit(x, o.name, iw, 2, 68, 0.01, 1.12), Fy = o.years ? fit(x, o.years, iw, 2, 31, 0.03, 1.3) : null, Fo = footM(x, iw, o.lang);
    var capH = hOf(Fn) + (Fy ? 14 + hOf(Fy) : 0), fTop = SB - 44 - Fo.h, capTop = fTop - 70 - capH, cy = capTop + capH / 2;     // низ подписи — над нижней панелью сторис
    var g = x.createLinearGradient(0, capTop - 330, 0, SB + 40); g.addColorStop(0, SHADE + '0)'); g.addColorStop(0.5, SHADE + '0.5)'); g.addColorStop(1, SHADE + '0.8)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    ray(x, W / 2, cy);
    LOG.panel = [110, capTop, W - 110, fTop + Fo.h];
    var box = [100, capTop - 10, W - 100, SB - 8];
    x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.6)'; x.shadowBlur = 22;
    var y = block(x, Fn, W / 2, capTop, 'c', box, LIGHT);
    if (Fy) block(x, Fy, W / 2, y + 14, 'c', box, LIGHT2);
    x.restore();
    shelf(x, W / 2 - 50, fTop - 36, 100, 'rgba(255, 248, 236, 0.45)');
    x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.55)'; x.shadowBlur = 16;
    footD(x, Fo, 110, fTop, iw, 'c', box);
    x.restore();
  }
  function stampCrop(src, mk, iw, ih) {   // вырез для марки: здание целиком по карте слоя (верх здания не срезать); без карты — середина чуть выше центра
    var cropW = src.width * 0.62, cropH = cropW * ih / iw, mcx = 0.5, mcy = 0.4, topY = null;
    if (mk && mk.length === MW * MH) {
      var bx0 = MW, by0 = MH, bx1 = -1, by1 = -1;
      for (var q = 0; q < mk.length; q++) if (mk[q] > 70) { var qx = q % MW, qy = Math.floor(q / MW); bx0 = Math.min(bx0, qx); bx1 = Math.max(bx1, qx); by0 = Math.min(by0, qy); by1 = Math.max(by1, qy); }
      if (bx1 > bx0 + 4 && by1 > by0 + 4) {
        mcx = (bx0 + bx1 + 1) / 2 / MW; mcy = (by0 + by1 + 1) / 2 / MH; topY = by0 / MH * src.height;
        var need = Math.max((by1 - by0 + 1) / MH * src.height * 1.12, (bx1 - bx0 + 1) / MW * src.width * 1.12 * ih / iw);
        cropH = Math.min(src.height, src.width * ih / iw, Math.max(cropH * 0.7, need)); cropW = cropH * iw / ih;
      }
    }
    var cx0 = Math.min(src.width - cropW, Math.max(0, src.width * mcx - cropW / 2)), cy0 = Math.min(src.height - cropH, Math.max(0, src.height * mcy - cropH / 2));
    if (topY != null && cy0 > topY - cropH * 0.06) cy0 = Math.max(0, topY - cropH * 0.06);
    return [cx0, cy0, cropW, cropH];
  }
  function arcText(x, s, cx, cy, rad, top, px, ls, col) {   // надпись по дуге штемпеля: сверху — по часовой, снизу — против (читается слева направо)
    setF(x, px, 0); x.fillStyle = col; x.textAlign = 'center'; x.textBaseline = 'middle';
    var ws = Array.prototype.map.call(s, function (ch) { return tw(x, ch) + px * ls; }), tot = ws.reduce(function (a, b) { return a + b; }, 0) - px * ls, a = -tot / 2 / rad, i;
    for (i = 0; i < s.length; i++) {
      var mid = a + (ws[i] - px * ls) / 2 / rad, ang = top ? -Math.PI / 2 + mid : Math.PI / 2 - mid;
      x.save(); x.translate(cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad); x.rotate(top ? ang + Math.PI / 2 : ang - Math.PI / 2); x.fillText(s[i], 0, 0); x.restore();
      a += ws[i] / rad;
    }
    x.textAlign = 'left'; x.textBaseline = 'alphabetic';
  }
  function back(x, src, o) {   // оборот «Луч»: расстановка оборота e1.62, язык лица
    var fr = frosted(src); x.drawImage(fr, 0, 0, W, H); free(fr);       // тот же рисунок матовым стеклом
    x.fillStyle = SHADE + '0.62)'; x.fillRect(0, 0, W, H);               // в глубокой тени — тексты читаются, рисунок угадывается
    vignette(x, 1.1);
    // e2.0.88 (Нарек 09.12 03:11: «весь текст читабельнее — крупнее, контрастнее, всё в безопасной зоне»): поля — от безопасной зоны сторис, шрифты крупнее
    // (привет 62 → 70, факт 30 → 36, «Кому» 30 → 34, подвал 26 → 30, выходные данные 21 → 24), приглушённые тона светлее (0,74 → 0,92; 0,56 → 0,8),
    // под всем текстом — мягкое затемнение «Луча» (shadeUnder)
    var L0 = SL + 50, T0 = ST + 30, R0 = SR - 50, B0 = SB - 40, iw = R0 - L0, box = [L0 - 10, T0 - 10, R0 + 10, B0 + 30];
    var BL2 = 'rgba(255, 248, 236, 0.92)', BL3 = 'rgba(255, 248, 236, 0.8)';
    var sw = 250, sh = 306, sx = R0 - sw, sy = T0 + 6;
    // привет — первым по высоте: под ним факт, «Кому», подвал. Сначала раскладка (высоты), потом затемнение, потом текст
    var Fm = fit(x, o.hi, iw, 2, 70, 0.01, 1.28), my = sy + sh + 100, fact0 = tx(o.fact);
    var Fl0 = fact0 ? fit(x, trL('fact', o.lang).toUpperCase(), iw, 1, 24, 0.16, 1.3) : null, Ff0 = fact0 ? fit(x, fact0, iw, 5, 36, 0.01, 1.38) : null;
    var yE = my + hOf(Fm) + (fact0 ? 44 + 30 + hOf(Fl0) + 10 + hOf(Ff0) : 0), ty0 = Math.max(B0 - 190, yE + 60);
    var Fo0 = footM(x, iw, o.lang, 30), fT0 = Math.max(ty0 + 64, B0 - 70 - Fo0.A.lh), Fx0 = fit(x, 'x', iw, 1, 24, 0.06, 1.3);
    shadeUnder(x, L0 - 50, my - 70, R0 + 50, fT0 + Fo0.A.lh + 18 + hOf(Fx0) + 50, 0.5);
    ray(x, W / 2, my + hOf(Fm) / 2);
    x.save(); rr(x, 40, 40, W - 80, H - 80, 36); x.lineWidth = 1.5; x.strokeStyle = 'rgba(255, 248, 236, 0.2)'; x.stroke(); x.restore();   // волосяная рамка листа
    // марка: кусок того же снимка в светлой волосяной рамке, мягкая тень
    var ci = stampCrop(src, o.mask, sw, sh);
    x.save(); x.shadowColor = 'rgba(6, 4, 2, 0.55)'; x.shadowBlur = 44; x.shadowOffsetY = 16; rr(x, sx, sy, sw, sh, 18); x.fillStyle = '#1c150e'; x.fill(); x.restore();
    x.save(); rr(x, sx, sy, sw, sh, 18); x.clip(); x.drawImage(src, ci[0], ci[1], ci[2], ci[3], sx, sy, sw, sh); x.restore();
    rr(x, sx + 1, sy + 1, sw - 2, sh - 2, 17); x.lineWidth = 1.5; x.strokeStyle = 'rgba(255, 248, 236, 0.7)'; x.stroke();
    LOG.stamp = [sx, sy, sx + sw, sy + sh];
    // штемпель на нижнем левом углу марки: два светлых волосяных кольца, «ԵՐԵՎԱՆ» и chka.am по дуге, дата и час в середине (у редкой — тёплый)
    var pcx = sx + 6, pcy = sy + sh - 40, R = 112, ink = o.rare ? GLOW : LIGHT, d = E2.Clock.date();
    x.save(); x.shadowColor = 'rgba(6, 4, 2, 0.6)'; x.shadowBlur = 10;
    x.globalAlpha = 0.9; x.strokeStyle = ink; x.lineWidth = 2; x.beginPath(); x.arc(pcx, pcy, R, 0, 6.2832); x.stroke();
    x.lineWidth = 1; x.globalAlpha = 0.6; x.beginPath(); x.arc(pcx, pcy, R - 44, 0, 6.2832); x.stroke(); x.globalAlpha = 0.9;
    arcText(x, 'ԵՐԵՎԱՆ', pcx, pcy, R - 22, true, 22, 0.3, ink);
    arcText(x, 'CHKA.AM', pcx, pcy, R - 22, false, 19, 0.3, ink);
    x.restore();
    x.save(); x.shadowColor = 'rgba(6, 4, 2, 0.7)'; x.shadowBlur = 10;
    var Fd = fit(x, pad2(d.getDate()) + '.' + pad2(d.getMonth() + 1) + '.' + String(d.getFullYear()).slice(2), 2 * (R - 52), 1, 26, 0.04, 1.1), Ft = fit(x, o.time, 2 * (R - 52), 1, 20, 0.06, 1.1);
    block(x, Fd, pcx, pcy - Fd.lh + 6, 'c', [pcx - R, pcy - R, pcx + R, pcy + R], ink); block(x, Ft, pcx, pcy + 10, 'c', [pcx - R, pcy - R, pcx + R, pcy + R], ink);
    x.restore();
    // привет из Еревана — светлым, как название на лице
    x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.6)'; x.shadowBlur = 22;
    var y = block(x, Fm, L0, my, 'l', box, LIGHT);
    x.restore();
    // факт о здании (building.json postcard.fact): полка, заголовок прописными с разрядкой, текст приглушённо
    var fact = fact0, ty = B0 - 190;
    if (fact) {
      y += 44; shelf(x, L0, y, iw, 'rgba(255, 248, 236, 0.42)'); y += 30;
      var Fl = Fl0, Ff = Ff0;
      y = block(x, Fl, L0, y, 'l', box, BL3) + 10;
      x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.6)'; x.shadowBlur = 12;
      y = block(x, Ff, L0, y, 'l', box, BL2);
      x.restore();
      ty = Math.max(ty, y + 60);
    }
    // «Кому»: подпись и светлая волосяная линия (имя пишут сами)
    x.save(); x.shadowColor = 'rgba(10, 7, 4, 0.6)'; x.shadowBlur = 12;
    var Fk = fit(x, trL('to', o.lang), 220, 1, 34, 0.02, 1.2);
    block(x, Fk, L0, ty - Math.round(Fk.px * 0.92), 'l', box, BL2);
    setF(x, Fk.px, Fk.ls); var kw = tw(x, Fk.L[0]) + 20;
    x.fillStyle = 'rgba(255, 248, 236, 0.55)'; x.fillRect(L0 + kw, ty + 8, iw - kw, 1.5);
    // подвал: «chka.am · Չկա, բայց կա», под ним строка выходных данных — экспонат № / открытка № / дата
    var Fo = footM(x, iw, o.lang, 30); Fo.B = null; Fo.h = Fo.A.lh;
    var fTop = Math.max(ty + 64, B0 - 70 - Fo.h);
    footD(x, Fo, L0, fTop, iw, 'l', box);
    var data = [o.no ? tr('exhibit') + ' № ' + o.no : '', o.code ? trL('card', o.lang) + ' № ' + o.code : '', pad2(d.getDate()) + '.' + pad2(d.getMonth() + 1) + '.' + d.getFullYear()].filter(Boolean).join('  ·  ');
    var Fx = fit(x, data, iw, 1, 24, 0.06, 1.3);
    block(x, Fx, L0, fTop + Fo.h + 18, 'l', box, BL3);
    x.restore();
  }
  function compose(fn, src, o) {
    var c = document.createElement('canvas'); c.width = W; c.height = H;
    var x = c.getContext('2d'); x.imageSmoothingQuality = 'high';
    fn(x, src, o);
    try { x.letterSpacing = '0px'; } catch (e) { /* — */ }
    return c;
  }
  function make() {   // снимок → лицо и оборот (холсты + файлы) — всё сразу
    var src = E2.Stage.snap(W, H);
    if (!src) return null;
    var lang = E2.lang(), seed = newSeed(), mo = moment(), no = Math.round(+P.no || 0);
    var o = { lang: lang, name: tx(P.name), years: tx(P.years), hi: trL('hi', lang), fact: P.fact || null, mask: mask(), time: mo.time, rare: mo.special || luck(seed), code: code(seed),
      no: no > 0 ? (no < 10 ? '00' : no < 100 ? '0' : '') + no : '' };
    plog = { lang: lang, texts: [] }; LOG = plog;
    var front = compose(face, src, o);
    plog.back = { texts: [] }; LOG = plog.back;
    var bk = compose(back, src, o);
    free(src);
    return { front: front, back: bk, f: fileOf(front, false), b: fileOf(bk, true) };
  }
  function preview(id, c) { var p = $(id), dp = Math.min(2, window.devicePixelRatio || 1); p.width = Math.round(180 * dp); p.height = Math.round(320 * dp); p.getContext('2d').drawImage(c, 0, 0, p.width, p.height); }
  function prevSync() {   // живой предпросмотр (e2.0.80): показано то, что сохранится — лицо; оборот только если выбран «Добавить оборот»
    var pv = document.querySelector('#cardCfg .cc-prev'); if (pv) pv.classList.toggle('two', withBack());
  }
  function put(c) {
    if (cur) { free(cur.front); free(cur.back); }
    cur = c;
    preview('cardPrev', cur.front); preview('cardPrevB', cur.back); prevSync();
    step2 = false; toastF = null; $('cardGo').classList.remove('cc-go2'); $('cardGo').textContent = tr('save'); $('cardToast').classList.remove('on');
  }
  function remake() { if (document.body.classList.contains('card-open')) { var c = make(); if (c) put(c); } }
  function openCard() {
    var c = make();
    if (!c) return false;
    put(c);
    document.body.classList.add('card-open');
    if (!fontsDone) fontsLoad().then(remake);   // окно открыли раньше, чем пришёл шрифт: открытка пересобирается на шрифте музея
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
    var b = document.createElement('button'); b.type = 'button'; b.id = 'cardBtn'; b.textContent = tr('btn');   // виден сразу: core/ui.js переносит его в меню вместе с остальными значками
    b.addEventListener('click', function (e) { e.stopPropagation(); openCard(); });
    document.body.appendChild(b);
    var s = document.createElement('div'); s.id = 'cardCfg';
    s.setAttribute('role', 'dialog');   // окно «Стекло» (page.html): заголовок группы, превью лица и оборота (подпись при касании), ячейки-«таблетки»
    s.innerHTML = '<h3 class="cc-h" id="cardTitle"></h3><div class="cc-prev"><canvas id="cardPrev" width="1" height="1" data-tip="cardFront"></canvas><canvas id="cardPrevB" width="1" height="1" data-tip="cardBackSide"></canvas></div>' +
      '<button type="button" id="cardBack" aria-pressed="false"></button><button type="button" id="cardGo"></button>' +
      '<button type="button" id="cardCfgClose"></button><div id="cardToast"><span></span></div>';
    Array.prototype.forEach.call(s.children, function (c, i) { c.style.setProperty('--ci', i); });
    document.body.appendChild(s);
    texts();
    $('cardBack').addEventListener('click', function () { this.setAttribute('aria-pressed', withBack() ? 'false' : 'true'); prevSync(); });
    $('cardGo').addEventListener('click', go);
    $('cardCfgClose').addEventListener('click', closeCard);
    $('cardToast').addEventListener('click', function () {
      if (!toastF) return;
      $('cardToast').classList.remove('on'); navigator.share({ files: [toastF] }).catch(function () {}); toastF = null;
      step2 = true; $('cardGo').classList.add('cc-go2'); $('cardGo').textContent = tr('saveBack');
    });
  }
  function texts() {   // подписи окна на языке страницы
    $('cardTitle').textContent = tr('btn'); $('cardCfg').setAttribute('aria-label', tr('btn'));
    $('cardBack').textContent = tr('back'); $('cardGo').textContent = tr(step2 ? 'saveBack' : 'save'); $('cardCfgClose').textContent = tr('close'); $('cardToast').firstChild.textContent = tr('ready');
  }
  return {
    init: function (c) {
      cfg = c; P = c.postcard || null;
      if (!P) return;
      ui();
      window.__card = { fontsReady: function () { return fontsReady(); },
        bldLoad: function () {   // слои всех кадров для карты здания: дождаться, пока ни один не «грузится» (не дольше ~10 с по часам движка)
          fontsLoad(); cfg.frames.forEach(function (f, i) { bldLoad(i); });
          return new Promise(function (res) { (function w(n) { if (n > 100 || E2.Clock.virtual || !Object.keys(bld).some(function (k) { return bld[k] === 'loading'; })) res(); else E2.Clock.after(100, function () { w(n + 1); }); })(0); });
        },
        make: function () { return openCard(); }, mask: function () { return mask(); }, plog: function () { return plog; },
        front: function (q, name, years, fact) {   // проверка «cards»: лицо и оборот, как сохранятся (тот же make, что у «Сохранить»); name/years/fact — подмена строк
          var sv = [P.name, P.years, P.fact]; if (name) { P.name = name; P.years = years; } if (fact) P.fact = fact;
          var c, u, ub; try { c = make(); } finally { P.name = sv[0]; P.years = sv[1]; P.fact = sv[2]; }
          if (!c) return null; u = c.front.toDataURL('image/jpeg', q || 0.9); ub = c.back.toDataURL('image/jpeg', q || 0.9); free(c.front); free(c.back);
          return { url: u, back: ub, log: plog };
        },
        state: function () { return { open: document.body.classList.contains('card-open'), ready: !!cur }; } };
    },
    label: function () { return P ? tr('btn') : ''; },   // подпись кнопки в меню (core/ui.js ставит её внутрь значка)
    relang: function () {   // зритель сменил язык в меню: подписи кнопки и окна открытки — на новом
      if (!P) return;
      var b = $('cardBtn'), sp = b && b.querySelector('span'); if (sp) sp.textContent = tr('btn'); else if (b) b.textContent = tr('btn');
      texts();
      remake();     // окно открыто: предпросмотр пересобирается на новом языке
    },
    after: function () {   // A19: маски и шрифт — когда все кадры пришли И плашка кадра уже ушла (появилась бирка; запас — 15 с часов движка), не во время плашки (G12)
      if (!P || fontsP || document.documentElement.getAttribute('data-e2') !== 'all') return;
      var tg = $('plateTag');
      if ((tg && tg.classList.contains('on')) || E2.Clock.now() >= 15000) loadAll();
    }
  };
})();
E2.effect({
  name: 'postcard',
  low: 'on',
  init: function (cfg) { E2.Card.init(cfg); },
  after: function () { E2.Card.after(); }
});
