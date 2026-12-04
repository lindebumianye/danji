/* =========================================================================
 * offline-shim.js —— 蛊仙传 · 纯离线单机公测驱动层（offline/selftest 分支）
 *
 * 长连接 / 热更 / 第三方登录 / 埋点 / 重连脚本已整体删除，不创建任何连接替身。
 * 本层只做纯本地的事：
 *   ① QM_OFFLINE.intent()：client.html 的 send() 指向它，意图只记日志、刷本地快照；
 *   ② QM_OFFLINE.start()：送本地快照进 window.QM_RENDER_FRAME()，沿用既有 UI；
 *   ③ 存档 / 导出导入 / 三条反馈 / 调参表 / 152 张立绘索引；
 *   ④ 公测向：本机 Bug 缓冲（window.onerror、资源失败、未处理 Promise）+
 *      「导出 Bug 报告」——**只有用户主动点击才生成文件，绝不自动发送**。
 *
 *   ⑤ offline-0.4 修复：移动意图真正改本地快照（出生点改到地形丰富的青茅山）、
 *      空对象 guRefine 不再误弹炼化浮层、反馈面板可收缩可拖动、Bug 报告带诊断字段。
 *
 *   ⚠ 本地快照是「自测桩」，不是线上裁决复刻：战斗结果 / 掉落 / 境界推进
 *     不按线上规则运算。数值结论须在正式工程复验，回流时只回结论不搬代码。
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
  function callVoid(name) {
    try { if (NAT && typeof NAT[name] === 'function') NAT[name](); } catch (e) { }
  }

  var isAsset = /^file:/.test(window.location.protocol)
             && /\/android_asset\//.test(window.location.pathname || '');
  var OFFLINE = (call('isOffline', false) === true) || isAsset;
  if (!OFFLINE) return;          // 非本包环境（例如直接浏览器打开）整段不生效
  window.QM_OFFLINE_READY = true;

  /* ---------- 诊断可观测性（纯本地计算，不采集、不上报） ----------
     client.html 的 QM_RENDER_FRAME 每收一帧调一次 QM_DIAG.frame()；
     Bug 报告导出时 QM_DIAG.snapshot() 把帧数 / readyState / 容器尺寸 /
     canvas 尺寸 / 资源失败清单写进 meta，避免下一份报告仍是盲的。 */
  var D = window.QM_DIAG = {
    renderFrameCount: 0,
    lastFrameTs: 0,
    lastFrameType: '',
    frame: function (m) {
      D.renderFrameCount++;
      D.lastFrameTs = Date.now();
      D.lastFrameType = (m && m.type) || '';
    },
    containers: function () {
      var ids = ['login','world','kai','mapGrid','panel','tilebar','miniWrap',
                 'qmOfflineBar','refineBar','cxDetail','modal','log','mapTitle',
                 'tbName','tbDesc','status'];
      return ids.map(function (id) {
        var e = null; try { e = document.getElementById(id); } catch (x) { }
        if (!e) return { id: id, exists: false, display: 'missing', w: 0, h: 0 };
        var cs = {}; try { cs = window.getComputedStyle ? window.getComputedStyle(e) : {}; } catch (x) { }
        var rc = {}; try { rc = e.getBoundingClientRect ? e.getBoundingClientRect() : {}; } catch (x) { }
        return {
          id: id, exists: true,
          display: cs.display || e.style.display || '',
          w: Math.round(rc.width || e.clientWidth || 0),
          h: Math.round(rc.height || e.clientHeight || 0),
          x: Math.round(rc.left || 0), y: Math.round(rc.top || 0),
          children: e.children ? e.children.length : 0,
          hidden: !!e.hidden
        };
      });
    },
    canvases: function () {
      return ['miniMap', 'bmCanvas'].map(function (id) {
        var e = null; try { e = document.getElementById(id); } catch (x) { }
        if (!e) return { id: id, exists: false };
        var cs = {}; try { cs = window.getComputedStyle ? window.getComputedStyle(e) : {}; } catch (x) { }
        var rc = {}; try { rc = e.getBoundingClientRect ? e.getBoundingClientRect() : {}; } catch (x) { }
        return { id: id, exists: true, width: e.width || 0, height: e.height || 0,
                 clientWidth: e.clientWidth || 0, clientHeight: e.clientHeight || 0,
                 rectW: Math.round(rc.width || 0), rectH: Math.round(rc.height || 0),
                 cssWidth: e.style.width || '', cssHeight: e.style.height || '',
                 display: cs.display || '' };
      });
    },
    resourceFailures: function () {
      var out = [], seen = {}, add = function (tag, src, t) {
        var k = tag + '|' + src; if (seen[k]) return; seen[k] = 1;
        out.push({ tag: tag, src: src, t: t || 0 });
      };
      var e = window.__QM_EARLY;
      if (e && e.resFailures) e.resFailures.forEach(function (x) { add(x.tag, x.src, x.t); });
      (window.QM_OFFLINE_BUGS || []).forEach(function (b) {
        if (b && b.kind === 'resource') add(b.tag || '', b.src || '', b.earlyTs || b.t);
      });
      return out;
    },
    anim: function () {
      /* 运行时才访问 A（QM_ANIM 在本对象之后定义），避免初始化顺序问题 */
      var a = window.QM_ANIM;
      if (!a) return null;
      return {
        running: a.running, privacyOk: a.privacyOk, hidden: a.hidden,
        animFrames: a.animFrames, posFrom: a.from, posTo: a.to, posNow: a.posNow,
        pathLen: a.path.length, durationMs: a.duration,
        frameIntervalMs: a.last ? a.last.frameIntervalMs : 0,
        last: a.last, history: a.history.slice(), fx: {
          flashMs: a.fx.flashMs, shakeMs: a.fx.shakeMs, windupMs: a.fx.windupMs
        }
      };
    },
    snapshot: function () {
      var e = window.__QM_EARLY;
      return {
        renderFrameCount: D.renderFrameCount,
        lastFrameTs: D.lastFrameTs,
        lastFrameType: D.lastFrameType,
        readyState: document.readyState,
        earlyStartedAt: e ? e.startedAt : 0,
        earlyErrors: e ? (e.errors || []).slice() : [],
        earlyRejections: e ? (e.rejections || []).slice() : [],
        earlyReadyStates: e ? (e.readyStates || []).slice() : [],
        containers: D.containers(),
        canvases: D.canvases(),
        resourceFailures: D.resourceFailures(),
        anim: D.anim(),
        toolbar: window.QM_BAR_STATE ? window.QM_BAR_STATE() : null
      };
    }
  };

  /* ---------- 兼容 stub：删掉版本契约 / 原生信息脚本后，别让残留调用抛错 ---------- */
  window.QM_BUILD_SEEN = true;
  window.qmBuildCheck = function () { };
  window.qmBuildWarn = function () { };
  window.QM_VSYNC_INFO = window.QM_VSYNC_INFO || { fps: 0, slow: 0, ts: 0, updates: 0 };
  window.QM_VSYNC = function (d) {
    try {
      window.QM_VSYNC_INFO.fps = Number(d.fps) || 0;
      window.QM_VSYNC_INFO.slow = Number(d.slow) || 0;
      window.QM_VSYNC_INFO.ts = Number(d.ts) || 0;
      window.QM_VSYNC_INFO.updates++;
      /* native 每秒汇总一次仅作观测；动画主驱动是 requestAnimationFrame，
         它本身由系统 Choreographer / VSYNC 对齐，不重复驱动、不常驻耗电。 */
      window.QM_VSYNC_INFO.lastNativeTs = Number(d.ts) || 0;
    } catch (e) { }
  };

  /* ---------- 自测调参表：所有「想改的数值」先在这里试，结论再回流 ---------- */
  var T = window.QM_OFFLINE_TUNING = {
    hitFlashMs:      120,   // 点击 / 命中反馈闪烁
    cameraShakeMs:   180,   // 镜头轻震时长
    moveAnimMs:      220,   // 地块移动动效
    attackWindupMs:  260,   // 技能前摇（结论项，不代表线上裁决）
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
        meta: { edition: 'offline-beta', exported_at: Date.now(),
                note: '本机导出；不含账号凭证 / 地址 / 签名信息' }
      }, null, 2);
    }
  };

  /* ---------- 本地快照（沿用起点快照的字段结构，供既有 render() 直接消费） ---------- */
  var S = window.QM_OFFLINE_STATE = { state: null, log: [] };

  function defaultState() {
    /* 出生点从 (30,30) 改到青茅山寨 (80,120)。
       (30,30) 用 ENGINE.viewportOf 取到的是 15×15 全「草地」，地图当然一片空；
       (80,120) 有寨墙 / 竹林 / 路 / 草地 / 竹林深处 / 青茅山 / 醉肆 共 7 种地形。
       只改离线桩数据，engine.js 同源规则一行不动。 */
    var E = window.ENGINE;
    var r = 80, c = 120, vp = null, tileName = '青茅山';
    try {
      if (E && typeof E.viewportOf === 'function') vp = E.viewportOf(r, c);
      if (E && typeof E.tileWorld === 'function') tileName = E.tileWorld(r, c) || '青茅山';
    } catch (e) { }
    if (!vp || !Array.isArray(vp.grid)) {
      vp = { r0: Math.max(0, r - 7), c0: Math.max(0, c - 7), grid: [] };
    }
    var cols = (E && E.WORLD && E.WORLD.cols) || 400;
    var rows = (E && E.WORLD && E.WORLD.rows) || 300;
    /* 已探索位图：mmExplored 按 (r*cols+c) 索引，每 int 存 32 格。
       点亮出生点周围一片，小地图不再是纯黑雾。 */
    var words = Math.ceil(rows * cols / 32), expl = new Array(words);
    for (var wi = 0; wi < words; wi++) expl[wi] = 0;
    for (var rr = r - 15; rr <= r + 15; rr++) {
      for (var cc = c - 20; cc <= c + 20; cc++) {
        if (rr < 0 || cc < 0 || rr >= rows || cc >= cols) continue;
        var idx = rr * cols + cc, w = idx >>> 5, bit = idx & 31;
        expl[w] = (expl[w] || 0) | (1 << bit);
      }
    }
    return {
      player: {
        accountId: 'offline-1', nick: '公测蛊师', phase: 'world',
        realm: '一转·初窍', aptitude: '乙等', power: 12, speed: 10,
        talentRate: 0.012, expBuffDays: 0, wineActive: false,
        gender: '男', village: '青茅山', lp: ['凡人', '蛊师'],
        hp: 100, hpMax: 100, zhenyuan: 50, zhenyuanMax: 50,
        exp: 0, expNeed: 100, stones: 0, merit: 0, leftYears: 60,
        seaRatio: 0.12, qiaoCap: 1, kai: {}, dead: false, canLevel: false,
        bag: [], inventory: {}, guStock: {}, codexSeen: [],
        /* 关键：null 而不是 {}。空对象是 truthy，会让 renderRefineBar()
           误判「炼化中」并弹出 z-index 13200 的假进度条盖住整个界面。 */
        guRefine: null, refineJobs: [], refining: [],
        viewport: vp, explored: expl,
        marks: [
          { r: r - 2, c: c + 1, kind: '资源', text: '本地标记 · 资源' },
          { r: r + 2, c: c - 2, kind: '任务', text: '本地标记 · 委托' },
          { r: r - 3, c: c - 3, kind: '其他', text: '本地标记' }
        ],
        task: { name: '单机演示委托', event: { r: r, c: c + 1, done: false } },
        logs: [
          '单机公测包 offline-0.4 已就绪（逐格移动已开）',
          '点地图格可移动；工具条可收缩、可拖动',
          '图鉴含 152 张蛊虫立绘；所有数据仅存本机'
        ],
        benming: null,
        spar: null, regionFaction: '青茅山 · 单机公测',
        board: {}, giftPool: [], giftItem: '开窍礼盒'
      },
      world: { onlineCount: 1, date: '单机 · 第 1 天', moon: '新月',
               refreshKey: 'offline', days: 1, currentMerit: 0 },
      tile: { r: r, c: c, name: tileName, players: [] },
      cfg: { columnsGuSell: [0, 10, 20, 30],
             encounterRates: { normal: 0.40, boss: 0.15, bamboo: { '竹林': 0.25 } },
             kaiDotAdvanceMax: 1, kaiDotAdvancePerStep: 1,
             markColors: { '资源': '#e8c46a', '危险': '#e0685f', '任务': '#6fa8dc', '其他': '#9aa39b' },
             mobPlaces: {}, placeTileMap: {}, places: {}, shopItems: {},
             worldCols: cols, worldRows: rows },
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
      viewport: S.state.viewport, offline: true
    };
  }
  function emitFrame(frame, retry) {
    if (typeof window.QM_RENDER_FRAME === 'function') {
      try { window.QM_RENDER_FRAME(frame); } catch (e) {
        try { console.warn('[offline] 渲染帧失败：' + e); } catch (x) { }
      }
      return;
    }
    if (retry < 5) setTimeout(function () { emitFrame(frame, retry + 1); }, 80);
  }
  function renderFrame(retry) { emitFrame(snapshotFrame(), retry); }

  /* ================= offline-0.4：本地补间动画（rAF / VSYNC 对齐） =================
     修复前：一次 move_path 意图只画 1 帧（直接赋值新位置），角色「瞬移」；
     T.moveAnimMs / hitFlashMs / cameraShakeMs / attackWindupMs 只有数值、
     没有任何逐帧消费。用户判据：renderFrameCount ≈ 意图数 + 首帧。

     现在：
       · posFrom→posTo 先用 Bresenham 展开成**逐格路径**（绝不一步跨 9 格）；
       · 在 moveAnimMs 窗口内用 requestAnimationFrame 做 ease 插值，
         每帧重算 viewport / tile 并调 renderFrame() → render() 真正重绘；
       · 窗口结束 cancel 掉 rAF，空闲零帧；页面隐藏或隐私未同意不启动；
       · hitFlashMs / cameraShakeMs / attackWindupMs 也各自在窗口内被消费。
     WebView 的 rAF 由系统 Choreographer 驱动，等价于 native VSYNC 逐帧，
     因此不需要改动 MainActivity 的每秒汇总观测逻辑。 */
  var A = window.QM_ANIM = {
    running: false,
    privacyOk: false,          // 只有 QM_OFFLINE.start()（隐私同意后）才置 true
    hidden: false,
    from: null, to: null, posNow: null,
    path: [],                  // 逐格路径（含起点）
    startTs: 0, duration: 220,
    animFrames: 0, frameTs: [],
    last: null, history: [],   // 最近一次 / 最近 8 次移动记录
    fx: { flashMs: 0, shakeMs: 0, windupMs: 0 }
  };
  var wids = [];               // 所有在跑的窗口句柄，用于统一 cancel

  function easeInOut(p) { return p < 0.5 ? 2*p*p : 1 - Math.pow(-2*p+2, 2)/2; }

  /** from→to 按格展开（Bresenham），路径里每一格都是相邻格。 */
  function gridPath(r0, c0, r1, c1) {
    var out = [{ r: r0, c: c0 }];
    var dr = Math.abs(r1-r0), dc = Math.abs(c1-c0);
    var sr = r0 < r1 ? 1 : -1, sc = c0 < c1 ? 1 : -1;
    var err = dr - dc, r = r0, c = c0, guard = 0;
    while ((r !== r1 || c !== c1) && guard++ < 512) {
      var e2 = 2 * err;
      if (e2 > -dc) { err -= dc; r += sr; }
      if (e2 < dr)  { err += dr; c += sc; }
      out.push({ r: r, c: c });
    }
    return out;
  }
  function pathPassable(path) {
    var E = window.ENGINE;
    if (!E || !E.passableWorld) return true;
    for (var i = 1; i < path.length; i++) {
      try { if (!E.passableWorld(path[i].r, path[i].c, false)) return false; }
      catch (e) { return false; }
    }
    return true;
  }
  /** 把当前插值位置写回本地快照；viewport 每帧跟着中心格重算，屏幕可见逐格移动。 */
  function applyPos(r, c, fr, fc) {
    var E = window.ENGINE, st = S.state;
    if (!st) return;
    st.tile.r = r; st.tile.c = c;
    try {
      st.tile.name = (E && E.tileWorld ? E.tileWorld(r, c) : '') || st.tile.name || '草地';
    } catch (e) { }
    var vp = null;
    try { vp = E && E.viewportOf ? E.viewportOf(r, c) : null; } catch (e) { }
    if (vp && Array.isArray(vp.grid)) { st.player.viewport = vp; st.viewport = vp; }
    A.posNow = { r: fr, c: fc };
  }
  function mapGridEl() {
    try { return document.getElementById('mapGrid'); } catch (e) { return null; }
  }
  function addFx(cls) { var g = mapGridEl(); if (g) g.classList.add(cls); }
  function delFx(cls) { var g = mapGridEl(); if (g) g.classList.remove(cls); }
  function clearFx() {
    var g = mapGridEl(); if (!g) return;
    g.classList.remove('qm-anim-moving', 'qm-hit-flash', 'qm-shake', 'qm-windup');
  }

  /** 统一窗口驱动：只在自己的窗口内跑 rAF，窗口结束即停，绝非常驻循环。 */
  function runWindow(ms, onFrame, onEnd) {
    if (!A.privacyOk || A.hidden) { if (onEnd) onEnd(true); return; }
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var n = 0, id = null;
    function nowMs() {
      return (window.performance && performance.now) ? performance.now() : Date.now();
    }
    function step() {
      if (A.hidden) { if (onEnd) onEnd(true); return; }
      var p = Math.min(1, (nowMs() - t0) / Math.max(1, ms));
      n++;
      if (onFrame) onFrame(easeInOut(p), p, n);
      if (p >= 1) { if (onEnd) onEnd(false); return; }
      id = window.requestAnimationFrame ? window.requestAnimationFrame(step) : setTimeout(step, 16);
      wids.push(id);
    }
    id = window.requestAnimationFrame ? window.requestAnimationFrame(step) : setTimeout(step, 16);
    wids.push(id);
  }
  function cancelWindows() {
    wids.forEach(function (id) {
      try { if (window.cancelAnimationFrame) window.cancelAnimationFrame(id); } catch (e) { }
      try { clearTimeout(id); } catch (e) { }
    });
    wids.length = 0;
  }

  /** 消费 hitFlashMs：点击反馈闪烁（一次性定时器，不是循环）。 */
  function fxFlash(ms) {
    A.fx.flashMs = ms;
    var g = mapGridEl();
    if (g) { try { g.style.setProperty('--qm-flash-ms', ms + 'ms'); } catch (e) { } }
    addFx('qm-hit-flash');
    setTimeout(function () { delFx('qm-hit-flash'); }, ms);
  }
  /** 消费 cameraShakeMs：镜头轻震窗口。 */
  function fxShake(ms) {
    A.fx.shakeMs = ms;
    var g = mapGridEl();
    if (g) { try { g.style.setProperty('--qm-shake-ms', ms + 'ms'); } catch (e) { } }
    addFx('qm-shake');
    setTimeout(function () { delFx('qm-shake'); }, ms);
  }
  /** 消费 attackWindupMs：攻击类意图的前摇窗口，窗口内逐帧重绘。 */
  function fxWindup(ms) {
    A.fx.windupMs = ms;
    addFx('qm-windup');
    runWindow(ms, function (ep, raw, n) {
      if (n % 2 === 0) renderFrame(0);       // 前摇窗口内确实有逐帧消费
    }, function () { delFx('qm-windup'); });
  }

  /** 启动一次逐格移动；新意图会从当前插值格重新规划，不排队、不卡死。 */
  function startMove(r, c) {
    var st = S.state;
    if (!st || !st.tile || !A.privacyOk || A.hidden) return;
    var to = { r: +r, c: +c };
    if (!isFinite(to.r) || !isFinite(to.c)) return;
    var from = A.posNow
      ? { r: Math.round(A.posNow.r), c: Math.round(A.posNow.c) }
      : { r: +st.tile.r, c: +st.tile.c };
    var path = gridPath(from.r, from.c, to.r, to.c);
    if (path.length > 1 && !pathPassable(path)) {
      toastLocal('路径上有不可通行地格，已取消移动');
      renderFrame(0);
      return;
    }
    stopMove();                              // 打断上一次移动
    A.from = from; A.to = to; A.path = path;
    A.duration = Math.max(60, +T.moveAnimMs || 220);
    A.startTs = Date.now(); A.animFrames = 0; A.frameTs = [];
    A.running = true;
    fxFlash(Math.max(16, +T.hitFlashMs || 120));
    fxShake(Math.max(16, +T.cameraShakeMs || 180));
    addFx('qm-anim-moving');
    runWindow(A.duration, function (ep) {
      var idx = ep * (A.path.length - 1);
      var i0 = Math.min(A.path.length - 1, Math.floor(idx));
      var frac = idx - i0;
      var p0 = A.path[i0], p1 = A.path[Math.min(A.path.length - 1, i0 + 1)] || p0;
      var fr = p0.r + (p1.r - p0.r) * frac;
      var fc = p0.c + (p1.c - p0.c) * frac;
      applyPos(Math.round(fr), Math.round(fc), fr, fc);
      renderFrame(0);                        // ← 每帧真正调 render()
      A.animFrames++;
      A.frameTs.push(Date.now());
    }, finishMove);
  }
  function finishMove(aborted) {
    var st = S.state, p = st && st.player, w = st && st.world;
    if (!st || !A.to) { A.running = false; return; }
    var r = A.to.r, c = A.to.c;
    applyPos(r, c, r, c);
    renderFrame(0);                          // 落定帧
    A.animFrames++; A.frameTs.push(Date.now());
    /* 天数 / 探索 / 日志只在动画结束时落定一次，不随插值帧反复写 */
    try {
      w.days = (+w.days || 1) + 0.05;
      w.date = '单机 · 第 ' + Math.floor(w.days) + ' 天';
      var cols = (st.cfg && st.cfg.worldCols) || 400;
      var arr = p.explored || (p.explored = []);
      for (var dr = -3; dr <= 3; dr++) for (var dc = -3; dc <= 3; dc++) {
        var rr = r + dr, cc = c + dc;
        if (rr < 0 || cc < 0 || cc >= cols) continue;
        var id = rr * cols + cc, wi = id >>> 5, bit = id & 31;
        arr[wi] = (arr[wi] || 0) | (1 << bit);
      }
    } catch (e) { }
    if (!Array.isArray(p.logs)) p.logs = [];
    p.logs.push('移动到 r' + r + ' c' + c + ' · ' + st.tile.name);
    if (p.logs.length > 30) p.logs.shift();
    var intervals = [];
    for (var i = 1; i < A.frameTs.length; i++) intervals.push(A.frameTs[i] - A.frameTs[i - 1]);
    var sum = 0; for (var k = 0; k < intervals.length; k++) sum += intervals[k];
    var avg = intervals.length ? Math.round(sum / intervals.length * 10) / 10 : 0;
    A.last = {
      type: 'move', posFrom: A.from, posTo: A.to, pathLen: A.path.length,
      animFrames: A.animFrames, durationMs: A.duration,
      frameIntervalMs: avg, frameIntervalsMs: intervals,
      aborted: !!aborted, ts: Date.now()
    };
    A.history.push(A.last); if (A.history.length > 8) A.history.shift();
    A.running = false;
    clearFx();
    saveState();
    toastLocal('[本地] 逐格移动 r' + A.from.r + ',' + A.from.c +
               ' → r' + r + ',' + c + ' · ' + A.animFrames + ' 帧 / ' + A.duration + 'ms');
  }
  function stopMove() {
    if (A.running) { cancelWindows(); A.running = false; }
    clearFx();
  }
  /* 页面隐藏：立刻停帧并把角色直接落定到 posTo，不留在中间格 */
  try {
    document.addEventListener('visibilitychange', function () {
      A.hidden = !!document.hidden;
      if (A.hidden && A.running) { stopMove(); finishMove(true); }
    });
  } catch (e) { }


  /* 本地图鉴：数据来自 art/gu_index.js（152 张蛊虫立绘），不走任何请求。
     过滤条件与既有 askCodex() 一致：转数 OR / 流派 OR / 组间 AND / 名称关键词。 */
  function codexFrame(q) {
    var list = (window.GU_ART_LIST ? window.GU_ART_LIST() : []);
    var kind = String((q && q.kind) || '蛊虫');
    var zhuan = (q && q.zhuan) || [], schools = (q && q.schools) || [];
    var kw = String((q && q.q) || '').trim();
    var arr = list.filter(function (x) {
      if (zhuan.length && zhuan.indexOf(x.r) < 0) return false;
      if (schools.length) {
        var hit = schools.some(function (s) {
          return x.dao === s || String(x.dao || '').split(/[／\/]/)[0] === s;
        });
        if (!hit) return false;
      }
      if (kw && String(x.n).indexOf(kw) < 0 && String(x.dao).indexOf(kw) < 0) return false;
      return true;
    }).map(function (x) {
      return {
        名称: x.n, 转数: x.r, 流派: x.dao || '待校订', 描述: '',
        形态: x.shape || '', 已获得: true,
        立绘: (window.QM_ART ? window.QM_ART.url(x.f) : ('art/' + x.f))
      };
    });
    return { type: 'codex', kind: kind, items: arr,
             total: list.length, count: arr.length, columns: 8, offline: true };
  }
  /* offline-0.4：移动改为 rAF 逐格补间。
     修复前 intent() 只 logIntent + 重发同一份快照，r/c 日志在变但
     tile / viewport 永远不动，于是「点了有反应、屏幕没变化」。 */
  /** 兼容入口：真正的逐格驱动在 QM_ANIM.startMove()；保留函数名便于回流与自检。 */
  function moveLocal(r, c) { startMove(r, c); }

  function toastLocal(msg) {
    try { if (window.toast) { window.toast(msg, false, 1600); return; } } catch (e) { }
    try { console.log('[offline] ' + msg); } catch (x) { }
  }

  /* ---------- 本机 Bug 采集（仅本地缓冲，绝不自动上报） ----------
     公测期间靠它收集崩溃线索：错误 / 资源失败 / 未处理 Promise 只写进本机
     SharedPreferences（或 localStorage），测试者主动导出 JSON 后手动回传。 */
  var BUG_LIMIT = 200;
  var BUGS = window.QM_OFFLINE_BUGS = [];
  try {
    var savedBugs = JSON.parse(store.get('buglog_v1') || '[]');
    if (Array.isArray(savedBugs)) BUGS.push.apply(BUGS, savedBugs.slice(-BUG_LIMIT));
  } catch (e) { }
  function pushBug(b) {
    try {
      b.t = Date.now();
      BUGS.push(b);
      if (BUGS.length > BUG_LIMIT) BUGS.shift();
      store.set('buglog_v1', JSON.stringify(BUGS));
    } catch (e) { }
  }
  /* 把 head 里 qmEarlyDiag 抓到的早期错误 / 资源失败 / rejection 合并进本机缓冲，
     之后置 handed=true，避免与下方监听重复记录。 */
  (function mergeEarly() {
    var e = window.__QM_EARLY;
    if (!e || e.handed) return;
    e.handed = true;
    (e.errors || []).forEach(function (x) {
      pushBug({ kind: 'error', early: true, earlyTs: x.t, msg: x.msg, src: x.src,
                line: x.line, col: x.col, stack: x.stack });
    });
    (e.rejections || []).forEach(function (x) {
      pushBug({ kind: 'rejection', early: true, earlyTs: x.t, msg: x.msg, stack: x.stack });
    });
    (e.resFailures || []).forEach(function (x) {
      pushBug({ kind: 'resource', early: true, earlyTs: x.t, tag: x.tag, src: x.src });
    });
  })();

  window.addEventListener('error', function (ev) {
    var t = ev.target;
    if (t && t.tagName && (t.tagName === 'IMG' || t.tagName === 'SCRIPT')) {
      pushBug({ kind: 'resource', tag: t.tagName, src: String(t.src || '') });
      return;
    }
    pushBug({ kind: 'error', msg: String(ev.message || ''), src: String(ev.filename || ''),
              line: ev.lineno || 0, col: ev.colno || 0,
              stack: ev.error && ev.error.stack ? String(ev.error.stack).slice(0, 1200) : '' });
  }, true);
  window.addEventListener('unhandledrejection', function (ev) {
    var r = ev.reason;
    pushBug({ kind: 'rejection', msg: String((r && r.message) || r || ''),
              stack: r && r.stack ? String(r.stack).slice(0, 1200) : '' });
  });

  /* ---------- 纯本地意图分发（全局唯一 send 落点，无任何连接对象） ---------- */
  var api = window.QM_OFFLINE = {
    version: 'offline-0.4',
    start: function () {
      /* 隐私门控「同意并进入」后才置 true；未同意时 QM_ANIM 一律不启动 rAF */
      A.privacyOk = true;
      try {
        var n = document.getElementById('nick');
        if (n && n.value && S.state && S.state.player) S.state.player.nick = n.value.trim();
      } catch (e) { }
      renderFrame(0);
      saveState();
      try {
        var st = document.getElementById('status');
        if (st) st.textContent = '单机公测 · 本地快照 · 无服务器';
      } catch (e) { }
    },
    intent: function (o) {
      if (!o || typeof o !== 'object') return false;
      logIntent(o);
      if (o.type === 'codex_query') {
        emitFrame(codexFrame(o), 0);        // 图鉴：直接给本地 152 条立绘数据
      } else if (o.type === 'move_path' && o.r != null && o.c != null) {
        moveLocal(+o.r, +o.c);              // rAF 逐格补间 → 220ms 内多帧可见过程
      } else {
        /* 攻击 / 技能 / 切磋类意图：消费 attackWindupMs，窗口内逐帧重绘。
           离线桩没有战斗裁决，这里只跑表现层前摇并留诊断，不伪造战斗结果。 */
        if (/(attack|skill|fight|spar|battle|use_gu)/i.test(String(o.type || '')))
          fxWindup(Math.max(16, +T.attackWindupMs || 260));
        renderFrame(0);                     // 其余意图让 UI / 动效 / 点击反馈链路跑一遍
        toastLocal('[本地] ' + String(o.type || 'intent') + ' 已记录（' + S.log.length + '）');
      }
      saveState();
      return true;
    },
    state: function () { return S.state; },
    log: function () { return S.log.slice(); },
    reset: function () {
      S.state = defaultState(); S.log = []; saveState();
      callVoid('resetSave');
      renderFrame(0);
      toastLocal('本地现场已重置');
    },
    dump: function () { return store.dump(); },
    /** 公测 Bug 报告：纯本机数据，导出后由测试者手动回传，不含任何设备标识符。 */
    bugReport: function () {
      var dev = {};
      try { dev = JSON.parse(call('getDeviceInfo', '{}') || '{}') || {}; } catch (e) { }
      var fb = [];
      try { fb = JSON.parse(store.get('feedback') || '[]') || []; } catch (e) { }
      var diag = {};
      try { diag = (window.QM_DIAG && window.QM_DIAG.snapshot) ? window.QM_DIAG.snapshot() : {}; }
      catch (e) { diag = { error: String(e) }; }
      /* offline-0.4：一眼看出「220ms 里画了 13 帧」还是「只画了 1 帧」。
         animFrames / posFrom / posTo / frameIntervalMs 为本轮要求新增的诊断项。 */
      var L = A.last || {};
      return JSON.stringify({
        meta: { edition: 'offline-beta', version: api.version, exported_at: Date.now(),
                device: dev, bug_count: BUGS.length, log_count: S.log.length,
                renderFrameCount: D.renderFrameCount, lastFrameTs: D.lastFrameTs,
                lastFrameType: D.lastFrameType,
                readyState: document.readyState,
                animFrames: L.animFrames || 0,
                posFrom: L.posFrom || null,
                posTo: L.posTo || null,
                frameIntervalMs: L.frameIntervalMs || 0,
                frameIntervalsMs: L.frameIntervalsMs || [],
                animDurationMs: L.durationMs || A.duration,
                animPathLen: L.pathLen || 0,
                animAborted: !!L.aborted,
                animHistory: A.history.slice(),
                tuningConsumed: {
                  moveAnimMs: A.duration, hitFlashMs: A.fx.flashMs,
                  cameraShakeMs: A.fx.shakeMs, attackWindupMs: A.fx.windupMs
                },
                diagnostics: diag,
                note: '本机导出；不含设备标识符，需由测试者手动回传给项目方' },
        bugs: BUGS.slice(),
        recent_log: S.log.slice(-60),
        feedback: fb.slice(-20),
        tuning: JSON.parse(JSON.stringify(T))
      }, null, 2);
    },
    clearBugs: function () {
      BUGS.length = 0;
      store.set('buglog_v1', '[]');
      toastLocal('本机错误日志已清空');
    }
  };

  /* ---------- 立绘 / 资源加载规范：路径为相对 art/，回流正式工程可直接复用 ---------- */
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
    },
    /* 真机自检：逐个加载，回调 {ok,total}；缺图不抛异常，只在结果里体现 */
    verify: function (files, cb) {
      var list = (files && files.length) ? files
        : ['gu_y1_001.webp', 'gu_y1_018.webp', 'gu_y2_001.webp', 'gu_y2_104.webp'];
      var done = 0, ok = 0, total = list.length;
      list.forEach(function (f) {
        var im = new Image();
        im.onload = function () { done++; ok++; if (done === total && cb) cb({ ok: ok, total: total }); };
        im.onerror = function () { done++; if (done === total && cb) cb({ ok: ok, total: total }); };
        im.src = T.artBase + f;
      });
      if (!total && cb) cb({ ok: 0, total: 0 });
    }
  };

  /* ---------- 离线自测工具条：导出 / 导入 / 反馈 / 调参 ---------- */
  /* ---------- 公测反馈面板：默认收缩 / 可展开 / 可拖动 / 位置记忆 ----------
     修复前：固定右上角 330px 宽、一整排按钮 + 3 个输入框，正好压住
     #miniWrap（right:18px;top:14px）与顶部标题，用户「太大了什么都操作不了」。
     现在默认是一个 ~104px 的小胶囊放在底部偏右（避开小地图与 tilebar），
     点「展开」才出完整面板；按住标题栏可拖到任意位置，位置写进本机存档。 */
  function el(tag, css, text) {
    var n = document.createElement(tag);
    if (css) n.style.cssText = css;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function btn(label, fn) {
    var b = el('button', '', label);
    b.type = 'button';
    b.onclick = fn;
    return b;
  }

  var BAR = { folded: true, left: null, top: null, dragging: false,
              userMoved: false, pinned: false };
  window.QM_BAR_STATE = function () {
    return { folded: BAR.folded, left: BAR.left, top: BAR.top,
             dragging: BAR.dragging, userMoved: BAR.userMoved, pinned: BAR.pinned };
  };

  function buildToolbar() {
    if (document.getElementById('qmOfflineBar')) return;
    /* offline-0.4：改用版本化 key。上一版把 bar_folded='0' 和 bar_pos 写进了本机，
       导致新包启动仍是 folded:false / 330×259 / x470 y72，正好盖住 mapGrid 右侧与 miniWrap。
       v4 首次无值 → 强制默认折叠；位置只在用户**主动拖动过**之后才生效。 */
    try { BAR.folded = store.get('bar_folded_v4') !== '0'; } catch (e) { BAR.folded = true; }
    var saved = null;
    try { saved = JSON.parse(store.get('bar_pos_v4') || 'null'); } catch (e) { }
    if (saved && isFinite(saved.left) && isFinite(saved.top)) {
      BAR.left = saved.left; BAR.top = saved.top;
      BAR.userMoved = true; BAR.pinned = true;
    }

    var bar = el('div', '');
    bar.id = 'qmOfflineBar';

    /* --- 标题栏（拖拽把手） --- */
    var head = el('div', '');
    head.className = 'qm-bar-head';
    head.id = 'qmBarHead';
    var title = el('span', '', '蛊仙传 · 单机公测 offline-0.4');
    title.className = 'qm-bar-title';
    var grip = el('span', '', '⠿');
    grip.className = 'qm-bar-grip';
    grip.title = '按住拖动面板';
    var fold = el('button', '', '');
    fold.type = 'button';
    fold.className = 'qm-bar-foldbtn';
    fold.id = 'qmBarFold';
    head.appendChild(title); head.appendChild(grip); head.appendChild(fold);

    /* --- 内容区 --- */
    var body = el('div', '');
    body.className = 'qm-bar-body';
    body.id = 'qmBarBody';

    var row = el('div', '');
    row.className = 'qm-bar-row';
    row.appendChild(btn('导出存档', function () {
      if (NAT && NAT.exportSave) { callVoid('exportSave'); return; }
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
      if (NAT && NAT.importSave) { callVoid('importSave'); return; }
      toastLocal('导入请用离线 APK 内的「导入存档」（系统文件选择器）');
    }));
    row.appendChild(btn('重置存档', function () {
      if (!window.confirm('清空本地存档与反馈，恢复初始公测现场？')) return;
      api.reset();
    }));
    row.appendChild(btn('操作日志', function () {
      var tail = S.log.slice(-20).map(function (x) {
        return new Date(x.t).toLocaleTimeString() + ' ' + x.type +
          (x.r != null ? ' r' + x.r + ' c' + x.c : '');
      }).join('\n');
      window.alert('最近操作（共 ' + S.log.length + ' 条）\n\n' + (tail || '（空）'));
    }));
    row.appendChild(btn('立绘自检', function () {
      if (!window.QM_ART || !window.QM_ART.verify) { toastLocal('立绘模块未加载'); return; }
      var n = (window.GU_ART_INDEX && window.GU_ART_INDEX.count) || 0;
      toastLocal('正在校验立绘…（索引 ' + n + ' 张）');
      window.QM_ART.verify(null, function (r) {
        toastLocal(r.ok === r.total
          ? '立绘加载正常 · 抽检 ' + r.ok + '/' + r.total + ' · 索引 ' + n + ' 张'
          : '立绘加载异常 · 成功 ' + r.ok + '/' + r.total + '，请检查 art/ 目录');
      });
    }));
    row.appendChild(btn('导出 Bug 报告', function () {
      var json = api.bugReport();
      if (NAT && NAT.exportBugReport) {
        call1('exportBugReport', json);
        toastLocal('Bug 报告已交给系统文件选择器（本机 ' + BUGS.length + ' 条）');
        return;
      }
      try {
        var blob = new Blob([json], { type: 'application/json' });
        var a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'danji-bugreport-' + Date.now() + '.json';
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 3000);
      } catch (e) { toastLocal('导出 Bug 报告失败：' + e); }
    }));
    row.appendChild(btn('隐私说明', function () {
      if (NAT && NAT.showPrivacy) { callVoid('showPrivacy'); return; }
      window.alert('纯离线单机：不申请任何权限、不联网、不采集；进度与错误日志仅存本机，只有你主动导出才生成文件。');
    }));
    row.appendChild(btn('清空错误日志', function () { api.clearBugs(); }));
    row.appendChild(btn('调数值', function () {
      var k = window.prompt('调参键（hitFlashMs / cameraShakeMs / moveAnimMs / attackWindupMs / comboWindowMs / dropCurve）');
      if (!k || !(k in T)) return;
      var v = window.prompt('新值（dropCurve 用逗号分隔）', String(T[k]));
      if (v === null) return;
      var nv = (k === 'dropCurve') ? v.split(',').map(Number) : Number(v);
      if (window.QM_OFFLINE_TUNE(k, nv)) toastLocal(k + ' → ' + JSON.stringify(nv));
    }));
    body.appendChild(row);

    var note = el('div', '', '每轮反馈三条（录屏辅助）· 保存后随存档一起导出');
    note.className = 'qm-bar-note';
    body.appendChild(note);

    var ids = ['qmFbWorst', 'qmFbBest', 'qmFbNum'];
    var labels = ['最别扭的操作', '最爽的一击', '想改的数值'];
    labels.forEach(function (lb, i) {
      var inp = document.createElement('input');
      inp.id = ids[i]; inp.placeholder = lb;
      inp.className = 'qm-bar-fb';
      body.appendChild(inp);
    });
    var save = btn('保存本轮反馈', function () {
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
    });
    body.appendChild(save);

    bar.appendChild(head); bar.appendChild(body);
    document.body.appendChild(bar);

    /* --- 折叠 / 展开 --- */
    function applyFold() {
      bar.classList.toggle('qm-bar-folded', !!BAR.folded);
      fold.textContent = BAR.folded ? '展开 ▸' : '收起 ▾';
      title.textContent = BAR.folded ? '⚙ 反馈 / Bug' : '蛊仙传 · 单机公测 offline-0.4';
      fold.title = BAR.folded ? '展开反馈面板' : '收起反馈面板';
      try { store.set('bar_folded_v4', BAR.folded ? '1' : '0'); } catch (e) { }
      if (BAR.folded && !BAR.userMoved) {
        /* 默认（含旧包残留展开状态）：贴右下小胶囊，绝不落在 x470 y72 */
        bar.classList.remove('qm-bar-pinned');
        BAR.pinned = false;
        bar.style.left = ''; bar.style.top = '';
        bar.style.right = ''; bar.style.bottom = '';
      } else if (BAR.userMoved) {
        /* 用户主动拖过：折叠/展开都保持其位置，不再被 CSS 拉回贴边 */
        BAR.pinned = true;
        bar.classList.add('qm-bar-pinned');
        clampBar();
      }
    }
    fold.addEventListener('click', function (e) {
      e.stopPropagation(); e.preventDefault();
      BAR.folded = !BAR.folded;
      applyFold();
    });
    head.addEventListener('dblclick', function (e) {
      e.stopPropagation(); BAR.folded = !BAR.folded; applyFold();
    });

    /* --- 拖动：PointerEvent 优先，touch 回退；位置限制在视口内 --- */
    function clampBar() {
      try {
        var vw = window.innerWidth || 360, vh = window.innerHeight || 640;
        var rect = bar.getBoundingClientRect ? bar.getBoundingClientRect() : null;
        var bw = rect ? rect.width : 120, bh = rect ? rect.height : 40;
        if (BAR.left == null) return;
        BAR.left = Math.max(0, Math.min(vw - bw, BAR.left));
        BAR.top = Math.max(0, Math.min(vh - bh, BAR.top));
        bar.style.left = BAR.left + 'px';
        bar.style.top = BAR.top + 'px';
        bar.style.right = 'auto'; bar.style.bottom = 'auto';
      } catch (e) { }
    }
    function savePos() {
      try { store.set('bar_pos_v4', JSON.stringify({ left: BAR.left, top: BAR.top })); } catch (e) { }
    }
    var startX = 0, startY = 0, startL = 0, startT = 0;
    function onDown(e) {
      if (e.target === fold || BAR.dragging) return;   // 多套事件源只处理第一个
      var pt = e.touches && e.touches[0] ? e.touches[0] : e;
      if (!pt || !isFinite(pt.clientX)) return;
      var rect = bar.getBoundingClientRect ? bar.getBoundingClientRect() : null;
      BAR.left = rect ? rect.left : BAR.left;
      BAR.top = rect ? rect.top : BAR.top;
      startX = pt.clientX; startY = pt.clientY;
      startL = BAR.left; startT = BAR.top;
      BAR.dragging = true;
      head.classList.add('qm-dragging');
      if (e.preventDefault) e.preventDefault();
    }
    function onMove(e) {
      if (!BAR.dragging) return;
      var pt = e.touches && e.touches[0] ? e.touches[0] : e;
      if (!pt || !isFinite(pt.clientX)) return;
      BAR.left = startL + (pt.clientX - startX);
      BAR.top = startT + (pt.clientY - startY);
      BAR.pinned = true;
      bar.classList.add('qm-bar-pinned');
      clampBar();
      if (e.preventDefault) e.preventDefault();
    }
    function onUp() {
      if (!BAR.dragging) return;
      BAR.dragging = false;
      BAR.userMoved = true;             // 只有主动拖过，展开时才使用自定义位置
      head.classList.remove('qm-dragging');
      savePos();
    }
    /* 三套事件源都注册：Android WebView 走 PointerEvent，老 WebView 走 touch，
       桌面/测试环境走 mouse。BAR.dragging 保证同一手势只被处理一次。 */
    head.addEventListener('pointerdown', onDown);
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    head.addEventListener('touchstart', onDown, { passive: false });
    window.addEventListener('touchmove', onMove, { passive: false });
    window.addEventListener('touchend', onUp);
    head.addEventListener('mousedown', onDown);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    window.addEventListener('resize', clampBar);

    if (BAR.userMoved && !BAR.folded) clampBar();
    applyFold();
  }

  function bootUI() {
    try {
      var st = document.getElementById('status');
      if (st) st.textContent = '单机公测 · 本地快照 · 无服务器';
      var connect = document.getElementById('connect');
      if (connect) connect.textContent = '进入单机版';
      var nick = document.getElementById('nick');
      if (nick && !nick.value) nick.value = '自测蛊师';
      buildToolbar();
    } catch (e) { }
  }

  loadState();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bootUI);
  else bootUI();
  window.addEventListener('beforeunload', function () { try { saveState(); } catch (e) { } });
})();
