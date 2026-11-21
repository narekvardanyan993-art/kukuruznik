// core/perf.js — ступени качества (docs/STANOK.md §5.1–5.2): full → lite → min. Кнопки в интерфейсе нет; проверка: ?tier=lite|min.
// Замер fps идёт по НАСТОЯЩИМ часам (E2.Clock.real) и на картинку не влияет; под виртуальным временем (?vt=1) ступень не меняется.
// Ступень задаёт плотность пикселей, «дыхание» камеры, число частиц осадков (fx/weather.js) и небо: на минимальной теней облаков нет (fx/sky.js).
// Ветер и актёры встанут в этот порядок с их появлением (П3, П6).
// e2.0.26 (отзыв Нарека 21.11 на e2.0.25: «полдень ужасный везде — размыто и ярко на всех кадрах»): fps окна считался СРЕДНИМ — разовые
// подвисания (загрузка кадров и ночных рисунков, сборка куска ночного шоу 200 мс) давали «медленное окно», два таких — ступень вниз, и НАВСЕГДА:
// на min холст в 1 точку на точку CSS (на iPhone ×3 — мыло) и без теней облаков (ярче). Теперь окно меряется МЕДИАНОЙ времени кадра
// (подвисание — выброс, его не видно; медленно — только когда медленный каждый второй кадр), «медленно» — ниже min(45, 0,8 × лучшей частоты
// этого устройства), и ступень возвращается вверх после WARM_UP быстрых окон подряд (≥ 0,85 лучшей частоты этого устройства; не чаще MAX_UP
// раз за заход — без качелей). Замер начинается, когда загружено всё (data-e2="all"), и первые GRACE окон — разгон без решений: подготовка
// шести кадров и их ночных рисунков — несколько секунд честно медленных кадров, и e2.0.25 уходил на min ещё до первого взгляда.
// ?break=perf-mean — e2.0.25. Логика — make(): одна и та же для страницы (настоящие часы) и для гейта G19 (E2.Perf.sim — синтетические
// времена кадров: живое время машины проверки гуляет 40–57 к/с и врёт в обе стороны).
E2.Perf = (function () {
  var TIERS = { full: { dpr: 2 }, lite: { dpr: 1.5 }, min: { dpr: 1 } }, ORDER = ['full', 'lite', 'min'];
  var forced = E2.query('tier'), auto = !TIERS[forced] && E2.query('perf') !== '0' && !E2.Clock.virtual;
  function make(old, tier0, onSet) {   // old — алгоритм e2.0.25; onSet(tier) — ступень сменилась
    var WARM_UP = 3, MAX_UP = 2, GRACE = 2, seen = 0, minFps = 45;
    var tier = tier0, n = 0, t0 = 0, tl = 0, low = 0, high = 0, ups = 0, best = 0, dts = [], hist = [];
    function set(t) { tier = t; low = 0; high = 0; if (onSet) onSet(tier); }
    return {
      tier: function () { return tier; },
      // раз в кадр: t — настоящее время (мс), loaded — всё загружено; окно 2,5 с; два медленных окна подряд — ступень вниз
      frame: function (t, loaded) {
        if (!old && !loaded) { t0 = 0; return; }     // ещё грузится — не мерить
        if (!t0) { t0 = t; tl = t; n = 0; dts.length = 0; return; }
        n++; dts.push(t - tl); tl = t;
        if (t - t0 < 2500) return;
        var fps;
        if (old) fps = n * 1000 / (t - t0);
        else { dts.sort(function (a, b) { return a - b; }); fps = 1000 / Math.max(1, dts[dts.length >> 1]); }
        t0 = t; n = 0; dts.length = 0;
        if (fps > best) best = fps;
        hist.push(Math.round(fps)); if (hist.length > 16) hist.shift();
        if (!old && ++seen <= GRACE) return;
        var floor = best < 35 ? 24 : (old ? minFps : Math.min(minFps, best * 0.8));   // iPhone в энергосбережении держит 30 — это норма
        if (fps < floor) { high = 0; if (++low >= 2 && tier !== 'min') set(ORDER[ORDER.indexOf(tier) + 1]); }
        else {
          low = 0;
          if (!old && tier !== 'full' && ups < MAX_UP && fps >= best * 0.85 && ++high >= WARM_UP) { ups++; set(ORDER[ORDER.indexOf(tier) - 1]); }
        }
      },
      debug: function () { return { tier: tier, best: +best.toFixed(1), ups: ups, hist: hist.slice() }; }
    };
  }
  var onChange = null, P = make(E2.brk('perf-mean'), TIERS[forced] ? forced : 'full', function (t) { if (onChange) onChange(t); });
  return {
    tier: function () { return P.tier(); },
    dpr: function () { return Math.min(window.devicePixelRatio || 1, TIERS[P.tier()].dpr); },
    onChange: function (fn) { onChange = fn; },
    frame: function () { if (auto) P.frame(E2.Clock.real(), document.documentElement.getAttribute('data-e2') === 'all'); },
    debug: function () { var d = P.debug(); d.auto = auto; return d; },
    // проверки (G19 «ступень»): прогнать ту же логику по синтетическим временам кадров. seq — [[мс на кадр, сколько кадров, загружено?], …];
    // ?break=perf-mean — алгоритм e2.0.25. Возвращает ступень в конце и её смены.
    sim: function (seq) {
      var ch = [], S = make(E2.brk('perf-mean'), 'full', function (t) { ch.push(t); }), t = 1000;
      seq.forEach(function (q) { for (var i = 0; i < q[1]; i++) { t += q[0]; S.frame(t, q[2] !== false); } });
      return { tier: S.tier(), changes: ch, debug: S.debug() };
    }
  };
})();
