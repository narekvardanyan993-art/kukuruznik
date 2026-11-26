// core/ui.js — интерфейс страницы: нижний ряд (‹ меню ›), МЕНЮ (шторка снизу — вид и пункты e1.62), ПЛАШКА с названием и подписью кадра,
// стрелки кадров и доступ для проверок window.__e2. Точки, надписи и открытка — эффекты fx/hotspots.js, fx/inscriptions.js, fx/postcard.js.
// На экране только ‹ меню › (расположение e2.0.11); всё остальное — в меню: время суток, осадки, «до и после» (шоу), кадры, во весь экран, открытка,
// «Оставить надпись», размер текста, язык, о здании, история, на главную. Шоу — пункт меню: нажал → шторка закрывается → начинается показ.
// Меню (docs/STANOK.md §5.4): первая строка видна и нажимается ≤ 250 мс, вся анимация ≤ 450 мс, закрытие быстрее открытия; перо, лесенка пунктов,
// ожившие значки — украшения поверх, ничего не задерживают. Во время шоу бирка меню = «Стоп».
// Плашка (§5.5): при входе на кадр 3 с, гаснет за 300 мс, остаётся бирка (дата кадра); тап по бирке — снова на 3 с; место — верх или низ, где не лежит изюминка.
// Красные случаи гейтов: ?break=tod — кнопки времени суток ничего не делают; ?break=bar-cover — кнопки поверх героя; ?break=plate-cover — плашка на героя;
// ?break=panel-slow — панель открывается 1,2 с (G12).
E2.UI = {
  init: function (cfg, fx) {
    // ---------- язык подписей ----------
    var TX = {
      day: { hy: 'Ցերեկ', ru: 'День', en: 'Day' }, sunset: { hy: 'Մայրամուտ', ru: 'Закат', en: 'Sunset' }, night: { hy: 'Գիշեր', ru: 'Ночь', en: 'Night' },
      snow: { hy: 'Ձյուն', ru: 'Снег', en: 'Snow' }, rain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' }, show: { hy: 'Կենդանացնել', ru: 'Ожить', en: 'Bring to life' },   // e2.0.20: было «До и после»; hy — e2.0.23 (Нарек 19.11)
      menu: { hy: 'Ընտրացանկ', ru: 'Меню', en: 'Menu' }, stop: { hy: 'Կանգնեցնել', ru: 'Остановить', en: 'Stop' },
      prev: { hy: 'Նախորդ կադր', ru: 'Предыдущий кадр', en: 'Previous frame' }, next: { hy: 'Հաջորդ կադր', ru: 'Следующий кадр', en: 'Next frame' },
      wMenu: { hy: 'Մենյու', ru: 'Меню', en: 'Menu' }, wStop: { hy: 'Կանգ', ru: 'Стоп', en: 'Stop' }, wClose: { hy: 'Փակել', ru: 'Закрыть', en: 'Close' },
      tod: { hy: 'Օրվա ժամը', ru: 'Время суток', en: 'Time of day' }, oneOf: { hy: 'մեկը', ru: 'одно из', en: 'pick one' },
      precip: { hy: 'Տեղումներ', ru: 'Осадки', en: 'Precipitation' }, precipNone: { hy: 'Չոր', ru: 'Сухо', en: 'Dry' },
      wxRain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' }, wxSnow: { hy: 'Ձյուն', ru: 'Снег', en: 'Snow' },
      frames: { hy: 'Կադրեր', ru: 'Кадры', en: 'Views' }, fullscreen: { hy: 'Ամբողջ էկրան', ru: 'Во весь экран', en: 'Full screen' },
      textSize: { hy: 'Տառերի չափը', ru: 'Размер текста', en: 'Text size' }, sizeLarge: { hy: 'Մեծ', ru: 'Крупный', en: 'Large' }, sizeNormal: { hy: 'Սովորական', ru: 'Обычный', en: 'Normal' },
      language: { hy: 'Լեզու', ru: 'Язык', en: 'Language' }, about: { hy: 'Շենքի մասին', ru: 'О здании', en: 'About the building' },
      history: { hy: 'Շենքի պատմությունը ›', ru: 'История здания ›', en: 'Building history ›' }, home: { hy: 'Գլխավոր էջ', ru: 'На главную', en: 'Home' },
      exit: { hy: 'Դուրս գալ', ru: 'Выйти', en: 'Exit' },
      original: { hy: 'Բնօրինակը', ru: 'Оригинал', en: 'Original' },   // e2.0.29 (fx/original.js); hy — вычитать
      tilt: { hy: 'Թեքում', ru: 'Наклон', en: 'Tilt' }, tiltOff: { hy: 'Անջատված', ru: 'Выкл', en: 'Off' }, tiltOn: { hy: 'Միացված', ru: 'Вкл', en: 'On' }   // e2.0.23; hy — вычитать
    };
    function lg() { return E2.lang(); }
    function tx(k) { return TX[k][lg()] || TX[k].en; }
    function loc(v) { return v && typeof v === 'object' ? (v[lg()] || v.en || '') : (v || ''); }
    function $(id) { return document.getElementById(id); }
    function each(sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
    function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
    function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* без памяти настройка живёт до закрытия страницы */ } }
    function reduced() { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }
    var html = document.documentElement, body = document.body;
    var menu = $('menuBtn'), panel = $('panel'), scrim = $('panelScrim'), show0 = fx.filter(function (e) { return e.name === 'show'; })[0];
    each('[data-go]', function (b) { b.setAttribute('aria-label', tx(+b.getAttribute('data-go') < 0 ? 'prev' : 'next')); });
    menu.setAttribute('aria-label', tx('menu'));
    // ---------- меню: открытая карточка точки и открытка не должны оказаться под шторкой ----------
    var cardBtn = $('cardBtn');
    if (cardBtn) {      // кнопка открытки создана эффектом postcard — переезжает в меню, рядом с «Во весь экран», и получает значок e1.62
      var lbl = cardBtn.textContent;
      cardBtn.className = 'chip chip-act act-pair'; cardBtn.setAttribute('aria-haspopup', 'dialog');
      cardBtn.innerHTML = $('tplCardIc').innerHTML + '<span></span>'; cardBtn.querySelector('span').textContent = lbl;
      $('pnCard').appendChild(cardBtn);
    }
    if (E2.brk('panel-slow')) panel.style.transition = 'opacity 1200ms linear, transform 1200ms linear';   // с e2.0.17 непрозрачность без перехода — поломка тянет и её
    function panelOn() { return body.classList.contains('panel-open'); }
    // перо: контур рамки шторки по её размеру (как у e1.62: два штриха, внутренний — тонкий карандаш)
    function penPath(w, h, i) {
      var H = [22, 22, 12, 12], V = [18, 18, 12, 12];
      var r = H.map(function (x, k) { return [Math.max(0.5, x - i), Math.max(0.5, V[k] - i)]; }), x0 = i, y0 = i, x1 = w - i, y1 = h - i;
      return ['M', x0 + r[0][0], y0, 'L', x1 - r[1][0], y0, 'A', r[1][0], r[1][1], 0, 0, 1, x1, y0 + r[1][1], 'L', x1, y1 - r[2][1],
        'A', r[2][0], r[2][1], 0, 0, 1, x1 - r[2][0], y1, 'L', x0 + r[3][0], y1, 'A', r[3][0], r[3][1], 0, 0, 1, x0, y1 - r[3][1],
        'L', x0, y0 + r[0][1], 'A', r[0][0], r[0][1], 0, 0, 1, x0 + r[0][0], y0].join(' ');
    }
    function penFit() {
      var pen = $('penM'), w = panel.offsetWidth, h = panel.offsetHeight;
      if (!pen || !w || !h) return;
      pen.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
      pen.querySelector('.pm1').setAttribute('d', penPath(w, h, 1)); pen.querySelector('.pm2').setAttribute('d', penPath(w, h, 6.5));
    }
    each('.panel-scroll > *', function (el, i) { el.style.setProperty('--n', Math.min(i, 10)); });          // лесенка пунктов: шаг 12 мс, всего ≤ 120 мс
    each('.chips', function (g) { Array.prototype.forEach.call(g.querySelectorAll('.chip'), function (c, j) { c.style.setProperty('--c', j); }); });
    // миниатюры кадров: картинки подставляются, когда кадры загружены (или при первом открытии меню) — не во время первого кадра
    var thumbsEl = $('thumbs'), thumbsSet = false;
    cfg.frames.forEach(function (f, i) {
      var b = document.createElement('button'), cv = document.createElement('canvas'), nm = document.createElement('span');
      b.type = 'button'; b.setAttribute('aria-label', (i + 1) + ' / ' + cfg.frames.length); b.style.setProperty('--c', i);
      cv.width = 4; cv.height = 5; b.appendChild(cv);
      nm.className = 'th-num'; nm.textContent = String(i + 1); b.appendChild(nm);
      b.addEventListener('click', function () { E2.Stage.go(i); });
      thumbsEl.appendChild(b);
    });
    // Миниатюра — маленькая копия кадра (180 px): картинка в полный размер в меню разбирала бы кадры в главном потоке и тормозила шторку. Берётся тот же файл (он уже в кэше
    // браузера), уменьшается на разборе (createImageBitmap) и рисуется на крошечный холст; нет createImageBitmap — обычная картинка.
    function thumbOne(i, u) {
      var cv = thumbsEl.children[i].firstChild;
      var fallback = function () { var im = new Image(); im.alt = ''; im.decoding = 'async'; im.onload = function () { cv.width = 180; cv.height = 225; cv.getContext('2d').drawImage(im, 0, 0, 180, 225); }; im.src = u; };
      if (!window.createImageBitmap || !window.fetch) return fallback();
      fetch(u).then(function (r) { return r.blob(); }).then(function (bl) { return createImageBitmap(bl, { resizeWidth: 180, resizeQuality: 'medium' }); })
        .then(function (bm) { cv.width = bm.width; cv.height = bm.height; cv.getContext('2d').drawImage(bm, 0, 0); if (bm.close) bm.close(); }).catch(fallback);
    }
    function fillThumbs() {
      if (thumbsSet) return; thumbsSet = true;
      cfg.frames.forEach(function (f, i) { var u = f.files && f.files.color; if (u) E2.Clock.after(80 * i, function () { thumbOne(i, new URL(u, location.href).href); }); });
    }
    var settleT = 0;
    function setPanel(on, instant) {
      if (instant) html.classList.add('no-anim');   // только проверки (__e2.panel(on, true)): без CSS-переходов
      on = !!on; if (on === panelOn()) return on;
      if (on) penFit();
      var k = ++settleT;
      body.classList.toggle('panel-open', on);
      if (!on) body.classList.remove('panel-settled');
      menu.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) {   // «живые» значки (бесконечные) включаются, когда шторка встала: на первом открытии они не должны отнимать кадры у самой шторки
        if (!thumbsSet) E2.Clock.after(450, fillThumbs);
        E2.Clock.after(700, function () { if (k === settleT && panelOn()) body.classList.add('panel-settled'); });
      }
      return on;
    }
    // Закрытие — на касании (pointerdown), а не на click: click приходит только после отпускания пальца и ждёт занятый кадр (ночь, ×4 —
    // 180 мс). Шторка уходит сразу под пальцем; click этого же касания пропускается, чтобы она не открылась снова. Открытие — по click, как было.
    var closedOnDown = false;
    menu.addEventListener('pointerdown', function (e) {
      closedOnDown = false;
      if (e.button > 0 || !panelOn() || (show0 && show0.run)) return;
      setPanel(false); closedOnDown = true;
    });
    menu.addEventListener('click', function () {
      if (closedOnDown) { closedOnDown = false; return; }
      if (E2.Orig && E2.Orig.on()) { E2.Orig.close(); return; }   // открыт «Оригинал»: бирка = «Закрыть»
      if (show0 && show0.run) { show0.stop(); return; } setPanel(!panelOn());
    });
    scrim.addEventListener('click', function () { setPanel(false); });
    $('sheetClose').addEventListener('click', function () { setPanel(false); });
    if (cardBtn) cardBtn.addEventListener('click', function () { setPanel(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setPanel(false); });
    // ---------- «Во весь экран»: iPhone — «только картинка» (Safari не даёт полный экран страницам), остальные — настоящий полный экран ----------
    var fsBtn = $('fsBtn'), immT = 0, isIPhone = /iPhone|iPod/.test(navigator.userAgent);
    var fsApi = !!(html.requestFullscreen || html.webkitRequestFullscreen) && !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);
    function immersive(on) {
      body.classList.toggle('immersive', on); body.classList.remove('imm-idle'); immT++;
      if (on) { var k = immT; E2.Clock.after(2500, function () { if (k === immT) body.classList.add('imm-idle'); }); }
    }
    $('immExit').addEventListener('click', function () { immersive(false); });
    $('stage').addEventListener('pointerdown', function () { if (body.classList.contains('immersive')) immersive(true); });
    var fsHidden = !isIPhone && !fsApi;
    fsBtn.addEventListener('click', function () {
      if (isIPhone) { setPanel(false); E2.Clock.after(400, function () { immersive(true); }); return; }
      if (document.fullscreenElement || document.webkitFullscreenElement) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      else (html.requestFullscreen || html.webkitRequestFullscreen).call(html);
    });
    // ---------- размер текста и язык: текст гаснет 120 мс → меняется → проявляется снизу (textSwap); язык — «табло» (буквы перебираются и встают волной) ----------
    var txT = 0, txApply = null;
    function textSwap(kind, apply) {
      var k = ++txT;
      if (txApply) { var f0 = txApply; txApply = null; f0(); }
      html.classList.remove('tx-pre', 'tx-lang', 'tx-size'); html.classList.add('tx-run', 'tx-' + kind, 'tx-out');
      txApply = apply;
      E2.Clock.after(130, function () {
        if (k !== txT) return;
        var f = txApply; txApply = null; if (f) f();
        html.classList.add('tx-pre'); html.classList.remove('tx-out'); void html.offsetWidth; html.classList.remove('tx-pre');
        E2.Clock.after(700, function () { if (k === txT) html.classList.remove('tx-run', 'tx-lang', 'tx-size'); });
      });
    }
    var TB_UP = 'ԱԲԳԴԵԶԷԹԺԻԼԽԾԿՀՁՂՃՄՅՆՇՈՉՊՋՌՍՎՏՐՑՓՔՕՖАБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЭЮЯABCDEFGHJKLMNPRSTUVWXYZ';
    var TB_LO = 'աբգդեզէըթժիլխծկհձղճմյնշոչպջռսվտրցւփքօֆабвгдежзиклмнопрстуфхцчшэюяabcdefghkmnprstuvwxyz';
    var tablo = { items: [], t0: 0, on: false };
    function tbTargets() {
      var vw = window.innerWidth || 1, vh = window.innerHeight, out = [], total = 0;
      each('[data-i18n], #aboutText p, .pb-txt', function (el) {
        if (el.childElementCount || total > 1600) return;
        var t = el.textContent; if (!t || !t.trim()) return;
        var r = el.getBoundingClientRect(); if (!r.width || r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) return;
        var cs = getComputedStyle(el); if (cs.visibility === 'hidden' || +cs.opacity === 0) return;
        var ch = Array.from(t), n = ch.length, j = Math.floor(E2.hash(out.length, n) * 40);
        total += n;
        out.push({ el: el, ch: ch, fin: t, last: t, at: ch.map(function (c, i) { return 90 + j + 380 * E2.clamp((r.left + r.width * (i + 0.5) / n) / vw, 0, 1); }) });
      });
      return out;
    }
    function tbRender() {
      var t = E2.Clock.now() - tablo.t0, live = false, tick = Math.floor(t / 45);
      tablo.items.forEach(function (it, k) {
        var s = '';
        for (var i = 0; i < it.ch.length; i++) {
          var c = it.ch[i];
          if (t >= it.at[i] || /[\s.,:;!?()«»\-–—№\d›]/.test(c)) { s += c; continue; }
          live = true;
          var pool = c !== c.toLowerCase() ? TB_UP : TB_LO;
          s += pool[Math.floor(E2.hash(k * 977 + i, tick) * pool.length)];
        }
        if (s !== it.last) { it.el.textContent = s; it.last = s; }
      });
      return live;
    }
    function tbStop(final) {
      if (final) tablo.items.forEach(function (it) { if (it.last !== it.fin) it.el.textContent = it.fin; });
      tablo.items = []; tablo.on = false;
    }
    function tbLoop() { if (!tablo.on) return; if (tbRender()) E2.Clock.after(16, tbLoop); else tbStop(true); }
    function tabloSwap(apply) {
      if (tablo.items.length) tbStop(true);
      apply();   // новые тексты — сразу (подписи, aria, заголовок вкладки); табло только «докручивает» видимое
      if (reduced() || E2.Clock.virtual) return;
      tablo.items = tbTargets(); tablo.t0 = E2.Clock.now();
      if (!tablo.items.length) return;
      tablo.on = true; tbRender(); E2.Clock.after(16, tbLoop);
    }
    function mark(segId, attr, value) {
      Array.prototype.forEach.call($(segId).querySelectorAll('button'), function (b) { var on = b.getAttribute(attr) === value; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    }
    function setTextSize(v) {
      v = v === 'normal' ? 'normal' : 'large';
      html.setAttribute('data-textsize', v); mark('sizeSeg', 'data-size', v); lsSet('chka-textsize', v);
    }
    each('#sizeSeg button', function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-size');
        if (html.getAttribute('data-textsize') === v) return;
        mark('sizeSeg', 'data-size', v);
        textSwap('size', function () { setTextSize(v); });
      });
    });
    setTextSize(lsGet('chka-textsize'));
    // ---------- «Наклон» (e2.0.23): датчик наклона — только по желанию человека. Системное окно «разрешить» на iPhone вызывается ТОЛЬКО здесь,
    // по нажатию «Вкл» (в e1.62 оно выскакивало при первом касании страницы — люди пугались и закрывали сайт). По умолчанию — палец и «дыхание».
    // Пункт есть только там, где датчик бывает (сенсорный экран + DeviceOrientationEvent); ?tiltui=1 — показать и на ПК (проверки).
    var DOE = window.DeviceOrientationEvent, coarse = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    var tiltSec = null, tiltAsk = !!DOE && typeof DOE.requestPermission === 'function';
    if ((DOE && coarse && window.isSecureContext !== false) || E2.query('tiltui') === '1') {
      tiltSec = document.createElement('section'); tiltSec.className = 'p-sec p-grp p-size'; tiltSec.id = 'pnTilt';
      tiltSec.innerHTML = '<div class="grp-h"><h3 data-i18n="tilt"></h3><div class="chips chips-one size-mini" id="tiltSeg" role="group" style="grid-auto-columns:auto">' +
        '<button type="button" class="chip on" data-tilt="off" style="padding:0 12px"><span data-i18n="tiltOff"></span></button>' +
        '<button type="button" class="chip" data-tilt="on" style="padding:0 12px"><span data-i18n="tiltOn"></span></button></div></div>';
      var sizeSec = $('sizeSeg').closest('section'); sizeSec.parentNode.insertBefore(tiltSec, sizeSec);
      var setTilt = function (on) { E2.Stage.gyro(on); mark('tiltSeg', 'data-tilt', on ? 'on' : 'off'); lsSet('chka-tilt', on ? 'on' : 'off'); };
      each('#tiltSeg button', function (b) {
        b.addEventListener('click', function () {
          if (b.getAttribute('data-tilt') === 'off') { setTilt(false); return; }
          if (!tiltAsk) { setTilt(true); return; }
          DOE.requestPermission().then(function (s) { setTilt(s === 'granted'); }).catch(function () { setTilt(false); });   // отказ — остаётся палец
        });
      });
      if (lsGet('chka-tilt') === 'on' && !tiltAsk) setTilt(true);   // Android: разрешения нет — выбор человека помнится; iPhone — только новым нажатием
      each('.panel-scroll > *', function (el, i) { el.style.setProperty('--n', Math.min(i, 10)); });   // лесенка — с новым пунктом
    }
    // ---------- плашка ----------
    // e2.0.25 (отзыв Нарека 20.11 «верхний текст — один раз за заход и уходит чуть раньше»): плашка сама приходит ОДИН раз за заход (первый кадр),
    // держится PLATE_MS = 2,4 с (было 3 с и на каждой смене кадра). Дальше — бирка; тап по бирке показывает плашку снова (это просьба человека).
    // ?break=plate-old — старое: на каждом кадре по 3 с (красный случай G12).
    var plateOld = E2.brk('plate-old'), PLATE_MS = plateOld ? 3000 : 2400, plateOnce = false;
    var plate = $('plate'), tag = $('plateTag'), plateFr = -1, plateUntil = 0, plateOn = false;
    function meta() { var t = cfg.meta && cfg.meta.title; var s = loc(t); return s.split('|')[0].trim(); }
    function cap(i) { var c = cfg.frames[i] && cfg.frames[i].caption; return loc(c); }
    function tagText(i) { var d = cap(i).split(' · ')[0].trim(); return d || ((i + 1) + ' / ' + cfg.frames.length); }
    function heroBoxes() {     // где на экране изюминки кадра (CSS px): по фигуре, иначе по прямоугольнику ролика
      var a = E2.fxGet('actors'), f = E2.Frames.get(E2.Stage.frame()), out = [];
      if (!a || !a.debug || !f) return out;
      var d = E2.safe('plate.heroes', function () { return a.debug(f); });
      ((d && d.actors) || []).forEach(function (A) {
        var r = A.figure || A.rect; if (!r) return;
        var p = E2.Stage.project(r[0], r[1], 0.5), q = E2.Stage.project(r[2], r[3], 0.5);
        out.push([Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])]);
      });
      return out;
    }
    function overlap(r, boxes) { var s = 0; boxes.forEach(function (b) { var w = Math.min(r.right, b[2]) - Math.max(r.left, b[0]), h = Math.min(r.bottom, b[3]) - Math.max(r.top, b[1]); if (w > 0 && h > 0) s += w * h; }); return s; }
    function place(el, base) {   // верх или низ — где изюминок меньше (при равенстве — верх)
      var boxes = heroBoxes(), best = null;
      el.style.top = ''; el.style.bottom = '';
      if (E2.brk('plate-cover') && boxes.length) { el.className = base + ' pos-top'; el.style.top = Math.max(0, boxes[0][1]) + 'px'; return; }   // красный случай G7
      ['top', 'bottom'].forEach(function (pos) {
        el.className = base + ' pos-' + pos;
        var o = overlap(el.getBoundingClientRect(), boxes);
        if (!best || o < best[0]) best = [o, pos];
      });
      el.className = base + ' pos-' + best[1];
    }
    function busy() {
      var pop = $('hsPopup');
      return !!((pop && pop.classList.contains('show')) || body.classList.contains('card-open') || body.classList.contains('orig-on') || (show0 && show0.run) || panelOn());
    }
    function showPlate(fr) {
      $('plateT').textContent = meta(); $('plateC').textContent = cap(fr);
      plate.querySelector('span').style.display = cap(fr) ? '' : 'none';
      place(plate, '');
      plateOn = true; plateUntil = E2.Clock.now() + PLATE_MS;
    }
    // ---------- время суток, погода, шоу ----------
    var tod = fx.filter(function (e) { return e.name === 'tod'; })[0];
    function markTod(name) { each('[data-tod]', function (b) { var on = b.getAttribute('data-tod') === name; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); }); }
    function setTod(name) {
      if (!tod || E2.brk('tod') || !tod.set(name, { cfg: cfg })) return false;
      markTod(name);
      return true;
    }
    each('[data-tod]', function (b) { b.addEventListener('click', function () { setTod(b.getAttribute('data-tod')); }); });
    var wx = fx.filter(function (e) { return e.name === 'weather'; })[0];
    function markWx(name) {
      each('[data-wx]', function (b) { var on = b.getAttribute('data-wx') === name; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      each('[data-wxoff]', function (b) { var on = name === 'none' || !name; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    }
    function setWx(name) {      // 'snow' | 'rain' | 'none'; повторное нажатие той же кнопки — выключить
      if (!wx || !wx.set(name)) return false;
      markWx(name);
      return true;
    }
    each('[data-wx]', function (b) {
      if (!wx) { b.style.display = 'none'; return; }
      b.addEventListener('click', function () { var n = b.getAttribute('data-wx'); setWx(wx.state.kind === n ? 'none' : n); });
    });
    each('[data-wxoff]', function (b) { if (!wx) { b.style.display = 'none'; return; } b.addEventListener('click', function () { setWx('none'); }); });
    if (E2.brk('bar-cover')) { var bar = $('bar'); if (bar) bar.style.bottom = '17%'; }   // красный случай G7: кнопки поверх героя (как плашка поверх старика 09.11)
    var show = fx.filter(function (e) { return e.name === 'show'; })[0], showWait = false;
    if (!show) $('pnShow').hidden = true;
    each('[data-show]', function (b) {     // «Шоу» — пункт меню: нажал → шторка закрывается → начинается показ; повторное нажатие (или «Стоп» на бирке) — остановить
      if (!show) { b.style.display = 'none'; return; }
      b.addEventListener('click', function () {
        if (show.run) { show.stop(); return; }
        if (showWait) return;
        showWait = true; setPanel(false);
        E2.Clock.after(260, function () { showWait = false; show.start(E2.Stage.frame()); });   // дать шторке красиво уйти (закрытие 180 мс), потом — показ
      });
    });
    each('[data-go]', function (b) { b.addEventListener('click', function () { E2.Stage.go(E2.Stage.frame() + (+b.getAttribute('data-go'))); }); });
    // «Оригинал» (e2.0.29, fx/original.js): пункт меню — как «Ожить»: шторка меню уходит, потом по рисунку идёт линия и проявляется фото. Пункт есть, если хоть у одного
    // кадра есть фото; на кадре без фото — неактивен
    var orig = E2.Orig && E2.Orig.any() ? E2.Orig : null, origWait = false;
    if (orig) $('pnOrig').hidden = false;
    each('[data-orig]', function (b) {
      b.addEventListener('click', function () {
        if (!orig || origWait) return;
        origWait = true; setPanel(false);
        E2.Clock.after(260, function () { origWait = false; orig.open(); });
      });
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'ArrowRight') E2.Stage.go(E2.Stage.frame() + 1); if (e.key === 'ArrowLeft') E2.Stage.go(E2.Stage.frame() - 1); });
    // ---------- подписи на языке страницы (и при смене языка в меню) ----------
    function applyLang() {
      var l = lg(), t = cfg.text || {};
      html.lang = l;
      each('[data-i18n]', function (el) { var k = el.getAttribute('data-i18n'); if (TX[k]) el.textContent = tx(k); });
      $('pnTitle').textContent = loc(t.panelTitle) || meta();
      var about = $('aboutText'); about.innerHTML = '';
      (cfg.aboutFacts || []).forEach(function (k) { var f = loc((cfg.facts || {})[k]); if (!f) return; var p = document.createElement('p'); p.textContent = f; about.appendChild(p); });
      $('sheetClose').setAttribute('aria-label', tx('wClose'));
      $('immExit').setAttribute('aria-label', tx('exit'));
      each('[data-size]', function (b) { b.setAttribute('aria-label', tx(b.getAttribute('data-size') === 'normal' ? 'sizeNormal' : 'sizeLarge')); });
      each('[data-go]', function (b) { b.setAttribute('aria-label', tx(+b.getAttribute('data-go') < 0 ? 'prev' : 'next')); });
      each('[data-lang]', function (b) { var on = b.getAttribute('data-lang') === l; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      if (loc(t.pageTitle)) document.title = loc(t.pageTitle) + ' · e2';
      if (E2.Sale && E2.Sale.relang) E2.Sale.relang();
      if (E2.Card && E2.Card.relang) E2.Card.relang();
      if (E2.Orig && E2.Orig.relang) E2.Orig.relang();
      if (plateFr >= 0) { tag.textContent = tagText(plateFr); $('plateT').textContent = meta(); $('plateC').textContent = cap(plateFr); plate.querySelector('span').style.display = cap(plateFr) ? '' : 'none'; }
      wordNow = '';
    }
    each('[data-lang]', function (b) {
      b.addEventListener('click', function () {
        var l = b.getAttribute('data-lang');
        if (l === lg()) return;
        each('[data-lang]', function (x) { x.classList.toggle('on', x === b); });
        tabloSwap(function () { E2.lang.set(l); applyLang(); });
      });
    });
    // ---------- история и «на главную» ----------
    var histHref = (function () {     // beta/tests/<здание>-e2/ → страница истории лежит рядом в бете e1.62 (beta/tests/<здание>/); живая страница — рядом с ней самой
      var h = cfg.links && cfg.links.history; if (!h) return '';
      var m = /\/beta\/tests\/([^\/]+)-e2\/$/.exec(location.pathname);
      return m ? '../' + m[1] + '/' + h : h;
    })();
    if (histHref) { $('historyLink').href = histHref; $('pHist').hidden = false; }
    // ---------- 10 раз в секунду: плашка, бирка меню, отметки кнопок, ночь ----------
    var showCapNow = '', wordNow = '', lastNight = null, lastFr = -1, lastWx = null, lastTod = null, warm = 0, warmAt = 0;
    function tick() {
      var st = html.getAttribute('data-e2'), ready = st === 'first' || st === 'all', fr = E2.Stage.frame(), fading = E2.Stage.fading();
      var wl = window.__wl && document.querySelector('.wl');   // e2.0.30: пока виден экран загрузки — плашка кадра ждёт (её 2,4 с начинаются после него)
      if (wl && !wl.hidden && !wl.classList.contains('out')) ready = false;
      if (ready && !fading) {
        if (fr !== plateFr) {
          plateFr = fr; tag.textContent = tagText(fr);
          if (!plateOnce || plateOld) { plateOnce = true; showPlate(fr); }
          else if (plateOn) { $('plateC').textContent = cap(fr); plate.querySelector('span').style.display = cap(fr) ? '' : 'none'; }   // плашка ещё видна — подпись нового кадра
        }
        if (plateOn && E2.Clock.now() >= plateUntil) plateOn = false;
      } else if (fading) plateOn = false;
      // подпись шоу (showCaption e1.54): на пике показа плашка говорит, что происходит; до и после — ничего (плашка кадра во время шоу молчит)
      var sc = ready && !fading && show0 && show0.run && show0.caption && !body.classList.contains('card-open') ? loc(show0.caption()) : '';
      if (sc !== showCapNow) {
        showCapNow = sc;
        if (sc) { $('plateT').textContent = meta(); $('plateC').textContent = sc; plate.querySelector('span').style.display = ''; place(plate, ''); }
        else if (plateFr >= 0) { $('plateC').textContent = cap(plateFr); plate.querySelector('span').style.display = cap(plateFr) ? '' : 'none'; }
      }
      var hide = !ready || fading || busy(), pOn = (plateOn && !hide) || !!sc, tOn = ready && !plateOn && !hide && !sc;
      if (pOn !== plate.classList.contains('on')) plate.classList.toggle('on', pOn);
      if (tOn !== tag.classList.contains('on')) { if (tOn) { place(tag, ''); tag.classList.add('on'); } else tag.classList.remove('on'); }
      if (ready && warm < 9 && !E2.Clock.virtual && !E2.brk('no-warm')) {   // прогрев шторки: через 1,2 с после первого кадра на 0,8 с она «открывается» почти прозрачной (см. body.panel-warm
        if (!warmAt) warmAt = E2.Clock.now() + 1200;                          // в page.html); в проверках по виртуальным часам (?vt=1) прогрева нет — снимки не должны ловить её
        if (E2.Clock.now() >= warmAt && !panelOn()) { warm++; body.classList.toggle('panel-warm', warm < 9); }
      }
      var sh = !!(show0 && show0.run);
      if (sh !== body.classList.contains('show-on')) body.classList.toggle('show-on', sh);
      if (sh && panelOn()) setPanel(false);
      var og = !!(orig && orig.on()), w = sh ? 'wStop' : (panelOn() || og ? 'wClose' : 'wMenu');
      if (w + lg() !== wordNow) { wordNow = w + lg(); menu.querySelector('.pb-txt').textContent = tx(w); menu.setAttribute('aria-label', tx(sh ? 'stop' : (panelOn() || og ? 'wClose' : 'menu'))); }
      var nt = !!(tod && tod.state && tod.state.p > 1.4);
      if (nt !== lastNight) { lastNight = nt; html.setAttribute('data-night', nt ? '1' : '0'); }
      if (fr !== lastFr) { lastFr = fr; each('#thumbs button', function (b, i) { b.classList.toggle('on', i === fr); }); }
      if (wx && wx.state && wx.state.kind !== lastWx) { lastWx = wx.state.kind; markWx(lastWx); }
      if (tod && tod.state && tod.state.name !== lastTod) { lastTod = tod.state.name; markTod(lastTod); }
      if (show) each('[data-show]', function (b) { var d = !show.has(fr) && !show.run; if (b.disabled !== d) b.disabled = d; });
      if (orig) each('[data-orig]', function (b) { var d = !orig.has(fr) || sh; if (b.disabled !== d) b.disabled = d; });
      if (st === 'all' && !thumbsSet) fillThumbs();
      var cardHidden = !cardBtn || cardBtn.hidden, acts = $('pnActs');
      if (fsHidden !== $('pnActs').querySelector('.act-fs').hidden) $('pnActs').querySelector('.act-fs').hidden = fsHidden;
      acts.classList.toggle('solo', fsHidden || cardHidden);
      acts.hidden = fsHidden && cardHidden;
      E2.Clock.after(100, tick);
    }
    tag.addEventListener('click', function () { if (plateFr < 0) return; tag.classList.remove('on'); showPlate(E2.Stage.frame()); });
    applyLang();
    E2.Clock.after(100, tick);
    window.__e2 = {
      version: cfg.engine.version,
      advance: function (ms, step) { return E2.Clock.advance(ms, step); },   // только ?vt=1
      now: function () { return E2.Clock.now(); }, redraw: function () { return E2.Clock.redraw(); },
      setWx: setWx, setTod: setTod, panel: function (on, instant) { return setPanel(on, instant); },   // проверки: открыть/закрыть меню (instant — без CSS-переходов)
      ui: function () { var r = function (e) { var b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };   // что видно: панель, плашка, бирка (G7, G12)
        return { panel: panelOn(), plate: plate.classList.contains('on'), tag: tag.classList.contains('on'), frame: plateFr, plateRect: r(plate), tagRect: r(tag), plateText: plate.textContent,
          pos: (plate.className.match(/pos-(\w+)/) || [])[1] || null, tagPos: (tag.className.match(/pos-(\w+)/) || [])[1] || null }; },
      tod: function () { return tod ? { name: tod.state.name, p: tod.state.p, busy: tod.busy() } : null; },
      go: function (i) { return E2.Stage.go(i); }, tilt: function (x, y) { E2.Stage.tilt(x, y); },
      state: function () { return E2.Stage.state(); }, shaders: function () { return E2.Stage.shaders(); },
      pixels: function () { return E2.Stage.pixels(); }, errors: function () { return E2.errors.slice(); },
      loaded: function (i) { var f = E2.Frames.get(i); return !!f; },
      prepCfg: function () { return JSON.parse(JSON.stringify(E2.Frames.prepCfg())); },
      fx: function (name) { var e = E2.fxGet(name); return e && e.debug ? JSON.parse(JSON.stringify(e.debug(E2.Frames.get(E2.Stage.frame())))) : null; },
      project: function (u, v, d) { return E2.Stage.project(u, v, d); },
      off: function (name, on) { E2.offNow[name] = !!on; return true; }, still: function (on) { return E2.Stage.still(on); },
      pending: function () { var n = 0; fx.forEach(function (e) { if (e.pendingNow) n += e.pendingNow(); }); return n; },   // ролики, которые ещё не встали на свой кадр (проверки ждут 0)
      show: function (i, sec) {   // проверки: шоу кадра i, стоп-кадр на секунде sec (null — идёт по часам); i = -1 — остановить
        if (!show) return false;
        if (i < 0) { if (!show.halt()) show.run = null; return true; }   // e2.0.23: гасить как настоящий уход с шоу (halt), а не обрывом run — иначе закат/ночь могли остаться с «чистым» куском без героев
        if (!show.run && !show.start(i)) return false;
        return show.freeze(sec === undefined ? null : sec);
      },
      spots: function () { return E2.Spots ? E2.Spots.state() : null; },   // точки текущего кадра и открытая карточка (П5)
      insc: function () { return E2.Insc ? E2.Insc.state() : null; },       // личная ссылка ?n=: какая надпись, открыта ли
      openSpot: function (key) { return E2.Spots ? E2.Spots.open(key) : false; },
      orig: function (cmd, x) {   // проверки «Оригинала» (G20): 'open' | 'close' | 'set' (линия, 0…1) | без cmd — состояние
        if (!E2.Orig) return null;
        if (cmd === 'open') return E2.Orig.open(); if (cmd === 'close') return E2.Orig.close(); if (cmd === 'set') return E2.Orig.set(x);
        return E2.Orig.state();
      },
      skyT: function (s) { var e = E2.fxGet('sky'); if (e) e.state.pin = (s === null || s === undefined) ? null : +s; return !!e; }   // время неба, с (null — снова по часам): паритет с e1.62
    };
  }
};
