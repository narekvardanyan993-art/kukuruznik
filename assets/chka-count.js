/* Честный счётчик chka.am (Cloudflare Web Analytics) — ЕДИНСТВЕННОЕ место, где он подключается. Токен — в data-token тега <script>.
   Не считаем: устройство с меткой «это я» (localStorage chka_me=1; ставит ?me, снимает ?me=0), автоматику (navigator.webdriver:
   наши проверки и агенты), любой хост кроме chka.am (локальные проверки, превью). Всё в try/catch (приватный режим Safari). */
(function () {
  var me = false, q = location.search.match(/[?&]me(?:=([^&#]*))?(?=&|#|$)/), s = document.currentScript, tok = s && s.getAttribute('data-token');
  try {
    if (q) {
      if (q[1] === '0') { localStorage.removeItem('chka_me'); localStorage.removeItem('chka_owner'); }
      else { localStorage.setItem('chka_me', '1'); localStorage.setItem('chka_owner', '1'); }   // chka_owner — чтобы страницы со старым инлайн-сниппетом (движок e1/Кукурузник) тоже не считали
    }
    me = localStorage.getItem('chka_me') === '1' || localStorage.getItem('chka_owner') === '1';   // chka_owner — старая метка (до 25.11)
  } catch (e) { me = !!q && q[1] !== '0'; }
  if (q) {
    var off = q[1] === '0', lang = document.documentElement.getAttribute('lang') || 'ru';
    var T = { hy: ['Այս սարքը չի հաշվվում', 'Նշումը հեռացված է՝ սարքը հաշվվում է'], ru: ['это устройство не считается', 'метка снята — устройство считается'], en: ['this device is not counted', 'mark removed — this device is counted'] };
    var text = (T[lang] || T.ru)[off ? 1 : 0];
    var note = function () {
      var d = document.createElement('div');
      d.textContent = text;
      d.style.cssText = 'position:fixed;left:50%;bottom:12px;transform:translateX(-50%);z-index:2147483647;background:rgba(40,30,20,.88);color:#fff;font:12px/1.3 sans-serif;padding:6px 12px;border-radius:14px;pointer-events:none';
      document.body.appendChild(d);
      setTimeout(function () { d.remove(); }, 3000);
    };
    if (document.body) note(); else document.addEventListener('DOMContentLoaded', note);
  }
  if (me || navigator.webdriver || !/(^|\.)chka\.am$/.test(location.hostname)) return;
  /* Microsoft Clarity (время на сайте, записи визитов; проект chka.am, маскировка Balanced; подключено 10.12.2026).
     Грузится асинхронно и ТОЛЬКО когда прошли и 5 с после загрузки страницы, и первое касание/движение (что позже) —
     первый показ и плавность не страдают. Ни окон, ни баннеров, ни запросов разрешений. Хозяин (?me) и автоматика сюда не доходят.
     Выключатель: CLARITY_ON = false. */
  var CLARITY_ON = true, CLARITY_ID = 'zqplmiuvsn';
  if (CLARITY_ON) (function () {
    var timeDone = false, touched = false, started = false, evs = ['touchstart', 'pointerdown', 'mousemove', 'keydown', 'wheel', 'scroll'];
    var go = function () {
      if (started || !timeDone || !touched) return;
      started = true;
      try {
        (function (c, l, a, r, i, t, y) {
          c[a] = c[a] || function () { (c[a].q = c[a].q || []).push(arguments); };
          t = l.createElement(r); t.async = 1; t.src = 'https://www.clarity.ms/tag/' + i;
          y = l.getElementsByTagName(r)[0]; y.parentNode.insertBefore(t, y);
        })(window, document, 'clarity', 'script', CLARITY_ID);
      } catch (e) { /* без Clarity сайт работает как раньше */ }
    };
    var onTouch = function () { touched = true; for (var k = 0; k < evs.length; k++) removeEventListener(evs[k], onTouch, true); go(); };
    for (var k = 0; k < evs.length; k++) addEventListener(evs[k], onTouch, { capture: true, passive: true });
    var arm = function () { setTimeout(function () { timeDone = true; go(); }, 5000); };
    if (document.readyState === 'complete') arm(); else addEventListener('load', arm);
  })();
  if (!tok) return;
  var b = document.createElement('script');
  b.defer = true;
  b.src = 'https://static.cloudflareinsights.com/beacon.min.js';
  b.setAttribute('data-cf-beacon', JSON.stringify({ token: tok }));
  document.head.appendChild(b);
})();
