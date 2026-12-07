#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
表现层整包对齐移植器 · v0.1.8 基准（开发期工具，不进 APK、零联网、零第三方依赖）

    # 最简（写死路径）：把联机 main 的两个文件放到 D:\更新存放，然后：
    python3 tools/align_golden.py
    # 或带版本同步（联机动一次、单机跟着叠一次）：
    python3 tools/align_golden.py --bump-version offline-0.11 --bump-code 24
    # 只演练不写仓库：
    python3 tools/align_golden.py --preview

    # 显式指定（CI / 沙盒 / 多版本并存时用）：
    python3 tools/align_golden.py \
        --golden        D:\\更新存放\\0联机版_client.html \
        --golden-engine D:\\更新存放\\0联机版_engine.js \
        --css           D:\\更新存放\\0联机版.css \
        --out           app\\src\\main\\assets\\client.html \
        --engine-out    app\\src\\main\\assets\\engine.js \
        --report        D:\\更新存放\\对齐报告.json \
        --art-mode      golden

【基准】lindebumianye/- main 当前进度（本轮 v0.1.8 + 图标/名称那轮），只读、不写主线。
版本契约从 golden 里实抓并写进报告，不写死 v0.1.8，以后联机动一次跟着叠一次。
【相对 0.9 的三处口径切换】
  ① engine.js 改为【整份以 golden 为准】：v0.1.8 已内置 tileName() /
     QM018_TILE() 历史别名兜底、全仓无「老千八」。不再手工补 20 处、
     不再同步 048cfdd 那份 PowerShell 规范化版，两条链分叉就此收口。
     移植器校验 golden engine 的三大特征，通过才整份复制（UTF-8 无 BOM）。
  ② 两个「正向更新白名单」取消：v0.1.8 已自带立绘与图鉴显示立绘功能，
     且地名由 engine.tileName() 统一兜底。默认 --art-mode golden 不再回缝本地
     guArtOf / renderCodex / showGuIntro / qmGuArtCss；art/ 仍作 APK 内置资源、
     【不进热更】。--art-mode local 仅供旧包救急，不是本轮口径。
  ③ 除联网功能外全面对齐；联网模块改用「通用内容识别 + 硬编码兜底」，
     防止 v0.1.8 新增 / 改名的联网块（qm018 系列等）漏进 APK。

本轮对齐范围（8 项，逐屏用差异登记表对照，工具只做标记核验不写长描述）：
  战斗三页 Tab（战斗/调息/背包） / 敌我卡片上移 / 主界面三列底栏与日期并入
  标题行 / 800×360 小地图上移 30px / 悬赏 tasks 数组最多 3 条 + 老档 p.task
  迁移 / 开窍礼盒池 / 两特殊地块 r99c87、r100c87。

处理链：删联网块 → 剥混合块 → connect/sock.onmessage → send() → 地址空串 →
  登录区联网 DOM → 本地 stub → engine golden → 范围核验 → CSS 快照 →
  零联网全量扫描 → 哑引用审计 → 落盘。

硬约束：
  · 输出 UTF-8 无 BOM；不使用 PowerShell 5.1 的 Set-Content -Encoding UTF8。
  · 输出里零联网代码；报告只写本机磁盘，不运行时请求、不进 APK、不增加权限。
  · 不 push、不 --force、不 --3way；本工具只产出文件，不碰 git 与 CI 配置。
  · 产物仍零权限 / 零第三方 SDK / 零热更 / 零埋点；立绘不进热更。
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

# 纯联网模块：整块删除（按 <script id="..."> 精确切，不做模糊匹配）
ENGINE_GOLDEN_MD5 = "58c6cf9498f49e13b6d2125906e42c39"

