/* =========================================================================
 * offline-overlay.js —— 单机唯一允许的附加层（独立挂载，不进 client.html 主干）
 *
 * 本文件由移植链 tools/align_golden.py ⑦b' 生成，与 66d700e3… 真源主干解耦。
 * 明账：材料包 00_交付说明.md 写明「没搬旧版浮层」，53c4964 在 shallow clone
 *       中不可达，故按 A6 兜底【新写】，非历史原样恢复。
 * 契约（R0）：
 *   · 开窍页 / 悬赏 modal / 全图打开时整块自动收起，关闭后原位恢复
 *   · z-index 不高于 #modal(13000)；不透明底 + 独立合成层
 *   · 去掉按钮注音小字与底图文字叠印
 *   · 保留折叠 / 拖动 / 位置记忆 / 导出 Bug 报告（逻辑在 offline-shim.js）
 * ========================================================================= */
(function () {
  'use strict';
  var OV = window.QM_OFFLINE_OVERLAY = { mounted: false, cssIds: [], restored: null };

  /* ① 三块 CSS 由独立层注入，主干 client.html 不再含任何浮层样式 */
  var CSS_BLOCKS = [["qmBarCss", "\n/* ===== 公测反馈面板：默认收缩成小胶囊，可展开、可拖动、位置记忆 ===== */\n#qmOfflineBar{position:fixed;right:8px;bottom:52px;z-index:120;\n  width:min(330px,92vw);max-height:72vh;display:flex;flex-direction:column;\n  background:#0a1216 !important;border:1px solid #2f4a55;border-radius:9px;\n  color:#dce8ee;font:12px/1.5 system-ui,sans-serif;\n  box-shadow:0 4px 18px rgba(0,0,0,.45);overflow:hidden;\n  /* offline-0.17 / R1：真机仍有「标题/按钮拼音小字 + 底图文字叠印」。\n     全仓 25 个 style 块、21 段内联脚本均无 <ruby> / rt / pinyin / data-py /\n     attr() 字面量，小字不是仓库生成的注音节点；它是 fixed 浮层在半透明\n     背景 + 多层 transform 合成下，把文字描边 / 底图文字重复合成的重影。\n     这里从渲染层根除：完全不透明 + 独立合成层 + contain:paint，\n     并硬关掉浮层内一切伪元素 content / 文字描边 / 强调记号。 */\n  opacity:1 !important;isolation:isolate !important;\n  transform:translate3d(0,0,0) !important;-webkit-transform:translate3d(0,0,0) !important;\n  backface-visibility:hidden !important;-webkit-backface-visibility:hidden !important;\n  contain:paint;filter:none !important}\n#qmOfflineBar,#qmOfflineBar *{\n  text-shadow:none !important;-webkit-text-stroke:0 !important;\n  text-emphasis:none !important;-webkit-text-emphasis:none !important;\n  text-decoration:none !important}\n#qmOfflineBar rt,#qmOfflineBar ruby rt,#qmOfflineBar [data-py],\n#qmOfflineBar [data-pinyin]{display:none !important;font-size:0 !important}\n#qmOfflineBar button::before,#qmOfflineBar button::after,\n#qmOfflineBar .qm-bar-title::before,#qmOfflineBar .qm-bar-title::after,\n#qmOfflineBar .qm-bar-note::before,#qmOfflineBar .qm-bar-note::after,\n#qmOfflineBar .qm-bar-fb::before,#qmOfflineBar .qm-bar-fb::after,\n#qmOfflineBar .qm-bar-head::before,#qmOfflineBar .qm-bar-head::after{\n  content:none !important;display:none !important}\n#qmOfflineBar.qm-bar-folded{width:auto;min-width:104px;max-height:none}\n#qmOfflineBar.qm-bar-folded .qm-bar-body{display:none !important}\n.qm-bar-head{display:flex;align-items:center;gap:6px;flex:0 0 auto;\n  padding:6px 8px;background:#14222a;border-bottom:1px solid #2f4a55;\n  cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none}\n#qmOfflineBar.qm-bar-folded .qm-bar-head{border-bottom:0}\n.qm-bar-head.qm-dragging{cursor:grabbing}\n.qm-bar-title{font-weight:700;color:#7fd6c2;font-size:11px;white-space:nowrap;\n  overflow:hidden;text-overflow:ellipsis;flex:1 1 auto}\n.qm-bar-grip{color:#8fa6b0;font-size:13px;letter-spacing:1px;flex:0 0 auto}\n.qm-bar-foldbtn{flex:0 0 auto;padding:2px 7px;font-size:10px;cursor:pointer;\n  border:1px solid #3a4a52;background:#16232a;color:#dce8ee;border-radius:4px}\n.qm-bar-body{padding:8px 9px;overflow-y:auto;flex:1 1 auto;min-height:0;\n  display:flex;flex-direction:column;gap:6px}\n.qm-bar-body>*{flex:0 0 auto}\n.qm-bar-row{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:0}\n.qm-bar-row button{padding:4px 7px;font-size:11px;border:1px solid #3a4a52;\n  background:#16232a;color:#dce8ee;border-radius:5px;cursor:pointer}\n.qm-bar-note{color:#8fa6b0;font-size:10px;margin-bottom:6px}\n.qm-bar-fb{width:100%;box-sizing:border-box;margin:2px 0;padding:4px 6px;\n  font-size:11px;background:#0d171c;color:#dce8ee;border:1px solid #2f4a55;border-radius:4px}\n@media (orientation:portrait){\n  #qmOfflineBar{bottom:56px}\n  #qmOfflineBar:not(.qm-bar-folded){max-height:64vh}\n}\n/* ===== offline-0.16 / A1：全屏或模态流程时浮层自动让位 =====\n   0.15 把 z-index 设成 2147483000，压过了 #modal(13000) / #bigMap(500)\n   / #fightCard(600)，所以开窍页、返回提示、悬赏榜都被折叠条压住一角。\n   现在 z-index=120（仍高于主界面 #tilebar 20，保持「置顶」），模态层\n   天然高于它；同时在 body 上挂 qm-bar-suppressed 把整个浮层收起，\n   关闭后原位恢复，折叠/拖动/位置记忆都不受影响。 */\nbody.qm-bar-suppressed #qmOfflineBar{display:none !important}\n/* offline-0.17 / R1：展开态不再停在地图正中压住「可做 / 动作」输入框。\n   JS 在展开时把 left/top clamp 到视口右侧，折叠态仍贴右下小胶囊。\n   拖动、折叠、位置记忆全部保留，只是不允许展开态覆盖主内容列。 */\n#qmOfflineBar:not(.qm-bar-folded){max-width:min(330px,44vw)}\n"], ["qmAnimCss", "\n/* ===== offline-0.4：逐格动画表现层（只在动画窗口内挂 class，空闲零帧） ===== */\n#mapGrid.qm-anim-moving .tile.me{\n  outline:2px solid #ffe9a8 !important;background:#4a4326 !important;\n  color:#ffe9a8 !important;transition:none !important}\n#mapGrid.qm-anim-moving{will-change:transform}\n@keyframes qmHitFlash{0%{box-shadow:inset 0 0 0 3px rgba(255,233,168,.85)}\n                      100%{box-shadow:inset 0 0 0 0 rgba(255,233,168,0)}}\n#mapGrid.qm-hit-flash{animation:qmHitFlash var(--qm-flash-ms,120ms) ease-out 1}\n@keyframes qmShake{0%,100%{transform:translateX(0)}25%{transform:translateX(-2px)}\n                   75%{transform:translateX(2px)}}\n#mapGrid.qm-shake{animation:qmShake var(--qm-shake-ms,180ms) ease-in-out 1}\n#mapGrid.qm-windup{border-color:#e8c46a !important}\n\n/* ===== 反馈面板：折叠态必须贴右下小胶囊，绝不沿用上次展开记住的位置 ===== */\n#qmOfflineBar.qm-bar-folded:not(.qm-bar-pinned){\n  left:auto !important;top:auto !important;right:8px !important;bottom:52px !important}\n#qmOfflineBar.qm-bar-folded{\n  width:auto !important;min-width:104px !important;max-width:min(200px,60vw) !important;\n  max-height:none !important}\n#qmOfflineBar.qm-bar-pinned{right:auto !important;bottom:auto !important}\n@media (orientation:portrait){#qmOfflineBar.qm-bar-folded{bottom:56px !important}}\n\n/* ===== 地图铺满可用宽度：右侧 fixed 浮层不再被 g3 第三列重复占位 ===== */\n@media (orientation:landscape){\n  #world .g3,#vWorld .g3{\n    grid-template-columns:minmax(128px,15%) minmax(0,1fr) minmax(140px,17%) !important;\n    gap:6px !important}\n  #mapGrid{width:100% !important;max-width:none !important}\n}\n\n/* ===== 图鉴卡片兜底：横屏 20:9 下曾被压成一片「空圆角条」 =====\n   统一高特异性 + !important，保证立绘框与蛊名在任何媒体查询下都可见。 */\n.qm-codex #codexGrid.gu-grid{\n  grid-template-columns:repeat(auto-fill,minmax(96px,1fr)) !important;\n  grid-auto-rows:minmax(126px,auto) !important;align-items:start !important}\n.qm-codex #codexGrid .gcard.gu-card{\n  display:flex !important;flex-direction:column !important;align-items:center !important;\n  justify-content:flex-start !important;gap:3px !important;\n  min-height:126px !important;max-height:none !important;height:auto !important;\n  overflow:visible !important;padding:6px 4px !important;border-radius:6px !important}\n.qm-codex #codexGrid .gu-art-box{\n  display:flex !important;width:100% !important;height:88px !important;\n  min-height:88px !important;max-height:88px !important;aspect-ratio:auto !important;\n  overflow:hidden !important;background:#0c1216 !important;\n  border:1px solid #2b3a40 !important}\n.qm-codex #codexGrid .gu-art{\n  width:100% !important;height:100% !important;object-fit:contain !important;\n  display:block !important;visibility:visible !important;opacity:1 !important}\n.qm-codex #codexGrid .gu-name{\n  display:block !important;visibility:visible !important;opacity:1 !important;\n  color:#e8dcc0 !important;font-size:11px !important;line-height:1.3 !important;\n  max-height:none !important;overflow:visible !important;white-space:nowrap}\n.qm-codex #codexGrid .gu-meta{display:flex !important;visibility:visible !important}\n@media (orientation:landscape) and (min-aspect-ratio:2/1){\n  .qm-codex #codexGrid.gu-grid{grid-template-columns:repeat(auto-fill,minmax(104px,1fr)) !important}\n  .qm-codex #codexGrid .gu-art-box{height:92px !important;min-height:92px !important;max-height:92px !important}\n}\n"], ["qmNoScrollCss", "\n/* ===== offline-0.15 · 主界面禁滑动（只锁这一层，不重排已对齐布局） =====\n   联机 v0.1.8 基准与本机旧版都只写了 overflow-x:hidden / touch-action:manipulation，\n   纵向仍可拖、可回弹；这里补 html/body/#world 三层，同时显式豁免\n   图鉴 / 详情 / 战斗日志 / 聊天 / 开窍这些本就允许内部滚动的容器。 */\nhtml,body{\n  overflow:hidden !important;\n  height:100% !important;\n  max-height:100% !important;\n  overscroll-behavior:none !important;\n  touch-action:none !important;\n}\n#world,#vWorld,#mapCard,#mapGrid,#panel,#tilebar{\n  overflow:hidden !important;\n  overscroll-behavior:none !important;\n  touch-action:none !important;\n}\n/* 豁免：面板内部保持可滚，避免图鉴 600+ 条 / 战斗日志看不全 */\n#modal,#mBody,#codexGrid,#cxDetail,#btLog,#chatCard,#chatLog,#kai,#kaiResults,\n.qm-bar-body,.qm-codex #mBody,.qm-jade #mBody{\n  overflow:auto !important;\n  touch-action:pan-y !important;\n  overscroll-behavior:contain !important;\n}\n"]];
  function injectCss() {
    var head = document.getElementsByTagName('head')[0];
    if (!head) return;
    CSS_BLOCKS.forEach(function (pair) {
      if (document.getElementById(pair[0])) return;
      var st = document.createElement('style');
      st.id = pair[0];
      st.appendChild(document.createTextNode(pair[1]));
      head.appendChild(st);
      OV.cssIds.push(pair[0]);
    });
    /* z-index 硬上限：联机主干 #craftBar=13201 / qm-craft-busy=13200，
       浮层一律 ≤13000，且比 #modal(13000) 低一层，模态打开时天然让位。 */
    var cap = document.createElement('style');
    cap.id = 'qmOverlayZCap';
    cap.appendChild(document.createTextNode(
      '#qmOfflineBar{z-index:120 !important;opacity:1 !important;' +
      'isolation:isolate !important;transform:translate3d(0,0,0) !important;' +
      'backface-visibility:hidden !important;contain:paint}' +
      '#qmOfflineBar *{text-shadow:none !important;-webkit-text-stroke:0 !important;' +
      'text-emphasis:none !important}' +
      '#qmOfflineBar button::before,#qmOfflineBar button::after,' +
      '#qmOfflineBar .qm-bar-title::before,#qmOfflineBar .qm-bar-title::after,' +
      '#qmOfflineBar .qm-bar-note::before,#qmOfflineBar .qm-bar-note::after{' +
      'content:none !important;display:none !important}' +
      'body.qm-overlay-suppressed #qmOfflineBar{display:none !important}'));
    head.appendChild(cap);
    OV.cssIds.push('qmOverlayZCap');
  }

  /* ② 两个单机专属 DOM 锚点：开窍入口 + 遇敌口径提示（主干保持真源纯净） */
  function injectAnchors() {
    var stall = document.getElementById('u2Stall');
    if (stall && !document.getElementById('btnKaiLocal')) {
      var b = document.createElement('button');
      b.className = 'mini'; b.id = 'btnKaiLocal'; b.textContent = '开 窍 大 典';
      stall.parentNode.insertBefore(b, stall);
    }
    var tb = document.getElementById('tbRight');
    if (tb && !document.getElementById('qmEncHint')) {
      var h = document.createElement('div');
      h.className = 'lb'; h.id = 'qmEncHint';
      h.setAttribute('style', 'grid-column:1/-1;text-align:center;color:var(--dim);font-size:9px;opacity:.82');
      h.textContent = '遇敌口径：危险格 → 危险格（竹林系 ＋ 全量历练点 mobTiles）· ' +
        '普通 40% / 深处首领 15% · 命中后 3 次移动冷却；路 / 草地等普通格不进判定';
      tb.parentNode.insertBefore(h, tb.nextSibling);
    }
  }

  /* ③ 地图增量刷新通道（原 qmOfflineMM 内联段，移出主干，QM_MM_REFRESH 保留） */
  window.QM_MM_REFRESH = window.QM_MM_REFRESH || function (follow) {
    try {
      if (typeof MM_CACHE !== 'undefined' && MM_CACHE) MM_CACHE.base = null;
      if (typeof drawMini === 'function') drawMini();
      if (typeof MM !== 'undefined' && MM && MM.big && typeof drawBig === 'function') {
        if (follow && typeof mmCenter === 'function') mmCenter();
        drawBig();
      }
    } catch (e) { }
  };

  /* ④ 整块自动收起 / 原位恢复：开窍页、悬赏 modal、全图，三者任一打开即收起。
     用 class 而非改 style，关闭后由 CSS 原位恢复，折叠 / 拖动 / 位置记忆不受影响。 */
  function syncSuppress() {
    var b = document.body;
    if (!b) return;
    var modal = document.getElementById('modal');
    var big = document.getElementById('bigMap');
    var modalOpen = !!(modal && modal.style && modal.style.display &&
                       modal.style.display !== 'none');
    var bigOpen = !!(big && big.style && big.style.display && big.style.display !== 'none');
    var kaiOpen = b.classList.contains('qm-phase-kai') ||
                  !!(document.getElementById('kai') &&
                     document.getElementById('kai').style.display === 'block');
    var suppress = modalOpen || bigOpen || kaiOpen;
    b.classList.toggle('qm-overlay-suppressed', suppress);
    /* 与 shim 既有 syncBarSuppression 协同，不重复改浮层 style */
    OV.suppressed = suppress;
    OV.lastCheck = { modalOpen: modalOpen, bigOpen: bigOpen, kaiOpen: kaiOpen };
  }
  OV.syncSuppress = syncSuppress;

  function mount() {
    injectCss();
    injectAnchors();
    syncSuppress();
    try {
      var mo = new MutationObserver(function () { syncSuppress(); });
      mo.observe(document.body, { attributes: true, attributeFilter: ['class', 'style'] });
      ['modal', 'bigMap', 'kai'].forEach(function (id) {
        var el = document.getElementById(id);
        if (el) mo.observe(el, { attributes: true, attributeFilter: ['style', 'class'] });
      });
      OV.observer = mo;
    } catch (e) { }
    /* 低频兜底：模态由 JS 直接改 display 时 MutationObserver 已覆盖，这里只防 WebView 差异 */
    OV.timer = setInterval(syncSuppress, 400);
    OV.mounted = true;
  }

  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', mount);
  else
    mount();
})();
