// core/frames.js — загрузка кадров: первый (день) сразу, остальное по одному в фоне. Тяжёлая подготовка картинок — core/prep.js
// (Web Worker, если есть; иначе в главном потоке). Какие файлы и текстуры нужны — говорит каждый эффект (frameFiles, upload, states).
// Версия кадра, загруженная одним эффектом (закат, ночь — tod), видна и другим: onState(G, entry, kind, r, owner) — актёры пишут в неё свой тон.
E2.Frames = (function () {
  var store = [], dayP = [], stateP = [], cfg = null, fx = [], G = null, prep = null, prepCfg = null;
  function abs(u) { return new URL(u, location.href).href; }
  function absAll(o) { var r = {}; Object.keys(o).forEach(function (k) { r[k] = typeof o[k] === 'string' ? abs(o[k]) : absAll(o[k]); }); return r; }
  function makePrep() {
    var FW = cfg.look.frameSize[0], FH = cfg.look.frameSize[1];
    var pc = { MAX_TEX_SIZE: 1600, STARS: 120, STAR_CELLS: [Math.max(1, Math.round(FW / 24)), Math.max(1, Math.round(FH / 24))], FRAME_SIZE: cfg.look.frameSize,
      // свет окон и ночь — эффект lights (П2); пока постоянные e1.62, на день и закат не влияют
      NIGHT_MAIN_LIT: [0, 0], NIGHT_OTHER_LIT: [0.4, 0.6], WINDOW_BRIGHT: [0.6, 1], NIGHT_WINS: cfg.frames.map(function () { return false; }), NIGHT_MAIN_WINS: false, NIGHT_EDGE: 'solid', FIG_ON: false };
    fx.forEach(function (e) { if (e.prepCfg) { var a = e.prepCfg(cfg); Object.keys(a).forEach(function (k) { pc[k] = a[k]; }); } });
    prepCfg = pc;
    var url = abs(cfg.engine.base + 'prep.js?v=' + cfg.engine.version), worker = null, pend = {}, seq = 0, mainP = null;
    function viaMain(method, args) {
      if (!mainP) mainP = new Promise(function (res, rej) {
        var sc = document.createElement('script');
        sc.src = url; sc.onload = function () { window.Prep.init(pc).then(res); }; sc.onerror = function () { rej(new Error('prep.js не загрузился')); };
        document.head.appendChild(sc);
      });
      return mainP.then(function () { return window.Prep[method].apply(null, args); });
    }
    if (window.Worker && window.OffscreenCanvas && window.createImageBitmap && E2.query('noworker') !== '1') {
      try {
        worker = window.E2_worker || new Worker(url); window.E2_worker = null;     // e2.0.110: воркер уже создан страницей (page.html) — prep.js качался с её началом
        worker.onmessage = function (e) { var m = e.data, q = pend[m.id]; delete pend[m.id]; if (q) { if (m.ok) q.res(m.res); else q.rej(new Error(m.err)); } };
        worker.onerror = function () { worker = null; Object.keys(pend).forEach(function (id) { var q = pend[id]; delete pend[id]; viaMain(q.method, q.args).then(q.res, q.rej); }); };
        worker.postMessage({ id: ++seq, method: 'init', args: [pc] });
      } catch (err) { worker = null; }
    }
    return function (method, args) {
      if (!worker) return viaMain(method, args);
      return new Promise(function (res, rej) { var id = ++seq; pend[id] = { res: res, rej: rej, method: method, args: args }; worker.postMessage({ id: id, method: method, args: args }); });
    };
  }
  // e2.0.110: файлы дня — Blob из общего кэша страницы (page.html E2_blob): воркер их не качает второй раз, карандаш приветствия, плоский рисунок и
  // миниатюры берут тот же Blob. Кэша нет (старая страница, ?break=load-dup) или файл не скачался — подготовке уходит адрес, как до e2.0.110.
  function blobs(o, used) {
    var keys = Object.keys(o);
    return Promise.all(keys.map(function (k) {
      var v = o[k];
      if (typeof v !== 'string') return v && typeof v === 'object' ? blobs(v, used) : Promise.resolve(v);
      if (!window.E2_blob || !window.Blob) return Promise.resolve(v);
      return window.E2_blob(v).then(function (b) { used.push(v); return b; }, function () { return v; });
    })).then(function (vals) { var r = {}; keys.forEach(function (k, j) { r[k] = vals[j]; }); return r; });
  }
  function loadDay(i) {
    if (dayP[i]) return dayP[i];
    var f = cfg.frames[i], files = {}, used = [], keep = ['color', 'building'].map(function (k) { return f.files && typeof f.files[k] === 'string' ? abs(f.files[k]) : null; });
    fx.forEach(function (e) { if (e.frameFiles) { var a = absAll(e.frameFiles(f)); Object.keys(a).forEach(function (k) { files[k] = a[k]; }); } });
    dayP[i] = blobs(files, used).then(function (fb) { return prep('day', [fb, i]); }).then(function (r) {
      if (window.E2_unblob) used.forEach(function (u) { if (keep.indexOf(u) < 0) window.E2_unblob(u); });     // остаются рисунок (плоский рисунок, миниатюра меню) и слой здания (маска открытки)
      var entry = { idx: i, name: f.name, cfg: f, w: r.w, h: r.h, depthMap: r.depth };
      var chain = Promise.resolve();
      fx.forEach(function (e) { if (e.upload) chain = chain.then(function () { e.upload(G, entry, r); return E2.Clock.pause(); }); });
      return chain.then(function () { store[i] = entry; return entry; });
    });
    dayP[i].catch(function (err) { E2.err('кадр ' + (i + 1), err); dayP[i] = null; });
    return dayP[i];
  }
  function loadStates(i) {   // версии кадра (закат; ночь — П2): в фоне; пока их нет, кадр живёт без них
    if (stateP[i]) return stateP[i];
    stateP[i] = loadDay(i).then(function (entry) {
      var chain = Promise.resolve();
      fx.forEach(function (e) {
        (e.states ? e.states(cfg.frames[i]) : []).forEach(function (st) {
          chain = chain.then(function () { return prep('state', [i, st[0], abs(st[1]), st[2] ? absAll(st[2]) : null]); })
            .then(function (r) { e.uploadState(G, entry, st[0], r); fx.forEach(function (o) { if (o.onState) E2.safe(o.name + '.onState', function () { o.onState(G, entry, st[0], r, e.name); }); }); return E2.Clock.pause(); })
            .catch(function (err) { E2.err('кадр ' + (i + 1) + ' ' + st[0], err); });
        });
      });
      return chain;
    });
    return stateP[i];
  }
  // Герой текущего кадра первым забирает сеть: ждём, пока его ролик готов играть (или 2,5 с — не дольше). Проверки по виртуальным часам — без ожидания.
  function heroWait() {
    if (E2.Clock.virtual) return null;
    return new Promise(function (res) {
      var t0 = E2.Clock.now();
      (function poll() {
        var vs = [].slice.call(document.querySelectorAll('video')), dt = E2.Clock.now() - t0;
        var ok = vs.length ? vs.every(function (v) { return v.readyState >= 3 || v.error; }) : dt > 400;     // у кадра нет роликов — не ждать
        if (ok || dt > 2500) res(); else E2.Clock.after(100, poll);
      })();
    });
  }
  // плоский рисунок соседей (core/stage.js, касание до готовности кадра) — в кэш браузера заранее: тот же адрес и режим, что у подготовки (cors)
  function flatWarm(list) {
    list.forEach(function (k) {
      var u = cfg.frames[k] && cfg.frames[k].files && cfg.frames[k].files.color;
      if (typeof u !== 'string') return;
      if (window.E2_blob) { window.E2_blob(abs(u)).catch(function () {}); return; }     // e2.0.110: в общий кэш — его же возьмёт подготовка соседа
      var im = new Image(); im.crossOrigin = 'anonymous'; im.decoding = 'async'; im.src = abs(u);
    });
  }
  // e2.0.110 (задача «живые страницы быстро»): по живым часам — только то, что видно и что рядом. Пришли на кадр k → дни его соседей, потом его
  // закат и ночь (они же несут карты снега и дождя). Кадры дальше соседей и версии кадров, где зритель не был, не качаются, пока не понадобятся
  // (зритель на них пришёл; меню их не трогает — кнопки «Закат», «Ночь», погода работают с кадром на экране). Проверки по виртуальным часам и
  // ?break=load-all — всё подряд, как до e2.0.110 (гейты снимают все кадры во всех версиях).
  function around(k) {
    var n = cfg.frames.length, p = loadDay(k), nb = [];
    [k + 1, k - 1].forEach(function (j) { j = ((j % n) + n) % n; if (j !== k && nb.indexOf(j) < 0) nb.push(j); });
    p = p.then(function () { return aliveWait(k); }).then(function () { flatWarm(nb); });
    nb.forEach(function (j) { p = p.then(function () { return loadDay(j); }); });
    return p.then(function () { return loadStates(k); });
  }
  // кадр «ожил»: герой с роликом (не вода/пламя loop) вышел — вес ≥ 0,5; у кадра нет героев с роликом — сразу; не дольше 3 с (ролик не идёт —
  // соседи всё равно нужны). До этого сеть — только текущему кадру (до e2.0.110 соседи стартовали, когда ролик был готов играть, — до выхода героя).
  function aliveWait(k) {
    var t0 = E2.Clock.now();
    return new Promise(function (res) {
      (function poll() {
        var st = store[k] && store[k].actors, live = st ? st.actors.filter(function (A) { return !A.cfg.loop && Object.keys(A.vars).some(function (n) { return !!A.vars[n].cfg.video; }); }) : [];
        if (!live.length || live.some(function (A) { return (A.cw || 0) >= 0.5; }) || E2.Clock.now() - t0 > 3000) res(); else E2.Clock.after(100, poll);
      })();
    });
  }
  var lazy = false, seen = {};
  return {
    init: function (c, effects) { cfg = c; fx = effects; G = E2.GL; prep = makePrep(); },
    get: function (i) { return store[i]; },
    count: function () { return cfg.frames.length; },
    prepCfg: function () { return prepCfg; },   // что получила подготовка картинок (гейт G8: ключ-эхо)
    loadDay: loadDay, loadStates: loadStates,
    // e2.0.105 (Нарек 23.12 «очень медленно», советник: за 4 с 3–4,3 МБ): сначала текущий кадр и его герой, потом соседние кадры (дневной
    // рисунок — стрелка и смах готовы), потом версии текущего (закат, ночь) и файлы здания, остальное — по удалению от текущего, по одному.
    // До e2.0.105 — первый, файлы здания, версии первого, затем кадры подряд 1, 2, 3… (сосед «назад» по кругу грузился последним);
    // ?break=load-old — так, как было.
    loadAll: function (first) {
      var n = cfg.frames.length, i, p0 = loadDay(first);
      function assets(p) {
        fx.forEach(function (e) {
          (e.assets ? e.assets(cfg) : []).forEach(function (a) {
            p = p.then(function () { return prep('raw', [abs(a[1])]); }).then(function (r) { e.uploadAsset(G, a[0], r); return E2.Clock.pause(); })
              .catch(function (err) { E2.err('файл здания ' + a[0], err); });
          });
        });
        return p;
      }
      if (E2.brk('load-old')) {
        var order = [first]; for (i = 0; i < n; i++) if (i !== first) order.push(i);
        return order.reduce(function (p, k) { return p.then(function () { return loadDay(k); }).then(function () { return loadStates(k); }); }, assets(p0));
      }
      if (!E2.Clock.virtual && !E2.brk('load-all')) {
        lazy = true; seen[first] = 1;
        return around(first).then(function () { return assets(Promise.resolve()); });
      }
      var nb = [], rest = [];
      for (var d = 1; d <= Math.floor(n / 2); d++) [first + d, first - d].forEach(function (k) { k = ((k % n) + n) % n; if (k !== first && nb.concat(rest).indexOf(k) < 0) (d === 1 ? nb : rest).push(k); });
      var p = p0.then(heroWait).then(function () { flatWarm(nb); });
      nb.forEach(function (k) { p = p.then(function () { return loadDay(k); }); });
      p = p.then(function () { return loadStates(first); });
      p = assets(p);
      nb.forEach(function (k) { p = p.then(function () { return loadStates(k); }); });
      rest.forEach(function (k) { p = p.then(function () { return loadDay(k); }).then(function () { return loadStates(k); }); });
      return p;
    },
    // кадр на экране сменился (core/stage.js): его соседи и его версии — следом (только при ленивой загрузке)
    visit: function (k) { if (!lazy || seen[k]) return; seen[k] = 1; around(k).catch(function (err) { E2.err('кадр ' + (k + 1), err); }); },
    lazy: function () { return lazy; },
    reset: function () { store.length = 0; dayP = []; stateP = []; seen = {}; }
  };
})();