OVERLAY_TEMPLATE = '/* =========================================================================\n * offline-overlay.js —— 单机唯一允许的附加层（独立挂载，不进 client.html 主干）\n *\n * 本文件由移植链 tools/align_golden.py ⑦b\' 生成，与 66d700e3… 真源主干解耦。\n * 明账：材料包 00_交付说明.md 写明「没搬旧版浮层」，53c4964 在 shallow clone\n *       中不可达，故按 A6 兜底【新写】，非历史原样恢复。\n * 契约（R0）：\n *   · 开窍页 / 悬赏 modal / 全图打开时整块自动收起，关闭后原位恢复\n *   · z-index 不高于 #modal(13000)；不透明底 + 独立合成层\n *   · 去掉按钮注音小字与底图文字叠印\n *   · 保留折叠 / 拖动 / 位置记忆 / 导出 Bug 报告（逻辑在 offline-shim.js）\n * ========================================================================= */\n(function () {\n  \'use strict\';\n  var OV = window.QM_OFFLINE_OVERLAY = { mounted: false, cssIds: [], restored: null };\n\n  /* ① 三块 CSS 由独立层注入，主干 client.html 不再含任何浮层样式 */\n  var CSS_BLOCKS = [["qmBarCss", "\\n/* ===== 公测反馈面板：默认收缩成小胶囊，可展开、可拖动、位置记忆 ===== */\\n#qmOfflineBar{position:fixed;right:8px;bottom:52px;z-index:120;\\n  width:min(330px,92vw);max-height:72vh;display:flex;flex-direction:column;\\n  background:#0a1216 !important;border:1px solid #2f4a55;border-radius:9px;\\n  color:#dce8ee;font:12px/1.5 system-ui,sans-serif;\\n  box-shadow:0 4px 18px rgba(0,0,0,.45);overflow:hidden;\\n  /* offline-0.17 / R1：真机仍有「标题/按钮拼音小字 + 底图文字叠印」。\\n     全仓 25 个 style 块、21 段内联脚本均无 <ruby> / rt / pinyin / data-py /\\n     attr() 字面量，小字不是仓库生成的注音节点；它是 fixed 浮层在半透明\\n     背景 + 多层 transform 合成下，把文字描边 / 底图文字重复合成的重影。\\n     这里从渲染层根除：完全不透明 + 独立合成层 + contain:paint，\\n     并硬关掉浮层内一切伪元素 content / 文字描边 / 强调记号。 */\\n  opacity:1 !important;isolation:isolate !important;\\n  transform:translate3d(0,0,0) !important;-webkit-transform:translate3d(0,0,0) !important;\\n  backface-visibility:hidden !important;-webkit-backface-visibility:hidden !important;\\n  contain:paint;filter:none !important}\\n#qmOfflineBar,#qmOfflineBar *{\\n  text-shadow:none !important;-webkit-text-stroke:0 !important;\\n  text-emphasis:none !important;-webkit-text-emphasis:none !important;\\n  text-decoration:none !important}\\n#qmOfflineBar rt,#qmOfflineBar ruby rt,#qmOfflineBar [data-py],\\n#qmOfflineBar [data-pinyin]{display:none !important;font-size:0 !important}\\n#qmOfflineBar button::before,#qmOfflineBar button::after,\\n#qmOfflineBar .qm-bar-title::before,#qmOfflineBar .qm-bar-title::after,\\n#qmOfflineBar .qm-bar-note::before,#qmOfflineBar .qm-bar-note::after,\\n#qmOfflineBar .qm-bar-fb::before,#qmOfflineBar .qm-bar-fb::after,\\n#qmOfflineBar .qm-bar-head::before,#qmOfflineBar .qm-bar-head::after{\\n  content:none !important;display:none !important}\\n#qmOfflineBar.qm-bar-folded{width:auto;min-width:104px;max-height:none}\\n#qmOfflineBar.qm-bar-folded .qm-bar-body{display:none !important}\\n.qm-bar-head{display:flex;align-items:center;gap:6px;flex:0 0 auto;\\n  padding:6px 8px;background:#14222a;border-bottom:1px solid #2f4a55;\\n  cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none}\\n#qmOfflineBar.qm-bar-folded .qm-bar-head{border-bottom:0}\\n.qm-bar-head.qm-dragging{cursor:grabbing}\\n.qm-bar-title{font-weight:700;color:#7fd6c2;font-size:11px;white-space:nowrap;\\n  overflow:hidden;text-overflow:ellipsis;flex:1 1 auto}\\n.qm-bar-grip{color:#8fa6b0;font-size:13px;letter-spacing:1px;flex:0 0 auto}\\n.qm-bar-foldbtn{flex:0 0 auto;padding:2px 7px;font-size:10px;cursor:pointer;\\n  border:1px solid #3a4a52;background:#16232a;color:#dce8ee;border-radius:4px}\\n.qm-bar-body{padding:8px 9px;overflow-y:auto;flex:1 1 auto;min-height:0;\\n  display:flex;flex-direction:column;gap:6px}\\n.qm-bar-body>*{flex:0 0 auto}\\n.qm-bar-row{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:0}\\n.qm-bar-row button{padding:4px 7px;font-size:11px;border:1px solid #3a4a52;\\n  background:#16232a;color:#dce8ee;border-radius:5px;cursor:pointer}\\n.qm-bar-note{color:#8fa6b0;font-size:10px;margin-bottom:6px}\\n.qm-bar-fb{width:100%;box-sizing:border-box;margin:2px 0;padding:4px 6px;\\n  font-size:11px;background:#0d171c;color:#dce8ee;border:1px solid #2f4a55;border-radius:4px}\\n@media (orientation:portrait){\\n  #qmOfflineBar{bottom:56px}\\n  #qmOfflineBar:not(.qm-bar-folded){max-height:64vh}\\n}\\n/* ===== offline-0.16 / A1：全屏或模态流程时浮层自动让位 =====\\n   0.15 把 z-index 设成 2147483000，压过了 #modal(13000) / #bigMap(500)\\n   / #fightCard(600)，所以开窍页、返回提示、悬赏榜都被折叠条压住一角。\\n   现在 z-index=120（仍高于主界面 #tilebar 20，保持「置顶」），模态层\\n   天然高于它；同时在 body 上挂 qm-bar-suppressed 把整个浮层收起，\\n   关闭后原位恢复，折叠/拖动/位置记忆都不受影响。 */\\nbody.qm-bar-suppressed #qmOfflineBar{display:none !important}\\n/* offline-0.17 / R1：展开态不再停在地图正中压住「可做 / 动作」输入框。\\n   JS 在展开时把 left/top clamp 到视口右侧，折叠态仍贴右下小胶囊。\\n   拖动、折叠、位置记忆全部保留，只是不允许展开态覆盖主内容列。 */\\n#qmOfflineBar:not(.qm-bar-folded){max-width:min(330px,44vw)}\\n"], ["qmAnimCss", "\\n/* ===== offline-0.4：逐格动画表现层（只在动画窗口内挂 class，空闲零帧） ===== */\\n#mapGrid.qm-anim-moving .tile.me{\\n  outline:2px solid #ffe9a8 !important;background:#4a4326 !important;\\n  color:#ffe9a8 !important;transition:none !important}\\n#mapGrid.qm-anim-moving{will-change:transform}\\n@keyframes qmHitFlash{0%{box-shadow:inset 0 0 0 3px rgba(255,233,168,.85)}\\n                      100%{box-shadow:inset 0 0 0 0 rgba(255,233,168,0)}}\\n#mapGrid.qm-hit-flash{animation:qmHitFlash var(--qm-flash-ms,120ms) ease-out 1}\\n@keyframes qmShake{0%,100%{transform:translateX(0)}25%{transform:translateX(-2px)}\\n                   75%{transform:translateX(2px)}}\\n#mapGrid.qm-shake{animation:qmShake var(--qm-shake-ms,180ms) ease-in-out 1}\\n#mapGrid.qm-windup{border-color:#e8c46a !important}\\n\\n/* ===== 反馈面板：折叠态必须贴右下小胶囊，绝不沿用上次展开记住的位置 ===== */\\n#qmOfflineBar.qm-bar-folded:not(.qm-bar-pinned){\\n  left:auto !important;top:auto !important;right:8px !important;bottom:52px !important}\\n#qmOfflineBar.qm-bar-folded{\\n  width:auto !important;min-width:104px !important;max-width:min(200px,60vw) !important;\\n  max-height:none !important}\\n#qmOfflineBar.qm-bar-pinned{right:auto !important;bottom:auto !important}\\n@media (orientation:portrait){#qmOfflineBar.qm-bar-folded{bottom:56px !important}}\\n\\n/* ===== 地图铺满可用宽度：右侧 fixed 浮层不再被 g3 第三列重复占位 ===== */\\n@media (orientation:landscape){\\n  #world .g3,#vWorld .g3{\\n    grid-template-columns:minmax(128px,15%) minmax(0,1fr) minmax(140px,17%) !important;\\n    gap:6px !important}\\n  #mapGrid{width:100% !important;max-width:none !important}\\n}\\n\\n/* ===== 图鉴卡片兜底：横屏 20:9 下曾被压成一片「空圆角条」 =====\\n   统一高特异性 + !important，保证立绘框与蛊名在任何媒体查询下都可见。 */\\n.qm-codex #codexGrid.gu-grid{\\n  grid-template-columns:repeat(auto-fill,minmax(96px,1fr)) !important;\\n  grid-auto-rows:minmax(126px,auto) !important;align-items:start !important}\\n.qm-codex #codexGrid .gcard.gu-card{\\n  display:flex !important;flex-direction:column !important;align-items:center !important;\\n  justify-content:flex-start !important;gap:3px !important;\\n  min-height:126px !important;max-height:none !important;height:auto !important;\\n  overflow:visible !important;padding:6px 4px !important;border-radius:6px !important}\\n.qm-codex #codexGrid .gu-art-box{\\n  display:flex !important;width:100% !important;height:88px !important;\\n  min-height:88px !important;max-height:88px !important;aspect-ratio:auto !important;\\n  overflow:hidden !important;background:#0c1216 !important;\\n  border:1px solid #2b3a40 !important}\\n.qm-codex #codexGrid .gu-art{\\n  width:100% !important;height:100% !important;object-fit:contain !important;\\n  display:block !important;visibility:visible !important;opacity:1 !important}\\n.qm-codex #codexGrid .gu-name{\\n  display:block !important;visibility:visible !important;opacity:1 !important;\\n  color:#e8dcc0 !important;font-size:11px !important;line-height:1.3 !important;\\n  max-height:none !important;overflow:visible !important;white-space:nowrap}\\n.qm-codex #codexGrid .gu-meta{display:flex !important;visibility:visible !important}\\n@media (orientation:landscape) and (min-aspect-ratio:2/1){\\n  .qm-codex #codexGrid.gu-grid{grid-template-columns:repeat(auto-fill,minmax(104px,1fr)) !important}\\n  .qm-codex #codexGrid .gu-art-box{height:92px !important;min-height:92px !important;max-height:92px !important}\\n}\\n"], ["qmNoScrollCss", "\\n/* ===== offline-0.15 · 主界面禁滑动（只锁这一层，不重排已对齐布局） =====\\n   联机 v0.1.8 基准与本机旧版都只写了 overflow-x:hidden / touch-action:manipulation，\\n   纵向仍可拖、可回弹；这里补 html/body/#world 三层，同时显式豁免\\n   图鉴 / 详情 / 战斗日志 / 聊天 / 开窍这些本就允许内部滚动的容器。 */\\nhtml,body{\\n  overflow:hidden !important;\\n  height:100% !important;\\n  max-height:100% !important;\\n  overscroll-behavior:none !important;\\n  touch-action:none !important;\\n}\\n#world,#vWorld,#mapCard,#mapGrid,#panel,#tilebar{\\n  overflow:hidden !important;\\n  overscroll-behavior:none !important;\\n  touch-action:none !important;\\n}\\n/* 豁免：面板内部保持可滚，避免图鉴 600+ 条 / 战斗日志看不全 */\\n#modal,#mBody,#codexGrid,#cxDetail,#btLog,#chatCard,#chatLog,#kai,#kaiResults,\\n.qm-bar-body,.qm-codex #mBody,.qm-jade #mBody{\\n  overflow:auto !important;\\n  touch-action:pan-y !important;\\n  overscroll-behavior:contain !important;\\n}\\n"]];\n  function injectCss() {\n    var head = document.getElementsByTagName(\'head\')[0];\n    if (!head) return;\n    CSS_BLOCKS.forEach(function (pair) {\n      if (document.getElementById(pair[0])) return;\n      var st = document.createElement(\'style\');\n      st.id = pair[0];\n      st.appendChild(document.createTextNode(pair[1]));\n      head.appendChild(st);\n      OV.cssIds.push(pair[0]);\n    });\n    /* z-index 硬上限：联机主干 #craftBar=13201 / qm-craft-busy=13200，\n       浮层一律 ≤13000，且比 #modal(13000) 低一层，模态打开时天然让位。 */\n    var cap = document.createElement(\'style\');\n    cap.id = \'qmOverlayZCap\';\n    cap.appendChild(document.createTextNode(\n      \'#qmOfflineBar{z-index:120 !important;opacity:1 !important;\' +\n      \'isolation:isolate !important;transform:translate3d(0,0,0) !important;\' +\n      \'backface-visibility:hidden !important;contain:paint}\' +\n      \'#qmOfflineBar *{text-shadow:none !important;-webkit-text-stroke:0 !important;\' +\n      \'text-emphasis:none !important}\' +\n      \'#qmOfflineBar button::before,#qmOfflineBar button::after,\' +\n      \'#qmOfflineBar .qm-bar-title::before,#qmOfflineBar .qm-bar-title::after,\' +\n      \'#qmOfflineBar .qm-bar-note::before,#qmOfflineBar .qm-bar-note::after{\' +\n      \'content:none !important;display:none !important}\' +\n      \'body.qm-overlay-suppressed #qmOfflineBar{display:none !important}\'));\n    head.appendChild(cap);\n    OV.cssIds.push(\'qmOverlayZCap\');\n  }\n\n  /* ② 两个单机专属 DOM 锚点：开窍入口 + 遇敌口径提示（主干保持真源纯净） */\n  function injectAnchors() {\n    var stall = document.getElementById(\'u2Stall\');\n    if (stall && !document.getElementById(\'btnKaiLocal\')) {\n      var b = document.createElement(\'button\');\n      b.className = \'mini\'; b.id = \'btnKaiLocal\'; b.textContent = \'开 窍 大 典\';\n      stall.parentNode.insertBefore(b, stall);\n    }\n    var tb = document.getElementById(\'tbRight\');\n    if (tb && !document.getElementById(\'qmEncHint\')) {\n      var h = document.createElement(\'div\');\n      h.className = \'lb\'; h.id = \'qmEncHint\';\n      h.setAttribute(\'style\', \'grid-column:1/-1;text-align:center;color:var(--dim);font-size:9px;opacity:.82\');\n      h.textContent = \'遇敌口径：危险格 → 危险格（竹林系 ＋ 全量历练点 mobTiles）· \' +\n        \'普通 40% / 深处首领 15% · 命中后 3 次移动冷却；路 / 草地等普通格不进判定\';\n      tb.parentNode.insertBefore(h, tb.nextSibling);\n    }\n  }\n\n  /* ③ 地图增量刷新通道（原 qmOfflineMM 内联段，移出主干，QM_MM_REFRESH 保留） */\n  window.QM_MM_REFRESH = window.QM_MM_REFRESH || function (follow) {\n    try {\n      if (typeof MM_CACHE !== \'undefined\' && MM_CACHE) MM_CACHE.base = null;\n      if (typeof drawMini === \'function\') drawMini();\n      if (typeof MM !== \'undefined\' && MM && MM.big && typeof drawBig === \'function\') {\n        if (follow && typeof mmCenter === \'function\') mmCenter();\n        drawBig();\n      }\n    } catch (e) { }\n  };\n\n  /* ④ 整块自动收起 / 原位恢复：开窍页、悬赏 modal、全图，三者任一打开即收起。\n     用 class 而非改 style，关闭后由 CSS 原位恢复，折叠 / 拖动 / 位置记忆不受影响。 */\n  function syncSuppress() {\n    var b = document.body;\n    if (!b) return;\n    var modal = document.getElementById(\'modal\');\n    var big = document.getElementById(\'bigMap\');\n    var modalOpen = !!(modal && modal.style && modal.style.display &&\n                       modal.style.display !== \'none\');\n    var bigOpen = !!(big && big.style && big.style.display && big.style.display !== \'none\');\n    var kaiOpen = b.classList.contains(\'qm-phase-kai\') ||\n                  !!(document.getElementById(\'kai\') &&\n                     document.getElementById(\'kai\').style.display === \'block\');\n    var suppress = modalOpen || bigOpen || kaiOpen;\n    b.classList.toggle(\'qm-overlay-suppressed\', suppress);\n    /* 与 shim 既有 syncBarSuppression 协同，不重复改浮层 style */\n    OV.suppressed = suppress;\n    OV.lastCheck = { modalOpen: modalOpen, bigOpen: bigOpen, kaiOpen: kaiOpen };\n  }\n  OV.syncSuppress = syncSuppress;\n\n  function mount() {\n    injectCss();\n    injectAnchors();\n    syncSuppress();\n    try {\n      var mo = new MutationObserver(function () { syncSuppress(); });\n      mo.observe(document.body, { attributes: true, attributeFilter: [\'class\', \'style\'] });\n      [\'modal\', \'bigMap\', \'kai\'].forEach(function (id) {\n        var el = document.getElementById(id);\n        if (el) mo.observe(el, { attributes: true, attributeFilter: [\'style\', \'class\'] });\n      });\n      OV.observer = mo;\n    } catch (e) { }\n    /* 低频兜底：模态由 JS 直接改 display 时 MutationObserver 已覆盖，这里只防 WebView 差异 */\n    OV.timer = setInterval(syncSuppress, 400);\n    OV.mounted = true;\n  }\n\n  if (document.readyState === \'loading\')\n    document.addEventListener(\'DOMContentLoaded\', mount);\n  else\n    mount();\n})();\n'

