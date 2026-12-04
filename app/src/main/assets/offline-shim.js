/* =========================================================================
 * offline-shim.js —— 蛊仙传 · 非联网单机自测旁路（仅 offline/selftest 分支）
 *
 * 激活条件（满足其一即可，浏览器直开联机版 client.html 不受影响）：
 *   ① 原生桥 QMApp.isOffline() === true  —— APK 内离线包
 *   ② file:// 且路径含 /android_asset/  —— 本机直接打开内置页面（无桥时自动降级 localStorage）
 *
 * 做三件事，不删任何一行原有前端代码：
 *   1) 用 OfflineSocket 顶替 window.WebSocket：零出网、零 8787、零热更；
 *      原有的 send / wrapMsg / 快照渲染链路全部照常跑，只是回包来自本机。
 *   2) 本地假世界：用同源 engine.js 的 viewportOf 出真实地块，回最小 snapshot，
 *      让 UI / 镜头 / 点击反馈 / 动效 / 立绘能在真机上被观察与随便改。
 *      ⚠ 这是「自测桩」，不是服务端裁决复刻；掉落曲线 / 战斗结果等数值结论
 *        仍以联机包为准，备案后只回流结论，不搬这套桩代码。
 *   3) 存档本地化 + 导出 / 导入 / 重置 + 每轮三条反馈 + 立绘加载规范。
 * ========================================================================= */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;

  var NAT = null;
  try { NAT = (window.QMApp && typeof window.QMApp === 'object') ? window.QMApp : null; } catch (e) { }
  function call(name, def) {
    try { return NAT && typeof NAT[name] === 'function' ? NAT[name]() : def; } catch (e) { return def; }
  }
  function call1(name, a) {
    try { return NAT && typeof NAT[name] === 'function' ? NAT[name](a) : null; } catch (e) { return null; }
  }
  function call2(name, a, b) {
    try { return NAT && typeof NAT[name] === 'function' ? NAT[name](a, b) : null; } catch (e) { return null; }
  }

  var isAsset = /^file:/.test(window.location.protocol)
             && /\/android_asset\//.test(window.location.pathname || '');
  var OFFLINE = (call('isOffline', false) === true) || isAsset;
  if (!OFFLINE) return;                       // 联机正式版 / 浏览器打开线上页：整段不生效
  window.QM_OFFLINE = true;

  /* ---------- 自测调参表：所有「想改的数值」先在这里试，结论再回流 ---------- */
  var T = window.QM_OFFLINE_TUNING = {
    hitFlashMs:      120,   // 点击 / 命中反馈闪烁
    cameraShakeMs:   180,   // 镜头轻震时长
    moveAnimMs:      220,   // 地块移动动效
    attackWindupMs:  260,   // 技能前摇（结论项，不代表服务端裁决）
    comboWindowMs:   420,   // 连击判定窗口
    dropCurve:       [1.00, 0.72, 0.50, 0.34],  // 掉落曲线（结论项）
    artBase:         'art/',
    logLimit:        200
  };
  window.QM_OFFLINE_TUNE = function (k, v) {
    if (!(k in T)) return false;
    T[k] = v;
    try { saveState(); } catch (e) { }
    return true;
  };

  /* ---------- 存档：优先原生 SharedPreferences，无桥时退 localStorage ---------- */
  var store = {
    get: function (k) {
      if (NAT && NAT.loadLocal) {
        try { var s = NAT.loadLocal(k); if (s) return String(s); } catch (e) { }
      }
      try { return localStorage.getItem('qm_offline_' + k) || ''; } catch (e) { return ''; }
    },
    set: function (k, v) {
      if (NAT && NAT.saveLocal) { try { NAT.saveLocal(k, v); } catch (e) { } }
      try { localStorage.setItem('qm_offline_' + k, v); } catch (e) { }
    },
    feedback: function (one) {
      if (NAT && NAT.appendFeedback) { call1('appendFeedback', JSON.stringify(one)); return; }
      var arr = [];
      try { arr = JSON.parse(store.get('feedback') || '[]') || []; } catch (e) { arr = []; }
      arr.push(one);
      if (arr.length > 200) arr = arr.slice(-200);
      store.set('feedback', JSON.stringify(arr));
    },
    dump: function () {
      var st = null, fb = [];
      try { st = JSON.parse(store.get('state_v1') || 'null'); } catch (e) { }
      try { fb = JSON.parse(store.get('feedback') || '[]') || []; } catch (e) { }
      return JSON.stringify({
        state: st || {},
        feedback: fb,
        log: S.log.slice(-100),
        tuning: T,
        meta: { edition: 'offline-selftest-local', exported_at: Date.now(),
                note: '浏览器直开时的本地导出；不含账号凭证 / 服务端地址' }
      }, null, 2);
    }
  };

  /* ---------- 本地假世界 ---------- */
  var S = window.QM_OFFLINE_STATE = { state: null, log: [] };

  function defaultState() {
    var r = 30, c = 30, vp = null;
    try {
      if (window.ENGINE && typeof window.ENGINE.viewportOf === 'function') {
        vp = window.ENGINE.viewportOf(r, c);
      }
    } catch (e) { }
    if (!vp || !Array.isArray(vp.grid)) {
      vp = { r0: Math.max(0, r - 7), c0: Math.max(0, c - 7), grid: [] };
    }
    return {
      player: {
        accountId: 'offline-1', nick: '自测蛊师', phase: 'world',
        realm: '一转·初窍', aptitude: '乙等', power: 12, speed: 10,
        talentRate: 0.012, expBuffDays: 0, wineActive: false,
        gender: '男', village: '青茅山', lp: ['凡人', '蛊师'],
        hp: 100, hpMax: 100, zhenyuan: 50, zhenyuanMax: 50,
        exp: 0, expNeed: 100, stones: 0, merit: 0, leftYears: 60,
        seaRatio: 0.12, qiaoCap: 1, kai: {}, dead: false, canLevel: false,
        bag: [], logs: [], inventory: {}, guStock: {}, codexSeen: [],
        benming: null, guRefine: {}, refineJobs: [], refining: [],
        task: null, spar: null, regionFaction: '青茅山 · 离线自测',
        board: {}, viewport: vp, giftPool: [], giftItem: '开窍礼盒'
      },
      world: { onlineCount: 1, date: '离线 · 第 1 天', moon: '新月',
               refreshKey: 'offline', days: 1, currentMerit: 0 },
      tile: { r: r, c: c, name: '青茅山', players: [] },
      cfg: { columnsGuSell: [0, 10, 20, 30], encounterRates: {},
             kaiDotAdvanceMax: 1, kaiDotAdvancePerStep: 1,
             markColors: {}, mobPlaces: {}, placeTileMap: {}, places: {}, shopItems: {} },
      board: {}, viewport: vp
    };
  }

  function loadState() {
    var raw = store.get('state_v1');
    if (raw) {
      try {
        var o = JSON.parse(raw);
        if (o && o.player && o.world && o.tile && o.cfg) {
          S.state = o;
          if (o.tuning) for (var k in o.tuning) if (k in T) T[k] = o.tuning[k];
          return;
        }
      } catch (e) { }
    }
    S.state = defaultState();
  }
  function saveState() {
    if (!S.state) return;
    S.state.tuning = T;                 // 调参随存档一起导出，便于写「数值结论」
    try { store.set('state_v1', JSON.stringify(S.state)); } catch (e) { }
  }
  function logIntent(o) {
    var keep = {};
    ['type', 'r', 'c', 'target', 'skill', 'gu', 'num', 'dir'].forEach(function (k) {
      if (o[k] !== undefined) keep[k] = o[k];
    });
    keep.t = Date.now();
    S.log.push(keep);
    if (S.log.length > T.logLimit) S.log.shift();
  }
  function snapshotFrame() {
    return {
      type: 'snapshot',
      player: S.state.player, world: S.state.world, tile: S.state.tile,
      cfg: S.state.cfg, board: S.state.board || {},
      viewport: S.state.viewport, build_id: 'v0.1.5', offline: true
    };
  }

  /* ---------- 本地假服务端：只回执 + 刷新快照，不假装裁决 ---------- */
  function handle(o, deliver) {
    if (!o || typeof o !== 'object') return;
    var t = String(o.type || '');
    if (t === 'pong' || t === 'telemetry' || t === 'net_events_since' || t === 'net_full_sync') return;
    if (t === 'ping') { deliver({ type: 'pong', ct: Date.now() }); return; }

    logIntent(o);
    if (t === 'hello') {
      // 先发 build：前端 qmBuildCheck 按 base 比对，缺这帧会弹「服务端未上报版本」
      deliver({ type: 'build', build_id: 'v0.1.5', base: 'v0.1', patch: 5, intents_ok: true });
      deliver({ type: 'hello_ack', ok: true, accountId: o.account_id || 'offline-1', offline: true });
      deliver(snapshotFrame());
      saveState();
      return;
    }
    // 其余意图（battle_action / gu_refine / 地块点击 …）一律记日志 + 轻回执 +
    // 重发快照，保证 render / 动效 / 点击反馈链路每次都被真机跑到。
    deliver({ type: 'toast', msg: '[离线桩] ' + t + ' 已记录（' + S.log.length + '）', warn: false, ms: 1400 });
    deliver(snapshotFrame());
    saveState();
  }

  /* ---------- 本地 WebSocket 替身 ---------- */
  function OfflineSocket(url, protocols) {
    this.url = String(url || '');
    this.protocol = protocols || '';
    this.readyState = 0;
    this.bufferedAmount = 0;
    this.onopen = this.onmessage = this.onclose = this.onerror = null;
    this._ls = {};
    this._closed = false;
    var self = this;
    // 异步触发 onopen：让调用方先挂好 onopen / onmessage，也等 NET 模块完成接管
    setTimeout(function () {
      if (self._closed) return;
      self.readyState = 1;
      var e = { target: self };
      try { if (self.onopen) self.onopen(e); } catch (err) { }
      self._emit('open', e);
    }, 0);
  }
  OfflineSocket.CONNECTING = 0;
  OfflineSocket.OPEN = 1;
  OfflineSocket.CLOSING = 2;
  OfflineSocket.CLOSED = 3;
  OfflineSocket.prototype.addEventListener = function (t, f) {
    if (!this._ls[t]) this._ls[t] = [];
    this._ls[t].push(f);
  };
  OfflineSocket.prototype.removeEventListener = function (t, f) {
    var a = this._ls[t] || [];
    var i = a.indexOf(f);
    if (i >= 0) a.splice(i, 1);
  };
  OfflineSocket.prototype._emit = function (t, e) {
    var a = (this._ls[t] || []).slice();
    for (var i = 0; i < a.length; i++) { try { a[i].call(this, e); } catch (err) { } }
  };
  OfflineSocket.prototype._deliver = function (frame) {
    if (this._closed) return;
    var e = { data: JSON.stringify(frame), target: this };
    try { if (this.onmessage) this.onmessage(e); } catch (err) { }
    this._emit('message', e);
  };
  OfflineSocket.prototype.send = function (raw) {
    if (this._closed || this.readyState !== 1) return;
    var o = null;
    try { o = JSON.parse(String(raw)); } catch (e) { return; }
    var self = this;
    try { handle(o, function (frame) { self._deliver(frame); }); } catch (e) { }
  };
  OfflineSocket.prototype.close = function () {
    if (this._closed) return;
    this._closed = true;
    this.readyState = 3;
    var e = { target: this, code: 1000, reason: 'offline' };
    try { if (this.onclose) this.onclose(e); } catch (err) { }
    this._emit('close', e);
  };

  loadState();
  window.WebSocket = OfflineSocket;        // 唯一出网口子在此被截住

  /* ---------- 立绘 / 资源加载规范：路径与正式版共用，不绑死单机版 ---------- */
  window.QM_ART = {
    base: T.artBase,
    url: function (name) { return T.artBase + name; },
    get: function (name, cb) {
      var im = new Image();
      im.onload = function () { if (cb) cb(im); };
      im.onerror = function () { if (cb) cb(null); };   // 未铺量时静默回退，不炸 UI
      im.src = T.artBase + name;
      return im;
    },
    preload: function (list) {
      (list || []).forEach(function (n) { try { new Image().src = T.artBase + n; } catch (e) { } });
    }
  };

  /* ---------- 离线自测工具条：导出 / 导入 / 反馈 / 调参 ---------- */
  function el(tag, css, text) {
    var n = document.createElement(tag);
    if (css) n.style.cssText = css;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function btn(label, fn) {
    var b = el('button', 'padding:5px 8px;font-size:12px;border:1px solid #3a4a52;' +
      'background:#16232a;color:#dce8ee;border-radius:5px;cursor:pointer', label);
    b.type = 'button';
    b.onclick = fn;
    return b;
  }
  function toastLocal(msg) {
    try { if (window.toast) { window.toast(msg, false, 2200); return; } } catch (e) { }
    try { console.log('[offline] ' + msg); } catch (e) { }
  }

  function buildToolbar() {
    if (document.getElementById('qmOfflineBar')) return;
    var bar = el('div', 'position:fixed;right:8px;top:8px;z-index:2147483000;' +
      'max-width:330px;padding:9px 10px;background:rgba(10,18,22,.92);' +
      'border:1px solid #2f4a55;border-radius:9px;color:#dce8ee;' +
      'font:12px/1.55 system-ui,sans-serif;box-shadow:0 4px 18px rgba(0,0,0,.45)');
    bar.id = 'qmOfflineBar';
    bar.appendChild(el('div', 'font-weight:700;color:#7fd6c2;margin-bottom:6px',
      '蛊仙传 · 离线自测 offline-0.1'));

    var row = el('div', 'display:flex;flex-wrap:wrap;gap:5px;margin-bottom:6px');
    row.appendChild(btn('导出存档', function () {
      if (NAT && NAT.exportSave) { call('exportSave'); return; }
      // 浏览器直开：Blob 下载兜底
      try {
        var blob = new Blob([store.dump()], { type: 'application/json' });
        var a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'danji-offline-save-' + Date.now() + '.json';
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 3000);
      } catch (e) { toastLocal('导出失败：' + e); }
    }));
    row.appendChild(btn('导入存档', function () {
      if (NAT && NAT.importSave) { call('importSave'); return; }
      toastLocal('导入请用离线 APK 内的「导入存档」（系统文件选择器）');
    }));
    row.appendChild(btn('重置存档', function () {
      if (!window.confirm('清空本地存档与反馈，恢复初始自测现场？')) return;
      S.state = defaultState(); S.log = []; saveState();
      if (NAT && NAT.resetSave) call('resetSave');
      toastLocal('已重置，建议重新进入离线自测');
    }));
    row.appendChild(btn('操作日志', function () {
      var tail = S.log.slice(-20).map(function (x) {
        return new Date(x.t).toLocaleTimeString() + ' ' + x.type;
      }).join('\n');
      window.alert('最近操作（共 ' + S.log.length + ' 条）\n\n' + (tail || '（空）'));
    }));
    row.appendChild(btn('调数值', function () {
      var k = window.prompt('调参键（hitFlashMs / cameraShakeMs / moveAnimMs / attackWindupMs / comboWindowMs / dropCurve）');
      if (!k || !(k in T)) return;
      var v = window.prompt('新值（dropCurve 用逗号分隔）', String(T[k]));
      if (v === null) return;
      var nv = (k === 'dropCurve') ? v.split(',').map(Number) : Number(v);
      if (window.QM_OFFLINE_TUNE(k, nv)) toastLocal(k + ' → ' + JSON.stringify(nv));
    }));
    bar.appendChild(row);

    var tip = el('div', 'color:#8fa6b0;margin-bottom:6px',
      '每轮反馈三条（录屏辅助）· 保存后随存档一起导出');
    bar.appendChild(tip);
    var ids = ['qmFbWorst', 'qmFbBest', 'qmFbNum'];
    var labels = ['最别扭的操作', '最爽的一击', '想改的数值'];
    labels.forEach(function (lb, i) {
      var inp = document.createElement('input');
      inp.id = ids[i]; inp.placeholder = lb;
      inp.style.cssText = 'width:100%;box-sizing:border-box;margin:2px 0;padding:4px 6px;' +
        'font-size:12px;background:#0d171c;color:#dce8ee;border:1px solid #2f4a55;border-radius:4px';
      bar.appendChild(inp);
    });
    bar.appendChild(btn('保存本轮反馈', function () {
      var one = {
        t: Date.now(),
        worst: (document.getElementById('qmFbWorst') || {}).value || '',
        best: (document.getElementById('qmFbBest') || {}).value || '',
        number: (document.getElementById('qmFbNum') || {}).value || '',
        tuning: JSON.parse(JSON.stringify(T)),
        recentLog: S.log.slice(-10)
      };
      store.feedback(one);
      ids.forEach(function (id) { var e = document.getElementById(id); if (e) e.value = ''; });
      toastLocal('本轮反馈已存档 · 记得录屏');
    }));
    document.body.appendChild(bar);
  }

  function bootUI() {
    try {
      var u = document.getElementById('url');
      if (u) {
        u.value = 'offline://local';
        u.setAttribute('placeholder', '离线自测 · 无服务器');
        u.setAttribute('readonly', 'readonly');
        u.disabled = true;
      }
      var tip = document.getElementById('qm3lUrlTip');
      if (tip) tip.textContent = '离线自测 · 不连 8787 / 不拉热更 / 不初始化 TapSDK';
      var reset = document.getElementById('qm3lUrlReset');
      if (reset) reset.style.display = 'none';
      var connect = document.getElementById('connect');
      if (connect) connect.textContent = '进入离线自测';
      var code = document.getElementById('code');
      if (code) { code.value = 'OFFLINE'; code.setAttribute('placeholder', '离线包无需邀请码'); }
      // 预填自建入口：点一下「进入离线自测」即出地图，不用每轮重填账号密码
      var pre = { aid: 'offline', pass: 'offline', nick: '自测蛊师', birth: '2000-01-01' };
      Object.keys(pre).forEach(function (id) {
        var e = document.getElementById(id);
        if (e && !e.value) e.value = pre[id];
      });
      buildToolbar();
    } catch (e) { }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootUI);
  } else {
    bootUI();
  }
  window.addEventListener('beforeunload', function () { try { saveState(); } catch (e) { } });
})();
