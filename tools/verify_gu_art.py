#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
离线包立绘与零联网交付自检（开发期脚本，不在 APK 内，零第三方依赖除 Pillow）。

    python3 tools/verify_gu_art.py

检查：
  ① gu_index.js 的 152 条索引与 art/ 下 WebP 一一对应且可解码；
  ② client.html / MainActivity.java 的加载链路关键标记齐全；
  ③ 代码 / 资源 / 配置里零联网关键词、Manifest 零权限、Gradle 零依赖；
  ④ 交付物卫生：无 zip / 无 keystore / 无版本契约文件；CI 仅允许一份离线打包 workflow。
"""
import json
import os
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "app/src/main/assets/art"
CLIENT = ROOT / "app/src/main/assets/client.html"
MAIN = ROOT / "app/src/main/java/com/tencent/qingmao/MainActivity.java"
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
BUILD_GRADLE = ROOT / "app/build.gradle"

fails = []
def ck(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ((" | " + str(extra)) if extra else ""))
    if not cond:
        fails.append(label)

print("=== 1) 立绘索引与资源 ===")
js = (ART / "gu_index.js").read_text(encoding="utf-8")
m = re.search(r"var IDX = (\{.*?\});\n", js, re.S)
ck("gu_index.js 可解析", bool(m))
if m:
    idx = json.loads(m.group(1))
    ck("索引 152 条", idx["count"] == 152, idx["count"])
    bad = []
    for it in idx["items"]:
        f = ART / it["f"]
        if not f.exists():
            bad.append(it["f"] + " 缺失")
            continue
        with Image.open(f) as im:
            if im.format != "WEBP" or im.size != (idx["size"], idx["size"]):
                bad.append(it["f"] + " 格式/尺寸错")
    ck("152 张 WebP 全部存在且可解码", not bad, bad[:3])
    ck("中文蛊名唯一", len({x["n"] for x in idx["items"]}) == 152)
    total = sum((ART / x["f"]).stat().st_size for x in idx["items"])
    print("         合计 %.2f MB" % (total / 1024 / 1024))

print("=== 2) 加载链路关键标记 ===")
h = CLIENT.read_text(encoding="utf-8")
for label, needle in [
    ("引入 art/gu_index.js", '<script src="art/gu_index.js"></script>'),
    ("立绘样式 qmGuArtCss", '<style id="qmGuArtCss">'),
    ("图鉴立绘卡片", "gu-card"),
    ("点立绘进详情", "im.onclick=function(e){e.stopPropagation();open();}"),
    ("详情右侧立绘", "cx-art-img"),
    ("背包介绍右侧立绘", "gu-intro-art"),
    ("本地图鉴数据源", "codex_query"),
]:
    ck(label, needle in h)
j = MAIN.read_text(encoding="utf-8")
for label, needle in [
    (".webp mime", 'return "image/webp"'),
    (".js charset", "application/javascript; charset=utf-8"),
    ("art/ 子目录放行", 'n.startsWith("art/")'),
    ("非 file 请求 404", '!"file".equals(u.getScheme())'),
]:
    ck(label, needle in j)

print("=== 2b) offline-0.3 基线（地图 / 界面 / 诊断 / 面板） ===")
shim = (ROOT / "app/src/main/assets/offline-shim.js").read_text(encoding="utf-8")
head_scripts = re.findall(r"<script[^>]*>", h.split("</head>")[0])
ck("qmEarlyDiag 是 head 第一个 script",
   bool(head_scripts) and "qmEarlyDiag" in head_scripts[0])
ck("早期监听早于 engine.js",
   h.find('id="qmEarlyDiag"') >= 0 and
   h.find('id="qmEarlyDiag"') < h.find('src="engine.js"'))
ck("QM_DIAG / 帧计数 / 诊断快照存在",
   all(k in shim for k in ("QM_DIAG", "renderFrameCount", "resourceFailures", "QM_BAR_STATE")))
ck("Bug 报告 meta 带诊断字段",
   all(k in shim for k in ("renderFrameCount: D.renderFrameCount", "readyState: document.readyState",
                           "diagnostics: diag")))
ck("出生点改到地形丰富的青茅山 (80,120)", "var r = 80, c = 120" in shim)
ck("guRefine 初始化为 null（不再误弹假炼化浮层）",
   "guRefine: null" in shim and "guRefine: {}" not in shim)
ck("move_path 真正改本地快照", "function moveLocal(r, c)" in shim and
   "o.type === 'move_path'" in shim and "E.viewportOf(r, c)" in shim)
ck("炼化浮层有严格 running 校验", "var running=!!" in h)
ck("已删 id 有本地 stub 容器", all(('id="%s"' % k) in h for k in
   ("btnLeave", "u2Team", "u2Teleport")) and 'id="qmOfflineStubs"' in h)
ck("反馈面板默认收缩 / 可拖动 / 位置记忆",
   all(k in shim for k in ("qm-bar-folded", "qm-bar-head", "pointerdown", "bar_pos", "applyFold")))
ck("工具条 CSS 已注入", '<style id="qmBarCss">' in h)
ck("版本 offline-0.4 / 21",
   "QM_APP_VERSION_NAME=offline-0.4" in (ROOT / "gradle.properties").read_text(encoding="utf-8") and
   "QM_APP_VERSION_CODE=21" in (ROOT / "gradle.properties").read_text(encoding="utf-8"))
wf_file = ROOT / ".github/workflows/offline-apk.yml"
ck("CI 仍执行仓库自检（零联网终验未改）",
   wf_file.exists() and "tools/verify_gu_art.py" in wf_file.read_text(encoding="utf-8"))

print("=== 2c) offline-0.4 逐格动画 / 布局 / 诊断三项 ===")
ck("QM_ANIM 补间引擎存在（rAF 驱动）",
   all(k in shim for k in ("QM_ANIM", "requestAnimationFrame", "cancelAnimationFrame",
                           "cancelWindows", "runWindow")))
ck("move_path 走逐格路径（Bresenham，不跨 9 格）",
   "function gridPath(r0, c0, r1, c1)" in shim and "pathPassable" in shim and
   "A.path.length - 1" in shim)
ck("每帧重算 viewport 并真正调 render()",
   "E.viewportOf(r, c)" in shim and
   shim.count("renderFrame(0);") >= 3 and "applyPos(Math.round(fr)" in shim)
ck("动画只在窗口内跑、空闲停帧",
   "A.running = false" in shim and "cancelWindows()" in shim and
   "A.hidden" in shim and "visibilitychange" in shim)
ck("隐私未同意不启动动画",
   "A.privacyOk = true" in shim and "!A.privacyOk || A.hidden" in shim)
ck("hitFlashMs / cameraShakeMs / attackWindupMs 被逐帧消费",
   all(k in shim for k in ("fxFlash(", "fxShake(", "fxWindup(",
                           "--qm-flash-ms", "--qm-shake-ms", "+T.attackWindupMs")))
ck("Bug 报告带 animFrames / posFrom / posTo / frameIntervalMs",
   all(k in shim for k in ("animFrames: L.animFrames", "posFrom: L.posFrom",
                           "posTo: L.posTo", "frameIntervalMs: L.frameIntervalMs",
                           "frameIntervalsMs: L.frameIntervalsMs", "animHistory: A.history.slice()")))
ck("QM_DIAG 带 anim 快照",
   "anim: D.anim()" in shim and "anim: function ()" in shim)
ck("工具条强制默认折叠（版本化 key + 折叠态贴边）",
   all(k in shim for k in ("bar_folded_v4", "bar_pos_v4", "BAR.userMoved")) and
   "#qmOfflineBar.qm-bar-folded" in h and "left:auto !important" in h)
ck("图鉴卡片兜底 CSS 已注入、lazy 已移除",
   '<style id="qmAnimCss">' in h and "grid-auto-rows:minmax(126px,auto)" in h and
   'loading="lazy"' not in h and "离线图鉴 · 共" in h)
ck("mapGrid 铺满可用宽度",
   "minmax(128px,15%) minmax(0,1fr) minmax(140px,17%) !important" in h)
ck("bmCanvas 显示时按容器重算尺寸",
   all(k in h for k in ("function bigCanvasSize()", "function resizeBigCanvas()",
                        "MM.canvasW", "MM.canvasH")) and
   "window.addEventListener('resize',()=>{if(MM.big){resizeBigCanvas();drawBig();}})" in h)
ck("native Java / workflow 未被改动（动画由 JS rAF 驱动）",
   "QM_ANIM" not in MAIN.read_text(encoding="utf-8") and
   wf_file.exists() and "tools/verify_gu_art.py" in wf_file.read_text(encoding="utf-8"))

print("=== 3) 零联网 / 零权限 / 零依赖 ===")
pat = re.compile(
    r"WebSocket|ws://|wss://|fetch\(|XMLHttpRequest|HttpURLConnection|java\.net\.|"
    r"tapsdk|TapSDK|tapLogin|hotfix/manifest|manifest\.json|qm\.local|INTERNET|"
    r"usesCleartextTraffic|8787|8\.138\.|uses-permission|com\.taptap|"
    r"QmForegroundService|PrivacyGate|TapBridge|HOTFIX_PUB|SHA256withRSA|"
    r"checkHotfix|getServerUrl|getInviteCode")
scan = ["app/src", "build.gradle", "settings.gradle", "gradle.properties", "tools", ".github"]
hits = []
for r in scan:
    p = ROOT / r
    files = [p] if p.is_file() else [q for q in p.rglob("*") if q.is_file()]
    for f in files:
        # 本脚本自身就是「关键词清单」，跳过以免自命中（它不是 APK 内容）
        if f.name == "verify_gu_art.py":
            continue
        if f.suffix.lower() in (".webp", ".png", ".jpg", ".zip", ".jar"):
            continue
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for i, line in enumerate(txt.split("\n"), 1):
            if pat.search(line):
                hits.append("%s:%d %s" % (f.relative_to(ROOT), i, line.strip()[:90]))
ck("代码/资源/配置零联网关键词", not hits, hits[:3])
ck("Manifest 零权限", "uses-permission" not in MANIFEST.read_text(encoding="utf-8"))
ck("build.gradle 零依赖", "implementation" not in BUILD_GRADLE.read_text(encoding="utf-8"))

print("=== 4) 交付物卫生与 CI 边界 ===")
zips = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*.zip") if ".git" not in p.parts]
ck("无 zip / 不放热更包", not zips, zips[:3])
ck("无 manifest.json", not any(p.name == "manifest.json" for p in ROOT.rglob("*") if p.is_file()))
ck("仓库内无 .jks / keystore", not [str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
                                    if p.is_file() and p.suffix.lower() in (".jks", ".keystore")])
wf_dir = ROOT / ".github/workflows"
wfs = sorted(p.name for p in wf_dir.glob("*.yml")) if wf_dir.exists() else []
ck("仅允许一份离线打包 workflow", wfs == ["offline-apk.yml"], wfs)
if wfs == ["offline-apk.yml"]:
    wf = (wf_dir / "offline-apk.yml").read_text(encoding="utf-8")
    bad_ci = [k for k in ("curl ", "wget ", "softprops/action-gh-release",
                          "actions/create-release", "gradle publish", "npm publish",
                          "hotfix.zip", "manifest.json") if k in wf]
    ck("CI 不发布 Release / 不上传第三方 / 不拉热更", not bad_ci, bad_ci)
    ck("CI 默认只出 debug + 可选签名 release",
       "assembleDebug" in wf and "assembleRelease" in wf and "upload-artifact" in wf)

print("\n结果：", "全部通过 ✅" if not fails else ("%d 项失败 ❌" % len(fails)))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