NETWORK_BLOCKS = [
    "qmBuildJs",        # 版本契约 / QM_BUILD_ID / QM_HOTFIX_VERSION
    "qm012Net",         # WebSocket 重连 / hello / pong / 探活
    "qm016Native",      # 原生能力桥 / QM_INTEGRITY / 地址注入
    "qm017Tap",         # TapSDK 登录
    "qm014Telemetry",   # 埋点上报
    "qm015Patch",       # 差量推流
    "qm3lJs",           # 默认服务器地址锁定
]
# 混合模块：含业务渲染函数，只剥联网函数，不整块删
MIXED_BLOCKS = ["qm010Js"]          # 版本比对/热更状态 + syncTilebar（业务）
# 表现层模块：必须原样保留（golden 的视觉 / 交互 / 节奏就在这里）
KEEP_BLOCKS = [
    "qm011Fx", "qm013Feel", "qm3jAlgo", "qm3jData", "st2xJs",
    "qm3aJs", "qm3bJs", "qm3dJs", "qm3eJs", "qm3gJs", "qm3hJs",
    "qm3iJs", "qm3jJs", "qm3kJs", "qm3mJs",
    # v0.1.8 热更覆盖层新增：体验层（QM018_TILE 别名 / 礼盒池 / tasks≤3 /
    # 战斗三态 Tab / 日期并入）与 565 张立绘索引。两者纯本地、零联网，
    # 显式白名单，防止通用内容识别误删。
    "qm018Js", "qm018Liehui",
]
NET_WORDS = [
    "WebSocket", "ws://", "wss://", "sock.", "new WebSocket", "QM_SERVER_URL",
    "QM_HOTFIX_VERSION", "QM_INTEGRITY", "tapLogin", "hello_ack",
    "net_events_since", "net_full_sync", "XMLHttpRequest", "fetch(",
    # 联机 main README / BUILD_ID.json 里出现、单机绝不能搬的词
    "usesCleartextTraffic", "qm.local", "default_ws", "server_pkg",
    "android_pkg", "INTEGRITY.json", "BUILD_ID.json", "getInviteCode",
]

# v0.1.8 基准：联网模块可能新增 / 改名（qm018 系列），不能只靠硬编码 id。
# 强信号命中任意一个即判联网；弱信号需累计 >= 2 个。
NET_STRONG = ["new WebSocket", "sock.onmessage", "WebSocket(", "XMLHttpRequest",
              "fetch(", "ws://", "wss://", "hello_ack", "net_full_sync", "tapLogin"]
NET_WEAK = ["QM_HOTFIX_VERSION", "QM_SERVER_URL", "hotfixHealthy", "checkHotfix",
            "net_events", "telemetry", "baseSend", "reconnect(", "QM_INTEGRITY",
            "tapState", "QM_TAP", "diffPatch", "热更状态", "版本比对"]

# 本轮 8 项对齐范围：工具只做「标记存在性」核验，是否真正对齐由差异登记表逐屏判定。
ALIGNMENT_SCOPE = [
    {"name": "战斗三页 Tab（战斗/调息/背包）", "where": "client",
     "markers": ["调息", "背包", "qmBattlePane"], "min": 2},
    {"name": "敌我卡片上移", "where": "client",
     "markers": ["btAllyRow", "btEnemyRow", "btCardHTML"], "min": 2},
    {"name": "主界面三列底栏与日期并入标题行", "where": "client",
     "markers": ["tilebar", "tbrow", "月相"], "min": 2},
    {"name": "800×360 小地图上移 30px", "where": "client",
     "markers": ["miniWrap", "800", "360"], "min": 2},
    {"name": "悬赏 tasks 数组最多 3 条 + 老档 p.task 迁移", "where": "client+shim",
     "markers": ["tasks", "p.task", "board"], "min": 1},
    {"name": "开窍礼盒池", "where": "client+shim",
     "markers": ["giftPool", "开窍礼盒"], "min": 1},
    {"name": "特殊地块 r99c87", "where": "engine",
     "markers": ["99", "87"], "min": 2},
    {"name": "特殊地块 r100c87", "where": "engine",
     "markers": ["100", "87"], "min": 2},
]


def detect_network_blocks(text):
    """遍历所有 <script id=...>，按【内容】识别联网块，返回 (id, span, 强/弱命中)。
    v0.1.8 新增或改名的模块也能被抓到，避免硬编码清单漏项。"""
    found = []
    for m in re.finditer(r'<script\s+id="([^"]+)"[^>]*>', text, re.I):
        sid = m.group(1)
        close = text.find("</script>", m.end())
        if close < 0:
            continue
        body = text[m.end():close]
        strong = [s for s in NET_STRONG if s in body]
        weak = [s for s in NET_WEAK if s in body]
        if strong or len(weak) >= 2:
            found.append((sid, (m.start(), close + len("</script>")), strong, weak))
    return found


def engine_golden_checks(engine_text, client_text=""):
    """v0.1.8 实证结构（来自 hotfix/v0.1.8.zip + manifest.json）：
      · engine.js：全仓零「老千八」、短名「寒潭」/「寒潭深处」、两特殊地块迁址；
      · client.html 的 qm018Js：window.QM018_TILE() 历史别名兜底（ALIAS 映射）。
    即「别名兜底在表现层、不在规则层」，所以做【跨文件联合校验】，
    不再要求 engine 里必须有 tileName()/QM018_TILE()。全过才允许整份替换。"""
    e_ok = ("老千八" not in engine_text and '"寒潭"' in engine_text
            and "寒潭深处" in engine_text)
    c_ok = ("window.QM018_TILE" in client_text and "ALIAS" in client_text
            and "老千八" in client_text)   # ALIAS 的键就是待归一化的旧名
    return {
        "engine_zero_old_names": "老千八" not in engine_text,
        "engine_short_names": '"寒潭"' in engine_text and "寒潭深处" in engine_text,
        "client_alias_QM018_TILE": "window.QM018_TILE" in client_text,
        "client_alias_mapping": "ALIAS" in client_text,
        "has_tileName": bool(re.search(r"\btileName\s*\(", engine_text)),
        "has_QM018_TILE_in_engine": "QM018_TILE" in engine_text,
        "no_laoganba": "老千八" not in engine_text,
        "bytes": len(engine_text.encode("utf-8")),
        "lines": engine_text.count("\n") + 1,
        "accepted": e_ok and c_ok,
    }


# ===== 写死的 golden 落盘位置（用户口径：D:\更新存放\0联机版_client.html / 0联机版_engine.js）=====
# 联机 main 动一次，把这两个文件覆盖一次，再跑一次本脚本即可完成整包叠加。
DEFAULT_WIN_DIR = r"D:\更新存放"
DEFAULT_CLIENT_NAME = "0联机版_client.html"
DEFAULT_ENGINE_NAME = "0联机版_engine.js"
DEFAULT_CSS_NAME = "0联机版.css"
REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS = REPO_ROOT / "app/src/main/assets"


def golden_dir_candidates():
    out = []
    env = os.environ.get("QM_GOLDEN_DIR")
    if env:
        out.append(Path(env))
    out += [Path(DEFAULT_WIN_DIR), Path.cwd() / "更新存放",
            Path(__file__).resolve().parents[1] / "更新存放",
            Path("/data/workspace/更新存放")]
    seen, uniq = set(), []
    for p in out:
        k = str(p)
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def show_path(p):
    s = str(p)
    return s.replace("/", "\\") if s.startswith("D:") else s


def resolve_golden(filename, explicit=None):
    """显式参数优先；否则按写死路径依次找（Windows D 盘 → 本机目录 → 沙盒目录）。"""
    if explicit:
        return Path(explicit)
    for d in golden_dir_candidates():
        p = d / filename
        if p.exists():
            return p
    return Path(DEFAULT_WIN_DIR) / filename   # 不存在时给出明确报错路径


def write_utf8(p, s):
    with io.open(str(p), "w", encoding="utf-8", newline="") as f:
        f.write(s)


def read_utf8(p):
    raw = Path(p).read_bytes()
    return raw.decode("utf-8-sig"), raw[:3] == b"\xef\xbb\xbf"


def backup_file(src, backup_root, label):
    """写回仓库前留一份原文件（不覆盖历史备份）。纯字节复制，不改编码。"""
    src = Path(src)
    if not src.exists():
        return None
    d = Path(backup_root) / time.strftime("%Y%m%d_%H%M%S")
    d.mkdir(parents=True, exist_ok=True)
    dst = d / label
    # copyfile 而非 copy2：只复制字节，不复制 mtime/权限，避免受限目录 utime 报错
    shutil.copyfile(src, dst)
    return str(dst)


