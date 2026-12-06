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
      tilt: { hy: 'Թեքում', ru: 'Наклон', en: 'Tilt' }, tiltOff: { hy: 'Անջատված', ru: 'Выкл', en: 'Off' }, tiltOn: { hy: 'Միացված', ru: 'Вкл', en: 'On' },   // e2.0.23; hy — вычитать
      // «Небо и воздух» (e2.0.42) — слова живого e1.62/e1.65 (engine/config.json UI_I18N) без перемен
      skyAir: { hy: 'Երկինք և օդ', ru: 'Небо и воздух', en: 'Sky and air' }, together: { hy: 'կարելի է միասին', ru: 'можно вместе', en: 'combine' },
      wxCloudy: { hy: 'Ամպեր', ru: 'Тучи', en: 'Clouds' }, wind: { hy: 'Քամի', ru: 'Ветер', en: 'Wind' },
      nightNA: { hy: 'Գիշերը ամպերը չեն երևում', ru: 'Ночью туч не видно', en: 'Clouds are not visible at night' },
      insideNA: { hy: 'Ներսում եղանակ չկա', ru: 'Внутри погоды нет', en: 'No weather indoors' },     // e2.0.48: кадр-интерьер; hy — вычитать
      wxN_clear: { hy: 'Պարզ', ru: 'Ясно', en: 'Clear' }, wxN_breezy: { hy: 'Քամոտ', ru: 'Ветрено', en: 'Breezy' }, wxN_gale: { hy: 'Փոթորիկ', ru: 'Буря', en: 'Gale' },
      wxN_overcast: { hy: 'Ամպամած', ru: 'Пасмурно', en: 'Overcast' }, wxN_rain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' },
      wxN_snow: { hy: 'Ձյուն է գալիս', ru: 'Снегопад', en: 'Snowfall' }, wxN_rainbow: { hy: 'Ծիածան', ru: 'Радуга', en: 'Rainbow' },
      more: { hy: 'Ավելին', ru: 'Ещё', en: 'More' }, back: { hy: 'Հետ', ru: 'Назад', en: 'Back' }   // e2.0.65: меню M4 «Веер»; hy — вычитать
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
    // Растворение при закрытии (e2.0.42) — анимация от МОМЕНТА КАСАНИЯ (t0 — время события), а не от следующего кадра: занятый кадр (ночь, ×4 — до 80 мс)
    // не задерживает уход шторки — к первому кадру после касания она уже наполовину прозрачна. Сдвиг вниз — CSS-переход (page.html, --sh-out).
    var fadeA = null;
    function fadeOut(t0) {
      if (fadeA) { fadeA.cancel(); fadeA = null; }
      if (!panel.animate || reduced() || html.getAttribute('data-sheet') === '0') return;
      var cs = getComputedStyle(html), ms = parseFloat(cs.getPropertyValue('--sh-fade')) || 60, ez = cs.getPropertyValue('--sh-fade-ease').trim() || 'cubic-bezier(0.25, 0.5, 0.5, 1)';
      fadeA = panel.animate([{ opacity: 1 }, { opacity: 0 }], { duration: ms, easing: ez, fill: 'forwards' });
      if (t0 && document.timeline && document.timeline.currentTime !== null) fadeA.startTime = Math.min(t0, document.timeline.currentTime);
      var a = fadeA; a.onfinish = function () { if (fadeA === a && !panelOn()) { a.cancel(); fadeA = null; } };
    }
    function setPanel(on, instant, t0, noFade) {
      if (instant) html.classList.add('no-anim');   // только проверки (__e2.panel(on, true)): без CSS-переходов
      on = !!on; if (on === panelOn()) return on;
      if (on) penFit();
      if (on && fadeA) { fadeA.cancel(); fadeA = null; }
      else if (!on && !instant && !noFade) fadeOut(t0);
      var k = ++settleT;
      body.classList.toggle('panel-open', on);
      if (!on) body.classList.remove('panel-settled');
      menu.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) {   // «живые» значки (бесконечные) включаются, когда шторка встала: на первом открытии они не должны отнимать кадры у самой шторки
        if (!thumbsSet) E2.Clock.after(450, fillThumbs);
        E2.Clock.after(700, function () { if (k === settleT && panelOn()) body.classList.add('panel-settled'); });
      }
      if (menuV) mOnPanel(on, k);
      return on;
    }
    // Закрытие — на касании (pointerdown), а не на click: click приходит только после отпускания пальца и ждёт занятый кадр (ночь, ×4 —
    // 180 мс). Шторка уходит сразу под пальцем; click этого же касания пропускается, чтобы она не открылась снова. Открытие — по click, как было.
    var closedOnDown = false;
    menu.addEventListener('pointerdown', function (e) {
      closedOnDown = false;
      if (e.button > 0 || !panelOn() || (show0 && show0.run)) return;
      setPanel(false, false, e.timeStamp); closedOnDown = true;
    });
    menu.addEventListener('click', function () {
      if (closedOnDown) { closedOnDown = false; return; }
      if (E2.Orig && E2.Orig.on()) { E2.Orig.close(); return; }   // открыт «Оригинал»: бирка = «Закрыть»
      if (show0 && show0.run) { show0.stop(); return; } setPanel(!panelOn());
    });
    scrim.addEventListener('click', function () { setPanel(false); });
    // ---------- ощущение шторки (e2.0.42): ?sheet=A|B|C (без параметра — A; 0 — прежняя e2.0.41), вид — page.html (--sh-*) ----------
    var sheetV = String(E2.query('sheet') || 'A').toUpperCase();
    html.setAttribute('data-sheet', /^[ABC0]$/.test(sheetV) ? sheetV : 'A');
    // ---------- меню e2.0.65: четыре цельных комплекта на выбор (отзыв Нарека 05.12 на e2.0.47) — ?menu=M1|M2|M3|M4; без параметра — прежнее меню ----------
    //   M1 «Лист» — компактная шторка снизу (iOS), фон отступает · M2 «Карточка» — растёт из кнопки и стоит над ней · M3 «Закладка» — лента справа,
    //   страница выезжает сбоку, сцена сдвигается · M4 «Веер» — главные кнопки раскрываются дугой вокруг кнопки, остальное — «Ещё».
    //   У всех: бумага без обводок, мягкие тени, «О здании» свёрнут (раскрывается кнопкой), открытие и закрытие — одна пружина, фон уходит и
    //   возвращается одинаково мягко (page.html, html[data-menu]); кнопка меню и стрелки — в стиле комплекта.
    var menuV = String(E2.query('menu') || '').toUpperCase();
    if (!/^M[1-4]$/.test(menuV)) menuV = '';
    // Смахнуть вниз пальцем (как шторку iOS): тянется за пальцем, когда список вверху (или палец на заголовке); вверх — с сопротивлением.
    // Отпустил: дальше четверти высоты или быстрый взмах (> 0,45 px/мс) — уезжает вниз со скоростью пальца, иначе пружиной на место.
    // Касания шторки до сцены не доходят (наклон и смена кадров слушают только #stage) — конфликта нет. На ПК — то же мышью за заголовок.
    var dragS = null, pScroll = panel.querySelector('.panel-scroll');
    function dragAt(y, ts) {   // ts — время события (event.timeStamp): скорость пальца без своих часов (G6)
      var d = y - dragS.y0, h = panel.offsetHeight || 1;
      d = d > 0 ? d : -Math.min(24, Math.sqrt(-d) * 2.4);   // вверх — резинка
      dragS.d = d;
      var now = ts; dragS.hist.push([now, y]); while (dragS.hist.length > 2 && now - dragS.hist[0][0] > 90) dragS.hist.shift();
      panel.style.transform = 'translate(-50%, ' + d.toFixed(1) + 'px)';
      scrim.style.opacity = String(E2.clamp(1 - Math.max(0, d) / h, 0, 1).toFixed(3));
    }
    function dragEnd() {
      var s = dragS; dragS = null; if (!s || !s.on) return;
      var a = s.hist[0], b = s.hist[s.hist.length - 1], v = b && a && b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) : 0, h = panel.offsetHeight || 1;
      panel.classList.remove('sh-drag'); body.classList.remove('sh-drag');
      var clear = function () { panel.style.transition = 'none'; panel.style.transform = ''; panel.style.opacity = ''; panel.style.visibility = ''; scrim.style.opacity = ''; scrim.style.transition = '';
        void panel.offsetWidth; panel.style.transition = ''; };
      if (s.d > h * 0.25 || v > 0.45) {      // уехать вниз: длительность — от скорости пальца (быстрый взмах — быстрее), 140–280 мс
        var rest = h + 90 - s.d, ms = Math.round(E2.clamp(rest / Math.max(v, 1.4), 140, 280));
        panel.style.transition = 'transform ' + ms + 'ms cubic-bezier(0.2, 0.6, 0.35, 1)'; panel.style.opacity = '1'; panel.style.visibility = 'visible';
        panel.style.transform = 'translate(-50%, ' + (h + 90) + 'px)';
        scrim.style.transition = 'opacity ' + ms + 'ms linear'; scrim.style.opacity = '0';
        setPanel(false, false, null, true);     // без растворения: уезжает целиком за пальцем
        E2.Clock.after(ms + 30, clear);
      } else {                               // назад на место — та же пружина, что у открытия
        panel.style.transition = 'transform 320ms ' + getComputedStyle(html).getPropertyValue('--sh-ease'); panel.style.transform = 'translate(-50%, 0)';
        scrim.style.transition = 'opacity 320ms ease-out'; scrim.style.opacity = '';
        E2.Clock.after(360, function () { if (!dragS) { panel.style.transition = ''; panel.style.transform = ''; scrim.style.transition = ''; } });
      }
    }
    function dragStart(x, y, ts) {
      if (!panelOn() || reduced() || (menuV && menuV !== 'M1')) return;   // смахнуть вниз — только у шторок снизу (прежняя и M1)
      var head = y - panel.getBoundingClientRect().top < 64;      // заголовок шторки — тянется всегда
      panel.__dragged = false;
      dragS = { x0: x, y0: y, d: 0, on: false, head: head, top: pScroll.scrollTop <= 0, hist: [[ts, y]] };
    }
    function dragMove(x, y, e) {
      if (!dragS) return false;
      var dx = x - dragS.x0, dy = y - dragS.y0;
      if (!dragS.on) {
        if (Math.abs(dy) < 8 && Math.abs(dx) < 8) return false;
        if (dy <= 0 || Math.abs(dx) > dy || !(dragS.head || (dragS.top && pScroll.scrollTop <= 0))) { dragS = null; return false; }   // вбок, вверх или список не вверху — это прокрутка
        dragS.on = true; dragS.y0 = y; panel.__dragged = true; panel.classList.add('sh-drag'); body.classList.add('sh-drag');
      }
      if (e && e.cancelable) e.preventDefault();
      dragAt(y, e ? e.timeStamp : dragS.hist[dragS.hist.length - 1][0] + 16); return true;
    }
    panel.addEventListener('touchstart', function (e) { if (e.touches.length === 1) dragStart(e.touches[0].clientX, e.touches[0].clientY, e.timeStamp); else dragS = null; }, { passive: true });
    panel.addEventListener('touchmove', function (e) { if (dragS && e.touches.length === 1) dragMove(e.touches[0].clientX, e.touches[0].clientY, e); }, { passive: false });
    panel.addEventListener('touchend', dragEnd); panel.addEventListener('touchcancel', dragEnd);
    panel.addEventListener('pointerdown', function (e) {      // мышь (ПК): только за заголовок
      if (e.pointerType !== 'mouse' || e.button > 0 || e.target.closest('button, a')) return;
      if (e.clientY - panel.getBoundingClientRect().top >= 64) return;
      dragStart(e.clientX, e.clientY, e.timeStamp);
      var mv = function (ev) { dragMove(ev.clientX, ev.clientY, ev); }, upf = function () { window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', upf); dragEnd(); };
      window.addEventListener('pointermove', mv); window.addEventListener('pointerup', upf);
    });
    // тап по кнопке после короткого протягивания не должен срабатывать
    panel.addEventListener('click', function (e) { if (panel.__dragged) { panel.__dragged = false; e.stopPropagation(); e.preventDefault(); } }, true);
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
      each('[data-i18n], #aboutText p, .pb-txt, #wxName', function (el) {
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
    // «Небо и воздух» (e2.0.42, как у e1.62): тучи — вкл/выкл (ночью туч не видно — кнопка гаснет и тучи уходят); ветер — по кругу тихо → ветрено → буря.
    // Под кнопками — название получившейся погоды. Названий e1.62 «Гроза», «Метель», «Косой дождь», «Туман» и т. п. нет: молний, тумана и косого
    // от ветра дождя в e2 нет — название не обещает того, чего на картинке не будет.
    var wnd = fx.filter(function (e) { return e.name === 'wind'; })[0], windIdx = 0;
    var skyBtn = document.querySelector('[data-sky=cloudy]'), windBtn = $('windBtn');
    if (!wx || !wx.cloud) skyBtn.style.display = 'none';
    var windAny = !!wnd && cfg.frames.some(function (f) { return f.effects && f.effects.wind && f.effects.wind.on; });
    if (!windAny) windBtn.style.display = 'none';
    if ((!wx || !wx.cloud) && !windAny) $('pnSky').hidden = true;
    function wxLabel() {
      var k = wx && wx.state ? wx.state.kind : 'none', c = !!(wx && wx.state && wx.state.cloudyOn);
      if (wx && wx.state && wx.state.rainbowA > 0.003 && k === 'none') return 'rainbow';
      if (k === 'rain') return 'rain'; if (k === 'snow') return 'snow'; if (c) return 'overcast';
      return ['clear', 'breezy', 'gale'][windIdx];
    }
    var wxNameNow = '';
    function showWxName() { var n = inside ? tx('insideNA') : tx('wxN_' + wxLabel()); if (n !== wxNameNow) { wxNameNow = n; $('wxName').textContent = n; } }
    // интерьер (kind: interior, e2.0.48): внутри нет ни осадков, ни туч, ни ветра — кнопки погоды гаснут, как «Тучи» ночью, под ними «Внутри погоды нет».
    // Выбранная погода не сбрасывается: она идёт снаружи (окна тусклее) и вернётся на следующем кадре. ?break=inside-menu — кнопки остаются живыми.
    var inside = false;
    function insideNow(fr) {
      var f = cfg.frames[fr], v = !!f && f.kind === 'interior' && !E2.brk('inside-menu');
      if (v === inside) return; inside = v;
      html.setAttribute('data-inside', v ? '1' : '0');
      each('[data-wx], [data-wxoff]', function (b) { b.disabled = v; b.title = v ? tx('insideNA') : ''; });
      windBtn.disabled = v; windBtn.title = v ? tx('insideNA') : '';
      lastNightBtn = null; skyNight();
      showWxName();
    }
    function markSky() {
      var c = !!(wx && wx.state && wx.state.cloudyOn);
      skyBtn.classList.toggle('on', c); skyBtn.setAttribute('aria-pressed', c ? 'true' : 'false');
      windBtn.setAttribute('data-wind', String(windIdx)); windBtn.classList.toggle('on', windIdx > 0); windBtn.setAttribute('aria-pressed', windIdx > 0 ? 'true' : 'false');
      showWxName();
    }
    function setCloud(on) { if (!wx || !wx.cloud) return false; if (on && tod && tod.state && tod.state.name === 'night') return false; wx.cloud(on); markSky(); return true; }
    function setWind(i) { if (!wnd || !wnd.setLevel || !wnd.setLevel(i)) return false; windIdx = i; markSky(); return true; }
    skyBtn.addEventListener('click', function () { setCloud(!(wx && wx.state.cloudyOn)); });
    windBtn.addEventListener('click', function () { setWind((windIdx + 1) % 3); });
    var lastNightBtn = null;
    function skyNight() {     // ночью тучи не видны (e1.62): кнопка гаснет, включённые тучи уходят
      var nt = !!(tod && tod.state && tod.state.name === 'night');
      if (nt === lastNightBtn) return; lastNightBtn = nt;
      skyBtn.disabled = nt || inside; skyBtn.title = inside ? tx('insideNA') : (nt ? tx('nightNA') : '');
      if (nt && wx && wx.state && wx.state.cloudyOn) { wx.cloud(false); markSky(); }
    }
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
      wordNow = ''; wxNameNow = ''; showWxName(); lastNightBtn = null; skyNight();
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
      insideNow(fr); skyNight(); showWxName();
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
    // ---------- меню M1–M4 (e2.0.65): те же пункты и обработчики — узлы только переставляются (id сохраняются: гейты G7/G12 жмут те же кнопки) ----------
    var aboutSec = null, fanEl = null, mT = 0;
    function aboutOpen(on) {
      if (!aboutSec) return;
      aboutSec.classList.toggle('open', on); $('aboutTgl').setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) {     // раскрылся — довести его в видимую часть списка (список прокручивается, если шторка упёрлась в верх экрана)
        var sc = aboutSec.closest('.panel-scroll');
        E2.Clock.after(460, function () { if (sc && aboutSec.classList.contains('open')) sc.scrollTo({ top: sc.scrollHeight, behavior: reduced() ? 'auto' : 'smooth' }); });
      }
    }
    function fanLayout() {      // M4: места кнопок веера — две дуги над кнопкой меню (внутренняя — время суток, внешняя — погода, шоу, «Оригинал», «Ещё»)
      if (!fanEl) return;
      var W = window.innerWidth, mb = menu.getBoundingClientRect(), cx = mb.left + mb.width / 2, cy = mb.top + mb.height / 2;
      var vis = function (b) { return b && !b.closest('[hidden]') && b.style.display !== 'none'; };
      var inner = Array.prototype.filter.call(fanEl.querySelectorAll('#pnTod .chip'), vis);
      var outer = Array.prototype.filter.call(fanEl.querySelectorAll(':scope > .chip, :scope > section > .p-tag'), vis);
      var ro = Math.min(180, (W / 2 - 34) / Math.cos(20 * Math.PI / 180)), ri = ro * 0.55;
      function put(list, r, a0, a1, d0) {
        list.forEach(function (b, i) {
          var a = (list.length < 2 ? 90 : a0 + (a1 - a0) * i / (list.length - 1)) * Math.PI / 180;
          var x = E2.clamp(cx + r * Math.cos(a), 34, W - 34), y = cy - r * Math.sin(a);
          b.style.setProperty('--fx', x.toFixed(1) + 'px'); b.style.setProperty('--fy', y.toFixed(1) + 'px'); b.style.setProperty('--d', (d0 + i * 22) + 'ms');
        });
      }
      put(inner, ri, 146, 34, 0); put(outer, ro, 162, 18, 50);
      panel.style.setProperty('--cx', cx.toFixed(1) + 'px'); panel.style.setProperty('--cy', cy.toFixed(1) + 'px'); panel.style.setProperty('--fr', (ro + 64).toFixed(0) + 'px');
    }
    function mOnPanel(on, k) {
      if (on) { fanLayout(); return; }
      E2.Clock.after(620, function () {      // закрылась и улеглась: в следующий раз — снова свёрнутый блок «О здании» и веер (не «Ещё»)
        if (k !== settleT || panelOn()) return;
        if (aboutSec) { aboutSec.classList.remove('open'); $('aboutTgl').setAttribute('aria-expanded', 'false'); }
        panel.classList.remove('more');
      });
    }
    function layoutM() {
      html.setAttribute('data-menu', menuV);
      function box(cls, kids) { var d = document.createElement('div'); d.className = cls; kids.forEach(function (x) { if (x) d.appendChild(x); }); return d; }
      // кнопки: стрелки — простой карандашный шеврон; меню — значок комплекта + слово (значок без слова не читается, lessons §10), открыто — × «Закрыть»
      var ARW = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.6 5.4 Q11 9 8 12 Q11 15 14.6 18.6" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
      each('[data-go]', function (b) { b.innerHTML = ARW; });
      var G = '<g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">';
      var IC = {
        M1: '<svg class="pb-ic ic-menu" viewBox="0 0 24 24">' + G + '<path d="M3.5 8h17M3.5 16h17" stroke-width="2"/><circle class="mk" cx="9" cy="8" r="2.9" stroke-width="1.9"/><circle class="mk" cx="15.5" cy="16" r="2.9" stroke-width="1.9"/></g></svg>',
        M2: '<svg class="pb-ic ic-menu" viewBox="0 0 24 24"><g stroke="currentColor" stroke-width="1.5"><rect x="3.6" y="3.6" width="7" height="7" rx="2.3" fill="#f2c45e"/><rect x="13.4" y="3.6" width="7" height="7" rx="2.3" fill="#9fc3dd"/>' +
          '<rect x="3.6" y="13.4" width="7" height="7" rx="2.3" fill="#e8a593"/><rect x="13.4" y="13.4" width="7" height="7" rx="2.3" fill="#abc99c"/></g></svg>',
        M3: '<svg class="pb-ic ic-menu" viewBox="0 0 24 24">' + G + '<path d="M12 7 Q7.6 4.9 3.4 5.9 V18 Q7.6 17 12 19.1 Q16.4 17 20.6 18 V5.9 Q16.4 4.9 12 7Z M12 7 V19.1" stroke-width="1.8"/></g></svg>',
        M4: '<svg class="pb-ic ic-menu" viewBox="0 0 24 24"><g stroke="currentColor" stroke-width="1.3"><circle cx="3.9" cy="16.5" r="2.2" fill="#f2c45e"/><circle cx="6.3" cy="9.7" r="2.2" fill="#ef9a5a"/><circle cx="12" cy="6.4" r="2.2" fill="#8f9fc6"/>' +
          '<circle cx="17.7" cy="9.7" r="2.2" fill="#9fc3dd"/><circle cx="20.1" cy="16.5" r="2.2" fill="#abc99c"/><circle cx="12" cy="16.5" r="3" fill="currentColor"/></g></svg>'
      };
      var X = '<svg class="pb-ic ic-x" viewBox="0 0 24 24">' + G + '<path d="M7 7 Q12 12 17 17 M17 7 Q12 12 7 17" stroke-width="2.3"/></g></svg>';
      var STOP = '<svg class="pb-ic ic-stop" viewBox="0 0 24 24">' + G + '<rect x="6.5" y="6.5" width="11" height="11" rx="2.6" fill="currentColor" fill-opacity=".18" stroke-width="2.1"/></g></svg>';
      var RIB = menuV === 'M3' ? '<svg class="m-rib" viewBox="0 0 52 100" preserveAspectRatio="none" aria-hidden="true"><path d="M1 0 L26 11 L51 0 V100 H1Z"/></svg>' : '';
      menu.innerHTML = '<span class="m-btn" aria-hidden="true">' + RIB + IC[menuV] + X + STOP + '<span class="pb-txt"></span></span>';
      // пункты: время суток · погода · шоу / «Оригинал» / надпись · кадры · язык и размер · экран и открытка · «О здании» (свёрнут)
      var sc = pScroll, secTod = $('pnTod').closest('section'), secWx = $('pnWx').closest('section'), secSky = $('pnSky');
      var secFrames = thumbsEl.closest('section'), secActs = $('pnActs'), secSize = $('sizeSeg').closest('section'), secLang = $('langSeg').closest('section');
      aboutSec = sc.querySelector('.p-about');
      var tg = document.createElement('button'); tg.type = 'button'; tg.id = 'aboutTgl'; tg.className = 'm-about-tg'; tg.setAttribute('aria-expanded', 'false'); tg.setAttribute('aria-controls', 'aboutBody');
      tg.innerHTML = '<span data-i18n="about"></span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10 Q9.5 12.5 12 15 Q14.5 12.5 17 10"/></svg>';
      var bd = box('m-about-body', [box('m-about-in', [$('aboutText'), $('pHist'), $('homeLink').closest('section')])]); bd.id = 'aboutBody';
      aboutSec.querySelector('h3').hidden = true; aboutSec.insertBefore(tg, aboutSec.firstChild); aboutSec.appendChild(bd);
      tg.addEventListener('click', function () { aboutOpen(!aboutSec.classList.contains('open')); });
      var tools = box('m-tools', [secLang, secSize]), tools2 = box('m-tools m-tools2', [$('pnTilt'), secActs]);
      if (menuV !== 'M4') {
        [secTod, box('m-wx', [secWx, secSky, $('wxName')]), box('m-acts', [$('pnShow'), $('pnOrig'), $('pSale')]), secFrames, tools, tools2, aboutSec].forEach(function (r) { sc.appendChild(r); });
      } else {
        // M4: веер — время суток, дождь, снег, «Ожить», «Оригинал», «Ещё»; карточка «Ещё» — остальное (сухо, тучи, ветер, надпись, кадры, язык, размер, экран, открытка, о здании)
        var moreB = document.createElement('button'); moreB.type = 'button'; moreB.className = 'chip m4-more-btn'; moreB.id = 'm4More';
        moreB.innerHTML = '<svg viewBox="0 0 32 32" aria-hidden="true"><g fill="currentColor" stroke="none"><circle cx="9" cy="16" r="2.3"/><circle cx="16" cy="16" r="2.3"/><circle cx="23" cy="16" r="2.3"/></g></svg><span data-i18n="more"></span>';
        fanEl = box('m4-fan', [secTod, document.querySelector('[data-wx=rain]'), document.querySelector('[data-wx=snow]'), $('pnShow'), $('pnOrig'), moreB]); fanEl.id = 'm4Fan';
        var backB = document.createElement('button'); backB.type = 'button'; backB.className = 'm4-back'; backB.id = 'm4Back';
        backB.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.6 5.4 Q11 9 8 12 Q11 15 14.6 18.6"/></svg><span data-i18n="back"></span>';
        [box('m-wx', [secWx, secSky, $('wxName')]), box('m-acts', [$('pSale')]), secFrames, tools, tools2, aboutSec].forEach(function (r) { sc.appendChild(r); });
        var card = panel.querySelector('.panel-card');
        card.appendChild(fanEl); card.appendChild(box('m4-card', [backB, sc]));
        moreB.addEventListener('click', function () { panel.classList.add('more'); });
        backB.addEventListener('click', function () { panel.classList.remove('more'); });
        fanLayout();
        window.addEventListener('resize', function () { if (!panelOn()) fanLayout(); });
      }
      var ts = $('pnTilt');
      if (ts) {      // «Наклон» — одна кнопка-переключатель со значком (слова «Выкл/Вкл» на hy длинные и съедали ряд); жмёт прежние кнопки — тот же датчик и то же окно iPhone
        var tb = document.createElement('button'); tb.type = 'button'; tb.className = 'chip chip-act act-pair m-tilt'; tb.id = 'mTilt'; tb.setAttribute('aria-pressed', 'false');
        tb.innerHTML = '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="10.5" y="5" width="11" height="20" rx="2.6" transform="rotate(-14 16 15)"/><path d="M6.5 25.5 Q16 29.5 25.5 25.5"/></svg><span data-i18n="tilt"></span>';
        tb.addEventListener('click', function () { var on = !!ts.querySelector('[data-tilt=on].on'); ts.querySelector('[data-tilt=' + (on ? 'off' : 'on') + ']').click(); });
        new MutationObserver(function () { var on = !!ts.querySelector('[data-tilt=on].on'); tb.classList.toggle('on', on); tb.setAttribute('aria-pressed', on ? 'true' : 'false'); })
          .observe(ts, { subtree: true, attributes: true, attributeFilter: ['class'] });
        ts.hidden = true; secActs.insertBefore(box('act', [tb]), secActs.firstChild);
      }
      each('.panel-scroll > *', function (el, i) { el.style.setProperty('--n', Math.min(i, 10)); });
    }
    if (menuV) layoutM();
    applyLang();
    E2.Clock.after(100, tick);
    window.__e2 = {
      version: cfg.engine.version,
      advance: function (ms, step) { return E2.Clock.advance(ms, step); },   // только ?vt=1
      now: function () { return E2.Clock.now(); }, redraw: function () { return E2.Clock.redraw(); },
      setWx: setWx, setTod: setTod, setCloud: setCloud, setWind: setWind, panel: function (on, instant) { return setPanel(on, instant); },   // проверки: открыть/закрыть меню (instant — без CSS-переходов)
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
