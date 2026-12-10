// core/ui.js — интерфейс страницы: кнопка-значок «Меню» справа внизу, световые края по бокам вместо стрелок, МЕНЮ «Камера» (e2.0.66; v2 — e2.0.67),
// ПЛАШКА с названием и подписью кадра и доступ для проверок window.__e2. Точки, надписи и открытка — эффекты fx/hotspots.js, fx/inscriptions.js, fx/postcard.js.
// В меню: время суток, погода, кадры («Ожить», «Оригинал», «Оставить надпись»), вид (наклон, во весь экран, открытка, язык, размер текста),
// «О здании» (значок «i»: текст, история, на главную). Шоу — пункт меню: нажал → меню уходит → показ.
// Меню «Камера» (решения Нарека 07.12; дизайн-система — docs/ANIMATION.md, раздел «Меню»; вид — page.html): ТОЛЬКО ЗНАЧКИ — при касании над значком
// на ~1 с всплывает короткая подпись (#mfTip, hy/ru/en). Панель рождается из правого края на высоте кнопки, как камера iPhone 16 от боковой кнопки:
// бумага (#menuSkin) выстреливает вверх-влево короткой упругой пружиной с маленьким перелётом; закрытие — тот же путь обратно, быстро и мягко.
// Смахнуть вправо — закрыть. Стрелки кадров гаснут через 3 с без касаний; свайп по рисунку влево/вправо листает кадры.
// Бюджет (docs/STANOK.md §5.4, G12): первая строка видна и нажимается ≤ 300 мс при ×4, закрытие ≤ 60 % открытия + 50 мс. Во время шоу «Меню» = «Стоп».
// Плашка (§5.5): один раз за заход 2,4 с, потом бирка; тап по бирке — снова. Красные случаи: ?break=tod, ?break=bar-cover, ?break=plate-cover,
// ?break=panel-slow — панель открывается 1,2 с (G12).
// Значки интерфейса — один набор E2.ICON (тонкая линия 1,5 на сетке 24, без заливок; стиль точек «Луч»): страница ставит <i data-ic="имя">,
// UI.init заменяет их на SVG; эффекты (надпись, открытка) берут значки отсюда же.
E2.ICON = (function () {
  var P = {
    'menu': '<path d="M3.5 8h17M3.5 16h17"/><circle class="mk" cx="9" cy="8" r="2.7"/><circle class="mk" cx="15.5" cy="16" r="2.7"/>',
    'x': '<path d="M7 7l10 10M17 7 7 17"/>',
    'stop': '<rect x="6.5" y="6.5" width="11" height="11" rx="2.4"/>',
    'chev-l': '<path d="M14.5 5.5 8 12l6.5 6.5"/>',
    'chev-r': '<path d="M9.5 5.5 16 12l-6.5 6.5"/>',
    'chev-d': '<path d="M6.5 9.5 12 15l5.5-5.5"/>',
    'arr-l': '<path d="M19.5 12H4.8M9.6 7.2 4.8 12l4.8 4.8"/>',   // e2.0.94 ?nav=2a: тонкая стрелка тушью (длинное древко, короткий наконечник)
    'arr-r': '<path d="M4.5 12h14.7M14.4 7.2l4.8 4.8-4.8 4.8"/>',
    'day': '<circle cx="12" cy="12" r="4"/><path d="M12 2.8v2.1M12 19.1v2.1M2.8 12h2.1M19.1 12h2.1M5.5 5.5 7 7M17 17l1.5 1.5M5.5 18.5 7 17M17 7l1.5-1.5"/>',
    'sunset': '<path d="M7 16.5a5 5 0 0 1 10 0M3 16.5h18M7.5 20h9M12 7v2.4M5.4 10.1l1.6 1.4M18.6 10.1 17 11.5"/>',
    'night': '<path d="M18.6 14.6A7.4 7.4 0 1 1 9.4 5.4a6 6 0 0 0 9.2 9.2z"/><path d="M17.5 3.6v2.8M16.1 5h2.8"/>',
    'dry': '<path d="M12 4.6c2.9 3.4 4.7 6 4.7 8.6a4.7 4.7 0 0 1-9.4 0c0-2.6 1.8-5.2 4.7-8.6z"/><path d="M4.8 19.2 19.2 4.8"/>',
    'rain': '<path d="M7.2 14.5h9.6a3.5 3.5 0 0 0 .4-7A5.1 5.1 0 0 0 7.5 7 3.75 3.75 0 0 0 7.2 14.5z"/><path d="M9 17.5 8 20.2M12.6 17.5l-1 2.7M16.2 17.5l-1 2.7"/>',
    'snow': '<g><path d="M12 3.5v17M10.2 5.1 12 6.7l1.8-1.6M10.2 18.9 12 17.3l1.8 1.6"/></g><g transform="rotate(60 12 12)"><path d="M12 3.5v17M10.2 5.1 12 6.7l1.8-1.6M10.2 18.9 12 17.3l1.8 1.6"/></g><g transform="rotate(-60 12 12)"><path d="M12 3.5v17M10.2 5.1 12 6.7l1.8-1.6M10.2 18.9 12 17.3l1.8 1.6"/></g>',
    'clouds': '<path d="M5.8 19h9.4a3.4 3.4 0 0 0 .35-6.8A4.7 4.7 0 0 0 6.4 12.4 3.3 3.3 0 0 0 5.8 19z"/><path d="M11.6 8.3a4.2 4.2 0 0 1 7.7 1.8 2.9 2.9 0 0 1-.6 5.6"/>',
    'wind': '<path d="M3.5 9h10.8a2.5 2.5 0 1 0-2.5-2.5M3.5 13h14.3a2.7 2.7 0 1 1-2.7 2.7M3.5 17h6.5"/>',
    'life': '<circle cx="11.5" cy="12.5" r="8"/><path d="M9.7 9.1v6.8l5.5-3.4z"/><path d="M19.6 2.8v2.6M18.3 4.1h2.6"/>',   // «Ожить»: пуск (треугольник в круге) + искра
    'orig': '<path d="M4.2 8.4h3l1.6-2.3h6.4l1.6 2.3h3a1 1 0 0 1 1 1v8.7a1 1 0 0 1-1 1H4.2a1 1 0 0 1-1-1V9.4a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.4" r="3.3"/>',   // «Оригинал»: фотоаппарат — настоящее фото
    'pen': '<path d="M5 19.2l3.6-.9L18.4 8.5a2 2 0 0 0-2.9-2.9L5.7 15.4z"/><path d="M14 7.1l2.9 2.9M12.8 19.5h6.4"/>',
    'tilt': '<rect x="9" y="5" width="6" height="14" rx="1.6"/><path d="M5.6 9.2a6.8 6.8 0 0 0 0 5.6M4.2 13.3l1.4 1.5 1.5-1.2M18.4 14.8a6.8 6.8 0 0 0 0-5.6M19.8 10.7l-1.4-1.5-1.5 1.2"/>',   // «Наклон»: телефон и стрелки поворота
    'full': '<path d="M4.5 9V4.5H9M15 4.5h4.5V9M19.5 15v4.5H15M9 19.5H4.5V15"/>',
    'card': '<rect x="3" y="5.5" width="18" height="13" rx="1.6"/><path d="M12 8.2v7.6"/><rect x="15" y="7.8" width="3.6" height="4" rx=".5"/><path d="M14.4 14.4h4.6M14.4 16.4h3.2M5.8 9.4l1.2-.6 1.2.6 1.2-.6 1.2.6M5.8 12.2h4.4M5.8 14.6h3.2"/>',   // «Открытка»: оборот — марка, адрес, строки
    'info': '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.4"/><circle class="dot" cx="12" cy="7.9" r="1.05"/>',
    'book': '<path d="M12 6.6C10 5.2 7.2 4.8 4 5.4v12.4c3.2-.6 6-.2 8 1.2 2-1.4 4.8-1.8 8-1.2V5.4c-3.2-.6-6-.2-8 1.2zM12 6.6V19"/>',
    'swipe': '<path d="M9.2 20.4 5.6 15.6a1.5 1.5 0 0 1 2.3-1.9l1.6 1.8V7.2a1.55 1.55 0 0 1 3.1 0v5.2l4.4.9a2 2 0 0 1 1.6 2.2l-.6 4.9"/><path d="M3.5 5h6M3.5 5l2-2M3.5 5l2 2M20.5 5h-5.2"/>',   // e2.0.91 подсказка «смахните» (?nav=3): палец и стрелка влево
    'home': '<path d="M4.5 11.4 12 5l7.5 6.4M6.6 9.8V19h4.1v-4.8h2.6V19h4.1V9.8"/>'
  };
  return function (name, cls) {
    return '<svg class="ic' + (cls ? ' ' + cls : '') + '" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + (P[name] || '') + '</svg>';
  };
})();
E2.UI = {
  init: function (cfg, fx) {
    // ---------- язык подписей ----------
    var TX = {
      day: { hy: 'Ցերեկ', ru: 'День', en: 'Day' }, sunset: { hy: 'Մայրամուտ', ru: 'Закат', en: 'Sunset' }, night: { hy: 'Գիշեր', ru: 'Ночь', en: 'Night' },
      snow: { hy: 'Ձյուն', ru: 'Снег', en: 'Snow' }, rain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' }, show: { hy: 'Չկա, բայց կա', ru: 'Չկա, բայց կա', en: 'Չկա, բայց կա' },   // e2.0.80 (Нарек 08.12 14:37): показ «до и после» называется девизом музея — по-армянски на всех языках; слово «шоу» нигде не пишется
      menu: { hy: 'Ընտրացանկ', ru: 'Меню', en: 'Menu' }, stop: { hy: 'Կանգնեցնել', ru: 'Остановить', en: 'Stop' },
      prev: { hy: 'Նախորդ կադր', ru: 'Предыдущий кадр', en: 'Previous frame' }, next: { hy: 'Հաջորդ կադր', ru: 'Следующий кадр', en: 'Next frame' },
      wMenu: { hy: 'Մենյու', ru: 'Меню', en: 'Menu' }, wStop: { hy: 'Կանգ', ru: 'Стоп', en: 'Stop' }, wClose: { hy: 'Փակել', ru: 'Закрыть', en: 'Close' },
      tod: { hy: 'Օրվա ժամը', ru: 'Время суток', en: 'Time of day' }, oneOf: { hy: 'մեկը', ru: 'одно из', en: 'pick one' },
      precip: { hy: 'Տեղումներ', ru: 'Осадки', en: 'Precipitation' }, precipNone: { hy: 'Չոր', ru: 'Сухо', en: 'Dry' },
      wxRain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' }, wxSnow: { hy: 'Ձյուն', ru: 'Снег', en: 'Snow' },
      frames: { hy: 'Կադրեր', ru: 'Кадры', en: 'Views' }, fullscreen: { hy: 'Ամբողջ էկրան', ru: 'Во весь экран', en: 'Full screen' },
      textSize: { hy: 'Տառերի չափը', ru: 'Размер текста', en: 'Text size' }, sizeLarge: { hy: 'Մեծ', ru: 'Большой', en: 'Large' }, sizeNormal: { hy: 'Դասական', ru: 'Классический', en: 'Classic' },
      language: { hy: 'Լեզու', ru: 'Язык', en: 'Language' }, about: { hy: 'Շենքի մասին', ru: 'О здании', en: 'About' },
      cardFront: { hy: 'Երես', ru: 'Лицо', en: 'Front' }, cardBackSide: { hy: 'Հետնակողմ', ru: 'Оборот', en: 'Back' },   // подписи при касании над превью открытки (e2.0.75); hy — вычитать
      history: { hy: 'Շենքի պատմությունը ›', ru: 'История здания ›', en: 'Building history ›' }, home: { hy: 'Գլխավոր էջ', ru: 'На главную', en: 'Home' },
      exit: { hy: 'Դուրս գալ', ru: 'Выйти', en: 'Exit' },
      photo: { hy: 'Տեսնել բնօրինակը', ru: 'Посмотреть оригинал', en: 'See the original' }, noPhoto: { hy: 'Լուսանկար չկա', ru: 'Фото нет', en: 'No photo' },   // e2.0.90: значок — фото ↔ рисунок ползунком на сцене (fx/original.js), слово — подписью при касании; кадр без снимка — «Фото нет»; e2.0.91 (Нарек 09.12 21:04): «Посмотреть оригинал»; hy — вычитать
      tilt: { hy: 'Թեքում', ru: 'Наклон', en: 'Tilt' }, tiltOff: { hy: 'Անջատված', ru: 'Выкл', en: 'Off' }, tiltOn: { hy: 'Միացված', ru: 'Вкл', en: 'On' },   // e2.0.23; hy — вычитать
      // «Небо и воздух» (e2.0.42) — слова живого e1.62/e1.65 (engine/config.json UI_I18N) без перемен
      skyAir: { hy: 'Երկինք և օդ', ru: 'Небо и воздух', en: 'Sky and air' }, together: { hy: 'կարելի է միասին', ru: 'можно вместе', en: 'combine' },
      wxCloudy: { hy: 'Ամպեր', ru: 'Тучи', en: 'Clouds' }, wind: { hy: 'Քամի', ru: 'Ветер', en: 'Wind' },
      nightNA: { hy: 'Գիշերը ամպերը չեն երևում', ru: 'Ночью туч не видно', en: 'Clouds are not visible at night' },
      insideNA: { hy: 'Ներսում եղանակ չկա', ru: 'Внутри погоды нет', en: 'No weather indoors' },     // e2.0.48: кадр-интерьер; hy — вычитать
      wxN_clear: { hy: 'Պարզ', ru: 'Ясно', en: 'Clear' }, wxN_breezy: { hy: 'Քամոտ', ru: 'Ветрено', en: 'Breezy' }, wxN_gale: { hy: 'Փոթորիկ', ru: 'Буря', en: 'Gale' },
      wxN_overcast: { hy: 'Ամպամած', ru: 'Пасмурно', en: 'Overcast' }, wxN_rain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' },
      wxN_snow: { hy: 'Ձյուն է գալիս', ru: 'Снегопад', en: 'Snowfall' }, wxN_rainbow: { hy: 'Ծիածան', ru: 'Радуга', en: 'Rainbow' },
      langHy: { hy: 'Հայերեն', ru: 'Армянский', en: 'Armenian' }, langRu: { hy: 'Ռուսերեն', ru: 'Русский', en: 'Russian' }, langEn: { hy: 'Անգլերեն', ru: 'Английский', en: 'English' },
      historyShort: { hy: 'Պատմությունը', ru: 'История здания', en: 'History' },   // e2.0.67: подписи при касании (меню без слов); hy — вычитать
      // e2.0.68: заголовки групп меню «Стекло»; hy — вычитать
      weather: { hy: 'Եղանակ', ru: 'Погода', en: 'Weather' }, view: { hy: 'Տեսք', ru: 'Вид', en: 'View' }, langText: { hy: 'Լեզու և տառեր', ru: 'Язык и текст', en: 'Language and text' }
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
    // ---------- значки: один набор E2.ICON на всё меню и нижний ряд (страница ставит <i data-ic>, здесь — SVG) ----------
    each('[data-ic]', function (el) { el.outerHTML = E2.ICON(el.getAttribute('data-ic'), el.className); });
    // ---------- открытка: кнопку создаёт эффект postcard — она переезжает в меню, в ряд «Вид» ----------
    var cardBtn = $('cardBtn');
    if (cardBtn) {
      var lbl = cardBtn.textContent;
      cardBtn.className = 'mf-b tile'; cardBtn.setAttribute('aria-haspopup', 'dialog');
      cardBtn.setAttribute('data-tip', '@'); cardBtn.innerHTML = E2.ICON('card') + '<span class="tip-src"></span>'; cardBtn.querySelector('span').textContent = lbl;   // слово — только для подписи при касании
      $('pnCard').appendChild(cardBtn);
    }
    if (E2.brk('panel-slow')) panel.style.transition = 'opacity 1200ms linear, transform 1200ms linear';   // красный случай G12: непрозрачность панели — 1,2 с
    function panelOn() { return body.classList.contains('panel-open'); }
    // ряды меню проявляются следом за бумагой — от кнопки вверх: --r = номер ряда снизу (page.html, mfRow)
    function rowsIdx() {
      var rows = Array.prototype.filter.call(panel.querySelectorAll('.panel-scroll > .mf-row'), function (r) { return !r.hidden; });
      rows.forEach(function (r, i) { r.style.setProperty('--r', rows.length - 1 - i); r.style.setProperty('--rt', i); });   // --rt — номер сверху («Стекло»: свет сверху вниз)
    }
    // выбранное в дорожке «одно из» — общая плашка (.seg-ind) переезжает пружиной к нажатой кнопке (transform, page.html): --n кнопок, --k выбранная
    function segSync() {
      each('#panel .seg', function (s) {
        var bs = Array.prototype.filter.call(s.querySelectorAll('button'), function (b) { return !b.hidden && b.style.display !== 'none'; }), k = -1;
        bs.forEach(function (b, i) { if (b.classList.contains('on')) k = i; });
        if (s.style.getPropertyValue('--n') !== String(bs.length)) s.style.setProperty('--n', String(bs.length));
        s.classList.toggle('none', k < 0);
        if (k >= 0 && s.style.getPropertyValue('--k') !== String(k)) s.style.setProperty('--k', String(k));
      });
    }
    each('#panel .seg', function (s) { s.addEventListener('click', function () { segSync(); }); });   // после обработчика кнопки (всплытие) — плашка едет сразу, не через тик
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
    // лента миниатюр листается пальцем (e2.0.69): выбранный кадр подводится в середину ленты — при открытии меню сразу, при смене кадра плавно
    function thumbVis(smooth) {
      var t = thumbsEl.children[lastFr < 0 ? 0 : lastFr]; if (!t || !thumbsEl.clientWidth) return;
      var x = Math.max(0, t.offsetLeft - (thumbsEl.clientWidth - t.offsetWidth) / 2);
      if (Math.abs(thumbsEl.scrollLeft - x) < 2) return;
      if (smooth && !reduced()) thumbsEl.scrollTo({ left: x, behavior: 'smooth' }); else thumbsEl.scrollLeft = x;
    }
    var settleT = 0;
    // Растворение содержимого при закрытии — анимация от МОМЕНТА КАСАНИЯ (t0 — время события), а не от следующего кадра: занятый кадр (ночь, ×4 —
    // до 80 мс) не задерживает уход. Бумага (#menuSkin) в это время втекает обратно в край — CSS-переход clip-path (page.html, --mf-out).
    var fadeA = null;
    function fadeOut(t0) {
      if (fadeA) { fadeA.cancel(); fadeA = null; }
      if (!panel.animate || reduced()) return;
      var cs = getComputedStyle(html), ms = parseFloat(cs.getPropertyValue('--mf-fade')) || 100;
      fadeA = panel.animate([{ opacity: 1 }, { opacity: 0 }], { duration: ms, easing: 'cubic-bezier(0.4, 0, 0.6, 1)', fill: 'forwards' });
      if (t0 && document.timeline && document.timeline.currentTime !== null) fadeA.startTime = Math.min(t0, document.timeline.currentTime);
      var a = fadeA; a.onfinish = function () { if (fadeA === a && !panelOn()) { a.cancel(); fadeA = null; } };
    }
    function setPanel(on, instant, t0, noFade) {
      if (instant) html.classList.add('no-anim');   // только проверки (__e2.panel(on, true)): без CSS-переходов
      on = !!on; if (on === panelOn()) return on;
      if (on) { body.classList.remove('panel-warm'); segSync(); }   // прогрев не должен остаться поверх открытого меню
      if (on && fadeA) { fadeA.cancel(); fadeA = null; }
      else if (!on && !instant && !noFade) fadeOut(t0);
      var k = ++settleT;
      body.classList.toggle('panel-open', on);
      if (!on) tipHide();
      panel.inert = !on; panel.setAttribute('aria-hidden', on ? 'false' : 'true');   // закрытое меню нарисовано прозрачным — его не нажать и не выбрать с клавиатуры
      menu.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) { if (!thumbsSet) E2.Clock.after(450, fillThumbs); thumbVis(false); }
      else E2.Clock.after(620, function () {      // закрылось и улеглось: в следующий раз «О здании» снова свёрнут
        if (k !== settleT || panelOn()) return;
        aboutOpen(false); var sc = panel.querySelector('.panel-scroll'); if (sc) sc.scrollTop = 0;
      });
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
    // ---------- смахнуть вправо — закрыть (панель уходит в тот край, из которого родилась) ----------
    // Тянется за пальцем вместе с бумагой и тенью (#menuWrap); вверх-вниз — это прокрутка списка, не жест. Отпустил: дальше трети ширины или быстрый
    // взмах (> 0,45 px/мс) — уезжает вправо со скоростью пальца, иначе пружиной на место. Касания меню до сцены не доходят — конфликта с наклоном нет.
    var wrap = $('menuWrap'), dragS = null;
    function dragEnd() {
      var s = dragS; dragS = null; if (!s || !s.on) return;
      var a = s.hist[0], b = s.hist[s.hist.length - 1], v = b && a && b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) : 0, w = wrap.offsetWidth || 1;
      body.classList.remove('mf-drag');
      var clear = function () { wrap.style.transition = 'none'; wrap.style.transform = ''; scrim.style.opacity = ''; scrim.style.transition = ''; void wrap.offsetWidth; wrap.style.transition = ''; };
      if (s.d > w * 0.33 || v > 0.45) {
        var rest = w + 24 - s.d, ms = Math.round(E2.clamp(rest / Math.max(v, 1.4), 140, 280));
        wrap.style.transition = 'transform ' + ms + 'ms cubic-bezier(0.2, 0.6, 0.35, 1)'; wrap.style.transform = 'translateX(' + (w + 24) + 'px)';
        scrim.style.transition = 'opacity ' + ms + 'ms linear'; scrim.style.opacity = '0';
        setPanel(false, false, null, true);
        E2.Clock.after(ms + 30, clear);
      } else {
        wrap.style.transition = 'transform 360ms ' + (getComputedStyle(html).getPropertyValue('--mf-ease').trim() || 'ease-out'); wrap.style.transform = '';
        scrim.style.transition = 'opacity 360ms ease-out'; scrim.style.opacity = '';
        E2.Clock.after(400, function () { if (!dragS) { wrap.style.transition = ''; scrim.style.transition = ''; } });
      }
    }
    panel.addEventListener('touchstart', function (e) {
      if (e.touches.length !== 1 || !panelOn() || reduced()) { dragS = null; return; }
      var t = e.touches[0]; panel.__dragged = false;
      dragS = { x0: t.clientX, y0: t.clientY, d: 0, on: false, hist: [[e.timeStamp, t.clientX]] };
    }, { passive: true });
    panel.addEventListener('touchmove', function (e) {
      if (!dragS || e.touches.length !== 1) return;
      var t = e.touches[0], dx = t.clientX - dragS.x0, dy = t.clientY - dragS.y0;
      if (!dragS.on) {
        if (Math.abs(dx) < 10 && Math.abs(dy) < 10) return;
        if (dx <= 0 || Math.abs(dy) > dx * 0.8) { dragS = null; return; }   // влево или вверх-вниз — это не жест закрытия
        dragS.on = true; dragS.x0 = t.clientX; panel.__dragged = true; body.classList.add('mf-drag');
      }
      if (e.cancelable) e.preventDefault();
      var d = t.clientX - dragS.x0; d = d > 0 ? d : -Math.min(16, Math.sqrt(-d) * 2);   // влево — резинка
      dragS.d = d; dragS.hist.push([e.timeStamp, t.clientX]);
      while (dragS.hist.length > 2 && e.timeStamp - dragS.hist[0][0] > 90) dragS.hist.shift();
      wrap.style.transition = 'none'; wrap.style.transform = 'translateX(' + d.toFixed(1) + 'px)';
      scrim.style.transition = 'none'; scrim.style.opacity = String(E2.clamp(1 - Math.max(0, d) / (wrap.offsetWidth || 1), 0, 1).toFixed(3));
    }, { passive: false });
    panel.addEventListener('touchend', dragEnd); panel.addEventListener('touchcancel', dragEnd);
    // тап по кнопке после протягивания не должен срабатывать
    panel.addEventListener('click', function (e) { if (panel.__dragged) { panel.__dragged = false; e.stopPropagation(); e.preventDefault(); } }, true);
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
      tiltSec.hidden = true; $('pnActs').appendChild(tiltSec);   // прежние кнопки «Выкл/Вкл» живут скрытыми: их жмёт плитка «Наклон» (ниже) — тот же датчик и то же окно iPhone
      var setTilt = function (on) { E2.Stage.gyro(on); mark('tiltSeg', 'data-tilt', on ? 'on' : 'off'); lsSet('chka-tilt', on ? 'on' : 'off'); };
      each('#tiltSeg button', function (b) {
        b.addEventListener('click', function () {
          if (b.getAttribute('data-tilt') === 'off') { setTilt(false); return; }
          if (!tiltAsk) { setTilt(true); return; }
          DOE.requestPermission().then(function (s) { setTilt(s === 'granted'); }).catch(function () { setTilt(false); });   // отказ — остаётся палец
        });
      });
      if (lsGet('chka-tilt') === 'on' && !tiltAsk) setTilt(true);   // Android: разрешения нет — выбор человека помнится; iPhone — только новым нажатием
      // «Наклон» — одна плитка-переключатель первой в ряду «Вид» (слова «Выкл/Вкл» на hy длинные и съедали ряд)
      var tb = document.createElement('button'); tb.type = 'button'; tb.className = 'mf-b tile'; tb.id = 'mTilt'; tb.setAttribute('aria-pressed', 'false');
      tb.setAttribute('data-tip', 'tilt'); tb.innerHTML = E2.ICON('tilt');
      tb.addEventListener('click', function () { var on = !!tiltSec.querySelector('[data-tilt=on].on'); tiltSec.querySelector('[data-tilt=' + (on ? 'off' : 'on') + ']').click(); });
      new MutationObserver(function () { var on = !!tiltSec.querySelector('[data-tilt=on].on'); tb.classList.toggle('on', on); tb.setAttribute('aria-pressed', on ? 'true' : 'false'); })
        .observe(tiltSec, { subtree: true, attributes: true, attributeFilter: ['class'] });
      $('pnActs').insertBefore(tb, $('pnActs').firstChild);
      if (lsGet('chka-tilt') === 'on' && !tiltAsk) { tb.classList.add('on'); tb.setAttribute('aria-pressed', 'true'); }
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
    var mottoEl = $('motto');
    function mottoRun(done) {     // девиз на экране: проявляется мягким светом ~0,5 с, держится ~0,3 с, гаснет ~0,45 с (≈ 1,2 с всего) → done
      if (!mottoEl) { done(); return; }
      mottoEl.firstChild.textContent = tx('show'); mottoEl.classList.add('on');
      var hold = 760;     // только прозрачность — «уменьшить движение» длину не меняет
      E2.Clock.after(hold, function () { mottoEl.classList.remove('on'); E2.Clock.after(460, done); });
    }
    each('[data-show]', function (b) {     // показ «до и после» (e2.0.80, Нарек 08.12 14:42): касание — подпись-девиз над значком (data-tip) → меню мягко закрывается → на экране проявляется девиз → идёт показ; повторное нажатие (или «Стоп» на бирке) — остановить
      if (!show) { b.style.display = 'none'; return; }
      b.addEventListener('click', function () {
        if (show.run) { show.stop(); return; }
        if (showWait) return;
        showWait = true;
        E2.Clock.after(620, function () {     // подпись успевает прочитаться, потом меню уходит само
          setPanel(false);
          E2.Clock.after(260, function () { mottoRun(function () { showWait = false; show.start(E2.Stage.frame()); }); });
        });
      });
    });
    // «Фото» (e2.0.90, fx/original.js): значок рядом с «Ожить» — шторка меню уходит, по сцене от левого края идёт светлая линия, за ней — архивное фото. Значок есть, если хоть у одного
    // кадра есть фото; на кадре без фото — погашен (aria-disabled: касание показывает подпись «Фото нет», режим не включается)
    var orig = E2.Orig && E2.Orig.any() ? E2.Orig : null, origWait = false;
    if (orig) $('pnOrig').hidden = false;
    each('[data-orig]', function (b) {
      b.addEventListener('click', function () {
        if (!orig || origWait || !orig.has(E2.Stage.frame())) return;
        origWait = true;     // e2.0.90: как у «Ожить» — сначала над значком подпись «Фото» (0,4 с), потом меню мягко закрывается и выезжает линия
        E2.Clock.after(400, function () { setPanel(false); E2.Clock.after(260, function () { origWait = false; orig.open(); }); });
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
      $('immExit').setAttribute('aria-label', tx('exit'));
      each('[data-size]', function (b) { b.setAttribute('aria-label', tx(b.getAttribute('data-size') === 'normal' ? 'sizeNormal' : 'sizeLarge')); });
      each('[data-go]', function (b) { b.setAttribute('aria-label', tx(+b.getAttribute('data-go') < 0 ? 'prev' : 'next')); });
      each('[data-tip]', function (b) { b.setAttribute('aria-label', tipText(b)); });   // меню без слов: имя кнопки — для диктора и подписи при касании
      each('[data-lang]', function (b) { var on = b.getAttribute('data-lang') === l; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      if (loc(t.pageTitle)) document.title = loc(t.pageTitle) + ' · e2';
      if (E2.Sale && E2.Sale.relang) E2.Sale.relang();
      if (E2.Card && E2.Card.relang) E2.Card.relang();
      if (E2.Orig && E2.Orig.relang) E2.Orig.relang();
      if (plateFr >= 0) { tag.textContent = tagText(plateFr); $('plateT').textContent = meta(); $('plateC').textContent = cap(plateFr); plate.querySelector('span').style.display = cap(plateFr) ? '' : 'none'; }
      wordNow = ''; wxNameNow = ''; showWxName(); lastNightBtn = null; skyNight();
      if (typeof luScroll === 'function') luScroll();   // длина списка на новом языке — край прокрутки заново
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
    var arrWoke = false, showCapNow = '', wordNow = '', lastNight = null, lastFr = -1, lastWx = null, lastTod = null, warm = 0, warmAt = 0;
    function tick() {
      var st = html.getAttribute('data-e2'), ready = st === 'first' || st === 'all', fr = E2.Stage.frame(), fading = E2.Stage.fading();
      var wl = window.__wl && document.querySelector('.wl');   // e2.0.30: пока виден экран загрузки — плашка кадра ждёт (её 2,4 с начинаются после него)
      if (wl && !wl.hidden && !wl.classList.contains('out')) ready = false;
      if (ready && !arrWoke) { arrWoke = true; edgesWake(); }   // световые края видны 3 с после того, как зритель впервые увидел сцену
      if (ready) edgesSync(fr);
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
      if (ready && warm < 9 && !E2.Clock.virtual && !E2.brk('no-warm')) {   // прогрев меню: через 3 с после первого кадра на 0,8 с она «открывается» почти прозрачной (см. body.panel-warm
        if (!warmAt) warmAt = E2.Clock.now() + 3000;                          // в page.html); в проверках по виртуальным часам (?vt=1) прогрева нет — снимки не должны ловить её.
                                                                              // e2.0.66: прогрев после плашки (2,4 с), а не на ней — растеризация меню не задерживает её уход (G12 2,95 с)
        if (E2.Clock.now() >= warmAt && !panelOn()) { warm++; body.classList.toggle('panel-warm', warm < 9); }
      }
      var sh = !!(show0 && show0.run);
      if (sh !== body.classList.contains('show-on')) body.classList.toggle('show-on', sh);
      if (sh && panelOn()) setPanel(false);
      var og = !!(orig && orig.on()), w = sh ? 'wStop' : (panelOn() || og ? 'wClose' : 'wMenu');
      if (w + lg() !== wordNow) { wordNow = w + lg(); menu.querySelector('.pb-txt').textContent = tx(w); menu.setAttribute('aria-label', tx(sh ? 'stop' : (panelOn() || og ? 'wClose' : 'menu'))); }
      var nt = !!(tod && tod.state && tod.state.p > 1.4);
      if (nt !== lastNight) { lastNight = nt; html.setAttribute('data-night', nt ? '1' : '0'); }
      if (fr !== lastFr) { lastFr = fr; each('#thumbs button', function (b, i) { b.classList.toggle('on', i === fr); }); thumbVis(panelOn()); }
      if (wx && wx.state && wx.state.kind !== lastWx) { lastWx = wx.state.kind; markWx(lastWx); }
      if (tod && tod.state && tod.state.name !== lastTod) { lastTod = tod.state.name; markTod(lastTod); }
      insideNow(fr); skyNight(); showWxName(); segSync();
      if (show) each('[data-show]', function (b) { var d = !show.has(fr) && !show.run; if (b.disabled !== d) b.disabled = d; });
      if (orig) each('[data-orig]', function (b) {
        var d = !orig.has(fr) || sh, k = !orig.has(fr) ? 'noPhoto' : 'photo';     // кадр без снимка: погашена, подпись «Фото нет»
        if ((b.getAttribute('aria-disabled') === 'true') !== d) b.setAttribute('aria-disabled', d ? 'true' : 'false');
        if (b.getAttribute('data-tip') !== k || b.getAttribute('aria-label') !== tx(k)) { b.setAttribute('data-tip', k); b.setAttribute('aria-label', tx(k)); }
      });
      if (st === 'all' && !thumbsSet) fillThumbs();
      var cardHidden = !cardBtn, acts = $('pnActs');
      if (fsHidden !== $('pnActs').querySelector('.act-fs').hidden) $('pnActs').querySelector('.act-fs').hidden = fsHidden;
      acts.hidden = fsHidden && cardHidden; if ($('mfViewG').hidden !== acts.hidden) $('mfViewG').hidden = acts.hidden;   // группа «Вид» без кнопок — без заголовка
      E2.Clock.after(100, tick);
    }
    tag.addEventListener('click', function () { if (plateFr < 0) return; tag.classList.remove('on'); showPlate(E2.Stage.frame()); });
    // ---------- подпись при касании (меню без слов): над значком на ~1 с всплывает короткое слово на языке страницы ----------
    var tipEl = $('mfTip'), tipT = 0;
    function tipText(b) {
      var k = b.getAttribute('data-tip');
      if (k && TX[k]) return tx(k);
      var src = b.querySelector('.tip-src'); return src ? src.textContent.trim() : (b.textContent || '').trim();
    }
    function tipHide() { tipT++; tipEl.classList.remove('on'); }
    function tipShow(b) {
      var t = tipText(b); if (!t) return;
      var k = ++tipT; tipEl.textContent = t; tipEl.classList.remove('on');
      var r = b.getBoundingClientRect(), w = tipEl.offsetWidth, h = tipEl.offsetHeight, W = window.innerWidth;
      var x = E2.clamp(r.left + r.width / 2 - w / 2, 8, W - w - 8), y = Math.max(8, r.top - h - 8);
      tipEl.style.left = x.toFixed(1) + 'px'; tipEl.style.top = y.toFixed(1) + 'px';
      void tipEl.offsetWidth; tipEl.classList.add('on');
      E2.Clock.after(1000, function () { if (k === tipT) tipEl.classList.remove('on'); });
    }
    [panel, $('cardCfg')].forEach(function (host) {   // окно открытки (fx/postcard.js) — то же «Стекло» и та же подпись при касании
      if (host) host.addEventListener('pointerdown', function (e) { var b = e.target.closest && e.target.closest('[data-tip]'); if (b && host.contains(b)) tipShow(b); });
    });
    // ---------- световые края вместо стрелок (e2.0.70): виден после касания, гаснет через 3 с без касаний (зона нажатия остаётся); нажатие у края — волна света и соседний кадр; свайп по рисунку листает кадры ----------
    // ---------- навигация по кадрам: три варианта на выбор Нареку (e2.0.91, отзыв 09.12 21:04 «края сильно светятся, непонятно, куда нажимать») ----------
    // ТОЛЬКО за ?nav=1|2|3 — без параметра страница как была (световые края e2.0.70). Внешний вид — page.html, html[data-nav]; docs/ANIMATION.md «Навигация по кадрам».
    //   1 — края почти незаметные (свет ≤ 6 %, виден 1 с при входе и при касании) + маленький счётчик «2 / 5» у левого нижнего угла;
    //   2 — тонкие стеклянные стрелки ‹ › у краёв на середине высоты (полупрозрачные, кнопки 44 px), света краёв нет — нажатие у края по-прежнему листает;
    //   3 — полоска кадров внизу (как в сторис: отрезок на кадр, текущий светлый) + при первом заходе подсказка смахом пальца (один раз, память chka-navhint).
    // e2.0.94 (Нарек 10.12 11:31 выбрал стрелки ?nav=2, «слишком простые») — ещё четыре вида стрелок, ТОЛЬКО за ?nav=2a|2b|2c|2d (класс #nav.nav-x, NAVX = буква):
    //   2a — стеклянный круг с тонкой стрелкой тушью, при касании нажатие и волна; 2b — стрелка на крошечном превью соседнего кадра в стеклянной рамке, подглядывает из-за края;
    //   2c — стеклянная плашка с коротким названием соседнего кадра («‹ Портал»); 2d — вытянутая стеклянная капля у края с шевроном: при входе один раз «дышит», в покое еле видна.
    //   Общее (Нарек 11:33): видны при входе и после касания сцены/края/стрелки, через 2,4 с без касаний гаснут «Лучом» — стекло тает, свет под ним гаснет последним;
    //   проявляются так же: свет вспыхивает, стекло собирается, тушь из лёгкой размытости. В меню, фото («Посмотреть оригинал»), показе, открытке и «во весь экран» стрелок нет.
    var NAV = /^([123]|2[abcd])$/.test(E2.query('nav') || '') ? E2.query('nav') : '', NAVX = NAV.length === 2 ? NAV.charAt(1) : '', NX_IDLE = 2400, navEl = null, navCnt = null, navDots = [], navHint = null, navFr = -1, hintAt = 0, hintDone = false, hintK = 0;
    var NAVTX = { hint: { hy: 'Սահեցրեք՝ թերթելու համար', ru: 'Смахните, чтобы листать', en: 'Swipe to browse' } };
    function navTx(k) { return NAVTX[k][lg()] || NAVTX[k].en; }
    function navGo(d) { E2.Stage.go(E2.Stage.frame() + d, 640); edgesWake(); }
    if (NAV) {
      html.setAttribute('data-nav', NAV);
      var n0 = cfg.frames.length;
      navEl = document.createElement('div'); navEl.id = 'nav'; navEl.className = 'nav nav-' + NAV; document.body.appendChild(navEl);
      if (NAV === '1') { navCnt = document.createElement('div'); navCnt.className = 'nav-cnt'; navCnt.setAttribute('aria-live', 'polite'); navEl.appendChild(navCnt); }
      if (NAV === '2') [[-1, 'chev-l', 'prev'], [1, 'chev-r', 'next']].forEach(function (q) {
        var b = document.createElement('button'); b.type = 'button'; b.className = 'nav-arr ' + (q[0] < 0 ? 'nav-l' : 'nav-r'); b.setAttribute('data-go', String(q[0]));
        b.setAttribute('aria-label', tx(q[2])); b.innerHTML = '<span class="nav-g">' + E2.ICON(q[1]) + '</span>';
        b.addEventListener('click', function () { navGo(q[0]); }); navEl.appendChild(b);
      });
      if (NAV === '3') {
        var bar3 = document.createElement('div'); bar3.className = 'nav-dots'; bar3.style.setProperty('--n', n0); navEl.appendChild(bar3);
        for (var j = 0; j < n0; j++) (function (j) {
          var b = document.createElement('button'); b.type = 'button'; b.className = 'nav-dot'; b.setAttribute('aria-label', (j + 1) + ' / ' + n0); b.innerHTML = '<i></i>';
          b.addEventListener('click', function () { E2.Stage.go(j, 640); }); bar3.appendChild(b); navDots.push(b);
        })(j);
        navHint = document.createElement('div'); navHint.className = 'nav-hint'; navHint.setAttribute('aria-hidden', 'true');
        navHint.innerHTML = '<span class="nh-hand">' + E2.ICON('swipe') + '</span><span class="nh-t"></span>'; navEl.appendChild(navHint);
        hintDone = lsGet('chka-navhint') === '1' && E2.query('navhint') !== '1';   // ?navhint=1 — показать снова (снимки и ролик)
      }
      if (NAVX) {
        navEl.className += ' nav-x nav-' + NAVX;   // #nav.nav-x.nav-a…d (page.html)
        [[-1, 'l', 'prev'], [1, 'r', 'next']].forEach(function (q) {
          var b = document.createElement('button'), s = q[1], ch = E2.ICON('chev-' + s), inner;
          b.type = 'button'; b.className = 'nav-arr nav-' + s; b.setAttribute('data-go', String(q[0])); b.setAttribute('aria-label', tx(q[2]));
          if (NAVX === 'a') inner = '<span class="nx-v">' + E2.ICON('arr-' + s) + '</span>';
          else if (NAVX === 'b') inner = '<span class="nx-v"><canvas width="4" height="5"></canvas><span class="nx-ch">' + ch + '</span></span>';
          else if (NAVX === 'c') inner = '<span class="nx-v">' + (s === 'l' ? ch + '<span class="nx-t"></span>' : '<span class="nx-t"></span>' + ch) + '</span>';
          else inner = '<span class="nx-v">' + ch + '</span>';
          b.innerHTML = '<span class="nx-halo"></span>' + inner + '<span class="nx-ring"></span>';
          b.addEventListener('pointerdown', function () { edgesWake(); }, { passive: true });
          b.addEventListener('click', function () {   // нажатие: стекло проседает и упруго возвращается, от него расходится тонкая волна света
            b.classList.remove('press'); void b.offsetWidth; b.classList.add('press');
            var k = ++b._pk; E2.Clock.after(760, function () { if (k === b._pk) b.classList.remove('press'); });
            navGo(q[0]);
          });
          b._pk = 0; navEl.appendChild(b);
        });
      }
    }
    // 2c: короткое имя кадра — поле frames[i].short {hy, ru, en}, если есть; иначе из подписи: часть после « · », до запятой/тире, не больше двух слов,
    // без висящих коротких слов в конце («Портал и ступени собора» → «Портал», «Крепостная улица, собор…» → «Крепостная улица»)
    function navShort(i) {
      var f = cfg.frames[i] || {}, L = lg(), o = f.short && (f.short[L] || f.short.en);
      if (o) return o;
      var c = f.caption ? (typeof f.caption === 'string' ? f.caption : (f.caption[L] || f.caption.en || '')) : '';
      c = c.split(' · ').pop().split(/[,—–:]/)[0].trim();
      var w = c.split(/\s+/).slice(0, 2);
      if (w.length > 1 && (w.join(' ').length > 18)) w = w.slice(0, 1);
      while (w.length > 1 && w[w.length - 1].length <= 3) w.pop();
      c = w.join(' ');
      return c ? c.charAt(0).toUpperCase() + c.slice(1) : String(i + 1);
    }
    // 2b: превью соседних кадров — тот же файл кадра, уменьшенный на разборе до 120 px (как миниатюры меню), один раз на кадр
    var nxPics = {}, nxLg = '';
    function nxPic(i, cb) {
      var f = cfg.frames[i], u = f && f.files && f.files.color; if (!u) return;
      if (nxPics[i]) { if (nxPics[i].w) cb(nxPics[i]); else nxPics[i].q.push(cb); return; }
      var rec = nxPics[i] = { q: [cb] };
      var done = function (src, w, h) { rec.src = src; rec.w = w; rec.h = h; rec.q.forEach(function (fn) { fn(rec); }); rec.q = []; };
      u = new URL(u, location.href).href;
      var fallback = function () { var im = new Image(); im.decoding = 'async'; im.onload = function () { done(im, im.naturalWidth, im.naturalHeight); }; im.src = u; };
      if (!window.createImageBitmap || !window.fetch) return fallback();
      fetch(u).then(function (r) { return r.blob(); }).then(function (bl) { return createImageBitmap(bl, { resizeWidth: 120, resizeQuality: 'medium' }); })
        .then(function (bm) { done(bm, bm.width, bm.height); }).catch(fallback);
    }
    function nxDraw(btn, i) {
      var cv = btn.querySelector('canvas'); if (!cv || cv._i === i) return; cv._i = i;
      nxPic(i, function (p) {
        if (cv._i !== i) return;
        var W = 92, H = 116, s = Math.max(W / p.w, H / p.h); cv.width = W; cv.height = H;
        cv.getContext('2d').drawImage(p.src, (W - p.w * s) / 2, (H - p.h * s) / 2, p.w * s, p.h * s);
        btn.classList.remove('nx-new'); void btn.offsetWidth; btn.classList.add('nx-new');   // новое превью проявляется мягко
      });
    }
    function nxSync(fr) {
      var n = cfg.frames.length, bs = navEl.querySelectorAll('.nav-arr');
      for (var k = 0; k < bs.length; k++) {
        var i = ((fr + (+bs[k].getAttribute('data-go'))) % n + n) % n;
        if (NAVX === 'b') nxDraw(bs[k], i);
        if (NAVX === 'c') { var t = bs[k].querySelector('.nx-t'), nm = navShort(i); if (t.textContent !== nm) t.textContent = nm; bs[k].setAttribute('aria-label', tx(k ? 'next' : 'prev') + ': ' + nm); }
      }
    }
    function navSync(fr) {
      if (!NAV) return;
      if (NAVX && (fr !== navFr || lg() !== nxLg)) { nxLg = lg(); nxSync(fr); }
      if (NAVX && navEl.classList.contains('nx-on') && getComputedStyle(navEl).visibility === 'hidden') nxSleep();   // меню/фото/показ/открытка/весь экран: стрелок нет, после них — только от касания
      if (fr !== navFr) {
        navFr = fr;
        if (navCnt) navCnt.textContent = (fr + 1) + ' / ' + cfg.frames.length;
        navDots.forEach(function (b, i) { b.classList.toggle('on', i === fr); b.setAttribute('aria-current', i === fr ? 'true' : 'false'); });
      }
      if (navHint && !hintDone) {     // подсказка: после ухода плашки (≈ 2,6 с от первого кадра), 2,8 с — рука дважды ведёт влево; касание сцены гасит её сразу
        if (!hintAt) hintAt = E2.Clock.now() + 2600;
        if (E2.Clock.now() >= hintAt && !busy()) {
          hintDone = true; lsSet('chka-navhint', '1');
          navHint.querySelector('.nh-t').textContent = navTx('hint');
          navHint.classList.remove('on'); void navHint.offsetWidth; navHint.classList.add('on');
          var hk = ++hintK; E2.Clock.after(2800, function () { if (hk === hintK) navHint.classList.remove('on'); });
        }
      }
    }
    var arrT = 0, edgeL = document.querySelector('.edge.edge-l'), edgeR = document.querySelector('.edge.edge-r'), edgeBusy = false;
    function edgesWake() {
      var k = ++arrT; body.classList.remove('edges-idle');
      if (NAVX) { if (!navEl.classList.contains('nx-on')) navEl.classList.add('nx-on', 'nx-was'); if (!nxHello) { nxHello = true; navEl.classList.add('nx-hello'); } }
      E2.Clock.after(NAV === '1' ? 1000 : NAVX ? NX_IDLE : 3000, function () { if (k === arrT) { body.classList.add('edges-idle'); if (NAVX) navEl.classList.remove('nx-on', 'nx-hello'); } });
    }
    var nxHello = false;
    function nxSleep() {   // проверки и ролик: погасить стрелки сразу, без перехода (дальше — «появление» от касания)
      arrT++; body.classList.add('edges-idle');
      navEl.classList.add('nx-cut'); navEl.classList.remove('nx-on', 'nx-was', 'nx-hello'); void navEl.offsetWidth; navEl.classList.remove('nx-cut');
    }
    function edgesSync(fr) {   // e2.0.91 (Нарек 09.12 21:04): кадры по кругу — с последнего вперёд снова первый, с первого назад последний (E2.Stage.go берёт по модулю);
      navSync(fr);              // свет и нажатие есть с обеих сторон на любом кадре (прежние edge-l-off / edge-r-off больше не ставятся)
    }
    function edgeTap(x, y) {   // касание у края: точка внутри светящейся зоны (она не покрывает кнопки меню) → волна от края и через ~220 мс соседний кадр
      if (edgeBusy) return false;
      var d = 0, el = null;
      [[edgeL, -1], [edgeR, 1]].forEach(function (q) {
        var e = q[0]; if (!e || d || getComputedStyle(e).display === 'none') return;
        var r = e.getBoundingClientRect(); if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) { d = q[1]; el = e; }
      });
      if (!d) return false;
      edgeBusy = true; el.classList.remove('wave'); void el.offsetWidth; el.classList.add('wave');
      E2.Stage.go(E2.Stage.frame() + d, 640);     // e2.0.80: кадр перетекает 640 мс одновременно с волной света (760 мс), без ожидания
      E2.Clock.after(800, function () { el.classList.remove('wave'); edgeBusy = false; });
      return true;
    }
    var stageEl = $('stage'), sw = null;
    function swipeOff() { return panelOn() || body.classList.contains('orig-on') || body.classList.contains('card-open') || body.classList.contains('hs-reading') || !!(show0 && show0.run); }
    stageEl.addEventListener('pointerdown', function (e) {
      edgesWake(); if (navHint) { hintDone = true; hintK++; navHint.classList.remove('on'); }
      sw = e.isPrimary && !swipeOff() ? { x: e.clientX, y: e.clientY, t: e.timeStamp, id: e.pointerId } : null;
    }, { passive: true });
    stageEl.addEventListener('pointerup', function (e) {   // быстрый взмах вбок (≥ 50 px, ≤ 600 мс, ≥ 0,25 px/мс, вбок больше, чем вверх-вниз) — кадр; медленная протяжка — наклон, как было; короткое касание у края — «луч»
      var s = sw; sw = null; if (!s || e.pointerId !== s.id || swipeOff()) return;
      var dx = e.clientX - s.x, dy = e.clientY - s.y, dt = Math.max(1, e.timeStamp - s.t);
      if (Math.abs(dx) >= 50 && Math.abs(dy) < Math.abs(dx) * 0.6 && dt <= 600 && Math.abs(dx) / dt >= 0.25) E2.Stage.go(E2.Stage.frame() + (dx < 0 ? 1 : -1));
      else if (Math.abs(dx) < 14 && Math.abs(dy) < 14 && dt < 600 && !(e.target.closest && e.target.closest('button, a, [role=button], .hs-dot'))) edgeTap(e.clientX, e.clientY);
    }, { passive: true });
    stageEl.addEventListener('pointercancel', function () { sw = null; }, { passive: true });
    // ---------- «О здании»: свёрнут при каждом открытии меню, раскрывается кнопкой (высота — grid-строкой 0fr → 1fr, page.html) ----------
    var aboutSec = $('mfAbout');
    function aboutOpen(on) {
      if (!aboutSec) return;
      aboutSec.classList.toggle('open', on); $('aboutTgl').setAttribute('aria-expanded', on ? 'true' : 'false');   // значок «i» тёмный, пока блок раскрыт
      if (on) {     // раскрылся — довести его в видимую часть списка (список прокручивается, если панель упёрлась в верх экрана)
        var sc = aboutSec.closest('.panel-scroll'), body = aboutSec.querySelector('.m-about-body');
        var toHead = function () {     // e2.0.80 (Нарек 08.12): открывается С НАЧАЛА — наверху виден заголовок раздела «О здании», а не конец текста
          if (!sc || !aboutSec.classList.contains('open')) return;
          var g = $('mfAboutG'), top = g.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop - 6;
          sc.scrollTo({ top: Math.max(0, top), behavior: reduced() || E2.Clock.virtual ? 'auto' : 'smooth' });
        };
        E2.Clock.after(460, toHead);
        // e2.0.87: текст ещё раскрывается (grid 0fr → 1fr) — список короче цели, прокрутка упирается в его конец; по концу раскрытия — ещё раз к заголовку
        if (body) body.addEventListener('transitionend', function once(e) { if (e.target !== body) return; body.removeEventListener('transitionend', once); toHead(); });
      }
    }
    $('aboutTgl').addEventListener('click', function () { aboutOpen(!aboutSec.classList.contains('open')); });
    // ---------- меню «Стекло» (e2.0.68): прокрутка внутри панели ----------
    // #panel[data-sc] = top | mid | end | none — край, за которым есть ещё, мягко гаснет (page.html, маска).
    // Замеры только по событию прокрутки и при смене языка/раскрытии «О здании» — касание «Меню» ничего не меряет (G12).
    var scEl = panel.querySelector('.panel-scroll');
    function luScroll() {
      if (!scEl) return;
      var st = scEl.scrollTop, max = scEl.scrollHeight - scEl.clientHeight;
      var s = max < 2 ? 'none' : st < 2 ? 'top' : st > max - 2 ? 'end' : 'mid';
      if (panel.getAttribute('data-sc') !== s) panel.setAttribute('data-sc', s);
    }
    if (scEl) {
      scEl.addEventListener('scroll', luScroll, { passive: true });
      $('aboutTgl').addEventListener('click', function () { E2.Clock.after(420, luScroll); });
    }
    rowsIdx(); segSync(); panel.inert = true; panel.setAttribute('aria-hidden', 'true');
    applyLang();
    E2.Clock.after(60, luScroll);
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
      nav: function (cmd) {   // e2.0.91 варианты ?nav=1|2|3: состояние; 'hint' — показать подсказку смахом ещё раз (ролик)
        if (cmd === 'hint' && navHint) { hintDone = false; hintAt = E2.Clock.now(); return true; }
        if (cmd === 'sleep' && NAVX) { nxSleep(); return true; }     // e2.0.94: 2a–2d погасить сразу (ролик начинается с «появления»)
        if (cmd === 'wake' && NAVX) { edgesWake(); return true; }
        var xs = NAVX ? [].map.call(navEl.querySelectorAll('.nav-arr .nx-v'), function (v) { return +getComputedStyle(v).opacity; }) : [];
        return { mode: NAV, awake: NAVX ? navEl.classList.contains('nx-on') : null, vis: xs.length ? Math.max.apply(null, xs) : null,
          names: NAVX === 'c' ? [].map.call(navEl.querySelectorAll('.nx-t'), function (t) { return t.textContent; }) : [],
          pics: NAVX === 'b' ? [].map.call(navEl.querySelectorAll('canvas'), function (c) { return c.width > 4 ? c._i : -1; }) : [],
          hidden: !!navEl && getComputedStyle(navEl).visibility === 'hidden', frame: navFr, count: navCnt ? navCnt.textContent : '', dots: navDots.length, on: navDots.map(function (b) { return b.classList.contains('on') ? 1 : 0; }).join(''),
          hint: !!navHint && navHint.classList.contains('on'), hintText: navHint ? navHint.textContent : '', arrows: navEl ? navEl.querySelectorAll('.nav-arr').length : 0 };
      },
      skyT: function (s) { var e = E2.fxGet('sky'); if (e) e.state.pin = (s === null || s === undefined) ? null : +s; return !!e; }   // время неба, с (null — снова по часам): паритет с e1.62
    };
  }
};