def bump_version(name, code, backup_root):
    """联机动一次、单机跟着叠一次：版本标识与进度号一起走。
    只改 gradle.properties 两行 + build.gradle 的两处 fallback 默认值；
    全部 Python UTF-8 无 BOM 写入，禁用 PowerShell 5.1 的 Set-Content -Encoding UTF8。"""
    gp = REPO_ROOT / "gradle.properties"
    bg = REPO_ROOT / "app/build.gradle"
    backup_file(gp, backup_root, "gradle.properties")
    backup_file(bg, backup_root, "app_build.gradle")
    t = read_utf8(gp)[0]
    t = re.sub(r"(?m)^QM_APP_VERSION_NAME=.*$", "QM_APP_VERSION_NAME=" + name, t)
    t = re.sub(r"(?m)^QM_APP_VERSION_CODE=.*$", "QM_APP_VERSION_CODE=" + str(code), t)
    t = re.sub(r"offline-0\.6 = 原战斗面板复用/字段契约修复版",
               name + " = 对齐联机 main 的整包进度号", t)
    write_utf8(gp, t)
    b = read_utf8(bg)[0]
    b = re.sub(r"findProperty\('QM_APP_VERSION_NAME'\)\s*\?:\s*'[^']*'",
               "findProperty('QM_APP_VERSION_NAME') ?: '" + name + "'", b)
    b = re.sub(r"findProperty\('QM_APP_VERSION_CODE'\)\s*\?:\s*'[^']*'",
               "findProperty('QM_APP_VERSION_CODE') ?: '" + str(code) + "'", b)
    write_utf8(bg, b)
    return {"version_name": name, "version_code": code,
            "gradle_properties": str(gp), "build_gradle": str(bg), "bom": False}


def find_block(script_id, text):
    """返回 (start, end)；精确匹配 <script id="X"> ... </script>。"""
    m = re.search(r'<script\s+id="' + re.escape(script_id) + r'"[^>]*>', text, re.I)
    if not m:
        return None
    close = text.find("</script>", m.end())
    if close < 0:
        return None
    return m.start(), close + len("</script>")


def match_brace(text, open_idx):
    """从第一个 { 起做括号配平，返回配对 } 的下标（跳过引号与注释）。"""
    depth, i, n = 0, open_idx, len(text)
    quote, esc, line_comment, block_comment = None, False, False, False
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if line_comment:
            if c == "\n":
                line_comment = False
            i += 1
            continue
        if block_comment:
            if c == "*" and nxt == "/":
                block_comment = False
                i += 2
                continue
            i += 1
            continue
        if quote:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                quote = None
            i += 1
            continue
        if c in ('"', "'", "`"):
            quote = c
            i += 1
            continue
        if c == "/" and nxt == "/":
            line_comment = True
            i += 2
            continue
        if c == "/" and nxt == "*":
            block_comment = True
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def remove_functions(body, names):
    """按函数定义边界整块删除（用括号配平，避免留下断裂的函数体）。
       同时支持 window.NAME=function(...){...}; 这类赋值式定义。"""
    removed = []
    for name in names:
        for _ in range(3):
            m = re.search(r"(?:function\s+" + re.escape(name) +
                          r"\s*\(|window\." + re.escape(name) +
                          r"\s*=\s*function\s*\()[^)]*\)\s*\{", body)
            if not m:
                break
            oi = body.index("{", m.start())
            ci = match_brace(body, oi)
            if ci < 0:
                break
            end = ci + 1
            # 吞掉赋值式尾随的分号
            if end < len(body) and body[end] == ";":
                end += 1
            removed.append(name)
            body = body[:m.start()] + body[end:]
    return body, removed


def strip_net_lines(body):
    """剥掉混合块里的联网函数（整块）与联网分支行，保留业务渲染函数。"""
    body, fns = remove_functions(body, ["hotfixInfo", "paintVer", "qmBuildCheck"])
    out, removed = [], list(fns)
    for ln in body.split("\n"):
        if re.search(r"var BASE=|var _oldCheck=|var srv=|var srvBase=|"
                     r"qmBuildCheck|qmBuildWarn|QM_BUILD_SEEN|QM_BUILD_ID|QM_HOTFIX|"
                     r"hotfixHealthy|checkHotfix|getHotfix|setInterval\(paintVer|"
                     r"setTimeout\(paintVer|qmBuildBar|主版本不同步|服务端白名单缺意图|"
                     r"页面健康上报|版本比对|热更状态|intents_ok|srvBase|_oldCheck|BASE=", ln):
            removed.append(ln.strip()[:110])
            continue
        out.append(ln)
    return "\n".join(out), removed


def extract_onmessage(text):
    """把 sock.onmessage=e=>{...} 的函数体抽出来，改造成 QM_RENDER_FRAME(m)。"""
    m = re.search(r"sock\.onmessage\s*=\s*e\s*=>\s*\{", text)
    if not m:
        return None, None, []
    open_idx = text.index("{", m.start())
    close_idx = match_brace(text, open_idx)
    if close_idx < 0:
        return None, None, []
    body = text[open_idx + 1:close_idx]
    # 剔除联网帧分支（整行），保留 snapshot / codex / toast / notice 等业务渲染分支
    kept, dropped = [], []
    for ln in body.split("\n"):
        if re.search(r"^\s*(?:let|var|const)\s+m\s*;?\s*try\s*\{\s*m\s*=\s*JSON\.parse\(e\.data\)", ln):
            dropped.append(ln.strip()[:110])
            continue
        if re.search(r"hello_ack|hello|pong|net_events|net_full_sync|type\s*===\s*'patch'|版本比对", ln):
            dropped.append(ln.strip()[:110])
            continue
        # 版本契约 / 热更校验属于被删模块，留下会形成哑引用（函数未定义）
        if re.search(r"qmBuildCheck|qmBuildWarn|QM_BUILD_SEEN|m\.type==='build'", ln):
            dropped.append(ln.strip()[:110])
            continue
        ln = re.sub(r"(?:var|let|const)\s+m\s*=\s*JSON\.parse\(e\.data\)[^;]*;?",
                    "/* m 由 QM_OFFLINE.emitFrame() 本地传入，无网络解析 */", ln)
        kept.append(ln)
    frame = ("\n/* 整包对齐：原 sock.onmessage 的非联网帧分支抽成本地帧入口。\n"
             "   QM_OFFLINE.emitFrame(frame) → window.QM_RENDER_FRAME(m)；无连接、无握手、无地址。 */\n"
             "window.QM_RENDER_FRAME=function(m){\n" + "\n".join(kept) + "\n};\n")
    return (m.start(), close_idx + 1), frame, dropped


def replace_connect(text):
    """整块替换 $('#connect').onclick=()=>{...}：
    先在其内部抽出 onmessage 的非联网帧分支，再把整个箭头函数换成本地 start()。
    不逐行删，避免留下 WebSocket 构造 / sock.onopen / onclose 等哑引用。"""
    m = re.search(r"\$\('#connect'\)\.onclick\s*=\s*\(\s*\)\s*=>\s*\{", text)
    if not m:
        return text, None, []
    open_idx = text.index("{", m.start())
    close_idx = match_brace(text, open_idx)
    if close_idx < 0:
        return text, None, []
    body = text[open_idx + 1:close_idx]
    onm = re.search(r"sock\.onmessage\s*=\s*e\s*=>\s*\{", body)
    frame, dropped = "", []
    if onm:
        oi = body.index("{", onm.start())
        ci = match_brace(body, oi)
        if ci > 0:
            inner = body[oi + 1:ci]
            kept = []
            for ln in inner.split("\n"):
                if re.search(r"^\s*(?:let|var|const)\s+m\s*;?\s*try\s*\{\s*m\s*=\s*JSON\.parse\(e\.data\)", ln):
                    dropped.append(ln.strip()[:110])
                    continue
                if re.search(r"hello_ack|\bhello\b|\bpong\b|net_events|net_full_sync|"
                             r"qmBuildCheck|qmBuildWarn|QM_BUILD_SEEN|m\.type==='build'|版本比对", ln):
                    dropped.append(ln.strip()[:110])
                    continue
                ln = re.sub(r"(?:var|let|const)\s+m\s*=\s*JSON\.parse\(e\.data\)[^;]*;?",
                            "/* m 由 QM_OFFLINE.emitFrame() 本地传入，无网络解析 */", ln)
                kept.append(ln)
            frame = ("\n/* 整包对齐：原 sock.onmessage 的非联网帧分支抽成本地帧入口。\n"
                     "   QM_OFFLINE.emitFrame(frame) → window.QM_RENDER_FRAME(m)；无连接、无握手、无地址。 */\n"
                     "window.QM_RENDER_FRAME=function(m){\n" + "\n".join(kept) + "\n};\n")
    repl = ("$('#connect').onclick=()=>{ window.QM_OFFLINE.start(); };\n" + frame +
            "/* 整包对齐：连接构造 / 生命周期回调 / 握手帧整块移除，\n"
            "   改由 QM_OFFLINE.start() 本地启动 + emitFrame() 喂帧。 */\n")
    return text[:m.start()] + repl + text[close_idx + 1:], {
        "to": "QM_OFFLINE.start() + QM_RENDER_FRAME(m)", "dropped_net_branches": len(dropped),
        "sample": dropped[:8],
    }, dropped


