#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
表现层整包对齐移植器 · v0.1.8 基准（开发期工具，不进 APK、零联网、零第三方依赖）

    python3 tools/align_golden.py \
        --golden        D:\\更新存放\\联机版_client.html \
        --golden-engine D:\\更新存放\\v018_engine.js \
        --engine-out    D:\\更新存放\\对齐产物_engine.js \
        --css           D:\\更新存放\\联机版.css \
        --out           D:\\更新存放\\对齐产物_client.html \
        --report        D:\\更新存放\\对齐报告.json \
        --art-mode      golden

【基准】lindebumianye/- main @ v0.1.8 覆盖层（热更已同步线上），只读、不写主线。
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
import io
import json
import os
import re
import sys
from pathlib import Path

# 纯联网模块：整块删除（按 <script id="..."> 精确切，不做模糊匹配）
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
]
NET_WORDS = [
    "WebSocket", "ws://", "wss://", "sock.", "new WebSocket", "QM_SERVER_URL",
    "QM_HOTFIX_VERSION", "QM_INTEGRITY", "tapLogin", "hello_ack",
    "net_events_since", "net_full_sync", "XMLHttpRequest", "fetch(",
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


def engine_golden_checks(text):
    """v0.1.8 engine.js 三大特征：tileName() / QM018_TILE() / 全仓无「老千八」。
    三项全过才允许整份替换；任一不过明确 FAIL，不静默沿用 0.8 规范化版。"""
    return {
        "has_tileName": bool(re.search(r"\btileName\s*\(", text)),
        "has_QM018_TILE": "QM018_TILE" in text,
        "no_laoganba": "老千八" not in text,
        "bytes": len(text.encode("utf-8")),
        "lines": text.count("\n") + 1,
    }


def read_utf8(p):
    raw = Path(p).read_bytes()
    return raw.decode("utf-8-sig"), raw[:3] == b"\xef\xbb\xbf"


def write_utf8(p, s):
    with io.open(str(p), "w", encoding="utf-8", newline="") as f:
        f.write(s)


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
            "/* 整包对齐：WebSocket 构造 / sock.onopen / onclose / onerror / hello 握手整块移除，\n"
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
  window.QM_TAP_READY = false;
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
    report = {
        "tool": "align_golden.py",
        "baseline": "lindebumianye/- main @ v0.1.8 覆盖层（只读 golden）",
        "golden": str(args.golden),
        "golden_engine": str(args.golden_engine or ""),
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

    # ⑥ 删除登录区联网 DOM，改成隐私两按钮 → 本地启动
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
    ]:
        golden, k = re.subn(pat, "", golden, flags=re.S)
        n_login += k
    golden = re.sub(r'(<button[^>]*id="connect"[^>]*>)[^<]*(</button>)',
                    r'\1进入离线自测\2', golden)
    report["replacements"]["login_network_dom"] = {"removed": n_login,
        "to": "隐私两按钮（PrivacyLocal）→ QM_OFFLINE.start()"}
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
    ]

    # ⑦ 注入 stub 层（放在 golden 业务脚本之前）
    marker = re.search(r'<script\s+src="engine\.js"\s*></script>', golden)
    stub = local_stubs()
    if marker:
        golden = golden[:marker.start()] + stub + golden[marker.end():]
    else:
        golden = golden.replace("</head>", stub + "\n</head>", 1)

    # ⑧ engine.js：整份以 v0.1.8 golden 为准（两条链分叉收口）
    #    不再手工补 20 处、不再同步 048cfdd PowerShell 规范化版、不再沿用 0.8 版。
    if args.golden_engine and Path(args.golden_engine).exists():
        ge, ge_bom = read_utf8(args.golden_engine)
        chk = engine_golden_checks(ge)
        chk["golden_had_bom"] = ge_bom
        chk["source"] = str(args.golden_engine)
        chk["accepted"] = (chk["has_tileName"] and chk["has_QM018_TILE"]
                           and chk["no_laoganba"])
        if chk["accepted"]:
            out_engine = args.engine_out or str(Path(args.out).parent / "engine.js")
            write_utf8(out_engine, ge)
            chk["written_to"] = out_engine
            chk["written_bom"] = False
            report["engine_golden"] = chk
        else:
            report["engine_golden"] = chk
            report["warnings"].append(
                "golden engine.js 未通过 v0.1.8 特征校验（tileName / QM018_TILE / 老千八 0），"
                "拒绝整份替换；请确认取的是 lindebumianye/- main 的 v0.1.8 commit")
            report["engine_rejected"] = True
    else:
        report["engine_golden"] = {"accepted": False, "source": "",
            "reason": "未提供 --golden-engine；本轮不算完成分叉收口"}
        report["warnings"].append(
            "未提供 v0.1.8 engine.js，未执行整份替换；不再默认沿用 0.8 规范化版")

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
    # v0.1.8 基准硬条件：engine 未提供 / 未通过校验 → 明确标「未完成收口」，不报绿。
    # 注意：不把 engine_rejected 并进 net_scan.zero，否则「零联网 PASS」会被误读成有残留。
    report["baseline_complete"] = bool(
        report["engine_golden"].get("accepted") and report["net_scan"]["zero"]
        and not report.get("engine_rejected"))
    if not report["engine_golden"].get("accepted"):
        report["warnings"].append(
            "本轮未拿到 v0.1.8 engine.js：两条链分叉尚未收口，产物仅供预演，不算交付完成")

    # 输出
    write_utf8(args.out, golden)
    report["output"] = str(args.out)
    report["output_bytes"] = len(golden.encode("utf-8"))
    report["output_lines"] = golden.count("\n") + 1
    report["output_bom"] = False
    if args.report:
        write_utf8(args.report, json.dumps(report, ensure_ascii=False, indent=2))
    return report


def main():
    ap = argparse.ArgumentParser(description="表现层整包对齐移植器（开发期，不进 APK）")
    ap.add_argument("--golden", required=True, help="v0.1.8 联机版 client.html（只读快照）")
    ap.add_argument("--golden-engine", default="", help="v0.1.8 commit 的 engine.js（整份 golden）")
    ap.add_argument("--engine-out", default="", help="golden engine.js 落盘路径（默认与产物同目录）")
    ap.add_argument("--art-mode", choices=["golden", "local"], default="golden",
                    help="golden=用 v0.1.8 自带立绘（本轮口径）；local=旧包救急回缝本地函数")
    ap.add_argument("--css", nargs="*", default=[], help="联机版独立 CSS 快照（可多份）")
    ap.add_argument("--out", required=True, help="对齐产物 client.html")
    ap.add_argument("--report", default="", help="对齐报告 JSON（只写本机磁盘）")
    ap.add_argument("--keep-art", default="", help="art/ 资源目录（APK 内置，只读；不进热更）")
    ap.add_argument("--offline-client", default="", help="本仓离线 client.html（仅 art-mode=local 用）")
    a = ap.parse_args()
    if not Path(a.golden).exists():
        print("golden 不存在：%s" % a.golden)
        return 2
    r = align(a)
    print("整包对齐完成（基准 v0.1.8）")
    print("  golden       : %s (%d 行 / %d 字节)" % (r["golden"], r["golden_lines"], r["golden_bytes"]))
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
    print("  哑引用残留   : %d" % r["dead_ref_count"])
    print("  baseline_complete : %s" % r["baseline_complete"])
    print("  输出         : %s (%d 行)" % (r["output"], r["output_lines"]))
    return 0 if r["net_scan"]["zero"] else 1


if __name__ == "__main__":
    sys.exit(main())