def local_stubs():
    """被删模块 → 本地 stub：地址常量空串 / 意图队列同步分发 / 埋点 no-op /
    战斗回合序列本地生成 / 日结结算本地算并写回 OfflineStore。
    全部给明确返回值，杜绝 NaN / undefined / 静默 return 这类哑引用。"""
    return r"""
<!-- ===== 整包对齐：被删联网模块 → 本地 stub（zero-network） ===== -->
<script id="qmOfflineStubs">
(function(){
  'use strict';
  /* ① 地址常量 → 空串；不初始化任何连接、不读取任何服务器地址 */
  window.QM_SERVER_URL = '';
  window.QM_SERVER_BUILTIN = '';
  window.QM_BUILD_ID = 'offline-local';
  window.QM_HOTFIX_VERSION = '';
  /* ② 埋点包装 → no-op（只写本机 Bug 缓冲，不产生任何请求） */
  window.qm014Report = function(){ return { ok:true, offline:true, dropped:0 }; };
  window.qmTelemetry = function(){ return false; };
  window.__QM_TELEMETRY__ = { push:function(){ return 0; }, flush:function(){ return 0; } };
  /* ③ 原生能力桥 → 本地 stub：完整性恒本地通过、无热更通道 */
  window.QM_INTEGRITY = { ok:true, status:'offline-local', native:false };
  window.QMApp = window.QMApp || {};
  if(typeof window.QMApp.hotfixHealthy!=='function')
    window.QMApp.hotfixHealthy=function(){ return true; };
  /* ④ 意图队列同步分发 / 本地帧发生器：由 offline-shim.js 提供实现，
        这里只保证「全局量一定存在」，调用方不会拿到 undefined。 */
  window.QM_OFFLINE = window.QM_OFFLINE || {
    intent:function(o){ return { ok:false, offline:true, type:(o&&o.type)||'' }; },
    emitFrame:function(frame){
      if(typeof window.QM_RENDER_FRAME==='function')
        try{ window.QM_RENDER_FRAME(frame); return true; }catch(e){ return false; }
      return false;
    },
    start:function(){ return true; },
    buildId:'offline-local'
  };
  /* ⑤ 战斗回合序列本地生成 / 日结结算本地算并写回 OfflineStore：
        实现位于 offline-shim.js（emitBattleFrame / maybeSettleDay / saveState），
        本层不做裁决、不伪造服务端结果。 */
  window.QM_LOCAL_AUTHORITY_NOTE = 'battle-rounds:local, day-settlement:local, opponent:local-NPC';
  /* ⑥ 本地日结入口：v0.1.8 把日期并入标题行，联机版的「推进 1 日」按钮随之消失。
     单机补一个本地按钮（沿用旧 id=fast，保持老档/老探针兼容），点击只走
     QM_OFFLINE.intent({type:'day_advance',days:1})，不产生任何请求、不查服务端。
     轮询等待 qm018Js 动态创建的 #qm018Date 出现后再插入。 */
  (function(){
    function localDay(){
      try{ if(window.QM_OFFLINE&&window.QM_OFFLINE.intent)
             window.QM_OFFLINE.intent({type:'day_advance',days:1}); }catch(e){}
    }
    /* 事件委托挂在 document 捕获阶段：v0.1.8 的 layoutOnce() 会重排主界面 DOM，
       直接给 #fast 绑 onclick 会被重排丢掉；委托不受节点重建影响，且先于
       联机版可能存在的占位 handler 执行。 */
    document.addEventListener('click',function(e){
      var n=e.target;
      while(n && n!==document){
        if(n.id==='fast'){
          try{ e.preventDefault(); e.stopPropagation(); }catch(_){}
          localDay(); return;
        }
        n=n.parentNode;
      }
    },true);
    /* 若将来联机版删掉了 #fast，动态补一个本地入口（标题行日期旁）。 */
    var tries=0;
    var timer=setInterval(function(){
      tries++;
      if(document.getElementById('fast')){ clearInterval(timer); return; }
      var host=document.getElementById('qm018Date')||
               document.getElementById('clock')||document.getElementById('moonTag');
      if(host && host.parentNode){
        var b=document.createElement('button');
        b.id='fast'; b.type='button'; b.className='mini'; b.textContent='推进 1 日';
        b.style.cssText='margin-left:6px;font-size:11px;padding:2px 7px';
        host.parentNode.insertBefore(b,host.nextSibling);
        clearInterval(timer); return;
      }
      if(tries>80) clearInterval(timer);
    },150);
  })();
})();
</script>
<script src="engine.js"></script>
<!-- 联机初始档静态常量表（不抄后期存档值）；与 engine.js 规则层同源 -->
<script src="initial_stats.js"></script>
<script src="offline-shim.js"></script>
<!-- 立绘索引：正向更新，整包对齐时原样回缝 -->
<script src="art/gu_index.js"></script>
"""


def extract_art_keep(offline_client):
    """从当前离线 client.html 抽出【立绘正向更新】的专属块，供回缝。"""
    if not offline_client or not Path(offline_client).exists():
        return {"css": "", "scripts": [], "note": "未提供离线 client，立绘块需人工回缝"}
    s = read_utf8(offline_client)[0]
    css = ""
    m = re.search(r'<style id="qmGuArtCss">(.*?)</style>', s, re.S)
    if m:
        css = m.group(0)
    # 立绘相关渲染函数（按函数名精确切，避免把整包业务脚本搬过来）
    fns = []
    for name in ["guArtOf", "renderCodex", "showGuIntro"]:
        mm = re.search(r"function\s+" + name + r"\s*\(", s)
        if not mm:
            continue
        oi = s.find("{", mm.start())
        ci = match_brace(s, oi)
        if ci > 0:
            fns.append(s[mm.start():ci + 1])
    return {"css": css, "scripts": fns, "note": "立绘专属 CSS / 渲染函数（从本仓离线包抽取）"}


def align(args):
    golden, had_bom = read_utf8(args.golden)
    # 版本契约在 qmBuildJs 整块删除之前抓取；不写死 v0.1.8，联机每次更新都如实记录。
    bid = re.search(r"QM_BUILD_ID\s*=\s*['\"]([^'\"]+)", golden)
    hid = re.search(r"QM_HOTFIX_VERSION\s*=\s*['\"]([^'\"]+)", golden)
    baseline_version = bid.group(1) if bid else "unknown"
    report = {
        "tool": "align_golden.py",
        "baseline": "lindebumianye/- main（唯一基准，只读 golden）",
        "baseline_md5": "66d700e3dd0074aea953010c8a922f64",
        "baseline_md5_note": "以随包实测为准；开工单写的 6D0700E3DD0074AEA953010CA8922F64 是笔误，作废，不做匹配",
        "baseline_frozen": "联机 main 已冻结于合炼三修后，不出 v0.1.9；将来若出只换 manifest/版本号，client.html 必须与本 md5 逐字一致",
        "baseline_version": baseline_version,
        "baseline_hotfix": hid.group(1) if hid else "unknown",
        "golden": str(args.golden),
        "golden_engine": str(args.golden_engine or ""),
        "write_repo": not args.preview,
        "out": str(args.out),
        "art_mode": args.art_mode,
        "golden_had_bom": had_bom,
        "golden_bytes": len(golden.encode("utf-8")),
        "golden_lines": golden.count("\n") + 1,
        "deleted_blocks": [], "stripped_blocks": [], "kept_blocks": [],
        "replacements": {}, "stubs": [], "engine_golden": {}, "alignment_scope": [],
        "detected_network_blocks": [], "art_policy": {},
        "dead_refs": [], "net_scan": {}, "warnings": [],
    }

    # ① 删纯联网块：硬编码清单 + 通用内容识别（v0.1.8 新模块兜底）
    detected = detect_network_blocks(golden)
    report["detected_network_blocks"] = [
        {"id": sid, "strong": st[:6], "weak": wk[:6]} for sid, _, st, wk in detected]
    ids_hard = set(NETWORK_BLOCKS)
    ids_detected = {d[0] for d in detected}
    # 「新增块」只统计真正被内容识别补删的块，不含白名单 / 已知混合块
    ids_new_deleted = {d[0] for d in detected
                       if d[0] not in ids_hard and d[0] not in KEEP_BLOCKS
                       and d[0] not in MIXED_BLOCKS}
    report["replacements"]["network_block_detection"] = {
        "hardcoded": sorted(ids_hard), "detected": sorted(ids_detected),
        "new_in_v018_deleted": sorted(ids_new_deleted),
    }
    spans = []
    for b in NETWORK_BLOCKS:
        sp = find_block(b, golden)
        if sp:
            spans.append((b, sp))
    # 通用识别出的新块：若不在表现层白名单、也不是已知混合块 → 一并整块删
    for sid, sp, st, wk in detected:
        if sid in ids_hard or sid in KEEP_BLOCKS or sid in MIXED_BLOCKS:
            continue
        spans.append((sid, sp))
        report["warnings"].append(
            "v0.1.8 新增联网块 %s 由内容识别捕获并整块删除（强信号 %s）" % (sid, st[:3]))
    spans = list({b: sp for b, sp in spans}.items())
    for b, (a, z) in sorted(spans, key=lambda x: -x[1][0]):
        golden = golden[:a] + "\n<!-- 整包对齐：已删除联网模块 " + b + "（本地 stub 见 qmOfflineStubs） -->\n" + golden[z:]
        report["deleted_blocks"].append(b)

    # ② 混合块剥联网函数
    for b in MIXED_BLOCKS:
        sp = find_block(b, golden)
        if not sp:
            continue
        a, z = sp
        body = golden[a:z]
        stripped, removed = strip_net_lines(body)
        golden = golden[:a] + stripped + golden[z:]
        report["stripped_blocks"].append({"id": b, "removed_lines": len(removed), "sample": removed[:5]})

    # ③ connect 整块 → QM_OFFLINE.start() + QM_RENDER_FRAME(m)
    golden, conn, dropped = replace_connect(golden)
    if conn:
        report["replacements"]["connect + sock.onmessage"] = conn
    else:
        # 兼容没有 connect 包裹的 golden：退回单独抽 onmessage
        sp, frame, dropped = extract_onmessage(golden)
        if sp:
            a, z = sp
            golden = golden[:a] + frame + golden[z:]
            report["replacements"]["sock.onmessage"] = {
                "to": "window.QM_RENDER_FRAME(m)", "dropped_net_branches": len(dropped),
                "sample": dropped[:6],
            }
        else:
            report["warnings"].append(
                "golden 中未找到 connect / sock.onmessage；若 golden 版本不同，需按对照表人工接线")
    # 兜底：单行 sock.onopen / onclose / onerror / WebSocket 构造若仍残留，整行删除
    leftovers = []
    for pat in [r"^\s*sock\.onopen\s*=.*?;\s*$", r"^\s*sock\.onclose\s*=.*?;\s*$",
                r"^\s*sock\.onerror\s*=.*?;\s*$", r"^\s*try\{\s*sock\s*=\s*new WebSocket.*?$"]:
        golden, k = re.subn(pat, "", golden, flags=re.M)
        leftovers.append(k)
    report["replacements"]["sock_lifecycle_lines_removed"] = sum(leftovers)

    # ④ 统一 send() 为本地意图队列；删掉重复的转发式定义
    n_send = len(re.findall(r"function\s+send\s*\(", golden))
    LOCAL_SEND = "function send(o){ try{ return window.QM_OFFLINE.intent(o); }catch(e){ return false; } }"
    # golden 的 send 是整行单行定义；按行替换，避免 [^}]* 只吃掉前半段留下 sock.send
    def _send_line(m):
        return LOCAL_SEND if "sock" in m.group(0) else m.group(0)
    golden = re.sub(r"^.*function\s+send\s*\([^)]*\)\s*\{.*$", _send_line, golden, flags=re.M)
    golden = re.sub(r"function\s+send\s*\(o\)\s*\{\s*if\s*\(\s*window\.send\s*\)[^\n]*\n?", "", golden)
    report["replacements"]["send()"] = {
        "before_defs": n_send,
        "after": "function send(o){ return QM_OFFLINE.intent(o); }（同步分发，无队列积压、无重连）",
    }

    # ⑤ 地址常量 → 空串
    n_addr = len(re.findall(r"ws://[0-9A-Za-z.:]+", golden))
    golden = re.sub(r"ws://[0-9A-Za-z.:]+", "", golden)
    golden = re.sub(r"wss://[0-9A-Za-z.:]+", "", golden)
    golden = golden.replace("服务器地址（默认锁定）", "本地单机 · 无服务器地址")
    report["replacements"]["network_addresses"] = {"count": n_addr, "to": "空串"}

    # ⑥ 删除登录区联网 DOM + 账号体系，改成隐私两按钮 → 本地启动
    #    联机 main README 明列「服务器地址输入框 / 账号审核 / 邀请码 / Tap 登录」，
    #    这些都属于「联网相关一律不搬」；单机登录不能出现任何全服/账号概念。
    n_login = 0
    for pat in [
        r'<button[^>]*id="qmTapLogin"[^>]*>[^<]*</button>',
        r'<div[^>]*id="qmTapHint"[^>]*>[^<]*</div>',
        r'<details[^>]*id="qmSelfEntry"[^>]*>.*?</details>',
        r'<label[^>]*>服务器地址[^<]*</label>',
        r'<input[^>]*id="url"[^>]*>',
        r'<div[^>]*id="qm3lUrlTip"[^>]*>[^<]*</div>',
        r'<button[^>]*id="qm3lUrlReset"[^>]*>[^<]*</button>',
        r'<label[^>]*>邀请码[^<]*</label>\s*<input[^>]*id="code"[^>]*>',
        r'<label[^>]*>账号[^<]*</label>\s*<input[^>]*id="aid"[^>]*>',
        r'<select[^>]*id="gender"[^>]*>.*?</select>',
        r'<select[^>]*id="birth"[^>]*>.*?</select>',
        r'<label[^>]*>本地单机 · 无服务器地址[^<]*</label>',
    ]:
        golden, k = re.subn(pat, "", golden, flags=re.S)
        n_login += k
    golden = re.sub(r'(<button[^>]*id="connect"[^>]*>)[^<]*(</button>)',
                    r'\1进入离线自测\2', golden)
    # 文案收口：注册/登录、全服唯一、账号密码提示一律换成本机口径。
    text_swaps = [
        ("蛊 仙 传 · 注 册 / 登 录", "蛊 仙 传 · 单机公测"),
        ("注 册 / 登 录", "进入离线自测"),
        ("账号不可重复，昵称全服唯一。下次打开会自动填好账号密码，点一下「进入离线自测」即可。",
         "纯离线单机公测：无需账号、无需联网，进度与设置仅存本机。"),
        ("账号不可重复，昵称全服唯一。下次打开会自动填好账号密码，点一下「注 册 / 登 录」即可。",
         "纯离线单机公测：无需账号、无需联网，进度与设置仅存本机。"),
        ("昵称（全服唯一，1~16 字）", "昵称（仅存本机，1~16 字）"),
        ("账号（2~20 字，全服唯一）", "本机昵称"),
        ("服务器：内置默认值", "纯离线 · 无服务器"),
        ("演示不可用（服务端权威时钟）", "推进 1 日"),
        # v0.1.8 UI 上残留的「在线 / 服务端权威」概念：单机一律不显示
        ("' · 服务端权威'", "''"),
        ("'已在线 · '+me.nick+' · 服务端权威 · 在线 '+world.onlineCount",
         "'纯离线 · '+me.nick+' · 进度仅存本机'"),
        ("服务端权威时钟，客户端不能快进", "纯离线 · 本地日结"),
        ("「服务端权威」字样移到「蛊 仙 传」标题后面（黄色箭头所指）",
         "本地单机：标题行不显示任何在线概念"),
        ("摆摊面板（服务端权威）", "摆摊面板（本地）"),
        # 主界面 / 说明文案里残留的「服务端 / 连接」概念
        ("未连接 · 客户端只发意图，全部数值由服务端裁决",
         "纯离线 · 全部数值本地计算，进度仅存本机"),
        ("（服务端推进）", "（本地推进）"),
        ("（服务端 BFS）", "（本地寻路）"),
        ("未收到可选蛊列表，请重连", "暂无可选蛊，请稍后再试"),
        ("下一结算概率由服务端裁决<br>", "下一结算概率由本地算法决定<br>"),
    ]
    n_text = 0
    for a, b in text_swaps:
        n_text += golden.count(a)
        golden = golden.replace(a, b)
    # 联机版给 #fast 绑的「服务端权威时钟」占位 handler 整行删除，
    # 点击统一走 stub 的 document 捕获阶段事件委托 → 本地日结。
    golden, k_fast = re.subn(r"^\s*\$\('#fast'\)\.onclick\s*=.*?;\s*$", "", golden, flags=re.M)
    report["replacements"]["login_network_dom"] = {
        "removed": n_login, "text_swaps": n_text, "fast_placeholder_removed": k_fast,
        "to": "隐私两按钮（PrivacyLocal）→ QM_OFFLINE.start()；零账号/零服务器地址/零全服概念"}
    # 删掉登录卡里「首次登录即注册 / 账号密码 / 全服唯一」的说明块
    golden, k_desc = re.subn(
        r'<div[^>]*class="kv"[^>]*>[^<]*首次登录即.*?</div>', "", golden, flags=re.S)
    report["replacements"]["login_network_dom"]["desc_removed"] = k_desc

    # ⑥b 联机登录表单美化脚本（qm3mJs）整段换成本地最小实现。
    #    原脚本引用 aid / pass / code / gender / birth / url，删了 DOM 后虽因
    #    「if(!aid)return」不会执行，但仍是账号体系代码；换成只保留本机昵称、
    #    零账号 / 零密码 / 零邀请码 / 零服务器地址、null-safe 的本地版。
    LOCAL_LOGIN_JS = r"""  var login=$('login');if(!login)return;
  var nick=$('nick'),connect=$('connect');
  if(!connect)return;
  var h2=login.querySelector('h2');if(h2)h2.textContent='蛊 仙 传 · 单机公测';
  var kv=login.querySelector('.kv');
  if(kv)kv.innerHTML='纯离线单机公测：无需账号、无需联网，进度与设置仅存本机。';
  if(nick){nick.placeholder='昵称（仅存本机，1~16 字）';nick.setAttribute('maxlength','16');}
  var form=document.createElement('div');form.id='qm3mForm';
  var lb=document.createElement('label');lb.className='lb';
  lb.textContent='纯离线单机 · 进度仅存本机';form.appendChild(lb);
  if(nick){var d=document.createElement('div');d.className='f-half';
           d.appendChild(nick);form.appendChild(d);}
  login.insertBefore(form,connect);
  connect.textContent='进入离线自测';
  var f=$('qmForget');if(f)login.appendChild(f);
})();"""
    sp = find_block("qm3mJs", golden)
    n_local = 0
    if sp:
        a, z = sp
        body = golden[a:z]
        body2, n_local = re.subn(
            r"  var login=\$\('login'\);.*?\n\}\)\(\);",
            lambda _m: LOCAL_LOGIN_JS, body, count=1, flags=re.S)
        if n_local:
            golden = golden[:a] + body2 + golden[z:]
    report["replacements"]["login_form_js_localized"] = n_local

    # ⑥c qm3gJs 是联机「点连接 → 正在连接服务端… → 已在线/断线 → 15s 超时重试」
    #    的 Loading 状态机，属于「必须联网才能进的界面」概念，整块换成本地启动屏。
    #    保留 qm3gBootShow / qm3gBootHide 两个接口（其它表现层块会调用），
    #    但去掉全部连接/在线/断线/重试文案与观察器。
    LOCAL_BOOT = r"""<script id="qm3gJs">
/* 整包对齐：联机「连接服务端」Loading 状态机 → 本地启动屏（零联网、零连接概念） */
(function(){
  'use strict';
  if(typeof document==='undefined')return;
  var boot=document.getElementById('qmBoot'), txt=document.getElementById('qmBootTxt');
  if(!boot)return;
  function show(t){ if(txt)txt.textContent=t||'正在载入…';
    boot.classList.remove('hide'); boot.classList.add('lock'); boot.style.visibility=''; }
  function hide(){ boot.classList.add('hide'); boot.classList.remove('lock');
    setTimeout(function(){ if(boot.classList.contains('hide'))boot.style.visibility='hidden'; },320); }
  window.qm3gBootShow=show; window.qm3gBootHide=hide;
  setTimeout(hide,650);
})();
</script>"""
    sp_boot = find_block("qm3gJs", golden)
    if sp_boot:
        a, z = sp_boot
        golden = golden[:a] + LOCAL_BOOT + golden[z:]
        report["replacements"]["boot_state_machine_localized"] = 1
    else:
        report["replacements"]["boot_state_machine_localized"] = 0

    # ⑥d 账号体系残留清理：联机版「记住账号/密码/邀请码/自动填好」两处 IIFE
    #    改用「只记本机昵称」，去掉 aid/pass/code/gender/birth 与 qm_login_3h。
    LOCAL_NICK = r"""/* ---------- 本地昵称记忆（纯本机，零账号 / 零密码 / 零自动登录） ---------- */
(function(){
  var KEY='qm_offline_nick';
  var n=document.getElementById('nick');
  try{var s=localStorage.getItem(KEY);if(n&&s)n.value=String(s);}catch(e){}
  document.addEventListener('click',function(ev){
    var t=ev.target;
    if(t&&(t.id==='connect'||(t.closest&&t.closest('#connect')))){
      try{if(n&&n.value)localStorage.setItem(KEY,String(n.value));}catch(e){}
    }
  },true);
})();
"""
    LOCAL_QM3M = LOCAL_NICK + r"""window.qm3mLoginInfo=function(){
  var n=document.getElementById('nick');
  return {offline:true, nick:n?n.value:'', account:false, password:false,
          serverUrl:'', autoLogin:false};
};
"""
    n_mem = 0
    for sid, pat, repl in [
        ("qm3hJs", r"/\* -+ B\. 登录记忆 -+ \*/.*?(?=/\* -+ C\.)", LOCAL_NICK),
        ("qm3mJs", r"/\* -+ 3\. 登录记忆.*?(?=/\* -+ 4\.)", LOCAL_QM3M),
    ]:
        sp = find_block(sid, golden)
        if not sp:
            continue
        a, z = sp
        body = golden[a:z]
        body2, k = re.subn(pat, lambda _m: repl, body, count=1, flags=re.S)
        if k:
            golden = golden[:a] + body2 + golden[z:]
            n_mem += k
    # 登录区 Tap 接入说明整段删除（只是注释，但联机概念不留字面）
    golden, n_tapdoc = re.subn(r"<!-- ===== Tap 登录接入.*?-->", "", golden, flags=re.S)
    report["replacements"]["account_residue_localized"] = {
        "login_memory_blocks": n_mem, "tap_doc_removed": n_tapdoc,
        "to": "只记本机昵称；零账号 / 零密码 / 零邀请码 / 零自动登录 / 零服务端地址"}
    # 清掉指向已删版本条的 CSS 选择器 / skip 列表引用（无联网、但属残留哑引用）
    golden, k1 = re.subn(r"#qmBuildWarn\s*\{[^}]*\}", "", golden)
    golden, k2 = re.subn(r"qmBuildWarn\s*:\s*1\s*,?", "", golden)
    golden = re.sub(r"\{\s*toast\s*:\s*1\s*,\s*qmBoot\s*:\s*1\s*,?\s*\}",
                    "{toast:1,qmBoot:1}", golden)
    report["replacements"]["dangling_version_bar_refs"] = k1 + k2
    report["stubs"] = [
        "地址常量 → 空串（QM_SERVER_URL / BUILTIN）",
        "意图队列 → QM_OFFLINE.intent() 同步分发",
        "埋点包装 → no-op（qm014Report / qmTelemetry）",
        "战斗回合序列 → QM_OFFLINE.emitBattleFrame() 本地生成",
        "日结结算 → maybeSettleDay() 本地算 + saveState() 写回 OfflineStore",
        "完整性 / Tap / 热更 → 本地 stub（恒本地通过、无通道）",
        "反馈浮层 → offline-overlay.js 独立挂载（不进主干）",
    ]

    # ⑦ 注入 stub 层（放在 golden 业务脚本之前）
    marker = re.search(r'<script\s+src="engine\.js"\s*></script>', golden)
    stub = local_stubs()
    if marker:
        golden = golden[:marker.start()] + stub + golden[marker.end():]
    else:
        golden = golden.replace("</head>", stub + "\n</head>", 1)

    # ⑦b' 移植链（offline 本轮）：浮层【独立挂载】，不再从原单机 client.html 回缝。
    #     旧 ⑦b 的 rfind('</head>') 回缝三个 style 块 + btnKaiLocal + qmEncHint +
    #     QM_MM_REFRESH 整段废弃；主干保持 66d700e3… 逐字纯净。
    #     只需一条外链；overlay 文件由本脚本确定性生成（三块 CSS + DOM 锚点 + 收起契约）。
    _ov_link = '<script src="offline-overlay.js"></script>'
    if "offline-overlay.js" not in golden:
        _shim = re.search(r'<script\s+src="offline-shim\.js"\s*></script>', golden)
        if _shim:
            golden = golden[:_shim.end()] + "\n" + _ov_link + golden[_shim.end():]
        else:
            golden = golden.replace("</body>", _ov_link + "\n</body>", 1)
    _ov_out = getattr(args, "overlay_out", "") or str(Path(args.out).parent / "offline-overlay.js")
    write_utf8(_ov_out, OVERLAY_TEMPLATE)
    report["overlay_layer"] = {
        "generated": _ov_out,
        "mode": "独立挂载（A6 兜底新写，非历史原样恢复）",
        "backfill_7b_removed": True,
        "rfind_head_injection_removed": True,
        "client_html_contains_bar_css": "qmBarCss" in golden,
        "client_html_contains_kai_btn": 'id="btnKaiLocal"' in golden,
        "client_html_contains_enc_hint": 'id="qmEncHint"' in golden,
        "client_html_contains_mm_inline": '<script id="qmOfflineMM">' in golden,
        "overlay_external_link": "offline-overlay.js" in golden,
        "z_index_cap": 13000,
        "note": "浮层 CSS / 两个 DOM 锚点 / QM_MM_REFRESH 全部移出主干，由 offline-overlay.js 注入"
    }

    # ⑧ engine.js：整份直接使用、不覆盖、不重写、不「对齐」。
    #     单机 assets/engine.js 与 03_基准R1 根 golden md5 已一致（58c6cf94…）；
    #     只做只读校验并写进报告，绝不 write_utf8 覆盖产物。
    if args.golden_engine and Path(args.golden_engine).exists():
        ge = Path(args.golden_engine).read_bytes()
        ge_md5 = hashlib.md5(ge).hexdigest()
        accepted = ge_md5 == ENGINE_GOLDEN_MD5
        out_engine = args.engine_out or str(Path(args.out).parent / "engine.js")
        cur_md5 = hashlib.md5(Path(out_engine).read_bytes()).hexdigest() if Path(out_engine).exists() else ""
        report["engine_golden"] = {
            "policy": "整份直接使用、不覆盖、不重写",
            "golden_source": str(args.golden_engine),
            "golden_md5": ge_md5,
            "golden_expected": ENGINE_GOLDEN_MD5,
            "current_assets_md5": cur_md5,
            "current_matches": cur_md5 == ENGINE_GOLDEN_MD5,
            "accepted": accepted and (cur_md5 == ENGINE_GOLDEN_MD5),
            "written_to": None,
            "note": "联机仓没有 server/engine.js；服务端 require 工程根 golden。不提供 --engine-out 覆盖入口"
        }
        if not report["engine_golden"]["accepted"]:
            report["warnings"].append("engine.js md5 与 58c6cf94… 不一致，拒绝报绿（不覆盖、只回报）")
    else:
        report["engine_golden"] = {
            "policy": "整份直接使用、不覆盖、不重写", "accepted": False,
            "reason": "未提供 --golden-engine；仅做只读自证，不改动 assets/engine.js"
        }
        report["warnings"].append("未提供 golden engine.js，engine 仅只读自证（不覆盖）")

    # ⑨ 立绘策略：v0.1.8 已自带立绘与图鉴显示功能，默认不再回缝本地函数。
    #    art/ 仍作为 APK 内置资源保留，【不进热更 / 不进差量包】。
    art = extract_art_keep(args.offline_client) if args.art_mode == "local" else {"css": "", "scripts": []}
    if args.art_mode == "local":
        if art["css"]:
            golden = golden.replace("</head>", art["css"] + "\n</head>", 1)
        if art["scripts"]:
            backfill = ("\n<!-- 旧包救急 · 本地立绘回缝（非 v0.1.8 口径） -->\n"
                        '<script id="qmGuArtBackfill">\n' +
                        "\n\n".join(art["scripts"]) + "\n</script>\n")
            golden = golden.replace("</body>", backfill + "</body>", 1)
    report["art_policy"] = {
        "mode": args.art_mode,
        "golden_has_art": True,
        "local_functions_injected": len(art["scripts"]) if args.art_mode == "local" else 0,
        "art_dir": str(args.keep_art or ""),
        "rule": "art/ 作为 APK 内置资源保留；不进热更包、不进差量包、不上传第三方",
        "note": "0.9 的『两个正向更新白名单』已取消：立绘与地名均由 v0.1.8 golden 提供",
    }

    # ⑩ 独立 CSS 快照：只读合并为 <link>（不改写文件、不联网）
    if args.css:
        links = ""
        for c in args.css:
            if Path(c).exists():
                links += '<link rel="stylesheet" href="' + Path(c).name + '">\n'
                report["art_policy"].setdefault("css_snapshots", []).append(str(c))
        if links:
            golden = golden.replace("</head>", links + "</head>", 1)

    # ⑪ 本轮 8 项对齐范围：只做标记存在性核验，不写长描述、不假装判定对齐。
    #    是否真正一致，由差异登记表（操作名 + 两张图 + 归类）逐屏对照。
    engine_text = ""
    if report["engine_golden"].get("accepted") and report["engine_golden"].get("written_to"):
        try:
            engine_text = read_utf8(report["engine_golden"]["written_to"])[0]
        except Exception:
            engine_text = ""
    for item in ALIGNMENT_SCOPE:
        src = engine_text if item["where"] == "engine" else golden
        hits = {m: src.count(m) for m in item["markers"]}
        report["alignment_scope"].append({
            "name": item["name"], "where": item["where"],
            "marker_hits": hits,
            "markers_present": sum(1 for v in hits.values() if v > 0),
            "note": "由 golden 整包带来；需差异登记表逐屏对照确认",
        })

    # ⑩ 零联网扫描：只查「业务代码」，把本地 stub 定义块单独核验
    #    stub 块里的 QM_SERVER_URL='' 之类是「被删模块 → 本地替代」的显式声明，
    #    不是联网代码；但业务代码里出现 WebSocket / sock. / fetch( 一律视为红线失败。
    code = re.sub(r"<!--.*?-->", "", golden, flags=re.S)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    stub_m = re.search(r'<script id="qmOfflineStubs">(.*?)</script>', code, re.S)
    stub_body = stub_m.group(1) if stub_m else ""
    code_wo_stub = (code[:stub_m.start()] + code[stub_m.end():]) if stub_m else code
    code_wo_stub = re.sub(r"//[^\n]*", "", code_wo_stub)
    report["net_scan"] = {w: code_wo_stub.count(w) for w in NET_WORDS}
    report["net_scan"]["zero"] = all(v == 0 for v in report["net_scan"].values())
    # stub 块自身核验：只允许「空串 / no-op / 本地常量」，不允许任何连接构造或请求
    report["stub_scan"] = {
        "has_socket_constructor": "new WebSocket" in stub_body or "new WebSocket" in stub_body,
        "has_fetch": "fetch(" in stub_body or "XMLHttpRequest" in stub_body,
        "has_nonempty_ws_addr": bool(re.search(r"ws://[^\s'\"]+", stub_body)),
        "all_decls_are_local": ("window.QM_SERVER_URL = ''" in stub_body and
                                "window.QM_HOTFIX_VERSION = ''" in stub_body),
    }
    report["net_scan"]["zero"] = (report["net_scan"]["zero"] and
        not report["stub_scan"]["has_socket_constructor"] and
        not report["stub_scan"]["has_fetch"] and
        not report["stub_scan"]["has_nonempty_ws_addr"] and
        report["stub_scan"]["all_decls_are_local"])

    # ⑪ 哑引用审计：区分「被删模块残留」与 golden 自带业务默认值
    dead, benign = [], []
    for i, ln in enumerate(golden.split("\n"), 1):
        if re.search(r"if\s*\(\s*!\s*(?:NET|sock|QMApp|QM_BUILD_ID|qmBuildCheck|qmBuildWarn)\b[^\n]*\)\s*return\s*;", ln):
            dead.append({"line": i, "kind": "已删全局量的静默 return", "text": ln.strip()[:110]})
        elif re.search(r"window\.qmBuildCheck\s*=|qmBuildWarn\s*\(", ln):
            dead.append({"line": i, "kind": "版本契约残留调用", "text": ln.strip()[:110]})
        elif re.search(r"\b(?:qmBuildCheck|qmBuildWarn|QM_BUILD_SEEN)\b", ln):
            benign.append({"line": i, "kind": "已删版本条的 CSS/选择器引用（无调用）",
                           "text": ln.strip()[:110]})
        elif re.search(r"\|\|\s*50\b|Number\([^)]*\)\s*\|\|\s*0\s*;", ln):
            benign.append({"line": i, "kind": "golden 自带业务数值默认值（非联网残留）",
                           "text": ln.strip()[:110]})
    report["dead_refs"] = dead
    report["dead_ref_count"] = len(dead)
    report["benign_defaults"] = benign
    report["benign_default_count"] = len(benign)
    report["net_scan"]["zero"] = report["net_scan"]["zero"] and len(dead) == 0

    # 离线可玩硬底线：整包以 golden 为底之后，本地离线层的四个 script 引用必须都还在。
    # 少了任何一个，APK 会「CI 绿、真机进不去或存档丢」，写回前直接判失败。
    need_scripts = ['src="engine.js"', 'src="initial_stats.js"',
                    'src="offline-shim.js"', 'src="offline-overlay.js"', 'src="art/gu_index.js"']
    report["offline_layer"] = {k: (k in golden) for k in need_scripts}
    report["offline_layer_ok"] = all(report["offline_layer"].values())
    report["net_scan"]["zero"] = report["net_scan"]["zero"] and report["offline_layer_ok"]
    # v0.1.8 基准硬条件：engine 未提供 / 未通过校验 → 明确标「未完成收口」，不报绿。
    # 注意：不把 engine_rejected 并进 net_scan.zero，否则「零联网 PASS」会被误读成有残留。
    report["baseline_complete"] = bool(
        report["engine_golden"].get("accepted") and report["net_scan"]["zero"]
        and not report.get("engine_rejected"))
    if not report["engine_golden"].get("accepted"):
        report["warnings"].append(
            "本轮未拿到 v0.1.8 engine.js：两条链分叉尚未收口，产物仅供预演，不算交付完成")

    # 输出：默认直接写回仓库 assets（跑一次即完成叠加）；--preview 只写演练产物。
    if not args.preview:
        report["backup_client"] = backup_file(args.out, args.backup_dir, "client.html")
    write_utf8(args.out, golden)
    report["output"] = str(args.out)
    report["wrote_repo"] = not args.preview
    report["output_bytes"] = len(golden.encode("utf-8"))
    report["output_lines"] = golden.count("\n") + 1
    report["output_bom"] = False
    if args.report:
        write_utf8(args.report, json.dumps(report, ensure_ascii=False, indent=2))
    return report


def main():
    ap = argparse.ArgumentParser(
        description="整包对齐：联机 main 为唯一基准（开发期工具，不进 APK）\n"
                    "最简用法：把 0联机版_client.html / 0联机版_engine.js 放到 D:\\更新存放，\n"
                    "          直接 python tools/align_golden.py 即可写回仓库 assets。")
    ap.add_argument("--golden", default="", help="联机 main client.html；默认 D:\\更新存放\\0联机版_client.html")
    ap.add_argument("--golden-engine", default="", help="联机 main engine.js；默认 D:\\更新存放\\0联机版_engine.js")
    ap.add_argument("--engine-out", default="", help="engine.js 落盘路径；默认 app/src/main/assets/engine.js")
    ap.add_argument("--art-mode", choices=["golden", "local"], default="golden",
                    help="golden=用联机 main 自带立绘（本轮口径）；local=旧包救急回缝本地函数")
    ap.add_argument("--css", nargs="*", default=[], help="联机版独立 CSS 快照（0联机版.css 存在时自动加入）")
    ap.add_argument("--out", default="", help="client.html 落盘路径；默认 app/src/main/assets/client.html")
    ap.add_argument("--report", default="", help="对齐报告 JSON（默认写 golden 目录）")
    ap.add_argument("--backup-dir", default="", help="写回前原文件备份目录（默认 golden 目录/对齐前备份）")
    ap.add_argument("--preview", action="store_true", help="只写演练产物，不覆盖仓库 assets")
    ap.add_argument("--bump-version", default="", help="同步 versionName，例如 offline-0.11")
    ap.add_argument("--bump-code", type=int, default=0, help="同步 versionCode，例如 24")
    ap.add_argument("--keep-art", default="", help="art/ 资源目录（APK 内置，只读；不进热更）")
    ap.add_argument("--offline-client", default="", help="本仓离线 client.html（仅 art-mode=local 用）")
    ap.add_argument("--overlay-out", default="", help="独立浮层 offline-overlay.js 落盘路径")
    a = ap.parse_args()

    a.golden = str(resolve_golden(DEFAULT_CLIENT_NAME, a.golden))
    a.golden_engine = str(resolve_golden(DEFAULT_ENGINE_NAME, a.golden_engine))
    gdir = Path(a.golden).parent
    a.backup_dir = a.backup_dir or str(gdir / "对齐前备份")
    a.report = a.report or str(gdir / "对齐报告.json")
    a.keep_art = a.keep_art or str(ASSETS / "art")
    a.offline_client = a.offline_client or str(ASSETS / "client.html")
    a.overlay_out = a.overlay_out or str(ASSETS / "offline-overlay.js")
    if not a.css:
        c = gdir / DEFAULT_CSS_NAME
        if c.exists():
            a.css = [str(c)]
    if a.preview:
        a.out = a.out or str(gdir / "对齐产物_client.html")
        a.engine_out = a.engine_out or str(gdir / "对齐产物_engine.js")
    else:
        a.out = a.out or str(ASSETS / "client.html")
        a.engine_out = a.engine_out or str(ASSETS / "engine.js")

    print("=== 整包对齐 · 联机 main 唯一基准 ===")
    print("  golden client : %s" % show_path(a.golden))
    print("  golden engine : %s" % show_path(a.golden_engine))
    print("  写回仓库      : %s" % ("否（preview）" if a.preview else "是 → " + str(ASSETS)))
    if not Path(a.golden).exists():
        print("  ❌ 缺 client.html：把联机 main 最新文件放到 %s" % a.golden)
        return 2
    if not Path(a.golden_engine).exists():
        print("  ⚠️ 缺 engine.js：%s（本次不整份替换规则层，baseline 不收口）" % a.golden_engine)
        a.golden_engine = ""

    r = align(a)
    print("\n整包对齐完成（联机 main @ %s）" % r["baseline_version"])
    print("  删除联网块   : %d %s" % (len(r["deleted_blocks"]), r["deleted_blocks"]))
    print("  新增识别块   : %s" % r["replacements"]["network_block_detection"]["new_in_v018_deleted"])
    print("  剥联网函数   : %d 块" % len(r["stripped_blocks"]))
    print("  send()       : %s" % r["replacements"]["send()"]["after"])
    print("  地址→空串    : %d 处" % r["replacements"]["network_addresses"]["count"])
    print("  engine golden: %s" % ("PASS ✅ tileName/QM018_TILE/老千八0"
          if r["engine_golden"].get("accepted") else "未提供或未通过 ❌（分叉未收口）"))
    print("  立绘策略     : %s（art/ 不进热更）" % r["art_policy"]["mode"])
    print("  对齐范围     : %d 项已登记标记核验" % len(r["alignment_scope"]))
    print("  零联网扫描   : %s" % ("PASS ✅" if r["net_scan"]["zero"] else "FAIL ❌ " + str(r["net_scan"])))
    print("  离线层引用   : %s" % ("PASS ✅ %d/%d" % (sum(r["offline_layer"].values()), len(r["offline_layer"]))
          if r["offline_layer_ok"] else "FAIL ❌ " + str(r["offline_layer"])))
    print("  哑引用残留   : %d" % r["dead_ref_count"])
    print("  baseline_complete : %s" % r["baseline_complete"])
    print("  输出         : %s (%d 行)" % (r["output"], r["output_lines"]))

    if a.bump_version:
        code = a.bump_code or 24
        r["version_sync"] = bump_version(a.bump_version, code, a.backup_dir)
        print("  版本同步     : %s / code %d（gradle.properties + build.gradle，无 BOM）"
              % (a.bump_version, code))
    # 写回仓库后自动跑一次仓库自检：一次命令 = 对齐 + 自检，自检绿了才提交出包。
    if not a.preview and r["net_scan"]["zero"] and r["engine_golden"].get("accepted"):
        import subprocess
        v = subprocess.run([sys.executable, str(REPO_ROOT / "tools/verify_gu_art.py")],
                           cwd=str(REPO_ROOT), capture_output=True, text=True)
        r["verify_exit"] = v.returncode
        r["verify_tail"] = [l for l in v.stdout.splitlines()
                            if "PASS" in l or "FAIL" in l or "结果" in l][-3:]
        print("  仓库自检     : %s" % ("PASS ✅" if v.returncode == 0 else "FAIL ❌"))
        for l in r["verify_tail"]:
            print("      " + l)
    if a.report:
        write_utf8(a.report, json.dumps(r, ensure_ascii=False, indent=2))
    # 写回模式必须 engine 收口 + 离线层完整 + 自检绿，否则拒绝报绿
    ok = (r["net_scan"]["zero"] and r["offline_layer_ok"] and
          (a.preview or (r["engine_golden"].get("accepted") and
                         r.get("verify_exit", 1) == 0)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
